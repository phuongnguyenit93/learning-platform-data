# Tài nguyên thời gian, bộ nhớ, truyền dữ liệu và số phép toán

Khi đánh giá một thuật toán, câu hỏi “chạy nhanh đến đâu?” mới chỉ phản ánh một phần chi phí. Một giải pháp còn tiêu thụ bộ nhớ để lưu dữ liệu và trạng thái trung gian, thực hiện các phép toán trên dữ liệu, đồng thời di chuyển dữ liệu giữa các tầng lưu trữ hoặc qua mạng. Những chi phí này có liên quan nhưng không đồng nhất. Một thuật toán có thể dùng ít phép toán nhưng đọc dữ liệu theo cách gây nhiều lần truy cập bộ nhớ; một thuật toán khác có thể chạy nhanh hơn nhờ lưu trước kết quả, đổi lại cần thêm bộ nhớ.

Phân tích thuật toán vì vậy cần xác định rõ tài nguyên đang được đo, kích thước đầu vào và mô hình chi phí. Cách nhìn này giúp so sánh các giải pháp độc lập với một máy cụ thể, đồng thời giải thích vì sao kết quả đo trên máy thật đôi khi khác với dự đoán từ ký pháp tiệm cận.

## 1. Xác định kích thước đầu vào và mô hình chi phí

Trước khi đếm tài nguyên, cần xác định tham số mô tả quy mô đầu vào. Với một mảng, tham số thường là số phần tử \(n\). Với đồ thị, có thể cần cả số đỉnh \(V\) và số cạnh \(E\). Với ma trận, kích thước có thể là số hàng \(r\) và số cột \(c\). Với văn bản, có thể dùng số ký tự hoặc số byte. Với số nguyên lớn, số bit biểu diễn số đó mới là thước đo phù hợp.

Chọn sai kích thước đầu vào có thể làm kết luận sai. Chẳng hạn, một thuật toán xử lý đồ thị không thể luôn được mô tả chỉ bằng \(V\): một đồ thị có \(V\) đỉnh nhưng rất ít cạnh có quy mô xử lý khác một đồ thị có cùng số đỉnh và gần \(V^2\) cạnh.

Cũng cần xác định mô hình chi phí:

- **Mô hình RAM đơn giản:** xem các phép toán cơ bản và một lần truy cập ô nhớ là thao tác có chi phí hằng số. Mô hình này hữu ích cho phân tích thời gian và số phép toán ở mức thuật toán.
- **Mô hình theo bit:** tính đến độ dài biểu diễn của dữ liệu. Ví dụ, cộng hai số nguyên có \(b\) bit không nhất thiết có chi phí hằng số khi \(b\) tăng.
- **Mô hình I/O hoặc bộ nhớ ngoài:** tập trung đếm số lần truyền các khối dữ liệu giữa bộ nhớ trong và thiết bị lưu trữ. Mô hình này phù hợp khi dữ liệu lớn hơn dung lượng RAM.
- **Mô hình truyền thông:** đếm lượng dữ liệu trao đổi giữa các tiến trình, máy tính hoặc nút trong hệ thống phân tán.

Không có một mô hình duy nhất phù hợp với mọi bài toán. Mô hình phải phản ánh nút thắt cần đánh giá và được nêu rõ khi trình bày kết quả.

## 2. Số phép toán: thuật toán thực hiện bao nhiêu công việc?

Số phép toán mô tả lượng công việc mà thuật toán thực hiện khi kích thước đầu vào thay đổi. Ta thường chọn một số thao tác quan trọng làm đơn vị đếm, chẳng hạn phép so sánh, phép cộng, phép nhân, phép gán hoặc lần truy cập phần tử.

Xét thuật toán tính tổng các phần tử của mảng:

~~~python
def sum_values(values):
    total = 0
    for value in values:
        total += value
    return total
~~~

Với mảng có \(n\) phần tử, vòng lặp chạy \(n\) lần. Thuật toán đọc \(n\) giá trị và thực hiện \(n\) phép cộng vào biến tích lũy. Các thao tác điều khiển vòng lặp cũng tăng tuyến tính theo \(n\). Vì vậy, tổng số thao tác có dạng \(a n + b\), với \(a\) và \(b\) phụ thuộc cách chọn đơn vị đếm. Bỏ qua các hằng số khi xét tốc độ tăng trưởng, ta có số phép toán \(\Theta(n)\).

Một ví dụ khác là tìm kiếm tuyến tính:

~~~python
def linear_search(values, target):
    for index, value in enumerate(values):
        if value == target:
            return index
    return -1
~~~

Nếu phần tử cần tìm ở vị trí đầu tiên, thuật toán chỉ cần một phép so sánh. Nếu phần tử ở cuối hoặc không tồn tại, thuật toán có thể cần \(n\) phép so sánh. Do đó:

- Trường hợp tốt nhất: \(\Theta(1)\).
- Trường hợp xấu nhất: \(\Theta(n)\).
- Nếu chắc chắn phần tử tồn tại và vị trí của nó phân bố đều, số phép so sánh trung bình là \((n+1)/2\), vẫn thuộc \(\Theta(n)\).

Số phép toán có thể được biểu diễn tổng quát bằng:

\[
C(n) = \sum_i c_i N_i(n)
\]

Trong đó \(N_i(n)\) là số lần thao tác loại \(i\) xuất hiện, còn \(c_i\) là trọng số hoặc chi phí quy ước của thao tác đó. Nếu mọi thao tác được xem có chi phí bằng nhau, ta có thể đếm tổng số thao tác. Nếu phép nhân, truy cập bộ nhớ và truyền dữ liệu có chi phí khác nhau đáng kể, cần mô hình chi tiết hơn.

Ký pháp tiệm cận tóm tắt tốc độ tăng trưởng của hàm chi phí:

- \(O(f(n))\) biểu diễn một cận trên tiệm cận.
- \(\Omega(f(n))\) biểu diễn một cận dưới tiệm cận.
- \(\Theta(f(n))\) biểu diễn cận trên và cận dưới cùng bậc, tức tốc độ tăng trưởng chặt.

Ví dụ, \(3n^2 + 5n + 7\) thuộc \(\Theta(n^2)\). Ký pháp này giúp so sánh hành vi khi \(n\) lớn; nó không cho biết chính xác một lần chạy mất bao nhiêu mili giây.

## 3. Thời gian: từ số thao tác đến thời gian chạy

Độ phức tạp thời gian mô tả cách thời gian thực hiện tăng theo kích thước đầu vào trong một mô hình tính toán xác định. Trong mô hình RAM đơn giản, ta thường dùng số thao tác cơ bản làm đại diện cho thời gian. Nếu thuật toán thực hiện \(\Theta(n)\) thao tác, thời gian mô hình hóa của nó là \(\Theta(n)\).

Thời gian thực tế còn phụ thuộc vào nhiều yếu tố:

- Bộ xử lý và tập lệnh mà máy hỗ trợ.
- Tốc độ xung, số lõi và mức độ tranh chấp tài nguyên.
- Dữ liệu có nằm trong cache hay phải đọc từ RAM hoặc thiết bị lưu trữ.
- Trình biên dịch, mức tối ưu hóa và môi trường chạy.
- Hệ điều hành, tiến trình khác và tải hệ thống.
- Cách cấp phát bộ nhớ, bố trí dữ liệu và truy cập dữ liệu.

Có thể hình dung thời gian chạy thực tế là kết quả kết hợp của công việc tính toán, truy cập bộ nhớ, truyền dữ liệu và thời gian chờ. Vì thế, hai chương trình có cùng độ phức tạp thời gian vẫn có thể có thời gian chạy rất khác nhau.

Khi phân tích, cần nói rõ đang xét trường hợp nào:

- **Tốt nhất:** đầu vào thuận lợi nhất trong phạm vi đang xét.
- **Xấu nhất:** đầu vào làm chi phí lớn nhất.
- **Trung bình:** chi phí kỳ vọng theo một phân bố đầu vào đã nêu.

“Trung bình” luôn cần giả định về phân bố. Không thể kết luận số phép toán trung bình nếu chưa xác định đầu vào được chọn như thế nào. Với tìm kiếm tuyến tính, giả định vị trí mục tiêu phân bố đều dẫn đến số phép so sánh trung bình \((n+1)/2\) khi mục tiêu chắc chắn có trong mảng. Nếu mục tiêu thường không xuất hiện, kết quả sẽ khác.

Độ phức tạp thời gian hữu ích khi dự đoán khả năng mở rộng. Nếu kích thước đầu vào tăng gấp đôi, một thuật toán tuyến tính thường cần lượng công việc tăng khoảng hai lần; thuật toán bậc hai có thể tăng khoảng bốn lần; thuật toán có chi phí \(\Theta(n \log n)\) tăng theo một hệ số gần hai, có điều chỉnh bởi phần \(\log n\). Đây là dự đoán về tốc độ tăng trưởng, không phải cam kết về thời gian tuyệt đối.

## 4. Bộ nhớ: dữ liệu nào chiếm chỗ trong quá trình chạy?

Độ phức tạp không gian mô tả lượng bộ nhớ cần thiết theo kích thước đầu vào. Khi báo cáo bộ nhớ, cần nêu rõ có tính bộ nhớ chứa đầu vào và kết quả đầu ra hay chỉ tính bộ nhớ phụ.

Một cách phân chia thường dùng là:

\[
M_{\text{tổng}} =
M_{\text{đầu vào}} +
M_{\text{đầu ra}} +
M_{\text{phụ}} +
M_{\text{môi trường}}
\]

Trong đó:

- **Bộ nhớ đầu vào:** vùng lưu dữ liệu được cung cấp cho thuật toán.
- **Bộ nhớ đầu ra:** vùng lưu kết quả được tạo ra.
- **Bộ nhớ phụ:** biến, cấu trúc dữ liệu tạm, vùng đệm và dữ liệu trung gian mà thuật toán cần thêm.
- **Bộ nhớ môi trường:** ngăn xếp lời gọi hàm, thông tin quản lý và phần chi phí do môi trường chạy tạo ra.

Trong nhiều bài phân tích, “độ phức tạp không gian phụ” không tính vùng chứa đầu vào và đôi khi cũng không tính đầu ra. Quy ước này cần được nói rõ để tránh so sánh không công bằng.

Ví dụ, thuật toán tính tổng mảng chỉ cần một biến tích lũy và một số biến điều khiển. Bộ nhớ phụ là \(O(1)\), dù bản thân mảng đầu vào có \(n\) phần tử. Nếu tạo một mảng mới để sao chép toàn bộ dữ liệu, bộ nhớ dành cho kết quả tăng theo \(n\), tức \(O(n)\). Một thuật toán sắp xếp trộn thường cần vùng phụ có kích thước tuyến tính để ghép các đoạn đã sắp xếp.

Đệ quy cũng sử dụng bộ nhớ. Mỗi lời gọi có thể cần lưu tham số, biến cục bộ và vị trí quay về. Nếu độ sâu đệ quy là \(d\), ngăn xếp lời gọi thường cần \(O(d)\) bộ nhớ. Chẳng hạn, tìm kiếm nhị phân viết bằng đệ quy có độ sâu \(O(\log n)\); phiên bản lặp có thể dùng \(O(1)\) bộ nhớ phụ.

Một thuật toán được gọi là **tại chỗ** khi nó xử lý dữ liệu với lượng bộ nhớ phụ nhỏ, thường là \(O(1)\) hoặc một lượng rất nhỏ so với đầu vào. “Tại chỗ” không có nghĩa là thuật toán không dùng bộ nhớ: nó vẫn cần biến, chỉ số, ngăn xếp hoặc một số vùng tạm.

Bộ nhớ có thể ảnh hưởng trực tiếp đến hiệu năng. Nếu cấu trúc dữ liệu vượt quá RAM, hệ thống phải dùng bộ nhớ ngoài hoặc cơ chế phân trang. Nếu dữ liệu vừa với cache, truy cập có thể nhanh hơn đáng kể. Vì vậy, chỉ nhìn vào số byte được cấp phát chưa đủ; vị trí và cách truy cập dữ liệu cũng quan trọng.

## 5. Truyền dữ liệu: dữ liệu phải di chuyển bao nhiêu?

Số byte được lưu trữ và lượng dữ liệu được di chuyển là hai đại lượng khác nhau. Một chương trình có thể giữ một lượng dữ liệu nhỏ trong bộ nhớ nhưng đọc lại cùng dữ liệu nhiều lần. Ngược lại, một chương trình có thể cần vùng lưu trữ lớn nhưng chỉ quét dữ liệu tuần tự một lần.

Trong máy tính, dữ liệu đi qua nhiều tầng: thanh ghi, cache của bộ xử lý, RAM, SSD hoặc ổ đĩa, rồi có thể tiếp tục qua mạng đến máy khác. Mỗi tầng có dung lượng, độ trễ và băng thông khác nhau. Truy cập dữ liệu ở tầng gần bộ xử lý thường rẻ hơn truy cập tầng xa, nhưng kết quả cụ thể phụ thuộc phần cứng và tải hệ thống.

Có thể đo truyền dữ liệu bằng:

- Số byte đọc và ghi.
- Số lần truy cập hoặc số khối dữ liệu được chuyển.
- Lượng dữ liệu gửi và nhận qua mạng.
- Số lần trao đổi giữa các tiến trình hoặc các nút tính toán.

Trong mô hình bộ nhớ ngoài, dữ liệu được truyền theo khối. Gọi \(B\) là số phần tử có thể nằm trong một khối. Nếu quét tuần tự một mảng gồm \(n\) phần tử liên tiếp, số khối cần đọc xấp xỉ:

\[
\left\lceil \frac{n}{B} \right\rceil
\]

Nếu mỗi phần tử là số nguyên 64 bit, mỗi phần tử chiếm 8 byte. Sao chép \(n\) phần tử theo cách đọc từ mảng nguồn rồi ghi sang mảng đích cần tối thiểu khoảng \(8n\) byte đọc và \(8n\) byte ghi, tổng cộng \(16n\) byte dữ liệu được chuyển, chưa tính metadata, căn chỉnh và các chi phí phụ.

Truy cập tuần tự thường tận dụng tốt từng khối vì sau khi đọc một khối, chương trình sử dụng nhiều phần tử trong khối đó. Truy cập ngẫu nhiên có thể chỉ dùng một phần nhỏ của khối trước khi chuyển sang vị trí khác. Do đó, hai thuật toán có số phép toán tương tự vẫn có thể tạo ra lượng truyền dữ liệu và thời gian chờ rất khác nhau.

Khi dữ liệu lớn hơn RAM, số lần đọc ghi từ thiết bị lưu trữ có thể trở thành chi phí chi phối. Khi thuật toán chạy phân tán, truyền thông mạng giữa các nút cũng có thể đắt hơn phần tính toán cục bộ. Trong các trường hợp này, phân tích số phép toán đơn thuần không đủ để đánh giá giải pháp.

## 6. So sánh các tài nguyên trên cùng một số ví dụ

Bảng sau minh họa cách nhìn đồng thời vào số phép toán, bộ nhớ phụ và truyền dữ liệu. \(B\) là số phần tử trong một khối dữ liệu; các mô tả I/O giả định dữ liệu được bố trí liên tiếp và thuật toán sử dụng cách truy cập tương ứng.

| Thuật toán | Số phép toán chính | Bộ nhớ phụ | Đặc điểm truyền dữ liệu |
|---|---:|---:|---|
| Tính tổng mảng | \(n-1\) phép cộng | \(O(1)\) | Đọc tuần tự \(n\) phần tử, khoảng \(\lceil n/B \rceil\) khối |
| Tìm kiếm tuyến tính | Tối đa \(n\) phép so sánh | \(O(1)\) | Đọc tuần tự đến khi tìm thấy hoặc hết mảng |
| Tìm kiếm nhị phân | \(O(\log n)\) phép so sánh | \(O(1)\) với bản lặp | Truy cập các vị trí cách xa nhau; số lần chuyển khối phụ thuộc bố trí và tầng nhớ |
| Sắp xếp trộn | \(O(n \log n)\) phép so sánh | \(O(n)\) | Đọc và ghi nhiều lượt qua các đoạn dữ liệu |

Bảng cho thấy số phép toán không thể đại diện cho mọi chi phí. Tìm kiếm nhị phân dùng ít phép so sánh hơn tìm kiếm tuyến tính trên mảng đã sắp xếp, nhưng các lần truy cập của nó không nhất thiết tận dụng khối dữ liệu hiệu quả như một lượt quét tuần tự. Nếu dữ liệu nằm trên thiết bị lưu trữ hoặc cấu trúc truy cập có chi phí I/O cao, cần đưa chi phí đó vào quyết định thiết kế.

Một đánh đổi phổ biến khác là dùng thêm bộ nhớ để giảm thời gian. Ví dụ, lưu một bảng tra cứu hoặc chỉ mục có thể tránh việc quét lại toàn bộ dữ liệu cho mỗi truy vấn. Cách này tăng bộ nhớ và có thể phát sinh chi phí xây dựng, cập nhật chỉ mục. Giải pháp phù hợp phụ thuộc số lượng truy vấn, tần suất cập nhật và giới hạn bộ nhớ.

## 7. Ví dụ tổng hợp: phép nhân ma trận

Xét phép nhân hai ma trận vuông kích thước \(n \times n\), tạo ma trận kết quả \(C\):

~~~python
for i in range(n):
    for j in range(n):
        C[i][j] = 0
        for k in range(n):
            C[i][j] += A[i][k] * B[k][j]
~~~

Với mỗi cặp chỉ số \((i,j)\), vòng lặp trong thực hiện \(n\) phép nhân và \(n\) phép cộng. Có \(n^2\) cặp \((i,j)\), nên tổng số phép nhân và phép cộng đều tăng theo \(n^3\). Thời gian theo mô hình đếm phép toán là \(\Theta(n^3)\).

Ba ma trận cần vùng lưu trữ tỷ lệ với \(n^2\), vì vậy tổng bộ nhớ cho đầu vào và kết quả là \(O(n^2)\). Nếu chỉ xét vùng phụ ngoài ba ma trận này, đoạn mã không cần một cấu trúc tạm có kích thước \(n^2\); nó chủ yếu dùng các chỉ số vòng lặp và giá trị trung gian.

Tuy nhiên, số phép toán chưa mô tả hết cách đoạn mã sử dụng bộ nhớ. Với cách lưu ma trận theo từng hàng, các phần tử \(A[i][k]\) được đọc theo thứ tự liên tiếp, trong khi \(B[k][j]\) được đọc theo một cột. Các lần đọc cột có thể làm giảm tính cục bộ của cache. Một thuật toán chia ma trận thành các khối nhỏ có thể tái sử dụng dữ liệu trong cache tốt hơn và giảm truyền dữ liệu giữa RAM với cache, dù số phép nhân và phép cộng vẫn thuộc \(\Theta(n^3)\).

Đây là ví dụ điển hình về sự khác biệt giữa ba câu hỏi:

1. **Có bao nhiêu phép toán?** Khoảng \(n^3\) phép nhân và \(n^3\) phép cộng.
2. **Cần bao nhiêu bộ nhớ?** Các ma trận chiếm \(O(n^2)\) phần tử; vùng phụ của cách cài đặt trên là hằng số.
3. **Dữ liệu di chuyển ra sao?** Phụ thuộc thứ tự truy cập, kích thước khối, cache và cách chia dữ liệu.

Một phân tích tốt trả lời đúng câu hỏi cần thiết thay vì dùng một con số duy nhất để đại diện cho mọi tài nguyên.

## 8. Đo thực nghiệm và đối chiếu với phân tích

Phân tích lý thuyết dự đoán xu hướng tăng trưởng. Đo thực nghiệm cho biết một cài đặt cụ thể hoạt động ra sao trong môi trường cụ thể. Hai cách tiếp cận bổ sung cho nhau.

Khi đo, nên:

1. Chọn các kích thước đầu vào đại diện, chẳng hạn \(n\), \(2n\), \(4n\), và cả các trường hợp nhỏ hoặc lớn bất thường.
2. Chuẩn bị dữ liệu có phân bố phù hợp với tình huống sử dụng: đã sắp xếp, ngẫu nhiên, nhiều giá trị trùng lặp hoặc trường hợp xấu.
3. Đo riêng thời gian chạy, bộ nhớ đỉnh, số byte đọc ghi hoặc số lần I/O nếu công cụ hỗ trợ.
4. Chạy lặp lại trong điều kiện tương tự và dùng thống kê phù hợp, chẳng hạn trung vị, để giảm ảnh hưởng của nhiễu.
5. Ghi lại phần cứng, hệ điều hành, trình biên dịch hoặc phiên bản runtime, cấu hình tối ưu hóa và cách tạo dữ liệu.
6. So sánh xu hướng khi kích thước tăng với dự đoán lý thuyết; tìm nguyên nhân nếu hai kết quả khác nhau.

Không nên kết luận một thuật toán tốt hơn chỉ từ một lần chạy hoặc một kích thước đầu vào. Với dữ liệu nhỏ, chi phí khởi tạo có thể chi phối. Khi dữ liệu tăng, cache có thể không còn chứa toàn bộ dữ liệu. Với dữ liệu rất lớn, I/O hoặc truyền mạng có thể trở thành nút thắt. Những thay đổi này khiến tỷ lệ thời gian giữa hai thuật toán không nhất thiết cố định.

Cũng cần phân biệt đo số phép toán với đo thời gian. Bộ đếm thao tác có thể giúp kiểm chứng mô hình, nhưng việc chèn mã đo đếm đôi khi làm thay đổi thời gian và hành vi bộ nhớ của chương trình. Nên dùng công cụ đo phù hợp với đại lượng đang quan tâm.

## 9. Cách chọn tài nguyên cần ưu tiên

Không có thuật toán tối ưu đồng thời theo mọi tài nguyên trong mọi điều kiện. Khi lựa chọn giải pháp, hãy bắt đầu từ giới hạn thực tế của bài toán:

- Nếu CPU là nút thắt, ưu tiên giảm số phép toán tốn kém và cải thiện khả năng thực thi song song khi phù hợp.
- Nếu RAM hạn chế, xem xét cấu trúc dữ liệu gọn hơn, xử lý theo luồng hoặc chia dữ liệu thành từng phần.
- Nếu dữ liệu nằm trên đĩa, giảm số lượt đọc ghi và tận dụng truy cập theo khối.
- Nếu các máy phải trao đổi dữ liệu qua mạng, cân nhắc giảm lượng thông tin truyền, gom nhiều trao đổi nhỏ thành lô và hạn chế đồng bộ không cần thiết.
- Nếu có nhiều truy vấn trên cùng dữ liệu, cân nhắc tiền xử lý hoặc lập chỉ mục; so sánh chi phí xây dựng và cập nhật với phần thời gian tiết kiệm được.

Một báo cáo phân tích nên ghi rõ tham số đầu vào, mô hình chi phí, trường hợp đang xét và quy ước tính bộ nhớ. Khi có thể, hãy báo cáo nhiều tài nguyên song song, chẳng hạn thời gian \(\Theta(n \log n)\), bộ nhớ phụ \(O(n)\), cùng lượng I/O hoặc số byte truyền. Cách trình bày đó giúp người đọc hiểu thuật toán phù hợp với giới hạn nào và phải trả giá ở đâu.

## 10. Tự kiểm tra

**Câu 1.** Một thuật toán duyệt mảng một lần, thực hiện một phép xử lý cho mỗi phần tử và chỉ dùng vài biến đếm. Với mảng có \(n\) phần tử, số phép toán chính và bộ nhớ phụ thuộc bậc nào?

**Gợi ý:** Số phép toán chính là \(\Theta(n)\); bộ nhớ phụ là \(O(1)\). Nếu tính cả vùng lưu mảng đầu vào thì tổng bộ nhớ còn bao gồm \(O(n)\).

**Câu 2.** Vì sao hai thuật toán có cùng độ phức tạp thời gian vẫn có thể có thời gian chạy thực tế khác nhau?

**Gợi ý:** Hằng số, loại phép toán, cách truy cập cache, số lần cấp phát, lượng I/O, trình biên dịch và tải hệ thống có thể khác nhau.

**Câu 3.** Một chương trình sao chép \(n\) số nguyên 64 bit từ mảng nguồn sang mảng đích. Bỏ qua metadata và chi phí phụ, lượng dữ liệu đọc và ghi là bao nhiêu?

**Gợi ý:** Đọc \(8n\) byte và ghi \(8n\) byte, tổng cộng \(16n\) byte.

**Câu 4.** Một thuật toán dùng thêm \(O(n)\) bộ nhớ để xây dựng chỉ mục, sau đó trả lời mỗi truy vấn nhanh hơn. Khi nào đánh đổi này có thể hợp lý?

**Gợi ý:** Khi dữ liệu được truy vấn nhiều lần, chi phí xây dựng chỉ mục được phân bổ qua nhiều truy vấn, bộ nhớ còn đủ và chi phí cập nhật chỉ mục chấp nhận được.

**Câu 5.** Khi xử lý tập dữ liệu lớn hơn RAM, vì sao chỉ đếm số phép toán có thể dẫn đến đánh giá sai?

**Gợi ý:** Thời gian đọc ghi các khối từ thiết bị lưu trữ có thể chi phối. Cần xét số lần truyền khối hoặc lượng byte I/O bên cạnh số phép toán.


