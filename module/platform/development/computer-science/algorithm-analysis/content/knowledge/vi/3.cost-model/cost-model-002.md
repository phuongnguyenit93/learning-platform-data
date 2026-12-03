# Mô hình máy truy cập ngẫu nhiên (RAM) và giả định về bộ nhớ

Để phân tích thời gian và bộ nhớ của một thuật toán, trước hết cần xác định ta đang tính chi phí trên một mô hình máy tính nào. Cùng một đoạn chương trình có thể được đánh giá theo số phép toán, số bit cần xử lý, số lần truy cập bộ nhớ chính hoặc số khối dữ liệu phải đọc từ thiết bị lưu trữ. Mỗi mô hình trả lời một câu hỏi khác nhau.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, mô hình máy truy cập ngẫu nhiên (Random Access Machine, viết tắt là RAM) là điểm khởi đầu để mô tả chi phí thuật toán. Mô hình này giúp ta tập trung vào cấu trúc tính toán: chương trình thực hiện những thao tác nào, mỗi thao tác được tính bao nhiêu chi phí, và thuật toán cần bao nhiêu ô nhớ. Để dùng kết quả đúng cách, người học phải hiểu rõ các giả định về bộ nhớ, kích thước từ máy, phép toán và cách biểu diễn đầu vào.

## 1. Vì sao cần một mô hình tính chi phí?

Một chương trình chạy trên máy thật chịu ảnh hưởng của bộ xử lý, bộ nhớ đệm, RAM, thiết bị lưu trữ, hệ điều hành, trình biên dịch và dữ liệu đầu vào. Nếu chỉ đo thời gian chạy, ta biết chương trình mất bao lâu trong một lần thử cụ thể, nhưng khó giải thích phần chi phí nào tăng theo kích thước đầu vào và khó so sánh công bằng giữa các thuật toán.

Mô hình tính chi phí trừu tượng hóa phần cứng thành một tập giả định có thể phân tích. Thay vì dự đoán chính xác số giây, ta đếm các thao tác cơ bản và lượng bộ nhớ mà thuật toán sử dụng. Sau đó, ta biểu diễn chi phí theo kích thước đầu vào, thường bằng ký pháp tiệm cận.

Ví dụ, khi duyệt một mảng có \(n\) phần tử, ta có thể đếm số lần đọc phần tử. Khi tìm kiếm nhị phân, ta đếm số lần truy cập phần tử giữa và số lần so sánh. Mô hình RAM cho phép coi một lần đọc một ô nhớ và một phép so sánh trên một từ máy là các thao tác có chi phí hằng số theo giả định của mô hình.

Một mô hình tốt cần đủ đơn giản để lập luận, đồng thời phải nêu rõ điều gì được tính và điều gì bị bỏ qua. Nếu dữ liệu rất lớn, số lần đọc từ đĩa có thể quan trọng hơn số phép cộng. Nếu số nguyên có hàng triệu bit, chi phí xử lý từng bit không thể được xem như một thao tác hằng số. Khi đó, cần dùng mô hình phù hợp hơn.

## 2. Máy RAM trừu tượng gồm những gì?

Có thể hình dung máy RAM như một bộ xử lý thực hiện chương trình, một số thanh ghi và một vùng nhớ gồm các ô có địa chỉ. Bộ xử lý đọc dữ liệu từ ô nhớ, thực hiện phép toán, rồi ghi kết quả trở lại thanh ghi hoặc bộ nhớ.

~~~mermaid
flowchart LR
    I["Đầu vào"] --> M["Bộ nhớ gồm các ô có địa chỉ"]
    M <-->|"đọc / ghi"| C["Bộ xử lý và thanh ghi"]
    C --> O["Đầu ra"]
    P["Chương trình và bộ đếm lệnh"] --> C
~~~

Các thành phần chính:

- **Bộ xử lý trừu tượng:** thực hiện các lệnh của thuật toán như cộng, trừ, so sánh, rẽ nhánh và truy cập bộ nhớ.
- **Thanh ghi:** lưu một số giá trị đang được xử lý. Mô hình thường giả định số thanh ghi hữu hạn và mỗi thanh ghi chứa một từ máy.
- **Bộ nhớ có địa chỉ:** được xem như một dãy ô nhớ. Mỗi ô có một địa chỉ để chương trình đọc hoặc ghi.
- **Chương trình:** là chuỗi lệnh được thực thi theo thứ tự, có thể thay đổi luồng điều khiển bằng rẽ nhánh và lặp.
- **Đầu vào và đầu ra:** dữ liệu của bài toán được đặt trong bộ nhớ hoặc được chuyển qua các thao tác vào/ra theo quy ước của mô hình.

Điểm cốt lõi của RAM là khả năng truy cập trực tiếp: chương trình có thể chọn một ô nhớ theo địa chỉ và mô hình tính chi phí cho thao tác đó như một thao tác cơ bản. Thời gian truy cập không phụ thuộc vào việc ô nhớ nằm ở đầu hay cuối dãy địa chỉ. Đây là giả định trừu tượng, giúp phân tích mảng và các cấu trúc truy cập theo chỉ số.

Tên gọi RAM không có nghĩa mô hình là bản mô phỏng chính xác của thanh RAM vật lý. RAM trong phân tích thuật toán là một máy tính lý tưởng hóa, được định nghĩa bởi các quy tắc chi phí.

## 3. Các giả định cơ bản của mô hình RAM

Một phân tích chỉ có ý nghĩa khi người đọc biết những thao tác nào được xem là cơ bản. Mô hình RAM cổ điển thường dùng các giả định sau:

| Thành phần | Giả định thường dùng | Ý nghĩa khi phân tích |
|---|---|---|
| Truy cập bộ nhớ | Đọc hoặc ghi một ô theo địa chỉ có chi phí hằng số | Truy cập phần tử mảng theo chỉ số được tính là \(O(1)\) |
| Thanh ghi và ô nhớ | Mỗi vị trí lưu được một giá trị theo đơn vị của mô hình | Cần xác định giá trị có vừa trong một ô hay phải chiếm nhiều ô |
| Phép toán cơ bản | Các phép toán thuộc tập lệnh được chọn có chi phí hằng số | Cộng, so sánh, gán và phép toán logic thường được đếm theo đơn vị |
| Rẽ nhánh | Kiểm tra điều kiện và chuyển đến lệnh tiếp theo có chi phí hằng số | Có thể đếm số lần kiểm tra điều kiện trong vòng lặp |
| Thực thi tuần tự | Mỗi lệnh được thực hiện theo thứ tự trừ khi có lệnh điều khiển luồng | Có thể cộng chi phí các lệnh để ước lượng tổng thời gian |
| Dung lượng bộ nhớ | Vùng nhớ trừu tượng đủ lớn cho bài toán đang xét | Phân tích tập trung vào số ô cần dùng thay vì dung lượng vật lý cụ thể |

Đây là các giả định của một mô hình phân tích, không phải thuộc tính bắt buộc của mọi máy tính. Khi dùng mô hình, cần nói rõ tập lệnh cơ bản. Chẳng hạn, một mô hình có thể tính phép cộng và so sánh là hằng số, nhưng cách xử lý số nguyên độ dài tùy ý sẽ cần mô hình khác.

### Truy cập ngẫu nhiên có nghĩa gì?

Truy cập ngẫu nhiên nghĩa là có thể đọc hoặc ghi trực tiếp một ô theo địa chỉ mà không phải đi qua tất cả các ô đứng trước nó. Nếu \(A\) là một mảng, truy cập **A[i]** được xem là \(O(1)\) trong mô hình RAM, với điều kiện địa chỉ hợp lệ và phép tính địa chỉ nằm trong phạm vi các thao tác cơ bản.

Điều này khác với việc tìm một phần tử theo giá trị. Nếu chưa có chỉ mục hay cấu trúc phụ trợ, muốn tìm một giá trị bất kỳ trong mảng chưa sắp xếp, thuật toán thường phải kiểm tra lần lượt các phần tử và có thể cần \(O(n)\) lần truy cập.

### Chi phí hằng số không có nghĩa là mọi lệnh tốn bằng nhau trên máy thật

Trong mô hình, một phép đọc, một phép cộng hoặc một phép so sánh có thể được tính là một đơn vị. Máy thật có thể thực hiện chúng với độ trễ khác nhau. Phân tích tiệm cận thường chấp nhận sự đơn giản hóa này vì mục tiêu là hiểu xu hướng tăng trưởng khi đầu vào lớn lên, không phải dự báo chính xác thời gian chạy.

## 4. Đơn vị dữ liệu và kích thước từ máy

Giả định về kích thước mỗi ô nhớ quyết định cách ta đếm cả thời gian lẫn bộ nhớ. Trong mô hình từ máy (word-RAM), bộ nhớ được chia thành các từ, mỗi từ có \(w\) bit. Một từ có thể lưu một số nguyên hoặc một địa chỉ nằm trong phạm vi biểu diễn của nó.

Nếu thuật toán cần đánh địa chỉ \(n\) ô nhớ, từ máy phải có đủ bit để biểu diễn địa chỉ của các ô đó. Vì vậy, một giả định phổ biến là:

\[
w \geq \lceil \log_2 n \rceil
\]

Trong nhiều phân tích, người ta chọn \(w = \Theta(\log n)\) để mỗi từ đủ lớn cho địa chỉ và các giá trị có kích thước tương ứng với đầu vào. Tuy nhiên, đây là lựa chọn mô hình, không phải quy luật cho mọi bài toán. Nếu đầu vào chứa số nguyên lớn hơn một từ, giá trị đó cần nhiều từ hoặc phải chuyển sang mô hình đếm theo bit.

### RAM đơn vị và word-RAM

Hai cách diễn đạt thường gặp có liên quan nhưng cần phân biệt:

- **RAM đơn vị (unit-cost RAM):** coi mỗi phép toán cơ bản là một đơn vị chi phí. Trong cách hiểu cổ điển, một ô có thể được xem là chứa một số nguyên trừu tượng; vì thế phép toán trên số nguyên lớn đôi khi cũng bị tính là hằng số.
- **Word-RAM:** giới hạn giá trị được thao tác trực tiếp trong một từ có \(w\) bit. Các phép toán trên một hoặc một số hữu hạn từ, nếu thuộc tập lệnh được mô hình cho phép, được tính là hằng số. Giá trị lớn hơn một từ phải được biểu diễn bằng nhiều từ và xử lý qua nhiều thao tác.

Word-RAM thường gần với cách lập luận về máy tính hiện đại hơn, nhưng vẫn là mô hình trừu tượng. Tập lệnh được tính là hằng số có thể khác nhau giữa các tài liệu. Vì vậy, khi một kết quả phụ thuộc vào phép nhân, chia, dịch bit hoặc thao tác đặc biệt, cần nêu rõ mô hình có bao gồm phép toán đó hay không.

## 5. Đếm thời gian và bộ nhớ theo RAM

### Thời gian chạy

Trong RAM, thời gian thường được ước lượng bằng số thao tác cơ bản mà thuật toán thực hiện. Nếu thao tác thứ \(i\) xuất hiện \(f_i(n)\) lần và có chi phí \(c_i\), tổng chi phí có thể viết:

\[
T(n) = \sum_i c_i f_i(n)
\]

Nếu mỗi \(c_i\) là hằng số và tập thao tác là hữu hạn, phân tích tiệm cận tập trung vào tốc độ tăng trưởng của tổng số thao tác. Chẳng hạn, vòng lặp thực hiện \(n\) lần và mỗi lượt có số thao tác hằng số sẽ có thời gian \(\Theta(n)\).

Ví dụ duyệt một mảng:

~~~python
def sum_array(values):
    total = 0
    for value in values:
        total += value
    return total
~~~

Với mảng gồm \(n\) phần tử, thuật toán đọc mỗi phần tử một lần và thực hiện một số phép toán hằng số cho mỗi lượt. Theo mô hình RAM, thời gian là \(\Theta(n)\). Biến tổng và biến lặp chiếm số từ nhớ hằng số, nên bộ nhớ phụ là \(\Theta(1)\) từ máy, nếu mỗi phần tử và tổng đều vừa trong một từ.

Kết luận về bộ nhớ cần nói rõ đơn vị. Nếu số phần tử trong mảng đầu vào không được tính là bộ nhớ phụ, thuật toán trên chỉ cần một lượng bộ nhớ phụ hằng số. Nếu tính cả đầu vào được lưu trong RAM, riêng mảng đã chiếm \(\Theta(n)\) từ.

### Truy cập phần tử và tìm kiếm nhị phân

Với mảng đã sắp xếp, tìm kiếm nhị phân liên tục thu hẹp đoạn tìm kiếm còn một nửa. Mỗi lượt cần truy cập phần tử giữa và thực hiện một số phép so sánh hằng số. Vì số lần thu hẹp là logarit theo \(n\), thời gian là \(O(\log n)\) theo mô hình RAM.

~~~python
def binary_search(values, target):
    left, right = 0, len(values) - 1

    while left <= right:
        middle = (left + right) // 2
        if values[middle] == target:
            return middle
        if values[middle] < target:
            left = middle + 1
        else:
            right = middle - 1

    return -1
~~~

Phân tích này dựa trên hai điều kiện: mảng đã được sắp xếp và truy cập theo chỉ số có chi phí hằng số. Bộ nhớ phụ của cách cài đặt lặp là \(O(1)\) từ máy. Nếu dùng phiên bản đệ quy, cần tính thêm không gian ngăn xếp lời gọi.

## 6. Đếm bộ nhớ: ô nhớ, từ máy và bit

Khi báo cáo độ phức tạp không gian, cần nêu đơn vị đang đếm. Có ít nhất ba cách nhìn thường gặp:

1. **Số ô hoặc số từ nhớ:** phù hợp với mô hình RAM và word-RAM.
2. **Số bit:** phù hợp khi kích thước biểu diễn của dữ liệu có ảnh hưởng đáng kể.
3. **Bộ nhớ phụ:** lượng bộ nhớ thuật toán cần thêm ngoài vùng lưu đầu vào, theo quy ước của bài toán.

Nếu một thuật toán dùng \(s(n)\) từ, mỗi từ có \(w\) bit, lượng bộ nhớ tương ứng là khoảng:

\[
s(n) \cdot w \text{ bit}
\]

Với \(w = \Theta(\log n)\), dùng \(O(n)\) từ tương ứng với \(O(n\log n)\) bit. Hai kết quả này không mâu thuẫn; chúng dùng đơn vị khác nhau.

Ví dụ, một mảng băm chứa tối đa \(n\) khóa, mỗi khóa vừa trong một từ, thường cần \(O(n)\) từ cho các khóa và cấu trúc phụ trợ. Nếu mỗi khóa là số nguyên \(b\) bit và \(b\) lớn hơn \(w\), riêng phần lưu khóa có thể cần \(O(nb)\) bit, tương đương \(O(nb/w)\) từ, chưa kể chi phí siêu dữ liệu và vùng trống của bảng.

### Bộ nhớ đầu vào và bộ nhớ phụ

Có hai quy ước báo cáo thường gặp:

- **Tổng không gian:** tính cả vùng lưu đầu vào và mọi vùng nhớ mà thuật toán dùng.
- **Không gian phụ:** chỉ tính phần bộ nhớ bổ sung do thuật toán tạo ra, không tính vùng chứa đầu vào ban đầu.

Khi so sánh hai lời giải, cần dùng cùng một quy ước. Một thuật toán sắp xếp tại chỗ có thể dùng \(O(1)\) hoặc \(O(\log n)\) bộ nhớ phụ tùy cách cài đặt, trong khi một thuật toán tạo mảng kết quả mới cần thêm \(O(n)\) từ. Cả hai vẫn phải có vùng nhớ chứa dữ liệu đầu vào nếu đầu vào được giữ trong bộ nhớ.

## 7. Khi giả định một phép toán là hằng số không còn phù hợp

Mô hình RAM đơn giản có thể che khuất chi phí của dữ liệu có kích thước thay đổi. Đặc biệt, cần thận trọng với số nguyên lớn, chuỗi dài và dữ liệu có cấu trúc phức tạp.

### Số nguyên lớn và độ phức tạp theo bit

Giả sử đầu vào là một số nguyên có \(b\) bit. Nếu mô hình tính phép cộng trên một số nguyên tùy ý là một thao tác, chi phí cộng sẽ là \(O(1)\). Nhưng trong cách biểu diễn nhị phân thông thường, phép cộng hai số \(b\) bit cần xử lý qua các bit và có thời gian \(O(b)\).

Tương tự, nhân hai số nguyên lớn có chi phí phụ thuộc thuật toán nhân được sử dụng. Nhân theo cách phổ thông cần \(O(b^2)\) thao tác bit. Vì vậy, khi độ dài số nguyên tăng theo đầu vào, phân tích theo bit có thể khác đáng kể với phân tích RAM đơn vị.

Ví dụ: nếu thuật toán cộng \(n\) số nguyên, mỗi số có tối đa \(b\) bit, thì:

- Theo RAM đơn vị với giả định mỗi phép cộng là hằng số, thời gian có thể được mô tả là \(O(n)\).
- Theo mô hình bit, mỗi phép cộng có thể cần \(O(b)\) thao tác bit, nên tổng chi phí là \(O(nb)\) trong trường hợp các giá trị và kết quả đều có độ dài cỡ \(b\). Nếu tổng có thể tăng lên đến \(b+\lceil\log_2 n\rceil\) bit, cần dùng độ dài bit của tổng trong phân tích chính xác hơn.

Đừng nhầm số lượng phần tử với độ dài biểu diễn. Một đầu vào chỉ có một số nguyên nhưng số đó có thể chứa rất nhiều bit.

### Phép toán trên chuỗi và cấu trúc dữ liệu

So sánh hai chuỗi không nhất thiết là \(O(1)\). Nếu mỗi chuỗi dài tối đa \(L\) ký tự, phép so sánh có thể cần \(O(L)\) thời gian trong trường hợp xấu. Tương tự, sao chép một mảng \(n\) phần tử thường cần \(O(n)\) thao tác, dù lời gọi hàm có thể chỉ chiếm một dòng mã.

Một mô hình chi phí hữu ích phải đếm công việc thực sự theo kích thước đối tượng được xử lý, không chỉ đếm số câu lệnh ở cấp ngôn ngữ lập trình.

## 8. RAM không mô tả đầy đủ hệ thống bộ nhớ vật lý

Máy tính thực có nhiều tầng lưu trữ với dung lượng và độ trễ khác nhau:

- Thanh ghi nằm gần bộ xử lý và thường có độ trễ thấp.
- Bộ nhớ đệm (cache) giữ dữ liệu được truy cập thường xuyên hoặc gần đây.
- RAM chính có dung lượng lớn hơn cache nhưng độ trễ truy cập thường cao hơn.
- SSD và ổ đĩa cung cấp dung lượng lưu trữ lâu dài, nhưng truy cập thường chậm hơn nhiều so với RAM.

Mô hình RAM cơ bản coi các lần truy cập ô nhớ có cùng chi phí. Nó không trực tiếp mô tả cache hit, cache miss, độ trễ truy cập RAM hay chi phí đọc dữ liệu từ đĩa.

Điều này giải thích vì sao hai thuật toán có cùng độ phức tạp tiệm cận có thể chạy khác nhau trên máy thật. Một thuật toán duyệt tuần tự mảng thường tận dụng tính cục bộ không gian tốt hơn một thuật toán nhảy đến các vị trí rời rạc. Mô hình RAM cơ bản có thể đếm số lần truy cập tương tự, nhưng cache của bộ xử lý có thể tạo ra chênh lệch lớn về thời gian.

### Khi nào cần mô hình khác?

| Tình huống | Mô hình nên cân nhắc | Đại lượng quan tâm |
|---|---|---|
| Dữ liệu và phép toán vừa trong từ máy | RAM hoặc word-RAM | Số thao tác và số từ nhớ |
| Số nguyên, chuỗi hoặc khóa có độ dài lớn | Mô hình độ phức tạp theo bit | Số thao tác trên bit và số bit lưu trữ |
| Dữ liệu lớn hơn RAM, phải đọc theo khối từ đĩa | Mô hình I/O hoặc external-memory | Số lần truyền khối giữa bộ nhớ trong và ngoài |
| Hiệu năng phụ thuộc cache | Mô hình cache-aware hoặc cache-oblivious | Cache miss và tính cục bộ truy cập |
| Thuật toán chạy trên nhiều bộ xử lý | Mô hình song song | Tổng công việc, đường găng và chi phí phối hợp |
| Cần biết thời gian trên một thiết bị cụ thể | Đo thực nghiệm | Thời gian, bộ nhớ và đặc điểm môi trường chạy |

Trong mô hình I/O, dữ liệu thường được truyền theo khối gồm \(B\) phần tử giữa bộ nhớ trong có dung lượng \(M\) và bộ nhớ ngoài. Khi đó, số lần truyền khối có thể là đại lượng quan trọng hơn số phép toán RAM. Ví dụ, thuật toán sắp xếp dữ liệu lớn cần tối ưu số lượt đọc và ghi khối để tránh truy cập đĩa quá nhiều.

Các mô hình này bổ sung cho nhau. RAM giúp phân tích cấu trúc thao tác cơ bản; mô hình I/O giúp đánh giá luồng dữ liệu lớn; đo thực nghiệm cho biết hiệu năng trong môi trường cụ thể.

## 9. Cách chọn và trình bày mô hình trong một bài phân tích

Trước khi tính độ phức tạp, hãy xác định các điểm sau:

1. **Kích thước đầu vào là gì?** Có thể là số phần tử \(n\), số đỉnh và cạnh của đồ thị, số bit \(b\), độ dài chuỗi \(L\), hoặc nhiều tham số cùng lúc.
2. **Đơn vị dữ liệu là gì?** Một phần tử có vừa trong một từ máy không? Địa chỉ và chỉ số có vừa trong từ không?
3. **Những thao tác nào được xem là cơ bản?** Có thể là đọc/ghi một từ, cộng, so sánh, phép toán logic hoặc truy cập một phần tử.
4. **Mỗi thao tác có chi phí nào?** Nếu dữ liệu có độ dài thay đổi, không nên tự động xem mọi phép toán trên nó là hằng số.
5. **Bộ nhớ được đo theo đơn vị nào?** Số từ, số bit, tổng không gian hay bộ nhớ phụ?
6. **Dữ liệu có nằm hoàn toàn trong RAM không?** Nếu phải truyền khối từ đĩa, cần thêm mô hình I/O.
7. **Mục tiêu là phân tích hay dự đoán hiệu năng thật?** Phân tích tiệm cận cho xu hướng; benchmark cho số đo trên phần cứng và dữ liệu cụ thể.

Một cách trình bày rõ ràng có thể viết như sau:

> Ta dùng mô hình word-RAM, trong đó mỗi từ có \(w\) bit, truy cập một từ và các phép toán số học cơ bản trên giá trị vừa trong một từ có chi phí hằng số. Kích thước đầu vào là \(n\) phần tử, mỗi phần tử vừa trong một từ. Độ phức tạp thời gian được tính theo số thao tác trên từ; bộ nhớ phụ được tính theo số từ, không bao gồm mảng đầu vào.

Nếu bài toán sử dụng số nguyên lớn hơn một từ hoặc dữ liệu không nằm hoàn toàn trong RAM, cần bổ sung giả định hoặc chuyển sang mô hình phù hợp. Nêu mô hình ngay từ đầu giúp người đọc hiểu vì sao một phép toán được tính là hằng số và kết quả có thể áp dụng trong phạm vi nào.

## 10. Những nhầm lẫn thường gặp

- **Coi RAM là bản sao chính xác của phần cứng:** RAM phân tích thuật toán là mô hình trừu tượng, không phản ánh trực tiếp cache, tốc độ RAM vật lý hay thiết bị lưu trữ.
- **Cho rằng truy cập ngẫu nhiên nghĩa là tìm kiếm giá trị mất \(O(1)\):** truy cập một địa chỉ đã biết là hằng số; tìm một giá trị chưa có chỉ mục vẫn có thể cần duyệt nhiều phần tử.
- **Mặc định mọi phép toán số học đều có chi phí hằng số:** giả định này chỉ phù hợp khi toán hạng vừa trong đơn vị dữ liệu của mô hình và phép toán thuộc tập lệnh được chọn.
- **Không nói rõ kích thước từ:** nếu một phần tử cần nhiều từ để biểu diễn, số lần đọc và ghi có thể tăng theo độ dài dữ liệu.
- **Trộn số từ với số bit:** \(O(n)\) từ không đồng nghĩa \(O(n)\) bit; cần nhân với số bit mỗi từ để đổi đơn vị.
- **Không phân biệt bộ nhớ đầu vào và bộ nhớ phụ:** hai báo cáo có thể khác nhau chỉ vì dùng quy ước đếm khác nhau.
- **Dùng RAM để giải thích mọi nút thắt hiệu năng:** dữ liệu ngoài bộ nhớ, cache miss hoặc giao tiếp giữa bộ xử lý có thể đòi hỏi mô hình bổ sung.

## 11. Tự kiểm tra cách áp dụng mô hình

**Tình huống 1.** Một thuật toán duyệt mảng \(n\) số nguyên, mỗi số vừa trong một từ máy, đúng một lần. Theo word-RAM, thời gian là bao nhiêu?

Đáp án: \(\Theta(n)\), vì mỗi phần tử được đọc và xử lý với số thao tác hằng số.

**Tình huống 2.** Một thuật toán dùng một mảng phụ có \(n\) phần tử, mỗi phần tử chiếm một từ \(w\) bit. Bộ nhớ phụ tính theo từ và theo bit là bao nhiêu?

Đáp án: \(\Theta(n)\) từ và \(\Theta(nw)\) bit. Nếu \(w=\Theta(\log n)\), lượng bộ nhớ là \(\Theta(n\log n)\) bit.

**Tình huống 3.** Một phép cộng hai số nguyên có \(b\) bit được tính là \(O(1)\) hay \(O(b)\)?

Đáp án: tùy mô hình. RAM đơn vị có thể tính là \(O(1)\) nếu phép cộng được quy ước là thao tác cơ bản trên số nguyên trừu tượng. Mô hình bit tính chi phí theo số bit và phép cộng thông thường cần \(O(b)\) thao tác bit.

**Tình huống 4.** Thuật toán đọc tuần tự một tệp lớn hơn RAM. Chỉ phân tích số phép toán RAM đã đủ chưa?

Đáp án: chưa đủ nếu mục tiêu là đánh giá chi phí đọc dữ liệu. Cần xét số khối truyền giữa bộ nhớ trong và ngoài bằng mô hình I/O.

**Tình huống 5.** Hai thuật toán đều có thời gian \(\Theta(n)\), nhưng một thuật toán truy cập mảng tuần tự còn thuật toán kia truy cập các vị trí rời rạc. Chúng có chắc chắn chạy nhanh như nhau trên máy thật không?

Đáp án: không. Mô hình RAM cơ bản có thể xem mỗi truy cập là hằng số, nhưng cache và tính cục bộ dữ liệu có thể làm thời gian thực tế khác nhau.

## 12. Kết nối mô hình RAM với mục tiêu phân tích thuật toán

Mô hình RAM cung cấp điểm xuất phát thống nhất để đếm thao tác và ô nhớ. Khi hiểu rõ giả định về truy cập ngẫu nhiên, kích thước từ và chi phí lệnh, người học có thể giải thích vì sao truy cập mảng theo chỉ số là hằng số, vì sao duyệt mảng là tuyến tính và vì sao bộ nhớ phụ phải được báo cáo cùng đơn vị.

Kết quả phân tích chỉ đáng tin khi mô hình phù hợp với dữ liệu và câu hỏi đang đặt ra. Với dữ liệu có kích thước từ cố định, word-RAM thường hữu ích. Với số nguyên hoặc chuỗi dài, cần xét chi phí theo bit. Với dữ liệu lớn hơn RAM, cần tính chi phí I/O. Với hệ thống cụ thể, cần đo thực nghiệm để quan sát tác động của cache, phần cứng và môi trường chạy.

Thói quen quan trọng là luôn công bố giả định trước khi kết luận. Khi mô hình, đơn vị đo và kích thước đầu vào được nêu rõ, kết quả về thời gian và bộ nhớ sẽ có thể kiểm tra, so sánh và áp dụng đúng phạm vi.

