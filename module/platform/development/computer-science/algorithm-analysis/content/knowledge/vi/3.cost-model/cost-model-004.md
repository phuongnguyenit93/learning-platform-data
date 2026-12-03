# Chi phí đơn vị và khi nào giả định hằng số không còn phù hợp

Phân tích độ phức tạp thường đếm số phép toán cơ bản và giả định mỗi phép toán có chi phí hằng số. Giả định này giúp ta tập trung vào cách số bước tăng theo kích thước đầu vào, nhưng nó chỉ chính xác trong một mô hình tính toán đã xác định. Một phép cộng hai số nguyên có độ dài cố định có thể được xem là một thao tác đơn vị; phép cộng hai số nguyên hàng triệu bit thì không thể được xem như cùng một lượng công việc.

Vì vậy, trước khi đếm phép toán, cần xác định **đơn vị chi phí**: thao tác nào được tính là một bước, dữ liệu có kích thước ra sao, và tài nguyên nào đang được đo. Khi dữ liệu lớn, toán hạng có độ dài biến đổi, hoặc dữ liệu phải đi qua các tầng lưu trữ và mạng, mô hình đơn vị đơn giản có thể che khuất phần chi phí chi phối thời gian thực hiện.

## 1. Mô hình chi phí đơn vị

Trong mô hình chi phí đơn vị (unit-cost model), mỗi thao tác cơ bản được quy ước có chi phí bằng một đơn vị, bất kể giá trị cụ thể của toán hạng. Các thao tác thường được xem là cơ bản gồm:

- Gán một giá trị vào biến.
- Cộng, trừ hoặc so sánh các số có kích thước cố định.
- Đọc hoặc ghi một ô mảng bằng chỉ số.
- Rẽ nhánh theo một điều kiện.
- Truy cập một trường dữ liệu có kích thước cố định.

Nếu thuật toán thực hiện \(k(n)\) thao tác cơ bản trên đầu vào kích thước \(n\), chi phí của thuật toán trong mô hình này là:

\[
T(n)=\sum_{i=1}^{k(n)}1=k(n)
\]

Ví dụ, vòng lặp sau thực hiện một phép cộng và một phép gán cho mỗi lần lặp:

    sum = 0
    for i = 1 to n:
        sum = sum + a[i]

Nếu truy cập phần tử mảng theo chỉ số, phép cộng và phép gán đều có chi phí đơn vị, thời gian chạy là \(\Theta(n)\). Nếu chỉ xét số lần truy cập mảng, thuật toán cũng đọc đúng \(n\) phần tử.

“Hằng số” ở đây có nghĩa là chi phí không tăng theo tham số kích thước đầu vào trong mô hình đã chọn. Nó không có nghĩa mỗi thao tác trên phần cứng luôn mất đúng cùng một số nano giây. Bộ nhớ đệm, phân nhánh, tải hệ thống, trình biên dịch và nhiều yếu tố khác có thể làm thời gian thực tế thay đổi.

## 2. Mô hình RAM và giới hạn của thao tác hằng số

Mô hình RAM (Random Access Machine) trừu tượng hóa máy tính thành bộ xử lý thao tác trên các từ nhớ. Trong mô hình RAM đơn giản, một số phép toán trên từ máy và truy cập một ô nhớ được tính là \(O(1)\). Mô hình này hữu ích khi dữ liệu và kết quả trung gian nằm trong các từ có độ dài cố định hoặc được giả định đủ lớn cho các giá trị đang xét.

Một phiên bản thường dùng trong phân tích thuật toán là word-RAM. Gọi \(w\) là số bit trong một từ máy. Nếu \(w=\Theta(\log n)\), một từ có thể chứa chỉ số của \(O(n)\) phần tử hoặc một số nguyên có giá trị đa thức theo \(n\). Các thao tác được mô hình hóa trên một từ như đọc, ghi, so sánh, phép toán bit và thường cả phép cộng có thể được tính \(O(1)\), tùy tập thao tác mà mô hình quy định.

Giả định này có phạm vi:

- Một toán hạng phải vừa trong số từ mà mô hình cho phép thao tác.
- Chỉ số truy cập phải biểu diễn được bằng từ máy.
- Kết quả trung gian không được âm thầm tăng lên thành số lượng bit tùy ý mà vẫn tính như một thao tác.
- Cần nêu rõ mô hình có tính phép nhân, chia, dịch bit hoặc phép toán số học nào là thao tác đơn vị.

Khi dùng word-RAM, hãy nêu rõ độ rộng từ hoặc giả định rằng các số đang xử lý vừa trong một từ. Nếu số nguyên có thể dài tùy ý, cần tính thêm chi phí theo số bit của chúng.

## 3. Khi toán hạng có độ dài biến đổi

Một phép toán số học trên số nguyên lớn không nhất thiết có chi phí hằng số. Gọi \(b\) là số bit cần để biểu diễn một toán hạng. Khi \(b\) tăng theo kích thước đầu vào, chi phí xử lý số đó cũng có thể tăng.

### Cộng và so sánh số nguyên lớn

Để cộng hai số nguyên không âm có tối đa \(b\) bit, thuật toán cộng nhị phân phải xử lý các bit từ thấp lên cao và truyền bit nhớ. Vì vậy, phép cộng có chi phí \(O(b)\). So sánh hai số nguyên lớn có thể cần kiểm tra độ dài rồi lần lượt so sánh các bit; trong trường hợp xấu nhất, chi phí cũng là \(O(b)\).

Nếu hai toán hạng có độ dài lần lượt là \(b_1\) và \(b_2\), có thể viết cận cộng tổng quát là \(O(\max(b_1,b_2))\).

### Nhân số nguyên lớn

Với cách nhân phổ thông theo từng chữ số nhị phân, nhân hai số \(b\) bit cần \(O(b^2)\) thao tác bit. Các thuật toán nhân nhanh có thể cải thiện tốc độ tăng trưởng; vì vậy trong phân tích tổng quát, đôi khi ký hiệu \(M(b)\) để chỉ chi phí nhân hai số \(b\) bit bằng thuật toán đang xét.

Điểm quan trọng là một phép nhân số nguyên lớn không thể tự động tính là \(O(1)\). Nếu thuật toán thực hiện \(n\) phép nhân và mỗi phép nhân xử lý số có \(b(n)\) bit, phần chi phí số học có thể là \(O(n\,M(b(n)))\), thay vì chỉ \(O(n)\).

### Ví dụ: tính tổng các số rất lớn

Giả sử có \(n\) số nguyên, mỗi số dài tối đa \(b\) bit. Tổng của chúng có thể cần đến \(b+\lceil\log_2 n\rceil\) bit. Cộng tuần tự cần \(n-1\) phép cộng; mỗi phép cộng xử lý tối đa \(O(b+\log n)\) bit, nên cận tổng quát là \(O(n(b+\log n))\) thao tác bit. Khi \(b=\Omega(\log n)\), cận này rút gọn thành \(O(nb)\). Nếu chỉ đếm số phép cộng như thao tác đơn vị, kết quả là \(O(n)\), nhưng kết quả này bỏ qua độ dài của toán hạng.

Hai kết quả không mâu thuẫn. Chúng trả lời hai câu hỏi theo hai mô hình khác nhau:

| Mô hình | Đơn vị được đếm | Cận cho ví dụ |
|---|---|---:|
| Chi phí đơn vị | Số phép cộng số nguyên | \(O(n)\) |
| Chi phí bit | Số thao tác trên bit | \(O(n(b+\log n))\) |

Nếu độ dài \(b\) bị chặn bởi hằng số, hai cách phân tích chỉ khác nhau ở một hệ số hằng số. Nếu \(b\) tăng theo \(n\), bỏ qua \(b\) có thể làm sai bậc tăng trưởng.

## 4. Đầu vào có cấu trúc phức tạp hơn một tham số

Không phải mọi đầu vào đều được mô tả đầy đủ bằng một số \(n\). Một thuật toán có thể xử lý \(n\) phần tử, mỗi phần tử là một chuỗi dài tối đa \(L\), hoặc một đồ thị có \(V\) đỉnh và \(E\) cạnh. Khi đó, cần dùng các tham số phản ánh kích thước thực sự của dữ liệu.

### Chuỗi ký tự

So sánh hai chuỗi có thể dừng ngay tại ký tự khác nhau đầu tiên. Tuy nhiên, trong trường hợp xấu nhất, hai chuỗi giống nhau hoặc chỉ khác ở ký tự cuối, nên cần đọc đến \(L\) ký tự. Vì vậy, phép so sánh chuỗi dài \(L\) có chi phí \(O(L)\), chứ không phải luôn là \(O(1)\).

Nếu sắp xếp \(n\) chuỗi, số lần so sánh có thể là \(O(n\log n)\), nhưng mỗi lần so sánh còn có chi phí phụ thuộc độ dài chuỗi. Với độ dài tối đa \(L\), một cận đơn giản là \(O(nL\log n)\). Cận thực tế phụ thuộc phân bố độ dài, tiền tố chung và cách triển khai thuật toán sắp xếp.

Tương tự, tính mã băm (hash) của một chuỗi thường phải đọc toàn bộ chuỗi, nên tốn \(O(L)\). Tra cứu bảng băm có thể có số lần dò kỳ vọng \(O(1)\) theo mô hình phù hợp, nhưng chi phí tính mã băm và so sánh khóa vẫn phụ thuộc kích thước khóa.

### Đồ thị

Với đồ thị biểu diễn bằng danh sách kề, duyệt BFS hoặc DFS có thời gian \(O(V+E)\), vì thuật toán xử lý các đỉnh và cạnh theo số lượng của chúng. Chỉ dùng \(V\) làm tham số sẽ không mô tả đủ chi phí khi số cạnh thay đổi đáng kể.

Nếu nhãn đỉnh là số nguyên lớn hoặc mỗi cạnh mang một chuỗi nhãn dài, việc đọc và so sánh nhãn còn tạo ra chi phí theo số bit hoặc độ dài chuỗi. Khi đó, \(O(V+E)\) thường mô tả số thao tác trên cấu trúc đồ thị trong giả định nhãn có kích thước cố định; cần bổ sung chi phí xử lý nhãn nếu giả định này không đúng.

### Dữ liệu có kích thước khác nhau

Với một tập bản ghi, có thể cần phân biệt:

- \(n\): số lượng bản ghi.
- \(L_i\): độ dài của bản ghi thứ \(i\).
- \(N=\sum_{i=1}^{n}L_i\): tổng số ký tự hoặc byte của dữ liệu.
- \(B\): kích thước một khối truyền hoặc đọc.

Một thao tác quét toàn bộ dữ liệu thường tốn \(O(N)\) thời gian theo số ký tự/byte, dù số bản ghi chỉ là \(n\). Mô hình hóa đầu vào bằng tổng kích thước dữ liệu giúp tránh đánh giá thấp chi phí đọc, phân tích cú pháp và sao chép.

## 5. Khi dữ liệu không nằm vừa trong bộ nhớ chính

Mô hình RAM thường giả định truy cập bộ nhớ có chi phí đơn vị. Máy tính thực tế có nhiều tầng lưu trữ: thanh ghi, cache, RAM, SSD hoặc ổ đĩa mạng. Khi dữ liệu lớn hơn RAM, thuật toán phải chuyển các khối dữ liệu giữa bộ nhớ chính và thiết bị lưu trữ. Số lần chuyển khối có thể chi phối hiệu năng.

### Mô hình I/O hoặc external-memory

Trong mô hình I/O, gọi:

- \(M\) là dung lượng bộ nhớ chính có thể giữ dữ liệu đang xử lý.
- \(B\) là số phần tử trong một khối được đọc hoặc ghi trong một lần I/O.
- \(N\) là số phần tử của dữ liệu.

Một lần chuyển một khối giữa bộ nhớ chính và lưu trữ ngoài được tính là một phép I/O. Thuật toán được đánh giá theo số phép I/O, bên cạnh hoặc thay cho số phép toán CPU.

Nếu chỉ quét tuần tự \(N\) phần tử, số khối cần đọc xấp xỉ:

\[
\Theta\left(\left\lceil\frac{N}{B}\right\rceil\right)
=\Theta(N/B)
\]

Vì một lần đọc có thể lấy về cả khối, quét tuần tự có thể hiệu quả hơn nhiều lần truy cập rời rạc dù cả hai cùng chạm đến \(N\) phần tử.

Sắp xếp dữ liệu ngoài bộ nhớ thường cần nhiều lượt đọc ghi. Với mô hình external-memory tiêu chuẩn và các giả định phù hợp, số I/O của sắp xếp so sánh tối ưu có dạng:

\[
\Theta\left(\frac{N}{B}\log_{M/B}\frac{N}{B}\right)
\]

Biểu thức trên mô tả số lần chuyển khối theo mô hình, không phải số phép so sánh CPU. Nó cho thấy kích thước bộ nhớ \(M\) và khối \(B\) ảnh hưởng đến thiết kế thuật toán.

### Cache và truy cập không tuần tự

Ngay cả khi toàn bộ dữ liệu vừa trong RAM, thứ tự truy cập vẫn có thể ảnh hưởng mạnh đến số cache miss. Duyệt mảng liên tiếp thường tận dụng tính cục bộ không gian: một lần nạp cache line mang theo các phần tử lân cận. Truy cập theo con trỏ ngẫu nhiên có thể khiến mỗi lần đọc phải chờ một cache line khác.

Do đó, hai thuật toán có cùng số phép toán tiệm cận có thể có thời gian thực nghiệm rất khác nhau. Phân tích cache-aware hoặc cache-oblivious bổ sung cách nhìn về luồng dữ liệu và số lần truy cập các tầng nhớ.

## 6. Chi phí truyền thông trong hệ thống phân tán

Trong thuật toán phân tán, một thao tác gửi thông điệp không có chi phí cố định độc lập với kích thước thông điệp và trạng thái mạng. Một mô hình đơn giản thường tách:

- \(\alpha\): độ trễ khởi tạo hoặc chi phí cố định cho một thông điệp.
- \(\beta\): chi phí truyền mỗi byte hoặc mỗi đơn vị dữ liệu.
- \(m\): kích thước thông điệp.

Chi phí truyền một thông điệp có thể được mô hình hóa là:

\[
T_{\text{message}}=\alpha+\beta m
\]

Nếu một thuật toán gửi \(q\) thông điệp có kích thước lần lượt \(m_1,\ldots,m_q\), tổng chi phí truyền thông theo mô hình này là:

\[
T_{\text{comm}}=q\alpha+\beta\sum_{i=1}^{q}m_i
\]

Mô hình này vẫn là một phép xấp xỉ: độ trễ có thể thay đổi do tắc nghẽn, định tuyến, cạnh tranh băng thông và lỗi truyền. Tuy nhiên, tách số thông điệp khỏi tổng lượng dữ liệu giúp thấy vì sao nhiều thông điệp nhỏ có thể tốn thời gian hơn một vài thông điệp lớn có cùng tổng kích thước.

Khi phân tích thuật toán song song hoặc phân tán, cần xem xét ít nhất tổng công việc tính toán, thời gian trên mỗi bộ xử lý, lượng dữ liệu trao đổi và số lượt đồng bộ. Chỉ đếm phép toán CPU có thể bỏ sót phần chi phí chi phối.

## 7. Mô hình chi phí có trọng số

Không phải mọi thao tác đều có cùng mức chi phí. Trong mô hình có trọng số (weighted-cost model), mỗi loại thao tác \(i\) được gán chi phí \(c_i\), và thuật toán thực hiện thao tác đó \(k_i(n)\) lần. Tổng chi phí được tính:

\[
T(n)=\sum_i c_i\,k_i(n)
\]

Ví dụ, trong một thuật toán xử lý dữ liệu, có thể gán trọng số riêng cho:

- Phép tính số học.
- Truy cập bộ nhớ.
- Đọc hoặc ghi khối dữ liệu.
- So sánh chuỗi.
- Gửi thông điệp và đồng bộ.

Nếu các trọng số \(c_i\) là hằng số độc lập với \(n\), mô hình có trọng số thường cho cùng bậc tiệm cận với mô hình đơn vị khi số loại thao tác hữu hạn. Tuy nhiên, mô hình có trọng số giúp dự đoán tốt hơn khi một thao tác đắt hơn đáng kể so với thao tác khác.

Nếu chi phí của một loại thao tác phụ thuộc kích thước toán hạng hoặc trạng thái hệ thống, \(c_i\) không còn là hằng số. Khi đó, phải thay \(c_i\) bằng hàm chi phí, ví dụ \(c_i(b)\) cho số bit \(b\), hoặc tách thao tác thành các bước nhỏ hơn.

## 8. Ví dụ so sánh hai cách phân tích

Xét việc tìm một khóa trong danh sách \(n\) chuỗi, mỗi chuỗi dài tối đa \(L\). Thuật toán lần lượt so sánh khóa cần tìm với từng phần tử và dừng khi tìm thấy.

Trong mô hình coi một phép so sánh chuỗi là đơn vị, số lần so sánh tối đa là \(n\), nên ta viết \(O(n)\). Nhưng nếu chuỗi có thể dài \(L\), mỗi phép so sánh tốn \(O(L)\) trong trường hợp xấu nhất. Khi đó, chi phí theo số ký tự là:

\[
T(n,L)=O(nL)
\]

Nếu các chuỗi có độ dài khác nhau \(L_1,\ldots,L_n\), một cận theo tổng độ dài là \(O(\sum_i L_i)\) cho việc so sánh với toàn bộ phần tử, cộng thêm chi phí đọc khóa truy vấn tùy cách cài đặt. Cận này mô tả dữ liệu thực tế sát hơn khi độ dài chuỗi chênh lệch lớn.

| Câu hỏi | Mô hình phù hợp | Kết quả |
|---|---|---|
| Có bao nhiêu phần tử cần thử? | Đếm phép so sánh chuỗi như một thao tác | \(O(n)\) |
| Cần đọc tối đa bao nhiêu ký tự? | Chi phí theo độ dài chuỗi | \(O(nL)\) |
| Dữ liệu nằm ngoài RAM và đọc theo khối? | Mô hình I/O | Phụ thuộc \(M\), \(B\), cách bố trí dữ liệu |

Một kết luận đúng cần nói rõ nó được đo theo đơn vị nào. Viết “tìm kiếm có thời gian \(O(n)\)” là phù hợp nếu mỗi phép so sánh khóa được giả định có chi phí hằng số. Nếu khóa là chuỗi dài tùy ý và chi phí đọc chuỗi được tính, cần bổ sung tham số độ dài.

## 9. Khi nào nên rời mô hình đơn vị?

Mô hình đơn vị vẫn rất hữu ích cho nhiều bài toán với số nguyên máy, mảng và cấu trúc dữ liệu có kích thước phần tử cố định. Cần mở rộng mô hình khi một trong các dấu hiệu sau xuất hiện:

1. **Toán hạng tăng kích thước:** số nguyên lớn, phân số chính xác, số đa thức hoặc số bit của kết quả tăng theo đầu vào.
2. **Phần tử có độ dài thay đổi:** chuỗi, tài liệu, bản ghi hoặc khóa có thể dài tùy ý.
3. **Dữ liệu vượt dung lượng RAM:** thuật toán phải đọc và ghi dữ liệu theo khối trên thiết bị lưu trữ.
4. **Truy cập bộ nhớ không đồng nhất:** cache miss, truy cập ngẫu nhiên hoặc cấu trúc dữ liệu phân tán làm chi phí truy cập khác nhau đáng kể.
5. **Có truyền thông hoặc đồng bộ:** các tiến trình phải gửi dữ liệu, chờ thông điệp hoặc phối hợp qua mạng.
6. **Một thao tác trừu tượng bao gồm nhiều công việc:** ví dụ so sánh hai đối tượng phức tạp, sao chép mảng, phân tích cú pháp hoặc tính mã băm.
7. **Cần đánh giá hiệu năng triển khai:** mục tiêu là dự đoán thời gian, bộ nhớ hoặc I/O trên một môi trường cụ thể, không chỉ bậc tăng trưởng.

Không cần thay mô hình chỉ vì máy tính có nhiều tầng phần cứng. Nếu câu hỏi là tốc độ tăng trưởng theo \(n\) và mọi thao tác đang xét có chi phí bị chặn bởi hằng số, mô hình RAM có thể đủ. Mở rộng mô hình khi giả định đơn vị không còn phản ánh đúng tài nguyên mà bài toán cần đánh giá.

## 10. Quy trình chọn mô hình chi phí

Trước khi kết luận độ phức tạp, hãy lần lượt xác định:

1. **Đầu vào được mã hóa thế nào?** Đếm số phần tử, số bit, tổng số ký tự, số cạnh hay tổng byte.
2. **Tham số nào có thể tăng?** Ngoài \(n\), có thể cần độ dài khóa \(L\), số bit \(b\), dung lượng dữ liệu \(N\), số cạnh \(E\), kích thước RAM \(M\) hoặc khối I/O \(B\).
3. **Đang đo tài nguyên gì?** Thời gian CPU, số thao tác bit, bộ nhớ, I/O, truyền thông hay đồng bộ.
4. **Thao tác nào được xem là đơn vị?** Ghi rõ phép toán số học, truy cập bộ nhớ, so sánh, thao tác trên chuỗi và phép truyền dữ liệu.
5. **Chi phí thao tác có phụ thuộc dữ liệu không?** Nếu có, biểu diễn bằng hàm theo độ dài hoặc kích thước toán hạng.
6. **Có cần mô hình nhiều tầng không?** Khi dữ liệu vượt RAM hoặc giao tiếp qua mạng, đếm số khối hoặc thông điệp bên cạnh phép toán CPU.
7. **Kết luận có nêu rõ giả định không?** Ghi mô hình, đơn vị đếm và các giới hạn để người đọc hiểu phạm vi của kết quả.

Khi báo cáo, nên trình bày cả mô hình và kết quả. Ví dụ: “Trong word-RAM với từ đủ chứa chỉ số và giá trị của mảng, thuật toán thực hiện \(O(n)\) thao tác từ máy. Nếu cộng \(n\) số nguyên, mỗi số dài tối đa \(b\) bit, và phép cộng được tính theo bit, phần cộng có cận \(O(n(b+\log n))\).” Cách viết này giúp người đọc biết chính xác điều gì đã được tính.

## 11. Kết nối mô hình lý thuyết với đo thực nghiệm

Phân tích theo mô hình chi phí trả lời câu hỏi thuật toán tăng trưởng ra sao khi quy mô đầu vào thay đổi. Đo thực nghiệm trả lời chương trình cụ thể chạy thế nào trên phần cứng, trình biên dịch, hệ điều hành và dữ liệu đã chọn.

Để so sánh có ý nghĩa, cần kiểm soát hoặc ghi lại:

- Kích thước và cấu trúc dữ liệu đầu vào.
- Phần cứng, dung lượng RAM và thiết bị lưu trữ.
- Phiên bản trình biên dịch hoặc môi trường chạy.
- Cách tạo dữ liệu, trạng thái cache và số lần lặp đo.
- Thời gian chạy, bộ nhớ cực đại, số lần đọc ghi hoặc lượng dữ liệu truyền nếu các chỉ số đó quan trọng.

Một phép đo duy nhất không chứng minh được độ phức tạp tiệm cận. Ngược lại, một mô hình lý thuyết đơn giản cũng không dự đoán đầy đủ hằng số thực tế và tác động của cache hay I/O. Kết hợp phân tích và đo lường giúp xác định liệu mô hình có phù hợp với tình huống triển khai hay cần bổ sung tài nguyên khác.

Khi một thuật toán được mô tả là \(O(n)\), câu hỏi tiếp theo nên là: tuyến tính theo số phần tử, số bit, tổng số byte hay số khối I/O? Câu trả lời xác định cách hiểu đúng của kết quả và cho biết giả định chi phí đơn vị có còn phù hợp hay không.
