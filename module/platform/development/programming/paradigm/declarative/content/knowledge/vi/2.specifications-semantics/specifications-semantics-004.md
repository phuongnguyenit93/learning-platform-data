# Đầu vào, môi trường và các giả định của đặc tả

## 1. Một đặc tả luôn được diễn giải trong một ngữ cảnh

Lập trình khai báo mô tả kết quả, quy tắc hoặc trạng thái mong muốn. Nhưng một câu lệnh hay một tập ràng buộc không tự xác định đầy đủ ý nghĩa nếu thiếu dữ liệu đầu vào và ngữ cảnh diễn giải. Cùng một đặc tả có thể cho kết quả khác nhau khi dữ liệu thay đổi, engine đổi phiên bản, múi giờ khác đi hoặc một giả định về giá trị thiếu không còn đúng.

Có thể mô hình hóa việc thực thi một đặc tả như sau:

\[
\operatorname{Result} = \llbracket S \rrbracket_{E,A}(I)
\]

Trong đó:

- \(S\) là đặc tả: truy vấn, biểu thức, luật, tập ràng buộc hoặc cấu hình trạng thái đích.
- \(I\) là đầu vào: dữ liệu, tham số, sự kiện hoặc trạng thái hiện tại.
- \(E\) là môi trường: engine, phiên bản, cấu hình, quyền, tài nguyên và các dịch vụ liên quan.
- \(A\) là các giả định được dùng khi diễn giải đặc tả.
- `Result` là kết quả hoặc tập nghiệm theo ngữ nghĩa của hệ thống; việc thực thi cũng có thể thất bại, bị giới hạn thời gian hoặc không tạo ra nghiệm.

Ký hiệu này nhấn mạnh rằng kết quả phụ thuộc vào cả bốn thành phần. Nếu chỉ lưu đặc tả mà không ghi nhận đầu vào, môi trường và giả định quan trọng, ta có thể khó tái hiện hoặc giải thích kết quả về sau.

## 2. Đầu vào là một hợp đồng dữ liệu

Đầu vào không chỉ là một tệp hay một bảng. Nó bao gồm cấu trúc, kiểu, miền giá trị và quy tắc diễn giải dữ liệu. Một hợp đồng đầu vào rõ ràng giúp người viết đặc tả, engine và bên cung cấp dữ liệu hiểu giống nhau về những gì được phép xuất hiện.

### Cấu trúc và kiểu dữ liệu

Hãy xác định tên trường, kiểu dữ liệu, trường bắt buộc, trường tùy chọn, cấu trúc lồng nhau và quy tắc tương thích phiên bản. Ví dụ, `amount` là số nguyên tính bằng đồng, số thập phân tính bằng đô la hay chuỗi chứa ký hiệu tiền tệ? `created_at` là thời điểm tuyệt đối hay giờ địa phương chưa gắn múi giờ? Nếu không nói rõ, hai thành phần có thể đọc cùng một giá trị theo hai cách khác nhau.

Kiểu dữ liệu cũng quyết định phép toán hợp lệ. So sánh số nguyên với số thực, làm tròn số thập phân, tràn số, độ chính xác của dấu phẩy động và ép kiểu ngầm đều có thể ảnh hưởng kết quả. Với tiền tệ hoặc đại lượng cần độ chính xác xác định, nên quy định đơn vị và cách biểu diễn, chẳng hạn số nguyên theo đơn vị nhỏ nhất hoặc kiểu decimal với độ chính xác và quy tắc làm tròn đã chọn.

### Miền giá trị và tính hợp lệ

Một trường có kiểu số vẫn có thể nhận giá trị không hợp lệ về nghiệp vụ. Tuổi không âm, số lượng không vượt giới hạn kho, ngày kết thúc không trước ngày bắt đầu và mã trạng thái phải thuộc một tập xác định là các điều kiện miền giá trị.

Có thể mô tả hợp đồng bằng bảng:

| Trường | Kiểu và miền hợp lệ | Quy tắc cần nói rõ |
| --- | --- | --- |
| `quantity` | Số nguyên không âm | Có cho phép bằng 0 không? Giới hạn tối đa là bao nhiêu? |
| `amount` | Decimal theo đơn vị tiền tệ | Độ chính xác, quy tắc làm tròn và loại tiền |
| `status` | Một trong các mã trạng thái đã công bố | Mã lạ bị từ chối hay được coi là trạng thái chưa biết? |
| `created_at` | Thời điểm có múi giờ | Múi giờ nguồn và cách chuẩn hóa |
| `customer_id` | Chuỗi hoặc UUID | Quy tắc duy nhất, phân biệt hoa thường và phạm vi định danh |

Nên kiểm tra hợp đồng ở ranh giới nhận dữ liệu. Nếu dữ liệu sai, hệ thống cần có chính sách rõ ràng: từ chối bản ghi, cách ly để xử lý, ghi nhận lỗi hoặc áp dụng giá trị mặc định được công bố. Âm thầm sửa dữ liệu có thể che giấu lỗi từ nguồn.

### Giá trị thiếu, null và giá trị mặc định

Ba trạng thái sau thường bị nhầm lẫn:

- **Thiếu trường:** bên gửi không cung cấp thuộc tính.
- **Null:** thuộc tính có mặt nhưng biểu thị không có giá trị theo quy ước của định dạng hoặc hệ thống.
- **Giá trị mặc định:** hệ thống tự gán một giá trị khi đầu vào thiếu hoặc không hợp lệ.

Chúng có thể mang ý nghĩa khác nhau. Ví dụ, thiếu `discount` có thể nghĩa là dùng chính sách mặc định; `discount: null` có thể nghĩa là chưa biết mức giảm; còn `discount: 0` nghĩa là đã xác nhận không giảm giá.

SQL minh họa rõ một phần khác biệt: biểu thức `column = NULL` không kiểm tra giá trị null theo logic ba giá trị của SQL. Cần dùng `IS NULL`. Điều kiện `WHERE` chỉ giữ những dòng có biểu thức điều kiện là TRUE; FALSE và UNKNOWN đều không được giữ. Vì vậy, phải hiểu cách engine xử lý null khi viết bộ lọc, phép nối và tổng hợp.

### Số lượng, thứ tự và định danh

Đặc tả nên nói rõ dữ liệu có thể rỗng, trùng lặp hoặc không có thứ tự hay không. Một tập hợp, một danh sách và một luồng sự kiện không có cùng ngữ nghĩa:

- Tập hợp thường không quan tâm thứ tự và không giữ phần tử trùng.
- Danh sách giữ thứ tự và có thể chứa phần tử trùng.
- Luồng sự kiện có thể phụ thuộc thứ tự đến, thời điểm phát sinh hoặc watermark.

Một truy vấn SQL không có `ORDER BY` không bảo đảm thứ tự dòng trả về. Nếu ứng dụng cần thứ tự ổn định, phải chỉ định tiêu chí sắp xếp và khóa phụ để xử lý trường hợp bằng nhau. Tương tự, nếu cần loại trùng, hãy xác định khóa định danh và phạm vi duy nhất; không nên mặc định hai bản ghi giống một vài trường là cùng một thực thể.

### Thời gian, ngôn ngữ và biểu diễn

Thời gian cần phân biệt ngày lịch, giờ địa phương và thời điểm tuyệt đối. `2026-12-09 09:00` không đủ để xác định một thời điểm nếu thiếu múi giờ. Quy tắc giờ mùa hè, định dạng ngày tháng, lịch sử thay đổi múi giờ và độ chính xác đến giây hay mili giây cũng có thể ảnh hưởng so sánh.

Ngoài thời gian, cần xem xét bảng mã ký tự, chuẩn hóa Unicode, quy tắc so sánh chuỗi, locale và dấu thập phân. Ví dụ, so sánh không phân biệt hoa thường hoặc sắp xếp theo ngôn ngữ có thể cho kết quả khác nhau giữa các collation. Khi dữ liệu đến từ nhiều hệ thống, hãy quy định cách chuẩn hóa trước khi so sánh hoặc gộp dữ liệu.

## 3. Môi trường thực thi quyết định cách đặc tả được diễn giải

Môi trường bao gồm những thành phần nằm ngoài nội dung đặc tả nhưng có thể ảnh hưởng kết quả hoặc khả năng thực thi.

### Engine, runtime và phiên bản

Các hệ quản trị cơ sở dữ liệu, thư viện Stream, rule engine, solver và controller đều có ngữ nghĩa, giới hạn và chiến lược thực thi riêng. Phiên bản mới có thể bổ sung cú pháp, thay đổi kế hoạch tối ưu hoặc sửa lỗi. Vì vậy, cần ghi nhận tên engine, phiên bản runtime, phiên bản thư viện và các tính năng được bật khi kết quả đòi hỏi khả năng tái lập.

Không nên suy ra rằng hai engine hỗ trợ cùng một cú pháp sẽ có mọi hành vi giống nhau. Cần dựa vào hợp đồng ngôn ngữ và tài liệu phiên bản cụ thể, nhất là với hành vi null, ép kiểu, thứ tự, xử lý lỗi, mức cô lập giao dịch và tối ưu song song.

### Cấu hình và trạng thái bên ngoài

Các thiết lập như múi giờ mặc định, locale, collation, độ chính xác số, giới hạn bộ nhớ, timeout, số luồng, chế độ song song, quyền truy cập và feature flag có thể làm thay đổi kết quả hoặc việc thực thi có hoàn tất hay không.

Trạng thái dữ liệu cũng quan trọng. Một truy vấn chạy trên ảnh chụp dữ liệu tại thời điểm T có thể khác truy vấn chạy sau khi giao dịch khác cập nhật dữ liệu. Với hệ thống phân tán, cần xác định dữ liệu đọc có nhất quán hay không, độ trễ đồng bộ được chấp nhận và cách xử lý bản ghi đến muộn.

### Đồng hồ, ngẫu nhiên và dịch vụ bên ngoài

Đặc tả có thể gián tiếp phụ thuộc đồng hồ hệ thống, bộ sinh số ngẫu nhiên, API từ xa, DNS, thông tin xác thực hoặc dữ liệu tham chiếu được cập nhật định kỳ. Nếu những phụ thuộc này không được thể hiện, cùng một đầu vào lưu trữ vẫn có thể cho kết quả khác ở lần chạy sau.

Ví dụ, bộ lọc “đơn hàng trong 24 giờ gần nhất” phụ thuộc thời điểm đánh giá và cách xác định múi giờ. Một phép tính phân bổ có yếu tố ngẫu nhiên phụ thuộc seed và thuật toán sinh số. Một quy tắc kiểm tra tỷ giá phụ thuộc nguồn tỷ giá và thời điểm lấy dữ liệu. Khi cần tái lập, hãy đưa những giá trị này thành đầu vào tường minh hoặc ghi lại nguồn, phiên bản và thời điểm truy xuất.

### Quyền và giới hạn tài nguyên

Một đặc tả hợp lệ về cú pháp vẫn có thể không thực thi được nếu người chạy thiếu quyền đọc bảng, gọi dịch vụ hoặc thay đổi tài nguyên. Solver có thể hết thời gian; truy vấn có thể vượt giới hạn bộ nhớ; controller có thể chạm quota API. Cần phân biệt kết quả “không có nghiệm” với “chưa tìm được nghiệm trong giới hạn”, và phân biệt “không có dữ liệu” với “không có quyền truy cập dữ liệu”.

## 4. Các giả định cần được nêu thành lời

Giả định là điều mà đặc tả hoặc engine dựa vào nhưng không nhất thiết được kiểm tra trực tiếp. Một giả định có thể hợp lý trong môi trường này nhưng sai ở môi trường khác. Việc ghi nhận giả định giúp biến hiểu biết ngầm thành điều kiện có thể kiểm chứng.

Có thể nhóm giả định thành các loại sau:

1. **Giả định về dữ liệu:** dữ liệu đầy đủ, không trùng khóa, đã chuẩn hóa, cập nhật đủ mới hoặc luôn có trường bắt buộc.
2. **Giả định về miền nghiệp vụ:** số lượng không âm, mỗi đơn hàng thuộc một khu vực, các khoảng thời gian dùng cùng múi giờ hoặc một tài nguyên không thể được cấp cho hai tác vụ cùng lúc.
3. **Giả định về ngữ nghĩa:** null có nghĩa là chưa biết; dữ liệu không được nêu được coi là sai; thứ tự đầu vào được bảo toàn; mọi nghiệm đều có giá trị như nhau.
4. **Giả định về môi trường:** engine hỗ trợ tính năng cần dùng, giao dịch nhìn thấy một snapshot nhất quán, controller sẽ tiếp tục chạy hoặc dịch vụ ngoài có thể truy cập.
5. **Giả định về vận hành:** đầu vào không thay đổi trong lúc xử lý, thao tác có thể thử lại an toàn, kết quả được tiêu thụ đúng một lần hoặc hệ thống chấp nhận xử lý lặp.

Một giả định tốt cần có phạm vi, lý do và cách kiểm tra. Ví dụ: “Mỗi `customer_id` là duy nhất trong toàn bộ tenant” có thể được kiểm tra bằng ràng buộc khóa duy nhất trong cơ sở dữ liệu. “Mọi timestamp đầu vào đều đã chuẩn hóa UTC” có thể được kiểm tra tại lớp tiếp nhận. “Controller sẽ hội tụ nếu API bên ngoài hoạt động” cần được kiểm tra bằng giám sát và thử nghiệm lỗi, chứ không chỉ bằng xác thực cú pháp cấu hình.

## 5. Các giả định thường gặp trong những mô hình khai báo

### SQL và dữ liệu quan hệ

Một truy vấn SQL được diễn giải trên schema, dữ liệu và các quy tắc của hệ quản trị. Người viết cần làm rõ kiểu và nullability của cột, khóa, phép nối, collation, múi giờ, mức cô lập giao dịch và thứ tự kết quả. Ví dụ, một phép nối có thể nhân số dòng nếu khóa ở phía được nối không duy nhất như người viết giả định. `ORDER BY` chỉ sắp xếp theo các khóa đã nêu; nếu các khóa bằng nhau và không có khóa phụ, thứ tự tương đối giữa những dòng đó không được xác định.

Ví dụ truy vấn:

```sql
SELECT order_id, created_at
FROM orders
WHERE created_at >= :from_time
  AND created_at < :to_time
  AND payment_status = 'PAID'
ORDER BY created_at, order_id;
```

Để truy vấn có ý nghĩa ổn định, hợp đồng cần nói rõ `:from_time` và `:to_time` cùng múi giờ và cùng quy ước biên; `created_at` được lưu theo cùng chuẩn; `order_id` tạo thứ tự phụ ổn định; `payment_status` có kiểu và mã trạng thái được kiểm soát; và truy vấn chạy trên snapshot dữ liệu nào.

### Java Stream và phép biến đổi dữ liệu

Một pipeline Stream phụ thuộc vào nguồn dữ liệu, đặc tính encounter order, việc chạy tuần tự hay song song và tính chất của các hàm được truyền vào. Nếu hàm trong `map`, `filter` hoặc `forEach` có tác dụng phụ, kết quả có thể phụ thuộc thứ tự hoặc cách thực thi song song. Các thao tác reduction song song đòi hỏi phép kết hợp có tính kết hợp phù hợp; nếu phép gộp không thỏa điều kiện này, kết quả có thể sai hoặc khác giữa các cách phân nhóm.

```java
List<Integer> totals = orders.stream()
    .filter(order -> order.isPaid())
    .map(Order::totalCents)
    .toList();
```

Đoạn mã giả định `orders` là nguồn ổn định trong lúc duyệt, `isPaid` và `totalCents` trả kết quả nhất quán, và đơn vị của `totalCents` là xu. Nếu chuyển sang `parallelStream`, cần đánh giá lại giả định về trạng thái chia sẻ, thứ tự và an toàn luồng.

### Logic và hệ luật

Hệ logic cần làm rõ miền tri thức, quy tắc suy diễn và giả định về những điều chưa được biết. Trong giả định thế giới đóng (closed-world assumption), điều không chứng minh được thường được xem là sai trong phạm vi cơ sở dữ liệu đang xét. Trong giả định thế giới mở (open-world assumption), việc chưa có thông tin không đủ để kết luận điều đó sai.

Hai cách hiểu này dẫn đến quyết định khác nhau. Nếu hệ thống cấp quyền xem một tài nguyên khi có sự kiện `authorized(user, resource)`, việc không tìm thấy sự kiện có thể bị hiểu là không được cấp quyền trong mô hình thế giới đóng. Trong mô hình thế giới mở, trạng thái có thể chỉ là chưa biết và cần hỏi nguồn khác. Phải chọn cách diễn giải phù hợp với nghiệp vụ và quy định rõ cách xử lý dữ liệu thiếu, mâu thuẫn hoặc chưa được đồng bộ.

### Ràng buộc và solver

Một mô hình ràng buộc cần xác định kiểu biến, miền giá trị, độ chính xác, điều kiện bắt buộc và hàm mục tiêu nếu có. Chẳng hạn, biến số nguyên và biến số thực tạo ra những không gian nghiệm khác nhau; ràng buộc `x < 10` khác `x <= 10`; đơn vị phút khác đơn vị giây.

Nếu có nhiều nghiệm tối ưu bằng nhau, cần xác định có chấp nhận bất kỳ nghiệm nào hay cần quy tắc phá hòa ổn định. Khi solver dừng do timeout hoặc giới hạn tài nguyên, trạng thái trả về có thể là chưa biết hoặc đã có nghiệm khả thi nhưng chưa chứng minh tối ưu. Không được diễn giải “chưa chứng minh có nghiệm” thành “bài toán vô nghiệm”, hoặc “đã tìm thấy nghiệm” thành “đã tìm được nghiệm tối ưu”.

### Cấu hình desired state và controller

Một tệp cấu hình trạng thái mong muốn giả định controller có quyền và khả năng quan sát, tạo hoặc cập nhật tài nguyên tương ứng. Cần xác định ai sở hữu từng trường cấu hình, cách xử lý thay đổi thủ công, khoảng thời gian đối soát, chính sách thử lại và cách báo lỗi khi trạng thái mong muốn không thể đạt được.

Ví dụ, khai báo ba bản sao dịch vụ không bảo đảm luôn có ba bản sao sẵn sàng. Tài nguyên có thể thiếu, quota có thể hết, image có thể không tải được hoặc node có thể không đủ năng lực. Đặc tả trạng thái đích phải đi cùng điều kiện vận hành và tín hiệu quan sát để phân biệt trạng thái mong muốn với trạng thái thực tế.

## 6. Viết giả định thành hợp đồng có thể kiểm tra

Một hợp đồng đặc tả nên phân biệt ít nhất bốn lớp:

- **Tiền điều kiện (preconditions):** điều phải đúng trước khi đánh giá đặc tả, ví dụ dữ liệu đã được kiểm tra schema và khoảng thời gian bắt đầu nhỏ hơn thời gian kết thúc.
- **Bất biến (invariants):** điều phải luôn đúng trong suốt quá trình hoặc trên mọi trạng thái được chấp nhận, ví dụ một tài nguyên không được phân bổ cho hai tác vụ xung đột.
- **Hậu điều kiện (postconditions):** điều phải đúng với kết quả, ví dụ mọi đơn hàng được phân công đều có một nhân viên hợp lệ và tổng tải không vượt giới hạn.
- **Giả định môi trường (environmental assumptions):** điều kiện ngoài đặc tả, ví dụ phiên bản solver được hỗ trợ, snapshot dữ liệu nhất quán và API cấp phát có thể truy cập.

Một mẫu mô tả ngắn có thể dùng như sau:

```yaml
specification:
  purpose: Phân công đơn hàng cho nhân viên đủ điều kiện
  inputs:
    orders:
      schema_version: 2
      required_fields: [order_id, zone_id, required_capacity]
      assumptions:
        - order_id duy nhất trong một lần chạy
        - required_capacity là số nguyên không âm
    workers:
      required_fields: [worker_id, zone_id, available_capacity]
      assumptions:
        - available_capacity dùng cùng đơn vị với required_capacity
  preconditions:
    - Mọi zone_id đều thuộc danh mục khu vực đang hoạt động
  constraints:
    - Chỉ phân công nhân viên cùng khu vực với đơn hàng
    - Tổng tải của nhân viên không vượt available_capacity
  result:
    - Mỗi đơn hàng được phân công hoặc có lý do chưa phân công
  environment:
    solver_version: Được khóa theo phiên bản triển khai
    timeout_seconds: 10
  failure_policy:
    invalid_input: Reject
    timeout: Return best known status with timeout indicator
```

Đây là mẫu minh họa, không phải một schema YAML tiêu chuẩn. Điểm quan trọng là các giả định được gắn với trường dữ liệu, điều kiện và chính sách lỗi cụ thể. Trong hệ thống thực tế, cần dùng schema có kiểm tra tự động để tránh tài liệu và cấu hình thực thi lệch nhau.

## 7. Kiểm chứng giả định và phát hiện khi chúng bị phá vỡ

Giả định chỉ hữu ích khi có cách kiểm chứng. Có thể kết hợp nhiều lớp kiểm tra:

1. **Kiểm tra tại biên:** xác thực schema, kiểu, miền giá trị, định dạng thời gian, đơn vị và khóa duy nhất khi dữ liệu đi vào hệ thống.
2. **Kiểm tra trước khi chạy:** xác nhận engine/phiên bản, quyền, cấu hình, tham số bắt buộc và tính khả dụng của phụ thuộc.
3. **Kiểm tra trong khi chạy:** giám sát timeout, quota, lỗi truy cập, dữ liệu đến muộn, thay đổi trạng thái và điều kiện hội tụ.
4. **Kiểm tra kết quả:** xác minh hậu điều kiện, bất biến và các giới hạn nghiệp vụ trên kết quả trả về.
5. **Kiểm tra theo thời gian:** theo dõi tỷ lệ dữ liệu vi phạm, schema drift, thay đổi phiên bản, độ trễ đồng bộ và giả định đã hết hiệu lực.

Không phải giả định nào cũng có thể được chứng minh hoàn toàn bằng kiểm tra tự động. Một số giả định cần được bảo đảm bằng hợp đồng với hệ thống khác, giám sát vận hành hoặc quy trình quản trị dữ liệu. Khi không thể kiểm chứng trực tiếp, hãy ghi rõ nguồn bảo đảm và người chịu trách nhiệm.

## 8. Kiểm thử trong nhiều đầu vào và môi trường

Kiểm thử một ví dụ đúng trên một máy chỉ chứng minh một trường hợp cụ thể. Để đánh giá độ tin cậy của đặc tả, nên thử các tình huống làm lộ giả định:

- **Biên dữ liệu:** đầu vào rỗng, số lượng bằng 0, giá trị sát giới hạn, chuỗi Unicode, timestamp ở thời điểm chuyển ngày hoặc chuyển giờ mùa hè.
- **Dữ liệu bất thường:** null, thiếu trường, khóa trùng, mã trạng thái lạ, đơn vị không khớp và sự kiện đến muộn.
- **Thay đổi môi trường:** nâng phiên bản engine, thay collation, đổi múi giờ, chạy tuần tự và song song, thay giới hạn tài nguyên.
- **Trạng thái đồng thời:** dữ liệu bị cập nhật trong khi truy vấn, hai controller cùng xử lý, hoặc dịch vụ ngoài phản hồi chậm.
- **Lỗi và khôi phục:** timeout, mất kết nối, retry, tiến trình khởi động lại giữa chừng và thao tác bị thực hiện lặp.

Kiểm thử thuộc tính (property-based testing) có thể sinh nhiều đầu vào để kiểm tra bất biến. Kiểm thử biến hình (metamorphic testing) kiểm tra quan hệ giữa các lần chạy, chẳng hạn thêm một bản ghi không liên quan không được làm thay đổi kết quả của truy vấn lọc theo một khách hàng khác. Kiểm thử tích hợp xác nhận các giả định giữa engine và hệ thống bên ngoài. Với đặc tả có tính không xác định hoặc nhiều nghiệm, cần kiểm tra điều kiện hợp lệ của kết quả thay vì so sánh cứng với một nghiệm duy nhất.

## 9. Khả năng tái lập và khả năng giải thích

Khi cần điều tra một kết quả, cần lưu đủ thông tin để dựng lại ngữ cảnh đã dùng. Tùy mức độ quan trọng của hệ thống, thông tin có thể gồm:

- Phiên bản đặc tả, schema và dữ liệu tham chiếu.
- Tham số đầu vào, thời điểm chụp dữ liệu và nguồn cung cấp.
- Engine, runtime, thư viện và phiên bản solver/controller.
- Cấu hình liên quan như timezone, locale, collation, timeout và chế độ song song.
- Seed ngẫu nhiên, đồng hồ logic hoặc thời điểm đánh giá nếu chúng ảnh hưởng kết quả.
- Các giả định được xác nhận, các kiểm tra đã chạy, cảnh báo và trạng thái lỗi.

Không phải hệ thống nào cũng cần lưu toàn bộ dữ liệu đầu vào. Có thể lưu định danh phiên bản, checksum, snapshot có kiểm soát hoặc thông tin truy vết phù hợp với yêu cầu bảo mật và lưu trữ. Mục tiêu là đủ bằng chứng để giải thích cách kết quả được tạo ra mà không tạo thêm rủi ro dữ liệu.

Một thay đổi nhỏ ở đầu vào hoặc môi trường cũng có thể làm thay đổi kết quả. Vì vậy, khi triển khai phiên bản đặc tả mới, nên ghi nhận phiên bản trước và sau, kiểm thử trên dữ liệu đại diện, so sánh kết quả và theo dõi các giả định có bị thay đổi hay không.

## 10. Quy trình thực tế khi xây dựng một đặc tả

Có thể áp dụng trình tự sau cho truy vấn, pipeline, hệ luật, mô hình ràng buộc hoặc cấu hình desired state:

1. **Nêu mục tiêu:** xác định kết quả hoặc trạng thái cần đạt và cách nhận biết thành công.
2. **Mô tả đầu vào:** khai báo schema, kiểu, miền giá trị, đơn vị, null, trùng lặp, thứ tự và nguồn dữ liệu.
3. **Chốt ngữ nghĩa:** quy định cách hiểu dữ liệu thiếu, thời gian, so sánh chuỗi, nhiều nghiệm và các trường hợp chưa biết.
4. **Ghi môi trường:** xác định engine, phiên bản, cấu hình, quyền, trạng thái dữ liệu, phụ thuộc và giới hạn tài nguyên liên quan.
5. **Liệt kê giả định:** ghi tiền điều kiện, bất biến, hậu điều kiện và giả định môi trường; gắn mỗi giả định với cách kiểm chứng.
6. **Định nghĩa lỗi:** phân biệt dữ liệu không hợp lệ, không có kết quả, không có nghiệm, chưa biết, timeout và lỗi hạ tầng.
7. **Kiểm thử và quan sát:** thử dữ liệu biên, biến thể môi trường, lỗi một phần và kiểm tra hậu điều kiện; bổ sung log/metric để phát hiện giả định bị phá vỡ.
8. **Quản lý thay đổi:** phiên bản hóa đặc tả, schema và cấu hình; đánh giá lại các giả định khi nâng cấp engine hoặc thay nguồn dữ liệu.

## Kết luận

Đặc tả chỉ có ý nghĩa chính xác khi được đặt trong ngữ cảnh của đầu vào, môi trường và các giả định. Hợp đồng dữ liệu xác định điều gì được đưa vào; môi trường xác định engine và điều kiện diễn giải; giả định làm rõ những điều được tin là đúng; còn kiểm tra và quan sát cho biết những điều đó có còn đúng khi hệ thống vận hành hay không.

Khi các yếu tố này được mô tả rõ, đặc tả khai báo trở nên dễ kiểm thử, giải thích, tái lập và thay đổi an toàn hơn. Khi chúng bị bỏ ngỏ, một câu lệnh có vẻ đơn giản vẫn có thể tạo ra kết quả bất ngờ vì mỗi thành phần đang dùng một cách hiểu khác nhau về dữ liệu hoặc ngữ cảnh.
