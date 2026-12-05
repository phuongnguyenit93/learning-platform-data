# Từ mô tả bài toán đến tham số đầu vào và mô hình chi phí

Phân tích một thuật toán bắt đầu trước khi đếm vòng lặp hay viết ký pháp \(O\). Trước hết, cần hiểu chính xác bài toán yêu cầu điều gì, dữ liệu đầu vào có cấu trúc ra sao và kích thước của dữ liệu được đo bằng đại lượng nào. Sau đó mới chọn mô hình chi phí để đếm thời gian và bộ nhớ. Nếu chọn sai tham số đầu vào hoặc giả định tính toán không phù hợp, kết quả phân tích có thể đúng về phép tính nhưng không mô tả đúng công việc mà chương trình phải thực hiện.

Bài học này thuộc chương **Tổng quan** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Việc đánh giá còn đặt thuật toán trong quan hệ với cận dưới, độ khó bài toán, xử lý song song, chi phí vào/ra và phép đo thực nghiệm. Để thực hiện các phân tích đó, ta cần một mô hình đầu vào và chi phí được xác định rõ ràng.

## 1. Vì sao phải mô hình hóa bài toán trước?

Một mô tả bằng ngôn ngữ tự nhiên thường nói mục tiêu nhưng chưa nói đủ chi tiết để phân tích. Chẳng hạn:

> Cho một danh sách số nguyên, hãy tìm hai phần tử có tổng bằng một giá trị cho trước.

Để biến yêu cầu này thành một bài toán có thể phân tích, cần làm rõ:

- Danh sách có thể rỗng không? Có thể chứa số âm hoặc số trùng nhau không?
- Hai phần tử được chọn có phải ở hai vị trí khác nhau không?
- Nếu có nhiều cặp thỏa mãn, cần trả về một cặp bất kỳ, tất cả các cặp hay chỉ câu trả lời có/không?
- Có bảo đảm dữ liệu đã được sắp xếp không?
- Các số nguyên có giới hạn độ lớn hay có thể có số chữ số tùy ý?
- Kết quả cần được xuất ra ngay hay chỉ cần xác định sự tồn tại?

Mỗi câu trả lời có thể làm thay đổi thuật toán, điều kiện đúng đắn và chi phí. Ví dụ, nếu danh sách đã sắp xếp, có thể dùng hai con trỏ để tìm cặp trong thời gian tuyến tính. Nếu danh sách không có thứ tự, có thể dùng bảng băm với thời gian kỳ vọng tuyến tính theo số phần tử, hoặc sắp xếp trước rồi tìm. Nếu phải liệt kê mọi cặp, kích thước đầu ra có thể lên đến bậc hai; khi đó không thể kỳ vọng thời gian luôn tuyến tính theo số phần tử.

Mô hình hóa giúp tách ba câu hỏi:

1. **Bài toán yêu cầu kết quả nào?** Đây là đặc tả của bài toán.
2. **Thuật toán tạo ra kết quả đó bằng cách nào?** Đây là phương pháp giải.
3. **Phương pháp cần bao nhiêu tài nguyên theo kích thước dữ liệu?** Đây là phân tích độ phức tạp.

Không nên dùng chi phí của một cách cài đặt cụ thể để định nghĩa kích thước bài toán. Kích thước phải mô tả dữ liệu và yêu cầu của bài toán, độc lập với thuật toán mà ta định chọn.

## 2. Chuyển mô tả thành đặc tả đầu vào và đầu ra

Một đặc tả đủ rõ thường có các thành phần sau.

### 2.1. Miền dữ liệu đầu vào

Nêu kiểu và cấu trúc của dữ liệu: mảng số nguyên, chuỗi ký tự, danh sách bản ghi, đồ thị, ma trận hay tập hợp các khoảng. Nếu dữ liệu có ràng buộc, hãy ghi rõ, chẳng hạn mảng đã sắp xếp tăng không giảm, đồ thị vô hướng, trọng số không âm hoặc các khóa là duy nhất.

Kiểu dữ liệu và ràng buộc quyết định phép toán nào hợp lệ. Thuật toán tìm kiếm nhị phân chỉ đúng khi dãy được sắp xếp theo cùng quy tắc so sánh mà thuật toán sử dụng. Thuật toán dùng hai con trỏ có thể dựa vào thứ tự của dãy; nếu không có điều kiện này, lập luận của thuật toán không còn đúng.

### 2.2. Kết quả cần trả về

Đầu ra có thể là:

- Một giá trị, như tổng, giá trị lớn nhất hoặc độ dài.
- Một vị trí hay một phần tử thỏa điều kiện.
- Một cấu trúc dữ liệu mới, như dãy đã sắp xếp.
- Một câu trả lời đúng/sai.
- Một danh sách có thể chứa nhiều kết quả.

Hãy mô tả cả trường hợp không có nghiệm và trường hợp có nhiều nghiệm. Ví dụ, bài toán tìm phần tử lớn nhất trong mảng rỗng chưa có kết quả nếu đặc tả không quy định một giá trị thay thế hoặc không loại mảng rỗng khỏi miền đầu vào.

### 2.3. Tiền điều kiện và hậu điều kiện

**Tiền điều kiện** mô tả điều phải đúng trước khi thuật toán chạy. **Hậu điều kiện** mô tả điều thuật toán phải bảo đảm khi kết thúc. Hai điều kiện này giúp kiểm tra tính đúng đắn.

Ví dụ, với bài toán tìm vị trí của giá trị \(x\) trong mảng \(A\):

- Tiền điều kiện: \(A\) là mảng có \(n\) phần tử; chỉ số hợp lệ từ 0 đến \(n-1\).
- Đầu ra: một chỉ số \(i\), hoặc một dấu hiệu cho biết không tìm thấy.
- Hậu điều kiện nếu trả về chỉ số \(i\): \(0\leq i<n\) và \(A[i]=x\).
- Hậu điều kiện nếu báo không tìm thấy: với mọi chỉ số hợp lệ \(j\), \(A[j]\ne x\).

Nếu thuật toán dùng tìm kiếm nhị phân, tiền điều kiện phải bổ sung rằng \(A\) đã được sắp xếp. Đặc tả này ngăn ta vô tình áp dụng một thuật toán đúng trong điều kiện này cho dữ liệu không đáp ứng điều kiện.

### 2.4. Trường hợp biên

Các trường hợp biên thường bộc lộ phần chưa rõ của đặc tả:

- Đầu vào rỗng hoặc chỉ có một phần tử.
- Phần tử đầu tiên hoặc cuối cùng là đáp án.
- Không có đáp án hoặc có nhiều đáp án.
- Các giá trị bằng nhau, âm, bằng 0 hoặc ở giới hạn kiểu dữ liệu.
- Dữ liệu có cấu trúc suy biến, chẳng hạn đồ thị không có cạnh hoặc một cây chỉ có một nhánh.

Đặc tả không cần liệt kê mọi bộ dữ liệu có thể có, nhưng cần quy định đủ để biết thuật toán phải làm gì trong các tình huống quan trọng.

## 3. Xác định tham số đầu vào

Tham số đầu vào là các đại lượng dùng để biểu diễn quy mô hoặc đặc điểm ảnh hưởng đến chi phí. Thường gặp nhất là \(n\), nhưng nhiều bài toán cần nhiều tham số.

### 3.1. Một tham số kích thước

Với một mảng có \(n\) phần tử, ta thường dùng \(n\) làm kích thước đầu vào. Với một chuỗi có \(n\) ký tự, \(n\) có thể là số ký tự hoặc số đơn vị mã hóa tùy mô hình. Với tập gồm \(n\) bản ghi, \(n\) là số bản ghi.

Điểm quan trọng là phải nói rõ đơn vị. “Chuỗi dài \(n\)” có thể chỉ số byte, số code unit, số code point hoặc số ký tự người dùng nhìn thấy. Các đại lượng này không phải lúc nào cũng bằng nhau, đặc biệt với văn bản Unicode. Nếu thuật toán duyệt byte, chi phí tự nhiên phụ thuộc vào số byte; nếu thuật toán duyệt ký tự theo một định nghĩa khác, cần mô hình tương ứng.

### 3.2. Nhiều tham số độc lập

Một tham số duy nhất có thể che khuất cấu trúc dữ liệu. Với đồ thị, thường dùng:

- \(V\): số đỉnh.
- \(E\): số cạnh.

Một thuật toán duyệt danh sách kề thường có chi phí \(O(V+E)\), vì nó xử lý các đỉnh và các cạnh. Chỉ viết \(O(V)\) sẽ không mô tả đúng chi phí khi số cạnh tăng đáng kể so với số đỉnh.

Với ma trận có \(r\) hàng và \(c\) cột, kích thước tự nhiên là hai tham số \(r,c\). Quét toàn bộ ma trận cần \(\Theta(rc)\) thao tác. Nếu chỉ viết \(n\) mà không nói \(n\) là số hàng, số cột hay tổng số ô, biểu thức có thể gây hiểu lầm.

Với hai chuỗi, nên giữ độ dài riêng là \(n\) và \(m\). So sánh toàn bộ hai chuỗi có thể cần thời gian phụ thuộc vào độ dài phần chung; thuật toán quy hoạch động cho một số bài toán trên hai chuỗi thường có bảng kích thước \((n+1)(m+1)\), dẫn đến chi phí \(\Theta(nm)\).

### 3.3. Kích thước dữ liệu khác giá trị số học

Một lỗi phổ biến là dùng giá trị của một số nguyên làm kích thước đầu vào. Xét số nguyên dương \(x\):

- Giá trị số học là \(x\).
- Số chữ số nhị phân cần để biểu diễn \(x\) xấp xỉ \(\lfloor\log_2 x\rfloor+1\).

Nếu thuật toán lặp từ 1 đến \(x\), số vòng lặp phụ thuộc vào giá trị \(x\). Nhưng nếu thuật toán chỉ đọc hoặc so sánh một số nguyên được lưu trong một từ máy, chi phí có thể được xem là hằng số trong mô hình RAM với giả định từ máy đủ chứa giá trị đó.

Khi số nguyên có độ dài tùy ý, tham số thích hợp có thể là \(b\), số bit biểu diễn số nguyên. Cộng hai số nguyên \(b\) bit theo thuật toán thông thường cần thời gian \(O(b)\), chứ không phải \(O(1)\). Đây là lý do phải chọn mô hình tính toán phù hợp với kiểu dữ liệu và phạm vi giá trị.

### 3.4. Kích thước đầu ra

Đầu ra cũng có thể ảnh hưởng đến thời gian. Nếu bài toán yêu cầu liệt kê tất cả các cặp phần tử thỏa mãn một điều kiện, số kết quả có thể là \(\Theta(n^2)\). Chỉ riêng việc ghi ra từng kết quả đã cần thời gian ít nhất tỉ lệ với kích thước đầu ra.

Khi phân tích, có thể ký hiệu \(k\) là số phần tử được xuất. Chi phí tổng quát có thể phụ thuộc vào cả \(n\) và \(k\). Nếu \(k\) không vượt quá một hàm đã biết của \(n\), có thể thay thế hoặc rút gọn sau khi nêu giả định. Nếu chưa có giới hạn như vậy, giữ \(k\) riêng sẽ chính xác hơn.

## 4. Chọn đơn vị đo kích thước đầu vào

Kích thước đầu vào thường được đo bằng số phần tử, số ký tự, số đỉnh, số cạnh hoặc số bit. Chọn đơn vị dựa trên lượng dữ liệu mà thuật toán phải xử lý.

| Dạng dữ liệu | Tham số thường dùng | Điều cần làm rõ |
|---|---|---|
| Mảng hoặc danh sách | \(n\), số phần tử | Mỗi phần tử có kích thước cố định hay biến đổi? |
| Chuỗi | \(n\), độ dài chuỗi | Đếm byte, đơn vị mã hóa hay ký tự? |
| Đồ thị | \(V,E\) | Biểu diễn bằng ma trận kề hay danh sách kề? |
| Ma trận | \(r,c\) | Có xử lý mọi ô hay chỉ các ô khác 0? |
| Số nguyên lớn | \(b\), số bit | Phép toán có chi phí phụ thuộc độ dài bit không? |
| Danh sách kết quả | \(k\), số kết quả | Đầu ra có thể lớn đến mức nào? |

Không phải lúc nào cũng cần giữ mọi tham số. Nếu một tham số bị chặn bởi một hàm của tham số khác, có thể rút gọn biểu thức. Ví dụ, đồ thị đơn có \(E=O(V^2)\), nhưng không có nghĩa là luôn nên bỏ \(E\): một đồ thị thưa có thể có \(E=O(V)\), trong khi đồ thị dày có số cạnh gần bậc hai. Giữ cả \(V,E\) cho thấy thuật toán phản ứng với độ thưa của đồ thị như thế nào.

## 5. Mô hình chi phí là gì?

Mô hình chi phí quy định những thao tác nào được tính và mỗi thao tác có giá bao nhiêu. Mô hình là một tập giả định giúp biến chương trình thành một phép tính có thể phân tích. Không có mô hình, câu nói “thuật toán thực hiện một thao tác” chưa đủ rõ: đọc một phần tử trong RAM, đọc một khối từ đĩa và truyền một gói qua mạng có chi phí rất khác nhau.

### 5.1. Mô hình RAM và phép toán cơ bản

Trong mô hình máy truy cập ngẫu nhiên (RAM) đơn giản, ta giả định:

- Bộ nhớ gồm các ô có thể đánh địa chỉ.
- Truy cập một ô nhớ, gán, so sánh hoặc phép toán số học cơ bản trên một từ máy có chi phí hằng số.
- Chương trình thực hiện tuần tự, trừ khi mô hình song song được nêu riêng.
- Một từ máy đủ chứa địa chỉ và các giá trị có kích thước từ máy theo giả định của mô hình.

Mô hình này phù hợp với nhiều phân tích thuật toán cơ bản. Ví dụ, truy cập A[i] được xem là \(O(1)\), và một phép so sánh hai số nguyên máy có chi phí \(O(1)\).

Tuy nhiên, RAM đơn giản không có nghĩa mọi thao tác trong chương trình thực tế đều có chi phí như nhau. Sao chép một chuỗi dài, cấp phát một vùng nhớ lớn, đọc tệp hoặc gửi dữ liệu qua mạng không phải thao tác hằng số theo kích thước dữ liệu. Ta cần mở rộng mô hình hoặc phân tích riêng các chi phí đó khi chúng quan trọng.

### 5.2. Chọn phép toán cơ bản

Phép toán cơ bản là thao tác đại diện mà ta đếm để ước lượng công việc. Có thể chọn:

- Phép so sánh, khi thuật toán chủ yếu tìm kiếm hoặc sắp xếp.
- Phép gán hoặc cập nhật, khi phân tích vòng lặp và trạng thái.
- Lần truy cập phần tử, khi chi phí duyệt dữ liệu là trọng tâm.
- Phép nhân hoặc phép chia, khi thuật toán xử lý số học.
- Lần đọc/ghi khối, khi dữ liệu nằm trên thiết bị lưu trữ.

Một thuật toán có thể có nhiều loại thao tác. Ta có thể đếm riêng từng loại hoặc dùng một phép toán đại diện nếu các thao tác được xem là có chi phí hằng số trong mô hình. Nếu một loại thao tác đắt hơn đáng kể, chẳng hạn truy cập đĩa, không nên gộp nó vào một phép toán CPU thông thường mà không giải thích.

### 5.3. Đếm thao tác thay vì đếm dòng mã

Số dòng mã không phản ánh trực tiếp chi phí. Một dòng gọi hàm có thể duyệt toàn bộ mảng; một biểu thức có thể sao chép một chuỗi lớn. Ngược lại, nhiều dòng gán biến có thể chỉ thực hiện số thao tác cố định.

Ví dụ:

~~~text
dem = 0
for x in A:
    if x > 0:
        dem = dem + 1
~~~

Nếu A có \(n\) phần tử, vòng lặp thực hiện \(n\) lần. Mỗi lần có một phép so sánh và tối đa một phép cộng, gán. Tổng chi phí có dạng \(an+b\) với các hằng số \(a,b\), nên thời gian là \(\Theta(n)\).

Khi phân tích, cần tính cả điều kiện vòng lặp, cập nhật biến, thao tác trong thân và chi phí của lời gọi hàm. Với vòng lặp lồng nhau, số lần thực hiện thân trong có thể là tích hoặc tổng tùy quan hệ giữa các biến điều khiển.

## 6. Các mô hình chi phí quan trọng

### 6.1. Mô hình RAM theo từ máy

Đây là mô hình mặc định trong nhiều bài toán cơ bản. Mỗi phép toán trên dữ liệu có kích thước một từ máy được tính là hằng số. Nó giúp so sánh số bước của thuật toán mà không phụ thuộc vào một bộ xử lý cụ thể.

Giả định từ máy cần được nói rõ khi xử lý dữ liệu rất lớn. Nếu một số nguyên có hàng triệu bit, không thể coi phép cộng hoặc so sánh nó là một thao tác hằng số chỉ vì ngôn ngữ lập trình cung cấp một toán tử cộng hoặc so sánh.

### 6.2. Mô hình độ phức tạp bit

Mô hình bit đo chi phí theo số bit của dữ liệu. Nó phù hợp với thuật toán số học trên số nguyên lớn, phân số hoặc số có độ chính xác tùy ý.

Gọi \(b\) là số bit của một số nguyên. Cộng hai số nguyên \(b\) bit bằng thuật toán thông thường cần \(O(b)\) thời gian vì có thể phải truyền nhớ qua các vị trí bit. Do đó, khi đầu vào là một số nguyên \(x\) được mã hóa nhị phân, kích thước đầu vào vào khoảng \(\log_2 x\) bit. Một thuật toán chạy \(O(x)\) bước là thời gian đa thức theo giá trị số học \(x\), nhưng có thể là thời gian mũ theo độ dài biểu diễn đầu vào \(\log x\).

Sự phân biệt này đặc biệt quan trọng khi phân loại thuật toán theo kích thước mã hóa. Ví dụ, một thuật toán lặp \(x\) lần không được xem là đa thức theo số bit của \(x\), vì \(x\) có thể lớn theo cấp số nhân so với \(\log x\).

### 6.3. Mô hình vào/ra theo khối

Khi dữ liệu lớn hơn bộ nhớ chính, chi phí đọc và ghi có thể chi phối. Mô hình vào/ra thường xét:

- \(N\): số phần tử dữ liệu.
- \(B\): số phần tử có thể truyền trong một khối.
- \(M\): dung lượng bộ nhớ chính tính theo số phần tử.

Một lần quét tuần tự \(N\) phần tử cần khoảng \(\Theta(N/B)\) lần chuyển khối, nếu dữ liệu được lưu liên tục và việc đọc theo khối hiệu quả. Chi phí này khác với việc đếm \(N\) phép toán CPU. Hai thuật toán cùng đọc \(N\) phần tử nhưng truy cập tuần tự và truy cập ngẫu nhiên có thể có hiệu năng rất khác.

Mô hình này hữu ích cho cơ sở dữ liệu, xử lý dữ liệu lớn, sắp xếp ngoài và thuật toán trên tệp.

### 6.4. Mô hình song song

Với nhiều bộ xử lý, cần phân biệt tổng công việc với thời gian hoàn thành. Gọi \(W(n)\) là tổng số công việc, \(D(n)\) là độ sâu hoặc đường găng của các phụ thuộc, và \(p\) là số bộ xử lý. Trong mô hình lý tưởng, thời gian song song bị chặn dưới bởi:

\[
T_p(n)\geq \max\left(\frac{W(n)}{p},D(n)\right).
\]

Giới hạn này cho thấy tăng số bộ xử lý không thể loại bỏ phần công việc tuần tự trên đường găng. Hệ thống thực còn có chi phí giao tiếp, đồng bộ, phân chia dữ liệu và mất cân bằng tải.

Vì vậy, một mô hình tuần tự và một mô hình song song có thể đánh giá cùng thuật toán theo các đại lượng khác nhau. Cần nêu rõ đang đo tổng công việc, thời gian chạy trên \(p\) bộ xử lý hay tốc độ tăng tốc so với phiên bản tuần tự.

## 7. Phân tích thời gian và bộ nhớ

### 7.1. Thời gian chạy

Gọi \(T(I)\) là số đơn vị chi phí của thuật toán trên một đầu vào cụ thể \(I\). Nếu chỉ quan tâm kích thước \(n\), có thể viết \(T(n)\), nhưng cách viết này ngầm hiểu ta đã xác định cách xử lý các đầu vào cùng kích thước, chẳng hạn trường hợp xấu nhất hoặc kỳ vọng.

Ví dụ, duyệt mảng để tính tổng:

~~~text
tong = 0
for i = 0 to n - 1:
    tong = tong + A[i]
return tong
~~~

Thuật toán đọc mỗi phần tử một lần, thực hiện một phép cộng cho mỗi phần tử và có một số thao tác khởi tạo, kết thúc cố định. Vì thế:

\[
T(n)=a n+b=\Theta(n),
\]

với \(a,b\) là các hằng số dương trong mô hình RAM.

### 7.2. Bộ nhớ phụ

Gọi \(S(n)\) là lượng bộ nhớ phụ mà thuật toán cần khi đầu vào có kích thước \(n\). Cần quy định rõ có tính vùng nhớ lưu đầu vào hay không. Trong phân tích thuật toán, “bộ nhớ phụ” thường không tính không gian vốn chứa đầu vào, nhưng tính các cấu trúc dữ liệu được tạo thêm, bộ đệm và ngăn xếp đệ quy.

Ví dụ, tính tổng mảng bằng một biến tích lũy chỉ cần \(\Theta(1)\) bộ nhớ phụ. Tạo một bản sao của mảng cần \(\Theta(n)\) bộ nhớ phụ. Một thuật toán đệ quy có độ sâu \(\Theta(\log n)\) có thể dùng \(\Theta(\log n)\) bộ nhớ ngăn xếp, dù mỗi lời gọi chỉ lưu một số biến cố định.

### 7.3. Không gộp thời gian và bộ nhớ thành một đại lượng

Hai thuật toán có thể có cùng thời gian nhưng dùng bộ nhớ khác nhau, hoặc đổi thời gian lấy bộ nhớ. Chẳng hạn, lưu trước kết quả để tra cứu nhanh có thể tăng bộ nhớ; tính lại kết quả khi cần có thể tiết kiệm bộ nhớ nhưng tốn thời gian.

Một báo cáo phân tích nên nêu riêng:

- Độ phức tạp thời gian theo các tham số đầu vào.
- Độ phức tạp bộ nhớ phụ theo các tham số đó.
- Các giả định về biểu diễn dữ liệu và mô hình chi phí.

## 8. Các trường hợp đầu vào và phân phối dữ liệu

Với cùng kích thước \(n\), các đầu vào khác nhau có thể khiến thuật toán thực hiện số thao tác khác nhau. Vì vậy cần xác định loại phân tích:

- **Trường hợp tốt nhất**: chi phí nhỏ nhất trong các đầu vào hợp lệ có kích thước \(n\).
- **Trường hợp xấu nhất**: chi phí lớn nhất trong các đầu vào hợp lệ có kích thước \(n\).
- **Trường hợp trung bình**: chi phí trung bình theo một phân phối xác suất đã xác định trên đầu vào.
- **Chi phí kỳ vọng của thuật toán ngẫu nhiên**: lấy kỳ vọng theo các lựa chọn ngẫu nhiên của thuật toán, có thể đồng thời xét cả phân phối đầu vào.

Ví dụ, tìm tuyến tính một giá trị trong mảng:

~~~text
for i = 0 to n - 1:
    if A[i] == x:
        return i
return KHONG_TIM_THAY
~~~

Nếu giá trị cần tìm nằm ở vị trí đầu tiên, thuật toán chỉ cần một lần so sánh. Nếu nằm cuối hoặc không xuất hiện, thuật toán cần kiểm tra \(n\) phần tử. Do đó trường hợp tốt nhất là \(\Theta(1)\), trường hợp xấu nhất là \(\Theta(n)\).

Muốn tính thời gian trung bình, phải biết giả định về vị trí của phần tử cần tìm và xác suất nó xuất hiện. Không thể gọi một kết quả là “trung bình” mà không nêu trung bình theo phân phối nào.

Phân tích khấu hao là một khái niệm khác. Nó đánh giá tổng chi phí của một chuỗi thao tác rồi phân bổ cho từng thao tác, không yêu cầu giả định xác suất. Ví dụ, một lần thêm vào mảng động đôi khi phải sao chép nhiều phần tử, nhưng trên một chuỗi dài các lần thêm, chi phí khấu hao mỗi lần có thể là hằng số.

## 9. Ví dụ chuyển đặc tả thành mô hình chi phí

### 9.1. Tìm giá trị lớn nhất trong mảng

**Đặc tả:** Cho mảng số có ít nhất một phần tử. Trả về giá trị lớn nhất.

**Tham số:** \(n\), số phần tử.

**Mô hình:** RAM; mỗi phép so sánh và truy cập một phần tử có chi phí hằng số.

**Thuật toán:**

~~~text
lon_nhat = A[0]
for i = 1 to n - 1:
    if A[i] > lon_nhat:
        lon_nhat = A[i]
return lon_nhat
~~~

**Phân tích:** Thuật toán thực hiện đúng \(n-1\) phép so sánh và một số thao tác khởi tạo, cập nhật. Thời gian là \(\Theta(n)\); bộ nhớ phụ là \(\Theta(1)\). Với đầu vào không rỗng, cận dưới trong trường hợp xấu nhất là \(\Omega(n)\) phép kiểm tra, vì một phần tử chưa được xem xét vẫn có thể là phần tử lớn nhất. Thuật toán đạt cận dưới này.

### 9.2. Duyệt mọi ô của ma trận

**Đặc tả:** Cho ma trận có \(r\) hàng và \(c\) cột. Đếm số ô có giá trị dương.

**Tham số:** \(r,c\).

**Mô hình:** RAM; truy cập và so sánh một ô có chi phí hằng số.

**Thuật toán:**

~~~text
dem = 0
for i = 0 to r - 1:
    for j = 0 to c - 1:
        if A[i][j] > 0:
            dem = dem + 1
return dem
~~~

**Phân tích:** Mỗi ô được xét đúng một lần, tổng số ô là \(rc\). Thời gian là \(\Theta(rc)\), bộ nhớ phụ là \(\Theta(1)\). Nếu ma trận vuông \(n\times n\), biểu thức trở thành \(\Theta(n^2)\). Cần nói rõ giả định ma trận được lưu trong bộ nhớ chính; nếu đọc từ đĩa, phải phân tích thêm số lần chuyển khối.

### 9.3. Duyệt đồ thị bằng danh sách kề

**Đặc tả:** Cho đồ thị và một đỉnh bắt đầu \(s\). Tìm tất cả đỉnh có thể đi tới từ \(s\).

**Tham số:** \(V\) đỉnh và \(E\) cạnh.

**Mô hình:** RAM; mỗi đỉnh và mỗi mục trong danh sách kề được xử lý với chi phí hằng số.

Trong duyệt theo chiều rộng (BFS), mỗi đỉnh được đưa vào hàng đợi tối đa một lần nếu có mảng đánh dấu đã thăm. Các danh sách kề của những đỉnh được thăm được quét; tổng số mục kề được xét không vượt quá \(O(E)\) với đồ thị vô hướng nếu tính mỗi cạnh xuất hiện ở hai danh sách. Vì vậy thời gian là \(O(V+E)\), bộ nhớ phụ là \(O(V)\) cho mảng đánh dấu và hàng đợi. Nếu dùng ma trận kề, việc quét hàng của một đỉnh có thể cần \(O(V)\), dẫn đến thời gian \(O(V^2)\) cho toàn bộ quá trình. Cùng một bài toán nhưng cách biểu diễn dữ liệu làm thay đổi mô hình chi phí.

### 9.4. Tìm tất cả cặp phần tử có tổng bằng mục tiêu

**Đặc tả:** Cho mảng \(A\) có \(n\) số và số mục tiêu \(x\). Trả về tất cả cặp vị trí \(i<j\) sao cho \(A[i]+A[j]=x\).

**Tham số:** \(n\) và \(k\), trong đó \(k\) là số cặp kết quả.

**Mô hình:** RAM, mỗi phép cộng, so sánh và ghi một chỉ số có chi phí hằng số.

Một cách đơn giản kiểm tra mọi cặp chỉ số có hai vòng lặp, cần \(\Theta(n^2)\) phép kiểm tra trong trường hợp tổng quát. Nếu phải xuất tất cả cặp, thời gian còn phải đủ để ghi \(k\) kết quả; do đó có cận dưới \(\Omega(k)\) cho phần xuất. Một cách dùng bảng băm có thể đạt thời gian kỳ vọng \(O(n+k)\) với giả định thao tác bảng băm có thời gian kỳ vọng hằng số và cách xử lý cặp trùng được thiết kế đúng. Ví dụ này cho thấy yêu cầu đầu ra và giả định về cấu trúc dữ liệu đều cần xuất hiện trong mô hình.

## 10. Mô hình chi phí phải khớp với môi trường triển khai

Mô hình RAM là điểm khởi đầu tốt, nhưng một số ứng dụng cần mô hình chi tiết hơn:

- **Cơ sở dữ liệu:** số lần đọc trang, ghi trang, truy cập chỉ mục và độ chọn lọc của truy vấn có thể quan trọng hơn số phép so sánh trong bộ nhớ.
- **Xử lý dữ liệu lớn:** dữ liệu có thể nằm trên nhiều tệp hoặc nút lưu trữ; cần xét băng thông, số lượt quét và chi phí truyền dữ liệu.
- **Mạng:** độ trễ, kích thước thông điệp, số lần trao đổi và băng thông là những đại lượng cần theo dõi.
- **Hệ thống song song:** số bộ xử lý, đường găng, đồng bộ và cân bằng tải ảnh hưởng đến thời gian hoàn thành.
- **Số học chính xác tùy ý:** số bit của toán hạng ảnh hưởng đến chi phí phép cộng, nhân, chia và so sánh.

Không nhất thiết phải dùng mô hình phức tạp cho mọi bài toán. Mục tiêu là giữ lại các yếu tố có ảnh hưởng đáng kể đến quyết định kỹ thuật. Nếu chi phí I/O chiếm phần lớn thời gian, chỉ đếm phép toán CPU sẽ dẫn đến lựa chọn sai. Nếu dữ liệu nhỏ và nằm hoàn toàn trong RAM, mô hình RAM có thể đã đủ để so sánh các thuật toán.

## 11. Từ mô hình lý thuyết đến phép đo thực nghiệm

Phân tích lý thuyết dự đoán xu hướng theo kích thước đầu vào; phép đo thực nghiệm kiểm tra cách cài đặt cụ thể trên môi trường thực tế. Hai cách tiếp cận bổ sung cho nhau.

Một quy trình đo hợp lý gồm:

1. Ghi rõ các tham số đầu vào, ví dụ \(n\), \(m\), kích thước bit hoặc số kết quả.
2. Tạo dữ liệu đại diện cho các trường hợp quan trọng: dữ liệu ngẫu nhiên, đã sắp xếp, gần sắp xếp, nhiều giá trị trùng hoặc cấu trúc suy biến.
3. Tăng kích thước qua nhiều mức, chẳng hạn nhân đôi \(n\), và giữ các điều kiện đo nhất quán.
4. Đo nhiều lần, ghi nhận trung vị hoặc phân vị, đồng thời theo dõi bộ nhớ đỉnh và số lần đọc/ghi nếu phù hợp.
5. Ghi môi trường: phần cứng, hệ điều hành, phiên bản trình biên dịch hoặc runtime, cấu hình và cách tạo dữ liệu.
6. So sánh tỉ lệ tăng với dự đoán của mô hình, rồi giải thích sai lệch bằng chi phí hằng, bộ nhớ đệm, I/O, đồng bộ hoặc giới hạn tài nguyên.

Ví dụ, nếu thuật toán được dự đoán có thời gian tuyến tính, khi nhân đôi số phần tử thì thời gian lý tưởng sẽ tăng xấp xỉ hai lần khi \(n\) đủ lớn và các yếu tố khác không đổi. Nếu thời gian tăng mạnh hơn, có thể có thao tác phụ thuộc kích thước khác trong thân vòng lặp, cấp phát lại bộ nhớ, truy cập dữ liệu không tuần tự hoặc giới hạn phần cứng.

Không thể dùng một vài lần đo để chứng minh độ phức tạp tiệm cận cho mọi đầu vào. Ngược lại, ký pháp tiệm cận không cho biết chính xác chương trình sẽ chạy bao nhiêu mili giây. Khi báo cáo kết quả, nên trình bày cả mô hình, giả định và dữ liệu đo.

## 12. Quy trình thực hành từ đề bài đến độ phức tạp

Khi nhận một đề bài mới, hãy làm theo trình tự:

1. **Viết lại mục tiêu:** diễn đạt đầu ra mong muốn bằng một câu rõ ràng.
2. **Liệt kê đầu vào:** xác định kiểu, cấu trúc, miền giá trị và các ràng buộc.
3. **Chốt tiền điều kiện và hậu điều kiện:** ghi rõ trường hợp hợp lệ, trường hợp không có nghiệm và cách biểu diễn kết quả.
4. **Chọn tham số:** dùng \(n\) khi có một kích thước; giữ riêng \(n,m,V,E,r,c,b,k\) hoặc tham số thích hợp khi chúng độc lập.
5. **Xác định cách đo kích thước:** số phần tử, byte, bit, số cạnh, số khối hay số thông điệp.
6. **Chọn mô hình chi phí:** RAM, bit, I/O, song song hoặc mô hình kết hợp; ghi rõ giả định.
7. **Chọn phép toán đại diện:** quyết định sẽ đếm so sánh, truy cập, phép số học, lần chuyển khối hay công việc song song.
8. **Mô tả thuật toán và chứng minh tính đúng đắn:** bảo đảm thuật toán thỏa đặc tả với mọi đầu vào hợp lệ.
9. **Đếm thời gian và bộ nhớ:** xét vòng lặp, đệ quy, cấu trúc dữ liệu, trường hợp đầu vào và chi phí đầu ra.
10. **Đối chiếu với thực tế:** xem có yếu tố I/O, truyền dữ liệu, bộ nhớ hoặc song song cần phân tích thêm; thiết kế phép đo để kiểm tra dự đoán.

## 13. Những lỗi mô hình hóa thường gặp

- **Chọn tham số theo tên biến trong mã:** tên \(n\) không tự động là kích thước đúng. Phải giải thích nó đếm phần tử, số bit hay đại lượng nào.
- **Dùng giá trị số thay cho độ dài biểu diễn:** một số nguyên rất lớn có thể chỉ chiếm ít bit hơn nhiều so với giá trị số học của nó.
- **Gộp nhiều tham số độc lập:** với đồ thị hoặc hai chuỗi, bỏ một tham số có thể che mất phần chi phí quan trọng.
- **Bỏ qua kích thước đầu ra:** thuật toán liệt kê nhiều kết quả phải dành thời gian để tạo và xuất chúng.
- **Không ghi điều kiện đầu vào:** thuật toán tìm kiếm nhị phân không được bảo đảm đúng trên dãy chưa sắp xếp.
- **Coi mọi phép toán là hằng số:** giả định này không phù hợp với số nguyên tùy ý, chuỗi dài, I/O hoặc truyền mạng.
- **Đếm dòng mã thay vì thao tác:** một dòng có thể gọi hàm tốn thời gian tuyến tính hoặc lớn hơn.
- **Nhầm thời gian với bộ nhớ:** phải xác định riêng số thao tác và lượng bộ nhớ phụ.
- **Nói thời gian trung bình mà không có phân phối:** trung bình luôn cần một mô hình xác suất hoặc cách lấy trung bình cụ thể.
- **Dùng mô hình quá đơn giản cho hệ thống thực:** nếu I/O hoặc giao tiếp chi phối, chỉ đếm CPU sẽ bỏ sót nút thắt.

## 14. Tự kiểm tra

**Câu 1.** Vì sao phải xác định rõ đầu ra trước khi chọn thuật toán?

**Đáp án:** Vì yêu cầu trả về một đáp án, mọi đáp án hay tất cả các đáp án làm thay đổi lượng công việc và đôi khi thay đổi cả cận dưới do kích thước đầu ra.

**Câu 2.** Với đồ thị có \(V\) đỉnh và \(E\) cạnh, vì sao thường cần giữ cả hai tham số?

**Đáp án:** Vì chi phí có thể phụ thuộc riêng vào số đỉnh và số cạnh. Một thuật toán duyệt danh sách kề thường có thời gian \(O(V+E)\), và số cạnh phản ánh độ dày của đồ thị.

**Câu 3.** Một thuật toán lặp \(x\) lần trên đầu vào là một số nguyên \(x\) được mã hóa nhị phân. Vì sao thời gian \(O(x)\) có thể không phải đa thức theo kích thước đầu vào?

**Đáp án:** Độ dài biểu diễn của \(x\) chỉ khoảng \(\log_2 x\) bit. Giá trị \(x\) có thể tăng theo cấp số nhân so với số bit, nên \(O(x)\) là thời gian mũ theo độ dài biểu diễn.

**Câu 4.** Trong mô hình RAM, khi nào phép cộng có thể được xem là \(O(1)\)?

**Đáp án:** Khi các toán hạng vừa trong một từ máy và mô hình giả định phép toán trên từ máy có chi phí hằng số. Với số nguyên có độ dài tùy ý, phải xét số bit.

**Câu 5.** Một thuật toán duyệt ma trận \(r\times c\) đúng một lần. Thời gian là bao nhiêu?

**Đáp án:** \(\Theta(rc)\), vì ma trận có \(rc\) ô và mỗi ô được xử lý với chi phí hằng số.

**Câu 6.** Vì sao cần phân biệt \(T(n)\) và \(S(n)\)?

**Đáp án:** \(T(n)\) đo thời gian hoặc số thao tác, còn \(S(n)\) đo bộ nhớ phụ. Một thuật toán có thể nhanh hơn bằng cách dùng thêm bộ nhớ, nên hai đại lượng cần được báo cáo riêng.

**Câu 7.** Để tính thời gian trung bình của tìm kiếm tuyến tính, cần thêm giả định gì?

**Đáp án:** Cần một phân phối xác suất cho vị trí xuất hiện của phần tử cần tìm và xác suất phần tử không xuất hiện, hoặc một mô hình đầu vào tương đương.

**Câu 8.** Khi dữ liệu lớn hơn RAM, vì sao mô hình RAM có thể chưa đủ?

**Đáp án:** Vì số lần đọc/ghi khối, mẫu truy cập tuần tự hay ngẫu nhiên và dung lượng bộ nhớ chính có thể chi phối thời gian. Cần mô hình I/O để tính chi phí chuyển dữ liệu.

## Kết luận

Muốn phân tích thuật toán đáng tin cậy, trước tiên phải biến mô tả tự nhiên thành đặc tả có đầu vào, đầu ra, điều kiện và trường hợp biên rõ ràng. Tiếp theo, chọn các tham số phản ánh đúng quy mô dữ liệu, kể cả khi bài toán có nhiều đại lượng độc lập hoặc số học trên dữ liệu có độ dài tùy ý. Cuối cùng, chọn mô hình chi phí phù hợp và xác định thao tác cần đếm. Mô hình tốt tạo nền tảng cho việc chứng minh tính đúng đắn, phân tích thời gian và bộ nhớ, so sánh với cận dưới, đánh giá I/O và song song, rồi kiểm tra bằng thực nghiệm.
