# Thuật toán, cách cài đặt và chương trình chạy trên máy thực

Khi giải một bài toán bằng máy tính, ta thường nói rằng mình “viết một thuật toán” hoặc “chạy một chương trình”. Hai việc này có liên quan chặt chẽ nhưng không đồng nhất. **Thuật toán** mô tả một phương pháp hữu hạn, rõ ràng để biến đầu vào thành kết quả. **Cách cài đặt** chuyển phương pháp đó thành các cấu trúc dữ liệu, câu lệnh và thao tác cụ thể trong một ngôn ngữ lập trình. **Chương trình chạy trên máy thực** là kết quả của việc hệ thống phần mềm và phần cứng thực thi bản cài đặt ấy với dữ liệu, tài nguyên và môi trường cụ thể.

Phân tích thuật toán nghiên cứu tính đúng đắn và lượng tài nguyên cần thiết khi kích thước đầu vào thay đổi. Phân tích chương trình thực thi còn phải xét cách dữ liệu được biểu diễn, chi phí của thao tác trên máy, bộ nhớ, hệ điều hành, trình biên dịch hoặc trình thông dịch và đặc điểm phần cứng. Phân biệt các lớp này giúp ta chọn được phương pháp đúng, cài đặt được phương pháp đó và đánh giá hiệu năng có cơ sở.

## 1. Ba lớp cần phân biệt

### 1.1. Thuật toán: phương pháp giải bài toán

Một thuật toán xác định một chuỗi bước để giải một lớp bài toán. Mô tả thuật toán cần làm rõ:

- **Đầu vào:** dữ liệu nào được cung cấp và các điều kiện hợp lệ của dữ liệu.
- **Đầu ra:** kết quả cần tạo ra, bao gồm cả cách xử lý trường hợp không có lời giải.
- **Các bước xử lý:** mỗi bước phải đủ rõ để có thể thực hiện mà không cần đoán ý.
- **Tính dừng:** thuật toán phải kết thúc sau hữu hạn bước với mọi đầu vào thuộc miền đã cam kết.
- **Tính đúng đắn:** khi kết thúc, kết quả phải thỏa mãn đặc tả bài toán.

Ví dụ, bài toán tìm một giá trị `x` trong dãy `A` có thể được giải bằng tìm kiếm tuyến tính: lần lượt kiểm tra từng phần tử cho đến khi tìm thấy `x` hoặc hết dãy. Phương pháp này không yêu cầu dãy được sắp xếp.

Một thuật toán thường được mô tả bằng ngôn ngữ tự nhiên có cấu trúc, lưu đồ, mã giả hoặc ký hiệu toán học. Mô tả không nhất thiết gắn với cú pháp của một ngôn ngữ lập trình cụ thể.

### 1.2. Cách cài đặt: hiện thực hóa thuật toán

Cài đặt là quyết định cách biểu diễn và tổ chức các bước của thuật toán trong một môi trường lập trình. Người viết chương trình phải lựa chọn:

- Kiểu dữ liệu cho đầu vào, đầu ra và biến trung gian.
- Cấu trúc dữ liệu để lưu trữ và truy cập thông tin.
- Cách điều khiển luồng bằng vòng lặp, lời gọi hàm, đệ quy hoặc cấu trúc điều kiện.
- Cách quản lý bộ nhớ, xử lý lỗi và các trường hợp biên.
- Thư viện, giao diện vào ra và những thành phần có sẵn của nền tảng.

Một thuật toán có thể có nhiều cách cài đặt. Chẳng hạn, danh sách các phần tử có thể được lưu trong mảng liên tục hoặc danh sách liên kết. Cả hai đều có thể hỗ trợ việc duyệt tuần tự, nhưng chi phí truy cập phần tử theo chỉ số, cấp phát bộ nhớ và sử dụng bộ nhớ đệm của bộ xử lý có thể khác nhau.

Ngược lại, cùng một đoạn mã có thể được trình biên dịch hoặc môi trường chạy chuyển thành các chỉ thị máy khác nhau tùy phiên bản công cụ, tùy chọn tối ưu hóa và kiến trúc đích. Vì vậy, mã nguồn chỉ là một phần của câu chuyện hiệu năng.

### 1.3. Chương trình chạy: hành vi trong một môi trường cụ thể

Khi chương trình được thực thi, các lệnh được xử lý cùng với dữ liệu thực tế trên một hệ thống cụ thể. Thời gian hoàn thành và lượng bộ nhớ sử dụng có thể phụ thuộc vào:

- Bộ xử lý, số lõi, xung nhịp và tập lệnh được hỗ trợ.
- Dung lượng và tốc độ của các cấp bộ nhớ đệm, RAM và thiết bị lưu trữ.
- Hệ điều hành, bộ lập lịch, tải của các tiến trình khác và chính sách cấp phát tài nguyên.
- Trình biên dịch, trình thông dịch, máy ảo, thư viện và cấu hình chạy.
- Phân bố dữ liệu đầu vào, trạng thái ban đầu và những thao tác vào ra cần thực hiện.

Do đó, cần phân biệt câu hỏi “thuật toán có bao nhiêu bước theo kích thước đầu vào?” với câu hỏi “chương trình này mất bao nhiêu giây trên máy đang thử?”. Câu hỏi thứ nhất thường được trả lời bằng mô hình phân tích; câu hỏi thứ hai cần đo hoặc ước lượng trên một môi trường xác định.

## 2. Từ bài toán đến chương trình thực thi

Quá trình giải quyết một bài toán thường đi qua các bước sau:

1. **Đặc tả bài toán:** xác định đầu vào, đầu ra, giới hạn dữ liệu và điều kiện hợp lệ.
2. **Thiết kế thuật toán:** chọn phương pháp giải và lập luận về tính đúng đắn.
3. **Phân tích:** ước lượng số phép toán, bộ nhớ và những tài nguyên quan trọng theo kích thước đầu vào.
4. **Thiết kế cài đặt:** chọn kiểu dữ liệu, cấu trúc dữ liệu, thư viện và cách tổ chức chương trình.
5. **Biên dịch hoặc chuẩn bị thực thi:** chuyển mã nguồn thành dạng mà môi trường chạy có thể thực hiện; với ngôn ngữ thông dịch hoặc máy ảo, các bước cụ thể có thể khác nhau.
6. **Thực thi và kiểm thử:** chạy chương trình trên dữ liệu đại diện, dữ liệu biên và dữ liệu lớn.
7. **Đo lường và cải tiến:** xác định điểm tốn tài nguyên, thay đổi có mục tiêu rồi đo lại.

```text
Bài toán và đặc tả
        |
        v
Thiết kế thuật toán ----> Lập luận tính đúng đắn
        |
        v
Phân tích thời gian và bộ nhớ
        |
        v
Cài đặt bằng ngôn ngữ lập trình
        |
        v
Biên dịch / thông dịch / môi trường chạy
        |
        v
CPU, bộ nhớ, hệ điều hành và thiết bị I/O
        |
        v
Kết quả thực thi và số liệu đo
        |
        +----> Phân tích, điều chỉnh và đo lại
```

Các bước này có thể lặp lại. Kết quả đo có thể cho thấy một giả định về chi phí chưa phù hợp, một cấu trúc dữ liệu chưa thích hợp hoặc một phần của đặc tả chưa được xử lý. Khi đó cần quay lại bước thiết kế hoặc cài đặt, đồng thời giữ nguyên yêu cầu về tính đúng đắn.

## 3. Đặc tả và tính đúng đắn của thuật toán

Phân tích hiệu năng chỉ có ý nghĩa khi chương trình giải đúng bài toán. Trước khi đếm phép toán, cần xác định chính xác điều gì được xem là kết quả hợp lệ.

### 3.1. Đầu vào, đầu ra và tiền điều kiện

Đặc tả có thể được mô tả bằng tiền điều kiện và hậu điều kiện:

- **Tiền điều kiện** nêu những điều phải đúng trước khi thuật toán bắt đầu, ví dụ mảng đã được sắp xếp tăng dần.
- **Hậu điều kiện** nêu điều phải đúng khi thuật toán kết thúc, ví dụ nếu giá trị cần tìm có trong mảng thì trả về một vị trí chứa giá trị đó; nếu không có thì trả về một giá trị báo không tìm thấy.

Một thuật toán có thể đúng với một miền đầu vào nhưng sai nếu sử dụng ngoài miền đó. Tìm kiếm nhị phân là ví dụ điển hình: giả định dãy đã sắp xếp là một phần của tiền điều kiện. Nếu bỏ qua giả định này, chương trình có thể trả kết quả sai dù từng phép so sánh và cập nhật chỉ số đều đúng cú pháp.

### 3.2. Bất biến vòng lặp

Bất biến vòng lặp là một mệnh đề luôn đúng tại những thời điểm xác định trong mỗi lần lặp. Để dùng bất biến chứng minh tính đúng đắn, ta thường chứng minh ba điều:

1. **Khởi tạo:** bất biến đúng trước lần lặp đầu tiên.
2. **Duy trì:** nếu bất biến đúng trước một lần lặp và lần lặp thực hiện, nó vẫn đúng sau lần lặp đó.
3. **Kết thúc:** khi vòng lặp dừng, kết hợp bất biến với điều kiện dừng sẽ suy ra hậu điều kiện.

Ví dụ, trong tìm kiếm tuyến tính trên đoạn chỉ số từ `0` đến `n - 1`, sau khi đã kiểm tra `i` phần tử đầu tiên mà chưa tìm thấy `x`, bất biến là: “không phần tử nào trong đoạn từ `0` đến `i - 1` bằng `x`”. Khi hết mảng, bất biến cho phép kết luận rằng `x` không xuất hiện trong dãy.

### 3.3. Tính dừng

Chứng minh tính đúng đắn còn phải chứng minh thuật toán kết thúc. Với vòng lặp, có thể tìm một đại lượng nguyên không âm, gọi là hàm biến thiên, sao cho nó giảm nghiêm ngặt sau mỗi lần lặp và không thể giảm mãi. Ví dụ, trong thuật toán giảm `n` về 0, giá trị hiện tại của `n` có thể là đại lượng biến thiên nếu mỗi bước làm nó giảm ít nhất 1.

Đối với đệ quy, cần chỉ ra trường hợp cơ sở và chứng minh mỗi lời gọi tiến gần hơn đến trường hợp cơ sở. Nếu kích thước bài toán không giảm hoặc điều kiện dừng không thể đạt tới, chương trình có thể gọi đệ quy vô hạn hoặc tràn ngăn xếp.

## 4. Cùng một thuật toán, nhiều cách cài đặt

Một lựa chọn cài đặt có thể thay đổi hằng số thời gian, lượng bộ nhớ, độ an toàn và khả năng tận dụng phần cứng. Cần đánh giá lựa chọn đó trong bối cảnh dữ liệu và thao tác thực tế.

### 4.1. Mảng và danh sách liên kết

Mảng lưu các phần tử liên tiếp trong một vùng nhớ theo mô hình thông thường. Truy cập phần tử theo chỉ số có thể thực hiện trong thời gian hằng số. Danh sách liên kết lưu các nút riêng biệt, mỗi nút chứa dữ liệu và liên kết đến nút tiếp theo hoặc nút lân cận.

| Tiêu chí | Mảng | Danh sách liên kết đơn |
|---|---|---|
| Truy cập phần tử thứ `i` | \(O(1)\) theo chỉ số | \(O(n)\) nếu phải đi từ đầu danh sách |
| Duyệt tuần tự | Tuần tự qua vùng nhớ liên tục | Theo các liên kết giữa nút |
| Chèn đầu danh sách | Có thể cần dịch chuyển phần tử | \(O(1)\) nếu đã có con trỏ đầu |
| Bộ nhớ phụ cho cấu trúc | Thường nhỏ trên mỗi phần tử | Cần lưu thêm liên kết và thông tin nút |
| Tính cục bộ bộ nhớ | Thường tốt khi duyệt liên tục | Có thể kém hơn do nút phân tán |

Các mức độ phức tạp trong bảng mô tả số thao tác theo kích thước dữ liệu, không phản ánh đầy đủ độ trễ truy cập bộ nhớ. Trong thực tế, một vòng duyệt mảng tuần tự thường tận dụng bộ nhớ đệm tốt hơn một vòng duyệt danh sách liên kết có cùng số nút, nhưng kết quả cụ thể còn phụ thuộc cách cấp phát và nền tảng.

### 4.2. Cấu trúc dữ liệu ảnh hưởng đến chi phí thuật toán

Giả sử cần kiểm tra một giá trị có nằm trong tập dữ liệu hay không:

- Với mảng chưa sắp xếp, tìm kiếm tuyến tính cần tối đa \(n\) phép kiểm tra.
- Với mảng đã sắp xếp, tìm kiếm nhị phân cần \(O(\log n)\) lần so sánh, nhưng việc duy trì mảng có thứ tự khi cập nhật có thể tốn chi phí.
- Với bảng băm, tra cứu thường có thời gian kỳ vọng \(O(1)\) trong điều kiện hàm băm và cách xử lý va chạm phù hợp; trường hợp xấu vẫn có thể tăng lên \(O(n)\).

Không thể chỉ nhìn vào tốc độ của một thao tác riêng lẻ. Cần tính cả chi phí xây dựng cấu trúc, cập nhật, lưu trữ, và số lần mỗi thao tác được gọi trong toàn bộ chương trình.

## 5. Mô hình chi phí khi phân tích

Máy tính thực hiện nhiều loại thao tác, nhưng phân tích thuật toán cần một mô hình đủ đơn giản để suy luận và so sánh.

### 5.1. Mô hình RAM đơn giản

Mô hình RAM (Random Access Machine) thường giả định rằng các phép toán cơ bản trên một từ máy và truy cập một ô nhớ có chi phí hằng số. Từ giả định đó, ta đếm số thao tác cơ bản theo kích thước đầu vào.

Ví dụ, với mảng có `n` số nguyên, vòng lặp sau thực hiện một phép cộng cho mỗi phần tử:

```text
sum = 0
for i = 0 to n - 1:
    sum = sum + A[i]
return sum
```

Có `n` lần đọc phần tử và `n` lần cập nhật tổng. Nếu mỗi thao tác được xem là chi phí hằng số, thời gian chạy có dạng \(T(n)=c_1n+c_2\), với các hằng số phụ thuộc mô hình và cách đếm. Vì vậy \(T(n)=\Theta(n)\).

Mô hình này hữu ích để so sánh xu hướng tăng trưởng, nhưng giả định chi phí hằng số không đúng cho mọi thao tác trên máy thật. Phép nhân số nguyên có độ dài cố định thường được xem là hằng số trong mô hình từ máy; phép toán trên số nguyên có số bit tùy ý có thể tốn nhiều thời gian hơn khi số bit tăng. Truy cập RAM, truy cập bộ nhớ đệm và truy cập ổ lưu trữ cũng có độ trễ khác nhau.

### 5.2. Kích thước đầu vào cần được định nghĩa

Không phải bài toán nào cũng có một tham số `n` duy nhất. Cần chọn biến đo kích thước phù hợp với cấu trúc dữ liệu:

| Loại bài toán | Các tham số kích thước thường dùng |
|---|---|
| Mảng hoặc chuỗi | Số phần tử hoặc số ký tự `n` |
| Ma trận | Số hàng `r`, số cột `c`, hoặc tổng `r × c` |
| Đồ thị | Số đỉnh `V` và số cạnh `E` |
| Số nguyên lớn | Số bit biểu diễn `b` |
| Cơ sở dữ liệu | Số bản ghi, số trường, kích thước dữ liệu và chỉ mục |

Ví dụ, thuật toán duyệt danh sách kề của đồ thị thường có chi phí \(O(V+E)\), vì cần xử lý các đỉnh và các cạnh. Chỉ dùng `V` có thể che khuất trường hợp đồ thị có số cạnh rất lớn so với số đỉnh.

### 5.3. Thời gian và bộ nhớ

Độ phức tạp thời gian mô tả số thao tác hoặc chi phí tính toán theo kích thước đầu vào. Độ phức tạp không gian mô tả lượng bộ nhớ cần dùng theo kích thước đầu vào.

Khi nói về bộ nhớ, cần phân biệt:

- **Bộ nhớ đầu vào:** vùng lưu dữ liệu được cung cấp cho thuật toán.
- **Bộ nhớ phụ:** vùng nhớ thêm được thuật toán sử dụng để xử lý, như mảng tạm, bảng đánh dấu hoặc cấu trúc chỉ mục.
- **Bộ nhớ ngăn xếp:** vùng lưu trạng thái lời gọi hàm, biến cục bộ và thông tin quay lui; đệ quy sâu có thể làm tăng phần này.
- **Bộ nhớ tổng của tiến trình:** còn có mã chương trình, thư viện, vùng heap, ngăn xếp, bộ đệm và dữ liệu do môi trường chạy quản lý.

Trong nhiều bài phân tích, “độ phức tạp không gian phụ” không tính vùng nhớ chứa đầu vào. Khi báo cáo, cần nói rõ quy ước đang sử dụng. Chẳng hạn, thuật toán sắp xếp tại chỗ có thể dùng \(O(1)\) bộ nhớ phụ trong khi vẫn cần \(O(n)\) bộ nhớ để lưu mảng đầu vào.

## 6. Từ mô hình đến độ phức tạp tiệm cận

Sau khi chọn mô hình chi phí và xác định kích thước đầu vào, ta xây dựng hàm mô tả lượng tài nguyên cần thiết. Ký pháp tiệm cận giúp tập trung vào xu hướng khi đầu vào lớn.

- \(O(g(n))\) là cận trên tiệm cận: từ một kích thước đủ lớn, hàm chi phí không tăng nhanh hơn một bội hằng số của \(g(n)\).
- \(\Omega(g(n))\) là cận dưới tiệm cận: hàm chi phí ít nhất ở mức một bội hằng số của \(g(n)\) khi đầu vào đủ lớn.
- \(\Theta(g(n))\) là cận chặt: hàm vừa có cận trên vừa có cận dưới cùng bậc \(g(n)\).

Ví dụ, tìm kiếm tuyến tính trong mảng chưa sắp xếp có thời gian tốt nhất \(\Theta(1)\) nếu phần tử cần tìm ở vị trí đầu tiên; thời gian xấu nhất \(\Theta(n)\) nếu phần tử ở cuối hoặc không xuất hiện. Khi xét trung bình, cần nêu giả định về xác suất vị trí xuất hiện và phân bố đầu vào.

Ký pháp tiệm cận loại bỏ các hệ số và số hạng bậc thấp để biểu diễn xu hướng tăng trưởng. Nếu \(T(n)=4n^2+3n+8\), thì \(T(n)=\Theta(n^2)\). Điều đó không có nghĩa các hệ số bị xóa khỏi thời gian thực thi; chúng chỉ không quyết định bậc tăng trưởng khi `n` đủ lớn.

## 7. Vì sao thời gian chạy trên máy thật có thể khác mô hình

Mô hình đơn giản giúp so sánh thuật toán, còn chương trình thực tế chịu ảnh hưởng của nhiều tầng hệ thống.

### 7.1. Bộ xử lý và mức độ song song

CPU thực hiện lệnh, xử lý nhánh và có thể thực hiện nhiều công việc đồng thời ở các lõi hoặc đơn vị thực thi khác nhau. Trình biên dịch có thể tối ưu mã, nhưng khả năng tối ưu phụ thuộc cấu trúc chương trình và ngữ nghĩa của ngôn ngữ. Hai chương trình có cùng số phép toán tiệm cận vẫn có thể có thời gian khác nhau do số lệnh máy, khả năng vector hóa, dự đoán nhánh và mức độ song song.

Không thể mặc định rằng tăng số lõi sẽ làm chương trình nhanh lên theo cùng tỷ lệ. Công việc phải có phần có thể thực hiện đồng thời, chi phí chia việc và đồng bộ phải được tính đến; phần tuần tự vẫn giới hạn mức tăng tốc.

### 7.2. Phân cấp bộ nhớ

CPU thường truy cập dữ liệu qua nhiều cấp: thanh ghi, bộ nhớ đệm, RAM và thiết bị lưu trữ. Các cấp này có dung lượng và độ trễ khác nhau. Khi dữ liệu được truy cập theo vùng liên tục và lặp lại, bộ nhớ đệm có thể giữ các dữ liệu gần nhau để giảm thời gian chờ. Khi truy cập ngẫu nhiên trên vùng dữ liệu lớn, chương trình có thể thường xuyên phải lấy dữ liệu từ cấp bộ nhớ chậm hơn.

Vì thế, hai cách cài đặt có cùng độ phức tạp \(\Theta(n)\) có thể khác nhau rõ rệt về thời gian. Ví dụ, duyệt ma trận theo thứ tự hàng trong một cách lưu trữ theo hàng thường tận dụng tính liên tục bộ nhớ tốt hơn duyệt theo cột. Cả hai vẫn có thể thực hiện `r × c` lần truy cập phần tử, nhưng chi phí thực tế của truy cập không nhất thiết giống nhau.

### 7.3. Hệ điều hành và vào ra

Chương trình có thể phải chờ đọc tệp, nhận dữ liệu từ mạng, ghi kết quả hoặc chờ tài nguyên hệ thống. Trong những trường hợp này, thời gian tổng không chỉ là thời gian CPU tính toán. Việc đọc từng byte hoặc từng bản ghi với nhiều lần gọi hệ thống có thể tốn hơn đọc theo khối lớn, dù lượng dữ liệu tổng cộng như nhau.

Khi phân tích ứng dụng có nhiều thao tác vào ra, cần xác định tài nguyên chính là CPU, RAM, dung lượng lưu trữ hay băng thông. Một thuật toán tối ưu số phép toán CPU có thể không cải thiện đáng kể nếu chương trình đang bị giới hạn bởi tốc độ đọc dữ liệu.

### 7.4. Biểu diễn số và giới hạn máy

Một số nguyên có độ dài cố định chỉ biểu diễn được một miền giá trị. Nếu phép tính vượt miền này, ngôn ngữ có thể quy định tràn số, báo lỗi hoặc cho hành vi phụ thuộc kiểu và nền tảng. Số thực dấu phẩy động có độ chính xác hữu hạn và có thể phát sinh sai số làm tròn.

Khi thiết kế thuật toán, cần kiểm tra giới hạn giá trị trung gian, kiểu dữ liệu và cách biểu diễn. Ví dụ, tích hai số nguyên có thể vượt miền của kiểu ban đầu dù từng số riêng lẻ vẫn hợp lệ. Tính đúng đắn toán học của công thức không tự động đảm bảo kết quả cài đặt trên máy là chính xác.

## 8. Ví dụ: tìm kiếm tuyến tính từ đặc tả đến đo lường

Xét bài toán tìm vị trí đầu tiên của giá trị `x` trong mảng `A` có `n` phần tử. Nếu không có phần tử phù hợp, trả về `-1`.

### 8.1. Đặc tả và thuật toán

- Đầu vào: mảng `A` và giá trị `x`.
- Đầu ra: chỉ số nhỏ nhất `i` sao cho `A[i] = x`, hoặc `-1` nếu không có chỉ số như vậy.
- Tiền điều kiện: `A` là một mảng có thể duyệt từ chỉ số `0` đến `n - 1`.

Mã giả:

```text
LINEAR-SEARCH(A, x):
    for i = 0 to length(A) - 1:
        if A[i] == x:
            return i
    return -1
```

### 8.2. Lập luận đúng đắn

Ở đầu mỗi lần lặp tại chỉ số `i`, mọi vị trí nhỏ hơn `i` đã được kiểm tra và không chứa `x`. Nếu `A[i] = x`, trả về `i` là đúng và là vị trí đầu tiên chứa `x`. Nếu vòng lặp kết thúc, mọi phần tử đều đã được kiểm tra và không có phần tử nào bằng `x`, nên trả về `-1` là đúng.

Vòng lặp tăng `i` thêm 1 sau mỗi lần kiểm tra và bị giới hạn bởi `n`, vì vậy nó kết thúc sau hữu hạn lần lặp.

### 8.3. Phân tích tài nguyên

Trong trường hợp tốt nhất, phần tử đầu tiên bằng `x`, chỉ cần một lần so sánh: \(T(n)=\Theta(1)\). Trong trường hợp xấu nhất, thuật toán kiểm tra đủ `n` phần tử: \(T(n)=\Theta(n)\). Nếu không tạo cấu trúc dữ liệu phụ có kích thước phụ thuộc `n`, bộ nhớ phụ là \(\Theta(1)\).

### 8.4. Tác động của môi trường chạy

Nếu mảng nằm liên tục trong RAM và được duyệt tuần tự, bộ xử lý thường có thể tận dụng việc nạp trước và bộ nhớ đệm. Nếu dữ liệu được đọc từ tệp, chi phí đọc tệp có thể chiếm phần lớn thời gian. Nếu phần tử xuất hiện rất gần đầu mảng trong hầu hết lần chạy, thời gian trung bình quan sát được có thể thấp hơn nhiều so với trường hợp mọi lần chạy đều phải duyệt gần hết mảng.

Do đó, khi đo cần ghi lại kích thước mảng, vị trí hoặc tỷ lệ xuất hiện của giá trị cần tìm, cách tạo dữ liệu và nguồn lưu trữ. Chỉ báo cáo một con số thời gian mà không mô tả đầu vào sẽ khó giải thích hoặc tái lập.

## 9. Đo hiệu năng chương trình một cách có ý nghĩa

Đo thực nghiệm bổ sung thông tin cho phân tích lý thuyết. Kết quả đo chỉ có thể so sánh khi phương pháp và môi trường được kiểm soát đủ tốt.

### 9.1. Xây dựng phép đo

1. **Xác định đại lượng cần đo:** thời gian CPU, thời gian thực (wall-clock), bộ nhớ đỉnh, số lần đọc ghi hoặc thông lượng.
2. **Chọn dữ liệu đại diện:** bao gồm nhiều kích thước, trường hợp thường gặp và trường hợp biên.
3. **Cố định môi trường:** ghi lại phần cứng, hệ điều hành, phiên bản trình biên dịch hoặc môi trường chạy và tùy chọn quan trọng.
4. **Tách phần chuẩn bị khỏi phần đo:** nếu mục tiêu là đo thuật toán, tránh tính cả thời gian tạo dữ liệu hoặc khởi động không liên quan; nếu mục tiêu là đo toàn bộ ứng dụng, phải nói rõ các phần được tính vào.
5. **Chạy lặp lại:** dùng nhiều lần đo, kiểm tra giá trị bất thường và báo cáo thống kê phù hợp như trung vị hoặc phân vị.
6. **Tăng kích thước đầu vào:** quan sát xu hướng thay đổi thay vì kết luận từ một kích thước duy nhất.

### 9.2. Những yếu tố gây nhiễu

Kết quả có thể thay đổi do tiến trình nền, nhiệt độ và tần số CPU, trạng thái bộ nhớ đệm, trình biên dịch tối ưu hóa, bộ thu gom rác, cấp phát bộ nhớ, dữ liệu đầu vào và tải hệ thống. Một phép đo quá ngắn dễ bị chi phối bởi chi phí khởi động và độ phân giải của đồng hồ.

Để so sánh công bằng, các cách cài đặt phải giải cùng một đặc tả và nhận cùng dữ liệu. Cần kiểm tra kết quả đầu ra để bảo đảm phiên bản nhanh hơn không phải vì đã bỏ qua một phần công việc. Khi báo cáo, hãy nêu cách đo và điều kiện thử nghiệm đủ để người khác hiểu kết quả.

### 9.3. Kết hợp phân tích và thực nghiệm

Phân tích tiệm cận dự đoán xu hướng khi đầu vào lớn và giúp đánh giá khả năng mở rộng. Đo thực nghiệm cho biết hiệu năng trên một môi trường và tập dữ liệu cụ thể. Hai cách tiếp cận bổ sung cho nhau:

- Nếu phân tích cho thấy \(\Theta(n^2)\) nhưng phép đo trên dữ liệu nhỏ vẫn nhanh, có thể do hằng số thấp hoặc kích thước chưa đủ lớn.
- Nếu thuật toán có bậc tốt hơn nhưng chạy chậm trên dữ liệu hiện tại, nguyên nhân có thể là chi phí khởi tạo cấu trúc, truy cập bộ nhớ hoặc hằng số lớn.
- Nếu thời gian tăng nhanh hơn dự kiến, cần kiểm tra lại mô hình đầu vào, thao tác lồng nhau, cấp phát, vào ra và các trường hợp dữ liệu.

Không nên thay thế phân tích bằng một bảng thời gian chạy, cũng không nên dùng ký pháp tiệm cận để khẳng định chính xác số mili giây trên một máy cụ thể.

## 10. Những sai lầm thường gặp

- **Đồng nhất thuật toán với mã nguồn:** thuật toán là phương pháp; mã nguồn là một cách biểu diễn và cài đặt phương pháp đó.
- **Cho rằng mã ngắn luôn chạy nhanh:** số dòng mã không phản ánh trực tiếp số phép toán hoặc chi phí thực thi.
- **Chỉ xét trường hợp tốt nhất:** ứng dụng có thể thường xuyên gặp trường hợp trung bình hoặc xấu; cần chọn trường hợp phù hợp với yêu cầu.
- **Bỏ qua cấu trúc dữ liệu:** cùng một ý tưởng nhưng cấu trúc lưu trữ khác nhau có thể làm thay đổi độ phức tạp của thao tác quan trọng.
- **Coi mọi truy cập bộ nhớ đều như nhau:** mô hình đơn giản hữu ích cho phân tích, nhưng bộ nhớ đệm và thiết bị lưu trữ tạo ra khác biệt thực tế.
- **Chỉ đo một lần:** một kết quả đơn lẻ có thể bị nhiễu và không đại diện cho xu hướng.
- **So sánh các chương trình không tương đương:** hai phiên bản phải giải cùng bài toán, xử lý cùng trường hợp và tạo kết quả có cùng ý nghĩa.
- **Bỏ qua giới hạn biểu diễn:** tràn số, sai số dấu phẩy động hoặc thiếu bộ nhớ có thể khiến một cài đặt sai dù thuật toán trừu tượng đúng.

## 11. Quy trình đánh giá một giải pháp

Khi đánh giá một giải pháp thuật toán, có thể dùng danh sách kiểm tra sau:

| Câu hỏi | Điều cần xác nhận |
|---|---|
| Bài toán được mô tả rõ chưa? | Đầu vào, đầu ra, miền hợp lệ và trường hợp biên |
| Thuật toán có đúng không? | Lập luận tính đúng đắn và tính dừng |
| Kích thước đầu vào là gì? | Tham số phù hợp với mảng, đồ thị, chuỗi hoặc số lớn |
| Mô hình chi phí nào được dùng? | Phép toán cơ bản, từ máy, bộ nhớ hoặc I/O |
| Thời gian tăng thế nào? | Trường hợp tốt, xấu hoặc trung bình với giả định rõ ràng |
| Bộ nhớ cần bao nhiêu? | Bộ nhớ phụ, ngăn xếp và cấu trúc dữ liệu |
| Cài đặt có giữ đúng thuật toán không? | Kiểu dữ liệu, cấu trúc lưu trữ và xử lý trường hợp biên |
| Đo trên máy ra sao? | Môi trường, dữ liệu, số lần chạy và đại lượng đo |
| Kết quả có thể tái lập không? | Mô tả cấu hình và phương pháp đủ rõ |

Quy trình này gắn kết tính đúng đắn, phân tích tiệm cận, cài đặt và đo lường. Một giải pháp tốt phải đáp ứng đặc tả trước, sau đó mới được đánh giá về tài nguyên và hiệu năng trong môi trường sử dụng.

## 12. Tự kiểm tra

1. Hãy giải thích sự khác nhau giữa thuật toán, cách cài đặt và chương trình đang chạy trên máy.
2. Vì sao điều kiện “mảng đã được sắp xếp” phải được nêu trong đặc tả khi dùng tìm kiếm nhị phân?
3. Một thuật toán có thời gian \(\Theta(n)\) có nhất thiết chạy nhanh hơn mọi thuật toán \(\Theta(n\log n)\) trên mọi kích thước đầu vào không? Giải thích.
4. Vì sao duyệt mảng liên tục và duyệt danh sách liên kết có thể có thời gian thực tế khác nhau dù đều duyệt `n` phần tử?
5. Phân biệt bộ nhớ đầu vào, bộ nhớ phụ và bộ nhớ tổng của tiến trình.
6. Khi đo hai cách cài đặt, cần kiểm soát những yếu tố nào để phép so sánh có ý nghĩa?

**Đáp án gợi ý:**

1. Thuật toán là phương pháp giải trừu tượng; cài đặt ánh xạ phương pháp vào ngôn ngữ và cấu trúc dữ liệu; chương trình chạy là quá trình thực thi cài đặt trên dữ liệu và môi trường cụ thể.
2. Tìm kiếm nhị phân dựa vào thứ tự để loại bỏ một nửa vùng tìm kiếm sau mỗi bước. Nếu dãy không được sắp xếp, kết luận loại bỏ có thể sai.
3. Không nhất thiết. Ký pháp tiệm cận mô tả xu hướng khi đầu vào đủ lớn; hằng số, chi phí khởi tạo và đặc điểm máy có thể khiến kết quả trên kích thước nhỏ khác dự đoán trực giác.
4. Mảng thường lưu liên tục và tận dụng bộ nhớ đệm tốt; các nút danh sách có thể nằm rải rác và cần thêm thao tác theo liên kết.
5. Bộ nhớ đầu vào chứa dữ liệu gốc; bộ nhớ phụ là phần thêm để xử lý; bộ nhớ tổng của tiến trình còn gồm mã, thư viện, heap, stack, bộ đệm và các vùng do môi trường quản lý.
6. Cần dùng cùng đặc tả và dữ liệu, cố định môi trường và cấu hình quan trọng, xác định phần được tính vào thời gian, chạy lặp lại và kiểm tra kết quả đầu ra.
