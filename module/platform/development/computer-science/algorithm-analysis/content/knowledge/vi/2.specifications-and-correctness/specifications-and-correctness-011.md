# Vì sao kiểm thử hữu hạn không thay thế được chứng minh tổng quát

Kiểm thử là một phần thiết yếu của phát triển thuật toán: nó cho biết chương trình thực tế phản ứng thế nào với những đầu vào cụ thể, giúp phát hiện lỗi và kiểm tra các thay đổi. Tuy nhiên, một tập kiểm thử dù lớn đến đâu vẫn chỉ thực hiện hữu hạn lần chạy. Nếu miền đầu vào có thể tăng không giới hạn, những lần chạy đã quan sát không thể tự chúng chứng minh rằng thuật toán đúng với mọi đầu vào hợp lệ.

Chứng minh tổng quát giải quyết một câu hỏi khác. Thay vì chạy chương trình trên một danh sách ví dụ, ta lập luận về một đầu vào bất kỳ thỏa tiền điều kiện và chứng minh rằng thuật toán luôn tạo ra kết quả thỏa hậu điều kiện, đồng thời kết thúc nếu đặc tả yêu cầu. Vì vậy, kiểm thử và chứng minh có vai trò bổ sung cho nhau: kiểm thử cung cấp bằng chứng thực nghiệm và tìm phản ví dụ; chứng minh cung cấp lập luận bao quát toàn bộ miền đã đặc tả.

## 1. Kiểm thử và chứng minh trả lời hai câu hỏi khác nhau

Một phép kiểm thử chọn đầu vào \(x\), chạy chương trình \(P\), rồi so sánh kết quả thực tế với kết quả mong đợi. Chẳng hạn, kiểm thử hàm sắp xếp có thể xác nhận rằng đầu ra của một mảng cụ thể là tăng dần và chứa đúng các phần tử của đầu vào.

Với một bài toán có miền đầu vào \(D\), một đặc tả đơn giản có thể được biểu diễn bằng:

\[
\forall x \in D,\quad Q(x, P(x))
\]

Trong đó \(Q\) mô tả điều kiện mà kết quả phải thỏa mãn. Nếu thuật toán phải kết thúc, mệnh đề còn bao gồm yêu cầu rằng \(P(x)\) hoàn thành với mọi \(x\) hợp lệ.

Một tập kiểm thử hữu hạn \(T\) chỉ kiểm tra các trường hợp thuộc tập đó:

\[
T = \{x_1,x_2,\ldots,x_k\},\qquad T \subseteq D
\]

Nếu tất cả trường hợp trong \(T\) đều đạt, kết luận trực tiếp là chương trình đã vượt qua những trường hợp đó. Kết quả này không suy ra mệnh đề đúng với mọi \(x\in D\), trừ khi tập kiểm thử thật sự bao phủ toàn bộ miền hữu hạn đang được xét và phép kiểm tra kết quả là đáng tin cậy.

| Khía cạnh | Kiểm thử hữu hạn | Chứng minh tổng quát |
|---|---|---|
| Đối tượng xem xét | Những lần chạy với đầu vào đã chọn | Mọi đầu vào thỏa tiền điều kiện |
| Cách thu thập bằng chứng | Chạy chương trình và quan sát kết quả | Lập luận toán học từ đặc tả và cấu trúc thuật toán |
| Kết quả đạt | Chưa tìm thấy lỗi trong các trường hợp đã chạy | Đã chứng minh mệnh đề trong phạm vi giả định |
| Khả năng phát hiện lỗi | Có thể tìm phản ví dụ cụ thể | Có thể chỉ ra bước suy luận sai hoặc chứng minh không hợp lệ |
| Giới hạn chính | Không bao quát những trường hợp chưa chạy | Phụ thuộc độ chính xác của đặc tả, mô hình và lập luận |

Một kiểm thử thất bại có thể bác bỏ ngay tuyên bố rằng chương trình luôn đúng: chỉ cần một đầu vào hợp lệ làm kết quả sai. Ngược lại, nhiều kiểm thử thành công không đủ để chứng minh một mệnh đề phổ quát khi vẫn còn đầu vào chưa được xét.

## 2. Vì sao miền đầu vào làm kiểm thử hữu hạn không đủ?

Nhiều thuật toán nhận đầu vào có kích thước không bị giới hạn trước. Một mảng có thể dài 1, 10, 1.000 hoặc hàng triệu phần tử. Một số nguyên có thể cần ngày càng nhiều bit để biểu diễn. Một đồ thị có thể có nhiều đỉnh và cạnh với các cấu trúc khác nhau.

Ngay cả khi mỗi phần tử chỉ nhận một trong \(k\) giá trị, số mảng độ dài \(n\) là:

\[
k^n
\]

Nếu \(k=2\) và \(n=100\), số đầu vào đã là \(2^{100}\). Việc kiểm thử một số lượng lớn ví dụ ngẫu nhiên vẫn chỉ lấy mẫu một phần rất nhỏ trong miền này. Khi kích thước đầu vào không bị chặn, hợp của tất cả các miền theo từng kích thước cũng không thể được liệt kê bằng một tập kiểm thử hữu hạn thông thường.

Ngoài số lượng đầu vào, cấu trúc và đường đi thực thi cũng tạo ra nhiều khả năng:

- **Giá trị biên:** số 0, số âm, phần tử đầu tiên hoặc cuối cùng, mảng rỗng, mảng chỉ có một phần tử.
- **Phân bố dữ liệu:** đã sắp xếp, đảo ngược, nhiều giá trị trùng lặp, dữ liệu ngẫu nhiên hoặc có quy luật đặc biệt.
- **Tổ hợp nhánh:** nhiều điều kiện có thể kết hợp theo các cách khác nhau. Một nhánh được chạy riêng lẻ chưa có nghĩa mọi tổ hợp trạng thái đã được kiểm tra.
- **Trạng thái trung gian:** lỗi có thể chỉ xuất hiện sau một chuỗi cập nhật dài hoặc sau nhiều lần gọi hàm.
- **Giới hạn biểu diễn:** phép cộng, nhân, chuyển kiểu hoặc tính chỉ số có thể tràn số trong một kiểu số nguyên có độ rộng cố định.
- **Môi trường thực thi:** lịch chạy luồng, tài nguyên hệ thống, dữ liệu bên ngoài và phiên bản thư viện có thể làm thay đổi hành vi.

Độ bao phủ câu lệnh hoặc nhánh giúp biết phần nào của mã đã được thực thi. Tuy nhiên, bao phủ 100% câu lệnh hay nhánh không đồng nghĩa với việc mọi giá trị đầu vào hoặc mọi trạng thái có thể đã được kiểm tra. Một nhánh có thể chạy với một giá trị đại diện nhưng vẫn lỗi ở một giá trị biên khác.

## 3. Ví dụ: kiểm thử chỉ với số dương bỏ sót lỗi tìm giá trị lớn nhất

Xét hàm tìm phần tử lớn nhất trong một danh sách không rỗng:

~~~python
def maximum(values):
    best = 0
    for value in values:
        if value > best:
            best = value
    return best
~~~

Nếu chỉ thử với các đầu vào:

~~~python
maximum([1, 5, 2])  # 5
maximum([7])        # 7
maximum([3, 3, 1])  # 3
~~~

các kết quả đều đúng. Nhưng với:

~~~python
maximum([-4, -2, -9])  # Kết quả sai: 0
~~~

hàm trả về 0, dù 0 không xuất hiện trong danh sách và phần tử lớn nhất phải là -2. Lỗi nằm ở cách khởi tạo **best = 0**: giá trị này không nhất thiết là một phần tử của đầu vào và có thể lớn hơn mọi phần tử thực tế.

Ta có thể sửa thuật toán như sau:

~~~python
def maximum(values):
    if len(values) == 0:
        raise ValueError("Danh sách phải không rỗng")

    best = values[0]
    for value in values[1:]:
        if value > best:
            best = value
    return best
~~~

Điều kiện đầu vào được nêu rõ: danh sách phải không rỗng và các phần tử có quan hệ thứ tự phù hợp. Ta có thể chứng minh thuật toán bằng bất biến vòng lặp.

**Bất biến:** sau khi đã xử lý \(k\) phần tử đầu tiên, với \(1 \leq k \leq n\), biến **best** bằng giá trị lớn nhất trong đoạn \(values[0:k]\).

- **Khởi tạo:** trước lần lặp đầu tiên, mới xử lý phần tử đầu tiên. **best = values[0]**, nên bất biến đúng với \(k=1\).
- **Duy trì:** giả sử bất biến đúng sau khi đã xử lý \(k\) phần tử. Phần tử kế tiếp là \(values[k]\). Nếu nó lớn hơn **best**, thuật toán cập nhật **best**; nếu không, **best** vẫn là giá trị lớn nhất của đoạn đã xử lý. Trong cả hai trường hợp, sau khi xử lý thêm phần tử này, **best** bằng giá trị lớn nhất của \(values[0:k+1]\).
- **Kết thúc:** vòng lặp xử lý hết \(n\) phần tử. Theo bất biến, **best** là giá trị lớn nhất của toàn bộ danh sách. Vì vậy kết quả trả về thỏa đặc tả.

Chứng minh không phụ thuộc vào một danh sách cụ thể. Nó xét một danh sách bất kỳ có độ dài \(n\geq1\), nên bao quát mọi giá trị và mọi độ dài hữu hạn thỏa tiền điều kiện.

Kiểm thử vẫn cần thiết: một test với danh sách toàn số âm sẽ phát hiện phiên bản lỗi ngay lập tức; nhiều test khác giúp xác nhận cài đặt đã sửa trên môi trường thực tế. Chứng minh giải thích vì sao cách cập nhật mới đúng với mọi danh sách hợp lệ trong mô hình đã nêu.

## 4. Trường hợp kiểm thử vét cạn có thể chứng minh điều gì?

Cần phân biệt kiểm thử hữu hạn theo mẫu với kiểm thử vét cạn trên một miền thật sự hữu hạn.

Giả sử một hàm nhận đầu vào là một số nguyên 8 bit không dấu. Miền giá trị có đúng 256 khả năng. Nếu ta kiểm tra toàn bộ 256 giá trị, chương trình là xác định, mỗi lần chạy được thực hiện đúng, và bộ kiểm tra có oracle đáng tin cậy, kết quả có thể xác nhận thuộc tính đang xét cho toàn bộ miền 8 bit đó.

Tuy nhiên, kết luận này vẫn có phạm vi cụ thể:

- Nó chứng minh thuộc tính trên kiểu 8 bit không dấu đã xét.
- Nó không tự động chứng minh cùng thuật toán đúng với số nguyên 32 bit hoặc số nguyên có độ dài tùy ý.
- Nó không bao quát các trạng thái hệ thống hoặc môi trường không nằm trong mô hình kiểm tra.
- Nó không chứng minh một thuộc tính khác với thuộc tính mà bộ kiểm thử đã kiểm tra.

Một miền đầu vào có thể hữu hạn nhưng cực lớn. Khi đó kiểm thử vét cạn có thể không khả thi về thời gian hoặc tài nguyên. Trong một số hệ thống hữu hạn, các kỹ thuật như kiểm tra mô hình (*model checking*) có thể duyệt có hệ thống không gian trạng thái đã giới hạn. Kết quả vẫn phụ thuộc vào việc mô hình có bao quát đúng hệ thống cần xét hay không.

Vì vậy, kiểm thử vét cạn là bằng chứng mạnh cho một miền hữu hạn được xác định chính xác. Chứng minh tổng quát cần thiết khi muốn kết luận cho mọi kích thước hoặc mọi đầu vào trong một miền rộng hơn.

## 5. Chứng minh tổng quát bao quát đầu vào chưa từng chạy như thế nào?

Một chứng minh toán học không cần liệt kê từng đầu vào. Nó sử dụng cấu trúc của thuật toán để lập luận về một đầu vào bất kỳ thỏa các giả định.

Với vòng lặp, bất biến vòng lặp thường là công cụ chính. Một bất biến là mệnh đề đúng trước lần lặp đầu tiên và được bảo toàn sau mỗi lần thực hiện thân vòng lặp. Chứng minh chuẩn gồm ba bước:

1. **Khởi tạo:** chứng minh bất biến đúng trước lần lặp đầu tiên.
2. **Duy trì:** giả sử bất biến đúng ở đầu một lần lặp; chứng minh thân vòng lặp làm nó tiếp tục đúng ở đầu lần tiếp theo.
3. **Kết thúc:** kết hợp bất biến với điều kiện dừng để suy ra kết quả thỏa hậu điều kiện.

Với thuật toán đệ quy, quy nạp toán học thường được dùng:

- **Cơ sở:** chứng minh trường hợp nhỏ nhất hoặc trường hợp dừng.
- **Bước quy nạp:** giả sử các lời gọi với kích thước nhỏ hơn đã đúng, rồi chứng minh lời gọi hiện tại đúng.
- **Kết luận:** tính đúng được mở rộng cho mọi kích thước thuộc miền đã xác định.

Để chứng minh tính đúng toàn phần, cần thêm lập luận rằng thuật toán kết thúc. Với vòng lặp, có thể dùng hàm biến thiên nhận giá trị trong một miền có thứ tự tốt và giảm nghiêm ngặt. Với đệ quy, có thể chứng minh kích thước bài toán con nhỏ hơn theo một thước đo không âm.

Chứng minh tính đúng và chứng minh tính dừng cũng khác với phân tích hiệu quả. Một thuật toán có thể đúng và luôn kết thúc nhưng cần thời gian quá lớn. Phân tích độ phức tạp tiếp tục đếm số phép toán, bộ nhớ, I/O hoặc lượng truyền dữ liệu theo kích thước đầu vào.

## 6. Kiểm thử vẫn cần thiết sau khi có chứng minh

Chứng minh tổng quát thường áp dụng cho một mô hình chương trình và một đặc tả cụ thể. Chương trình chạy trên máy thật còn có thể chịu ảnh hưởng từ lỗi cài đặt, trình biên dịch, thư viện, giao tiếp dữ liệu, cấu hình và môi trường.

Ví dụ, ta có thể chứng minh một thuật toán tìm kiếm nhị phân đúng với số nguyên toán học và mảng đã sắp xếp. Nhưng bản cài đặt trong ngôn ngữ có số nguyên độ rộng cố định có thể tính **mid = (lo + hi) // 2** bằng một phép cộng bị tràn. Chứng minh ở mức toán học không tự động xác nhận phép tính trên máy giữ nguyên ý nghĩa đó. Ta phải chọn cách tính trung điểm an toàn hoặc đưa giới hạn biểu diễn vào giả định.

Kiểm thử giúp phát hiện những khác biệt như vậy. Một số cách kiểm thử hữu ích gồm:

- **Kiểm thử đơn vị:** kiểm tra từng hàm hoặc thành phần với đầu vào đại diện và biên.
- **Kiểm thử thuộc tính:** kiểm tra các quan hệ phải luôn đúng, chẳng hạn kết quả sắp xếp phải có thứ tự và là hoán vị của đầu vào.
- **Kiểm thử dựa trên sinh dữ liệu:** tạo nhiều đầu vào ngẫu nhiên hoặc có cấu trúc để tìm trường hợp gây lỗi.
- **Fuzz testing:** sinh hoặc biến đổi đầu vào liên tục, tìm các lỗi như crash, vòng lặp bất thường, tràn bộ đệm hoặc vi phạm điều kiện.
- **Kiểm thử hồi quy:** giữ lại những trường hợp từng làm chương trình lỗi để bảo đảm lỗi không quay lại.
- **Kiểm thử tích hợp:** kiểm tra cách thuật toán tương tác với cấu trúc dữ liệu, thư viện và hệ thống xung quanh.

Các phương pháp này tăng khả năng phát hiện lỗi, nhưng kết quả vẫn cần được diễn giải đúng: vượt qua một triệu test có nghĩa là đã vượt qua một triệu trường hợp được thực hiện, không phải tự động chứng minh đúng với mọi đầu vào.

## 7. Kiểm thử ngẫu nhiên và thuật toán xác suất

Một số thuật toán sử dụng ngẫu nhiên trong quá trình chạy. Chẳng hạn, thuật toán có thể chọn một pivot ngẫu nhiên, lấy mẫu dữ liệu hoặc dùng phép thử xác suất để tăng tốc.

Với thuật toán xác suất, một lần chạy thành công không chứng minh rằng mọi lần chạy đều đúng. Cần xác định rõ loại bảo đảm:

- **Thuật toán Las Vegas:** kết quả luôn đúng, nhưng thời gian chạy là biến ngẫu nhiên; ta thường phân tích thời gian kỳ vọng hoặc xác suất vượt một ngưỡng.
- **Thuật toán Monte Carlo:** thời gian chạy có thể bị chặn, nhưng kết quả có xác suất sai nhỏ; ta phân tích xác suất lỗi theo đầu vào và nguồn ngẫu nhiên.

Một số mệnh đề cần chứng minh có dạng:

\[
\Pr[\text{thuật toán trả kết quả sai}] \leq \varepsilon
\]

Trong đó \(\varepsilon\) là cận xác suất lỗi đã xác định. Chạy thử nhiều lần có thể ước lượng hành vi thực nghiệm, nhưng không thay thế chứng minh xác suất trên mọi đầu vào thuộc miền đã xét.

Nếu các lần chạy độc lập và xác suất lỗi mỗi lần không vượt \(\varepsilon\), việc lặp lại thuật toán và lấy đa số có thể giảm xác suất sai. Chẳng hạn, với một phép thử có xác suất lỗi nhỏ hơn \(1/2\), bỏ phiếu đa số qua số lần chạy độc lập thích hợp có thể làm xác suất sai giảm nhanh. Tuy nhiên, phải chứng minh các giả định về tính độc lập và cận xác suất trước khi dựa vào kết luận đó.

## 8. Đặc tả và giả định quyết định phạm vi của chứng minh

Một chứng minh chỉ có ý nghĩa khi nó chứng minh đúng điều cần thiết. Nếu đặc tả bỏ sót trường hợp đầu vào, hoặc tiền điều kiện không phản ánh cách chương trình thực sự được gọi, kết luận có thể đúng về mặt logic nhưng không hữu ích cho sản phẩm.

Một đặc tả thường gồm:

- **Miền đầu vào:** kiểu dữ liệu, cấu trúc, kích thước và các giới hạn.
- **Tiền điều kiện:** điều phải đúng trước khi thuật toán chạy.
- **Hậu điều kiện:** điều phải đúng khi thuật toán kết thúc.
- **Điều kiện kết thúc:** yêu cầu thuật toán phải dừng, hoặc giới hạn tài nguyên nếu có.
- **Mô hình thực thi:** giả định về số học, bộ nhớ, luồng, ngẫu nhiên và các thao tác bên ngoài.

Ví dụ, chứng minh hàm **maximum** đúng cần giả định danh sách không rỗng và phần tử có thể so sánh. Nếu đặc tả cho phép danh sách rỗng nhưng không nói rõ kết quả mong đợi, không thể chứng minh hàm trả về giá trị lớn nhất vì tập rỗng không có phần tử lớn nhất theo định nghĩa thông thường.

Tương tự, chứng minh một thuật toán sắp xếp đúng không có nghĩa nó đáp ứng giới hạn thời gian cho đầu vào lớn. Hậu điều kiện có thể được thỏa mãn dù độ phức tạp là \(O(n^2)\), trong khi yêu cầu sản phẩm cần \(O(n\log n)\). Tính đúng đắn và hiệu quả phải được đặc tả, phân tích và kiểm tra riêng.

Với hệ thống đồng thời hoặc phân tán, cần nêu cả giả định về thứ tự sự kiện, đồng bộ và lỗi nút. Một kiểm thử đơn lẻ thường không bao phủ mọi lịch chạy có thể; một chứng minh cũng chỉ bao quát những lịch và mô hình được đưa vào lập luận.

## 9. Kết hợp chứng minh, kiểm thử và đo thực nghiệm

Một quy trình đánh giá thuật toán đáng tin cậy có thể kết hợp ba loại bằng chứng:

1. **Đặc tả:** viết rõ đầu vào hợp lệ, kết quả mong muốn, điều kiện dừng và giới hạn tài nguyên.
2. **Chứng minh:** lập luận tính đúng cho mọi đầu vào thuộc miền đặc tả; chứng minh tính dừng nếu yêu cầu; phân tích độ phức tạp theo mô hình đã chọn.
3. **Kiểm thử:** xây dựng ca kiểm thử từ ví dụ, biên, trường hợp xấu, các nhánh và những giả định trong chứng minh.
4. **Kiểm thử thuộc tính và sinh dữ liệu:** kiểm tra thêm nhiều đầu vào chưa được nghĩ đến bằng tay.
5. **Đo thực nghiệm:** đo thời gian, bộ nhớ, I/O và truyền dữ liệu trên môi trường đại diện để đánh giá hiệu năng thực tế.
6. **Đối chiếu:** khi kiểm thử hoặc đo đạc mâu thuẫn với dự đoán, tìm nguyên nhân trong đặc tả, chứng minh, cài đặt hoặc môi trường.

Chứng minh có thể gợi ý những trường hợp kiểm thử quan trọng. Ví dụ, điều kiện cơ sở của chứng minh quy nạp gợi ý kiểm thử kích thước nhỏ nhất; các bất đẳng thức trong bước duy trì gợi ý kiểm thử giá trị sát biên; hàm biến thiên gợi ý trường hợp có nhiều lần lặp nhất. Ngược lại, một phản ví dụ từ kiểm thử có thể chỉ ra giả định bị thiếu hoặc bất biến được chọn chưa đúng.

Khi báo cáo kết quả, hãy tách rõ ba loại kết luận:

- **Đã chứng minh:** mệnh đề nào đúng với mọi đầu vào trong miền và dưới những giả định nào.
- **Đã kiểm thử:** những loại đầu vào nào đã chạy, số lượng test, môi trường và kết quả.
- **Đã đo:** kích thước dữ liệu, thời gian, bộ nhớ, I/O hoặc các chỉ số hiệu năng thu được.

Cách ghi này tránh biến kết quả thực nghiệm thành tuyên bố phổ quát.

## 10. Những hiểu lầm thường gặp

**“Chương trình chạy đúng trên nhiều ví dụ nên chắc chắn đúng.”** Các ví dụ đã chạy chỉ là một tập con của miền đầu vào. Một lỗi có thể chỉ xuất hiện với giá trị hoặc cấu trúc chưa được thử.

**“Bao phủ 100% nhánh nghĩa là đã kiểm tra mọi trường hợp.”** Bao phủ nhánh cho biết từng nhánh đã được đi qua, không chứng minh mọi giá trị, tổ hợp trạng thái hoặc đường đi có độ dài tùy ý đều đúng.

**“Chứng minh đúng rồi thì không cần kiểm thử.”** Chứng minh có thể dùng mô hình khác với chương trình đã biên dịch và triển khai. Kiểm thử vẫn giúp phát hiện lỗi tích hợp, lỗi cài đặt và sai khác môi trường.

**“Kiểm thử vét cạn luôn là không thể.”** Với miền hữu hạn nhỏ, kiểm tra mọi đầu vào có thể khả thi và đủ để xác nhận thuộc tính trên chính miền đó. Giới hạn là không được mở rộng kết luận vượt quá miền đã vét cạn.

**“Chứng minh tính đúng đồng nghĩa với chứng minh hiệu quả.”** Một thuật toán có thể trả kết quả đúng nhưng dùng thời gian hoặc bộ nhớ không chấp nhận được. Hiệu quả cần phân tích riêng và đo trên môi trường thực tế.

**“Một chứng minh hình thức bảo đảm toàn bộ sản phẩm không có lỗi.”** Chứng minh chỉ bao quát thành phần, đặc tả và giả định đã được mô hình hóa. Các phần ngoài phạm vi vẫn cần được đánh giá.

## 11. Checklist đánh giá một thuật toán

Trước khi kết luận một thuật toán đã được xác nhận, hãy tự hỏi:

- Đặc tả có nêu rõ miền đầu vào và các trường hợp biên không?
- Tiền điều kiện có phản ánh dữ liệu thực tế mà chương trình nhận không?
- Hậu điều kiện có mô tả đầy đủ điều cần đạt không?
- Chứng minh có bao quát một đầu vào bất kỳ hay chỉ các ví dụ cụ thể?
- Với vòng lặp, đã chứng minh khởi tạo, duy trì và kết thúc chưa?
- Với đệ quy, đã chứng minh cơ sở và bước quy nạp chưa?
- Tính dừng đã được chứng minh bằng một thước đo hợp lệ chưa?
- Kiểm thử có bao gồm đầu vào rỗng, nhỏ nhất, lớn nhất, âm, trùng lặp và các cấu trúc bất thường không?
- Các giả định về kiểu số, tràn số, thư viện và môi trường đã được kiểm tra chưa?
- Thời gian, bộ nhớ, I/O và truyền dữ liệu đã được đánh giá theo yêu cầu chưa?

Không phải mọi bài toán đều cần chứng minh hình thức ở mức mã nguồn. Tuy nhiên, mọi tuyên bố về tính đúng cần có cơ sở phù hợp với mức độ bảo đảm mong muốn. Đối với thuật toán, chứng minh tổng quát là cách lập luận rằng tính chất đúng không chỉ ở những lần chạy đã quan sát mà trên toàn bộ miền đầu vào đã đặc tả.

## 12. Tự kiểm tra

**Câu 1.** Một hàm vượt qua 10.000 test với các mảng số nguyên. Có thể kết luận hàm đúng với mọi mảng số nguyên có độ dài bất kỳ không? Vì sao?

**Gợi ý:** Không. Các test chỉ kiểm tra hữu hạn đầu vào. Cần chứng minh mệnh đề với một mảng bất kỳ thỏa tiền điều kiện.

**Câu 2.** Nếu một miền đầu vào có đúng 256 giá trị và chương trình được kiểm tra với cả 256 giá trị, ta có thể kết luận điều gì?

**Gợi ý:** Có thể xác nhận thuộc tính đã kiểm tra trên toàn bộ miền 256 giá trị nếu chương trình xác định, phép chạy và oracle đáng tin cậy. Kết luận không tự mở rộng sang miền lớn hơn hoặc môi trường khác.

**Câu 3.** Vì sao kiểm thử danh sách chỉ chứa số dương không phát hiện được lỗi khởi tạo **best = 0** trong hàm tìm giá trị lớn nhất?

**Gợi ý:** Với dữ liệu dương, **best** có thể được cập nhật thành một phần tử lớn nhất. Khi mọi phần tử âm, giá trị 0 vẫn lớn hơn tất cả phần tử nên kết quả sai.

**Câu 4.** Bất biến vòng lặp giúp chứng minh tổng quát như thế nào?

**Gợi ý:** Chứng minh bất biến đúng lúc khởi tạo, được duy trì qua mọi lần lặp và kết hợp với điều kiện dừng để suy ra hậu điều kiện. Lập luận áp dụng cho mọi đầu vào thỏa tiền điều kiện.

**Câu 5.** Chứng minh một thuật toán sắp xếp trả về dãy tăng dần có đủ để kết luận thuật toán đáp ứng yêu cầu sản phẩm không?

**Gợi ý:** Chưa chắc. Cần chứng minh dãy đầu ra còn chứa đúng các phần tử đầu vào, xác định xử lý giá trị trùng lặp, chứng minh tính dừng và phân tích thời gian/bộ nhớ theo giới hạn yêu cầu.

