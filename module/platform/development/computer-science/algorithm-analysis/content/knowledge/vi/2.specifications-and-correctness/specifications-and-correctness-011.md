# Vì sao kiểm thử hữu hạn không thay thế được chứng minh tổng quát

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta học cách đánh giá tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Ta cũng xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Đặc tả và tính đúng**. Trọng tâm là phân biệt hai câu hỏi: “Chương trình có chạy đúng trên những trường hợp đã thử không?” và “Thuật toán có đúng với mọi đầu vào thuộc đặc tả không?”. Kiểm thử cung cấp bằng chứng từ những lần thực thi cụ thể. Chứng minh tổng quát cung cấp lập luận cho toàn bộ miền đầu vào được mô tả. Hai hoạt động bổ sung cho nhau, nhưng số lượng lần kiểm thử lớn không tự biến bằng chứng hữu hạn thành một chứng minh cho mệnh đề phổ quát.

## 1. Hai loại khẳng định khác nhau

Khi nói một thuật toán đúng, ta thường muốn khẳng định rằng với mọi đầu vào hợp lệ, thuật toán kết thúc và trả về kết quả thỏa đặc tả.

Có thể diễn đạt ý này bằng lượng từ:

\[
\forall x \in D,\quad P(x)
\]

Trong đó:

- \(D\) là miền tất cả đầu vào hợp lệ.
- \(P(x)\) là mệnh đề “thuật toán xử lý đầu vào x và kết quả thỏa đặc tả”.

Một lần kiểm thử chạy chương trình với một đầu vào cụ thể \(x_1\), rồi quan sát kết quả. Nếu kết quả đúng, ta mới xác nhận được \(P(x_1)\). Sau nhiều lần thử, ta có thể xác nhận:

\[
P(x_1), P(x_2), \ldots, P(x_k)
\]

Điều đó vẫn khác với việc chứng minh:

\[
\forall x \in D,\quad P(x)
\]

Nếu miền \(D\) vô hạn, một tập hữu hạn các đầu vào được thử thường chỉ là một phần rất nhỏ của miền. Ngay cả khi mọi trường hợp trong bộ kiểm thử đều thành công, vẫn có thể tồn tại một đầu vào hợp lệ chưa được thử khiến chương trình sai.

### 1.1. Một phản ví dụ có thể bác bỏ tính đúng đắn

Để bác bỏ một khẳng định phổ quát, chỉ cần tìm một phản ví dụ. Nếu tuyên bố thuật toán đúng với mọi mảng đã sắp xếp nhưng tìm thấy một mảng hợp lệ mà thuật toán trả kết quả sai, tuyên bố đó đã bị bác bỏ.

Ngược lại, để xác nhận một khẳng định phổ quát trên miền vô hạn, không thể chỉ liệt kê một số lượng hữu hạn đầu vào thành công. Cần một lập luận bao quát mọi trường hợp, thường dựa trên cấu trúc thuật toán, quy nạp, bất biến hoặc một định lý phù hợp.

Điều này tạo ra sự bất đối xứng quan trọng:

- Một lỗi được tái hiện có thể đủ để chứng minh chương trình có lỗi.
- Nhiều lần chạy thành công chỉ cho biết chương trình đúng trên những trường hợp đã chạy, trừ khi miền đầu vào đã được duyệt hết một cách có hệ thống và đầy đủ.

### 1.2. Kiểm thử trả lời câu hỏi về những lần chạy

Một kết quả kiểm thử có ý nghĩa khi ta biết:

- Đầu vào đã dùng là gì?
- Môi trường và cấu hình chạy là gì?
- Kết quả mong đợi được xác định bằng cách nào?
- Chương trình thực tế trả về gì?
- Có lỗi, ngoại lệ, treo hoặc vượt giới hạn tài nguyên không?

Kiểm thử có thể cho thấy một chương trình trả sai, không kết thúc, truy cập ngoài phạm vi hoặc vi phạm giới hạn bộ nhớ trên một trường hợp cụ thể. Nó cũng có thể tăng độ tin cậy khi nhiều lớp kiểm thử khác nhau đều thành công.

Tuy nhiên, kiểm thử không tự giải thích vì sao thuật toán luôn đúng. Nó quan sát hành vi của một số lần thực thi trong điều kiện đã chọn.

## 2. Miền đầu vào có thể lớn đến mức nào?

Sự khác biệt giữa kiểm thử hữu hạn và chứng minh tổng quát trở nên rõ khi xem kích thước miền đầu vào.

Một mảng số nguyên có độ dài n có thể có rất nhiều tổ hợp giá trị. Nếu mỗi phần tử thuộc một miền gồm m giá trị, số mảng có độ dài đúng n là:

\[
m^n
\]

Nếu độ dài được phép tăng không giới hạn, tổng số mảng hợp lệ là vô hạn. Chỉ thử hàng nghìn hoặc hàng triệu mảng vẫn không bao phủ hết miền đó.

Với đầu vào gồm nhiều thành phần, số trường hợp còn tăng nhanh hơn. Một bài toán có thể nhận đồ thị, chuỗi, ma trận, số nguyên lớn, cấu trúc cây hoặc tổ hợp các tham số. Miền hợp lệ cần được xác định trước khi nói đến độ bao phủ kiểm thử.

### 2.1. Kích thước nhỏ vẫn có thể có nhiều trường hợp

Giả sử một mảng có độ dài 5 và mỗi phần tử là số nguyên từ 0 đến 9. Chỉ riêng số lượng mảng có thể có đã là:

\[
10^5 = 100\,000
\]

Nếu phần tử có thể nhận giá trị lớn hơn hoặc độ dài tăng lên, miền đầu vào mở rộng rất nhanh. Với đồ thị, số cấu trúc khác nhau theo số đỉnh cũng tăng mạnh. Với chuỗi, mỗi vị trí có thể chứa một ký tự trong bảng chữ cái cho phép.

Vì vậy, “đã thử nhiều dữ liệu” không phải là một mô tả chính xác về mức độ bao phủ. Cần biết đã thử những lớp trường hợp nào và còn những lớp nào chưa được xét.

### 2.2. Trường hợp biên thường bộc lộ lỗi

Lỗi thường xuất hiện tại ranh giới của điều kiện hoặc kích thước:

- Mảng rỗng và mảng có đúng một phần tử.
- Chỉ số đầu tiên và chỉ số cuối cùng.
- Giá trị nhỏ nhất, lớn nhất hoặc gần giới hạn kiểu dữ liệu.
- Đầu vào đã có thứ tự, thứ tự ngược hoặc có nhiều phần tử bằng nhau.
- Kết quả không tồn tại.
- Kích thước ngay dưới, bằng và ngay trên một ngưỡng.
- Đồ thị không có cạnh, có một đỉnh hoặc có nhiều thành phần liên thông.
- Chuỗi rỗng, chuỗi một ký tự hoặc chuỗi có ký tự lặp.

Chọn trường hợp biên có hệ thống giúp tăng khả năng tìm lỗi. Tuy nhiên, danh sách trường hợp biên vẫn hữu hạn; nó là chiến lược chọn đầu vào, không phải chứng minh rằng không còn lỗi.

## 3. Ví dụ: một lỗi tìm kiếm nhị phân chỉ lộ ra ở đoạn còn một phần tử

Xét thuật toán tìm kiếm nhị phân trên mảng đã sắp xếp. Mỗi bước so sánh phần tử giữa với giá trị cần tìm, sau đó thu hẹp đoạn tìm kiếm.

Một phiên bản sai có thể viết:

~~~text
BINARY-SEARCH(A, left, right, x):
    while left < right:
        mid = floor((left + right) / 2)

        if A[mid] == x:
            return mid
        if A[mid] < x:
            left = mid + 1
        else:
            right = mid - 1

    return NOT_FOUND
~~~

Vấn đề nằm ở điều kiện vòng lặp. Khi đoạn tìm kiếm còn đúng một phần tử, tức left = right, vòng lặp dừng ngay mà không so sánh phần tử còn lại.

Ví dụ:

~~~text
A = [4]
left = 0
right = 0
x = 4
~~~

Điều kiện left < right là sai ngay từ đầu. Hàm trả về NOT_FOUND dù 4 có trong mảng. Đây là một phản ví dụ hợp lệ bác bỏ khẳng định thuật toán đúng.

Một bộ kiểm thử chỉ gồm các mảng có nhiều phần tử và mục tiêu thường nằm đúng ở vị trí giữa có thể không phát hiện lỗi. Ta có thể bổ sung các trường hợp mục tiêu ở đầu, cuối, trong đoạn cuối cùng còn một phần tử và không tồn tại. Những trường hợp này làm bộ kiểm thử tốt hơn, nhưng một bộ kiểm thử hữu hạn vẫn không bao phủ mọi mảng đã sắp xếp.

Phiên bản đúng cần duy trì khả năng kiểm tra mọi phần tử trong đoạn còn lại:

~~~text
BINARY-SEARCH(A, left, right, x):
    while left <= right:
        mid = floor((left + right) / 2)

        if A[mid] == x:
            return mid
        if A[mid] < x:
            left = mid + 1
        else:
            right = mid - 1

    return NOT_FOUND
~~~

Điều kiện left <= right cho phép xử lý cả đoạn có đúng một phần tử. Khi đoạn rỗng, left > right, thuật toán mới kết luận không tìm thấy.

Ví dụ này cho thấy kiểm thử có thể phát hiện một lỗi ranh giới cụ thể. Chứng minh bằng bất biến sẽ giải thích vì sao mọi lần thu hẹp đoạn vẫn giữ lại khả năng tìm thấy x nếu x có trong mảng.

## 4. Chứng minh tổng quát bao phủ điều gì?

Một chứng minh tính đúng đắn không cần liệt kê từng đầu vào. Nó dựa vào cấu trúc của thuật toán và các thuộc tính được duy trì trong quá trình chạy.

Thông thường, một chứng minh cần làm rõ:

1. **Đặc tả:** đầu vào nào hợp lệ và kết quả nào được xem là đúng.
2. **Khởi tạo:** thuật toán bắt đầu ở trạng thái thỏa thuộc tính cần thiết.
3. **Duy trì:** mỗi bước thực hiện bảo toàn thuộc tính đó.
4. **Kết thúc:** thuật toán không tiếp tục vô hạn.
5. **Hậu điều kiện:** khi kết thúc, trạng thái hoặc kết quả thỏa đặc tả.

Cách chứng minh cụ thể phụ thuộc vào thuật toán. Vòng lặp thường dùng bất biến; thuật toán đệ quy thường dùng quy nạp; thuật toán đồ thị có thể dùng lập luận về tập đỉnh đã thăm hoặc cấu trúc đường đi.

### 4.1. Ví dụ bất biến của tìm kiếm nhị phân

Với mảng A đã sắp xếp không giảm, tại đầu mỗi vòng lặp, ta duy trì bất biến:

> Nếu x xuất hiện trong mảng, thì vẫn có ít nhất một vị trí chứa x nằm trong đoạn chỉ số từ left đến right.

Chứng minh gồm ba phần.

**Khởi tạo.** Ban đầu đoạn tìm kiếm là toàn bộ mảng. Nếu x xuất hiện trong mảng, vị trí đó nằm trong đoạn này. Bất biến đúng.

**Duy trì.** Gọi mid là chỉ số giữa.

- Nếu A[mid] = x, thuật toán trả về một vị trí đúng.
- Nếu A[mid] < x, do mảng được sắp xếp, mọi phần tử ở vị trí không lớn hơn mid đều không lớn hơn A[mid], do đó nhỏ hơn x. Nếu x tồn tại, nó phải nằm bên phải mid. Cập nhật left = mid + 1 bảo toàn bất biến.
- Nếu A[mid] > x, mọi phần tử ở vị trí không nhỏ hơn mid đều không nhỏ hơn A[mid], do đó lớn hơn x. Nếu x tồn tại, nó phải nằm bên trái mid. Cập nhật right = mid - 1 bảo toàn bất biến.

**Kết thúc.** Mỗi bước làm đoạn tìm kiếm ngắn hơn. Cuối cùng, thuật toán trả về khi tìm thấy x hoặc khi left > right. Nếu đoạn rỗng mà bất biến vẫn đúng, không thể còn vị trí nào chứa x trong mảng; vì vậy NOT_FOUND là kết quả đúng.

Lập luận này áp dụng cho mọi mảng hữu hạn đã sắp xếp và mọi giá trị x, không phụ thuộc việc ta đã kiểm thử bao nhiêu mảng.

### 4.2. Tính đúng đắn cần cả kết thúc

Một thuật toán có thể giữ một thuộc tính đúng ở mọi bước nhưng không bao giờ kết thúc. Khi đó, nó không hoàn thành nhiệm vụ trả kết quả.

Để chứng minh kết thúc, thường chọn một đại lượng nguyên không âm giảm nghiêm ngặt sau mỗi vòng lặp. Với tìm kiếm nhị phân, độ dài đoạn tìm kiếm là một đại lượng như vậy. Mỗi bước làm độ dài giảm, nên sau hữu hạn bước đoạn trở thành rỗng hoặc tìm thấy kết quả.

Trong các thuật toán khác, đại lượng giảm có thể là số phần tử chưa xử lý, số cạnh còn lại trong một quá trình, hoặc một đại lượng có thứ tự tốt khác. Phải chứng minh điều kiện giảm ở mọi nhánh có thể xảy ra.

### 4.3. Đúng đắn từng phần và đúng đắn toàn phần

Hai khái niệm thường được phân biệt:

- **Đúng đắn từng phần:** nếu thuật toán kết thúc trên một đầu vào hợp lệ, kết quả trả về thỏa hậu điều kiện.
- **Đúng đắn toàn phần:** thuật toán kết thúc trên mọi đầu vào hợp lệ và kết quả trả về thỏa hậu điều kiện.

Một chương trình bị lặp vô hạn có thể thỏa một lập luận đúng đắn từng phần theo nghĩa logic, nhưng vẫn không giải quyết được bài toán vì không trả kết quả. Do đó, chứng minh kết thúc là thành phần cần thiết khi yêu cầu tính đúng đắn toàn phần.

## 5. Kiểm thử tốt có thể làm gì?

Kiểm thử hữu hạn không thay thế chứng minh tổng quát, nhưng có vai trò rất lớn trong phát triển phần mềm. Nó giúp phát hiện lỗi trong mã thực tế, xác minh hành vi tích hợp và tìm những trường hợp mà mô hình hoặc giả định ban đầu chưa tính đến.

### 5.1. Kiểm thử ví dụ và kiểm thử trường hợp biên

Kiểm thử ví dụ xác nhận các tình huống điển hình. Kiểm thử biên tập trung vào các ranh giới của miền dữ liệu và điều kiện.

Với hàm tìm phần tử trong mảng, một bộ kiểm thử cơ bản có thể gồm:

| Nhóm | Đầu vào minh họa | Điều cần kiểm tra |
|---|---|---|
| Rỗng | [] | Không truy cập chỉ số và trả đúng kết quả |
| Một phần tử | [8] | Tìm thấy và không tìm thấy |
| Nhiều phần tử | [2, 4, 6, 8] | Tìm ở đầu, giữa, cuối |
| Trùng lặp | [1, 2, 2, 2, 5] | Đáp ứng đúng đặc tả về vị trí trả về |
| Không tồn tại | [1, 3, 5], tìm 4 | Trả về trạng thái không tìm thấy |
| Giá trị biên | Phần tử gần giới hạn kiểu | Không tràn hoặc so sánh sai |

Bộ kiểm thử cần dựa trên đặc tả. Nếu đặc tả chỉ yêu cầu trả về một vị trí bất kỳ chứa x, không nên đánh dấu sai một kết quả hợp lệ chỉ vì nó không phải vị trí đầu tiên. Ngược lại, nếu đặc tả yêu cầu vị trí đầu tiên, phải kiểm tra điều kiện đó.

### 5.2. Kiểm thử phân hoạch tương đương

Phân hoạch tương đương chia miền đầu vào thành các lớp mà ta dự đoán thuật toán xử lý theo cùng một cách. Ta chọn một số đại diện từ mỗi lớp.

Ví dụ, với hàm kiểm tra một số có thuộc đoạn [L, R] hay không, có thể chia thành:

- Nhỏ hơn L.
- Bằng L.
- Nằm giữa L và R.
- Bằng R.
- Lớn hơn R.
- Đầu vào không hợp lệ nếu đặc tả cho phép kiểm tra lỗi.

Cách chia này giúp tránh chọn đầu vào tùy tiện. Tuy nhiên, tính đại diện của lớp là giả thuyết thiết kế kiểm thử; nếu có ranh giới hoặc tương tác chưa nhận ra, lỗi vẫn có thể bị bỏ sót.

### 5.3. Kiểm thử dựa trên thuộc tính

Thay vì chỉ ghi cứng đầu vào và đầu ra mong đợi, kiểm thử dựa trên thuộc tính kiểm tra các mối quan hệ phải đúng với nhiều đầu vào được sinh tự động.

Ví dụ, với hàm sắp xếp S:

- Kết quả phải có cùng số phần tử với đầu vào.
- Kết quả phải được sắp xếp không giảm.
- Kết quả phải chứa đúng đa tập phần tử ban đầu.

Các thuộc tính này có thể bắt được lỗi mà một vài ví dụ cụ thể bỏ qua. Tuy nhiên, thuộc tính kiểm thử cũng cần được xác định đúng. Nếu thuộc tính yếu hoặc sai, chương trình có thể vượt qua kiểm thử dù không thỏa đặc tả đầy đủ.

### 5.4. Fuzzing và sinh đầu vào ngẫu nhiên

Fuzzing tạo ra nhiều đầu vào, thường có cấu trúc hoặc được biến đổi từ dữ liệu ban đầu, rồi quan sát lỗi như crash, treo, kết quả không hợp lệ hoặc vi phạm thuộc tính.

Fuzzing hữu ích vì có thể khám phá những tổ hợp đầu vào mà người viết kiểm thử không nghĩ đến. Khi tìm được lỗi, cần lưu lại đầu vào gây lỗi để tạo thành regression test, giúp bảo đảm lỗi đó không tái xuất hiện sau khi sửa.

Dù chạy hàng triệu lần, fuzzing vẫn chỉ khảo sát các đầu vào được bộ sinh tạo ra trong thời gian thực hiện. Nếu bộ sinh không tạo được một lớp đầu vào quan trọng, lỗi thuộc lớp đó có thể không bao giờ được phát hiện. Việc chạy lâu hơn tăng cơ hội tìm lỗi, không tạo ra chứng minh phổ quát.

### 5.5. Kiểm thử vi sai

Kiểm thử vi sai so sánh hai cách triển khai cùng một đặc tả, ví dụ một thuật toán tối ưu với một phiên bản đơn giản nhưng dễ kiểm tra hơn.

Với các đầu vào được sinh:

1. Chạy cả hai chương trình trên cùng đầu vào.
2. So sánh kết quả theo đặc tả.
3. Nếu khác nhau, lưu đầu vào và thu nhỏ nó để tìm trường hợp tối giản gây sai lệch.

Phiên bản tham chiếu cũng có thể có lỗi. Vì vậy, kiểm thử vi sai không tự chứng minh phiên bản nào đúng; cần biết cơ sở tin cậy của chương trình tham chiếu hoặc đối chiếu với đặc tả độc lập.

### 5.6. Kiểm thử quan hệ khi không biết trước đáp án

Một số bài toán khó tạo ra kết quả mong đợi cho từng đầu vào. Khi đó có thể kiểm tra quan hệ giữa các lần chạy, gọi là kiểm thử biến đổi (metamorphic testing).

Ví dụ:

- Sắp xếp một mảng rồi sắp xếp lại kết quả phải cho cùng một dãy.
- Nếu cộng cùng một hằng số vào mọi phần tử của hai mảng, quan hệ thứ tự giữa các phần tử tương ứng được bảo toàn.
- Nếu hoán vị thứ tự các cạnh trong danh sách cạnh của đồ thị, kết quả về tính liên thông không nên thay đổi.
- Nếu đổi tên các đỉnh bằng một phép ánh xạ một-một, cấu trúc liên thông và quan hệ kề tương ứng phải được giữ.

Các quan hệ này giúp kiểm tra khi không có oracle dễ dùng. Nhưng mỗi quan hệ chỉ xác nhận một phần đặc tả; nó không tự thay thế chứng minh tổng quát.

## 6. Vì sao tăng số lượng kiểm thử vẫn không thành chứng minh?

Có ba lý do chính.

### 6.1. Miền đầu vào có thể vô hạn

Với số nguyên không giới hạn, chuỗi tùy ý hoặc đồ thị có số đỉnh tùy ý, không thể liệt kê hết đầu vào bằng một bộ kiểm thử hữu hạn. Ta có thể chọn những trường hợp đại diện tốt, nhưng vẫn chưa kiểm tra mọi trường hợp.

### 6.2. Lỗi có thể phụ thuộc vào tổ hợp hiếm

Một lỗi có thể chỉ xuất hiện khi nhiều điều kiện đồng thời xảy ra, chẳng hạn:

- Kích thước là bội của một số cụ thể.
- Dữ liệu có đúng một phần tử trùng ở vị trí ranh giới.
- Một nhánh đệ quy chỉ được chọn khi hai tham số cùng đạt giá trị đặc biệt.
- Phép cộng chỉ tràn khi hai giá trị đều gần giới hạn kiểu dữ liệu.
- Cấu trúc cây bị lệch sâu sau một chuỗi cập nhật nhất định.

Nếu bộ sinh hoặc người thiết kế kiểm thử không tạo được tổ hợp đó, việc tăng số lần chạy có thể vẫn không phát hiện lỗi.

### 6.3. Bộ kiểm thử không chứng minh mọi đường thực thi

Một đầu vào có thể kích hoạt một đường chạy, trong khi đầu vào khác kích hoạt nhánh điều kiện, vòng lặp hoặc trạng thái khác. Đặc biệt với hệ thống có trạng thái, luồng đồng thời hoặc dữ liệu thay đổi theo thời gian, số đường thực thi có thể rất lớn.

Độ bao phủ câu lệnh hoặc nhánh cho biết phần mã nào đã được thực thi trong bộ kiểm thử. Nó không chứng minh mọi trạng thái có thể xảy ra đều an toàn, cũng không bảo đảm mọi tổ hợp điều kiện đã được kiểm tra.

## 7. Trường hợp nào kiểm thử hữu hạn có thể là đầy đủ?

Cần tránh kết luận cực đoan rằng kiểm thử hữu hạn không bao giờ có thể xác nhận tính đúng đắn. Nếu miền đầu vào thực sự hữu hạn và ta kiểm tra toàn bộ miền theo một quy trình đầy đủ, kiểm thử vét cạn có thể xác nhận hành vi trên miền đó, với các giả định về môi trường và oracle.

Ví dụ, một hàm nhận số nguyên 8 bit có miền giá trị hữu hạn. Nếu hàm chỉ nhận đúng một số nguyên 8 bit, ta có thể chạy toàn bộ các giá trị đầu vào. Với một cấu trúc đầu vào gồm nhiều trường 8 bit, số tổ hợp có thể rất lớn nhưng vẫn hữu hạn.

Để việc kiểm thử vét cạn có giá trị, cần bảo đảm:

- Đã xác định chính xác toàn bộ miền đầu vào.
- Bộ sinh thực sự liệt kê mọi phần tử trong miền, không bỏ sót.
- Mỗi đầu vào được chạy và kết quả được đối chiếu với đặc tả đáng tin cậy.
- Môi trường thực thi không có trạng thái ẩn làm thay đổi kết quả.
- Không có yếu tố ngẫu nhiên chưa được kiểm soát.

Nếu chỉ kiểm tra mọi đầu vào có độ dài tối đa 10, ta đã xác nhận miền bị giới hạn đó. Kết luận không tự mở rộng sang độ dài 11 hoặc lớn hơn.

Đây là kiểm tra vét cạn trên một miền hữu hạn hoặc kiểm chứng có giới hạn (bounded verification). Nó có thể rất hữu ích, nhưng phải ghi rõ giới hạn đã bao phủ.

## 8. Chứng minh và kiểm thử: hai lớp bằng chứng bổ sung nhau

Có thể nhìn vai trò của chúng qua bảng sau:

| Khía cạnh | Chứng minh tổng quát | Kiểm thử hữu hạn |
|---|---|---|
| Phạm vi | Mọi đầu vào trong đặc tả, nếu chứng minh hợp lệ | Những đầu vào và môi trường đã chạy |
| Mục tiêu | Xác lập mệnh đề đúng bằng lập luận | Phát hiện lỗi và quan sát hành vi |
| Kết quả thất bại | Một bước lập luận sai hoặc phản ví dụ cho chứng minh | Một lần chạy sai có thể cung cấp phản ví dụ |
| Kết quả thành công | Bảo đảm trong phạm vi giả định và mô hình | Tăng độ tin cậy trên các trường hợp đã thử |
| Giới hạn | Có thể khó xây dựng, phụ thuộc đặc tả và mô hình hóa | Có thể bỏ sót đầu vào, nhánh hoặc trạng thái |
| Đối tượng | Thuật toán, mô hình hoặc mã được chứng minh | Bản cài đặt thực tế và môi trường chạy |

Một quy trình phát triển tốt thường kết hợp cả hai:

1. Viết đặc tả để biết điều gì cần đúng.
2. Chứng minh thuật toán ở mức trừu tượng.
3. Cài đặt thuật toán.
4. Kiểm thử các ví dụ, trường hợp biên và thuộc tính.
5. Dùng fuzzing hoặc kiểm thử vi sai để tìm lỗi khó dự đoán.
6. Khi tìm được lỗi, lưu phản ví dụ và bổ sung regression test.
7. Khi sửa mã, xem lại xem chứng minh ở mức thuật toán còn áp dụng cho bản cài đặt không.

Chứng minh có thể bỏ sót lỗi trong bước chuyển từ thuật toán sang mã nguồn. Kiểm thử có thể tìm ra lỗi triển khai mà mô hình trừu tượng chưa phản ánh. Kết hợp chúng giúp tăng cả mức bảo đảm lý thuyết lẫn độ tin cậy thực tế.

## 9. Từ chứng minh thuật toán đến bảo đảm cho chương trình

Một điểm cần chú ý là chứng minh một thuật toán trên giấy không tự động chứng minh mọi bản cài đặt của thuật toán đó đều đúng.

Có thể có nhiều lớp cần xét:

- **Đặc tả:** yêu cầu của bài toán được mô tả chính xác.
- **Thuật toán:** các bước trừu tượng được chứng minh thỏa đặc tả.
- **Mã nguồn:** chương trình cài đặt đúng các bước của thuật toán.
- **Biên dịch và thực thi:** trình biên dịch, thư viện, kiểu dữ liệu và môi trường thực hiện chương trình theo giả định cần thiết.

Ví dụ, chứng minh tìm kiếm nhị phân dùng phép tính mid chính xác trên số nguyên toán học. Nhưng nếu mã nguồn tính left + right bằng kiểu số có giới hạn, phép cộng có thể tràn trước khi chia đôi. Khi đó, mã máy có thể không thực hiện đúng phép tính được chứng minh trên giấy.

Một cách viết an toàn hơn trong môi trường có nguy cơ tràn là tính mid từ hiệu, chẳng hạn:

~~~text
mid = left + floor((right - left) / 2)
~~~

Cách này vẫn cần bảo đảm right - left nằm trong miền biểu diễn hợp lệ và chỉ số được dùng đúng theo kiểu dữ liệu. Chứng minh cho thuật toán và kiểm thử trên kiểu số thực tế cần phối hợp để phát hiện khoảng cách giữa mô hình và chương trình.

Trong hệ thống quan trọng, có thể dùng kiểm chứng hình thức để chứng minh thuộc tính của mã nguồn, hợp đồng hàm hoặc mô hình trạng thái. Dù vậy, phạm vi bảo đảm vẫn phụ thuộc vào phần đã mô hình hóa và các giả định về compiler, runtime, phần cứng hoặc thư viện.

## 10. Đánh giá mức độ tin cậy của một bộ kiểm thử

Một bộ kiểm thử có giá trị không chỉ vì có nhiều trường hợp. Ta cần xem xét chất lượng của các trường hợp và cách đối chiếu.

### 10.1. Oracle có đáng tin không?

Oracle là cơ chế xác định kết quả đúng để so sánh. Có thể là kết quả được tính thủ công, một triển khai tham chiếu, một thuộc tính hoặc một quan hệ biến đổi.

Nếu oracle sai, bộ kiểm thử có thể đánh dấu chương trình đúng khi thực tế sai, hoặc đánh dấu chương trình sai khi kết quả hợp lệ. Với bài toán phức tạp, nên dùng nhiều nguồn kiểm tra độc lập khi có thể.

### 10.2. Đầu vào có bao phủ các lớp quan trọng không?

Hãy lập danh sách lớp tương đương, ranh giới, trường hợp bất thường và các nhánh điều kiện. Đối chiếu bộ kiểm thử với danh sách này để tìm khoảng trống.

### 10.3. Có kiểm tra hậu điều kiện đầy đủ không?

Không nên chỉ kiểm tra một phần kết quả. Với thuật toán sắp xếp, việc kiểm tra mảng đầu ra đã tăng dần chưa là chưa đủ; chương trình có thể làm mất hoặc nhân đôi phần tử. Cần kiểm tra cả tính thứ tự lẫn việc bảo toàn đa tập đầu vào.

### 10.4. Có tái hiện được lỗi không?

Một lỗi tốt cần được lưu cùng đầu vào, phiên bản mã, cấu hình và thông tin cần thiết để tái hiện. Sau khi sửa, trường hợp đó nên trở thành regression test. Điều này giúp phát hiện lỗi quay lại trong những thay đổi sau.

### 10.5. Có kiểm thử giới hạn tài nguyên không?

Một thuật toán có thể trả kết quả đúng trên đầu vào nhỏ nhưng tràn ngăn xếp, vượt bộ nhớ hoặc chạy quá lâu khi đầu vào lớn. Các phép thử tải và kiểm thử hiệu năng giúp tìm vấn đề vận hành, nhưng kết quả của chúng vẫn chỉ áp dụng cho workload đã đo. Phân tích độ phức tạp và chứng minh cận vẫn cần thiết để dự đoán xu hướng ở quy mô lớn hơn.

## 11. Quy trình thực tế để kết hợp chứng minh và kiểm thử

Với một thuật toán mới, có thể tiến hành theo thứ tự sau:

1. **Viết đặc tả:** xác định miền đầu vào, tiền điều kiện, kết quả và hậu điều kiện.
2. **Chọn thuộc tính cần chứng minh:** tính đúng đắn, kết thúc, bất biến hoặc cận tài nguyên.
3. **Lập chứng minh:** dùng bất biến vòng lặp, quy nạp, đại lượng giảm hoặc lập luận phù hợp.
4. **Tạo bộ kiểm thử cơ bản:** bao gồm ví dụ điển hình, đầu vào rỗng, kích thước nhỏ và trường hợp biên.
5. **Bổ sung kiểm thử theo thuộc tính:** kiểm tra các quan hệ phải luôn đúng trên đầu ra.
6. **Sinh dữ liệu đa dạng:** dùng fuzzing, kiểm thử ngẫu nhiên có seed và kiểm thử vi sai khi phù hợp.
7. **Phân tích độ bao phủ:** xem câu lệnh, nhánh, điều kiện và lớp dữ liệu nào đã được kiểm tra.
8. **Lưu phản ví dụ:** mỗi lỗi được phát hiện cần có một trường hợp tái hiện ổn định.
9. **Đối chiếu mã với chứng minh:** kiểm tra các giả định về số học, chỉ số, trạng thái và cấu trúc dữ liệu trong bản cài đặt.
10. **Ghi rõ giới hạn:** nêu miền đã chứng minh, miền đã kiểm thử và những giả định còn lại.

Khi báo cáo, cần dùng ngôn ngữ chính xác. “Đã vượt qua 500 trường hợp kiểm thử được sinh” là một kết quả có thể xác minh. “Đã chứng minh đúng” chỉ nên dùng khi có lập luận tổng quát hợp lệ trong phạm vi đặc tả.

## 12. Những ngộ nhận thường gặp

**“Chạy qua mọi test hiện có nghĩa là không còn lỗi.”** Điều đó chỉ xác nhận các trường hợp trong bộ kiểm thử. Bộ test có thể chưa chứa đầu vào kích hoạt lỗi.

**“Càng nhiều test thì càng tương đương chứng minh.”** Số lượng không thay thế lập luận bao quát. Một triệu đầu vào có thể vẫn bỏ sót một điều kiện ranh giới đơn giản.

**“Nếu chưa tìm thấy phản ví dụ thì thuật toán đúng.”** Chưa tìm thấy phản ví dụ không đồng nghĩa không tồn tại phản ví dụ.

**“Một chứng minh trên giấy bảo đảm mã nguồn đúng.”** Chứng minh thuật toán cần được liên hệ với mã thực tế. Sai khác về kiểu số, chỉ số, thứ tự đánh giá hoặc thư viện có thể làm mất giả định.

**“Độ bao phủ nhánh 100% chứng minh tính đúng đắn.”** Độ bao phủ cho biết các nhánh đã được thực thi ít nhất một lần theo cách đo. Nó không chứng minh mọi giá trị, trạng thái hoặc tương tác đều đúng.

**“Kiểm thử ngẫu nhiên không tìm ra lỗi tức là không có lỗi hiếm.”** Bộ sinh có thể ít khi hoặc không bao giờ tạo ra đầu vào cần thiết. Phân phối sinh dữ liệu ảnh hưởng trực tiếp đến khả năng phát hiện.

**“Có thể kiểm thử vét cạn mọi kích thước nhỏ rồi suy ra mọi kích thước lớn.”** Kiểm thử miền nhỏ xác nhận miền nhỏ. Muốn mở rộng kết luận cần chứng minh quy luật tổng quát.

## 13. Bài tập tự kiểm tra

**Bài 1.** Một hàm được kiểm thử đúng trên 10.000 mảng số nguyên có độ dài từ 1 đến 100. Có thể kết luận hàm đúng với mọi mảng số nguyên không? Giải thích.

**Bài 2.** Một chương trình tìm kiếm nhị phân vượt qua tất cả test trong bộ kiểm thử. Hãy nêu ba lớp đầu vào có thể còn thiếu và giải thích vì sao chúng quan trọng.

**Bài 3.** Một hàm sắp xếp trả về mảng tăng dần trên mọi test. Vì sao chỉ kiểm tra thứ tự tăng dần chưa đủ để xác nhận đặc tả sắp xếp?

**Bài 4.** Một miền đầu vào gồm tất cả số nguyên không dấu 8 bit. Trong điều kiện nào kiểm thử vét cạn có thể xác nhận hàm trên toàn bộ miền đó?

**Bài 5.** Một bộ fuzzing chạy 24 giờ mà không phát hiện lỗi. Hãy diễn đạt kết luận chính xác mà nhóm phát triển có thể báo cáo.

**Bài 6.** Hãy giải thích vì sao một phản ví dụ duy nhất có thể bác bỏ khẳng định “thuật toán đúng với mọi đầu vào hợp lệ”, trong khi hàng nghìn test thành công không đủ để xác nhận khẳng định đó trên miền vô hạn.

### Gợi ý đáp án

1. Chỉ có thể kết luận hàm đã cho kết quả đúng trên 10.000 mảng được thử. Chưa có bảo đảm cho độ dài lớn hơn 100 hoặc những mảng khác chưa được sinh.
2. Có thể thiếu mảng rỗng hoặc một phần tử, mục tiêu ở phần tử đầu/cuối hoặc đoạn còn đúng một phần tử, và trường hợp mục tiêu không tồn tại. Các trường hợp này kiểm tra điều kiện dừng và ranh giới cập nhật chỉ số.
3. Đầu ra tăng dần vẫn có thể làm mất phần tử, thêm phần tử hoặc thay đổi giá trị. Cần kiểm tra đầu ra là hoán vị của đầu vào, ngoài việc tăng dần.
4. Cần liệt kê đủ cả 256 giá trị, chạy từng giá trị, có oracle đúng cho từng kết quả và kiểm soát các trạng thái môi trường có ảnh hưởng. Kết luận chỉ áp dụng cho miền 8 bit đã xác định.
5. Có thể báo rằng fuzzing đã chạy 24 giờ trên bộ sinh, cấu hình và seed đã ghi nhận mà chưa tìm thấy lỗi. Không thể kết luận không tồn tại lỗi.
6. Mệnh đề phổ quát sai chỉ cần một trường hợp làm mệnh đề thành sai. Các test thành công xác nhận từng trường hợp đã thử; trên miền vô hạn luôn có thể còn một đầu vào chưa thử.

## Kết luận

Kiểm thử hữu hạn và chứng minh tổng quát tạo ra hai loại bằng chứng khác nhau. Kiểm thử quan sát chương trình trên những đầu vào cụ thể, rất hữu ích để tìm phản ví dụ và phát hiện lỗi triển khai. Chứng minh dùng lập luận về cấu trúc thuật toán để xác lập tính đúng đắn trên toàn bộ miền được đặc tả.

Một bộ kiểm thử tốt có thể làm tăng đáng kể độ tin cậy, nhưng số lần chạy không thay thế được lập luận phổ quát. Ngược lại, chứng minh thuật toán cũng cần được kết nối với mã nguồn và môi trường thực thi. Khi đặc tả rõ ràng, chứng minh chặt chẽ, kiểm thử có chủ đích và phản ví dụ được lưu lại, ta có cơ sở vững chắc hơn để đánh giá một giải pháp theo cả tính đúng đắn lẫn khả năng vận hành.
