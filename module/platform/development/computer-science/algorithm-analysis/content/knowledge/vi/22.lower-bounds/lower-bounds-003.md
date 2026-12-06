# Cận đọc dữ liệu và cận ghi kết quả

*Chương: Cận dưới*

Một thuật toán không thể xử lý thông tin mà nó chưa nhận được, và cũng không thể xuất một kết quả tường minh mà không dành thời gian để ghi kết quả đó. Vì vậy, kích thước dữ liệu đầu vào và kích thước đầu ra tạo ra những cận dưới cơ bản cho thời gian thực thi. Các cận này thường được gọi là **cận đọc dữ liệu** (input-reading lower bound) và **cận ghi kết quả** (output-writing lower bound).

Nếu đầu vào có \(N\) đơn vị dữ liệu độc lập cần được xem xét trong trường hợp xấu nhất, thuật toán phải đọc \(\Omega(N)\) đơn vị. Nếu kết quả cần xuất tường minh gồm \(K\) đơn vị, thuật toán phải thực hiện \(\Omega(K)\) thao tác xuất. Trong mô hình tính chi phí theo số đơn vị đọc và ghi, hai phần công việc này cho cận:

\[
T(N,K)=\Omega(N+K)
\]

khi cả việc đọc đủ \(N\) đơn vị và ghi đủ \(K\) đơn vị đều là bắt buộc. Cần chứng minh điều kiện “bắt buộc” cho bài toán cụ thể; không phải mọi thuật toán đều phải đọc toàn bộ đầu vào hoặc tạo đầu ra có kích thước tuyến tính.

Ví dụ, tính tổng chính xác của \(N\) số tùy ý cần xem xét mọi số, nhưng chỉ phải xuất một giá trị tổng. Ngược lại, lọc một mảng có thể phải đọc mọi phần tử và xuất \(K\) phần tử thỏa điều kiện. Nếu kết quả được biểu diễn bằng một mô tả nén hoặc một cấu trúc ngầm, cận ghi phải tính theo kích thước biểu diễn thực sự được yêu cầu.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Cận đọc và cận ghi giúp nhận ra phần chi phí không thể loại bỏ dù thuật toán đã tối ưu các phép tính bên trong.

## 1. Kích thước đầu vào và đầu ra

Trước khi phát biểu cận dưới, cần xác định rõ kích thước đang đo.

Gọi:

- \(N\): số bản ghi, phần tử hoặc mục dữ liệu đầu vào.
- \(L\): độ dài đầu vào tính bằng bit.
- \(W\): số bit trong một từ máy.
- \(K\): số mục đầu ra được xuất tường minh.
- \(B_{\text{out}}\): độ dài đầu ra tính bằng bit.

Các đại lượng này không nhất thiết bằng nhau. Một đầu vào có \(N\) số nguyên, mỗi số chiếm \(W\) bit, có độ dài mã hóa xấp xỉ \(NW\) bit. Một đầu ra gồm \(K\) chỉ số có thể cần \(K\lceil\log_2N\rceil\) bit nếu mỗi chỉ số được ghi bằng biểu diễn nhị phân cố định.

Trong mô hình bit, đọc một bit hoặc ghi một bit là một đơn vị cơ bản. Trong mô hình word-RAM, một lần đọc hoặc ghi một từ \(W\) bit thường được tính là \(O(1)\). Vì vậy:

\[
\text{đọc }L\text{ bit}\quad\Rightarrow\quad
\Omega(L)\text{ thao tác bit}
\]

và nếu mỗi lần truy cập đọc được \(W\) bit:

\[
\Omega\left(\left\lceil\frac LW\right\rceil\right)
\text{ lần đọc từ}.
\]

Khi báo cáo độ phức tạp, hãy nêu đơn vị đang dùng. Câu “cần đọc \(N\) dữ liệu” có thể có nghĩa là \(N\) bản ghi, \(N\) từ máy hoặc \(N\) bit; ba cách đo có thể khác nhau theo hệ số và thậm chí theo tham số đầu vào.

## 2. Cận đọc dữ liệu: trực giác

Giả sử kết quả đúng phụ thuộc vào mọi phần tử đầu vào. Nếu thuật toán bỏ qua một phần tử, có thể tồn tại hai đầu vào giống hệt nhau ở mọi vị trí đã đọc nhưng khác nhau tại vị trí bị bỏ qua, và hai đầu vào đó yêu cầu hai kết quả khác nhau.

Thuật toán không thể phân biệt hai đầu vào này vì quan sát của nó giống nhau. Do đó, nó không thể luôn trả lời đúng cho cả hai.

Đây là ý tưởng của chứng minh bằng **đối thủ (adversary)** hoặc **hai đầu vào không phân biệt được (indistinguishability)**:

1. Giả sử thuật toán chưa đọc một vị trí \(i\).
2. Giữ nguyên mọi dữ liệu thuật toán đã quan sát.
3. Xây dựng hai đầu vào hợp lệ chỉ khác nhau ở vị trí \(i\).
4. Chọn chúng sao cho đáp án đúng khác nhau.
5. Vì thuật toán có cùng lịch sử quan sát, nó phải đưa ra cùng kết quả trên cả hai.
6. Ít nhất một kết quả sẽ sai.

Nếu thuật toán phải luôn đúng, nó buộc phải đọc vị trí \(i\). Khi lập luận áp dụng cho mọi vị trí, ta thu được cận đọc tuyến tính.

## 3. Chứng minh cận đọc cho phép tính tổng

Cho đầu vào là \(N\) số nguyên tùy ý:

\[
A=(a_1,a_2,\ldots,a_N).
\]

Yêu cầu tính chính xác:

\[
S(A)=\sum_{i=1}^{N}a_i.
\]

Giả sử một thuật toán không đọc phần tử \(a_j\). Xét hai đầu vào:

\[
A=(a_1,\ldots,a_j,\ldots,a_N)
\]

và:

\[
A'=(a_1,\ldots,a_j+1,\ldots,a_N).
\]

Mọi phần tử mà thuật toán đã đọc đều giống nhau trên \(A\) và \(A'\). Vì \(a_j\) chưa được đọc, thuật toán có cùng lịch sử thực thi và phải trả cùng kết quả.

Nhưng:

\[
S(A')=S(A)+1.
\]

Hai đáp án khác nhau, nên thuật toán không thể đúng trên cả hai. Mâu thuẫn với yêu cầu tính tổng chính xác cho mọi đầu vào.

Vì lập luận đúng với mọi \(j\), thuật toán phải đọc cả \(N\) phần tử trong trường hợp xấu nhất:

\[
\boxed{T_{\text{read}}(N)=\Omega(N).}
\]

Đầu ra chỉ là một số tổng, nên cận ghi kết quả có thể là \(O(1)\) từ máy nếu tổng vừa một số từ; điều đó không làm giảm cận đọc \(\Omega(N)\).

## 4. Chứng minh cận đọc cho bài toán tìm giá trị lớn nhất

Cho \(N\) số tùy ý và yêu cầu tìm giá trị lớn nhất:

\[
\max(a_1,\ldots,a_N).
\]

Nếu thuật toán không đọc \(a_j\), đối thủ có thể đặt \(a_j\) lớn hơn mọi phần tử đã quan sát. Đầu vào mới có cùng lịch sử quan sát nhưng giá trị lớn nhất khác với đầu vào mà thuật toán đang giả định.

Do đó, trong trường hợp xấu nhất, thuật toán phải đọc tất cả \(N\) phần tử:

\[
T_{\text{read}}(N)=\Omega(N).
\]

Trong mô hình so sánh, còn có cận dưới mạnh hơn cho số phép so sánh. Mỗi phần tử không phải cực đại cần thua ít nhất một phép so sánh để bị loại khỏi khả năng là cực đại. Một phép so sánh chỉ có thể chứng minh một trong hai phần tử không phải cực đại. Vì vậy cần ít nhất:

\[
\boxed{N-1\text{ phép so sánh}.}
\]

Cận đọc và cận so sánh là hai lập luận khác nhau. Một thuật toán có thể đọc dữ liệu bằng một lần quét và dùng đúng \(N-1\) phép so sánh, đạt cả hai cận.

## 5. Cận đọc cho bài toán kiểm tra có phần tử thỏa điều kiện

Xét mảng gồm \(N\) phần tử và câu hỏi: có tồn tại phần tử thỏa predicate \(P(x)\) hay không?

Nếu mọi phần tử đều không thỏa điều kiện, một thuật toán chính xác phải kiểm tra hết các phần tử mới có thể kết luận không tồn tại.

Đối thủ có thể giữ các phần tử đã đọc ở trạng thái không thỏa điều kiện. Nếu thuật toán dừng trước khi đọc một vị trí, đối thủ đặt tại vị trí đó một phần tử thỏa điều kiện. Khi ấy đáp án thay đổi từ NO sang YES, nhưng thuật toán không thể phân biệt hai đầu vào.

Vì thế, trường hợp không có phần tử thỏa điều kiện có thể buộc:

\[
\Omega(N)\text{ lần đọc}.
\]

Nếu có phần tử thỏa điều kiện gần đầu mảng, tìm kiếm tuyến tính có thể dừng sớm. Điều đó cải thiện chi phí trên một số đầu vào, nhưng không thay đổi worst-case.

## 6. Cận đọc phụ thuộc vào thông tin của bài toán

Không phải cứ đầu vào có \(N\) phần tử thì mọi thuật toán đều phải đọc \(N\) phần tử.

Ví dụ:

- Nếu đầu vào được hứa là đã sắp xếp, tìm kiếm nhị phân chỉ cần \(O(\log N)\) lần truy cập phần tử.
- Nếu bài toán chỉ hỏi phần tử cuối cùng và vị trí cuối được biết, có thể chỉ cần đọc một phần tử.
- Nếu một chỉ mục đã được xây dựng trước, truy vấn có thể chỉ đọc chỉ mục và một số bản ghi liên quan.
- Nếu đầu vào có cấu trúc đặc biệt được bảo đảm, nhiều phần tử có thể suy ra từ những phần tử khác.

Do đó, cận đọc phải dựa trên **lớp đầu vào hợp lệ** và thông tin mà thuật toán được phép sử dụng. Chứng minh cho đầu vào tùy ý không tự động áp dụng cho đầu vào đã sắp xếp, đã lập chỉ mục hoặc thỏa một promise mạnh hơn.

## 7. Đầu vào có thể được truy cập ngẫu nhiên hoặc tuần tự

Mô hình truy cập ảnh hưởng cách diễn đạt cận:

**Truy cập tuần tự:** thuật toán đọc dữ liệu theo thứ tự. Nếu cần xem toàn bộ luồng, nó phải tiêu thụ \(N\) mục.

**Truy cập ngẫu nhiên:** thuật toán có thể yêu cầu một vị trí bất kỳ. Cận đọc có thể đếm số vị trí hoặc số từ được truy cập; không nhất thiết phải đọc theo thứ tự.

**Truy cập chỉ mục:** một cấu trúc phụ trợ có thể giúp xác định vùng cần đọc. Khi đó cần tính chi phí xây dựng và lưu chỉ mục, hoặc ghi rõ chỉ mục đã có sẵn.

Một cận \(\Omega(N)\) về số mục phải quan sát không nhất thiết có nghĩa là phải đọc tuần tự. Nó nói rằng trong trường hợp xấu nhất, số mục dữ liệu cần truy cập là tuyến tính.

## 8. Cận ghi kết quả

Giả sử đầu ra phải chứa tường minh \(K\) mục:

\[
Y=(y_1,y_2,\ldots,y_K).
\]

Nếu giao diện yêu cầu ghi từng mục ra một luồng hoặc một vùng nhớ đầu ra riêng, mỗi mục phải được xuất ít nhất một lần. Do đó:

\[
\boxed{T_{\text{write}}(K)=\Omega(K).}
\]

Nếu mỗi mục cần \(b\) bit để biểu diễn và đầu ra có tổng độ dài \(B_{\text{out}}\) bit, cận trong mô hình bit là:

\[
T_{\text{write}}=\Omega(B_{\text{out}}).
\]

Trong mô hình word-RAM, nếu mỗi mục chiếm một từ:

\[
T_{\text{write}}=\Omega(K)
\]

lần ghi từ.

Đây là cận từ kích thước biểu diễn. Nó không phụ thuộc thuật toán đã tìm được kết quả bằng cách nào; nếu phải xuất một danh sách tường minh, việc ghi danh sách vẫn cần thời gian tỷ lệ với độ dài của nó.

## 9. Ví dụ: sao chép một dãy đầu ra

Cho một dãy gồm \(K\) phần tử cần được gửi đến một tệp hoặc một luồng đầu ra. Nếu mỗi phần tử được mã hóa thành một từ máy, thuật toán phải ghi ít nhất \(K\) từ:

\[
T_{\text{write}}(K)=\Omega(K).
\]

Ngay cả khi dãy đã có sẵn trong bộ nhớ và không cần tính toán thêm, việc truyền hoặc ghi toàn bộ dãy vẫn có chi phí tuyến tính theo số phần tử.

Nếu mỗi phần tử là một chuỗi có độ dài khác nhau, đếm số phần tử chưa đủ. Gọi tổng số ký tự hoặc byte phải xuất là \(B_{\text{out}}\); cận ghi phải tính theo \(B_{\text{out}}\).

## 10. Đầu ra tường minh và đầu ra ngầm

Cận ghi phụ thuộc giao diện đầu ra.

**Đầu ra tường minh:** thuật toán phải liệt kê tất cả phần tử, chỉ số hoặc cạnh. Cận ghi tỷ lệ với số mục hoặc số bit được xuất.

**Đầu ra ngầm (implicit output):** thuật toán được phép trả về một cấu trúc mô tả kết quả mà không khai triển toàn bộ. Khi đó, cận ghi áp dụng cho kích thước mô tả, không phải kích thước của kết quả nếu khai triển.

Ví dụ, tập tất cả số nguyên từ 1 đến \(N\) có thể được mô tả bằng cặp khoảng \([1,N]\), chỉ cần \(O(\log N)\) bit cho hai đầu mút thay vì xuất \(N\) số. Nhưng nếu người nhận yêu cầu danh sách đầy đủ, việc khai triển vẫn tốn \(\Omega(N)\) mục ghi.

Tương tự, một cây có thể được biểu diễn bằng con trỏ đến cấu trúc đã tồn tại, bằng một DAG chia sẻ nút hoặc bằng danh sách đầy đủ các nút. Cận ghi khác nhau tùy biểu diễn và hợp đồng đầu ra.

## 11. Đầu ra có thể ngắn hơn dữ liệu được xử lý

Một đầu vào lớn có thể tạo ra một đầu ra rất nhỏ:

- Tính tổng \(N\) số: đọc \(N\) số, xuất một số.
- Tìm giá trị lớn nhất: đọc \(N\) số, xuất một giá trị.
- Kiểm tra mảng có tăng dần không: đọc các phần tử cần thiết, xuất một bit YES/NO.
- Đếm số phần tử thỏa điều kiện: đọc \(N\) phần tử, xuất một số đếm.

Trong các bài toán này, cận đọc có thể là \(\Omega(N)\) trong khi cận ghi chỉ là \(O(1)\) từ máy hoặc \(O(\log N)\) bit cho một số đếm.

Không được suy ra rằng cận đọc và cận ghi luôn cùng bậc.

## 12. Ví dụ: lọc phần tử theo điều kiện

Cho mảng \(A\) có \(N\) phần tử. Yêu cầu xuất mọi phần tử thỏa \(P(x)\), giữ nguyên thứ tự. Gọi \(K\) là số phần tử thỏa điều kiện.

Trong trường hợp xấu nhất, thuật toán phải kiểm tra tất cả phần tử để xác định phần tử nào được giữ lại:

\[
T_{\text{read}}(N)=\Omega(N).
\]

Đầu ra tường minh có \(K\) phần tử, nên:

\[
T_{\text{write}}(K)=\Omega(K).
\]

Vì vậy:

\[
\boxed{T(N,K)=\Omega(N+K)}
\]

trong mô hình đếm riêng các lần đọc và ghi. Một thuật toán quét mảng, kiểm tra từng phần tử rồi ghi phần tử thỏa điều kiện có thể chạy trong \(O(N+K)\), nên đạt cận dưới này.

Nếu đầu ra được ghi đè lên chính mảng đầu vào, mô hình ghi có thể khác. Cần phân biệt số phần tử được xuất ra luồng riêng với số ô thực sự thay đổi trong bộ nhớ.

## 13. Ví dụ: trộn hai dãy đã sắp xếp

Cho hai dãy đã sắp xếp có độ dài \(N\) và \(M\). Yêu cầu xuất dãy hợp nhất đã sắp xếp gồm \(N+M\) phần tử.

Nếu đầu ra tường minh, ta phải xuất đủ:

\[
K=N+M
\]

phần tử, nên cận ghi:

\[
\Omega(N+M).
\]

Trong trường hợp tổng quát, mỗi phần tử đầu vào có thể ảnh hưởng đến thứ tự hoặc nội dung đầu ra, nên thuật toán hợp nhất phải đọc tất cả phần tử:

\[
\Omega(N+M)
\]

lần đọc.

Thuật toán merge chuẩn dùng hai con trỏ, mỗi bước lấy phần tử nhỏ hơn tiếp theo, đọc mỗi phần tử một lần và ghi mỗi phần tử một lần. Tổng thời gian:

\[
O(N+M),
\]

đạt cận dưới đọc/ghi.

## 14. Kết hợp cận đọc và cận ghi

Giả sử bài toán có các tính chất:

1. Trong trường hợp xấu nhất, mọi \(N\) mục đầu vào đều phải được quan sát.
2. Kết quả phải xuất tường minh \(K\) mục.
3. Mỗi lần đọc hoặc ghi một mục tốn ít nhất một đơn vị trong mô hình đang xét.

Khi đó số thao tác đọc ít nhất \(N\), số thao tác ghi ít nhất \(K\). Nếu mô hình tính tổng số thao tác đọc và ghi:

\[
\boxed{T(N,K)=\Omega(N+K).}
\]

Nếu hệ thống có thể đọc và ghi đồng thời bằng các tài nguyên song song độc lập, cận thời gian thực có thể là:

\[
T_{\text{elapsed}}\ge
\Omega(\max\{N,K\})
\]

thay vì cộng hai lượng công việc. Vì vậy, phải phân biệt **tổng work** với **thời gian elapsed** trong mô hình song song.

Trong mô hình I/O tuần tự, đọc và ghi dùng cùng một luồng hoặc cùng một thiết bị, tổng số khối truyền thường cộng được. Trong mô hình có pipeline hoặc thiết bị riêng, thời gian có thể bị chặn bởi thành phần lớn nhất, cộng thêm độ trễ khởi động và đồng bộ.

## 15. Cận dưới trong mô hình bit và word-RAM

Giả sử đầu vào có \(L\) bit và đầu ra có \(B_{\text{out}}\) bit.

Trong mô hình bit, nếu mọi bit đầu vào đều cần thiết và mọi bit đầu ra phải được tạo:

\[
T(L,B_{\text{out}})
=\Omega(L+B_{\text{out}}).
\]

Trong word-RAM với từ \(W\) bit:

\[
T(L,B_{\text{out}})
=\Omega\left(
\left\lceil\frac LW\right\rceil+
\left\lceil\frac{B_{\text{out}}}{W}\right\rceil
\right)
\]

lần truy cập từ, nếu các lần đọc/ghi được tính theo từ và dữ liệu được căn chỉnh phù hợp. Nếu một thao tác phải xử lý số nguyên dài hơn một từ, chi phí phép toán số học cũng cần được tính theo số từ hoặc số bit.

Một thuật toán có thể có \(O(N)\) phép toán word-RAM nhưng không có thời gian bit \(O(N)\) nếu các số có độ dài bit tăng theo \(N\). Cận đọc/ghi là một phần của phân tích độ phức tạp số học.

## 16. Cận I/O trong mô hình bộ nhớ ngoài

Với dữ liệu lớn hơn bộ nhớ chính, ta thường dùng mô hình I/O:

- \(M\): dung lượng bộ nhớ trong, tính theo số phần tử hoặc từ.
- \(B\): số phần tử trong một khối I/O.
- \(N\): số phần tử đầu vào.
- \(K\): số phần tử đầu ra tường minh.

Một lần đọc hoặc ghi một khối có chi phí một lần chuyển khối. Nếu cần đọc toàn bộ đầu vào tuần tự, số lần đọc khối ít nhất xấp xỉ:

\[
\Omega\left(\left\lceil\frac NB\right\rceil\right).
\]

Nếu phải xuất \(K\) phần tử tường minh:

\[
\Omega\left(\left\lceil\frac KB\right\rceil\right)
\]

lần ghi khối.

Khi đọc và ghi đều bắt buộc trên cùng một thiết bị I/O tuần tự, tổng số chuyển khối có cận:

\[
\Omega\left(
\left\lceil\frac NB\right\rceil+
\left\lceil\frac KB\right\rceil
\right).
\]

Đây là cận truyền dữ liệu. Một thuật toán còn có thể cần thêm I/O để phân vùng, trộn hoặc truy cập ngẫu nhiên.

## 17. Đầu vào đã nén và chi phí giải nén

Nếu đầu vào được nén, cần phân biệt:

- \(L_c\): độ dài biểu diễn nén.
- \(L_u\): độ dài sau giải nén.

Đọc toàn bộ tệp nén cần \(\Omega(L_c)\) bit I/O. Nếu thuật toán phải xem nội dung đã giải nén và bộ giải nén phải tạo toàn bộ dữ liệu, chi phí xử lý có thể phụ thuộc \(L_u\).

Không được tự động khẳng định phải đọc \(L_u\) bit từ thiết bị, vì dữ liệu đó không nằm trong tệp nén. Cận I/O vật lý áp dụng cho \(L_c\), còn cận tính toán hoặc bộ nhớ có thể phụ thuộc lượng dữ liệu giải nén.

Một thuật toán có thể xử lý trực tiếp biểu diễn nén mà không khai triển toàn bộ. Khi đó cận cần dựa trên thông tin thực sự được đọc và công việc cần thiết để giải bài toán trên biểu diễn đó.

## 18. Tiền xử lý, chỉ mục và nhiều truy vấn

Một cận đọc cho một truy vấn có thể giảm nếu dữ liệu đã được tiền xử lý.

Giả sử xây dựng chỉ mục \(I\) từ dữ liệu \(D\):

- Chi phí tiền xử lý: \(P(N)\).
- Kích thước chỉ mục: \(S_I(N)\).
- Chi phí mỗi truy vấn: \(Q(N)\).
- Số truy vấn: \(q\).

Tổng chi phí vòng đời:

\[
T_{\text{total}}=P(N)+qQ(N).
\]

Nếu chỉ mục đã có sẵn và chi phí xây dựng do một giai đoạn khác trả, truy vấn hiện tại không cần đọc toàn bộ \(N\) phần tử gốc. Nhưng nếu tính toàn bộ hệ thống, phải tính cả tiền xử lý và lưu trữ chỉ mục.

Khi \(q\) lớn, chi phí tiền xử lý có thể được phân bổ trên nhiều truy vấn. Đây là một đánh đổi giữa chi phí xây dựng chỉ mục, bộ nhớ và thời gian truy vấn.

## 19. Cận đọc trong thuật toán ngẫu nhiên

Ngẫu nhiên không tự động loại bỏ cận đọc.

Nếu thuật toán phải trả lời chính xác cho mọi đầu vào và mọi kết quả ngẫu nhiên, lập luận hai đầu vào không phân biệt được vẫn áp dụng cho từng chuỗi lựa chọn ngẫu nhiên.

Với thuật toán ngẫu nhiên có xác suất sai bị chặn, cận đọc có thể cần một lập luận xác suất. Ví dụ, xét bài toán OR của \(N\) bit:

\[
OR(x)=x_1\lor x_2\lor\cdots\lor x_N.
\]

Để phân biệt đầu vào toàn số 0 với đầu vào có đúng một bit 1 ở vị trí bất kỳ, thuật toán lấy mẫu \(q\) vị trí đều không hoàn lại chỉ phát hiện bit 1 với xác suất \(q/N\). Muốn xác suất phát hiện ít nhất \(2/3\), cần:

\[
\frac qN\ge\frac23
\quad\Rightarrow\quad
q\ge\frac{2N}{3}.
\]

Ví dụ này cho thấy ngay cả phép lấy mẫu ngẫu nhiên cũng cần đọc tuyến tính số vị trí để bảo đảm xác suất thành công hằng số trên đầu vào có một bit 1 ở vị trí không biết trước. Với mô hình thuật toán ngẫu nhiên tổng quát, cần phát biểu chính xác phân phối đầu vào và mức lỗi để chứng minh cận.

## 20. Cận đọc và đầu ra khi có thể dừng sớm

Một số thuật toán có thể dừng sớm khi tìm được bằng chứng:

- Tìm một phần tử thỏa điều kiện có thể dừng khi gặp phần tử đầu tiên.
- Kiểm tra một mệnh đề tồn tại có thể dừng khi tìm được chứng cứ YES.
- Kiểm tra một mệnh đề phổ quát có thể dừng khi tìm được phản ví dụ.

Nhưng nhánh không có chứng cứ sớm thường phải kiểm tra toàn bộ dữ liệu. Do đó cần phân biệt:

- Best-case: số mục phải đọc trên đầu vào thuận lợi.
- Average-case: số mục đọc kỳ vọng theo phân phối đầu vào.
- Worst-case: số mục đọc lớn nhất trên mọi đầu vào hợp lệ.

Một cận dưới worst-case \(\Omega(N)\) không nói rằng mọi lần chạy đều đọc đủ \(N\) mục. Nó nói tồn tại đầu vào buộc thuật toán phải làm ít nhất lượng công việc đó.

## 21. Cận ghi khi kết quả được cập nhật tại chỗ

Nếu thuật toán sửa trực tiếp mảng đầu vào, “ghi kết quả” có thể không tương đương với xuất \(K\) phần tử ra một luồng riêng.

Ví dụ:

- Nếu mảng đã được sắp xếp, thuật toán có thể không cần thay đổi ô nào.
- Nếu mảng cần đảo ngược, nhiều ô phải được hoán đổi hoặc ghi lại.
- Nếu kết quả chỉ là một chỉ số, có thể chỉ cần ghi một từ.
- Nếu API trả về một iterator hoặc view, nó có thể mô tả dãy mà không sao chép mọi phần tử.

Hợp đồng đầu ra quyết định cận ghi. Nếu người dùng yêu cầu một bản sao tường minh độc lập, phải tạo đủ nội dung. Nếu người dùng chấp nhận view tham chiếu đến dữ liệu gốc, chi phí tạo view có thể nhỏ hơn nhưng dữ liệu gốc phải còn hợp lệ trong suốt thời gian sử dụng.

## 22. Phức tạp đầu ra (output-sensitive complexity)

Một thuật toán có thể được phân tích theo cả kích thước đầu vào và kích thước đầu ra:

\[
T(N,K).
\]

Một cận thường gặp là:

\[
T(N,K)=O(N+K).
\]

Ở đây \(N\) là lượng dữ liệu phải kiểm tra và \(K\) là lượng kết quả phải xuất. Cận dưới tương ứng có thể là:

\[
T(N,K)=\Omega(N+K)
\]

nếu bài toán buộc phải đọc mọi mục và xuất mọi kết quả tường minh.

Ví dụ:

| Bài toán | Công việc đọc | Kích thước đầu ra |
|---|---:|---:|
| Tính tổng mảng | \(N\) số | 1 số |
| Lọc phần tử | \(N\) phần tử | \(K\) phần tử |
| Trộn hai dãy | \(N+M\) phần tử | \(N+M\) phần tử |
| Liệt kê mọi cạnh | Có thể phải đọc toàn bộ biểu diễn đồ thị | \(K=E\) cạnh |
| Tìm một vị trí | Tùy đầu vào, worst-case \(N\) | 1 chỉ số hoặc trạng thái không tìm thấy |

Phân tích output-sensitive tránh che khuất chi phí không thể tránh khi kết quả rất lớn.

## 23. Cách chứng minh cận đọc và cận ghi

### 23.1. Chứng minh cận đọc

1. Chọn một vị trí hoặc mục đầu vào chưa được đọc.
2. Giữ nguyên mọi phần đã quan sát.
3. Tạo hai đầu vào hợp lệ khác nhau ở phần chưa đọc.
4. Chứng minh đáp án đúng của hai đầu vào khác nhau.
5. Suy ra thuật toán phải đọc vị trí đó để phân biệt.
6. Đếm số vị trí cần đọc trong trường hợp xấu nhất.

Với bài toán có cấu trúc hoặc đầu vào ngẫu nhiên, cần điều chỉnh lập luận theo promise, phân phối và xác suất lỗi.

### 23.2. Chứng minh cận ghi

1. Xác định hợp đồng đầu ra: danh sách tường minh, luồng byte, cấu trúc ngầm hay view.
2. Đếm số mục hoặc số bit bắt buộc phải xuất.
3. Chứng minh mỗi mục/bit phải được ghi hoặc truyền ít nhất một lần.
4. Suy ra số thao tác ghi tối thiểu.

Nếu đầu ra được nén, phải dùng kích thước mã hóa hoặc kích thước mô tả thay cho kích thước khai triển.

## 24. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Cho rằng đầu vào có \(N\) mục thì luôn phải đọc hết | Có thể có promise, chỉ mục hoặc câu hỏi chỉ phụ thuộc một phần | Chứng minh mỗi mục có thể ảnh hưởng đáp án |
| Dùng cận đọc cho đầu vào tùy ý lên đầu vào đã sắp xếp | Promise làm thay đổi tập đầu vào hợp lệ | Nêu rõ lớp đầu vào |
| Nhầm số phép so sánh với số lần đọc | Một thuật toán có thể đọc một mục nhiều lần hoặc đọc không so sánh | Định nghĩa đơn vị công việc |
| Quên cận ghi khi đầu ra lớn | Bỏ qua chi phí không thể tránh của việc xuất kết quả | Tính kích thước đầu ra tường minh |
| Áp dụng \(\Omega(K)\) cho đầu ra nén | Biểu diễn nén có thể ngắn hơn nhiều | Dùng số bit của biểu diễn được yêu cầu |
| Cộng cận đọc và ghi thành cận thời gian trong mọi mô hình song song | Đọc/ghi có thể chồng lấp trên tài nguyên riêng | Phân biệt work với elapsed time |
| Bỏ chi phí tiền xử lý khi dùng chỉ mục | Cận truy vấn không phản ánh tổng vòng đời | Báo riêng preprocessing và query |
| Coi dữ liệu giải nén là số byte phải đọc từ đĩa | Thiết bị chỉ truyền biểu diễn nén | Tách cận I/O và cận giải nén |
| Khẳng định mọi thuật toán ngẫu nhiên vẫn phải đọc toàn bộ | Một số bảo đảm cho phép xác suất lỗi hoặc lấy mẫu | Nêu mức lỗi và mô hình phân phối |

## 25. Quy trình đánh giá một cận đọc/ghi

Khi phân tích một bài toán:

1. **Xác định biểu diễn đầu vào.** Đếm phần tử, bản ghi, từ hoặc bit.
2. **Xác định biểu diễn đầu ra.** Danh sách đầy đủ, byte stream, mô tả nén hay view.
3. **Nêu lớp đầu vào hợp lệ.** Có promise về thứ tự, miền giá trị, tính thưa hoặc dữ liệu tiền xử lý không?
4. **Xác định thông tin cần thiết.** Kết quả có thể thay đổi khi một mục đầu vào thay đổi không?
5. **Dùng đối thủ.** Tạo hai đầu vào không phân biệt được nếu thuật toán bỏ qua một mục.
6. **Đếm thao tác đọc.** Phân biệt truy cập ngẫu nhiên, quét tuần tự và đọc theo khối.
7. **Đếm đầu ra bắt buộc.** Tính số mục và số bit phải xuất.
8. **Chọn mô hình chi phí.** Bit, word-RAM, I/O, streaming hay parallel.
9. **Kết hợp cận.** Chỉ cộng đọc và ghi khi mô hình tổng công việc cho phép; nếu đo elapsed song song, xem xét khả năng chồng lấp.
10. **Tách tiền xử lý.** Nếu có index hoặc cache, báo chi phí xây dựng và truy vấn.
11. **Nêu độ phức tạp output-sensitive.** Giữ tham số \(K\) nếu đầu ra thay đổi theo đầu vào.
12. **So sánh với thuật toán cụ thể.** Nếu thuật toán đạt cận dưới, phần tối ưu còn lại có thể nằm ở hằng số, bộ nhớ hoặc I/O.

## 26. Bài tập tự kiểm tra

### Bài 1

Một thuật toán tính tổng chính xác của \(N\) số tùy ý. Vì sao nó cần đọc \(\Omega(N)\) số trong trường hợp xấu nhất?

**Đáp án:** Nếu bỏ qua một vị trí, có thể thay đổi giá trị tại vị trí đó mà không làm thay đổi lịch sử quan sát nhưng làm thay đổi tổng. Thuật toán không thể luôn trả lời đúng cho cả hai đầu vào.

### Bài 2

Một thuật toán phải xuất tường minh \(K\) số nguyên, mỗi số chiếm một từ. Cận ghi tối thiểu trong word-RAM là bao nhiêu?

**Đáp án:** \(\Omega(K)\) lần ghi từ.

### Bài 3

Một phép lọc đọc \(N\) phần tử và xuất \(K\) phần tử thỏa điều kiện. Cận dưới đọc/ghi là gì nếu mọi phần tử đều có thể ảnh hưởng và đầu ra tường minh?

**Đáp án:** \(\Omega(N+K)\) thao tác đọc và ghi trong mô hình tính tổng work tuần tự.

### Bài 4

Tính tổng mảng có đầu ra chỉ là một số. Có thể kết luận cận ghi là \(\Omega(N)\) không?

**Đáp án:** Không. Đầu ra chỉ cần một số; cận đọc là \(\Omega(N)\), còn cận ghi có thể là \(O(1)\) từ máy.

### Bài 5

Một đầu vào có \(L\) bit, từ máy có \(W\) bit. Nếu phải đọc toàn bộ đầu vào, cần ít nhất bao nhiêu lần đọc từ?

**Đáp án:** \(\Omega(\lceil L/W\rceil)\) lần đọc từ.

### Bài 6

Một thuật toán truy vấn dùng chỉ mục có sẵn và chỉ đọc \(O(\log N)\) mục. Điều này có mâu thuẫn với cận đọc \(\Omega(N)\) cho tìm kiếm trên mảng không sắp xếp không?

**Đáp án:** Không. Cận \(\Omega(N)\) áp dụng cho mảng không sắp xếp không có chỉ mục phụ trợ. Khi có chỉ mục, chi phí tiền xử lý và lưu chỉ mục thuộc một mô hình khác và cần được tính riêng nếu đánh giá toàn bộ vòng đời.

### Bài 7

Đầu ra là tập \(\{1,2,\ldots,N\}\). Nếu API cho phép trả về mô tả khoảng \([1,N]\), có bắt buộc ghi \(N\) số không?

**Đáp án:** Không. Chỉ cần ghi mô tả khoảng có kích thước \(O(\log N)\) bit. Nếu người nhận yêu cầu khai triển danh sách, bước khai triển vẫn cần \(\Omega(N)\) mục ghi.

## 27. Kết luận

Cận đọc dữ liệu xuất phát từ việc thuật toán phải quan sát đủ thông tin để phân biệt những đầu vào có đáp án khác nhau. Cận ghi kết quả xuất phát từ kích thước biểu diễn đầu ra mà hợp đồng yêu cầu. Nếu mọi mục đầu vào đều có thể ảnh hưởng đáp án và kết quả phải xuất tường minh \(K\) mục, tổng công việc đọc/ghi có cận dưới \(\Omega(N+K)\) trong mô hình tuần tự phù hợp.

Các cận này phụ thuộc vào lớp đầu vào, cách biểu diễn, đơn vị chi phí và giao diện đầu ra. Promise, chỉ mục, tiền xử lý, dữ liệu nén, đầu ra ngầm và khả năng chồng lấp I/O có thể thay đổi cận cần dùng. Khi chứng minh, hãy xác định rõ thông tin nào bắt buộc phải đọc, nội dung nào bắt buộc phải ghi và mô hình nào đang đếm; sau đó dùng lập luận đối thủ cho cận đọc và kích thước biểu diễn cho cận ghi.
