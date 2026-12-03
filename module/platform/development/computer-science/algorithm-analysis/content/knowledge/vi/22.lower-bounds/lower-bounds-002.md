# Phát biểu cận dưới phải chỉ rõ mô hình và phạm vi đầu vào

Một cận dưới (lower bound) cho biết lượng tài nguyên tối thiểu mà một bài toán hoặc thuật toán phải sử dụng trong một phạm vi điều kiện xác định. Cận dưới không phải một con số độc lập với cách tính toán. Nó luôn gắn với mô hình tính toán, lớp đầu vào, cách đo kích thước và loại chi phí đang xét.

Một phát biểu như “sắp xếp cần ít nhất \(n\log n\) bước” còn thiếu thông tin. Cận đó thường nói về số phép so sánh trong mô hình so sánh, với đầu vào gồm \(n\) khóa phân biệt và yêu cầu sắp xếp chính xác. Nếu khóa là số nguyên trong một miền nhỏ và thuật toán được phép dùng phép toán trên từ máy, Counting Sort có thể chạy trong \(O(n+k)\). Hai kết quả không mâu thuẫn vì chúng dùng mô hình và phạm vi đầu vào khác nhau.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, chương **Cận dưới**. Nội dung trình bày cách viết một phát biểu cận dưới đầy đủ, phân biệt cận cho thuật toán với cận cho bài toán, và chỉ ra vì sao mô hình tính toán cùng lớp đầu vào quyết định ý nghĩa của kết luận.

## 1. Cận dưới trả lời câu hỏi nào?

Cận dưới cho biết một thuật toán không thể sử dụng ít tài nguyên hơn một mức nào đó, trong những điều kiện đã nêu.

Tài nguyên có thể là:

- Số phép so sánh khóa.
- Số phép toán trên máy RAM.
- Số phép toán bit.
- Số lần truy cập bộ nhớ hoặc số khối I/O.
- Thời gian song song, số bước hoặc số bộ xử lý.
- Bộ nhớ phụ.
- Số truy vấn cần thiết trong một mô hình truy vấn.

Khi nói một bài toán có cận dưới \(\Omega(f(n))\), ý nghĩa phải được hiểu là: với mô hình và phạm vi đầu vào đang xét, không thuật toán hợp lệ nào có thể giải bài toán với chi phí nhỏ hơn bậc \(f(n)\) theo tiêu chí đã định.

Cận dưới giúp trả lời các câu hỏi:

- Có thể cải tiến thuật toán hiện tại nhanh hơn đến mức nào?
- Một thuật toán đã đạt cận dưới hay chưa?
- Một kết quả \(\Omega(n\log n)\) có áp dụng cho mọi loại khóa hay chỉ khóa phân biệt trong mô hình so sánh?
- Một thuật toán dùng phép toán bit và một thuật toán dùng phép toán từ máy có đang được so sánh trên cùng mô hình không?

## 2. Phát biểu cận dưới cần đủ những thành phần nào?

Một phát biểu cận dưới rõ ràng cần xác định ít nhất năm thành phần.

| Thành phần | Cần nêu điều gì? | Ví dụ |
|---|---|---|
| Bài toán | Yêu cầu phải giải quyết chính xác là gì? | Sắp xếp, tìm kiếm, nối hai chuỗi |
| Mô hình tính toán | Phép toán nào được tính là một bước? | Comparison model, word-RAM, bit model |
| Phạm vi đầu vào | Những đầu vào nào được xét? | \(n\) khóa phân biệt, mảng đã sắp xếp |
| Thước đo kích thước | Tham số nào tăng? | Số phần tử \(n\), số bit \(b\), số đỉnh \(V\) |
| Loại cận và chi phí | Worst-case, average-case hay per-instance; đếm thời gian, bộ nhớ hay I/O? | Worst-case số phép so sánh |

Nếu thiếu một trong các thành phần này, người đọc có thể hiểu rộng hơn điều mà chứng minh thực sự bảo đảm.

### Mẫu phát biểu

Có thể viết một định lý theo mẫu:

> Với mọi thuật toán chính xác \(A\) thuộc mô hình tính toán \(M\), tồn tại một đầu vào \(x\) thuộc lớp \(I_n\), có kích thước \(n\), sao cho chi phí \(C_A(x)\) ít nhất là \(c f(n)\), với mọi \(n\) đủ lớn.

Trong đó:

- \(M\) xác định các thao tác được phép và chi phí của chúng.
- \(I_n\) là lớp đầu vào có kích thước \(n\).
- \(C_A(x)\) là chi phí của thuật toán \(A\) trên đầu vào \(x\).
- \(c>0\) là hằng số độc lập với \(n\).

Mẫu trên mô tả cận dưới worst-case theo kích thước. Nếu muốn phát biểu cận cho mọi đầu vào, trung bình theo phân phối hoặc cho một đầu vào cụ thể, lượng từ và điều kiện phải thay đổi.

## 3. Mô hình tính toán quyết định điều gì được tính là một bước

Mô hình tính toán (computational model) quy định tập phép toán mà thuật toán được phép thực hiện và cách tính chi phí.

Một cận dưới luôn có phạm vi theo mô hình. Khi thay đổi mô hình, số bước có thể thay đổi vì một thao tác được xem là nguyên thủy ở mô hình này có thể phải triển khai bằng nhiều thao tác ở mô hình khác.

### Mô hình so sánh

Trong comparison model, thuật toán chỉ biết quan hệ thứ tự giữa các khóa thông qua phép so sánh như:

- \(x<y\)
- \(x=y\)
- \(x>y\)

Thuật toán không được khai thác trực tiếp giá trị nhị phân của khóa để lập chỉ mục hoặc truy cập một ô theo giá trị khóa. Mô hình này phù hợp để chứng minh cận dưới cho các thuật toán sắp xếp dựa trên so sánh.

### Mô hình RAM

Mô hình RAM (Random Access Machine) thường tính một số thao tác trên từ máy là hằng số, chẳng hạn đọc hoặc ghi một ô nhớ, cộng số nguyên vừa một từ hoặc truy cập mảng theo chỉ số.

Cần nêu giả định về kích thước từ máy và những phép toán được tính là \(O(1)\). Nếu cho phép từ máy chứa số nguyên rất lớn và phép nhân tùy ý đều có chi phí hằng số, mô hình có thể mạnh hơn một máy thực tế.

### Mô hình bit

Mô hình bit (bit complexity) đếm thao tác trên từng bit hoặc chi phí phụ thuộc vào độ dài biểu diễn nhị phân của dữ liệu.

Nếu một số nguyên có \(b\) bit, việc đọc hoặc xử lý toàn bộ biểu diễn có thể tốn chi phí phụ thuộc vào \(b\). Mô hình này phù hợp khi số nguyên rất lớn và chi phí của phép toán không thể xem là hằng số.

### Mô hình I/O

Trong mô hình I/O hoặc external-memory, dữ liệu lớn hơn bộ nhớ chính. Thuật toán chuyển dữ liệu giữa bộ nhớ trong và bộ nhớ ngoài theo khối. Chi phí được đo bằng số lần truyền khối, thường ký hiệu theo số phần tử \(N\), dung lượng bộ nhớ \(M\) và kích thước khối \(B\).

Một thuật toán có ít phép toán CPU vẫn có thể cần nhiều lần I/O. Vì vậy, cận dưới số phép toán RAM không tự động là cận dưới số lần I/O.

### Mô hình song song

Trong mô hình song song, cần nêu số bộ xử lý, cách giao tiếp, đồng bộ và tiêu chí đo. Có thể xét:

- **Work:** tổng số phép toán trên mọi bộ xử lý.
- **Span/depth:** độ dài đường phụ thuộc dài nhất.
- **Time:** số bước song song theo mô hình đã chọn.

Một cận dưới về work không nhất thiết là cận dưới tương ứng cho span hoặc thời gian chạy khi có nhiều bộ xử lý.

## 4. Phạm vi đầu vào phải được mô tả rõ

Kích thước \(n\) không tự nói lên toàn bộ lớp đầu vào. Hai bài toán cùng có \(n\) phần tử nhưng cấu trúc dữ liệu đầu vào có thể rất khác.

Cần xác định:

- Các phần tử có phân biệt hay có thể trùng nhau?
- Đầu vào tùy ý, ngẫu nhiên, đã sắp xếp hay gần sắp xếp?
- Giá trị khóa thuộc miền hữu hạn hay miền tùy ý?
- Đồ thị có hướng hay vô hướng, thưa hay dày?
- Chuỗi có bảng chữ cái cố định hay kích thước bảng chữ cái tăng theo đầu vào?
- Đầu vào có được tiền xử lý trước không?
- Thuật toán phải xử lý mọi đầu vào trong lớp hay chỉ một phân phối cụ thể?

### Ví dụ: sắp xếp khóa phân biệt và khóa có miền nhỏ

Nếu có \(n\) khóa phân biệt và chỉ được dùng phép so sánh, số thứ tự đầu vào có thể có là \(n!\). Một thuật toán phải phân biệt đủ các khả năng để xác định thứ tự đúng.

Nếu khóa là số nguyên trong miền \(\{0,\ldots,k\}\), thuật toán có thể dùng giá trị khóa làm chỉ số trong mảng đếm. Khi đó Counting Sort có thời gian \(O(n+k)\) theo mô hình RAM phù hợp.

Cận dưới \(\Omega(n\log n)\) trong comparison model không phủ định thuật toán đếm. Thuật toán đếm khai thác thông tin và phép toán nằm ngoài mô hình so sánh thuần túy.

## 5. Cận dưới worst-case, average-case và cho từng đầu vào

Cùng một bài toán có thể có nhiều phát biểu cận dưới khác nhau tùy cách lượng hóa trên đầu vào.

### Cận dưới worst-case

Cận dưới worst-case nói rằng với mọi thuật toán hợp lệ, ở mỗi kích thước \(n\) đủ lớn, tồn tại ít nhất một đầu vào làm thuật toán tốn tối thiểu \(f(n)\) tài nguyên.

Dạng lượng từ thường là:

\[
\forall A\in M,\quad
\exists x\in I_n:
C_A(x)\geq c f(n)
\]

Cận này không khẳng định mọi đầu vào đều tốn ít nhất \(f(n)\). Nó chỉ bảo đảm có đầu vào khó trong lớp đang xét.

### Cận dưới cho mọi đầu vào

Một phát biểu mạnh hơn có dạng:

\[
\forall A\in M,\quad
\forall x\in I_n:
C_A(x)\geq c f(n)
\]

Nó nói mọi đầu vào thuộc lớp đều cần ít nhất lượng tài nguyên đó. Loại cận này thường chỉ đúng khi bài toán có một lượng công việc bắt buộc cho mọi trường hợp, chẳng hạn phải đọc toàn bộ đầu vào trong mô hình yêu cầu đọc từng phần tử.

### Cận dưới average-case

Average-case cần chỉ rõ phân phối xác suất \(D_n\) trên lớp đầu vào:

\[
\mathbb{E}_{x\sim D_n}[C_A(x)]
\geq c f(n)
\]

Cận trung bình theo phân phối này không tự động áp dụng cho một phân phối khác. Cũng cần phân biệt đầu vào ngẫu nhiên với thuật toán ngẫu nhiên: một bên ngẫu nhiên hóa dữ liệu, bên kia ngẫu nhiên hóa quyết định của thuật toán.

### Cận cho một đầu vào cụ thể

Một phát biểu per-instance có thể nói một đầu vào cụ thể cần một lượng công việc nhất định trong mô hình đã chọn. Nó không nhất thiết suy ra cận worst-case cho toàn bộ lớp đầu vào.

## 6. Ký pháp tiệm cận trong phát biểu cận dưới

Cận dưới thường dùng ký pháp \(\Omega\) (Big Omega).

Với các hàm không âm \(f(n)\) và \(g(n)\), viết:

\[
f(n)\in\Omega(g(n))
\]

nếu tồn tại hằng số \(c>0\) và \(n_0\) sao cho:

\[
f(n)\geq c\,g(n)
\quad\text{với mọi }n\geq n_0
\]

Cận dưới tiệm cận bỏ qua hằng số nhân và các kích thước nhỏ. Nó mô tả tốc độ tăng khi đầu vào đủ lớn.

Cần phân biệt:

- \(\Omega(g(n))\): cận dưới tiệm cận.
- \(O(g(n))\): cận trên tiệm cận.
- \(\Theta(g(n))\): cận chặt, vừa có cận trên vừa có cận dưới cùng bậc.

Nếu đã có thuật toán chạy \(O(n\log n)\) và chứng minh mọi thuật toán trong mô hình phải tốn \(\Omega(n\log n)\), ta có cận chặt \(\Theta(n\log n)\) cho bài toán trong mô hình đó.

## 7. Ví dụ kinh điển: cận dưới sắp xếp trong mô hình so sánh

Xét bài toán sắp xếp \(n\) khóa phân biệt bằng phép so sánh.

Một thuật toán so sánh có thể được mô tả bằng cây quyết định:

- Mỗi nút trong thực hiện phép so sánh giữa hai khóa.
- Mỗi nhánh tương ứng với một kết quả so sánh có thể xảy ra.
- Mỗi lá biểu diễn một kết quả thứ tự mà thuật toán đã xác định.

Có \(n!\) hoán vị khác nhau của \(n\) khóa phân biệt. Để luôn sắp xếp chính xác, cây quyết định phải có ít nhất \(n!\) lá có thể phân biệt các thứ tự đầu vào.

Một cây nhị phân có chiều cao \(h\) có nhiều nhất \(2^h\) lá. Do đó:

\[
2^h\geq n!
\]

Suy ra:

\[
h\geq\log_2(n!)
\]

Dùng xấp xỉ Stirling:

\[
\log_2(n!)=\Theta(n\log n)
\]

Vì vậy, số phép so sánh trong worst-case của mọi thuật toán sắp xếp comparison-based phải là:

\[
\boxed{\Omega(n\log n)}
\]

Cận này nói về số phép so sánh khóa, với \(n\) khóa phân biệt, trong mô hình so sánh. Nó không khẳng định mọi thuật toán sắp xếp trong mọi mô hình đều cần \(\Omega(n\log n)\).

Nếu có thuật toán Merge Sort chạy \(O(n\log n)\) phép so sánh, kết hợp với cận dưới ta có:

\[
\Theta(n\log n)
\]

cho sắp xếp so sánh worst-case.

## 8. Ví dụ: cận dưới phụ thuộc độ dài bit

Xét việc cộng hai số nguyên không âm có tối đa \(b\) bit.

Trong mô hình bit, đầu vào có thể chứa \(2b\) bit. Một thuật toán phải xác định kết quả chính xác từ biểu diễn nhị phân. Nếu mô hình yêu cầu đọc từng bit đầu vào và không có thông tin tiền xử lý, việc đọc dữ liệu đã tạo ra cận dưới tuyến tính theo \(b\).

Do đó, chi phí bit có cận dưới:

\[
\Omega(b)
\]

Trong mô hình RAM, nếu cả hai số vừa trong một từ máy và phép cộng từ được tính là một thao tác hằng số, phép cộng có thể được mô hình hóa là \(O(1)\).

Hai phát biểu không mâu thuẫn. Chúng đếm chi phí ở hai mô hình khác nhau:

- Bit model đếm công việc theo độ dài biểu diễn.
- Word-RAM đếm thao tác trên từ máy với giả định về kích thước từ.

Khi phát biểu cận dưới cho phép toán số học, cần nói rõ số bit đầu vào và mô hình tính toán.

## 9. Cận dưới cho bài toán khác với cận dưới của một thuật toán

Một thuật toán cụ thể có thể có cận dưới về chi phí của chính nó. Ví dụ, một cách cài đặt tìm kiếm tuần tự có worst-case \(\Omega(n)\) phép kiểm tra.

Nhưng điều đó chưa chứng minh bài toán tìm kiếm nói chung cần \(\Omega(n)\) trong mọi mô hình. Nếu đầu vào là mảng đã sắp xếp và cho phép truy cập ngẫu nhiên, tìm kiếm nhị phân đạt \(O(\log n)\) phép so sánh.

Cần phân biệt:

- **Cận dưới của thuật toán:** nói về chi phí của một cách giải cụ thể.
- **Cận dưới của bài toán trong mô hình:** nói về mọi thuật toán hợp lệ trong mô hình đó.

Muốn kết luận bài toán có độ phức tạp tối ưu \(\Theta(f(n))\), thường cần cả cận dưới cho mọi thuật toán trong mô hình và một thuật toán đạt cận trên cùng bậc.

## 10. Thuật toán ngẫu nhiên cũng cần nêu rõ mô hình

Với thuật toán ngẫu nhiên, chi phí phụ thuộc vào đầu vào và các lựa chọn ngẫu nhiên nội bộ. Phát biểu cận dưới phải chỉ rõ đang xét đại lượng nào.

Một số cách phát biểu:

- **Worst-case trên ngẫu nhiên nội bộ:** xét đầu vào và kết quả ngẫu nhiên bất lợi nhất.
- **Expected cost trên mỗi đầu vào:** với mọi đầu vào \(x\), kỳ vọng theo ngẫu nhiên nội bộ của thuật toán.
- **Average-case theo đầu vào:** lấy kỳ vọng thêm theo phân phối đầu vào.
- **High-probability bound:** xác suất chi phí nhỏ hơn hoặc lớn hơn một ngưỡng, theo mô hình xác suất đã nêu.

Ví dụ, một cận có thể yêu cầu:

\[
\forall A,\ \exists x\in I_n:
\mathbb{E}_{R}[C_A(x,R)]\geq f(n)
\]

Trong đó \(R\) là ngẫu nhiên nội bộ của thuật toán. Đây là cận dưới cho chi phí kỳ vọng theo randomness trên một đầu vào khó, không phải cận dưới cho từng lần chạy riêng lẻ.

Nếu phân phối đầu vào cũng ngẫu nhiên, cần thêm ký hiệu kỳ vọng theo \(x\). Không nên gộp hai nguồn ngẫu nhiên vào một cụm từ “trung bình” mà không nêu rõ.

## 11. Các kỹ thuật chứng minh cận dưới thường gặp

Một số phương pháp thường dùng:

### Cây quyết định và đếm thông tin

Đếm số kết quả mà thuật toán phải phân biệt. Nếu mỗi phép toán chỉ tạo ra số nhánh hữu hạn, chiều sâu cây phải đủ lớn để có đủ lá. Cận dưới sắp xếp so sánh là ví dụ tiêu biểu.

### Lập luận đối kháng

Đối kháng (adversary) trả lời các truy vấn theo cách buộc thuật toán tiếp tục thu thập thông tin. Chứng minh cần chỉ ra mọi thuật toán trong mô hình đều có thể bị buộc thực hiện nhiều thao tác trên một đầu vào hợp lệ.

### Cận dưới theo kích thước đầu ra

Nếu đầu ra bắt buộc chứa \(L(n)\) đơn vị thông tin và mô hình cần ít nhất một thao tác để tạo hoặc ghi mỗi đơn vị, có thể suy ra cận dưới \(\Omega(L(n))\). Phải nêu rõ đầu ra được tính vào chi phí hay không.

### Quy giản

Nếu một bài toán đã biết có cận dưới có thể được biến đổi thành bài toán đang xét với chi phí biến đổi được kiểm soát, cận dưới có thể chuyển sang bài toán mới. Cần chứng minh phép biến đổi bảo toàn phạm vi đầu vào và quan hệ chi phí.

### Cận đọc đầu vào

Trong mô hình yêu cầu đọc từng phần tử, nếu mọi phần tử đều có thể ảnh hưởng đến đáp án, thuật toán có thể phải kiểm tra tất cả phần tử trong worst-case. Điều này thường cho cận dưới \(\Omega(n)\).

Không có kỹ thuật nào tự động cho cận dưới đúng nếu mô hình hoặc lớp đầu vào chưa được xác định.

## 12. Phạm vi đầu vào có thể làm thay đổi cận dưới

Một bài toán có thể dễ hơn trên một lớp con của đầu vào.

Ví dụ với tìm kiếm:

- Mảng chưa sắp xếp, không có chỉ mục: worst-case có thể cần \(\Omega(n)\) phép so sánh.
- Mảng đã sắp xếp và truy cập ngẫu nhiên: tìm kiếm nhị phân cần \(O(\log n)\).
- Mảng đã sắp xếp nhưng chỉ cho phép truy cập tuần tự: mô hình truy cập thay đổi và cận có thể khác.
- Có bảng băm đã xây dựng trước: truy vấn có thể có chi phí kỳ vọng hằng số theo giả định băm, nhưng chi phí xây dựng và bộ nhớ chỉ mục cần được tính riêng.

Vì vậy, phát biểu “tìm kiếm cần \(\Omega(n)\)” không đủ chính xác. Phải nói rõ dữ liệu chưa sắp xếp hay đã sắp xếp, có chỉ mục hay không, loại truy cập nào được phép và chi phí nào đang được đếm.

## 13. Cận dưới, cận trên và tính tối ưu

Giả sử bài toán \(P\) trong mô hình \(M\) có:

\[
\text{Lower bound}=\Omega(f(n))
\]

và một thuật toán \(A\) có:

\[
T_A(n)=O(f(n))
\]

Khi đó:

\[
T_A(n)=\Theta(f(n))
\]

và thuật toán đạt tối ưu tiệm cận trong mô hình cùng phạm vi đầu vào đã xét.

Nếu cận dưới là \(\Omega(n\log n)\) nhưng thuật toán tốt nhất đang biết chạy \(O(n^2)\), ta chưa thể kết luận \(O(n^2)\) là tối ưu. Khoảng cách giữa cận dưới và cận trên có thể còn chỗ để cải tiến hoặc chứng minh mạnh hơn.

Cũng cần cẩn thận với hằng số và mô hình thực tế. Đạt cận tiệm cận không có nghĩa thuật toán luôn nhanh nhất ở mọi kích thước nhỏ, vì hằng số, cache, I/O và chi phí triển khai có thể ảnh hưởng.

## 14. Mẫu viết một phát biểu cận dưới hoàn chỉnh

Khi viết định lý hoặc báo cáo, có thể dùng cấu trúc:

**Bài toán:** nêu đầu vào và đầu ra cần tìm.

**Mô hình:** xác định các phép toán được phép và chi phí mỗi phép toán.

**Phạm vi đầu vào:** mô tả lớp \(I_n\), chẳng hạn các khóa phân biệt, đồ thị liên thông hoặc chuỗi có độ dài \(n\).

**Thước đo kích thước:** định nghĩa \(n\), số bit \(b\), số đỉnh \(V\), số cạnh \(E\), hoặc tham số phù hợp.

**Loại cận:** worst-case, average-case theo phân phối cụ thể, per-instance hoặc expected cost của thuật toán ngẫu nhiên.

**Kết luận:** ghi rõ lượng từ và ký pháp tiệm cận, chẳng hạn:

> Trong mô hình so sánh, với mọi thuật toán sắp xếp chính xác và mọi \(n\) đủ lớn, tồn tại một đầu vào gồm \(n\) khóa phân biệt mà thuật toán cần ít nhất \(\Omega(n\log n)\) phép so sánh.

Phần chứng minh sau đó phải giải thích vì sao mọi thuật toán trong mô hình đều chịu cận đó. Nếu kết luận chỉ được chứng minh cho một thuật toán cụ thể, không được viết như cận dưới của toàn bộ bài toán.

## 15. Những nhầm lẫn thường gặp

- **Nêu cận dưới mà không nói mô hình:** không rõ phép toán nào được tính là một bước.
- **Không mô tả lớp đầu vào:** khóa phân biệt, khóa trùng lặp hoặc miền khóa nhỏ có thể dẫn đến cận khác nhau.
- **Không định nghĩa kích thước:** \(n\) có thể là số phần tử, số bit, số đỉnh hoặc nhiều tham số khác.
- **Nhầm cận của một thuật toán với cận của bài toán:** phân tích một cách cài đặt chưa chứng minh mọi thuật toán đều chịu cận đó.
- **Nhầm worst-case với average-case:** average-case cần phân phối đầu vào cụ thể.
- **Dùng cận comparison-based cho thuật toán không dựa trên so sánh:** phải kiểm tra thuật toán có dùng phép toán ngoài mô hình hay không.
- **Bỏ qua kích thước từ máy:** một phép toán có thể là hằng số trong word-RAM nhưng không phải trong bit model.
- **Không nêu nguồn ngẫu nhiên:** thuật toán ngẫu nhiên và đầu vào ngẫu nhiên là hai giả định khác nhau.
- **Suy ra tối ưu chỉ từ cận dưới:** cần một thuật toán có cận trên cùng bậc để kết luận \(\Theta(f(n))\).
- **Dùng cận tiệm cận cho mọi kích thước nhỏ:** định nghĩa \(\Omega\) chỉ yêu cầu đúng từ một ngưỡng \(n_0\) trở đi.

## 16. Tự kiểm tra

**Câu 1.** Vì sao phát biểu cận dưới phải nêu mô hình tính toán?

Đáp án: vì mô hình xác định phép toán nào được phép và chi phí của từng phép toán; thay mô hình có thể làm thay đổi cận.

**Câu 2.** Vì sao cần mô tả phạm vi đầu vào?

Đáp án: vì đầu vào có cấu trúc khác nhau, chẳng hạn khóa phân biệt hay miền khóa nhỏ, có thể cho phép thuật toán nhanh hơn.

**Câu 3.** Cận dưới worst-case thường có lượng từ nào?

Đáp án: với mọi thuật toán hợp lệ, tồn tại đầu vào trong lớp kích thước \(n\) làm chi phí đạt ít nhất cận đã nêu.

**Câu 4.** Average-case lower bound cần bổ sung thông tin gì?

Đáp án: phân phối xác suất trên lớp đầu vào.

**Câu 5.** Vì sao cận \(\Omega(n\log n)\) của sắp xếp so sánh không áp dụng trực tiếp cho Counting Sort?

Đáp án: Counting Sort khai thác miền khóa hữu hạn và truy cập theo giá trị, vượt ra ngoài mô hình so sánh thuần túy.

**Câu 6.** Cận dưới của một thuật toán có tự động là cận dưới của bài toán không?

Đáp án: không. Cận của bài toán phải áp dụng cho mọi thuật toán hợp lệ trong mô hình.

**Câu 7.** Khi nào có thể kết luận độ phức tạp tối ưu là \(\Theta(f(n))\)?

Đáp án: khi có cận dưới \(\Omega(f(n))\) cho bài toán trong mô hình đã nêu và một thuật toán đạt cận trên \(O(f(n))\).

**Câu 8.** Vì sao cận dưới bit complexity của phép toán số học có thể khác cận trong word-RAM?

Đáp án: bit model đếm công việc theo độ dài biểu diễn; word-RAM có thể xem một phép toán trên số vừa trong từ máy là hằng số.

## 17. Kết nối với phân tích thuật toán

Cận dưới chỉ có ý nghĩa khi gắn với mô hình tính toán, phạm vi đầu vào, thước đo kích thước và loại chi phí. Cùng một bài toán có thể có cận khác nhau trong comparison model, word-RAM, bit model, mô hình I/O hoặc mô hình song song.

Khi phát biểu một cận, hãy nêu rõ lượng từ: mọi thuật toán hay một thuật toán cụ thể, tồn tại đầu vào khó hay mọi đầu vào, worst-case hay trung bình theo phân phối nào. Sau đó mới dùng cây quyết định, đối kháng, quy giản, cận đầu ra hoặc lập luận đọc đầu vào để chứng minh. Một cận dưới được phát biểu chính xác giúp xác định giới hạn cải tiến và đánh giá đúng khi nào một thuật toán thật sự tối ưu trong mô hình đã chọn.
