# Thực hành tổng hợp

## Lập báo cáo gồm giả định, tính đúng, chi phí, bảo đảm và giới hạn

Một báo cáo phân tích thuật toán tốt phải cho người đọc biết chính xác ta đang giải bài toán nào, trong điều kiện nào, bằng phương pháp nào và kết luận được bảo đảm đến đâu. Chỉ ghi “thuật toán chạy nhanh”, “đúng với mọi dữ liệu” hoặc “độ phức tạp là \(O(n\log n)\)” là chưa đủ. Mỗi kết luận cần gắn với giả định, mô hình chi phí và bằng chứng tương ứng.

Báo cáo cần phân biệt ba loại nội dung. **Giả định** mô tả phạm vi và điều kiện đầu vào. **Lập luận hoặc chứng minh** xác nhận tính đúng đắn và cận tài nguyên trong mô hình đã chọn. **Kết quả thực nghiệm** mô tả hành vi của một cài đặt trên môi trường và workload cụ thể. Ba loại bằng chứng bổ sung cho nhau, nhưng không thay thế lẫn nhau: benchmark hữu hạn không chứng minh cận tiệm cận; chứng minh trên mô hình trừu tượng cũng không tự dự đoán chính xác độ trễ trên một máy cụ thể.

Bài học thuộc chương **Thực hành tổng hợp** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài học này kết nối các nội dung đó thành một báo cáo có thể kiểm tra, tái lập và dùng để ra quyết định kỹ thuật.

Sau bài học, người học có thể:

- Xác định mục tiêu, đầu vào, đầu ra và phạm vi của một bài toán.
- Ghi giả định rõ ràng, có thể kiểm tra và không vượt quá đặc tả.
- Phân biệt tính đúng đắn, tính kết thúc và chất lượng lời giải.
- Chọn bất biến, quy nạp hoặc lập luận trao đổi phù hợp để chứng minh.
- Xác định mô hình chi phí và biến kích thước đầu vào.
- Trình bày cận thời gian, bộ nhớ, I/O hoặc song song đúng phạm vi.
- Phân biệt worst-case, average-case, expected, amortized và empirical.
- Mô tả bảo đảm chính xác, xác suất hoặc gần đúng bằng điều kiện định lượng.
- Nhận diện cận dưới và tránh tuyên bố tối ưu khi chưa có chứng minh.
- Nêu rõ giới hạn của thuật toán, mô hình và dữ liệu benchmark.
- Viết một báo cáo có thể được người khác kiểm tra và tái lập.
- Đánh giá một báo cáo mẫu và sửa các kết luận quá mạnh.

## 1. Mục đích và người đọc của báo cáo

Một báo cáo phân tích thuật toán là bản giải thích có cấu trúc về giải pháp và bằng chứng hỗ trợ giải pháp đó. Nó giúp người đọc trả lời:

1. Bài toán và yêu cầu thực sự là gì?
2. Thuật toán được đánh giá dưới những giả định nào?
3. Vì sao thuật toán cho kết quả đúng?
4. Cần bao nhiêu thời gian, bộ nhớ và I/O?
5. Kết luận là bảo đảm tuyệt đối, bảo đảm xác suất, cận gần đúng hay quan sát thực nghiệm?
6. Trường hợp nào chưa được xử lý hoặc nằm ngoài phạm vi?
7. Người khác cần những thông tin nào để tái lập kết quả?

### 1.1. Báo cáo phục vụ các quyết định khác nhau

Một nhà phát triển có thể cần biết cấu trúc dữ liệu có đáp ứng giới hạn bộ nhớ hay không. Người vận hành có thể quan tâm p99 latency và mức tiêu thụ RAM. Người nghiên cứu có thể cần chứng minh worst-case hoặc expected complexity. Người quản lý sản phẩm có thể cần hiểu điều kiện nào khiến giải pháp không còn đáp ứng SLA.

Vì vậy, báo cáo nên mở đầu bằng mục tiêu và quyết định mà kết quả sẽ hỗ trợ. Đừng đưa mọi chỉ số có thể đo vào báo cáo nếu chúng không giúp trả lời câu hỏi.

### 1.2. Phân biệt báo cáo thuật toán và báo cáo benchmark

Báo cáo thuật toán thường phân tích một phương pháp trừu tượng: tính đúng đắn, số phép toán, bộ nhớ và bảo đảm. Báo cáo benchmark tập trung vào một hoặc nhiều cài đặt cụ thể trong môi trường xác định.

Một báo cáo tổng hợp có thể bao gồm cả hai, nhưng cần ghi rõ phần nào nói về thuật toán và phần nào nói về chương trình đã chạy. Ví dụ, cận \(O(V+E)\) có thể mô tả một lượt duyệt đồ thị, còn thời gian 42 ms là kết quả đo trên một máy và một bộ dữ liệu cụ thể.

### 1.3. Nguyên tắc truy xuất kết luận

Mỗi kết luận quan trọng nên truy ngược được đến:

- Giả định hoặc định nghĩa bài toán.
- Lập luận, định lý hoặc công thức.
- Mô hình chi phí.
- Dữ liệu và quy trình thực nghiệm nếu kết luận đến từ phép đo.

Nếu người đọc không biết một con số hoặc bảo đảm đến từ đâu, kết luận đó chưa đủ minh bạch.

## 2. Xác định bài toán trước khi phân tích

Phần mô tả bài toán là nền tảng của toàn bộ báo cáo. Một thuật toán có thể đúng cho một cách diễn giải đầu vào nhưng sai với cách diễn giải khác.

### 2.1. Mô tả đầu vào và đầu ra

Cần nêu:

- Kiểu dữ liệu và cấu trúc biểu diễn.
- Kích thước đầu vào.
- Miền giá trị hợp lệ.
- Các trường hợp biên.
- Đầu ra cần trả về.
- Hành vi khi đầu vào không hợp lệ.
- Có cần tìm một lời giải, mọi lời giải hay giá trị tối ưu không?

Ví dụ, “tìm đường đi ngắn nhất” còn thiếu thông tin. Cần xác định đồ thị có hướng hay vô hướng, trọng số cạnh có thể âm hay không, có cần đường đi từ một nguồn hay giữa mọi cặp đỉnh, và cách biểu diễn đỉnh không tồn tại.

### 2.2. Định nghĩa kích thước đầu vào

Không nên dùng từ “n” một cách mơ hồ. Đối với đồ thị, thường cần hai biến:

\[
V=|{\cal V}|,\qquad E=|{\cal E}|
\]

Trong đó V là số đỉnh và E là số cạnh. Một đồ thị thưa và một đồ thị dày có cùng V nhưng số cạnh rất khác nhau. Phân tích chỉ theo V có thể che mất phần chi phí phụ thuộc E.

Đối với số nguyên lớn, kích thước đầu vào có thể là số bit:

\[
b=\lceil\log_2(x+1)\rceil
\]

Một thuật toán thực hiện vài phép toán số học trên số có hàng triệu bit có thể không được mô tả đúng bằng mô hình coi mọi phép toán số học là hằng số.

Đối với dữ liệu ngoài bộ nhớ, kích thước theo byte và số khối I/O có thể quan trọng hơn số phần tử đơn thuần.

### 2.3. Đặc tả bằng điều kiện tiền và hậu

Có thể mô tả hợp đồng thuật toán bằng:

- **Tiền điều kiện (precondition):** điều phải đúng trước khi chạy.
- **Hậu điều kiện (postcondition):** điều phải đúng khi thuật toán kết thúc.

Ví dụ với Dijkstra:

- Tiền điều kiện: đồ thị hữu hạn, mọi trọng số cạnh không âm, đỉnh nguồn thuộc đồ thị.
- Hậu điều kiện: với mỗi đỉnh có thể đến từ nguồn, trả về khoảng cách đường đi ngắn nhất; đỉnh không thể đến được nhận giá trị vô cực hoặc trạng thái tương đương.

Hợp đồng này xác định cả miền đầu vào và điều thuật toán phải bảo đảm.

### 2.4. Phân biệt giả định với điều đã chứng minh

Giả định là điều báo cáo dùng làm cơ sở. Ví dụ “mọi trọng số không âm” là điều kiện đầu vào. Kết luận “Dijkstra trả về khoảng cách ngắn nhất” là điều phải chứng minh từ điều kiện đó và cách thuật toán hoạt động.

Không được biến một giả định thành kết luận. Nếu dữ liệu thực tế có thể chứa trọng số âm, báo cáo phải giải thích cách kiểm tra, từ chối hoặc thay thuật toán.

## 3. Lập danh sách giả định có thể kiểm tra

Một danh sách giả định tốt giúp người đọc biết chính xác nơi kết quả còn hiệu lực.

### 3.1. Nhóm giả định thường gặp

| Nhóm | Ví dụ | Cách kiểm tra hoặc ghi nhận |
|---|---|---|
| Đầu vào | Đồ thị không có trọng số âm | Kiểm tra dữ liệu trước khi chạy |
| Kích thước | Số đỉnh và cạnh nằm trong giới hạn | Đo V, E và kích thước byte |
| Biểu diễn | Danh sách kề không chứa cạnh trùng ngoài quy ước | Kiểm tra bộ nạp dữ liệu |
| Số học | Tổng trọng số không tràn kiểu số | Chọn kiểu đủ rộng hoặc kiểm tra overflow |
| Môi trường | Một tiến trình chạy trên một máy | Ghi CPU, RAM, hệ điều hành |
| Thực nghiệm | Runtime đã warm-up | Ghi quy trình warm-up |
| Ngẫu nhiên | Seed và phân phối đầu vào đã xác định | Lưu seed, mô tả bộ sinh |
| Đồng thời | Dữ liệu không bị sửa trong khi truy vấn | Ghi chính sách cập nhật và đồng bộ |

### 3.2. Giả định phải đủ cụ thể

Câu “đầu vào hợp lệ” không đủ cụ thể nếu báo cáo không chỉ ra điều gì làm đầu vào hợp lệ. Câu “máy tính hiện đại” không đủ cụ thể cho benchmark. Câu “dữ liệu ngẫu nhiên” cũng chưa đủ: cần nêu phân phối, miền giá trị, seed và cách tạo.

### 3.3. Phân loại giả định bắt buộc và giả định thuận tiện

- **Bắt buộc cho tính đúng:** nếu vi phạm, thuật toán có thể trả lời sai.
- **Bắt buộc cho cận đã nêu:** nếu vi phạm, cận hoặc mô hình chi phí có thể không còn đúng.
- **Thuận tiện cho thực nghiệm:** giúp tái lập và so sánh, nhưng không nhất thiết là điều kiện toán học của thuật toán.

Ví dụ, trọng số không âm là điều kiện cần cho bảo đảm của Dijkstra. Chạy benchmark trên một máy chuyên dụng là điều kiện của phép đo cụ thể, không phải tiền điều kiện toán học của Dijkstra.

### 3.4. Giả định bị vi phạm thì xử lý thế nào?

Báo cáo nên nêu hành vi mong đợi:

- Từ chối đầu vào.
- Chuẩn hóa dữ liệu.
- Dùng thuật toán khác.
- Trả trạng thái “không hỗ trợ”.
- Chỉ đưa ra kết quả có điều kiện.
- Dừng sớm với thông báo lỗi.

Không nên để hành vi khi vi phạm giả định trở thành điều người đọc phải đoán.

## 4. Chứng minh tính đúng đắn

Một báo cáo cần giải thích vì sao thuật toán giải đúng bài toán theo đặc tả. Mô tả các bước chạy hoặc đưa vài ví dụ đúng không thay thế chứng minh.

### 4.1. Ba thành phần của tính đúng đắn

Một chứng minh thuật toán thường cần:

1. **Tính đúng của kết quả:** nếu thuật toán trả lời, kết quả thỏa hậu điều kiện.
2. **Tính kết thúc:** thuật toán dừng sau hữu hạn bước trên mọi đầu vào trong miền đã cam kết.
3. **Phạm vi áp dụng:** tiền điều kiện và giả định đủ để lập luận đúng.

Với thuật toán tìm kiếm, việc tìm thấy một phần tử đúng chưa chứng minh thuật toán luôn tìm thấy phần tử nếu nó tồn tại. Cần chứng minh cả trường hợp không tồn tại và điều kiện dừng.

### 4.2. Chọn kỹ thuật chứng minh phù hợp

| Loại thuật toán | Kỹ thuật thường dùng |
|---|---|
| Vòng lặp | Bất biến vòng lặp |
| Đệ quy | Quy nạp theo kích thước hoặc cấu trúc |
| Chia để trị | Quy nạp và hệ thức truy hồi |
| Tham lam | Tính chất lựa chọn tham lam, lập luận trao đổi |
| Quy hoạch động | Định nghĩa trạng thái, cơ sở và chuyển trạng thái |
| Đồ thị | Bất biến tập đỉnh đã xử lý, tính chất đường đi/cắt |
| Ngẫu nhiên | Chứng minh theo mọi kết quả ngẫu nhiên hoặc xác suất sai |
| Xấp xỉ | Chứng minh tỷ lệ hoặc sai số so với tối ưu |

### 4.3. Bất biến vòng lặp

Một bất biến là mệnh đề đúng ở một số điểm xác định trong quá trình lặp. Để dùng bất biến chứng minh, thường cần ba bước:

- **Khởi tạo:** bất biến đúng trước vòng lặp đầu tiên.
- **Duy trì:** nếu bất biến đúng trước một lần lặp và vòng lặp tiếp tục, nó vẫn đúng sau lần lặp.
- **Kết thúc:** khi vòng lặp dừng, bất biến cùng điều kiện dừng kéo theo hậu điều kiện.

Chỉ nêu bất biến mà không chứng minh ba bước là chưa hoàn chỉnh.

### 4.4. Quy nạp cho thuật toán đệ quy

Với thuật toán đệ quy, cần nêu:

- Trường hợp cơ sở và vì sao trả lời đúng.
- Giả thuyết quy nạp.
- Cách lời gọi hiện tại biến bài toán thành các bài toán nhỏ hơn.
- Vì sao kết hợp kết quả con tạo ra kết quả đúng.
- Vì sao kích thước giảm và cuối cùng đạt trường hợp cơ sở.

Tính đúng của lời gọi con không tự động bảo đảm lời gọi cha đúng; cần chứng minh bước kết hợp.

### 4.5. Chứng minh tính kết thúc

Một cách phổ biến là xác định một đại lượng nguyên không âm giảm nghiêm ngặt sau mỗi vòng lặp hoặc lời gọi đệ quy. Vì không có chuỗi giảm vô hạn trong tập số nguyên không âm, thuật toán phải kết thúc.

Với vòng lặp duyệt mảng hữu hạn, chỉ số tăng đến giới hạn hữu hạn là một lập luận đơn giản. Với thuật toán tìm kiếm trạng thái, có thể dùng số trạng thái chưa thăm hoặc một hàm thế năng phù hợp.

### 4.6. Đừng nhầm tính đúng với hiệu năng

Một thuật toán có thể đúng nhưng quá chậm. Một chương trình có thể nhanh trên benchmark nhưng trả lời sai với một lớp đầu vào. Báo cáo nên đặt chứng minh đúng đắn thành một mục riêng, sau đó mới phân tích chi phí.

## 5. Chọn mô hình chi phí và trình bày cận

Cận độ phức tạp chỉ có nghĩa khi biết đại lượng nào đang được đếm và kích thước đầu vào được định nghĩa ra sao.

### 5.1. Mô hình RAM và số phép toán

Trong mô hình RAM đơn giản, các thao tác cơ bản trên từ máy có thể được tính là chi phí hằng số. Mô hình này hữu ích để phân tích thuật toán trên dữ liệu có kích thước từ máy.

Tuy nhiên, nếu số nguyên có độ dài bit không giới hạn, phép cộng và nhân có thể phụ thuộc độ dài toán hạng. Khi đó cần mô hình bit complexity hoặc phải nói rõ giả định từ máy cố định.

### 5.2. Thời gian và bộ nhớ

Nên báo cáo riêng:

- Thời gian theo số phép toán.
- Bộ nhớ phụ của thuật toán.
- Bộ nhớ đầu vào nếu cần phân biệt.
- Bộ nhớ của cấu trúc dữ liệu.
- Chi phí tạo hoặc chuyển đổi dữ liệu.

Ví dụ, thuật toán có thể dùng \(O(V+E)\) bộ nhớ cho biểu diễn đồ thị và \(O(V)\) bộ nhớ phụ cho mảng khoảng cách, heap và trạng thái. Nếu báo cáo chỉ ghi \(O(V)\), người đọc có thể hiểu nhầm rằng cả biểu diễn đồ thị cũng chỉ cần tuyến tính theo số đỉnh.

### 5.3. Worst-case, average-case và expected

- **Worst-case:** cận cho đầu vào xấu nhất trong lớp đã định nghĩa.
- **Average-case:** kỳ vọng theo phân phối đầu vào cụ thể.
- **Expected:** kỳ vọng thường lấy theo ngẫu nhiên nội bộ của thuật toán hoặc phân phối đã nêu.
- **Best-case:** hành vi trên đầu vào thuận lợi nhất; không đại diện cho bảo đảm chung.

Không được bỏ qua phân phối khi nêu average-case. Cùng một thuật toán có thể có kỳ vọng khác nhau dưới các phân phối đầu vào khác nhau.

### 5.4. Amortized analysis

Phân tích khấu hao xét tổng chi phí của một chuỗi thao tác, rồi chia hoặc giới hạn chi phí trung bình theo thao tác. Bảo đảm khấu hao không phải là kỳ vọng xác suất.

Ví dụ, một thao tác trên dynamic array đôi khi cần cấp phát và sao chép toàn bộ phần tử, nhưng qua một chuỗi n lần append, tổng số phần tử được sao chép có thể bị chặn bởi \(O(n)\). Khi đó chi phí khấu hao trên mỗi append là \(O(1)\).

Báo cáo phải ghi rõ chuỗi thao tác và điều kiện bắt đầu. Không nên diễn đạt amortized \(O(1)\) thành “mọi thao tác đều mất \(O(1)\)”.

### 5.5. Cận tiệm cận

Với hàm chi phí f và g:

\[
f(n)\in O(g(n))
\]

nghĩa là tồn tại c và \(n_0\) sao cho \(f(n)\le c g(n)\) với mọi \(n\ge n_0\).

\[
f(n)\in\Omega(g(n))
\]

nghĩa là tồn tại c và \(n_0\) sao cho \(f(n)\ge c g(n)\) với mọi \(n\ge n_0\).

\[
f(n)\in\Theta(g(n))
\]

nghĩa là tồn tại hai hằng số dương để chặn f cả trên lẫn dưới bởi g từ một ngưỡng trở đi.

Báo cáo nên ghi cận đang nói về số phép toán, thời gian thực tế theo một mô hình, bộ nhớ hay I/O.

### 5.6. Chi phí I/O

Với dữ liệu lớn hơn RAM, có thể dùng mô hình I/O trong đó:

- N là số phần tử.
- B là số phần tử trong một khối truyền.
- M là dung lượng bộ nhớ trong tính theo phần tử.

Một thuật toán quét tuần tự N phần tử có thể cần \(O(N/B)\) lần truyền khối. Một thuật toán truy cập ngẫu nhiên có thể cần nhiều I/O hơn đáng kể.

Nếu ứng dụng bị giới hạn bởi lưu trữ, chỉ báo cáo số phép toán CPU có thể không phản ánh tài nguyên chi phối.

### 5.7. Chi phí song song

Với thuật toán song song, có thể phân tích:

- Work \(W\): tổng số công việc.
- Span \(S\): độ dài đường phụ thuộc dài nhất.
- Số bộ xử lý P.
- Thời gian chạy \(T_P\).

Một cận dưới cơ bản là:

\[
T_P\ge \max(W/P,S)
\]

Cận này không tự bảo đảm đạt được trên hệ thống thực tế. Đồng bộ, truyền dữ liệu, mất cân bằng tải và băng thông bộ nhớ có thể làm tăng thời gian.

## 6. Trình bày bảo đảm một cách chính xác

Từ “bảo đảm” có nhiều nghĩa. Báo cáo phải chỉ ra loại bảo đảm, điều kiện và mức sai số.

### 6.1. Bảo đảm chính xác

Thuật toán chính xác phải trả lời đúng theo đặc tả trên mọi đầu vào thuộc miền đã cam kết. Chứng minh cần bao quát toàn bộ miền đó.

Ví dụ, Dijkstra cho khoảng cách ngắn nhất chính xác khi mọi trọng số cạnh không âm và các phép tính khoảng cách được thực hiện không tràn số.

### 6.2. Bảo đảm xác suất

Thuật toán ngẫu nhiên có thể bảo đảm xác suất lỗi không vượt quá \(\varepsilon\), hoặc thời gian kỳ vọng bị chặn.

Báo cáo cần ghi:

- Nguồn ngẫu nhiên.
- Phân phối hoặc giả định về bit ngẫu nhiên.
- Xác suất thành công hoặc thất bại.
- Số lần lặp nếu dùng khuếch đại xác suất.
- Kết quả có luôn đúng nhưng thời gian ngẫu nhiên, hay có thể trả lời sai với xác suất nhỏ.

Hai loại thuật toán này khác nhau. Las Vegas luôn trả lời đúng nhưng thời gian có thể ngẫu nhiên; Monte Carlo có thời gian bị chặn theo thiết kế nhưng có xác suất trả lời sai.

### 6.3. Bảo đảm gần đúng

Với bài toán tối ưu, một thuật toán xấp xỉ có thể bảo đảm:

\[
\mathrm{ALG}(I)\le \alpha\cdot\mathrm{OPT}(I)
\]

đối với bài toán tối thiểu hóa, với \(\alpha\ge1\), nếu điều kiện áp dụng được thỏa.

Với bài toán tối đa hóa, dạng tỷ lệ thường được viết theo chiều phù hợp, chẳng hạn:

\[
\mathrm{ALG}(I)\ge \frac{1}{\alpha}\mathrm{OPT}(I)
\]

Cần định nghĩa rõ ALG, OPT, miền đầu vào và trường hợp thuật toán không tìm được nghiệm khả thi.

### 6.4. Bảo đảm khấu hao

Bảo đảm khấu hao nói về tổng chi phí của chuỗi thao tác hoặc chi phí khấu hao trên mỗi thao tác. Nó không phải bảo đảm xác suất và không có nghĩa từng thao tác đều có cùng chi phí.

### 6.5. Bảo đảm thực nghiệm

Một báo cáo có thể nói “p95 latency dưới 50 ms trên workload và môi trường đã thử”. Đây là kết quả thực nghiệm có phạm vi. Nó không tự trở thành bảo đảm toán học cho mọi đầu vào, mọi thời điểm hoặc mọi cấu hình.

Nếu hệ thống có SLA, cần nói rõ điều kiện tải, tỷ lệ lỗi, khoảng thời gian, percentile, cấu hình và cách đo.

## 7. Cận dưới và tuyên bố tối ưu

Một thuật toán có cận trên tốt chưa chắc đã tối ưu. Muốn tuyên bố tối ưu, cần một cận dưới phù hợp với mô hình và lớp bài toán.

### 7.1. Cận dưới cho thuật toán

Cận dưới có thể được chứng minh bằng:

- Đếm số thông tin phải đọc.
- Lập luận đối kháng.
- Cây quyết định.
- Giảm từ bài toán khác.
- Cận thông tin hoặc cận I/O.
- Lập luận về số bước phụ thuộc trong mô hình song song.

### 7.2. Cận dưới cho bài toán

Cần phân biệt cận dưới của một thuật toán cụ thể với cận dưới của mọi thuật toán trong một mô hình.

Ví dụ, nếu ta chứng minh một thuật toán cần \(\Omega(n^2)\) phép toán, điều đó không chứng minh mọi thuật toán giải bài toán đều cần \(\Omega(n^2)\). Muốn kết luận độ khó của bài toán, cần chứng minh cận dưới cho toàn bộ thuật toán hợp lệ trong mô hình.

### 7.3. Ví dụ tìm kiếm tuyến tính

Trong mảng chưa sắp xếp gồm n phần tử, để xác định một khóa có tồn tại hay không trong trường hợp xấu nhất, thuật toán có thể phải kiểm tra mọi phần tử. Một đối thủ có thể đặt khóa ở vị trí cuối hoặc bảo đảm khóa không xuất hiện.

Vì vậy, trong mô hình truy cập từng phần tử và yêu cầu quyết định chính xác, cận dưới worst-case là \(\Omega(n)\). Tìm kiếm tuyến tính có cận trên \(O(n)\), nên đạt \(\Theta(n)\) trong mô hình này.

Cận dưới cần gắn với giả định mảng chưa sắp xếp và mô hình truy cập; nếu có chỉ mục hoặc cấu trúc bổ sung, bài toán đã thay đổi.

### 7.4. Không tuyên bố tối ưu từ benchmark

Một cài đặt chạy nhanh nhất trong các phiên bản đã thử chỉ là tốt nhất trong tập so sánh và môi trường đó. Nó không chứng minh không có thuật toán tốt hơn.

Cách diễn đạt chính xác: “Trong các phương án A, B, C được đo trên workload W, phiên bản B có median latency thấp nhất.” Không viết “B là thuật toán tối ưu” nếu chưa có cận dưới và chứng minh đạt cận.

## 8. Kết quả thực nghiệm và cách báo cáo

Thực nghiệm cần được trình bày đủ chi tiết để người khác hiểu kết quả phản ánh điều gì và có thể lặp lại phép đo.

### 8.1. Mô tả môi trường

Ghi tối thiểu những yếu tố có ảnh hưởng:

- CPU, số lõi, RAM và thiết bị lưu trữ.
- Hệ điều hành và phiên bản.
- Ngôn ngữ, compiler hoặc runtime.
- Cờ biên dịch và cấu hình tối ưu.
- Phiên bản thư viện.
- Cấu hình GC hoặc heap nếu liên quan.
- Cấu hình mạng và cơ sở dữ liệu nếu có.
- Tải nền và cách cô lập tiến trình.

### 8.2. Mô tả workload

Ghi:

- Kích thước đầu vào.
- Phân phối và cấu trúc dữ liệu.
- Số lượng mẫu.
- Seed ngẫu nhiên.
- Trường hợp tốt, trung bình hay xấu.
- Cách tạo dữ liệu.
- Dữ liệu có được tái sử dụng giữa các lần chạy không.

### 8.3. Mô tả quy trình đo

Ghi mốc bắt đầu và kết thúc, warm-up, số fork, số lần lặp, trạng thái cache, thứ tự chạy và cách xử lý outlier.

Nếu đo cold-start, phải đo theo quy trình khởi động mới. Nếu đo steady-state, cần tách warm-up khỏi vùng đo và nêu tiêu chí ổn định.

### 8.4. Báo cáo phân phối, không chỉ một con số

Với latency, median và p95/p99 có thể quan trọng hơn mean. Cần có đủ mẫu để các phân vị có ý nghĩa. Với throughput, ghi thời gian cửa sổ đo và mức tải.

Báo cáo độ biến thiên hoặc khoảng tin cậy phù hợp. Không loại mẫu chậm chỉ vì nó bất lợi cho một phương án; nếu loại, phải có quy tắc định trước và giải thích.

### 8.5. Đo nhiều tài nguyên

Tùy câu hỏi, ghi thêm:

- CPU time và wall-clock time.
- Bộ nhớ đỉnh và bộ nhớ trung bình.
- Số byte cấp phát.
- Số lần GC và thời gian GC.
- Số lần đọc/ghi hoặc số khối I/O.
- Cache miss và page fault nếu công cụ hỗ trợ.
- Throughput, latency và tỷ lệ lỗi.

Không cần đo mọi chỉ số trong mọi bài toán. Hãy chọn chỉ số có thể kiểm tra giả thuyết hoặc giải thích kết quả.

### 8.6. Đồ thị và mô hình khớp

Đồ thị nên có đơn vị, trục, miền đầu vào và mô tả dữ liệu. Nếu dùng hồi quy hoặc curve fitting, ghi họ mô hình, tham số, tiêu chí sai số, phần dư và miền được dùng để khớp.

Một mô hình khớp tốt trong miền hữu hạn không chứng minh cận tiệm cận. Phần kết luận phải nói rõ đây là mô tả hoặc dự báo thực nghiệm.

## 9. Mẫu báo cáo phân tích thuật toán

Có thể dùng cấu trúc sau cho một bài phân tích hoặc một quyết định kỹ thuật.

### 9.1. Tóm tắt

Nêu bài toán, giải pháp, kết quả chính và điều kiện quan trọng nhất trong vài đoạn ngắn. Tóm tắt không được mạnh hơn phần chứng minh.

### 9.2. Đặc tả bài toán

- Đầu vào:
- Đầu ra:
- Miền hợp lệ:
- Kích thước đầu vào:
- Tiền điều kiện:
- Hậu điều kiện:
- Trường hợp biên:

### 9.3. Giả định và phạm vi

Liệt kê từng giả định, lý do cần giả định và cách kiểm tra. Ghi rõ trường hợp nào nằm ngoài phạm vi.

### 9.4. Thuật toán

Mô tả ý tưởng, giả mã, cấu trúc dữ liệu và các quyết định triển khai quan trọng. Định nghĩa những thuật ngữ cần thiết để người đọc có thể theo dõi.

### 9.5. Tính đúng đắn

- Mệnh đề cần chứng minh.
- Bất biến hoặc giả thuyết quy nạp.
- Khởi tạo.
- Duy trì hoặc bước quy nạp.
- Kết thúc.
- Hậu điều kiện.
- Phạm vi mà chứng minh áp dụng.

### 9.6. Phân tích tài nguyên

| Tài nguyên | Mô hình và biến | Cận | Trường hợp |
|---|---|---|---|
| Thời gian | Số phép toán theo n | \(O(\cdot)\), \(\Theta(\cdot)\) | Worst/average/expected |
| Bộ nhớ | Bộ nhớ phụ và đầu vào | \(O(\cdot)\) | Peak hoặc asymptotic |
| I/O | N, B, M | Số lần truyền khối | External-memory |
| Song song | Work, span, P | Cận thời gian | Mô hình song song |

Không điền một cận nếu chưa có lập luận hoặc giả định tương ứng. Ghi rõ nếu một ô không áp dụng.

### 9.7. Bảo đảm

Nêu một trong các dạng hoặc nhiều dạng:

- Chính xác.
- Xác suất.
- Kỳ vọng thời gian.
- Khấu hao.
- Xấp xỉ.
- Thực nghiệm/SLA.

Với mỗi dạng, ghi điều kiện, đại lượng và phạm vi.

### 9.8. Cận dưới và so sánh

Nêu cận dưới đã biết, mô hình áp dụng và liệu thuật toán có đạt cận đó hay chưa. Nếu không có chứng minh, ghi rõ chưa xác lập tối ưu.

### 9.9. Thực nghiệm

Mô tả môi trường, workload, quy trình, thống kê, đồ thị và giới hạn. Phân biệt số đo với cận lý thuyết.

### 9.10. Giới hạn và rủi ro

Liệt kê đầu vào không hỗ trợ, giả định có thể bị vi phạm, giới hạn tài nguyên, sai số số học, trường hợp chưa được kiểm tra và điều kiện khiến kết luận không còn áp dụng.

### 9.11. Kết luận

Trả lời câu hỏi ban đầu và nhắc lại phạm vi của bảo đảm. Nêu điều đã chứng minh, điều chỉ quan sát và việc cần làm tiếp nếu muốn mở rộng phạm vi.

## 10. Ví dụ báo cáo mẫu: Dijkstra trên đồ thị trọng số không âm

Phần này minh họa cách biến các thành phần của mẫu báo cáo thành một lập luận thống nhất. Các con số benchmark ở ví dụ là giả định minh họa để chỉ cách viết; chúng không phải kết quả đo của một hệ thống thực.

### 10.1. Tóm tắt bài toán

Cho đồ thị hữu hạn \(G=(V,E)\), trọng số mỗi cạnh không âm và đỉnh nguồn s. Cần tìm khoảng cách đường đi ngắn nhất từ s đến mọi đỉnh có thể đạt tới.

Giải pháp dùng Dijkstra với danh sách kề và binary min-heap hỗ trợ decrease-key. Bảo đảm chính xác dựa trên điều kiện trọng số không âm. Trong mô hình heap nhị phân có decrease-key, thời gian worst-case là \(O((V+E)\log V)\), còn bộ nhớ cho đồ thị và cấu trúc phụ là \(O(V+E)\).

### 10.2. Đặc tả và giả định

**Đầu vào:**

- Danh sách V đỉnh và E cạnh.
- Mỗi cạnh có hai đầu mút và trọng số w.
- Đỉnh nguồn s thuộc V.
- Đồ thị có hướng hoặc vô hướng theo cờ hướng đã định nghĩa.

**Giả định:**

1. Mọi trọng số cạnh thỏa \(w\ge0\).
2. Danh sách kề biểu diễn đầy đủ các cạnh.
3. Đỉnh nguồn tồn tại.
4. Phép cộng khoảng cách không tràn kiểu số.
5. Nếu trọng số thực được dùng, phép so sánh và sai số số học được xử lý theo đặc tả.

**Đầu ra:**

- Mảng dist[v]: khoảng cách ngắn nhất từ s đến v.
- Giá trị vô cực hoặc trạng thái không thể đạt tới nếu không có đường đi.
- Có thể lưu thêm parent[v] để dựng lại đường đi.

Nếu đồ thị vô hướng, mỗi cạnh thường được lưu trong danh sách kề của cả hai đầu mút. Số mục kề khi đó là \(2E\), vẫn cùng bậc \(O(V+E)\).

### 10.3. Ý tưởng thuật toán

Khởi tạo khoảng cách nguồn bằng 0 và mọi đỉnh khác bằng vô cực. Đưa nguồn vào min-heap. Mỗi bước lấy đỉnh chưa chốt có nhãn khoảng cách nhỏ nhất, rồi thử nới lỏng các cạnh đi ra từ đỉnh đó.

~~~text
DIJKSTRA(G, s):
    for each vertex v:
        dist[v] = infinity
        parent[v] = NONE

    dist[s] = 0
    heap = min-heap containing (0, s)

    while heap is not empty:
        (d, u) = extract-min(heap)

        if u is already settled:
            continue
        mark u as settled

        for each edge (u, v, w):
            if v is not settled and dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
                parent[v] = u
                if v is already in heap:
                    decrease-key(heap, v, dist[v])
                else:
                    insert(heap, (dist[v], v))

    return dist, parent
~~~

Mã giả có thể được cài đặt theo indexed heap để mỗi đỉnh có một vị trí heap duy nhất. Nếu dùng lazy heap cho phép đẩy nhiều bản ghi và bỏ bản ghi cũ khi lấy ra, cận thời gian và bộ nhớ cần được phân tích theo số bản ghi có thể được thêm vào heap; không nên sao chép cận của indexed heap mà không kiểm tra cách cài đặt.

### 10.4. Chứng minh tính đúng đắn

Gọi S là tập đỉnh đã được chốt. Bất biến chính:

> Với mọi đỉnh \(u\in S\), dist[u] bằng độ dài đường đi ngắn nhất từ s đến u.

**Khởi tạo.** Ban đầu S rỗng nên bất biến đúng một cách hiển nhiên. Nguồn s có nhãn 0, đúng bằng độ dài đường đi rỗng từ s đến chính nó.

**Duy trì.** Giả sử bất biến đúng trước một lần lấy phần tử nhỏ nhất. Thuật toán chọn đỉnh u chưa chốt có nhãn dist[u] nhỏ nhất trong heap. Ta cần chứng minh nhãn này là khoảng cách thật.

Xét một đường đi ngắn nhất từ s đến u. Trên đường đó, lấy x là đỉnh đầu tiên chưa thuộc S và y là đỉnh ngay trước x. Nếu y tồn tại, y đã thuộc S. Khi y được chốt, thuật toán đã xét cạnh (y,x) và nới lỏng x. Vì trọng số cạnh không âm, đoạn đường từ s đến x không dài hơn đoạn đường tiếp tục từ s đến u. Do u đang là đỉnh có nhãn nhỏ nhất trong các đỉnh chưa chốt, nhãn của u không thể lớn hơn độ dài đường đi ngắn nhất đến u. Mặt khác, mọi nhãn hữu hạn được tạo ra đều là độ dài của một đường đi thực sự từ s, nên không thể nhỏ hơn khoảng cách tối ưu. Hai chiều cho thấy dist[u] là tối ưu.

Khi chốt u, bất biến vẫn đúng. Việc nới lỏng các cạnh đi ra từ u cập nhật các nhãn tạm thời bằng độ dài những đường đi hợp lệ, nên không tạo ra nhãn nhỏ hơn khoảng cách tối ưu.

**Kết thúc.** Khi heap rỗng, mọi đỉnh có thể đến được đã được xử lý. Những đỉnh còn vô cực không có đường đi từ s; nếu có đường đi thì trên đường đó sẽ có một cạnh đầu tiên dẫn từ một đỉnh đã đạt được sang một đỉnh chưa đạt được, và cạnh đó đã được nới lỏng khi đỉnh trước được xử lý. Do đó, các nhãn hữu hạn là khoảng cách ngắn nhất và các đỉnh còn lại thực sự không thể đạt tới.

Lập luận sử dụng điều kiện trọng số không âm ở bước chứng minh đỉnh được lấy nhỏ nhất có thể chốt an toàn. Nếu cho phép cạnh âm, bất biến này không còn được bảo đảm.

### 10.5. Phân tích thời gian

Với indexed binary heap:

- Khởi tạo mảng khoảng cách và trạng thái: \(O(V)\).
- Mỗi đỉnh được chốt nhiều nhất một lần; có tối đa V lần extract-min.
- Mỗi lần extract-min tốn \(O(\log V)\).
- Mỗi cạnh được xét một số lần hằng số theo cách biểu diễn; có tối đa \(O(E)\) lần kiểm tra.
- Mỗi lần cải thiện nhãn có thể thực hiện decrease-key, tốn \(O(\log V)\); có tối đa \(O(E)\) lần như vậy.

Tổng thời gian:

\[
O(V)+O(V\log V)+O(E\log V)
=O((V+E)\log V)
\]

Với đồ thị liên thông hoặc khi bỏ qua các thành phần không thể đến, có thể viết cận theo số đỉnh và cạnh thực sự được xử lý. Báo cáo cần ghi rõ quy ước về đồ thị và cách heap được cài đặt.

### 10.6. Phân tích bộ nhớ

- Danh sách kề: \(O(V+E)\).
- Mảng dist: \(O(V)\).
- Mảng parent: \(O(V)\).
- Mảng settled hoặc vị trí heap: \(O(V)\).
- Binary heap: \(O(V)\) phần tử trong indexed heap.

Tổng bộ nhớ:

\[
O(V+E)
\]

Đây là tổng gồm biểu diễn đồ thị và cấu trúc phụ. Nếu chỉ tính bộ nhớ phụ ngoài đầu vào, cần báo cáo riêng phần \(O(V)\) của các mảng và heap.

### 10.7. Bảo đảm và giới hạn

**Bảo đảm:** kết quả là khoảng cách ngắn nhất chính xác nếu đồ thị hữu hạn, trọng số không âm, biểu diễn cạnh đúng và phép tính không tràn.

**Không bảo đảm:** thuật toán không được cam kết đúng cho đồ thị có cạnh âm. Với trọng số âm nhưng không có chu trình âm, Bellman–Ford là một lựa chọn phù hợp hơn trong mô hình chuẩn. Nếu có chu trình âm có thể đi tới từ nguồn, khoảng cách ngắn nhất hữu hạn có thể không tồn tại cho các đỉnh chịu ảnh hưởng.

**Giới hạn triển khai:** nếu trọng số thực được biểu diễn bằng số dấu phẩy động, sai số làm tròn có thể ảnh hưởng so sánh và kết quả. Nếu dùng số nguyên, phải chọn kiểu đủ rộng hoặc kiểm tra tràn khi cộng. Với đồ thị quá lớn, bộ nhớ của danh sách kề có thể là giới hạn trước khi thời gian tính toán trở thành vấn đề.

### 10.8. Mẫu kết quả thực nghiệm minh họa

Giả sử một nhóm đo ba bộ dữ liệu tổng hợp:

| Bộ dữ liệu | V | E | Median thời gian |
|---|---:|---:|---:|
| Thưa | 100.000 | 300.000 | 42 ms |
| Trung bình | 100.000 | 1.000.000 | 91 ms |
| Dày hơn | 100.000 | 3.000.000 | 214 ms |

Các số liệu này chỉ minh họa cách trình bày. Một báo cáo thực cần nêu CPU, RAM, runtime, số lần chạy, warm-up, cách sinh đồ thị, hướng cạnh, phân phối trọng số và thống kê độ biến thiên.

Ta có thể quan sát thời gian tăng theo E trong ba bộ dữ liệu đã thử. Nhưng không được kết luận chỉ từ bảng rằng cận toán học là \(O(E\log V)\); cận này đến từ phân tích heap và số lần xử lý cạnh. Benchmark giúp đánh giá hệ số và mức độ phù hợp của cài đặt trong workload đó.

### 10.9. Kết luận mẫu

> Với đồ thị hữu hạn có trọng số không âm và phép tính khoảng cách không tràn, Dijkstra dùng danh sách kề và indexed binary heap trả về khoảng cách ngắn nhất từ nguồn đến mọi đỉnh có thể đạt được. Trong mô hình heap nhị phân, thời gian worst-case được chặn bởi \(O((V+E)\log V)\); bộ nhớ tổng gồm đồ thị và cấu trúc phụ là \(O(V+E)\). Kết quả không áp dụng cho đồ thị có cạnh âm. Các số đo benchmark chỉ mô tả ba workload và môi trường đã nêu, không thay thế chứng minh và không tự xác lập tối ưu.

## 11. Viết giới hạn và rủi ro

Một báo cáo đáng tin cậy không che giấu giới hạn. Giới hạn được nêu rõ giúp người đọc biết khi nào cần kiểm tra lại hoặc chọn phương pháp khác.

### 11.1. Giới hạn do giả định

Ví dụ:

- Trọng số âm nằm ngoài phạm vi Dijkstra.
- Đồ thị không được sửa trong lúc thuật toán chạy.
- Kiểu số có thể biểu diễn mọi tổng khoảng cách cần thiết.
- Dữ liệu đầu vào phải tuân thủ định dạng.

### 11.2. Giới hạn do mô hình chi phí

Mô hình RAM có thể bỏ qua:

- Chi phí cache miss.
- Chi phí cấp phát và thu gom rác.
- Truy cập bộ nhớ không cục bộ.
- I/O thiết bị.
- Chi phí số học trên số nguyên dài.
- Tranh chấp luồng và đồng bộ.

Nếu một trong các yếu tố này chi phối ứng dụng, cần bổ sung mô hình hoặc số đo.

### 11.3. Giới hạn do thực nghiệm

Benchmark hữu hạn chỉ hỗ trợ kết luận trong miền đã đo. Cần nêu:

- Miền kích thước.
- Loại dữ liệu.
- Số lần chạy.
- Trạng thái cold/warm.
- Môi trường.
- Sai số và độ biến thiên.
- Những trường hợp chưa được thử.

Không ngoại suy vô điều kiện từ một máy hoặc một bộ dữ liệu.

### 11.4. Giới hạn của bảo đảm xác suất

Nếu thuật toán có xác suất thất bại \(\varepsilon\), cần nói rõ \(\varepsilon\) áp dụng cho một lần chạy, một truy vấn hay toàn bộ phiên. Nếu chạy lặp nhiều lần, xác suất có ít nhất một lần thất bại có thể tăng.

Ví dụ, nếu mỗi lần chạy độc lập có xác suất lỗi \(\varepsilon\), xác suất ít nhất một lỗi trong k lần chạy là:

\[
1-(1-\varepsilon)^k
\]

Đây là lý do báo cáo phải mô tả cách cộng dồn rủi ro, không chỉ nêu xác suất cho một lần chạy.

### 11.5. Giới hạn của kết luận gần đúng

Nếu thuật toán trả lời gần đúng, phải ghi:

- Đại lượng tối ưu thật.
- Giá trị thuật toán trả về.
- Tỷ lệ hoặc sai số bảo đảm.
- Điều kiện áp dụng.
- Trường hợp không tìm được nghiệm khả thi nếu có.

Không dùng từ “tối ưu” cho một kết quả xấp xỉ nếu chưa định nghĩa và chứng minh tỷ lệ.

## 12. Những lỗi trình bày thường gặp

1. **Thiếu đặc tả đầu vào.** Người đọc không biết giả định nào làm thuật toán đúng.
2. **Chỉ nêu ý tưởng, không chứng minh.** Một ví dụ chạy đúng không chứng minh mọi trường hợp.
3. **Không chứng minh kết thúc.** Đúng khi dừng không có nghĩa thuật toán luôn dừng.
4. **Không định nghĩa n.** Cận không rõ đang đo số đỉnh, cạnh, bit hay byte.
5. **Trộn thời gian và bộ nhớ.** Một cận thời gian không tự suy ra cận không gian.
6. **Trộn worst-case và average-case.** Trung bình trên dữ liệu thử không phải worst-case.
7. **Gọi amortized là expected.** Hai khái niệm có cơ sở khác nhau.
8. **Nêu expected mà không nêu phân phối.** Kỳ vọng không có ý nghĩa nếu thiếu xác suất hoặc giả định ngẫu nhiên.
9. **Nêu cận mà không nêu mô hình.** \(O(n)\) phép toán và \(O(n)\) lần I/O là hai đại lượng khác nhau.
10. **Tuyên bố tối ưu chỉ từ benchmark.** Tốt nhất trong tập thử không đồng nghĩa tối ưu toàn cục.
11. **Không ghi phiên bản môi trường.** Kết quả khó tái lập.
12. **Bỏ qua trường hợp biên.** Đầu vào rỗng, một phần tử, đỉnh không liên thông hoặc giá trị cực đại có thể làm lộ lỗi.
13. **Ẩn điều kiện thất bại.** Người đọc không biết thuật toán làm gì khi giả định bị vi phạm.
14. **Đưa số đo thành chứng minh tiệm cận.** Dữ liệu hữu hạn không kiểm tra vô hạn kích thước.
15. **Kết luận rộng hơn bằng chứng.** Một cài đặt hoặc workload không đại diện cho mọi triển khai và mọi đầu vào.

## 13. Quy trình hoàn thiện báo cáo

Có thể dùng quy trình tuần tự sau để kiểm tra tính đầy đủ của báo cáo.

### Bước 1: Viết câu hỏi cần trả lời

Nêu quyết định kỹ thuật hoặc câu hỏi nghiên cứu. Ví dụ: “Giải pháp có tìm đúng đường đi ngắn nhất trong giới hạn bộ nhớ 8 GB cho đồ thị có tối đa 2 triệu cạnh không?”

### Bước 2: Định nghĩa bài toán

Ghi đầu vào, đầu ra, miền hợp lệ, biến kích thước và các trường hợp biên.

### Bước 3: Liệt kê giả định

Mỗi giả định phải có lý do và cách kiểm tra. Đánh dấu điều kiện bắt buộc cho đúng đắn, cho cận tài nguyên hoặc chỉ cho thí nghiệm.

### Bước 4: Mô tả thuật toán

Nêu cấu trúc dữ liệu, giả mã, cách xử lý lỗi và điều kiện dừng.

### Bước 5: Chứng minh tính đúng

Chọn bất biến, quy nạp, trao đổi hoặc lập luận phù hợp. Chứng minh khởi tạo, duy trì, kết thúc và hậu điều kiện.

### Bước 6: Chọn mô hình chi phí

Định nghĩa thao tác cơ bản, kích thước đầu vào, cách tính bộ nhớ và I/O. Với song song, ghi work, span và số bộ xử lý.

### Bước 7: Tính cận

Đếm vòng lặp, giải hệ thức truy hồi, dùng phân tích khấu hao hoặc xác suất khi cần. Ghi rõ worst-case, average-case, expected hoặc amortized.

### Bước 8: Xác định bảo đảm

Nêu chính xác, xác suất, xấp xỉ hay thực nghiệm. Định lượng mức sai số hoặc xác suất nếu có.

### Bước 9: Phân tích cận dưới

Nếu tuyên bố tối ưu, phải chứng minh cận dưới trong cùng mô hình. Nếu chưa có, giới hạn cách diễn đạt.

### Bước 10: Thiết kế thực nghiệm

Chọn workload, miền kích thước, môi trường, warm-up, số mẫu và thống kê. Ghi seed và cách tái lập.

### Bước 11: Viết giới hạn

Nêu điều kiện không hỗ trợ, giả định dễ bị vi phạm, nguy cơ số học, giới hạn tài nguyên và phạm vi benchmark.

### Bước 12: Kiểm tra từng kết luận

Với mỗi câu khẳng định, hỏi: đây là giả định, định lý, hệ quả, cận đã chứng minh hay quan sát? Nếu là quan sát, có ghi miền và môi trường không? Nếu là định lý, có đủ giả thiết không?

## 14. Checklist rà soát báo cáo

### Đặc tả và giả định

- [ ] Đầu vào và đầu ra được định nghĩa.
- [ ] Biến kích thước đầu vào được nêu rõ.
- [ ] Miền hợp lệ và trường hợp biên được xác định.
- [ ] Giả định bắt buộc được tách khỏi giả định thuận tiện.
- [ ] Cách phát hiện hoặc xử lý đầu vào vi phạm giả định được nêu.

### Tính đúng đắn

- [ ] Mệnh đề cần chứng minh được phát biểu rõ.
- [ ] Kỹ thuật chứng minh phù hợp với thuật toán.
- [ ] Bước khởi tạo hoặc cơ sở đúng.
- [ ] Bước duy trì hoặc quy nạp được chứng minh.
- [ ] Tính kết thúc được giải thích.
- [ ] Hậu điều kiện suy ra từ lập luận.

### Chi phí và bảo đảm

- [ ] Mô hình chi phí được định nghĩa.
- [ ] Thời gian và bộ nhớ được báo cáo riêng.
- [ ] I/O hoặc chi phí song song được xét khi cần.
- [ ] Worst-case, average-case, expected và amortized không bị trộn.
- [ ] Bảo đảm xác suất hoặc xấp xỉ có điều kiện định lượng.
- [ ] Cận dưới được chứng minh nếu tuyên bố tối ưu.

### Thực nghiệm và giới hạn

- [ ] Môi trường và phiên bản được ghi.
- [ ] Workload, dữ liệu và seed được mô tả.
- [ ] Warm-up và trạng thái cache được nêu.
- [ ] Số mẫu và thống kê phù hợp.
- [ ] Số đo không bị trình bày như chứng minh tiệm cận.
- [ ] Giới hạn và trường hợp chưa kiểm tra được nêu.
- [ ] Kết luận không vượt quá bằng chứng.

## 15. Bài tập tự kiểm tra

### Bài 1: Giả định và kết luận

“Dijkstra cho đường đi ngắn nhất trên đồ thị có trọng số không âm” là giả định hay kết luận?

**Đáp án:**

Đây là kết luận về tính đúng đắn, dựa trên giả định mọi trọng số không âm, biểu diễn đồ thị đúng và phép tính không tràn. Trọng số không âm là tiền điều kiện.

### Bài 2: Đặc tả đầu vào

Vì sao mô tả “đầu vào là một đồ thị” chưa đủ?

**Đáp án:**

Cần biết đồ thị có hướng hay vô hướng, trọng số có thể âm không, cách biểu diễn, số đỉnh/cạnh, quy ước cạnh trùng và đỉnh nguồn có hợp lệ không.

### Bài 3: Bất biến

Ba bước cơ bản để dùng bất biến vòng lặp chứng minh tính đúng đắn là gì?

**Đáp án:**

Khởi tạo, duy trì và kết thúc. Ở bước kết thúc, bất biến cùng điều kiện dừng phải kéo theo hậu điều kiện.

### Bài 4: Tính kết thúc

Một vòng lặp có bất biến đúng nhưng không có lập luận kết thúc có đủ chứng minh thuật toán đúng hoàn toàn không?

**Đáp án:**

Chưa. Bất biến có thể đúng trong mọi bước nhưng thuật toán vẫn chạy vô hạn. Cần chứng minh tính kết thúc hoặc phát biểu đúng có điều kiện nếu thuật toán có thể không dừng.

### Bài 5: Mô hình chi phí

Vì sao phải định nghĩa n trước khi ghi \(O(n)\)?

**Đáp án:**

Vì n có thể là số phần tử, số bit, số đỉnh, số cạnh hoặc số byte. Không định nghĩa n thì cận không rõ đại lượng đang đo.

### Bài 6: Expected và amortized

Expected \(O(1)\) và amortized \(O(1)\) có giống nhau không?

**Đáp án:**

Không. Expected dựa trên kỳ vọng theo nguồn ngẫu nhiên hoặc phân phối. Amortized giới hạn tổng chi phí của một chuỗi thao tác bằng lập luận khấu hao, không cần xác suất.

### Bài 7: Worst-case

Benchmark trên một triệu đầu vào ngẫu nhiên đều nhanh có chứng minh worst-case không?

**Đáp án:**

Không. Nó chỉ mô tả các mẫu đã thử. Cần phân tích hoặc chứng minh trên toàn bộ lớp đầu vào, đặc biệt là cấu trúc gây trường hợp xấu.

### Bài 8: Bảo đảm xác suất

Một thuật toán có xác suất lỗi \(\varepsilon\) mỗi lần chạy độc lập. Xác suất có ít nhất một lỗi trong k lần chạy là gì?

**Đáp án:**

\[
1-(1-\varepsilon)^k
\]

Đây là xác suất tích lũy khi các lần chạy độc lập và cùng xác suất lỗi.

### Bài 9: Bảo đảm xấp xỉ

Với bài toán tối thiểu hóa, tỷ lệ xấp xỉ \(\alpha\) thường có dạng nào?

**Đáp án:**

\[
ALG(I)\le \alpha\,OPT(I)
\]

với \(\alpha\ge1\), trong miền đầu vào và điều kiện đã nêu.

### Bài 10: Cận dưới

Một thuật toán được chứng minh chạy \(O(n\log n)\). Có thể kết luận nó tối ưu không?

**Đáp án:**

Không. Cần cận dưới cho bài toán trong cùng mô hình và chứng minh thuật toán đạt cận đó.

### Bài 11: Đồ thị và biến kích thước

Vì sao phân tích thuật toán đồ thị thường cần cả V và E?

**Đáp án:**

Số cạnh có thể thay đổi mạnh khi V cố định. Các lượt duyệt danh sách kề và nhiều cấu trúc heap phụ thuộc vào E, nên chỉ dùng V có thể không mô tả đủ chi phí.

### Bài 12: I/O

Một thuật toán quét N phần tử theo khối B có thể cần bao nhiêu lần truyền khối trong mô hình quét tuần tự?

**Đáp án:**

\(O(N/B)\) lần truyền khối, với giả định mỗi khối được đọc tuần tự một lần và mô hình I/O phù hợp.

### Bài 13: Song song

Cận \(T_P\ge\max(W/P,S)\) biểu diễn điều gì?

**Đáp án:**

Thời gian không thể nhỏ hơn tổng công việc chia cho số bộ xử lý, cũng không thể nhỏ hơn đường phụ thuộc dài nhất. Đây là cận dưới trong mô hình song song đã định nghĩa.

### Bài 14: Benchmark

Một báo cáo ghi “thời gian trung bình 20 ms” nhưng không nêu máy, dữ liệu hay số lần chạy. Thiếu điều gì?

**Đáp án:**

Thiếu môi trường, workload, kích thước, quy trình warm-up, số mẫu, cách đo, phân phối hoặc seed và độ biến thiên. Không thể diễn giải hoặc tái lập kết quả.

### Bài 15: Giới hạn

Nếu Dijkstra nhận đồ thị có cạnh âm, báo cáo nên nói gì?

**Đáp án:**

Điều kiện áp dụng bị vi phạm và bảo đảm của Dijkstra không còn hiệu lực. Cần từ chối đầu vào hoặc chọn thuật toán phù hợp như Bellman–Ford nếu bài toán và cấu trúc trọng số đáp ứng điều kiện của thuật toán đó.

### Bài 16: Viết kết luận đúng mức

Benchmark cho thấy phiên bản B nhanh hơn A trong các bộ dữ liệu đã thử. Có thể viết “B luôn nhanh hơn A” không?

**Đáp án:**

Không. Nên viết “Trong các workload, kích thước và môi trường đã thử, B có thời gian đo thấp hơn A theo thống kê đã báo cáo.” Muốn khẳng định rộng hơn cần bằng chứng tương ứng.

### Bài 17: Phân biệt số đo và chứng minh

Một đường hồi quy \(an^2+bn+c\) khớp tốt với thời gian chạy. Nó có chứng minh thuật toán thuộc \(\Theta(n^2)\) không?

**Đáp án:**

Không. Hồi quy mô tả dữ liệu hữu hạn. Cần chứng minh cận trên và cận dưới bằng phân tích cấu trúc thuật toán hoặc một lập luận toán học khác.

### Bài 18: Tóm tắt báo cáo

Nêu năm thành phần tối thiểu cần xuất hiện trong một báo cáo phân tích thuật toán có thể kiểm tra.

**Đáp án:**

Ví dụ: đặc tả bài toán, giả định, mô tả thuật toán và chứng minh đúng, mô hình/cận tài nguyên, bảo đảm và giới hạn. Nếu có benchmark, cần thêm môi trường, workload và quy trình đo.

## 16. Kết luận về báo cáo phân tích thuật toán

Một báo cáo phân tích thuật toán đáng tin cậy phải liên kết đặc tả, giả định, chứng minh, mô hình chi phí, bảo đảm và giới hạn. Đặc tả xác định bài toán; giả định xác định miền áp dụng; chứng minh giải thích vì sao kết quả đúng và thuật toán kết thúc; mô hình chi phí cho biết đại lượng nào được đếm; bảo đảm xác định chính xác mức độ chắc chắn; giới hạn ngăn kết luận vượt quá phạm vi bằng chứng.

Phân tích thời gian cần nêu rõ worst-case, average-case, expected hay amortized. Phân tích bộ nhớ cần phân biệt bộ nhớ đầu vào và bộ nhớ phụ. Với dữ liệu lớn, cần xét I/O; với hệ thống song song, cần xét work, span và chi phí phối hợp. Nếu tuyên bố tối ưu, phải có cận dưới phù hợp. Nếu dùng thuật toán ngẫu nhiên hoặc xấp xỉ, phải định lượng xác suất lỗi hoặc tỷ lệ bảo đảm.

Benchmark bổ sung thông tin về cài đặt và môi trường cụ thể. Nó cần mô tả máy, runtime, workload, trạng thái warm-up, số mẫu và thống kê. Một kết quả thực nghiệm hữu hạn không chứng minh cận tiệm cận hoặc bảo đảm cho mọi đầu vào. Tương tự, một chứng minh trên mô hình trừu tượng không tự xác định latency của hệ thống sản xuất.

Khi hoàn thiện báo cáo, hãy kiểm tra từng câu khẳng định: đó là giả định, định nghĩa, chứng minh, hệ quả, cận tài nguyên hay quan sát thực nghiệm? Hãy gắn mỗi kết luận với bằng chứng và điều kiện của nó. Cách trình bày này giúp người đọc đánh giá giải pháp đúng mức, biết khi nào có thể tin cậy và biết giới hạn nào cần xử lý trước khi triển khai.
