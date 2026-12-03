# Chọn phép toán cơ bản và đơn vị đo chi phí

Muốn phân tích chi phí của một thuật toán, trước hết cần quyết định sẽ đếm điều gì. Một chương trình có thể thực hiện phép so sánh, phép cộng, phép nhân, truy cập bộ nhớ, đọc dữ liệu từ đĩa và trao đổi thông tin giữa các bộ xử lý. Mỗi hoạt động phản ánh một phần công việc, nhưng không phải hoạt động nào cũng quan trọng như nhau đối với mọi bài toán.

Mô hình tính chi phí xác định tài nguyên hoặc hoạt động được quan sát, đơn vị dùng để đo và các giả định khi đếm. Một mô hình phù hợp giúp mô tả cách chi phí tăng theo kích thước đầu vào, so sánh các thuật toán và nhận ra giới hạn của kết luận. Nếu chọn sai đại lượng, phép phân tích có thể rất chính xác đối với một loại thao tác nhưng lại bỏ qua nút thắt thực sự của chương trình.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Mô hình tính chi phí là nền tảng để kết nối các phương pháp đó với cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài học này tập trung vào cách chọn phép toán cơ bản và đơn vị đo sao cho phù hợp với câu hỏi cần trả lời.

## 1. Mô hình chi phí trả lời câu hỏi nào?

Thời gian chạy đo bằng giây phụ thuộc vào nhiều yếu tố: bộ xử lý, bộ nhớ, hệ điều hành, trình biên dịch, ngôn ngữ lập trình, dữ liệu đầu vào và tải của hệ thống. Vì vậy, đo một chương trình trên một máy cụ thể chưa đủ để giải thích cách thuật toán mở rộng khi đầu vào lớn lên.

Phân tích lý thuyết thường xây dựng một mô hình trừu tượng. Thay vì dự đoán ngay số giây, ta đếm số thao tác hoặc lượng tài nguyên mà thuật toán sử dụng. Mô hình cần làm rõ ba điều:

1. **Đại lượng cần đo:** thời gian tính toán, bộ nhớ phụ, số lần truy cập dữ liệu, số khối I/O, lượng giao tiếp hoặc một đại lượng khác.
2. **Đơn vị đo:** một phép toán cơ bản, một từ máy, một lần truy cập bộ nhớ, một lần truyền khối dữ liệu hoặc một đơn vị thời gian.
3. **Giả định:** thao tác nào được xem là có chi phí cố định, đầu vào có dạng nào, và những hoạt động nào được tính hoặc bỏ qua.

Mô hình không cần mô tả mọi chi tiết của máy tính. Nó cần giữ lại những yếu tố quyết định đối với câu hỏi đang nghiên cứu. Chẳng hạn, khi phân tích thuật toán sắp xếp trong bộ nhớ chính, số phép so sánh có thể là đại lượng hữu ích. Khi xử lý dữ liệu lớn hơn bộ nhớ, số lần đọc và ghi khối dữ liệu có thể phản ánh chi phí tốt hơn.

## 2. Xác định kích thước đầu vào trước khi đếm

Chi phí thường được biểu diễn như một hàm theo kích thước đầu vào. Với một danh sách, ta thường ký hiệu số phần tử là `n`. Với đồ thị, có thể cần hai tham số là số đỉnh `V` và số cạnh `E`. Với phép nhân hai ma trận vuông cùng kích thước, kích thước là số hàng hoặc cột `n`. Với chuỗi, độ dài chuỗi có thể là tham số chính.

Một số bài toán cần nhiều hơn một tham số. Ví dụ, thuật toán xử lý `q` truy vấn trên cơ sở dữ liệu có `n` bản ghi có thể có chi phí phụ thuộc vào cả `n` lẫn `q`. Nếu gộp các tham số thành một con số mà không có lý do, ta có thể che mất yếu tố chi phối chi phí.

Kích thước đầu vào cũng cần phản ánh đúng dữ liệu mà thuật toán nhận. Với số nguyên rất lớn, giá trị `n` không cho biết đầy đủ chi phí của phép toán nếu số bit biểu diễn `n` cũng tăng. Với thuật toán ngẫu nhiên, số thao tác có thể phụ thuộc vào phân phối đầu vào hoặc các lựa chọn ngẫu nhiên. Vì vậy, hãy nêu rõ biến kích thước và giả định về dữ liệu trước khi viết hàm chi phí.

## 3. Chọn phép toán cơ bản

Phép toán cơ bản là hoạt động được chọn làm đại diện để đếm công việc của thuật toán trong một mô hình cụ thể. Việc chọn phép toán phụ thuộc vào bài toán và cấu trúc của thuật toán.

Một phép toán phù hợp thường có các đặc điểm sau:

- Nó gắn trực tiếp với phần công việc chính của thuật toán.
- Số lần thực hiện có thể đếm hoặc suy ra từ cấu trúc chương trình.
- Khi đầu vào tăng, số lần thực hiện phản ánh được xu hướng tăng trưởng của công việc.
- Nó phù hợp với mục tiêu phân tích, chẳng hạn so sánh, tính toán số học hay truy cập dữ liệu.

Ví dụ, trong các bài toán khác nhau, ta có thể chọn:

| Bài toán hoặc thuật toán | Phép toán có thể chọn | Lý do |
|---|---|---|
| Tìm kiếm một giá trị trong danh sách | So sánh khóa với phần tử | Việc tìm kiếm chủ yếu tiến triển qua các phép kiểm tra khóa |
| Sắp xếp bằng so sánh | So sánh hai khóa | Số phép so sánh thường là thước đo chính để phân tích thuật toán sắp xếp dựa trên so sánh |
| Nhân ma trận | Phép nhân số học hoặc cả phép nhân và phép cộng | Hai thao tác được lặp lại theo các chỉ số của ma trận |
| Duyệt đồ thị | Xét một đỉnh hoặc một cạnh | Số đỉnh và cạnh được xử lý quyết định khối lượng công việc |
| Tìm mẫu trong văn bản | So sánh ký tự | Công việc phụ thuộc vào số ký tự được kiểm tra |

Không có một phép toán cơ bản dùng tốt cho mọi thuật toán. Chọn phép cộng làm đơn vị cho một thuật toán chủ yếu đọc dữ liệu từ đĩa có thể bỏ qua chi phí quan trọng nhất. Tương tự, chỉ đếm số lần gọi hàm không đủ để mô tả một thuật toán mà mỗi lần gọi xử lý lượng dữ liệu rất khác nhau.

### Đếm một loại thao tác hay nhiều loại?

Nếu một loại thao tác chi phối công việc hoặc đủ đại diện cho mục tiêu phân tích, có thể chỉ đếm loại đó. Ví dụ, khi phân tích số phép so sánh của một thuật toán sắp xếp, ta chủ động chọn phép so sánh làm thước đo và ghi rõ phạm vi này.

Nếu các loại thao tác có vai trò đáng kể hoặc chi phí khác nhau, nên đếm riêng từng loại. Gọi `N_i(n)` là số lần thực hiện thao tác loại `i` với đầu vào kích thước `n`, và `c_i` là chi phí của một thao tác loại đó. Mô hình có trọng số có dạng:

\[
T(n) = \sum_{i=1}^{k} c_i N_i(n)
\]

Trong đó, `T(n)` là tổng chi phí theo mô hình, còn `c_i` là trọng số hoặc chi phí đơn vị của loại thao tác thứ `i`. Nếu chưa biết chính xác các trọng số, ta vẫn có thể giữ các số đếm riêng hoặc dùng giả định đơn giản để phân tích bậc tăng trưởng.

## 4. Mô hình đơn vị chi phí

Mô hình đơn vị chi phí (unit-cost model) giả định mỗi thao tác cơ bản thuộc tập thao tác đã chọn đều có chi phí bằng một đơn vị. Khi đó, tổng chi phí là số thao tác được đếm:

\[
T(n) = \sum_{i=1}^{k} N_i(n)
\]

Nếu chỉ theo dõi một loại thao tác, `T(n)` đơn giản là số lần thao tác đó được thực hiện. Mô hình này hữu ích vì dễ phân tích vòng lặp, đệ quy và các thuật toán trên cấu trúc dữ liệu quen thuộc.

Ví dụ, với tìm kiếm tuyến tính trên danh sách có `n` phần tử, nếu chọn phép so sánh khóa làm thao tác cơ bản thì trường hợp xấu nhất cần `n` phép so sánh. Trong mô hình đếm phép so sánh, chi phí xấu nhất là `T(n) = n`, có bậc tăng trưởng `Θ(n)`. Kết quả này không khẳng định chương trình chạy đúng `n` giây hay mọi phép so sánh trên mọi máy đều tốn cùng thời gian.

Mô hình đơn vị thường gắn với mô hình máy RAM (Random Access Machine). Trong mô hình RAM cơ bản, các thao tác nguyên thủy trên một từ máy và truy cập một ô nhớ được xem là có chi phí hằng số. Giả định này giúp phân tích thuật toán độc lập tương đối với một thiết bị cụ thể.

Tuy nhiên, cần hiểu giới hạn của giả định. Một từ máy có độ rộng hữu hạn. Phép cộng hai số nguyên nằm trong một từ có thể được xem là thao tác hằng số, nhưng phép nhân hai số nguyên có hàng triệu bit không thể mặc nhiên được tính như một phép nhân đơn vị. Tương tự, truy cập mảng theo chỉ số trong RAM không phản ánh đầy đủ độ trễ khi dữ liệu nằm trên đĩa hoặc khi truy cập gây lỗi bộ nhớ đệm.

## 5. Ví dụ đếm chi phí trong phép nhân ma trận

Xét phép nhân hai ma trận vuông `A` và `B`, mỗi ma trận có kích thước `n × n`. Kết quả `C` cũng có kích thước `n × n`. Cách tính trực tiếp mỗi phần tử kết quả là tổng của `n` tích:

```python
def multiply(A, B):
    n = len(A)
    C = [[0] * n for _ in range(n)]

    for i in range(n):
        for j in range(n):
            total = 0
            for k in range(n):
                total += A[i][k] * B[k][j]
            C[i][j] = total

    return C
```

Có `n²` vị trí trong ma trận kết quả. Với mỗi vị trí, vòng lặp trong cùng thực hiện `n` lần. Nếu chọn phép nhân làm thao tác cơ bản, số phép nhân là:

\[
N_{mul}(n) = n^2 \cdot n = n^3
\]

Nếu đếm cả phép cộng tích lũy `total += ...`, số phép cộng cũng là `n³` theo đúng cách cài đặt trong ví dụ, vì mỗi vị trí bắt đầu từ `0` rồi cộng thêm `n` tích. Bỏ qua chi phí tạo mảng, gán, truy cập chỉ số và điều khiển vòng lặp, mô hình có trọng số cho phần số học là:

\[
T_{arith}(n) = c_{mul} n^3 + c_{add} n^3
\]

Trong mô hình đơn vị, nếu mỗi phép nhân và phép cộng đều có chi phí một đơn vị, ta có `T_arith(n) = 2n³`, do đó chi phí số học thuộc `Θ(n³)`. Nếu chỉ đếm phép nhân, kết quả cũng có bậc `Θ(n³)`, nhưng phép đếm đó không thể hiện riêng chi phí phép cộng.

Ví dụ này cho thấy cần ghi rõ mình đang đếm thao tác nào. Hai biểu thức có thể cùng bậc tiệm cận nhưng khác hằng số và khác nội dung được đo. Khi phân tích thời gian thực tế, truy cập bộ nhớ và cách lưu ma trận cũng có thể ảnh hưởng đáng kể.

## 6. Khi nào cần mô hình có trọng số?

Mô hình đơn vị phù hợp khi các thao tác được chọn có chi phí tương đương theo giả định của mô hình, hoặc khi mục tiêu chỉ là so sánh bậc tăng trưởng. Trong các trường hợp khác, nên phân biệt chi phí của từng thao tác.

Ví dụ, một chương trình có thể thực hiện nhiều phép cộng số nguyên nhỏ nhưng chỉ đọc dữ liệu từ đĩa vài lần. Nếu mỗi lần đọc phải chờ một khoảng thời gian lớn so với phép cộng, đếm tất cả hoạt động như nhau sẽ không phản ánh thời gian chạy. Mô hình có trọng số có thể biểu diễn phần tính toán và phần I/O riêng, miễn là các trọng số và giả định được xác định rõ.

Trọng số không nhất thiết phải là thời gian tuyệt đối. Chúng có thể là chi phí tương đối, số byte, năng lượng, hoặc số đơn vị tài nguyên theo một mô hình phần cứng. Nếu trọng số thay đổi theo kích thước dữ liệu, không nên gộp chúng thành hằng số mà không chứng minh điều đó hợp lý.

## 7. Chọn đơn vị theo tầng lưu trữ và cách thực thi

### Bộ nhớ chính và bộ nhớ đệm

Trong mô hình RAM cơ bản, truy cập một ô nhớ được xem là một thao tác có chi phí hằng số. Máy tính thực tế có nhiều tầng bộ nhớ đệm với độ trễ khác nhau. Một thuật toán truy cập tuần tự có thể tận dụng tính cục bộ không gian, trong khi truy cập ngẫu nhiên có thể gây nhiều lần bỏ lỡ bộ nhớ đệm. Nếu hiệu năng phụ thuộc mạnh vào hành vi này, cần dùng mô hình có xét số lần truy cập hoặc lỗi bộ nhớ đệm thay vì chỉ đếm phép tính.

### Dữ liệu ngoài bộ nhớ chính

Khi dữ liệu lớn hơn RAM, đơn vị phù hợp có thể là một lần truyền khối dữ liệu giữa bộ nhớ chính và thiết bị lưu trữ. Trong mô hình I/O, thường ký hiệu `B` là số phần tử có thể truyền trong một khối. Ta đếm số lần đọc hoặc ghi khối, vì một lần truy cập đĩa có chi phí khác đáng kể so với một phép toán trong CPU.

Ví dụ, quét tuần tự `n` phần tử được lưu liên tiếp cần khoảng `Θ(n/B)` lần truyền khối trong mô hình lý tưởng. Nếu thuật toán truy cập từng phần tử ở các vị trí rời rạc, số lần truyền có thể lớn hơn nhiều. Do đó, số phép tính CPU và số lần truyền khối trả lời hai câu hỏi hiệu năng khác nhau.

### Thuật toán song song

Trong môi trường song song, chỉ đếm tổng số phép toán chưa mô tả đầy đủ thời gian hoàn thành. Cần phân biệt ít nhất tổng công việc, độ dài đường thực thi phụ thuộc tuần tự (span), số bộ xử lý và chi phí giao tiếp hoặc đồng bộ. Hai thuật toán có cùng tổng công việc có thể có khả năng song song hóa rất khác nhau.

Nếu dữ liệu phải được truyền giữa các bộ xử lý, số thông điệp hoặc lượng dữ liệu truyền cũng có thể là đơn vị cần đo. Khi mục tiêu là thời gian hoàn thành, mô hình phải xét cả công việc có thể thực hiện đồng thời và phần công việc buộc phải tuần tự.

## 8. Phân biệt số thao tác với thời gian chạy thực tế

Số thao tác là kết quả của một mô hình; thời gian chạy thực tế là kết quả của chương trình trên một môi trường cụ thể. Hai thuật toán có cùng số phép toán tiệm cận vẫn có thể có thời gian khác nhau do hằng số, cách truy cập bộ nhớ, trình biên dịch, mức độ tối ưu hóa và tải hệ thống.

Khi cần thời gian thực tế, hãy đo trên môi trường và dữ liệu đại diện. Nên thử nhiều kích thước đầu vào, lặp lại phép đo, giữ điều kiện so sánh nhất quán và tách chi phí chuẩn bị dữ liệu khỏi chi phí xử lý nếu mục tiêu yêu cầu. Ghi rõ đơn vị như mili giây, giây, byte, số lần truy cập hoặc số khối I/O.

Phân tích lý thuyết và đo thực nghiệm có thể kiểm tra lẫn nhau. Mô hình giải thích xu hướng và giả định; phép đo cho thấy các chi phí của hệ thống thực tế. Khi hai kết quả khác nhau, hãy kiểm tra liệu mô hình đã bỏ qua I/O, bộ nhớ đệm, phép toán trên số lớn, giao tiếp hay chi phí khởi tạo hay chưa.

## 9. Quy trình chọn phép toán và đơn vị đo

Khi bắt đầu phân tích một thuật toán, có thể thực hiện theo trình tự sau:

1. **Nêu câu hỏi cần trả lời.** Muốn so sánh lượng tính toán, bộ nhớ, I/O, giao tiếp hay thời gian chạy?
2. **Xác định kích thước đầu vào.** Đặt tên cho các tham số như `n`, `V`, `E`, `q` hoặc độ dài bit; nêu quan hệ giữa chúng nếu có.
3. **Tìm phần công việc chính.** Quan sát vòng lặp, lời gọi đệ quy, thao tác trên cấu trúc dữ liệu và đường đi xử lý dữ liệu.
4. **Chọn phép toán đại diện.** Chọn thao tác phản ánh phần công việc cần đo và giải thích vì sao nó phù hợp.
5. **Quy định đơn vị và giả định.** Nêu thao tác nào có chi phí một đơn vị, thao tác nào có trọng số riêng, và những chi phí nào đang được bỏ qua.
6. **Đếm theo kích thước đầu vào.** Viết số lần thực hiện dưới dạng hàm, chẳng hạn `N(n)` hoặc `N_i(n)`.
7. **Kiểm tra mô hình.** Xem liệu bộ nhớ, I/O, số học trên số lớn hoặc thực thi song song có làm thay đổi kết luận hay không.

Một mô hình tốt luôn đi kèm lời giải thích về phạm vi áp dụng. Khi báo cáo `Θ(n³)` cho phép nhân ma trận trực tiếp, cần nói rõ đó là bậc tăng trưởng của số phép toán số học trong cách tính đang xét. Khi báo cáo số lần đọc khối, cần nêu kích thước khối và giả định về cách bố trí dữ liệu. Khi báo cáo thời gian bằng giây, cần nêu môi trường đo.

## 10. Những lỗi thường gặp khi lập mô hình

- **Không nói rõ đang đo gì:** kết quả “chi phí là `n²`” không có ý nghĩa đầy đủ nếu thiếu tên thao tác hoặc tài nguyên.
- **Đếm thao tác không liên quan đến nút thắt:** số phép cộng có thể không giải thích được chương trình bị chậm do đọc dữ liệu.
- **Mặc định mọi phép toán đều như nhau:** giả định đơn vị có thể sai với số nguyên lớn, truy cập đĩa hoặc giao tiếp mạng.
- **Bỏ qua điều kiện đầu vào:** cùng thuật toán có thể có số thao tác khác nhau theo vị trí dữ liệu, cấu trúc đồ thị hoặc phân phối xác suất.
- **Đồng nhất số thao tác với số giây:** muốn có thời gian thực tế cần thêm mô hình phần cứng hoặc đo thực nghiệm.
- **Không tính chi phí chuẩn bị:** sắp xếp dữ liệu, xây chỉ mục hoặc phân phối dữ liệu có thể là phần đáng kể của tổng công việc.

Khi xem một kết quả phân tích, hãy kiểm tra phép toán cơ bản, đơn vị đo và giả định trước khi diễn giải bậc tăng trưởng. Ba yếu tố này quyết định kết quả đang mô tả phần nào của thuật toán và có thể dùng để trả lời câu hỏi hiệu năng nào.
