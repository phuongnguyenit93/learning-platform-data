# Phân tích thuật toán là gì và những câu hỏi cần trả lời

Một chương trình có thể chạy đúng với vài bộ dữ liệu thử nhưng vẫn thất bại khi đầu vào lớn, dùng quá nhiều bộ nhớ hoặc phản hồi quá chậm. Phân tích thuật toán giúp dự đoán những giới hạn đó trước khi triển khai, đồng thời cung cấp cách so sánh các phương án giải quyết cùng một bài toán.

**Phân tích thuật toán** là quá trình nghiên cứu tính đúng đắn và lượng tài nguyên mà một thuật toán cần dùng, dựa trên kích thước và đặc điểm của đầu vào cùng một mô hình tính toán đã nêu rõ. Tài nguyên thường được quan tâm gồm thời gian thực hiện, bộ nhớ, số thao tác vào/ra và chi phí giao tiếp giữa các bộ xử lý. Kết quả phân tích cho biết chi phí thay đổi thế nào khi quy mô bài toán tăng lên.

Phân tích thuật toán là một phần của khoa học máy tính hệ thống: hiệu năng cuối cùng phụ thuộc vào thuật toán, cách cài đặt và cả những giới hạn của CPU, bộ nhớ, lưu trữ, mạng hoặc môi trường chạy. Vì vậy, ta cần tách câu hỏi về bản chất thuật toán khỏi kết quả đo trên một máy cụ thể, rồi kết hợp cả hai khi đánh giá giải pháp.

## 1. Bắt đầu từ bài toán cần giải

Trước khi đếm phép toán, cần xác định chính xác bài toán. Một đặc tả tối thiểu nêu:

- **Đầu vào:** dữ liệu nào được cung cấp và dữ liệu đó thỏa mãn điều kiện gì?
- **Đầu ra:** kết quả nào được xem là lời giải hợp lệ?
- **Ràng buộc:** kích thước tối đa, thứ tự dữ liệu, miền giá trị, giới hạn thời gian hoặc bộ nhớ là bao nhiêu?
- **Điều kiện trước và sau:** điều gì phải đúng trước khi thuật toán chạy, và điều gì phải đúng khi thuật toán kết thúc?

Ví dụ, bài toán tìm một giá trị `x` trong mảng `A` có thể yêu cầu trả về chỉ số xuất hiện đầu tiên của `x`, hoặc chỉ cần cho biết `x` có xuất hiện hay không. Hai yêu cầu này gần nhau nhưng đặc tả đầu ra khác nhau, nên cách chứng minh và một số lựa chọn cài đặt cũng có thể khác.

Một thuật toán là một chuỗi bước hữu hạn, đủ rõ để thực hiện và hướng đến đầu ra được đặc tả. Khi phân tích, ta thường mô tả thuật toán bằng giả mã hoặc cấu trúc lặp, rẽ nhánh và gọi hàm, thay vì phụ thuộc ngay vào cú pháp của một ngôn ngữ lập trình cụ thể.

## 2. Những câu hỏi cốt lõi

Phân tích một thuật toán thường phải trả lời các câu hỏi sau.

### Thuật toán có giải đúng bài toán không?

Đây là câu hỏi về **tính đúng đắn**. Với mọi đầu vào hợp lệ, thuật toán phải tạo ra đầu ra thỏa mãn đặc tả. Một chương trình chạy nhanh nhưng đôi khi trả kết quả sai không phải là lời giải chấp nhận được.

Để lập luận về tính đúng đắn, ta có thể:

- Kiểm tra các trường hợp biên như đầu vào rỗng, chỉ có một phần tử, phần tử trùng lặp hoặc giá trị nằm ở đầu/cuối dữ liệu.
- Xác định một **bất biến**: mệnh đề luôn đúng tại một điểm nhất định trong mỗi vòng lặp hoặc mỗi bước của thuật toán.
- Chứng minh khởi tạo, duy trì và kết thúc của bất biến; đồng thời chứng minh thuật toán dừng.
- Với thuật toán đệ quy, kiểm tra trường hợp cơ sở và chứng minh mỗi lời gọi nhỏ hơn tiến gần đến trường hợp cơ sở.

Kiểm thử có thể phát hiện lỗi, nhưng một số hữu hạn bộ kiểm thử không tự chứng minh thuật toán đúng với mọi đầu vào hợp lệ. Phân tích tính đúng đắn cần dựa trên lập luận phù hợp với đặc tả.

### Thuật toán tiêu tốn bao nhiêu tài nguyên?

Hai loại chi phí phổ biến nhất là:

- **Độ phức tạp thời gian:** số bước tính toán hoặc số thao tác cơ bản cần thực hiện.
- **Độ phức tạp không gian:** lượng bộ nhớ cần dùng trong quá trình chạy, thường quan tâm đến phần bộ nhớ phụ ngoài dữ liệu đầu vào.

Tùy hệ thống, cần tính thêm chi phí đọc/ghi dữ liệu, truy cập đĩa, truyền dữ liệu qua mạng, đồng bộ hoặc trao đổi giữa các bộ xử lý. Một thuật toán có ít phép tính vẫn có thể chậm nếu liên tục truy cập lưu trữ hoặc chờ giao tiếp.

Phải nói rõ đang đo đại lượng nào. Chẳng hạn, bộ nhớ phụ cực đại khác với tổng số byte được cấp phát trong suốt vòng đời chương trình; số phép so sánh cũng khác với thời gian thực tế nếu mỗi phép truy cập dữ liệu có chi phí khác nhau.

### Chi phí tăng thế nào khi đầu vào lớn lên?

Kích thước đầu vào thường được ký hiệu là `n`, nhưng `n` phải phản ánh lượng dữ liệu mà thuật toán xử lý. Với đồ thị, có thể cần cả số đỉnh `V` và số cạnh `E`; với ma trận, có thể cần số hàng và số cột; với số nguyên rất lớn, số bit biểu diễn có thể quan trọng hơn giá trị số học của nó.

Ta quan tâm đến **tốc độ tăng trưởng** của chi phí khi kích thước đầu vào tăng. Ký pháp tiệm cận như `O`, `Ω` và `Θ` giúp mô tả xu hướng này mà không phải gắn kết luận với một bộ xử lý hay một ngôn ngữ lập trình cụ thể.

Ví dụ, nếu số thao tác được mô tả bởi

\[
T(n) = 3n^2 + 5n + 7,
\]

thì khi `n` đủ lớn, thành phần bậc hai chi phối tốc độ tăng trưởng và `T(n) = Θ(n²)`. Điều đó không có nghĩa các thành phần còn lại luôn vô nghĩa: với đầu vào nhỏ, hằng số và chi phí cố định vẫn có thể ảnh hưởng đáng kể.

### Ta đang xét trường hợp đầu vào nào?

Chi phí có thể khác nhau giữa các đầu vào cùng kích thước. Vì vậy, cần xác định đang xét:

- **Trường hợp tốt nhất:** đầu vào thuận lợi nhất trong nhóm đang xét.
- **Trường hợp xấu nhất:** đầu vào khiến chi phí lớn nhất trong nhóm đó.
- **Trường hợp trung bình:** chi phí kỳ vọng theo một phân phối đầu vào đã xác định.
- **Trường hợp kỳ vọng của thuật toán ngẫu nhiên:** chi phí kỳ vọng theo các lựa chọn ngẫu nhiên của thuật toán, có thể xét thêm phân phối đầu vào.

Phân tích trung bình cần nêu giả định về phân phối; không có một “đầu vào trung bình” mặc định đúng cho mọi ứng dụng. Tương tự, chi phí kỳ vọng do thuật toán tung đồng xu không đồng nghĩa với chi phí trung bình trên mọi dữ liệu.

**Phân tích khấu hao** trả lời một câu hỏi khác: tổng chi phí của một chuỗi thao tác thay đổi ra sao, dù một thao tác riêng lẻ đôi khi rất tốn kém? Chẳng hạn, khi mảng động phải mở rộng dung lượng, một lần chèn có thể cần sao chép nhiều phần tử; nhưng nếu việc mở rộng diễn ra thưa, chi phí trung bình khấu hao cho mỗi lần chèn vẫn có thể là hằng số.

## 3. Mô hình tính toán và ký pháp tiệm cận

Muốn kết quả phân tích có ý nghĩa, cần công bố mô hình tính toán. Trong mô hình máy truy cập ngẫu nhiên (RAM) đơn giản, ta thường xem các phép toán cơ bản trên một từ máy có chi phí hằng số. Mô hình này hữu ích để so sánh cấu trúc thuật toán, nhưng không mô tả đầy đủ mọi khác biệt của cache, phân trang bộ nhớ, đĩa hoặc mạng.

Với dữ liệu số có độ dài tùy ý, một phép cộng hoặc so sánh có thể không còn tốn thời gian hằng số: chi phí phụ thuộc vào số bit. Với tập dữ liệu lớn hơn bộ nhớ chính, số lần đọc/ghi khối dữ liệu có thể là đại lượng quan trọng hơn số phép toán CPU. Với thuật toán song song, ngoài tổng công việc còn cần xét thời gian đường găng và chi phí phối hợp.

Ba ký pháp thường dùng là:

| Ký pháp | Ý nghĩa | Cách hiểu |
| --- | --- | --- |
| `O(g(n))` | Cận trên tiệm cận | Từ một kích thước đủ lớn, chi phí không tăng nhanh hơn một hằng số nhân với `g(n)`. |
| `Ω(g(n))` | Cận dưới tiệm cận | Từ một kích thước đủ lớn, chi phí ít nhất tăng theo một hằng số nhân với `g(n)`. |
| `Θ(g(n))` | Cận chặt tiệm cận | Chi phí vừa có cận trên vừa có cận dưới cùng bậc tăng trưởng `g(n)`. |

Ví dụ, `5n + 20` thuộc `Θ(n)`, còn `2n² + 4n + 1` thuộc `Θ(n²)`. Khi so sánh tốc độ tăng trưởng, các hạng bậc thấp hơn và hệ số hằng số được bỏ qua trong ký pháp tiệm cận. Điều đó giúp nhìn rõ xu hướng khi `n` lớn, nhưng không dự đoán chính xác thời gian chạy tại một kích thước cụ thể.

Một số lớp tăng trưởng thường gặp, theo thứ tự từ chậm đến nhanh, là `Θ(1)`, `Θ(log n)`, `Θ(n)`, `Θ(n log n)`, `Θ(n²)`, `Θ(n³)` và `Θ(2ⁿ)`. Thứ tự này giúp ước lượng khả năng mở rộng, nhưng không thay thế việc kiểm tra giới hạn đầu vào, hằng số thực tế và mô hình triển khai.

## 4. Ví dụ: tìm kiếm tuyến tính và tìm kiếm nhị phân

Xét bài toán tìm `x` trong một mảng có `n` phần tử.

**Tìm kiếm tuyến tính** lần lượt kiểm tra từng phần tử:

```text
linearSearch(A, x):
    for i from 0 to length(A) - 1:
        if A[i] == x:
            return i
    return -1
```

Nếu phần tử cần tìm ở vị trí đầu tiên, thuật toán chỉ cần một lần so sánh. Nếu phần tử ở cuối hoặc không xuất hiện, thuật toán có thể phải kiểm tra cả `n` phần tử. Do đó, thời gian tốt nhất là `Θ(1)`, thời gian xấu nhất là `Θ(n)`, và bộ nhớ phụ là `Θ(1)`.

**Tìm kiếm nhị phân** áp dụng khi mảng đã được sắp xếp. Mỗi lần so sánh, thuật toán loại bỏ khoảng một nửa đoạn tìm kiếm:

```text
binarySearch(A, x):
    left = 0
    right = length(A) - 1
    while left <= right:
        mid = floor((left + right) / 2)
        if A[mid] == x:
            return mid
        if A[mid] < x:
            left = mid + 1
        else:
            right = mid - 1
    return -1
```

Sau `k` lần thu hẹp, kích thước đoạn còn lại xấp xỉ `n / 2ᵏ`. Để đoạn này còn tối đa một phần tử, cần số bước tỷ lệ với `log₂ n`; vì vậy thời gian xấu nhất là `Θ(log n)`. Phiên bản lặp ở trên dùng `Θ(1)` bộ nhớ phụ.

| Tiêu chí | Tìm kiếm tuyến tính | Tìm kiếm nhị phân |
| --- | --- | --- |
| Điều kiện dữ liệu | Không cần sắp xếp | Mảng phải được sắp xếp theo cùng thứ tự so sánh |
| Thời gian xấu nhất cho một lần tìm | `Θ(n)` | `Θ(log n)` |
| Bộ nhớ phụ của phiên bản lặp | `Θ(1)` | `Θ(1)` |
| Khi phù hợp | Dữ liệu nhỏ, chưa sắp xếp hoặc chỉ tìm ít lần | Dữ liệu đã sắp xếp và có nhiều lần tìm kiếm |

Không thể chỉ nhìn vào `O(n)` và `O(log n)` rồi kết luận tìm kiếm nhị phân luôn là lựa chọn tốt hơn. Nếu phải sắp xếp mảng chỉ để thực hiện một lần tìm, chi phí sắp xếp có thể lớn hơn phần tiết kiệm được. Nếu dữ liệu thay đổi liên tục, chi phí duy trì thứ tự cũng cần được tính. Phân tích đúng phải xét toàn bộ công việc của tình huống sử dụng.

## 5. Các cách phân tích thường dùng

Phương pháp phù hợp phụ thuộc vào cấu trúc thuật toán:

- **Đếm thao tác trong vòng lặp:** xác định số lần lặp, số phép toán mỗi lần và cách các vòng lặp lồng nhau phụ thuộc vào `n`.
- **Lập hệ thức truy hồi:** mô tả chi phí của bài toán đệ quy theo chi phí của các bài toán con, rồi giải hoặc ước lượng hệ thức đó.
- **Phân tích khấu hao:** đánh giá tổng chi phí của một chuỗi thao tác để tìm chi phí trung bình trên mỗi thao tác trong chuỗi.
- **Phân tích xác suất:** mô hình hóa phân phối đầu vào hoặc lựa chọn ngẫu nhiên của thuật toán để tính chi phí kỳ vọng và xác suất xảy ra các trường hợp.
- **Phân tích cận dưới và độ khó:** tìm giới hạn mà mọi thuật toán trong một mô hình hoặc lớp bài toán phải chịu; từ đó hiểu khi nào một lời giải đã đạt mức tối ưu tiệm cận.
- **Phân tích song song và I/O:** xét công việc, đường găng, giao tiếp, đồng bộ và số lần đọc/ghi dữ liệu khi các chi phí này chi phối hệ thống.
- **Đo thực nghiệm:** chạy cài đặt với dữ liệu đại diện, đo thời gian và bộ nhớ, kiểm soát môi trường và so sánh kết quả với dự đoán lý thuyết.

Các cách này bổ sung cho nhau. Chứng minh và phân tích toán học giúp giải thích hành vi ở quy mô lớn; thực nghiệm giúp phát hiện chi phí triển khai, hằng số và đặc điểm phần cứng mà mô hình trừu tượng có thể bỏ qua.

## 6. Từ phân tích đến lựa chọn giải pháp

Khi so sánh hai thuật toán, hãy đặt chúng trong cùng một bài toán và cùng giả định đầu vào. Sau đó cân nhắc:

1. Cả hai có đáp ứng cùng đặc tả và xử lý được các trường hợp biên không?
2. Điều kiện đầu vào của mỗi thuật toán có được thỏa mãn trong ứng dụng không?
3. Chi phí thời gian, bộ nhớ, I/O và giao tiếp tăng thế nào theo quy mô dữ liệu?
4. Trường hợp xấu nhất có nằm trong giới hạn dịch vụ hay không; phân phối đầu vào thực tế có làm thay đổi kết luận không?
5. Chi phí chuẩn bị dữ liệu, cập nhật dữ liệu và vận hành có cần cộng vào tổng chi phí không?
6. Đo thực nghiệm có xác nhận xu hướng dự đoán và đáp ứng mục tiêu của hệ thống không?

Một quy trình phân tích có thể hình dung như sau:

```mermaid
flowchart TD
    A[Đặc tả bài toán và đầu vào] --> B[Đề xuất thuật toán]
    B --> C[Chứng minh tính đúng đắn]
    C --> D[Chọn mô hình và thước đo tài nguyên]
    D --> E[Phân tích các trường hợp và tốc độ tăng trưởng]
    E --> F[So sánh với ràng buộc ứng dụng]
    F --> G[Đo thực nghiệm và điều chỉnh]
```

Nếu kết quả đo khác xa dự đoán, hãy kiểm tra lại giả định về kích thước đầu vào, cách đếm thao tác, dữ liệu thử và môi trường chạy. Chênh lệch có thể đến từ cache, cấp phát bộ nhớ, truy cập đĩa, bộ lập lịch, tải hệ thống hoặc chi phí thư viện. Đo đạc tốt cần dùng dữ liệu đại diện, lặp lại phép đo và tránh kết luận từ một lần chạy đơn lẻ.

## 7. Những ngộ nhận cần tránh

- **“Big O là thời gian chạy chính xác.”** `O(g(n))` mô tả một cận tiệm cận; nó không cho biết số giây cụ thể.
- **“Thuật toán có độ phức tạp thấp hơn luôn chạy nhanh hơn.”** Với đầu vào nhỏ, hằng số, chi phí khởi tạo và đặc điểm dữ liệu có thể quyết định kết quả.
- **“Trường hợp trung bình tự nhiên là rõ ràng.”** Phải xác định phân phối đầu vào hoặc mô hình ngẫu nhiên trước khi tính kỳ vọng.
- **“Chạy thử thành công chứng minh thuật toán đúng.”** Kiểm thử cung cấp bằng chứng thực nghiệm và giúp tìm lỗi, nhưng không thay thế chứng minh cho toàn bộ miền đầu vào.
- **“Chỉ cần đếm phép tính CPU.”** Với hệ thống bị giới hạn bởi I/O, mạng, bộ nhớ hoặc đồng bộ, các chi phí đó có thể quan trọng hơn.

## 8. Danh sách kiểm tra khi phân tích một thuật toán

Trước khi kết luận, hãy chắc chắn rằng phần phân tích đã trả lời được các câu hỏi sau:

- Bài toán, miền đầu vào, đầu ra và các ràng buộc đã được mô tả rõ chưa?
- Kích thước đầu vào được đo bằng đại lượng nào?
- Thuật toán có đúng và luôn kết thúc với đầu vào hợp lệ không?
- Đang đếm thời gian, bộ nhớ, I/O, giao tiếp hay một tài nguyên cụ thể nào?
- Mô hình tính toán và các giả định đã được nêu chưa?
- Kết quả áp dụng cho trường hợp tốt nhất, xấu nhất, trung bình hay kỳ vọng nào?
- Ký pháp tiệm cận được dùng có đúng với lập luận và đại lượng đang đo không?
- Chi phí chuẩn bị dữ liệu và các thao tác lặp lại trong ứng dụng đã được tính chưa?
- Thực nghiệm có dùng dữ liệu đại diện và có thể lặp lại không?

Khi trả lời được các câu hỏi này, ta có cơ sở để đánh giá một thuật toán vượt ra ngoài việc “chạy được” trên ví dụ nhỏ. Những phần tiếp theo của học phần sẽ phát triển từng công cụ: phân tích vòng lặp và hệ thức truy hồi, ký pháp tiệm cận, phân tích khấu hao và xác suất, cận dưới và độ khó, thuật toán song song, chi phí I/O và đo hiệu năng thực nghiệm.
