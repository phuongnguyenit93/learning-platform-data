# Đồ thị phụ thuộc trong bảng tính và cơ chế tính lại

Trong bảng tính, người dùng nhập dữ liệu và viết công thức để mô tả quan hệ giữa các ô. Một ô có thể lấy giá trị từ nhiều ô khác; kết quả của nó lại được dùng trong các công thức tiếp theo. Khi một giá trị đầu vào thay đổi, ứng dụng phải xác định những ô nào bị ảnh hưởng và tính lại chúng theo thứ tự phù hợp.

Đồ thị phụ thuộc (dependency graph) là cấu trúc giúp bảng tính theo dõi các quan hệ đó. Mỗi ô hoặc biểu thức công thức được xem như một nút; cạnh có hướng biểu thị một ô cần giá trị từ ô khác. Từ đồ thị, engine có thể tìm các ô phụ thuộc trực tiếp và gián tiếp, xác định thứ tự tính toán, phát hiện tham chiếu vòng và tránh tính lại những phần không bị ảnh hưởng.

Đây là một ví dụ rõ ràng của lập trình khai báo. Người dùng mô tả công thức như B2 = A2 * 1.1 hoặc C2 = SUM(B2:B10); engine quản lý phụ thuộc và quyết định khi nào, theo thứ tự nào cần tính các công thức.

## 1. Công thức ô và quan hệ phụ thuộc

Một ô có thể chứa:

- Hằng số hoặc dữ liệu người dùng nhập.
- Công thức tính từ các ô khác.
- Giá trị được lấy từ tên đã định nghĩa, bảng hoặc trang tính khác.
- Công thức mảng hoặc công thức tạo ra một vùng kết quả.

Nếu công thức trong B2 tham chiếu A2, thì B2 phụ thuộc A2. Nếu C2 tham chiếu B2, C2 phụ thuộc gián tiếp A2.

Ví dụ:

| Ô | Nội dung | Ý nghĩa |
|---|---|---|
| A2 | 100 | Số lượng |
| A3 | 200 | Số lượng |
| B2 | =A2*5 | Thành tiền dòng 2 |
| B3 | =A3*5 | Thành tiền dòng 3 |
| C2 | =SUM(B2:B3) | Tổng thành tiền |

Quan hệ phụ thuộc:

~~~text
A2 -----> B2 ----+
                 |
                 v
                C2
                 ^
                 |
A3 -----> B3 ----+
~~~

C2 cần cả B2 và B3. B2 cần A2; B3 cần A3. Nếu A2 đổi, B2 và C2 bị ảnh hưởng. B3 không phụ thuộc A2 nên không cần tính lại chỉ vì A2 thay đổi.

### 1.1. Precedent và dependent

Trong thuật ngữ bảng tính:

- **Precedent** là ô được công thức tham chiếu.
- **Dependent** là ô chứa công thức sử dụng giá trị của ô khác.

Nếu B2 có công thức =A2*5:

- A2 là precedent của B2.
- B2 là dependent của A2.

Quan hệ này có hướng. Khi tìm công thức cần tính lại từ một ô thay đổi, engine đi theo chiều từ precedent tới dependent.

### 1.2. Phụ thuộc trực tiếp và gián tiếp

Giả sử:

~~~text
B2 = A2 * 5
C2 = B2 + 10
D2 = C2 * 1.08
~~~

B2 phụ thuộc trực tiếp A2; C2 phụ thuộc trực tiếp B2; D2 phụ thuộc trực tiếp C2. D2 phụ thuộc gián tiếp A2 qua B2 và C2.

Đồ thị giúp xác định toàn bộ chuỗi ảnh hưởng. Nếu A2 đổi, tập ô có thể cần tính lại là B2, C2 và D2.

## 2. Đồ thị phụ thuộc có hướng

Đồ thị phụ thuộc thường được mô hình hóa là đồ thị có hướng:

\[
G = (V, E)
\]

Trong đó:

- V là tập nút, thường đại diện cho ô, công thức hoặc biểu thức.
- E là tập cạnh có hướng.
- Cạnh A → B nghĩa là B cần giá trị của A.

Với đồ thị công thức không có tham chiếu vòng, cấu trúc này là DAG (Directed Acyclic Graph - đồ thị có hướng không chu trình).

### 2.1. Vì sao đồ thị thường là DAG?

Nếu không có tham chiếu vòng, một công thức chỉ phụ thuộc vào dữ liệu có thể tính trước nó. Engine có thể tìm thứ tự sao cho mọi precedent được tính trước dependent.

Ví dụ:

~~~text
A1 ---> B1 ---> C1
  \             ^
   \----------> |
~~~

Một thứ tự hợp lệ là A1, B1, C1. Nếu A1 và một ô đầu vào khác cùng là precedent của C1, cả hai cần có giá trị trước khi C1 được tính.

### 2.2. Không phải thứ tự hàng/cột là thứ tự tính toán

Bảng tính hiển thị ô theo hàng và cột, nhưng vị trí hiển thị không quyết định thứ tự tính. Một công thức ở hàng 100 có thể là precedent của công thức ở hàng 2. Engine phải theo đồ thị phụ thuộc thay vì quét đơn giản từ trái sang phải hoặc từ trên xuống dưới.

### 2.3. Đồ thị phụ thuộc khác với biểu đồ dữ liệu

Đồ thị phụ thuộc mô tả quan hệ cần thiết để tính công thức. Nó không nhất thiết biểu diễn luồng dữ liệu theo thời gian hoặc lịch sử chỉnh sửa. Một ô có thể có nhiều precedent; một precedent có thể có hàng nghìn dependent.

Đồ thị cũng có thể được lưu dưới dạng danh sách kề, chỉ mục ngược, cấu trúc khoảng hoặc biểu diễn nén. Không bắt buộc phải tạo một object riêng cho từng cạnh nếu workbook rất lớn.

## 3. Xây dựng đồ thị từ công thức

Để tạo đồ thị, engine cần hiểu công thức và xác định các tham chiếu.

Một quy trình điển hình:

1. Đọc nội dung công thức của ô.
2. Parse công thức thành cây biểu thức.
3. Tìm các tham chiếu ô, vùng, tên và trang tính.
4. Chuẩn hóa tham chiếu theo vị trí công thức.
5. Đăng ký cạnh precedent → dependent.
6. Ghi nhận metadata cần thiết để cập nhật đồ thị khi công thức thay đổi.

Ví dụ, công thức tại D5:

~~~text
=SUM(A1:A10) + B5 * C5
~~~

có các tham chiếu:

- Vùng A1:A10.
- Ô B5.
- Ô C5.

Nếu engine biểu diễn từng ô riêng, D5 có phụ thuộc vào A1, A2, ..., A10, B5 và C5. Với vùng lớn, việc lưu tất cả cạnh riêng có thể tốn bộ nhớ; engine có thể dùng cấu trúc khoảng để biểu diễn gọn hơn.

### 3.1. Tham chiếu tương đối, tuyệt đối và hỗn hợp

Trong bảng tính, tham chiếu có thể thay đổi khi sao chép công thức:

| Cú pháp | Ý nghĩa khi sao chép |
|---|---|
| A1 | Cột và hàng có thể dịch chuyển |
| $A$1 | Cố định cả cột A và hàng 1 |
| $A1 | Cố định cột A, hàng có thể dịch chuyển |
| A$1 | Cột có thể dịch chuyển, cố định hàng 1 |

Ví dụ, nếu công thức tại B2 là =A2*$F$1 rồi sao chép xuống B3, tham chiếu tương đối A2 trở thành A3, còn $F$1 giữ nguyên.

Engine cần phân giải tham chiếu dựa trên vị trí công thức và quy tắc tương đối/tuyệt đối. Nếu chỉ lưu chuỗi công thức mà không chuẩn hóa tham chiếu, việc cập nhật dependency khi sao chép hoặc chèn hàng/cột dễ sai.

### 3.2. Tham chiếu liên trang tính

Một công thức có thể tham chiếu ô ở sheet khác:

~~~text
=Sales!B2 * Rates!$C$1
~~~

Ô chứa công thức phụ thuộc vào Sales!B2 và Rates!C1. Khi một trong hai ô thay đổi, dependent cần được đánh dấu để tính lại.

Nếu workbook liên kết đến file bên ngoài, engine còn phải quản lý trạng thái dữ liệu ngoài: giá trị đã tải, phiên bản nguồn, thời điểm cập nhật và lỗi khi nguồn không khả dụng.

### 3.3. Named range và structured reference

Tên đã định nghĩa có thể trỏ đến một ô hoặc vùng. Structured reference trong bảng có thể mở rộng theo hàng mới. Engine cần phân giải tên về phạm vi dữ liệu thực tế và cập nhật phụ thuộc khi vùng được mở rộng, thu hẹp hoặc thay đổi định nghĩa.

Một tên có thể có workbook scope hoặc worksheet scope. Hai tên giống nhau ở hai phạm vi khác nhau phải được phân giải theo quy tắc ưu tiên của bảng tính.

## 4. Tính toán theo thứ tự topo

Với DAG, engine có thể dùng topological sort để tìm thứ tự mà mọi precedent được tính trước dependent.

Ví dụ:

~~~text
A1 ----> C1
B1 ----> C1
C1 ----> D1
~~~

Các thứ tự A1, B1, C1, D1 và B1, A1, C1, D1 đều hợp lệ nếu A1 và B1 độc lập.

Một thuật toán phổ biến là Kahn:

1. Tính số precedent chưa được xử lý của mỗi nút.
2. Đưa các nút có số precedent bằng 0 vào hàng đợi.
3. Lấy một nút ra, tính giá trị của nó.
4. Giảm số precedent chưa xử lý của các dependent.
5. Khi dependent không còn precedent chưa xử lý, đưa nó vào hàng đợi.
6. Lặp đến khi không còn nút sẵn sàng.

Nếu xử lý hết các nút thì đồ thị không có chu trình trong phần được xét. Nếu còn nút chưa xử lý, có thể tồn tại chu trình phụ thuộc.

Khi chỉ tính lại một tập ô dirty, engine có thể xét đồ thị con gồm các công thức dirty. Precedent nằm ngoài tập này được dùng từ giá trị đã cache; số precedent chưa xử lý chỉ tính các phụ thuộc dirty còn phải tính trong lượt hiện tại. Nếu không phân biệt hai nhóm, engine có thể chờ một ô không dirty dù giá trị của nó đã sẵn sàng.

### 4.1. Thứ tự topo không nhất thiết duy nhất

Nếu hai ô không phụ thuộc nhau, engine có thể tính theo thứ tự nào cũng được. Nhiều thứ tự topo có thể cho cùng kết quả.

Điều này tạo cơ hội chạy song song: khi nhiều nút cùng không còn precedent chưa tính, engine có thể đánh giá chúng đồng thời nếu hàm công thức và tài nguyên cho phép.

### 4.2. Calculation chain

Một số ứng dụng duy trì calculation chain hoặc thứ tự tính gần đây để tránh phải xây lại thứ tự từ đầu ở mỗi lần tính. Khi cấu trúc công thức thay đổi, chain có thể được cập nhật hoặc tái tạo.

Calculation chain là kế hoạch/thứ tự thực thi; dependency graph là mô hình quan hệ. Chúng liên quan nhưng không đồng nhất. Một thứ tự đã dùng trước đó có thể không còn hợp lệ sau khi người dùng sửa công thức.

## 5. Tính lại toàn bộ và tính lại gia tăng

Có hai chiến lược cơ bản.

**Full recalculation:** tính lại tất cả công thức trong workbook hoặc phạm vi được chọn. Cách này đơn giản về mặt đảm bảo nhất quán nhưng có thể tốn thời gian với workbook lớn.

**Incremental recalculation:** chỉ tính lại các công thức có thể bị ảnh hưởng bởi thay đổi. Cách này hiệu quả hơn nếu engine theo dõi dependency chính xác.

### 5.1. Ví dụ tính lại gia tăng

Giả sử:

~~~text
B2 = A2 * 5
B3 = A3 * 5
C2 = SUM(B2:B3)
D2 = C2 * 1.08
~~~

Khi A2 đổi:

- B2 bị ảnh hưởng trực tiếp.
- C2 bị ảnh hưởng vì dùng B2.
- D2 bị ảnh hưởng vì dùng C2.
- B3 không bị ảnh hưởng.

Engine chỉ cần đánh dấu và tính lại B2, C2, D2. B3 có thể giữ giá trị đã tính trước đó.

### 5.2. Dirty marking

Ô được xem là dirty khi giá trị công thức có thể không còn phù hợp với các precedent hiện tại. Khi người dùng thay đổi một ô:

1. Ghi nhận ô đầu vào đã đổi.
2. Tìm các dependent trực tiếp.
3. Đánh dấu dependent là dirty.
4. Tiếp tục lan truyền tới dependent gián tiếp.
5. Tính lại các ô dirty theo thứ tự hợp lệ.
6. Lưu kết quả mới và xóa trạng thái dirty sau khi tính thành công.

Có thể dùng hàng đợi và visited set để không xử lý lặp một ô nhiều lần khi nhiều đường phụ thuộc cùng dẫn đến nó.

### 5.3. Dirty propagation không có nghĩa mọi dependent đều phải tính ngay

Engine có thể đánh dấu các ô bị ảnh hưởng trước, rồi trì hoãn tính đến khi người dùng yêu cầu kết quả, workbook chuyển sang automatic calculation hoặc một dependent cần giá trị.

Đây là sự khác nhau giữa xác định vùng bị ảnh hưởng và thực sự thực thi công thức. Lazy recalculation có thể tiết kiệm công việc nếu nhiều ô dirty không được đọc trước lần tính tiếp theo.

## 6. Cập nhật đồ thị khi công thức thay đổi

Thay đổi giá trị đầu vào thường giữ nguyên cấu trúc dependency. Thay đổi công thức có thể làm thay đổi chính đồ thị.

Ví dụ:

~~~text
Trước: C2 = A2 + B2
Sau:   C2 = A2 + D2
~~~

Engine cần:

1. Gỡ cạnh B2 → C2.
2. Thêm cạnh D2 → C2.
3. Phân tích lại biểu thức C2.
4. Kiểm tra chu trình mới có thể xuất hiện.
5. Đánh dấu C2 và các dependent của C2 để tính lại.

Nếu chỉ thay giá trị B2, C2 không còn phụ thuộc B2 sau khi công thức đã được cập nhật.

### 6.1. Chèn và xóa hàng/cột

Khi chèn hoặc xóa hàng/cột, tham chiếu công thức có thể được điều chỉnh theo quy tắc của ứng dụng. Engine cần cập nhật:

- Địa chỉ ô.
- Tham chiếu tương đối và tuyệt đối.
- Named range.
- Vùng công thức.
- Dependency edges.
- Formula text hoặc biểu diễn đã parse.

Không nên chỉ thay chuỗi địa chỉ bằng phép tìm kiếm văn bản vì cùng một ký tự có thể xuất hiện trong tên sheet, chuỗi literal hoặc tên đã định nghĩa.

### 6.2. Sao chép công thức

Khi sao chép một công thức, các tham chiếu tương đối có thể dịch chuyển. Công thức mới cần được parse hoặc biến đổi biểu diễn tham chiếu, sau đó đăng ký dependency riêng cho ô đích.

Nếu sao chép công thức từ B2 sang B3, B2 = A2*5 có thể trở thành B3 = A3*5. Hai ô B2 và B3 có cấu trúc tương tự nhưng dependency khác nhau.

## 7. Phụ thuộc theo vùng và tối ưu bộ nhớ

Một công thức SUM(A1:A100000) có thể phụ thuộc vào một vùng rất lớn. Nếu lưu một cạnh cho mỗi ô, dependency graph có thể chiếm bộ nhớ đáng kể.

Một số cách biểu diễn:

- **Cạnh từng ô:** đơn giản, phù hợp vùng nhỏ hoặc workbook không quá lớn.
- **Nút vùng:** biểu diễn một vùng như một node, sau đó theo dõi các thay đổi giao với vùng đó.
- **Interval tree hoặc range index:** tìm nhanh các công thức có vùng tham chiếu chứa ô vừa thay đổi.
- **Biểu diễn nén:** lưu các dải liên tục hoặc mẫu tham chiếu lặp lại.

Không có cấu trúc nào tối ưu cho mọi loại workbook. Engine cần cân bằng chi phí xây dựng, cập nhật và truy vấn dependency.

### 7.1. Công thức theo cột hoặc toàn vùng

Tham chiếu cả cột có thể làm dependency rộng:

~~~text
=SUM(A:A)
~~~

Một thay đổi ở bất kỳ hàng nào trong cột A có thể ảnh hưởng công thức này. Với nhiều công thức tham chiếu toàn cột, việc theo dõi phụ thuộc và tính lại có thể tốn kém.

Nếu nghiệp vụ chỉ cần một vùng hữu hạn, dùng vùng rõ ràng hoặc Table/structured reference có thể giúp engine giới hạn phạm vi phụ thuộc tốt hơn.

### 7.2. Bảng và vùng tự mở rộng

Structured reference như tổng cột Amount trong một bảng có thể tự mở rộng khi thêm hàng. Dependency cần theo dõi cả thay đổi dữ liệu và thay đổi kích thước bảng.

Nếu thêm một hàng mới, công thức tổng có thể bị ảnh hưởng dù ô mới trước đó chưa tồn tại trong vùng. Đây là thay đổi cấu trúc cần cập nhật graph.

## 8. Tham chiếu động và phụ thuộc không tĩnh

Một số công thức xác định địa chỉ tham chiếu từ dữ liệu tại runtime. Ví dụ:

~~~text
=INDIRECT(A1)
~~~

Nếu A1 chứa chuỗi B5, công thức tham chiếu đến B5. Khi A1 đổi thành C7, precedent thực tế của công thức cũng đổi.

### 8.1. Khó khăn với dependency tĩnh

Parser có thể thấy hàm INDIRECT nhưng không biết trước địa chỉ cuối cùng nếu đối số được tính động. Engine phải đánh giá biểu thức để xác định tham chiếu thực tế hoặc đánh dấu công thức là có dependency động.

Các hàm tạo vùng động như OFFSET cũng có thể làm thay đổi vùng precedent theo giá trị đầu vào.

### 8.2. Theo dõi dependency động

Một chiến lược có thể là:

1. Đánh dấu công thức có tham chiếu động.
2. Khi đánh giá, phân giải địa chỉ hoặc vùng thực tế.
3. Cập nhật dependency tương ứng.
4. Nếu địa chỉ thay đổi, đánh dấu các dependent liên quan.
5. Kiểm tra chu trình sau khi cập nhật graph.

Một số engine có thể dùng chiến lược bảo thủ và tính lại rộng hơn khi dependency không thể xác định trước.

### 8.3. Chi phí và tính minh bạch

Tham chiếu động linh hoạt nhưng làm dependency khó phân tích tĩnh. Điều đó có thể làm giảm khả năng tính lại gia tăng, kiểm tra chu trình trước khi chạy và giải thích vì sao một ô bị ảnh hưởng.

Khi có thể, tham chiếu trực tiếp hoặc structured reference thường dễ theo dõi hơn. Chỉ dùng tham chiếu động khi thực sự cần tính linh hoạt đó.

## 9. Hàm volatile và phạm vi tính lại

Một số hàm được xem là volatile: giá trị có thể thay đổi ở mỗi chu kỳ tính lại ngay cả khi các ô đầu vào không đổi.

Ví dụ phổ biến trong các bảng tính:

- NOW hoặc TODAY phụ thuộc thời gian hiện tại.
- RAND tạo giá trị ngẫu nhiên.
- Trong Microsoft Excel, OFFSET và INDIRECT cũng được xem là volatile.

Danh sách hàm volatile và thời điểm refresh có thể khác theo ứng dụng và phiên bản.

### 9.1. Vì sao volatile ảnh hưởng hiệu năng?

Nếu một ô volatile được tính lại, các ô phụ thuộc vào nó có thể cũng cần tính lại. Nếu nhiều công thức phụ thuộc vào một hàm volatile, vùng tính lại có thể lan rộng dù người dùng chỉ sửa một ô không liên quan.

### 9.2. Kiểm soát volatile

- Hạn chế số lượng công thức volatile.
- Tách giá trị thời gian hoặc ngẫu nhiên thành một ô đầu vào chung nếu nghiệp vụ cho phép.
- Tránh lặp lại cùng phép tính volatile ở nhiều ô.
- Đo phạm vi recalculation sau khi sửa workbook.
- Cân nhắc tham chiếu tĩnh thay cho INDIRECT/OFFSET khi có thể.

Không phải lúc nào cũng nên loại bỏ volatile. Ví dụ bảng tính cần hiển thị thời gian hiện tại hoặc mô phỏng ngẫu nhiên có thể cần chúng. Cần hiểu rõ phạm vi tác động và cách refresh.

## 10. Tham chiếu vòng và chu trình

Tham chiếu vòng xảy ra khi một ô phụ thuộc trực tiếp hoặc gián tiếp vào chính nó.

Ví dụ:

~~~text
A1 = B1 + 1
B1 = A1 + 1
~~~

Đồ thị:

~~~text
A1 ----> B1
 ^        |
 |        v
 +--------+
~~~

Không có thứ tự topo nào để tính A1 và B1 theo cách thông thường vì mỗi ô cần giá trị của ô còn lại.

### 10.1. Phát hiện chu trình

Engine có thể phát hiện chu trình bằng:

- DFS với trạng thái chưa thăm/đang thăm/đã xong.
- Topological sort và kiểm tra số nút đã xử lý.
- Thuật toán tìm strongly connected components.

Một strongly connected component có nhiều nút hoặc một self-loop là vùng có chu trình. Engine có thể dùng nó để báo rõ nhóm ô tham chiếu vòng.

### 10.2. Xử lý mặc định

Nếu workbook không bật tính toán lặp, tham chiếu vòng thường tạo lỗi hoặc trạng thái circular reference. Engine cần chỉ ra các ô liên quan để người dùng sửa công thức.

Không nên âm thầm gán 0 hoặc giữ một giá trị cũ mà không thông báo, vì kết quả có thể bị hiểu nhầm là hợp lệ.

### 10.3. Iterative calculation

Một số ứng dụng cho phép bật iterative calculation để xử lý một số mô hình có vòng lặp. Engine lặp tính toán cho đến khi:

- Sai khác giữa hai vòng nhỏ hơn ngưỡng hội tụ (tolerance).
- Đạt số vòng lặp tối đa.
- Hoặc gặp lỗi/điều kiện dừng khác.

Ví dụ một mô hình số dư có thể phụ thuộc lẫn nhau qua công thức lãi. Việc lặp chỉ có ý nghĩa nếu công thức hội tụ và người dùng hiểu điều kiện dừng.

### 10.4. Hội tụ không được bảo đảm

Không phải mọi chu trình đều hội tụ. Công thức có thể dao động, tăng vô hạn hoặc phụ thuộc giá trị khởi tạo. Kết quả iterative calculation vì vậy phụ thuộc:

- Giá trị ban đầu.
- Thứ tự hoặc chiến lược cập nhật.
- Số vòng lặp tối đa.
- Tolerance.
- Tính chất toán học của hàm.

Khi dùng tính toán lặp, cần kiểm thử các trường hợp biên và hiển thị rõ trạng thái chưa hội tụ.

## 11. Công thức mảng và vùng tràn

Một công thức mảng có thể tạo nhiều kết quả từ một công thức. Trong các ứng dụng hỗ trợ dynamic arrays, một ô công thức có thể spill kết quả ra vùng ô bên cạnh hoặc bên dưới.

Ví dụ:

~~~text
=FILTER(A2:C100, C2:C100="ACTIVE")
~~~

Kết quả có thể chiếm một vùng có kích thước thay đổi. Dependency graph cần theo dõi:

- Các vùng đầu vào mà FILTER đọc.
- Ô công thức neo (anchor).
- Vùng spill hiện tại.
- Các công thức tham chiếu đến kết quả spill.
- Thay đổi kích thước vùng khi dữ liệu đầu vào thay đổi.

Nếu vùng spill bị chặn bởi dữ liệu khác, engine có thể trả lỗi thay vì ghi đè các ô đã có nội dung.

### 11.1. Kích thước kết quả có thể thay đổi

Khi số hàng thỏa điều kiện tăng hoặc giảm, vùng spill thay đổi. Những ô dependent tham chiếu đến vùng kết quả cần được cập nhật theo kích thước mới.

Đây là một dạng thay đổi cấu trúc dependency, không chỉ là thay đổi giá trị trong một ô cố định.

## 12. Tính lại tự động, thủ công và theo yêu cầu

Bảng tính có thể cung cấp các chế độ tính:

- **Automatic:** thay đổi đầu vào kích hoạt việc tính lại theo dependency.
- **Manual:** người dùng chủ động yêu cầu tính lại hoặc dùng lệnh refresh.
- **On demand/lazy:** engine chỉ tính công thức dirty khi kết quả được yêu cầu, tùy ứng dụng.

Tên và hành vi cụ thể khác nhau giữa các sản phẩm. Dù ở chế độ nào, engine vẫn cần theo dõi thay đổi và dependency để biết kết quả nào có thể đã cũ.

### 12.1. Full calculation và rebuild dependency

Có thể có các thao tác riêng:

- Tính lại công thức theo graph hiện có.
- Tính lại toàn bộ workbook.
- Xây lại dependency graph khi nghi ngờ graph hoặc calculation chain không còn nhất quán.

Tính lại toàn bộ không nhất thiết đồng nghĩa với xây lại graph. Một thao tác rebuild có thể cần parse lại công thức và phân giải tham chiếu.

### 12.2. Khi nào cần full recalculation?

Full recalculation có thể cần khi:

- Mở workbook với giá trị cache cũ hoặc thiếu.
- Thay đổi công thức hoặc cấu trúc diện rộng.
- Thay đổi hàm, add-in hoặc nguồn dữ liệu.
- Dependency động khiến vùng ảnh hưởng khó xác định.
- Kết quả không nhất quán do lỗi hoặc thay đổi từ bên ngoài.

Không nên dùng full recalculation sau mọi chỉnh sửa nếu graph có thể xác định chính xác vùng bị ảnh hưởng.

## 13. Tối ưu hiệu năng của cơ chế tính lại

Đồ thị phụ thuộc có thể rất lớn. Engine cần tối ưu cả lưu graph, lan truyền dirty state và thực thi công thức.

### 13.1. Chỉ tính phần bị ảnh hưởng

Tính lại gia tăng tránh đánh giá những công thức không phụ thuộc vào ô đã đổi. Đây thường là tối ưu quan trọng nhất trong workbook có nhiều công thức độc lập.

### 13.2. Gom thay đổi trước khi tính

Nếu người dùng dán dữ liệu vào một vùng lớn, engine có thể gom nhiều thay đổi rồi tính lại một lần. Nếu tính sau mỗi ô được ghi, cùng một dependent có thể bị tính đi tính lại nhiều lần.

### 13.3. Cache kết quả công thức

Engine thường giữ giá trị đã tính để hiển thị và dùng làm đầu vào cho dependent. Khi precedent không đổi và công thức không volatile, kết quả cache có thể được tái sử dụng.

Cache cần được vô hiệu hóa khi:

- Công thức thay đổi.
- Precedent thay đổi.
- Tham chiếu động phân giải sang vùng khác.
- Hàm volatile cần giá trị mới.
- Nguồn ngoài hoặc context liên quan thay đổi.

### 13.4. Tính song song

Các ô cùng sẵn sàng trong DAG có thể được tính song song nếu:

- Công thức không có tác dụng phụ không được kiểm soát.
- Hàm dùng trong công thức an toàn khi chạy đồng thời.
- Không có xung đột ghi vào cùng vùng spill hoặc trạng thái.
- Engine quản lý đúng việc công bố kết quả cho dependent.

Một hàm tùy chỉnh gọi API hoặc sửa workbook có thể không an toàn khi chạy song song. Engine cần phân loại hoặc giới hạn hàm như vậy.

### 13.5. Giảm dependency quá rộng

Các tham chiếu toàn cột, công thức volatile và nhiều công thức lặp lại cùng phép tính có thể mở rộng vùng dirty propagation. Có thể:

- Dùng vùng dữ liệu có giới hạn hoặc Table.
- Tách phép tính dùng chung vào một ô trung gian.
- Tránh gọi INDIRECT/OFFSET khi tham chiếu tĩnh đủ dùng.
- Giảm công thức phụ thuộc vào cả workbook nếu chỉ cần một vùng.
- Xóa các công thức không còn được sử dụng.

Tối ưu cấu trúc workbook cần cân bằng giữa khả năng đọc, khả năng bảo trì và hiệu năng.

## 14. Hàm tùy chỉnh, dữ liệu ngoài và tác dụng phụ

Một công thức có thể gọi hàm tùy chỉnh hoặc đọc dữ liệu ngoài. Khi đó, dependency không chỉ nằm trong các địa chỉ ô.

Ví dụ một hàm lấy tỷ giá từ dịch vụ ngoài phụ thuộc vào:

- Tham số tiền tệ.
- Nguồn dữ liệu bên ngoài.
- Thời điểm cập nhật.
- Trạng thái cache hoặc phiên bản dữ liệu.

Nếu nguồn tỷ giá thay đổi, các ô dùng tỷ giá cần được đánh dấu dirty dù không có ô nội bộ nào thay đổi.

### 14.1. Khai báo dependency ngoài

Một engine có thể yêu cầu hàm tùy chỉnh khai báo các nguồn phụ thuộc hoặc phát sự kiện invalidation khi dữ liệu ngoài thay đổi.

Nếu hàm tùy chỉnh âm thầm đọc trạng thái bên ngoài mà không khai báo, engine không thể biết khi nào kết quả cache đã cũ.

### 14.2. Công thức nên thuần

Hàm công thức thuần trả cùng kết quả với cùng đầu vào và không sửa trạng thái bên ngoài. Tính thuần giúp:

- Cache kết quả an toàn hơn.
- Đánh giá song song dễ hơn.
- Tính lại theo dependency dễ dự đoán.
- Kiểm thử đơn giản hơn.

Các thao tác như gửi email, ghi file hoặc cập nhật database nên được thực hiện qua macro, script hoặc workflow riêng với quyền và thứ tự rõ ràng. Không nên giấu side effect trong một hàm mà engine có thể gọi lại bất cứ lúc nào.

## 15. Giải thích vì sao một ô được tính lại

Người dùng thường cần biết tại sao một ô thay đổi sau khi sửa dữ liệu.

Engine hoặc công cụ hỗ trợ có thể cung cấp:

- Danh sách precedent trực tiếp của ô.
- Danh sách dependent trực tiếp.
- Chuỗi phụ thuộc từ ô đầu vào đến ô kết quả.
- Trạng thái dirty và lý do invalidation.
- Công thức hoặc vùng gây tham chiếu vòng.
- Nguồn ngoài hoặc hàm volatile làm kích hoạt recalculation.

Ví dụ:

~~~text
A2 changed
  -> B2 is dirty because B2 references A2
  -> C2 is dirty because C2 references B2
  -> D2 is dirty because D2 references C2
~~~

Giải thích được dependency giúp người dùng tìm công thức gây cập nhật ngoài dự kiến và giúp nhà phát triển chẩn đoán workbook chậm.

## 16. Kiểm thử đồ thị và cơ chế tính lại

Kiểm thử nên bao gồm tính đúng của graph, tính đúng của kết quả và hiệu năng cập nhật.

### 16.1. Kiểm thử xây dựng graph

- Công thức tham chiếu một ô tạo đúng cạnh.
- Công thức tham chiếu nhiều ô tạo đủ cạnh.
- Vùng tham chiếu được theo dõi đúng.
- Tham chiếu tuyệt đối/tương đối được phân giải đúng khi sao chép.
- Tham chiếu liên sheet và named range được xử lý đúng.
- Công thức động cập nhật dependency khi địa chỉ thay đổi.

### 16.2. Kiểm thử dirty propagation

- Thay đổi precedent đánh dấu dependent trực tiếp.
- Dependent gián tiếp cũng được đánh dấu.
- Ô không liên quan không bị đánh dấu.
- Nhiều đường phụ thuộc không khiến một ô bị xử lý lặp không cần thiết.
- Thay đổi công thức gỡ cạnh cũ và thêm cạnh mới.

### 16.3. Kiểm thử thứ tự và chu trình

- Precedent được tính trước dependent.
- Nhiều thứ tự topo cho cùng kết quả với các công thức thuần.
- Chu trình được phát hiện và chỉ rõ các ô liên quan.
- Iterative calculation dừng theo tolerance hoặc giới hạn vòng lặp.
- Chu trình không hội tụ được báo rõ.

### 16.4. Kiểm thử tính tương đương

Với cùng workbook và cùng đầu vào, so sánh:

- Kết quả sau full recalculation.
- Kết quả sau incremental recalculation.

Hai cách phải cho cùng giá trị và trạng thái lỗi theo hợp đồng của engine. Đây là phép kiểm thử quan trọng để phát hiện lỗi dirty propagation hoặc dependency graph.

### 16.5. Kiểm thử hiệu năng

- Đo số ô được đánh dấu dirty sau một chỉnh sửa nhỏ.
- Đo số công thức thực sự được tính lại.
- Đo thời gian xây graph và cập nhật graph.
- Đo bộ nhớ của dependency index.
- Đo ảnh hưởng của công thức volatile và tham chiếu toàn cột.
- Kiểm thử workbook lớn với nhiều dependent và vùng chồng lấn.

## 17. Quy trình xử lý một lần chỉnh sửa

Một lần người dùng thay đổi ô có thể được xử lý theo trình tự:

1. Ghi nhận giá trị hoặc công thức mới.
2. Nếu công thức thay đổi, parse lại và cập nhật dependency graph.
3. Xác định ô đầu vào hoặc công thức bị ảnh hưởng.
4. Lan truyền dirty state đến dependent trực tiếp và gián tiếp.
5. Xác định vùng tính lại và các chu trình liên quan.
6. Tạo thứ tự topo cho các nút có thể tính theo DAG.
7. Tính các ô dirty theo thứ tự; chạy song song các nhánh độc lập nếu an toàn.
8. Cập nhật cache và trạng thái dirty.
9. Hiển thị kết quả và diagnostics.

Nếu có tham chiếu vòng được phép tính lặp, vùng chu trình cần được xử lý theo cơ chế iterative calculation đã cấu hình thay vì đưa vào topological order thông thường.

## 18. Những lỗi thường gặp

**Tính lại theo thứ tự hàng/cột.** Vị trí hiển thị không phản ánh quan hệ phụ thuộc thực tế.

**Chỉ đánh dấu dependent trực tiếp.** Các dependent gián tiếp vẫn có thể giữ giá trị cũ.

**Không cập nhật graph khi công thức đổi.** Cạnh cũ còn tồn tại hoặc cạnh mới bị thiếu.

**Không phân biệt thay đổi giá trị và thay đổi cấu trúc.** Chèn hàng, sửa named range hoặc thay kích thước Table có thể làm thay đổi dependency.

**Giả định mọi công thức có dependency tĩnh.** INDIRECT, OFFSET và hàm tùy chỉnh có thể tạo tham chiếu động hoặc phụ thuộc ngoài.

**Bỏ qua hàm volatile.** Kết quả có thể cần tính lại dù các ô đầu vào thông thường không đổi.

**Tự động cho phép mọi chu trình.** Tham chiếu vòng có thể không hội tụ.

**Dùng cache mà không có invalidation chính xác.** Kết quả cũ được giữ lại sau khi precedent đổi.

**Chạy song song hàm có side effect.** Có thể gây race condition hoặc thay đổi kết quả quan sát được.

**Luôn full recalculation.** Workbook lớn có thể chậm dù chỉ một vùng nhỏ thay đổi.

## 19. Nhìn theo lập trình khai báo

Mỗi công thức mô tả quan hệ giữa một giá trị và các precedent của nó. Người dùng không cần viết chuỗi lệnh cập nhật mọi dependent. Engine xây đồ thị, theo dõi thay đổi, đánh dấu vùng bị ảnh hưởng và tính lại theo một thứ tự hợp lệ.

Đồ thị phụ thuộc làm rõ quan hệ dữ liệu; topological order bảo đảm precedent sẵn sàng trước dependent; incremental recalculation tránh tính lại phần không bị ảnh hưởng. Tham chiếu động, hàm volatile, dữ liệu ngoài và chu trình tạo ra những trường hợp đặc biệt cần được mô hình hóa rõ.

Thiết kế tốt cần bảo đảm full recalculation và incremental recalculation cho cùng kết quả, quản lý cache và invalidation chính xác, đồng thời tách công thức thuần khỏi thao tác có tác dụng phụ. Khi đó bảng tính vừa giữ được tính tương tác vừa có thể mở rộng đến workbook lớn.

## 20. Kết luận

Đồ thị phụ thuộc là nền tảng để bảng tính hiểu ô nào cần giá trị từ ô nào. Khi một ô thay đổi, engine lan truyền trạng thái dirty đến các dependent, tìm thứ tự tính hợp lệ và chỉ tính lại phần bị ảnh hưởng. Đồ thị không chu trình cho phép dùng topological sort và có thể tận dụng tính song song ở các nhánh độc lập.

Để cơ chế này chính xác, engine phải xử lý đúng tham chiếu tương đối/tuyệt đối, vùng, named range, liên sheet và thay đổi cấu trúc. Tham chiếu động, hàm volatile, dữ liệu ngoài và circular reference cần chính sách riêng. Kiểm thử so sánh full recalculation với incremental recalculation là cách quan trọng để xác minh rằng tối ưu không làm sai kết quả.
