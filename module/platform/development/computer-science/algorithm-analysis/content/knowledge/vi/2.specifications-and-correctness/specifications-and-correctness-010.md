# Vai trò của phản ví dụ khi kiểm tra một lập luận

Khi phân tích thuật toán, ta thường gặp những phát biểu có dạng “với mọi đầu vào hợp lệ, thuật toán luôn trả về kết quả đúng” hoặc “chi phí của thuật toán không vượt quá một cận đã cho”. Một vài ví dụ chạy đúng có thể giúp ta hiểu cách thuật toán hoạt động, nhưng chưa đủ để xác nhận những phát biểu tổng quát đó. **Phản ví dụ** là một trường hợp cụ thể cho thấy một phát biểu hoặc một bước lập luận không đúng trong phạm vi mà nó tuyên bố.

Phản ví dụ có vai trò đặc biệt trong việc kiểm tra tính đúng đắn. Nó giúp phát hiện tiền điều kiện bị bỏ sót, trường hợp biên chưa được xử lý, bất biến vòng lặp sai, hoặc kết luận được suy ra mà không có đủ căn cứ. Trong phân tích độ phức tạp, ta còn phải xây dựng cả một họ đầu vào hoặc một dãy thao tác để kiểm tra các khẳng định tiệm cận và khấu hao. Biết cách tìm, đánh giá và thu hẹp phản ví dụ giúp ta biến một nghi ngờ thành một vấn đề có thể kiểm tra và sửa chữa.

## 1. Phản ví dụ là gì?

Một mệnh đề phổ quát thường có dạng:

\[
\forall x \in D,\quad P(x) \Rightarrow Q(x)
\]

Trong đó \(D\) là miền đang xét, \(P(x)\) là điều kiện áp dụng và \(Q(x)\) là kết luận cần chứng minh. Một phản ví dụ là một giá trị \(x^\*\) thỏa mãn:

\[
x^\* \in D,\qquad P(x^\*)=\text{đúng},\qquad Q(x^\*)=\text{sai}
\]

Chỉ cần một trường hợp như vậy là đủ bác bỏ mệnh đề phổ quát. Tuy nhiên, trường hợp đó phải thuộc đúng phạm vi của phát biểu. Nếu một thuật toán chỉ cam kết xử lý mảng đã sắp xếp, việc đưa mảng chưa sắp xếp vào rồi quan sát kết quả sai không bác bỏ cam kết có điều kiện ấy. Nó có thể cho thấy người viết chưa nêu rõ tiền điều kiện, hoặc người sử dụng đang gọi thuật toán ngoài phạm vi hỗ trợ.

Ví dụ minh họa giúp người đọc thấy một phát biểu có thể đúng trong một số trường hợp. Phản ví dụ có mục tiêu khác: tìm một trường hợp mà phát biểu thất bại. Hai vai trò này không đối xứng. Một nghìn ví dụ đúng vẫn không chứng minh được một mệnh đề “đúng với mọi đầu vào”, trong khi một phản ví dụ hợp lệ có thể bác bỏ nó ngay lập tức.

Phản ví dụ trong phân tích thuật toán có thể là:

- Một **đầu vào** khiến thuật toán trả về kết quả sai.
- Một **trạng thái** có thể đạt tới trong quá trình chạy nhưng vi phạm bất biến mà lời giải khẳng định.
- Một **đường đi thực thi** làm vòng lặp không kết thúc hoặc làm điều kiện dừng bị xử lý sai.
- Một **họ đầu vào theo kích thước** cho thấy chi phí tăng nhanh hơn cận đã tuyên bố.
- Một **dãy thao tác** làm tổng chi phí vượt quá mức được khẳng định trong phân tích khấu hao.

Cần phân biệt phản ví dụ với trường hợp đầu vào không hợp lệ. Một phản ví dụ cho tính đúng đắn phải đáp ứng tiền điều kiện của đặc tả, trừ khi chính phát biểu đang kiểm tra tuyên bố xử lý mọi đầu vào mà không có tiền điều kiện.

## 2. Phản ví dụ và đặc tả thuật toán

Đặc tả xác định thuật toán phải làm gì và trong điều kiện nào. Một cách biểu diễn quen thuộc là bộ ba Hoare:

\[
\{P\}\ C\ \{Q\}
\]

Trong đó \(P\) là tiền điều kiện, \(C\) là chương trình hoặc thuật toán, và \(Q\) là hậu điều kiện. Với tính đúng đắn từng phần, phát biểu có nghĩa: nếu trạng thái ban đầu thỏa \(P\) và chương trình \(C\) kết thúc, trạng thái cuối phải thỏa \(Q\). Muốn chứng minh tính đúng đắn toàn phần, ta còn phải chứng minh chương trình kết thúc.

Khi kiểm tra một lập luận bằng phản ví dụ, hãy xác định rõ ba yếu tố:

1. Đầu vào có thỏa tiền điều kiện \(P\) không?
2. Chương trình thực sự tạo ra trạng thái hoặc kết quả nào?
3. Kết quả đó có vi phạm hậu điều kiện \(Q\) không?

Nếu đầu vào không thỏa \(P\), nó không bác bỏ bộ ba Hoare. Nếu chương trình không kết thúc, đó là vấn đề đối với tính đúng đắn toàn phần; riêng phát biểu đúng đắn từng phần vẫn có thể đúng một cách rỗng đối với lần chạy không kết thúc.

### 2.1. Ví dụ: tìm kiếm nhị phân trên dữ liệu chưa sắp xếp

Xét phát biểu: “Tìm kiếm nhị phân luôn tìm thấy khóa nếu khóa có trong mảng”. Phát biểu này thiếu một điều kiện quan trọng: mảng phải được sắp xếp theo thứ tự tương ứng với phép so sánh.

Giả sử thuật toán tìm khóa 2 trong mảng:

\[
A=[1,3,2]
\]

Với cách tìm kiếm nhị phân trên khoảng nửa mở \([lo,hi)\), ban đầu \(lo=0\), \(hi=3\). Vị trí giữa là \(mid=1\), có giá trị 3. Vì 2 nhỏ hơn 3, thuật toán chỉ tiếp tục tìm ở nửa trái, tức khoảng chứa chỉ số 0. Tại đó giá trị là 1; thuật toán loại bỏ phần tử này và kết thúc với kết quả không tìm thấy. Trong khi đó, khóa 2 vẫn tồn tại ở chỉ số 2.

Đầu vào này bác bỏ phát biểu không điều kiện “luôn tìm thấy nếu khóa tồn tại”. Nó không bác bỏ phát biểu chính xác hơn:

> Nếu mảng được sắp xếp theo thứ tự tăng dần, phép so sánh nhất quán với thứ tự đó và việc truy cập phần tử giữa có chi phí phù hợp, tìm kiếm nhị phân sẽ tìm được khóa nếu khóa xuất hiện trong mảng.

Phản ví dụ giúp phát hiện tiền điều kiện còn thiếu và buộc ta viết lại phát biểu với phạm vi chính xác.

### 2.2. Ví dụ: tìm giá trị lớn nhất

Xét thuật toán giả định sau:

    maxValue = 0
    for each x in A:
        if x > maxValue:
            maxValue = x
    return maxValue

Lập luận có thể nói rằng maxValue luôn là phần tử lớn nhất đã duyệt. Nhưng với đầu vào hợp lệ không rỗng:

\[
A=[-5,-2]
\]

Biến maxValue khởi đầu bằng 0 và không được cập nhật. Thuật toán trả về 0, dù 0 không xuất hiện trong mảng và giá trị lớn nhất đúng là -2. Đây là phản ví dụ vì đầu vào thỏa điều kiện mảng không rỗng nhưng hậu điều kiện “trả về phần tử lớn nhất của mảng” bị vi phạm.

Một cách sửa là khởi tạo maxValue bằng \(A[0]\), sau đó duyệt các phần tử còn lại. Cách sửa này đòi hỏi tiền điều kiện mảng không rỗng. Nếu bài toán cho phép mảng rỗng, đặc tả phải quy định rõ kết quả cho trường hợp đó, chẳng hạn trả về một giá trị biểu thị không có phần tử hoặc báo lỗi đầu vào.

## 3. Dùng phản ví dụ để kiểm tra một chứng minh

Một chứng minh thường gồm nhiều mệnh đề trung gian. Ta không chỉ kiểm tra kết luận cuối cùng mà còn cần kiểm tra từng giả định và phép suy luận. Một phản ví dụ có thể cho thấy:

- Mệnh đề khởi đầu không đúng.
- Một bước biến đổi không bảo toàn tính chất.
- Điều kiện dừng không đủ để suy ra hậu điều kiện.
- Một trường hợp biên bị bỏ qua.
- Một giả định được sử dụng nhưng chưa được nêu trong đề bài.

### 3.1. Kiểm tra bất biến vòng lặp

Bất biến vòng lặp là mệnh đề được khẳng định đúng tại một điểm xác định của mỗi lần lặp. Để chứng minh một bất biến, ta cần kiểm tra khởi tạo, duy trì và kết thúc.

Phản ví dụ có thể nhắm vào từng phần:

- **Khởi tạo:** tìm một trạng thái ban đầu hợp lệ mà mệnh đề bất biến đã sai trước lần lặp đầu tiên.
- **Duy trì:** tìm một trạng thái có thể đạt tới, thỏa bất biến ở đầu vòng lặp, nhưng sau khi thực hiện thân vòng lặp thì bất biến sai.
- **Kết thúc:** tìm một trạng thái thỏa bất biến và điều kiện dừng nhưng không thỏa hậu điều kiện cần chứng minh.

Trở lại thuật toán tìm giá trị lớn nhất khởi tạo maxValue bằng 0, một bất biến cần có là: sau khi đã xử lý \(i\) phần tử đầu tiên, maxValue bằng giá trị lớn nhất trong \(i\) phần tử đó. Với \(A=[-5,-2]\), sau khi xử lý phần tử đầu tiên -5, maxValue vẫn bằng 0 trong khi giá trị lớn nhất của đoạn đã xử lý là -5. Bất biến không được duy trì qua bước này. Vì vậy, không thể dùng nó làm nền tảng cho chứng minh.

Khi tìm phản ví dụ cho bước duy trì, cần dùng trạng thái có thể xuất hiện theo luồng thực thi và thỏa điều kiện của bước đang xét. Một trạng thái bất kỳ trong không gian trạng thái, nhưng không thể đạt tới từ đầu vào hợp lệ, chưa đủ để bác bỏ một bất biến chỉ được yêu cầu trên các trạng thái có thể đạt tới.

### 3.2. Kiểm tra lập luận về tính dừng

Để chứng minh vòng lặp kết thúc, ta thường chọn một đại lượng biến thiên có giá trị trong một tập có thứ tự tốt, chẳng hạn số nguyên không âm, và chứng minh đại lượng đó giảm nghiêm ngặt sau mỗi lần lặp.

Nếu lập luận cho rằng biến \(n-i\) luôn giảm, hãy kiểm tra xem mọi nhánh của vòng lặp có thực sự làm \(i\) tăng không. Nếu có nhánh không thay đổi \(i\), hãy kiểm tra liệu nhánh đó có thể lặp lại mà không làm thay đổi trạng thái quyết định điều kiện vòng lặp hay không; một trạng thái như vậy có thể dẫn đến vòng lặp vô hạn. Nếu \(i\) có thể giảm hoặc đại lượng biến thiên có thể âm, điều kiện giảm trong tập số nguyên không âm cũng chưa được thiết lập.

Cần phân biệt phản ví dụ cho chứng minh với một lần chạy dài. Một chương trình chạy lâu chưa chứng minh nó không kết thúc. Muốn bác bỏ một tuyên bố kết thúc tổng quát, ta cần chỉ ra một đầu vào hợp lệ mà chương trình không kết thúc, hoặc một chuỗi trạng thái có thể tiếp tục vô hạn theo quy tắc của chương trình.

## 4. Phản ví dụ trong phân tích độ phức tạp

Các phát biểu về độ phức tạp thường nói về một hàm chi phí theo kích thước đầu vào. Chẳng hạn, khẳng định \(T(n)=O(n)\) có nghĩa là tồn tại các hằng số \(c>0\) và \(n_0\) sao cho:

\[
T(n)\leq c n \quad \text{với mọi } n\geq n_0
\]

Một phép đo chậm tại một kích thước nhỏ chưa đủ bác bỏ cận \(O(n)\), vì hằng số \(c\) và ngưỡng \(n_0\) có thể lớn. Để bác bỏ một cận tiệm cận, ta cần lập luận cho thấy không thể chọn được các hằng số thỏa định nghĩa khi kích thước tăng.

Ví dụ, một thuật toán có hai vòng lặp lồng nhau, mỗi vòng duyệt qua \(n\) phần tử, thực hiện số phép toán tỷ lệ với:

\[
T(n)=n^2
\]

Nếu ai đó khẳng định \(T(n)=O(n)\), ta xét tỷ số:

\[
\frac{T(n)}{n}=n
\]

Tỷ số này tăng không bị chặn khi \(n\) tăng. Do đó không tồn tại một hằng số \(c\) cố định để \(n^2\leq cn\) với mọi \(n\) đủ lớn. Họ đầu vào có kích thước tăng dần đóng vai trò phản ví dụ cho cận tuyến tính.

Với các dạng phân tích khác, cách xây dựng phản ví dụ cũng phải phù hợp với chính phát biểu:

- **Cận xấu nhất:** cần chỉ ra đầu vào hoặc họ đầu vào làm chi phí vượt cận được tuyên bố.
- **Cận tốt nhất:** cần xét đúng lượng từ của phát biểu. Chẳng hạn, để bác bỏ một cận dưới cho chi phí tốt nhất, hãy tìm các kích thước tùy ý lớn có đầu vào rẻ hơn mức cận cho phép; để xác nhận cận trên, cần chỉ ra đầu vào tương ứng cho mọi kích thước đủ lớn.
- **Cận trung bình:** phải biết phân phối đầu vào; một trường hợp hiếm có thể không làm thay đổi trung bình.
- **Chi phí kỳ vọng của thuật toán ngẫu nhiên:** cần xét xác suất theo các lựa chọn ngẫu nhiên và, nếu có, phân phối đầu vào.
- **Phân tích khấu hao:** cần xem cả dãy thao tác. Một thao tác riêng lẻ có thể rất tốn kém mà chi phí khấu hao trung bình vẫn là hằng số; để bác bỏ cận khấu hao, cần một họ dãy thao tác có tổng chi phí tăng nhanh hơn cận được nêu.

Do đó, không phải lúc nào một đầu vào đơn lẻ cũng đủ để bác bỏ một tuyên bố về hiệu năng. Với mệnh đề tiệm cận, phản ví dụ thường phải là một họ trường hợp theo \(n\), hoặc một lập luận cho thấy tỷ số chi phí không bị chặn như yêu cầu.

## 5. Cách tìm một phản ví dụ có sức thuyết phục

Tìm phản ví dụ hiệu quả là một kỹ năng có thể rèn luyện. Thay vì thử dữ liệu ngẫu nhiên một cách không định hướng, hãy đi từ cấu trúc của phát biểu đến những trường hợp có khả năng làm lộ điểm yếu.

### 5.1. Xác định chính xác điều cần bác bỏ

Viết lại lập luận dưới dạng mệnh đề rõ ràng. Xác định các lượng từ như “mọi”, “tồn tại”, “luôn”, “không bao giờ”, “trung bình” và “trong trường hợp xấu nhất”. Các từ này quyết định loại phản ví dụ cần tìm.

Nếu phát biểu là “với mọi mảng không rỗng, thuật toán trả về phần tử lớn nhất”, ta cần một mảng không rỗng làm thuật toán trả sai. Với một khẳng định tiệm cận có lượng từ như “ở mọi kích thước đủ lớn, tồn tại đầu vào khiến chi phí vượt một mức nào đó”, ta phải xây dựng một họ đầu vào theo kích thước. Một trường hợp đơn lẻ chỉ cho biết điều xảy ra ở kích thước đó, chưa xác lập hay bác bỏ một cận tiệm cận.

### 5.2. Giữ nguyên tiền điều kiện

Đọc kỹ miền đầu vào và giả định. Nếu phát biểu nói về đồ thị vô hướng liên thông, hãy tìm phản ví dụ trong các đồ thị vô hướng liên thông. Một đồ thị có hướng hoặc không liên thông không phải phản ví dụ hợp lệ cho phát biểu đó.

Khi phát hiện thuật toán chỉ chạy đúng nếu có một điều kiện chưa được nêu, hãy phân biệt hai việc: bác bỏ phát biểu hiện tại và đề xuất một phát biểu sửa đổi có điều kiện. Điều này giúp tránh kết luận quá rộng từ một trường hợp không phù hợp.

### 5.3. Ưu tiên trường hợp biên và cấu trúc đặc biệt

Các lỗi thường tập trung ở những trường hợp ít được chú ý:

- Kích thước nhỏ nhất được phép, đặc biệt là 0 hoặc 1.
- Dãy chỉ có số âm, số dương, số 0 hoặc các phần tử bằng nhau.
- Giá trị trùng lặp ở đầu, giữa hoặc cuối dãy.
- Khóa tìm kiếm nằm ngoài miền giá trị hoặc không xuất hiện.
- Dữ liệu đã tăng dần, giảm dần, gần có thứ tự hoặc đảo ngược.
- Đồ thị có một đỉnh, không có cạnh, là đường đi, chu trình, cây hoặc đồ thị dày.
- Giá trị gần giới hạn kiểu dữ liệu, có thể gây tràn số.
- Đầu vào khiến đệ quy đạt độ sâu lớn hoặc chạm trường hợp cơ sở.

Không phải mọi bài toán đều cần thử tất cả các trường hợp trên. Hãy chọn trường hợp liên quan trực tiếp đến giả định và bước lập luận đang kiểm tra.

### 5.4. Thu nhỏ phản ví dụ

Một phản ví dụ nhỏ thường dễ hiểu và dễ dùng để sửa lỗi hơn một đầu vào lớn. Nếu một bộ dữ liệu dài làm chương trình sai, hãy thử bỏ bớt phần tử, giảm giá trị, loại bỏ cạnh hoặc rút ngắn dãy thao tác trong khi vẫn giữ lỗi.

Quá trình này thường được gọi là thu nhỏ phản ví dụ. Mục tiêu là tìm một trường hợp đơn giản mà:

1. Vẫn thỏa tiền điều kiện.
2. Vẫn làm phát biểu hoặc chương trình thất bại.
3. Loại bỏ được các chi tiết không cần thiết để giải thích nguyên nhân.

Ví dụ, nếu một thuật toán xử lý sai trên một mảng 1.000 phần tử, việc thu nhỏ có thể cho thấy lỗi xuất hiện ngay với mảng hai phần tử có giá trị âm. Khi đó, nguyên nhân khởi tạo biến sẽ dễ nhận ra hơn.

## 6. Phản ví dụ, kiểm thử và chứng minh hình thức

Phản ví dụ có thể xuất hiện từ nhiều hoạt động khác nhau:

- **Kiểm thử thủ công:** người kiểm thử chủ động chọn trường hợp biên dựa trên hiểu biết về thuật toán.
- **Kiểm thử dựa trên thuộc tính:** tạo nhiều đầu vào và kiểm tra các tính chất tổng quát, chẳng hạn kết quả sắp xếp phải có thứ tự và bảo toàn số lần xuất hiện của từng phần tử.
- **Fuzz testing:** sinh đầu vào tự động để tìm trường hợp làm chương trình lỗi, treo hoặc vi phạm điều kiện.
- **Kiểm chứng hình thức:** dùng lập luận logic hoặc công cụ để tìm trạng thái vi phạm đặc tả hay chứng minh rằng không tồn tại trạng thái như vậy trong mô hình đã xác định.

Các kỹ thuật này hỗ trợ nhau nhưng không thay thế lẫn nhau. Một phản ví dụ do kiểm thử tìm được có thể bác bỏ một tuyên bố phổ quát. Ngược lại, việc chạy hàng triệu ca kiểm thử mà không thấy lỗi không tự động chứng minh thuật toán đúng với mọi đầu vào. Nếu miền đầu vào hữu hạn và đã kiểm tra đầy đủ mọi trường hợp bằng một bộ kiểm tra đáng tin cậy, ta có thể có bảo đảm cho miền hữu hạn đó; kết luận vẫn không tự mở rộng sang miền lớn hơn hoặc không giới hạn.

Trong chứng minh hình thức, việc không tìm thấy phản ví dụ trong một mô hình hữu hạn cũng cần được diễn giải đúng phạm vi. Kết quả phụ thuộc vào mô hình, giả định, giới hạn trạng thái và tính đầy đủ của công cụ. Một mô hình bỏ sót tràn số, đồng thời hoặc hành vi I/O có thể không phản ánh đầy đủ chương trình thực tế.

## 7. Những sai lầm khi sử dụng phản ví dụ

**Dùng đầu vào vi phạm tiền điều kiện.** Trường hợp đó có thể chỉ ra tài liệu đặc tả chưa rõ, nhưng không bác bỏ kết luận có điều kiện.

**Cho rằng một ví dụ đúng chứng minh được mệnh đề phổ quát.** Ví dụ chỉ minh họa; muốn chứng minh “với mọi đầu vào” phải có lập luận bao quát toàn bộ miền.

**Cho rằng không tìm được phản ví dụ nghĩa là không có phản ví dụ.** Việc tìm kiếm hữu hạn chỉ khảo sát những trường hợp đã thử, trừ khi miền được xét đã được duyệt đầy đủ.

**Dùng một phép đo để bác bỏ cận tiệm cận.** Thời gian thực tế còn phụ thuộc hằng số, môi trường và dữ liệu. Cận tiệm cận cần được kiểm tra theo định nghĩa khi kích thước tăng.

**Nhầm một thao tác đắt với cận khấu hao sai.** Phân tích khấu hao xét tổng chi phí của dãy thao tác. Cần đánh giá toàn bộ dãy và cách chi phí được phân bổ.

**Sửa thuật toán nhưng không sửa chứng minh.** Khi phản ví dụ làm thay đổi cách khởi tạo, điều kiện vòng lặp hoặc miền đầu vào, bất biến và các bước chứng minh liên quan cũng phải được kiểm tra lại.

**Thu nhỏ dữ liệu đến mức làm mất lỗi.** Một phản ví dụ tối giản vẫn phải giữ nguyên nguyên nhân thất bại và thỏa tiền điều kiện.

## 8. Quy trình kiểm tra một lập luận bằng phản ví dụ

Có thể áp dụng quy trình sau khi đọc một lời giải hoặc một chứng minh:

1. **Ghi lại kết luận.** Xác định chính xác điều đang được khẳng định: tính đúng đắn, tính dừng, cận thời gian, cận bộ nhớ hay chi phí của một dãy thao tác.
2. **Liệt kê giả định.** Nêu miền đầu vào, tiền điều kiện, mô hình tính toán và loại phân tích đang dùng.
3. **Tách các bước suy luận.** Đánh dấu mệnh đề khởi tạo, bất biến, bước duy trì, điều kiện dừng và kết luận cuối.
4. **Tạo trường hợp có khả năng phá vỡ từng bước.** Ưu tiên kích thước nhỏ, giá trị biên, dữ liệu trùng lặp, cấu trúc đặc biệt và nhánh ít được kiểm tra.
5. **Mô phỏng chính xác.** Theo dõi trạng thái, biến, chỉ số và kết quả sau mỗi bước; không suy đoán chỉ từ tên thuật toán.
6. **Đối chiếu với đặc tả.** Kiểm tra đầu vào có hợp lệ không và hậu điều kiện nào bị vi phạm.
7. **Thu nhỏ và giải thích.** Tìm trường hợp đơn giản nhất có thể và xác định nguyên nhân gốc.
8. **Sửa phát biểu hoặc thuật toán.** Bổ sung tiền điều kiện còn thiếu, sửa mã, điều chỉnh bất biến hoặc thay đổi kết luận độ phức tạp.
9. **Kiểm tra lại toàn bộ lập luận.** Một thay đổi nhỏ có thể ảnh hưởng đến tính dừng, tính đúng đắn hoặc chi phí.

Phản ví dụ hoàn thành vai trò khi nó làm rõ chính xác mệnh đề nào sai, vì sao sai và điều kiện nào cần thay đổi để có một phát biểu đúng.

## 9. Bài tập tự luyện

1. Một thuật toán tìm kiếm nhị phân được tuyên bố “tìm thấy mọi khóa có trong mảng”. Hãy tạo một phản ví dụ nhỏ, mô phỏng các bước chạy và nêu tiền điều kiện còn thiếu.
2. Một thuật toán tìm giá trị lớn nhất khởi tạo biến kết quả bằng 0. Hãy tìm đầu vào hợp lệ làm thuật toán sai và đề xuất cách sửa cùng tiền điều kiện phù hợp.
3. Một chứng minh vòng lặp nói rằng chỉ số \(i\) luôn tăng sau mỗi lần lặp. Hãy nêu loại nhánh hoặc trạng thái nào có thể bác bỏ bước duy trì hoặc chứng minh tính dừng.
4. Một người đo thuật toán ở ba kích thước và thấy thời gian tăng gần tuyến tính, sau đó kết luận thuật toán có cận \(O(n)\). Vì sao dữ liệu này chưa đủ chứng minh cận? Muốn bác bỏ cận \(O(n)\), cần xây dựng lập luận theo kích thước như thế nào?
5. Một cấu trúc dữ liệu có thao tác đôi khi tốn \(O(n)\), nhưng được tuyên bố có chi phí khấu hao \(O(1)\). Vì sao một lần gọi tốn \(O(n)\) chưa đủ bác bỏ tuyên bố? Cần xem xét đối tượng nào?
6. Hãy chọn một thuật toán đã học, viết một phát biểu phổ quát về tính đúng đắn của nó, liệt kê tiền điều kiện và tự tìm một phản ví dụ cho một phiên bản cố ý bị sửa sai.

Phản ví dụ là công cụ sắc bén để kiểm tra giới hạn của một lập luận. Nó giúp ta nhận ra một chứng minh đang dựa vào giả định nào, một thuật toán thất bại ở trường hợp nào và một kết luận về chi phí cần được kiểm tra ra sao. Khi dùng phản ví dụ đúng phạm vi và kết hợp với chứng minh tổng quát, ta có thể xây dựng đặc tả rõ ràng hơn, sửa thuật toán có căn cứ và đánh giá độ phức tạp chặt chẽ hơn.
