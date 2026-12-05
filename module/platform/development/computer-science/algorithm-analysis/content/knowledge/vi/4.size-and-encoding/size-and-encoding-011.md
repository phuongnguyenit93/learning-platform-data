# Chuẩn hóa cách ký hiệu trước khi so sánh hai thuật toán

Hai thuật toán chỉ có thể được so sánh công bằng khi ta đang đo cùng một bài toán, cùng loại đầu vào, cùng cách hiểu kích thước và cùng mô hình chi phí. Nếu một phân tích dùng \(n\) là số phần tử, còn phân tích kia dùng \(n\) là số bit của dữ liệu, hai biểu thức Big-O có thể trông giống nhau nhưng đang mô tả những đại lượng khác nhau. Nếu một thuật toán được phân tích trên đồ thị thưa còn thuật toán kia trên đồ thị bất kỳ, kết luận cũng có thể gây hiểu nhầm.

**Chuẩn hóa ký hiệu** là bước xác định và thống nhất tên biến, kích thước đầu vào, cách mã hóa, giả định dữ liệu, trường hợp phân tích và tài nguyên được đo trước khi lập hoặc so sánh các hàm chi phí. Bước này giúp ta biết hai biểu thức độ phức tạp có thực sự cùng cơ sở hay không.

Bài học thuộc chương **Quy mô và mã hóa** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Để đánh giá một giải pháp theo quy mô đầu vào, ta cần mô tả kích thước và cách biểu diễn dữ liệu nhất quán trước khi đếm thao tác.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định biến kích thước phù hợp với từng loại đầu vào.
- Phân biệt số phần tử, giá trị dữ liệu và độ dài biểu diễn của dữ liệu.
- Chuẩn hóa ký hiệu cho mảng, đồ thị, ma trận, chuỗi, số nguyên lớn và tập truy vấn.
- Giữ nhiều tham số khi một kích thước duy nhất không mô tả đủ đầu vào.
- So sánh hai hàm chi phí chỉ khi chúng dùng cùng giả định, mô hình và tài nguyên.
- Nhận biết các kết luận sai do đổi ký hiệu, đổi cách mã hóa hoặc bỏ qua trường hợp đầu vào.

## 1. Vì sao cần chuẩn hóa trước khi phân tích?

Phân tích thuật toán thường kết thúc bằng một biểu thức như \(O(n)\), \(O(n\log n)\) hoặc \(O(n^2)\). Nhưng chữ \(n\) không tự mang một ý nghĩa cố định. Nó có thể là:

- Số phần tử trong một mảng.
- Số đỉnh của một đồ thị.
- Số ký tự trong chuỗi.
- Số byte của tệp.
- Số bit dùng để biểu diễn một số nguyên.
- Số truy vấn cần xử lý.

Nếu không định nghĩa \(n\), câu “thuật toán chạy trong \(O(n)\)” chưa đủ thông tin để so sánh.

Hãy xét hai cách xử lý một số nguyên dương \(x\):

- Thuật toán A lặp từ 1 đến \(x\), nên thực hiện \(\Theta(x)\) bước.
- Thuật toán B lặp qua từng bit của biểu diễn nhị phân của \(x\), nên thực hiện \(\Theta(\log x)\) bước.

Nếu đặt \(n=x\), ta mô tả A là \(\Theta(n)\) và B là \(\Theta(\log n)\). Nếu đặt \(b\) là số bit biểu diễn \(x\), thì \(b=\Theta(\log x)\), nên A có chi phí \(\Theta(2^b)\) trong khi B có chi phí \(\Theta(b)\) trên các giá trị có \(b\) bit. Hai cách đặt biến không mâu thuẫn; chúng mô tả cùng một thuật toán theo hai đại lượng đầu vào khác nhau.

Trước khi so sánh, hãy trả lời:

1. Hai thuật toán có giải cùng một đặc tả không?
2. Chúng nhận cùng dạng đầu vào và cùng điều kiện hợp lệ không?
3. Biến kích thước trong mỗi biểu thức đại diện cho đại lượng nào?
4. Dữ liệu được mã hóa và lưu trữ theo cách nào?
5. Đang đo thời gian, bộ nhớ, I/O, số phép so sánh hay tài nguyên nào khác?
6. Đang xét trường hợp xấu nhất, tốt nhất, trung bình, kỳ vọng hay chi phí khấu hao?

Chỉ khi các câu trả lời tương thích, việc so sánh biểu thức độ phức tạp mới có ý nghĩa.

## 2. Định nghĩa kích thước đầu vào bằng lượng thông tin

Một cách tổng quát để mô tả kích thước đầu vào là dùng độ dài biểu diễn của dữ liệu. Gọi \(\operatorname{enc}(x)\) là chuỗi bit mã hóa đầu vào \(x\), ta có thể định nghĩa:

\[
N(x)=|\operatorname{enc}(x)|
\]

Độ dài biểu diễn thường là một thước đo phù hợp trong phân tích theo bit và lý thuyết độ phức tạp. Trong phân tích thuật toán thông dụng, ta cũng dùng các đại lượng cấu trúc dễ hiểu hơn như số phần tử \(n\), số đỉnh \(V\) hoặc số cạnh \(E\).

Không phải lúc nào chỉ dùng độ dài mã hóa tổng quát cũng thuận tiện. Ví dụ, với đồ thị, giữ riêng \(V\) và \(E\) giúp ta thấy ảnh hưởng của mật độ cạnh. Với một tập truy vấn, giữ riêng kích thước dữ liệu \(n\) và số truy vấn \(q\) giúp tính chi phí chuẩn bị và xử lý truy vấn.

Nguyên tắc là chọn biến có ý nghĩa đối với thuật toán, ghi rõ định nghĩa và không thay đổi ý nghĩa của biến giữa các bước.

## 3. Quy ước ký hiệu cho những dạng đầu vào thường gặp

Một bảng ký hiệu thống nhất giúp các phép tính và kết luận dễ kiểm tra:

| Dạng đầu vào | Ký hiệu gợi ý | Ý nghĩa |
| --- | --- | --- |
| Mảng, danh sách | \(n\) | Số phần tử |
| Chuỗi | \(L\) hoặc \(n\) | Số ký tự, code point hoặc byte; phải nêu rõ đơn vị |
| Đồ thị | \(V,E\) | Số đỉnh và số cạnh |
| Ma trận | \(r,c\) | Số hàng và số cột |
| Số nguyên lớn | \(b\) | Số bit trong biểu diễn |
| Tập khóa có miền giới hạn | \(k\) hoặc \(U\) | Kích thước miền giá trị hoặc vũ trụ khóa |
| Tập truy vấn | \(q\) | Số truy vấn |
| Số luồng hoặc bộ xử lý | \(p\) | Số đơn vị xử lý song song |
| Dữ liệu truyền theo khối | \(B\) | Số phần tử hoặc byte trong một khối I/O |
| Bộ nhớ trong | \(M\) | Dung lượng bộ nhớ theo đơn vị đã nêu |

Đây là quy ước gợi ý, không phải luật bắt buộc. Một tài liệu có thể dùng \(n\) cho số đỉnh hoặc \(m\) cho số phần tử, miễn là định nghĩa nhất quán. Khi so sánh hai nguồn tài liệu, hãy đối chiếu định nghĩa thay vì giả định chữ cái có cùng ý nghĩa.

### Mảng và danh sách

Với mảng \(A\) có \(n\) phần tử:

\[
|A|=n
\]

Nếu mỗi phần tử có kích thước cố định \(w\) byte, vùng dữ liệu lưu trữ có kích thước xấp xỉ \(wn\) byte, chưa tính phần quản lý hoặc vùng nhớ phụ. Nếu phần tử có độ dài thay đổi, số phần tử \(n\) có thể chưa phản ánh tổng lượng dữ liệu; khi đó cần thêm tổng số byte hoặc tổng độ dài phần tử.

### Đồ thị

Với đồ thị \(G=(V,E)\), giữ riêng:

- \(V\): số đỉnh.
- \(E\): số cạnh.

Trong đồ thị vô hướng đơn, \(E\leq V(V-1)/2\), nên \(E=O(V^2)\). Đồ thị thưa thường có số cạnh cùng bậc với số đỉnh, chẳng hạn \(E=O(V)\). Đồ thị dày có thể có \(E=\Theta(V^2)\).

Một thuật toán duyệt danh sách kề thường có thời gian \(O(V+E)\). Nếu chỉ viết \(O(n)\), ta đã che mất ảnh hưởng của số cạnh. Chỉ có thể rút gọn thành \(O(V)\) khi nêu giả định phù hợp, chẳng hạn \(E=O(V)\).

### Ma trận

Với ma trận có \(r\) hàng và \(c\) cột, số ô là:

\[
N=rc
\]

Nếu ma trận vuông kích thước \(n\times n\), số ô là \(n^2\). Không nên gọi cả số hàng và tổng số ô cùng là \(n\) trong một phân tích nếu điều đó khiến biểu thức bị nhập nhằng.

### Chuỗi và văn bản

Độ dài chuỗi có thể được đo bằng số byte, số đơn vị mã, số code point hoặc số ký tự mà người dùng nhìn thấy. Các đại lượng này không nhất thiết bằng nhau trong mã hóa Unicode.

Ví dụ, một ký tự ngoài ASCII có thể cần nhiều byte trong UTF-8. Nếu thuật toán duyệt từng byte, chi phí nên được mô tả theo số byte \(B_s\). Nếu thuật toán xử lý từng code point, cần dùng số code point \(L\), đồng thời tính chi phí giải mã nếu có.

Khi so sánh hai thuật toán xử lý văn bản, hãy thống nhất đơn vị độ dài và cách xử lý ký tự nhiều byte, chuẩn hóa Unicode hoặc chuỗi có độ dài biến thiên.

## 4. Phân biệt giá trị số với độ dài mã hóa

Đây là một trong những khác biệt quan trọng nhất trong phân tích thuật toán số.

Với số nguyên dương \(x\), số bit trong biểu diễn nhị phân không dấu là:

\[
b=\lfloor\log_2 x\rfloor+1
\]

Do đó:

\[
b=\Theta(\log x)
\]

Một thuật toán có \(O(x)\) bước không phải là thuật toán tuyến tính theo độ dài đầu vào \(b\). Vì \(x\) có thể lớn cỡ \(2^b\), chi phí \(O(x)\) có thể là \(O(2^b)\) theo số bit.

### Ví dụ: vòng lặp theo giá trị và vòng lặp theo số bit

~~~text
PROCESS-VALUE(x):
    i = 0
    while i < x:
        do_constant_work()
        i = i + 1
~~~

Vòng lặp chạy \(x\) lần. Nếu đầu vào được biểu diễn bằng nhị phân và có \(b\) bit, thời gian theo \(b\) là \(\Theta(2^b)\) trong trường hợp \(x\) có độ dài \(b\) bit và giá trị gần mức tối đa có thể biểu diễn.

Trong khi đó:

~~~text
PROCESS-BITS(x):
    for each bit in binary_representation(x):
        do_constant_work()
~~~

Vòng lặp chạy \(b\) lần, nên có thời gian \(\Theta(b)\).

### Mã hóa nhị phân và mã hóa đơn phân

Cùng một giá trị \(x\) có thể được biểu diễn bằng các cách mã hóa khác nhau:

- **Nhị phân:** cần \(\Theta(\log x)\) bit.
- **Đơn phân (unary):** cần \(\Theta(x)\) ký hiệu.

Một thuật toán chạy \(O(x)\) có thể là tuyến tính theo độ dài đầu vào nếu đầu vào mã hóa đơn phân, nhưng là tăng theo hàm mũ theo độ dài đầu vào nếu mã hóa nhị phân. Vì thế, khi nói một bài toán có thuật toán thời gian đa thức theo kích thước đầu vào, cách mã hóa đầu vào là một phần của định nghĩa.

### Độ dài bit trong phép toán số học

Trong mô hình RAM đơn giản, phép cộng hai số vừa trong một từ máy có thể được xem là \(O(1)\). Với số nguyên \(b\) bit:

- Cộng hai số có thể cần \(O(b)\) thao tác bit.
- So sánh hai số có thể cần \(O(b)\) thao tác bit trong mô hình cơ bản.
- Nhân số nguyên lớn cần chi phí phụ thuộc vào thuật toán nhân được sử dụng; không nên mặc định là \(O(1)\).

Nếu thuật toán xử lý các số có độ dài tăng theo \(n\), bỏ qua chi phí theo bit có thể làm đánh giá thời gian thấp hơn đáng kể.

## 5. Khi một biến không đủ: giữ nhiều tham số

Một lỗi thường gặp là ép mọi đầu vào thành một biến \(n\) quá sớm. Nếu chi phí phụ thuộc vào nhiều đại lượng độc lập, hãy giữ các đại lượng đó trong hàm.

### Đồ thị: \(V\) và \(E\)

Xét hai cách duyệt đồ thị:

- Dùng danh sách kề: \(O(V+E)\).
- Dùng ma trận kề để kiểm tra mọi cặp đỉnh: \(O(V^2)\).

Nếu đồ thị thưa với \(E=O(V)\), thuật toán danh sách kề có thời gian \(O(V)\), còn việc quét ma trận vẫn cần \(O(V^2)\). Nếu đồ thị dày với \(E=\Theta(V^2)\), cả hai biểu thức đều có bậc \(O(V^2)\).

Việc giữ \(V,E\) giúp ta thấy sự khác biệt theo mật độ đồ thị. Nếu chỉ viết \(n\), kết luận có thể mất thông tin quan trọng.

### Dữ liệu và số truy vấn: \(n\) và \(q\)

Giả sử ta cần trả lời \(q\) truy vấn trên tập dữ liệu có \(n\) phần tử:

- Quét tuyến tính mỗi truy vấn: tổng thời gian \(O(qn)\).
- Sắp xếp dữ liệu một lần rồi tìm kiếm nhị phân: \(O(n\log n+q\log n)\).
- Xây dựng bảng băm rồi truy vấn: thời gian chuẩn bị thường tuyến tính kỳ vọng, mỗi truy vấn kỳ vọng gần hằng số trong các giả định thích hợp.

Không thể so sánh chỉ bằng cách ghi “tìm kiếm tuyến tính \(O(n)\), tìm kiếm nhị phân \(O(\log n)\)” nếu mục tiêu thực tế là xử lý toàn bộ \(q\) truy vấn. Cần tính cả chi phí chuẩn bị và số lần sử dụng.

### Kích thước và miền giá trị: \(n\) và \(k\)

Counting sort có thể sắp xếp \(n\) số nguyên thuộc miền giá trị có \(k\) khả năng trong \(O(n+k)\) thời gian và thường cần \(O(n+k)\) bộ nhớ phụ theo cách cài đặt phổ biến.

Merge sort có thời gian \(O(n\log n)\) với mô hình so sánh.

Nếu \(k=O(n)\), counting sort có thời gian \(O(n)\). Nếu \(k\) lớn hơn nhiều so với \(n\), mảng đếm có thể tốn nhiều thời gian và bộ nhớ. Chỉ ghi \(O(n)\) cho counting sort mà bỏ qua \(k\) là thiếu giả định.

## 6. Chuẩn hóa cách mã hóa và cấu trúc dữ liệu

Hai thuật toán có thể nhận cùng thông tin logic nhưng cách lưu trữ khác nhau. Cách biểu diễn ảnh hưởng đến kích thước dữ liệu, chi phí truy cập và chi phí chuyển đổi.

### Danh sách kề và ma trận kề

Với đồ thị có \(V\) đỉnh và \(E\) cạnh:

- Danh sách kề lưu các đỉnh kề nhau, thường dùng \(O(V+E)\) bộ nhớ.
- Ma trận kề lưu một ô cho mỗi cặp đỉnh, dùng \(O(V^2)\) bộ nhớ.

Nếu dữ liệu đầu vào đã là ma trận kề, đọc toàn bộ biểu diễn có thể cần \(O(V^2)\) thời gian ngay cả khi đồ thị thưa. Nếu đầu vào là danh sách cạnh, số lượng dữ liệu đầu vào thường tỷ lệ với \(V+E\).

Khi so sánh hai thuật toán, cần xác định:

- Chúng nhận cùng một biểu diễn hay có bước chuyển đổi?
- Chi phí chuyển đổi có được tính không?
- Bộ nhớ được đo theo số phần tử, số byte hay số từ máy?
- Thuật toán có duyệt toàn bộ biểu diễn hay chỉ truy cập một phần?

### Chuỗi và mã hóa

Một chuỗi có \(L\) code point có thể chiếm nhiều hơn \(L\) byte. Nếu một thuật toán chạy tuyến tính theo byte và thuật toán kia chạy tuyến tính theo code point, hai biểu thức chỉ có thể so sánh trực tiếp khi biết mối quan hệ giữa số byte và số code point trong miền dữ liệu đang xét.

Nếu dữ liệu đã được giải mã trước, thời gian giải mã có thể thuộc giai đoạn chuẩn bị. Nếu thuật toán phải giải mã trong mỗi lần xử lý, chi phí đó cần được tính vào hàm tổng.

## 7. Thống nhất trường hợp và cách lấy trung bình

Ngay cả khi hai thuật toán dùng cùng biến \(n\), ta vẫn có thể so sánh sai nếu một kết quả là trường hợp xấu nhất còn kết quả kia là trung bình.

Các cách phân tích thường gặp:

- **Tốt nhất:** chi phí nhỏ nhất trong các đầu vào hợp lệ có kích thước đã cho.
- **Xấu nhất:** chi phí lớn nhất trong các đầu vào hợp lệ có kích thước đã cho.
- **Trung bình theo đầu vào:** kỳ vọng theo một phân phối đầu vào được xác định.
- **Kỳ vọng của thuật toán ngẫu nhiên:** cố định đầu vào, lấy kỳ vọng theo các lựa chọn ngẫu nhiên của thuật toán.
- **Khấu hao:** giới hạn tổng chi phí của một chuỗi thao tác, rồi phân bổ chi phí trên chuỗi.

Ví dụ, quicksort có thể có thời gian kỳ vọng \(O(n\log n)\) khi chọn chốt ngẫu nhiên, nhưng thời gian xấu nhất vẫn là \(O(n^2)\). Merge sort có thời gian xấu nhất \(O(n\log n)\). Nếu so sánh bảo đảm trong trường hợp xấu nhất, cần đặt hai cận xấu nhất cạnh nhau. Nếu so sánh kỳ vọng, phải nêu phân phối hoặc cơ chế ngẫu nhiên tương ứng.

Chi phí khấu hao \(O(1)\) cho một thao tác thêm vào mảng động cũng không thể đặt trực tiếp cạnh thời gian xấu nhất \(O(n)\) của một lần thêm khi chưa nói rõ đang so sánh một thao tác hay cả chuỗi thao tác.

## 8. Chuẩn hóa tài nguyên và đơn vị đo

Một biểu thức độ phức tạp luôn mô tả một loại tài nguyên cụ thể. Trước khi so sánh, hãy thống nhất tài nguyên:

- Thời gian hoặc số thao tác.
- Bộ nhớ phụ hoặc bộ nhớ đỉnh.
- Số phép so sánh.
- Số lần truyền khối I/O.
- Work và span trong mô hình song song.
- Thông lượng hoặc độ trễ trong phép đo thực nghiệm.

Ví dụ, thuật toán A có thời gian \(O(n\log n)\) nhưng cần bộ nhớ phụ \(O(n)\). Thuật toán B có thời gian \(O(n^2)\) nhưng chỉ cần bộ nhớ phụ \(O(1)\). Không thể kết luận thuật toán nào tốt hơn cho mọi trường hợp chỉ từ một tài nguyên. Quyết định phụ thuộc vào giới hạn thời gian, bộ nhớ và quy mô đầu vào của hệ thống.

Đơn vị cũng cần rõ ràng:

- \(B\) có thể là byte mỗi khối I/O hoặc số phần tử mỗi khối; phải định nghĩa.
- \(M\) có thể là byte hoặc số phần tử chứa được trong bộ nhớ.
- Bộ nhớ có thể là byte, từ máy hoặc số phần tử.
- Thời gian đồng hồ có thể là nano giây, mili giây hoặc giây.

Không cộng hoặc so sánh các đại lượng khác đơn vị nếu chưa chuyển đổi hoặc xây dựng mô hình phù hợp.

## 9. Quy trình chuẩn hóa trước khi so sánh hai thuật toán

Hãy lập một bản mô tả chung trước khi đưa hai biểu thức Big-O lên bàn cân:

1. **Thống nhất đặc tả:** xác nhận hai thuật toán giải cùng một bài toán và phải trả cùng loại kết quả.
2. **Thống nhất miền đầu vào:** ghi rõ tiền điều kiện như dữ liệu đã sắp xếp, đồ thị liên thông, trọng số không âm hoặc miền khóa bị giới hạn.
3. **Định nghĩa kích thước:** chọn \(n\), \(V,E\), \(r,c\), \(L,b,q\) hoặc một tập tham số phù hợp; viết ý nghĩa và đơn vị của từng biến.
4. **Nêu cách mã hóa:** cho biết dữ liệu được biểu diễn bằng mảng, danh sách, ma trận, chuỗi byte, số nguyên nhị phân hay dạng khác.
5. **Thống nhất mô hình:** xác định RAM, mô hình theo bit, I/O hoặc song song; nêu thao tác nào được tính là cơ bản.
6. **Thống nhất trường hợp:** cả hai cùng là cận xấu nhất, cùng là kỳ vọng theo giả định tương ứng hoặc cùng một loại phân tích khác.
7. **Thống nhất tài nguyên:** so sánh thời gian với thời gian, bộ nhớ với bộ nhớ hoặc các đại lượng đã được quy đổi rõ ràng.
8. **Viết hàm chi phí đầy đủ:** giữ các tham số độc lập trước khi áp dụng giả định như \(E=O(V)\) hoặc \(k=O(n)\).
9. **Rút gọn theo cùng giả định:** chỉ bỏ hằng số và thành phần bậc thấp hơn sau khi các hàm đã được đặt trên cùng cơ sở.
10. **Kiểm tra quy mô thực tế:** nếu cần quyết định triển khai, đo thêm thời gian đồng hồ, bộ nhớ và I/O trên dữ liệu đại diện.

## 10. Ví dụ tổng hợp: so sánh hai cách duyệt đồ thị

Giả sử hai chương trình đều duyệt từ một đỉnh nguồn và thăm các đỉnh có thể tiếp cận:

- Chương trình A dùng danh sách kề.
- Chương trình B dùng ma trận kề.

Ta chuẩn hóa đầu vào là đồ thị \(G=(V,E)\), với cùng tập đỉnh, cùng tập cạnh và cùng điều kiện về hướng cạnh.

Trong danh sách kề, mỗi đỉnh được đưa vào hàng đợi tối đa một lần và mỗi cạnh được xét một số lần hằng. Thời gian là \(O(V+E)\). Bộ nhớ biểu diễn đồ thị là \(O(V+E)\).

Trong ma trận kề, để tìm các đỉnh kề với một đỉnh hiện tại, chương trình phải quét một hàng có \(V\) ô. Qua tối đa \(V\) đỉnh, thời gian là \(O(V^2)\). Bộ nhớ biểu diễn là \(O(V^2)\).

Nếu đồ thị thưa với \(E=O(V)\):

\[
T_A=O(V), \qquad T_B=O(V^2)
\]

Nếu đồ thị dày với \(E=\Theta(V^2)\):

\[
T_A=O(V^2), \qquad T_B=O(V^2)
\]

Hai chương trình cùng giải một bài toán nhưng có chi phí khác nhau theo mật độ cạnh và biểu diễn dữ liệu. Nếu chỉ so sánh bằng biến \(n\) mà không nói \(n\) là gì, ta dễ bỏ qua điều kiện quyết định kết quả.

## 11. Những lỗi chuẩn hóa thường gặp

- **Dùng cùng chữ cái nhưng khác ý nghĩa:** \(n\) ở tài liệu thứ nhất là số phần tử, còn ở tài liệu thứ hai là số bit. Hãy so sánh định nghĩa, không so sánh tên biến.
- **Dùng giá trị thay cho độ dài biểu diễn:** thuật toán \(O(x)\) theo giá trị số có thể là tăng theo hàm mũ theo số bit của \(x\).
- **Bỏ tham số độc lập:** viết \(O(V)\) cho thuật toán phụ thuộc \(V+E\) mà không có giả định về \(E\).
- **Quên miền giá trị:** counting sort phụ thuộc cả \(n\) và \(k\), không chỉ \(n\).
- **Không thống nhất đơn vị chuỗi:** số byte và số ký tự Unicode có thể khác nhau.
- **Bỏ chi phí chuyển đổi:** đổi ma trận sang danh sách kề hoặc giải mã chuỗi có thể tốn thời gian và bộ nhớ.
- **So sánh khác trường hợp:** cận xấu nhất không thể đặt cạnh thời gian kỳ vọng mà không giải thích.
- **So sánh khác tài nguyên:** thời gian và bộ nhớ là hai đại lượng khác nhau.
- **Rút gọn quá sớm:** áp dụng \(E=O(V)\) hoặc \(k=O(n)\) trước khi xác nhận dữ liệu thỏa giả định.
- **Dùng benchmark thay cho định nghĩa:** số liệu đo không thể tự xác định biến kích thước hoặc mô hình chi phí.

## Kết luận

Chuẩn hóa ký hiệu là điều kiện để phép so sánh độ phức tạp có ý nghĩa. Trước khi so sánh hai thuật toán, hãy thống nhất bài toán, miền đầu vào, biến kích thước, cách mã hóa, mô hình tính toán, trường hợp phân tích và tài nguyên được đo. Với đầu vào nhiều chiều, giữ nhiều tham số như \(V,E\), \(n,q\) hoặc \(n,k\) cho đến khi có giả định rõ ràng để rút gọn.

Khi các đại lượng đã được chuẩn hóa, ta mới có thể so sánh các hàm chi phí một cách có cơ sở. Việc này giúp tránh nhầm lẫn giữa giá trị và độ dài mã hóa, giữa đồ thị thưa và dày, giữa thời gian xấu nhất và kỳ vọng, cũng như giữa thời gian và bộ nhớ. Nếu cần chọn giải pháp cho một hệ thống thật, hãy kết hợp kết luận lý thuyết với phép đo thực nghiệm trên đúng loại dữ liệu và quy mô dự kiến.
