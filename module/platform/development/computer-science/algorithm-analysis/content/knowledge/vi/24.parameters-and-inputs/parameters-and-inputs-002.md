# Chi phí theo số kết quả được xuất ra

Một số bài toán không chỉ phụ thuộc vào kích thước đầu vào \(n\), mà còn phụ thuộc vào số kết quả cần xuất ra. Gọi \(k\) là số kết quả được báo cáo. Khi đó, thời gian chạy thường được mô tả theo cả hai tham số:

\[
T(n,k)
\]

Phân tích này gọi là độ phức tạp nhạy theo đầu ra (output-sensitive complexity). Nó đặc biệt quan trọng với các bài toán liệt kê, tìm kiếm phạm vi, truy vấn giao nhau, phát hiện cặp thỏa điều kiện và sinh các cấu trúc có số lượng kết quả thay đổi theo dữ liệu.

Nếu đầu ra phải được ghi tường minh, thuật toán cần ít nhất một lượng công việc tỷ lệ với kích thước đầu ra. Vì vậy, cận dưới thường có một thành phần \(\Omega(k)\), hoặc \(\Omega(L)\) nếu tổng số bit hay từ máy cần xuất là \(L\). Tuy nhiên, chi phí xuất kết quả không thay thế chi phí đọc và xử lý đầu vào: nhiều bài toán vẫn phải kiểm tra dữ liệu trước khi biết có kết quả nào cần báo cáo.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, chương **Tham số và dữ liệu**. Nội dung trình bày cách mô hình hóa chi phí theo \(n\) và \(k\), chứng minh cận dưới do đầu ra, kết hợp với cận đọc đầu vào và phân biệt thời gian, I/O cùng bộ nhớ.

## 1. Vì sao chỉ dùng kích thước đầu vào là chưa đủ?

Hai đầu vào có cùng kích thước \(n\) có thể tạo ra số lượng kết quả rất khác nhau.

Ví dụ, xét bài toán tìm tất cả phần tử trong mảng thỏa điều kiện \(x\geq 0\):

- Một mảng có thể không chứa phần tử nào thỏa điều kiện, nên \(k=0\).
- Một mảng khác có thể có tất cả \(n\) phần tử thỏa điều kiện, nên \(k=n\).

Nếu thuật toán phải xuất từng phần tử phù hợp, thời gian cần thiết phụ thuộc vào số kết quả \(k\), ngoài công việc kiểm tra đầu vào.

Với bài toán liệt kê cặp, số kết quả thậm chí có thể lớn hơn tuyến tính theo \(n\). Từ \(n\) phần tử, số cặp không thứ tự có thể lên tới:

\[
k=\binom n2=\frac{n(n-1)}2
\]

Chỉ riêng việc xuất các cặp đã cần thời gian bậc hai nếu mỗi cặp được ghi tường minh.

Vì vậy, biểu diễn chi phí theo \(T(n,k)\) cho biết phần công việc nào phụ thuộc đầu vào và phần nào bắt buộc phụ thuộc lượng kết quả.

## 2. Định nghĩa độ phức tạp nhạy theo đầu ra

Gọi:

- \(n\): kích thước đầu vào theo thước đo đã chọn.
- \(k\): số kết quả hợp lệ mà thuật toán phải xuất ra.
- \(T(n,k)\): thời gian chạy trong mô hình tính toán đã xác định.

Một thuật toán output-sensitive có cận thời gian được biểu diễn tường minh theo \(k\), thay vì gộp mọi trường hợp vào một hàm chỉ theo \(n\).

Các dạng thường gặp:

\[
T(n,k)=O(f(n)+k)
\]

hoặc:

\[
T(n,k)=O(f(n)\log n+k)
\]

Số hạng phụ thuộc \(n\) mô tả công việc chuẩn bị, tìm kiếm hoặc xử lý dữ liệu. Số hạng \(k\) mô tả công việc báo cáo các kết quả.

Không phải mọi thuật toán có một số hạng \(k\) đều tối ưu theo đầu ra. Muốn gọi một cận là output-optimal, cần chứng minh cận dưới tương ứng và thuật toán đạt cận đó trong cùng mô hình.

### Phân biệt \(k\) và kích thước đầu ra

Nếu mỗi kết quả có độ dài khác nhau, số lượng kết quả \(k\) chưa mô tả đầy đủ công việc xuất.

Gọi \(L_i\) là độ dài biểu diễn của kết quả thứ \(i\). Tổng kích thước đầu ra:

\[
L=\sum_{i=1}^{k}L_i
\]

Nếu mô hình đếm từng bit được ghi, cận dưới có thể là \(\Omega(L)\). Nếu mỗi kết quả được xem là một đối tượng có kích thước cố định trong mô hình RAM, chi phí xuất thường được mô hình hóa là \(\Omega(k)\).

Do đó, cần xác định đang đếm số kết quả, số từ máy hay số bit đầu ra.

## 3. Cận dưới do phải xuất kết quả

Giả sử thuật toán phải xuất tường minh \(k\) kết quả phân biệt. Trong mô hình mà mỗi kết quả cần ít nhất một thao tác ghi hoặc phát ra, thuật toán phải thực hiện tối thiểu \(k\) thao tác xuất.

Vì vậy:

\[
\boxed{T(n,k)=\Omega(k)}
\]

Đây là cận dưới đầu ra (output-size lower bound).

Nếu tổng độ dài đầu ra là \(L\) bit và mô hình ghi theo bit, ta có:

\[
\boxed{T(n,L)=\Omega(L)}
\]

Cận này không phụ thuộc thuật toán tìm kết quả bằng cách nào. Dù phần tính toán tìm ra kết quả rất nhanh, thuật toán vẫn phải trả chi phí để đưa kết quả đến nơi nhận.

### Ví dụ: xuất tất cả cặp

Có \(n\) phần tử và yêu cầu xuất tất cả cặp không thứ tự. Trong trường hợp mọi cặp đều hợp lệ:

\[
k=\binom n2=\Theta(n^2)
\]

Mỗi cặp phải được ghi ra ít nhất một lần. Do đó:

\[
T(n,k)=\Omega(k)=\Omega(n^2)
\]

Không thuật toán nào có thể xuất toàn bộ danh sách cặp tường minh trong thời gian \(o(n^2)\) theo mô hình tính mỗi lần xuất một cặp là một thao tác.

Nếu chỉ cần trả về một mô tả nén như “mọi cặp đều hợp lệ”, bài toán đầu ra đã thay đổi. Cận \(\Omega(k)\) áp dụng cho yêu cầu liệt kê tường minh, không tự động áp dụng cho biểu diễn nén.

## 4. Cận đọc đầu vào và cận xuất đầu ra

Nhiều bài toán cần cả hai loại công việc:

1. Đọc hoặc kiểm tra đầu vào để xác định kết quả.
2. Xuất từng kết quả tìm được.

Nếu có chứng minh rằng trong worst-case thuật toán phải kiểm tra \(\Omega(n)\) phần tử và phải xuất \(\Omega(k)\) kết quả, thì tổng chi phí có cận:

\[
T(n,k)=\Omega(n+k)
\]

Lý do:

\[
\max(n,k)\leq n+k\leq2\max(n,k)
\]

nên \(\Omega(\max(n,k))\) tương đương \(\Omega(n+k)\) theo bậc tiệm cận.

Cần chứng minh riêng cận đọc đầu vào. Không phải bài toán nào cũng buộc phải đọc toàn bộ \(n\) phần tử; một chỉ mục, cấu trúc tiền xử lý hoặc đặc điểm đầu vào có thể cho phép bỏ qua nhiều phần tử.

### Ví dụ: lọc một mảng chưa có chỉ mục

Cho mảng \(A\) gồm \(n\) số nguyên tùy ý. Cần xuất tất cả phần tử thỏa \(A[i]\geq0\). Gọi \(k\) là số phần tử thỏa điều kiện.

Trong mô hình chỉ có mảng đầu vào và chưa có chỉ mục phụ, một thuật toán chính xác ở worst-case phải kiểm tra mọi vị trí. Nếu bỏ qua một vị trí, đối thủ có thể thay giá trị tại đó từ âm thành không âm mà thuật toán không nhận biết, khiến đầu ra bị thiếu.

Do đó có cận đọc đầu vào \(\Omega(n)\). Thuật toán cũng phải xuất \(k\) phần tử, nên có cận \(\Omega(k)\).

Một vòng quét đơn giản đạt:

\[
T(n,k)=O(n+k)
\]

Vì \(k\leq n\), cận này cũng là \(\Theta(n)\) trong bài toán cụ thể. Việc giữ tham số \(k\) vẫn hữu ích vì nó tách riêng chi phí xuất và có thể áp dụng cho các bài toán mà số kết quả lớn hơn \(n\).

## 5. Ví dụ: truy vấn báo cáo các phần tử trong một khoảng

Giả sử có một tập \(n\) khóa đã được lưu trong cây tìm kiếm cân bằng. Một truy vấn yêu cầu báo cáo tất cả khóa nằm trong đoạn \([a,b]\). Gọi \(k\) là số khóa trong đoạn.

Nếu cấu trúc đã được xây dựng trước, có thể:

1. Tìm vị trí bắt đầu của đoạn bằng một thao tác tìm kiếm, tốn \(O(\log n)\).
2. Duyệt tuần tự qua các khóa trong đoạn.
3. Xuất từng khóa, tổng cộng \(k\) kết quả.

Cận thời gian truy vấn thường có dạng:

\[
T_{\mathrm{query}}(n,k)=O(\log n+k)
\]

Số hạng \(\log n\) là chi phí định vị đầu đoạn; số hạng \(k\) là chi phí duyệt và xuất kết quả.

Nếu tính cả việc xây dựng cây, phải cộng chi phí tiền xử lý vào tổng thời gian:

\[
T_{\mathrm{total}}(n,k)
=
T_{\mathrm{build}}(n)+T_{\mathrm{query}}(n,k)
\]

Không nên so sánh cận truy vấn đã có chỉ mục với thuật toán phải đọc toàn bộ dữ liệu mà bỏ qua chi phí tạo chỉ mục.

## 6. Ví dụ: liệt kê các cặp thỏa điều kiện

Cho \(n\) số nguyên và yêu cầu xuất mọi cặp chỉ số \((i,j)\) sao cho \(i<j\) và \(A[i]+A[j]=s\). Gọi \(k\) là số cặp thỏa mãn.

Một cách đơn giản là xét mọi cặp:

~~~python
def report_pairs(values, target):
    n = len(values)

    for i in range(n):
        for j in range(i + 1, n):
            if values[i] + values[j] == target:
                emit((i, j))
~~~

Vòng lặp xét \(\binom n2\) cặp, nên thời gian:

\[
T(n,k)=O(n^2+k)
\]

Trong cách cài đặt này, \(k\leq\binom n2\), vì vậy \(O(n^2+k)=O(n^2)\). Tuy nhiên, biểu thức vẫn chỉ ra rằng đầu ra có thể tự nó có kích thước \(\Theta(n^2)\).

Một thuật toán dùng bảng băm có thể giảm công việc tìm kiếm trên nhiều đầu vào, nhưng nếu đầu ra chứa \(\Theta(n^2)\) cặp thì chi phí xuất vẫn là \(\Omega(n^2)\). Cận đầu ra không cho biết cách tìm cặp nhanh đến đâu; nó chỉ cho biết phần xuất không thể được loại bỏ.

## 7. Khi số kết quả có thể lớn hơn kích thước đầu vào

Trong nhiều bài toán liệt kê, \(k\) không bị chặn bởi \(n\).

Ví dụ:

- Liệt kê mọi cặp phần tử: \(k\) có thể là \(\Theta(n^2)\).
- Liệt kê mọi bộ ba: \(k\) có thể là \(\Theta(n^3)\).
- Liệt kê các đường đi đơn trong đồ thị: số đường đi có thể tăng theo hàm mũ của kích thước đồ thị.
- Liệt kê mọi tập con thỏa điều kiện: số kết quả có thể lên đến \(2^n\).

Nếu phải xuất tường minh tất cả kết quả, thời gian chạy có thể lớn hơn đa thức theo \(n\) chỉ vì đầu ra có kích thước lớn.

Một thuật toán chạy trong \(O(n+k)\) vẫn có thể là hiệu quả theo đầu ra, dù thời gian worst-case theo riêng \(n\) là rất lớn. Đánh giá thuật toán cần xét lượng kết quả thực sự được yêu cầu.

## 8. Phân biệt thời gian, I/O và bộ nhớ theo đầu ra

Số kết quả \(k\) ảnh hưởng đến nhiều loại tài nguyên, nhưng mỗi loại cần được phân tích riêng.

### Thời gian

Nếu mỗi kết quả cần một thao tác phát ra, thời gian xuất là \(\Omega(k)\). Nếu mỗi kết quả có độ dài biến thiên, dùng tổng kích thước \(L\).

### I/O

Nếu kết quả được ghi theo khối có \(B\) từ, việc ghi \(L\) từ cần ít nhất:

\[
\Omega\left(\frac{L}{B}\right)
\]

lần I/O, bỏ qua phần làm tròn và các chi phí cố định. Một thuật toán có thể tạo kết quả nhanh trong CPU nhưng vẫn bị giới hạn bởi băng thông xuất.

### Bộ nhớ

Nếu thuật toán lưu toàn bộ \(k\) kết quả trước khi trả về, bộ nhớ phụ có thể là \(O(L)\). Nếu thuật toán phát kết quả theo luồng (streaming), nó có thể chỉ cần bộ đệm nhỏ, chẳng hạn \(O(1)\) hoặc \(O(B)\) ngoài cấu trúc dữ liệu chính.

Cận thời gian \(\Omega(k)\) không tự động kéo theo cận bộ nhớ \(\Omega(k)\). Bộ nhớ phụ phụ thuộc vào việc đầu ra được lưu toàn bộ hay được phát dần.

## 9. Output-sensitive khác với average-case

Độ phức tạp nhạy theo đầu ra không nhất thiết là phân tích trung bình.

Biểu thức \(T(n,k)\) nói chi phí phụ thuộc vào kích thước đầu vào và số kết quả của chính đầu vào đó. Một thuật toán có thể có cận worst-case theo mọi đầu vào với kích thước \(n\) và đầu ra \(k\).

Average-case lại lấy kỳ vọng theo một phân phối đầu vào:

\[
\mathbb{E}_{x\sim D_n}[T(x)]
\]

Nếu \(k(x)\) thay đổi theo đầu vào, có thể cần phân tích kỳ vọng của \(k\) hoặc phân phối đồng thời giữa \(T\) và \(k\). Không được thay \(k\) bằng giá trị trung bình mà không nêu rõ đang chuyển sang một phát biểu kỳ vọng.

Tương tự, một cận output-sensitive không tự động bảo đảm worst-case nhỏ nếu \(k\) có thể rất lớn.

## 10. Đọc cận \(O(f(n)+k)\) như thế nào?

Khi gặp:

\[
T(n,k)=O(f(n)+k)
\]

hãy đọc thành hai phần:

- \(f(n)\): chi phí chuẩn bị, tìm kiếm hoặc xử lý dữ liệu.
- \(k\): chi phí báo cáo kết quả.

Nếu \(k=0\), thuật toán vẫn có thể cần \(O(f(n))\) để xác định rằng không có kết quả.

Nếu \(k\) lớn hơn \(f(n)\), chi phí xuất có thể chi phối tổng thời gian.

Nếu \(k\) nhỏ, chi phí tìm kiếm hoặc tiền xử lý có thể chi phối.

Một thuật toán output-sensitive tốt thường cố giữ phần công việc ngoài đầu ra nhỏ, đồng thời tránh làm nhiều thao tác vô ích khi số kết quả ít.

## 11. Chứng minh một thuật toán output-sensitive có tối ưu không

Để chứng minh cận \(O(f(n)+k)\) là tối ưu, cần hai phần:

1. Chứng minh cận dưới \(\Omega(k)\) do phải xuất kết quả.
2. Chứng minh cận dưới \(\Omega(f(n))\) cho phần xử lý đầu vào trong mô hình và lớp đầu vào đã chọn.

Nếu cả hai cận dưới cùng áp dụng cho bài toán, ta có:

\[
T(n,k)=\Omega(f(n)+k)
\]

Khi thuật toán đạt:

\[
T(n,k)=O(f(n)+k)
\]

thì:

\[
\boxed{T(n,k)=\Theta(f(n)+k)}
\]

Cần kiểm tra hai cận dưới có thật sự áp dụng đồng thời cho cùng lớp đầu vào hay không. Không thể cộng hai cận chỉ vì chúng xuất hiện trong hai ví dụ khác nhau hoặc dựa trên hai mô hình khác nhau.

## 12. Những yếu tố cần ghi rõ khi báo cáo độ phức tạp theo đầu ra

Một phát biểu output-sensitive đầy đủ nên nêu:

- \(n\) đo kích thước đầu vào nào.
- \(k\) đếm số kết quả hay tổng kích thước biểu diễn.
- Kết quả được xuất tường minh hay có thể nén.
- Mô hình tính toán và chi phí của thao tác xuất.
- Có tính chi phí tiền xử lý hay không.
- Đầu ra được ghi theo từng phần tử hay theo khối.
- Cận là worst-case, average-case hay kỳ vọng.
- Bộ nhớ có giữ toàn bộ kết quả hay phát theo luồng.

Các chi tiết này quyết định việc cận \(O(f(n)+k)\) mô tả đúng công việc thực tế hay chưa.

## 13. Những nhầm lẫn thường gặp

- **Chỉ viết \(T(n)\) khi số kết quả thay đổi lớn:** có thể che khuất chi phí xuất và làm so sánh các đầu vào thiếu chính xác.
- **Cho rằng mọi bài toán đều có cận dưới \(\Omega(n+k)\):** cận đọc \(\Omega(n)\) cần chứng minh riêng; có thể có chỉ mục hoặc đầu vào cho phép bỏ qua phần tử.
- **Đếm số kết quả nhưng bỏ qua độ dài mỗi kết quả:** nếu kích thước kết quả biến thiên, cần dùng tổng độ dài \(L\).
- **Cho rằng cận \(\Omega(k)\) là cận bộ nhớ:** đó trước hết là cận thời gian hoặc số thao tác xuất; streaming có thể giảm bộ nhớ phụ.
- **Bỏ qua chi phí tiền xử lý:** truy vấn trên chỉ mục có sẵn không bao gồm chi phí xây dựng chỉ mục.
- **Nhầm output-sensitive với average-case:** \(T(n,k)\) có thể là cận worst-case theo hai tham số.
- **Cho rằng \(O(n+k)\) luôn khác \(O(n)\):** nếu \(k\leq n\), hai biểu thức cùng bậc; vẫn có thể giữ \(k\) để làm rõ nguồn chi phí.
- **Kết luận thuật toán tối ưu chỉ từ cận xuất:** còn cần cận dưới cho phần xử lý đầu vào nếu thuật toán có số hạng \(f(n)\).
- **So sánh các thuật toán có định dạng đầu ra khác nhau:** đầu ra nén và đầu ra liệt kê tường minh có chi phí khác nhau.

## 14. Tự kiểm tra

**Câu 1.** Trong biểu thức \(T(n,k)\), \(k\) biểu diễn điều gì?

Đáp án: số kết quả được xuất ra; nếu kích thước từng kết quả khác nhau, cần thêm tổng độ dài đầu ra \(L\).

**Câu 2.** Vì sao xuất tường minh \(k\) kết quả cần \(\Omega(k)\) thời gian?

Đáp án: mỗi kết quả phải được ghi hoặc phát ra ít nhất một lần trong mô hình tính chi phí theo từng kết quả.

**Câu 3.** Một thuật toán quét \(n\) phần tử và xuất \(k\) phần tử phù hợp có cận thời gian nào nếu kiểm tra và xuất mỗi phần tử tốn \(O(1)\)?

Đáp án: \(O(n+k)\), thường tương đương \(O(n)\) nếu \(k\leq n\).

**Câu 4.** Nếu phải xuất mọi cặp trong \(n\) phần tử, số kết quả lớn nhất là bao nhiêu?

Đáp án:

\[
k=\binom n2=\frac{n(n-1)}2
\]

nên riêng chi phí xuất đã là \(\Omega(n^2)\).

**Câu 5.** Cận dưới \(\Omega(k)\) có yêu cầu phải đọc toàn bộ đầu vào không?

Đáp án: không. Nó chỉ đến từ yêu cầu xuất kết quả; cận đọc đầu vào cần một lập luận riêng.

**Câu 6.** Nếu kết quả có độ dài thay đổi, tham số nào mô tả chi phí xuất tốt hơn số lượng kết quả?

Đáp án: tổng độ dài biểu diễn \(L=\sum_i L_i\).

**Câu 7.** Phát biểu \(O(\log n+k)\) cho truy vấn phạm vi thường gồm hai phần nào?

Đáp án: \(O(\log n)\) để định vị điểm bắt đầu và \(O(k)\) để duyệt, xuất các kết quả.

**Câu 8.** Vì sao output-sensitive không đồng nghĩa với average-case?

Đáp án: \(T(n,k)\) mô tả chi phí theo kích thước đầu vào và đầu ra của từng trường hợp; average-case cần thêm phân phối xác suất trên đầu vào.

## 15. Kết nối với phân tích thuật toán

Chi phí theo số kết quả được xuất ra giúp mô tả đúng các bài toán liệt kê và truy vấn báo cáo. Với những bài toán này, số kết quả có thể thay đổi mạnh giữa các đầu vào cùng kích thước, thậm chí lớn hơn nhiều so với số phần tử ban đầu.

Một phân tích đầy đủ tách riêng công việc đọc và xử lý dữ liệu với công việc xuất kết quả. Cận \(\Omega(k)\) là giới hạn không thể tránh nếu phải liệt kê tường minh \(k\) kết quả; cận \(\Omega(n)\) chỉ được cộng thêm khi có chứng minh rằng đầu vào phải được kiểm tra. Khi cả hai cận cùng áp dụng, thuật toán đạt \(O(n+k)\) có thể là tối ưu output-sensitive.
