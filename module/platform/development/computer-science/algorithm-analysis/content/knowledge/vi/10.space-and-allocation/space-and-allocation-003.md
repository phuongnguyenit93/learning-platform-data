# Biến cục bộ, cấu trúc phụ và bộ đệm tạm

Khi phân tích một thuật toán, ngoài thời gian chạy ta cần biết chương trình phải giữ bao nhiêu dữ liệu trong bộ nhớ để hoàn thành công việc. Một vòng lặp có thể dùng rất ít bộ nhớ nếu chỉ giữ vài biến đếm; một thuật toán khác có thể tạo mảng phụ, bảng băm, hàng đợi, ngăn xếp hoặc bản sao của dữ liệu đầu vào. Những thành phần này quyết định **không gian phụ (auxiliary space)** và có thể trở thành giới hạn quan trọng khi kích thước đầu vào tăng.

Không gian sử dụng không chỉ là tổng số biến được khai báo. Ta cần xét kích thước từng biến, số phần tử của cấu trúc dữ liệu, độ sâu lời gọi đệ quy, dung lượng bộ đệm và lượng dữ liệu còn sống đồng thời. Một chương trình có thể cấp phát nhiều bộ nhớ trong suốt quá trình chạy nhưng chỉ giữ một phần nhỏ tại cùng một thời điểm; ngược lại, một số bản sao lớn có thể cùng tồn tại và làm mức sử dụng bộ nhớ đỉnh tăng mạnh.

Bài học thuộc chương **Không gian và cấp phát** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Trong bài này, trọng tâm là cách nhận diện và tính bộ nhớ dành cho biến cục bộ, cấu trúc dữ liệu phụ, stack và bộ đệm tạm.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt không gian đầu vào, không gian đầu ra và không gian phụ.
- Ước lượng bộ nhớ của biến cục bộ theo số lượng và kích thước biểu diễn.
- Tính bộ nhớ của mảng, bảng băm, hàng đợi, ngăn xếp và cấu trúc phụ.
- Phân tích bộ nhớ stack do lời gọi đệ quy hoặc lời gọi hàm lồng nhau tạo ra.
- Xác định bộ nhớ đỉnh bằng cách xét dữ liệu còn sống đồng thời.
- Phân biệt tổng lượng cấp phát với lượng bộ nhớ đang được giữ.
- Đánh giá bộ đệm tạm, bản sao dữ liệu và đánh đổi giữa thời gian với bộ nhớ.

## 1. Các loại bộ nhớ cần phân biệt

Gọi \(n\) là kích thước đầu vào và \(S(n)\) là lượng bộ nhớ cần thiết theo một mô hình biểu diễn đã chọn. Trước khi tính, cần xác định phạm vi bộ nhớ đang đo.

### Không gian đầu vào

Đây là bộ nhớ dùng để lưu dữ liệu mà thuật toán nhận. Ví dụ, một mảng gồm \(n\) số nguyên, mỗi số chiếm \(w\) byte, cần khoảng \(wn\) byte cho phần dữ liệu thô.

Trong nhiều phân tích thuật toán, đầu vào được xem là đã có sẵn và không tính vào không gian phụ. Tuy nhiên, khi đánh giá mức sử dụng bộ nhớ của cả chương trình, đầu vào vẫn chiếm RAM và phải được tính.

### Không gian đầu ra

Đây là bộ nhớ dùng để lưu kết quả mà thuật toán phải trả về. Một thuật toán tạo ra mảng kết quả gồm \(n\) phần tử thường cần \(O(n)\) không gian đầu ra.

Một số tài liệu tính đầu ra vào tổng không gian, một số tài liệu báo riêng đầu ra và không gian phụ. Vì vậy, khi đọc một kết luận như \(O(n)\) bộ nhớ, hãy kiểm tra tác giả có tính mảng kết quả hay không.

### Không gian phụ

Không gian phụ là bộ nhớ bổ sung mà thuật toán sử dụng ngoài vùng lưu đầu vào, thường được xét riêng với vùng kết quả đầu ra. Các thành phần phổ biến gồm:

- Biến cục bộ và tham số.
- Mảng hoặc cấu trúc dữ liệu tạm.
- Bản sao của đầu vào hoặc một phần đầu vào.
- Stack của lời gọi hàm và đệ quy.
- Bộ đệm phục vụ sắp xếp, đọc ghi hoặc chuyển đổi dữ liệu.

Một cách báo cáo rõ ràng là nêu riêng:

\[
S_{\mathrm{total}}(n)
=S_{\mathrm{input}}(n)
+S_{\mathrm{output}}(n)
+S_{\mathrm{aux}}(n)
\]

Đây là cách phân rã khái niệm; trong chương trình thực tế, một số vùng có thể dùng chung hoặc được giải phóng trước khi vùng khác được cấp phát.

## 2. Biến cục bộ và tham số

Biến cục bộ thường chỉ cần một lượng bộ nhớ cố định nếu số lượng biến không phụ thuộc kích thước đầu vào và mỗi biến có kích thước biểu diễn cố định trong mô hình đang dùng.

Ví dụ:

~~~text
SUM(A, n):
    total = 0
    i = 0
    while i < n:
        total = total + A[i]
        i = i + 1
    return total
~~~

Thuật toán chỉ cần một số biến như total và i. Trong mô hình RAM với từ máy đủ chứa chỉ số và tổng, không gian phụ là \(O(1)\), dù mảng đầu vào có \(n\) phần tử.

### Khi biến cục bộ không còn là hằng số

Không phải mọi biến được khai báo bên trong hàm đều dùng \(O(1)\) bộ nhớ. Kích thước của đối tượng mà biến tham chiếu có thể phụ thuộc vào đầu vào:

~~~text
PROCESS(A, n):
    temporary = new array[n]
    ...
~~~

Biến tham chiếu temporary có thể chỉ chiếm một từ máy, nhưng vùng mảng mà nó trỏ tới cần \(O(n)\) bộ nhớ. Phân tích phải tính vùng dữ liệu được cấp phát, không chỉ tính kích thước biến tham chiếu.

Tương tự, một biến số nguyên lớn có thể cần nhiều từ máy khi số bit của giá trị tăng theo đầu vào. Trong mô hình theo bit, một số nguyên có \(b\) bit cần \(O(b)\) bit lưu trữ; không thể luôn xem nó là một biến có chi phí không gian hằng số.

### Tham số hàm và bản sao

Truyền một mảng bằng tham chiếu thường chỉ truyền địa chỉ hoặc mô tả vùng dữ liệu, nên không tạo bản sao toàn bộ mảng. Truyền theo giá trị trong một ngôn ngữ hoặc API có thể sao chép đối tượng, tùy kiểu dữ liệu và ngữ nghĩa của lời gọi.

Ví dụ, nếu mỗi lời gọi sao chép mảng \(n\) phần tử, một lời gọi có thể cần \(O(n)\) bộ nhớ bổ sung. Nếu hàm chỉ nhận tham chiếu, bộ nhớ bổ sung cho tham số thường là \(O(1)\), chưa tính các cấu trúc mà hàm tạo ra.

Khi phân tích, hãy xác định:

- Tham số là giá trị, tham chiếu hay một dạng view/slice.
- Có sao chép dữ liệu khi gọi hàm hay không.
- Hàm có tạo bản sao để tránh sửa đầu vào hay không.
- Các bản sao có tồn tại đồng thời trong các lời gọi lồng nhau hay không.

## 3. Cấu trúc dữ liệu phụ

Một thuật toán thường cần cấu trúc phụ để lưu trạng thái đã xử lý, phần tử chờ xử lý, kết quả trung gian hoặc thông tin tra cứu. Bộ nhớ của cấu trúc thường phụ thuộc số phần tử mà nó giữ.

| Cấu trúc | Lượng phần tử tối đa thường gặp | Bộ nhớ phụ điển hình |
| --- | ---: | --- |
| Một vài biến đếm | Hằng số | \(O(1)\) |
| Mảng đánh dấu | \(n\) | \(O(n)\) |
| Tập đã thăm | Tối đa \(n\) đỉnh | \(O(n)\) |
| Hàng đợi BFS | Tối đa \(n\) đỉnh | \(O(n)\) |
| Ngăn xếp DFS tường minh | Tối đa \(n\) đỉnh | \(O(n)\) |
| Bảng băm lưu \(n\) khóa | \(n\) khóa | \(O(n)\) kỳ vọng theo số khóa được lưu |
| Ma trận \(n\times n\) | \(n^2\) ô | \(O(n^2)\) |

### Ví dụ: duyệt đồ thị bằng BFS

Breadth-first search (BFS) thường dùng:

- Mảng hoặc tập visited để đánh dấu đỉnh đã thăm.
- Hàng đợi chứa các đỉnh đang chờ xử lý.
- Có thể có mảng parent hoặc distance để lưu kết quả.

Với đồ thị có \(V\) đỉnh và \(E\) cạnh, các cấu trúc phụ này cần \(O(V)\) bộ nhớ. Nếu tính cả danh sách kề của đồ thị, biểu diễn đầu vào cần \(O(V+E)\). Vì vậy, nên phân biệt:

\[
S_{\mathrm{aux}}=O(V),\qquad
S_{\mathrm{graph}}=O(V+E)
\]

Không gian phụ của BFS là tuyến tính theo số đỉnh, còn tổng bộ nhớ của chương trình còn phụ thuộc cách lưu đồ thị.

### Cấu trúc dữ liệu có kích thước thay đổi

Một hàng đợi có thể chứa rất ít phần tử ở một số thời điểm và gần \(V\) phần tử ở thời điểm khác. Khi phân tích không gian, cần lấy dung lượng tối đa có thể xảy ra trong quá trình chạy, không chỉ số phần tử trung bình.

Nếu thuật toán dùng nhiều cấu trúc phụ, cộng bộ nhớ của những cấu trúc còn sống đồng thời. Nếu chúng được dùng lần lượt và vùng trước được giải phóng trước khi vùng sau được tạo, bộ nhớ đỉnh có thể nhỏ hơn tổng dung lượng cấp phát trong toàn bộ chương trình.

## 4. Bộ đệm tạm và bản sao dữ liệu

Bộ đệm tạm thường được tạo để chuyển đổi, sắp xếp, ghép hoặc đọc ghi dữ liệu hiệu quả hơn. Chi phí bộ nhớ phụ thuộc vào kích thước bộ đệm và thời gian nó tồn tại.

### Bản sao toàn bộ mảng

~~~text
COPY-AND-PROCESS(A, n):
    temporary = copy(A)
    process(temporary)
    return result
~~~

Nếu A có \(n\) phần tử và mỗi phần tử có kích thước cố định, bản sao cần \(O(n)\) bộ nhớ phụ. Nếu đầu vào và bản sao cùng tồn tại, tổng vùng dữ liệu của hai mảng là khoảng \(2n\) phần tử, vẫn thuộc \(O(n)\), nhưng hằng số bộ nhớ tăng đáng kể.

### Bộ đệm theo khối

Khi đọc tệp lớn, chương trình có thể chỉ giữ một khối gồm \(B\) phần tử thay vì tải toàn bộ \(n\) phần tử vào RAM:

~~~text
while more_data:
    block = read_next_block(B)
    process(block)
~~~

Nếu mỗi khối được xử lý xong rồi giải phóng trước khi đọc khối tiếp theo, bộ nhớ phụ cho buffer là \(O(B)\), không phụ thuộc trực tiếp vào tổng số phần tử \(n\). Mô hình này đặc biệt hữu ích khi dữ liệu lớn hơn RAM.

Nếu thuật toán cần giữ thêm trạng thái hoặc kết quả cho mọi phần tử, tổng bộ nhớ vẫn có thể là \(O(n)\). Chỉ thay cách đọc tuần tự không tự động làm toàn bộ thuật toán dùng bộ nhớ hằng số.

### Bộ đệm kép

Một số hệ thống dùng hai buffer: trong khi một buffer được xử lý, buffer còn lại nhận dữ liệu tiếp theo. Nếu mỗi buffer có \(B\) phần tử, bộ nhớ buffer là \(O(2B)=O(B)\). Hệ số 2 có thể quan trọng khi giới hạn RAM chặt, dù không làm thay đổi lớp tiệm cận.

## 5. Stack lời gọi hàm và đệ quy

Mỗi lời gọi hàm thường cần một khung stack (stack frame) để lưu thông tin như tham số, biến cục bộ, địa chỉ quay về và trạng thái thực thi. Nếu các lời gọi lồng nhau, những khung chưa kết thúc cùng tồn tại trên stack.

Gọi \(d(n)\) là độ sâu lời gọi tối đa và \(s_i\) là dung lượng khung ở mức \(i\). Bộ nhớ stack là:

\[
S_{\mathrm{stack}}(n)=\sum_{i=1}^{d(n)}s_i
\]

Nếu mỗi khung có kích thước \(O(1)\), ta có:

\[
S_{\mathrm{stack}}(n)=O(d(n))
\]

### Đệ quy tuyến tính

~~~text
FACTORIAL(n):
    if n <= 1:
        return 1
    return n * FACTORIAL(n - 1)
~~~

Độ sâu đệ quy là \(O(n)\). Mỗi lời gọi giữ một số biến và thông tin quay về có kích thước hằng số trong mô hình RAM, nên stack cần \(O(n)\) bộ nhớ.

### Đệ quy chia đôi

~~~text
BINARY-SEARCH(A, low, high, x):
    if low > high:
        return NOT_FOUND
    mid = floor((low + high) / 2)
    if A[mid] == x:
        return mid
    if x < A[mid]:
        return BINARY-SEARCH(A, low, mid - 1, x)
    return BINARY-SEARCH(A, mid + 1, high, x)
~~~

Mỗi lời gọi chỉ tạo tối đa một lời gọi con và kích thước miền tìm kiếm giảm một nửa. Độ sâu là \(O(\log n)\), nên stack đệ quy là \(O(\log n)\). Nếu cài đặt bằng vòng lặp, có thể chỉ cần \(O(1)\) bộ nhớ phụ ngoài các biến điều khiển.

### Đệ quy phân nhánh

Một hàm có thể tạo nhiều lời gọi con, nhưng số lời gọi tổng cộng không nhất thiết bằng số khung stack tồn tại đồng thời. Nếu các lời gọi con được xử lý tuần tự, stack thường chỉ giữ một đường đi từ gốc đến nút hiện tại cùng một số trạng thái chờ ở mỗi mức. Nếu các lời gọi chạy song song, nhiều nhánh có thể cùng tồn tại và bộ nhớ đỉnh có thể lớn hơn.

Do đó, hãy phân biệt tổng số nút của cây đệ quy với độ sâu tối đa của stack. Tổng số nút thường quyết định thời gian; độ sâu và cách thực thi các nhánh quyết định bộ nhớ stack.

## 6. Bộ nhớ đỉnh và dữ liệu còn sống đồng thời

Để đo không gian, đại lượng quan trọng thường là lượng bộ nhớ đang còn được giữ tại cùng một thời điểm, hay **peak live memory**. Một vùng nhớ đã được giải phóng hoặc không còn được tham chiếu có thể không còn là dữ liệu sống của thuật toán, dù bộ cấp phát hoặc bộ gom rác chưa trả ngay vùng đó cho hệ điều hành.

Ví dụ:

~~~text
first = create_array(n)
process(first)
release(first)

second = create_array(n)
process(second)
release(second)
~~~

Nếu first được giải phóng trước khi second được tạo và vùng nhớ có thể được tái sử dụng, bộ nhớ đỉnh cho hai mảng không nhất thiết là \(2n\). Nếu cả hai cùng tồn tại:

~~~text
first = create_array(n)
second = create_array(n)
process(first, second)
~~~

thì hai mảng cùng chiếm khoảng \(2n\) phần tử. Cả hai cách đều có lớp \(O(n)\), nhưng mức sử dụng thực tế khác nhau.

### Cộng bộ nhớ theo vòng đời

Khi phân tích một chương trình gồm nhiều giai đoạn:

1. Liệt kê các vùng nhớ được tạo ở mỗi giai đoạn.
2. Xác định thời điểm mỗi vùng bắt đầu tồn tại.
3. Xác định thời điểm vùng được giải phóng hoặc không còn cần thiết.
4. Cộng dung lượng của các vùng đang sống tại từng thời điểm.
5. Lấy giá trị lớn nhất trong các thời điểm.

Nếu các vùng có kích thước \(S_1,S_2,\ldots\) và tồn tại chồng lấp, tổng tại thời điểm đó là tổng kích thước của các vùng chồng lấp. Bộ nhớ đỉnh là giá trị lớn nhất qua toàn bộ tiến trình.

## 7. Cấp phát động và dung lượng dự phòng

Các cấu trúc dữ liệu động thường cấp phát nhiều hơn số phần tử hiện tại để giảm số lần mở rộng. Vì vậy, cần phân biệt:

- **Kích thước logic:** số phần tử đang lưu.
- **Dung lượng (capacity):** số phần tử vùng nhớ có thể chứa trước khi phải mở rộng.
- **Bộ nhớ được cấp phát:** dung lượng thực tế cùng phần quản lý liên quan.

Ví dụ, mảng động có 700 phần tử nhưng capacity là 1.024. Bộ nhớ vùng phần tử được cấp phát theo 1.024 ô, không phải 700 ô. Nếu dung lượng tăng theo hệ số cố định, capacity thường bị chặn bởi một hằng số nhân với số phần tử hiện tại, nên không gian vẫn là \(O(n)\).

### Cấp phát và giải phóng không đồng nghĩa với bộ nhớ đỉnh

Một thuật toán có thể cấp phát rồi giải phóng nhiều vùng nhỏ trong suốt quá trình. Tổng số byte từng được cấp phát cộng dồn có thể lớn, trong khi bộ nhớ sống đồng thời thấp hơn nhiều. Ngược lại, nếu giữ tham chiếu đến mọi vùng đã tạo, bộ nhớ sống có thể tăng liên tục.

Trong môi trường có garbage collector, đối tượng không còn được dùng có thể chưa được thu hồi ngay. Khi đo thực nghiệm, mức RAM tiến trình có thể phản ánh cả chính sách cấp phát, vùng nhớ dự trữ và thời điểm gom rác. Phân tích thuật toán thường mô tả bộ nhớ cần thiết về mặt logic; đo triển khai cần xem thêm hành vi runtime.

## 8. Bộ nhớ phụ trong các thuật toán quen thuộc

| Thuật toán hoặc cách cài đặt | Bộ nhớ phụ điển hình | Ghi chú |
| --- | --- | --- |
| Quét mảng bằng vài biến | \(O(1)\) | Không tạo cấu trúc phụ theo \(n\) |
| Tìm kiếm nhị phân lặp | \(O(1)\) | Chỉ giữ chỉ số và biến tạm |
| Tìm kiếm nhị phân đệ quy | \(O(\log n)\) | Stack theo độ sâu |
| Merge sort | \(O(n)\) | Mảng tạm khi trộn; stack đệ quy thường \(O(\log n)\) |
| Quicksort tại chỗ | \(O(\log n)\) kỳ vọng cho stack với phân hoạch cân bằng ngẫu nhiên; \(O(n)\) xấu nhất | Không gian stack phụ thuộc độ sâu đệ quy |
| BFS | \(O(V)\) | visited, queue và dữ liệu phụ theo đỉnh |
| DFS đệ quy | \(O(V)\) xấu nhất | Stack có thể sâu đến số đỉnh |
| Counting sort | \(O(k)\) hoặc \(O(n+k)\) tùy cách tạo đầu ra | Phụ thuộc miền khóa \(k\) |
| Bảng băm chứa \(n\) khóa | \(O(n)\) | Có thêm dung lượng dự phòng và metadata |

Các con số là mức điển hình theo cách cài đặt được nêu, không phải thuộc tính bắt buộc của mọi biến thể. Ví dụ, quicksort có thể được cài đặt để xử lý nhánh nhỏ hơn trước nhằm giới hạn độ sâu stack; merge sort có biến thể ngoài bộ nhớ hoặc tại chỗ với những đánh đổi khác.

## 9. Đánh đổi giữa thời gian và bộ nhớ

Một thuật toán có thể dùng thêm bộ nhớ để giảm thời gian:

- Bảng băm dùng \(O(n)\) bộ nhớ để hỗ trợ tra cứu kỳ vọng gần \(O(1)\).
- Mảng tiền xử lý hoặc prefix sum dùng \(O(n)\) bộ nhớ để trả lời nhiều truy vấn tổng đoạn nhanh hơn.
- Memoization lưu kết quả bài toán con để tránh tính lại, đổi bộ nhớ lấy thời gian.
- Bộ đệm đọc ghi dùng RAM để giảm số lần truy cập thiết bị chậm.

Ngược lại, ta có thể tiết kiệm bộ nhớ bằng cách tính lại dữ liệu, xử lý từng khối hoặc dùng thuật toán tại chỗ. Những lựa chọn này có thể làm tăng số phép tính, số lần I/O hoặc độ phức tạp cài đặt.

### Ví dụ: prefix sum

Cho mảng \(A\) có \(n\) phần tử. Ta tạo:

\[
P[0]=0,\qquad P[i]=P[i-1]+A[i]
\]

Mảng prefix sum cần \(O(n)\) bộ nhớ phụ. Sau tiền xử lý \(O(n)\), tổng đoạn từ \(l\) đến \(r\) có thể tính bằng:

\[
\operatorname{sum}(l,r)=P[r]-P[l-1]
\]

với chi phí \(O(1)\) mỗi truy vấn. Nếu có \(q\) truy vấn, tổng thời gian là \(O(n+q)\), kèm \(O(n)\) bộ nhớ phụ. Nếu không lưu prefix sum và quét đoạn cho từng truy vấn, bộ nhớ phụ có thể \(O(1)\) nhưng thời gian có thể lên đến \(O(qn)\).

## 10. Thuật toán tại chỗ và ý nghĩa của không gian phụ

Thuật toán **tại chỗ (in-place)** thường sửa đổi cấu trúc đầu vào trực tiếp và chỉ dùng một lượng bộ nhớ phụ nhỏ. Trong mô hình đơn giản, thuật toán tại chỗ có thể được mô tả là dùng \(O(1)\) không gian phụ.

Tuy nhiên, cần nói rõ cách tính:

- Có tính stack đệ quy không?
- Có tính bộ đệm nhỏ hoặc biến tạm không?
- Đầu vào có được phép sửa đổi không?
- Có tạo bản sao ẩn do thư viện hoặc ngôn ngữ hay không?

Một thuật toán sắp xếp sửa trực tiếp mảng nhưng dùng đệ quy sâu \(O(n)\) vẫn có thể cần \(O(n)\) bộ nhớ stack. Vì vậy, “tại chỗ” không nhất thiết có nghĩa tổng bộ nhớ phụ luôn là \(O(1)\).

## 11. Song song hóa và bộ nhớ

Khi thuật toán chạy trên \(p\) luồng hoặc bộ xử lý, mỗi luồng có thể cần biến cục bộ, stack và buffer riêng. Nếu mỗi luồng dùng \(O(B)\) bộ nhớ tạm, tổng bộ nhớ cho các buffer có thể là \(O(pB)\).

Song song hóa có thể giảm thời gian nhưng làm tăng:

- Số stack và vùng trạng thái của luồng.
- Bộ đệm trung gian cho từng tác vụ.
- Bộ nhớ để lưu kết quả cục bộ trước khi hợp nhất.
- Chi phí đồng bộ và hàng đợi công việc.

Nếu mọi luồng cùng truy cập một cấu trúc dữ liệu dùng chung, bộ nhớ có thể nhỏ hơn so với việc sao chép toàn bộ cấu trúc cho từng luồng, nhưng cần xử lý đồng bộ và tranh chấp. Khi đánh giá một thuật toán song song, hãy báo cáo cả tổng bộ nhớ và bộ nhớ đỉnh theo số luồng.

## 12. Đo bộ nhớ trong thực nghiệm

Phân tích tiệm cận cho biết bộ nhớ tăng theo kích thước đầu vào trong mô hình đã chọn. Để đánh giá chương trình thật, có thể đo:

- Bộ nhớ heap đang dùng.
- Bộ nhớ heap đã cấp phát hoặc dung lượng heap.
- Stack của luồng.
- Resident Set Size (RSS), tức lượng trang bộ nhớ tiến trình đang cư trú trong RAM theo cách hệ điều hành báo cáo.
- Bộ nhớ đỉnh trong suốt lần chạy.
- Số byte được cấp phát và số lần cấp phát nếu runtime hỗ trợ thống kê.

Các chỉ số này không giống nhau. RSS có thể bao gồm mã chương trình, thư viện, heap, stack và trang chia sẻ; heap đã cấp phát có thể chứa vùng trống dự trữ; bộ nhớ logic của cấu trúc dữ liệu không phản ánh toàn bộ metadata.

Khi benchmark:

1. Dùng nhiều kích thước đầu vào.
2. Giữ cùng cách tạo dữ liệu và cùng cấu hình khi so sánh.
3. Đo bộ nhớ đỉnh, không chỉ chụp một thời điểm tùy ý.
4. Tách bộ nhớ đầu vào, đầu ra và phần phụ nếu công cụ cho phép.
5. Ghi rõ runtime, garbage collector, số luồng và giới hạn bộ nhớ.
6. Lặp lại phép đo nếu bộ nhớ biến động theo dữ liệu hoặc thời điểm cấp phát.

Nếu bộ nhớ tăng tuyến tính theo \(n\) trên các kích thước đã thử, đó là bằng chứng thực nghiệm phù hợp với mô hình tuyến tính trong miền đo; nó không thay thế chứng minh hoặc phân tích cấu trúc của thuật toán.

## 13. Quy trình phân tích không gian phụ

Khi đọc hoặc thiết kế một thuật toán, hãy làm theo các bước:

1. Xác định kích thước đầu vào và đơn vị biểu diễn, chẳng hạn số phần tử, byte hoặc số bit.
2. Quyết định đang báo cáo tổng không gian, không gian phụ hay bộ nhớ đỉnh.
3. Liệt kê biến cục bộ, tham số và kích thước biểu diễn của chúng.
4. Liệt kê các cấu trúc phụ và số phần tử tối đa chúng có thể giữ.
5. Xác định có sao chép đầu vào, tạo đầu ra trung gian hoặc cấp phát buffer không.
6. Tính độ sâu đệ quy và kích thước mỗi stack frame.
7. Xác định vòng đời của các vùng nhớ để biết vùng nào tồn tại đồng thời.
8. Cộng dung lượng các vùng sống đồng thời và lấy mức cực đại.
9. Nêu giả định về mô hình RAM, từ máy, thư viện, bộ cấp phát và runtime.
10. Nếu cần đánh giá triển khai, đo RSS hoặc bộ nhớ đỉnh trên dữ liệu đại diện.

## 14. Những lỗi thường gặp

- **Đếm biến thay vì vùng dữ liệu:** một biến tham chiếu nhỏ có thể trỏ đến mảng lớn.
- **Bỏ qua bản sao:** truyền tham số hoặc chuyển đổi dữ liệu có thể tạo thêm vùng nhớ.
- **Quên stack đệ quy:** thuật toán dùng ít cấu trúc phụ vẫn có thể có stack sâu.
- **Nhầm tổng cấp phát với bộ nhớ đỉnh:** các vùng được giải phóng trước khi tạo vùng tiếp theo không nhất thiết cùng chiếm RAM.
- **Bỏ qua dung lượng dự phòng:** mảng động và bảng băm thường cấp phát nhiều hơn số phần tử logic.
- **Gọi thuật toán tại chỗ là \(O(1)\) mà không tính stack:** cần nêu rõ định nghĩa không gian phụ đang dùng.
- **Cộng đầu vào vào auxiliary space:** phải theo quy ước rõ ràng, không trộn hai cách báo cáo.
- **Bỏ qua buffer I/O:** xử lý theo khối vẫn cần bộ nhớ cho khối và có thể cần nhiều buffer.
- **Chỉ đo heap:** stack, thư viện và trang nhớ khác cũng có thể góp vào RSS.
- **Quên số luồng:** mỗi luồng có thể tạo thêm stack và buffer riêng.

## Kết luận

Biến cục bộ chỉ tạo không gian \(O(1)\) khi số lượng và kích thước biểu diễn của chúng không tăng theo đầu vào. Cấu trúc phụ, bản sao, buffer và stack có thể làm không gian tăng theo \(n\), \(V\), độ sâu đệ quy hoặc kích thước khối. Để phân tích chính xác, cần xác định phạm vi bộ nhớ, kích thước từng vùng, vòng đời và dữ liệu còn sống đồng thời.

Không gian phụ, tổng bộ nhớ và bộ nhớ đỉnh trả lời những câu hỏi khác nhau. Một đánh giá đầy đủ cần nêu rõ quy ước tính đầu vào và đầu ra, phân tích cấu trúc phụ và stack, rồi kiểm chứng bằng phép đo bộ nhớ đỉnh khi triển khai. Những lựa chọn như xử lý theo khối, thuật toán tại chỗ, memoization và song song hóa thể hiện các đánh đổi trực tiếp giữa thời gian, dung lượng và độ phức tạp của hệ thống.
