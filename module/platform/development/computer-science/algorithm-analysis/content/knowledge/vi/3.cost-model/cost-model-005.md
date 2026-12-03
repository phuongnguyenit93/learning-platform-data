# Mô hình chỉ dựa trên phép so sánh

Khi phân tích thuật toán, ta cần một cách đo chi phí đủ rõ để so sánh các cách giải khác nhau. Một lựa chọn là **mô hình chỉ dựa trên phép so sánh** (comparison model): xem phép so sánh giữa các khóa là thao tác cơ bản và đếm số lần thuật toán phải so sánh chúng.

Mô hình này đặc biệt hữu ích khi phân tích thuật toán sắp xếp và tìm kiếm. Nó giúp ta chứng minh những giới hạn mà mọi thuật toán thuộc cùng mô hình đều phải chịu, ngay cả khi chưa biết cách cài đặt cụ thể. Chẳng hạn, ta có thể chứng minh rằng một thuật toán sắp xếp tổng quát chỉ dùng so sánh cần ít nhất bậc \(n\log n\) phép so sánh trong trường hợp xấu nhất.

Trong module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, mô hình phép so sánh là một phần của việc xây dựng mô hình chi phí: ta xác định thao tác nào được tính, kích thước đầu vào là gì, rồi dùng số thao tác đó để phân tích cận trên và cận dưới. Kết quả chỉ có ý nghĩa khi các giả định của mô hình phù hợp với bài toán đang xét.

## 1. Mô hình phép so sánh là gì?

Giả sử đầu vào là một dãy khóa:

\[
A=(a_1,a_2,\ldots,a_n).
\]

Thuật toán có thể so sánh hai khóa và nhận kết quả theo quan hệ thứ tự, thường là:

- \(a_i<a_j\);
- \(a_i=a_j\);
- \(a_i>a_j\).

Mô hình tập trung đếm số phép so sánh khóa. Các thao tác như tính chỉ số, gán biến, hoán đổi phần tử, truy cập mảng và điều khiển vòng lặp thường không được tính vào đại lượng chính đang nghiên cứu. Ta có thể xem chúng là chi phí phụ hoặc phân tích riêng nếu chúng đáng kể.

Điều này không có nghĩa các thao tác còn lại không tốn thời gian trên máy thật. Đây là một phép trừu tượng hóa có chủ đích: nó cô lập số lần thuật toán cần thu thập thông tin về thứ tự tương đối giữa các khóa.

Ví dụ, trong thuật toán sắp xếp, câu lệnh:

~~~python
if a[i] < a[j]:
    ...
~~~

thực hiện một phép so sánh khóa. Ngược lại, phép gán **i = i + 1** không phải phép so sánh giữa hai khóa, nên không được tính vào số phép so sánh của mô hình này.

### Kích thước đầu vào và hàm chi phí

Với thuật toán \(\mathcal{A}\), ký hiệu:

\[
C_{\mathcal{A}}(x)=\text{số phép so sánh khóa khi chạy trên đầu vào }x.
\]

Nếu chỉ xét kích thước \(n\), ta thường quan tâm các trường hợp:

- **Trường hợp xấu nhất:** \(C_{\mathrm{worst}}(n)=\max_{|x|=n} C_{\mathcal{A}}(x)\).
- **Trường hợp tốt nhất:** \(C_{\mathrm{best}}(n)=\min_{|x|=n} C_{\mathcal{A}}(x)\).
- **Trường hợp trung bình:** kỳ vọng số phép so sánh theo một phân phối đầu vào đã xác định.

Nếu thuật toán có yếu tố ngẫu nhiên, ta có thể phân tích số phép so sánh kỳ vọng theo cả đầu vào lẫn các lựa chọn ngẫu nhiên của thuật toán. Cần nêu rõ phân phối hoặc cách lấy kỳ vọng; “trung bình” không có ý nghĩa duy nhất nếu chưa xác định tập đầu vào và xác suất của chúng.

## 2. Ví dụ đếm phép so sánh trong Insertion Sort

Insertion Sort duy trì một đoạn đầu đã được sắp xếp. Ở mỗi bước, thuật toán lấy phần tử kế tiếp và dịch các phần tử lớn hơn sang phải để chèn phần tử đó vào đúng vị trí.

~~~text
for i = 1 đến n - 1:
    key = A[i]
    j = i - 1
    while j >= 0 và A[j] > key:
        A[j + 1] = A[j]
        j = j - 1
    A[j + 1] = key
~~~

Ta chỉ đếm phép so sánh giữa khóa A[j] và key. Kiểm tra j >= 0 là kiểm tra chỉ số, không phải phép so sánh khóa.

**Trường hợp tốt nhất:** dãy đã được sắp xếp tăng dần. Với mỗi giá trị i, phép so sánh A[i-1] > key thất bại ngay. Có một phép so sánh khóa cho mỗi vòng ngoài, tổng cộng:

\[
C_{\mathrm{best}}(n)=n-1=\Theta(n).
\]

**Trường hợp xấu nhất:** dãy được sắp xếp giảm dần và các khóa phân biệt. Khi chèn phần tử ở vị trí i, nó phải được so sánh với tất cả i phần tử đứng trước. Tổng số phép so sánh là:

\[
C_{\mathrm{worst}}(n)=1+2+\cdots+(n-1)
=\frac{n(n-1)}{2}
=\Theta(n^2).
\]

Ví dụ với \(n=5\), dãy đã tăng dần cần 4 phép so sánh khóa; dãy giảm dần cần \(1+2+3+4=10\) phép so sánh. Cùng một thuật toán có chi phí khác nhau theo thứ tự đầu vào.

Ví dụ này cho thấy khi dùng mô hình phép so sánh, ta phải chỉ rõ điều kiện của đầu vào và trường hợp phân tích. Chỉ ghi “Insertion Sort có \(O(n^2)\)” là mô tả cận trên quen thuộc cho trường hợp xấu nhất; nó chưa cho biết thuật toán có thể chạy nhanh hơn đáng kể trên dữ liệu gần như đã sắp xếp.

## 3. Cây quyết định: mô tả mọi kết quả so sánh

Để chứng minh cận dưới cho thuật toán so sánh, ta dùng **cây quyết định** (decision tree).

Trong cây quyết định:

- Mỗi nút trong biểu diễn một phép so sánh giữa hai khóa.
- Mỗi nhánh biểu diễn một kết quả có thể xảy ra của phép so sánh.
- Mỗi lá biểu diễn kết luận mà thuật toán đưa ra sau chuỗi so sánh đó.

Với các khóa phân biệt, phép so sánh hai khóa chỉ có hai kết quả có thể xảy ra: nhỏ hơn hoặc lớn hơn. Vì vậy, cây có thể được xem là cây nhị phân. Nếu xét cả trường hợp hai khóa bằng nhau, một nút có thể có ba kết quả; lập luận cận dưới vẫn có thể dựa trên tập đầu vào gồm các khóa phân biệt, nơi chỉ còn hai kết quả.

Chiều cao của cây là số phép so sánh lớn nhất trên một đường đi từ gốc đến lá. Do đó, chiều cao chính là số phép so sánh trong trường hợp xấu nhất của thuật toán.

Một thuật toán đúng phải phân biệt đủ các tình huống đầu vào dẫn đến những kết quả khác nhau. Nếu hai tình huống cần hai kết quả khác nhau lại đi đến cùng một lá, thuật toán không thể trả lời đúng cho cả hai.

## 4. Cận dưới cho bài toán sắp xếp bằng so sánh

Xét bài toán sắp xếp \(n\) khóa phân biệt theo thứ tự tăng dần. Có \(n!\) thứ tự tương đối có thể có của các khóa đầu vào. Mỗi thứ tự tương đối yêu cầu một kết quả sắp xếp tương ứng.

Trong cây quyết định của một thuật toán sắp xếp đúng:

- Mỗi lá phải xác định được thứ tự tương đối của đầu vào.
- Hai hoán vị khác nhau không thể dùng chung một lá, vì chúng đòi hỏi thứ tự đầu ra khác nhau.
- Vì có \(n!\) hoán vị, cây phải có ít nhất \(n!\) lá.

Một cây nhị phân có chiều cao \(h\) có nhiều nhất \(2^h\) lá. Do đó:

\[
2^h\ge n!
\]

và suy ra:

\[
h\ge \log_2(n!).
\]

Dùng xấp xỉ Stirling:

\[
\log_2(n!)=n\log_2 n-(\log_2 e)n+O(\log n).
\]

Vì vậy:

\[
\boxed{h=\Omega(n\log n)}.
\]

Đây là **cận dưới trong trường hợp xấu nhất**: mọi thuật toán sắp xếp chỉ dựa trên so sánh khóa đều cần ít nhất bậc \(n\log n\) phép so sánh trên một số đầu vào kích thước \(n\). Ta không thể tạo ra thuật toán sắp xếp tổng quát có số phép so sánh trường hợp xấu nhất \(o(n\log n)\) trong mô hình này.

### Ý nghĩa của cận dưới

Cận dưới không khẳng định mọi thuật toán sắp xếp đều có đúng \(n\log n\) phép so sánh. Nó nói rằng không thuật toán nào trong mô hình có thể tránh được mức tăng trưởng ít nhất đó trong trường hợp xấu nhất.

Merge Sort có cận trên \(O(n\log n)\) phép so sánh trong trường hợp xấu nhất. Kết hợp với cận dưới vừa chứng minh, ta có thể kết luận số phép so sánh trường hợp xấu nhất của Merge Sort là:

\[
\Theta(n\log n).
\]

Vì thế Merge Sort đạt tối ưu tiệm cận theo tiêu chí số phép so sánh trong mô hình này. Heap Sort cũng đạt cận trên \(O(n\log n)\) trong trường hợp xấu nhất. Kết luận tối ưu đang nói về số phép so sánh; các tiêu chí như bộ nhớ phụ, tính ổn định, truy cập dữ liệu và thời gian thực tế vẫn cần được đánh giá riêng.

## 5. Cận dưới cho tìm kiếm trên dãy đã sắp xếp

Giả sử có \(n\) khóa phân biệt đã được sắp xếp và ta cần tìm khóa \(x\). Thuật toán phải xác định một trong các khả năng:

- \(x\) bằng phần tử thứ nhất;
- \(x\) bằng phần tử thứ hai;
- ...
- \(x\) bằng phần tử thứ \(n\);
- \(x\) nằm trong một trong \(n+1\) khoảng giữa, trước hoặc sau các khóa, tức là không có trong dãy.

Như vậy có \(2n+1\) tình huống cần phân biệt: \(n\) trường hợp tìm thấy một khóa và \(n+1\) khoảng mà khóa cần tìm có thể nằm giữa các phần tử. Mỗi khoảng vắng mặt cần một lá riêng: kết quả của các phép so sánh với những khóa cố định giới hạn tập giá trị có thể đi đến một lá thành một khoảng liên tục; không thể gộp hai khoảng nằm ở hai phía của một khóa đã lưu vào cùng một lá, vì tại chính khóa đó thuật toán phải trả về chỉ số tìm thấy.

Mỗi phép so sánh giữa \(x\) và một khóa có tối đa ba kết quả: nhỏ hơn, bằng hoặc lớn hơn. Một cây có chiều cao \(h\) và tối đa ba nhánh tại mỗi nút có nhiều nhất \(3^h\) lá.

Do đó:

\[
3^h\ge 2n+1
\quad\Rightarrow\quad
h\ge \log_3(2n+1)=\Omega(\log n).
\]

Tìm kiếm nhị phân sử dụng \(O(\log n)\) phép so sánh trong trường hợp xấu nhất. Vì có cận dưới \(\Omega(\log n)\), tìm kiếm nhị phân là tối ưu tiệm cận theo số phép so sánh đối với bài toán tìm kiếm này.

Cận dưới phụ thuộc vào yêu cầu đầu ra và giả định dữ liệu. Nếu bài toán chỉ cần trả lời một câu hỏi khác, dữ liệu có cấu trúc bổ sung, hoặc thuật toán được phép dùng một phép truy cập đặc biệt, ta cần mô hình lại trước khi áp dụng kết luận.

## 6. Khi nào cận dưới phép so sánh được áp dụng?

Cận dưới \(\Omega(n\log n)\) ở trên áp dụng cho các thuật toán sắp xếp tổng quát mà thông tin về khóa chỉ được thu thập thông qua phép so sánh. Nó không phải cận dưới cho mọi thuật toán sắp xếp trong mọi mô hình tính toán.

Một số thuật toán khai thác cấu trúc miền khóa để làm việc ngoài mô hình so sánh:

| Thuật toán | Thông tin hoặc giả định được khai thác | Chi phí điển hình |
|---|---|---|
| Counting Sort | Khóa là số nguyên trong miền nhỏ, biết giới hạn miền giá trị. | \(O(n+k)\), với \(k\) là số giá trị có thể có. |
| Radix Sort | Khóa có biểu diễn theo chữ số hoặc nhóm bit với số lượt xử lý xác định. | \(O(d(n+b))\) với \(d\) lượt và cơ số \(b\), trong mô hình xử lý chữ số phù hợp. |
| Bucket Sort | Dữ liệu có phân phối thuận lợi để phân tán vào các nhóm. | Có thể đạt thời gian kỳ vọng tuyến tính dưới giả định phân phối thích hợp. |

Các thuật toán này sử dụng phép đếm, truy cập theo giá trị, chữ số hoặc cấu trúc phân phối. Vì chúng có thêm khả năng xử lý thông tin ngoài quan hệ thứ tự giữa từng cặp khóa, cận dưới của cây quyết định so sánh không trực tiếp áp dụng.

Ví dụ, nếu cần sắp xếp \(n\) số nguyên trong miền từ \(0\) đến \(k-1\), Counting Sort có thể đếm số lần xuất hiện của từng giá trị rồi dựng lại dãy. Khi \(k=O(n)\), thời gian \(O(n+k)\) là \(O(n)\), nhanh hơn \(O(n\log n)\). Điều này không mâu thuẫn với cận dưới: thuật toán đang khai thác miền giá trị nguyên bị giới hạn, chứ không chỉ so sánh các khóa.

Khi một thuật toán được tuyên bố có thời gian tuyến tính cho bài toán sắp xếp, hãy kiểm tra nó có giả định miền khóa, độ dài khóa, phân phối dữ liệu hoặc phép toán đặc biệt nào hay không. Những giả định đó quyết định thuật toán có nằm trong mô hình so sánh hay không.

## 7. Những giới hạn của mô hình

Mô hình phép so sánh rất hữu ích để chứng minh cận dưới, nhưng không mô tả toàn bộ chi phí thực thi.

**Một phép so sánh có thể không có chi phí cố định.** So sánh hai số nguyên máy thường có thể xem là \(O(1)\). Nhưng so sánh hai chuỗi có thể phải đọc nhiều ký tự trước khi tìm thấy vị trí khác nhau. Nếu mỗi khóa có độ dài tối đa \(L\), chi phí của một phép so sánh chuỗi có thể lên đến \(O(L)\). Khi đó, số phép so sánh và thời gian thực tế là hai đại lượng khác nhau.

**Di chuyển dữ liệu có thể chi phối thời gian.** Một thuật toán có ít phép so sánh nhưng phải sao chép nhiều phần tử có thể chạy chậm hơn thuật toán có số so sánh lớn hơn nhưng truy cập dữ liệu hiệu quả. Với dữ liệu nằm trên đĩa hoặc thiết bị lưu trữ ngoài, số lần đọc và ghi khối dữ liệu có thể quan trọng hơn số phép so sánh khóa.

**Mô hình không tự phản ánh bộ nhớ và khả năng song song.** Hai thuật toán có cùng tổng số phép so sánh có thể khác nhau về bộ nhớ phụ, số bước phụ thuộc tuần tự và khả năng thực hiện nhiều phép so sánh đồng thời. Trong phân tích song song, cần phân biệt tổng công việc (work) với độ sâu hoặc thời gian phụ thuộc (span/depth).

**Cận dưới chỉ có ý nghĩa trong phạm vi giả định.** Cận dưới của sắp xếp bằng so sánh không nói rằng mọi bài toán xử lý thứ tự đều cần \(n\log n\), cũng không cấm các thuật toán dùng miền khóa hữu hạn hoặc phép toán mạnh hơn.

Vì vậy, trong một phân tích hoàn chỉnh, ta có thể dùng mô hình phép so sánh để nghiên cứu giới hạn thông tin, rồi bổ sung mô hình RAM, mô hình I/O, phân tích bộ nhớ hoặc đo thực nghiệm để đánh giá chi phí triển khai.

## 8. Cách sử dụng mô hình khi phân tích thuật toán

Khi áp dụng mô hình phép so sánh, hãy làm rõ các bước sau:

1. **Xác định bài toán và miền dữ liệu.** Khóa có phân biệt không? Có thể trùng nhau không? Dữ liệu có được sắp xếp sẵn không? Miền giá trị có bị giới hạn không?
2. **Xác định phép so sánh được phép.** Thuật toán chỉ được hỏi quan hệ thứ tự giữa hai khóa hay còn được dùng phép toán khác trên biểu diễn khóa?
3. **Định nghĩa đại lượng cần đếm.** Ghi rõ đang đếm phép so sánh khóa, số phép so sánh trong trường hợp xấu nhất, tốt nhất hay kỳ vọng.
4. **Phân tích thuật toán cụ thể.** Đếm số phép so sánh theo cấu trúc vòng lặp hoặc đệ quy, rồi biểu diễn bằng ký pháp tiệm cận.
5. **Tìm cận dưới.** Với bài toán sắp xếp hoặc tìm kiếm, có thể dùng cây quyết định để đếm số kết quả khác nhau mà thuật toán phải phân biệt.
6. **So sánh cận trên và cận dưới.** Nếu thuật toán có cận trên cùng bậc với cận dưới trong mô hình, nó đạt tối ưu tiệm cận theo đại lượng đang xét.
7. **Kiểm tra mô hình có phù hợp triển khai không.** Nếu khóa dài, chi phí I/O lớn, bộ nhớ hạn chế hoặc có thể xử lý song song, hãy bổ sung mô hình chi phí tương ứng.

Mô hình chỉ dựa trên phép so sánh cho ta một cách nhìn rõ ràng về lượng thông tin thuật toán cần thu thập để giải bài toán. Cây quyết định biến trực giác đó thành chứng minh cận dưới: số kết quả khác nhau mà thuật toán phải phân biệt quyết định độ sâu cần thiết của cây. Khi hiểu đúng phạm vi áp dụng, ta có thể dùng mô hình để đánh giá thuật toán, chứng minh tính tối ưu và nhận biết khi nào một thuật toán nhanh hơn nhờ khai thác thêm cấu trúc của dữ liệu.
