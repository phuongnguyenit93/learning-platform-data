# Truyền tham chiếu không có nghĩa mọi thao tác đều không sao chép

Khi truyền một mảng lớn hoặc một đối tượng phức tạp vào hàm, truyền tham chiếu thường tránh việc tạo thêm một bản sao đầy đủ ngay tại thời điểm gọi hàm. Tuy nhiên, điều đó không có nghĩa chương trình sẽ không sao chép dữ liệu trong suốt quá trình xử lý. Một phép gán, thao tác cắt mảng, tạo bản sao phòng vệ, sửa đổi cấu trúc dùng chung hoặc trả về một giá trị mới vẫn có thể sao chép một phần hay toàn bộ dữ liệu.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, phân tích bộ nhớ cần xét kích thước biểu diễn, vùng nhớ phụ, cấp phát, vòng đời dữ liệu và chi phí di chuyển dữ liệu. Bài học này phân biệt tham chiếu với đối tượng được tham chiếu, giải thích các kiểu sao chép thường gặp và cách chúng ảnh hưởng đến thời gian cùng bộ nhớ. Ta cũng sẽ học cách đọc API và mã nguồn để xác định thao tác nào chỉ truyền một tham chiếu, thao tác nào tạo bản sao nông, bản sao sâu hoặc bản sao trì hoãn.

## 1. Tham chiếu là gì?

Một đối tượng có thể chiếm nhiều bộ nhớ. Ví dụ, một mảng gồm \(n\) số nguyên, mỗi số dùng \(w\) byte, cần khoảng \(nw\) byte cho phần tử, chưa kể thông tin quản lý và căn chỉnh. Thay vì đưa toàn bộ mảng vào hàm bằng cách sao chép, một ngôn ngữ có thể truyền một tham chiếu đến vùng dữ liệu đó.

Trong mô hình đơn giản, tham chiếu là một giá trị nhỏ cho phép truy cập đến đối tượng nằm ở nơi khác. Nếu kích thước tham chiếu cố định theo mô hình máy, việc truyền tham chiếu có chi phí \(O(1)\), bất kể đối tượng được tham chiếu có bao nhiêu phần tử.

~~~text
caller:
    data = array of n elements
    process(data)

process(reference):
    inspect elements through reference
~~~

Hàm nhận được khả năng truy cập đến mảng gốc. Tại thời điểm truyền, nó không cần tạo thêm một mảng mới chứa \(n\) phần tử. Đây là lợi ích quan trọng của truyền tham chiếu hoặc truyền một handle đến đối tượng.

Tuy nhiên, cần phân biệt ba thứ:

- **Đối tượng:** vùng dữ liệu thực tế, chẳng hạn mảng hoặc cây.
- **Tham chiếu/handle:** giá trị dùng để truy cập đối tượng.
- **Biến hoặc tham số:** tên được dùng trong một phạm vi để giữ giá trị tham chiếu hoặc giá trị khác.

Sao chép tham chiếu thường chỉ sao chép handle. Sao chép đối tượng có thể phải cấp phát vùng nhớ mới và sao chép nội dung. Hai thao tác có chi phí rất khác nhau.

## 2. Truyền tham chiếu không phải là sao chép đối tượng

Giả sử một mảng có \(n\) phần tử. Nếu hàm nhận một tham chiếu đến mảng:

\[
T_{\mathrm{pass}}(n)=O(1)
\]

theo mô hình tham chiếu có kích thước cố định. Bộ nhớ phụ để lưu tham số cũng là \(O(1)\).

Nếu hàm nhận một bản sao đầy đủ của mảng, nó phải đọc và ghi \(n\) phần tử:

\[
T_{\mathrm{copy}}(n)=\Theta(n),
\qquad
S_{\mathrm{copy}}(n)=\Theta(n).
\]

Giả sử mỗi phần tử có kích thước cố định. Nếu dữ liệu là chuỗi hoặc bản ghi có độ dài biến đổi, chi phí phù hợp hơn có thể phụ thuộc tổng số byte \(B\), không chỉ số phần tử \(n\).

Ví dụ:

~~~text
processByReference(arrayReference):
    inspect(arrayReference[0])
    inspect(arrayReference[n - 1])

processByValue(arrayValue):
    inspect(arrayValue[0])
    inspect(arrayValue[n - 1])
~~~

Tên hai hàm ở đây chỉ mô tả hai cách truyền trong mô hình giả định. Ở hàm đầu, việc nhận tham chiếu có thể hằng số; ở hàm thứ hai, nếu ngữ nghĩa của ngôn ngữ yêu cầu sao chép toàn bộ mảng khi truyền, chi phí sao chép là tuyến tính. Một số ngôn ngữ truyền giá trị handle hoặc dùng tối ưu hóa nên không thể suy luận chỉ từ tên tham số; phải hiểu ngữ nghĩa của ngôn ngữ và kiểu dữ liệu cụ thể.

## 3. Truyền giá trị, truyền tham chiếu và truyền một tham chiếu bằng giá trị

Các ngôn ngữ lập trình dùng thuật ngữ khác nhau. Cần đọc chính xác mô hình truyền tham số.

### 3.1. Truyền giá trị (pass-by-value)

Theo mô hình truyền giá trị, hàm nhận một bản sao của giá trị đối số. Nếu giá trị là số nguyên nhỏ, sao chép nó thường là \(O(1)\). Nếu giá trị là một cấu trúc lớn được lưu trực tiếp và ngữ nghĩa yêu cầu sao chép toàn bộ, chi phí có thể tỷ lệ với kích thước cấu trúc.

Nếu giá trị được sao chép là một con trỏ hoặc handle, chỉ con trỏ/handle được sao chép. Đối tượng mà nó trỏ đến không tự động được nhân đôi.

### 3.2. Truyền tham chiếu (pass-by-reference)

Theo ngữ nghĩa truyền tham chiếu thực sự, tham số là một bí danh (alias) cho biến của bên gọi. Thao tác gán cho tham số có thể tác động trực tiếp đến biến bên gọi, tùy ngôn ngữ.

Ví dụ giả mã:

~~~text
increment(reference to x):
    x = x + 1

caller:
    value = 4
    increment(value)
    // value is now 5
~~~

Tham số không cần sao chép đối tượng lớn. Tuy nhiên, việc có thể sửa đối tượng thông qua bí danh tạo ra yêu cầu về quyền sở hữu, tính nhất quán và khả năng tối ưu hóa.

### 3.3. Truyền một tham chiếu bằng giá trị

Một số ngôn ngữ truyền giá trị tham chiếu (pass-by-value of a reference). Hàm nhận bản sao của tham chiếu, nhưng cả hai tham chiếu cùng trỏ đến một đối tượng:

~~~text
caller:
    object = [10, 20]
    function(object)

function(localReference):
    localReference[0] = 99
    localReference = anotherObject
~~~

Trong mô hình này, sửa phần tử qua localReference có thể làm thay đổi đối tượng mà caller nhìn thấy. Nhưng gán localReference sang một đối tượng khác chỉ đổi tham chiếu cục bộ, không tự động đổi biến object của caller.

Đây là mô hình hữu ích để hiểu nhiều ngôn ngữ hướng đối tượng và ngôn ngữ có đối tượng được quản lý. Không nên gọi nó là truyền tham chiếu thực sự nếu phép gán lại tham số không thể thay đổi biến của bên gọi.

## 4. Sao chép tham chiếu vẫn có thể rẻ, nhưng thao tác sau đó có thể đắt

Một hàm có thể nhận tham chiếu trong \(O(1)\), rồi thực hiện các thao tác cần đọc hoặc tạo dữ liệu mới. Ví dụ:

~~~text
sum(reference to array):
    total = 0
    for each value in array:
        total = total + value
    return total
~~~

Chi phí truyền tham chiếu là \(O(1)\), nhưng hàm duyệt toàn bộ mảng nên thời gian là \(\Theta(n)\). Không được kết luận toàn bộ lời gọi hàm là \(O(1)\) chỉ vì tham số là tham chiếu.

Tương tự, một hàm có thể nhận tham chiếu rồi tạo bản sao:

~~~text
sortWithoutChangingCaller(reference to array):
    localCopy = copyAllElements(array)
    sort(localCopy)
    return localCopy
~~~

Chi phí tạo bản sao là \(\Theta(n)\), bộ nhớ phụ là \(\Theta(n)\), và việc sắp xếp còn có chi phí riêng. Tham chiếu chỉ giúp tránh sao chép tự động ở ranh giới gọi hàm; nó không ngăn mã bên trong sao chép dữ liệu.

## 5. Bản sao nông và bản sao sâu

Khi một đối tượng chứa tham chiếu đến các đối tượng khác, khái niệm sao chép trở nên phức tạp hơn.

### 5.1. Bản sao nông (shallow copy)

Bản sao nông tạo một đối tượng ngoài mới nhưng giữ lại các tham chiếu đến những đối tượng con. Ví dụ, một danh sách chứa \(n\) tham chiếu đến các đối tượng:

~~~text
original = [refA, refB, refC]
shallow = shallowCopy(original)
~~~

Sau thao tác này, original và shallow là hai vùng chứa khác nhau, nhưng các phần tử tương ứng có thể cùng trỏ đến A, B và C.

Nếu vùng chứa có \(n\) phần tử, bản sao nông thường cần \(O(n)\) thời gian để sao chép các tham chiếu và \(O(n)\) bộ nhớ cho vùng chứa mới. Nó không sao chép đệ quy toàn bộ đối tượng con.

Một số cấu trúc dữ liệu cung cấp bản sao nông trong \(O(1)\) nhờ cấu trúc dùng chung hoặc biểu diễn đặc biệt; không nên mặc định mọi thao tác shallow copy đều hằng số. Cần xem hợp đồng và cách cài đặt của API.

### 5.2. Bản sao sâu (deep copy)

Bản sao sâu tạo bản sao độc lập của đối tượng cùng các đối tượng con thuộc phạm vi sao chép. Nếu tổng số phần tử hoặc tổng kích thước đồ thị đối tượng có thể truy cập là \(N\), chi phí thường là:

\[
T_{\mathrm{deep}}=\Theta(N),
\qquad
S_{\mathrm{deep}}=\Theta(N),
\]

giả sử mỗi đối tượng được thăm và sao chép một số lần hằng số. Nếu cấu trúc có chu trình hoặc nhiều đường dẫn cùng trỏ đến một đối tượng, thuật toán sao chép cần bảng ánh xạ để tránh lặp vô hạn và có thể giữ đúng quan hệ chia sẻ.

### 5.3. So sánh

| Loại thao tác | Vùng dữ liệu mới | Đối tượng con | Chi phí thường gặp |
|---|---|---|---|
| Sao chép tham chiếu | Không | Vẫn dùng chung | \(O(1)\) với handle cố định |
| Bản sao nông | Có vùng chứa mới | Thường vẫn dùng chung | \(O(n)\) cho \(n\) phần tử tham chiếu |
| Bản sao sâu | Có bản sao độc lập | Sao chép đệ quy theo phạm vi | \(O(N)\) theo tổng kích thước đồ thị đối tượng |

Sự khác nhau không chỉ là hiệu năng. Nếu đối tượng con được dùng chung, sửa đổi qua một tham chiếu có thể được nhìn thấy từ nơi khác. Bản sao sâu thường tạo tính độc lập mạnh hơn, nhưng tốn thời gian và bộ nhớ hơn.

## 6. Slice, view và cửa sổ dữ liệu

Một thao tác lấy lát cắt (slice) có thể có ngữ nghĩa khác nhau tùy ngôn ngữ và cấu trúc dữ liệu:

- Tạo một mảng mới và sao chép các phần tử trong khoảng.
- Tạo một view chứa tham chiếu đến mảng gốc cùng vị trí bắt đầu và độ dài.
- Tạo một đối tượng lát cắt chia sẻ vùng dữ liệu theo cơ chế quản lý bộ nhớ.

Ví dụ một view:

~~~text
view = makeView(array, start, length)
~~~

Nếu view chỉ lưu tham chiếu, chỉ số bắt đầu và độ dài, việc tạo view có thể là \(O(1)\). Đọc phần tử thứ \(i\) qua view truy cập phần tử start + i trong mảng gốc.

Ngược lại, nếu slice tạo một mảng mới chứa \(k\) phần tử, chi phí tạo là \(\Theta(k)\) thời gian và \(\Theta(k)\) bộ nhớ.

### 6.1. View có thể giữ lại cả vùng dữ liệu lớn

Một view nhỏ có thể giữ tham chiếu đến mảng gốc rất lớn. Nếu view còn tồn tại, bộ nhớ của mảng gốc có thể chưa được giải phóng dù chương trình chỉ còn sử dụng một đoạn ngắn.

Ví dụ, lấy một cửa sổ 10 phần tử từ một mảng 100 triệu phần tử bằng view có thể không cấp phát mảng mới, nhưng nó có thể giữ toàn bộ vùng chứa ban đầu sống lâu hơn dự kiến. Nếu tạo bản sao độc lập 10 phần tử, ta tốn \(O(10)\) bộ nhớ mới nhưng có thể cho phép giải phóng mảng lớn.

Vì vậy, “không sao chép” không đồng nghĩa với “dùng ít bộ nhớ hơn trong mọi tình huống”. Vòng đời tham chiếu và vùng dữ liệu được giữ sống cũng là một phần của phân tích bộ nhớ.

## 7. Copy-on-write: sao chép trì hoãn

Copy-on-write (COW) là kỹ thuật cho phép nhiều tham chiếu chia sẻ dữ liệu cho đến khi có thao tác sửa đổi. Khi một bên cần sửa, hệ thống tạo bản sao riêng rồi mới ghi lên bản sao đó.

Mô hình đơn giản:

1. Hai biến cùng tham chiếu đến một vùng dữ liệu.
2. Các thao tác chỉ đọc có thể dùng chung vùng đó.
3. Khi một bên sửa đổi, hệ thống kiểm tra vùng dữ liệu có đang được chia sẻ không.
4. Nếu cần bảo toàn giá trị của bên còn lại, hệ thống sao chép vùng dữ liệu trước khi ghi.

Nếu vùng dữ liệu có \(n\) phần tử, tạo bản sao khi ghi có thể tốn \(\Theta(n)\) thời gian và \(\Theta(n)\) bộ nhớ bổ sung. Vì thế, thao tác tạo bản sao ban đầu có thể rất rẻ, nhưng lần sửa đổi đầu tiên lại đắt.

### 7.1. Ví dụ

~~~text
a = largeArray
b = share(a)          // có thể chỉ tăng bộ đếm tham chiếu
read(b[0])            // có thể không sao chép
b[0] = 7              // có thể kích hoạt copy-on-write
~~~

Đây là giả mã mô tả cơ chế, không phải cú pháp bảo đảm của một ngôn ngữ cụ thể. Chi tiết COW phụ thuộc triển khai, kiểu dữ liệu, số tham chiếu, luồng thực thi và cách runtime quản lý bộ nhớ.

### 7.2. Tác động đến phép đo

Nếu benchmark chỉ tạo bản sao nhưng không sửa đổi, nó có thể đo chi phí rất thấp. Nếu workload thật thường xuyên ghi vào dữ liệu dùng chung, benchmark đó không đại diện. Khi đo COW, cần tách:

- Chi phí tạo bản chia sẻ.
- Chi phí đọc khi dữ liệu còn dùng chung.
- Chi phí sao chép khi ghi.
- Chi phí giải phóng và cập nhật metadata.

## 8. Di chuyển (move) và quyền sở hữu

Một số ngôn ngữ hoặc API cho phép chuyển quyền sở hữu một đối tượng thay vì sao chép nội dung. Sau khi di chuyển, bên nhận trở thành chủ sở hữu hợp lệ; bên gửi không còn được dùng giá trị cũ theo cách thông thường của ngôn ngữ đó.

Với một buffer lớn, move có thể chỉ chuyển một handle, con trỏ và metadata, nên chi phí gần \(O(1)\). Nội dung buffer không cần được sao chép.

~~~text
bufferA = allocate(n)
fill(bufferA)
bufferB = move(bufferA)
// bufferB owns the allocation
// bufferA is no longer used as the original value
~~~

Move không giống copy:

- Copy tạo thêm một giá trị độc lập theo ngữ nghĩa kiểu dữ liệu.
- Move chuyển tài nguyên hoặc quyền sở hữu sang nơi khác.
- Borrow/reference cho phép truy cập tài nguyên trong một khoảng thời gian mà không nhất thiết chuyển quyền sở hữu.

Trong ngôn ngữ có quy tắc sở hữu và mượn, hệ thống kiểu có thể ngăn một số truy cập đồng thời không hợp lệ. Tuy nhiên, các quy tắc cụ thể khác nhau theo ngôn ngữ. Không thể giả định mọi tham chiếu đều an toàn để lưu lâu dài hoặc sửa đổi.

## 9. Cấp phát đối tượng cũng có chi phí

Ngay cả khi không sao chép nội dung, tạo đối tượng mới vẫn có thể cần:

- Tìm vùng nhớ trống hoặc cập nhật bộ cấp phát.
- Ghi metadata như kích thước, kiểu hoặc thông tin quản lý.
- Khởi tạo các trường và vùng dữ liệu.
- Cập nhật bộ đếm tham chiếu hoặc cấu trúc quản lý vòng đời.
- Thu gom rác hoặc giải phóng tài nguyên về sau.

Nếu mỗi lần tạo đối tượng chỉ cần lượng công việc hằng số, \(n\) lần tạo đối tượng có thể tốn \(\Theta(n)\) tổng thời gian và tạo ra tổng lượng cấp phát \(\Theta(n)\) đối tượng. Bộ nhớ cực đại đang sống có thể chỉ là \(O(1)\) nếu mỗi đối tượng được giải phóng trước khi tạo đối tượng tiếp theo. Nếu mỗi đối tượng chứa \(k\) phần tử được khởi tạo, chi phí có thể là \(\Theta(nk)\).

Một chương trình có thể tránh sao chép mảng đầu vào nhưng vẫn cấp phát hàng triệu đối tượng nhỏ trong vòng lặp. Khi đó, chi phí cấp phát, metadata, phân mảnh bộ nhớ và thu gom rác có thể trở thành nút thắt.

### 9.1. Cấp phát lặp lại và tái sử dụng

~~~text
for each item in input:
    temp = allocateBuffer(fixedSize)
    process(item, temp)
    release(temp)
~~~

Nếu buffer có kích thước cố định, tổng lượng dữ liệu được cấp phát qua \(n\) lượt là \(\Theta(n)\) byte-lượt, dù bộ nhớ sống đồng thời có thể chỉ là \(O(1)\) nếu mỗi buffer được giải phóng trước lượt sau.

Nếu tái sử dụng một buffer:

~~~text
temp = allocateBuffer(fixedSize)
for each item in input:
    reset(temp)
    process(item, temp)
~~~

ta có thể giảm số lần cấp phát, nhưng cần bảo đảm reset không để sót trạng thái từ lượt trước và không làm thay đổi kết quả. Phân tích thời gian phải tính chi phí khởi tạo, reset và xử lý.

## 10. Bí danh và tác động của sửa đổi

Khi nhiều tham chiếu cùng trỏ đến một đối tượng, chúng tạo ra bí danh. Sửa đối tượng qua một bí danh có thể thay đổi dữ liệu nhìn thấy từ các bí danh khác.

~~~text
first = sharedArray
second = first
second[0] = 42
// first[0] may now be 42
~~~

Điều này quan trọng với tính đúng đắn: hàm có thể vô tình thay đổi dữ liệu mà bên gọi hoặc một thành phần khác đang dùng. Nó cũng ảnh hưởng đến hiệu năng:

- Có thể cần sao chép phòng vệ để tránh sửa dữ liệu dùng chung.
- Trình biên dịch khó chứng minh hai vùng nhớ không chồng lấp, nên một số tối ưu hóa có thể bị hạn chế.
- Cập nhật đồng thời cần đồng bộ nếu nhiều luồng truy cập vùng nhớ có thể thay đổi.
- Bộ đếm tham chiếu và kiểm tra quyền sở hữu có thể tạo thêm chi phí.

Một tham chiếu không tạo bản sao, nhưng nó làm thay đổi cách các phần của chương trình chia sẻ trạng thái. Phân tích hiệu năng cần đi cùng phân tích tính đúng đắn của quyền sửa đổi.

## 11. Ví dụ phân tích chi phí qua một API

Giả sử một API nhận danh sách \(n\) bản ghi, lọc các bản ghi hợp lệ và trả về kết quả:

~~~text
filterRecords(recordsReference):
    result = newList()
    for each record in recordsReference:
        if isValid(record):
            result.append(record)
    return result
~~~

Ta cần tách các thành phần:

1. Truyền tham chiếu đến danh sách đầu vào: \(O(1)\) nếu handle có kích thước cố định.
2. Duyệt \(n\) bản ghi: \(O(n)\) lần kiểm tra, giả sử isValid có chi phí hằng số.
3. Tạo danh sách kết quả: phụ thuộc số bản ghi được giữ lại, tối đa \(O(n)\) phần tử.
4. Thêm phần tử: nếu danh sách động có tăng sức chứa theo cấp số nhân, chi phí khấu hao mỗi lần thêm thường là \(O(1)\).
5. Trả về danh sách: có thể chuyển handle hoặc quyền sở hữu trong \(O(1)\), nhưng cũng có thể sao chép nếu API hoặc ngôn ngữ yêu cầu.

Nếu kết quả chứa tham chiếu đến bản ghi gốc, danh sách kết quả chỉ sao chép các tham chiếu; các bản ghi vẫn dùng chung. Nếu API yêu cầu bản ghi độc lập, mỗi bản ghi cần được sao chép. Với \(r\) bản ghi được giữ lại, chi phí sao chép sâu phụ thuộc tổng kích thước dữ liệu của \(r\) bản ghi, không chỉ số lượng tham chiếu.

Do đó, phát biểu “hàm nhận tham chiếu nên không sao chép” là thiếu. Cần mô tả toàn bộ đường đi dữ liệu từ đầu vào đến kết quả.

## 12. Mô hình chi phí theo số phần tử và số byte

Nếu mỗi phần tử có kích thước cố định \(w\) byte, sao chép \(n\) phần tử tốn:

\[
T_{\mathrm{copy}}(n)=\Theta(nw)=\Theta(n)
\]

khi \(w\) là hằng số. Nếu kích thước mỗi phần tử thay đổi, hãy dùng tổng số byte:

\[
B=\sum_{i=1}^{n}b_i,
\]

trong đó \(b_i\) là kích thước biểu diễn của phần tử thứ \(i\). Một lần sao chép toàn bộ dữ liệu thường tốn \(\Theta(B)\) thời gian và \(\Theta(B)\) bộ nhớ mới.

Đối với chuỗi, bản ghi có trường văn bản hoặc cây đối tượng lồng nhau, số phần tử không đủ để dự đoán chi phí. Hai danh sách cùng có 1.000 phần tử có thể khác nhau rất nhiều nếu một danh sách chứa số nguyên nhỏ còn danh sách kia chứa các chuỗi dài.

### 12.1. Tách chi phí tham chiếu khỏi chi phí nội dung

Một mô hình tổng quát:

\[
T_{\mathrm{operation}}(n,B)
=T_{\mathrm{handle}}+T_{\mathrm{data}}(n,B)+T_{\mathrm{allocation}}.
\]

Trong đó:

- \(T_{\mathrm{handle}}\) là chi phí tạo hoặc truyền tham chiếu.
- \(T_{\mathrm{data}}\) là chi phí đọc, ghi, duyệt hoặc sao chép nội dung.
- \(T_{\mathrm{allocation}}\) là chi phí cấp phát vùng nhớ và metadata.

Nếu chỉ truyền handle, thành phần đầu có thể là \(O(1)\). Hai thành phần sau vẫn có thể phụ thuộc \(n\) hoặc \(B\).

## 13. Ảnh hưởng đến bộ nhớ phụ và vòng đời dữ liệu

Khi phân tích bộ nhớ, hãy phân biệt:

- **Bộ nhớ đầu vào:** vùng dữ liệu mà chương trình nhận được.
- **Bộ nhớ phụ:** vùng nhớ mới được thuật toán sử dụng ngoài đầu vào và đầu ra theo quy ước phân tích.
- **Bộ nhớ đầu ra:** dữ liệu kết quả được tạo ra.
- **Bộ nhớ cực đại đang sống:** tổng vùng nhớ còn được tham chiếu tại một thời điểm.

Truyền tham chiếu có thể tránh một bản sao đầu vào, nhưng thuật toán vẫn có thể cần \(O(n)\) bộ nhớ đầu ra. Ngược lại, thuật toán có thể dùng \(O(1)\) bộ nhớ phụ nhưng giữ tham chiếu đến một cấu trúc lớn khiến bộ nhớ cực đại của tiến trình vẫn cao.

Một view nhỏ giữ mảng lớn, một closure giữ đối tượng qua tham chiếu hoặc một cache giữ kết quả lâu dài đều có thể làm vòng đời dữ liệu dài hơn dự kiến. Vì vậy, phân tích bộ nhớ không chỉ đếm số lệnh cấp phát; nó cần xét khi nào đối tượng không còn đường tham chiếu có thể truy cập và được giải phóng theo mô hình runtime.

## 14. Trình biên dịch và runtime có thể thay đổi chi phí quan sát

Ngữ nghĩa của chương trình xác định kết quả phải đúng, nhưng trình biên dịch hoặc runtime có thể tối ưu cách thực hiện:

- Loại bỏ bản sao không cần thiết nếu chứng minh được không ảnh hưởng ngữ nghĩa.
- Dùng copy elision khi tạo và trả về giá trị.
- Chuyển tài nguyên bằng move thay vì sao chép nội dung.
- Gộp hoặc loại bỏ cấp phát tạm.
- Dùng copy-on-write hoặc cấu trúc dữ liệu chia sẻ bất biến.
- Inline hàm và giữ dữ liệu trong thanh ghi khi phù hợp.

Vì thế, mã nguồn có vẻ trả về một đối tượng theo giá trị không nhất thiết luôn tạo một bản sao vật lý. Nhưng không nên dựa vào một tối ưu hóa tùy chọn nếu hợp đồng ngôn ngữ hoặc cấu hình biên dịch không bảo đảm nó.

Khi cần kết luận chính xác, hãy phân biệt:

1. **Ngữ nghĩa:** chương trình có hành vi quan sát được như thế nào?
2. **Mô hình chi phí:** ta giả định thao tác nào có chi phí nào?
3. **Triển khai cụ thể:** trình biên dịch, runtime và thư viện thực hiện thao tác ra sao?

Phân tích tiệm cận thường dựa trên mô hình chi phí trừu tượng. Benchmark cho biết triển khai cụ thể có hằng số và chi phí phụ như thế nào.

## 15. Cách đọc API để phát hiện sao chép

Khi sử dụng một thư viện hoặc thiết kế hàm, hãy kiểm tra:

1. Tham số được truyền bằng giá trị, tham chiếu, con trỏ hay handle?
2. Handle có kích thước cố định hay chứa metadata phụ thuộc kích thước?
3. Hàm có cam kết không sửa dữ liệu đầu vào không? Nếu có, nó bảo đảm bằng cách nào?
4. Thao tác tạo slice trả về view hay vùng dữ liệu mới?
5. Copy là nông hay sâu? Đối tượng con có còn được chia sẻ không?
6. Có cơ chế copy-on-write hoặc lazy materialization không?
7. Trả kết quả có chuyển quyền sở hữu, trả tham chiếu hay tạo bản sao?
8. Vùng dữ liệu gốc phải sống bao lâu để tham chiếu hoặc view còn hợp lệ?
9. Có cấp phát tạm, bộ đệm, chuyển đổi định dạng hoặc sao chép khi qua ranh giới API không?
10. Khi chạy nhiều luồng, dữ liệu dùng chung có cần khóa hoặc cơ chế đồng bộ không?

Tên hàm như clone, copy, slice, view, borrow, move hoặc toArray có thể gợi ý hành vi, nhưng hợp đồng tài liệu và ngữ nghĩa ngôn ngữ mới là căn cứ. Không nên giả định cùng một tên có cùng chi phí ở mọi thư viện.

## 16. Ví dụ so sánh ba cách xử lý dữ liệu lớn

Giả sử cần tính tổng của một mảng có \(n\) số nguyên.

| Cách làm | Chi phí thời gian | Bộ nhớ phụ | Ghi chú |
|---|---|---|---|
| Truyền tham chiếu và duyệt trực tiếp | \(\Theta(n)\) | \(O(1)\) | Không cần bản sao mảng |
| Sao chép mảng rồi duyệt bản sao | \(\Theta(n)\) để copy và \(\Theta(n)\) để duyệt | \(\Theta(n)\) | Tốn thêm bộ nhớ và băng thông sao chép |
| Tạo view rồi duyệt view | \(\Theta(1)\) tạo view, \(\Theta(n)\) duyệt | \(O(1)\) metadata | View có thể giữ mảng gốc sống lâu hơn |

Hai cách đầu đều có thời gian tổng \(\Theta(n)\), nhưng hằng số và bộ nhớ khác nhau. Cách thứ ba tránh sao chép nội dung khi tạo view, nhưng vẫn phải duyệt \(n\) phần tử để tính tổng. Không cách nào biến việc đọc toàn bộ mảng thành \(O(1)\).

Nếu dữ liệu nằm ngoài RAM, cả ba cách còn có chi phí I/O. Một lần sao chép có thể đọc rồi ghi toàn bộ dữ liệu, làm tăng lượng byte truyền. Duyệt trực tiếp tuần tự có thể tận dụng cache và băng thông tốt hơn, nhưng kết quả thực tế vẫn phụ thuộc cách bố trí bộ nhớ.

## 17. Đo thực nghiệm chi phí sao chép

Để so sánh truyền tham chiếu, copy và view, có thể thiết kế benchmark với nhiều kích thước \(n\):

1. Chuẩn bị dữ liệu ngoài vùng đo nếu mục tiêu là đo riêng thao tác.
2. Đo thời gian truyền hoặc tạo handle.
3. Đo riêng thời gian sao chép toàn bộ.
4. Đo riêng thời gian tạo view và thời gian duyệt view.
5. Đo thao tác đọc và ghi để nhận biết băng thông bộ nhớ.
6. Theo dõi bộ nhớ cực đại và lượng cấp phát.
7. Chạy đủ số lần, tránh tối ưu hóa loại bỏ công việc không quan sát được.
8. Kiểm tra kết quả đầu ra để bảo đảm benchmark thực sự thực hiện thao tác mong muốn.
9. Tách lần chạy nóng cache và lạnh cache nếu chúng phù hợp với workload.

Nếu thời gian sao chép tăng gần tuyến tính theo số byte, đó là hành vi thường gặp khi dữ liệu lớn hơn bộ nhớ đệm hoặc băng thông truyền dữ liệu chi phối. Với dữ liệu nhỏ, chi phí cố định và cấp phát có thể che khuất xu hướng.

Benchmark không thay thế hợp đồng ngữ nghĩa. Một phép đo nhanh của view không chứng minh view an toàn nếu vùng dữ liệu gốc đã hết vòng đời; một phép đo copy nhanh ở dữ liệu nhỏ không chứng minh nó rẻ với dữ liệu lớn.

## 18. Những lỗi thường gặp

- **Cho rằng truyền tham chiếu đồng nghĩa không có bản sao.** Mã bên trong vẫn có thể tạo bản sao hoặc bản sao tạm.
- **Nhầm bản sao tham chiếu với bản sao đối tượng.** Sao chép handle thường rẻ; sao chép nội dung có thể tuyến tính theo kích thước.
- **Đồng nhất bản sao nông và bản sao sâu.** Bản sao nông có thể tiếp tục chia sẻ đối tượng con; bản sao sâu sao chép theo phạm vi đệ quy.
- **Giả định mọi slice là view.** Một số API tạo vùng dữ liệu mới, một số API chỉ tạo metadata.
- **Bỏ qua vòng đời dữ liệu.** View nhỏ có thể giữ một mảng lớn sống lâu hơn.
- **Xem copy-on-write là miễn phí.** Lần ghi đầu tiên có thể kích hoạt sao chép toàn bộ vùng dùng chung.
- **Nhầm move với copy.** Move chuyển quyền sở hữu hoặc tài nguyên; copy tạo một giá trị khác theo ngữ nghĩa kiểu.
- **Bỏ qua cấp phát đối tượng.** Không sao chép nội dung không có nghĩa không tốn chi phí tạo đối tượng và metadata.
- **Chỉ đếm số phần tử.** Với chuỗi và bản ghi biến độ dài, tổng số byte mới là tham số phù hợp.
- **Bỏ qua bí danh.** Nhiều tham chiếu cùng trỏ đến một đối tượng có thể làm thay đổi hành vi khi sửa đổi và giới hạn tối ưu hóa.
- **Dựa hoàn toàn vào benchmark nhỏ.** Hằng số, cache và runtime có thể làm sai lệch dự đoán ở quy mô lớn.

## 19. Tự kiểm tra

**Câu 1.** Truyền một tham chiếu có kích thước cố định đến mảng \(n\) phần tử có cần sao chép \(n\) phần tử không?

**Đáp án:** Không. Việc truyền handle có thể là \(O(1)\); hàm vẫn có thể tốn \(O(n)\) nếu duyệt hoặc sao chép nội dung sau đó.

**Câu 2.** Bản sao nông của danh sách các tham chiếu có nhất thiết sao chép các đối tượng con không?

**Đáp án:** Không. Nó thường tạo vùng chứa mới nhưng giữ lại tham chiếu đến đối tượng con, nên các đối tượng đó vẫn được chia sẻ.

**Câu 3.** Nếu một slice sao chép \(k\) phần tử, chi phí thời gian và bộ nhớ thường là bao nhiêu?

**Đáp án:** \(\Theta(k)\) thời gian và \(\Theta(k)\) bộ nhớ mới, giả sử mỗi phần tử có kích thước cố định.

**Câu 4.** Vì sao view gồm 10 phần tử có thể giữ lại một mảng rất lớn?

**Đáp án:** View có thể chứa tham chiếu đến vùng dữ liệu gốc; khi view còn sống, vùng dữ liệu gốc có thể chưa được giải phóng.

**Câu 5.** Copy-on-write có thể phát sinh chi phí lớn ở thao tác nào?

**Đáp án:** Ở lần sửa đổi đầu tiên khi dữ liệu còn được chia sẻ và hệ thống phải tạo bản sao riêng để bảo toàn bên còn lại.

**Câu 6.** Move khác copy ở điểm nào?

**Đáp án:** Copy tạo thêm giá trị độc lập theo ngữ nghĩa kiểu; move chuyển tài nguyên hoặc quyền sở hữu, thường có thể chỉ chuyển handle và metadata.

---

Truyền tham chiếu thường giúp tránh sao chép toàn bộ đối tượng tại ranh giới lời gọi, nhưng không quyết định chi phí của mọi thao tác tiếp theo. Hãy phân biệt handle với nội dung, xác định rõ API tạo view hay bản sao, xem xét copy-on-write, quyền sở hữu, cấp phát và vòng đời dữ liệu. Khi phân tích độ phức tạp, đếm cả số phần tử lẫn tổng số byte cần di chuyển; khi đo thực nghiệm, tách thời gian truyền tham chiếu, sao chép, cấp phát và duyệt dữ liệu để tìm đúng nguồn chi phí.
