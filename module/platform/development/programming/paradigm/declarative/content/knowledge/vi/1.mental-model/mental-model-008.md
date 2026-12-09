# Vì sao cú pháp ngắn, lambda hoặc chuỗi lời gọi chưa đủ để kết luận?

Một đoạn mã có thể rất ngắn nhưng vẫn mô tả từng bước phải chạy. Một đoạn mã dài có thể chỉ khai báo dữ liệu cần lấy, các điều kiện phải thỏa hoặc trạng thái cuối cùng cần đạt. Lambda, lời gọi hàm nối tiếp và cú pháp dạng DSL cũng xuất hiện trong cả hai kiểu lập trình.

Vì vậy, không thể kết luận một đoạn mã là khai báo (declarative) chỉ bằng cách nhìn độ dài, dấu mũi tên, dấu chấm nối tiếp hay tên thư viện. Cần xem **đoạn mã đang diễn đạt điều gì, ai quyết định cách thực thi và hợp đồng của môi trường chạy cho phép những gì**.

## Phân biệt bằng ý nghĩa và quyền điều khiển

Lập trình mệnh lệnh (imperative) mô tả các thao tác và trình tự thực hiện để đi đến kết quả: gán giá trị, lặp, rẽ nhánh, gọi hành động, cập nhật trạng thái. Lập trình khai báo mô tả kết quả mong muốn, quan hệ, điều kiện hoặc quy tắc; một engine hay runtime diễn giải mô tả đó và quyết định cách thực hiện trong phạm vi hợp đồng đã định.

| Câu hỏi | Dấu hiệu thiên về mệnh lệnh | Dấu hiệu thiên về khai báo |
|---|---|---|
| Mã đang nói điều gì? | “Làm bước A, rồi B, rồi C.” | “Tìm các phần tử thỏa điều kiện này.” |
| Ai quyết định trình tự? | Người viết chỉ định phần lớn trình tự. | Engine/runtime chọn kế hoạch thực thi phù hợp. |
| Điều gì được mô tả? | Các thao tác và cập nhật trạng thái. | Kết quả, quan hệ, ràng buộc hoặc trạng thái mong muốn. |
| Có thể thay đổi cách thực thi không? | Thay đổi trình tự có thể làm đổi hành vi. | Engine có thể tối ưu hoặc sắp xếp lại nếu vẫn giữ đúng ngữ nghĩa đã cam kết. |

Đây là hai cách diễn đạt, không phải hai chiếc hộp tuyệt đối. Một chương trình có thể kết hợp chúng: phần ngoài khai báo một luồng dữ liệu, còn hàm được truyền vào lại thực hiện thao tác có trạng thái. Khi phân loại, nên nói rõ đang xét ngôn ngữ, API, biểu thức hay toàn bộ chương trình.

## 1. Cú pháp ngắn không đồng nghĩa với khai báo

Ví dụ sau ngắn, nhưng nó chỉ định một hành động sẽ được gọi khi điều kiện đúng:

~~~java
if (ready) startService();
~~~

Người viết vẫn nêu rõ nhánh điều khiển và hành động cần thực hiện. Độ ngắn của câu lệnh không làm nó trở thành khai báo.

Ngược lại, truy vấn SQL sau có thể dài hơn, nhưng chủ yếu mô tả tập kết quả cần nhận:

~~~sql
SELECT customer_id, SUM(amount) AS total
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

Truy vấn nêu các dòng cần chọn, điều kiện lọc và cách nhóm/tổng hợp. Hệ quản trị cơ sở dữ liệu quyết định kế hoạch phù hợp, chẳng hạn chọn chỉ mục, thứ tự kết hợp bảng hoặc cách thực hiện phép tổng hợp, miễn là kết quả tuân theo ngữ nghĩa SQL.

Độ dài mã thường phản ánh mức độ chi tiết, quy ước định dạng hoặc độ phức tạp của bài toán. Nó không cho biết quyền quyết định trình tự thực thi nằm ở đâu.

## 2. Lambda chỉ là một cách viết hàm

Lambda là cú pháp biểu diễn một hàm không cần đặt tên tại chỗ sử dụng. Bản thân cú pháp này không quyết định chương trình là khai báo hay mệnh lệnh. Cần đọc phần thân hàm và xem API nhận hàm đó dùng nó theo hợp đồng nào.

Ví dụ với Java Stream:

~~~java
long total = orders.stream()
    .filter(order -> order.isPaid())
    .mapToLong(order -> order.amount())
    .sum();
~~~

Biểu thức này mô tả một chuỗi phép biến đổi trên dữ liệu: giữ các đơn đã thanh toán, chuyển thành giá trị tiền và tính tổng. Stream runtime quản lý việc duyệt dữ liệu; các phép toán trung gian thường được đánh giá lười và có thể được phối hợp trong quá trình chạy. Đây là phong cách khai báo ở cấp độ pipeline.

Nhưng vẫn là lambda, vẫn là Stream, đoạn mã sau tập trung vào việc gây ra hành động cho từng phần tử:

~~~java
orders.stream().forEach(order -> {
    if (order.isPaid()) {
        invoiceService.issue(order);
    }
});
~~~

**forEach** yêu cầu thực hiện một hành động với từng phần tử. Phần thân lambda có điều kiện và gọi dịch vụ tạo hóa đơn, tức là có tác dụng phụ bên ngoài. API vẫn điều khiển việc duyệt, nhưng ý nghĩa của đoạn mã đã gần với việc ra lệnh thực hiện hành động hơn là chỉ mô tả một kết quả dữ liệu.

Một lambda còn có thể thay đổi biến bên ngoài, ghi log, ghi cơ sở dữ liệu hoặc gửi yêu cầu mạng. Những tác dụng phụ đó khiến thứ tự và số lần gọi trở nên quan trọng. Chẳng hạn, không thể tùy tiện chạy song song hoặc đổi thứ tự các lời gọi nếu việc đó làm thay đổi kết quả quan sát được.

Vì thế, khi gặp lambda, hãy hỏi:

- Hàm được truyền vào chỉ tính toán và trả về một giá trị, hay còn thay đổi trạng thái bên ngoài?
- API nhận hàm xem nó là điều kiện, phép biến đổi, bộ so sánh, bộ tổng hợp hay một hành động cần thực hiện?
- Hợp đồng có cho phép trì hoãn, gọi nhiều lần, bỏ qua, chạy song song hoặc đổi thứ tự không?
- Nếu engine thay đổi kế hoạch thực thi, hành vi có còn đúng như chương trình mong đợi không?

Lambda thuần (pure function) thường dễ kết hợp và tối ưu hơn vì cùng đầu vào cho cùng đầu ra và không làm thay đổi trạng thái quan sát được. Tuy nhiên, tính thuần của lambda cũng không tự động biến toàn bộ chương trình thành khai báo; nó chỉ là một đặc tính quan trọng của thành phần đó.

## 3. Chuỗi lời gọi chưa chắc là DSL khai báo

Cú pháp fluent thường nối nhiều lời gọi để mã dễ đọc:

~~~java
connection
    .setHost(host)
    .setTimeout(timeout)
    .connect();
~~~

Hình thức nối tiếp này có thể chỉ là cách viết gọn cho một chuỗi lệnh: thiết lập host, thiết lập timeout rồi kết nối. Mỗi lời gọi có thể thay đổi đối tượng hoặc tạo tác dụng phụ; thứ tự gọi có thể ảnh hưởng kết quả. Đây chưa phải bằng chứng của lập trình khai báo.

So sánh với một API truy vấn:

~~~java
Query query = queryBuilder
    .from("orders")
    .where(statusIs("PAID"))
    .groupBy("customer_id")
    .sum("amount");
~~~

Nếu các lời gọi chỉ xây dựng một mô tả truy vấn, sau đó engine phân tích và chọn kế hoạch thực thi, API này mang tính khai báo. Các phương thức có thể được gọi tuần tự để dựng cấu trúc nội bộ, nhưng chúng chưa nhất thiết thực hiện lần lượt các thao tác đọc, lọc và nhóm dữ liệu ngay tại thời điểm gọi.

Điểm quyết định nằm trong **ngữ nghĩa và hợp đồng API**:

- Lời gọi có thực hiện hành động ngay hay chỉ tạo mô tả để chạy sau?
- Các lời gọi thể hiện các bước bắt buộc theo thứ tự hay các điều kiện/kết quả cần đạt?
- Engine có quyền lập kế hoạch lại mà vẫn giữ đúng hành vi được cam kết không?
- Tài liệu API quy định rõ thứ tự, tính lười, tác dụng phụ và thời điểm thực thi như thế nào?

Một DSL (domain-specific language, ngôn ngữ chuyên biệt cho miền bài toán) cũng không mặc nhiên là khai báo. DSL có thể mô tả quy tắc, truy vấn hoặc ràng buộc; nó cũng có thể là một ngôn ngữ lệnh chuyên biệt với các bước tuần tự. Tên gọi “builder”, “pipeline”, “fluent” hay “DSL” chỉ gợi ý cách dùng, không thay thế việc đọc hợp đồng.

## 4. Engine cho biết phần nào được giao cho môi trường chạy

Lập trình khai báo thường đi cùng một cơ chế diễn giải hoặc thực thi. Mỗi loại engine có cách nhận mô tả và quyền tối ưu khác nhau.

| Mô hình | Người viết mô tả | Engine/runtime đảm nhiệm |
|---|---|---|
| SQL | Cột, nguồn dữ liệu, điều kiện, nhóm và phép tổng hợp cần có. | Phân tích truy vấn, chọn kế hoạch, truy cập dữ liệu và thực hiện truy vấn. |
| Java Stream | Các phép lọc, biến đổi, sắp xếp hoặc tổng hợp trên pipeline. | Quản lý quá trình duyệt và đánh giá pipeline theo hợp đồng Stream. |
| Logic và ràng buộc | Sự kiện, quan hệ, quy tắc hoặc điều kiện cần thỏa. | Suy diễn, tìm nghiệm hoặc tìm tập kết quả phù hợp. |
| Cấu hình trạng thái mong muốn | Trạng thái hệ thống cần có, ví dụ số bản sao và phiên bản dịch vụ. | Bộ điều khiển quan sát trạng thái thực tế rồi điều chỉnh để tiến gần trạng thái mong muốn. |

### SQL: mô tả kết quả truy vấn

Trong SQL, người viết thường không chỉ định phải đọc từng trang dữ liệu theo thứ tự nào. Bộ tối ưu truy vấn có thể chọn chỉ mục, đổi thứ tự join hoặc chọn thuật toán tổng hợp. Quyền thay đổi kế hoạch bị giới hạn bởi yêu cầu giữ nguyên kết quả theo ngữ nghĩa truy vấn.

Điều đó không có nghĩa mọi thứ bên trong một truy vấn đều vô hại khi sắp xếp lại. Hàm do người dùng định nghĩa có thể có tác dụng phụ hoặc phụ thuộc trạng thái; một số biểu thức còn có quy tắc đánh giá riêng. Khi đưa hành vi như vậy vào truy vấn, khả năng tối ưu và tính dự đoán có thể giảm. Cần hiểu giới hạn mà hệ quản trị và hàm sử dụng thực sự bảo đảm.

### Stream: mô tả pipeline trên dữ liệu

Các thao tác như **filter**, **map** và **reduce** mô tả phép biến đổi trên phần tử. Stream có thể trì hoãn đánh giá cho đến khi có thao tác kết thúc. Với stream song song, runtime có thể chia công việc cho nhiều luồng khi điều kiện và hợp đồng cho phép.

Điều này không cho phép viết lambda tùy ý rồi giả định kết quả luôn giống nhau trong mọi cách chạy. Tác dụng phụ, phụ thuộc thứ tự, thao tác không an toàn khi chạy đồng thời hoặc nguồn dữ liệu thay đổi đều có thể làm kết quả khác dự kiến. Cần tuân thủ hợp đồng của từng thao tác và các yêu cầu về thứ tự.

### Logic và ràng buộc: mô tả điều kiện cần thỏa

Trong hệ logic hoặc bộ giải ràng buộc, người viết có thể khai báo quan hệ và quy tắc thay vì tự viết thuật toán tìm kiếm:

~~~text
eligible(Person) :-
    member(Person),
    age(Person, Age),
    Age >= 18.
~~~

Đây là ví dụ minh họa theo cú pháp kiểu Prolog: một người đủ điều kiện nếu là thành viên và có tuổi ít nhất 18. Hệ suy diễn quyết định cách áp dụng quy tắc để tìm kết quả. Với bài toán ràng buộc, người viết nêu các điều kiện như x + y = 10, x >= 0, y >= 0; bộ giải tìm nghiệm thỏa mãn. Người viết tập trung vào tính đúng của quan hệ và điều kiện, còn chiến lược tìm kiếm thuộc về engine.

### Cấu hình trạng thái mong muốn: mô tả đích cần đạt

Một cấu hình có thể khai báo dịch vụ cần ba bản sao và dùng một phiên bản ảnh triển khai:

~~~yaml
service:
  replicas: 3
  image: example/api:v2
~~~

Nếu hệ thống hỗ trợ mô hình desired state, bộ điều khiển đọc cấu hình, quan sát trạng thái thực tế và thực hiện điều chỉnh để hai trạng thái hội tụ. Người viết mô tả đích đến; bộ điều khiển quyết định các hành động cụ thể qua từng lần đối soát.

Định dạng YAML tự nó không phải là khai báo. Một file YAML có thể chứa danh sách lệnh cần chạy theo thứ tự. Tính khai báo đến từ ý nghĩa mà công cụ gán cho dữ liệu và cách công cụ thực thi nó.

## 5. Một quy trình ngắn để đánh giá đoạn mã

Khi cần phân loại một đoạn mã, hãy lần lượt trả lời năm câu hỏi sau:

1. **Đầu ra hoặc điều kiện mong muốn là gì?** Nếu có thể mô tả rõ tập kết quả, quan hệ, ràng buộc hoặc trạng thái đích, đoạn mã có thể mang tính khai báo. Nếu trọng tâm là các hành động phải thực hiện, nó thiên về mệnh lệnh.
2. **Ai quyết định cách đi đến kết quả?** Nếu người viết tự quản lý vòng lặp, nhánh và thứ tự thao tác, phần đó thiên về mệnh lệnh. Nếu engine nhận mô tả rồi tự lập kế hoạch trong một hợp đồng xác định, phần đó thiên về khai báo.
3. **Thứ tự có phải một phần của ý nghĩa không?** Nếu đổi thứ tự lời gọi làm thay đổi kết quả quan sát được, trình tự đang được mã hóa trực tiếp. Nếu engine được phép thay đổi kế hoạch mà vẫn bảo toàn ngữ nghĩa, đó là dấu hiệu khai báo.
4. **Các hàm có tác dụng phụ hoặc phụ thuộc trạng thái không?** Ghi dữ liệu, gửi mạng, thay đổi biến dùng chung và đọc đồng hồ đều có thể tạo phụ thuộc. Những phụ thuộc này giới hạn khả năng trì hoãn, song song hóa hoặc sắp xếp lại.
5. **Engine cam kết điều gì?** Đọc tài liệu về thời điểm đánh giá, thứ tự, tính lười, tính song song, khả năng tối ưu và xử lý lỗi. Không suy đoán các đặc tính này chỉ từ hình dạng cú pháp.

Có thể ghi kết luận theo từng lớp thay vì gắn một nhãn cho toàn bộ mã:

| Phần đang xét | Cách mô tả chính xác hơn |
|---|---|
| Ngôn ngữ Java | Là ngôn ngữ đa mô hình; có thể viết theo phong cách mệnh lệnh hoặc khai báo. |
| Một pipeline Stream dùng filter và map | Mang tính khai báo ở cấp độ mô tả phép biến đổi dữ liệu. |
| Lambda gọi dịch vụ ghi dữ liệu | Có tác dụng phụ; hành vi bên trong mang tính thao tác. |
| API builder nối nhiều phương thức | Chỉ là fluent syntax cho đến khi biết các lời gọi có thực thi ngay hay tạo mô tả. |
| File cấu hình desired state | Mang tính khai báo nếu công cụ hiểu nó là trạng thái đích và có cơ chế đối soát. |

## 6. Kiểm thử và đánh giá khi dùng phong cách khai báo

Với mã khai báo, kiểm thử cần tập trung vào ngữ nghĩa mà người viết đã mô tả và bảo đảm engine thực hiện đúng hợp đồng đó.

- **Kiểm thử kết quả:** xác minh tập kết quả, phép tổng hợp, quy tắc hoặc trạng thái cuối cùng, bao gồm dữ liệu biên và trường hợp không có kết quả.
- **Kiểm thử hàm được truyền vào:** kiểm tra đầu vào/đầu ra, tính thuần và các trường hợp lỗi. Nếu hàm có tác dụng phụ, kiểm tra rõ thời điểm và số lần tác dụng phụ xảy ra.
- **Kiểm thử phụ thuộc thứ tự:** xác định kết quả có cần giữ thứ tự hay không. Chỉ giả định engine được quyền sắp xếp lại khi hợp đồng cho phép.
- **Kiểm thử chạy song song:** nếu bật xử lý song song, kiểm tra tính an toàn đồng thời và tính đúng của phép tổng hợp; không dựa vào trạng thái dùng chung không được đồng bộ.
- **Kiểm tra kế hoạch thực thi:** với SQL hoặc engine có kế hoạch, xem kế hoạch và số liệu chạy để hiểu chi phí thực tế. Hai truy vấn tương đương về kết quả vẫn có thể có hiệu năng rất khác.
- **Kiểm tra hội tụ và tính lặp an toàn:** với bộ điều khiển desired state, kiểm tra trạng thái có tiến đến đích, có xử lý sai lệch và có tránh tạo tác dụng phụ lặp ngoài ý muốn hay không.

Khai báo ý định giúp tách mục tiêu khỏi một cách triển khai cụ thể, tạo cơ hội cho engine tối ưu và giúp người đọc tập trung vào điều kiện đúng. Nhưng lợi ích đó phụ thuộc vào chất lượng mô tả, độ rõ của hợp đồng và việc kiểm soát tác dụng phụ. Một truy vấn có hàm gây tác dụng phụ, một pipeline có lambda sửa trạng thái dùng chung hoặc một cấu hình chứa lệnh tuần tự vẫn cần được phân tích như những chương trình có hành vi thực thi cụ thể.

## Ghi nhớ

Đừng hỏi “mã có ngắn không?”, “có lambda không?” hay “có nối nhiều phương thức không?” để xác định phong cách lập trình. Hãy hỏi **mã mô tả kết quả hay chỉ định thao tác, engine được quyền quyết định phần thực thi nào, và các phụ thuộc/tác dụng phụ giới hạn quyền đó ra sao**. Đó mới là cơ sở để nhận diện mức độ khai báo của một biểu thức, API hoặc chương trình.
