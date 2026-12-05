# Chọn mô hình theo mục tiêu phân tích và công bố rõ giả định

Một kết luận như “thuật toán chạy trong \(O(n\log n)\)” chỉ có ý nghĩa khi người đọc biết ta đang đếm điều gì và đang giả định máy tính hoạt động ra sao. Một thuật toán có thể được đánh giá bằng số phép so sánh, số phép toán trên từ máy, số thao tác bit, số lần truyền khối dữ liệu, tổng công việc của các bộ xử lý hoặc thời gian đo trên một hệ thống cụ thể. Mỗi cách nhìn trả lời một câu hỏi khác nhau.

**Mô hình tính toán** xác định những thao tác mà thuật toán được phép thực hiện và cách biểu diễn dữ liệu. **Mô hình chi phí** quy định mỗi thao tác hoặc mỗi loại tài nguyên được tính như thế nào. Chọn đúng mô hình giúp kết quả phân tích phù hợp với mục tiêu; công bố đầy đủ giả định giúp người khác kiểm tra, tái sử dụng và so sánh kết quả.

Bài học này thuộc chương **Mô hình tính chi phí** của module phân tích thuật toán. Nội dung đặt việc chọn mô hình trong bối cảnh rộng hơn: đánh giá tính đúng đắn, thời gian, bộ nhớ, độ tăng trưởng tiệm cận, xác suất, khấu hao, cận dưới, I/O, xử lý song song và đo thực nghiệm.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt mô hình tính toán, mô hình chi phí, đại lượng đo và kích thước đầu vào.
- Chọn mô hình phù hợp với câu hỏi phân tích và đặc điểm dữ liệu.
- Xác định thao tác cơ bản, đơn vị chi phí, cách biểu diễn số và các giả định về bộ nhớ.
- Biết khi nào cần dùng mô hình RAM, chi phí theo bit, word RAM, mô hình I/O, mô hình song song hoặc đo thực nghiệm.
- Phân biệt thời gian xấu nhất, trung bình theo phân phối đầu vào, thời gian kỳ vọng và chi phí khấu hao.
- Trình bày nhiều tham số đầu vào và nhiều loại tài nguyên mà không gộp chúng một cách tùy tiện.
- Viết kết luận có thể kiểm chứng bằng cách nêu rõ mô hình, giả định, phạm vi và giới hạn.

## 2. Mô hình là một phần của phát biểu phân tích

Một thuật toán không tự mang theo một con số thời gian duy nhất. Chi phí phụ thuộc vào đầu vào, cách biểu diễn, tập thao tác, phần cứng được trừu tượng hóa và đại lượng ta muốn đo.

Có thể mô tả một phát biểu phân tích bằng các thành phần sau:

1. **Bài toán và thuật toán:** thuật toán phải giải nhiệm vụ nào, với yêu cầu đúng đắn nào?
2. **Họ đầu vào:** dữ liệu nào được phép xuất hiện, và kích thước được đo bằng tham số nào?
3. **Biểu diễn dữ liệu:** số nguyên có bao nhiêu bit, đồ thị dùng danh sách kề hay ma trận kề, chuỗi dùng mã hóa nào?
4. **Mô hình tính toán:** RAM, word RAM, mô hình bit, mô hình I/O hay mô hình song song?
5. **Quy tắc tính chi phí:** phép so sánh, phép cộng, đọc một từ hoặc truyền một khối tốn bao nhiêu?
6. **Tài nguyên được đo:** thời gian, bộ nhớ, số phép toán, số lần I/O, work, span hay một đại lượng khác?
7. **Loại bảo đảm:** trường hợp xấu nhất, tốt nhất, trung bình theo phân phối, kỳ vọng hay khấu hao?
8. **Phạm vi kết luận:** kết quả đúng với kích thước nào, giả định nào và giới hạn nào?

Ta có thể biểu diễn chi phí của một lần chạy trên đầu vào \(x\) bằng:

\[
C(x)=\sum_{j=1}^{k(x)}c(op_j,\ state_j),
\]

trong đó \(op_j\) là thao tác thứ \(j\), \(state_j\) là trạng thái liên quan khi thao tác diễn ra và \(c\) là hàm chi phí do mô hình quy định. Trong mô hình đơn vị, \(c=1\) cho mỗi thao tác cơ bản. Trong mô hình khác, chi phí có thể phụ thuộc độ dài toán hạng, số từ được xử lý hoặc số khối dữ liệu truyền.

Vì vậy, một kết quả \(O(n)\) không đầy đủ nếu chưa biết \(n\) là gì và mỗi bước được tính theo quy tắc nào. Số thao tác có thể tuyến tính theo số phần tử nhưng không tuyến tính theo tổng số bit, số lần truyền đĩa hoặc thời gian thực tế.

## 3. Bắt đầu từ câu hỏi cần trả lời

Không nên chọn mô hình chỉ vì mô hình đó quen thuộc. Hãy bắt đầu bằng việc xác định mục tiêu.

| Mục tiêu phân tích | Câu hỏi chính | Mô hình hoặc đại lượng thường phù hợp |
|---|---|---|
| So sánh cấu trúc thuật toán tổng quát | Số thao tác tăng thế nào theo đầu vào? | RAM hoặc word RAM |
| Xử lý số nguyên lớn, số chính xác | Chi phí phụ thuộc số bit ra sao? | Mô hình chi phí theo bit |
| Sắp xếp hoặc tìm kiếm dựa trên phép so sánh | Cần bao nhiêu phép so sánh? | Mô hình so sánh |
| Dữ liệu lớn hơn bộ nhớ chính | Cần bao nhiêu lần đọc/ghi khối? | Mô hình I/O hoặc ngoài bộ nhớ |
| Tận dụng nhiều lõi hoặc bộ xử lý | Tổng công việc và đường phụ thuộc dài bao nhiêu? | Mô hình song song, work và span |
| Cấu trúc dữ liệu có thao tác đắt không thường xuyên | Tổng chi phí của cả chuỗi thao tác là bao nhiêu? | Phân tích khấu hao |
| Thuật toán có lựa chọn ngẫu nhiên | Chi phí kỳ vọng hoặc xác suất vượt ngưỡng là bao nhiêu? | Mô hình xác suất |
| So sánh triển khai trên máy thật | Chương trình chạy nhanh đến đâu trong môi trường mục tiêu? | Benchmark và đo thực nghiệm |

Một mô hình có thể phù hợp cho câu hỏi lý thuyết nhưng chưa đủ cho quyết định triển khai. Ngược lại, số đo trên một máy cụ thể hữu ích cho kỹ sư nhưng không tự chứng minh một cận tiệm cận cho mọi đầu vào.

## 4. Xác định đúng kích thước đầu vào

Chọn mô hình mà không xác định kích thước đầu vào dễ dẫn đến kết luận sai. Kích thước không phải lúc nào cũng chỉ là số phần tử.

### 4.1. Một tham số hoặc nhiều tham số

Với mảng có \(n\) phần tử, \(n\) thường là tham số tự nhiên. Với đồ thị, hai tham số quan trọng là:

- \(V\): số đỉnh.
- \(E\): số cạnh.

Nếu dùng danh sách kề, duyệt toàn bộ đỉnh và cạnh thường cần \(O(V+E)\) thao tác. Nếu dùng ma trận kề, duyệt toàn bộ ô có thể cần \(O(V^2)\). Việc chỉ viết \(O(n)\) sẽ che mất cấu trúc dữ liệu và quan hệ giữa hai tham số.

Với ma trận \(r\times c\), nên giữ cả số hàng \(r\) và số cột \(c\) khi chúng có thể thay đổi độc lập. Với thuật toán xử lý \(m\) truy vấn trên dữ liệu có \(n\) phần tử, tổng chi phí có thể phụ thuộc cả \(n\) và \(m\).

Không nên thay nhiều tham số bằng một ký hiệu duy nhất nếu phép thay đó làm mất thông tin. Chỉ dùng một tham số tổng hợp khi đã nêu rõ quan hệ giữa các tham số.

### 4.2. Số phần tử và số bit

Xét một số nguyên \(N\). Độ dài biểu diễn nhị phân của nó là:

\[
b=\lfloor\log_2 N\rfloor+1
\]

với \(N>0\). Một thuật toán có thể thực hiện một số lượng phép toán tỷ lệ với số phần tử, nhưng mỗi phép toán trên số nguyên lớn lại tốn thời gian phụ thuộc \(b\).

Ví dụ, cộng \(n\) số nguyên, mỗi số có tối đa \(b\) bit, trong mô hình từ máy có thể cần \(O(n)\) phép cộng nếu mỗi số vừa trong một từ. Trong mô hình bit, đọc và cộng các số có độ dài \(b\) bit có thể cần \(O(nb)\) thao tác bit theo một cận đơn giản; độ dài của tổng trung gian cũng phải được xét.

Với văn bản, số ký tự và số byte có thể khác nhau do mã hóa. Với dữ liệu nén, kích thước tệp và kích thước sau giải nén cũng khác nhau. Phải dùng đúng đại lượng mà thuật toán thực sự xử lý.

### 4.3. Họ đầu vào và ràng buộc dữ liệu

Ngoài kích thước, cần nêu các đặc điểm có thể ảnh hưởng đến chi phí:

- Dữ liệu đã sắp xếp hay theo thứ tự tùy ý.
- Đồ thị thưa hay dày.
- Số nguyên thuộc miền nhỏ hay có độ dài tùy ý.
- Chuỗi có ký tự từ bảng chữ cái cố định hay mã Unicode nhiều byte.
- Dữ liệu có trùng lặp hay tất cả khóa đều phân biệt.
- Tập truy vấn có phân bố đều hay tập trung vào một vùng dữ liệu.

Những đặc điểm này có thể làm thay đổi số thao tác thực tế, trường hợp tốt nhất, kỳ vọng hoặc hiệu quả của cache. Nếu kết quả chỉ đúng cho một họ đầu vào, phải mô tả họ đó.

## 5. Xác định thao tác cơ bản và cách tính chi phí

Sau khi xác định đầu vào, hãy nêu thao tác nào được xem là đơn vị. Một số lựa chọn phổ biến:

- **Số phép so sánh:** phù hợp khi giới hạn thông tin mà thuật toán thu được thông qua so sánh.
- **Số phép toán từ máy:** phù hợp khi dữ liệu vừa trong từ và các thao tác từ được xem là hằng số.
- **Số thao tác bit:** phù hợp khi độ dài biểu diễn là yếu tố quan trọng.
- **Số lần truy cập bộ nhớ:** hữu ích khi muốn nghiên cứu lưu lượng đọc/ghi.
- **Số lần truyền khối I/O:** phù hợp với dữ liệu ngoài bộ nhớ.
- **Work và span:** phù hợp với thuật toán song song.
- **Thời gian đồng hồ:** phù hợp khi đo triển khai trong môi trường đã xác định.

Không phải mọi phép toán đều có chi phí như nhau. Trong một mô hình chi tiết hơn, ta có thể dùng chi phí có trọng số:

\[
C=\alpha N_{\mathrm{read}}
+\beta N_{\mathrm{write}}
+\gamma N_{\mathrm{compare}}
+\delta N_{\mathrm{arith}},
\]

trong đó \(N_{\mathrm{read}}\), \(N_{\mathrm{write}}\), \(N_{\mathrm{compare}}\) và \(N_{\mathrm{arith}}\) là số thao tác từng loại; các hệ số biểu thị chi phí tương đối theo mô hình.

Nếu tất cả hệ số là hằng số dương độc lập với \(n\), việc thay đổi trọng số thường không làm thay đổi bậc tiệm cận của tổng một số loại thao tác cố định. Tuy nhiên, trọng số có thể ảnh hưởng mạnh đến thời gian thực tế và lựa chọn triển khai. Nếu chi phí thao tác phụ thuộc kích thước toán hạng hoặc vị trí dữ liệu, không thể đơn giản xem mọi trọng số là hằng số.

### 5.1. Ví dụ: tìm phần tử trong mảng

Nếu chỉ số của phần tử đã biết, đọc \(A[i]\) là một lần truy cập theo địa chỉ. Trong RAM hoặc word RAM, thao tác đó có chi phí \(O(1)\) theo giả định địa chỉ hợp lệ và phần tử vừa trong từ.

Nếu cần tìm giá trị \(x\) trong mảng chưa sắp xếp, thuật toán tìm kiếm tuyến tính có thể phải đọc \(n\) phần tử. Thời gian xấu nhất là \(\Theta(n)\) lần so sánh và đọc phần tử.

Hai nhiệm vụ cùng dùng mảng và truy cập RAM nhưng có số thao tác khác nhau. Mô hình không thay thế việc xác định thuật toán đang thực hiện.

## 6. Chọn giữa RAM, word RAM và mô hình chi phí theo bit

Ba cách nhìn này thường xuất hiện trong phân tích tuần tự, nhưng có các giả định khác nhau.

### 6.1. RAM đơn vị

Mô hình RAM đơn vị xem mỗi thao tác cơ bản trên toán hạng hợp lệ là có chi phí hằng số. Nó hữu ích khi quan tâm đến số thao tác ở mức trừu tượng và dữ liệu có thể được xem như các giá trị máy.

Khi dùng mô hình này, hãy nêu những phép toán được tính hằng số. Không nên ngầm giả định một phép toán trên số nguyên dài tùy ý cũng có chi phí hằng số.

### 6.2. Word RAM

Word RAM chia bộ nhớ thành các từ, mỗi từ có \(w\) bit. Các phép toán được định nghĩa trên một từ hoặc một số cố định từ thường được tính \(O(1)\). Mô hình này phù hợp với nhiều thuật toán xử lý số nguyên máy, chỉ số, con trỏ và thao tác bit.

Cần nêu quan hệ giữa \(w\) và kích thước đầu vào. Chẳng hạn, nếu \(w=\Theta(\log n)\), một từ có thể chứa địa chỉ của \(O(n^c)\) ô nhớ với \(c\) là hằng số thích hợp. Nếu dữ liệu vượt quá một từ, phải tính số từ cần xử lý.

### 6.3. Mô hình chi phí theo bit

Mô hình bit tính chi phí theo số bit cần đọc, ghi hoặc xử lý. Đây là lựa chọn phù hợp khi các số có thể lớn tùy ý, khi độ dài biểu diễn thay đổi theo đầu vào hoặc khi độ chính xác số học là một phần của yêu cầu.

Ví dụ, cộng hai số \(b\) bit bằng thuật toán nhị phân cơ bản cần \(O(b)\) thao tác bit. Nhân hai số \(b\) bit bằng phương pháp phổ thông cần \(O(b^2)\) phép toán bit. Nếu bài toán yêu cầu số học chính xác trên các số rất lớn, mô hình bit thường mô tả chi phí sát hơn mô hình đơn vị.

### 6.4. Ví dụ chọn mô hình cho phép tính số lớn

Giả sử cần cộng \(n\) số nguyên có tối đa \(b\) bit.

| Câu hỏi | Giả định | Cách báo cáo |
|---|---|---|
| Số phép cộng trên từ máy | Mỗi số vừa trong một từ, phép cộng từ có chi phí hằng số | \(O(n)\) phép cộng từ |
| Chi phí xử lý biểu diễn nhị phân | Mỗi toán hạng có tối đa \(b\) bit | Cận đơn giản \(O(nb)\) thao tác bit, cộng thêm việc xét độ dài tổng trung gian |
| Thời gian trên một máy cụ thể | Kiểu số, trình biên dịch và CPU đã xác định | Benchmark với dữ liệu có độ dài bit được ghi rõ |

Một kết luận chỉ nêu “\(O(n)\)” mà không nói phép cộng đang diễn ra trên từ máy hay trên số nguyên dài sẽ dễ gây hiểu nhầm.

## 7. Chọn mô hình cho bộ nhớ, cache và I/O

Thời gian CPU không phải lúc nào cũng là tài nguyên chi phối. Khi dữ liệu lớn hoặc cách truy cập bộ nhớ ảnh hưởng mạnh đến hiệu năng, cần chọn mô hình phù hợp.

### 7.1. Bộ nhớ phụ trợ và bộ nhớ đỉnh

Nếu câu hỏi là thuật toán cần thêm bao nhiêu dung lượng, hãy phân biệt:

- Bộ nhớ đầu vào: vùng chứa dữ liệu ban đầu.
- Bộ nhớ phụ trợ: vùng nhớ thêm ngoài đầu vào.
- Bộ nhớ đỉnh: lượng bộ nhớ đồng thời lớn nhất trong quá trình chạy.
- Tổng lượng cấp phát: tổng kích thước các vùng nhớ được cấp phát trong toàn bộ quá trình, kể cả vùng đã giải phóng.

Cũng cần chọn đơn vị: bit, byte, từ máy hay số ô nhớ. Nếu báo cáo \(O(1)\) bộ nhớ phụ trợ, hãy nói rõ có tính ngăn xếp đệ quy và vùng đệm hay không.

### 7.2. Mô hình cache

RAM cơ bản xem mỗi lần truy cập ô nhớ có chi phí bằng nhau. Trên máy thật, cache giữ các khối dữ liệu được dùng gần đây. Thuật toán truy cập tuần tự thường tận dụng tính cục bộ tốt hơn thuật toán truy cập rời rạc.

Nếu muốn so sánh hai cách duyệt ma trận, có thể cần xem xét thứ tự hàng/cột, kích thước dòng cache và số lần cache miss. Khi đó, mô hình cache hoặc đo thực nghiệm có kiểm soát sẽ phù hợp hơn việc chỉ đếm phép cộng.

### 7.3. Mô hình I/O

Với dữ liệu lớn hơn bộ nhớ chính, một mô hình I/O thường dùng hai tham số:

- \(M\): dung lượng bộ nhớ trong, tính theo số phần tử hoặc từ.
- \(B\): số phần tử hoặc từ được truyền trong một khối.

Chi phí được đo bằng số lần đọc hoặc ghi khối giữa bộ nhớ ngoài và bộ nhớ trong. Quét tuần tự \(n\) phần tử được bố trí liên tục thường cần \(\Theta(1+n/B)\) lần truyền khối, khi các giả định về bộ nhớ và cách đọc khối được đáp ứng.

Mô hình này giúp phân biệt thuật toán dùng nhiều phép toán CPU với thuật toán cần nhiều lần truy cập lưu trữ. Nếu hệ thống bị giới hạn bởi I/O, giảm số lần truyền khối có thể quan trọng hơn giảm một số phép tính số học.

## 8. Chọn mô hình cho thuật toán song song

RAM tuần tự đếm một chuỗi thao tác của một bộ xử lý. Khi có nhiều bộ xử lý, cần thêm các đại lượng:

- **Work \(W(n)\):** tổng số thao tác của tất cả tiến trình hoặc bộ xử lý.
- **Span \(S(n)\):** độ dài đường phụ thuộc dài nhất trong đồ thị tính toán.
- **Số bộ xử lý \(P\):** mức tài nguyên song song sẵn có.
- **Chi phí truyền thông và đồng bộ:** thời gian hoặc số thao tác cần để trao đổi dữ liệu và phối hợp.

Trong mô hình lập lịch lý tưởng, thời gian song song không thể nhỏ hơn:

\[
T_P(n)\ge \max\left(\frac{W(n)}{P},S(n)\right).
\]

Với các giả định lập lịch thích hợp, định lý work-span cho một cận trên thường được viết dưới dạng:

\[
T_P(n)=O\left(\frac{W(n)}{P}+S(n)\right).
\]

Các công thức này chưa tính đầy đủ mọi chi phí truyền thông, tranh chấp bộ nhớ, đồng bộ và chi phí khởi tạo. Nếu các yếu tố đó quan trọng, mô hình cần bổ sung chúng hoặc kết hợp đo thực nghiệm.

Một thuật toán có work thấp nhưng span lớn có thể không tăng tốc tốt khi tăng số bộ xử lý. Vì vậy, chỉ báo cáo số thao tác tuần tự không đủ để đánh giá khả năng song song.

## 9. Chọn mô hình xác suất và khấu hao

Không phải mọi phép lấy trung bình đều có cùng ý nghĩa.

### 9.1. Trung bình theo phân phối đầu vào

Với thuật toán xác định, thời gian trung bình phụ thuộc phân phối đầu vào. Nếu \(X_n\) là đầu vào ngẫu nhiên theo phân phối \(D_n\), có thể xét:

\[
\mathbb{E}_{X_n\sim D_n}[T(X_n)].
\]

Phải nêu phân phối \(D_n\). Giả định dữ liệu phân bố đều, phân phối thực tế thu thập từ người dùng hoặc phân phối theo một mô hình xác suất cụ thể có thể dẫn đến kết quả khác nhau.

### 9.2. Kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán

Nếu thuật toán tự chọn pivot hoặc lấy mẫu ngẫu nhiên, giữ đầu vào cố định vẫn có thể có nhiều lần chạy với chi phí khác nhau. Khi đó, cần xét kỳ vọng theo các lựa chọn ngẫu nhiên của thuật toán:

\[
\mathbb{E}_{R}[T(x,R)].
\]

Kết quả kỳ vọng không bảo đảm mọi lần chạy đều có chi phí bằng giá trị trung bình. Nếu cần bảo đảm xác suất cao hoặc cận xác suất vượt ngưỡng, phải phân tích thêm phân phối hoặc cận đuôi.

### 9.3. Phân tích khấu hao

Phân tích khấu hao giới hạn tổng chi phí của một chuỗi thao tác hợp lệ. Nó không cần giả định xác suất. Một thao tác riêng lẻ có thể đắt, nhưng tổng chi phí của \(m\) thao tác có thể được chứng minh là \(O(m)\), từ đó có chi phí khấu hao \(O(1)\) trên mỗi thao tác.

Khi chọn mô hình, hãy hỏi: muốn lấy trung bình theo xác suất hay muốn chứng minh cận tổng chi phí cho mọi chuỗi thao tác? Hai mục tiêu này khác nhau.

## 10. Kết hợp phân tích lý thuyết với đo thực nghiệm

Phân tích lý thuyết và benchmark bổ sung cho nhau. Phân tích lý thuyết giải thích sự tăng trưởng theo mô hình đã chọn. Benchmark cho biết một triển khai cụ thể hoạt động thế nào trên phần cứng, dữ liệu và môi trường cụ thể.

### 10.1. Câu hỏi benchmark phải trả lời

Trước khi đo, hãy xác định:

- Chương trình và phiên bản mã nguồn nào được đo?
- Dữ liệu đầu vào được sinh ra hoặc lấy từ đâu?
- Kích thước, phân phối và cấu trúc dữ liệu là gì?
- Đo thời gian CPU, thời gian đồng hồ thực (wall-clock), bộ nhớ đỉnh hay số lần I/O?
- Có tính thời gian đọc tệp, phân tích đầu vào, cấp phát bộ nhớ và ghi kết quả không?
- Môi trường phần cứng, hệ điều hành, trình biên dịch và cờ tối ưu hóa là gì?
- Số lần lặp và cách tổng hợp kết quả ra sao?

Không nên thay đổi nhiều yếu tố cùng lúc nếu mục tiêu là xác định nguyên nhân khác biệt hiệu năng.

### 10.2. Thiết kế phép đo có thể lặp lại

Một quy trình đo thực tế có thể gồm:

1. Xác định trước tập kích thước và loại dữ liệu cần thử.
2. Tạo dữ liệu đúng với họ đầu vào đã công bố.
3. Chạy bước làm nóng nếu môi trường có JIT, cache hoặc trạng thái khởi tạo ảnh hưởng đến lần chạy đầu.
4. Đo nhiều lần với cùng điều kiện, ghi lại cả dữ liệu thô.
5. Báo cáo trung vị hoặc phân vị phù hợp; nếu cần, báo cáo thêm trung bình và độ phân tán.
6. Tách thời gian khởi tạo, nạp dữ liệu và xử lý nếu chúng trả lời các câu hỏi khác nhau.
7. Ghi lại cấu hình máy, phiên bản phần mềm và cách biên dịch.

Một benchmark đáng tin cậy cần tránh kết luận từ một lần chạy đơn lẻ. Khi thời gian đo rất ngắn, nhiễu từ hệ điều hành, tiến trình nền và độ phân giải đồng hồ có thể chiếm phần lớn kết quả.

### 10.3. Vì sao benchmark không thay thế chứng minh?

Một benchmark chỉ quan sát hữu hạn đầu vào và một môi trường cụ thể. Nó không chứng minh thuật toán có cận \(O(n\log n)\) cho mọi đầu vào, cũng không chứng minh không tồn tại trường hợp xấu hơn.

Ngược lại, một cận lý thuyết có thể không dự đoán chính xác tốc độ trên dữ liệu nhỏ vì hệ số hằng, chi phí cấp phát, cache hoặc cách triển khai. Cách làm tốt là dùng phân tích để hiểu cơ chế tăng trưởng và dùng đo thực nghiệm để đánh giá triển khai trong bối cảnh mục tiêu.

## 11. Ví dụ tổng hợp: chọn mô hình cho thuật toán sắp xếp

Giả sử cần sắp xếp \(n\) phần tử. Cùng một nhiệm vụ có thể được phân tích theo nhiều mục tiêu:

| Mục tiêu | Cần nêu | Kết quả có thể báo cáo |
|---|---|---|
| Giới hạn thông tin qua so sánh | Khóa chỉ được kiểm tra bằng phép so sánh; khóa phân biệt nếu dùng cận dưới chuẩn | Số phép so sánh và cận dưới trong mô hình so sánh |
| Phân tích thời gian tuần tự | RAM hoặc word RAM; chi phí đọc, ghi, so sánh và thao tác trên từ | Số thao tác và độ phức tạp thời gian |
| Sắp xếp số nguyên có miền khóa giới hạn | Miền giá trị, số bit khóa, tập phép toán từ máy | Chi phí theo số phần tử và kích thước miền khóa |
| Sắp xếp tệp lớn hơn bộ nhớ | Dung lượng bộ nhớ \(M\), kích thước khối \(B\), cách truyền khối | Số lần I/O |
| Sắp xếp trên nhiều lõi | Work, span, số bộ xử lý và chi phí giao tiếp | Cận thời gian song song và mức tăng tốc |
| Chọn thư viện cho ứng dụng | Phân phối dữ liệu, phần cứng, trình biên dịch, bộ nhớ và phép đo | Benchmark có thể lặp lại |

Không thể so sánh trực tiếp số phép so sánh của một thuật toán với số lần I/O của thuật toán khác như thể chúng cùng đơn vị. Cũng không thể dùng cận dưới của mô hình so sánh để khẳng định một thuật toán dựa trên phép toán số nguyên đặc biệt không thể nhanh hơn.

Mỗi mô hình nên được xem như một góc nhìn có điều kiện. Khi các điều kiện khác nhau, cần diễn đạt kết luận riêng thay vì trộn chúng thành một con số duy nhất.

## 12. Mẫu công bố giả định

Một báo cáo phân tích nên giúp người đọc tái dựng được phép đếm. Có thể dùng mẫu sau và lược bỏ các mục không liên quan:

~~~text
Bài toán:
Thuật toán và yêu cầu đúng đắn:

Họ đầu vào:
- Tham số kích thước:
- Ràng buộc hoặc phân phối dữ liệu:
- Cách biểu diễn dữ liệu:

Mô hình tính toán:
- RAM / word RAM / chi phí bit / I/O / song song / mô hình khác:
- Kích thước từ hoặc dung lượng bộ nhớ nếu có:

Mô hình chi phí:
- Các thao tác được tính là cơ bản:
- Chi phí của thao tác có phụ thuộc kích thước toán hạng hay không:
- Đơn vị đo:

Tài nguyên:
- Thời gian / bộ nhớ / số phép toán / I/O / work / span:

Loại bảo đảm:
- Tốt nhất / xấu nhất / trung bình / kỳ vọng / khấu hao:

Kết quả:
- Cận tiệm cận:
- Điều kiện áp dụng:

Đo thực nghiệm (nếu có):
- Phần cứng và phần mềm:
- Dữ liệu và số lần chạy:
- Cách tổng hợp số đo:

Giới hạn:
- Những chi phí hoặc trường hợp chưa được mô hình hóa:
~~~

Mẫu này không phải thủ tục hình thức bắt buộc cho mọi bài toán. Mục tiêu là làm lộ ra những giả định có thể ảnh hưởng đến kết luận. Một phát biểu ngắn vẫn có thể đầy đủ nếu nó nêu được các thông tin cốt yếu.

## 13. Những lỗi thường gặp khi chọn mô hình

- **Chọn mô hình trước khi xác định mục tiêu.** Hãy hỏi muốn giới hạn số phép so sánh, thời gian CPU, I/O hay thời gian thực tế.
- **Dùng một tham số kích thước cho dữ liệu nhiều chiều.** Đồ thị, ma trận và chuỗi truy vấn có thể cần nhiều tham số độc lập.
- **Đánh đồng số phần tử với số bit.** Số nguyên lớn và văn bản mã hóa có chi phí phụ thuộc độ dài biểu diễn.
- **Không nêu tập thao tác cơ bản.** Một kết luận về thời gian cần cho biết phép cộng, so sánh, truy cập bộ nhớ hoặc phép toán đặc biệt được tính thế nào.
- **Coi mọi truy cập bộ nhớ có chi phí thực tế như nhau.** RAM cơ bản bỏ qua cache và tính cục bộ; khi chúng quan trọng, cần mô hình hoặc phép đo khác.
- **Dùng RAM cho dữ liệu ngoài bộ nhớ mà bỏ qua I/O.** Số thao tác CPU ít không đồng nghĩa số lần truyền khối ít.
- **Dùng work để kết luận thời gian song song.** Cần xét thêm span, số bộ xử lý và giao tiếp.
- **Gọi chi phí khấu hao là kỳ vọng.** Khấu hao là cận tổng trên chuỗi thao tác; kỳ vọng cần phân phối xác suất.
- **Báo cáo thời gian trung bình mà không nêu phân phối.** Phân phối đầu vào quyết định ý nghĩa của kết quả trung bình.
- **Dùng benchmark để khẳng định cận cho mọi đầu vào.** Số đo hữu hạn không thay thế chứng minh lý thuyết.
- **So sánh kết quả từ các mô hình khác nhau như cùng đơn vị.** Phải quy đổi hoặc báo cáo riêng theo từng tài nguyên.
- **Ẩn giả định thuận lợi.** Nếu kết quả cần khóa phân biệt, số nguyên vừa trong một từ hoặc bộ nhớ đủ chứa dữ liệu, hãy nêu rõ điều kiện đó.

## 14. Bài tập tự kiểm tra

### Bài 1: Chọn kích thước đầu vào

Một thuật toán xử lý \(n\) số nguyên, mỗi số có tối đa \(b\) bit. Khi nào nên báo cáo kết quả theo \(n\), khi nào cần thêm \(b\)?

**Lời giải.** Nếu mục tiêu là số thao tác trên từ máy và mỗi số vừa trong một từ, có thể báo cáo theo \(n\) cùng giả định về kích thước từ. Nếu chi phí số học phụ thuộc độ dài biểu diễn, cần thêm \(b\) hoặc tổng số bit của đầu vào. Không nên bỏ qua \(b\) khi nó có thể tăng độc lập với \(n\).

### Bài 2: Chọn mô hình cho đồ thị

Một thuật toán duyệt đồ thị thưa có \(V\) đỉnh và \(E\) cạnh. Dữ liệu nằm trong bộ nhớ chính. Nên giữ những tham số nào và mô hình nào là điểm bắt đầu hợp lý?

**Lời giải.** Giữ riêng \(V\) và \(E\), vì chúng có thể thay đổi độc lập. Nếu biểu diễn bằng danh sách kề và đếm thao tác đọc, ghi, đánh dấu đỉnh trong RAM, ta có thể phân tích thời gian \(O(V+E)\). Nếu đồ thị nằm trên đĩa hoặc dữ liệu truy cập không tuần tự, cần bổ sung mô hình I/O hoặc cache.

### Bài 3: Chọn giữa kỳ vọng và khấu hao

Một cấu trúc dữ liệu có thao tác thỉnh thoảng phải mở rộng mảng. Ta muốn chứng minh mọi chuỗi \(m\) thao tác đều có tổng chi phí \(O(m)\). Nên dùng mô hình nào?

**Lời giải.** Dùng phân tích khấu hao, chẳng hạn phương pháp tổng hợp, kế toán hoặc thế năng. Không cần phân phối xác suất vì kết luận áp dụng cho mọi chuỗi thao tác hợp lệ theo giả định.

### Bài 4: Chọn mô hình cho tệp lớn

Một tệp có \(n\) bản ghi, lớn hơn bộ nhớ chính. Thuật toán quét tệp một lượt theo khối có kích thước \(B\). Nên đếm đại lượng nào?

**Lời giải.** Dùng mô hình I/O, trong đó một lần đọc hoặc ghi khối là một thao tác. Với truy cập tuần tự và giả định bộ nhớ đủ xử lý khối, số lần đọc có bậc \(\Theta(1+n/B)\). Số phép toán RAM vẫn có thể hữu ích nhưng không mô tả đầy đủ chi phí truyền dữ liệu.

### Bài 5: Đọc một kết luận

Một báo cáo viết: “Thuật toán có thời gian \(O(n\log n)\) và chạy nhanh hơn thuật toán khác trong thử nghiệm.” Những thông tin nào cần bổ sung để đánh giá kết luận?

**Lời giải.** Cần nêu \(n\) đo gì, mô hình và thao tác cơ bản, trường hợp hoặc phân phối đầu vào của cận \(O(n\log n)\), cùng tài nguyên đang đo. Với thử nghiệm, cần nêu dữ liệu, kích thước, phần cứng, phần mềm, số lần chạy, cách tổng hợp kết quả và phạm vi phép đo. Cận lý thuyết và kết quả benchmark cần được trình bày như hai loại bằng chứng khác nhau.

## 15. Kết luận

Chọn mô hình là chọn cách diễn đạt chính xác câu hỏi về chi phí. RAM và word RAM phù hợp với nhiều phân tích tuần tự; mô hình bit cần thiết khi độ dài toán hạng quan trọng; mô hình I/O phù hợp với dữ liệu ngoài bộ nhớ; mô hình song song cần work, span và chi phí giao tiếp; xác suất và khấu hao trả lời những câu hỏi khác nhau về chi phí trung bình và chuỗi thao tác. Benchmark cho biết triển khai cụ thể hoạt động thế nào trong môi trường đã đo.

Một kết luận có thể kiểm chứng phải nêu kích thước đầu vào, biểu diễn dữ liệu, thao tác cơ bản, đơn vị chi phí, tài nguyên, loại bảo đảm và điều kiện áp dụng. Khi các giả định được công bố rõ, người đọc có thể hiểu kết quả đang bảo đảm điều gì, so sánh nó với kết quả khác một cách công bằng và nhận ra khi nào cần một mô hình bổ sung.
