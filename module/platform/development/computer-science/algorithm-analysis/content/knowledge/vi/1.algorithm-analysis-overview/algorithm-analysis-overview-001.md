# Phân tích thuật toán là gì và những câu hỏi cần trả lời

Phân tích thuật toán là quá trình xác định một thuật toán có giải đúng bài toán hay không, cần bao nhiêu tài nguyên để chạy và các chi phí đó thay đổi thế nào khi đầu vào lớn dần. Đây là nền tảng để đánh giá một giải pháp trước khi triển khai, lựa chọn giữa nhiều cách giải và dự đoán khả năng mở rộng của hệ thống.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module này nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Phạm vi còn bao gồm cận dưới, độ khó của bài toán, thuật toán song song, chi phí vào/ra (I/O) và đo thực nghiệm. Vì vậy, phân tích thuật toán không chỉ là đếm số vòng lặp: ta cần chọn mô hình phù hợp, nêu rõ giả định và xem xét cả hành vi lý thuyết lẫn kết quả khi chạy thật.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích phân tích thuật toán là gì và phân biệt tính đúng đắn với hiệu quả.
- Xác định kích thước đầu vào, mô hình tính toán và loại trường hợp đang phân tích.
- Đọc và sử dụng \(O\), \(\Omega\), \(\Theta\) để mô tả tốc độ tăng của chi phí.
- Ước lượng thời gian và bộ nhớ từ vòng lặp, đệ quy và các thao tác trên cấu trúc dữ liệu.
- Nhận biết khi nào cần phân tích khấu hao, xác suất, cận dưới, song song hoặc I/O.
- Thiết kế phép đo thực nghiệm có thể so sánh và giải thích được.

## 1. Phân tích thuật toán cần trả lời những câu hỏi nào?

Khi xem xét một thuật toán, hãy đặt các câu hỏi theo thứ tự sau:

1. **Bài toán và hợp đồng đầu vào là gì?** Dữ liệu nào được phép xuất hiện? Đầu ra cần thỏa mãn điều kiện nào? Có giả định như mảng đã sắp xếp, đồ thị liên thông hoặc giá trị không âm không?
2. **Thuật toán có luôn cho kết quả đúng không?** Kết quả có thỏa mãn đặc tả với mọi đầu vào hợp lệ không? Thuật toán có kết thúc không?
3. **Đầu vào lớn đến đâu?** Ta đo kích thước bằng số phần tử, số ký tự, số đỉnh và cạnh, hay số bit để biểu diễn một số nguyên?
4. **Tài nguyên tăng ra sao?** Thời gian chạy, bộ nhớ phụ, số lần truy cập dữ liệu hoặc số lần truyền khối dữ liệu tăng theo kích thước đầu vào thế nào?
5. **Đang xét trường hợp nào?** Đầu vào thuận lợi nhất, bất lợi nhất, trung bình theo một phân phối, hay kỳ vọng theo các lựa chọn ngẫu nhiên của thuật toán?
6. **Có giới hạn lý thuyết nào không?** Một thuật toán tốt nhất có thể đạt đến mức nào trong mô hình đang xét? Có cận dưới chứng minh rằng không thể làm tốt hơn không?
7. **Kết quả có phù hợp với môi trường thực tế không?** Hệ thống có đủ RAM không? Dữ liệu có nằm trong bộ nhớ chính không? Có thể tận dụng nhiều bộ xử lý không? Phép đo có xác nhận xu hướng dự đoán không?

Không phải bài toán nào cũng cần trả lời sâu cả bảy câu hỏi. Tuy nhiên, nêu được câu hỏi liên quan và giả định đằng sau câu trả lời giúp tránh so sánh các kết quả không cùng điều kiện.

## 2. Xác định bài toán và kích thước đầu vào

Phân tích chỉ có ý nghĩa khi ta biết chính xác thuật toán nhận gì và phải tạo ra gì. Một mô tả bài toán nên nêu:

- **Miền đầu vào:** những giá trị hoặc cấu trúc dữ liệu được chấp nhận.
- **Đầu ra:** kết quả cần trả về hoặc trạng thái cần tạo ra.
- **Điều kiện hợp lệ:** các tiền điều kiện mà thuật toán được quyền giả định.
- **Kích thước đầu vào:** đại lượng biểu diễn lượng thông tin mà thuật toán phải xử lý.

Ký hiệu \(n\) thường dùng cho kích thước đầu vào, nhưng không phải lúc nào \(n\) cũng là một con số duy nhất:

| Loại đầu vào | Kích thước thường dùng |
| --- | --- |
| Mảng hoặc danh sách | Số phần tử \(n\) |
| Chuỗi | Số ký tự hoặc số byte |
| Đồ thị | Số đỉnh \(V\) và số cạnh \(E\) |
| Ma trận | Số hàng \(r\) và số cột \(c\) |
| Số nguyên rất lớn | Số bit cần để biểu diễn số đó |
| Tập truy vấn trên dữ liệu | Kích thước dữ liệu \(n\) và số truy vấn \(q\) |

Việc chọn kích thước sai có thể làm kết luận sai. Ví dụ, một số nguyên có giá trị rất lớn không nhất thiết là đầu vào có kích thước tương ứng với giá trị của nó. Nếu thuật toán thực hiện phép toán trên biểu diễn nhị phân, số bit \(b\) mới là đại lượng phản ánh độ dài dữ liệu. Một thuật toán lặp từ 1 đến giá trị \(x\) có thể tốn \(O(x)\) bước, trong khi \(x\) được biểu diễn chỉ bằng khoảng \(\log_2 x\) bit.

Với đồ thị, chỉ dùng \(V\) có thể che mất ảnh hưởng của số cạnh. Một thuật toán duyệt mọi cạnh thường có chi phí liên quan đến \(V+E\), còn một thuật toán trên ma trận kề có thể xét đến \(V^2\) vị trí. Hãy giữ nhiều tham số nếu chúng độc lập và ảnh hưởng đáng kể đến chi phí.

## 3. Tính đúng đắn: thuật toán có giải đúng bài toán không?

Tính đúng đắn là yêu cầu đầu tiên. Một chương trình chạy rất nhanh nhưng trả về kết quả sai vẫn không phải là lời giải hợp lệ.

Ta thường mô tả hợp đồng của thuật toán bằng:

- **Tiền điều kiện (precondition):** điều phải đúng trước khi thuật toán bắt đầu.
- **Hậu điều kiện (postcondition):** điều phải đúng khi thuật toán kết thúc.

Chứng minh tính đúng đắn cần chỉ ra rằng với mọi đầu vào thỏa tiền điều kiện, thuật toán kết thúc và kết quả thỏa hậu điều kiện. Có thể tách thành hai phần:

- **Tính đúng từng phần:** nếu thuật toán kết thúc thì kết quả thỏa đặc tả.
- **Tính kết thúc:** thuật toán thực sự dừng sau hữu hạn bước.

Khi kết hợp hai phần, ta có tính đúng đắn toàn phần.

### Bất biến vòng lặp

Bất biến vòng lặp là một mệnh đề luôn đúng tại một điểm xác định trong mỗi lần lặp. Cách chứng minh phổ biến gồm ba bước:

1. **Khởi tạo:** bất biến đúng trước lần lặp đầu tiên.
2. **Duy trì:** nếu bất biến đúng trước một lần lặp và thân vòng lặp chạy, nó vẫn đúng ở lần tiếp theo.
3. **Kết thúc:** khi vòng lặp dừng, bất biến cùng điều kiện dừng suy ra hậu điều kiện.

Ví dụ, tìm vị trí của giá trị \(x\) trong mảng \(A\) có \(n\) phần tử:

~~~text
LINEAR-SEARCH(A, x):
    for i = 0 to n - 1:
        if A[i] == x:
            return i
    return -1
~~~

Ở đầu lần lặp có chỉ số \(i\), bất biến là: **không vị trí nào trong đoạn từ 0 đến \(i-1\) chứa \(x\)**. Bất biến đúng ban đầu vì đoạn này rỗng. Nếu \(A[i]\) khác \(x\), việc chuyển sang \(i+1\) vẫn giữ bất biến. Nếu tìm thấy \(x\), thuật toán trả về đúng một vị trí chứa giá trị đó. Nếu vòng lặp kết thúc mà không trả về, mọi phần tử đã được kiểm tra và đều khác \(x\), nên trả về \(-1\) là đúng.

Vòng lặp cũng kết thúc vì chỉ số \(i\) tăng một đơn vị và bị chặn bởi \(n-1\). Ví dụ này cho thấy chứng minh đúng đắn thường cần hiểu ý nghĩa của từng biến và điều kiện dừng, không chỉ nhìn vào kết quả chạy thử.

Với thuật toán đệ quy, ta thường dùng quy nạp theo kích thước bài toán: chứng minh trường hợp cơ sở đúng, sau đó giả sử lời gọi với kích thước nhỏ hơn đúng và chứng minh lời gọi hiện tại tạo ra kết quả đúng. Đồng thời phải chứng minh mỗi nhánh đệ quy tiến gần đến trường hợp cơ sở để bảo đảm kết thúc.

## 4. Hiệu quả: đo thời gian và bộ nhớ như thế nào?

Trong mô hình phân tích cơ bản, ta đếm số thao tác nguyên thủy như phép so sánh, phép gán, phép cộng hoặc truy cập phần tử. Mỗi thao tác được giả định có chi phí hằng số. Đây là mô hình trừu tượng giúp so sánh cách giải mà không phụ thuộc trực tiếp vào tốc độ của một máy cụ thể.

Gọi \(T(n)\) là thời gian tính toán theo kích thước đầu vào \(n\). Gọi \(S(n)\) là lượng bộ nhớ cần dùng. Hai hàm này mô tả hai loại tài nguyên khác nhau:

- **Thời gian:** số bước hoặc tổng chi phí thao tác mà thuật toán thực hiện.
- **Bộ nhớ:** lượng không gian cần thiết trong quá trình chạy, thường quan tâm đến bộ nhớ phụ ngoài dữ liệu đầu vào.

Chi phí thực tế còn phụ thuộc vào bộ xử lý, trình biên dịch, hệ điều hành, cấu trúc dữ liệu, cache, phân bổ bộ nhớ và đặc điểm dữ liệu. Mô hình đếm thao tác không dự đoán chính xác số mili giây, nhưng giúp hiểu xu hướng khi quy mô tăng.

### Trường hợp tốt nhất, xấu nhất và trung bình

Với cùng một kích thước \(n\), các đầu vào khác nhau có thể khiến thuật toán thực hiện số bước khác nhau:

- **Tốt nhất (best case):** chi phí nhỏ nhất trong các đầu vào hợp lệ có kích thước \(n\).
- **Xấu nhất (worst case):** chi phí lớn nhất trong các đầu vào hợp lệ có kích thước \(n\).
- **Trung bình (average case):** chi phí kỳ vọng hoặc trung bình theo một phân phối đầu vào đã xác định.

Với tìm kiếm tuyến tính, trường hợp tốt nhất là phần tử cần tìm nằm ngay đầu mảng, nên chỉ cần một lần so sánh. Trường hợp xấu nhất là phần tử ở cuối hoặc không tồn tại, nên cần kiểm tra đến \(n\) phần tử. Vì thế, thời gian tốt nhất là \(\Theta(1)\), còn thời gian xấu nhất là \(\Theta(n)\).

Không thể nói thời gian trung bình một cách chặt chẽ nếu chưa nêu phân phối đầu vào. Nếu mỗi vị trí có khả năng xuất hiện như nhau và chắc chắn tìm thấy phần tử, số phép so sánh trung bình của tìm kiếm tuyến tính là \((n+1)/2\), thuộc \(\Theta(n)\). Nếu dữ liệu có phân phối khác, kết quả trung bình có thể khác.

## 5. Ký pháp tiệm cận mô tả tốc độ tăng

Khi \(n\) lớn, ta thường quan tâm đến tốc độ tăng của hàm chi phí hơn là từng hằng số cụ thể. Ký pháp tiệm cận cho phép so sánh các thuật toán ở quy mô lớn.

- \(O(g(n))\) là **cận trên tiệm cận**: tồn tại hằng số \(c>0\) và \(n_0\) sao cho \(f(n) \leq c g(n)\) với mọi \(n \geq n_0\).
- \(\Omega(g(n))\) là **cận dưới tiệm cận**: tồn tại \(c>0\) và \(n_0\) sao cho \(f(n) \geq c g(n)\) với mọi \(n \geq n_0\).
- \(\Theta(g(n))\) là **cận chặt tiệm cận**: hàm vừa thuộc \(O(g(n))\), vừa thuộc \(\Omega(g(n))\).

Ví dụ:

\[
f(n) = 3n^2 + 10n + 7 = \Theta(n^2)
\]

Khi \(n\) đủ lớn, thành phần \(n^2\) chi phối tốc độ tăng. Hệ số 3 và các thành phần bậc thấp hơn không làm thay đổi lớp tiệm cận. Điều đó không có nghĩa chúng không ảnh hưởng đến thời gian chạy trên dữ liệu nhỏ; chúng chỉ không chi phối tốc độ tăng khi quy mô tiến tới rất lớn.

Một số lớp thường gặp, xếp theo tốc độ tăng từ chậm đến nhanh:

| Lớp | Ví dụ thường gặp | Ý nghĩa trực quan |
| --- | --- | --- |
| \(\Theta(1)\) | Truy cập phần tử mảng theo chỉ số | Chi phí gần như không đổi theo \(n\) |
| \(\Theta(\log n)\) | Tìm kiếm nhị phân | Mỗi bước giảm mạnh miền tìm kiếm |
| \(\Theta(n)\) | Duyệt một mảng | Mỗi phần tử được xử lý số lần hằng |
| \(\Theta(n\log n)\) | Merge sort | Chia bài toán thành nhiều mức, mỗi mức xử lý tổng cộng tuyến tính |
| \(\Theta(n^2)\) | So sánh mọi cặp phần tử | Số cặp tăng theo bình phương |
| \(\Theta(2^n)\) | Duyệt mọi tập con | Số khả năng tăng theo hàm mũ |
| \(\Theta(n!)\) | Duyệt mọi hoán vị | Số thứ tự có thể tăng cực nhanh |

**Big-O không đồng nghĩa với trường hợp xấu nhất.** \(O\) chỉ nói về một cận trên. Ta có thể mô tả thời gian trung bình bằng \(O(n)\), hoặc thời gian xấu nhất bằng \(\Theta(n^2)\), tùy hàm chi phí đang xét. Khi viết kết luận, hãy nêu rõ trường hợp và tài nguyên: chẳng hạn “thời gian xấu nhất là \(\Theta(n\log n)\)” rõ ràng hơn chỉ ghi “thuật toán là \(O(n\log n)\)”.

## 6. Phân tích vòng lặp

Với các thuật toán lặp, hãy xác định số lần thân vòng lặp chạy và chi phí mỗi lần. Nếu thân vòng lặp có chi phí hằng số, tổng thời gian thường tỷ lệ với số lần lặp.

### Một vòng lặp tuyến tính

~~~text
for i = 0 to n - 1:
    process(A[i])
~~~

Thân vòng lặp chạy \(n\) lần, mỗi lần tốn \(O(1)\), nên tổng thời gian là \(\Theta(n)\).

### Hai vòng lặp lồng nhau

~~~text
for i = 1 to n:
    for j = 1 to n:
        process(i, j)
~~~

Mỗi lần của vòng ngoài chạy \(n\) lần ở vòng trong. Tổng số lần gọi process là \(n \times n = n^2\), nên thời gian là \(\Theta(n^2)\).

Nếu giới hạn vòng trong phụ thuộc vào \(i\):

~~~text
for i = 1 to n:
    for j = 1 to i:
        process(i, j)
~~~

Số lần thực hiện là:

\[
1 + 2 + \cdots + n = \frac{n(n+1)}{2} = \Theta(n^2)
\]

Hai vòng lặp lồng nhau không tự động có nghĩa là \(\Theta(n^2)\). Cần tính cận của từng vòng và cách giới hạn của chúng phụ thuộc lẫn nhau.

### Vòng lặp tăng theo cấp số nhân

~~~text
i = 1
while i < n:
    process(i)
    i = 2 * i
~~~

Sau \(k\) lần, \(i=2^k\). Vòng lặp dừng khi \(2^k \geq n\), do đó \(k\) xấp xỉ \(\log_2 n\). Thời gian là \(\Theta(\log n)\).

### Các vòng lặp nối tiếp

Nếu một đoạn chạy \(\Theta(n)\) và đoạn tiếp theo chạy \(\Theta(n^2)\), tổng chi phí là:

\[
\Theta(n) + \Theta(n^2) = \Theta(n^2)
\]

Với các đoạn nối tiếp, ta cộng chi phí. Với các vòng lặp lồng nhau, ta xét số tổ hợp lần lặp. Với vòng lặp có điều kiện phức tạp, hãy viết tổng số lần thực hiện thành một tổng hoặc bất đẳng thức thay vì đoán lớp độ phức tạp từ hình dạng mã nguồn.

## 7. Phân tích thuật toán đệ quy bằng hệ thức truy hồi

Một thuật toán đệ quy giải bài toán kích thước \(n\) bằng cách giải một hoặc nhiều bài toán con. Chi phí thường được mô tả bằng hệ thức truy hồi:

\[
T(n) = \text{chi phí các lời gọi con} + \text{chi phí ngoài lời gọi con}
\]

Một số ví dụ:

| Hệ thức | Kết quả tiệm cận | Cách hiểu |
| --- | --- | --- |
| \(T(n)=T(n/2)+\Theta(1)\) | \(\Theta(\log n)\) | Mỗi mức giảm một nửa kích thước |
| \(T(n)=2T(n/2)+\Theta(n)\) | \(\Theta(n\log n)\) | Có hai bài toán con bằng nửa kích thước và tổng việc ngoài đệ quy là tuyến tính |
| \(T(n)=T(n-1)+\Theta(n)\) | \(\Theta(n^2)\) | Mỗi bước giảm một đơn vị nhưng phải làm lượng việc tuyến tính |

Với dạng chia để trị phổ biến:

\[
T(n)=aT(n/b)+f(n)
\]

trong đó \(a\) là số bài toán con, mỗi bài toán con có kích thước khoảng \(n/b\), còn \(f(n)\) là chi phí chia, kết hợp và xử lý ngoài các lời gọi con. Định lý Master cung cấp cách giải nhanh cho nhiều trường hợp chuẩn. Đặt \(d=\log_b a\):

- Nếu \(f(n)\) tăng chậm hơn \(n^d\) theo một bậc đa thức, thì \(T(n)=\Theta(n^d)\).
- Nếu \(f(n)=\Theta(n^d\log^k n)\) với \(k\geq 0\), thì \(T(n)=\Theta(n^d\log^{k+1}n)\).
- Nếu \(f(n)\) tăng nhanh hơn \(n^d\) theo một bậc đa thức và thỏa điều kiện đều đặn thích hợp, thì \(T(n)=\Theta(f(n))\).

Đây là các trường hợp chuẩn, không phải quy tắc áp dụng máy móc cho mọi hệ thức. Nếu kích thước bài toán con không bằng nhau, số nhánh thay đổi hoặc chi phí không thỏa điều kiện của định lý, cần dùng cây đệ quy, phép thế hoặc phương pháp khác.

Ngoài thời gian, đệ quy còn dùng ngăn xếp lời gọi. Một thuật toán có thời gian \(\Theta(n)\) nhưng độ sâu đệ quy \(\Theta(n)\) có thể cần \(\Theta(n)\) bộ nhớ ngăn xếp.

## 8. Phân tích bộ nhớ

Khi nói về bộ nhớ, cần phân biệt:

- **Bộ nhớ đầu vào:** vùng chứa dữ liệu mà thuật toán nhận được.
- **Bộ nhớ phụ (auxiliary space):** vùng nhớ bổ sung do thuật toán sử dụng để xử lý.
- **Bộ nhớ đỉnh (peak memory):** lượng bộ nhớ được giữ đồng thời tại thời điểm sử dụng nhiều nhất.

Ví dụ, tìm kiếm tuyến tính trên mảng có thể dùng \(\Theta(1)\) bộ nhớ phụ vì chỉ cần một vài biến. Một thuật toán sao chép mảng sang mảng mới cần \(\Theta(n)\) bộ nhớ phụ. Merge sort thường cần thêm bộ nhớ tỷ lệ với \(n\) cho quá trình trộn, còn phiên bản đệ quy cũng cần ngăn xếp lời gọi.

Một thuật toán được gọi là tại chỗ (in-place) thường chỉ cần lượng bộ nhớ phụ hằng số hoặc rất nhỏ so với đầu vào. Tuy vậy, phải tính cả ngăn xếp đệ quy và vùng nhớ tạm; không nên kết luận bộ nhớ là \(O(1)\) chỉ vì thuật toán không tạo một mảng phụ rõ ràng.

## 9. Phân tích khấu hao cho chuỗi thao tác

Một thao tác riêng lẻ có thể tốn nhiều thời gian, nhưng nếu thao tác đó hiếm khi xảy ra thì chi phí trung bình trên cả chuỗi thao tác vẫn nhỏ. **Phân tích khấu hao (amortized analysis)** chứng minh cận chi phí cho một chuỗi thao tác trong trường hợp xấu nhất, không cần giả định xác suất về đầu vào.

Ví dụ điển hình là thêm phần tử vào mảng động:

- Nếu mảng còn chỗ, thêm phần tử tốn \(O(1)\).
- Nếu mảng đầy, hệ thống cấp vùng lớn hơn và sao chép các phần tử cũ; riêng lần thêm đó có thể tốn \(O(n)\).
- Nếu dung lượng được nhân đôi mỗi khi đầy, việc sao chép lớn không xảy ra ở mọi lần thêm.

Với \(m\) lần thêm, tổng số phần tử được sao chép qua các lần tăng dung lượng tạo thành một cấp số nhân và bị chặn bởi một hằng số nhân với \(m\). Vì vậy, tổng chi phí của \(m\) thao tác là \(O(m)\), suy ra chi phí khấu hao mỗi thao tác là \(O(1)\).

Có ba cách thường dùng để chứng minh cận khấu hao:

1. **Phương pháp tổng hợp:** tính trực tiếp tổng chi phí của cả chuỗi rồi chia cho số thao tác.
2. **Phương pháp kế toán:** thu một khoản phí khấu hao ở thao tác rẻ để tích lũy tín dụng trả cho thao tác đắt sau này.
3. **Phương pháp thế năng:** gán một hàm thế năng cho trạng thái cấu trúc dữ liệu và dùng thay đổi thế năng để phân bổ chi phí.

Chi phí khấu hao \(O(1)\) không có nghĩa mọi lần thêm đều chạy trong thời gian hằng số. Nó bảo đảm tổng chi phí của chuỗi thao tác có cận tuyến tính. Đây cũng không phải là thời gian trung bình theo xác suất: phân tích khấu hao là một bảo đảm về chuỗi thao tác trong trường hợp xấu nhất.

## 10. Phân tích xác suất và thuật toán ngẫu nhiên

Một số thuật toán sử dụng lựa chọn ngẫu nhiên để tránh hành vi xấu có tính hệ thống hoặc để đơn giản hóa lời giải. Khi đó, chi phí có thể là một biến ngẫu nhiên và ta phân tích giá trị kỳ vọng:

\[
\mathbb{E}[T(n)] = \text{thời gian chạy kỳ vọng}
\]

Ví dụ, quicksort ngẫu nhiên chọn chốt phân hoạch bằng một lựa chọn ngẫu nhiên. Thời gian kỳ vọng của thuật toán là \(O(n\log n)\), trong khi trường hợp xấu nhất vẫn có thể là \(O(n^2)\) nếu các lần phân hoạch liên tiếp rất mất cân bằng.

Phân biệt hai cách lấy trung bình:

- **Trung bình theo đầu vào:** cố định thuật toán, xét chi phí trên một phân phối các đầu vào.
- **Kỳ vọng theo ngẫu nhiên của thuật toán:** cố định đầu vào, xét chi phí theo các lựa chọn ngẫu nhiên mà thuật toán thực hiện.

Một phân tích xác suất có trách nhiệm cần nêu rõ biến ngẫu nhiên nào được lấy kỳ vọng, phân phối hoặc giả định nào được sử dụng và kết quả là kỳ vọng, xác suất thất bại hay một bảo đảm với xác suất cao. Không nên dùng từ “trung bình” nếu chưa xác định đang lấy trung bình theo yếu tố nào.

## 11. Cận dưới và độ khó của bài toán

Phân tích một thuật toán thường cho ta **cận trên**: giải pháp hiện tại cần không quá bao nhiêu tài nguyên theo mô hình đã chọn. **Cận dưới** trả lời câu hỏi ngược lại: mọi thuật toán thuộc mô hình đó cần ít nhất bao nhiêu tài nguyên để giải bài toán.

Ví dụ, trong mô hình sắp xếp bằng so sánh, có \(n!\) thứ tự đầu vào cần phân biệt. Cây quyết định của thuật toán phải có ít nhất \(n!\) lá, nên chiều cao cây ít nhất là:

\[
\log_2(n!) = \Omega(n\log n)
\]

Do đó, mọi thuật toán sắp xếp dựa trên so sánh đều cần \(\Omega(n\log n)\) phép so sánh trong trường hợp xấu nhất. Merge sort có thời gian \(O(n\log n)\), vì vậy đạt cận tối ưu tiệm cận trong mô hình này. Kết luận đó gắn với mô hình so sánh; các thuật toán như counting sort có thể khai thác giả định khác về miền giá trị.

Phân biệt **độ khó của một bài toán** với **độ phức tạp của một thuật toán cụ thể**. Một thuật toán có thể chưa hiệu quả dù bài toán có lời giải nhanh hơn. Ngược lại, cận dưới có thể chứng minh rằng không thuật toán nào trong một mô hình nhất định vượt qua được một mức chi phí.

Trong lý thuyết độ phức tạp, với bài toán quyết định:

- **P** là lớp bài toán có thể giải trong thời gian đa thức bằng máy tính tất định.
- **NP** là lớp bài toán mà một lời giải được đề xuất có thể được kiểm tra trong thời gian đa thức.
- **NP-đầy đủ** là các bài toán thuộc NP và có thể biểu diễn độ khó của mọi bài toán trong NP thông qua phép quy giảm đa thức.

NP không có nghĩa là “không giải được trong thời gian đa thức”. Câu hỏi liệu \(P=NP\) hay không vẫn là một vấn đề mở. Trong thực hành, phân loại độ khó giúp quyết định nên tìm thuật toán chính xác, thuật toán xấp xỉ, heuristic hay một cách giới hạn phạm vi đầu vào.

## 12. Phân tích thuật toán song song

Thuật toán song song chia công việc cho nhiều bộ xử lý hoặc lõi. Hai đại lượng hữu ích là:

- **Work \(W\):** tổng số công việc, tương ứng lượng thao tác nếu thực hiện tuần tự.
- **Span \(S\):** độ dài đường phụ thuộc dài nhất; đây là thời gian tối thiểu trong mô hình lý tưởng nếu có đủ bộ xử lý.

Với \(p\) bộ xử lý, thời gian chạy \(T_p\) có cận dưới:

\[
T_p \geq \max\left(\frac{W}{p}, S\right)
\]

Vế \(W/p\) phản ánh giới hạn tổng năng lực xử lý; vế \(S\) phản ánh phần công việc bắt buộc phải đi theo chuỗi phụ thuộc. Trong một mô hình lập lịch lý tưởng, cận trên thường được biểu diễn gần với \(W/p + S\), nhưng chương trình thực tế còn chịu chi phí tạo tác vụ, đồng bộ, truyền dữ liệu và mất cân bằng tải.

**Speedup** là tỷ số giữa thời gian tuần tự và thời gian song song. Tăng số bộ xử lý không bảo đảm speedup tăng tuyến tính. Nếu một phần công việc bắt buộc chạy tuần tự, phần đó giới hạn mức tăng tốc; định luật Amdahl mô tả giới hạn này. Vì thế, khi đánh giá thuật toán song song, cần xem đồng thời work, span, số bộ xử lý và chi phí giao tiếp.

## 13. Chi phí vào/ra (I/O)

Với dữ liệu lớn hơn bộ nhớ chính, thời gian đọc và ghi dữ liệu có thể chi phối thời gian tính toán. Mô hình RAM truyền thống xem truy cập bộ nhớ là thao tác cơ bản, trong khi mô hình I/O quan tâm đến số lần truyền khối dữ liệu giữa bộ nhớ ngoài và bộ nhớ trong.

Trong mô hình bộ nhớ ngoài đơn giản:

- \(M\) là dung lượng bộ nhớ trong, tính theo số phần tử có thể giữ.
- \(B\) là số phần tử được truyền trong một khối.
- \(n\) là số phần tử của dữ liệu.

Đọc tuần tự toàn bộ dữ liệu cần \(\Theta(n/B)\) lần truyền khối, thay vì tính riêng từng phần tử. Với sắp xếp ngoài, một cận điển hình trong mô hình này có dạng:

\[
O\left(\frac{n}{B}\log_{M/B}\frac{n}{B}\right)
\]

cho số lần truyền khối, dưới các giả định chuẩn về kích thước bộ nhớ và cách tổ chức thuật toán. Công thức này giải thích vì sao xử lý theo khối, truy cập tuần tự và giảm số lượt quét dữ liệu rất quan trọng với cơ sở dữ liệu, xử lý tệp lớn và hệ thống phân tích dữ liệu.

Khi thuật toán có chi phí CPU thấp nhưng phải đọc dữ liệu ngẫu nhiên từ đĩa hoặc mạng, chỉ báo cáo \(O(n)\) phép tính có thể chưa mô tả đúng nút thắt. Hãy chọn mô hình phù hợp với tài nguyên đang giới hạn.

## 14. Đo thực nghiệm để kiểm tra hành vi thực tế

Phân tích tiệm cận đưa ra xu hướng theo quy mô; đo thực nghiệm cho biết một cài đặt cụ thể hoạt động ra sao trên môi trường cụ thể. Hai cách tiếp cận bổ sung cho nhau.

Một phép đo có thể so sánh nên thực hiện các bước sau:

1. **Nêu câu hỏi đo:** so sánh thời gian, bộ nhớ đỉnh, số lần I/O hay thông lượng?
2. **Chọn dữ liệu đại diện:** gồm nhiều kích thước và các dạng đầu vào phù hợp như ngẫu nhiên, đã sắp xếp, trùng lặp nhiều hoặc trường hợp biên.
3. **Giữ điều kiện công bằng:** dùng cùng phần cứng, môi trường chạy, phiên bản biên dịch, cấu hình và cách tạo dữ liệu.
4. **Tách phần chuẩn bị khỏi phần được đo:** chẳng hạn không cộng thời gian tạo dữ liệu vào thời gian tìm kiếm nếu mục tiêu chỉ là đo tìm kiếm.
5. **Chạy lặp lại:** thực hiện đủ lần để giảm ảnh hưởng của nhiễu; báo cáo trung vị hoặc phân vị phù hợp thay vì chỉ chọn một lần chạy thuận lợi.
6. **Đo nhiều tài nguyên:** thời gian, bộ nhớ, CPU, I/O và thông lượng có thể kể những câu chuyện khác nhau.
7. **Đối chiếu với dự đoán:** giải thích chênh lệch bằng hằng số, cấp phát bộ nhớ, cache, nhánh điều kiện, I/O hoặc giới hạn của mô hình.

Một phép đo đơn lẻ không chứng minh độ phức tạp tiệm cận. Khi tăng gấp đôi \(n\), thuật toán tuyến tính thường có thời gian tăng gần gấp đôi, còn thuật toán bậc hai thường tăng gần gấp bốn trong vùng mà các chi phí khác không chi phối. Tuy nhiên, dữ liệu nhỏ có thể bị ảnh hưởng mạnh bởi chi phí cố định, cache và trình tối ưu hóa. Cần đo ở nhiều quy mô đủ lớn và giải thích giới hạn của phép đo.

## 15. Ví dụ tổng hợp: tìm kiếm một hay nhiều lần?

Giả sử có mảng gồm \(n\) phần tử và cần trả lời \(q\) truy vấn xem một giá trị có xuất hiện hay không.

**Cách 1: tìm kiếm tuyến tính cho từng truy vấn.** Mỗi truy vấn có thời gian xấu nhất \(\Theta(n)\). Tổng thời gian cho \(q\) truy vấn là \(\Theta(qn)\), còn bộ nhớ phụ là \(\Theta(1)\).

**Cách 2: sắp xếp trước rồi tìm kiếm nhị phân.** Sắp xếp một lần tốn \(\Theta(n\log n)\) với một thuật toán sắp xếp so sánh hiệu quả. Mỗi truy vấn tìm kiếm nhị phân tốn \(\Theta(\log n)\). Tổng thời gian là:

\[
\Theta(n\log n + q\log n)
\]

Cách 2 có lợi khi số truy vấn đủ lớn để bù chi phí sắp xếp. Tuy nhiên, nó có thêm điều kiện: dữ liệu phải được sắp xếp trước khi tìm kiếm nhị phân. Nếu mảng thay đổi liên tục, chi phí duy trì thứ tự cũng phải được tính. Nếu chỉ có một vài truy vấn, tìm kiếm tuyến tính có thể đơn giản và nhanh hơn trong thực tế do không cần bước chuẩn bị.

Ví dụ này minh họa cách ra quyết định đầy đủ: xác nhận tiền điều kiện và tính đúng đắn, chọn kích thước đầu vào, phân tích tổng chi phí theo \(n\) và \(q\), rồi đo trên dữ liệu đại diện. Kết luận phụ thuộc vào quy mô, số truy vấn, tần suất cập nhật và môi trường chạy.

## 16. Quy trình phân tích một thuật toán

Khi gặp một thuật toán mới, có thể dùng quy trình sau:

1. Viết lại bài toán, đầu vào, đầu ra và các tiền điều kiện.
2. Chọn biến kích thước phù hợp; giữ nhiều biến nếu đầu vào có nhiều chiều.
3. Chứng minh thuật toán kết thúc và kết quả thỏa đặc tả.
4. Chọn mô hình chi phí: thao tác RAM, bộ nhớ, I/O hay mô hình song song.
5. Xác định đang xét trường hợp tốt nhất, xấu nhất, trung bình hay kỳ vọng.
6. Đếm thao tác trong vòng lặp; lập hệ thức truy hồi cho đệ quy; dùng phân tích khấu hao cho chuỗi thao tác và xác suất khi thuật toán có yếu tố ngẫu nhiên.
7. Biểu diễn kết quả bằng cận tiệm cận, đồng thời nêu rõ cận đó áp dụng cho tài nguyên và trường hợp nào.
8. Tìm cận dưới nếu cần biết giải pháp đã gần tối ưu hay chưa.
9. Đánh giá bộ nhớ, I/O và khả năng song song nếu chúng có thể trở thành nút thắt.
10. Đo thực nghiệm trên nhiều kích thước và dạng dữ liệu để kiểm tra dự đoán.

### Những nhầm lẫn thường gặp

- **Chỉ đếm số dòng mã:** một dòng có thể nằm trong vòng lặp lớn hoặc gọi hàm có chi phí cao. Cần phân tích số lần thực hiện và chi phí của thao tác.
- **Cho rằng hai vòng lặp luôn là \(O(n^2)\):** giới hạn của vòng trong có thể phụ thuộc vào vòng ngoài; hãy tính tổng thực tế.
- **Xem \(O(n)\) là thời gian chính xác:** Big-O là cận trên tiệm cận, không cho biết số mili giây hay hằng số.
- **Không nêu loại trường hợp:** thời gian tốt nhất, xấu nhất và trung bình có thể khác nhau đáng kể.
- **Gọi khấu hao là trung bình xác suất:** khấu hao bảo đảm tổng chi phí cho chuỗi thao tác, không dựa trên phân phối xác suất.
- **Bỏ qua điều kiện đầu vào:** tìm kiếm nhị phân chỉ đúng khi dữ liệu thỏa điều kiện có thứ tự phù hợp.
- **Chỉ đo một kích thước:** một điểm đo không thể hiện xu hướng tăng khi đầu vào mở rộng.
- **Chỉ xét CPU:** bộ nhớ, cache, I/O, đồng bộ và truyền dữ liệu có thể là nút thắt thực sự.

## Kết luận

Phân tích thuật toán kết hợp hai yêu cầu: chứng minh giải pháp đúng và hiểu chi phí của nó khi quy mô đầu vào thay đổi. Ký pháp tiệm cận giúp mô tả tốc độ tăng; vòng lặp và hệ thức truy hồi giúp tính chi phí; phân tích khấu hao và xác suất xử lý những dạng hành vi đặc biệt; cận dưới giúp đánh giá giới hạn có thể đạt; còn mô hình song song, I/O và phép đo thực nghiệm đưa phân tích gần hơn với môi trường triển khai.

Một kết luận phân tích tốt luôn cho biết **đang giải bài toán nào, dùng giả định gì, đo tài nguyên nào, xét trường hợp nào và giới hạn của kết quả ở đâu**. Nhờ vậy, ta có cơ sở rõ ràng để lựa chọn thuật toán phù hợp thay vì chỉ dựa vào cảm giác hoặc một lần chạy thử.
