# Chi phí cấp phát, sao chép, băm và so sánh đối tượng

Khi phân tích thuật toán, ta thường đếm số vòng lặp, phép cộng hoặc phép so sánh. Trong chương trình làm việc với đối tượng, cấu trúc dữ liệu và chuỗi, cách đếm đó có thể bỏ sót phần lớn công việc. Một lệnh tạo đối tượng có thể yêu cầu cấp phát vùng nhớ và khởi tạo nhiều trường; sao chép một danh sách có thể phải duyệt qua hàng nghìn tham chiếu; băm một chuỗi phải đọc các ký tự; so sánh hai đối tượng có thể cần kiểm tra toàn bộ cấu trúc bên trong.

Vì vậy, mô hình chi phí cần tính đến **kích thước đối tượng**, **số lượng đối tượng**, **cấu trúc tham chiếu** và **chi phí của thao tác trên đối tượng**. Bài học này phân tích bốn nhóm thao tác thường gặp: cấp phát, sao chép, băm và so sánh. Các kỹ thuật này giúp đánh giá chính xác hơn thời gian và bộ nhớ của thuật toán khi dữ liệu có kích thước thay đổi.

## 1. Vì sao cần tính chi phí ở mức đối tượng?

Trong mô hình RAM đơn giản, ta thường xem một số thao tác trên một từ máy là có chi phí hằng số. Giả định đó thuận tiện khi mỗi phần tử là một giá trị có kích thước cố định. Nhưng trong nhiều ngôn ngữ và thư viện, biến có thể chứa tham chiếu đến một đối tượng có kích thước thay đổi.

Ví dụ:

- Gán một tham chiếu thường chỉ sao chép một địa chỉ hoặc một handle.
- Sao chép nội dung của một chuỗi phải xử lý các ký tự của chuỗi.
- Tính hàm băm của chuỗi thường phải đọc các ký tự ít nhất một lần nếu chưa có giá trị băm được lưu sẵn.
- So sánh hai chuỗi có thể dừng sớm tại ký tự khác nhau đầu tiên, nhưng trong trường hợp xấu nhất phải kiểm tra toàn bộ chuỗi.
- Tạo một mảng lớn có thể cần cấp phát vùng nhớ và khởi tạo các ô nhớ.

Do đó, không nên gán một chi phí hằng số cho mọi thao tác chỉ vì chúng xuất hiện trên một dòng mã.

### 1.1. Xác định đơn vị kích thước phù hợp

Tùy đối tượng, ta có thể dùng các tham số sau:

| Loại dữ liệu | Tham số kích thước | Ý nghĩa |
|---|---|---|
| Danh sách hoặc mảng | \(n\) | Số phần tử |
| Chuỗi | \(L\) | Số ký tự hoặc byte |
| Mảng byte | \(B\) | Số byte |
| Đồ thị đối tượng | \(V,E\) | Số đối tượng và số tham chiếu |
| Cây | \(n,h\) | Số nút và chiều cao |
| Tập khóa chuỗi | \(n,L_{\text{total}}\) | Số khóa và tổng độ dài khóa |
| Đối tượng có nhiều trường | \(k\) | Số trường cần xử lý |

Một đối tượng có thể chứa các trường cố định và các vùng dữ liệu biến độ dài. Khi cần, ta tách chi phí thành số đối tượng, số tham chiếu và tổng số byte hoặc phần tử của dữ liệu bên trong.

### 1.2. Phân biệt tham chiếu với nội dung

Giả sử một danh sách chứa \(n\) chuỗi. Danh sách lưu các tham chiếu đến chuỗi; bản thân ký tự của mỗi chuỗi được lưu trong các đối tượng chuỗi riêng.

Nếu sao chép danh sách theo kiểu nông, chương trình tạo một vùng chứa mới và sao chép \(n\) tham chiếu. Các ký tự không bị nhân đôi. Chi phí vẫn tăng theo \(n\), nhưng có thể nhỏ hơn nhiều so với việc sao chép nội dung của tất cả chuỗi.

Đây là lý do phải biết chính xác thao tác đang sao chép **tham chiếu**, **vùng chứa** hay **toàn bộ dữ liệu được tham chiếu**.

## 2. Chi phí cấp phát và khởi tạo đối tượng

Cấp phát là thao tác dành vùng nhớ cho một đối tượng mới. Khởi tạo là thao tác đưa đối tượng về trạng thái ban đầu hợp lệ, chẳng hạn gán giá trị cho các trường hoặc điền giá trị mặc định vào một mảng.

Hai việc này có liên quan nhưng không nhất thiết có cùng chi phí.

### 2.1. Mô hình cấp phát đơn giản

Trong mô hình trừu tượng, cấp phát một đối tượng có kích thước cố định có thể được xem là \(O(1)\). Giả định này thường hữu ích khi phân tích thuật toán cơ bản và khi chi phí quản lý bộ nhớ được xem là một hằng số trung bình.

Tuy nhiên, chi phí thực tế phụ thuộc vào bộ cấp phát và môi trường chạy:

- Bộ cấp phát có thể lấy một khối từ vùng nhớ đã chuẩn bị sẵn.
- Nếu cần mở rộng vùng nhớ hoặc yêu cầu thêm trang bộ nhớ từ hệ điều hành, thao tác có thể đắt hơn.
- Đối tượng có thể cần được khởi tạo hoặc xóa dữ liệu cũ trước khi sử dụng.
- Môi trường có bộ thu gom rác có thể phát sinh chi phí theo dõi đối tượng, quét vùng nhớ hoặc thu hồi các đối tượng không còn được sử dụng.

Vì thế, \(O(1)\) là giả định mô hình cho một lần cấp phát đối tượng có kích thước cố định, không phải cam kết rằng mọi lần cấp phát đều mất cùng một lượng thời gian.

### 2.2. Kích thước vùng nhớ ảnh hưởng đến khởi tạo

Nếu cấp phát một mảng gồm \(n\) phần tử và phải gán giá trị ban đầu cho từng phần tử, khởi tạo cần \(\Theta(n)\) thao tác.

Ví dụ:

~~~text
values = new array of n zeros
~~~

Nếu ngôn ngữ hoặc thư viện bảo đảm mọi phần tử được đặt về 0, chương trình phải thực hiện hoặc bảo đảm hiệu ứng khởi tạo đó. Chi phí có thể tỷ lệ với số ô nhớ được khởi tạo.

Nếu chỉ cấp phát một vùng nhớ chưa khởi tạo và sau đó ghi vào một phần, chi phí quan sát được có thể khác. Phân tích phải dựa trên ngữ nghĩa thực tế của thao tác cấp phát trong môi trường đang xét.

Với một vùng dữ liệu \(B\) byte cần được khởi tạo đầy đủ, mô hình đơn giản thường cho:

\[
T_{\text{init}}(B) = \Theta(B).
\]

### 2.3. Cấp phát nhiều đối tượng

Nếu thuật toán tạo \(n\) đối tượng kích thước cố định, và mỗi lần cấp phát có chi phí hằng số trong mô hình đang dùng, tổng chi phí cấp phát là:

\[
T_{\text{alloc}}(n) = \Theta(n).
\]

Nếu mỗi đối tượng cần khởi tạo \(k_i\) trường hoặc \(b_i\) byte dữ liệu, tổng chi phí phải tính cả phần khởi tạo:

\[
T(n) = \Theta\left(n + \sum_{i=1}^{n} k_i + \sum_{i=1}^{n} b_i\right)
\]

trong một mô hình mà mỗi trường hoặc byte được khởi tạo có chi phí hằng số.

Nếu kích thước đối tượng cố định, các tổng này có thể rút gọn về \(\Theta(n)\). Nếu kích thước thay đổi, phải giữ lại tham số tổng dữ liệu.

### 2.4. Cấp phát lặp lại trong vòng lặp

Xét đoạn mã tạo một đối tượng tạm ở mỗi vòng lặp:

~~~text
for i = 1 to n:
    temporary = createObject(i)
    process(temporary)
~~~

Nếu mỗi đối tượng có kích thước cố định và việc xử lý tốn \(O(1)\), tổng thời gian là \(O(n)\). Tuy nhiên, thuật toán còn tạo ra \(n\) đối tượng tạm. Bộ nhớ đỉnh có thể chỉ là \(O(1)\) nếu từng đối tượng được giải phóng hoặc thu hồi trước khi vòng lặp tiếp tục; lượng cấp phát tích lũy vẫn là \(O(n)\).

Trong môi trường có bộ thu gom rác, lượng đối tượng tạo ra có thể ảnh hưởng đến tần suất và chi phí thu gom. Vì vậy, khi hiệu năng thực tế quan trọng, cần theo dõi cả số byte cấp phát và bộ nhớ sống tại một thời điểm.

## 3. Chi phí sao chép đối tượng

Sao chép có nhiều ý nghĩa khác nhau. Một thao tác gán biến có thể chỉ sao chép tham chiếu, trong khi một thao tác clone có thể tạo một đối tượng mới và sao chép dữ liệu bên trong.

### 3.1. Gán tham chiếu

Giả sử hai biến cùng trỏ đến một đối tượng:

~~~text
a = createObject()
b = a
~~~

Nếu ngôn ngữ sử dụng tham chiếu và phép gán chỉ sao chép tham chiếu, chi phí thường là \(O(1)\). Không có bản sao nội dung đối tượng được tạo ra.

Điều này cũng có nghĩa là thay đổi đối tượng thông qua biến **b** có thể được quan sát khi truy cập qua biến **a**, nếu đối tượng có thể thay đổi.

### 3.2. Sao chép nông

Sao chép nông (shallow copy) tạo một vùng chứa mới nhưng các trường tham chiếu bên trong vẫn trỏ đến những đối tượng cũ.

Ví dụ, danh sách **source** có \(n\) phần tử. Tạo bản sao nông phải tạo vùng chứa mới và sao chép từng tham chiếu:

~~~text
copy = shallowCopy(source)
~~~

Nếu mỗi tham chiếu có kích thước cố định, chi phí thời gian là:

\[
T_{\text{shallow}}(n) = \Theta(n).
\]

Bộ nhớ bổ sung cho vùng chứa mới cũng là \(\Theta(n)\) tham chiếu. Các đối tượng mà danh sách trỏ đến vẫn được chia sẻ, nên tổng nội dung đối tượng không bị sao chép.

Ví dụ:

~~~text
source = [objectA, objectB]
copy = shallowCopy(source)

copy[0].status = "done"
~~~

Nếu **objectA** là đối tượng có thể thay đổi, thay đổi qua **copy** cũng xuất hiện khi truy cập **source[0]**, vì hai danh sách cùng tham chiếu đến một đối tượng.

### 3.3. Sao chép sâu

Sao chép sâu (deep copy) tạo bản sao của các đối tượng được tham chiếu, có thể tiếp tục sao chép các đối tượng con của chúng.

Mô hình hóa cấu trúc đối tượng như một đồ thị:

- Mỗi đối tượng là một đỉnh.
- Mỗi tham chiếu giữa hai đối tượng là một cạnh.
- Mỗi đối tượng có thể chứa thêm một lượng dữ liệu riêng.

Nếu thao tác sao chép duyệt mỗi đối tượng và mỗi tham chiếu tối đa một số lần hằng số, đồng thời dùng bảng ghi nhớ các đối tượng đã sao chép để xử lý chu trình và tham chiếu dùng chung, chi phí là:

\[
T_{\text{deep}} = \Theta(V + E + B),
\]

trong đó:

- \(V\) là số đối tượng có thể truy cập từ gốc.
- \(E\) là số tham chiếu được duyệt.
- \(B\) là tổng kích thước dữ liệu nội tại phải sao chép.

Bộ nhớ bổ sung cũng có thể đạt \(\Theta(V+E+B)\), tùy cấu trúc bản sao và cách lưu bảng ghi nhớ.

Nếu cấu trúc có nhiều tham chiếu cùng trỏ đến một đối tượng, bảng ghi nhớ giúp tạo một bản sao cho đối tượng đó và giữ nguyên quan hệ chia sẻ. Nếu bỏ qua việc ghi nhớ, chương trình có thể sao chép lặp lại cùng một đối tượng hoặc không xử lý được cấu trúc có chu trình.

### 3.4. So sánh các kiểu sao chép

| Thao tác | Dữ liệu được sao chép | Chi phí điển hình |
|---|---|---:|
| Gán tham chiếu | Một tham chiếu | \(O(1)\) |
| Sao chép nông danh sách | \(n\) tham chiếu | \(\Theta(n)\) |
| Sao chép mảng byte | \(B\) byte | \(\Theta(B)\) |
| Sao chép sâu đồ thị đối tượng | Đối tượng, tham chiếu và payload có thể truy cập | \(\Theta(V+E+B)\) với bảng ghi nhớ |

Các chi phí trên giả định mỗi tham chiếu hoặc đơn vị dữ liệu được xử lý trong thời gian hằng số. Nếu đối tượng có thao tác sao chép tùy chỉnh, chi phí có thể khác.

### 3.5. Sao chép ẩn trong biểu thức và lời gọi hàm

Một thuật toán có thể phát sinh bản sao mà người đọc không nhận ra ngay:

- Truyền một đối tượng theo giá trị trong ngôn ngữ có ngữ nghĩa sao chép.
- Trả về một cấu trúc dữ liệu lớn.
- Nối chuỗi trong một vòng lặp.
- Tạo lát cắt (slice) có sao chép dữ liệu.
- Dùng phép biến đổi tạo ra danh sách mới ở mỗi bước.

Ví dụ, nếu nối thêm một ký tự bằng cách tạo chuỗi mới ở mỗi vòng lặp, tổng số ký tự phải sao chép có thể là:

\[
1 + 2 + \cdots + n = \frac{n(n+1)}{2} = \Theta(n^2).
\]

Mỗi lần nối có thể trông như một thao tác đơn giản, nhưng vì chuỗi bất biến và kết quả mới chứa toàn bộ tiền tố, tổng lượng dữ liệu sao chép tăng bậc hai.

Một bộ đệm có thể thay đổi, hoặc một cấu trúc hỗ trợ nối thêm với dung lượng dự phòng, có thể giảm chi phí tổng thể. Cần hiểu ngữ nghĩa của thư viện trước khi kết luận.

## 4. Chi phí tính hàm băm

Hàm băm ánh xạ một khóa thành một giá trị số nguyên dùng để xác định vị trí hoặc nhóm lưu trữ trong bảng băm. Hàm băm thường được dùng trong tập hợp, từ điển, bảng tra cứu và bộ nhớ đệm.

### 4.1. Băm giá trị có kích thước cố định

Nếu khóa là một số nguyên vừa một từ máy và hàm băm xử lý nó bằng một số phép toán cố định, chi phí tính hash có thể được xem là \(O(1)\).

Giả định này không tự động đúng với khóa có kích thước thay đổi. Ví dụ, để tính hash cho một chuỗi dài \(L\), hàm băm thường phải đọc và kết hợp thông tin từ các ký tự:

\[
T_{\text{hash-string}}(L) = O(L).
\]

Trong trường hợp phải xử lý toàn bộ ký tự, chi phí là \(\Theta(L)\).

### 4.2. Băm đối tượng ghép

Một khóa có thể gồm nhiều trường, chẳng hạn:

~~~text
UserKey = (countryCode, accountName, version)
~~~

Hàm băm của khóa ghép thường kết hợp hash của từng trường. Nếu các trường có kích thước khác nhau, tổng chi phí phụ thuộc vào chi phí băm của từng trường:

\[
T_{\text{hash}}(x_1,\ldots,x_k)
= O\left(\sum_{i=1}^{k} T_{\text{hash}}(x_i) + k\right).
\]

Nếu tất cả trường là giá trị cố định và \(k\) cố định, chi phí là \(O(1)\). Nếu một trường là chuỗi, chi phí có thể tỷ lệ với độ dài chuỗi đó.

### 4.3. Hash được lưu sẵn

Một số kiểu dữ liệu hoặc thư viện có thể lưu lại hash sau lần tính đầu tiên. Khi đó:

- Lần đầu tính hash của chuỗi dài \(L\): thường \(O(L)\).
- Các lần đọc lại hash đã lưu: có thể \(O(1)\).

Đây là một tối ưu có điều kiện. Nó tiêu tốn một ít bộ nhớ và chỉ an toàn nếu nội dung ảnh hưởng đến hash không thay đổi trong thời gian giá trị hash được sử dụng.

Với khóa có thể thay đổi, nếu nội dung thay đổi mà hash cũ vẫn được dùng, cấu trúc bảng băm có thể không tìm được khóa ở vị trí đã lưu. Vì vậy, khóa trong bảng băm thường phải bất biến theo các trường tham gia vào hash và phép so sánh bằng.

## 5. Chi phí tra cứu trong bảng băm

Bảng băm dùng hash để chọn vị trí lưu trữ, nhưng hash không bảo đảm mỗi khóa có một giá trị duy nhất. Hai khóa khác nhau có thể có cùng hash hoặc cùng vị trí sau khi nén hash vào số lượng ô của bảng. Đây là hiện tượng va chạm.

### 5.1. Thành phần chi phí của một thao tác

Một thao tác tìm kiếm hoặc chèn khóa có thể gồm:

1. Tính hash của khóa.
2. Tìm vị trí hoặc dãy vị trí ứng viên trong bảng.
3. Kiểm tra các ứng viên để xác định khóa có bằng khóa cần tìm hay không.
4. Cập nhật cấu trúc nếu cần chèn hoặc xóa.

Do đó, có thể mô tả chi phí theo dạng:

\[
T_{\text{lookup}}
=
T_{\text{hash}}
+
T_{\text{probe}}
+
T_{\text{equality}}.
\]

Trong đó \(T_{\text{probe}}\) là chi phí dò vị trí và \(T_{\text{equality}}\) là tổng chi phí so sánh các khóa ứng viên.

### 5.2. Trung bình và trường hợp xấu nhất

Với hàm băm phân bố tốt, hệ số tải (load factor) được kiểm soát và giả định khóa không bị tạo đối kháng, thao tác tìm kiếm, chèn hoặc xóa thường có chi phí kỳ vọng \(O(1)\) về số vị trí cần kiểm tra.

Tuy nhiên, kết luận này có các điều kiện:

- Hàm băm phân bố khóa đủ đều cho tập dữ liệu đang xét.
- Hệ số tải không tăng đến mức làm bảng quá đầy.
- Chi phí tính hash và so sánh khóa được tính riêng.
- Không có một lượng lớn khóa bị ép vào cùng nhóm do dữ liệu đối kháng hoặc hàm băm kém.

Trong trường hợp xấu nhất, \(n\) khóa có thể va chạm vào cùng một nhóm. Một thao tác tra cứu khi đó có thể phải kiểm tra \(O(n)\) khóa. Nếu mỗi phép so sánh khóa còn tốn \(O(L)\), chi phí có thể đạt \(O(nL)\).

Vì vậy, phát biểu “tra cứu bảng băm là \(O(1)\)” chỉ mô tả số thao tác kỳ vọng trong một mô hình với các giả định phù hợp. Nó không phải cận xấu nhất vô điều kiện.

### 5.3. Hệ số tải và việc mở rộng bảng

Hệ số tải thường được định nghĩa:

\[
\alpha = \frac{n}{m},
\]

trong đó \(n\) là số khóa đang lưu và \(m\) là số ô hoặc số bucket của bảng.

Khi hệ số tải tăng, số va chạm hoặc số lần dò thường tăng. Nhiều triển khai mở rộng bảng khi hệ số tải vượt ngưỡng. Mở rộng thường cần cấp phát bảng mới và phân bố lại các khóa.

Một lần mở rộng có thể tốn \(O(n)\), nhưng nếu dung lượng tăng theo cấp số nhân, chi phí chuyển toàn bộ khóa qua nhiều lần mở rộng có thể được phân tích khấu hao: tổng chi phí tái phân bố sau \(n\) lần chèn là \(O(n)\), nên chi phí tái phân bố trung bình khấu hao trên mỗi lần chèn là \(O(1)\).

Kết luận này nói về chi phí tái phân bố trong một chuỗi thao tác. Nó chưa bao gồm chi phí hash hoặc so sánh khóa, vốn có thể phụ thuộc vào kích thước đối tượng.

### 5.4. Ví dụ: loại bỏ chuỗi trùng lặp

Giả sử có \(n\) chuỗi với tổng độ dài là \(L_{\text{total}}\). Ta muốn giữ lại một lần xuất hiện của mỗi chuỗi:

~~~text
seen = empty hash set
unique = []

for word in words:
    if word not in seen:
        seen.add(word)
        unique.append(word)

return unique
~~~

Nếu hash của một chuỗi cần thời gian tỷ lệ với độ dài chuỗi, tổng chi phí tính hash trong một lượt xử lý là:

\[
O(L_{\text{total}}).
\]

Nếu bảng băm có hành vi kỳ vọng tốt và hệ số tải được kiểm soát, tổng số vị trí hoặc ứng viên cần dò kỳ vọng là \(O(n)\). Tuy nhiên, phép so sánh bằng giữa các chuỗi ứng viên vẫn có thể cần đọc nhiều ký tự. Gọi \(C_{\text{eq}}\) là tổng số ký tự thực sự được kiểm tra trong tất cả phép so sánh bằng. Khi đó, một mô hình tách chi phí rõ ràng là:

\[
O(L_{\text{total}} + n + C_{\text{eq}}).
\]

Nếu độ dài mỗi chuỗi không vượt quá \(L_{\max}\), cận đơn giản cho trường hợp kỳ vọng có \(O(1)\) ứng viên mỗi lần tra cứu là \(O(L_{\text{total}} + nL_{\max})\), vì mỗi phép so sánh có thể đọc đến \(L_{\max}\) ký tự. Trong những môi trường mà va chạm hash đầy đủ rất hiếm, số ký tự so sánh thực tế có thể thấp hơn; cần nêu giả định về hàm băm và dữ liệu trước khi dùng cận chặt hơn.

Nếu nhiều khóa va chạm hoặc dữ liệu được tạo có chủ đích để gây va chạm, mỗi thao tác có thể phải so sánh với nhiều khóa đã lưu. Trường hợp xấu nhất có thể cần \(O(n^2)\) phép so sánh khóa khi xử lý \(n\) chuỗi; nếu mỗi phép so sánh tốn đến \(O(L_{\max})\), phần chi phí này có thể đạt \(O(n^2L_{\max})\).

Ví dụ cho thấy khi làm việc với chuỗi, chỉ ghi \(O(n)\) cho \(n\) thao tác tra cứu có thể chưa đủ. Tổng độ dài dữ liệu cũng là một tham số quan trọng.

## 6. Chi phí so sánh đối tượng

So sánh hai đối tượng có thể chỉ cần kiểm tra một từ máy, hoặc phải duyệt một cấu trúc lớn. Chi phí phụ thuộc vào quy tắc so sánh và vị trí khác nhau đầu tiên giữa hai đối tượng.

### 6.1. So sánh giá trị cố định

So sánh hai số nguyên vừa một từ máy thường được xem là \(O(1)\) trong mô hình RAM đơn giản.

Nếu số nguyên có độ dài tùy ý \(L\) bit, phép so sánh có thể cần kiểm tra độ dài biểu diễn rồi so sánh các bit hoặc nhóm từ. Trường hợp xấu nhất là \(O(L)\).

### 6.2. So sánh chuỗi

So sánh từ điển hai chuỗi thường kiểm tra từng ký tự từ đầu cho đến khi:

- Gặp ký tự khác nhau đầu tiên; hoặc
- Một chuỗi kết thúc; hoặc
- Hai chuỗi giống hệt nhau.

Gọi \(p\) là độ dài tiền tố chung được kiểm tra. Chi phí là \(O(p+1)\), và trong trường hợp xấu nhất với chuỗi có độ dài tối đa \(L\), chi phí là \(O(L)\).

Ví dụ, so sánh hai chuỗi có tiền tố chung ngắn có thể dừng ngay khi gặp ký tự khác nhau. So sánh hai chuỗi có cùng nội dung phải kiểm tra toàn bộ nội dung hoặc sử dụng một cơ chế tối ưu đã được lưu sẵn.

### 6.3. So sánh cấu trúc

Đối tượng có thể được so sánh theo nhiều trường:

~~~text
compare(personA, personB):
    compare lastName
    if different:
        return result

    compare firstName
    if different:
        return result

    compare dateOfBirth
    return result
~~~

Nếu trường đầu tiên khác nhau, phép so sánh có thể kết thúc sớm. Nếu nhiều trường đầu giống nhau, chương trình phải tiếp tục đến các trường sau.

Với đối tượng chứa một mảng \(n\) phần tử và phép so sánh yêu cầu kiểm tra bằng nhau từng phần tử, chi phí xấu nhất là \(O(n)\).

Với hai cây có tổng cộng \(V\) nút và cần so sánh cấu trúc cùng giá trị nút, chi phí có thể là \(O(V)\) nếu mỗi nút được thăm tối đa một số lần hằng số.

### 6.4. So sánh bằng và hash phải nhất quán

Các cấu trúc bảng băm thường dựa vào cả hash và phép so sánh bằng. Hai khóa được xem là bằng nhau phải có cùng hash:

\[
a = b \Rightarrow hash(a) = hash(b).
\]

Chiều ngược lại không bắt buộc đúng: hai khóa khác nhau vẫn có thể có cùng hash.

Nếu quy tắc bằng nhau dựa trên một số trường, hàm hash cũng phải dựa trên các trường tương thích với quy tắc đó. Nếu hai đối tượng bằng nhau nhưng hash khác nhau, bảng băm có thể đặt chúng ở những vị trí khác nhau và không thực hiện được hợp đồng tra cứu.

Các trường tham gia vào hash và phép so sánh bằng cũng cần giữ ổn định trong thời gian khóa nằm trong bảng.

## 7. Chi phí so sánh trong thuật toán sắp xếp

Nhiều thuật toán sắp xếp dựa trên phép so sánh. Trong mô hình cơ bản, ta thường nói sắp xếp so sánh cần \(O(n\log n)\) phép so sánh. Nhưng nếu mỗi phép so sánh có chi phí \(C\), thời gian thực tế cần được mô tả theo:

\[
T(n) = O(n\log n \cdot C).
\]

Nếu \(C=O(1)\), ta thu được \(O(n\log n)\). Nếu mỗi phép so sánh hai chuỗi có độ dài tối đa \(L\) và có thể phải kiểm tra toàn bộ chuỗi, cận trên đơn giản là:

\[
T(n,L) = O(nL\log n).
\]

Đây là cận trên theo trường hợp xấu nhất khi mỗi phép so sánh có thể tốn \(O(L)\). Trên dữ liệu thực tế, nhiều phép so sánh dừng ở tiền tố chung ngắn hơn, nhưng không nên dựa vào điều đó nếu chưa có giả định về dữ liệu.

Ngoài so sánh, thuật toán sắp xếp còn có thể di chuyển hoặc hoán đổi phần tử. Nếu phần tử là đối tượng lớn, chi phí di chuyển phụ thuộc vào cách triển khai:

- Hoán đổi tham chiếu thường có chi phí hằng số.
- Sao chép toàn bộ đối tượng có thể tốn thời gian tỷ lệ với kích thước đối tượng.
- Một số thư viện sắp xếp mảng tham chiếu và chỉ di chuyển tham chiếu, nhờ đó tránh sao chép payload.

Vì vậy, khi phân tích sắp xếp đối tượng, cần tách số lần so sánh khỏi chi phí di chuyển dữ liệu.

## 8. Tổng hợp mô hình chi phí

Bảng sau là các mô hình điển hình, với giả định mỗi tham chiếu hoặc đơn vị dữ liệu có kích thước cố định:

| Thao tác | Tham số | Chi phí điển hình |
|---|---|---:|
| Gán tham chiếu | — | \(O(1)\) |
| Cấp phát đối tượng kích thước cố định | — | \(O(1)\) theo mô hình trừu tượng |
| Khởi tạo \(n\) phần tử | \(n\) | \(\Theta(n)\) |
| Sao chép nông danh sách | \(n\) | \(\Theta(n)\) |
| Sao chép \(B\) byte | \(B\) | \(\Theta(B)\) |
| Sao chép sâu đồ thị đối tượng | \(V,E,B\) | \(\Theta(V+E+B)\) |
| Tính hash chuỗi chưa lưu hash | \(L\) | \(O(L)\) |
| Đọc hash đã lưu | — | Có thể \(O(1)\) |
| So sánh chuỗi | \(L\) | \(O(L)\) trường hợp xấu nhất |
| So sánh mảng | \(n\) | \(O(n)\) trường hợp xấu nhất |
| Tra cứu bảng băm | \(n\), chi phí hash và equality | Kỳ vọng \(O(1)\) phép dò dưới giả định phù hợp; xấu nhất \(O(n)\) ứng viên |

Các giá trị trong bảng không thay thế việc xác định ngữ nghĩa cụ thể của ngôn ngữ hoặc thư viện. Chúng là mô hình để bắt đầu phân tích.

### 8.1. Cộng các thành phần chi phí

Giả sử một thuật toán xử lý \(n\) đối tượng chuỗi, mỗi đối tượng có độ dài tối đa \(L\), và mỗi vòng lặp:

1. Tính hash của chuỗi.
2. Tra cứu trong bảng băm.
3. Nếu chưa tồn tại, sao chép tham chiếu vào danh sách kết quả.

Trong mô hình kỳ vọng với bảng băm hoạt động tốt:

- Hash chuỗi có thể tốn \(O(L)\) mỗi đối tượng.
- Dò bảng có chi phí kỳ vọng \(O(1)\) ứng viên.
- So sánh chuỗi phát sinh khi có ứng viên cùng vị trí; chi phí phụ thuộc vào độ dài tiền tố chung.
- Thêm tham chiếu vào danh sách có chi phí khấu hao \(O(1)\) nếu danh sách tự mở rộng dung lượng theo cấp số nhân.

Nếu chỉ dùng một cận đơn giản cho trường hợp mỗi chuỗi cần xử lý toàn bộ, tổng thời gian có thể được chặn bởi \(O(nL)\) dưới giả định va chạm được kiểm soát. Nếu có va chạm nhiều, chi phí so sánh cần được cộng riêng và có thể làm cận tăng lên.

Cách viết mô hình rõ ràng là:

\[
T = T_{\text{hash}} + T_{\text{lookup}} + T_{\text{equality}} + T_{\text{append}}.
\]

Tách thành phần giúp xác định phần nào chi phối thời gian và phần nào có thể được tối ưu.

## 9. Những yếu tố ảnh hưởng đến chi phí thực tế

### 9.1. Bộ cấp phát và bộ thu gom rác

Hai chương trình có cùng số phép tính có thể có thời gian khác nhau nếu một chương trình tạo nhiều đối tượng tạm. Bộ cấp phát, bộ thu gom rác, phân mảnh bộ nhớ và kích thước vùng nhớ đều có thể ảnh hưởng.

Khi đo thực nghiệm, nên ghi nhận:

- Số lượng đối tượng được tạo.
- Tổng byte được cấp phát.
- Bộ nhớ sống tại thời điểm đo.
- Số lần và thời gian thu gom rác nếu môi trường cung cấp số liệu.
- Thời gian chạy khi có và khi không có áp lực cấp phát lớn.

### 9.2. Bộ nhớ đệm và tính cục bộ

Một phép so sánh hoặc đọc dữ liệu có thể nhanh hơn khi đối tượng nằm gần nhau trong bộ nhớ hoặc đã được đưa vào cache. Ngược lại, sao chép đồ thị đối tượng với nhiều tham chiếu phân tán có thể phát sinh nhiều lần truy cập bộ nhớ.

Mô hình RAM đơn giản không phản ánh đầy đủ các khác biệt này. Nếu thuật toán nhạy với truy cập bộ nhớ, cần bổ sung mô hình cache hoặc đo thực nghiệm.

### 9.3. Dữ liệu đối kháng đối với hash

Nếu khóa do người dùng kiểm soát, kẻ tấn công có thể cố tạo nhiều khóa va chạm để làm tăng số phép so sánh. Một thao tác tra cứu vốn có chi phí kỳ vọng gần hằng số có thể trở nên rất đắt khi phải kiểm tra nhiều khóa.

Các triển khai có thể dùng hàm băm có khóa bí mật, thay đổi chiến lược xử lý va chạm hoặc giới hạn tài nguyên đầu vào. Khi phân tích độ phức tạp trong hệ thống có đầu vào không tin cậy, cần xem xét cả phân phối thông thường và trường hợp đối kháng.

## 10. Quy trình phân tích một thuật toán có thao tác đối tượng

Trước khi kết luận độ phức tạp, hãy thực hiện các bước sau:

1. Xác định kích thước dữ liệu: số đối tượng, số tham chiếu, số phần tử và tổng số byte hoặc ký tự.
2. Xác định thao tác nào chỉ làm việc với tham chiếu và thao tác nào truy cập nội dung đối tượng.
3. Đếm số lần cấp phát và phân biệt cấp phát với khởi tạo.
4. Phân loại thao tác sao chép: gán tham chiếu, sao chép nông hay sao chép sâu.
5. Xác định chi phí tính hash của từng loại khóa và khả năng lưu hash.
6. Đếm số ứng viên cần dò và số phép so sánh bằng trong bảng băm.
7. Xác định chi phí phép so sánh: hằng số, tỷ lệ với độ dài chuỗi hay kích thước cấu trúc.
8. Cộng các thành phần chi phí theo số lần thực hiện.
9. Phân biệt kỳ vọng, khấu hao và trường hợp xấu nhất.
10. Kiểm tra bộ nhớ bổ sung, lượng cấp phát tích lũy và dữ liệu sống tại một thời điểm.

## 11. Các lỗi thường gặp

- **Coi mọi thao tác trên đối tượng là \(O(1)\).** Phép so sánh chuỗi hoặc sao chép mảng có thể tốn thời gian tỷ lệ với kích thước dữ liệu.
- **Nhầm gán tham chiếu với sao chép nội dung.** Hai biến có thể cùng trỏ đến một đối tượng mà không tạo bản sao.
- **Gọi mọi thao tác clone là sao chép nông.** Sao chép sâu phải duyệt các đối tượng con và quan hệ tham chiếu.
- **Bỏ qua chi phí khởi tạo.** Cấp phát mảng và điền giá trị mặc định có thể cần thời gian tuyến tính theo số phần tử.
- **Coi tra cứu bảng băm luôn là \(O(1)\).** Đây thường là chi phí kỳ vọng theo số ứng viên, với giả định về hash và hệ số tải.
- **Bỏ qua hash và equality của khóa.** Chi phí tra cứu chuỗi còn phụ thuộc vào tổng độ dài ký tự được xử lý.
- **Chỉ đếm số lần so sánh khi sắp xếp.** Di chuyển hoặc sao chép đối tượng cũng có thể đáng kể.
- **Không phân biệt lượng cấp phát và bộ nhớ đỉnh.** Một chương trình có thể cấp phát tổng cộng rất nhiều byte nhưng chỉ giữ một phần nhỏ sống cùng lúc.
- **Không xét dữ liệu đối kháng.** Hash phân bố kém có thể khiến cấu trúc bảng băm suy giảm mạnh.

## 12. Câu hỏi tự kiểm tra

1. Vì sao phép gán một tham chiếu thường có chi phí \(O(1)\), trong khi sao chép nông danh sách \(n\) phần tử cần \(\Theta(n)\)?
2. Khi nào sao chép sâu một đồ thị đối tượng có thể được mô hình hóa bằng \(\Theta(V+E+B)\)?
3. Vì sao tính hash của một chuỗi dài \(L\) thường tốn \(O(L)\)?
4. Điều kiện nào giúp thao tác tra cứu bảng băm có chi phí kỳ vọng \(O(1)\) theo số ứng viên?
5. Tại sao phép so sánh hai chuỗi có thể dừng sớm, nhưng vẫn có cận xấu nhất \(O(L)\)?
6. Nếu sắp xếp \(n\) chuỗi có độ dài tối đa \(L\), vì sao cận đơn giản cho thời gian so sánh là \(O(nL\log n)\)?
7. Một chương trình tạo \(n\) đối tượng tạm nhưng chỉ giữ một đối tượng tại mỗi thời điểm có thể có lượng cấp phát tích lũy và bộ nhớ đỉnh khác nhau như thế nào?

Phân tích chi phí ở mức đối tượng giúp nối mô hình toán học với cách chương trình thực sự sử dụng bộ nhớ và dữ liệu. Khi tách rõ cấp phát, khởi tạo, sao chép, băm và so sánh, ta có thể xây dựng hàm chi phí sát hơn, nhận diện đúng tham số đầu vào và giải thích được vì sao hai thuật toán có cùng số vòng lặp vẫn có thể có hiệu năng rất khác nhau.

