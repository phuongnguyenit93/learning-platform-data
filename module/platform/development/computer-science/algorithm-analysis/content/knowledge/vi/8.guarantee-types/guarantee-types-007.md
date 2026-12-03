# Bảo đảm cho một thao tác và bảo đảm cho toàn bộ quá trình

Trong phân tích thuật toán, một phát biểu về hiệu năng hoặc tính đúng đắn luôn gắn với một phạm vi cụ thể. Ta có thể cam kết rằng một lần gọi thao tác tốn không quá một lượng công việc nhất định; ta cũng có thể cam kết rằng sau cả một chuỗi thao tác, tổng công việc vẫn nằm trong một cận. Hai phát biểu này liên quan với nhau nhưng không tương đương.

Phân biệt đúng phạm vi giúp tránh những kết luận sai như “mọi lần gọi đều nhanh” khi kết quả thực tế chỉ bảo đảm chi phí trung bình trên cả chuỗi, hoặc “thuật toán chậm vì có một bước tốn nhiều thời gian” khi tổng chi phí của toàn bộ quá trình vẫn tuyến tính.

## 1. Hai phạm vi của một bảo đảm

**Bảo đảm cho một thao tác** mô tả điều xảy ra trong một lần thực hiện đơn lẻ. Thao tác có thể là thêm một phần tử, tìm một khóa, xử lý một đỉnh, cập nhật một nút hoặc gọi một hàm. Phát biểu thường nêu điều kiện đầu vào, trạng thái trước thao tác, kết quả sau thao tác và lượng tài nguyên tối đa hoặc kỳ vọng mà lần gọi sử dụng.

**Bảo đảm cho toàn bộ quá trình** mô tả kết quả của một lần chạy hoàn chỉnh hoặc một chuỗi gồm nhiều thao tác. Phạm vi này có thể bao gồm tổng thời gian, tổng bộ nhớ được sử dụng, số thao tác đã thực hiện, hoặc tính chất đúng đắn của kết quả cuối cùng.

Giả sử một quá trình thực hiện m thao tác. Gọi cᵢ là chi phí thực tế của thao tác thứ i. Tổng chi phí của chuỗi là:

\[
C(m) = \sum_{i=1}^{m} c_i
\]

Nếu mỗi thao tác có cận cᵢ ≤ f(nᵢ), trong đó nᵢ mô tả kích thước hoặc trạng thái liên quan tại lần gọi thứ i, thì:

\[
C(m) \leq \sum_{i=1}^{m} f(n_i)
\]

Muốn suy ra cận cho toàn bộ quá trình, ta phải biết số lần gọi và cách trạng thái thay đổi. Chỉ biết một thao tác có chi phí O(f(n)) chưa đủ để kết luận cả chương trình cũng có chi phí O(f(n)); nếu thao tác được gọi m lần, tổng chi phí có thể tăng theo m.

Ngược lại, một cận tổng thể nhỏ không có nghĩa từng thao tác đều có chi phí nhỏ như nhau. Một vài thao tác có thể đắt, miễn là các thao tác còn lại và cấu trúc của cả chuỗi giữ cho tổng chi phí trong cận đã chứng minh.

## 2. Bảo đảm ở cấp một thao tác

Một bảo đảm cho thao tác cần xác định rõ ba thành phần:

- **Điều kiện áp dụng:** dữ liệu đầu vào hợp lệ ra sao, cấu trúc dữ liệu đang ở trạng thái nào và có giả định nào về kích thước hay thứ tự dữ liệu.
- **Hành vi được bảo đảm:** thao tác tạo ra kết quả gì hoặc duy trì bất biến nào.
- **Chi phí được bảo đảm:** thời gian, số phép so sánh, số lần truy cập bộ nhớ hoặc một đại lượng tài nguyên khác.

Ví dụ, tìm kiếm nhị phân trên một mảng đã sắp xếp có thể bảo đảm trả về vị trí của khóa nếu khóa tồn tại, hoặc xác nhận khóa không có trong mảng. Với mảng có n phần tử, mỗi lần tìm kiếm thực hiện O(log n) phép so sánh trong trường hợp xấu nhất. Đây là bảo đảm cho một lần tìm kiếm với điều kiện mảng đã được sắp xếp.

Nếu chương trình tìm kiếm k khóa độc lập trên cùng mảng và không tính chi phí xây dựng mảng, tổng số phép so sánh là O(k log n). Bảo đảm của một lần tìm kiếm chỉ trở thành bảo đảm cho cả quá trình sau khi ta tính thêm số lần gọi.

Có thể mô tả hợp đồng đúng đắn của một thao tác bằng tiền điều kiện và hậu điều kiện. Nếu P là điều kiện trước khi gọi, Q là điều kiện phải đúng sau khi gọi, ta viết:

\[
\{P\}\ \text{thao tác}\ \{Q\}
\]

Hợp đồng này chỉ có ý nghĩa khi điều kiện P thực sự được thỏa mãn. Chẳng hạn, tìm kiếm nhị phân cần mảng đã được sắp xếp; bỏ qua tiền điều kiện đó thì kết luận về kết quả và độ phức tạp không còn được bảo đảm.

Ở cấp thao tác, chi phí có thể được nêu theo nhiều cách:

- **Trường hợp xấu nhất:** giới hạn chi phí cho mọi đầu vào hoặc trạng thái hợp lệ trong phạm vi đã nêu.
- **Kỳ vọng:** giới hạn trung bình theo phân phối đầu vào hoặc các lựa chọn ngẫu nhiên của thuật toán.
- **Chi phí khấu hao:** chi phí được phân bổ cho một thao tác khi xét cả chuỗi thao tác; một lần gọi riêng lẻ vẫn có thể tốn nhiều hơn mức khấu hao.

Ba cách diễn đạt này dùng những cơ sở khác nhau. Cần nêu rõ cơ sở khi công bố bảo đảm.

## 3. Bảo đảm cho toàn bộ quá trình

Khi phân tích toàn bộ quá trình, trước tiên hãy xác định điểm bắt đầu và điểm kết thúc. Một lần chạy có thể gồm khởi tạo, đọc dữ liệu, xử lý, ghi kết quả và giải phóng tài nguyên. Một hệ thống xử lý trực tuyến có thể gồm một chuỗi thao tác kéo dài trong suốt thời gian hoạt động.

Với các giai đoạn chạy tuần tự, tổng thời gian là tổng chi phí của các giai đoạn. Nếu giai đoạn thứ nhất tốn O(f(n)), giai đoạn thứ hai tốn O(g(n)) và giai đoạn thứ ba tốn O(h(n)), thì tổng thời gian là:

\[
O(f(n) + g(n) + h(n))
\]

Khi các hàm có bậc tăng trưởng khác nhau, có thể rút gọn tổng về bậc chi phối. Ví dụ, sắp xếp O(n log n), sau đó duyệt một lần O(n), cho tổng thời gian O(n log n).

Với một chuỗi thao tác, phải tính cả số lượng và chi phí của từng lần gọi. Nếu có m lần gọi và mỗi lần đều tốn O(n), tổng chi phí là O(mn). Nếu kích thước thay đổi sau mỗi lần gọi, cần cộng theo kích thước thực tế thay vì mặc định mọi lần gọi có cùng một n.

Bảo đảm tổng thể thường hữu ích khi đánh giá một tác vụ mà người dùng quan tâm: xử lý xong một tập dữ liệu, hoàn tất một truy vấn, xây dựng chỉ mục hoặc thực hiện một loạt cập nhật. Nó cho biết lượng tài nguyên cần thiết để hoàn thành công việc, kể cả khi từng bước có chi phí khác nhau.

## 4. Ví dụ: thêm phần tử vào mảng động

Mảng động lưu các phần tử trong một vùng nhớ liên tiếp và giữ hai thông tin: số phần tử hiện có và sức chứa. Khi vùng nhớ đầy, cấu trúc cấp phát vùng mới lớn hơn, thường gấp đôi sức chứa cũ, rồi sao chép các phần tử sang vùng mới.

Một thao tác thêm phần tử có thể được mô tả như sau:

~~~text
append(x):
    nếu số phần tử bằng sức chứa:
        cấp phát vùng nhớ có sức chứa gấp đôi
        sao chép các phần tử cũ sang vùng mới
    ghi x vào vị trí kế tiếp
    tăng số phần tử lên 1
~~~

Nếu mảng chưa đầy, thao tác chỉ ghi một phần tử nên tốn O(1). Nếu mảng đầy, thao tác phải sao chép n phần tử trước khi ghi phần tử mới, nên lần gọi đó tốn O(n).

Vì vậy, phát biểu “mỗi lần thêm phần tử đều tốn O(1) trong trường hợp xấu nhất” là sai. Tuy nhiên, nếu bắt đầu với mảng rỗng có sức chứa ban đầu là 1 và thực hiện m lần thêm, tổng số lần sao chép vẫn chỉ là O(m).

Xét tám lần thêm đầu tiên:

| Lần thêm | Số phần tử phải sao chép | Chi phí gồm sao chép và ghi |
|---:|---:|---:|
| 1 | 0 | 1 |
| 2 | 1 | 2 |
| 3 | 0 | 1 |
| 4 | 2 | 3 |
| 5 | 0 | 1 |
| 6 | 0 | 1 |
| 7 | 0 | 1 |
| 8 | 4 | 5 |
| **Tổng** | **7** | **15** |

Với m lần thêm, mỗi phần tử được ghi đúng một lần. Các lần sao chép xảy ra khi sức chứa tăng từ 1 lên 2, từ 2 lên 4, từ 4 lên 8 và tiếp tục như vậy. Tổng số phần tử được sao chép có dạng:

\[
1 + 2 + 4 + \cdots + 2^j < 2^{j+1} \leq 2m
\]

Do đó tổng chi phí của m lần thêm là O(m), và chi phí khấu hao trên mỗi lần thêm là O(1).

Hai kết luận cùng đúng nhưng nói về hai phạm vi khác nhau:

- **Một thao tác riêng lẻ:** trường hợp xấu nhất có thể là O(n), vì lần thêm làm tăng sức chứa phải sao chép các phần tử hiện có.
- **Toàn bộ chuỗi m thao tác:** tổng chi phí là O(m), nên chi phí khấu hao trên mỗi thao tác là O(1).

Chi phí khấu hao không phải là thời gian kỳ vọng. Kết luận O(1) khấu hao được bảo đảm cho mọi chuỗi thao tác có độ dài m theo mô hình tăng sức chứa đã nêu, kể cả khi không có lựa chọn ngẫu nhiên nào.

## 5. Ví dụ: xử lý từng đỉnh và duyệt toàn bộ đồ thị

Trong thuật toán duyệt đồ thị, khi xử lý một đỉnh v, thuật toán thường xem xét tất cả các cạnh đi ra hoặc các đỉnh kề của v. Chi phí của bước xử lý đỉnh đó tỷ lệ với bậc của đỉnh, ký hiệu deg(v).

Một đỉnh có thể có bậc rất lớn, vì vậy riêng bước xử lý đỉnh ấy có thể tốn O(E), với E là số cạnh của đồ thị. Nhưng khi thuật toán xử lý tất cả các đỉnh, mỗi cạnh của đồ thị vô hướng được xét tối đa hai lần trong danh sách kề. Vì vậy:

\[
\sum_{v \in V} \deg(v) = 2E
\]

Cộng thêm chi phí khởi tạo và đưa các đỉnh vào hàng đợi hoặc ngăn xếp, toàn bộ BFS hoặc DFS dùng biểu diễn danh sách kề có thời gian O(V + E).

Ví dụ này cho thấy một bước xử lý cục bộ có thể đắt hơn nhiều so với chi phí trung bình trên toàn bộ các bước. Muốn chứng minh cận tổng thể, ta cần tính số lần mỗi cạnh và mỗi đỉnh được xử lý, thay vì lấy chi phí của đỉnh có bậc lớn nhất rồi nhân một cách máy móc cho mọi đỉnh.

## 6. Ghép bảo đảm đúng đắn của các thao tác thành bảo đảm toàn cục

Bảo đảm về hiệu năng không phải loại bảo đảm duy nhất cần ghép. Một thuật toán cũng phải chứng minh rằng các bước cục bộ tạo ra kết quả cuối cùng đúng.

Cách phổ biến là duy trì **bất biến vòng lặp** hoặc bất biến của cấu trúc dữ liệu. Bất biến phải thỏa mãn ba điều kiện:

1. Đúng trước khi vòng lặp hoặc chuỗi thao tác bắt đầu.
2. Được bảo toàn sau mỗi bước thực hiện hợp lệ.
3. Khi quá trình kết thúc, bất biến cùng điều kiện dừng đủ để suy ra kết quả mong muốn.

Chẳng hạn, trong insertion sort, bất biến là đoạn đầu mảng đã được sắp xếp sau mỗi vòng lặp. Mỗi bước chèn một phần tử mới vào đúng vị trí bảo toàn tính chất đó. Khi vòng lặp kết thúc và toàn bộ phần tử đã được xử lý, cả mảng được sắp xếp.

Một thao tác chèn riêng lẻ có thể bảo đảm rằng đoạn đầu mảng vẫn được sắp xếp. Chỉ khi kết hợp bảo đảm ấy với bất biến, điều kiện khởi tạo và điều kiện kết thúc, ta mới suy ra được tính đúng đắn của toàn bộ thuật toán.

Vì thế, khi trình bày bảo đảm toàn cục, hãy chỉ ra cách các hợp đồng cục bộ nối tiếp nhau: hậu điều kiện của bước trước phải đủ để thỏa mãn tiền điều kiện của bước sau, và bất biến phải tiếp tục đúng cho đến khi đạt trạng thái kết thúc.

## 7. Phân biệt trường hợp xấu nhất, kỳ vọng và khấu hao

Ba khái niệm thường xuất hiện khi chuyển từ thao tác riêng lẻ sang chuỗi thao tác:

| Cách bảo đảm | Phạm vi và cơ sở | Cách hiểu |
|---|---|---|
| Trường hợp xấu nhất cho một thao tác | Mọi đầu vào hoặc trạng thái hợp lệ của một lần gọi | Không lần gọi nào vượt quá cận đã nêu |
| Kỳ vọng cho một thao tác | Phân phối đầu vào hoặc lựa chọn ngẫu nhiên | Chi phí trung bình theo mô hình xác suất đã nêu nằm trong cận |
| Khấu hao cho một thao tác | Mọi chuỗi thao tác thuộc mô hình phân tích | Tổng chi phí của chuỗi được giới hạn; chi phí phân bổ trung bình trên mỗi thao tác nằm trong cận |
| Trường hợp xấu nhất cho toàn bộ quá trình | Mọi đầu vào hoặc chuỗi thao tác hợp lệ | Tổng chi phí của cả lần chạy không vượt quá cận |

**Kỳ vọng** phụ thuộc vào mô hình xác suất. Ví dụ, một thuật toán ngẫu nhiên có thể có thời gian kỳ vọng O(n log n) trên một đầu vào cố định, dù một số lần chạy vẫn tốn nhiều thời gian hơn.

**Khấu hao** không cần giả định xác suất. Nó chứng minh tổng chi phí của một chuỗi thao tác bị chặn. Một thao tác có thể tốn O(n), nhưng nếu những thao tác đắt như vậy hiếm khi xảy ra trong chuỗi theo cấu trúc dữ liệu đã cho, tổng chi phí vẫn có thể là O(m).

Không được đổi một bảo đảm khấu hao thành bảo đảm trường hợp xấu nhất cho từng lần gọi, cũng không được gọi chi phí khấu hao là chi phí kỳ vọng nếu chưa xây dựng mô hình xác suất.

## 8. Quy trình phân tích một bảo đảm

Khi đọc hoặc xây dựng một phát biểu về bảo đảm, có thể lần lượt trả lời các câu hỏi sau:

1. **Đơn vị được phân tích là gì?** Một lần gọi hàm, một vòng lặp, một thao tác trên cấu trúc dữ liệu hay toàn bộ chương trình?
2. **Điều kiện đầu vào và trạng thái ban đầu là gì?** Nêu rõ kích thước dữ liệu, cấu trúc đã được khởi tạo hay chưa và các giả định cần thiết.
3. **Đại lượng được giới hạn là gì?** Thời gian chạy, số phép toán, bộ nhớ phụ, số lần đọc/ghi hay tính chất đúng đắn?
4. **Có bao nhiêu thao tác hoặc giai đoạn?** Đếm số lần gọi và xác định trạng thái có thay đổi sau mỗi lần hay không.
5. **Cách ghép chi phí là gì?** Cộng chi phí của các bước tuần tự, cộng chi phí của từng thao tác trong chuỗi hoặc dùng một lập luận khấu hao phù hợp.
6. **Cơ sở của bảo đảm là gì?** Trường hợp xấu nhất, kỳ vọng hay khấu hao? Phát biểu phải nêu rõ phạm vi và lượng từ tương ứng.
7. **Kết quả cục bộ có đủ để chứng minh kết quả cuối cùng không?** Kiểm tra tiền điều kiện, hậu điều kiện, bất biến và điều kiện kết thúc.

Một phát biểu tốt nên cho người đọc biết chính xác cận áp dụng cho điều gì. Ví dụ, “m lần thêm vào mảng động bắt đầu từ mảng rỗng có tổng chi phí O(m), dù một lần thêm riêng lẻ có thể tốn O(m)” cho biết cả phạm vi, số thao tác, giả định và giới hạn của kết luận.

## 9. Những lỗi diễn giải thường gặp

- **Đánh đồng trung bình khấu hao với từng lần gọi:** O(1) khấu hao không loại bỏ khả năng một lần gọi có chi phí O(n).
- **Bỏ qua số lần thao tác:** một thao tác O(log n) được gọi n lần có thể tạo tổng chi phí O(n log n).
- **Giữ nguyên kích thước đầu vào khi trạng thái thay đổi:** các lần gọi sau có thể làm cấu trúc lớn hơn hoặc nhỏ hơn, nên phải dùng kích thước phù hợp cho từng bước.
- **Cộng sai các giai đoạn:** các giai đoạn tuần tự thường có tổng chi phí bằng tổng các cận; không nhân các cận nếu không có vòng lặp lồng nhau hoặc quan hệ gọi lặp lại tương ứng.
- **Nhầm kỳ vọng với bảo đảm cho mọi trường hợp:** kỳ vọng là kết luận theo mô hình xác suất, không phải giới hạn cho từng lần chạy.
- **Suy ra tính đúng đắn toàn cục từ một thao tác đúng cục bộ:** cần chứng minh các bước nối tiếp nhau hợp lệ và bất biến được bảo toàn.

## 10. Ghi nhớ

Bảo đảm cho một thao tác trả lời câu hỏi: “Một lần thực hiện có thể làm gì và tốn bao nhiêu tài nguyên trong điều kiện đã nêu?” Bảo đảm cho toàn bộ quá trình trả lời câu hỏi: “Sau tất cả các bước, kết quả và tổng chi phí là gì?”

Để chuyển từ phạm vi cục bộ sang phạm vi toàn cục, cần xác định số lần thực hiện, trạng thái qua từng bước, cách cộng chi phí và cách các điều kiện đúng đắn được duy trì. Khi một thao tác có thể đắt bất thường, phân tích toàn bộ chuỗi hoặc dùng phương pháp khấu hao sẽ cho thấy liệu chi phí đó có ảnh hưởng đáng kể đến tổng thể hay không.
