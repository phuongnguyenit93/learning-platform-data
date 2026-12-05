# Lộ trình học và quan hệ với toán, cấu trúc dữ liệu và thiết kế thuật toán

Phân tích thuật toán là việc xây dựng lập luận có hệ thống về tính đúng đắn và chi phí của một lời giải khi kích thước đầu vào thay đổi. Chi phí thường được xét qua thời gian thực hiện và bộ nhớ sử dụng; trong những môi trường đặc biệt, ta còn phải xét số thao tác I/O, khả năng song song và kết quả đo trên máy thật.

Môn học **Computer Science Algorithm Analysis** kết nối ba mảng kiến thức quan trọng: toán học cung cấp ngôn ngữ và công cụ chứng minh; cấu trúc dữ liệu quyết định cách lưu trữ và chi phí thao tác trên dữ liệu; thiết kế thuật toán tạo ra các phương pháp giải bài toán. Phân tích thuật toán dùng các công cụ đó để giải thích vì sao một lời giải đúng, tăng chi phí ra sao và phù hợp với giới hạn nào.

Bài học này giúp bạn xác định kiến thức cần chuẩn bị, hiểu quan hệ giữa các môn học liên quan và đi theo một trình tự học có thể kiểm tra được. Trọng tâm là học cách chuyển qua lại giữa bài toán, lời giải, chứng minh, mô hình chi phí và bằng chứng thực nghiệm.

## 1. Phân tích thuật toán trả lời những câu hỏi nào?

Khi nhận một thuật toán, đừng bắt đầu bằng câu hỏi duy nhất là “nó chạy nhanh hay chậm?”. Hãy tách vấn đề thành những câu hỏi có quan hệ với nhau:

1. **Thuật toán có giải đúng bài toán không?** Đầu vào, đầu ra, điều kiện và các trường hợp biên phải được xác định rõ.
2. **Nó cần bao nhiêu tài nguyên?** Ta cần mô hình số phép toán, thời gian, bộ nhớ hoặc số lần trao đổi dữ liệu theo kích thước đầu vào.
3. **Chi phí tăng như thế nào?** Ký hiệu tiệm cận giúp mô tả xu hướng khi đầu vào lớn, đồng thời cho phép so sánh các lời giải có mức tăng trưởng khác nhau.
4. **Có giới hạn nào tốt hơn không?** Cận dưới giúp xác định liệu một thuật toán còn có thể cải thiện đáng kể hay không; lý thuyết độ phức tạp nghiên cứu mức khó của cả lớp bài toán.
5. **Lời giải có phù hợp với môi trường chạy không?** Phần cứng, bộ nhớ, I/O, khả năng song song và kích thước dữ liệu thực tế có thể làm thay đổi lựa chọn tốt nhất.

Các câu hỏi này tạo thành một chu trình. Ta thiết kế một lời giải, chứng minh nó đúng, phân tích chi phí, so sánh với giới hạn đã biết, rồi kiểm tra trên môi trường thực tế. Nếu kết quả không đáp ứng yêu cầu, ta quay lại chọn cấu trúc dữ liệu hoặc thiết kế khác.

## 2. Những nền tảng cần có

Bạn không cần thành thạo mọi nhánh toán học trước khi bắt đầu. Tuy nhiên, một số kỹ năng xuất hiện thường xuyên trong gần như mọi chương phân tích thuật toán.

### 2.1. Toán rời rạc và tư duy chứng minh

Toán rời rạc cung cấp các công cụ quan trọng nhất:

- **Logic mệnh đề và lượng từ:** đọc chính xác các điều kiện “với mọi”, “tồn tại”, “nếu và chỉ nếu”.
- **Tập hợp, quan hệ và hàm:** mô tả miền đầu vào, trạng thái thuật toán và ánh xạ từ đầu vào sang đầu ra.
- **Quy nạp toán học:** chứng minh tính đúng đắn của thuật toán đệ quy, vòng lặp và các công thức theo kích thước đầu vào.
- **Tổ hợp và đếm:** đếm số trường hợp, số cấu hình hoặc số thao tác.
- **Bất đẳng thức và tổng:** chặn số phép toán, rút gọn tổng của vòng lặp và phân tích các dãy tăng trưởng.
- **Đồ thị:** mô hình hóa mạng, quan hệ và các bài toán đường đi, kết nối, luồng.

Hai kỹ thuật chứng minh thường gặp là chứng minh trực tiếp và chứng minh bằng quy nạp. Chứng minh trực tiếp biến đổi điều kiện ban đầu để suy ra kết luận. Quy nạp chứng minh một mệnh đề đúng ở trường hợp cơ sở, rồi chứng minh rằng nếu nó đúng ở một kích thước thì cũng đúng ở kích thước kế tiếp.

Ví dụ, để chứng minh tổng:

\[
1+2+\cdots+n=\frac{n(n+1)}{2},
\]

ta kiểm tra trường hợp \(n=1\). Sau đó giả sử công thức đúng với \(n\), cộng thêm \(n+1\) vào hai vế và thu được công thức cho \(n+1\). Kiểu lập luận này cũng xuất hiện khi chứng minh một thuật toán đệ quy xử lý đúng đầu vào có kích thước \(n\).

### 2.2. Đại số, hàm, logarit và dãy số

Phân tích độ phức tạp thường đưa chi phí về một hàm \(T(n)\) hoặc \(S(n)\), trong đó \(n\) là kích thước đầu vào. Bạn cần đọc và biến đổi biểu thức đại số, so sánh tốc độ tăng trưởng, hiểu lũy thừa và logarit, cũng như tính tổng của các dãy.

Một vài quan hệ cơ bản rất hữu ích:

\[
1+1+\cdots+1=n,
\]

\[
1+2+\cdots+n=\frac{n(n+1)}{2}=\Theta(n^2),
\]

\[
1+2+4+\cdots+2^k=2^{k+1}-1=\Theta(2^k),
\]

và:

\[
\log_2 n
\]

là số lần chia đôi gần đúng cần thiết để giảm một đại lượng từ \(n\) xuống kích thước hằng số.

Các quan hệ này giải thích vì sao vòng lặp lồng nhau thường tạo ra số thao tác bậc hai, vòng lặp nhân đôi hoặc chia đôi thường liên quan đến logarit, còn một thuật toán chia bài toán thành các phần nhỏ có thể dẫn đến hệ thức truy hồi.

### 2.3. Xác suất và thống kê cơ bản

Xác suất trở nên cần thiết khi thuật toán dùng lựa chọn ngẫu nhiên hoặc khi ta phân tích dữ liệu đầu vào theo một phân phối. Những khái niệm thường dùng gồm biến ngẫu nhiên, kỳ vọng, xác suất có điều kiện và tổng xác suất.

Bạn cũng cần phân biệt ba khái niệm:

- **Phân tích trung bình theo đầu vào:** xét chi phí trung bình trên một phân phối đầu vào đã nêu.
- **Phân tích kỳ vọng của thuật toán ngẫu nhiên:** xét kỳ vọng theo các lựa chọn ngẫu nhiên của thuật toán, có thể đồng thời phụ thuộc vào đầu vào.
- **Phân tích khấu hao:** xét tổng chi phí của một chuỗi thao tác để suy ra chi phí trung bình trên mỗi thao tác trong chuỗi; cách phân tích này không cần giả định xác suất.

Phân biệt đúng các khái niệm giúp tránh gọi mọi kết quả “trung bình” là cùng một loại phân tích.

### 2.4. Lập trình và mô hình máy tính

Bạn nên thành thạo ít nhất một ngôn ngữ lập trình, biết dùng hàm, vòng lặp, đệ quy, mảng, tham chiếu hoặc con trỏ ở mức cần thiết. Mục tiêu là đọc được mã giả và xác định thao tác nào được thực hiện bao nhiêu lần.

Ngoài ra, cần hiểu sơ bộ bộ nhớ, bộ nhớ đệm, truy cập dữ liệu và chi phí đọc ghi. Mô hình toán học có thể xem một phép toán là đơn vị chi phí, nhưng máy thật có nhiều loại thao tác với thời gian khác nhau. Khi phân tích I/O hoặc đo thực nghiệm, hiểu biết về hệ thống giúp diễn giải kết quả chính xác hơn.

## 3. Quan hệ giữa toán học, cấu trúc dữ liệu và thiết kế thuật toán

Ba lĩnh vực này trả lời những phần khác nhau của cùng một bài toán.

~~~text
[Toán học và mô hình]
       | cung cấp công cụ đếm, bất đẳng thức, chứng minh
       v
[Thiết kế thuật toán] <----> [Cấu trúc dữ liệu]
       |                          |
       | tạo ra lời giải           | quyết định cách lưu trữ,
       | và các bước xử lý         | truy cập, cập nhật dữ liệu
       +------------+-------------+
                    v
          [Phân tích thuật toán]
                    |
          chứng minh đúng, mô hình
          chi phí và so sánh giới hạn
                    v
       [Đo thực nghiệm và lựa chọn]
~~~

Sơ đồ này thể hiện quan hệ hỗ trợ lẫn nhau, không phải các môn học tách rời. Một cấu trúc dữ liệu có thể làm thay đổi thiết kế thuật toán; một thuật toán mới có thể yêu cầu cấu trúc dữ liệu chuyên biệt; toán học cung cấp cách chứng minh và so sánh chi phí cho cả hai.

### 3.1. Toán học cung cấp công cụ phân tích

Khi đếm số vòng lặp, ta dùng tổng và bất đẳng thức. Khi phân tích đệ quy, ta giải hệ thức truy hồi. Khi chứng minh thuật toán đúng, ta dùng logic và quy nạp. Khi phân tích thuật toán ngẫu nhiên, ta dùng xác suất và kỳ vọng.

Toán học không tự chọn lời giải cho bài toán. Nó giúp diễn đạt chính xác giả thiết, chứng minh kết luận và kiểm tra xem một cận chi phí có hợp lệ hay không.

### 3.2. Cấu trúc dữ liệu quyết định chi phí thao tác

Cùng một thao tác logic có thể có chi phí khác nhau tùy cách tổ chức dữ liệu.

| Cấu trúc dữ liệu | Thao tác tiêu biểu | Chi phí thường gặp và điều kiện |
|---|---|---|
| Mảng | Truy cập theo chỉ số | \(O(1)\) khi truy cập chỉ số trực tiếp |
| Mảng chưa sắp xếp | Tìm một giá trị | \(O(n)\) trong trường hợp xấu nhất |
| Mảng đã sắp xếp | Tìm kiếm nhị phân | \(O(\log n)\), cần thứ tự và truy cập chỉ số hiệu quả |
| Danh sách liên kết | Tìm phần tử theo giá trị | \(O(n)\); chèn sau nút đã có tham chiếu hoặc xóa khi đã có nút đứng trước có thể là \(O(1)\) |
| Cây tìm kiếm cân bằng | Tìm, chèn, xóa | Thường \(O(\log n)\) nhờ chiều cao được giữ ở mức logarit |
| Bảng băm | Tìm, chèn, xóa | Thường kỳ vọng \(O(1)\) dưới các giả định thích hợp về hàm băm và hệ số tải |
| Hàng đợi ưu tiên dùng heap nhị phân | Lấy phần tử ưu tiên nhất | \(O(1)\) để xem phần tử đầu; \(O(\log n)\) để lấy ra hoặc chèn |

Các mức chi phí trong bảng phụ thuộc vào cách cài đặt và giả thiết. Chẳng hạn, bảng băm không bảo đảm mọi thao tác luôn \(O(1)\) trong trường hợp xấu nhất. Khi dùng một cấu trúc dữ liệu, bạn phải hiểu điều kiện để đạt được mức chi phí được nêu.

Vì vậy, học cấu trúc dữ liệu và phân tích thuật toán nên đi cùng nhau. Học thao tác mà không xét chi phí sẽ bỏ lỡ lý do cấu trúc đó hữu ích; chỉ học ký hiệu độ phức tạp mà không hiểu cách dữ liệu được lưu trữ sẽ khó xây dựng mô hình đúng.

### 3.3. Thiết kế thuật toán tạo ra các chiến lược giải bài toán

Thiết kế thuật toán nghiên cứu cách biến một bài toán thành các bước có thể thực hiện. Một số chiến lược thường gặp:

- **Vét cạn:** xét các khả năng theo một quy tắc đầy đủ; dễ làm mốc so sánh nhưng có thể tốn kém.
- **Chia để trị:** chia bài toán thành các bài toán con, giải chúng rồi kết hợp kết quả.
- **Tham lam:** chọn một quyết định cục bộ theo tiêu chí đã xác định; cần chứng minh lựa chọn đó dẫn đến lời giải đúng.
- **Quy hoạch động:** lưu kết quả bài toán con khi có cấu trúc con chồng lặp và quan hệ tối ưu phù hợp.
- **Quay lui và nhánh cận:** xây dựng lời giải từng phần, loại bỏ các nhánh không thể tạo ra lời giải cần tìm.
- **Ngẫu nhiên hóa:** dùng lựa chọn ngẫu nhiên để đơn giản hóa hoặc cải thiện hành vi của thuật toán.

Phân tích thuật toán đánh giá mỗi chiến lược trên hai mặt. Trước hết, ta phải chứng minh chiến lược tạo ra kết quả đúng. Sau đó, ta xác định số trạng thái, số phép toán, bộ nhớ hoặc tài nguyên khác mà chiến lược cần dùng.

Không có một chiến lược luôn tốt nhất. Lựa chọn phụ thuộc vào cấu trúc bài toán, giới hạn đầu vào, yêu cầu về kết quả và môi trường thực thi.

## 4. Lộ trình học theo thứ tự phụ thuộc

Một trình tự học hợp lý là đi từ mô hình hóa và chứng minh đến các kỹ thuật phân tích, rồi mở rộng sang những mô hình tài nguyên và cách đánh giá nâng cao. Bảng dưới đây mô tả mục tiêu và sản phẩm cần tự làm được ở mỗi chặng.

| Chặng | Nội dung trọng tâm | Kết quả cần đạt |
|---|---|---|
| 1. Mô hình hóa bài toán | Kích thước đầu vào, miền dữ liệu, đầu ra, giả thiết | Viết được đặc tả rõ ràng và xác định đại lượng cần đo |
| 2. Tính đúng đắn | Bất biến vòng lặp, quy nạp, lập luận cho đệ quy | Chứng minh được thuật toán trả về kết quả hợp lệ |
| 3. Đếm thao tác | Câu lệnh cơ bản, vòng lặp đơn và lồng nhau, tổng | Lập được hàm chi phí từ mã giả |
| 4. Ký hiệu tiệm cận | \(O\), \(\Omega\), \(\Theta\), so sánh hàm | Chứng minh được cận trên, cận dưới và cận chặt |
| 5. Đệ quy và hệ thức truy hồi | Truy hồi từ thuật toán chia để trị, cây đệ quy và các phương pháp giải | Lập và giải được truy hồi cho các thuật toán quen thuộc |
| 6. Cấu trúc dữ liệu và thiết kế | Mảng, danh sách, cây, heap, bảng băm, đồ thị; các chiến lược thiết kế | Chọn được cách lưu trữ và chiến lược phù hợp, rồi phân tích chi phí |
| 7. Phân tích nâng cao | Khấu hao, xác suất và thuật toán ngẫu nhiên | Phân tích được chuỗi thao tác hoặc chi phí kỳ vọng theo giả thiết |
| 8. Giới hạn và độ khó | Cận dưới, tính tối ưu, lớp độ phức tạp | So sánh thuật toán với giới hạn của bài toán |
| 9. Mô hình thực thi | Thuật toán song song, chi phí I/O, đo thực nghiệm | Đánh giá được lời giải trong môi trường có giới hạn tài nguyên cụ thể |

Thứ tự này là lộ trình phụ thuộc kiến thức, không phải lịch học cố định. Bạn có thể quay lại toán rời rạc hoặc cấu trúc dữ liệu khi gặp một kỹ thuật mới. Ví dụ, phân tích đồ thị cần hiểu biểu diễn đồ thị; phân tích thuật toán ngẫu nhiên cần xác suất; phân tích khấu hao cần hiểu một chuỗi thao tác trên cấu trúc dữ liệu.

### Chặng 1 — Đặc tả và mô hình hóa

Trước khi đếm thao tác, hãy xác định:

- Đầu vào gồm những gì và kích thước nào tăng lên?
- Đầu ra cần thỏa điều kiện gì?
- Có giả thiết nào về dữ liệu, ví dụ mảng đã sắp xếp hoặc trọng số không âm?
- Ta đo thời gian, bộ nhớ, số lần đọc ghi hay một đại lượng khác?

Một thuật toán có thể nhận nhiều tham số đầu vào. Ví dụ, thuật toán trên đồ thị có thể phụ thuộc vào số đỉnh \(V\) và số cạnh \(E\). Khi đó, viết \(T(V,E)\) thường chính xác hơn ép mọi chi phí thành một hàm của một biến duy nhất.

### Chặng 2 — Chứng minh tính đúng đắn

Một lời giải nhanh nhưng sai không phải là một thuật toán giải được bài toán. Với vòng lặp, bất biến vòng lặp giúp mô tả điều gì luôn đúng trước và sau mỗi lần lặp. Với đệ quy, ta thường chứng minh trường hợp cơ sở và bước quy nạp.

Ví dụ, trong tìm kiếm nhị phân, bất biến có thể là: nếu giá trị cần tìm tồn tại trong mảng thì nó vẫn nằm trong đoạn đang xét. Mỗi bước loại bỏ một nửa đoạn nhưng phải bảo toàn bất biến. Khi đoạn rỗng, ta có thể kết luận giá trị không xuất hiện.

### Chặng 3 và 4 — Từ mã giả đến tốc độ tăng trưởng

Hãy bắt đầu bằng việc đếm số lần thực hiện thao tác, sau đó dùng ký hiệu tiệm cận để rút gọn cách biểu diễn.

Ví dụ:

~~~text
for i = 1 to n:
    thực hiện một thao tác hằng số

for j = 1 to n:
    for k = 1 to n:
        thực hiện một thao tác hằng số
~~~

Vòng lặp đầu thực hiện \(n\) lần. Cặp vòng lặp sau thực hiện \(n^2\) lần. Tổng số thao tác có dạng:

\[
T(n)=a n+b n^2+d,
\]

với các hằng số phụ thuộc vào mô hình đếm, trong đó \(b>0\) vì vòng lặp lồng nhau thực hiện một thao tác có chi phí dương. Khi \(n\) đủ lớn, biểu thức này có cận trên và cận dưới cùng bậc \(n^2\), nên \(T(n)=\Theta(n^2)\).

Điều quan trọng là giữ được lập luận đếm trước khi rút gọn. Nếu chỉ nhìn số dòng mã hoặc số vòng lặp mà không xem phạm vi lặp, bạn có thể kết luận sai.

### Chặng 5 — Đệ quy và hệ thức truy hồi

Khi thuật toán gọi chính nó trên đầu vào nhỏ hơn, chi phí thường được mô tả bằng hệ thức truy hồi.

Ví dụ, tìm kiếm nhị phân chỉ xử lý tiếp một nửa đoạn sau mỗi bước:

\[
T(n)=T(n/2)+O(1).
\]

Sau khoảng \(\log_2 n\) lần chia đôi, kích thước đoạn còn lại đạt mức hằng số. Do đó, thời gian chạy là \(O(\log n)\).

Với thuật toán sắp xếp trộn, hai nửa được sắp xếp đệ quy rồi trộn trong thời gian tuyến tính:

\[
T(n)=2T(n/2)+O(n).
\]

Giải truy hồi này cho kết quả \(O(n\log n)\). Những ví dụ như vậy cho thấy toán học về dãy, logarit và quy nạp gắn trực tiếp với thiết kế thuật toán.

### Chặng 6 và 7 — Cấu trúc dữ liệu, khấu hao và xác suất

Sau khi biết cách phân tích một thao tác đơn lẻ, hãy chuyển sang chuỗi thao tác. Một thao tác riêng lẻ có thể tốn nhiều chi phí, nhưng toàn bộ chuỗi lại có chi phí trung bình thấp trên mỗi thao tác. Đây là động cơ của phân tích khấu hao.

Ví dụ, mảng động đôi khi phải cấp phát vùng nhớ lớn hơn và sao chép các phần tử hiện có. Một lần thêm phần tử có thể tốn \(O(n)\), nhưng nếu dung lượng tăng theo cấp số nhân, tổng chi phí của \(m\) lần thêm liên tiếp là \(O(m)\). Vì vậy, chi phí khấu hao trên mỗi lần thêm là \(O(1)\), với mô hình tăng dung lượng thông dụng.

Khi thuật toán có lựa chọn ngẫu nhiên hoặc dữ liệu đầu vào được mô tả bằng phân phối, xác suất và kỳ vọng giúp phân tích chi phí. Phải ghi rõ nguồn ngẫu nhiên đến từ đầu vào hay từ chính thuật toán.

### Chặng 8 và 9 — Giới hạn và môi trường thực thi

Khi đã có cận trên cho một thuật toán, hãy hỏi liệu bài toán có cận dưới đã biết hay chưa. Nếu cận trên của thuật toán khớp với cận dưới của bài toán trong cùng mô hình, ta có bằng chứng rằng thuật toán đạt mức tối ưu tiệm cận theo mô hình đó.

Cuối cùng, hãy mở rộng mô hình sang nhiều bộ xử lý, dữ liệu lớn hơn bộ nhớ chính và phép đo thực nghiệm. Những mô hình này cần thêm đại lượng như tổng công việc, đường găng, số khối dữ liệu phải đọc ghi và thời gian đo thực tế.

## 5. Một ví dụ xuyên suốt: tìm một giá trị trong tập dữ liệu

Bài toán tìm một giá trị trong \(n\) phần tử cho thấy toán học, cấu trúc dữ liệu, thiết kế và phân tích liên kết ra sao.

Giả sử cần tìm giá trị \(x\) trong một mảng.

### Trường hợp A: Mảng chưa sắp xếp

Ta có thể duyệt lần lượt từ đầu đến cuối:

~~~text
for i = 0 to n - 1:
    if A[i] == x:
        return i
return NOT_FOUND
~~~

Thuật toán đơn giản, không yêu cầu dữ liệu có thứ tự. Trong trường hợp xấu nhất, nó kiểm tra \(n\) phần tử, nên thời gian là \(O(n)\). Bộ nhớ phụ là \(O(1)\).

### Trường hợp B: Mảng đã sắp xếp

Nếu mảng được sắp xếp và cho phép truy cập theo chỉ số, ta có thể dùng tìm kiếm nhị phân. Mỗi bước so sánh phần tử giữa với \(x\), rồi giữ lại nửa đoạn có thể chứa kết quả.

~~~text
left = 0
right = n - 1

while left <= right:
    mid = left + (right - left) // 2

    if A[mid] == x:
        return mid
    if A[mid] < x:
        left = mid + 1
    else:
        right = mid - 1

return NOT_FOUND
~~~

Bất biến là nếu \(x\) có trong mảng thì vị trí của nó nằm trong đoạn từ **left** đến **right**. Vì mảng có thứ tự, phép so sánh ở giữa cho phép loại bỏ một nửa đoạn mà không loại nhầm vị trí chứa \(x\).

Độ dài đoạn giảm gần một nửa sau mỗi vòng lặp. Vì vậy, số vòng lặp là \(O(\log n)\). Thuật toán dùng \(O(1)\) bộ nhớ phụ trong cách cài đặt lặp này.

### Trường hợp C: Dữ liệu chưa sắp xếp nhưng có nhiều truy vấn

Nếu chỉ tìm một lần, việc sắp xếp toàn bộ mảng có thể không đáng công. Nhưng nếu cần thực hiện nhiều truy vấn trên cùng một dữ liệu, ta có thể cân nhắc sắp xếp một lần rồi dùng tìm kiếm nhị phân nhiều lần.

Với \(q\) truy vấn:

- Duyệt tuyến tính cho từng truy vấn có tổng chi phí trường hợp xấu nhất \(O(qn)\).
- Sắp xếp một lần rồi tìm kiếm nhị phân có chi phí \(O(n\log n+q\log n)\), nếu dùng thuật toán sắp xếp có cận thời gian đó.

So sánh hai biểu thức giúp ta nhận ra lợi ích tiềm năng khi số truy vấn đủ lớn. Tuy nhiên, quyết định thực tế còn phụ thuộc vào hằng số, dữ liệu có thay đổi giữa các truy vấn hay không, chi phí duy trì thứ tự và yêu cầu cập nhật. Nếu dữ liệu thường xuyên bị chèn hoặc xóa, một cấu trúc dữ liệu động có thể phù hợp hơn.

Qua ví dụ này:

- Toán học giải thích việc chia đôi và đếm số bước.
- Cấu trúc dữ liệu quyết định khả năng truy cập theo chỉ số và duy trì thứ tự.
- Thiết kế thuật toán chọn duyệt tuyến tính, tìm kiếm nhị phân hay tiền xử lý.
- Chứng minh tính đúng đắn xác nhận không bỏ sót vị trí cần tìm.
- Phân tích độ phức tạp so sánh chi phí theo \(n\) và \(q\).

## 6. Các góc nhìn phân tích cần học phân biệt

Một phần quan trọng của lộ trình là biết chính xác mình đang chứng minh điều gì. Các thuật ngữ dưới đây có liên hệ nhưng không thể thay thế tùy ý cho nhau.

### 6.1. Trường hợp tốt nhất, xấu nhất và trung bình

Với cùng một thuật toán, số thao tác có thể thay đổi theo dữ liệu đầu vào:

- **Tốt nhất:** chi phí nhỏ nhất trên các đầu vào có cùng kích thước.
- **Xấu nhất:** chi phí lớn nhất trên các đầu vào có cùng kích thước.
- **Trung bình:** chi phí kỳ vọng theo một phân phối đầu vào đã xác định.

Ví dụ, tìm kiếm tuyến tính có thể tìm thấy phần tử ngay vị trí đầu tiên, nhưng trong trường hợp xấu nhất phải kiểm tra toàn bộ mảng. Kết quả trung bình chỉ có ý nghĩa khi ta nói rõ giả thiết về vị trí hoặc phân phối của giá trị cần tìm.

### 6.2. Cận trên, cận dưới và cận chặt

- \(O(g(n))\) biểu thị một cận trên tiệm cận.
- \(\Omega(g(n))\) biểu thị một cận dưới tiệm cận.
- \(\Theta(g(n))\) biểu thị cận trên và cận dưới cùng bậc.

Cận trên thường được dùng để mô tả thuật toán. Cận dưới có thể được chứng minh cho một bài toán trong một mô hình tính toán nhất định. Khi hai cận khớp nhau, ta có thể kết luận mức tăng trưởng là tối ưu tiệm cận trong mô hình và giả thiết đã nêu.

### 6.3. Phân tích khấu hao và phân tích xác suất

Phân tích khấu hao kiểm soát tổng chi phí của một chuỗi thao tác. Một thao tác riêng lẻ có thể đắt, nhưng tổng chi phí trên cả chuỗi vẫn bị chặn tốt. Ba phương pháp thường gặp là phương pháp tổng chi phí, phương pháp kế toán và phương pháp thế năng.

Phân tích xác suất dùng kỳ vọng hoặc xác suất để mô tả hành vi theo phân phối đầu vào hoặc lựa chọn ngẫu nhiên. Không được tự động dùng kết quả kỳ vọng để khẳng định mọi lần chạy đều có cùng chi phí.

### 6.4. Độ phức tạp của bài toán

Phân tích một thuật toán trả lời câu hỏi về một lời giải cụ thể. Lý thuyết độ phức tạp nghiên cứu mức tài nguyên cần thiết để giải các bài toán hoặc lớp bài toán trong một mô hình tính toán.

Ví dụ, lớp \(P\) gồm các bài toán quyết định có thể giải trong thời gian đa thức trên máy tính tất định theo mô hình chuẩn. Lớp \(NP\) gồm các bài toán quyết định mà một lời giải ứng viên có thể được kiểm tra trong thời gian đa thức. Những khái niệm này mở rộng câu hỏi từ “thuật toán này tốn bao nhiêu?” sang “có thể giải lớp bài toán này trong giới hạn tài nguyên nào?”.

## 7. Khi nào cần mở rộng sang song song, I/O và đo thực nghiệm?

Ký hiệu thời gian tuần tự không mô tả đầy đủ mọi môi trường tính toán.

### Thuật toán song song

Khi có nhiều bộ xử lý, cần phân biệt:

- **Work (công việc):** tổng số thao tác mà tất cả bộ xử lý thực hiện.
- **Span (đường găng):** độ dài chuỗi phụ thuộc dài nhất, tức thời gian lý tưởng tối thiểu nếu có đủ bộ xử lý và bỏ qua một số chi phí điều phối.

Tăng số bộ xử lý không bảo đảm thời gian giảm theo cùng tỷ lệ. Phụ thuộc dữ liệu, đồng bộ, giao tiếp và phần việc không thể song song hóa đều ảnh hưởng đến tốc độ tăng tốc.

### Chi phí I/O

Với dữ liệu lớn hơn bộ nhớ chính, chi phí đọc và ghi khối dữ liệu có thể quan trọng hơn số phép toán trong bộ nhớ. Mô hình I/O thường xét số lần chuyển khối giữa bộ nhớ ngoài và bộ nhớ trong. Khi đó, thuật toán quét tuần tự dữ liệu có thể có ưu thế so với thuật toán truy cập ngẫu nhiên, dù số phép toán của chúng tương tự.

### Đo thực nghiệm

Đo thời gian chạy giúp kiểm tra hằng số, hành vi của bộ nhớ và ảnh hưởng của môi trường. Một phép đo có ích cần:

- Dùng bộ dữ liệu đại diện và ghi rõ kích thước đầu vào.
- So sánh các thuật toán trên cùng môi trường và điều kiện.
- Chạy lặp lại, xem xét độ biến thiên và tránh kết luận từ một lần đo.
- Tách thời gian chuẩn bị dữ liệu khỏi thời gian xử lý nếu mục tiêu so sánh yêu cầu.
- Ghi lại cấu hình máy, phiên bản chương trình và các điều kiện có thể ảnh hưởng đến kết quả.

Phân tích lý thuyết và đo thực nghiệm bổ sung cho nhau. Lý thuyết giải thích xu hướng khi kích thước tăng và các giả thiết của mô hình; thực nghiệm cho biết hành vi của một triển khai cụ thể trên một môi trường cụ thể.

## 8. Cách học và tự kiểm tra sau mỗi chủ đề

Để tránh chỉ ghi nhớ công thức, hãy dùng cùng một quy trình cho mỗi thuật toán:

1. **Phát biểu bài toán:** xác định đầu vào, đầu ra và các điều kiện.
2. **Viết lời giải:** dùng mã giả đủ rõ để xác định vòng lặp, đệ quy và cấu trúc dữ liệu.
3. **Chứng minh đúng:** nêu bất biến, trường hợp cơ sở hoặc lập luận bảo toàn điều kiện.
4. **Chọn đại lượng đo:** thời gian, bộ nhớ, work, span hay I/O.
5. **Lập mô hình chi phí:** đếm thao tác hoặc lập hệ thức truy hồi.
6. **Chứng minh cận:** nêu rõ hằng số, ngưỡng hoặc giả thiết cần thiết khi dùng ký hiệu tiệm cận.
7. **So sánh phương án:** cân nhắc giới hạn đầu vào và yêu cầu thực tế.
8. **Thử nghiệm:** đo trên dữ liệu phù hợp và giải thích khác biệt giữa mô hình với kết quả.

Sau mỗi chặng trong lộ trình, bạn nên tự tạo một sản phẩm nhỏ:

- Sau phần toán và chứng minh: viết một chứng minh quy nạp và một chứng minh bất đẳng thức.
- Sau phần vòng lặp: chuyển vài đoạn mã thành hàm đếm phép toán.
- Sau phần tiệm cận: chứng minh hoặc bác bỏ các khẳng định \(O\), \(\Omega\), \(\Theta\).
- Sau phần truy hồi: lập truy hồi từ mã đệ quy rồi giải nó.
- Sau phần cấu trúc dữ liệu: so sánh chi phí của cùng một tác vụ trên hai cấu trúc.
- Sau phần khấu hao và xác suất: nêu rõ chuỗi thao tác hoặc phân phối được giả định.
- Sau phần cận dưới: giải thích cận áp dụng cho thuật toán, bài toán hay mô hình nào.
- Sau phần thực nghiệm: viết báo cáo có dữ liệu, điều kiện đo và giới hạn kết luận.

## 9. Những lỗi học tập thường gặp

**Học thuộc bảng độ phức tạp mà không hiểu giả thiết.** Một thao tác có thể có chi phí khác nhau tùy cấu trúc dữ liệu, cách cài đặt và mô hình tính toán. Hãy luôn hỏi điều kiện nào làm cho kết luận đúng.

**Bỏ qua chứng minh tính đúng đắn.** Phân tích một thuật toán sai chỉ cho biết chi phí của một lời giải không đáp ứng yêu cầu. Hãy xác nhận thuật toán đúng trước khi tối ưu nó.

**Đồng nhất \(O\) với thời gian chạy thực tế.** \(O(n\log n)\) không trực tiếp cho biết một chương trình chạy mất bao nhiêu giây. Hằng số, bộ nhớ, I/O và môi trường đều có ảnh hưởng.

**Nhầm phân tích khấu hao với trung bình xác suất.** Khấu hao kiểm soát chi phí trên chuỗi thao tác; phân tích trung bình xác suất dựa trên một phân phối. Cần nêu rõ phương pháp và giả thiết.

**Chỉ học một chiến lược thiết kế.** Vét cạn, chia để trị, tham lam, quy hoạch động và ngẫu nhiên hóa phù hợp với các cấu trúc bài toán khác nhau. Hãy bắt đầu từ đặc điểm bài toán và chứng minh lựa chọn thay vì áp dụng một mẫu cho mọi trường hợp.

**Đọc kết quả đo mà không ghi điều kiện.** Một con số thời gian thiếu dữ liệu đầu vào, cấu hình máy và cách đo không đủ để kết luận thuật toán nào tốt hơn nói chung.

## 10. Bài tập tự kiểm tra

### Bài 1 — Xác định nền tảng toán học

Một thuật toán có vòng lặp chạy \(n\) lần và ở mỗi lần thực hiện một thao tác tốn \(i\) đơn vị công việc, với \(i\) là chỉ số vòng lặp. Hãy viết tổng chi phí và cho biết kiến thức toán nào cần dùng để rút gọn nó.

**Gợi ý:** Tổng có dạng \(1+2+\cdots+n\). Dùng công thức tổng cấp số cộng để suy ra bậc tăng trưởng.

### Bài 2 — Cấu trúc dữ liệu và điều kiện

Bạn cần tìm một giá trị trong một tập có \(n\) phần tử. Hãy so sánh mảng chưa sắp xếp, mảng đã sắp xếp và bảng băm. Với mỗi phương án, nêu chi phí tìm kiếm tiêu biểu và điều kiện để đạt chi phí đó.

**Gợi ý:** Mảng chưa sắp xếp cần duyệt; mảng đã sắp xếp có thể dùng tìm kiếm nhị phân; bảng băm thường có tìm kiếm kỳ vọng hằng số khi các giả định về băm và hệ số tải phù hợp.

### Bài 3 — Chứng minh trước khi đo

Một thuật toán lặp cho đến khi khoảng tìm kiếm giảm còn một nửa. Vì sao số vòng lặp là \(O(\log n)\)? Bất biến nào có thể dùng để chứng minh thuật toán vẫn giữ được vị trí chứa kết quả?

**Gợi ý:** Sau \(k\) bước, kích thước khoảng còn không quá \(n/2^k\). Bất biến cần bảo đảm nếu kết quả tồn tại thì nó vẫn nằm trong khoảng đang xét.

### Bài 4 — Chọn góc nhìn phân tích

Một thao tác thêm phần tử vào mảng động đôi khi phải cấp phát mảng mới và sao chép toàn bộ phần tử cũ. Vì sao chi phí một lần thêm có thể là \(O(n)\), trong khi chi phí khấu hao trên mỗi lần thêm vẫn có thể là \(O(1)\)?

**Gợi ý:** Xét tổng chi phí của một chuỗi thêm phần tử khi dung lượng tăng theo cấp số nhân. Phân biệt chi phí của một thao tác riêng lẻ với tổng chi phí của cả chuỗi.

### Bài 5 — Lý thuyết và thực nghiệm

Hai thuật toán có cùng bậc thời gian tiệm cận nhưng kết quả đo khác nhau đáng kể trên bộ dữ liệu hiện tại. Hãy nêu ít nhất ba yếu tố có thể giải thích khác biệt và đề xuất cách kiểm tra.

**Gợi ý:** Xem xét hằng số, truy cập bộ nhớ, I/O, kích thước và phân bố dữ liệu, cách triển khai, môi trường chạy và phương pháp đo.

## 11. Tiêu chí hoàn thành lộ trình

Bạn có thể xem mình đã nắm được nền tảng phân tích thuật toán khi tự làm được các việc sau mà không cần dựa vào bảng công thức có sẵn:

- Đọc một đề bài và xác định đúng kích thước đầu vào cùng các giả thiết.
- Viết mã giả và giải thích vì sao thuật toán trả về kết quả đúng.
- Đếm thao tác trong vòng lặp, vòng lặp lồng nhau và thuật toán đệ quy.
- Dùng bất đẳng thức, tổng, logarit và quy nạp để chứng minh cận.
- Chọn cấu trúc dữ liệu dựa trên các thao tác cần hỗ trợ và chi phí tương ứng.
- Phân biệt cận của một thuật toán với cận của bài toán, và phân biệt cận trên với cận chặt.
- Nhận biết khi nào cần phân tích khấu hao, xác suất, song song hoặc I/O.
- Thiết kế phép đo có kiểm soát và trình bày giới hạn của kết quả.

Học phân tích thuật toán là học cách lập luận từ yêu cầu của bài toán đến lựa chọn lời giải và bằng chứng về chi phí. Toán học giúp chứng minh và đếm; cấu trúc dữ liệu xác định chi phí thao tác; thiết kế thuật toán tạo ra phương án giải; phân tích kết nối chúng thành một đánh giá có căn cứ. Khi nắm được mối quan hệ đó, bạn có thể đánh giá một giải pháp theo quy mô đầu vào và điều kiện thực thi, thay vì chỉ dựa vào cảm giác rằng mã chạy nhanh hay chậm.
