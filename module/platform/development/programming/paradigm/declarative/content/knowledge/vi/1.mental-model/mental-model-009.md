# Lợi ích về biểu đạt ý định, tái sử dụng và tối ưu hóa

Lập trình khai báo giúp ta mô tả **kết quả cần có, quy tắc cần thỏa mãn hoặc trạng thái mong muốn**. Thay vì tự viết toàn bộ trình tự thao tác, ta giao phần lớn việc lựa chọn cách thực thi cho một engine, thư viện hoặc bộ giải. Cách tổ chức này đem lại ba lợi ích liên quan chặt chẽ: ý định của chương trình dễ đọc hơn, các quy tắc có thể dùng lại ở nhiều nơi và engine có thêm cơ hội chọn cách thực thi hiệu quả.

Ba lợi ích này không tự xuất hiện chỉ vì một đoạn mã có cú pháp khai báo. Chúng phụ thuộc vào việc ta mô hình hóa đúng bài toán, diễn đạt đủ rõ ngữ nghĩa và dùng một engine có khả năng thực thi phù hợp. Một truy vấn SQL khó hiểu vẫn có thể khó bảo trì; một DSL thiết kế kém vẫn có thể trói chặt người dùng; một pipeline khai báo chứa nhiều tác dụng phụ vẫn có thể khó tối ưu và khó kiểm thử.

## 1. Biểu đạt ý định rõ ràng hơn

### Mô tả điều cần đạt thay vì liệt kê mọi thao tác

Trong cách viết mệnh lệnh, người viết thường nêu từng bước: khởi tạo biến, duyệt phần tử, kiểm tra điều kiện, cập nhật kết quả và quyết định bước tiếp theo. Cách này hữu ích khi thứ tự thao tác là một phần quan trọng của thuật toán. Tuy nhiên, với nhiều bài toán dữ liệu, điều ta quan tâm trước hết là **tập kết quả thỏa mãn điều kiện nào**.

Ví dụ, yêu cầu nghiệp vụ là tìm các đơn hàng đã thanh toán trong tháng hiện tại, nhóm theo khách hàng và tính tổng giá trị. SQL cho phép diễn đạt trực tiếp yêu cầu đó:

```sql
SELECT customer_id, SUM(total_amount) AS revenue
FROM orders
WHERE status = 'PAID'
  AND paid_at >= :start_date
  AND paid_at <  :end_date
GROUP BY customer_id
ORDER BY revenue DESC;
```

Đọc truy vấn, ta có thể nhận ra các điều kiện lọc, phép nhóm và thứ tự kết quả. Ta không cần tự viết vòng lặp để duyệt từng đơn hàng, cấu trúc dữ liệu trung gian để gom nhóm hay thuật toán sắp xếp. Cơ sở dữ liệu chịu trách nhiệm chọn cách thực hiện những thao tác đó sao cho vẫn giữ đúng ý nghĩa truy vấn.

Ứng dụng truyền `:start_date` và `:end_date` tương ứng với đầu tháng và đầu tháng kế tiếp theo múi giờ nghiệp vụ đã thống nhất. Dùng khoảng nửa mở `[start_date, end_date)` giúp tránh bỏ sót bản ghi ở phần cuối ngày cuối tháng khi cột thời gian có độ chính xác khác nhau.

Điều này giúp mã gần với ngôn ngữ của bài toán. Khi yêu cầu thay đổi, chẳng hạn chỉ lấy khách hàng có doanh thu vượt một ngưỡng, ta có thể bổ sung điều kiện `HAVING` để thể hiện quy tắc ở đúng vị trí:

```sql
HAVING SUM(total_amount) > 10000000
```

Người đọc tập trung vào điều kiện nghiệp vụ thay vì phải lần theo các biến và nhánh điều khiển để suy ra kết quả cuối cùng.

### Ý định vẫn có thể được biểu đạt trong nhiều hình thức

Lập trình khai báo không chỉ là SQL. Các hình thức thường gặp gồm:

- **Java Stream:** mô tả chuỗi biến đổi dữ liệu như lọc, ánh xạ và gom nhóm. Các thao tác trung gian tạo thành pipeline; thao tác kết thúc mới kích hoạt việc xử lý.
- **Logic và ràng buộc:** mô tả các mệnh đề phải đúng hoặc các điều kiện mà lời giải phải thỏa mãn. Bộ giải tìm một nghiệm phù hợp.
- **DSL (Domain-Specific Language):** cung cấp cú pháp gần với một lĩnh vực, chẳng hạn quy tắc tính giá, điều kiện phê duyệt hoặc truy vấn tìm kiếm.
- **Cấu hình trạng thái mong muốn:** khai báo trạng thái hệ thống cần đạt, để một controller hoặc engine đối chiếu với trạng thái thực tế và điều chỉnh.

Ví dụ Java Stream sau diễn đạt ý định lấy tên các đơn hàng có giá trị lớn hơn ngưỡng, rồi sắp xếp tên:

```java
List<String> names = orders.stream()
    .filter(order -> order.totalAmount() > threshold)
    .map(Order::customerName)
    .sorted()
    .toList();
```

Chuỗi `filter` → `map` → `sorted` cho thấy rõ các phép biến đổi dữ liệu. Vòng lặp nội bộ và cách quản lý phần tử được thư viện đảm nhiệm. Dù vậy, pipeline vẫn phải tuân theo ngữ nghĩa của từng thao tác: `sorted` cần sắp xếp kết quả, còn `filter` phải giữ lại đúng các phần tử thỏa điều kiện.

Trong bài toán lập lịch, ta có thể mô tả rằng mỗi công việc phải được gán cho một nhân viên đủ kỹ năng, một nhân viên không thể nhận hai công việc trùng thời gian và mọi công việc đều phải được phân công. Ta đang mô tả điều kiện của một lịch hợp lệ. Bộ giải có thể thử nhiều phương án và trả về một phương án thỏa mãn, thay vì buộc người viết phải chỉ định thứ tự thử từng nhân viên.

### Vì sao biểu đạt ý định giúp bảo trì?

Khi mã thể hiện trực tiếp quy tắc, người đọc dễ trả lời ba câu hỏi: đầu vào là gì, điều kiện nào được áp dụng và kết quả cần có là gì. Điều này hữu ích khi:

1. **Rà soát yêu cầu:** có thể đối chiếu từng điều kiện trong mã với quy tắc nghiệp vụ.
2. **Thay đổi chính sách:** thường chỉ cần sửa biểu thức, truy vấn hoặc tập ràng buộc liên quan.
3. **Trao đổi giữa các vai trò:** chuyên gia dữ liệu, lập trình viên và người phụ trách nghiệp vụ có thể cùng thảo luận trên một biểu diễn gần với bài toán.

Tuy nhiên, ý định chỉ rõ ràng khi ngữ nghĩa được xác định đủ. Một điều kiện như “đơn hàng gần đây” còn mơ hồ nếu không nói rõ mốc thời gian, múi giờ và cách xử lý giá trị ngày bị thiếu. Cú pháp ngắn không thay thế cho đặc tả chính xác.

## 2. Tái sử dụng quy tắc và kết hợp các thành phần

### Tách quy tắc khỏi nơi sử dụng

Khi quy tắc được biểu diễn thành một truy vấn, hàm, predicate, constraint hoặc cấu hình có cấu trúc, ta có thể đặt nó ở một nơi có tên rõ ràng rồi dùng lại tại nhiều điểm.

Ví dụ, một ứng dụng có thể định nghĩa truy vấn hoặc view `paid_orders` để chuẩn hóa cách hiểu về đơn hàng đã thanh toán. Báo cáo doanh thu, màn hình chăm sóc khách hàng và tác vụ đối soát có thể dựa trên cùng định nghĩa đó. Nếu chính sách xác định đơn hàng hợp lệ thay đổi, nhóm phát triển có một nơi trung tâm để xem xét cập nhật.

Trong Java, predicate có thể được đặt thành hàm dùng chung:

```java
Predicate<Order> isHighValue =
    order -> order.totalAmount() >= 10_000_000;

List<Order> highValueOrders = orders.stream()
    .filter(isHighValue)
    .toList();

long highValueCount = orders.stream()
    .filter(isHighValue)
    .count();
```

Hai luồng xử lý dùng chung một định nghĩa điều kiện. Nếu điều kiện được sửa, cả hai nơi tiếp tục sử dụng cùng quy tắc. Trong thực tế, ta nên đặt tên và phạm vi của predicate sao cho người đọc hiểu được ngữ nghĩa, đồng thời tránh để một hàm dùng chung phụ thuộc vào trạng thái thay đổi khó quan sát.

Với hệ thống dựa trên ràng buộc, một bộ quy tắc như “nhân viên phải có chứng chỉ phù hợp” hoặc “hai công việc không được chiếm cùng một tài nguyên trong cùng thời điểm” có thể được áp dụng cho nhiều bộ dữ liệu lập lịch. Với DSL, một biểu thức chính sách như `customer.isActive AND order.amount <= customer.creditLimit` có thể được đánh giá ở nhiều luồng nghiệp vụ, miễn là các luồng đó thống nhất về ý nghĩa các trường và toán tử.

### Kết hợp các thành phần nhỏ

Tái sử dụng không chỉ là sao chép cùng một quy tắc. Một lợi ích quan trọng hơn là có thể kết hợp các thành phần có trách nhiệm nhỏ thành một biểu thức lớn hơn.

Chẳng hạn, trong Java Stream, các phép lọc có thể được kết hợp:

```java
Predicate<Order> isPaid = order -> order.status() == Status.PAID;
Predicate<Order> isLarge = order -> order.totalAmount() >= threshold;

Predicate<Order> reportable = isPaid.and(isLarge);

List<Order> result = orders.stream()
    .filter(reportable)
    .toList();
```

Mỗi predicate biểu đạt một quy tắc có thể hiểu và kiểm thử riêng. Biểu thức `and` kết hợp chúng thành điều kiện cho báo cáo. Cách phân rã này làm giảm việc lặp lại logic và giúp thay đổi một quy tắc mà không phải sửa tất cả nơi sử dụng.

Trong SQL, view, CTE và các hàm có thể tạo ra các đơn vị truy vấn có tên. Trong hệ thống ràng buộc, các nhóm constraint có thể được ghép lại thành mô hình lớn hơn. Trong cấu hình, các module hoặc template giúp chuẩn hóa những phần trạng thái thường xuất hiện cùng nhau.

### Giới hạn của tái sử dụng

Tái sử dụng chỉ có ích khi các nơi sử dụng thực sự chia sẻ cùng một ý nghĩa. Hai quy tắc có tên giống nhau nhưng khác cách tính, khác múi giờ hoặc khác cách xử lý dữ liệu thiếu không nên bị ép dùng chung một định nghĩa.

Một số dấu hiệu cho thấy việc trừu tượng hóa đang đi quá xa:

- Thành phần dùng chung có quá nhiều tham số hoặc cờ boolean để phục vụ các trường hợp không liên quan.
- Người đọc phải mở nhiều lớp định nghĩa mới hiểu được một điều kiện đơn giản.
- Thay đổi nhỏ ở một quy tắc gây ảnh hưởng ngoài dự kiến tới nhiều luồng nghiệp vụ.
- Thành phần dùng chung che giấu trạng thái hoặc tác dụng phụ khiến kết quả phụ thuộc vào thứ tự gọi.

Hãy tái sử dụng phần ngữ nghĩa thực sự ổn định. Nếu hai quy tắc chỉ giống nhau về cú pháp nhưng khác ý nghĩa, tách riêng thường dễ bảo trì hơn.

## 3. Tạo cơ hội tối ưu hóa cho engine

### Engine có thể nhìn thấy nhiều hơn một bước đơn lẻ

Trong cách viết mệnh lệnh, người lập trình thường chọn thứ tự vòng lặp, cấu trúc dữ liệu và thuật toán. Những quyết định đó có thể rất hiệu quả, nhưng cũng có thể khiến chương trình bị ràng buộc vào một cách thực hiện cụ thể.

Với biểu thức khai báo, engine thường nhận được một mô tả có cấu trúc về mục tiêu và các phép toán. Tùy công nghệ, engine có thể phân tích toàn bộ hoặc một phần biểu thức, ước lượng chi phí và chọn kế hoạch thực thi phù hợp.

Ví dụ, với truy vấn SQL, bộ tối ưu hóa có thể cân nhắc:

- Đẩy điều kiện lọc xuống gần nguồn dữ liệu để giảm số dòng phải xử lý.
- Chọn thứ tự kết hợp bảng dựa trên kích thước ước lượng và thống kê dữ liệu.
- Dùng chỉ mục nếu điều kiện truy vấn phù hợp.
- Chọn thuật toán join hoặc cách thực hiện phép nhóm phù hợp với dữ liệu và tài nguyên.

Người viết truy vấn nêu điều kiện và kết quả mong muốn; cơ sở dữ liệu quyết định kế hoạch cụ thể. Cùng một truy vấn có thể được thực thi bằng các kế hoạch khác nhau trên hai phiên bản cơ sở dữ liệu hoặc hai phân bố dữ liệu khác nhau mà vẫn phải giữ nguyên kết quả theo ngữ nghĩa SQL.

### Tối ưu hóa trong các mô hình khác

Các engine khác nhau có cơ chế tối ưu khác nhau:

| Mô hình | Cơ hội tối ưu hóa | Điều cần lưu ý |
|---|---|---|
| SQL | Đẩy điều kiện lọc, đổi thứ tự join, chọn chỉ mục và thuật toán thực thi | Phụ thuộc thống kê, chỉ mục, phân bố dữ liệu và kế hoạch thực tế |
| Java Stream | Thực thi lười các thao tác trung gian, kết hợp pipeline và dừng sớm khi thao tác kết thúc cho phép | Không phải mọi pipeline đều chạy song song hoặc nhanh hơn vòng lặp |
| Logic/ràng buộc | Lan truyền ràng buộc, loại sớm nhánh không thể có nghiệm, chọn heuristic tìm kiếm | Chất lượng mô hình và độ khó bài toán ảnh hưởng mạnh đến thời gian giải |
| Desired state/configuration | Controller so sánh trạng thái thực tế với trạng thái mong muốn, chỉ điều chỉnh phần cần thiết | Hiệu quả phụ thuộc cơ chế reconcile, khả năng quan sát và tính lặp an toàn |

Với Java Stream, các thao tác trung gian như `filter` và `map` thường không xử lý dữ liệu ngay khi được khai báo. Chúng được thực thi khi có thao tác kết thúc như `toList`, `count` hoặc `findFirst`. Điều này cho phép pipeline tránh tạo một số cấu trúc trung gian và cho phép các thao tác ngắn mạch dừng sớm khi đã đủ kết quả. Tuy nhiên, không nên suy ra rằng mọi chuỗi Stream đều được tối ưu giống một truy vấn SQL: thư viện chỉ có thể áp dụng những tối ưu phù hợp với ngữ nghĩa của các thao tác đã khai báo.

Với bài toán ràng buộc, khi một biến được gán giá trị, bộ giải có thể suy ra các giá trị khác không còn hợp lệ và loại bỏ chúng khỏi miền tìm kiếm. Nếu một nhánh chắc chắn vi phạm điều kiện, bộ giải có thể dừng khám phá nhánh đó. Mô hình ràng buộc tốt giúp bộ giải có thêm thông tin để thu hẹp không gian tìm kiếm.

Với cấu hình trạng thái mong muốn, người vận hành khai báo chẳng hạn ứng dụng cần ba bản sao. Controller quan sát số bản sao thực tế và tạo hoặc loại bỏ tài nguyên để đưa hệ thống về trạng thái mong muốn. Cách này cho phép controller quyết định các thao tác cần thiết dựa trên trạng thái hiện tại, thay vì yêu cầu người vận hành tự viết lại toàn bộ trình tự mỗi lần trạng thái lệch.

### Tối ưu hóa không phải phép màu

Khai báo ý định tạo điều kiện cho tối ưu hóa, nhưng không đảm bảo chương trình tự động nhanh. Engine bị giới hạn bởi thông tin nó có, thuật toán triển khai và tài nguyên hệ thống.

Ví dụ, một truy vấn SQL có thể chậm nếu thiếu chỉ mục phù hợp, thống kê đã cũ hoặc điều kiện lọc không chọn lọc. Một pipeline Stream có thể tốn bộ nhớ khi phải sắp xếp toàn bộ dữ liệu. Một bài toán constraint có thể có không gian tìm kiếm rất lớn. Một controller có thể liên tục điều chỉnh qua lại nếu trạng thái mong muốn không ổn định hoặc các thành phần khác liên tục ghi đè lẫn nhau.

Vì vậy, cần kiểm tra bằng chứng thực tế: kế hoạch thực thi và số liệu truy vấn, thời gian và lượng cấp phát của pipeline, thời gian giải cùng số nhánh tìm kiếm, hoặc độ trễ hội tụ của controller. Không nên đánh giá hiệu năng chỉ dựa trên việc cú pháp trông ngắn gọn hơn.

## 4. Ba lợi ích hỗ trợ lẫn nhau như thế nào?

Ba lợi ích tạo thành một chuỗi giá trị:

1. **Biểu đạt ý định** làm rõ quy tắc và kết quả cần đạt.
2. **Tái sử dụng** giúp cùng một quy tắc được áp dụng nhất quán ở nhiều nơi và được kết hợp với các quy tắc khác.
3. **Tối ưu hóa** cho phép engine lựa chọn cách thực thi dựa trên biểu thức có cấu trúc, thay vì chỉ nhìn thấy các thao tác rời rạc.

Ví dụ, một hệ thống báo cáo doanh thu có thể định nghĩa rõ “đơn hàng hợp lệ”, tái sử dụng định nghĩa đó cho nhiều báo cáo, rồi để cơ sở dữ liệu chọn kế hoạch truy vấn phù hợp. Nếu mỗi báo cáo tự viết lại điều kiện theo cách riêng, kết quả có thể không nhất quán và việc tối ưu phải được xem xét ở nhiều nơi.

| Lợi ích | Câu hỏi giúp đánh giá | Dấu hiệu đạt được |
|---|---|---|
| Biểu đạt ý định | Người đọc có hiểu điều kiện và kết quả mà không phải lần theo nhiều bước không? | Quy tắc hiện rõ trong truy vấn, biểu thức, constraint hoặc cấu hình |
| Tái sử dụng | Quy tắc có được định nghĩa một lần và dùng nhất quán ở các nơi có cùng ngữ nghĩa không? | Thành phần có tên, phạm vi rõ, ít sao chép logic |
| Tối ưu hóa | Engine có đủ thông tin để chọn cách thực thi phù hợp không? | Có kế hoạch hoặc cơ chế thực thi thích nghi và có số liệu kiểm chứng |

## 5. Cách áp dụng trong một bài toán thực tế

Khi chuyển một phần chương trình sang phong cách khai báo, có thể tiến hành theo các bước sau:

### Bước 1: Xác định kết quả và quy tắc

Viết yêu cầu bằng ngôn ngữ nghiệp vụ trước khi chọn cú pháp. Xác định đầu vào, kết quả, điều kiện bắt buộc, điều kiện ưu tiên và các trường hợp biên. Với dữ liệu, cần làm rõ cách xử lý giá trị null, bản ghi trùng, thứ tự và múi giờ. Với ràng buộc, cần phân biệt điều kiện bắt buộc với mục tiêu tối ưu, chẳng hạn “không trùng lịch” là bắt buộc còn “giảm thời gian di chuyển” có thể là mục tiêu.

### Bước 2: Chọn biểu diễn phù hợp

Chọn SQL cho truy vấn và biến đổi dữ liệu quan hệ; Stream cho pipeline xử lý tập hợp trong Java; logic hoặc constraint khi cần tìm nghiệm thỏa nhiều điều kiện; DSL khi một lĩnh vực cần ngôn ngữ quy tắc có cấu trúc; cấu hình desired state khi cần mô tả trạng thái hệ thống để một controller duy trì.

Không nên chọn một công nghệ chỉ vì nó có cú pháp khai báo. Hãy xét dữ liệu, quy mô, ngữ nghĩa, khả năng quan sát, kỹ năng vận hành và hệ sinh thái đang dùng.

### Bước 3: Tách và đặt tên quy tắc có thể dùng chung

Đưa các điều kiện ổn định thành view, hàm, predicate, constraint hoặc module cấu hình có tên rõ ràng. Giữ mỗi thành phần tập trung vào một ý nghĩa. Định nghĩa tham số và phạm vi dữ liệu tường minh để tránh phụ thuộc ngầm vào trạng thái bên ngoài.

### Bước 4: Giữ ngữ nghĩa dễ dự đoán

Hạn chế tác dụng phụ trong các biểu thức biến đổi dữ liệu. Với Java Stream, tránh sửa một danh sách dùng chung bên trong `map` hoặc `filter`; hãy để pipeline tạo kết quả và thực hiện thao tác ghi ở ranh giới được kiểm soát. Với SQL, hiểu rõ transaction, mức cô lập, null và thứ tự kết quả. Với controller, thiết kế thao tác điều chỉnh có thể lặp lại an toàn và không gây dao động.

### Bước 5: Kiểm thử kết quả và đo cách thực thi

Kiểm thử quy tắc với dữ liệu bình thường, dữ liệu biên và dữ liệu không hợp lệ. Có thể so sánh kết quả với một cách triển khai tham chiếu đã được kiểm chứng. Đo hiệu năng trên dữ liệu có quy mô và phân bố gần thực tế; xem kế hoạch truy vấn, thời gian pipeline, thời gian bộ giải hoặc thời gian hội tụ tùy công nghệ. Nếu kết quả không đúng, sửa mô hình hoặc đặc tả trước khi tìm cách tối ưu.

## 6. Những hiểu lầm thường gặp

**“Khai báo nghĩa là không có thuật toán.”** Không đúng. Engine vẫn chạy thuật toán. Khác biệt nằm ở việc người viết mô tả mục tiêu hoặc quan hệ, còn engine chịu trách nhiệm chọn một phần trình tự thực thi.

**“Mã khai báo luôn ngắn và dễ hiểu.”** Không đúng. Một truy vấn lồng nhiều tầng, một DSL quá phức tạp hoặc một cấu hình có nhiều tham chiếu gián tiếp vẫn khó đọc. Chất lượng phụ thuộc vào cách mô hình hóa và thiết kế ngôn ngữ.

**“Có thể tái sử dụng mọi quy tắc giống cú pháp.”** Không đúng. Chỉ nên dùng chung khi ngữ nghĩa và các giả định liên quan thực sự giống nhau.

**“Engine sẽ tự tìm ra cách nhanh nhất.”** Không đúng. Engine chọn kế hoạch trong phạm vi thuật toán và thông tin sẵn có; kế hoạch đó có thể chưa tối ưu. Cần đo và quan sát trong môi trường thực tế.

**“Khai báo loại bỏ tác dụng phụ.”** Không đúng. Một chương trình khai báo vẫn có thể đọc hoặc ghi trạng thái, gọi dịch vụ bên ngoài hay phụ thuộc vào thời điểm thực thi. Ta cần xác định rõ ranh giới tác dụng phụ và kiểm soát chúng.

## 7. Tự kiểm tra mức độ hiểu

1. Một yêu cầu “lấy các giao dịch hợp lệ và tính tổng theo tài khoản” được biểu đạt bằng SQL. Phần nào là ý định của người viết và phần nào do cơ sở dữ liệu quyết định?
2. Hai màn hình cùng dùng quy tắc xác định khách hàng đủ điều kiện nhận ưu đãi. Vì sao đặt quy tắc vào một predicate hoặc dịch vụ chính sách có thể giảm sai khác giữa hai màn hình?
3. Vì sao pipeline Java Stream có thể trì hoãn xử lý đến thao tác kết thúc? Điều đó tạo ra cơ hội tối ưu nào?
4. Một mô hình constraint không tìm được nghiệm. Cần phân biệt trường hợp mô hình thật sự vô nghiệm với trường hợp bộ giải chưa tìm được nghiệm trong giới hạn thời gian như thế nào?
5. Một truy vấn khai báo dễ đọc nhưng chạy chậm. Những bằng chứng nào cần xem trước khi kết luận nguyên nhân?

Khi trả lời, hãy luôn nối ba góc nhìn: **quy tắc được biểu đạt ra sao, quy tắc được dùng lại ở đâu và engine thực thi nó như thế nào**. Đó là cách đánh giá lợi ích thực tế của lập trình khai báo thay vì chỉ nhìn vào hình thức cú pháp.
