# Từ chuỗi thao tác thực hiện đến mô tả kết quả cần đạt

Lập trình thường được hình dung như việc viết ra từng bước để máy tính thực hiện: đọc dữ liệu, lặp qua từng phần tử, kiểm tra điều kiện, cập nhật biến rồi trả về kết quả. Đó là cách tiếp cận **mệnh lệnh** (*imperative*): chương trình mô tả trình tự hành động và cách trạng thái thay đổi.

Lập trình khai báo (*declarative programming*) bắt đầu bằng một câu hỏi khác: **kết quả nào cần có, hoặc những quy tắc nào phải luôn đúng?** Người viết mô tả dữ liệu cần lấy, quan hệ cần thỏa mãn, ràng buộc cần giữ hoặc trạng thái mong muốn. Một ngôn ngữ, thư viện hay engine sẽ diễn giải mô tả đó và quyết định cách thực thi phù hợp.

Đây là sự thay đổi về nơi đặt trách nhiệm. Người viết tập trung vào ý nghĩa và điều kiện của kết quả; hệ thống thực thi chịu trách nhiệm chọn nhiều chi tiết vận hành như thứ tự duyệt, cách kết hợp dữ liệu, kế hoạch truy vấn hay cách đưa trạng thái thực tế về trạng thái mong muốn. Máy tính vẫn phải thực hiện các bước cụ thể. Chúng chỉ được ẩn sau một mô hình mô tả có mức trừu tượng cao hơn.

## 1. Hai cách diễn đạt cùng một yêu cầu

Giả sử cần lấy danh sách khách hàng đang hoạt động và có tổng chi tiêu từ một ngưỡng nhất định trở lên.

Với cách viết mệnh lệnh, chương trình mô tả cách duyệt và cách tạo kết quả:

```java
List<Customer> selected = new ArrayList<>();

for (Customer customer : customers) {
    if (customer.isActive()
            && customer.getTotalSpend() >= threshold) {
        selected.add(customer);
    }
}
```

Người đọc có thể lần theo trình tự: tạo danh sách rỗng, duyệt từng khách hàng, kiểm tra hai điều kiện, rồi thêm khách hàng phù hợp.

Với Java Stream, cùng yêu cầu có thể được diễn đạt thành một pipeline:

```java
List<Customer> selected = customers.stream()
    .filter(Customer::isActive)
    .filter(customer -> customer.getTotalSpend() >= threshold)
    .toList();
```

Đoạn mã nói rõ những phép biến đổi cần áp dụng lên luồng dữ liệu: giữ lại khách hàng đang hoạt động, tiếp tục giữ những người đạt ngưỡng, rồi thu kết quả thành danh sách. Người viết không tự mô tả vòng lặp và thao tác thêm phần tử.

Trong SQL, cùng ý định có thể được mô tả như một truy vấn:

```sql
SELECT customer_id
FROM customers
WHERE active = TRUE
  AND total_spend >= :threshold;
```

Truy vấn xác định tập hàng thỏa điều kiện. Hệ quản trị cơ sở dữ liệu có thể chọn quét bảng, dùng chỉ mục hoặc kết hợp các cách truy xuất khác nhau tùy dữ liệu và chi phí ước tính.

Ba ví dụ này không có cùng một mức khai báo. SQL mô tả quan hệ cần lấy; Stream mô tả pipeline biến đổi; vòng lặp Java mô tả khá rõ cách điều khiển. Tuy nhiên, chúng giải quyết cùng một yêu cầu. Điều đáng chú ý là **mô tả càng khai báo thì người viết càng giao cho hệ thống nhiều quyền quyết định về cách thực thi**, trong giới hạn ngữ nghĩa mà API hoặc ngôn ngữ quy định.

## 2. “Kết quả cần đạt” được mô tả bằng những gì?

Một mô tả khai báo tốt thường nêu một hoặc nhiều thành phần sau:

- **Kết quả hoặc trạng thái:** tập hàng cần truy vấn, cấu trúc đầu ra, tài nguyên cần tồn tại hoặc cấu hình cần được áp dụng.
- **Điều kiện:** những tiêu chí mà kết quả phải thỏa, chẳng hạn trạng thái đơn hàng là `PAID` hoặc thời gian giao hàng nằm trong một khoảng.
- **Quan hệ:** cách các thực thể liên kết với nhau, như khách hàng có đơn hàng, nhân viên được phân công vào ca, hoặc một nút phụ thuộc vào nút khác.
- **Ràng buộc:** điều không được vi phạm, chẳng hạn mỗi ca chỉ có một người phụ trách, hai công việc xung đột không được xếp cùng thời điểm, hoặc tổng ngân sách không vượt giới hạn.
- **Mục tiêu tối ưu:** khi có nhiều kết quả hợp lệ, tiêu chí để chọn kết quả tốt hơn, như giảm chi phí, thời gian hoặc số lần thay đổi.

Không phải bài toán nào cũng cần đủ các thành phần. Một truy vấn lọc đơn giản có thể chỉ cần điều kiện. Bài toán lập lịch thường cần biến, quan hệ, ràng buộc và đôi khi cả mục tiêu tối ưu.

Ví dụ, yêu cầu “xếp lịch cho ba công việc” còn khá mơ hồ. Một mô tả có thể cụ thể hóa yêu cầu như sau:

1. Mỗi công việc phải được gán một khung giờ.
2. Hai công việc dùng cùng một thiết bị không được trùng giờ.
3. Công việc A phải hoàn thành trước công việc B.
4. Tổng thời gian chờ giữa các công việc cần được giảm thiểu.

Ba điều đầu xác định các nghiệm hợp lệ. Điều cuối là mục tiêu để lựa chọn giữa những nghiệm hợp lệ. Nếu chỉ nêu mục tiêu mà thiếu ràng buộc, engine có thể tìm ra một phương án có vẻ tối ưu nhưng không đáp ứng nhu cầu thực tế.

## 3. Các dạng lập trình khai báo thường gặp

Lập trình khai báo là một họ cách tiếp cận, không phải tên của một cú pháp duy nhất. Những công nghệ dưới đây thể hiện các cách mô tả khác nhau.

| Cách tiếp cận | Người viết mô tả | Hệ thống thực thi đảm nhiệm |
|---|---|---|
| SQL và mô hình quan hệ | Tập dữ liệu, phép kết hợp, lọc, nhóm và điều kiện | Lập kế hoạch truy vấn, chọn chỉ mục, thứ tự join và thực hiện truy vấn |
| Java Stream | Pipeline gồm các phép lọc, ánh xạ, sắp xếp hoặc tổng hợp | Duyệt và kết hợp các phép toán theo ngữ nghĩa của Stream API |
| Lập trình logic | Sự kiện, quy tắc và câu hỏi cần chứng minh | Suy diễn, tìm kiếm lời giải và liên kết biến |
| Lập trình ràng buộc | Miền giá trị, các điều kiện phải thỏa và mục tiêu tối ưu nếu có | Tìm nghiệm hoặc chứng minh không có nghiệm trong mô hình đã cho |
| DSL và cấu hình khai báo | Cấu trúc hoặc quy tắc trong một miền nghiệp vụ cụ thể | Diễn giải cấu trúc theo ngữ nghĩa của DSL hoặc công cụ |
| Cấu hình trạng thái mong muốn | Trạng thái hệ thống cần đạt | So sánh trạng thái hiện tại với trạng thái đích và điều chỉnh sai khác |

### 3.1. SQL: mô tả dữ liệu cần lấy

SQL cho phép mô tả kết quả truy vấn bằng các phép toán quan hệ. Ví dụ, cần tìm khách hàng có ít nhất ba đơn hàng đã thanh toán:

```sql
SELECT customer_id
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 3;
```

Truy vấn nêu tập dữ liệu đầu vào, điều kiện lọc, cách nhóm và điều kiện áp dụng trên từng nhóm. Nó không yêu cầu người viết chỉ định phải đọc bảng nào trước, dùng cấu trúc vòng lặp nào hay lưu kết quả trung gian ra sao.

Hệ quản trị cơ sở dữ liệu phân tích truy vấn và xây dựng kế hoạch thực thi. Hai kế hoạch khác nhau vẫn có thể trả về cùng kết quả theo ngữ nghĩa SQL. Vì vậy, khi cần thứ tự đầu ra xác định, phải mô tả rõ bằng `ORDER BY`; không nên dựa vào thứ tự tình cờ của một lần chạy.

### 3.2. Java Stream: mô tả pipeline biến đổi

Stream API cho phép ghép các phép toán trên một nguồn dữ liệu:

```java
List<String> names = customers.stream()
    .filter(Customer::isActive)
    .map(Customer::getName)
    .sorted()
    .toList();
```

Các thao tác trung gian như `filter`, `map` thường được thực hiện lười (*lazy*): chúng mô tả pipeline và chỉ được kích hoạt khi có thao tác kết thúc như `toList`, `count` hoặc `forEach`. Điều này cho phép API phối hợp các thao tác trong quá trình duyệt.

Stream có thể chạy tuần tự hoặc song song. Tuy nhiên, không phải cứ gọi `parallel()` là chương trình sẽ nhanh hơn. Chi phí chia việc, kết hợp kết quả, kích thước dữ liệu và đặc tính của thao tác đều ảnh hưởng đến hiệu năng. Hàm truyền vào pipeline cũng nên tránh phụ thuộc vào thứ tự gọi hoặc sửa trạng thái dùng chung; những tác dụng phụ như vậy có thể làm kết quả khó dự đoán, đặc biệt khi chạy song song.

Stream mang phong cách khai báo ở mức mô tả phép biến đổi, nhưng vẫn nằm trong một ngôn ngữ đa mô hình. Java cho phép kết hợp Stream với vòng lặp, lệnh điều kiện và các thao tác có tác dụng phụ. Vì thế, một API hoặc cú pháp riêng lẻ không tự động làm toàn bộ chương trình trở thành khai báo.

### 3.3. Lập trình logic: mô tả sự kiện và quy tắc

Trong lập trình logic, chương trình được xây dựng từ các sự kiện và quy tắc. Thay vì viết từng bước để tìm một quan hệ, người viết mô tả quan hệ đó được suy ra như thế nào.

Ví dụ theo cú pháp kiểu Prolog:

```prolog
parent(anna, ben).
parent(ben, chi).

ancestor(X, Y) :- parent(X, Y).
ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).
```

Hai dòng đầu là sự kiện về quan hệ cha mẹ. Hai quy tắc sau định nghĩa quan hệ tổ tiên: một người là tổ tiên trực tiếp của người kia, hoặc là tổ tiên của một người có quan hệ cha mẹ với người kia. Khi truy vấn `ancestor(anna, Y)`, engine tìm các giá trị của `Y` thỏa quy tắc.

Người viết tập trung vào quan hệ logic. Engine chịu trách nhiệm tìm kiếm và suy diễn theo cơ chế của ngôn ngữ. Với tập quy tắc phức tạp, thứ tự tìm kiếm, đệ quy, vòng lặp và kích thước không gian suy diễn vẫn cần được cân nhắc.

### 3.4. Lập trình ràng buộc: mô tả miền giá trị và điều kiện

Trong bài toán ràng buộc, người viết khai báo các biến, miền giá trị và điều kiện mà nghiệm phải thỏa. Ví dụ, hai số nguyên `x` và `y` cần có tổng bằng 10, đồng thời `x` lớn hơn `y`:

```text
x, y là số nguyên
0 <= x <= 10
0 <= y <= 10
x + y = 10
x > y
```

Một solver có thể tìm ra một nghiệm như `x = 6`, `y = 4`, hoặc liệt kê các nghiệm phù hợp tùy yêu cầu. Nếu bài toán có nhiều nghiệm, các ràng buộc xác định tập nghiệm chứ chưa nhất thiết xác định một nghiệm duy nhất. Muốn chọn nghiệm theo tiêu chí, cần khai báo thêm hàm mục tiêu, chẳng hạn tối thiểu hóa chi phí.

Đây là cách tư duy hữu ích cho lập lịch, phân công, định tuyến, phân bổ tài nguyên và các bài toán cần thỏa nhiều điều kiện đồng thời.

### 3.5. DSL và cấu hình trạng thái mong muốn

Ngôn ngữ chuyên biệt cho miền (*domain-specific language*, DSL) cung cấp cú pháp phù hợp với một lĩnh vực. SQL, ngôn ngữ truy vấn, cấu hình hạ tầng và nhiều ngôn ngữ mô tả quy trình đều có thể là DSL. Tuy nhiên, **DSL không đồng nghĩa với khai báo**: một DSL có thể mô tả tuần tự các bước, hoặc mô tả trạng thái và quy tắc. Cần xem ngữ nghĩa của nó để phân loại, không chỉ nhìn hình thức ngắn gọn hay dạng YAML.

Ví dụ, một trích đoạn trong cấu hình trạng thái mong muốn có thể mô tả ứng dụng cần chạy với ba bản sao:

```yaml
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
```

Trong mô hình điều khiển như Kubernetes, bộ điều khiển quan sát trạng thái hiện tại, so sánh với cấu hình mong muốn và thực hiện các thay đổi cần thiết để đưa hệ thống về gần trạng thái đích. Nếu một bản sao bị mất, bộ điều khiển có thể tạo bản sao thay thế. Người khai báo số lượng mong muốn; controller quyết định các hành động cụ thể trong phạm vi trách nhiệm của nó.

Đây là mô hình **desired state**. Nó thường đi cùng vòng lặp đối soát (*reconciliation loop*): quan sát, so sánh, điều chỉnh, rồi quan sát lại. Trạng thái thực tế có thể chưa khớp ngay sau khi gửi cấu hình; hệ thống cần thời gian để hội tụ. Một mô tả trạng thái mong muốn cũng có thể gây ra thay đổi thật đối với tài nguyên bên ngoài, nên vẫn phải kiểm soát quyền, phạm vi và tác động của lần áp dụng.

## 4. Engine biến mô tả thành hành động như thế nào?

Một chương trình khai báo không tự chạy. Phải có thành phần hiểu được mô tả và thực thi nó: hệ quản trị cơ sở dữ liệu, thư viện Stream, solver, trình thông dịch DSL hoặc controller. Mỗi loại engine có quy trình riêng, nhưng có thể hình dung qua các chặng khái quát sau:

```mermaid
flowchart TD
    A[Mô tả kết quả và ràng buộc] --> B[Phân tích cú pháp và ngữ nghĩa]
    B --> C[Mô hình hóa hoặc lập kế hoạch]
    C --> D[Tối ưu trong giới hạn ngữ nghĩa]
    D --> E[Thực thi hoặc đối soát trạng thái]
    E --> F[Kết quả và trạng thái quan sát được]
```

1. **Phân tích cú pháp và ngữ nghĩa:** kiểm tra mô tả có hợp lệ hay không, tên bảng hoặc trường có tồn tại không, kiểu dữ liệu có tương thích không, ràng buộc có thể diễn giải được không.
2. **Xây dựng mô hình hoặc kế hoạch:** chuyển mô tả thành biểu diễn nội bộ. Với SQL, đó có thể là cây truy vấn và kế hoạch logic; với solver, đó là mô hình biến và ràng buộc; với controller, đó là thông tin về trạng thái đích cần đối chiếu.
3. **Tối ưu:** chọn cách thực thi có chi phí phù hợp mà vẫn giữ ngữ nghĩa được cam kết. Cơ sở dữ liệu có thể chọn chỉ mục hoặc thứ tự kết hợp bảng; solver có thể áp dụng kỹ thuật tìm kiếm và cắt tỉa; Stream runtime phối hợp các thao tác theo hợp đồng API.
4. **Thực thi hoặc đối soát:** chạy kế hoạch, tìm nghiệm, biến đổi luồng hoặc điều chỉnh tài nguyên. Một số engine hoàn thành trong một lần chạy; một số hệ thống trạng thái mong muốn liên tục đối soát trong thời gian dài.
5. **Trả kết quả và quan sát:** cung cấp dữ liệu, nghiệm, trạng thái hoặc lỗi. Log, metric, kế hoạch truy vấn và trạng thái đối soát giúp người vận hành hiểu hệ thống đã làm gì.

Đây là mô hình khái quát để suy nghĩ, không phải mọi engine đều có đúng năm bước hay cùng một kiểu tối ưu. Chẳng hạn, SQL thường lập kế hoạch trước khi chạy truy vấn; controller trạng thái mong muốn có thể lặp lại quá trình quan sát và điều chỉnh nhiều lần.

### Ngữ nghĩa giới hạn quyền tối ưu của engine

Engine được quyền chọn cách thực thi khi lựa chọn đó vẫn tuân thủ hợp đồng ngôn ngữ hoặc API. Ví dụ, cơ sở dữ liệu có thể đổi thứ tự join nếu kết quả theo ngữ nghĩa truy vấn vẫn được bảo toàn. Nhưng nếu truy vấn yêu cầu sắp xếp bằng `ORDER BY`, engine phải trả dữ liệu theo thứ tự đã nêu.

Tương tự, Stream có thể phối hợp cách duyệt, nhưng không được tùy ý bỏ qua một thao tác có ý nghĩa đối với kết quả. Với bài toán ràng buộc, solver phải tìm nghiệm thỏa toàn bộ điều kiện đã khai báo. Với desired state, controller cần tiến tới trạng thái đích trong giới hạn chính sách và khả năng của hệ thống.

Do đó, mô tả khai báo càng rõ về điều kiện và ngữ nghĩa thì engine càng có cơ sở để tối ưu an toàn. Nếu người viết dựa vào một hành vi không được cam kết, chẳng hạn thứ tự hàng SQL không có `ORDER BY`, kết quả có thể thay đổi khi dữ liệu hoặc kế hoạch thực thi thay đổi.

## 5. Lợi ích và giới hạn của cách tiếp cận khai báo

**Tập trung vào ý nghĩa nghiệp vụ.** Một truy vấn hoặc tập ràng buộc có thể gần với cách người dùng mô tả nhu cầu hơn một chuỗi vòng lặp và cập nhật biến. Người đọc dễ kiểm tra điều kiện nào quyết định kết quả.

**Cho engine cơ hội tối ưu.** Khi mô tả không khóa chặt một thuật toán, engine có thể chọn chỉ mục, thứ tự kết hợp dữ liệu, chiến lược tìm kiếm hoặc cách phân phối công việc phù hợp với tình trạng thực tế.

**Giảm mã điều khiển lặp lại.** Người viết không phải tự cài đặt lại những cơ chế phổ biến như lọc dữ liệu, nhóm, suy diễn hoặc đối soát trạng thái nếu nền tảng đã cung cấp chúng.

Tuy vậy, khai báo cũng có những giới hạn cần hiểu rõ:

- **Chi phí thực thi có thể khó nhìn thấy.** Một câu truy vấn ngắn vẫn có thể quét lượng dữ liệu lớn hoặc tạo phép join tốn kém. Cần xem kế hoạch truy vấn, đo thời gian và kiểm tra chỉ mục khi hiệu năng quan trọng.
- **Hành vi phụ thuộc vào ngữ nghĩa engine.** Cần hiểu cách xử lý `NULL` trong SQL, thứ tự của Stream, quy tắc suy diễn của ngôn ngữ logic hoặc chính sách đối soát của controller.
- **Không phải mọi chi tiết đều có thể giao cho engine.** Khi thuật toán, thứ tự thao tác hoặc cách quản lý tài nguyên là yêu cầu cốt lõi, cách viết mệnh lệnh có thể rõ ràng và dễ kiểm soát hơn.
- **Tác dụng phụ vẫn tồn tại.** Một lệnh SQL `UPDATE`, một pipeline gọi dịch vụ bên ngoài hoặc một lần áp dụng cấu hình hạ tầng đều có thể thay đổi trạng thái thật. “Khai báo” không có nghĩa là “không có tác dụng phụ”.
- **Có thể xuất hiện tính không xác định hoặc không ổn định.** Chạy song song, dữ liệu thay đổi đồng thời, các nghiệm tương đương hoặc vòng lặp đối soát có thể làm thời điểm và thứ tự quan sát kết quả khác nhau. Nếu ứng dụng cần một lựa chọn cụ thể, phải khai báo tiêu chí chọn và xử lý đồng thời phù hợp.

Vì vậy, không có quy tắc rằng khai báo luôn tốt hơn mệnh lệnh. Cách tiếp cận phù hợp phụ thuộc vào việc bài toán có thể được diễn đạt rõ bằng kết quả, quan hệ và ràng buộc hay không, cũng như mức kiểm soát thực thi mà hệ thống cần.

## 6. Kiểm thử và đánh giá một mô tả khai báo

Vì mã khai báo thường giao quyền thực thi cho engine, kiểm thử cần tập trung vào hợp đồng của mô tả và hành vi quan sát được.

### Kiểm tra tính đúng của kết quả

- Chuẩn bị dữ liệu đại diện cho trường hợp bình thường, dữ liệu rỗng, giá trị biên và dữ liệu không hợp lệ.
- So sánh kết quả thực tế với kết quả mong đợi hoặc một tập thuộc tính phải đúng.
- Với truy vấn, kiểm tra cả trường hợp trùng lặp, giá trị thiếu và điều kiện lọc. Nếu thứ tự có ý nghĩa, kiểm tra rằng truy vấn khai báo `ORDER BY`.
- Với solver, xác minh mọi nghiệm trả về đều thỏa tất cả ràng buộc; đồng thời kiểm tra trường hợp không có nghiệm và trường hợp có nhiều nghiệm.
- Với desired state, kiểm tra hệ thống có hội tụ về trạng thái đích, xử lý được sai lệch và không tạo thay đổi ngoài phạm vi dự kiến.

### Kiểm tra tính ổn định và hiệu năng

- Đo với kích thước dữ liệu gần thực tế và ở các mức tải khác nhau.
- Kiểm tra kế hoạch thực thi hoặc công cụ quan sát của engine khi chi phí vượt kỳ vọng.
- Với xử lý song song, kiểm tra tính đúng khi thứ tự thực thi thay đổi và tránh chia sẻ trạng thái có thể bị sửa đồng thời.
- Với vòng lặp đối soát, kiểm tra khả năng chạy lặp an toàn, cách xử lý lỗi tạm thời và hành vi khi trạng thái đích thay đổi trong lúc đang thực hiện.

### Kiểm tra tác dụng phụ

Xác định rõ mô tả có đọc, ghi, tạo, xóa hay thay đổi tài nguyên nào. Với thao tác có ảnh hưởng lớn, cần có môi trường thử nghiệm, quyền tối thiểu, bản xem trước hoặc kế hoạch áp dụng nếu nền tảng hỗ trợ. Kiểm tra tính lặp lại: chạy lại cùng một mô tả có tạo ra thay đổi ngoài dự kiến hay không?

Một câu hỏi hữu ích khi review là: **nếu engine thay đổi kế hoạch thực thi nhưng vẫn tuân thủ ngữ nghĩa, chương trình có còn cho kết quả đúng không?** Nếu câu trả lời là không, có thể mã đang phụ thuộc vào một chi tiết triển khai chưa được bảo đảm.

## 7. Cách chọn điểm cân bằng giữa khai báo và mệnh lệnh

Hãy ưu tiên mô tả khai báo khi yêu cầu chủ yếu là:

- Chọn, lọc, kết hợp hoặc tổng hợp dữ liệu.
- Nêu quan hệ và quy tắc để suy ra thông tin.
- Tìm một hoặc nhiều phương án thỏa tập ràng buộc.
- Mô tả cấu trúc hoặc trạng thái đích để một engine quản lý.

Cách viết mệnh lệnh thường phù hợp khi cần:

- Điều khiển chính xác thứ tự các bước và nhánh xử lý.
- Thực hiện thuật toán chuyên biệt mà engine khai báo không hỗ trợ.
- Quản lý vòng đời tài nguyên hoặc xử lý tác dụng phụ theo một quy trình cụ thể.
- Phản ứng theo từng sự kiện với trạng thái trung gian cần được kiểm soát rõ ràng.

Trong thực tế, hai cách tiếp cận thường kết hợp. Một ứng dụng có thể dùng SQL để truy vấn dữ liệu, Stream để biến đổi kết quả, solver để xếp lịch và mã mệnh lệnh để gọi dịch vụ hoặc xử lý lỗi. Ranh giới tốt là ranh giới mà mỗi phần diễn đạt được đúng loại quyết định mà nó chịu trách nhiệm.

## 8. Checklist khi đọc hoặc viết mã khai báo

1. Kết quả, trạng thái hoặc tập nghiệm mong muốn là gì?
2. Điều kiện, quan hệ và ràng buộc nào định nghĩa kết quả hợp lệ?
3. Có cần tiêu chí tối ưu hoặc thứ tự kết quả cụ thể không?
4. Engine nào diễn giải mô tả, và ngữ nghĩa của engine cam kết điều gì?
5. Engine được phép tự chọn những chi tiết thực thi nào?
6. Mô tả có thể gây tác dụng phụ nào, trên tài nguyên nào?
7. Có thể kiểm thử kết quả, trường hợp biên, hiệu năng và khả năng chạy lặp ra sao?

Khi trả lời được các câu hỏi này, ta có thể chuyển từ việc nghĩ “máy phải làm từng bước nào?” sang “điều gì phải đúng sau khi hệ thống xử lý?”. Đó là mô hình tư duy cốt lõi của lập trình khai báo: mô tả kết quả và quy tắc một cách rõ ràng, rồi để engine thực hiện trong phạm vi ngữ nghĩa đã xác định.
