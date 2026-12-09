# Lập trình khai báo là gì và người viết đặc tả điều gì?

Lập trình khai báo (*declarative programming*) là cách xây dựng chương trình bằng cách mô tả **kết quả cần có, các quy tắc phải thỏa mãn hoặc trạng thái mong muốn**. Người viết tập trung xác định ý nghĩa và điều kiện của bài toán; một ngôn ngữ, thư viện hoặc engine sẽ quyết định cách thực thi cụ thể trong phạm vi ngữ nghĩa mà nó hỗ trợ.

Ví dụ, khi truy vấn dữ liệu, ta có thể yêu cầu “tổng số tiền của các đơn hàng đã thanh toán theo từng khách hàng”. Ta không cần mô tả phải mở tệp nào trước, duyệt từng dòng ra sao, cộng vào biến nào hay sắp xếp bằng thuật toán nào. Truy vấn mô tả tập kết quả cần nhận; hệ quản trị cơ sở dữ liệu chọn kế hoạch để tạo ra kết quả đó.

Ý tưởng cốt lõi không phải là viết ít dòng hơn. Đó là **đặt đặc tả của bài toán ở trung tâm và giao phần điều phối thực thi cho cơ chế phù hợp**. Cơ chế ấy có thể là bộ tối ưu truy vấn, runtime của thư viện, bộ suy luận logic, bộ giải ràng buộc hoặc bộ điều khiển trạng thái.

## 1. Phân biệt điều cần đạt với các bước để đạt được

Một chương trình thường phải trả lời hai nhóm câu hỏi:

- **Điều gì cần đúng?** Dữ liệu nào được chọn? Kết quả có hình dạng gì? Quy tắc nào phải được thỏa mãn? Hệ thống cần đạt trạng thái nào?
- **Làm thế nào để thực hiện?** Duyệt dữ liệu theo thứ tự nào? Dùng cấu trúc dữ liệu nào? Chia việc cho các luồng ra sao? Thử nghiệm các khả năng theo chiến lược nào?

Lập trình mệnh lệnh (*imperative programming*) thường biểu đạt rõ chuỗi thao tác và luồng điều khiển. Lập trình khai báo thường biểu đạt điều kiện, quan hệ hoặc trạng thái đích. Đây là hai cách tổ chức tư duy, không phải hai chiếc hộp tách biệt tuyệt đối. Một chương trình có thể dùng SQL để khai báo truy vấn, rồi dùng vòng lặp mệnh lệnh để xử lý kết quả; một thư viện khai báo cũng có thể cung cấp một số điểm cho phép người dùng điều khiển cách chạy.

Xét cùng một yêu cầu: lấy tên khách hàng có đơn hàng đã thanh toán, bỏ tên trùng và sắp xếp theo thứ tự chữ cái.

Một cách viết mệnh lệnh mô tả từng bước:

```java
Set<String> names = new TreeSet<>();

for (Order order : orders) {
    if (order.isPaid()) {
        names.add(order.customerName());
    }
}

List<String> result = new ArrayList<>(names);
```

Đoạn mã nói rõ cách duyệt danh sách, kiểm tra từng đơn hàng và dùng tập hợp có thứ tự để loại phần tử trùng. Một cách viết theo phong cách khai báo hơn mô tả chuỗi phép biến đổi:

```java
List<String> result = orders.stream()
    .filter(Order::isPaid)
    .map(Order::customerName)
    .distinct()
    .sorted()
    .toList();
```

Pipeline cho biết cần lọc, ánh xạ, loại trùng và sắp xếp. Runtime của Java Stream đảm nhiệm việc điều phối các phép toán. Các thao tác trung gian như `filter`, `map`, `distinct` và `sorted` tạo thành pipeline; việc xử lý thường bắt đầu khi có thao tác kết thúc như `toList()`.

Hai đoạn mã có mục tiêu tương tự, nhưng không nên kết luận rằng một phong cách luôn tốt hơn. Đoạn mệnh lệnh làm lộ rõ cách dùng cấu trúc dữ liệu. Pipeline làm nổi bật ý nghĩa của từng bước biến đổi. Lựa chọn phụ thuộc vào độ phức tạp, yêu cầu kiểm soát, khả năng đọc và ngữ nghĩa cần bảo đảm.

## 2. Người viết đặc tả những gì?

Một đặc tả khai báo tốt cần diễn đạt đủ thông tin để engine hiểu bài toán, đồng thời tránh ràng buộc không cần thiết vào một thuật toán cụ thể. Tùy miền ứng dụng, đặc tả thường gồm các thành phần sau.

### 2.1. Phạm vi đầu vào và dữ liệu liên quan

Người viết xác định hệ thống được phép xét trên dữ liệu nào: bảng nào, tập phần tử nào, các sự kiện nào, biến nào hoặc những tài nguyên nào. Nếu phạm vi đầu vào không rõ, cùng một quy tắc có thể cho ra những kết quả khác nhau.

Ví dụ, yêu cầu “tính doanh thu” chưa đủ rõ. Doanh thu của khoảng thời gian nào? Dùng đơn hàng đã tạo, đã giao hay đã thanh toán? Có tính đơn bị hoàn tiền không? Đặc tả phải làm rõ phạm vi dữ liệu và định nghĩa nghiệp vụ trước khi engine thực hiện.

### 2.2. Kết quả hoặc trạng thái đích

Đặc tả cho biết đầu ra cần có hình dạng và ý nghĩa gì. Đó có thể là một tập bản ghi, một danh sách đã biến đổi, một lời giải cho các biến, hoặc cấu hình mà hệ thống cần đạt tới.

Ví dụ, truy vấn có thể yêu cầu một dòng cho mỗi khách hàng cùng tổng giá trị đơn đã thanh toán. Một cấu hình triển khai có thể yêu cầu ứng dụng có ba bản sao đang hoạt động. Hai yêu cầu này khác miền, nhưng đều mô tả điều cần đạt thay vì liệt kê toàn bộ thao tác để đạt được điều đó.

### 2.3. Điều kiện, quy tắc và quan hệ

Đây là phần mô tả khi nào dữ liệu hoặc một lời giải được xem là hợp lệ. Điều kiện có thể là bộ lọc, quan hệ giữa các thực thể, quy tắc nghiệp vụ hoặc biểu thức logic.

Ví dụ:

```sql
SELECT customer_id, SUM(amount) AS total_paid
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(amount) >= 1000000
ORDER BY total_paid DESC;
```

Truy vấn mô tả các đơn hàng có trạng thái `PAID`, nhóm theo khách hàng, chỉ giữ nhóm có tổng tiền từ một triệu trở lên và sắp xếp kết quả theo tổng tiền giảm dần. Nó không chỉ ra cơ sở dữ liệu phải quét bảng, dùng chỉ mục hay kết hợp các phần dữ liệu theo thuật toán nào.

### 2.4. Ràng buộc và bất biến

Ràng buộc xác định giới hạn mà một kết quả hợp lệ phải tuân theo. Bất biến là điều kiện cần luôn đúng trong phạm vi đã xác định. Ví dụ, số lượng sản phẩm không âm; lịch phân công không để một người nhận hai ca trùng giờ; tổng phân bổ ngân sách không vượt ngân sách cho phép.

Trong bài toán ràng buộc, ta có thể mô tả miền giá trị và điều kiện giữa các biến:

```text
Biến x thuộc các số nguyên từ 0 đến 9.
Biến y thuộc các số nguyên từ 0 đến 9.
x + y = 10.
x < y.
```

Đây là đặc tả minh họa, không phải cú pháp của một thư viện cụ thể. Người viết không chỉ định thử `x = 0` trước hay `x = 1` trước. Bộ giải tìm một phép gán thỏa mãn các ràng buộc. Có thể có nhiều nghiệm; cũng có thể không có nghiệm nếu các điều kiện mâu thuẫn.

### 2.5. Các yêu cầu quan sát được: thứ tự, tính duy nhất và tính nhất quán

Không phải mọi chi tiết thực thi đều cần được nêu, nhưng các yêu cầu ảnh hưởng đến kết quả phải được đặc tả rõ. Chẳng hạn:

- Nếu thứ tự đầu ra quan trọng, hãy chỉ rõ tiêu chí sắp xếp và cách xử lý trường hợp bằng nhau.
- Nếu mỗi đối tượng chỉ được xuất hiện một lần, hãy nêu quy tắc loại trùng và xác định thế nào là hai đối tượng trùng nhau.
- Nếu cần một nghiệm duy nhất, hãy thêm điều kiện phân biệt hoặc quy tắc chọn nghiệm.
- Nếu kết quả phải nhất quán tại một thời điểm, hãy xác định phạm vi giao dịch hoặc phiên bản dữ liệu cần đọc.
- Nếu thời gian, múi giờ, ngôn ngữ hoặc quy tắc làm tròn ảnh hưởng kết quả, hãy nêu rõ các quy ước đó.

Ví dụ, trong SQL, nếu truy vấn không có `ORDER BY`, cơ sở dữ liệu không cam kết thứ tự các dòng trả về. Việc dữ liệu tình cờ xuất hiện theo cùng một thứ tự trong vài lần chạy không biến thứ tự đó thành một phần của đặc tả.

### 2.6. Phạm vi tác động và tác dụng phụ

Đặc tả cũng cần cho biết chương trình chỉ tính toán để trả kết quả hay được phép làm thay đổi trạng thái bên ngoài. Một câu truy vấn `SELECT` thông thường đọc dữ liệu; lệnh cập nhật có thể thay đổi bản ghi. Một pipeline biến đổi danh sách trong bộ nhớ có thể không có tác dụng phụ; một thao tác gửi thông báo hoặc ghi tệp thì có.

Khi có tác động bên ngoài, cần xác định đối tượng được thay đổi, điều kiện thay đổi, thời điểm áp dụng và hành vi khi lỗi hoặc chạy lặp. Những yêu cầu như giao dịch, tính lặp an toàn (*idempotency*) và khả năng khôi phục thường là một phần quan trọng của đặc tả vận hành.

## 3. Cùng một tư duy khai báo trong nhiều miền

Lập trình khai báo không gắn với một cú pháp hay một công nghệ duy nhất. Có thể nhận ra tư duy này qua nhiều hệ sinh thái.

### SQL: mô tả tập kết quả quan hệ

Với SQL, người viết nêu bảng và cột liên quan, điều kiện lọc, phép kết hợp, nhóm, tổng hợp và yêu cầu sắp xếp. Hệ quản trị cơ sở dữ liệu phân tích truy vấn, chọn kế hoạch và thực hiện nó.

Ví dụ, cùng một truy vấn có thể được thực thi bằng cách quét bảng hoặc tận dụng chỉ mục. Người viết truy vấn thường không cần chỉ định từng thao tác vật lý. Bộ tối ưu có thể thay đổi kế hoạch khi thống kê hoặc dữ liệu thay đổi, miễn là vẫn tuân thủ ngữ nghĩa của truy vấn.

### Java Stream: mô tả pipeline biến đổi dữ liệu

Java Stream cho phép kết hợp các phép toán như lọc, ánh xạ, giới hạn, sắp xếp và gom nhóm. Người viết biểu đạt kết quả mong muốn qua pipeline; thư viện điều phối việc duyệt và áp dụng các phép toán.

Tuy vậy, Stream không làm cho mọi đoạn mã bên trong trở nên khai báo hoặc an toàn tự động. Lambda có thể chứa tác dụng phụ; việc dựa vào thứ tự thực thi hoặc sửa trạng thái dùng chung có thể làm chương trình khó hiểu, đặc biệt khi xử lý song song. Các phép biến đổi không trạng thái và không tác dụng phụ thường dễ suy luận hơn.

### Lập trình logic: mô tả sự kiện và quy tắc suy luận

Trong lập trình logic, người viết khai báo các sự kiện và quy tắc để suy ra quan hệ. Ví dụ theo phong cách Prolog:

```prolog
parent(mai, an).
parent(an, binh).

grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).

?- grandparent(mai, Who).
```

Các dòng đầu nêu sự kiện; quy tắc `grandparent` mô tả quan hệ được suy ra từ hai quan hệ `parent`. Truy vấn yêu cầu tìm người `Who` thỏa mãn quan hệ đó. Bộ suy luận sử dụng cơ chế như hợp nhất và tìm kiếm để tìm lời giải. Cách viết này tập trung vào quan hệ đúng, thay vì tự cài đặt vòng lặp duyệt cây quan hệ.

### Lập trình ràng buộc: mô tả miền và điều kiện của lời giải

Trong bài toán lập lịch, phân công hoặc tối ưu tài nguyên, người viết khai báo biến, miền giá trị và ràng buộc. Bộ giải tìm một hay nhiều cách gán giá trị đáp ứng yêu cầu. Nếu cần tối ưu, đặc tả có thể thêm hàm mục tiêu, chẳng hạn giảm tổng chi phí hoặc cân bằng khối lượng công việc.

Điểm cần nhớ là “thỏa mãn ràng buộc” và “tối ưu theo mục tiêu” là hai yêu cầu khác nhau. Một lời giải hợp lệ chưa chắc là lời giải tốt nhất; đặc tả phải nêu mục tiêu tối ưu nếu bài toán cần điều đó.

### DSL và cấu hình desired state: mô tả trạng thái mong muốn

Ngôn ngữ chuyên biệt (*domain-specific language*, DSL) dùng khái niệm và cú pháp phù hợp với một miền. Một cấu hình triển khai có thể nói rằng dịch vụ cần ba bản sao của một phiên bản ứng dụng. Bộ điều khiển của nền tảng quan sát trạng thái hiện tại, so sánh với trạng thái mong muốn rồi thực hiện các thay đổi cần thiết để đưa hệ thống về gần trạng thái đó.

Ví dụ giả lập:

```yaml
service:
  name: web
  image: example/web:v2
  replicas: 3
```

Đoạn YAML trên chỉ minh họa ý tưởng desired state, không phải một manifest hoàn chỉnh cho một nền tảng cụ thể. Nó khai báo tên dịch vụ, phiên bản ảnh và số bản sao mong muốn. Bộ điều khiển chịu trách nhiệm tạo, thay thế hoặc khởi động lại tài nguyên khi trạng thái thực tế lệch khỏi yêu cầu.

Các hệ thống kiểu này thường hoạt động theo vòng lặp đối chiếu (*reconciliation*). Vì vậy, trạng thái mong muốn không nhất thiết được đạt tới ngay lập tức; hệ thống cần thời gian và có thể phải thử lại khi gặp lỗi hoặc tài nguyên chưa sẵn sàng.

## 4. Engine làm gì sau khi nhận đặc tả?

Khai báo không có nghĩa là không có thuật toán. Thuật toán vẫn tồn tại, nhưng thường nằm trong engine hoặc thư viện. Tùy công nghệ, quá trình có thể gồm những hoạt động sau:

1. **Phân tích và kiểm tra:** đọc cú pháp, kiểm tra kiểu, tên, schema và các điều kiện hợp lệ.
2. **Hiểu mô hình bài toán:** chuyển truy vấn thành biểu diễn quan hệ, pipeline thành chuỗi phép toán, quy tắc thành cấu trúc suy luận hoặc cấu hình thành mô hình trạng thái.
3. **Lập kế hoạch hoặc tìm lời giải:** chọn thứ tự và cách thực hiện phép toán, chọn chiến lược tìm kiếm, hoặc xác định các thay đổi cần thiết.
4. **Thực thi hoặc đối chiếu:** đọc và biến đổi dữ liệu, suy luận kết quả, tìm nghiệm hoặc điều chỉnh tài nguyên.
5. **Trả kết quả và bộc lộ tác động:** trả tập kết quả, báo không có nghiệm, hoặc ghi nhận những thay đổi đã áp dụng.

Đây là mô hình khái quát để suy nghĩ, không phải mọi engine đều có đúng năm giai đoạn hoặc chạy theo một thứ tự giống nhau. Bộ tối ưu SQL, runtime Java Stream, bộ giải ràng buộc và bộ điều khiển triển khai có cơ chế nội bộ rất khác nhau.

Người viết đặc tả trao cho engine một phần quyền quyết định cách thực thi. Đổi lại, người viết phải hiểu các bảo đảm của ngôn ngữ: điều gì được bảo toàn, điều gì không được cam kết và khi nào kết quả có thể thay đổi.

## 5. Vì sao đặc tả phải đủ rõ?

Engine chỉ có thể tuân thủ những gì ngôn ngữ và đặc tả thực sự quy định. Nếu người viết bỏ sót một điều kiện quan trọng, engine có thể tạo ra một kết quả hợp lệ theo cú pháp nhưng không đúng ý định nghiệp vụ.

**Thiếu điều kiện lọc:** “Tính doanh thu tháng này” không cho biết xử lý đơn bị hủy, hoàn tiền hay đơn thanh toán một phần như thế nào.

**Thiếu thứ tự:** “Lấy mười kết quả đầu tiên” không xác định mười kết quả nào nếu không có tiêu chí sắp xếp ổn định.

**Thiếu quy tắc chọn nghiệm:** một bộ giải có thể trả về bất kỳ nghiệm nào trong số nhiều nghiệm hợp lệ, tùy chiến lược tìm kiếm.

**Thiếu quy tắc xử lý tác động:** một tác vụ có thể gửi thông báo hai lần nếu được chạy lại sau khi mất kết nối mà không có cơ chế chống lặp.

Do đó, khai báo tốt không phải là đặc tả càng ngắn càng tốt. Nó là đặc tả nêu đủ các điều kiện có ý nghĩa đối với kết quả và hành vi quan sát được, đồng thời để engine tự chọn những chi tiết thực thi mà người dùng không cần kiểm soát.

## 6. Kiểm thử một chương trình khai báo

Vì trọng tâm nằm ở kết quả và quy tắc, kiểm thử nên xác nhận trực tiếp những điều đó:

- **Kiểm tra ví dụ đầu vào/đầu ra:** với một bộ dữ liệu đã biết, kết quả có đúng như yêu cầu không?
- **Kiểm tra bất biến:** mọi kết quả có thỏa mãn điều kiện nghiệp vụ không, chẳng hạn không có phân công trùng giờ?
- **Kiểm tra biên:** dữ liệu rỗng, một phần tử, giá trị biên, dữ liệu trùng, giá trị thiếu hoặc không hợp lệ được xử lý ra sao?
- **Kiểm tra tính xác định:** khi yêu cầu cùng đầu vào cho cùng kết quả, có phụ thuộc vào thứ tự không được cam kết, thời gian hệ thống hoặc trạng thái bên ngoài không?
- **Kiểm tra tác dụng phụ:** chương trình có chỉ thay đổi những tài nguyên được phép không? Chạy lại có tạo thay đổi ngoài ý muốn không?
- **Kiểm tra hiệu năng và kế hoạch:** khi dữ liệu tăng, engine có chọn kế hoạch phù hợp không? Có thể xem kế hoạch truy vấn hoặc số liệu thực thi để tìm điểm nghẽn.

Kiểm thử kết quả đúng chưa đủ để chứng minh chương trình luôn chạy nhanh hoặc an toàn khi có tác động bên ngoài. Cần kiểm tra cả đặc tính vận hành liên quan đến yêu cầu thực tế.

## 7. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác hơn |
| --- | --- |
| Khai báo nghĩa là không có thuật toán. | Thuật toán do engine hoặc thư viện thực hiện; người viết không nhất thiết chỉ định từng bước. |
| Khai báo luôn ngắn hơn mệnh lệnh. | Đặc tả có thể dài nếu nhiều quy tắc, ràng buộc hoặc trường hợp biên cần được nói rõ. |
| Cứ dùng DSL hoặc YAML là đã có chương trình khai báo tốt. | Cú pháp chỉ là phương tiện; điều quan trọng là ý nghĩa của đặc tả và cơ chế thực thi phía sau. |
| Engine luôn chọn cách chạy tối ưu nhất. | Engine chọn kế hoạch trong giới hạn thuật toán, thông tin và mục tiêu tối ưu mà nó hỗ trợ; hiệu năng vẫn cần đo. |
| Không cần quan tâm thứ tự và tác dụng phụ. | Phải nêu rõ thứ tự nếu nó ảnh hưởng kết quả và kiểm soát tác dụng phụ nếu chương trình thay đổi trạng thái bên ngoài. |
| Khai báo và mệnh lệnh loại trừ nhau. | Chúng thường kết hợp trong cùng một hệ thống ở những tầng khác nhau. |

## 8. Cách tự kiểm tra một đặc tả

Khi đọc hoặc viết một đoạn mã, truy vấn hay tệp cấu hình, hãy thử trả lời các câu hỏi sau:

1. Kết quả hoặc trạng thái cuối cùng cần đạt là gì?
2. Phạm vi dữ liệu và các đầu vào liên quan là gì?
3. Những điều kiện, quy tắc và bất biến nào xác định một kết quả hợp lệ?
4. Có yêu cầu về thứ tự, tính duy nhất, tính nhất quán hoặc tối ưu không?
5. Engine được phép tạo ra những tác động nào bên ngoài?
6. Phần nào do đặc tả quyết định và phần nào được giao cho engine lựa chọn?
7. Có thể kiểm thử kết quả và các ràng buộc bằng ví dụ hoặc thuộc tính nào?

Nếu câu trả lời tập trung vào kết quả, quan hệ, quy tắc, ràng buộc hoặc trạng thái mong muốn, còn cách duyệt, lập lịch hay điều phối được giao cho engine, ta đang sử dụng tư duy khai báo. Nếu cần chỉ rõ từng thao tác và thứ tự thực hiện, phần đó mang tính mệnh lệnh. Một hệ thống thực tế thường kết hợp cả hai.

## Kết luận

Lập trình khai báo là cách diễn đạt bài toán qua kết quả mong muốn và các điều kiện xác định kết quả hợp lệ. Người viết chịu trách nhiệm mô tả đúng phạm vi đầu vào, đầu ra, quy tắc, ràng buộc, các yêu cầu quan sát được và tác động được phép. Engine đảm nhiệm việc chọn cách thực thi trong giới hạn ngữ nghĩa của công nghệ đó.

Khi hiểu rõ ranh giới này, ta có thể đọc SQL, Java Stream, chương trình logic, mô hình ràng buộc và cấu hình desired state bằng cùng một câu hỏi: **đặc tả đang nói điều gì phải đúng, và engine được giao quyết định phần nào của cách thực hiện?**
