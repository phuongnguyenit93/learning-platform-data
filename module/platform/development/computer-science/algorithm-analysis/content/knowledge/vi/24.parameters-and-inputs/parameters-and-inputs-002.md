# Chi phí theo số kết quả được xuất ra

*Chương: Tham số và dữ liệu*

Nhiều bài toán không chỉ phụ thuộc vào kích thước đầu vào mà còn phụ thuộc vào số kết quả mà thuật toán phải tìm và xuất. Một truy vấn có thể trả về không kết quả, vài kết quả hoặc gần như toàn bộ dữ liệu. Nếu chỉ mô tả thời gian theo kích thước đầu vào \(n\), ta có thể che khuất khác biệt rất lớn giữa các trường hợp đó.

**Phân tích nhạy theo đầu ra** (output-sensitive analysis) đưa số kết quả \(K\) thành một tham số tường minh. Thay vì chỉ viết \(T(n)\), ta viết:

\[
T(n,K).
\]

Một cận thường gặp là:

\[
T(n,K)=O(f(n)+K),
\]

trong đó \(f(n)\) là công việc chuẩn bị hoặc tìm kiếm, còn \(K\) là chi phí cần thiết để xuất \(K\) kết quả tường minh. Nếu mỗi kết quả có độ dài mã hóa khác nhau, cần dùng tổng số bit hoặc byte đầu ra thay cho số lượng kết quả.

Ví dụ, khi lọc một mảng \(n\) phần tử, thuật toán phải xem xét các phần tử để xác định phần tử nào thỏa điều kiện, rồi xuất \(K\) phần tử được chọn. Một lần quét và ghi kết quả có thời gian \(O(n+K)\). Khi \(K\) nhỏ, thời gian gần tuyến tính theo phần tìm kiếm; khi \(K\) lớn, chi phí xuất kết quả chiếm phần đáng kể và không thể loại bỏ.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Tham số số kết quả giúp mô tả chính xác hơn chi phí của các thuật toán truy vấn, liệt kê, hình học tính toán và xử lý dữ liệu.

## 1. Kích thước đầu vào và số kết quả

Gọi:

- \(n\): kích thước đầu vào theo đơn vị phù hợp, chẳng hạn số phần tử, số đỉnh hoặc số bản ghi.
- \(K\): số kết quả mà bài toán yêu cầu trả về trên đầu vào đang xét.
- \(T(n,K)\): thời gian chạy theo cả kích thước đầu vào và số kết quả.

Giá trị \(K\) có thể phụ thuộc mạnh vào nội dung đầu vào:

- Một truy vấn lọc có thể trả về \(K=0\) phần tử.
- Một truy vấn khác trên cùng dữ liệu có thể trả về \(K=n\) phần tử.
- Một đồ thị có thể có rất ít cạnh hoặc có \(\Theta(n^2)\) cạnh.
- Bao lồi của \(n\) điểm có thể chỉ có vài đỉnh hoặc có cả \(n\) điểm.

Hai đầu vào cùng kích thước \(n\) vì vậy có thể tạo lượng đầu ra khác nhau nhiều lần. Cận chỉ theo \(n\) thường phải xét trường hợp \(K\) lớn nhất có thể; cận output-sensitive cho biết chi phí theo đúng lượng kết quả của từng trường hợp.

## 2. Định nghĩa độ phức tạp nhạy theo đầu ra

Một thuật toán có độ phức tạp nhạy theo đầu ra nếu thời gian được biểu diễn bằng hàm của kích thước đầu vào và kích thước đầu ra, thay vì chỉ kích thước đầu vào.

Ví dụ:

\[
T(n,K)=O(n\log n+K)
\]

hoặc:

\[
T(n,K)=O(\log n+K).
\]

Trong biểu thức thứ nhất, thuật toán có thể cần sắp xếp hoặc tiền xử lý toàn bộ dữ liệu trước khi liệt kê kết quả. Trong biểu thức thứ hai, dữ liệu có thể đã được sắp xếp hoặc đã có cấu trúc chỉ mục, nên truy vấn chỉ cần tìm vị trí bắt đầu rồi xuất \(K\) kết quả.

Để phát biểu cận có ý nghĩa, cần nêu:

1. \(n\) đo kích thước nào.
2. \(K\) đếm kết quả nào.
3. Đầu ra có phải được xuất tường minh hay không.
4. Chi phí tiền xử lý có nằm trong \(T(n,K)\) hay được báo riêng.
5. Mô hình tính toán đang dùng: bit, word-RAM, I/O hay mô hình khác.

## 3. Số kết quả và độ dài mã hóa đầu ra

Số lượng kết quả \(K\) không phải lúc nào cũng đo đủ chi phí xuất.

Giả sử đầu ra gồm \(K\) mục, mục thứ \(i\) có độ dài mã hóa \(\ell_i\) bit. Tổng độ dài đầu ra là:

\[
B_{\mathrm{out}}=\sum_{i=1}^{K}\ell_i
+B_{\mathrm{format}},
\]

trong đó \(B_{\mathrm{format}}\) là số bit dùng cho dấu phân cách, tiêu đề, độ dài trường hoặc cấu trúc định dạng.

Trong mô hình bit, nếu phải ghi toàn bộ đầu ra:

\[
\boxed{T_{\mathrm{write}}=\Omega(B_{\mathrm{out}}).}
\]

Nếu mỗi mục được biểu diễn bằng một từ máy và chi phí ghi một từ là hằng số, ta có cận:

\[
T_{\mathrm{write}}=\Omega(K).
\]

Ví dụ, xuất \(K\) số nguyên nhỏ có thể cần \(O(K)\) từ. Nhưng xuất \(K\) số nguyên có độ dài bit tăng theo \(n\) có thể cần nhiều hơn \(O(K)\) bit đáng kể. Vì vậy, phải phân biệt số bản ghi đầu ra với tổng kích thước mã hóa.

## 4. Cận dưới không thể tránh từ việc xuất kết quả

Nếu hợp đồng yêu cầu xuất tường minh \(K\) mục và mỗi mục chiếm ít nhất một đơn vị đầu ra, thuật toán phải ghi ít nhất \(K\) đơn vị:

\[
\boxed{T(n,K)=\Omega(K).}
\]

Đây là cận dưới độc lập với cách thuật toán tìm ra các kết quả. Dù mọi kết quả đã nằm sẵn trong bộ nhớ, việc sao chép hoặc truyền chúng đến nơi nhận vẫn cần thời gian.

Trong mô hình bit, cận chính xác hơn là \(\Omega(B_{\mathrm{out}})\). Trong mô hình I/O, nếu một khối chứa \(B\) mục, chỉ riêng ghi \(K\) mục cần ít nhất:

\[
\Omega\left(\left\lceil\frac KB\right\rceil\right)
\]

lần ghi khối, nếu đầu ra được ghi tuần tự theo khối.

Cận \(\Omega(K)\) không áp dụng trực tiếp khi thuật toán được phép trả một mô tả ngầm hoặc nén có kích thước nhỏ hơn nhiều. Khi đó cần tính theo kích thước biểu diễn thực sự mà giao diện yêu cầu.

## 5. Dạng cận thường gặp

Một số dạng output-sensitive phổ biến:

| Dạng thời gian | Diễn giải |
|---|---|
| \(O(n+K)\) | Quét hoặc xử lý đầu vào một lần, cộng chi phí xuất |
| \(O(\log n+K)\) | Tìm vị trí hoặc vùng cần báo cáo, rồi xuất kết quả |
| \(O(n\log n+K)\) | Tiền xử lý/sắp xếp toàn bộ đầu vào, sau đó xuất |
| \(O(n\log(K+1)+K)\) | Công việc tìm kiếm phụ thuộc vào cả \(n\) và \(K\), kể cả khi \(K=0\) |
| \(O(n\log h)\) | Ví dụ thuật toán bao lồi nhạy theo số đỉnh \(h\) của kết quả |

Các biểu thức này là những dạng cận, không phải công thức áp dụng cho mọi bài toán. Cần chứng minh từng thành phần công việc tương ứng với thuật toán cụ thể.

Nếu \(K\le n\), cận \(O(n+K)\) rút gọn thành \(O(n)\) theo worst-case. Tuy nhiên, giữ \(K\) trong biểu thức vẫn hữu ích vì cho biết truy vấn ít kết quả có thể cần ít thời gian ghi hơn.

## 6. Ví dụ: lọc một mảng theo điều kiện

Cho mảng:

\[
A=(a_1,a_2,\ldots,a_n)
\]

và predicate \(P(a_i)\). Yêu cầu xuất các phần tử thỏa điều kiện, giữ nguyên thứ tự. Gọi:

\[
K=|\{i:P(a_i)=\mathrm{true}\}|.
\]

Thuật toán quét:

~~~text
filter(A):
    output = []
    for x in A:
        if P(x):
            append x to output
    return output
~~~

Phân tích:

- Vòng lặp xét \(n\) phần tử.
- Mỗi lần đánh giá \(P\) có chi phí \(O(1)\) theo mô hình đang dùng.
- Có đúng \(K\) lần thêm kết quả.

Do đó:

\[
T(n,K)=O(n+K).
\]

Nếu việc đánh giá \(P\) cần \(c_P\) thời gian, ta có thể viết:

\[
T(n,K)=O(nc_P+K).
\]

Vì thuật toán phải kiểm tra mọi phần tử trong trường hợp xấu nhất và phải xuất \(K\) phần tử, cận dưới tương ứng là \(\Omega(n+K)\) khi mọi phần tử đều có thể ảnh hưởng đến quyết định và đầu ra được ghi tường minh. Thuật toán quét đạt cận này trong mô hình chi phí đó.

## 7. Ví dụ: liệt kê cạnh của đồ thị

Cho đồ thị \(G=(V,E)\), với:

\[
n=|V|,\qquad m=|E|.
\]

Nếu đầu vào dùng danh sách kề, kích thước biểu diễn là \(O(n+m)\). Nếu yêu cầu xuất tất cả cạnh, số kết quả là \(K=m\).

Một lần duyệt danh sách kề có thể thăm mỗi mục kề. Với đồ thị vô hướng, mỗi cạnh thường xuất hiện hai lần trong các danh sách kề; ta có thể chỉ xuất cạnh khi \(u<v\) để tránh lặp.

Thời gian duyệt và xuất:

\[
T(n,m)=O(n+m).
\]

Nếu chỉ tính phần xuất cạnh, cận ghi là:

\[
\Omega(m).
\]

Nếu đầu vào đã được lưu trong một cấu trúc đồ thị và mục tiêu là sao chép danh sách cạnh ra một tệp, thời gian vẫn phải tỷ lệ với kích thước đầu ra. Nếu đầu vào là ma trận kề \(n\times n\), việc tìm mọi cạnh có thể phải quét \(\Theta(n^2)\) ô dù \(m\) nhỏ. Cận phụ thuộc cách biểu diễn đầu vào.

## 8. Ví dụ: truy vấn vùng trên mảng đã sắp xếp

Cho mảng tăng dần gồm \(n\) số:

\[
A[1]\le A[2]\le\cdots\le A[n].
\]

Truy vấn yêu cầu liệt kê tất cả phần tử nằm trong đoạn giá trị \([L,R]\). Gọi \(K\) là số phần tử được báo cáo.

Ta có thể:

1. Dùng tìm kiếm nhị phân tìm vị trí đầu tiên có giá trị ít nhất \(L\), mất \(O(\log n)\).
2. Quét từ vị trí đó đến khi gặp phần tử lớn hơn \(R\).
3. Xuất đúng \(K\) phần tử.

Thời gian:

\[
\boxed{T(n,K)=O(\log n+K).}
\]

Nếu không có phần tử phù hợp, thuật toán vẫn cần \(O(\log n)\) để xác định vùng rỗng. Nếu có nhiều kết quả, phần quét và xuất chiếm \(O(K)\).

Giả định mảng đã được sắp xếp là quan trọng. Nếu đầu vào ban đầu chưa sắp xếp và cần xây dựng mảng có thứ tự, phải tính thêm chi phí tiền xử lý \(O(n\log n)\), hoặc báo riêng:

\[
T_{\mathrm{total}}(n,K)
=O(n\log n)+O(\log n+K).
\]

## 9. Ví dụ: truy vấn vùng trong dữ liệu hình học

Cho \(n\) điểm trong mặt phẳng. Một truy vấn hình chữ nhật yêu cầu báo cáo mọi điểm nằm trong vùng:

\[
[x_1,x_2]\times[y_1,y_2].
\]

Gọi \(K\) là số điểm nằm trong vùng. Một cấu trúc dữ liệu truy vấn vùng có thể hỗ trợ:

\[
T_{\mathrm{query}}(n,K)
=O(\log^2 n+K)
\]

với một thiết kế range tree cơ bản trong mô hình phù hợp. Một số cấu trúc nâng cao có thể giảm phần tìm kiếm xuống \(O(\log n)\) bằng kỹ thuật bổ sung, đổi lại chi phí tiền xử lý hoặc bộ nhớ.

Điểm quan trọng của cận là:

- Thành phần tìm kiếm xác định vùng cần báo cáo.
- Thành phần \(K\) trả tiền cho việc xuất từng điểm.
- Khi vùng không chứa điểm nào, thời gian truy vấn vẫn có phần tìm kiếm.
- Khi vùng chứa nhiều điểm, thời gian tăng theo lượng kết quả.

Nếu cấu trúc dữ liệu được xây trước, cần báo riêng thời gian và bộ nhớ tiền xử lý. Không nên so sánh một truy vấn đã có chỉ mục với thuật toán phải đọc và sắp xếp lại toàn bộ dữ liệu mà không tính khác biệt đó.

## 10. Ví dụ: bao lồi nhạy theo số đỉnh đầu ra

Cho \(n\) điểm trong mặt phẳng. Bao lồi là đa giác lồi nhỏ nhất chứa tất cả điểm. Gọi \(h\) là số đỉnh của bao lồi.

Với tập điểm không suy biến có ít nhất ba đỉnh trên bao lồi, một thuật toán output-sensitive có thể đạt thời gian:

\[
\boxed{O(n\log h)}
\]

trong mô hình hình học tính toán chuẩn với cách xử lý suy biến phù hợp. Ở đây \(h\) là số đỉnh đầu ra:

- Nếu tất cả điểm nằm trên bao lồi, \(h\) có thể bằng \(n\), và cận trở thành \(O(n\log n)\).
- Nếu chỉ có một số ít điểm nằm trên bao lồi, \(\log h\) nhỏ hơn \(\log n\), nên cận có thể tốt hơn thuật toán \(O(n\log n)\) không nhạy theo đầu ra.

Các trường hợp suy biến như mọi điểm thẳng hàng cần được xử lý riêng; không nên thay \(h=1\) hoặc \(h=2\) vào biểu thức \(\log h\) rồi diễn giải thành thời gian bằng không.

Cận ghi kết quả vẫn ít nhất \(\Omega(h)\) đỉnh. Tuy nhiên, \(O(n\log h)\) không chỉ là chi phí xuất \(h\) đỉnh; thuật toán còn phải xác định điểm nào thuộc bao lồi. Thành phần xử lý \(n\) điểm vẫn cần thiết.

Ví dụ này cho thấy tham số đầu ra có thể xuất hiện bên trong một hàm phức tạp hơn, chứ không chỉ ở dạng cộng \(+K\).

## 11. Liệt kê tất cả nghiệm và đầu ra có thể rất lớn

Một bài toán liệt kê (enumeration) yêu cầu xuất tất cả nghiệm hợp lệ. Gọi \(K\) là số nghiệm.

Trong nhiều bài toán, \(K\) có thể tăng theo hàm mũ của kích thước đầu vào. Ví dụ, một tập gồm \(n\) phần tử có \(2^n\) tập con; nếu tất cả tập con đều là nghiệm hợp lệ, chỉ riêng việc xuất chúng đã cần thời gian ít nhất tỷ lệ với tổng kích thước đầu ra.

Nếu mỗi nghiệm có kích thước \(O(n)\), việc xuất \(K\) nghiệm có thể cần:

\[
\Omega(nK)
\]

đơn vị đầu ra, không chỉ \(\Omega(K)\).

Vì vậy, thuật toán liệt kê có thời gian mũ theo \(n\) vẫn có thể là tối ưu output-sensitive nếu thời gian của nó gần tuyến tính theo tổng kích thước đầu ra. Không nên đánh giá một thuật toán liệt kê chỉ bằng \(n\) mà bỏ qua số nghiệm thực tế.

## 12. Tổng thời gian, thời gian trước kết quả đầu tiên và delay

Với thuật toán liệt kê, tổng thời gian không phải thước đo duy nhất.

Các đại lượng thường được phân biệt:

- **Preprocessing time:** thời gian chuẩn bị trước khi xuất kết quả đầu tiên.
- **Delay to first output:** thời gian từ lúc bắt đầu đến kết quả đầu tiên.
- **Inter-output delay:** thời gian giữa hai kết quả liên tiếp.
- **Final delay:** thời gian từ kết quả cuối đến khi xác nhận không còn kết quả.
- **Total time:** thời gian cho toàn bộ quá trình.

Một thuật toán có tổng thời gian \(O(n+K)\) chưa chắc có delay nhỏ. Nó có thể thực hiện gần hết công việc trước khi xuất kết quả đầu tiên, hoặc có một khoảng dừng rất dài giữa hai kết quả.

Ngược lại, một thuật toán có delay nhỏ có thể vẫn tốn nhiều thời gian tiền xử lý. Vì thế, khi ứng dụng cần hiển thị kết quả sớm hoặc xử lý luồng, cần nêu cả preprocessing và delay.

## 13. Worst-case delay và amortized delay

**Worst-case delay** là cận lớn nhất cho thời gian giữa hai lần xuất liên tiếp, tính cả lần xuất đầu tiên và bước xác nhận kết thúc theo định nghĩa bài toán.

**Amortized delay** là cận trung bình phân bổ trên một chuỗi nhiều bước xuất. Một số khoảng delay có thể dài hơn cận khấu hao, miễn tổng thời gian được kiểm soát.

Ví dụ, một thuật toán có thể tạo một nhóm kết quả sau một bước xử lý dài rồi tạo nhiều kết quả tiếp theo rất nhanh. Tổng thời gian trên \(K\) kết quả có thể là \(O(n+K)\), nhưng worst-case delay vẫn có thể lớn.

Nếu yêu cầu tương tác cần mỗi kết quả xuất hiện nhanh, hãy phân tích worst-case delay. Nếu mục tiêu là thông lượng tổng thể, amortized delay có thể đủ, nhưng cần công bố rõ.

## 14. Tiền xử lý và truy vấn

Một cấu trúc dữ liệu thường có hai giai đoạn:

1. Tiền xử lý dữ liệu gốc.
2. Trả lời một hoặc nhiều truy vấn.

Gọi:

- \(P(n)\): thời gian tiền xử lý.
- \(S(n)\): bộ nhớ cấu trúc.
- \(Q(n,K)\): thời gian một truy vấn tạo \(K\) kết quả.
- \(q\): số truy vấn.

Tổng thời gian:

\[
T_{\mathrm{total}}
=P(n)+\sum_{i=1}^{q}Q(n,K_i).
\]

Nếu mọi truy vấn có cận:

\[
Q(n,K_i)=O(g(n)+K_i),
\]

thì:

\[
T_{\mathrm{total}}
=P(n)+O(qg(n)+\sum_iK_i).
\]

Không nên gộp \(P(n)\) vào thời gian mỗi truy vấn nếu chỉ đo latency truy vấn. Nhưng cũng không nên bỏ \(P(n)\) khi đánh giá toàn bộ vòng đời hệ thống.

## 15. Streaming và bộ nhớ

Nếu đầu ra được xuất dần, thuật toán không nhất thiết phải lưu tất cả \(K\) kết quả trong bộ nhớ.

Ví dụ, thuật toán lọc có thể:

1. Đọc phần tử tiếp theo.
2. Kiểm tra predicate.
3. Nếu thỏa, ghi ngay phần tử đó ra luồng.
4. Tiếp tục với phần tử kế tiếp.

Thời gian vẫn là \(O(n+K)\), nhưng bộ nhớ phụ có thể là \(O(1)\) ngoài bộ đệm I/O.

Nếu thuật toán xây một danh sách chứa toàn bộ kết quả trước khi trả về, bộ nhớ có thể là \(O(K)\). Đây là khác biệt giữa:

- **Output streaming:** sinh và xuất từng kết quả.
- **Materialized output:** lưu toàn bộ kết quả rồi mới trả về.

Phân tích output-sensitive nên báo cả thời gian và bộ nhớ theo \(K\).

## 16. Chi phí I/O theo số kết quả

Nếu đầu ra có \(K\) mục và một khối chứa \(B\) mục, số lần ghi khối ít nhất là:

\[
\Omega\left(\left\lceil\frac KB\right\rceil\right).
\]

Nếu thuật toán phải đọc toàn bộ \(n\) mục đầu vào, số lần đọc khối ít nhất:

\[
\Omega\left(\left\lceil\frac nB\right\rceil\right).
\]

Trong mô hình I/O tuần tự cùng thiết bị, tổng số chuyển khối có thể có cận:

\[
\Omega\left(
\left\lceil\frac nB\right\rceil+
\left\lceil\frac KB\right\rceil
\right).
\]

Một thuật toán streaming có thể ghi kết quả theo từng khối, tránh nhiều lần ghi nhỏ. Nếu mỗi kết quả là một bản ghi có kích thước biến đổi, cần tính theo tổng số byte đầu ra thay vì số bản ghi.

## 17. Đầu ra tường minh, nén và mô tả ngầm

Giả sử tập kết quả là:

\[
\{1,2,\ldots,N\}.
\]

Nếu phải xuất từng số, \(K=N\) và cần \(\Omega(N)\) mục ghi. Nếu giao diện cho phép trả về mô tả khoảng \([1,N]\), biểu diễn có thể chỉ cần \(O(\log N)\) bit.

Tương tự, một danh sách có nhiều phần tử lặp có thể được nén bằng cặp giá trị và số lần lặp; một tập nghiệm có cấu trúc có thể được biểu diễn bằng công thức hoặc DAG chia sẻ nút.

Khi dùng đầu ra nén hoặc ngầm, cần công bố:

- Biểu diễn có hợp lệ theo hợp đồng bài toán không.
- Chi phí tạo biểu diễn.
- Chi phí khai triển nếu người nhận cần các kết quả tường minh.
- Bộ nhớ và thời gian để truy cập từng kết quả trong biểu diễn.

Không thể dùng kích thước mô tả ngắn để tuyên bố cận ghi \(O(K)\) cho một giao diện yêu cầu xuất đủ \(K\) kết quả.

## 18. Tham số số kết quả trong thuật toán ngẫu nhiên

Với thuật toán ngẫu nhiên, số kết quả \(K\) có thể là biến ngẫu nhiên. Khi đó, cần phân biệt:

- \(K(x,R)\): số kết quả khi đầu vào là \(x\) và lựa chọn ngẫu nhiên là \(R\).
- \(\mathbb E[K]\): số kết quả kỳ vọng.
- \(K_{\max}\): cận trên worst-case nếu tồn tại.

Một cận thời gian có thể có dạng:

\[
T(x,R)=O(f(n)+K(x,R))
\]

cho mọi chuỗi ngẫu nhiên, hoặc chỉ đúng theo kỳ vọng:

\[
\mathbb E[T]=O(f(n)+\mathbb E[K]).
\]

Hai phát biểu không tương đương. Nếu xác suất sinh ra nhiều kết quả rất lớn, kỳ vọng có thể nhỏ nhưng worst-case vẫn cao.

Khi kết quả là mẫu ngẫu nhiên có số lượng cố định \(K=s\), cận xuất thường là \(\Omega(s)\). Nếu thuật toán lặp cho đến khi đạt điều kiện dừng, cả số kết quả lẫn thời gian sinh có thể là biến ngẫu nhiên.

## 19. Đầu ra song song: work và elapsed time

Nếu \(K\) kết quả có thể được tạo song song trên \(p\) bộ xử lý, tổng work để ghi hoặc tạo từng kết quả vẫn có cận:

\[
W_{\mathrm{out}}=\Omega(K).
\]

Nhưng thời gian elapsed có thể thấp hơn nhờ thực hiện đồng thời:

\[
T_{\mathrm{elapsed}}\ge\Omega(K/p)
\]

trong mô hình có thể chia đều công việc và không có nút thắt truyền dữ liệu. Nếu đầu ra phải đi qua một cổng tuần tự duy nhất, băng thông cổng có thể áp đặt cận lớn hơn.

Vì vậy, cần phân biệt:

- Tổng work tạo \(K\) kết quả.
- Thời gian để các bộ xử lý tạo kết quả.
- Băng thông và thời gian truyền đầu ra đến nơi nhận.
- Chi phí đồng bộ và hợp nhất kết quả.

Không thể suy ra thời gian song song chỉ bằng cách chia cận tuần tự cho \(p\) nếu đầu ra hoặc bộ nhớ trở thành nút thắt.

## 20. Cách báo cáo một cận output-sensitive

Một phát biểu rõ ràng nên có dạng:

> Với đầu vào kích thước \(n\), thuật toán xây dựng kết quả gồm \(K\) mục tường minh trong thời gian \(O(f(n)+K)\). Cận tính cả thời gian tìm kiếm và ghi từng mục, nhưng không tính chi phí tiền xử lý đã thực hiện trước truy vấn. Bộ nhớ phụ là \(O(s(n))\) nếu xuất streaming, hoặc \(O(s(n)+K)\) nếu lưu toàn bộ kết quả. Trong mô hình bit, thời gian ghi còn phụ thuộc tổng độ dài mã hóa \(B_{\mathrm{out}}\).

Nếu có nhiều truy vấn, cần nêu tổng:

\[
P(n)+\sum_i O(g(n)+K_i).
\]

Nếu thuật toán có xác suất, cần nói cận đúng worst-case, expected hay with high probability. Nếu dùng cấu trúc chỉ mục, cần báo chi phí xây dựng và bộ nhớ.

## 21. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Chỉ viết \(T(n)\) khi số kết quả thay đổi mạnh | Che khuất chi phí theo từng trường hợp | Viết \(T(n,K)\) |
| Đếm \(K\) mục nhưng bỏ qua độ dài mỗi mục | Số bit đầu ra có thể lớn hơn nhiều | Dùng tổng độ dài mã hóa \(B_{\mathrm{out}}\) |
| Cho rằng mọi bài toán có đầu ra \(K\) đều cần đọc \(n\) phần tử | Có thể có chỉ mục hoặc truy vấn chỉ phụ thuộc một phần | Chứng minh cận đọc theo lớp đầu vào |
| Bỏ cận ghi vì kết quả đã có trong bộ nhớ | Vẫn phải sao chép hoặc truyền đầu ra | Tính chi phí ghi/serialize |
| Dùng cận tường minh cho đầu ra nén | Mô tả có thể ngắn hơn danh sách khai triển | Nêu hợp đồng biểu diễn |
| Bỏ tiền xử lý của cấu trúc dữ liệu | Thời gian truy vấn không phản ánh tổng vòng đời | Báo \(P(n)\) và \(Q(n,K)\) riêng |
| Dùng tổng thời gian để suy ra delay nhỏ | Có thể có khoảng dừng dài giữa các kết quả | Phân tích worst-case hoặc amortized delay |
| Đồng nhất số nghiệm với kích thước đầu ra | Mỗi nghiệm có thể dài \(O(n)\) hoặc hơn | Đếm tổng số bit/đơn vị đầu ra |
| Chia thời gian tuần tự cho số bộ xử lý | Có thể bị giới hạn bởi cổng ghi hoặc đồng bộ | Phân biệt work, elapsed và băng thông |
| Bỏ qua sự ngẫu nhiên của \(K\) | Số kết quả có thể thay đổi giữa các lần chạy | Phân tích \(K(x,R)\), kỳ vọng hoặc worst-case |

## 22. Quy trình phân tích chi phí theo số kết quả

Khi đánh giá một thuật toán truy vấn hoặc liệt kê:

1. **Xác định \(n\).** Đầu vào gồm bao nhiêu phần tử, đỉnh, cạnh hoặc byte?
2. **Định nghĩa \(K\).** Chính xác mục nào được tính là một kết quả?
3. **Đo kích thước đầu ra.** Mỗi mục dài bao nhiêu bit/byte; tổng là \(B_{\mathrm{out}}\) bao nhiêu?
4. **Xác định hợp đồng.** Kết quả phải tường minh, streaming, nén hay mô tả ngầm?
5. **Tách tiền xử lý.** Chỉ mục hoặc sắp xếp đã có sẵn hay phải xây mới?
6. **Đếm công việc tìm kiếm.** Phần nào phụ thuộc \(n\), phần nào phụ thuộc \(K\)?
7. **Đếm chi phí xuất.** Ghi \(K\) mục, serialize và truyền dữ liệu.
8. **Tìm cận dưới.** Có cần đọc toàn bộ đầu vào? Cần xuất ít nhất bao nhiêu đơn vị?
9. **Chọn mô hình.** Bit, word-RAM, I/O, streaming hay parallel.
10. **Phân tích delay.** Nếu liệt kê, báo thời gian đến kết quả đầu tiên và giữa các kết quả.
11. **Xét ngẫu nhiên.** Nếu \(K\) thay đổi, phân biệt expected và worst-case.
12. **So sánh thuật toán.** Kiểm tra thuật toán có đạt cận dưới theo \(n\), \(K\) và kích thước đầu ra hay không.

## 23. Bài tập tự kiểm tra

### Bài 1

Một thuật toán lọc \(n\) phần tử và xuất \(K\) phần tử thỏa điều kiện. Một lần quét kiểm tra mọi phần tử rồi ghi kết quả có thời gian bao nhiêu?

**Đáp án:**

\[
O(n+K).
\]

### Bài 2

Vì sao đầu ra gồm \(K\) mục tường minh tạo cận dưới \(\Omega(K)\) trong mô hình mỗi mục chiếm ít nhất một từ?

**Đáp án:** Mỗi mục phải được ghi hoặc truyền ít nhất một lần; do đó cần ít nhất \(K\) thao tác xuất.

### Bài 3

Một mảng đã sắp xếp có \(n\) phần tử. Truy vấn báo cáo \(K\) phần tử trong đoạn \([L,R]\). Dùng tìm kiếm nhị phân rồi quét, thời gian là bao nhiêu?

**Đáp án:**

\[
O(\log n+K).
\]

### Bài 4

Một thuật toán liệt kê \(K\) nghiệm, mỗi nghiệm có \(O(n)\) ký hiệu. Cận ghi có thể là bao nhiêu?

**Đáp án:** Có thể cần \(\Omega(nK)\) đơn vị đầu ra nếu mỗi nghiệm thực sự được xuất tường minh với kích thước tuyến tính.

### Bài 5

Một truy vấn dùng chỉ mục có thời gian \(O(\log n+K)\). Khi báo tổng thời gian xây dựng và sử dụng chỉ mục cho \(q\) truy vấn, cần tính gì?

**Đáp án:** Cần cộng thời gian tiền xử lý \(P(n)\) với tổng thời gian truy vấn, chẳng hạn \(P(n)+O(q\log n+\sum_iK_i)\).

### Bài 6

Thuật toán có tổng thời gian \(O(n+K)\). Có thể kết luận worst-case delay giữa hai kết quả là \(O(1)\) không?

**Đáp án:** Không. Tổng thời gian không ngăn một khoảng xử lý dài trước kết quả đầu tiên hoặc giữa hai kết quả. Cần phân tích delay riêng.

### Bài 7

Một tập có \(N\) phần tử liên tiếp có thể được trả bằng mô tả khoảng \([1,N]\). Có bắt buộc ghi \(N\) phần tử không?

**Đáp án:** Không nếu hợp đồng chấp nhận biểu diễn ngầm. Nếu yêu cầu khai triển danh sách, chi phí xuất vẫn ít nhất \(\Omega(N)\) mục.

## 24. Kết luận

Chi phí theo số kết quả được xuất ra là một tham số quan trọng trong các bài toán truy vấn và liệt kê. Viết \(T(n,K)\) giúp phân biệt công việc tìm kiếm phụ thuộc đầu vào với công việc không thể tránh để xuất \(K\) kết quả. Một cận như \(O(n+K)\) có thể là tối ưu khi thuật toán phải kiểm tra toàn bộ đầu vào và ghi từng kết quả; trong bài toán có chỉ mục, phần tìm kiếm có thể nhỏ hơn, chẳng hạn \(O(\log n+K)\).

Số lượng kết quả chưa luôn phản ánh đầy đủ kích thước đầu ra: cần tính tổng bit/byte nếu mỗi mục có độ dài biến đổi. Cũng cần phân biệt đầu ra tường minh với mô tả nén, tổng thời gian với delay, preprocessing với query, và tổng work với elapsed time song song. Khi công bố cận, hãy nêu rõ \(n\), \(K\), kích thước mã hóa đầu ra, mô hình chi phí và các giai đoạn được tính để kết quả có thể kiểm tra và so sánh công bằng.
