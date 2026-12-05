# Mảng cố định, mảng động và danh sách liên kết theo từng phép toán

Mảng cố định, mảng động và danh sách liên kết đều có thể lưu một dãy phần tử, nhưng chi phí thao tác của chúng khác nhau vì cách tổ chức bộ nhớ khác nhau.

Mảng đặt các phần tử liên tiếp, nên truy cập theo chỉ số nhanh. Mảng động vẫn giữ cách lưu liên tiếp nhưng có thể cấp phát vùng lớn hơn khi cần. Danh sách liên kết lưu từng nút riêng và nối chúng bằng con trỏ, nên việc chèn hoặc xóa tại một nút đã biết có thể nhanh, nhưng truy cập phần tử theo chỉ số phải đi qua các nút trước đó.

Không có cấu trúc nào nhanh nhất cho mọi thao tác. Muốn chọn đúng, cần hỏi chương trình thường truy cập theo chỉ số hay duyệt tuần tự, thêm/xóa ở đầu hay cuối, chèn giữa dãy hay chỉ cập nhật giá trị, và có sẵn vị trí hoặc con trỏ đến phần tử hay không. Một kết luận như “danh sách liên kết chèn nhanh hơn mảng” chỉ đúng trong điều kiện cụ thể: vị trí nút đã được tìm thấy và chi phí cấp phát, quản lý con trỏ được chấp nhận.

Bài học thuộc chương **Chi phí cấu trúc dữ liệu** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Trong bài này, ta dùng phân tích theo từng phép toán để so sánh thời gian, bộ nhớ và đặc tính truy cập của ba cấu trúc dữ liệu cơ bản.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả cách mảng cố định, mảng động và danh sách liên kết tổ chức phần tử.
- So sánh truy cập theo chỉ số, tìm kiếm, cập nhật và duyệt tuần tự.
- Phân tích chèn/xóa ở đầu, cuối và giữa dãy.
- Phân biệt chi phí tệ nhất của một lần thêm với chi phí khấu hao của nhiều lần thêm vào mảng động.
- Giải thích vai trò của capacity, resize, con trỏ và locality bộ nhớ.
- Tính bộ nhớ dữ liệu và overhead của từng cấu trúc.
- Chọn cấu trúc phù hợp dựa trên mẫu thao tác thực tế.

## 1. Ba cách tổ chức cùng một dãy dữ liệu

### Mảng cố định

Mảng lưu các phần tử trong một vùng nhớ liên tiếp. Kích thước hoặc sức chứa được xác định khi tạo mảng và không tự thay đổi trong suốt vòng đời của mảng theo mô hình đang xét.

Nếu mỗi phần tử chiếm \(w\) byte và mảng có \(n\) ô, vùng dữ liệu cần khoảng:

\[
S_{\mathrm{array}}=\Theta(nw)
\]

Địa chỉ phần tử thứ \(i\) có thể được tính trực tiếp từ địa chỉ đầu:

\[
\operatorname{addr}(A[i])
=\operatorname{base}(A)+i\cdot w
\]

Vì vậy, truy cập phần tử theo chỉ số không cần duyệt qua các phần tử trước.

Mảng cố định có thể chứa một số phần tử đang sử dụng nhỏ hơn số ô được cấp phát. Phần chưa dùng vẫn chiếm vùng nhớ của mảng. Nếu kích thước thật sự không thể thay đổi, muốn chứa thêm dữ liệu phải tạo mảng khác hoặc dùng một cấu trúc khác.

### Mảng động

Mảng động cũng lưu phần tử liên tiếp, nhưng quản lý hai đại lượng:

- **length (size):** số phần tử đang được sử dụng.
- **capacity:** số phần tử tối đa có thể chứa trong vùng đã cấp phát hiện tại.

Luôn có \(0\leq n\leq C\), với \(n\) là length và \(C\) là capacity. Khi \(n<C\), thêm phần tử vào cuối thường chỉ cần ghi vào ô kế tiếp. Khi \(n=C\), cấu trúc phải cấp phát vùng lớn hơn, sao chép hoặc di chuyển các phần tử sang vùng mới rồi giải phóng vùng cũ.

Nếu capacity tỷ lệ với số phần tử, bộ nhớ là \(O(n)\), nhưng có thể lớn hơn lượng dữ liệu đang dùng do phần dung lượng dự phòng.

### Danh sách liên kết

Danh sách liên kết lưu mỗi phần tử trong một **nút**. Nút chứa dữ liệu và một hoặc nhiều con trỏ đến nút khác.

Danh sách liên kết đơn:

~~~text
head
 |
 v
[data | next] -> [data | next] -> [data | null]
~~~

Danh sách liên kết kép:

~~~text
null <- [prev | data | next] <-> [prev | data | next] <-> [prev | data | next] -> null
~~~

Danh sách liên kết đơn thường chỉ có con trỏ next. Danh sách liên kết kép có cả prev và next, giúp đi lùi và xóa một nút đã biết thuận tiện hơn, đổi lại mỗi nút tốn thêm bộ nhớ cho con trỏ.

Các nút thường không nằm liên tiếp trong bộ nhớ. Muốn đến nút thứ \(i\), ta phải lần theo các liên kết từ đầu danh sách hoặc từ một đầu thích hợp.

## 2. Bảng tổng quan độ phức tạp

Bảng sau giả định:

- Mảng có đủ capacity khi thêm một phần tử vào cuối; thao tác resize được xét riêng.
- Danh sách liên kết có con trỏ head; danh sách kép có thể có thêm tail.
- “Chèn/xóa tại nút đã biết” nghĩa là đã có con trỏ trực tiếp đến nút và, với danh sách đơn, đã có thông tin nút đứng trước khi cần.
- Tìm kiếm là tìm một giá trị bất kỳ, không giả định dữ liệu đã sắp xếp.

| Phép toán | Mảng cố định | Mảng động | Danh sách liên kết |
| --- | --- | --- | --- |
| Truy cập theo chỉ số | \(O(1)\) | \(O(1)\) | \(O(n)\) |
| Cập nhật theo chỉ số đã biết | \(O(1)\) | \(O(1)\) | \(O(n)\) để tìm nút; \(O(1)\) khi đã có nút |
| Tìm kiếm không có thứ tự | \(O(n)\) | \(O(n)\) | \(O(n)\) |
| Duyệt toàn bộ | \(O(n)\) | \(O(n)\) | \(O(n)\) |
| Thêm ở đầu | \(O(n)\) nếu phải dời phần tử | \(O(n)\) nếu phải dời phần tử | \(O(1)\) |
| Xóa ở đầu | \(O(n)\) nếu phải dời phần tử | \(O(n)\) nếu phải dời phần tử | \(O(1)\) |
| Thêm ở cuối | \(O(1)\) nếu còn ô trống; không thể nếu đầy | \(O(1)\) khấu hao, \(O(n)\) tệ nhất khi resize | \(O(1)\) nếu có tail; nếu không có tail có thể \(O(n)\) |
| Xóa ở cuối | \(O(1)\) nếu chỉ giảm số phần tử logic | \(O(1)\) khấu hao trong cấu trúc có chính sách co phù hợp | \(O(n)\) với danh sách đơn; \(O(1)\) với danh sách kép có tail |
| Chèn/xóa giữa dãy | \(O(n)\) do dịch chuyển | \(O(n)\) do dịch chuyển | \(O(1)\) khi đã có đúng vị trí và liên kết cần thiết; \(O(n)\) nếu phải tìm vị trí |

Các cận trên mô tả số thao tác theo kích thước dãy, không phải thời gian tuyệt đối trên mọi máy. Hằng số, locality, bộ cấp phát và kiểu dữ liệu có thể làm kết quả thực nghiệm khác nhau.

## 3. Truy cập và cập nhật theo chỉ số

### Mảng cố định và mảng động

Do các phần tử nằm liên tiếp, địa chỉ phần tử thứ \(i\) được tính bằng phép cộng offset. Truy cập phần tử tại chỉ số i vì vậy có thời gian \(O(1)\), không phụ thuộc i hay số phần tử n.

Gán một giá trị mới vào một ô đã biết cũng là \(O(1)\), nếu phép gán phần tử có chi phí hằng số theo mô hình đang dùng.

Mảng động có cùng lợi thế truy cập chỉ số như mảng cố định. Việc có thể resize không làm chậm thao tác truy cập chỉ số trong trường hợp thông thường.

### Danh sách liên kết

Danh sách liên kết không có công thức địa chỉ trực tiếp cho nút thứ i. Để truy cập chỉ số i, cần bắt đầu từ head và đi qua i liên kết:

~~~text
node = head
repeat i times:
    node = node.next
return node.data
~~~

Thời gian là \(O(i)\), và trong trường hợp xấu nhất là \(O(n)\). Nếu danh sách kép có tail, có thể bắt đầu từ đầu gần hơn, nhưng truy cập ngẫu nhiên vẫn có cận \(O(n)\).

Nếu đã có con trỏ trực tiếp đến một nút, đọc hoặc cập nhật dữ liệu của nút đó là \(O(1)\). Đây là khác biệt quan trọng giữa “cập nhật nút đã biết” và “cập nhật phần tử ở chỉ số i”.

## 4. Tìm kiếm và duyệt tuần tự

### Tìm kiếm tuyến tính

Nếu dữ liệu chưa được sắp xếp, cả ba cấu trúc thường phải kiểm tra lần lượt các phần tử:

~~~text
for each element x:
    if x == target:
        return found
return not_found
~~~

Trường hợp xấu nhất phải xem n phần tử, nên thời gian \(O(n)\). Mảng và danh sách liên kết đều có cận này cho tìm kiếm tuyến tính.

### Tìm kiếm trên mảng đã sắp xếp

Mảng hỗ trợ truy cập chỉ số \(O(1)\), nên có thể dùng tìm kiếm nhị phân trong \(O(\log n)\) thời gian.

Danh sách liên kết không có truy cập ngẫu nhiên. Dù dữ liệu đã sắp xếp, việc tìm phần tử giữa một đoạn vẫn cần đi theo các con trỏ. Do đó không thể áp dụng tìm kiếm nhị phân với chi phí \(O(\log n)\) như trên mảng. Một lần tìm vị trí trong danh sách liên kết thông thường vẫn có thể cần \(O(n)\) lần di chuyển.

### Duyệt toàn bộ

Duyệt mảng thường đi tuần tự qua các địa chỉ liên tiếp. Duyệt danh sách liên kết đi theo next. Cả hai cần \(O(n)\) bước, nhưng tốc độ thực tế có thể khác do cách truy cập bộ nhớ:

- Mảng có locality không gian tốt; các phần tử gần nhau thường nằm trên cùng hoặc các cache line lân cận.
- Nút liên kết có thể phân tán; mỗi lần theo con trỏ có thể gây cache miss.
- Danh sách có thêm thao tác đọc con trỏ và kiểm tra kết thúc.

Vì vậy, hai cấu trúc cùng \(O(n)\) không nhất thiết có thời gian thực thi gần nhau.

## 5. Thêm và xóa ở đầu

### Mảng

Để chèn phần tử mới vào đầu, mọi phần tử hiện tại phải dịch sang phải một vị trí để tạo ô trống:

~~~text
for i = n down to 1:
    A[i] = A[i - 1]
A[0] = value
~~~

Có thể phải di chuyển n phần tử, nên thời gian \(O(n)\). Với mảng cố định, thao tác chỉ thực hiện được nếu còn ô trống hoặc có một vùng nhớ đã dành sẵn; nếu đầy thì không thể chèn mà không thay đổi vùng chứa.

Xóa phần tử đầu cũng cần dịch các phần tử còn lại sang trái để lấp khoảng trống, thường là \(O(n)\).

### Danh sách liên kết

Với danh sách đơn, chèn ở đầu chỉ cần tạo nút mới, đặt new.next = head rồi cập nhật head. Xóa đầu chỉ cần chuyển head sang nút kế tiếp và giải phóng nút cũ.

~~~text
push_front(x):
    node = new Node(x)
    node.next = head
    head = node

pop_front():
    if head == null:
        report_empty
    old = head
    head = head.next
    release(old)
~~~

Hai thao tác này có thời gian \(O(1)\), không cần duyệt danh sách. Danh sách kép cũng thực hiện trong \(O(1)\), đồng thời phải cập nhật thêm liên kết prev của nút kế tiếp nếu tồn tại.

## 6. Thêm và xóa ở cuối

### Mảng cố định

Nếu còn ô trống, thêm ở cuối chỉ cần ghi vào ô kế tiếp và tăng số phần tử logic, nên là \(O(1)\). Nếu mảng đã đầy, cấu trúc không thể tự mở rộng; cần báo đầy hoặc tạo vùng chứa mới theo một chính sách bên ngoài.

Xóa ở cuối thường chỉ cần giảm length. Không cần dịch chuyển phần tử nào, nên là \(O(1)\). Dữ liệu cũ có thể vẫn còn trong ô nhớ nhưng không còn thuộc phạm vi phần tử đang sử dụng.

### Mảng động

Khi capacity còn chỗ, thêm ở cuối là \(O(1)\). Khi đầy, mảng động thường:

1. Cấp phát một vùng liên tiếp lớn hơn.
2. Sao chép hoặc di chuyển n phần tử cũ.
3. Ghi phần tử mới.
4. Cập nhật con trỏ vùng dữ liệu và capacity.
5. Giải phóng vùng cũ khi không còn cần.

Một lần thêm kích hoạt resize có chi phí \(O(n)\). Tuy nhiên, nếu capacity tăng theo cấp số nhân, nhiều lần thêm liên tiếp có chi phí khấu hao \(O(1)\) cho mỗi lần thêm. Phần này được phân tích chi tiết ở mục 13.

Xóa ở cuối chỉ giảm length nên thường là \(O(1)\). Một số thư viện có thể co capacity khi mảng trở nên quá thưa; khi đó một lần xóa kích hoạt co mảng có thể tốn \(O(n)\), nhưng chính sách ngưỡng phù hợp có thể giữ chi phí khấu hao thấp.

### Danh sách liên kết đơn

Nếu chỉ có head, muốn thêm ở cuối phải đi đến nút cuối, nên \(O(n)\). Nếu có thêm con trỏ tail, ta có thể nối nút mới trực tiếp và cập nhật tail trong \(O(1)\).

Xóa ở cuối phức tạp hơn. Với danh sách đơn có tail, ta biết nút cuối nhưng vẫn cần tìm nút đứng trước để cập nhật next của nó và làm tail mới. Việc tìm nút trước cần duyệt từ head, nên là \(O(n)\).

### Danh sách liên kết kép

Danh sách kép có prev và next. Nếu duy trì cả head và tail, có thể thêm hoặc xóa ở cuối trong \(O(1)\):

- Thêm: nối nút mới sau tail cũ, cập nhật tail.
- Xóa: chuyển tail sang tail.prev, cập nhật tail.next hoặc head nếu danh sách rỗng.

Đổi lại, mỗi nút cần lưu thêm một con trỏ và mọi thao tác nối/xóa phải duy trì tính nhất quán của cả hai hướng liên kết.

## 7. Hàng đợi, ngăn xếp và deque nhìn từ chi phí thao tác

Các cấu trúc trừu tượng như stack, queue và deque có thể được cài đặt bằng mảng động, mảng vòng hoặc danh sách liên kết. Khi chọn cách cài đặt, cần xem các phép toán mà cấu trúc trừu tượng yêu cầu.

### Ngăn xếp (stack)

Stack hỗ trợ push và pop ở cùng một đầu. Mảng động có thể dùng cuối mảng làm đỉnh:

- Push: append, \(O(1)\) khấu hao và \(O(n)\) khi resize.
- Pop: giảm length ở cuối, thường \(O(1)\).
- Xem phần tử đỉnh: truy cập chỉ số cuối, \(O(1)\).

Danh sách liên kết có thể dùng head làm đỉnh:

- Push: chèn đầu, \(O(1)\).
- Pop: xóa đầu, \(O(1)\).
- Xem đỉnh: đọc head, \(O(1)\).

Cả hai đều hỗ trợ các thao tác stack trong thời gian hằng số khấu hao hoặc hằng số tùy cách cài đặt. Mảng thường có locality tốt hơn; danh sách liên kết không cần resize nhưng cấp phát từng nút.

### Hàng đợi (queue)

Queue thêm ở cuối và xóa ở đầu. Nếu dùng mảng thông thường và mỗi lần xóa đầu đều dịch phần tử, dequeue tốn \(O(n)\). Có thể tránh điều này bằng:

- **Mảng vòng:** dùng hai chỉ số head/tail và quay vòng trong vùng cấp phát; enqueue/dequeue thường \(O(1)\), hoặc \(O(1)\) khấu hao nếu mảng vòng tự mở rộng.
- **Danh sách liên kết có head và tail:** enqueue ở tail và dequeue ở head đều \(O(1)\).

Nếu cần giới hạn bộ nhớ, mảng vòng cố định có thể báo đầy khi hết capacity. Nếu cần tăng linh hoạt, có thể dùng mảng vòng động hoặc danh sách liên kết.

### Deque

Deque hỗ trợ thêm/xóa ở cả hai đầu. Danh sách liên kết kép có head/tail thực hiện các thao tác này trong \(O(1)\). Một mảng vòng cũng có thể hỗ trợ hai đầu trong \(O(1)\), với resize khấu hao nếu cần.

Không nên dùng mảng thường và dịch toàn bộ phần tử ở đầu cho một queue hoặc deque có nhiều thao tác, vì chi phí mỗi lần xóa đầu là \(O(n)\).

## 8. Ví dụ tính tổng chi phí theo chuỗi thao tác

Phân tích một phép toán riêng lẻ chưa đủ khi cấu trúc có chi phí khấu hao. Ta cần xét chuỗi thao tác mà chương trình thực hiện.

### Ví dụ A: thêm n phần tử vào cuối mảng động

Giả sử capacity tăng gấp đôi:

- Mỗi append không resize ghi một phần tử, chi phí \(O(1)\).
- Các lần resize sao chép lần lượt khoảng \(1,2,4,\ldots\) phần tử.
- Tổng số phần tử sao chép là \(O(n)\).
- Tổng số lần ghi phần tử mới cũng là \(O(n)\).

Vậy n lần append tốn tổng \(O(n)\), trung bình khấu hao \(O(1)\) mỗi lần. Một append riêng lẻ đúng lúc resize vẫn có thể tốn \(O(n)\).

### Ví dụ B: thêm n phần tử vào đầu mảng

Mỗi lần thêm ở đầu phải dịch toàn bộ phần tử hiện có:

\[
0+1+2+\cdots+(n-1)
=\frac{n(n-1)}2
=\Theta(n^2)
\]

Do đó, n lần chèn đầu vào mảng tốn \(\Theta(n^2)\) tổng thời gian. Đây không phải trường hợp được cứu bởi phân tích khấu hao của append cuối.

### Ví dụ C: thêm n phần tử vào đầu danh sách liên kết

Mỗi lần chèn đầu chỉ cập nhật một số con trỏ, \(O(1)\). n lần chèn tốn tổng \(O(n)\), tức \(O(1)\) trung bình mỗi lần. Danh sách liên kết phù hợp hơn nếu thao tác thêm đầu diễn ra thường xuyên và không cần truy cập ngẫu nhiên.

## 9. Đo thực nghiệm và diễn giải kết quả

Big-O mô tả tốc độ tăng theo kích thước đầu vào trong một mô hình. Khi so sánh các cài đặt thật, cần đo cùng mẫu thao tác và cùng điều kiện.

### Những đại lượng nên đo

- Thời gian cho từng loại thao tác và cho cả chuỗi thao tác.
- Số lần resize và tổng số phần tử đã sao chép.
- Capacity so với length của mảng động.
- Bộ nhớ đỉnh, số lần cấp phát và dung lượng metadata.
- Cache miss hoặc chỉ số hiệu năng bộ nhớ nếu công cụ hỗ trợ.
- Độ trễ trung vị và các phân vị cao khi yêu cầu thời gian phản hồi ổn định.

### Cách thiết kế benchmark

1. Chọn các kích thước n tăng dần, bao gồm cả trường hợp nhỏ và lớn.
2. Dùng cùng dữ liệu và cùng chuỗi thao tác cho các cấu trúc được so sánh.
3. Tách riêng truy cập chỉ số, tìm kiếm, duyệt, chèn đầu, chèn cuối và xóa.
4. Với mảng động, đo cả chuỗi append dài để quan sát chi phí khấu hao; không chỉ đo một lần append.
5. Với danh sách liên kết, phân biệt thời gian tìm nút với thời gian cập nhật liên kết khi đã có con trỏ.
6. Làm nóng chương trình và lặp phép đo để giảm ảnh hưởng của khởi động, JIT hoặc nhiễu hệ thống.
7. Ghi rõ ngôn ngữ, runtime, allocator, kiểu phần tử, chính sách capacity và cấu hình máy.

Nếu một lần append mất nhiều thời gian bất thường, có thể đó là lần resize. Nếu đo cả chuỗi append, các lần đắt này được phân tán trên nhiều thao tác và phản ánh chi phí khấu hao. Nếu benchmark danh sách liên kết bằng cách tìm nút trước mỗi lần chèn, kết quả phải tính cả thời gian tìm vị trí, không chỉ thời gian cập nhật con trỏ.

## 10. Những lỗi thường gặp khi so sánh

- **Nói danh sách liên kết luôn chèn nhanh hơn mảng:** chỉ đúng khi đã có con trỏ đến vị trí thích hợp; tìm vị trí theo chỉ số vẫn \(O(n)\).
- **Gọi append mảng động là \(O(1)\) tệ nhất:** một lần resize có thể tốn \(O(n)\); \(O(1)\) là cận khấu hao cho chuỗi thao tác với chính sách tăng capacity phù hợp.
- **Quên điều kiện có tail:** thêm cuối danh sách liên kết đơn là \(O(1)\) nếu có tail, nhưng có thể \(O(n)\) nếu chỉ có head.
- **Cho rằng tail làm xóa cuối danh sách đơn thành \(O(1)\):** vẫn cần tìm nút đứng trước tail.
- **Không phân biệt chỉ số với con trỏ nút:** truy cập theo chỉ số trong danh sách liên kết là \(O(n)\); thao tác trên nút đã biết có thể là \(O(1)\).
- **Bỏ qua dịch chuyển phần tử:** chèn/xóa giữa mảng thường phải dịch chuyển một đoạn dài.
- **So sánh Big-O như thể là thời gian thực tế:** cache, locality, cấp phát và hằng số có thể quyết định hiệu năng ở kích thước vừa phải.
- **Bỏ qua overhead bộ nhớ:** danh sách liên kết lưu thêm con trỏ và metadata cho từng nút.
- **Benchmark sai chuỗi thao tác:** đo một lần append không phản ánh chi phí khấu hao; đo chèn tại vị trí đã biết không phản ánh chi phí tìm vị trí.
- **Bỏ qua bộ nhớ đỉnh khi resize:** vùng cũ và vùng mới có thể cùng tồn tại trong lúc sao chép.

## 11. Quy trình chọn cấu trúc dữ liệu

Khi chọn giữa mảng cố định, mảng động và danh sách liên kết, hãy làm theo trình tự:

1. Xác định số phần tử tối đa hoặc tốc độ thay đổi kích thước.
2. Liệt kê các thao tác thường gặp và tần suất tương đối của chúng.
3. Ghi rõ thao tác cần chỉ số, giá trị, iterator hay con trỏ nút.
4. Ước lượng chi phí truy cập, tìm kiếm, duyệt, chèn và xóa theo đúng điều kiện.
5. Với mảng động, xét cả resize tệ nhất và chi phí khấu hao.
6. Với danh sách liên kết, xác định có head, tail, liên kết đơn hay kép.
7. Tính bộ nhớ dữ liệu, capacity dự phòng và overhead con trỏ.
8. Xem xét locality, cache và chi phí cấp phát.
9. Nếu hiệu năng thực tế quan trọng, benchmark trên chuỗi thao tác đại diện.
10. Chọn cấu trúc có tổng chi phí phù hợp nhất với workload, không chỉ dựa vào một thao tác đơn lẻ.

## 12. Chèn và xóa ở giữa dãy

Đây là nơi sự khác biệt giữa mảng và danh sách liên kết thể hiện rõ, nhưng cần phân biệt chi phí **tìm vị trí** với chi phí **thay đổi cấu trúc tại vị trí đã biết**.

### Mảng cố định và mảng động

Chèn tại chỉ số i cần dịch các phần tử từ i đến cuối sang phải. Xóa tại chỉ số i cần dịch phần sau sang trái. Trong trường hợp xấu nhất, số phần tử dịch chuyển là \(O(n)\), nên cả hai thao tác là \(O(n)\).

Mảng động có thể cần resize thêm nếu chèn khi capacity đã đầy, nhưng dịch chuyển giữa mảng vẫn là thành phần \(O(n)\). Resize không làm thay đổi bậc tiệm cận của chèn giữa.

### Danh sách liên kết

Nếu đã có con trỏ đến nút đứng trước vị trí cần chèn, danh sách đơn có thể nối nút mới bằng một số phép gán con trỏ:

~~~text
insert_after(node, x):
    new = Node(x)
    new.next = node.next
    node.next = new
~~~

Thời gian là \(O(1)\). Xóa nút sau một nút đã biết cũng có thể cập nhật liên kết trong \(O(1)\).

Với danh sách kép, nếu đã có con trỏ trực tiếp đến nút cần xóa, ta có thể nối nút trước với nút sau trong \(O(1)\), không cần tìm predecessor.

Nhưng nếu yêu cầu là “chèn tại chỉ số i” và ta chỉ có head, danh sách liên kết phải đi qua i nút để tìm vị trí. Tổng thời gian vẫn là \(O(n)\). Tương tự, xóa tại chỉ số i cũng tốn \(O(n)\) để tìm nút trước hoặc nút cần xóa.

### So sánh đúng điều kiện

| Yêu cầu | Mảng | Danh sách liên kết |
| --- | --- | --- |
| Chèn sau một chỉ số i | \(O(n)\) do dịch chuyển | \(O(n)\) để tìm nút, rồi \(O(1)\) để nối |
| Chèn sau một nút đã có con trỏ | \(O(n)\) do dịch chuyển | \(O(1)\) |
| Xóa tại chỉ số i | \(O(n)\) do dịch chuyển | \(O(n)\) để tìm nút/vị trí |
| Xóa một nút kép đã biết | \(O(n)\) do dịch chuyển | \(O(1)\) nếu đã có con trỏ nút |

Khi đánh giá API hoặc bài toán, hãy ghi rõ đầu vào của thao tác là chỉ số, iterator, con trỏ nút hay vị trí đã được tìm sẵn. Đây là yếu tố quyết định cận thời gian.

## 13. Mảng động và phân tích khấu hao cho append

Một mảng động thường tăng capacity theo hệ số cố định \(g>1\), ví dụ gấp đôi, khi vùng hiện tại đầy. Giả sử ban đầu capacity là một hằng số và mỗi lần resize phải sao chép tất cả phần tử đang có.

### Chi phí một lần thêm

Nếu còn chỗ, append chỉ ghi một phần tử mới: chi phí \(O(1)\). Nếu đầy, phải sao chép n phần tử sang vùng mới: chi phí \(O(n)\).

Do đó, cận tệ nhất của **một lần append riêng lẻ** là \(O(n)\). Không nên nói mỗi lần append luôn là \(O(1)\) theo nghĩa tệ nhất.

### Tổng chi phí của n lần append

Giả sử capacity tăng gấp đôi. Các lần resize xảy ra khi số phần tử đạt gần:

\[
1,2,4,8,\ldots,2^k
\]

Tổng số phần tử phải sao chép qua tất cả các lần resize đến khi có n phần tử bị chặn bởi cấp số nhân:

\[
1+2+4+\cdots+2^{k-1}<2^k=O(n)
\]

Ngoài sao chép, có n lần ghi phần tử mới, tổng \(O(n)\). Vì vậy, tổng chi phí của n lần append là \(O(n)\), và chi phí trung bình trên mỗi lần là:

\[
\frac{O(n)}{n}=O(1)
\]

Đây là **chi phí khấu hao**: một số lần thêm riêng lẻ đắt, nhưng qua một chuỗi thao tác, chi phí trung bình mỗi thao tác bị chặn bởi hằng số.

### Ví dụ bảng capacity

| Số phần tử sau thao tác | Capacity minh họa | Có resize? |
| ---: | ---: | --- |
| 1 | 1 | Có |
| 2 | 2 | Có |
| 3 | 4 | Có |
| 4 | 4 | Không |
| 5 | 8 | Có |
| 6 | 8 | Không |
| 7 | 8 | Không |
| 8 | 8 | Không |
| 9 | 16 | Có |

Các giá trị đầu tiên phụ thuộc chính sách khởi tạo cụ thể; bảng chỉ minh họa cách tăng gấp đôi. Kết luận \(O(1)\) khấu hao không phụ thuộc chính xác capacity ban đầu.

### Dùng phương pháp tổng hợp

Để phân tích n lần append:

1. Gán chi phí hằng số cho mỗi lần ghi phần tử mới.
2. Cộng số phần tử phải sao chép ở mỗi lần resize.
3. Nhận ra các kích thước sao chép tạo thành cấp số nhân.
4. Dùng tổng cấp số nhân để chứng minh tổng sao chép \(O(n)\).
5. Chia tổng chi phí cho n thao tác để được \(O(1)\) khấu hao.

Kết quả này phụ thuộc chính sách tăng capacity theo cấp số nhân. Nếu mỗi lần chỉ tăng thêm một ô, chuỗi append có thể cần tổng \(1+2+\cdots+(n-1)=\Theta(n^2)\) lần sao chép.

## 14. Co mảng động và tránh resize liên tục

Nếu mảng động chỉ tăng capacity mà không bao giờ giảm, một ứng dụng thêm nhiều phần tử rồi xóa gần hết vẫn có thể giữ một vùng nhớ lớn. Một số cấu trúc vì thế giảm capacity khi số phần tử đang dùng thấp hơn một ngưỡng.

Tuy nhiên, nếu tăng và giảm capacity tại cùng một ngưỡng, một chuỗi thao tác quanh ngưỡng có thể liên tục sao chép dữ liệu qua lại. Hiện tượng này gọi là **thrashing**.

Một chính sách thường dùng là:

- Tăng capacity khi mảng đầy, chẳng hạn nhân đôi.
- Giảm capacity khi length nhỏ hơn hoặc bằng một phần tư capacity.
- Khi giảm, đặt capacity mới khoảng một nửa capacity cũ, nhưng không thấp hơn dung lượng tối thiểu.

Khoảng cách giữa ngưỡng tăng và ngưỡng giảm tạo ra vùng đệm. Sau một lần resize, cần nhiều thao tác thêm hoặc xóa trước khi có thể resize theo chiều ngược lại. Nhờ vậy, chi phí sao chép được phân tán qua đủ nhiều thao tác và chi phí khấu hao vẫn có thể là \(O(1)\) cho thêm/xóa cuối.

Chi tiết ngưỡng cụ thể phụ thuộc thư viện. Khi phân tích một triển khai, cần xem chính sách tăng/giảm capacity thực tế thay vì mặc định mọi mảng động đều dùng cùng một hệ số.

## 15. Bộ nhớ và overhead của từng cấu trúc

### Mảng cố định

Với n ô, mỗi phần tử w byte, bộ nhớ dữ liệu là \(\Theta(nw)\). Nếu chỉ dùng k ô với \(k<n\), toàn bộ vùng n ô vẫn được dành chỗ. Ưu điểm là không có con trỏ riêng cho từng phần tử và vùng dữ liệu liên tiếp.

### Mảng động

Nếu length là n và capacity là C, vùng phần tử cần khoảng \(Cw\) byte, cộng một lượng nhỏ metadata cho con trỏ, length và capacity. Khi capacity tăng theo hệ số cố định và không nhỏ hơn n, bộ nhớ là \(O(n)\), nhưng có thể có phần chưa dùng.

Trong một lần resize, vùng mới và vùng cũ có thể cùng tồn tại trong lúc sao chép. Bộ nhớ đỉnh tạm thời có thể gần tổng hai vùng, tức vẫn \(O(n)\) nhưng hệ số lớn hơn đáng kể so với capacity cuối.

### Danh sách liên kết đơn và kép

Nếu mỗi nút lưu dữ liệu w byte và một con trỏ p byte, danh sách đơn cần xấp xỉ:

\[
S_{\mathrm{singly}}=\Theta(n(w+p))
\]

Danh sách kép có hai con trỏ trong mỗi nút:

\[
S_{\mathrm{doubly}}=\Theta(n(w+2p))
\]

Đây là mô hình đơn giản; thực tế còn có header cấp phát, căn chỉnh, padding và có thể có con trỏ head/tail ở cấp danh sách. Với phần tử nhỏ, overhead con trỏ và bộ cấp phát có thể chiếm tỷ lệ lớn so với dữ liệu.

### Ví dụ so sánh định tính

Giả sử phần tử chỉ là một số nguyên 32 bit nhưng con trỏ máy là 64 bit. Mỗi nút danh sách đơn cần ít nhất 4 byte dữ liệu và 8 byte con trỏ, chưa tính metadata và căn chỉnh. Danh sách kép cần thêm một con trỏ nữa. Mảng lưu các số nguyên liên tiếp chỉ cần phần dữ liệu cùng một metadata nhỏ cho cả mảng.

Vì vậy, danh sách liên kết có thể dùng bộ nhớ nhiều hơn đáng kể dù số phần tử bằng nhau. Nếu dữ liệu lớn và phần tử có kích thước lớn, tỷ lệ overhead giảm; nếu phần tử nhỏ, overhead trở nên đáng kể.

## 16. Locality bộ nhớ và hiệu năng thực tế

Ký pháp tiệm cận đếm số thao tác theo kích thước đầu vào, nhưng hiệu năng thực tế còn phụ thuộc cách CPU và hệ thống bộ nhớ phục vụ các truy cập.

### Cache line và truy cập tuần tự

CPU thường truyền dữ liệu giữa bộ nhớ chính và cache theo khối gọi là cache line. Khi mảng được duyệt tuần tự, một lần nạp cache line thường mang theo nhiều phần tử kế tiếp. Những lần truy cập tiếp theo có thể sử dụng dữ liệu đã nằm trong cache.

Mảng cũng thuận lợi cho:

- Prefetch phần tử kế tiếp.
- Vectorization hoặc SIMD khi kiểu dữ liệu và phép toán phù hợp.
- Lưu trữ gọn, ít con trỏ và ít lần cấp phát.
- Duyệt tuần tự với locality không gian tốt.

### Truy cập theo con trỏ

Trong danh sách liên kết, địa chỉ nút kế tiếp chỉ biết sau khi đọc con trỏ của nút hiện tại. Nếu các nút phân tán, CPU khó dự đoán trước địa chỉ tiếp theo và có thể phải chờ cache miss. Vì vậy, duyệt danh sách liên kết thường chậm hơn duyệt mảng trong thực tế, dù cả hai đều \(O(n)\).

### Không suy ra thời gian thực tế chỉ từ Big-O

Một thao tác \(O(1)\) trên danh sách liên kết có thể cần cấp phát nút, cập nhật nhiều con trỏ và xử lý bộ nhớ. Một thao tác \(O(n)\) trên mảng có thể rất nhanh với n nhỏ vì sao chép một vùng liên tiếp được tối ưu hóa. Cần kết hợp phân tích tiệm cận với đo thực nghiệm trên kích thước và phân bố dữ liệu đại diện.

## 17. Các biến thể và điều kiện của danh sách liên kết

### Danh sách đơn có head

Hỗ trợ chèn/xóa đầu \(O(1)\), duyệt tiến \(O(n)\). Không thể đi lùi và không thể xóa cuối \(O(1)\) chỉ bằng tail vì cần tìm nút trước tail.

### Danh sách đơn có head và tail

Thêm cuối được \(O(1)\), nhưng xóa cuối vẫn \(O(n)\) do phải tìm predecessor. Con trỏ tail không thay thế được liên kết ngược.

### Danh sách kép có head và tail

Thêm/xóa ở cả hai đầu đều \(O(1)\). Nếu có con trỏ trực tiếp đến một nút, có thể xóa nút đó trong \(O(1)\). Tìm nút theo giá trị hoặc theo chỉ số vẫn \(O(n)\).

### Danh sách vòng

Trong danh sách vòng, nút cuối nối về nút đầu. Cấu trúc này hữu ích khi cần lặp tuần hoàn hoặc duy trì một vị trí hiện hành. Nó không tự làm truy cập theo chỉ số thành \(O(1)\); muốn đến phần tử thứ i vẫn phải đi theo liên kết.

## 18. Chọn cấu trúc theo mẫu thao tác

### Ưu tiên mảng hoặc mảng động khi

- Cần truy cập ngẫu nhiên theo chỉ số thường xuyên.
- Cần tìm kiếm nhị phân trên dữ liệu đã sắp xếp.
- Duyệt tuần tự là thao tác chủ đạo.
- Muốn tận dụng locality, cache và vectorization.
- Cần biểu diễn gọn với ít overhead cho từng phần tử.
- Số phần tử thay đổi và muốn append cuối có chi phí khấu hao thấp: dùng mảng động.

### Ưu tiên danh sách liên kết khi

- Thường xuyên thêm/xóa ở đầu.
- Có sẵn con trỏ hoặc iterator đến vị trí cần chèn/xóa.
- Không cần truy cập ngẫu nhiên theo chỉ số.
- Muốn nối hoặc tách các đoạn danh sách bằng thao tác con trỏ phù hợp.
- Chấp nhận overhead bộ nhớ và chi phí cấp phát từng nút.

### Ví dụ chọn cấu trúc

| Tình huống | Lựa chọn thường hợp lý | Lý do |
| --- | --- | --- |
| Danh sách điểm số, thường đọc theo chỉ số và duyệt | Mảng động | Truy cập \(O(1)\), duyệt tuần tự tốt, append khấu hao \(O(1)\) |
| Hàng đợi chỉ thêm cuối và xóa đầu | Mảng vòng hoặc deque | Tránh dịch toàn bộ phần tử ở đầu |
| Thường xuyên chèn sau một iterator đã có | Danh sách liên kết | Thay đổi liên kết \(O(1)\) |
| Cần tìm kiếm nhị phân trên dãy đã sắp xếp | Mảng | Truy cập chỉ số giữa \(O(1)\) |
| Dữ liệu nhỏ, số lượng cố định | Mảng cố định | Bộ nhớ gọn, không cần resize |
| Duyệt tuần tự qua hàng triệu phần tử | Thường là mảng | Locality tốt và ít overhead |

Đây là gợi ý theo mẫu thao tác, không phải quy tắc tuyệt đối. Ví dụ, hàng đợi có thể dùng mảng vòng hoặc danh sách liên kết; lựa chọn còn phụ thuộc giới hạn capacity, phân bổ bộ nhớ và yêu cầu latency.

## 15. Ví dụ tính tổng chi phí theo chuỗi thao tác

Phân tích một phép toán riêng lẻ chưa đủ khi cấu trúc có chi phí khấu hao. Ta cần xét chuỗi thao tác mà chương trình thực hiện.

### Ví dụ A: thêm n phần tử vào cuối mảng động

Giả sử capacity tăng gấp đôi:

- Mỗi append không resize ghi một phần tử, chi phí \(O(1)\).
- Các lần resize sao chép lần lượt khoảng \(1,2,4,\ldots\) phần tử.
- Tổng số phần tử sao chép là \(O(n)\).
- Tổng số lần ghi phần tử mới cũng là \(O(n)\).

Vậy n lần append tốn tổng \(O(n)\), trung bình khấu hao \(O(1)\) mỗi lần. Một append riêng lẻ đúng lúc resize vẫn có thể tốn \(O(n)\).

### Ví dụ B: thêm n phần tử vào đầu mảng

Mỗi lần thêm ở đầu phải dịch toàn bộ phần tử hiện có:

\[
0+1+2+\cdots+(n-1)
=\frac{n(n-1)}2
=\Theta(n^2)
\]

Do đó, n lần chèn đầu vào mảng tốn \(\Theta(n^2)\) tổng thời gian. Đây không phải trường hợp được cứu bởi phân tích khấu hao của append cuối.

### Ví dụ C: thêm n phần tử vào đầu danh sách liên kết

Mỗi lần chèn đầu chỉ cập nhật một số con trỏ, \(O(1)\). n lần chèn tốn tổng \(O(n)\), tức \(O(1)\) trung bình mỗi lần. Danh sách liên kết phù hợp hơn nếu thao tác thêm đầu diễn ra thường xuyên và không cần truy cập ngẫu nhiên.

## 16. Đo thực nghiệm và diễn giải kết quả

Big-O mô tả tốc độ tăng theo kích thước đầu vào trong một mô hình. Khi so sánh các cài đặt thật, cần đo cùng mẫu thao tác và cùng điều kiện.

### Những đại lượng nên đo

- Thời gian cho từng loại thao tác và cho cả chuỗi thao tác.
- Số lần resize và tổng số phần tử đã sao chép.
- Capacity so với length của mảng động.
- Bộ nhớ đỉnh, số lần cấp phát và dung lượng metadata.
- Cache miss hoặc chỉ số hiệu năng bộ nhớ nếu công cụ hỗ trợ.
- Độ trễ trung vị và các phân vị cao khi yêu cầu thời gian phản hồi ổn định.

### Cách thiết kế benchmark

1. Chọn các kích thước n tăng dần, bao gồm cả trường hợp nhỏ và lớn.
2. Dùng cùng dữ liệu và cùng chuỗi thao tác cho các cấu trúc được so sánh.
3. Tách riêng truy cập chỉ số, tìm kiếm, duyệt, chèn đầu, chèn cuối và xóa.
4. Với mảng động, đo cả chuỗi append dài để quan sát chi phí khấu hao; không chỉ đo một lần append.
5. Với danh sách liên kết, phân biệt thời gian tìm nút với thời gian cập nhật liên kết khi đã có con trỏ.
6. Làm nóng chương trình và lặp phép đo để giảm ảnh hưởng của khởi động, JIT hoặc nhiễu hệ thống.
7. Ghi rõ ngôn ngữ, runtime, allocator, kiểu phần tử, chính sách capacity và cấu hình máy.

Nếu một lần append mất nhiều thời gian bất thường, có thể đó là lần resize. Nếu đo cả chuỗi append, các lần đắt này được phân tán trên nhiều thao tác và phản ánh chi phí khấu hao. Nếu benchmark danh sách liên kết bằng cách tìm nút trước mỗi lần chèn, kết quả phải tính cả thời gian tìm vị trí, không chỉ thời gian cập nhật con trỏ.

## 17. Những lỗi thường gặp khi so sánh

- **Nói danh sách liên kết luôn chèn nhanh hơn mảng:** chỉ đúng khi đã có con trỏ đến vị trí thích hợp; tìm vị trí theo chỉ số vẫn \(O(n)\).
- **Gọi append mảng động là \(O(1)\) tệ nhất:** một lần resize có thể tốn \(O(n)\); \(O(1)\) là cận khấu hao cho chuỗi thao tác với chính sách tăng capacity phù hợp.
- **Quên điều kiện có tail:** thêm cuối danh sách liên kết đơn là \(O(1)\) nếu có tail, nhưng có thể \(O(n)\) nếu chỉ có head.
- **Cho rằng tail làm xóa cuối danh sách đơn thành \(O(1)\):** vẫn cần tìm nút đứng trước tail.
- **Không phân biệt chỉ số với con trỏ nút:** truy cập theo chỉ số trong danh sách liên kết là \(O(n)\); thao tác trên nút đã biết có thể là \(O(1)\).
- **Bỏ qua dịch chuyển phần tử:** chèn/xóa giữa mảng thường phải dịch chuyển một đoạn dài.
- **So sánh Big-O như thể là thời gian thực tế:** cache, locality, cấp phát và hằng số có thể quyết định hiệu năng ở kích thước vừa phải.
- **Bỏ qua overhead bộ nhớ:** danh sách liên kết lưu thêm con trỏ và metadata cho từng nút.
- **Benchmark sai chuỗi thao tác:** đo một lần append không phản ánh chi phí khấu hao; đo chèn tại vị trí đã biết không phản ánh chi phí tìm vị trí.
- **Bỏ qua bộ nhớ đỉnh khi resize:** vùng cũ và vùng mới có thể cùng tồn tại trong lúc sao chép.

## 18. Quy trình chọn cấu trúc dữ liệu

Khi chọn giữa mảng cố định, mảng động và danh sách liên kết, hãy làm theo trình tự:

1. Xác định số phần tử tối đa hoặc tốc độ thay đổi kích thước.
2. Liệt kê các thao tác thường gặp và tần suất tương đối của chúng.
3. Ghi rõ thao tác cần chỉ số, giá trị, iterator hay con trỏ nút.
4. Ước lượng chi phí truy cập, tìm kiếm, duyệt, chèn và xóa theo đúng điều kiện.
5. Với mảng động, xét cả resize tệ nhất và chi phí khấu hao.
6. Với danh sách liên kết, xác định có head, tail, liên kết đơn hay kép.
7. Tính bộ nhớ dữ liệu, capacity dự phòng và overhead con trỏ.
8. Xem xét locality, cache và chi phí cấp phát.
9. Nếu hiệu năng thực tế quan trọng, benchmark trên chuỗi thao tác đại diện.
10. Chọn cấu trúc có tổng chi phí phù hợp nhất với workload, không chỉ dựa vào một thao tác đơn lẻ.

## Kết luận

Mảng cố định và mảng động cho truy cập chỉ số \(O(1)\), duyệt tuần tự tốt và tìm kiếm nhị phân hiệu quả khi dữ liệu đã sắp xếp. Mảng động còn hỗ trợ append \(O(1)\) khấu hao nhờ tăng capacity theo cấp số nhân, dù một lần resize riêng lẻ có thể tốn \(O(n)\). Danh sách liên kết hỗ trợ chèn/xóa ở đầu và thao tác tại nút đã biết trong \(O(1)\), nhưng truy cập theo chỉ số và tìm vị trí vẫn \(O(n)\); danh sách kép đổi thêm bộ nhớ để xóa nút đã biết và thao tác ở hai đầu thuận tiện hơn.

Khi so sánh, luôn tách chi phí tìm vị trí khỏi chi phí thay đổi cấu trúc, phân biệt cận tệ nhất với cận khấu hao và tính cả bộ nhớ phụ. Locality và overhead cấp phát cũng ảnh hưởng đáng kể đến thời gian thực tế. Cấu trúc phù hợp là cấu trúc giảm tổng chi phí của những thao tác mà chương trình thực sự thực hiện.