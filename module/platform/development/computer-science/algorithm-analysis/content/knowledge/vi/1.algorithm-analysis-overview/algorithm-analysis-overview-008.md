# Vai trò của giả định, chứng minh và đo lường thực nghiệm

Phân tích thuật toán cần trả lời ba câu hỏi khác nhau: thuật toán được đánh giá trong điều kiện nào, vì sao nó cho kết quả đúng và khi chạy thực tế nó tiêu tốn bao nhiêu tài nguyên. **Giả định, chứng minh và đo lường thực nghiệm** lần lượt làm rõ ba câu hỏi đó. Chúng bổ sung cho nhau: giả định xác định phạm vi của kết luận, chứng minh thiết lập bảo đảm bằng lập luận toán học, còn thực nghiệm cho biết một cách cài đặt cụ thể hoạt động ra sao trên dữ liệu và môi trường cụ thể.

Nếu thiếu một trong ba góc nhìn, kết luận về thuật toán dễ bị hiểu sai. Một chứng minh có thể đúng nhưng chỉ áp dụng khi dữ liệu thỏa điều kiện mà người đọc không biết. Một chương trình có thể chạy nhanh trên vài bộ dữ liệu nhưng chậm khi kích thước tăng. Một phép đo có thể cho kết quả đẹp nhưng không chứng minh chương trình luôn trả về đáp án đúng.

## 1. Ba góc nhìn trả lời ba câu hỏi

| Góc nhìn | Câu hỏi chính | Kết quả thu được | Giới hạn cần nhớ |
|---|---|---|---|
| Giả định và mô hình | Bài toán, đầu vào và môi trường được mô tả như thế nào? | Phạm vi áp dụng và mô hình chi phí | Kết luận chỉ có giá trị khi các điều kiện đã nêu phù hợp |
| Chứng minh | Vì sao thuật toán thỏa đặc tả với mọi đầu vào thuộc phạm vi? | Bảo đảm về tính đúng đắn và, khi cần, cận độ phức tạp | Chứng minh phụ thuộc vào đặc tả và giả định |
| Đo lường thực nghiệm | Cài đặt đang chạy tốn thời gian, bộ nhớ và I/O bao nhiêu? | Dữ liệu quan sát được trong một môi trường xác định | Kết quả phụ thuộc máy, chương trình, dữ liệu và cách đo |

Ba góc nhìn có mối liên hệ theo một chuỗi:

1. Nêu rõ bài toán và các điều kiện được giả định.
2. Chọn mô hình tính toán để xác định thao tác nào được tính chi phí.
3. Chứng minh thuật toán đáp ứng đặc tả và phân tích chi phí theo mô hình.
4. Cài đặt thuật toán, thiết kế thí nghiệm và đo trên các trường hợp đại diện.
5. Đối chiếu kết quả để xác định mô hình có sát thực tế hay cần điều chỉnh.

Chúng cũng tạo thành một vòng phản hồi. Nếu phép đo khác xa dự đoán, ta có thể phát hiện giả định chưa phù hợp, chi phí bị bỏ sót hoặc một điểm nghẽn trong cài đặt. Khi đó cần xem lại mô hình và thí nghiệm; nếu thay đổi thuật toán hoặc đặc tả, cần kiểm tra lại chứng minh tương ứng.

## 2. Giả định xác định phạm vi của phân tích

Một thuật toán không tồn tại trong khoảng trống. Nó xử lý một kiểu đầu vào, theo một đặc tả, trên một mô hình tính toán và trong một môi trường nhất định. Phân tích chỉ có ý nghĩa khi các điều kiện này được nói rõ.

### 2.1. Giả định về bài toán và đầu vào

Cần xác định:

- **Miền đầu vào:** giá trị nào được phép xuất hiện? Ví dụ, mảng có thể chứa số âm hay chỉ chứa số nguyên không âm?
- **Đặc tính đầu vào:** dữ liệu đã được sắp xếp chưa, có phần tử trùng lặp không, đồ thị có liên thông không?
- **Kích thước đầu vào:** đại lượng nào biểu diễn quy mô bài toán? Với mảng, thường dùng số phần tử \(n\); với đồ thị, có thể cần cả số đỉnh \(V\) và số cạnh \(E\).
- **Đặc tả đầu ra:** thuật toán phải trả về một giá trị, một vị trí, một đường đi hay mọi nghiệm? Khi có nhiều đáp án hợp lệ, tiêu chí chọn đáp án là gì?

Không phải lúc nào một con số cũng mô tả đủ kích thước. Một số nguyên rất lớn có thể cần nhiều bit để biểu diễn; một đồ thị có cùng số đỉnh nhưng số cạnh khác nhau có thể tạo ra khối lượng công việc rất khác nhau. Vì vậy, chọn tham số đầu vào phù hợp là một phần của mô hình.

### 2.2. Giả định về mô hình tính toán và chi phí

Ký pháp tiệm cận mô tả tốc độ tăng của chi phí theo kích thước đầu vào. Để đếm chi phí, ta phải quyết định thao tác nào được xem là đơn vị và chi phí nào được tính riêng.

Trong mô hình RAM đơn giản, các thao tác cơ bản như đọc một ô mảng, so sánh hai số máy hoặc thực hiện một phép toán số học thường được giả định có chi phí hằng số. Giả định này thuận tiện để phân tích vòng lặp và thuật toán trên cấu trúc dữ liệu trong bộ nhớ.

Tuy nhiên, giả định đó không phải lúc nào cũng sát thực tế:

- Số nguyên có độ dài tùy ý có chi phí phụ thuộc số bit; phân tích theo số phép toán có thể bỏ qua chi phí xử lý các số rất lớn.
- Truy cập bộ nhớ chính, cache và lưu trữ ngoài có độ trễ khác nhau.
- Đọc dữ liệu từ đĩa hoặc truyền qua mạng có thể tốn hơn nhiều phép tính trên CPU.
- Thuật toán song song phải tính đến thời gian phối hợp, đồng bộ và truyền dữ liệu giữa các bộ xử lý.

Do đó, một kết quả như \(O(n)\) chỉ diễn giải được khi biết \(n\) là gì và chi phí của thao tác cơ bản được định nghĩa ra sao. Với bài toán bị chi phối bởi I/O, số lần đọc hoặc ghi khối dữ liệu có thể là thước đo phù hợp hơn số phép toán CPU.

### 2.3. Giả định về trường hợp và xác suất

Phân tích thời gian có thể xét nhiều loại bảo đảm:

- **Trường hợp xấu nhất:** chi phí lớn nhất trong mọi đầu vào có kích thước đã cho.
- **Trường hợp tốt nhất:** chi phí nhỏ nhất; hữu ích để hiểu giới hạn thuận lợi nhưng thường không đại diện cho tải thực tế.
- **Trường hợp trung bình:** chi phí trung bình theo một phân phối đầu vào được xác định.
- **Chi phí kỳ vọng:** trung bình theo các lựa chọn ngẫu nhiên của thuật toán, theo phân phối đã nêu của đầu vào, hoặc cả hai.

Nói “thời gian trung bình” mà không nêu phân phối là chưa đủ. Hai tập dữ liệu có cùng kích thước nhưng phân bố khác nhau có thể dẫn đến chi phí rất khác. Với thuật toán ngẫu nhiên, cần chỉ rõ nguồn ngẫu nhiên và đại lượng đang lấy kỳ vọng.

### 2.4. Ví dụ: tìm kiếm nhị phân

Tìm kiếm nhị phân thường được mô tả có thời gian \(O(\log n)\). Kết luận này dựa trên các điều kiện:

1. Mảng đã được sắp xếp theo thứ tự tương ứng với phép so sánh.
2. Thuật toán có thể truy cập phần tử ở vị trí giữa trong thời gian hằng số.
3. Phép so sánh có chi phí hằng số trong mô hình đang dùng.
4. Đầu vào có \(n\) phần tử và thuật toán duy trì đúng khoảng tìm kiếm.

Nếu áp dụng cách cài đặt tương tự trên danh sách liên kết, việc đi đến phần tử giữa không còn là thao tác hằng số. Số lần so sánh có thể vẫn giảm theo logarit, nhưng chi phí di chuyển qua danh sách làm tổng thời gian khác đi. Như vậy, chỉ nêu tên thuật toán và ký pháp \(O(\log n)\) mà không nêu cấu trúc dữ liệu cùng mô hình truy cập sẽ dẫn đến kết luận thiếu điều kiện.

## 3. Chứng minh thiết lập bảo đảm về tính đúng đắn

Đoạn chương trình chạy thành công trên một số ví dụ không đủ để chứng minh thuật toán đúng. Chứng minh cần liên kết đặc tả bài toán với từng bước của thuật toán, để lập luận áp dụng cho mọi đầu vào thuộc miền đã xác định.

### 3.1. Đặc tả bằng tiền điều kiện và hậu điều kiện

Có thể mô tả một thao tác bằng hai phần:

- **Tiền điều kiện:** điều gì phải đúng trước khi thuật toán bắt đầu.
- **Hậu điều kiện:** điều gì được bảo đảm đúng khi thuật toán kết thúc.

Ví dụ, với tìm kiếm nhị phân, tiền điều kiện gồm việc mảng đã sắp xếp. Hậu điều kiện có thể yêu cầu: nếu giá trị cần tìm xuất hiện thì trả về một chỉ số chứa giá trị đó; nếu không xuất hiện thì báo không tìm thấy.

Đặc tả cần xử lý rõ trường hợp biên như mảng rỗng, phần tử không tồn tại và dữ liệu trùng lặp. Nếu yêu cầu trả về vị trí xuất hiện đầu tiên, thuật toán và chứng minh phải phản ánh yêu cầu đó; chứng minh cho việc tìm thấy bất kỳ vị trí nào chưa đủ.

### 3.2. Bất biến vòng lặp

Bất biến vòng lặp là một mệnh đề luôn đúng tại một điểm xác định trong mỗi lần lặp. Đây là công cụ phổ biến để chứng minh thuật toán có vòng lặp.

Một chứng minh bất biến thường có ba bước:

1. **Khởi tạo:** chứng minh bất biến đúng trước lần lặp đầu tiên.
2. **Duy trì:** giả sử bất biến đúng ở đầu một lần lặp; chứng minh các thao tác trong lần lặp giữ nó đúng ở đầu lần tiếp theo.
3. **Kết thúc:** kết hợp bất biến với điều kiện dừng để suy ra hậu điều kiện.

Với tìm kiếm nhị phân, có thể dùng khoảng nửa mở \([lo, hi)\). Bất biến là: nếu giá trị cần tìm còn tồn tại trong mảng thì một vị trí hợp lệ của nó vẫn nằm trong khoảng này. Ban đầu, khoảng là toàn bộ mảng. Mỗi lần so sánh với phần tử giữa loại bỏ một nửa khoảng mà theo thứ tự đã sắp xếp không thể chứa giá trị cần tìm. Khi khoảng rỗng, không còn vị trí nào có thể chứa giá trị đó; nếu thuật toán trả về ngay khi tìm thấy, chỉ số trả về được kiểm tra bằng phép so sánh tại vị trí giữa.

### 3.3. Tính dừng và tính đúng đắn toàn phần

Một lập luận cho thấy nếu thuật toán kết thúc thì kết quả thỏa hậu điều kiện được gọi là tính đúng đắn từng phần. Để bảo đảm thuật toán luôn cho kết quả trong thời gian hữu hạn, còn phải chứng minh nó kết thúc.

Với vòng lặp, có thể chọn một **đại lượng biến thiên**: một giá trị không âm và giảm nghiêm ngặt sau mỗi lần lặp. Vì không thể giảm vô hạn trong tập số nguyên không âm, vòng lặp phải dừng.

Trong tìm kiếm nhị phân, độ dài khoảng \(hi-lo\) là đại lượng biến thiên. Mỗi bước làm khoảng ngắn hơn; khi độ dài bằng không, điều kiện lặp không còn đúng. Kết hợp chứng minh bất biến và chứng minh kết thúc cho ta bảo đảm về tính đúng đắn toàn phần.

### 3.4. Chứng minh độ phức tạp cũng cần giả định

Sau khi xác định thuật toán đúng, ta phân tích số thao tác hoặc lượng tài nguyên mà nó sử dụng. Với tìm kiếm nhị phân, mỗi vòng lặp giảm kích thước khoảng còn lại xuống không quá khoảng một nửa. Vì vậy, số vòng lặp tăng theo \(O(\log n)\).

Đây là kết luận về số bước trong mô hình đã nêu. Nếu một bước chứa thao tác không có chi phí hằng số, chẳng hạn truy cập tuần tự đến vị trí giữa của danh sách liên kết, cần tính chi phí đó vào tổng thể. Phân tích độ phức tạp không thay thế chứng minh tính đúng đắn: một thuật toán có thể rất nhanh nhưng trả kết quả sai.

## 4. Đo lường thực nghiệm cho biết cài đặt hoạt động ra sao

Phân tích lý thuyết giúp dự đoán xu hướng khi quy mô đầu vào tăng. Đo lường thực nghiệm quan sát một chương trình cụ thể khi chạy trên máy, hệ điều hành, trình biên dịch hoặc môi trường thực thi và bộ dữ liệu cụ thể.

### 4.1. Chọn đại lượng cần đo

Đại lượng đo phải gắn với mục tiêu:

- **Thời gian chạy:** thời gian thực từ lúc bắt đầu đến khi hoàn thành, hoặc thời gian CPU thực sự sử dụng.
- **Bộ nhớ:** bộ nhớ cực đại, bộ nhớ phụ trợ hoặc lượng cấp phát trong quá trình chạy.
- **I/O:** số lần đọc ghi, lượng dữ liệu truyền hoặc thời gian chờ lưu trữ.
- **Hiệu năng dịch vụ:** độ trễ theo yêu cầu, thông lượng và các phân vị độ trễ.
- **Hiệu năng song song:** thời gian chạy theo số bộ xử lý, mức tăng tốc và hiệu suất sử dụng tài nguyên.

Không nên gộp mọi đại lượng thành một con số “nhanh hơn”. Một thuật toán có thể giảm thời gian nhưng dùng thêm bộ nhớ; một hệ thống có thể tăng thông lượng nhưng làm độ trễ ở phân vị cao xấu đi.

### 4.2. Thiết kế phép đo có thể lặp lại

Một thí nghiệm có ích cần mô tả đủ để người khác hiểu và lặp lại:

1. **Nêu câu hỏi hoặc giả thuyết.** Ví dụ: thời gian của hai cách cài đặt tăng khác nhau khi số phần tử tăng.
2. **Chọn bộ dữ liệu.** Dùng nhiều kích thước và nhiều dạng đầu vào có liên quan đến bài toán; ghi rõ cách tạo dữ liệu và phân phối nếu có yếu tố ngẫu nhiên.
3. **Giữ điều kiện so sánh nhất quán.** Hai chương trình cần giải cùng một đặc tả, nhận cùng dữ liệu và chạy trong môi trường tương đương.
4. **Mô tả môi trường.** Ghi cấu hình máy, hệ điều hành, phiên bản trình biên dịch hoặc runtime, tùy chọn biên dịch và các thiết lập có ảnh hưởng.
5. **Chạy thử và đo lặp lại.** Có thể cần lượt chạy làm nóng để giảm ảnh hưởng của khởi tạo, nạp mã hoặc cache. Thực hiện nhiều lần và báo cáo cách tổng hợp như trung vị, trung bình hoặc phân vị.
6. **Kiểm tra kết quả.** Xác nhận các cách cài đặt tạo ra kết quả phù hợp đặc tả; phép đo tốc độ không có ý nghĩa nếu một chương trình tính sai.
7. **Báo cáo giới hạn.** Nêu các yếu tố chưa kiểm soát được và phạm vi mà kết quả có thể đại diện.

Khi so sánh, cần tránh để một chương trình chạy trong lúc máy đang tải nặng còn chương trình kia chạy khi máy rảnh. Với phép đo nhỏ, chi phí khởi động, bộ định thời và hệ thống có thể lớn hơn phần công việc cần đo. Có thể tăng số lần lặp hoặc kích thước công việc để giảm ảnh hưởng này.

### 4.3. Đọc kết quả một cách thận trọng

Một lần đo không đại diện cho mọi lần chạy. Thời gian có thể biến động do lịch CPU, tác vụ nền, cache, cấp phát bộ nhớ, tối ưu của trình biên dịch hoặc trạng thái lưu trữ. Vì vậy, nên xem phân bố kết quả và mức biến động thay vì chỉ chọn lần chạy nhanh nhất.

Cũng cần phân biệt **xu hướng** với **bảo đảm**. Nếu thời gian đo gần như tăng gấp đôi khi kích thước đầu vào tăng gấp đôi, đó là dấu hiệu thực nghiệm về xu hướng gần tuyến tính trong phạm vi đã thử. Nó không chứng minh độ phức tạp luôn là \(O(n)\) với mọi đầu vào và mọi kích thước. Ngược lại, một số lần chạy chậm bất thường cũng chưa đủ để bác bỏ một cận lý thuyết; cần tìm nguyên nhân trong môi trường, dữ liệu hoặc cách cài đặt.

## 5. Kết hợp ba góc nhìn trong một đánh giá

Xét việc đánh giá hai cách tìm kiếm trên dữ liệu có thứ tự.

**Bước 1 — Xác định đặc tả và giả định.** Đầu vào là một dãy đã sắp xếp gồm \(n\) phần tử; yêu cầu trả về một vị trí chứa khóa cần tìm hoặc thông báo không tồn tại. Chọn cấu trúc mảng cho phép truy cập ngẫu nhiên và giả định phép so sánh có chi phí hằng số.

**Bước 2 — Chọn phương án và chứng minh.** Tìm kiếm tuần tự kiểm tra từng phần tử cho đến khi tìm thấy hoặc hết dãy. Tìm kiếm nhị phân duy trì khoảng có thể chứa khóa và loại bỏ một nửa khoảng sau mỗi phép so sánh. Cả hai đều có thể được chứng minh đáp ứng đặc tả; với tìm kiếm nhị phân, tiền điều kiện mảng đã sắp xếp là thiết yếu.

**Bước 3 — Phân tích lý thuyết.** Tìm kiếm tuần tự có thời gian \(O(n)\) trong trường hợp xấu nhất. Tìm kiếm nhị phân có thời gian \(O(\log n)\) theo mô hình truy cập mảng ngẫu nhiên. Cả hai có thể dùng bộ nhớ phụ trợ \(O(1)\) trong cách cài đặt lặp thông thường.

**Bước 4 — Thiết kế thực nghiệm.** Tạo các mảng đã sắp xếp với nhiều kích thước, thử khóa ở đầu, giữa, cuối và khóa không tồn tại. Chạy lặp lại hai cách cài đặt trên cùng dữ liệu, kiểm tra kết quả, ghi thời gian và môi trường thực thi.

**Bước 5 — Diễn giải.** Tìm kiếm nhị phân thường có lợi rõ hơn khi \(n\) lớn. Với dữ liệu rất nhỏ, chênh lệch có thể ít rõ vì chi phí cố định và chi phí cài đặt. Nếu kết quả khác dự đoán, cần kiểm tra cách đo, cách biên dịch, kiểu dữ liệu, cấu trúc lưu trữ và việc chương trình có thực sự tuân thủ các giả định hay không.

Ví dụ này cho thấy lý thuyết và thực nghiệm có vai trò khác nhau. Phân tích tiệm cận giải thích xu hướng theo quy mô; phép đo cho biết hiệu năng quan sát được trong một bối cảnh cụ thể. Cả hai chỉ đáng tin khi đặc tả, giả định và tính đúng đắn đã rõ.

## 6. Những nhầm lẫn thường gặp

- **Không nói rõ giả định nhưng khẳng định kết quả tổng quát.** Hãy nêu miền đầu vào, cấu trúc dữ liệu, mô hình chi phí và loại trường hợp đang phân tích.
- **Xem chứng minh bằng ví dụ là đủ.** Ví dụ giúp minh họa; chứng minh phải bao quát mọi đầu vào thuộc miền đã xác định.
- **Đồng nhất \(O(\cdot)\) với số giây.** Ký pháp tiệm cận mô tả tốc độ tăng theo kích thước, không trực tiếp cho biết thời gian chạy tuyệt đối.
- **Dùng một lần đo để kết luận.** Cần đo lặp lại, kiểm soát điều kiện và báo cáo độ biến động.
- **So sánh các chương trình giải bài toán khác nhau.** Trước khi so tốc độ, phải xác nhận chúng đáp ứng cùng đặc tả.
- **Bỏ qua bộ nhớ và I/O.** Số phép toán CPU thấp chưa chắc đồng nghĩa chương trình nhanh nếu truy cập lưu trữ hoặc truyền dữ liệu là nút thắt.
- **Ngoại suy quá xa từ bộ dữ liệu thử.** Kết quả chỉ hỗ trợ nhận định trong phạm vi dữ liệu, kích thước và môi trường đã khảo sát.

## 7. Quy trình tự kiểm tra khi đánh giá một thuật toán

Trước khi chấp nhận một kết luận, hãy tự hỏi:

- Bài toán và đầu ra mong muốn đã được mô tả chính xác chưa?
- Các giả định về đầu vào, kích thước, cấu trúc dữ liệu và môi trường đã được nêu chưa?
- Mô hình chi phí có tính đến thao tác chi phối như số học trên số lớn, I/O hoặc truyền dữ liệu không?
- Chứng minh có bao gồm trường hợp biên, tính đúng đắn và điều kiện kết thúc không?
- Cận độ phức tạp đang nói về trường hợp xấu nhất, tốt nhất, trung bình hay kỳ vọng?
- Thí nghiệm có dùng dữ liệu phù hợp, điều kiện so sánh công bằng và phép đo lặp lại không?
- Kết quả có được kiểm tra tính đúng đắn và báo cáo cùng giới hạn của môi trường đo không?

## 8. Bài tập tự luyện

1. Một thuật toán tìm kiếm được công bố có thời gian \(O(\log n)\). Hãy liệt kê ít nhất ba giả định cần có để kết luận này phản ánh đúng thời gian chạy.
2. Một chương trình sắp xếp chạy đúng trên 20 bộ dữ liệu thử. Vì sao điều đó chưa phải là chứng minh tính đúng đắn? Hãy nêu cách tổ chức một lập luận chứng minh tổng quát.
3. Khi tăng kích thước đầu vào gấp đôi, thời gian đo tăng gần bốn lần. Nhận xét này gợi ý điều gì? Vì sao chưa thể từ một vài phép đo khẳng định thuật toán có độ phức tạp \(\Theta(n^2)\)?
4. Hai thuật toán có cùng cận thời gian tiệm cận nhưng thời gian chạy thực tế khác nhau. Hãy nêu các yếu tố có thể giải thích khác biệt.
5. Với một thuật toán đọc dữ liệu từ tệp lớn, hãy đề xuất các đại lượng cần đo ngoài số phép toán CPU và giải thích lý do.

Một đánh giá thuật toán vững chắc luôn gắn kết điều kiện áp dụng, lập luận bảo đảm và bằng chứng thực nghiệm. Khi nêu rõ giả định, chứng minh đúng đặc tả và đo lường có kiểm soát, ta có thể giải thích cả lý do một thuật toán được kỳ vọng mở rộng tốt lẫn giới hạn của kết quả quan sát được.
