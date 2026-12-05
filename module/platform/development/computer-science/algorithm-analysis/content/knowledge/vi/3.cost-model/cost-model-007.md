# Đọc đầu vào, ghi đầu ra và chi phí không thể bỏ qua

Khi phân tích một thuật toán, ta thường tập trung vào số phép so sánh, phép cộng hoặc số lần lặp. Nhưng một chương trình thực tế còn phải nhận dữ liệu, chuyển dữ liệu thành dạng mà thuật toán hiểu được, tạo kết quả và gửi kết quả đến nơi cần dùng. Với tệp lớn, cơ sở dữ liệu hoặc dịch vụ mạng, thời gian đọc và ghi có thể chiếm phần lớn thời gian chạy.

Vì vậy, mô hình chi phí cần chỉ rõ dữ liệu đầu vào và đầu ra được tính như thế nào. Có những bài toán buộc thuật toán phải đọc một lượng dữ liệu nhất định để phân biệt các trường hợp đầu vào; cũng có những bài toán buộc phải ghi ra một lượng kết quả nhất định. Đây là các cận dưới phát sinh từ yêu cầu của bài toán, không thể loại bỏ chỉ bằng cách tối ưu vòng lặp tính toán.

Bài học thuộc chương **Mô hình tính chi phí** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Sau bài học, người học có thể:

- Phân biệt chi phí tính toán với chi phí đọc, phân tích cú pháp, ghi và truyền dữ liệu.
- Xác định kích thước đầu vào và đầu ra theo số phần tử, số từ, số byte hoặc số khối.
- Giải thích khi nào việc đọc toàn bộ đầu vào hoặc ghi toàn bộ đầu ra tạo ra cận dưới.
- Dùng mô hình I/O để ước lượng số lần truyền khối giữa bộ nhớ trong và thiết bị lưu trữ.
- Phân tích thuật toán theo kích thước đầu vào và kích thước kết quả, nhất là với thuật toán xuất dữ liệu.
- Chọn cách đo phù hợp khi triển khai theo luồng, có bộ đệm hoặc có nhiều giai đoạn xử lý.

## 1. Một chương trình làm nhiều việc hơn phép tính chính

Một chương trình xử lý tệp văn bản thường thực hiện các công việc sau:

1. Đọc byte từ tệp hoặc thiết bị.
2. Giải mã byte thành ký tự theo bảng mã.
3. Tách ký tự thành dòng, trường hoặc bản ghi.
4. Chuyển dữ liệu văn bản thành giá trị có kiểu, kiểm tra tính hợp lệ.
5. Thực hiện thuật toán trên dữ liệu đã đọc.
6. Chuyển kết quả thành dạng có thể lưu hoặc truyền.
7. Ghi dữ liệu ra tệp, thiết bị hoặc kết nối mạng.

Nếu chỉ đếm phép toán ở bước 5, ta đang phân tích một phần của chương trình. Cách phân tích đó vẫn hữu ích khi mục tiêu là so sánh lõi thuật toán và đầu vào đã được giả định nằm sẵn trong bộ nhớ. Tuy nhiên, nó không nhất thiết dự đoán đúng thời gian của toàn bộ ứng dụng.

Hãy xét một chương trình đọc một triệu số từ tệp, tính tổng rồi in một số duy nhất. Phần cộng có đúng một phép cộng cho mỗi số sau số đầu tiên. Nhưng trước khi cộng, chương trình phải lấy dữ liệu từ tệp và chuyển các ký tự thành số; sau đó phải ghi kết quả. Nếu tệp nằm trên thiết bị lưu trữ chậm hoặc định dạng đầu vào phức tạp, những công việc này có thể chi phối thời gian.

Một mô hình tổng quát có thể tách chi phí thành:

\[
T_{\text{tổng}} =
T_{\text{đọc}}+
T_{\text{phân tích}}+
T_{\text{tính}}+
T_{\text{mã hóa}}+
T_{\text{ghi}}
\]

Biểu thức này mô tả trường hợp các giai đoạn được thực hiện tuần tự. Nếu đọc, tính và ghi được chồng lấp bằng pipeline hoặc chạy song song, thời gian tường có thể gần với thời gian của giai đoạn chậm nhất cộng chi phí khởi động và kết thúc, thay vì tổng đơn giản của mọi thời lượng. Vì thế, khi dùng công thức cần nói rõ cách thực thi.

## 2. Đo kích thước đầu vào và đầu ra

Ký hiệu \(n\) thường biểu thị số phần tử đầu vào, nhưng số phần tử không luôn phản ánh lượng dữ liệu cần truyền. Một bản ghi có thể chỉ gồm một số nguyên nhỏ, hoặc có thể chứa một đoạn văn bản dài hàng nghìn ký tự. Vì vậy, cần chọn tham số phù hợp với biểu diễn dữ liệu.

| Tham số | Đơn vị | Dùng khi |
|---|---|---|
| \(n\) | Phần tử hoặc bản ghi | Mỗi phần tử có kích thước tương đối cố định |
| \(N\) | Byte | Dữ liệu có độ dài biến đổi hoặc cần đo lượng truyền |
| \(w\) | Từ máy | Mô hình RAM hoặc I/O tính theo từ |
| \(B\) | Phần tử hoặc byte trong một khối | Phân tích truyền dữ liệu theo khối |
| \(m\) | Phần tử đầu ra | Kết quả gồm một tập phần tử cần xuất |
| \(M_{\text{out}}\) | Byte đầu ra | Kết quả có kích thước mã hóa biến đổi |

Nên phân biệt kích thước logic và kích thước vật lý. Ví dụ, một tệp có \(n\) bản ghi có thể chiếm \(N\) byte; sau khi nén, nó chỉ còn \(N_c\) byte. Thuật toán có thể phải đọc \(N_c\) byte từ thiết bị, giải nén thành dữ liệu logic tương ứng với \(N\) byte, rồi xử lý \(n\) bản ghi. Chi phí truyền, giải nén và xử lý có các tham số khác nhau.

Kích thước đầu ra cũng cần được mô tả riêng. Một thuật toán có thể nhận \(n\) phần tử nhưng chỉ trả một giá trị, hoặc trả về toàn bộ \(n\) phần tử, hoặc trả về \(m\) kết quả phù hợp với điều kiện lọc. Ký hiệu \(T(n)\) đôi khi che khuất sự khác biệt này; trong bài toán phụ thuộc đầu ra, dùng \(T(n,m)\) hoặc \(T(n,M_{\text{out}})\) sẽ rõ hơn.

## 3. Khi nào phải đọc đầu vào?

Một thuật toán không phải lúc nào cũng cần đọc mọi phần tử. Nếu yêu cầu chỉ hỏi phần tử đầu tiên, nó có thể dừng sau một lần truy cập. Nếu dữ liệu đã có chỉ mục hoặc tóm tắt được xây dựng trước, một truy vấn có thể chỉ đọc một phần nhỏ dữ liệu. Nhưng khi câu trả lời có thể thay đổi theo bất kỳ phần tử nào chưa được kiểm tra, thuật toán phải thu thập đủ thông tin để loại trừ khả năng đó.

### 3.1. Cận dưới do phải quan sát dữ liệu

Xét bài toán tìm giá trị lớn nhất trong một mảng gồm \(n\) số không có thứ tự. Nếu thuật toán chưa đọc một phần tử nào đó, ta có thể tạo hai đầu vào giống hệt nhau ở mọi vị trí đã đọc nhưng khác nhau tại vị trí chưa đọc: một đầu vào đặt giá trị nhỏ ở đó, đầu vào còn lại đặt giá trị lớn hơn mọi giá trị đã thấy. Hai đầu vào cho kết quả cực đại khác nhau, trong khi thuật toán chưa có thông tin để phân biệt chúng.

Do đó, trong mô hình truy cập đầu vào theo từng phần tử và không có thông tin phụ trợ, thuật toán tìm cực đại chính xác phải kiểm tra mọi phần tử trong trường hợp xấu nhất. Nó cần ít nhất \(\Omega(n)\) lần đọc hoặc quan sát phần tử. Với phép so sánh, cũng cần ít nhất \(n-1\) phép so sánh để xác định phần tử lớn nhất trong mô hình so sánh.

Lập luận này thường được gọi là lập luận đối kháng: nếu thuật toán bỏ qua một vị trí, ta chọn giá trị ở vị trí đó sao cho câu trả lời bị thay đổi mà thuật toán không phát hiện. Cận dưới xuất phát từ thông tin mà bài toán yêu cầu, không phụ thuộc cách viết vòng lặp.

Không được áp dụng cận \(\Omega(n)\) cho mọi truy vấn một cách máy móc. Với tìm kiếm một giá trị trong mảng không có thứ tự, trường hợp tốt nhất có thể dừng ngay ở phần tử đầu tiên; nhưng trường hợp xấu nhất vẫn phải xem xét đến \(n\) phần tử. Nếu có bảng băm hoặc chỉ mục được xây dựng từ trước, truy vấn có thể không cần quét toàn bộ mảng. Khi đó phải tính cả chi phí xây dựng và lưu trữ chỉ mục nếu chúng thuộc phạm vi đánh giá.

### 3.2. Đọc toàn bộ dữ liệu và xử lý theo luồng

Với bài toán cần tổng, trung bình, cực đại hoặc đếm số bản ghi thỏa điều kiện, nếu mỗi bản ghi có thể ảnh hưởng đến kết quả thì thường phải đọc toàn bộ dữ liệu. Có thể xử lý tuần tự và chỉ giữ một số biến tích lũy, thay vì nạp toàn bộ tệp vào RAM.

Ví dụ, để tính tổng \(n\) số, thuật toán có thể giữ biến tổng hiện tại và đọc từng số một. Bộ nhớ phụ chỉ cần \(O(1)\) từ máy (bỏ qua bộ đệm I/O cố định), nhưng lượng dữ liệu phải đọc vẫn là \(\Theta(n)\) phần tử. Tiết kiệm bộ nhớ không làm biến mất chi phí đọc đầu vào.

Luồng dữ liệu cũng có thể vô hạn. Trong trường hợp đó, chương trình có thể tiếp tục xử lý từng phần tử và cập nhật kết quả tạm thời, nhưng không thể tuyên bố đã tính tổng của toàn bộ luồng nếu luồng không có tín hiệu kết thúc hoặc một điều kiện dừng hữu hạn.

## 4. Chi phí ghi đầu ra và cận dưới theo kích thước kết quả

Nếu yêu cầu bài toán là xuất rõ ràng \(m\) phần tử, chương trình phải tạo và ghi ít nhất lượng thông tin tương ứng với \(m\) phần tử. Trong mô hình mỗi phần tử đầu ra chiếm một số từ cố định, chi phí xuất kết quả có cận dưới \(\Omega(m)\) từ. Nếu đầu ra được mã hóa thành \(M_{\text{out}}\) byte, ít nhất phải phát ra \(M_{\text{out}}\) byte theo giao diện đầu ra đã chọn.

Ví dụ, một thuật toán nhận danh sách gồm \(n\) số và phải in tất cả số theo thứ tự tăng dần. Ngay cả khi phần tính toán có thể tạo ra thứ tự trong ít thao tác hơn, nó vẫn phải xuất \(n\) số. Vì vậy, thời gian toàn bộ có cận dưới tuyến tính theo kích thước đầu ra.

Đây là lý do nhiều thuật toán được mô tả theo **độ phức tạp phụ thuộc đầu ra**. Nếu cần tìm tất cả \(m\) lần xuất hiện của một mẫu trong văn bản dài \(n\), một thuật toán phải mất ít nhất \(\Omega(m)\) thời gian chỉ để báo cáo \(m\) vị trí, ngay cả khi việc tìm các vị trí đó rất hiệu quả. Thường ta biểu diễn chi phí dạng \(O(f(n)+m)\), trong đó \(f(n)\) là công việc tìm kiếm và \(m\) là số kết quả cần xuất.

Không phải mọi đầu ra có \(m\) mục đều cần \(m\) đơn vị dữ liệu vật lý. Nếu giao diện cho phép biểu diễn nén, một dãy lặp lại có thể được mô tả bằng một giá trị và số lần lặp. Khi ấy, cận dưới phải dựa trên kích thước của biểu diễn đầu ra bắt buộc, không dựa đơn thuần vào số mục logic. Hãy nêu rõ định dạng kết quả mà bài toán yêu cầu.

## 5. Mô hình I/O theo khối

Khi dữ liệu lớn hơn bộ nhớ chính, chi phí truyền dữ liệu giữa bộ nhớ trong và thiết bị lưu trữ thường quan trọng hơn số phép toán CPU. Mô hình I/O theo khối (còn gọi là mô hình bộ nhớ ngoài) mô tả việc truyền dữ liệu giữa hai mức lưu trữ:

- Bộ nhớ trong có dung lượng giới hạn \(M\) phần tử hoặc từ.
- Mỗi lần truyền giữa bộ nhớ trong và bộ nhớ ngoài chuyển một khối gồm tối đa \(B\) phần tử.
- Một lần đọc hoặc ghi một khối được tính là một phép I/O.

Nếu có \(N\) phần tử được lưu liên tục, việc đọc tuần tự toàn bộ dữ liệu cần:

\[
\left\lceil\frac{N}{B}\right\rceil
\]

lần đọc khối khi \(N>0\); nếu \(N=0\), không cần lần đọc nào. Vì vậy, với \(N>0\), số phép I/O là \(\Theta(1+N/B)\). Nếu cả đọc và ghi một lượng dữ liệu cùng cỡ \(N\), số phép I/O tuần tự vẫn có bậc \(\Theta(1+N/B)\), với hằng số phản ánh hai lượt truyền.

Ví dụ, nếu mỗi khối chứa 4.096 bản ghi và tệp có 1.000.000 bản ghi, số khối đọc là:

\[
\left\lceil\frac{1.000.000}{4.096}\right\rceil=245
\]

Thuật toán vẫn xử lý một triệu bản ghi, nhưng thiết bị có thể truyền chúng qua khoảng 245 lần I/O theo khối. Hai số đo mô tả hai cấp độ khác nhau: số phần tử được xử lý và số lần truyền khối.

### 5.1. Quét tuần tự và truy cập ngẫu nhiên

Quét tuần tự tận dụng việc các phần tử liên tiếp nằm trong cùng hoặc các khối kế tiếp. Nếu dữ liệu được bố trí liên tục, đọc \(N\) phần tử có chi phí xấp xỉ \(N/B\) lần I/O.

Truy cập ngẫu nhiên có thể cần một lần I/O cho mỗi khối được truy cập. Nếu mỗi lần truy cập rơi vào một khối khác nhau, đọc \(k\) phần tử có thể cần đến \(k\) lần I/O, ngay cả khi \(k\) nhỏ hơn nhiều so với tổng số phần tử. Vì vậy, hai thuật toán có cùng số lần truy cập logic vẫn có thể có chi phí I/O rất khác nhau tùy mẫu truy cập.

### 5.2. Vai trò của bộ nhớ trong

Dung lượng bộ nhớ trong \(M\) ảnh hưởng đến khả năng gom nhiều thao tác thành một lượt quét, sắp xếp trong bộ nhớ hoặc xử lý theo các lô. Nếu toàn bộ dữ liệu vừa trong RAM, thuật toán có thể chỉ cần đọc đầu vào một lần, sau đó thực hiện phần lớn công việc trong bộ nhớ. Nếu dữ liệu lớn hơn RAM, thuật toán có thể cần nhiều lượt đọc/ghi trung gian.

Mô hình I/O không thay thế mô hình RAM. Một phân tích đầy đủ có thể báo cáo cả số phép toán CPU và số phép I/O. Với ứng dụng bị giới hạn bởi thiết bị lưu trữ, số phép I/O thường là chỉ số quyết định hơn.

## 6. Ví dụ: lọc bản ghi từ một tệp lớn

Giả sử tệp có \(n\) bản ghi, mỗi bản ghi chiếm trung bình \(s\) byte. Ta cần xuất mọi bản ghi thỏa một điều kiện, và có \(m\) bản ghi phù hợp. Thuật toán quét tuần tự:

~~~text
Filter(input, output):
    while còn_bản_ghi(input):
        record = đọc_bản_ghi(input)
        if predicate(record):
            ghi_bản_ghi(output, record)
~~~

Giả sử mỗi lần kiểm tra điều kiện tốn \(O(1)\), bản ghi có kích thước cố định, và kết quả được ghi tường minh. Khi đó:

- Số bản ghi phải đọc: \(n\).
- Số lần kiểm tra điều kiện: \(n\).
- Số bản ghi phải ghi: \(m\).
- Số byte đầu vào xấp xỉ \(ns\); số byte đầu ra xấp xỉ \(ms\).

Trong mô hình RAM, phần xử lý và sao chép bản ghi có chi phí \(O(n+m)=O(n)\), vì \(m\leq n\). Trong mô hình I/O với khối đọc chứa \(B_{\text{in}}\) bản ghi và khối ghi chứa \(B_{\text{out}}\) bản ghi, số phép I/O tuần tự có dạng:

\[
O\left(
1+\frac{n}{B_{\text{in}}}
+\frac{m}{B_{\text{out}}}
\right)
\]

Khi \(n>0\), việc quét toàn bộ tệp tạo cận dưới \(\Omega(n/B_{\text{in}})\) lần đọc khối. Nếu phải ghi đủ \(m\) bản ghi, đầu ra tạo thêm cận dưới \(\Omega(m/B_{\text{out}})\) lần ghi khối khi \(m>0\). Các cận này dựa trên giả định đọc và ghi tuần tự theo khối.

Nếu chỉ có 10 bản ghi phù hợp trong một tệp một triệu bản ghi, thuật toán vẫn phải quét một triệu bản ghi khi không có chỉ mục hay thông tin phụ trợ. Số bản ghi đầu ra nhỏ giúp giảm chi phí ghi, nhưng không giảm lượng đầu vào cần đọc trong thiết kế quét tuần tự.

Nếu điều kiện lọc chỉ phụ thuộc vào một trường có chỉ mục, một truy vấn có thể truy cập trực tiếp những vùng liên quan và tránh quét toàn bộ tệp. Tuy nhiên, khi so sánh hai phương án, cần tính chi phí tạo, cập nhật và lưu chỉ mục, cũng như chi phí truy cập ngẫu nhiên.

## 7. Chi phí phân tích cú pháp và mã hóa

Đọc byte không đồng nghĩa dữ liệu đã sẵn sàng cho thuật toán. Đầu vào dạng CSV, JSON, XML hoặc văn bản có thể yêu cầu:

- Tìm ranh giới dòng, trường và dấu phân cách.
- Giải mã ký tự nhiều byte.
- Chuyển chuỗi thành số hoặc kiểu dữ liệu có cấu trúc.
- Kiểm tra cú pháp, kiểu, miền giá trị và ràng buộc.
- Cấp phát đối tượng hoặc cấu trúc dữ liệu để lưu kết quả phân tích.

Các bước này có chi phí CPU và bộ nhớ. Với dữ liệu văn bản có tổng \(N\) byte, một bộ phân tích cú pháp phải đọc các byte liên quan; nhiều bộ phân tích có thời gian tuyến tính theo \(N\) nếu mỗi byte được xử lý số lần hằng số. Tuy nhiên, chi phí cấp phát, xử lý chuỗi dài, kiểm tra số lớn hoặc xây dựng cây đối tượng có thể làm hằng số và lượng bộ nhớ tăng đáng kể.

Chiều ngược lại, khi ghi dữ liệu, chương trình có thể phải chuyển giá trị nội bộ thành văn bản, mã hóa ký tự, thêm dấu phân cách, dấu ngoặc hoặc thông tin định dạng. Định dạng đẹp, nén và mã hóa có thể tăng chi phí CPU dù số byte cuối cùng giảm.

Do đó, với ứng dụng xử lý dữ liệu, có thể đo riêng:

| Giai đoạn | Đại lượng có thể đo |
|---|---|
| Đọc | Byte, bản ghi hoặc khối đã đọc |
| Phân tích cú pháp | Byte đã phân tích, số trường, số đối tượng tạo ra |
| Tính toán | Phép toán cơ bản hoặc số bước |
| Mã hóa | Số phần tử và byte được tạo |
| Ghi | Byte, bản ghi hoặc khối đã ghi |

Việc tách các giai đoạn giúp xác định nút thắt. Nếu CPU dành phần lớn thời gian cho phân tích cú pháp, tối ưu phép cộng trong lõi thuật toán có thể không tạo ra thay đổi đáng kể cho thời gian toàn chương trình.

## 8. Bộ đệm, luồng dữ liệu và độ trễ

Bộ đệm gom nhiều thao tác đọc hoặc ghi nhỏ thành những lần truyền lớn hơn. Ví dụ, thay vì gửi từng byte qua hệ điều hành, thư viện có thể gom dữ liệu vào một vùng nhớ rồi ghi cả khối. Cách này giảm số lời gọi hệ thống và tận dụng truyền tuần tự.

Bộ đệm thay đổi cách thực hiện I/O, nhưng không xóa lượng dữ liệu phải truyền. Nếu đầu ra có \(N\) byte thì cuối cùng vẫn phải chuyển \(N\) byte qua giao diện đầu ra, trừ khi định dạng hoặc yêu cầu kết quả thay đổi. Bộ đệm chủ yếu giảm chi phí cố định của từng lần gọi và giúp thiết bị hoạt động hiệu quả hơn.

Đối với thiết bị hoặc dịch vụ mạng, cần phân biệt **độ trễ** và **băng thông**:

- Độ trễ là thời gian chờ cho một yêu cầu hoặc một lần truyền bắt đầu có kết quả.
- Băng thông là lượng dữ liệu có thể truyền trong một đơn vị thời gian.

Nếu truyền \(N\) byte qua một kết nối có băng thông hữu hiệu \(R\) byte/giây, thời gian truyền lý tưởng không thể nhỏ hơn khoảng \(N/R\), chưa tính độ trễ, giao thức, tắc nghẽn và xử lý hai đầu. Nhiều lần gửi các gói nhỏ có thể tốn nhiều thời gian hơn một số ít lần gửi gói lớn vì phải trả độ trễ lặp lại.

Với pipeline có các giai đoạn đọc, tính và ghi, nhiều giai đoạn có thể hoạt động đồng thời trên các lô dữ liệu khác nhau. Sau khi pipeline đầy, tốc độ xử lý dài hạn thường bị giới hạn bởi giai đoạn có thông lượng thấp nhất. Tuy nhiên, thời gian hoàn thành một lô đơn lẻ còn bao gồm thời gian đi qua các giai đoạn và thời gian khởi động, kết thúc pipeline.

## 9. Đọc và ghi có thể tạo ra cận dưới nào?

Khi lập luận về cận dưới, hãy bắt đầu từ đặc tả và mô hình truy cập:

**Cận dưới đọc đầu vào.** Nếu mỗi phần tử đều có thể làm thay đổi câu trả lời và không có chỉ mục, bản tóm tắt hoặc thông tin phụ trợ đáng tin cậy, thuật toán có thể phải quan sát mọi phần tử. Khi đó có cận \(\Omega(n)\) lần đọc phần tử, hoặc \(\Omega(N/B)\) lần đọc khối trong mô hình I/O tuần tự.

**Cận dưới ghi đầu ra.** Nếu yêu cầu phải xuất \(m\) phần tử tường minh, thuật toán cần ít nhất \(\Omega(m)\) thao tác xuất phần tử hoặc \(\Omega(M_{\text{out}})\) byte truyền theo định dạng đã quy định. Cận này vẫn tồn tại ngay cả khi tính toán kết quả gần như miễn phí.

**Cận dưới truyền dữ liệu.** Với một khối dữ liệu gồm \(N\) byte cần được chuyển qua một giao diện có băng thông hữu hạn \(R\), thời gian truyền không thể nhỏ hơn \(N/R\) trong mô hình truyền liên tục lý tưởng. Nếu có \(k\) yêu cầu độc lập, mỗi yêu cầu chịu độ trễ \(L\), chi phí độ trễ có thể tạo thành thành phần cỡ \(kL\), tùy khả năng chồng lấp.

Các cận dưới này có thể cộng hoặc kết hợp theo mô hình thực thi. Nếu đọc và ghi bắt buộc diễn ra tuần tự, cả hai giai đoạn đều góp vào thời gian. Nếu phần cứng cho phép chồng lấp, cận thời gian tường có thể bị chi phối bởi giai đoạn chậm hơn. Không được cộng hai cận thời gian độc lập một cách máy móc khi các giai đoạn có thể chạy đồng thời.

## 10. Cách báo cáo chi phí rõ ràng

Một báo cáo phân tích thuật toán xử lý dữ liệu nên nêu:

1. Đầu vào có bao nhiêu phần tử, bản ghi hoặc byte; có kích thước cố định hay biến đổi?
2. Thuật toán phải đọc tất cả dữ liệu hay có thể dừng sớm hoặc truy cập qua chỉ mục?
3. Đầu ra có bao nhiêu phần tử và bao nhiêu byte; có cần xuất tường minh từng phần tử không?
4. Mô hình đang dùng là RAM, mô hình bit, mô hình I/O theo khối hay mô hình mạng?
5. Chi phí phân tích cú pháp, mã hóa, cấp phát và truyền dữ liệu được tính ở đâu?
6. Đọc, tính và ghi được thực hiện tuần tự hay có thể chồng lấp?
7. Cận dưới nào đến từ yêu cầu bắt buộc của bài toán?

Ví dụ, thay vì chỉ viết “thuật toán chạy trong \(O(n)\)”, có thể báo cáo: “Thuật toán quét tuần tự \(n\) bản ghi, thực hiện \(O(1)\) công việc trên mỗi bản ghi và xuất \(m\) bản ghi phù hợp. Thời gian CPU là \(O(n+m)\); số I/O tuần tự là \(O(1+n/B_{\text{in}}+m/B_{\text{out}})\). Không có chỉ mục nên trong trường hợp tổng quát phải đọc toàn bộ \(n\) bản ghi.” Cách mô tả này giúp người đọc biết chính xác chi phí nào đã được tính.

## 11. Bài tập tự luyện

**Bài 1.** Một chương trình đọc tệp gồm \(n\) số nguyên, tính giá trị lớn nhất và chỉ in ra một số. Giả sử tệp không có chỉ mục và mọi số đều có thể là giá trị lớn nhất. Hãy nêu cận dưới về số phần tử cần đọc và số phần tử đầu ra.

**Gợi ý đáp án:** Trong trường hợp tổng quát, phải đọc đủ \(n\) số vì bất kỳ số chưa đọc nào cũng có thể lớn hơn các số đã thấy. Cận dưới đọc là \(\Omega(n)\) phần tử. Chỉ có một giá trị cực đại cần in, nên phần xuất kết quả cần \(\Omega(1)\) phần tử đầu ra. Nếu số nguyên có độ dài biến đổi, cần xét thêm số byte.

**Bài 2.** Một chương trình lọc \(n\) bản ghi và xuất \(m\) bản ghi phù hợp. Mỗi khối đọc chứa \(B_{\text{in}}\) bản ghi, mỗi khối ghi chứa \(B_{\text{out}}\) bản ghi. Hãy viết biểu thức cận trên cho số phép I/O khi đọc và ghi tuần tự.

**Gợi ý đáp án:** Số lần đọc là \(O(1+n/B_{\text{in}})\), số lần ghi là \(O(1+m/B_{\text{out}})\) khi xét riêng trường hợp có dữ liệu. Tổng số phép I/O có dạng \(O(1+n/B_{\text{in}}+m/B_{\text{out}})\). Nếu đầu vào hoặc đầu ra rỗng, phần tương ứng bằng 0; các số hạng hằng số được hiểu theo cách xử lý tệp rỗng.

**Bài 3.** Một chương trình gửi 10.000 thông điệp nhỏ qua mạng. Vì sao gom chúng thành các lô có thể giảm thời gian, dù tổng số byte không đổi?

**Gợi ý đáp án:** Gửi từng thông điệp có thể phải chịu độ trễ và chi phí giao thức cho từng lần gửi. Gom nhiều thông điệp thành một lô làm giảm số lần yêu cầu, nhờ đó giảm phần chi phí cố định và tận dụng băng thông tốt hơn. Tổng số byte vẫn phải truyền, nên phần thời gian do băng thông hữu hạn không tự biến mất.

## Kết luận

Đọc đầu vào và ghi đầu ra là những phần của chi phí thuật toán khi phạm vi phân tích bao gồm toàn bộ luồng dữ liệu. Nếu câu trả lời phụ thuộc vào mọi phần tử, việc quan sát dữ liệu tạo ra cận dưới đọc; nếu phải xuất một kết quả tường minh, kích thước kết quả tạo ra cận dưới ghi. Mô hình RAM, mô hình I/O theo khối và mô hình truyền mạng đo các tài nguyên khác nhau. Khi nêu rõ kích thước đầu vào, kích thước đầu ra, giả định truy cập và cách các giai đoạn được thực thi, ta có thể đánh giá đúng giới hạn của thuật toán và nhận ra phần chi phí thực sự cần tối ưu.
