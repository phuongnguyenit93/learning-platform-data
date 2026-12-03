# Vì sao cùng một kết quả có thể đạt được với chi phí rất khác nhau

Hai chương trình có thể nhận cùng dữ liệu, trả về cùng một kết quả và đều đúng, nhưng lượng thời gian, bộ nhớ hoặc hoạt động trao đổi dữ liệu mà chúng cần lại khác nhau rất xa. Khi dữ liệu chỉ có vài phần tử, khác biệt ấy thường khó nhận ra. Khi số phần tử tăng lên hàng triệu hoặc hàng tỷ, cách giải quyết ban đầu có thể trở nên quá chậm, chiếm quá nhiều bộ nhớ hoặc không còn đáp ứng được yêu cầu vận hành.

Đó là lý do cần phân tích thuật toán. Tính đúng đắn cho biết một thuật toán có giải quyết đúng bài toán hay không; phân tích chi phí cho biết nó cần bao nhiêu tài nguyên để làm việc đó và chi phí thay đổi thế nào khi đầu vào lớn dần. Hai câu hỏi này bổ sung cho nhau: một thuật toán nhanh nhưng sai không có giá trị, còn một thuật toán đúng nhưng vượt quá giới hạn tài nguyên cũng có thể không sử dụng được.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Nội dung còn kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Bài học mở đầu này giải thích vì sao cần nhìn vào chi phí khi so sánh những thuật toán cùng tạo ra một kết quả.

## 1. Kết quả giống nhau không có nghĩa là chi phí giống nhau

Thuật toán là một quy trình hữu hạn, xác định cách biến đầu vào thành đầu ra để giải quyết một bài toán. Với cùng một bài toán, có thể tồn tại nhiều thuật toán khác nhau. Chúng có thể khác nhau ở:

- Số phép so sánh, phép tính hoặc lần truy cập dữ liệu.
- Lượng bộ nhớ cần dùng trong khi chạy.
- Số lần đọc và ghi dữ liệu giữa các tầng lưu trữ.
- Khả năng thực hiện đồng thời và chi phí đồng bộ giữa các tác vụ.
- Điều kiện đầu vào mà thuật toán yêu cầu, chẳng hạn dữ liệu phải được sắp xếp trước.

Vì vậy, so sánh thuật toán cần bắt đầu bằng việc xác định chính xác bài toán và điều kiện của nó. Hai lời giải chỉ có thể được xem là tương đương khi chúng phải đáp ứng cùng yêu cầu về đầu ra, trường hợp biên và các ràng buộc. Nếu một lời giải giả định dữ liệu đã được sắp xếp còn lời giải kia chấp nhận dữ liệu bất kỳ, chi phí chuẩn bị dữ liệu cũng phải được tính đến.

Hãy xét bài toán kiểm tra xem một giá trị `x` có xuất hiện trong danh sách `A` hay không. Cả hai thuật toán sau đều có thể trả về `True` hoặc `False`, nhưng chúng khai thác cấu trúc dữ liệu theo những cách khác nhau.

## 2. Ví dụ: tìm kiếm tuyến tính và tìm kiếm nhị phân

### Tìm kiếm tuyến tính

Tìm kiếm tuyến tính kiểm tra lần lượt từng phần tử cho đến khi tìm thấy `x` hoặc đã đi hết danh sách.

```python
def linear_contains(A, x):
    for value in A:
        if value == x:
            return True
    return False
```

Nếu phần tử cần tìm nằm ở đầu danh sách, thuật toán chỉ cần một phép so sánh. Nếu nó nằm ở cuối danh sách hoặc không xuất hiện, thuật toán có thể phải kiểm tra cả `n` phần tử, trong đó `n` là số phần tử của danh sách. Do đó, số phép so sánh tăng tuyến tính theo kích thước đầu vào. Thuật toán dùng thêm một lượng bộ nhớ cố định, không phụ thuộc vào `n`.

### Tìm kiếm nhị phân

Nếu danh sách đã được sắp xếp theo thứ tự tăng dần, ta có thể dùng tìm kiếm nhị phân. Thay vì kiểm tra lần lượt, thuật toán so sánh `x` với phần tử ở giữa khoảng đang xét rồi loại bỏ một nửa khoảng không thể chứa kết quả.

```python
def binary_contains(A, x):
    left, right = 0, len(A) - 1

    while left <= right:
        mid = (left + right) // 2
        if A[mid] == x:
            return True
        if A[mid] < x:
            left = mid + 1
        else:
            right = mid - 1

    return False
```

Mỗi lần lặp, khoảng tìm kiếm còn lại có kích thước xấp xỉ một nửa trước đó. Sau khoảng `log₂(n)` lần chia đôi, khoảng tìm kiếm chỉ còn tối đa một phần tử. Vì thế, số phép so sánh tăng theo logarit của `n`. Phiên bản lặp ở trên cũng chỉ dùng một lượng bộ nhớ phụ cố định.

| Tiêu chí | Tìm kiếm tuyến tính | Tìm kiếm nhị phân |
|---|---|---|
| Điều kiện dữ liệu | Không cần sắp xếp | Phải được sắp xếp theo cùng thứ tự so sánh |
| Số phép so sánh trong trường hợp xấu nhất | Tối đa `n` | Tỷ lệ với `log₂(n)` |
| Thời gian tiệm cận | `O(n)` | `O(log n)` |
| Bộ nhớ phụ của phiên bản lặp | `O(1)` | `O(1)` |

Với một triệu phần tử, tìm kiếm tuyến tính có thể cần đến một triệu phép so sánh trong trường hợp xấu nhất, trong khi tìm kiếm nhị phân chỉ cần khoảng hai mươi bước chia đôi. Cả hai vẫn giải quyết cùng câu hỏi kiểm tra sự tồn tại của `x`.

Tuy nhiên, tìm kiếm nhị phân có điều kiện quan trọng: dữ liệu phải được sắp xếp. Nếu danh sách ban đầu chưa được sắp xếp và chỉ cần thực hiện một lần tìm kiếm, chi phí sắp xếp có thể lớn hơn phần tiết kiệm được. Nếu dữ liệu đã có thứ tự, hoặc cần thực hiện nhiều truy vấn trên cùng một danh sách, chi phí chuẩn bị có thể được chia sẻ cho nhiều lần tìm kiếm.

Giả sử cần tìm `q` giá trị trên cùng một danh sách có `n` phần tử. Nếu quét tuyến tính cho mỗi truy vấn, tổng số phép kiểm tra trong trường hợp xấu nhất tỷ lệ với `q × n`. Nếu phải sắp xếp trước rồi tìm kiếm nhị phân, tổng chi phí có dạng `O(n log n + q log n)`. Biểu thức này giúp đặt chi phí chuẩn bị cạnh chi phí truy vấn, thay vì chỉ nhìn vào tốc độ của một thao tác riêng lẻ.

## 3. Kích thước đầu vào và cách đếm chi phí

Muốn biết chi phí thay đổi ra sao, trước hết cần xác định kích thước đầu vào. Với danh sách, kích thước thường là số phần tử `n`. Với đồ thị, có thể cần xét cả số đỉnh `V` và số cạnh `E`. Với dữ liệu số rất lớn, số bit dùng để biểu diễn giá trị cũng có thể quan trọng.

Phân tích thuật toán thường chọn một mô hình chi phí đơn giản, chẳng hạn đếm số phép so sánh hoặc số phép toán cơ bản. Ta quan tâm đến cách số phép toán tăng theo kích thước đầu vào hơn là gắn ngay mỗi phép toán với một số mili giây cụ thể. Cách làm này giúp so sánh thuật toán mà không phụ thuộc hoàn toàn vào một máy tính, ngôn ngữ lập trình hoặc môi trường chạy cụ thể.

Mô hình vẫn cần phù hợp với bài toán. Nếu dữ liệu nằm trên đĩa hoặc được truyền qua mạng, số lần đọc, ghi hay truyền khối dữ liệu có thể quan trọng hơn số phép cộng. Nếu chương trình xử lý nhiều tác vụ đồng thời, thời gian chờ, đồng bộ và giao tiếp giữa các tác vụ cũng cần được tính đến. Một phép toán được xem là đơn vị cơ bản trong mô hình này không nhất thiết có cùng thời gian thực hiện trong mọi hệ thống.

## 4. Trường hợp tốt, trung bình và xấu nhất

Với cùng một thuật toán, số thao tác có thể thay đổi theo cách dữ liệu được sắp xếp hoặc theo vị trí của kết quả. Phân tích thường phân biệt ba góc nhìn:

- **Trường hợp tốt nhất**: lượng công việc ít nhất mà thuật toán cần thực hiện với đầu vào có kích thước đang xét.
- **Trường hợp xấu nhất**: lượng công việc lớn nhất mà thuật toán có thể cần thực hiện với đầu vào có kích thước đó.
- **Trường hợp trung bình**: lượng công việc kỳ vọng theo một phân phối đầu vào đã xác định.

Trong tìm kiếm tuyến tính, nếu `x` nằm ở phần tử đầu tiên thì chỉ cần một phép so sánh; nếu `x` nằm cuối danh sách hoặc không có trong danh sách thì có thể cần `n` phép so sánh. Nếu giả sử `x` chắc chắn có trong danh sách và mọi vị trí đều có xác suất như nhau, số phép so sánh trung bình là `(n + 1) / 2`. Thay đổi giả định về phân phối đầu vào có thể làm thay đổi kết quả phân tích trung bình.

Ba góc nhìn này trả lời những câu hỏi khác nhau. Trường hợp xấu nhất hữu ích khi cần giới hạn chi phí tối đa; trường hợp trung bình hữu ích khi có mô hình đáng tin cậy về dữ liệu thường gặp; trường hợp tốt nhất cho biết một giới hạn thuận lợi nhưng hiếm khi đủ để dự đoán hiệu năng thực tế. Khi đọc một kết quả phân tích, cần kiểm tra nó đang mô tả trường hợp nào và dựa trên giả định gì.

## 5. Vì sao dùng ký pháp tiệm cận?

Khi kích thước đầu vào tăng, điều quan trọng thường là tốc độ tăng của chi phí. Ký pháp tiệm cận mô tả xu hướng này bằng cách tập trung vào các thành phần tăng nhanh nhất và bỏ qua những yếu tố không chi phối hành vi khi `n` đủ lớn.

- `O(f(n))` mô tả một cận trên tiệm cận: từ một kích thước đủ lớn, chi phí không tăng nhanh hơn một hằng số nhân với `f(n)`.
- `Ω(f(n))` mô tả một cận dưới tiệm cận: từ một kích thước đủ lớn, chi phí ít nhất ở mức một hằng số nhân với `f(n)`.
- `Θ(f(n))` mô tả cận chặt khi cả cận trên và cận dưới đều cùng bậc tăng trưởng `f(n)`.

Một số lớp tăng trưởng thường gặp:

| Lớp | Ý nghĩa trực quan | Ví dụ điển hình |
|---|---|---|
| `O(1)` | Không tăng theo kích thước đầu vào | Truy cập một phần tử mảng theo chỉ số trong mô hình truy cập ngẫu nhiên |
| `O(log n)` | Tăng chậm khi kích thước tăng theo cấp số nhân | Tìm kiếm nhị phân |
| `O(n)` | Tăng tỷ lệ với số phần tử | Duyệt một danh sách |
| `O(n log n)` | Thường gặp ở thuật toán sắp xếp hiệu quả dựa trên so sánh | Merge sort, heapsort |
| `O(n²)` | Tăng theo bình phương kích thước | Hai vòng lặp lồng nhau cùng duyệt `n` phần tử |
| `O(2ⁿ)` | Tăng theo hàm mũ; nhanh chóng trở nên rất lớn | Duyệt mọi tập con của `n` phần tử |

Chẳng hạn, khi `n` tăng từ một nghìn lên một triệu, một thuật toán tuyến tính tăng số thao tác theo khoảng một nghìn lần. Một thuật toán bậc hai tăng theo khoảng một triệu lần. Một thuật toán logarit chỉ tăng thêm khoảng mười lần số bước vì `log₂(1.000)` xấp xỉ 10 và `log₂(1.000.000)` xấp xỉ 20.

Ký pháp `O` không tự động có nghĩa là “trường hợp xấu nhất”; nó biểu thị một loại cận. Ta có thể nói về cận `O` của thời gian trung bình hoặc cận `O` của thời gian xấu nhất, miễn là nêu rõ đại lượng đang được phân tích. Tương tự, ký pháp tiệm cận không cho biết trực tiếp thời gian chạy tuyệt đối. Hằng số ẩn, chi phí khởi tạo, trình biên dịch, bộ nhớ đệm và đặc điểm phần cứng vẫn có thể ảnh hưởng đáng kể ở kích thước đầu vào thực tế.

## 6. Thời gian không phải tài nguyên duy nhất

Hai thuật toán có cùng bậc thời gian vẫn có thể khác nhau về bộ nhớ. Merge sort thường cần thêm bộ nhớ tỷ lệ với `n` để trộn các dãy đã sắp xếp. Heapsort có thể sắp xếp tại chỗ với lượng bộ nhớ phụ cố định. Nếu bộ nhớ bị giới hạn, khác biệt này có thể quyết định thuật toán nào phù hợp.

Ngoài thời gian và bộ nhớ, một số bài toán cần quan tâm đến chi phí I/O, tức số lần đọc và ghi dữ liệu giữa các tầng lưu trữ. Đọc tuần tự một khối lớn thường có đặc điểm chi phí khác với việc truy cập ngẫu nhiên nhiều vị trí trên đĩa. Với thuật toán song song, cần xem xét số công việc tổng cộng, thời gian thực hiện trên nhiều bộ xử lý, chi phí chia việc, giao tiếp và đồng bộ. Tăng số bộ xử lý không bảo đảm thời gian luôn giảm tương ứng.

Việc chọn thuật toán vì thế là một quyết định theo ràng buộc. Một giải pháp dùng ít thời gian hơn nhưng cần quá nhiều bộ nhớ có thể không phù hợp với thiết bị giới hạn tài nguyên. Một giải pháp có ít phép tính hơn nhưng tạo ra nhiều lần truy cập dữ liệu ngẫu nhiên có thể chậm trong môi trường lưu trữ cụ thể. Cần xác định tài nguyên nào đang giới hạn hệ thống trước khi kết luận giải pháp nào tốt hơn.

## 7. Phân tích lý thuyết và đo thực nghiệm bổ sung cho nhau

Phân tích lý thuyết giúp dự đoán xu hướng khi kích thước đầu vào thay đổi và giải thích vì sao thuật toán có thể mở rộng tốt hoặc kém. Đo thực nghiệm cho biết chương trình thực tế chạy ra sao trong một môi trường cụ thể. Hai cách tiếp cận trả lời hai câu hỏi khác nhau và nên được dùng cùng nhau.

Khi đo, cần dùng các bộ dữ liệu đại diện, thử nhiều kích thước đầu vào, lặp lại phép đo và giữ điều kiện so sánh nhất quán. Cần ghi rõ việc đo có bao gồm đọc dữ liệu, khởi tạo cấu trúc, sắp xếp trước hay ghi kết quả hay không. Một phép đo đơn lẻ trên một đầu vào nhỏ có thể che khuất xu hướng tăng trưởng hoặc bị ảnh hưởng bởi nhiễu của môi trường chạy.

Nếu kết quả thực nghiệm khác với dự đoán, đó là tín hiệu cần kiểm tra mô hình chi phí và cách triển khai. Có thể thuật toán có hằng số lớn, truy cập bộ nhớ kém, chịu chi phí I/O, hoặc dữ liệu thử nghiệm chưa đại diện. Ngược lại, một phép đo nhanh trên bộ dữ liệu nhỏ không chứng minh thuật toán sẽ tiếp tục nhanh khi dữ liệu lớn hơn.

## 8. Cách đánh giá hai lời giải cho cùng một bài toán

Khi so sánh hai thuật toán, có thể lần lượt đặt ra các câu hỏi sau:

1. **Chúng có giải cùng một bài toán không?** Kiểm tra đầu ra, trường hợp biên và các điều kiện đầu vào.
2. **Kích thước đầu vào được đo bằng gì?** Xác định `n`, số đỉnh và cạnh, số truy vấn, hoặc độ dài biểu diễn dữ liệu tùy bài toán.
3. **Chi phí nào cần quan tâm?** Chọn thời gian, bộ nhớ, I/O, giao tiếp hoặc một tổ hợp các tài nguyên.
4. **Chi phí thay đổi theo đầu vào ra sao?** Đếm thao tác, phân tích vòng lặp hoặc hệ thức truy hồi, rồi dùng ký pháp tiệm cận khi phù hợp.
5. **Giả định nào ảnh hưởng đến kết quả?** Làm rõ trường hợp tốt, trung bình hay xấu nhất, phân phối xác suất và chi phí tiền xử lý.
6. **Kết quả có phù hợp với môi trường sử dụng không?** Đối chiếu phân tích với đo thực nghiệm trên dữ liệu và phần cứng đại diện.

Các câu hỏi này cũng dẫn tới những chủ đề tiếp theo của phân tích thuật toán. Vòng lặp và hệ thức truy hồi giúp đếm công việc; phân tích khấu hao đánh giá chi phí trung bình trên một chuỗi thao tác; xác suất hỗ trợ phân tích dữ liệu ngẫu nhiên; cận dưới cho biết giới hạn mà mọi thuật toán trong một mô hình phải đối mặt; lý thuyết độ khó phân loại những bài toán có mức độ thách thức khác nhau. Phân tích song song và chi phí I/O mở rộng cách nhìn từ số phép tính sang cách thuật toán sử dụng toàn bộ hệ thống.

Khi gặp hai chương trình cùng trả về một kết quả, hãy hỏi chúng cần bao nhiêu tài nguyên, với loại đầu vào nào và dưới những giả định nào. Câu trả lời cho những câu hỏi đó mới cho phép đánh giá liệu một lời giải có phù hợp khi quy mô dữ liệu và yêu cầu vận hành thay đổi hay không.
