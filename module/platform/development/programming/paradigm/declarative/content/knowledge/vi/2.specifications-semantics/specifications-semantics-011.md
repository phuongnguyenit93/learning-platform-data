# Phân biệt mức khai báo với mức trừu tượng của một ngôn ngữ

Một ngôn ngữ có thể rất gần với cách con người mô tả bài toán nhưng vẫn yêu cầu người viết chỉ định từng bước xử lý. Ngược lại, một biểu thức có thể mô tả quan hệ ở mức rất chi tiết, chẳng hạn các phép toán trên bit 32 bit, nhưng để bộ giải tự tìm giá trị thỏa mãn. Hai nhận xét này cho thấy **mức khai báo** và **mức trừu tượng** là hai khía cạnh khác nhau.

Khi đánh giá một ngôn ngữ hoặc đoạn mã, cần trả lời hai câu hỏi riêng:

- **Mức khai báo:** Người viết mô tả kết quả, quan hệ, quy tắc hay trạng thái mong muốn đến đâu? Phần nào của cách thực thi được giao cho engine/runtime?
- **Mức trừu tượng:** Người viết phải quan tâm đến những chi tiết triển khai nào? Ngôn ngữ che giấu hoặc thay thế bao nhiêu chi tiết về máy, bộ nhớ, dữ liệu, giao tiếp và vận hành?

Không thể suy ra câu trả lời cho câu hỏi thứ nhất chỉ từ câu trả lời cho câu hỏi thứ hai. Một ngôn ngữ bậc cao chưa chắc khai báo; một mô hình khai báo cũng không nhất thiết trừu tượng hóa mọi chi tiết.

## 1. Mức khai báo đo điều gì?

Lập trình mệnh lệnh (imperative) thường mô tả các thao tác cần thực hiện và trình tự của chúng. Người viết điều khiển trực tiếp nhiều bước như khởi tạo biến, duyệt phần tử, rẽ nhánh, cập nhật trạng thái và gọi hành động.

Lập trình khai báo (declarative) tập trung mô tả kết quả cần có, quan hệ giữa dữ liệu, điều kiện phải thỏa hoặc trạng thái mong muốn. Engine/runtime nhận mô tả đó và chọn cách thực thi trong giới hạn ngữ nghĩa mà hệ thống cam kết.

| Khía cạnh | Thiên về mệnh lệnh | Thiên về khai báo |
|---|---|---|
| Nội dung chính | Các thao tác và trình tự xử lý. | Kết quả, quan hệ, quy tắc, ràng buộc hoặc trạng thái đích. |
| Quyền điều khiển | Người viết quyết định nhiều bước thực thi. | Engine/runtime quyết định nhiều chi tiết thực thi. |
| Cách thay đổi chương trình | Thường sửa chuỗi thao tác hoặc thuật toán. | Thường sửa điều kiện, quy tắc hoặc mô tả mục tiêu. |
| Tự do tối ưu của engine | Bị giới hạn bởi trình tự và tác dụng phụ được chỉ định. | Có thể rộng hơn nếu kế hoạch mới vẫn bảo toàn ngữ nghĩa. |

Đây là một phổ, không phải nhãn nhị phân áp dụng đồng loạt cho mọi thành phần. Một chương trình có thể khai báo phép truy vấn ở lớp dữ liệu nhưng dùng các vòng lặp mệnh lệnh để xử lý kết quả. Một lambda trong pipeline cũng có thể tạo tác dụng phụ, làm giảm khả năng trì hoãn hoặc sắp xếp lại việc thực thi.

**Mức khai báo không có nghĩa là không có thuật toán.** Engine vẫn phải có thuật toán để thực hiện truy vấn, tìm nghiệm, suy diễn quy tắc hoặc điều chỉnh trạng thái. Điểm khác biệt là người viết mô tả điều cần thỏa và giao một phần quyết định cách đạt được điều đó cho engine.

## 2. Mức trừu tượng đo điều gì?

Mức trừu tượng thể hiện khoảng cách giữa cách người viết biểu đạt bài toán và những chi tiết triển khai nền tảng. Một ngôn ngữ trừu tượng cao thường cung cấp khái niệm gần với miền ứng dụng và che giấu nhiều chi tiết như cấp phát bộ nhớ, quản lý thanh ghi, bố trí dữ liệu hoặc giao tiếp cấp thấp. Một ngôn ngữ trừu tượng thấp hơn khiến người viết phải kiểm soát hoặc hiểu nhiều chi tiết đó.

Ví dụ, khi viết một hàm xử lý danh sách bằng Python, người viết có thể làm việc với đối tượng, iterator và cấu trúc dữ liệu mà không cần quản lý thanh ghi hay địa chỉ bộ nhớ trực tiếp. Khi viết C với con trỏ, người viết phải quan tâm rõ hơn đến địa chỉ, vòng đời vùng nhớ và cách bố trí dữ liệu. Khi viết assembly, các lệnh và thanh ghi của kiến trúc máy trở thành phần trực tiếp của chương trình.

Mức trừu tượng không chỉ nói về phần cứng. Nó còn phụ thuộc vào miền khái niệm mà ngôn ngữ cung cấp:

- Một DSL cho quy trình nghiệp vụ có thể nói bằng khái niệm đơn hàng, điều kiện phê duyệt và hạn mức.
- SQL nói bằng bảng, hàng, phép chiếu, lọc, kết hợp và nhóm.
- Một API đồ họa có thể nói bằng scene, transform, vật liệu và ánh sáng.
- C hoặc assembly đưa người viết gần hơn với bố trí dữ liệu, bộ nhớ và hoạt động của máy.

Một DSL có thể rất trừu tượng đối với miền bài toán nhưng vẫn để lộ nhiều chi tiết vận hành như thứ tự hành động, timeout hoặc retry. Ngược lại, một biểu thức logic trên bit-vector có thể mô tả rất chính xác độ rộng và phép toán của dữ liệu, nhưng vẫn để bộ giải tự tìm giá trị thỏa mãn.

Vì thế, khi nói một ngôn ngữ “bậc cao” hay “bậc thấp”, cần nêu rõ đang so với lớp nào và theo tiêu chí nào: phần cứng, quản lý bộ nhớ, cấu trúc dữ liệu, miền nghiệp vụ hay giao thức vận hành.

## 3. Hai trục độc lập: ma trận ví dụ

Có thể đặt hai khía cạnh lên hai trục để tránh đánh đồng chúng. Các ví dụ dưới đây là vị trí tương đối theo ngữ cảnh sử dụng, không phải bảng xếp hạng tuyệt đối cho toàn bộ ngôn ngữ.

| | Mức khai báo cao hơn | Mức khai báo thấp hơn |
|---|---|---|
| **Trừu tượng cao** | SQL mô tả tập kết quả; CSS mô tả cách trình bày; cấu hình desired state mô tả trạng thái hệ thống cần đạt. | Python hoặc Java có thể dùng vòng lặp, nhánh và cập nhật trạng thái để thực hiện quy trình nghiệp vụ. |
| **Trừu tượng thấp hơn** | Một bộ giải SMT có thể nhận ràng buộc bit-vector 32 bit và tìm giá trị thỏa mãn; người viết mô tả quan hệ chính xác ở mức biểu diễn thấp. | C thao tác con trỏ/bộ nhớ hoặc assembly chỉ định lệnh và thanh ghi cần thực hiện. |

Ma trận cho thấy:

- Python và Java có thể là ngôn ngữ bậc cao, nhưng một đoạn mã dùng vòng lặp và cập nhật trạng thái vẫn mang tính mệnh lệnh.
- SQL là mô hình truy vấn khai báo ở mức trừu tượng cao, dù truy vấn có thể nêu rất nhiều chi tiết về điều kiện, phép nhóm hoặc thứ tự kết quả.
- Một bộ giải ràng buộc có thể nhận các điều kiện rất sát với biểu diễn máy, nhưng người viết vẫn khai báo điều cần thỏa và để bộ giải tìm nghiệm.
- C và assembly thường yêu cầu người viết kiểm soát nhiều chi tiết triển khai và chỉ định thao tác cụ thể, nên thường thấp hơn trên cả hai trục trong những ví dụ này.

Không nên gắn một ngôn ngữ vào duy nhất một ô. Java, C++, Python và nhiều ngôn ngữ khác hỗ trợ nhiều phong cách; thư viện, API và từng biểu thức có thể nằm ở vị trí khác nhau trên hai trục.

## 4. So sánh cùng một bài toán bằng hai cách diễn đạt

Giả sử cần tính tổng số tiền của các đơn hàng đã thanh toán. Một cách mệnh lệnh trong Java có thể viết:

~~~java
long total = 0;
for (Order order : orders) {
    if (order.isPaid()) {
        total += order.amount();
    }
}
~~~

Người viết nêu rõ biến tích lũy, vòng lặp, điều kiện và thao tác cộng. Java là ngôn ngữ bậc cao so với C hoặc assembly, nhưng đoạn mã này vẫn thể hiện cách xử lý mệnh lệnh.

Một truy vấn SQL có thể viết:

~~~sql
SELECT SUM(amount)
FROM orders
WHERE status = 'PAID';
~~~

Truy vấn mô tả phép tổng hợp cần nhận trên tập đơn hàng thỏa điều kiện. Hệ quản trị cơ sở dữ liệu chọn cách đọc dữ liệu, sử dụng chỉ mục và thực hiện tổng hợp. Đây là cách diễn đạt khai báo ở mức trừu tượng cao.

Hai ví dụ có mục tiêu gần như nhau nhưng phân chia trách nhiệm khác nhau. Ví dụ Java chỉ định cấu trúc duyệt và tích lũy; truy vấn SQL giao phần lớn kế hoạch thực thi cho hệ quản trị. Tuy vậy, SQL vẫn cho phép người viết chỉ định nhiều chi tiết của kết quả. Tính khai báo không đồng nghĩa với mô tả mơ hồ hoặc thiếu chính xác.

Một điểm cần chú ý: nếu hàm được gọi trong truy vấn có tác dụng phụ, hoặc nếu logic tổng hợp phụ thuộc trạng thái bên ngoài, engine có thể không được tự do thay đổi thứ tự đánh giá. Mức khai báo thực tế luôn bị giới hạn bởi ngữ nghĩa và hợp đồng thực thi.

## 5. Ngôn ngữ, cú pháp và API có thể trộn hai phong cách

Không nên phân loại một ngôn ngữ chỉ dựa vào tên gọi hoặc một ký hiệu cú pháp. Cần xác định đang xét:

1. **Ngôn ngữ:** toàn bộ hệ thống cú pháp và ngữ nghĩa có hỗ trợ nhiều mô hình lập trình không?
2. **Cấu trúc ngôn ngữ:** một biểu thức, câu lệnh hoặc khối mã đang mô tả mục tiêu hay điều khiển thao tác?
3. **API/thư viện:** lời gọi chỉ xây dựng mô tả để engine xử lý, hay thực hiện hành động ngay?
4. **Hàm callback/lambda:** phần thân hàm có thuần hay tạo tác dụng phụ, và API cam kết gọi hàm như thế nào?

Ví dụ Java Stream:

~~~java
long total = orders.stream()
    .filter(order -> order.isPaid())
    .mapToLong(order -> order.amount())
    .sum();
~~~

Pipeline mô tả các phép lọc và biến đổi trên dữ liệu. Các phép toán trung gian thường được đánh giá lười cho đến khi có thao tác kết thúc. Đây là phong cách khai báo ở cấp độ pipeline, dù Java vẫn là ngôn ngữ đa mô hình và có thể viết mệnh lệnh.

So sánh với:

~~~java
orders.stream().forEach(order -> {
    if (order.isPaid()) {
        invoiceService.issue(order);
    }
});
~~~

Ở đây, lambda gọi dịch vụ để phát hành hóa đơn, tạo tác dụng phụ bên ngoài. Cú pháp Stream và lambda không làm hành vi bên trong tự động trở thành khai báo. API quyết định cách duyệt phần tử, còn phần thân lambda yêu cầu thực hiện hành động cụ thể.

Tương tự, một chuỗi lời gọi fluent có thể chỉ thiết lập cấu hình theo thứ tự; một chuỗi khác có thể xây dựng truy vấn để engine lập kế hoạch. Hình thức gọi nối tiếp nói lên cách viết, không đủ để kết luận về mức khai báo.

## 6. Engine và ngữ nghĩa xác định giới hạn khai báo

Mỗi mô hình khai báo có một cơ chế thực thi và một hợp đồng ngữ nghĩa. Muốn biết engine được phép làm gì, phải hiểu hợp đồng đó.

| Mô hình | Mô tả của người viết | Phần engine đảm nhiệm |
|---|---|---|
| SQL | Tập hàng, cột, điều kiện, nhóm, phép tổng hợp và thứ tự kết quả cần có. | Phân tích truy vấn, chọn kế hoạch, truy cập dữ liệu và thực hiện các phép toán. |
| Java Stream | Pipeline các phép lọc, biến đổi, sắp xếp và tổng hợp. | Quản lý duyệt dữ liệu, đánh giá pipeline và xử lý song song khi hợp đồng cho phép. |
| Logic/constraint | Sự kiện, quan hệ, quy tắc và điều kiện phải thỏa. | Suy diễn, tìm kiếm, lan truyền ràng buộc hoặc tìm nghiệm. |
| Desired state | Trạng thái hệ thống cần đạt. | Quan sát trạng thái thực tế và điều chỉnh qua các vòng đối soát. |
| CSS | Quy tắc trình bày và quan hệ giữa các thuộc tính. | Tính toán style, bố cục và hiển thị theo mô hình trình duyệt. |

Engine không được tùy ý thay đổi ý nghĩa. Một bộ tối ưu SQL có thể đổi thứ tự join nếu kết quả vẫn tương đương theo ngữ nghĩa truy vấn. Một bộ điều khiển desired state có thể chọn các hành động khác nhau qua nhiều vòng, nhưng phải hướng tới trạng thái đã khai báo theo hợp đồng của hệ thống.

Đôi khi người viết vẫn cần điều khiển một phần thứ tự. Ví dụ, SQL có thể dùng ORDER BY để yêu cầu thứ tự hàng trả về; pipeline có thể dùng thao tác giữ thứ tự; một cấu hình có thể chỉ định phiên bản chính xác. Điều đó không tự động biến mô hình thành mệnh lệnh. Câu hỏi là người viết đang ràng buộc kết quả hay đang chỉ định từng thao tác nội bộ để tạo ra kết quả ấy.

### Ngữ nghĩa khai báo và cách engine thực thi

Trong lập trình logic, một quy tắc có thể diễn đạt quan hệ đúng/sai mà không mô tả trực tiếp thuật toán tìm kiếm. Tuy nhiên, engine vẫn cần chiến lược như backtracking, lập chỉ mục hoặc lan truyền ràng buộc. Một chiến lược tìm kiếm không phù hợp có thể làm chương trình chạy chậm hoặc không kết thúc trong một số trường hợp, dù ý nghĩa logic của quy tắc vẫn rõ.

Trong SQL, truy vấn có ý nghĩa theo ngữ nghĩa quan hệ và các quy tắc của SQL. Bộ tối ưu được quyền chọn kế hoạch vật lý khác nhau. Trong thực tế, biểu thức có tác dụng phụ, hàm không thuần hoặc phụ thuộc trạng thái có thể giới hạn khả năng biến đổi. Vì vậy, hiểu ngữ nghĩa khai báo cũng bao gồm hiểu những gì engine không được phép thay đổi.

**Khai báo không loại bỏ ngữ nghĩa vận hành.** Nó tách ý định của người viết khỏi một phần kế hoạch thực thi, trong khi runtime vẫn cần thuật toán, tài nguyên và chính sách vận hành cụ thể.

## 7. Cách đánh giá một ngôn ngữ hoặc đoạn mã

Khi đọc tài liệu kỹ thuật hoặc xem xét một API, hãy đánh giá hai trục độc lập theo trình tự sau.

### Xác định mức khai báo

1. Người viết mô tả đầu ra, quan hệ, ràng buộc hoặc trạng thái đích nào?
2. Người viết có chỉ định vòng lặp, nhánh, thứ tự thao tác và cập nhật trạng thái không?
3. Engine được quyền chọn hoặc thay đổi kế hoạch thực thi đến mức nào?
4. Những tác dụng phụ và phụ thuộc trạng thái nào giới hạn quyền tối ưu?
5. Hợp đồng có nói rõ thời điểm đánh giá, thứ tự, tính song song, tính lặp và xử lý lỗi không?

### Xác định mức trừu tượng

1. Người viết phải biết chi tiết nào về bộ nhớ, dữ liệu, luồng, giao thức hoặc phần cứng?
2. Ngôn ngữ cung cấp khái niệm gần với miền ứng dụng đến đâu?
3. Những chi tiết nào được runtime, thư viện hoặc nền tảng che giấu?
4. Khi cần tối ưu hoặc gỡ lỗi, người viết có phải quay lại xem kế hoạch, bố trí dữ liệu hay thao tác cấp thấp không?
5. Mức trừu tượng đang được so sánh với nền tảng nào và phục vụ đối tượng nào?

Có thể ghi nhận kết quả theo mẫu:

| Đối tượng | Mức khai báo | Mức trừu tượng | Lý do |
|---|---|---|---|
| Một vòng lặp Java cộng tổng đơn hàng | Thấp hơn | Cao | Người viết chỉ định duyệt, điều kiện và cập nhật biến; Java che giấu nhiều chi tiết máy. |
| Truy vấn SQL tính tổng đơn đã thanh toán | Cao hơn | Cao | Mô tả tập dữ liệu và phép tổng hợp; hệ quản trị lập kế hoạch thực thi. |
| Ràng buộc SMT trên bit-vector 32 bit | Cao hơn | Thấp hơn theo miền biểu diễn | Người viết nêu quan hệ trên độ rộng bit cụ thể; bộ giải tìm giá trị thỏa mãn. |
| Đoạn assembly cộng hai thanh ghi | Thấp hơn | Thấp | Người viết chỉ định lệnh và thanh ghi trực tiếp. |

Các nhãn trong bảng là tương đối. Nếu một đoạn mã có cả truy vấn khai báo và vòng lặp mệnh lệnh, nên phân tích từng phần và mô tả ranh giới giữa chúng thay vì ép toàn bộ chương trình vào một nhãn.

## 8. Vì sao phân biệt này hữu ích trong thiết kế và kiểm thử?

Nhầm lẫn hai trục có thể dẫn đến lựa chọn công nghệ hoặc đánh giá mã sai lệch.

- **Khi chọn ngôn ngữ:** cần xem miền bài toán, yêu cầu hiệu năng, khả năng kiểm soát tài nguyên và mức độ muốn giao kế hoạch thực thi cho engine. Ngôn ngữ bậc cao không tự động giải quyết được nhu cầu khai báo.
- **Khi thiết kế API:** cần nói rõ API nhận mô tả hay thực hiện hành động ngay, khi nào đánh giá, engine được tối ưu điều gì và tác dụng phụ được xử lý ra sao.
- **Khi tối ưu:** mã khai báo có thể tạo cơ hội cho engine chọn kế hoạch tốt hơn, nhưng cần đo kế hoạch thực thi và hiểu giới hạn ngữ nghĩa. Mã trừu tượng cao không đảm bảo hiệu năng cao.
- **Khi kiểm thử:** kiểm tra kết quả hoặc ràng buộc được mô tả, đồng thời kiểm tra tác dụng phụ, thứ tự, tính song song và hội tụ nếu chúng thuộc hợp đồng.
- **Khi gỡ lỗi:** xác định lỗi nằm ở mô tả ý định, ở engine, ở giả định về mức trừu tượng hay ở phần thao tác mệnh lệnh được nhúng bên trong.

Ví dụ, kiểm thử truy vấn SQL nên xác minh tập kết quả, giá trị tổng hợp, trường hợp dữ liệu rỗng và các trường hợp biên. Nếu hiệu năng là vấn đề, cần kiểm tra kế hoạch và thống kê thực thi. Với cấu hình desired state, cần kiểm tra trạng thái có hội tụ, bộ điều khiển có xử lý sai lệch và các lần đối soát có lặp lại an toàn hay không.

## Ghi nhớ

Mức khai báo trả lời câu hỏi **ai mô tả mục tiêu và ai quyết định cách thực hiện**. Mức trừu tượng trả lời câu hỏi **người viết phải nhìn thấy và kiểm soát bao nhiêu chi tiết triển khai**. Hai trục có liên quan nhưng không đồng nhất: một ngôn ngữ bậc cao vẫn có thể dùng phong cách mệnh lệnh, và một mô hình khai báo vẫn có thể mô tả các ràng buộc rất thấp ở mức biểu diễn. Khi đánh giá, hãy nêu rõ đối tượng đang xét, hợp đồng của engine và lớp trừu tượng dùng làm mốc so sánh.
