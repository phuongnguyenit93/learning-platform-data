# Chi phí tiền xử lý, một truy vấn và cả chuỗi truy vấn

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Ta cũng xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Mô hình tính chi phí**. Khi một dữ liệu được dùng cho nhiều truy vấn, chi phí của giải pháp không chỉ là thời gian xử lý một truy vấn. Ta cần tính cả bước chuẩn bị dữ liệu, chi phí của từng truy vấn, số truy vấn trong suốt vòng đời sử dụng và chi phí cập nhật nếu dữ liệu thay đổi.

Một thuật toán có thể tốn nhiều thời gian để chuẩn bị nhưng trả lời từng truy vấn rất nhanh. Một thuật toán khác có thể bắt đầu gần như ngay lập tức nhưng mỗi truy vấn đều phải quét lại toàn bộ dữ liệu. Lựa chọn phù hợp phụ thuộc vào tổng khối lượng công việc.

## 1. Ba thành phần của một mô hình truy vấn

Giả sử có một tập dữ liệu ban đầu gồm n phần tử và hệ thống cần trả lời q truy vấn trên tập dữ liệu đó. Ta tách chi phí thành ba phần.

- **Tiền xử lý:** công việc thực hiện một lần để sắp xếp, lập chỉ mục, xây dựng bảng băm, tính tổng tích lũy hoặc biến đổi dữ liệu sang cấu trúc phù hợp.
- **Truy vấn:** công việc cần làm để trả lời một yêu cầu sau khi dữ liệu đã được chuẩn bị.
- **Chuỗi truy vấn:** tổng chi phí khi thực hiện tất cả q yêu cầu, kể cả tiền xử lý chỉ cần làm một lần.

Gọi:

- \(P(n)\) là chi phí tiền xử lý dữ liệu kích thước n.
- \(Q(n)\) là chi phí của một truy vấn điển hình hoặc cận truy vấn đã chọn.
- \(q\) là số truy vấn được thực hiện trên cùng dữ liệu.

Nếu các truy vấn có chi phí tương đương và không làm thay đổi dữ liệu, tổng chi phí có dạng:

\[
T(n,q)=P(n)+qQ(n)
\]

Đây là mô hình tổng quát quan trọng của bài học. Nó buộc ta trả lời câu hỏi: chi phí nào chỉ phát sinh một lần, chi phí nào lặp lại theo mỗi truy vấn?

Nếu mỗi truy vấn có kích thước hoặc loại khác nhau, nên viết rõ hơn:

\[
T(n,q)=P(n)+\sum_{i=1}^{q} Q_i(n)
\]

Không nên tự động dùng \(qQ(n)\) nếu một số truy vấn có thể dừng sớm, truy cập phạm vi khác nhau hoặc có khối lượng công việc khác nhau.

### 1.1. Ví dụ về sự khác nhau giữa một lần và nhiều lần

Giả sử cần tìm một giá trị trong mảng chưa được sắp xếp.

- Tìm kiếm tuyến tính có thể trả lời một truy vấn trong \(O(n)\), không cần tiền xử lý đáng kể.
- Sắp xếp mảng một lần thường tốn \(O(n\log n)\), sau đó tìm kiếm nhị phân trả lời mỗi truy vấn trong \(O(\log n)\).

Nếu chỉ có một truy vấn, chi phí sắp xếp có thể lớn hơn phần thời gian tiết kiệm được. Nếu có hàng nghìn truy vấn trên cùng mảng, khoản sắp xếp ban đầu có thể được phân bổ trên nhiều lần sử dụng và trở nên hợp lý.

Vì vậy, phát biểu “tìm kiếm nhị phân nhanh hơn tìm kiếm tuyến tính” chưa đủ để quyết định cách giải. Cần nói rõ mảng đã được sắp xếp hay chưa, chi phí sắp xếp do ai chịu và có bao nhiêu truy vấn được thực hiện.

### 1.2. Phạm vi của q

Số truy vấn q phải gắn với một khoảng thời gian hoặc một vòng đời dữ liệu cụ thể:

- q truy vấn trong một lần chạy chương trình.
- q truy vấn trước lần cập nhật dữ liệu tiếp theo.
- q truy vấn trong một phiên làm việc.
- q truy vấn trong toàn bộ thời gian dữ liệu được lưu và tái sử dụng.

Nếu dữ liệu được cập nhật rồi chỉ mục phải xây dựng lại, không thể tính chi phí tiền xử lý đúng một lần cho toàn bộ vòng đời. Khi đó cần chia vòng đời thành các giai đoạn ổn định và cộng chi phí của từng giai đoạn.

## 2. Xác định chi phí tiền xử lý

Tiền xử lý là mọi thao tác cần hoàn thành trước khi một truy vấn có thể dùng cấu trúc dữ liệu đã chuẩn bị. Ví dụ:

- Sắp xếp mảng.
- Xây dựng chỉ mục theo khóa.
- Tính bảng tổng tích lũy.
- Tạo cấu trúc cây hoặc đồ thị phụ.
- Đọc, giải mã và chuẩn hóa dữ liệu.
- Nạp dữ liệu vào bộ nhớ hoặc tạo cache.

Chi phí tiền xử lý phụ thuộc cách triển khai và mô hình tài nguyên. Một bước sắp xếp trong bộ nhớ có thể có thời gian \(O(n\log n)\), trong khi sắp xếp dữ liệu lớn trên đĩa cần xét thêm số lượt đọc/ghi khối.

Cần tính cả các bước phụ thuộc trực tiếp vào việc chuẩn bị dữ liệu. Nếu ứng dụng phải đọc tệp, phân tích cú pháp và chuyển dữ liệu sang cấu trúc mới trước khi lập chỉ mục, các bước này có thể là một phần của \(P(n)\).

### 2.1. Tiền xử lý có thể được tái sử dụng khi nào?

Một khoản tiền xử lý chỉ được tính một lần nếu kết quả của nó vẫn hợp lệ cho các truy vấn tiếp theo.

Ví dụ, khi mảng không thay đổi, mảng đã sắp xếp có thể được dùng cho nhiều lần tìm kiếm. Nếu một phần tử bị thêm hoặc xóa, thứ tự và chỉ mục có thể cần cập nhật. Nếu chỉ mục không còn phản ánh dữ liệu hiện tại, truy vấn nhanh dựa trên chỉ mục có thể trả kết quả sai.

Vì thế, mô hình cần xác định:

1. Dữ liệu có bất biến trong giai đoạn truy vấn không?
2. Nếu dữ liệu thay đổi, cấu trúc tiền xử lý được cập nhật tăng dần hay phải xây dựng lại?
3. Có thể tái sử dụng kết quả tiền xử lý qua nhiều phiên hoặc tiến trình không?
4. Có chi phí lưu trữ, nạp lại hoặc đồng bộ chỉ mục không?

### 2.2. Tiền xử lý và bộ nhớ

Tiền xử lý thường tạo ra một cấu trúc phụ cần được giữ lại. Chẳng hạn, bảng tổng tích lũy có kích thước \(O(n)\), chỉ mục cây có thể cần \(O(n)\) nút, còn bảng băm có thể cần dung lượng lớn hơn số phần tử để duy trì hệ số tải phù hợp.

Một mô hình đầy đủ nên ghi riêng:

- Bộ nhớ đầu vào.
- Bộ nhớ tạm trong khi xây dựng.
- Bộ nhớ của cấu trúc được giữ lại để phục vụ truy vấn.
- Bộ nhớ tạm cho từng truy vấn.

Một giải pháp giảm thời gian truy vấn có thể làm tăng đáng kể bộ nhớ. Nếu hệ thống có giới hạn RAM, chi phí bộ nhớ có thể quyết định giải pháp nào khả thi.

## 3. Xác định chi phí của một truy vấn

Chi phí truy vấn là phần công việc phát sinh khi một yêu cầu được xử lý sau khi tiền xử lý đã hoàn tất. Nó có thể bao gồm:

- Tìm kiếm trong cấu trúc dữ liệu.
- Tra cứu chỉ mục.
- Tính toán trên một đoạn hoặc một tập con.
- Đọc dữ liệu từ bộ nhớ hoặc thiết bị lưu trữ.
- Tạo và định dạng kết quả trả về.

Cần phân biệt chi phí thuật toán với chi phí bên ngoài thuật toán. Ví dụ, một truy vấn có thể tìm ra vị trí trong \(O(\log n)\), nhưng gửi kết quả qua mạng còn cần thời gian phụ thuộc kích thước dữ liệu trả về và độ trễ kết nối.

Nếu một truy vấn trả về k phần tử, cận thời gian thường cần tính cả chi phí xuất k phần tử. Không thể coi truy vấn là \(O(1)\) nếu nó phải tạo ra một kết quả dài tùy theo đầu vào.

### 3.1. Truy vấn tốt nhất, xấu nhất và trung bình

Một truy vấn có thể có nhiều đường chạy:

- Trường hợp tốt nhất có thể kết thúc ngay khi tìm thấy kết quả.
- Trường hợp xấu nhất có thể duyệt toàn bộ cấu trúc.
- Trường hợp trung bình phụ thuộc phân phối dữ liệu và truy vấn.
- Với cấu trúc ngẫu nhiên, thời gian kỳ vọng có thể khác cận xấu nhất.

Khi viết \(Q(n)\), hãy chỉ rõ đó là cận xấu nhất, chi phí trung bình hay kỳ vọng. Một chỉ mục có thời gian tra cứu kỳ vọng \(O(1)\) không đồng nghĩa mọi truy vấn đều có cận xấu nhất \(O(1)\).

### 3.2. Nhiều loại truy vấn trên cùng dữ liệu

Một hệ thống có thể hỗ trợ nhiều thao tác:

- Tìm bản ghi theo khóa.
- Lọc bản ghi theo khoảng giá trị.
- Đếm số phần tử trong một đoạn.
- Tính tổng hoặc giá trị lớn nhất trên một đoạn.
- Cập nhật một bản ghi.

Khi đó, một ký hiệu Q duy nhất có thể không đủ. Gọi \(q_j\) là số truy vấn thuộc loại j và \(Q_j(n)\) là chi phí của loại đó:

\[
T(n)=P(n)+\sum_{j=1}^{r}q_jQ_j(n)
\]

Mô hình này phản ánh workload có nhiều loại thao tác. Hai hệ thống có cùng tổng số truy vấn vẫn có thể có chi phí khác nhau nếu tỉ lệ truy vấn từng loại khác nhau.

## 4. Ví dụ 1: tìm kiếm tuyến tính so với sắp xếp rồi tìm kiếm nhị phân

Giả sử có mảng n phần tử chưa được sắp xếp và cần tìm một giá trị x qua q truy vấn độc lập. Mảng không thay đổi trong suốt chuỗi truy vấn.

### 4.1. Phương án A: quét tuyến tính mỗi lần

Mỗi truy vấn duyệt lần lượt các phần tử cho đến khi tìm thấy x hoặc đến cuối mảng.

Trong trường hợp xấu nhất:

\[
Q_{\text{linear}}(n)=\Theta(n)
\]

Không cần tiền xử lý đáng kể, nên tổng chi phí xấu nhất là:

\[
T_A(n,q)=\Theta(qn)
\]

Bộ nhớ phụ có thể là \(O(1)\) nếu thuật toán chỉ dùng một số biến.

### 4.2. Phương án B: sắp xếp một lần rồi tìm kiếm nhị phân

Ta sắp xếp mảng trước:

\[
P(n)=\Theta(n\log n)
\]

Sau đó mỗi truy vấn dùng tìm kiếm nhị phân:

\[
Q_{\text{binary}}(n)=\Theta(\log n)
\]

Tổng chi phí là:

\[
T_B(n,q)=\Theta(n\log n+q\log n)
\]

Bộ nhớ phụ còn phụ thuộc thuật toán sắp xếp và cách lưu dữ liệu đã sắp xếp.

### 4.3. So sánh theo số truy vấn

Ở mức bậc tăng trưởng, hai mô hình là:

| Phương án | Tiền xử lý | Một truy vấn | q truy vấn |
|---|---:|---:|---:|
| Quét tuyến tính | \(\Theta(1)\) | \(\Theta(n)\) | \(\Theta(qn)\) |
| Sắp xếp + tìm kiếm nhị phân | \(\Theta(n\log n)\) | \(\Theta(\log n)\) | \(\Theta(n\log n+q\log n)\) |

Nếu q nhỏ, chi phí sắp xếp có thể chi phối. Nếu q đủ lớn, thời gian tiết kiệm được ở từng truy vấn có thể bù lại tiền xử lý.

Để minh họa điểm hòa vốn trong một mô hình đơn giản, giả sử chi phí thực tế được xấp xỉ bởi:

\[
T_A = a qn
\]

\[
T_B = b n\log_2 n + c q\log_2 n
\]

Trong đó a, b, c là các hằng số phụ thuộc triển khai và môi trường. Phương án B có lợi khi:

\[
b n\log_2 n+cq\log_2 n < aqn
\]

Chuyển vế:

\[
q(an-c\log_2 n)>bn\log_2 n
\]

Nếu \(an>c\log_2 n\), ta có ngưỡng gần đúng:

\[
q>\frac{bn\log_2 n}{an-c\log_2 n}
\]

Đây là ngưỡng theo mô hình chi phí đã giả định, không phải một con số phổ quát. Hằng số a, b, c cần được ước lượng hoặc đo trên workload thực tế. Nếu điều kiện mẫu số không dương, mô hình đơn giản này không cho thấy phương án B có thể hòa vốn ở q dương trong phạm vi đang xét; cần xem lại các hằng số, workload hoặc phương án dữ liệu.

Điểm quan trọng là số truy vấn q có thể làm thay đổi lựa chọn thuật toán dù kích thước n giữ nguyên.

## 5. Ví dụ 2: tổng đoạn bằng bảng tổng tích lũy

Giả sử có mảng A gồm n số và cần trả lời nhiều truy vấn tổng trên đoạn chỉ số \([l,r]\). Tổng cần trả về là:

\[
S(l,r)=\sum_{i=l}^{r}A[i]
\]

### 5.1. Không tiền xử lý: cộng từng đoạn

Với mỗi truy vấn, ta duyệt từ l đến r và cộng các phần tử. Nếu đoạn có độ dài k, chi phí truy vấn là \(\Theta(k)\), và cận xấu nhất là \(\Theta(n)\).

Với q truy vấn có thể yêu cầu toàn bộ mảng:

\[
T_A(n,q)=\Theta(qn)
\]

Nếu các đoạn ngắn, chi phí thực tế có thể thấp hơn; mô hình chính xác hơn có thể dùng tổng độ dài các đoạn được hỏi.

### 5.2. Tiền xử lý bảng tổng tích lũy

Ta tạo mảng prefix có n+1 phần tử:

\[
prefix[0]=0
\]

\[
prefix[i+1]=prefix[i]+A[i]
\]

Khi đó:

\[
S(l,r)=prefix[r+1]-prefix[l]
\]

Xây dựng prefix cần một lượt duyệt mảng, nên \(P(n)=\Theta(n)\). Mỗi truy vấn chỉ cần một phép trừ, nên \(Q(n)=\Theta(1)\). Tổng chi phí:

\[
T_B(n,q)=\Theta(n+q)
\]

Bảng prefix cần thêm \(\Theta(n)\) bộ nhớ.

### 5.3. Khi nào bảng prefix hữu ích?

Nếu chỉ có một truy vấn ngắn, duyệt trực tiếp có thể rẻ hơn vì không cần tạo bảng. Nếu có nhiều truy vấn trên cùng mảng không thay đổi, chi phí xây dựng prefix được dùng lại và mỗi truy vấn rất rẻ.

Nếu mảng thay đổi, bảng prefix có thể không còn hợp lệ. Cập nhật một phần tử có thể yêu cầu điều chỉnh nhiều phần tử prefix phía sau, tốn \(O(n)\) trong cách biểu diễn đơn giản. Khi có cả truy vấn lẫn cập nhật, cần chọn cấu trúc khác như Fenwick tree hoặc segment tree và lập mô hình cho cả hai loại thao tác.

Ví dụ này cho thấy tiền xử lý không phải “miễn phí” sau khi được thực hiện. Nó là khoản đầu tư chỉ có lợi khi dữ liệu được tái sử dụng đủ nhiều và chi phí duy trì cấu trúc không quá lớn.

## 6. Ví dụ 3: chỉ mục tra cứu theo khóa

Giả sử có n bản ghi, mỗi bản ghi có một khóa duy nhất. Hệ thống thường xuyên cần tìm bản ghi theo khóa.

### 6.1. Quét danh sách

Nếu danh sách chưa có chỉ mục, một truy vấn có thể phải kiểm tra đến n khóa. Chi phí xấu nhất là \(O(n)\).

### 6.2. Xây dựng bảng băm

Ta có thể xây dựng bảng băm ánh xạ khóa đến vị trí bản ghi. Việc xây dựng thường có chi phí kỳ vọng \(O(n)\) với giả định hàm băm và xử lý va chạm phù hợp. Một truy vấn tra cứu có thời gian kỳ vọng \(O(1)\), nhưng cận xấu nhất có thể lớn hơn nếu nhiều khóa va chạm hoặc bảng được thiết kế không phù hợp.

Tổng chi phí kỳ vọng trên q truy vấn có thể mô hình hóa:

\[
T(n,q)=O(n)+O(q)
\]

Đây là kết quả kỳ vọng dựa trên các giả định về hàm băm, hệ số tải và phân phối khóa. Khi cần bảo đảm xấu nhất, phải phân tích cấu trúc bảng và cơ chế xử lý va chạm cụ thể.

Bảng băm cũng cần bộ nhớ phụ. Nếu hệ thống cần khởi động lại, chi phí nạp dữ liệu hoặc tái tạo chỉ mục có thể đáng kể. Nếu chỉ mục được lưu bền vững, cần tính thêm chi phí ghi và đồng bộ khi cập nhật.

## 7. Điểm hòa vốn và quyết định theo vòng đời dữ liệu

Điểm hòa vốn là số truy vấn hoặc khối lượng sử dụng tại đó hai phương án có tổng chi phí tương đương. Nó giúp chuyển so sánh độ phức tạp thành quyết định có xét quy mô công việc.

Giả sử:

- Phương án A không tiền xử lý, mỗi truy vấn tốn \(Q_A(n)\).
- Phương án B tiền xử lý với chi phí \(P_B(n)\), mỗi truy vấn tốn \(Q_B(n)\).
- Các truy vấn dùng cùng một dữ liệu và có chi phí tương đương.

Tổng chi phí:

\[
T_A(n,q)=qQ_A(n)
\]

\[
T_B(n,q)=P_B(n)+qQ_B(n)
\]

Phương án B có lợi về thời gian khi:

\[
P_B(n)+qQ_B(n)<qQ_A(n)
\]

Nếu \(Q_A(n)>Q_B(n)\), ta có ngưỡng:

\[
q>\frac{P_B(n)}{Q_A(n)-Q_B(n)}
\]

Công thức này cho biết cần ít nhất bao nhiêu truy vấn để khoản tiền xử lý được bù lại trong mô hình đã chọn.

Nếu \(Q_A(n)\leq Q_B(n)\), phương án B không tiết kiệm chi phí truy vấn theo mô hình này; tiền xử lý không thể được bù chỉ bằng việc tăng q. Tuy nhiên, phương án B vẫn có thể đem lại lợi ích khác như giảm độ trễ ở phân vị cao, hỗ trợ nhiều loại truy vấn hoặc đáp ứng yêu cầu bộ nhớ/khả năng mở rộng.

### 7.1. Không chỉ xét thời gian

Một quyết định kỹ thuật cần xét nhiều tài nguyên:

| Tài nguyên | Câu hỏi |
|---|---|
| Thời gian tiền xử lý | Mất bao lâu để xây dựng cấu trúc? |
| Độ trễ truy vấn | Một truy vấn mất bao lâu trong trường hợp điển hình và xấu nhất? |
| Thông lượng | Có thể phục vụ bao nhiêu truy vấn mỗi giây? |
| Bộ nhớ | Cấu trúc phụ chiếm bao nhiêu RAM? |
| Dung lượng lưu trữ | Có cần lưu chỉ mục hoặc bản dữ liệu đã biến đổi? |
| Cập nhật | Mỗi lần thay đổi dữ liệu tốn bao nhiêu? |
| Khôi phục | Sau khi khởi động lại, cần xây dựng lại hay nạp chỉ mục? |
| I/O và mạng | Truy vấn cần bao nhiêu lần đọc/ghi hoặc trao đổi dữ liệu? |

Một chỉ mục lớn có thể giảm độ trễ nhưng làm tăng dung lượng lưu trữ và thời gian khởi động. Trong hệ thống thời gian thực, giảm độ trễ truy vấn có thể quan trọng hơn tổng số phép toán. Trong hệ thống chạy theo lô, tổng thời gian hoàn thành cả chuỗi có thể là tiêu chí chính.

### 7.2. Dữ liệu được cập nhật thường xuyên

Nếu dữ liệu thay đổi, cần thêm số lần cập nhật u vào mô hình:

\[
T(n,q,u)=P(n)+qQ(n)+uU(n)
\]

Trong đó U(n) là chi phí cập nhật hoặc duy trì cấu trúc. Nếu một cập nhật làm mất hiệu lực toàn bộ chỉ mục, chi phí thực tế có thể bao gồm xây dựng lại. Nếu cập nhật được hỗ trợ tăng dần, U(n) có thể thấp hơn nhưng truy vấn có thể phức tạp hơn.

Nếu dữ liệu được chia thành nhiều phiên bản hoặc nhiều đợt cập nhật, mô hình có thể viết:

\[
T_{\text{total}}=\sum_{s=1}^{m}\left(P_s+\sum_{i=1}^{q_s}Q_{s,i}+\sum_{j=1}^{u_s}U_{s,j}\right)
\]

Mỗi giai đoạn s có thể có một lần chuẩn bị riêng. Cách viết này tránh giả định sai rằng chỉ mục được xây dựng một lần và luôn hợp lệ mãi mãi.

## 8. Chi phí trung bình trên một truy vấn và phân bổ tiền xử lý

Khi có q truy vấn trên cùng dữ liệu, ta có thể tính chi phí trung bình của toàn chuỗi trên mỗi truy vấn:

\[
C_{\text{avg}}(n,q)=\frac{P(n)+qQ(n)}{q}
\]

Với \(q>0\):

\[
C_{\text{avg}}(n,q)=\frac{P(n)}{q}+Q(n)
\]

Thành phần \(P(n)/q\) là phần chi phí tiền xử lý được phân bổ cho mỗi truy vấn trong chuỗi. Khi q tăng, phần này giảm.

Đây là cách phân bổ chi phí vòng đời, hữu ích khi so sánh workload. Không nên nhầm nó với phân tích khấu hao của một chuỗi thao tác động. Phân tích khấu hao thường chứng minh tổng chi phí của mọi chuỗi thao tác bằng một đại lượng, ngay cả khi chi phí của từng thao tác riêng lẻ thay đổi mạnh. Ở đây, ta đang chia chi phí tiền xử lý và truy vấn cho số truy vấn đã thực hiện.

Nếu q = 0, không có truy vấn để chia chi phí. Khi đó hệ thống có thể chưa cần tiền xử lý, trừ khi cấu trúc được chuẩn bị cho lần sử dụng sau hoặc phục vụ một mục đích khác.

### 8.1. q chưa biết trước

Trong thực tế, số truy vấn tương lai có thể chưa biết. Có ba cách tiếp cận:

- **Chuẩn bị ngay:** phù hợp khi truy vấn gần như chắc chắn sẽ đến và độ trễ truy vấn cần thấp.
- **Chuẩn bị khi cần (lazy):** chỉ xây dựng chỉ mục khi có truy vấn đầu tiên cần nó; phù hợp khi nhiều phiên không dùng đến dữ liệu.
- **Dùng cấu trúc tăng dần:** cập nhật cấu trúc theo từng lần nạp dữ liệu hoặc thao tác; phù hợp khi cần cân bằng chi phí chuẩn bị và chi phí duy trì.

Chuẩn bị lazy có thể làm truy vấn đầu tiên chậm hơn các truy vấn sau. Vì vậy, nếu yêu cầu SLA hoặc độ trễ đầu tiên quan trọng, phải đo riêng truy vấn đầu và các truy vấn nóng sau đó.

## 9. Cách đo chi phí tiền xử lý và truy vấn

Để kiểm tra mô hình, cần đo đúng các phần mà mô hình đã tách.

### 9.1. Đo riêng từng giai đoạn

Có thể ghi lại:

1. Thời gian đọc và giải mã dữ liệu.
2. Thời gian xây dựng cấu trúc hoặc chỉ mục.
3. Thời gian một truy vấn sau khi chuẩn bị.
4. Tổng thời gian cho q truy vấn.
5. Thời gian cập nhật và xây dựng lại nếu dữ liệu thay đổi.
6. Bộ nhớ đỉnh trong lúc chuẩn bị và bộ nhớ giữ lại khi phục vụ truy vấn.

Nếu chỉ đo thời gian truy vấn sau khi chỉ mục đã có sẵn, kết quả không đại diện cho tổng chi phí của một lần sử dụng từ đầu.

### 9.2. Thiết kế thí nghiệm theo n và q

Nên thay đổi cả kích thước dữ liệu n lẫn số truy vấn q. Chẳng hạn, giữ n cố định rồi tăng q để quan sát khi nào tiền xử lý được bù lại; sau đó tăng n để xem điểm hòa vốn thay đổi thế nào.

Một bảng ghi kết quả có thể gồm:

| n | q | Thời gian chuẩn bị | Tổng thời gian truy vấn | Tổng thời gian | Bộ nhớ chỉ mục |
|---:|---:|---:|---:|---:|---:|
| 10.000 | 1 | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| 10.000 | 100 | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| 10.000 | 10.000 | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| 100.000 | 100 | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| 100.000 | 10.000 | Chưa đo | Chưa đo | Chưa đo | Chưa đo |

Các ô “Chưa đo” là vị trí để ghi số liệu sau khi chạy benchmark, không phải kết quả thực nghiệm. Mỗi phép đo nên lặp lại nhiều lần và ghi rõ máy, phiên bản chương trình, dữ liệu, cách tạo truy vấn và cách tổng hợp kết quả.

### 9.3. Tách truy vấn lạnh và truy vấn nóng

Một chỉ mục vừa được xây dựng có thể chưa nằm trong cache CPU hoặc hệ thống tệp. Những truy vấn đầu tiên có thể chậm hơn các truy vấn tiếp theo. Ngược lại, nếu ứng dụng thường khởi động lại, trạng thái nóng có thể không đại diện cho hành vi thực tế.

Cần xác định ứng dụng thường chạy theo kiểu nào:

- Khởi động, nạp dữ liệu, xử lý một đợt truy vấn rồi thoát.
- Chạy liên tục và phục vụ nhiều truy vấn.
- Khởi động nhiều lần nhưng dùng lại chỉ mục lưu bền vững.
- Thường xuyên cập nhật dữ liệu và làm mới chỉ mục.

Cách vận hành quyết định phần nào của chi phí cần được tính vào mỗi phiên.

## 10. Những lỗi mô hình hóa thường gặp

**Bỏ qua tiền xử lý.** So sánh hai truy vấn rồi kết luận phương án có chỉ mục luôn tốt hơn, dù chỉ mục cần xây dựng tốn thời gian.

**Tính tiền xử lý cho mỗi truy vấn dù dữ liệu không đổi.** Điều này làm tổng chi phí bị phóng đại nếu cấu trúc có thể tái sử dụng.

**Giả định chỉ mục luôn hợp lệ sau cập nhật.** Dữ liệu thay đổi có thể làm cấu trúc tiền xử lý lỗi thời và truy vấn trả kết quả sai.

**Chỉ dùng một loại truy vấn đại diện.** Workload có nhiều loại truy vấn cần mô hình riêng cho từng loại và tỉ lệ xuất hiện.

**Chỉ báo thời gian trung bình.** Một hệ thống có thể có trung bình thấp nhưng truy vấn đầu tiên hoặc phân vị p99 rất cao. Cần chọn thước đo phù hợp yêu cầu.

**Không tính chi phí trả kết quả.** Truy vấn trả về nhiều bản ghi phải tốn thời gian để tạo hoặc truyền kết quả.

**Không tính bộ nhớ chỉ mục.** Cấu trúc phụ có thể lớn hơn dữ liệu gốc hoặc làm tăng áp lực bộ nhớ.

**Dùng q như một hằng số không giải thích.** Nếu q thay đổi theo người dùng hoặc vòng đời hệ thống, cần giữ q trong công thức và phân tích các kịch bản khác nhau.

## 11. Quy trình lập mô hình cho một hệ thống truy vấn

Với một bài toán có tiền xử lý và nhiều truy vấn, có thể tiến hành theo các bước:

1. **Mô tả dữ liệu:** xác định kích thước n, cấu trúc, phân phối và khả năng thay đổi.
2. **Liệt kê loại truy vấn:** xác định q hoặc số lượng từng loại truy vấn.
3. **Xác định vòng đời:** chỉ mục tồn tại trong bao lâu, khi nào được xây dựng lại và ai tái sử dụng nó.
4. **Chọn phương án:** quét trực tiếp, sắp xếp, bảng băm, prefix sum, cây chỉ mục hoặc cấu trúc phù hợp khác.
5. **Tính tiền xử lý:** lập P(n) cho từng phương án.
6. **Tính truy vấn:** lập Q_j(n) cho từng loại truy vấn và loại cận cần dùng.
7. **Tính cập nhật:** nếu có thay đổi dữ liệu, thêm số lần và chi phí cập nhật.
8. **Tổng hợp:** viết tổng chi phí theo n, q, số lần cập nhật và số giai đoạn.
9. **Xét bộ nhớ và I/O:** đánh giá cấu trúc phụ, lưu trữ, nạp lại và truy cập dữ liệu.
10. **Đo thực nghiệm:** kiểm tra nhiều cặp n, q và workload đại diện; đối chiếu dự đoán với quan sát.

## 12. Bài tập tự kiểm tra

**Bài 1.** Một mảng có n phần tử chưa sắp xếp. Mỗi truy vấn quét toàn bộ mảng. Hãy viết tổng chi phí khi có q truy vấn và cho biết điều gì xảy ra khi q tăng gấp đôi.

**Bài 2.** Một phương án sắp xếp mảng một lần với chi phí \(\Theta(n\log n)\), sau đó trả lời mỗi truy vấn trong \(\Theta(\log n)\). Hãy viết tổng chi phí và so sánh với q lần tìm kiếm tuyến tính.

**Bài 3.** Với truy vấn tổng đoạn, hãy giải thích vì sao bảng tổng tích lũy cần \(\Theta(n)\) tiền xử lý và có thể trả lời mỗi truy vấn trong \(\Theta(1)\).

**Bài 4.** Một bảng băm được xây dựng trong thời gian kỳ vọng \(O(n)\), truy vấn có thời gian kỳ vọng \(O(1)\). Vì sao không nên trình bày đây là cận xấu nhất \(O(n+q)\) nếu chưa xét xử lý va chạm?

**Bài 5.** Một hệ thống có q truy vấn và u cập nhật. Hãy mở rộng công thức tổng chi phí để thể hiện tiền xử lý, truy vấn và cập nhật.

**Bài 6.** Dữ liệu chỉ được truy vấn một lần sau khi chương trình khởi động. Hãy nêu những khoản chi phí cần đo trước khi quyết định có nên xây dựng chỉ mục hay không.

### Gợi ý đáp án

1. Tổng chi phí xấu nhất là \(\Theta(qn)\). Nếu q tăng gấp đôi trong khi n giữ nguyên, số phép kiểm tra và tổng chi phí tăng xấp xỉ gấp đôi theo mô hình này.
2. Phương án có chỉ mục: \(\Theta(n\log n+q\log n)\). Quét tuyến tính q lần: \(\Theta(qn)\). Điểm hòa vốn phụ thuộc n, q và hằng số thực tế.
3. Mỗi phần tử được dùng một lần để tạo prefix, nên tiền xử lý tuyến tính. Sau đó tổng đoạn là hiệu của hai giá trị prefix, dùng số phép toán hằng số.
4. Thời gian kỳ vọng dựa trên giả định về hàm băm và phân phối va chạm. Trường hợp xấu nhất có thể có nhiều va chạm và chi phí tra cứu lớn hơn.
5. Có thể viết \(T(n,q,u)=P(n)+qQ(n)+uU(n)\), nếu các truy vấn và cập nhật có chi phí tương đương; nếu không, dùng tổng theo từng loại thao tác.
6. Cần tính thời gian đọc và giải mã dữ liệu, xây dựng chỉ mục, truy vấn đầu tiên, bộ nhớ chỉ mục, thời gian trả kết quả và tổng thời gian từ khởi động đến khi có kết quả. Nếu chỉ có một truy vấn, tiền xử lý có thể không được bù lại.

## Kết luận

Khi đánh giá một giải pháp phục vụ nhiều truy vấn, phải nhìn toàn bộ vòng đời sử dụng dữ liệu. Tiền xử lý tạo ra chi phí ban đầu và thường tiêu tốn bộ nhớ; truy vấn sử dụng cấu trúc đã chuẩn bị để giảm thời gian xử lý; số lượng truy vấn quyết định khoản đầu tư ban đầu có được bù lại hay không.

Mô hình \(T(n,q)=P(n)+qQ(n)\) là điểm khởi đầu để so sánh các phương án. Khi dữ liệu có cập nhật, nhiều loại truy vấn hoặc nhiều giai đoạn sử dụng, hãy mở rộng mô hình tương ứng. Một quyết định tốt kết hợp phân tích tiệm cận, chi phí bộ nhớ và I/O, điểm hòa vốn cùng đo thực nghiệm trên workload đại diện.
