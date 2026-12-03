# Phân biệt chi phí của một thuật toán với độ khó của bài toán

Khi phân tích một lời giải, ta thường gặp hai nhận định như “thuật toán này chạy trong thời gian \(O(n^2)\)” và “bài toán này cần ít nhất \(\Omega(n\log n)\) phép so sánh”. Hai nhận định có liên quan nhưng nói về hai đối tượng khác nhau. Nhận định thứ nhất mô tả một cách giải cụ thể; nhận định thứ hai nói về giới hạn mà mọi cách giải hợp lệ đều phải đối mặt trong một mô hình tính toán nhất định.

Phân biệt hai khái niệm giúp ta tránh kết luận quá mức từ việc phân tích một chương trình. Một thuật toán chậm chưa chứng minh bài toán vốn khó. Ngược lại, tìm được một thuật toán nhanh chỉ cho ta một cận trên; muốn biết bài toán có thể được giải nhanh hơn nữa hay không, ta cần cả lập luận về cận dưới.

## 1. Hai đối tượng cần phân tích

### Chi phí của một thuật toán

Bài toán xác định đầu vào hợp lệ và kết quả cần tạo ra. Gọi \(\Pi\) là bài toán, \(x\) là một trường hợp đầu vào và \(A\) là một thuật toán giải bài toán đó. Thuật toán \(A\) được xem là đúng khi nó tạo ra kết quả thỏa mãn đặc tả của \(\Pi\) với mọi đầu vào thuộc phạm vi yêu cầu.

Chi phí của \(A\) cho đầu vào \(x\) phụ thuộc vào tài nguyên đang xét và mô hình tính toán. Có thể ký hiệu:

\[
C_{A,R,M}(x)
\]

Trong đó:

- \(A\) là thuật toán cụ thể.
- \(R\) là loại tài nguyên, chẳng hạn thời gian, bộ nhớ, số lần truy cập đĩa hoặc lượng dữ liệu truyền qua mạng.
- \(M\) là mô hình tính toán quy định cách tính chi phí, ví dụ mô hình RAM hoặc mô hình chỉ cho phép so sánh khóa.
- \(x\) là đầu vào cụ thể.

Khi phân tích theo kích thước đầu vào, ta thường đặt \(n=|x|\). Ký hiệu này cần được hiểu theo cách mã hóa dữ liệu đã chọn, chẳng hạn số phần tử của một mảng hoặc số bit dùng để biểu diễn một số nguyên. Với tài nguyên thời gian, ta có thể xét ba trường hợp:

| Cách xét | Định nghĩa | Câu hỏi được trả lời |
|---|---|---|
| Trường hợp tốt nhất | \(T_A^{best}(n)=\min_{|x|=n}T_A(x)\) | Đầu vào thuận lợi nhất khiến \(A\) tốn bao nhiêu thời gian? |
| Trường hợp xấu nhất | \(T_A^{worst}(n)=\max_{|x|=n}T_A(x)\) | Đầu vào bất lợi nhất khiến \(A\) tốn bao nhiêu thời gian? |
| Trung bình | \(T_A^{avg}(n)=\mathbb{E}_{x\sim D_n}[T_A(x)]\) | Chi phí kỳ vọng là bao nhiêu theo phân phối đầu vào \(D_n\)? |

Đây đều là những cách mô tả chi phí của cùng một thuật toán. Chúng không thể thay thế cho nhau. Đặc biệt, phân tích trung bình phải nêu hoặc giải thích phân phối đầu vào; nếu không có giả định về cách đầu vào xuất hiện thì con số trung bình chưa có ý nghĩa rõ ràng.

### Độ khó của một bài toán

Độ khó của bài toán xét đến tất cả thuật toán đúng có thể dùng để giải bài toán đó trong cùng một mô hình. Với chi phí thời gian trường hợp xấu nhất, có thể mô tả giới hạn tối ưu về mặt lý thuyết bằng:

\[
T_{\Pi}^{*}(n)=\inf_{A\in\mathcal{A}(\Pi)}T_A^{worst}(n)
\]

Ở đây, \(\mathcal{A}(\Pi)\) là tập các thuật toán đúng giải được \(\Pi\). Biểu thức này diễn đạt chi phí tốt nhất có thể đạt được khi chọn thuật toán để giải bài toán với đầu vào kích thước \(n\). Trong thực tế, ta thường không biết chính xác hàm tối ưu này. Thay vào đó, ta chứng minh cận trên và cận dưới cho nó.

Định nghĩa trên chỉ có ý nghĩa khi các thuật toán được so sánh theo cùng điều kiện: cùng cách biểu diễn đầu vào, mô hình tính toán, loại tài nguyên và yêu cầu về tính đúng đắn. Nếu thay đổi một trong các điều kiện đó, kết luận về độ khó cũng có thể thay đổi.

| Khía cạnh | Chi phí thuật toán | Độ khó bài toán |
|---|---|---|
| Đối tượng | Một thuật toán \(A\) | Bài toán \(\Pi\) và tập thuật toán giải được nó |
| Phạm vi câu hỏi | Cách giải này dùng bao nhiêu tài nguyên? | Mọi cách giải đều cần ít nhất bao nhiêu tài nguyên, và có cách nào đạt cận đó không? |
| Bằng chứng điển hình | Đếm phép toán, phân tích vòng lặp, truy hồi, bộ nhớ | Cận dưới áp dụng cho mọi thuật toán và thuật toán đạt cận trên |
| Kết luận thường gặp | \(A\) có thời gian \(O(f(n))\) | Bài toán có độ phức tạp \(\Theta(f(n))\) trong mô hình đã nêu |

## 2. Từ chi phí của một thuật toán đến cận của bài toán

Phân tích một thuật toán đúng cung cấp một **cận trên** cho bài toán: ta đã chứng minh rằng bài toán có thể được giải với mức tài nguyên không vượt quá một tốc độ tăng trưởng nhất định.

Ví dụ, nếu thuật toán \(A\) giải đúng \(\Pi\) và có thời gian trường hợp xấu nhất \(T_A(n)=O(f(n))\), thì bài toán \(\Pi\) có một lời giải với thời gian \(O(f(n))\). Điều đó không có nghĩa mọi thuật toán giải \(\Pi\) đều tốn \(O(f(n))\), cũng không có nghĩa \(f(n)\) là mức chi phí tối thiểu.

Để chứng minh **cận dưới**, ta cần chỉ ra rằng mọi thuật toán đúng trong mô hình đang xét đều phải dùng ít nhất một lượng tài nguyên nhất định. Nếu cận dưới là \(\Omega(g(n))\), ta biết không thể có thuật toán nào trong phạm vi mô hình đó giải mọi trường hợp nhanh hơn bậc tăng trưởng \(g(n)\) theo nghĩa tiệm cận.

Khi cận trên và cận dưới khớp nhau, ta có kết quả chặt:

\[
\Omega(f(n))\leq T_{\Pi}^{*}(n)\leq O(f(n))
\quad\Longrightarrow\quad
T_{\Pi}^{*}(n)=\Theta(f(n))
\]

Nói cách khác, ta vừa có một thuật toán đạt mức chi phí \(O(f(n))\), vừa có chứng minh rằng mọi thuật toán hợp lệ đều cần ít nhất mức \(\Omega\) tương ứng. Khi đó, thuật toán đạt cận trên là tối ưu về mặt tiệm cận đối với tài nguyên và mô hình đã chọn.

Nếu chỉ biết một thuật toán hiện có chạy trong \(O(n^2)\), ta mới có cận trên bậc hai. Không thể từ đó kết luận bài toán bắt buộc cần thời gian bậc hai. Có thể tồn tại một thuật toán khác chạy trong \(O(n\log n)\), hoặc cận dưới đã biết còn yếu hơn nhiều.

## 3. Ví dụ: sắp xếp và tìm kiếm

### Sắp xếp: một thuật toán chưa chắc tối ưu cho bài toán

Xét bài toán sắp xếp \(n\) phần tử theo thứ tự tăng dần.

- **Insertion sort** là một thuật toán cụ thể. Trên mảng đã có thứ tự, thời gian tốt nhất của nó là \(\Theta(n)\). Trong trường hợp xấu nhất và trung bình, thời gian là \(\Theta(n^2)\).
- **Merge sort** là một thuật toán khác. Nó có thời gian \(\Theta(n\log n)\) trong trường hợp xấu nhất.

Các kết quả trên mô tả chi phí của từng thuật toán. Để nói về độ khó của bài toán sắp xếp, cần xét giới hạn của mọi thuật toán giải bài toán.

Trong mô hình sắp xếp bằng so sánh, với \(n\) khóa phân biệt, một thuật toán phải phân biệt đủ nhiều thứ tự đầu vào có thể xảy ra. Cây quyết định của các phép so sánh cần có ít nhất \(n!\) lá, vì có \(n!\) hoán vị đầu vào cần được xử lý đúng. Cây nhị phân có chiều cao \(h\) có nhiều nhất \(2^h\) lá, do đó:

\[
2^h\geq n!
\quad\Longrightarrow\quad
h\geq\log_2(n!)=\Omega(n\log n)
\]

Vì vậy, mọi thuật toán sắp xếp bằng so sánh đều cần \(\Omega(n\log n)\) phép so sánh trong trường hợp xấu nhất. Merge sort đạt cận trên \(O(n\log n)\), nên độ phức tạp của bài toán sắp xếp bằng so sánh trong trường hợp xấu nhất là \(\Theta(n\log n)\).

Kết luận này không nói rằng mọi thuật toán sắp xếp đều cần \(n\log n\) phép toán. Chẳng hạn, counting sort có thể chạy trong \(O(n+k)\) thời gian khi các khóa là số nguyên thuộc miền nhỏ từ \(0\) đến \(k-1\), với giả định mô hình cho phép truy cập mảng theo chỉ số. Thuật toán này khai thác cấu trúc miền giá trị thay vì chỉ so sánh các khóa, nên không mâu thuẫn với cận dưới dành riêng cho mô hình sắp xếp bằng so sánh.

### Tìm kiếm: đặc điểm đầu vào làm thay đổi độ khó

Với một mảng chưa sắp xếp gồm \(n\) phần tử, nếu cần xác định một giá trị có xuất hiện hay không, linear search có thời gian xấu nhất \(O(n)\). Trong trường hợp xấu nhất, thuật toán phải kiểm tra đến phần tử cuối cùng. Hơn nữa, với mô hình chỉ có thể biết thông tin về một vị trí bằng cách kiểm tra vị trí đó, một thuật toán bất kỳ cũng có thể phải xem xét cả \(n\) phần tử trước khi kết luận. Vì thế, cận dưới là \(\Omega(n)\), và độ phức tạp trường hợp xấu nhất của biến thể tìm kiếm này là \(\Theta(n)\).

Nếu mảng đã được sắp xếp, ta có thể dùng binary search. Mỗi lần so sánh loại bỏ khoảng một nửa phạm vi còn có thể chứa giá trị cần tìm, nên thuật toán cần \(O(\log n)\) phép so sánh. Đồng thời, có \(n+1\) vị trí chèn khác nhau mà một giá trị không xuất hiện có thể thuộc về. Một cây quyết định phải phân biệt được các khả năng đó, nên chiều cao của cây cần ít nhất \(\log_2(n+1)=\Omega(\log n)\). Do đó, tìm kiếm trong mảng đã sắp xếp có độ phức tạp trường hợp xấu nhất \(\Theta(\log n)\) trong mô hình so sánh.

Hai ví dụ tìm kiếm có cùng mục tiêu đầu ra nhưng khác điều kiện đầu vào: một mảng bất kỳ và một mảng đã sắp xếp. Điều kiện đầu vào là một phần của đặc tả bài toán. Khi so sánh độ khó, cần nêu rõ các điều kiện đó.

## 4. Mô hình tính toán và cách đo chi phí

Không có một con số “độ khó” duy nhất cho mọi góc nhìn. Kết quả phụ thuộc vào tài nguyên và mô hình được chọn.

**Thời gian** thường được ước lượng bằng số phép toán cơ bản. Trong mô hình RAM, một số phép toán trên từ máy được giả định có chi phí hằng số. Trong mô hình so sánh, ta đếm số lần so sánh khóa. Hai mô hình có thể dẫn đến những cận khác nhau, như ví dụ counting sort.

**Bộ nhớ** có thể là tổng dung lượng bộ nhớ cần dùng hoặc bộ nhớ phụ ngoài vùng lưu đầu vào. Khi báo cáo độ phức tạp không gian, cần nói rõ đang tính loại nào. Một thuật toán có thể nhanh hơn nhưng cần thêm mảng phụ; thuật toán khác có thể tiết kiệm bộ nhớ nhưng thực hiện nhiều phép toán hơn.

**Chi phí I/O** đếm số lần chuyển khối dữ liệu giữa bộ nhớ chính và thiết bị lưu trữ. Với dữ liệu lớn hơn nhiều so với RAM, số lần đọc ghi khối có thể quan trọng hơn số phép toán CPU.

**Chi phí song song** cần phân biệt tổng công việc và thời gian thực hiện song song. Tổng công việc phản ánh tổng lượng phép tính; thời gian song song còn phụ thuộc vào số bộ xử lý, khả năng chia việc và phần công việc bắt buộc phải thực hiện tuần tự.

**Chi phí truyền thông** có thể là số bit hoặc số thông điệp phải trao đổi giữa các tiến trình hay máy tính. Với thuật toán phân tán, chi phí truyền thông đôi khi chi phối thời gian hoàn thành dù lượng tính toán tại mỗi máy không lớn.

Ngoài ra, cần phân biệt ba khái niệm thường bị nhầm lẫn:

- **Trung bình theo đầu vào** lấy kỳ vọng trên một phân phối các trường hợp đầu vào. Kết quả phụ thuộc vào phân phối đó.
- **Khấu hao (amortized analysis)** giới hạn chi phí trung bình trên một chuỗi thao tác, kể cả khi chuỗi thao tác được chọn theo cách bất lợi. Phân tích khấu hao không cần giả định xác suất đầu vào.
- **Thời gian đo thực nghiệm** là thời gian chạy của một cài đặt cụ thể trên dữ liệu và môi trường cụ thể. Nó chịu ảnh hưởng của phần cứng, bộ nhớ đệm, trình biên dịch, hệ điều hành và tải hệ thống.

Phân tích tiệm cận cho biết tốc độ tăng trưởng khi kích thước đầu vào lớn. Đo thực nghiệm giúp kiểm tra hiệu năng thực tế và phát hiện điểm nghẽn. Hai cách tiếp cận bổ sung cho nhau, nhưng một loạt phép đo không thể thay thế chứng minh cận dưới cho mọi thuật toán.

## 5. Kích thước đầu vào phải được xác định đúng

Ký hiệu \(n\) không phải lúc nào cũng là giá trị số học của dữ liệu. Trong phân tích độ phức tạp, kích thước đầu vào thường là số bit cần để mã hóa đầu vào hoặc một tham số đo quy mô dữ liệu được nêu rõ.

Ví dụ, một số nguyên dương \(N\) được biểu diễn nhị phân cần khoảng \(\log_2 N\) bit. Nếu thuật toán thực hiện \(N\) vòng lặp, thời gian là \(O(N)\) theo giá trị số học của \(N\), nhưng là cấp số mũ theo số bit đầu vào \(L=\lceil\log_2(N+1)\rceil\), vì \(N\) có thể lớn đến cỡ \(2^L\). Đây là lý do cần nêu rõ tham số đang dùng.

Một thuật toán có thời gian đa thức theo giá trị số học của tham số nhưng có thể tăng theo cấp số mũ theo độ dài mã hóa nhị phân thường được gọi là có thời gian **giả đa thức** (pseudo-polynomial). Ví dụ, thuật toán quy hoạch động cho bài toán ba lô có thể chạy trong \(O(nW)\), với \(n\) là số món đồ và \(W\) là sức chứa. Nếu \(W\) được mã hóa bằng nhị phân, \(W\) có thể lớn theo cấp số mũ so với số bit dùng để biểu diễn nó. Vì vậy, không nên chỉ nhìn vào biểu thức \(O(nW)\) rồi kết luận thuật toán có thời gian đa thức theo độ dài đầu vào.

## 6. Độ khó bài toán và các lớp độ phức tạp

Trong lý thuyết tính toán, người ta còn phân loại các họ bài toán dựa trên tài nguyên cần thiết để giải chúng. Chẳng hạn, lớp \(P\) gồm các bài toán quyết định có thuật toán tất định chạy trong thời gian đa thức theo độ dài đầu vào; lớp \(NP\) gồm các bài toán quyết định mà một lời giải chứng nhận có thể được kiểm tra trong thời gian đa thức.

Các khái niệm như NP-hard và NP-complete mô tả quan hệ độ khó giữa các bài toán thông qua phép quy dẫn. Chúng không phải là nhãn cho tốc độ của một chương trình cụ thể. Một chương trình giải một bài toán NP-hard có thể chạy nhanh trên nhiều đầu vào thực tế, nhưng điều đó không tự chứng minh rằng mọi trường hợp đều có thuật toán đa thức.

Khi phát biểu một kết quả về độ khó, cần ghi rõ bài toán đang xét, cách mã hóa đầu vào, mô hình tính toán, tài nguyên và phạm vi thuật toán được phép. Chẳng hạn, “sắp xếp cần \(\Omega(n\log n)\)” là phát biểu thiếu điều kiện nếu không nói đó là cận dưới cho sắp xếp bằng so sánh trong trường hợp xấu nhất.

## 7. Quy trình phân tích và cách trình bày kết luận

Khi đánh giá một lời giải, có thể thực hiện theo trình tự sau:

1. **Đặc tả bài toán:** xác định đầu vào, đầu ra, các điều kiện và yêu cầu đúng đắn.
2. **Xác định kích thước đầu vào:** nêu rõ \(n\) đo số phần tử, số bit, số đỉnh, dung lượng dữ liệu hay tham số nào khác.
3. **Chọn tài nguyên và mô hình:** xác định đang đếm thời gian, bộ nhớ, I/O, công việc song song hay truyền thông; nêu mô hình tính toán tương ứng.
4. **Phân tích thuật toán cụ thể:** chứng minh tính đúng đắn, đếm phép toán hoặc dung lượng bộ nhớ, rồi xác định trường hợp tốt nhất, xấu nhất, trung bình hoặc khấu hao phù hợp.
5. **Tìm cận dưới của bài toán:** dùng lập luận phù hợp với mô hình, chẳng hạn cây quyết định, đối thủ, thông tin cần phân biệt hoặc phép quy dẫn.
6. **So sánh hai cận:** nếu cận trên và cận dưới cùng bậc, có thể kết luận độ phức tạp chặt và đánh giá thuật toán là tối ưu tiệm cận trong phạm vi đã nêu.

Một kết luận rõ ràng nên gắn thuật toán với điều kiện và bằng chứng. Ví dụ: “Merge sort sắp xếp \(n\) phần tử trong \(O(n\log n)\) phép so sánh ở trường hợp xấu nhất. Mọi thuật toán sắp xếp bằng so sánh cần \(\Omega(n\log n)\) phép so sánh ở trường hợp xấu nhất, vì vậy merge sort là tối ưu tiệm cận theo số phép so sánh trong mô hình này.” Câu đầu mô tả chi phí của thuật toán; câu sau nêu cận dưới của bài toán; kết luận tối ưu chỉ xuất hiện khi hai kết quả được đặt cạnh nhau.

Điều cần tránh là suy rộng kết quả của một cài đặt thành giới hạn của cả bài toán. Phân tích thuật toán trả lời cách giải đang chọn tiêu tốn bao nhiêu tài nguyên. Phân tích độ khó bài toán trả lời giới hạn tốt nhất mà mọi cách giải đúng có thể đạt được trong những giả định đã xác định. Cả hai góc nhìn đều cần thiết để đánh giá một giải pháp có hiệu quả và có gần mức tối ưu hay không.
