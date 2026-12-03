# Lập báo cáo gồm giả định, tính đúng, chi phí, bảo đảm và giới hạn

Một báo cáo phân tích thuật toán tốt phải giúp người đọc trả lời được năm câu hỏi: bài toán chính xác là gì, thuật toán có luôn trả lời đúng không, nó tiêu tốn tài nguyên thế nào, bảo đảm được chứng minh dưới giả định nào, và kết luận còn giới hạn ở đâu. Chỉ nêu một dòng như \(O(n\log n)\) là chưa đủ: người đọc chưa biết \(n\) đo gì, mô hình máy nào được dùng, bộ nhớ có tính đầu vào hay không, và kết quả là worst-case, kỳ vọng hay số đo thực nghiệm.

Bài thực hành này tổng hợp các kỹ năng phân tích tính đúng đắn, thời gian, bộ nhớ, độ phức tạp bit, xác suất, cận dưới, xử lý song song, I/O và benchmark. Mục tiêu là tạo một báo cáo có thể kiểm tra lại: mọi kết luận đều gắn với định nghĩa, phép đếm, chứng minh, dữ liệu hoặc giả định cụ thể.

## 1. Cấu trúc của một báo cáo phân tích thuật toán

Một báo cáo đầy đủ thường có các phần:

1. **Tóm tắt:** bài toán, phương án được phân tích và kết quả chính.
2. **Đặc tả:** đầu vào, đầu ra, ràng buộc, điều kiện hợp lệ và tiêu chí thành công.
3. **Mô hình và giả định:** kích thước đầu vào, cách mã hóa, mô hình tính toán, phân phối dữ liệu và giới hạn tài nguyên.
4. **Thuật toán:** mô tả ý tưởng, giả mã, cấu trúc dữ liệu và các bước chính.
5. **Tính đúng đắn:** lập luận hoặc chứng minh thuật toán luôn thỏa đặc tả.
6. **Mô hình chi phí:** xác định phép toán, bộ nhớ, I/O, truyền dữ liệu và đơn vị đo.
7. **Phân tích lý thuyết:** cận thời gian, không gian, xác suất, khấu hao và cận dưới nếu có.
8. **Đánh giá thực nghiệm:** workload, môi trường, cách đo, số lần lặp và thống kê.
9. **Bảo đảm và giới hạn:** điều gì đã chứng minh, điều gì chỉ quan sát, và điều kiện không được bao phủ.
10. **Kết luận và khuyến nghị:** phương án phù hợp với tải và ngân sách cụ thể.

Không phải báo cáo nào cũng cần mọi mục ở độ sâu như nhau. Tuy nhiên, nếu bỏ một phần, cần giải thích vì sao phần đó không liên quan hoặc không nằm trong phạm vi.

## 2. Bước đầu tiên: viết đặc tả bài toán

Trước khi phân tích thuật toán, hãy mô tả chính xác bài toán.

### Đầu vào

Ghi rõ:

- Kiểu dữ liệu và miền giá trị.
- Kích thước đầu vào và các tham số phụ.
- Đầu vào có thể rỗng, trùng lặp, âm, rất lớn hoặc đến theo luồng không?
- Dữ liệu có được sắp xếp hoặc có cấu trúc đặc biệt không?
- Có bảo đảm nào về tính hợp lệ không?

### Đầu ra

Ghi rõ:

- Cấu trúc và kiểu dữ liệu kết quả.
- Kết quả có cần duy nhất không?
- Có yêu cầu ổn định hoặc giữ thứ tự ban đầu không?
- Có được phép trả lời gần đúng không?
- Nếu không tồn tại lời giải, thuật toán phải báo gì?

### Tiêu chí đúng

Nêu điều kiện mà mọi kết quả hợp lệ phải thỏa. Với bài toán tối ưu, cần định nghĩa tập lời giải khả thi và hàm mục tiêu. Với bài toán số, cần nêu sai số cho phép. Với thuật toán trực tuyến, cần xác định thông tin nào được phép biết tại thời điểm ra quyết định.

Một đặc tả mơ hồ sẽ làm mọi phân tích phía sau thiếu nền tảng. Hai thuật toán chỉ được so sánh công bằng khi chúng đáp ứng cùng hợp đồng đầu ra.

## 3. Xác định tham số và cách đo kích thước đầu vào

Không phải lúc nào kích thước đầu vào cũng chỉ là \(n\). Có thể cần nhiều tham số:

| Ký hiệu | Ý nghĩa ví dụ |
|---|---|
| \(n\) | Số phần tử hoặc số đỉnh |
| \(m\) | Số cạnh, số truy vấn hoặc số ràng buộc |
| \(q\) | Số truy vấn trong một giai đoạn |
| \(u\) | Số cập nhật |
| \(p\) | Số bit độ chính xác hoặc số worker, tùy ngữ cảnh |
| \(b\) | Số bit cần biểu diễn một khóa hoặc một giá trị |
| \(M\) | Dung lượng bộ nhớ trong |
| \(B\) | Kích thước khối I/O |

Phải định nghĩa mỗi ký hiệu ngay lần đầu xuất hiện. Tránh dùng cùng một chữ cho hai đại lượng khác nhau trong cùng báo cáo.

### Kích thước theo phần tử và kích thước theo bit

Trong mô hình đếm phép toán, một mảng có \(n\) phần tử có kích thước \(n\). Trong mô hình bit, nếu mỗi phần tử là một số nguyên \(b\)-bit, riêng dữ liệu có thể chiếm \(\Theta(nb)\) bit.

Nếu khóa có độ dài thay đổi, chi phí so sánh cũng có thể phụ thuộc số bit. Khi đó, viết \(O(n\log n)\) phép so sánh chưa mô tả đầy đủ thời gian bit.

## 4. Ghi rõ mô hình tính toán

Mô hình tính toán xác định thao tác nào được xem là một bước và tài nguyên nào được tính.

| Mô hình | Đơn vị hoặc giả định chính | Khi phù hợp |
|---|---|---|
| RAM hoặc word-RAM | Phép toán trên từ máy có kích thước cố định | Phân tích thuật toán thông dụng |
| Comparison model | So sánh khóa là thao tác thông tin chính | Sắp xếp và tìm thứ tự |
| Bit complexity | Chi phí phụ thuộc độ dài bit toán hạng | Số học chính xác, số lớn |
| Streaming | Dữ liệu đến theo luồng, bộ nhớ làm việc giới hạn | Xử lý dữ liệu lớn hoặc luồng |
| External-memory/I/O | Đếm số lần truyền khối giữa RAM và lưu trữ ngoài | Cơ sở dữ liệu, sắp xếp ngoài |
| Parallel model | Công việc, span, số worker và truyền thông | Thuật toán song song |

Một cận đúng trong mô hình này không tự động đúng trong mô hình khác. Ví dụ, cận \(\Omega(n\log n)\) cho sắp xếp so sánh không áp dụng trực tiếp cho Counting Sort trên miền khóa nguyên nhỏ.

## 5. Phân tích tính đúng đắn

Phân tích thời gian chỉ có ý nghĩa khi thuật toán thực sự giải bài toán. Tùy cấu trúc, có thể dùng:

- **Bất biến vòng lặp:** điều kiện đúng trước và sau mỗi vòng.
- **Quy nạp:** chứng minh kết quả trên kích thước nhỏ hơn rồi suy ra kích thước lớn.
- **Quy nạp cấu trúc:** phù hợp với cây, danh sách hoặc đồ thị đệ quy.
- **Lập luận trao đổi:** thay một phần lời giải tối ưu bằng lựa chọn của thuật toán mà không làm xấu mục tiêu.
- **Bất biến trạng thái:** phù hợp với thuật toán trực tuyến hoặc cấu trúc dữ liệu động.

Một chứng minh vòng lặp thường có ba phần:

1. **Khởi tạo:** bất biến đúng trước lần lặp đầu tiên.
2. **Duy trì:** nếu bất biến đúng trước một vòng, nó vẫn đúng sau vòng đó.
3. **Kết thúc:** khi vòng lặp dừng, bất biến cùng điều kiện dừng suy ra kết quả thỏa đặc tả.

Ngoài ra, cần chứng minh thuật toán kết thúc. Một bất biến đúng không đủ nếu vòng lặp có thể chạy vô hạn.

### Tính đúng của thuật toán đệ quy

Với thuật toán đệ quy, cần xác định:

- Trường hợp cơ sở.
- Bài toán con có kích thước nhỏ hơn.
- Vì sao lời giải bài toán con đủ để tạo lời giải bài toán hiện tại.
- Vì sao quá trình cuối cùng đạt trường hợp cơ sở.

Nếu có nhiều nhánh đệ quy, cần chứng minh mọi nhánh đều hợp lệ và mọi phần cần thiết của đầu vào đều được xử lý.

### Tính đúng của thuật toán ngẫu nhiên

Cần phân biệt:

- **Las Vegas:** luôn trả lời đúng, nhưng thời gian chạy là biến ngẫu nhiên.
- **Monte Carlo:** thời gian bị chặn theo thiết kế, nhưng có xác suất trả lời sai.

Với Monte Carlo, phải nêu xác suất sai và cách nó phụ thuộc \(n\), \(p\) hoặc số lần lặp. Không thể dùng kiểm thử vài seed để thay thế chứng minh xác suất sai.

## 6. Mô hình chi phí và cách đếm thao tác

Hãy chọn thao tác cơ bản phù hợp với câu hỏi:

- So sánh.
- Gán hoặc di chuyển phần tử.
- Phép cộng, nhân, chia.
- Truy cập mảng hoặc con trỏ.
- Cấp phát bộ nhớ.
- Đọc/ghi khối dữ liệu.
- Gửi thông điệp hoặc đồng bộ worker.

Nếu các thao tác có chi phí khác nhau, có thể dùng mô hình trọng số:

\[
T=\sum_i c_iN_i
\]

trong đó \(N_i\) là số lần thao tác loại \(i\), còn \(c_i\) là chi phí tương ứng.

Khi chứng minh cận tiệm cận, thường bỏ hằng số và số hạng bậc thấp. Khi dự đoán thời gian thực tế, các hằng số có thể quan trọng và cần đo hoặc ước lượng.

## 7. Phân tích thời gian theo nhiều trường hợp

Một báo cáo nên nêu rõ đang phân tích:

- **Worst-case:** chi phí lớn nhất trên mọi đầu vào hợp lệ có kích thước đã cho.
- **Best-case:** chi phí nhỏ nhất.
- **Average-case:** kỳ vọng theo một phân phối đầu vào xác định.
- **Expected time:** kỳ vọng theo ngẫu nhiên của thuật toán, đầu vào hoặc cả hai.
- **Amortized cost:** chi phí trung bình khấu hao trên một chuỗi thao tác, không cần giả định phân phối xác suất.

Không nên viết “thời gian trung bình \(O(n)\)” mà không nói trung bình theo phân phối nào hoặc theo chuỗi thao tác nào.

### Vòng lặp

Đếm số lần lặp và chi phí mỗi vòng. Với vòng lặp lồng nhau:

\[
\sum_{i=1}^{n}\sum_{j=1}^{i}1
=\frac{n(n+1)}2
=\Theta(n^2)
\]

Nếu số lần lặp phụ thuộc dữ liệu, cần phân tích điều kiện và trường hợp tạo số vòng lớn nhất.

### Đệ quy

Viết truy hồi, ví dụ:

\[
T(n)=aT(n/b)+f(n)
\]

Nêu rõ trường hợp cơ sở và số lời gọi đệ quy. Sau đó dùng cây đệ quy, thế lặp hoặc định lý phù hợp để giải.

### Ký pháp tiệm cận

- \(O(f(n))\): cận trên tiệm cận.
- \(\Omega(f(n))\): cận dưới tiệm cận.
- \(\Theta(f(n))\): cùng bậc tăng trưởng.
- \(o(f(n))\), \(\omega(f(n))\): quan hệ tăng trưởng nghiêm ngặt.

Không được diễn giải \(O(n\log n)\) thành thời gian chính xác bằng \(n\log n\).

## 8. Phân tích bộ nhớ

Tách rõ:

- Bộ nhớ đầu vào.
- Bộ nhớ đầu ra.
- Bộ nhớ phụ.
- Stack đệ quy.
- Cấu trúc dữ liệu và bảng chỉ mục.
- Bộ nhớ đỉnh (peak memory) trong quá trình chạy.

Ví dụ, một thuật toán dùng mảng phụ \(n\) phần tử có thể có \(O(n)\) bộ nhớ phụ. Nếu chỉ giữ vài biến và xử lý tại chỗ, có thể có \(O(1)\) bộ nhớ phụ, dù đầu vào vẫn chiếm \(O(n)\).

Trong mô hình bit, nếu giữ \(n\) số \(p\)-bit, bộ nhớ là \(O(np)\) bit. Không nên nhầm \(O(n)\) từ máy với \(O(n)\) bit.

## 9. Độ phức tạp bit và độ chính xác số học

Nếu thuật toán xử lý số lớn, cần theo dõi độ dài toán hạng. Gọi \(M(p)\) là chi phí nhân hai số \(p\)-bit:

- Cộng và so sánh số nguyên \(p\)-bit thường cần \(O(p)\) bit-time.
- Nhân phổ thông cần \(O(p^2)\).
- Thuật toán nhân nhanh có chi phí \(M(p)\) thấp hơn.

Một thuật toán dùng \(n\) phép nhân có thể cần \(O(nM(p))\) thời gian bit.

Với số dấu phẩy động, cần nêu độ chính xác làm việc, sai số tuyệt đối hoặc tương đối, và giả định làm tròn. Sai số có thể tích lũy; conditioning của bài toán và stability của thuật toán là hai vấn đề riêng.

Nếu kết quả là xấp xỉ, phải ghi rõ:

- Đại lượng chính xác cần tính.
- Đại lượng máy tính được.
- Cận sai số.
- Điều kiện không tràn hoặc hụt chuẩn.
- Số bit bảo vệ hoặc quy tắc tăng độ chính xác nếu có.

## 10. Cận dưới và mức độ tối ưu

Một thuật toán có cận trên tốt chưa đủ để kết luận nó tối ưu. Cần xem có cận dưới cho mọi thuật toán trong mô hình hay không.

Ví dụ, trong mô hình so sánh, sắp xếp \(n\) khóa phân biệt có \(n!\) thứ tự đầu vào cần phân biệt. Cây quyết định phải có ít nhất \(n!\) lá, nên chiều cao ít nhất:

\[
\log_2(n!)=\Omega(n\log n)
\]

Merge Sort có thời gian \(O(n\log n)\), vì vậy đạt tối ưu tiệm cận trong mô hình so sánh.

Khi báo cáo cận dưới, cần nêu:

- Mô hình tính toán.
- Điều kiện đầu vào.
- Worst-case hay average-case.
- Thuật toán tất định hay ngẫu nhiên.
- Cận là theo thời gian, bộ nhớ, I/O hay một đại lượng khác.

Không suy ra cận thời gian từ cận không gian nếu chưa có định lý liên hệ giữa hai đại lượng.

## 11. Xác suất, kỳ vọng và cận đuôi

Với thuật toán ngẫu nhiên, có thể báo cáo:

\[
\mathbb{E}[T(n)]
\]

nhưng cần nêu ngẫu nhiên đến từ đầu vào hay từ lựa chọn bên trong thuật toán.

Kỳ vọng không mô tả toàn bộ phân phối. Nếu ứng dụng quan tâm các lần chạy chậm, cần xem xác suất vượt ngưỡng:

\[
\Pr[T(n)>t]
\]

Các cận Markov, Chebyshev hoặc Chernoff có giả định khác nhau. Ví dụ, Markov yêu cầu biến không âm và kỳ vọng hữu hạn; Chernoff thường yêu cầu các biến độc lập hoặc điều kiện thay thế được nêu rõ.

Phân vị thực nghiệm như p95 hoặc p99 là thống kê từ mẫu đo. Không được gọi nó là bảo đảm lý thuyết nếu chưa có suy luận xác suất phù hợp.

## 12. Phân tích khấu hao và thuật toán trực tuyến

Nếu cấu trúc dữ liệu có một số thao tác đắt nhưng hiếm, dùng phân tích khấu hao để chặn tổng chi phí của chuỗi thao tác. Có thể dùng:

- Aggregate method.
- Accounting method.
- Potential method.

Phải chứng minh tổng chi phí của chuỗi thao tác hoặc dùng hàm thế năng hợp lệ; không chỉ lấy một benchmark rồi chia tổng thời gian cho số thao tác.

Với thuật toán trực tuyến, có thể so sánh chi phí với OPT biết trước toàn bộ chuỗi bằng competitive ratio. Cần định nghĩa rõ:

- Thuật toán biết tiền tố nào.
- OPT có cùng ràng buộc tài nguyên không.
- Chi phí được tính là gì.
- Đối thủ oblivious hay adaptive.
- Bảo đảm là worst-case hay kỳ vọng.

Amortized analysis và competitive analysis trả lời hai câu hỏi khác nhau và có thể cùng xuất hiện trong một báo cáo.

## 13. Song song hóa và chi phí truyền thông

Trong phân tích song song, nên báo cáo:

- **Work \(W\):** tổng công việc nếu cộng công việc của mọi worker.
- **Span \(D\):** độ dài đường phụ thuộc dài nhất.
- **Số worker \(P\).**
- **Thời gian song song \(T_P\).**
- **Chi phí truyền dữ liệu, đồng bộ và khởi tạo.**

Một cận dưới cơ bản:

\[
T_P\geq\max\left(\frac WP,D\right)
\]

Speedup:

\[
S_P=\frac{T_1}{T_P}
\]

Efficiency:

\[
E_P=\frac{S_P}{P}
\]

Speedup không nhất thiết tuyến tính theo \(P\). Phần tuần tự, tranh chấp bộ nhớ, đồng bộ và truyền dữ liệu có thể giới hạn hiệu năng.

## 14. Mô hình I/O và dữ liệu ngoài bộ nhớ

Nếu dữ liệu lớn hơn RAM, số phép toán CPU không còn đủ để mô tả chi phí. Trong mô hình external-memory, thường dùng:

- \(N\): số phần tử dữ liệu.
- \(M\): dung lượng bộ nhớ trong tính theo phần tử.
- \(B\): số phần tử truyền trong một khối.

Chi phí được đo bằng số lần đọc/ghi khối. Một thuật toán có thể thực hiện ít phép toán hơn nhưng truy cập đĩa ngẫu nhiên nhiều hơn và chậm hơn.

Trong báo cáo, tách:

- CPU time.
- Số khối đọc/ghi.
- Byte truyền.
- Thời gian chờ I/O.
- Bộ nhớ đệm và khả năng tái sử dụng dữ liệu.

## 15. Đánh giá thực nghiệm công bằng

Một benchmark có thể kiểm tra hoặc bổ sung mô hình lý thuyết, nhưng không thay thế chứng minh.

### Thiết kế so sánh

1. Hai phương án phải giải cùng bài toán và cùng hợp đồng đầu ra.
2. Dùng cùng instance hoặc workload tương đương.
3. Bao gồm dữ liệu phổ biến, bất lợi và biên.
4. Giữ cấu hình phần cứng, compiler, runtime và cờ tối ưu hóa nhất quán.
5. Tách hoặc tính nhất quán chi phí tiền xử lý.
6. Xác minh tính đúng trước khi so sánh tốc độ.
7. Warm-up nếu runtime cần; đo cold-start riêng nếu quan trọng.
8. Dùng đồng hồ đơn điệu và đồng bộ tác vụ bất đồng bộ.
9. Lặp lại nhiều lần và xen kẽ hoặc ngẫu nhiên thứ tự chạy.
10. Ghi seed cho thuật toán ngẫu nhiên.

### Thống kê cần báo cáo

- Mean và median.
- Độ lệch chuẩn hoặc thước đo phân tán robust.
- p95/p99 khi số mẫu đủ và mục tiêu cần phần đuôi.
- Khoảng tin cậy hoặc bất định.
- Peak memory, allocation, I/O và chất lượng kết quả nếu liên quan.

Không chỉ báo cáo best run. Không chọn workload sau khi đã xem kết quả. Không điền số liệu giả định vào bảng thực nghiệm.

## 16. Ví dụ báo cáo ngắn: Merge Sort và Heap Sort

Xét bài toán sắp xếp \(n\) số nguyên theo thứ tự tăng dần. Giả sử khóa phân biệt hoặc nếu có trùng thì hợp đồng chỉ yêu cầu thứ tự khóa tăng dần, không yêu cầu ổn định.

### Đặc tả

- Đầu vào: mảng \(A\) gồm \(n\) số nguyên.
- Đầu ra: hoán vị của \(A\), không giảm theo giá trị.
- Bất biến: mọi phần tử đầu vào xuất hiện đúng một lần trong đầu ra.
- Tính ổn định: không bắt buộc trong ví dụ này.

### Hai phương án

| Thuộc tính | Merge Sort | Heap Sort |
|---|---:|---:|
| Worst-case time | \(O(n\log n)\) | \(O(n\log n)\) |
| Bộ nhớ phụ | \(O(n)\) trong bản cài đặt chuẩn | \(O(1)\) với heap tại chỗ và sift-down lặp |
| Ổn định | Có thể ổn định | Không ổn định |
| Tính chất | Chia để trị và trộn | Xây heap và lấy phần tử cực trị |

Nếu hợp đồng yêu cầu ổn định, Heap Sort chuẩn không đáp ứng và không thể so sánh như hai phương án tương đương. Nếu ổn định không bắt buộc, cả hai đều là ứng viên.

### Tính đúng

Merge Sort chia mảng thành hai phần, sắp xếp đệ quy từng phần rồi trộn hai dãy đã sắp xếp. Tính đúng được chứng minh bằng quy nạp theo \(n\): trường hợp cơ sở có tối đa một phần tử; bước quy nạp dựa vào tính đúng của hai lời gọi con và thao tác trộn bảo toàn thứ tự cùng phần tử.

Heap Sort duy trì tính chất heap. Mỗi lần đưa phần tử cực trị về cuối vùng chưa sắp xếp, giảm kích thước heap và giữ vùng đã hoàn tất ở đúng vị trí. Khi heap còn một phần tử, toàn mảng đã được sắp xếp.

### Chi phí và cận dưới

Cả hai có thời gian worst-case \(O(n\log n)\). Cận dưới sắp xếp so sánh là \(\Omega(n\log n)\), nên cả hai đạt tối ưu tiệm cận về thời gian trong mô hình so sánh. Merge Sort dùng thêm \(O(n)\) bộ nhớ; Heap Sort có thể dùng \(O(1)\) bộ nhớ phụ.

### Kế hoạch đo

- Dùng cùng mảng đầu vào cho hai phương án.
- Thử mảng ngẫu nhiên, tăng dần, giảm dần, gần sắp xếp và nhiều phần tử trùng.
- Thử nhiều kích thước.
- Kiểm tra kết quả sau mỗi lần chạy.
- Đo thời gian, peak memory và số lần cấp phát.
- Lặp lại, xen kẽ thứ tự chạy và báo cáo median cùng độ biến động.

Không thể kết luận phương án nào nhanh hơn khi chưa có số đo. Phân tích lý thuyết cho biết bậc tăng trưởng và bộ nhớ, không thay thế kết quả benchmark trên môi trường mục tiêu.

## 17. Mẫu báo cáo có thể điền

Có thể dùng khung sau cho một bài toán khác:

### A. Tóm tắt

- Bài toán:
- Thuật toán/phương án:
- Kết quả chính:
- Phạm vi kết luận:

### B. Đặc tả và giả định

- Đầu vào:
- Đầu ra:
- Ràng buộc:
- Tham số \(n,m,q,p,\ldots\):
- Mô hình tính toán:
- Phân phối đầu vào:
- Giả định về phần cứng/phần mềm:

### C. Thuật toán và tính đúng

- Ý tưởng:
- Giả mã:
- Bất biến hoặc lập luận quy nạp:
- Chứng minh kết thúc:
- Trường hợp biên:

### D. Chi phí

- Thao tác cơ bản:
- Worst-case time:
- Average/expected time và phân phối:
- Amortized cost nếu có:
- Auxiliary space:
- Bit complexity nếu có:
- I/O và truyền thông nếu có:

### E. Bảo đảm và cận dưới

- Cận trên:
- Cận dưới:
- Khoảng cách tới OPT hoặc approximation ratio:
- Xác suất sai/cận đuôi:
- Điều kiện áp dụng:

### F. Thực nghiệm

- Máy và phần mềm:
- Workload và seed:
- Số lần lặp:
- Warm-up và timed region:
- Thống kê:
- Thời gian:
- Bộ nhớ/I/O:
- Chất lượng đầu ra:

### G. Giới hạn và kết luận

- Giả định chưa được kiểm chứng:
- Trường hợp chưa đo:
- Nguồn sai số:
- Điểm nghẽn:
- Phương án phù hợp với tải nào:
- Việc cần làm tiếp:

## 18. Những lỗi thường gặp khi viết báo cáo

**Chỉ ghi Big-O.** Không định nghĩa tham số, mô hình và trường hợp phân tích.

**Không chứng minh tính đúng.** Một thuật toán nhanh nhưng không thỏa hợp đồng không phải lời giải hợp lệ.

**Nhầm kỳ vọng với worst-case.** Kỳ vọng cần mô hình xác suất; worst-case xét mọi đầu vào hợp lệ.

**Nhầm amortized với average-case.** Khấu hao là cận tổng chi phí của chuỗi thao tác, không phải trung bình theo phân phối.

**Bỏ qua cận dưới.** Không thể gọi thuật toán tối ưu chỉ vì cận trên của nó đẹp.

**Không tính bộ nhớ phụ.** Bộ nhớ đầu vào, đầu ra, stack và cấu trúc tạm có thể bị trộn lẫn.

**Không nêu đơn vị bit.** Phép toán trên số lớn có chi phí phụ thuộc độ dài toán hạng.

**Dùng p95 thực nghiệm như bảo đảm.** Phân vị mẫu không phải cận xác suất cho mọi lần chạy.

**Bỏ qua I/O hoặc đồng bộ.** Mô hình CPU có thể không giải thích thời gian thực tế.

**Benchmark không cùng hợp đồng.** Hai phương án có thể trả kết quả khác chất lượng hoặc khác tính chất.

**Chỉ báo cáo số đo thuận lợi.** Cần workload đa dạng, lặp lại và thống kê bất định.

**Không nêu giới hạn.** Mọi kết luận đều chỉ có hiệu lực trong mô hình, đầu vào và môi trường đã phân tích.

## 19. Quy trình hoàn thiện báo cáo

1. Viết đặc tả trước khi chọn thuật toán.
2. Xác định tham số và mô hình tính toán.
3. Mô tả thuật toán và cấu trúc dữ liệu.
4. Chứng minh tính đúng và kết thúc.
5. Định nghĩa thao tác cơ bản và cách tính bộ nhớ.
6. Phân tích worst-case, average-case, expected hoặc amortized đúng theo mục tiêu.
7. Tìm cận dưới để đánh giá mức độ tối ưu.
8. Bổ sung bit complexity, xác suất, song song và I/O nếu liên quan.
9. Thiết kế benchmark cùng hợp đồng và cùng workload.
10. Đo lặp lại, phân tích thống kê và báo cáo đa tiêu chí.
11. Đối chiếu lý thuyết với thực nghiệm.
12. Ghi rõ giả định, giới hạn và điều kiện không được bao phủ.
13. Kiểm tra mọi công thức, đơn vị, bảng và kết luận trước khi phát hành.

## 20. Bài tập tự kiểm tra

**Bài 1.** Một báo cáo ghi “thuật toán chạy \(O(n\log n)\)”. Hãy nêu ba thông tin cần bổ sung để kết luận có thể kiểm tra được.

Đáp án gợi ý: Định nghĩa \(n\), mô hình tính toán và trường hợp phân tích (worst-case, average-case hoặc expected); có thể bổ sung thao tác cơ bản và giả định đầu vào.

**Bài 2.** Một thuật toán có \(O(n)\) phép nhân trên số nguyên \(p\)-bit. Nếu dùng phép nhân phổ thông, cận thời gian bit là bao nhiêu?

Đáp án:

\[
O(np^2)
\]

**Bài 3.** Một cấu trúc dữ liệu có một thao tác thỉnh thoảng tốn \(O(n)\), còn các thao tác khác tốn \(O(1)\). Có thể kết luận chi phí trung bình khấu hao \(O(1)\) chỉ từ mô tả này không?

Đáp án: Không. Cần chứng minh tần suất thao tác đắt hoặc dùng aggregate, accounting hay potential method để chặn tổng chi phí mọi chuỗi thao tác hợp lệ.

**Bài 4.** Một thuật toán ngẫu nhiên có expected time \(O(n)\). Có thể kết luận mọi lần chạy đều \(O(n)\) không?

Đáp án: Không. Kỳ vọng không loại trừ các lần chạy riêng lẻ chậm hơn; cần cận đuôi nếu muốn kiểm soát xác suất vượt ngưỡng.

**Bài 5.** Vì sao cận dưới \(\Omega(n\log n)\) của sắp xếp so sánh không mâu thuẫn với Counting Sort \(O(n+k)\)?

Đáp án: Hai thuật toán thuộc mô hình khác nhau. Counting Sort khai thác miền khóa nguyên hữu hạn thay vì chỉ so sánh thứ tự.

**Bài 6.** Nếu một benchmark có median thấp nhưng p99 cao, điều đó gợi ý gì?

Đáp án: Phần lớn lần chạy có thể nhanh, nhưng có một đuôi chậm đáng kể. Cần xem phân phối, số mẫu, workload và nguyên nhân các lần chậm.

**Bài 7.** Một thuật toán song song dùng \(P\) worker. Vì sao speedup không nhất thiết bằng \(P\)?

Đáp án: Span tuần tự, đồng bộ, truyền dữ liệu, tranh chấp tài nguyên và chi phí khởi tạo giới hạn tốc độ tăng.

**Bài 8.** Một lời giải có tỷ lệ xấp xỉ 2 nhưng sai số số học khi tính hàm mục tiêu là 5%. Hai bảo đảm này nói về điều gì?

Đáp án: Tỷ lệ 2 so sánh chất lượng lời giải với OPT; sai số 5% mô tả độ chính xác của phép tính số. Muốn có bảo đảm cuối cùng cần phân tích cách sai số số học tác động đến tỷ lệ xấp xỉ.

## 21. Kết luận

Một báo cáo phân tích thuật toán đáng tin cậy bắt đầu từ đặc tả rõ ràng và mô hình tính toán được công bố. Tính đúng phải được chứng minh; chi phí phải được đếm theo đơn vị phù hợp; cận trên cần được đặt cạnh cận dưới; kỳ vọng, khấu hao và xác suất phải gắn với đúng giả định. Khi hệ thống có số học độ chính xác hữu hạn, xử lý song song hoặc dữ liệu ngoài bộ nhớ, báo cáo phải mở rộng mô hình để tính sai số, truyền thông và I/O.

Thực nghiệm bổ sung bằng chứng về môi trường thực tế nhưng chỉ có ý nghĩa khi các phương án cùng hợp đồng, cùng workload và được đo theo quy trình công bằng. Kết luận cuối cùng nên phân biệt điều đã chứng minh, điều đã đo, điều chỉ ước lượng và điều chưa được kiểm tra. Một báo cáo tốt không cố làm mọi kết quả trông chắc chắn; nó cho người đọc đủ thông tin để tự đánh giá phạm vi và giới hạn của từng kết luận.
