# Chi phí gọi hàm thư viện phụ thuộc dữ liệu và cách cài đặt

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao một lời gọi hàm thư viện không mặc nhiên có chi phí hằng số.
- Xác định kích thước dữ liệu mà một hàm thư viện phải xử lý.
- Đọc và diễn giải cam kết độ phức tạp trong tài liệu API.
- Phân tích chi phí của các thao tác phổ biến trên mảng, danh sách liên kết, tập hợp, bản đồ, chuỗi và biểu thức chính quy.
- Tính tổng chi phí khi một hàm được gọi trong vòng lặp hoặc lồng trong các lời gọi khác.
- Phân biệt chi phí trường hợp tốt nhất, xấu nhất, kỳ vọng và khấu hao của thao tác thư viện.
- Đánh giá ảnh hưởng của ngôn ngữ, runtime, phiên bản thư viện và mô hình bộ nhớ đến kết quả phân tích.

## 1. Một lời gọi hàm không phải lúc nào cũng là một phép toán

Trong chương trình, ta thường sử dụng hàm có sẵn thay vì tự cài đặt mọi thao tác. Ví dụ: tìm một phần tử trong danh sách, sắp xếp mảng, nối chuỗi, tra cứu khóa trong bản đồ, đọc tệp hoặc phân tích dữ liệu JSON.

Mã nguồn có thể chỉ chứa một dòng gọi hàm, nhưng hàm đó có thể thực hiện hàng nghìn hoặc hàng triệu thao tác bên trong. Vì vậy, không thể kết luận rằng một lời gọi hàm luôn tốn thời gian hằng số chỉ vì cú pháp gọi hàm ngắn.

Hãy so sánh hai lời gọi:

~~~text
x = abs(-7)
found = list.contains(target)
~~~

Hàm trị tuyệt đối thường chỉ thực hiện một số thao tác cố định trên số nguyên máy. Trong khi đó, thao tác kiểm tra một danh sách có chứa phần tử hay không có thể phải so sánh lần lượt nhiều phần tử. Nếu danh sách có \(n\) phần tử, chi phí xấu nhất thường tăng tuyến tính theo \(n\).

Điểm cần phân biệt là:

- **Chi phí gọi hàm:** phần chi phí cố định để chuyển điều khiển, truyền tham số, nhận kết quả và xử lý ngữ cảnh gọi.
- **Chi phí công việc bên trong hàm:** số phép toán mà hàm thực hiện trên dữ liệu.
- **Chi phí tổng thể:** tổng chi phí gọi hàm và xử lý dữ liệu, tính theo mô hình tài nguyên đang xét.

Trong nhiều phân tích tiệm cận, phần chi phí gọi hàm có thể được gộp vào hằng số. Nhưng chi phí xử lý dữ liệu có thể phụ thuộc vào kích thước đầu vào và trở thành thành phần chi phối.

Ví dụ, nếu một hàm có chi phí \(T_f(n)=\Theta(n)\), thêm một chi phí gọi hàm \(c\) cho ta \(c+\Theta(n)=\Theta(n)\). Tuy nhiên, nếu gọi hàm đó một triệu lần, phần chi phí gọi hàm cũng có thể đáng kể trong thời gian thực tế. Phân tích tiệm cận và đo hiệu năng trả lời hai câu hỏi có liên quan nhưng khác nhau.

## 2. Bắt đầu bằng hợp đồng của API

API (giao diện lập trình ứng dụng) mô tả cách sử dụng một hàm hoặc cấu trúc dữ liệu. Tài liệu API tốt thường nêu:

- Kiểu dữ liệu và ý nghĩa của tham số.
- Điều kiện đầu vào và kết quả trả về.
- Tác dụng phụ, chẳng hạn thay đổi dữ liệu gốc hoặc đọc/ghi tệp.
- Ngoại lệ hoặc trạng thái lỗi có thể xuất hiện.
- Cam kết về thời gian và bộ nhớ, nếu có.
- Điều kiện đặc biệt ảnh hưởng đến hiệu năng.

Khi phân tích một hàm thư viện, hãy tìm câu trả lời cho các câu hỏi sau:

1. Hàm xử lý bao nhiêu phần tử, ký tự, byte, nút hoặc khóa?
2. Hàm chỉ truy cập một vị trí hay phải duyệt nhiều phần tử?
3. Hàm có tạo bản sao hoặc cấp phát vùng nhớ mới không?
4. Hàm có gọi một hàm khác cho từng phần tử không?
5. Chi phí được bảo đảm ở trường hợp nào: xấu nhất, trung bình, kỳ vọng hay khấu hao?
6. Cam kết đó có phụ thuộc vào cách triển khai hoặc phiên bản thư viện không?

Nếu tài liệu chỉ mô tả hành vi mà không cam kết độ phức tạp, ta không nên tự coi một hành vi quan sát được trong một phiên bản là bảo đảm vĩnh viễn. Có thể kiểm tra mã nguồn triển khai hoặc đo thực nghiệm để hiểu phiên bản đang dùng, nhưng cần ghi rõ phạm vi kết luận.

### Chọn biến kích thước đúng

Không phải hàm nào cũng phụ thuộc vào cùng một biến \(n\). Tùy thao tác, kích thước phù hợp có thể là:

- Số phần tử của danh sách.
- Số khóa đang lưu trong bản đồ.
- Độ dài chuỗi theo ký tự hoặc theo byte.
- Số byte cần đọc từ tệp.
- Số nút của cây hoặc số cạnh của đồ thị.
- Số chữ số hoặc số bit của số nguyên lớn.
- Số lần gọi hàm và kích thước dữ liệu ở mỗi lần gọi.

Ví dụ, chi phí nối hai chuỗi thường phụ thuộc vào tổng số ký tự hoặc byte phải sao chép. Chi phí đọc tệp phụ thuộc vào số byte được đọc và đặc điểm thiết bị lưu trữ. Chi phí nhân số nguyên lớn phụ thuộc vào độ dài biểu diễn nhị phân của các toán hạng.

Nếu chọn sai biến kích thước, biểu thức độ phức tạp có thể gây hiểu lầm dù phép đếm bên trong có vẻ hợp lý.

## 3. Chi phí của các thao tác trên cấu trúc dữ liệu

Cùng một thao tác về mặt ý nghĩa, chẳng hạn kiểm tra một phần tử có tồn tại hay không, có thể có chi phí khác nhau tùy cấu trúc dữ liệu được dùng.

### Mảng động và danh sách liên kết

Với mảng động (dynamic array), phần tử được lưu trong vùng nhớ liên tiếp. Truy cập phần tử theo chỉ số thường có thời gian \(O(1)\), vì địa chỉ được tính trực tiếp từ địa chỉ đầu và độ lệch.

Tuy nhiên, kiểm tra một giá trị có xuất hiện trong mảng hay không thường cần duyệt từng phần tử:

\[
T_{\mathrm{contains}}(n)=O(n).
\]

Chèn một phần tử vào giữa mảng có thể yêu cầu dịch chuyển các phần tử phía sau. Nếu chèn ở vị trí đầu, số phần tử cần dịch chuyển có thể là \(n\), nên chi phí là \(O(n)\).

Danh sách liên kết (linked list) lưu phần tử trong các nút có liên kết. Truy cập phần tử thứ \(i\) thường cần đi qua các nút trước đó, nên có chi phí \(O(n)\). Nhưng nếu đã có tham chiếu đến nút và thao tác chèn/xóa không yêu cầu tìm vị trí, việc thay đổi liên kết có thể mất \(O(1)\).

| Thao tác | Mảng động | Danh sách liên kết |
|---|---:|---:|
| Truy cập theo chỉ số | \(O(1)\) | \(O(n)\) |
| Tìm giá trị không có thứ tự | \(O(n)\) | \(O(n)\) |
| Chèn ở đầu | \(O(n)\) do dịch chuyển | \(O(1)\) nếu có con trỏ đầu |
| Chèn sau nút đã biết | \(O(n)\) do dịch chuyển phía sau | \(O(1)\) |
| Duyệt toàn bộ | \(O(n)\) | \(O(n)\) |

Bảng này mô tả các cấu trúc điển hình và giả định thao tác có đủ thông tin về vị trí. Một API cụ thể có thể có thêm chi phí kiểm tra, cấp phát hoặc đồng bộ.

### Thêm phần tử vào mảng động: chi phí khấu hao

Một mảng động thường dự trữ sức chứa lớn hơn số phần tử hiện có. Khi còn chỗ, thêm phần tử vào cuối chỉ cần ghi vào ô kế tiếp, có chi phí \(O(1)\).

Khi hết chỗ, cấu trúc phải cấp phát vùng nhớ lớn hơn và sao chép các phần tử cũ. Một lần thêm như vậy có thể tốn \(O(n)\). Vì thế, không chính xác nếu nói mọi lần thêm đều có thời gian xấu nhất \(O(1)\).

Nếu dung lượng được tăng theo hệ số cố định lớn hơn 1, chẳng hạn gấp đôi, tổng số phần tử được sao chép trong \(m\) lần thêm đầu tiên bị chặn bởi một cấp số nhân đảo chiều:

\[
1+2+4+\cdots+2^k < 2^{k+1}.
\]

Khi số phần tử cuối cùng là \(m\), tổng chi phí sao chép là \(O(m)\). Cộng thêm \(m\) lần ghi phần tử, tổng chi phí của \(m\) lần thêm là \(O(m)\). Do đó, chi phí khấu hao trên mỗi lần thêm là \(O(1)\).

Cần phân biệt ba phát biểu:

- Chi phí xấu nhất của một lần thêm riêng lẻ có thể là \(O(n)\).
- Chi phí khấu hao của một lần thêm trong chuỗi thao tác là \(O(1)\).
- Chi phí thực tế của một lần thêm cụ thể phụ thuộc mảng còn dung lượng dự trữ hay đã phải mở rộng.

Đây là ví dụ quan trọng cho thấy phân tích một thao tác đơn lẻ có thể khác với phân tích một chuỗi thao tác.

### Tập hợp và bản đồ băm

Tập hợp (set) và bản đồ (map) thường được cài đặt bằng bảng băm hoặc cây cân bằng.

Với bảng băm, các thao tác tra cứu, thêm và xóa thường có thời gian kỳ vọng hoặc trung bình \(O(1)\) khi hàm băm phân bố khóa tốt và hệ số tải được kiểm soát. Nhưng nếu nhiều khóa va chạm vào cùng vùng hoặc cấu trúc bị suy giảm, thời gian một thao tác có thể tăng đến \(O(n)\) trong các triển khai dựa trên chuỗi va chạm đơn giản.

Với cây tìm kiếm cân bằng, tra cứu, thêm và xóa thường có thời gian xấu nhất \(O(\log n)\), vì chiều cao cây được giữ trong bậc logarit.

| Cấu trúc | Tra cứu | Thêm/xóa | Bảo đảm điển hình |
|---|---:|---:|---|
| Bảng băm | \(O(1)\) kỳ vọng | \(O(1)\) kỳ vọng | Có thể \(O(n)\) trong trường hợp xấu |
| Cây cân bằng | \(O(\log n)\) | \(O(\log n)\) | Xấu nhất \(O(\log n)\) |
| Mảng chưa sắp xếp | \(O(n)\) | Thêm cuối có thể \(O(1)\) | Tìm kiếm tuyến tính |
| Mảng đã sắp xếp | \(O(\log n)\) | Chèn thường \(O(n)\) | Tìm kiếm nhị phân |

Tên phương thức giống nhau không đảm bảo chi phí giống nhau. Một hàm contains trên tập băm có thể có kỳ vọng hằng số, trong khi contains trên danh sách phải duyệt tuyến tính. Cần biết kiểu dữ liệu thực tế của đối tượng nhận lời gọi.

## 4. Hàm xử lý chuỗi thường phụ thuộc độ dài dữ liệu

Chuỗi là một nguồn chi phí dễ bị bỏ qua vì cú pháp xử lý thường ngắn. Nhiều ngôn ngữ biểu diễn chuỗi là bất biến (immutable), nghĩa là thao tác nối hoặc thay đổi chuỗi tạo ra một chuỗi mới.

### Nối chuỗi

Giả sử hai chuỗi có độ dài \(a\) và \(b\). Nếu triển khai phải tạo chuỗi mới, nó thường cần sao chép nội dung của cả hai chuỗi. Chi phí vì vậy là:

\[
T_{\mathrm{concat}}(a,b)=\Theta(a+b).
\]

Nếu nối nhiều mảnh theo cách tạo chuỗi mới ở mỗi vòng lặp, các ký tự đã tạo có thể bị sao chép lặp lại.

~~~text
result = ""
for part in parts:
    result = result + part
~~~

Giả sử có \(m\) mảnh, mỗi mảnh dài \(k\). Ở lần nối thứ \(j\), chuỗi kết quả cũ có độ dài xấp xỉ \((j-1)k\), còn mảnh mới dài \(k\). Tổng lượng dữ liệu được sao chép có dạng:

\[
k+2k+3k+\cdots+mk
=k\frac{m(m+1)}{2}
=\Theta(km^2).
\]

Trong trường hợp này, tổng chi phí có thể tăng bậc hai theo số mảnh.

Một bộ dựng chuỗi (string builder hoặc buffer) thường dự trữ dung lượng và ghi các mảnh vào bộ đệm. Khi đó, việc mở rộng có thể được xử lý theo chiến lược tăng dung lượng, giúp tổng chi phí thêm dữ liệu gần tuyến tính theo tổng độ dài đầu ra:

\[
T_{\mathrm{build}}=\Theta(L),
\]

với \(L\) là tổng số ký tự hoặc byte của kết quả, theo mô hình sao chép tuyến tính.

Không phải mọi ngôn ngữ đều có cùng ngữ nghĩa nối chuỗi. Một số compiler có thể tối ưu biểu thức nối trong tình huống nhất định; một số runtime dùng biểu diễn hoặc bộ đệm khác. Khi phân tích, hãy dựa trên tài liệu và cách triển khai thực tế.

### Cắt chuỗi và tạo chuỗi con

Một lời gọi lấy chuỗi con có thể:

- Tạo bản sao của các ký tự được chọn, chi phí thường là \(O(k)\) với \(k\) là độ dài kết quả.
- Tạo một view hoặc lát cắt tham chiếu đến vùng dữ liệu gốc, có thể có chi phí khởi tạo \(O(1)\), nhưng làm dữ liệu gốc tiếp tục được giữ trong bộ nhớ.

Hai cách có đặc tính bộ nhớ khác nhau. Một view ngắn có thể giữ lại một vùng dữ liệu gốc rất lớn; một bản sao tốn thời gian và bộ nhớ ngay lúc tạo nhưng có thể cho phép giải phóng chuỗi nguồn.

Do đó, không nên khẳng định mọi thao tác cắt chuỗi đều \(O(1)\) hoặc đều \(O(k)\) nếu chưa biết ngôn ngữ và API cụ thể.

### Chuyển đổi chữ hoa, chữ thường và chuẩn hóa

Chuyển đổi chữ hoa/thường hoặc chuẩn hóa Unicode thường phải kiểm tra từng ký tự hoặc mã điểm. Một số ký tự có thể chuyển thành nhiều ký tự, nên độ dài đầu ra không nhất thiết bằng độ dài đầu vào.

Một mô hình đơn giản có thể biểu diễn chi phí theo độ dài đầu vào \(n\) và đầu ra \(m\), thường là \(O(n+m)\) khi mỗi ký tự được xử lý với lượng công việc bị chặn. Nếu hàm thực hiện tra cứu bảng Unicode, chuẩn hóa tổ hợp hoặc xử lý locale, chi tiết triển khai có thể làm hằng số và chi phí thực tế thay đổi.

## 5. Hàm sắp xếp có thể gọi hàm so sánh nhiều lần

Một lời gọi sort có thể trông như một thao tác duy nhất, nhưng thuật toán sắp xếp bên trong thường thực hiện nhiều phép so sánh và di chuyển phần tử.

Với một thuật toán sắp xếp so sánh hiệu quả, số lần so sánh điển hình có bậc \(O(n\log n)\). Nhưng nếu mỗi phép so sánh được cung cấp bởi một hàm do người dùng viết, tổng chi phí còn phụ thuộc vào chi phí của hàm đó.

Giả sử:

- Sort thực hiện \(C(n)\) lần so sánh.
- Mỗi lần gọi comparator tốn \(K(n)\) thời gian.

Khi đó, phần chi phí so sánh có thể được ước lượng là:

\[
T_{\mathrm{compare}}(n)=C(n)\cdot K(n).
\]

Nếu comparator chỉ so sánh hai số nguyên máy, \(K(n)=O(1)\), và tổng phần so sánh thường là \(O(n\log n)\).

Nếu comparator chuẩn hóa hai chuỗi dài \(L\) mỗi lần rồi mới so sánh, chi phí mỗi lần có thể là \(O(L)\) hoặc hơn tùy thao tác. Tổng chi phí khi đó có thể lên đến \(O(n\log n\cdot L)\), chưa tính chi phí di chuyển phần tử.

Một cách cải thiện là tiền xử lý khóa so sánh một lần cho mỗi phần tử:

~~~text
for each item:
    item.key = normalize(item.name)

sort items by item.key
~~~

Nếu chuẩn hóa mỗi tên dài tối đa \(L\), tiền xử lý tốn \(O(nL)\). Sau đó, mỗi phép so sánh khóa có thể rẻ hơn, làm tổng chi phí gần \(O(nL+n\log n)\) trong mô hình phù hợp.

Cách làm này sử dụng thêm bộ nhớ cho khóa đã tính. Nó là một đánh đổi thời gian/bộ nhớ và đặc biệt hữu ích khi comparator nếu không sẽ lặp lại cùng một phép tính tốn kém nhiều lần.

### Sort có thể khai thác cấu trúc dữ liệu

Một số thuật toán sắp xếp trong thư viện có thể tận dụng các đoạn đã có thứ tự hoặc cấu trúc đầu vào. Vì vậy, chi phí thực tế trên một dãy gần có thứ tự có thể thấp hơn trên dãy ngẫu nhiên hoặc đảo chiều hoàn toàn.

Tuy nhiên, nếu tài liệu API chỉ cam kết một cận cụ thể, ta nên dùng đúng cận đó khi cần bảo đảm. Không nên dựa vào một tối ưu triển khai không được cam kết nếu tính đúng đắn hoặc giới hạn thời gian của hệ thống phụ thuộc vào nó.

## 6. Biểu thức chính quy và các hàm có chi phí phụ thuộc mẫu

Biểu thức chính quy (regular expression) thường được dùng để tìm hoặc xác thực mẫu trong chuỗi. Một số mẫu và cách triển khai có thể xử lý chuỗi gần tuyến tính. Nhưng một số engine dùng cơ chế backtracking có thể thử lại nhiều cách phân tách khác nhau.

Với mẫu có các nhóm lặp lồng nhau hoặc nhiều nhánh mơ hồ, engine có thể tạo ra số trạng thái thử tăng rất nhanh khi chuỗi không khớp. Đây là hiện tượng backtracking thảm họa (catastrophic backtracking), trong đó thời gian có thể tăng theo hàm mũ đối với một họ đầu vào.

Ví dụ minh họa, một mẫu có cấu trúc tương tự:

~~~text
^(a+)+$
~~~

có thể khiến một engine backtracking thử nhiều cách nhóm các ký tự a trước khi nhận ra ký tự cuối không khớp. Chuỗi gồm nhiều ký tự a theo sau bởi một ký tự khác có thể làm thời gian xử lý tăng mạnh khi độ dài chuỗi tăng.

Không nên suy luận rằng mọi engine regex đều có hành vi giống nhau. Một số engine dùng automaton hoặc thuật toán có bảo đảm tuyến tính cho một tập tính năng nhất định; các engine khác hỗ trợ backreference hoặc cấu trúc phức tạp và có thể có đặc tính khác.

Khi dùng regex trên dữ liệu lớn hoặc dữ liệu không đáng tin cậy:

- Kiểm tra loại engine và tài liệu về độ phức tạp.
- Tránh các nhóm lặp lồng nhau hoặc các nhánh mơ hồ không cần thiết.
- Giới hạn độ dài đầu vào nếu phù hợp với đặc tả.
- Dùng timeout hoặc cơ chế giới hạn tài nguyên nếu runtime hỗ trợ.
- Kiểm thử các chuỗi gần khớp nhưng thất bại ở cuối.

Ở đây, một lời gọi match có thể có chi phí phụ thuộc cả độ dài chuỗi lẫn cấu trúc mẫu. Chỉ đếm số lần gọi hàm là không đủ.

## 7. Đọc tệp, phân tích dữ liệu và các thao tác I/O

Các hàm thư viện đọc tệp, ghi tệp, nén, giải nén hoặc phân tích JSON cũng có chi phí phụ thuộc dữ liệu.

Nếu đọc toàn bộ tệp có \(B\) byte vào bộ nhớ, lượng dữ liệu cần truyền ít nhất tỷ lệ với \(B\), nên thời gian xử lý dữ liệu thường có cận tuyến tính theo kích thước tệp trong mô hình đơn giản.

Tuy nhiên, thời gian thực tế còn phụ thuộc:

- Thiết bị lưu trữ và tốc độ truyền dữ liệu.
- Truy cập tuần tự hay ngẫu nhiên.
- Bộ đệm của hệ điều hành và runtime.
- Kích thước khối đọc/ghi.
- Chi phí giải mã ký tự.
- Chi phí phân tích cú pháp và tạo đối tượng.
- Dữ liệu có nằm trong cache hay không.

Một hàm đọc từng byte có thể tạo ra rất nhiều lời gọi và thao tác nhỏ. Đọc theo khối có thể giảm chi phí điều phối và tận dụng bộ đệm hiệu quả hơn. Dù tổng số byte không đổi, cách tổ chức I/O vẫn có thể làm thời gian thực tế khác nhau đáng kể.

### Phân tích JSON

Giả sử một tài liệu JSON có \(B\) byte và chứa \(N\) giá trị hoặc nút. Một bộ phân tích cú pháp thông thường phải đọc dữ liệu đầu vào và tạo cấu trúc kết quả. Vì vậy, thời gian tối thiểu có cận tuyến tính theo \(B\), còn bộ nhớ có thể tỷ lệ với kích thước cấu trúc được tạo ra.

Nếu chương trình chỉ cần một trường nhỏ nhưng gọi hàm parse toàn bộ tài liệu, nó có thể tạo nhiều đối tượng không cần thiết. Một bộ phân tích theo luồng (streaming parser) có thể xử lý lần lượt các phần và giữ bộ nhớ thấp hơn, đổi lại chương trình phải quản lý trạng thái đọc.

Khi so sánh các hàm parse, cần xét cả:

- Có tạo toàn bộ cây đối tượng hay không.
- Có giữ nguyên chuỗi gốc hay sao chép dữ liệu.
- Có giải mã số, ngày tháng hoặc kiểu tùy chỉnh không.
- Có kiểm tra đầy đủ tính hợp lệ của tài liệu không.
- Có hỗ trợ đọc theo luồng không.

## 8. Kết hợp chi phí khi gọi hàm trong vòng lặp

Khi một hàm thư viện được gọi nhiều lần, tổng chi phí là tổng chi phí của từng lần gọi, cộng chi phí điều khiển vòng lặp và các thao tác xung quanh.

Nếu vòng lặp gọi một hàm với kích thước dữ liệu không đổi \(n\), \(m\) lần và mỗi lần tốn \(T_f(n)\), ta có:

\[
T(m,n)=\Theta(m\cdot T_f(n)+m).
\]

Số hạng \(m\) đại diện cho chi phí điều khiển vòng lặp trong mô hình đơn giản. Nếu \(T_f(n)\) đã ít nhất là hằng số, ta thường có thể viết \(T(m,n)=\Theta(mT_f(n))\).

### Ví dụ: gọi contains trong vòng lặp

Giả sử ta có một danh sách \(A\) gồm \(n\) phần tử và một danh sách \(Q\) gồm \(m\) giá trị cần kiểm tra:

~~~text
for each q in Q:
    if A.contains(q):
        report q
~~~

Nếu contains trên danh sách thực hiện tìm kiếm tuyến tính, mỗi lần gọi có chi phí xấu nhất \(O(n)\). Tổng chi phí xấu nhất là:

\[
T(m,n)=O(mn).
\]

Một lời gọi contains không quá đắt trên danh sách nhỏ, nhưng đặt nó bên trong vòng lặp qua \(m\) truy vấn làm tổng chi phí nhân lên.

Nếu chuyển \(A\) thành một tập băm một lần rồi kiểm tra từng truy vấn, mô hình kỳ vọng có dạng:

\[
T(m,n)=O(n+m),
\]

bao gồm \(O(n)\) để xây dựng tập và \(O(1)\) kỳ vọng cho mỗi truy vấn. Cần tính thêm bộ nhớ của tập và lưu ý rằng bảo đảm băm thường là kỳ vọng, không nhất thiết là cận xấu nhất.

Ví dụ này cho thấy tối ưu một hàm bên trong vòng lặp có thể làm giảm tổng chi phí của cả chương trình.

### Ví dụ: tính lại độ dài chuỗi trong vòng lặp

Một lời gọi lấy độ dài chuỗi có thể là \(O(1)\) trong nhiều biểu diễn chuỗi phổ biến, vì độ dài được lưu sẵn. Nhưng nếu một API phải đếm ký tự mỗi lần, lời gọi có thể là \(O(n)\).

~~~text
i = 0
while i < text.length():
    process(text[i])
    i = i + 1
~~~

Nếu length là \(O(1)\), vòng lặp có tổng thời gian tuyến tính. Nếu length phải quét toàn bộ chuỗi mỗi lần và được gọi ở mỗi vòng lặp, chi phí có thể thành \(O(n^2)\).

Một cách viết rõ ràng hơn khi độ dài không đổi là lưu trước:

~~~text
limit = text.length()
i = 0
while i < limit:
    process(text[i])
    i = i + 1
~~~

Việc lưu kết quả chỉ có ích nếu length thực sự tốn kém hoặc biểu diễn chuỗi không lưu sẵn độ dài. Đừng thêm tối ưu dựa trên một giả định chưa kiểm chứng về API.

## 9. Cộng chi phí của các hàm lồng nhau

Một hàm thư viện có thể gọi hàm khác, hoặc chương trình truyền một callback vào hàm thư viện. Khi đó, chi phí callback cũng cần được tính.

Giả sử hàm thư viện duyệt \(n\) phần tử và gọi callback đúng một lần cho mỗi phần tử. Nếu callback có chi phí \(K(n)\), tổng chi phí có dạng:

\[
T(n)=T_{\mathrm{library}}(n)+nK(n).
\]

Nếu callback là thao tác hằng số, phần này là \(O(n)\). Nếu callback tìm kiếm tuyến tính trên một danh sách khác có \(m\) phần tử, phần callback có thể là \(O(nm)\).

### Ví dụ: map với callback tốn kém

~~~text
result = items.map(item => lookupInList(reference, item.key))
~~~

Nếu items có \(n\) phần tử, reference có \(m\) phần tử và lookupInList tìm tuyến tính, tổng thời gian xấu nhất là \(O(nm)\), chưa kể chi phí tạo mảng kết quả.

Có thể tạo một chỉ mục tra cứu trước, chẳng hạn bảng băm, rồi dùng callback tra cứu kỳ vọng \(O(1)\). Khi đó, chi phí kỳ vọng có thể giảm còn \(O(n+m)\), đổi lại cần bộ nhớ bổ sung và chi phí xây dựng chỉ mục.

Một nguyên tắc hữu ích là **phân tích từ ngoài vào trong**:

1. Đếm số lần hàm thư viện gọi callback.
2. Xác định chi phí một lần gọi callback.
3. Nhân số lần gọi với chi phí callback nếu kích thước tương ứng giống nhau.
4. Nếu kích thước thay đổi theo từng phần tử, dùng tổng:
   
\[
T=\sum_{i=1}^{n}K_i.
\]

5. Cộng chi phí duyệt, cấp phát, sao chép và tạo kết quả của hàm thư viện.

## 10. Cùng một API có thể có chi phí khác nhau theo cách cài đặt

Tên hàm và kết quả quan sát được chưa chắc mô tả đầy đủ thuật toán nội bộ. Cùng một API có thể được triển khai khác nhau giữa:

- Ngôn ngữ lập trình.
- Runtime hoặc máy ảo.
- Thư viện chuẩn và thư viện bên thứ ba.
- Phiên bản thư viện.
- Hệ điều hành hoặc kiến trúc phần cứng.
- Kiểu dữ liệu thực tế được truyền vào.

Ví dụ, một API sắp xếp có thể dùng thuật toán khác nhau giữa các runtime. Một thao tác cắt chuỗi có thể sao chép dữ liệu hoặc tạo view. Một bản đồ có thể dùng bảng băm hoặc cây. Một phép nối chuỗi có thể được tối ưu bởi compiler trong một ngữ cảnh nhưng không được tối ưu trong ngữ cảnh khác.

Khi cần một bảo đảm dài hạn, hãy phân biệt:

- **Hợp đồng công khai:** điều tài liệu API cam kết cho người sử dụng.
- **Chi tiết triển khai:** cách phiên bản hiện tại thực hiện công việc.
- **Kết quả đo:** hiệu năng quan sát được trên môi trường cụ thể.

Không nên dựa vào chi tiết triển khai nếu thư viện không cam kết duy trì nó. Khi nâng phiên bản runtime, hãy kiểm tra lại các giả định quan trọng về hiệu năng nếu hệ thống phụ thuộc vào chúng.

## 11. Số học có độ dài tùy ý cũng làm thay đổi chi phí hàm

Trong mô hình RAM đơn giản, cộng hai số nguyên máy thường được xem là một phép toán \(O(1)\). Nhưng nhiều ngôn ngữ hỗ trợ số nguyên có độ dài tùy ý (arbitrary-precision integer).

Nếu số nguyên có \(b\) bit, phép cộng thường cần \(O(b)\) thao tác bit; phép nhân có thể cần nhiều hơn, tùy thuật toán nhân được triển khai. Do đó, một hàm số học không nhất thiết có chi phí hằng số khi độ lớn toán hạng tăng.

Ví dụ, một vòng lặp thực hiện \(n\) phép cộng trên các số nguyên có độ dài tăng dần có thể tốn nhiều hơn \(O(n)\) thao tác bit, dù số lần gọi toán tử cộng đúng là \(n\).

Tương tự, hàm chuyển số lớn sang chuỗi phải xử lý các chữ số đầu ra; hàm phân tích chuỗi số phải đọc và chuyển đổi các ký tự. Chi phí phụ thuộc vào số bit hoặc số chữ số, không chỉ số lần gọi hàm.

Khi phân tích thuật toán số học, hãy nêu rõ đang dùng mô hình số nguyên máy hay mô hình chi phí theo bit.

## 12. Cách xác định chi phí một hàm thư viện trong thực tế

Có thể áp dụng quy trình sau cho một hàm chưa rõ độ phức tạp:

1. **Đọc tài liệu API.** Tìm phần mô tả hiệu năng, tác dụng phụ, điều kiện đầu vào và các giới hạn.
2. **Xác định kiểu dữ liệu thật.** Một phương thức cùng tên có thể được gọi trên mảng, danh sách, tập băm hoặc cấu trúc cây với chi phí khác nhau.
3. **Chọn biến kích thước.** Đó là số phần tử, độ dài chuỗi, số byte, số bit hay số truy vấn?
4. **Tách các công việc bên trong.** Hàm có duyệt, tìm kiếm, sắp xếp, sao chép, cấp phát, gọi callback hay I/O không?
5. **Xác định loại bảo đảm.** Cận xấu nhất, kỳ vọng, trung bình hay khấu hao?
6. **Cộng chi phí ở cấp chương trình.** Tính số lần gọi và vị trí trong vòng lặp, đệ quy hoặc callback.
7. **Kiểm tra bộ nhớ và tác dụng phụ.** Hàm có tạo bản sao, thay đổi dữ liệu gốc hoặc giữ tham chiếu không?
8. **Đo nếu cần.** Dùng dữ liệu đại diện, nhiều kích thước, nhiều lần chạy và ghi rõ runtime, phiên bản, phần cứng.

Khi tài liệu không nêu độ phức tạp, có thể đọc mã nguồn hoặc đo trên môi trường đang dùng. Kết quả đó nên được ghi là hiểu biết về một triển khai cụ thể, không phải cam kết phổ quát của API.

### Đo thực nghiệm theo nhiều kích thước

Để tìm hiểu một hàm có thể tăng theo \(n\), hãy đo tại nhiều kích thước khác nhau, chẳng hạn \(n, 2n, 4n, 8n\). So sánh tỷ lệ thời gian:

- Tỷ lệ gần 2 có thể gợi ý tăng tuyến tính.
- Tỷ lệ gần 4 có thể gợi ý tăng bậc hai.
- Tỷ lệ tăng chậm hơn có thể phù hợp với \(n\log n\) hoặc \(\log n\).

Đây chỉ là dấu hiệu thực nghiệm, không phải chứng minh độ phức tạp. Bộ nhớ đệm, bộ cấp phát, tối ưu của compiler, dữ liệu đầu vào và nhiễu hệ thống có thể làm sai lệch tỷ lệ đo.

Một benchmark tốt cần tránh đo lẫn thời gian khởi động runtime, tạo dữ liệu hoặc ghi log nếu các chi phí đó không thuộc thao tác cần so sánh. Ngược lại, nếu ứng dụng thực tế phải trả các chi phí này, chúng cần được tính trong đánh giá tổng thể.

## 13. Những lỗi thường gặp

- **Coi một lời gọi hàm là \(O(1)\) theo cú pháp.** Hàm có thể duyệt hoặc sao chép toàn bộ dữ liệu.
- **Không xác định kiểu dữ liệu nhận lời gọi.** contains trên danh sách và contains trên tập băm có thể có chi phí khác nhau.
- **Bỏ qua chi phí callback.** Một hàm map hoặc sort có thể gọi hàm do người dùng cung cấp rất nhiều lần.
- **Bỏ qua số lần gọi.** Một thao tác tuyến tính đặt trong vòng lặp tuyến tính có thể tạo tổng chi phí bậc hai.
- **Bỏ qua tiền xử lý.** Cấu trúc tra cứu nhanh có thể cần thời gian và bộ nhớ để xây dựng.
- **Nhầm kỳ vọng với bảo đảm xấu nhất.** Tra cứu bảng băm thường nhanh trong kỳ vọng nhưng không mặc nhiên có cận xấu nhất hằng số.
- **Giả định mọi runtime triển khai giống nhau.** Chi tiết triển khai có thể thay đổi theo ngôn ngữ và phiên bản.
- **Đo một kích thước rồi suy ra quy luật.** Benchmark hữu hạn không thay thế được phân tích hoặc cam kết API.
- **Bỏ qua sao chép dữ liệu và I/O.** Các thao tác này có thể chi phối thời gian và bộ nhớ dù số phép toán CPU nhỏ.

## 14. Tự kiểm tra

### Câu 1

Một chương trình gọi contains trên danh sách \(n\) phần tử bên trong vòng lặp chạy \(m\) lần. Nếu mỗi lần contains có chi phí xấu nhất \(O(n)\), tổng chi phí là bao nhiêu?

**Đáp án:** \(O(mn)\), vì có \(m\) lần gọi và mỗi lần có thể duyệt tối đa \(n\) phần tử.

### Câu 2

Vì sao không thể nói mọi lần thêm phần tử vào mảng động đều có chi phí xấu nhất \(O(1)\)?

**Đáp án:** Khi mảng hết dung lượng dự trữ, nó có thể phải cấp phát vùng mới và sao chép các phần tử cũ, khiến một lần thêm tốn \(O(n)\). Tuy nhiên, với chiến lược tăng dung lượng theo hệ số cố định, chi phí khấu hao trên mỗi lần thêm thường là \(O(1)\).

### Câu 3

Một hàm sort thực hiện \(O(n\log n)\) lần so sánh. Comparator của người dùng lại chuẩn hóa chuỗi dài \(L\) trong mỗi lần gọi. Phần chi phí so sánh có thể là bao nhiêu?

**Đáp án:** Nếu một lần chuẩn hóa tốn \(O(L)\), tổng phần chi phí comparator có thể là \(O(n\log n\cdot L)\). Tiền xử lý khóa một lần cho mỗi phần tử có thể giảm công việc lặp lại.

### Câu 4

Vì sao nối chuỗi liên tiếp trong vòng lặp có thể tạo chi phí bậc hai?

**Đáp án:** Nếu mỗi lần nối tạo chuỗi mới và sao chép toàn bộ kết quả cũ, các ký tự đã tạo bị sao chép lại nhiều lần. Với \(m\) mảnh có độ dài cố định, tổng lượng sao chép có thể tỷ lệ với \(1+2+\cdots+m=\Theta(m^2)\).

### Câu 5

Tài liệu API không nêu độ phức tạp của một phương thức. Bạn đo thấy nó chạy gần hằng số trên phiên bản hiện tại. Có thể coi \(O(1)\) là cam kết của API không?

**Đáp án:** Không. Kết quả đo chỉ mô tả triển khai, dữ liệu và môi trường đã thử. Cần tài liệu cam kết, mã nguồn triển khai hoặc phân tích bổ sung; khi báo cáo phải nêu rõ phạm vi phiên bản.

## Kết luận

Chi phí của một hàm thư viện phụ thuộc vào công việc bên trong, kích thước và cấu trúc dữ liệu, số lần gọi, callback, cách cấp phát và sao chép, cũng như cách runtime triển khai API. Muốn phân tích đúng, cần đọc hợp đồng của hàm, chọn biến kích thước phù hợp, xác định loại bảo đảm và cộng chi phí ở cấp chương trình. Một lời gọi ngắn không đồng nghĩa với thao tác rẻ; chỉ khi hiểu dữ liệu mà hàm xử lý và cách nó được triển khai, ta mới có thể đánh giá chính xác thời gian, bộ nhớ và I/O của giải pháp.
