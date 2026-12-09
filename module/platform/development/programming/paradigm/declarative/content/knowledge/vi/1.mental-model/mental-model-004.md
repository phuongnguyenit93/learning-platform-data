# Các thành phần chính: đặc tả, dữ liệu, bộ thực thi và kết quả

Trong **Declarative Programming (lập trình khai báo)**, người viết mô tả kết quả, quy tắc hoặc trạng thái cần đạt. Bộ thực thi (engine) quyết định cách biến mô tả đó thành kết quả cụ thể. Vì vậy, để hiểu một chương trình khai báo, ta nên nhìn vào bốn thành phần: **đặc tả**, **dữ liệu**, **bộ thực thi** và **kết quả**.

Bốn thành phần này là một mô hình tư duy, không nhất thiết tương ứng với bốn tệp hay bốn tiến trình riêng. Trong SQL, chúng có thể xuất hiện ngay trong một truy vấn và hệ quản trị cơ sở dữ liệu. Trong Java Stream, chúng nằm trong nguồn dữ liệu, pipeline thao tác, thư viện Stream và collection thu được. Với cấu hình desired state, đặc tả mô tả trạng thái đích, trạng thái hiện tại cung cấp dữ liệu để đối chiếu, controller thực hiện việc hội tụ và cụm hệ thống là trạng thái kết quả.

```mermaid
flowchart LR
    S[Đặc tả<br/>Điều cần đạt] --> E[Bộ thực thi<br/>Diễn giải, lập kế hoạch, thực hiện]
    D[Dữ liệu<br/>Đầu vào và trạng thái hiện tại] --> E
    E --> R[Kết quả<br/>Giá trị hoặc trạng thái mới]
    R -. kiểm tra theo yêu cầu .-> S
```

## 1. Đặc tả: mô tả điều cần đạt

**Đặc tả (specification)** là phần diễn đạt yêu cầu của chương trình. Nó trả lời những câu hỏi như:

- Cần lấy những bản ghi nào?
- Những điều kiện nào phải luôn đúng?
- Dữ liệu cần được biến đổi hoặc tổng hợp ra sao?
- Hệ thống cần đạt trạng thái nào?

Một đặc tả có thể là câu truy vấn SQL, chuỗi thao tác trên Java Stream, tập luật logic, biểu thức ràng buộc, một DSL (ngôn ngữ chuyên biệt cho miền bài toán), hoặc tệp cấu hình mô tả trạng thái mong muốn.

Ví dụ, yêu cầu “tính tổng doanh thu của từng khách hàng từ các đơn đã thanh toán, rồi chỉ giữ khách hàng có tổng doanh thu trên một triệu” mô tả điều cần có trong kết quả. Đặc tả không cần chỉ rõ phải duyệt đơn hàng bằng vòng lặp nào, dùng cấu trúc dữ liệu trung gian nào hay phân chia công việc cho bao nhiêu luồng.

Một đặc tả tốt cần đủ rõ để engine có thể diễn giải mà không phải đoán ý định. Các chi tiết có ảnh hưởng đến tính đúng đắn cần được nêu rõ: điều kiện lọc, cách nhóm, đơn vị đo, cách xử lý giá trị thiếu, quy tắc làm tròn, thứ tự đầu ra nếu thứ tự có ý nghĩa và cách xử lý trường hợp biên.

Đặc tả cũng xác định **ngữ nghĩa** của yêu cầu. Chẳng hạn, trong SQL, một truy vấn không có `ORDER BY` không cam kết thứ tự các dòng. Nếu người dùng yêu cầu danh sách theo doanh thu giảm dần, thứ tự đó phải được ghi thành một phần của truy vấn. Nếu hai khách hàng có cùng doanh thu và thứ tự giữa họ quan trọng, cần thêm tiêu chí phân xử để kết quả ổn định.

## 2. Dữ liệu: đối tượng mà đặc tả áp dụng lên

**Dữ liệu (data)** là thông tin đầu vào mà engine dùng để đánh giá hoặc thực hiện đặc tả. Dữ liệu có thể là:

- Các dòng trong bảng cơ sở dữ liệu.
- Danh sách đối tượng trong bộ nhớ.
- Các sự kiện, thông điệp hoặc bản ghi được đọc từ một nguồn bên ngoài.
- Các sự kiện và trạng thái hiện tại của một hệ thống cần được điều chỉnh.
- Các sự kiện nền (facts) mà một engine logic dùng để suy luận.

Dữ liệu thường đi kèm cấu trúc hoặc lược đồ (schema): tên trường, kiểu dữ liệu, quan hệ và các giới hạn hợp lệ. Đặc tả tham chiếu đến cấu trúc đó. Ví dụ, điều kiện `status = 'PAID'` chỉ có ý nghĩa khi dữ liệu có trường `status` với quy ước giá trị phù hợp.

Đặc tả và dữ liệu có vai trò khác nhau. Đặc tả nêu quy tắc cần áp dụng; dữ liệu cung cấp các giá trị để quy tắc được đánh giá. Cùng một đặc tả chạy trên hai tập dữ liệu khác nhau có thể cho hai kết quả khác nhau. Ngược lại, cùng một tập dữ liệu có thể được dùng bởi nhiều đặc tả để trả lời những câu hỏi khác nhau.

Ranh giới này đôi khi không nằm ở hai nơi vật lý riêng biệt. Một tệp cấu hình có thể chứa cả tham số mong muốn và thông tin định danh tài nguyên; một câu truy vấn có thể chứa giá trị lọc trực tiếp. Điều quan trọng là phân biệt về mặt ý nghĩa: phần nào nói lên yêu cầu, phần nào là thông tin được yêu cầu xử lý.

Chất lượng dữ liệu ảnh hưởng trực tiếp đến kết quả. Dữ liệu trùng lặp, sai kiểu, thiếu trường, cũ hoặc không nhất quán có thể làm một đặc tả đúng vẫn tạo ra kết quả sai với kỳ vọng. Vì vậy, cần xem xét lược đồ, tính đầy đủ, tính hợp lệ, thời điểm cập nhật và nguồn gốc dữ liệu cùng với đặc tả.

## 3. Bộ thực thi: diễn giải và quyết định cách thực hiện

**Bộ thực thi (engine)** là thành phần hiểu đặc tả, kết hợp nó với dữ liệu và thực hiện công việc cần thiết. Tùy công nghệ, engine có thể là hệ quản trị cơ sở dữ liệu, thư viện chạy pipeline, bộ suy luận logic, trình thông dịch DSL hoặc controller điều phối trạng thái hệ thống.

Một engine thường thực hiện một số công việc sau:

1. **Phân tích và kiểm tra:** xác định cú pháp, tên trường, kiểu dữ liệu và những điều kiện mà đặc tả phải đáp ứng.
2. **Lập kế hoạch:** chuyển đặc tả thành một kế hoạch thực thi có thể chạy được.
3. **Tối ưu:** chọn cách thực hiện phù hợp dựa trên dữ liệu, chỉ mục, tài nguyên, chi phí ước tính hoặc khả năng song song.
4. **Thực hiện hoặc điều phối:** đọc dữ liệu, tính toán, suy luận, gọi thao tác cần thiết hoặc điều chỉnh trạng thái hệ thống.
5. **Trả kết quả và thông tin vận hành:** cung cấp giá trị đầu ra, trạng thái mới, lỗi, số liệu hoặc dấu vết thực thi tùy engine.

Đây là lý do hai chương trình khai báo có cùng ý nghĩa có thể được thực hiện theo những cách khác nhau. Một hệ quản trị cơ sở dữ liệu có thể chọn quét toàn bảng, dùng chỉ mục hoặc đổi thứ tự một số phép toán nếu việc đó vẫn bảo toàn ngữ nghĩa truy vấn. Người viết nêu điều cần lấy; optimizer chọn kế hoạch phù hợp với dữ liệu và tài nguyên hiện có.

Khả năng tối ưu phụ thuộc vào cách đặc tả được viết và những bảo đảm ngữ nghĩa mà engine có thể dựa vào. Các hàm thuần (pure functions), biểu thức không có tác dụng phụ và phép biến đổi có tính kết hợp thường tạo thêm cơ hội tối ưu hoặc chạy song song. Ngược lại, thao tác phụ thuộc thứ tự, đọc ghi trạng thái dùng chung hoặc gọi dịch vụ bên ngoài có thể giới hạn khả năng đổi thứ tự hay phân chia công việc.

Engine cũng là nơi gắn với những chi tiết vận hành cụ thể: phiên bản, cấu hình, giới hạn tài nguyên, chiến lược lập lịch, cách xử lý lỗi và mức nhất quán. Do đó, cùng một đặc tả không tự bảo đảm hiệu năng hoặc hành vi giống hệt trên mọi engine. Cần hiểu những bảo đảm mà engine đang sử dụng cung cấp.

## 4. Kết quả: giá trị được tạo ra hoặc trạng thái đạt được

**Kết quả (result)** là điều engine tạo ra sau khi áp dụng đặc tả lên dữ liệu. Hình thức kết quả phụ thuộc vào bài toán:

- Một tập dòng hoặc một giá trị tổng hợp từ truy vấn SQL.
- Một collection, object hoặc giá trị tính toán từ Java Stream.
- Một hay nhiều nghiệm, hoặc kết luận đúng/sai từ engine logic.
- Một kế hoạch, cấu hình đã kiểm tra hoặc biểu thức được đánh giá từ DSL.
- Trạng thái tài nguyên đã hội tụ về trạng thái mong muốn trong hệ thống điều phối.

Kết quả cần được đánh giá theo ý nghĩa của đặc tả. Việc chương trình chạy không báo lỗi chỉ chứng minh rằng engine đã thực hiện được một công việc nào đó; điều đó chưa chứng minh kết quả đáp ứng yêu cầu nghiệp vụ. Ta cần đối chiếu kết quả với điều kiện, bất biến hoặc ví dụ đầu ra đã xác định.

Với truy vấn đọc dữ liệu, kết quả thường là dữ liệu trả về. Với cấu hình desired state, kết quả có thể là thay đổi trong thế giới bên ngoài: tạo tài nguyên, cập nhật cấu hình hoặc khởi động lại một thành phần. Một số engine tiếp tục quan sát hệ thống và điều chỉnh lại khi trạng thái thực tế lệch khỏi trạng thái đích. Khi đó, kết quả không nhất thiết xuất hiện ngay tại thời điểm gửi đặc tả; nó có thể đạt được sau một khoảng thời gian hội tụ.

## 5. Nhìn bốn thành phần qua các công nghệ

| Công nghệ | Đặc tả | Dữ liệu | Bộ thực thi | Kết quả |
|---|---|---|---|---|
| SQL | Câu truy vấn, điều kiện lọc, nhóm, phép nối và sắp xếp | Bảng, dòng, lược đồ và chỉ mục liên quan | Hệ quản trị cơ sở dữ liệu, parser, optimizer và executor | Tập dòng hoặc giá trị được truy vấn |
| Java Stream | Pipeline gồm `filter`, `map`, `groupingBy`, `reduce`... | Collection, mảng hoặc nguồn Stream | Stream API và runtime Java | Collection, giá trị tổng hợp hoặc hành động kết thúc pipeline |
| Logic/constraint | Sự kiện, luật và ràng buộc | Facts, miền giá trị và trạng thái cần xét | Bộ suy luận hoặc bộ giải ràng buộc | Kết luận, tập nghiệm hoặc lời gán thỏa mãn |
| DSL/cấu hình desired state | Tài nguyên và thuộc tính mong muốn | Trạng thái hiện tại cùng thông tin môi trường | Trình thông dịch, controller hoặc hệ thống điều phối | Giá trị được đánh giá hoặc trạng thái thực tế được điều chỉnh |

Bảng này giúp nhận ra một điểm chung dù cú pháp và cách vận hành khác nhau: đặc tả luôn cần được diễn giải trong một ngữ cảnh dữ liệu bởi một engine, và ta cần xác định kết quả nào chứng minh yêu cầu đã được đáp ứng.

## 6. Ví dụ 1: truy vấn SQL

Giả sử có bảng `orders` với các cột `customer_id`, `total_amount` và `status`. Yêu cầu là tính tổng tiền của các đơn đã thanh toán theo khách hàng, sau đó chỉ lấy khách hàng có tổng trên một triệu.

```sql
SELECT
    customer_id,
    SUM(total_amount) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(total_amount) > 1000000;
```

Trong ví dụ này:

- **Đặc tả:** `WHERE` xác định đơn được tính; `GROUP BY` xác định cách gom theo khách hàng; `SUM` tính tổng; `HAVING` lọc các nhóm theo tổng doanh thu.
- **Dữ liệu:** các dòng trong `orders`, kiểu dữ liệu của từng cột và quy ước rằng `PAID` biểu thị đơn đã thanh toán.
- **Bộ thực thi:** hệ quản trị cơ sở dữ liệu phân tích truy vấn, lập kế hoạch, có thể dùng chỉ mục hoặc chọn cách quét và nhóm phù hợp, rồi thực hiện kế hoạch.
- **Kết quả:** mỗi dòng biểu diễn một khách hàng thỏa điều kiện cùng tổng tiền tương ứng.

Ta không chỉ định engine phải đọc bảng theo thứ tự nào hay phải dùng thuật toán nhóm nào. Nếu cần thứ tự đầu ra, phải bổ sung `ORDER BY`, chẳng hạn `ORDER BY revenue DESC, customer_id`. Nếu `total_amount` có thể là `NULL`, cần hiểu quy tắc tổng hợp và quyết định liệu dữ liệu thiếu có phải được xử lý riêng hay không.

## 7. Ví dụ 2: pipeline Java Stream

Với một danh sách đơn hàng trong bộ nhớ, có thể diễn đạt việc tính tổng theo khách hàng bằng Stream:

```java
Map<String, Long> revenueByCustomer = orders.stream()
    .filter(Order::isPaid)
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.summingLong(Order::totalAmount)
    ));

List<Map.Entry<String, Long>> result = revenueByCustomer.entrySet().stream()
    .filter(entry -> entry.getValue() > 1_000_000L)
    .sorted(Map.Entry.<String, Long>comparingByValue().reversed())
    .collect(Collectors.toList());
```

Ở đây, `orders` là dữ liệu; các thao tác lọc, nhóm, tính tổng, lọc tiếp và sắp xếp tạo thành đặc tả của pipeline; Stream API cùng runtime Java là bộ thực thi; `result` là danh sách kết quả.

Các thao tác trung gian của Stream thường được đánh giá lười (lazy): pipeline chỉ mô tả phép biến đổi, còn thao tác kết thúc như `collect` mới kích hoạt việc duyệt và tính toán. Điều này cho phép thư viện phối hợp các bước trong quá trình xử lý. Tuy nhiên, Java Stream không tự động làm mọi đoạn mã trở nên khai báo. Nếu các hàm truyền vào có tác dụng phụ, phụ thuộc trạng thái dùng chung hoặc dựa vào thứ tự không được bảo đảm, kết quả có thể khó dự đoán, đặc biệt khi dùng xử lý song song.

## 8. Ví dụ 3: luật logic và ràng buộc

Trong một hệ luật, ta có thể mô tả điều kiện một người đủ tiêu chuẩn:

```prolog
eligible(Person) :-
    active(Person),
    age(Person, Years),
    Years >= 18,
    not suspended(Person).
```

Các sự kiện như `active(alex)`, `age(alex, 21)` là dữ liệu. Luật `eligible(Person)` là đặc tả. Khi yêu cầu engine kiểm tra `eligible(alex)`, bộ suy luận tìm cách đối chiếu các sự kiện với các điều kiện trong luật. Kết quả có thể là kết luận `true`/`false`; trong bài toán tổng quát, engine có thể trả về nhiều giá trị `Person` thỏa luật.

Với bài toán ràng buộc, đặc tả thường nêu miền giá trị và điều kiện phải thỏa, ví dụ `x + y = 10`, `x > 0`, `y > 0`. Bộ giải tìm một hoặc nhiều cách gán giá trị phù hợp. Người viết mô tả tập nghiệm hợp lệ, còn chiến lược tìm kiếm cụ thể thuộc về solver. Nếu có nhiều nghiệm và yêu cầu chọn nghiệm tối ưu, đặc tả cần thêm hàm mục tiêu hoặc quy tắc lựa chọn.

## 9. Ví dụ 4: cấu hình trạng thái mong muốn

Một cấu hình triển khai có thể mô tả rằng ứng dụng cần có ba bản sao đang chạy:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: example/web:1.0
```

Phần `spec` mô tả trạng thái mong muốn. Trạng thái hiện tại của cụm, thông tin tài nguyên và trạng thái các Pod là dữ liệu mà hệ thống điều phối cần quan sát. Controller là một phần của bộ thực thi: nó so sánh trạng thái hiện tại với trạng thái đích rồi tạo, xóa hoặc điều chỉnh tài nguyên để giảm chênh lệch. Kết quả mong muốn là Deployment có ba bản sao phù hợp với cấu hình.

Ví dụ này cho thấy một kết quả khai báo có thể là **trạng thái của hệ thống**, không chỉ là một giá trị được trả về. Controller thường chạy lặp lại để tiếp tục hội tụ khi có lỗi hoặc khi trạng thái thực tế thay đổi. Vì thế, cần quan tâm đến thời gian hội tụ, khả năng thử lại, tính lặp an toàn (idempotency) và tác dụng phụ của các thao tác điều chỉnh.

## 10. Cách kiểm tra một mô hình khai báo

Khi đọc hoặc thiết kế một chương trình khai báo, hãy lần lượt trả lời bốn câu hỏi:

1. **Đặc tả nói điều gì?** Viết lại yêu cầu bằng ngôn ngữ rõ ràng; xác định điều kiện, bất biến, thứ tự có ý nghĩa và các trường hợp biên.
2. **Dữ liệu đến từ đâu và có đáng tin cậy không?** Kiểm tra schema, kiểu, giá trị thiếu, dữ liệu trùng, độ mới và quyền truy cập.
3. **Engine bảo đảm điều gì?** Tìm hiểu cách engine diễn giải đặc tả, tối ưu, xử lý lỗi, chạy song song và quản lý tác dụng phụ.
4. **Kết quả nào chứng minh yêu cầu đúng?** Xác định đầu ra hoặc trạng thái đích, rồi kiểm tra nó bằng ví dụ, bất biến hoặc điều kiện nghiệm thu.

Một số cách kiểm thử hữu ích:

- **Kiểm thử theo ví dụ:** chuẩn bị đầu vào nhỏ, biết trước kết quả mong đợi và so sánh đầu ra thực tế.
- **Kiểm thử bất biến:** kiểm tra các thuộc tính phải luôn đúng, chẳng hạn tổng doanh thu chỉ tính đơn đã thanh toán hoặc mọi tài nguyên sau hội tụ đều có cấu hình bắt buộc.
- **Kiểm thử trường hợp biên:** thử dữ liệu rỗng, giá trị `NULL`, bản ghi trùng, ngưỡng bằng đúng giá trị biên, nhiều nghiệm hoặc tài nguyên không thể tạo.
- **Kiểm thử tác dụng phụ:** quan sát thao tác ghi, gọi mạng, tạo tài nguyên và hành vi khi chạy lại. Với cấu hình hạ tầng, nên xem kế hoạch thay đổi hoặc dùng môi trường thử nghiệm trước khi áp dụng.
- **Đo hiệu năng trên dữ liệu đại diện:** xem kế hoạch truy vấn, thời gian, bộ nhớ, số lần gọi dịch vụ và mức sử dụng tài nguyên. Kết quả đúng trên dữ liệu nhỏ chưa nói lên khả năng vận hành ở quy mô thật.

Lưu ý rằng **khai báo không đồng nghĩa với không có tác dụng phụ**. Một truy vấn `SELECT` thường chỉ đọc dữ liệu, nhưng truy vấn ghi có thể thay đổi cơ sở dữ liệu. Một controller desired state có thể tạo hoặc xóa tài nguyên. Một pipeline Stream có thể gọi hàm ghi log, cập nhật trạng thái hoặc gọi dịch vụ nếu người viết đưa các thao tác đó vào. Cần xác định rõ ranh giới giữa tính toán và hành động bên ngoài.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Đặc tả chính là cách chương trình chạy | Đặc tả mô tả ý nghĩa yêu cầu; engine chọn kế hoạch thực hiện theo các bảo đảm ngữ nghĩa. |
| Dữ liệu đúng thì kết quả chắc chắn đúng | Kết quả còn phụ thuộc đặc tả, cách diễn giải của engine và chất lượng dữ liệu tại thời điểm chạy. |
| Mọi engine đều thực hiện cùng một đặc tả giống hệt nhau | Cần kiểm tra chuẩn ngữ nghĩa, phiên bản và các giới hạn riêng của engine. |
| Chạy thành công nghĩa là đáp ứng yêu cầu | Phải kiểm tra đầu ra hoặc trạng thái thực tế theo điều kiện nghiệm thu. |
| Khai báo luôn thuần túy và không gây thay đổi | Một số engine thực hiện ghi dữ liệu, gọi dịch vụ hoặc điều chỉnh tài nguyên. |
| Desired state có hiệu lực ngay khi gửi cấu hình | Nhiều hệ thống cần thời gian để controller quan sát và hội tụ về trạng thái đích. |

## 12. Tự kiểm tra mức độ hiểu

Giả sử một nhóm vận hành khai báo rằng dịch vụ cần chạy hai bản sao, dùng phiên bản ảnh mới và chỉ nhận lưu lượng khi kiểm tra sức khỏe thành công. Hãy thử phân loại:

- Những dòng cấu hình nào mô tả **đặc tả**?
- Thông tin nào thuộc **dữ liệu** mà engine cần quan sát, chẳng hạn trạng thái bản sao hiện tại và kết quả health check?
- Thành phần nào đóng vai trò **bộ thực thi** và quyết định tạo, cập nhật hoặc loại bỏ bản sao?
- Những dấu hiệu nào chứng minh **kết quả** đã đạt, và cần chờ bao lâu để xác nhận hệ thống hội tụ?

Nếu phân biệt được bốn phần này, ta có thể phân tích một hệ thống khai báo mà không bị lệ thuộc vào cú pháp của riêng SQL, Java Stream, ngôn ngữ logic hay tệp cấu hình. Ta biết yêu cầu nằm ở đâu, dữ liệu nào ảnh hưởng đến nó, engine chịu trách nhiệm thực hiện phần nào và cần quan sát điều gì để kết luận chương trình hoạt động đúng.
