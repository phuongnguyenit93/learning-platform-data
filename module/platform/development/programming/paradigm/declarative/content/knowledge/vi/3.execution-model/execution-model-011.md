# Phân biệt đặc tả không đổi với hành vi phụ thuộc môi trường thực thi

Một truy vấn SQL, pipeline Java Stream, mô hình ràng buộc hay tệp cấu hình desired state có thể giữ nguyên văn bản trong nhiều lần chạy nhưng tạo ra kết quả hoặc hành vi khác nhau. Nguyên nhân thường nằm ở dữ liệu, phiên bản engine, schema, cấu hình runtime, thứ tự đầu vào hoặc trạng thái của hệ thống tại thời điểm thực thi.

Để hiểu hiện tượng này, cần phân biệt **điều mà đặc tả cam kết** với **những yếu tố môi trường tham gia tạo ra hành vi quan sát được**. Đặc tả xác định quy tắc và điều kiện hợp lệ. Môi trường cung cấp dữ liệu, ngữ cảnh và các lựa chọn thực thi mà đặc tả có thể dựa vào hoặc để ngỏ.

Một cách mô hình hóa đơn giản là:

```text
Hành vi quan sát được = Engine(Đặc tả, Đầu vào, Môi trường)
```

Nếu đặc tả không quy định một chi tiết, engine có thể được tự do chọn theo cách triển khai. Nếu kết quả phụ thuộc vào dữ liệu hoặc cấu hình môi trường, cùng một đặc tả có thể cho kết quả khác khi các yếu tố đó thay đổi. Vì vậy, muốn tái lập hành vi, ta cần ghi rõ các giả thiết có ý nghĩa và xác định những phần nào được ngôn ngữ bảo đảm.

## 1. Đặc tả cam kết điều gì?

Đặc tả khai báo mô tả kết quả mong muốn, điều kiện, quan hệ, ràng buộc hoặc trạng thái đích. Nó tạo ra một hợp đồng để người viết và engine cùng hiểu chương trình cần làm gì.

Ví dụ, truy vấn:

```sql
SELECT customer_id, SUM(amount) AS total
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
```

cam kết rằng kết quả được nhóm theo `customer_id` từ các dòng thỏa điều kiện `status = 'PAID'`, với tổng `amount` của từng nhóm. Truy vấn không nói phải quét bảng theo thứ tự nào, dùng chỉ mục nào hoặc phân phối phép tổng hợp trên bao nhiêu worker.

Để diễn giải chính xác hợp đồng, cần tách ba lớp:

1. **Ngữ nghĩa được quy định:** những điều kiện và bảo đảm mà ngôn ngữ hoặc API xác định, chẳng hạn điều kiện lọc và phép nhóm.
2. **Giả thiết của đặc tả:** điều kiện cần đúng về dữ liệu, schema, phiên bản, quyền truy cập hoặc môi trường để hợp đồng có ý nghĩa.
3. **Chi tiết được để ngỏ:** các lựa chọn mà ngôn ngữ không cam kết, chẳng hạn kế hoạch truy vấn, thứ tự không được yêu cầu hoặc lịch chạy song song.

Đặc tả không cần quyết định mọi chi tiết thực thi. Nhưng nếu một chi tiết ảnh hưởng đến kết quả mà người dùng quan sát, cần xác định nó là một phần của hợp đồng hay là lựa chọn không được bảo đảm.

### 1.1. Phần ổn định và phần có điều kiện

Một đặc tả có thể giữ nguyên quy tắc trong khi kết quả thay đổi theo đầu vào hợp lệ. Ví dụ, `WHERE status = 'PAID'` luôn có cùng ý nghĩa lọc, nhưng số dòng thỏa điều kiện có thể khác khi dữ liệu thay đổi.

Vì vậy, “đặc tả không đổi” không có nghĩa “đầu ra luôn giống nhau”. Điều ổn định là quy tắc diễn giải và các bảo đảm của hợp đồng, với điều kiện những giả thiết đã nêu vẫn đúng.

### 1.2. Môi trường là một phần của ngữ cảnh

Môi trường thực thi có thể bao gồm:

- Dữ liệu và trạng thái nguồn tại thời điểm đọc.
- Hệ quản trị cơ sở dữ liệu, dialect SQL, phiên bản runtime, thư viện hoặc engine.
- Schema, kiểu dữ liệu, giá trị mặc định và quyền truy cập.
- Múi giờ, locale, collation, encoding, chế độ số học và cấu hình tiến trình.
- Thứ tự đầu vào, đặc tính nguồn dữ liệu, số luồng và lịch thực thi.
- Chiến lược solver, seed ngẫu nhiên, giới hạn tài nguyên và timeout.
- Trạng thái hiện tại của hạ tầng, controller, dịch vụ phụ thuộc và các sự kiện bên ngoài.

Không phải yếu tố nào cũng ảnh hưởng đến mọi chương trình. Cần xác định những yếu tố liên quan đến ngữ nghĩa của hệ thống đang xét.

## 2. Ba loại khác biệt cần nhận diện

Khi cùng một đặc tả cho hành vi khác nhau, trước hết hãy xác định khác biệt thuộc loại nào.

| Loại | Điều thay đổi | Ví dụ |
| --- | --- | --- |
| Khác đầu vào hoặc trạng thái | Dữ liệu, sự kiện hoặc trạng thái quan sát được thay đổi. | Có thêm đơn hàng đã thanh toán nên tổng doanh thu thay đổi. |
| Khác ngữ cảnh diễn giải | Phiên bản, schema, locale, timezone hoặc cấu hình thay đổi. | So sánh chuỗi cho kết quả khác do collation. |
| Khác lựa chọn thực thi được để ngỏ | Engine chọn kế hoạch, thứ tự hoặc chiến lược khác trong giới hạn hợp đồng. | Cơ sở dữ liệu đổi thứ tự join; solver tìm nghiệm theo nhánh khác. |

Một khác biệt quan sát được chưa chắc là lỗi. Nếu dữ liệu đầu vào thay đổi và hợp đồng cho phép kết quả thay đổi, hành vi đó là bình thường. Nếu cùng đầu vào và cùng ngữ cảnh nhưng kết quả vi phạm bảo đảm của ngôn ngữ, đó có thể là lỗi engine hoặc lỗi chương trình. Nếu đặc tả không cam kết thứ tự hay nghiệm cụ thể, không nên xem lựa chọn hợp lệ khác nhau là vi phạm.

## 3. Ngữ nghĩa được bảo đảm và chi tiết không được bảo đảm

Ngôn ngữ và API thường xác định một số hành vi bắt buộc, đồng thời để ngỏ các chi tiết khác cho engine.

Ví dụ, SQL quy định ý nghĩa của `WHERE`, `GROUP BY` và `SUM`, nhưng không bảo đảm thứ tự dòng đầu ra nếu không có `ORDER BY`. Java Stream quy định ý nghĩa của các phép toán và đặc tính encounter order khi nguồn có thứ tự, nhưng không hứa một lịch chạy luồng cụ thể cho pipeline song song. Constraint solver có thể hứa trả một nghiệm thỏa ràng buộc, nhưng không nhất thiết hứa nghiệm nào sẽ được chọn nếu có nhiều nghiệm.

Khi đọc hợp đồng, nên phân loại từng chi tiết:

- **Được bảo đảm:** có thể dựa vào khi viết mã và kiểm thử.
- **Có điều kiện:** chỉ được bảo đảm nếu môi trường thỏa các giả thiết, chẳng hạn nguồn có encounter order hoặc schema đúng phiên bản.
- **Không được bảo đảm:** không nên dùng làm cơ sở cho logic nghiệp vụ.
- **Phụ thuộc triển khai:** có thể thay đổi theo engine, phiên bản hoặc cấu hình mà không làm thay đổi ngữ nghĩa trừu tượng.

Sự phân loại này giúp tránh dựa vào hành vi tình cờ quan sát được trong một lần chạy.

## 4. SQL: ý nghĩa truy vấn ổn định, dữ liệu và ngữ cảnh có thể đổi

SQL là ví dụ rõ về sự khác biệt giữa ngữ nghĩa truy vấn và kế hoạch thực thi. Người viết mô tả quan hệ kết quả; hệ quản trị cơ sở dữ liệu phân tích và chọn kế hoạch để tạo kết quả.

### 4.1. Dữ liệu và snapshot

Cùng một câu truy vấn chạy ở hai thời điểm có thể đọc hai trạng thái dữ liệu khác nhau. Một giao dịch có thể nhìn thấy snapshot khác tùy isolation level và thời điểm bắt đầu. Do đó, nếu cần so sánh hai lần chạy, phải biết chúng có đọc cùng một tập dữ liệu và cùng một snapshot hay không.

Ví dụ:

```sql
SELECT COUNT(*)
FROM orders
WHERE status = 'PAID';
```

Truy vấn có cùng ý nghĩa ở mọi lần chạy trên cùng dialect, nhưng kết quả đếm thay đổi khi số đơn đã thanh toán thay đổi. Nếu một tiến trình khác cập nhật trạng thái trong lúc truy vấn, kết quả còn phụ thuộc vào cơ chế nhất quán của hệ quản trị.

### 4.2. Thứ tự không được cam kết nếu không yêu cầu

```sql
SELECT order_id, created_at
FROM orders
WHERE status = 'PAID';
```

Không có `ORDER BY`, ứng dụng không được giả định dòng đầu tiên là đơn mới nhất hay thứ tự luôn giống lần chạy trước. Nếu thứ tự có ý nghĩa, hãy viết rõ:

```sql
SELECT order_id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC;
```

Thêm `order_id` làm tiêu chí phụ giúp xác định thứ tự khi nhiều dòng có cùng `created_at`, với giả thiết `order_id` phân biệt các đơn.

### 4.3. Dialect, kiểu và giá trị thiếu

Các hệ quản trị có thể khác nhau về kiểu dữ liệu, ép kiểu, hàm ngày giờ, xử lý chuỗi, giới hạn số học và cú pháp mở rộng. Một truy vấn hợp lệ trên hệ quản trị này chưa chắc chạy hoặc có cùng hành vi trên hệ quản trị khác.

SQL cũng có logic ba giá trị với `NULL`. Biểu thức so sánh với `NULL` thường cho `UNKNOWN`; điều kiện trong `WHERE` chỉ giữ dòng mà điều kiện là `TRUE`. Do đó, thay đổi dữ liệu thiếu hoặc cách biểu diễn giá trị thiếu có thể làm tập kết quả khác đi dù văn bản truy vấn không đổi.

### 4.4. Kế hoạch truy vấn có thể thay đổi

Cùng một truy vấn có thể được thực thi bằng quét bảng, chỉ mục, hash join, nested-loop join hoặc một kế hoạch khác. Bộ tối ưu sử dụng thống kê, chỉ mục, tham số và cấu hình để lựa chọn. Kế hoạch khác nhau không nhất thiết làm thay đổi kết quả logic, nhưng có thể làm thời gian, bộ nhớ và tải hệ thống khác nhau.

Nếu kết quả thay đổi, cần kiểm tra liệu truy vấn có dựa vào thứ tự không được bảo đảm, hàm không xác định, dữ liệu thay đổi hoặc khác biệt dialect hay không. Nếu chỉ hiệu năng thay đổi, hãy xem `EXPLAIN`/execution plan, thống kê và cấu hình thay vì kết luận ngay rằng ngữ nghĩa truy vấn đã đổi.

## 5. Java Stream: đặc tính nguồn và cách thực thi

Java Stream biểu diễn pipeline các phép toán trên một nguồn dữ liệu. Cùng một pipeline có thể quan sát khác nhau nếu nguồn, thứ tự, chế độ tuần tự/song song hoặc hành vi của lambda thay đổi.

### 5.1. Nguồn quyết định nhiều đặc tính

Một Stream từ `List` thường có encounter order theo thứ tự phần tử trong danh sách. Một Stream từ nguồn không có thứ tự có thể không cung cấp bảo đảm đó. Các phép toán như `findFirst`, `findAny`, `forEach` và `forEachOrdered` có ý nghĩa khác nhau liên quan đến thứ tự.

```java
List<String> names = users.stream()
    .filter(User::isActive)
    .map(User::name)
    .toList();
```

Pipeline giữ thứ tự encounter order của nguồn nếu các thao tác và đặc tính nguồn cho phép. Nếu `users` thay đổi hoặc nguồn không có thứ tự, không thể mong đợi cùng danh sách đầu ra trong mọi lần chạy.

### 5.2. Tuần tự và song song

```java
long count = values.parallelStream()
    .filter(this::isEligible)
    .count();
```

Nếu `isEligible` là phép kiểm tra không tác dụng phụ và ổn định với cùng dữ liệu, kết quả đếm cần tuân theo ngữ nghĩa Stream. Tuy nhiên, các phần tử có thể được xử lý trên nhiều luồng và thứ tự gọi hàm không nên được giả định.

Nếu lambda sửa một biến dùng chung, ghi log phụ thuộc thứ tự hoặc truy cập trạng thái thay đổi, hành vi có thể khác giữa các lần chạy. Đây là dấu hiệu chương trình đã để tác dụng phụ phụ thuộc vào lịch thực thi. Nên ưu tiên hàm thuần hoặc phép biến đổi không trạng thái khi có thể.

### 5.3. Tính lười và nguồn thay đổi

Các thao tác trung gian thường chỉ xây dựng pipeline. Việc xử lý bắt đầu khi có thao tác kết thúc. Nếu nguồn bị sửa trong thời gian đó, hành vi phụ thuộc loại nguồn và quy tắc của API; một số nguồn có thể phát hiện sửa đổi cấu trúc và ném lỗi, trong khi nguồn khác có ngữ nghĩa quan sát riêng.

Không nên dựa vào việc thay đổi nguồn trong khi pipeline đang xử lý. Nếu cần snapshot ổn định, hãy tạo bản sao hoặc dùng cấu trúc dữ liệu có cơ chế nhất quán phù hợp.

## 6. Logic và constraint: chiến lược tìm kiếm, nghiệm và giới hạn

Trong lập trình logic, đặc tả mô tả sự kiện và quy tắc suy luận. Trong lập trình ràng buộc, đặc tả mô tả biến, miền giá trị và các điều kiện cần thỏa. Cả hai đều có thể có nhiều nghiệm.

### 6.1. Nhiều nghiệm không có nghĩa là kết quả không xác định

Giả sử mô hình có các biến nguyên `x`, `y` thỏa:

```text
0 <= x <= 9
0 <= y <= 9
x + y = 10
```

Có nhiều phép gán hợp lệ. Nếu API chỉ yêu cầu tìm một nghiệm, solver có thể trả bất kỳ nghiệm nào thỏa ràng buộc theo chiến lược của nó. Nếu ứng dụng cần nghiệm duy nhất hoặc thứ tự ưu tiên, phải thêm ràng buộc hay hàm mục tiêu rõ ràng.

### 6.2. Chiến lược và seed có thể ảnh hưởng nghiệm được tìm thấy

Solver có thể dùng heuristic, thứ tự biến, thứ tự giá trị, seed ngẫu nhiên hoặc chiến lược phân nhánh khác nhau. Các lựa chọn này có thể làm thay đổi nghiệm đầu tiên, thời gian tìm kiếm và số nghiệm được phát hiện. Nếu hợp đồng chỉ yêu cầu một nghiệm hợp lệ, các kết quả khác nhau vẫn có thể đúng.

Khi cần tái lập kết quả, có thể cố định phiên bản solver, seed và thứ tự biến nếu API hỗ trợ. Tuy nhiên, seed cố định không phải lúc nào cũng bảo đảm kết quả giống nhau giữa các phiên bản hoặc nền tảng.

### 6.3. Trạng thái giải cần được diễn giải chính xác

Một số solver phân biệt tìm thấy nghiệm, chứng minh vô nghiệm, chứng minh tối ưu và dừng do giới hạn. Ứng dụng cần giữ nguyên ý nghĩa trạng thái đó. `UNKNOWN` hoặc timeout không đồng nghĩa `UNSAT`; một nghiệm tốt nhất hiện có không đồng nghĩa `OPTIMAL` nếu solver chưa chứng minh tối ưu.

## 7. DSL và desired state: schema và controller quyết định ý nghĩa thực tế

Một DSL hoặc tệp cấu hình có thể trông ổn định qua nhiều môi trường, nhưng ý nghĩa của nó phụ thuộc vào schema, phiên bản API và thành phần diễn giải.

Ví dụ cấu hình minh họa:

```yaml
service:
  name: catalog
  replicas: 3
  image: example/catalog:v2
```

Tệp này chỉ mô tả dữ liệu theo cú pháp YAML. Schema của nền tảng xác định `replicas` và `image` là trường hợp lệ, kiểu nào được chấp nhận và giá trị mặc định ra sao. Controller xác định cách chuyển cấu hình thành tài nguyên thực tế.

### 7.1. Phiên bản schema và giá trị mặc định

Nếu trường bị bỏ qua, một phiên bản API có thể dùng mặc định khác phiên bản khác. Trường `null`, trường không xuất hiện và trường có giá trị rỗng cũng có thể mang ý nghĩa khác nhau. Vì vậy, cùng một văn bản cấu hình khi được áp dụng lên hai phiên bản controller có thể tạo trạng thái khác nhau.

### 7.2. Trạng thái hiện tại và reconciliation

Controller desired state so sánh trạng thái thực tế với trạng thái mong muốn. Kết quả phụ thuộc vào tài nguyên hiện có, quyền truy cập, quota, chính sách admission, trạng thái node và các controller khác.

Một cấu hình yêu cầu ba bản sao không đảm bảo ngay lập tức có ba bản sao sẵn sàng. Nếu thiếu tài nguyên hoặc image không tải được, trạng thái thực tế có thể tiếp tục khác mong muốn. Cùng một đặc tả có thể hội tụ trong môi trường đủ tài nguyên nhưng không hội tụ trong môi trường thiếu tài nguyên.

### 7.3. Thứ tự và tính lặp an toàn

Các thao tác áp dụng cấu hình có thể được thực hiện nhiều lần. Một controller tốt thường hướng đến việc lặp lại an toàn: khi trạng thái đã đúng, lần đối chiếu tiếp theo không tạo ra thay đổi ngoài ý muốn. Nhưng điều đó phụ thuộc hợp đồng controller và loại tài nguyên; không nên mặc định mọi DSL đều có tính lặp an toàn.

## 8. Tính xác định và khả năng tái lập

Một phép tính xác định (*deterministic*) cho cùng đầu vào và cùng ngữ cảnh sẽ tạo cùng kết quả theo hợp đồng. Nhưng cần xác định thế nào là “cùng đầu vào” và “cùng ngữ cảnh”.

Ngữ cảnh có thể bao gồm dữ liệu snapshot, phiên bản engine, cấu hình, locale, timezone, seed, thứ tự nguồn và trạng thái bên ngoài. Nếu một trong các yếu tố đó thay đổi, kết quả có thể thay đổi mà không vi phạm hợp đồng.

Ngoài ra, một đặc tả có thể cho phép nhiều kết quả hợp lệ. Khi đó, engine có thể chọn kết quả khác nhau mà vẫn đúng. Muốn kết quả có thể tái lập ở mức ứng dụng, cần bổ sung quy tắc lựa chọn rõ ràng, ví dụ:

- Thêm `ORDER BY` với tiêu chí phân biệt đầy đủ trong SQL.
- Dùng nguồn có encounter order và thao tác giữ thứ tự khi cần trong Stream.
- Thêm tie-breaker hoặc hàm mục tiêu trong mô hình constraint.
- Xác định quy tắc ưu tiên và phiên bản schema trong DSL.
- Ghi nhận snapshot, seed và phiên bản engine trong quy trình chạy cần tái lập.

Tính xác định không đồng nghĩa với hiệu năng ổn định. Hai lần chạy có thể trả cùng kết quả nhưng thời gian khác nhau do tải hệ thống, cache hoặc kế hoạch thực thi.

## 9. Thiết kế đặc tả để giảm phụ thuộc môi trường không mong muốn

Không phải mọi phụ thuộc môi trường đều có thể loại bỏ. Mục tiêu là nhận diện, kiểm soát và ghi rõ những phụ thuộc có ảnh hưởng đến kết quả hoặc cam kết vận hành.

### 9.1. Ghi rõ giả thiết

Nêu phiên bản ngôn ngữ, dialect, schema, miền dữ liệu, timezone, locale, thứ tự đầu vào và các giả thiết về dịch vụ phụ thuộc nếu chúng ảnh hưởng đến ý nghĩa.

### 9.2. Quy định các chi tiết quan sát được

Nếu thứ tự, lựa chọn nghiệm, quy tắc làm tròn hoặc thời điểm snapshot quan trọng, hãy biểu đạt chúng trong đặc tả. Tránh dựa vào thứ tự tình cờ hoặc giá trị mặc định không được kiểm soát.

### 9.3. Giảm tác dụng phụ và trạng thái ẩn

Ưu tiên phép biến đổi thuần, dữ liệu đầu vào bất biến trong lúc xử lý và giao dịch có ranh giới rõ. Với tác động bên ngoài, xác định chính sách thử lại, chống lặp, timeout và khôi phục.

### 9.4. Cố định và ghi nhận môi trường khi cần tái lập

Có thể khóa phiên bản thư viện, engine và schema; ghi nhận cấu hình, seed, snapshot hoặc phiên bản dữ liệu. Việc cố định môi trường đặc biệt hữu ích cho kiểm thử hồi quy, phân tích sự cố và so sánh hiệu năng.

### 9.5. Tránh phụ thuộc vào hành vi không được bảo đảm

Nếu API không cam kết thứ tự, không dùng thứ tự đó làm quy tắc nghiệp vụ. Nếu solver không hứa nghiệm cụ thể, không viết kiểm thử đòi một nghiệm duy nhất trừ khi đã thêm điều kiện lựa chọn. Nếu controller hoạt động bất đồng bộ, không giả định cấu hình được áp dụng đồng nghĩa tài nguyên đã sẵn sàng.

## 10. Kiểm thử và chẩn đoán khác biệt giữa các môi trường

Khi một đặc tả chạy khác nhau trên hai máy hoặc hai lần triển khai, cần so sánh theo từng lớp thay vì chỉ đối chiếu văn bản nguồn.

### 10.1. So sánh đầu vào và snapshot

Kiểm tra dữ liệu, thứ tự, schema, trạng thái giao dịch và các sự kiện xảy ra trong thời gian chạy. Với truy vấn dữ liệu, hãy xác nhận hai lần chạy thực sự đọc cùng snapshot trước khi so sánh kết quả.

### 10.2. So sánh phiên bản và cấu hình

Ghi lại phiên bản database, runtime, thư viện, solver, controller, schema và cấu hình liên quan. Kiểm tra locale, timezone, collation, seed và giới hạn tài nguyên.

### 10.3. Kiểm tra hợp đồng thay vì một đầu ra tình cờ

Kiểm thử thuộc tính mà đặc tả cam kết. Nếu thứ tự không được quy định, so sánh tập kết quả hoặc đa tập theo đúng ngữ nghĩa. Nếu solver có thể trả nhiều nghiệm, kiểm tra mọi ràng buộc của nghiệm thay vì yêu cầu một chuỗi giá trị cố định.

### 10.4. Tách lỗi ngữ nghĩa khỏi khác biệt hiệu năng

Nếu kết quả khác, kiểm tra dữ liệu, thứ tự, `NULL`, kiểu, phiên bản và các giả thiết trước. Nếu kết quả giống nhưng thời gian khác, xem execution plan, cache, tải hệ thống, chỉ mục và cấu hình. Không nên dùng một loại bằng chứng để kết luận về loại vấn đề khác.

### 10.5. Kiểm thử ma trận môi trường có mục tiêu

Không cần thử mọi tổ hợp cấu hình. Hãy chọn các chiều có khả năng ảnh hưởng đến hợp đồng: phiên bản được hỗ trợ, timezone liên quan đến nghiệp vụ, collation, chế độ tuần tự/song song, schema cũ/mới hoặc trạng thái phụ thuộc sẵn sàng/chưa sẵn sàng.

## 11. Quy trình đọc một chương trình khai báo trong ngữ cảnh thực thi

Khi phân tích một đặc tả, hãy trả lời lần lượt:

1. **Đặc tả cam kết điều gì?** Xác định điều kiện, quan hệ, kết quả hoặc trạng thái đích.
2. **Những giả thiết nào cần đúng?** Xác định miền dữ liệu, schema, phiên bản và trạng thái nguồn.
3. **Yếu tố môi trường nào có thể ảnh hưởng?** Xem timezone, locale, collation, thứ tự, seed, cấu hình và tài nguyên.
4. **Engine được tự do quyết định điều gì?** Phân biệt kế hoạch, lịch chạy, thứ tự hoặc lựa chọn nghiệm không được bảo đảm.
5. **Ứng dụng có đang dựa vào chi tiết không được cam kết không?** Kiểm tra thứ tự tình cờ, mặc định, tác dụng phụ và trạng thái ẩn.
6. **Cần ghi nhận gì để tái lập?** Lưu phiên bản, snapshot, cấu hình và các tham số ảnh hưởng.
7. **Kiểm thử hợp đồng bằng cách nào?** Chọn thuộc tính, dữ liệu biên và môi trường đại diện.

## 12. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác hơn |
| --- | --- |
| Cùng văn bản chương trình thì luôn có cùng kết quả. | Kết quả còn phụ thuộc đầu vào, snapshot và ngữ cảnh diễn giải. |
| Kế hoạch thực thi thay đổi nghĩa là truy vấn sai. | Kế hoạch có thể thay đổi mà vẫn bảo toàn ngữ nghĩa; hiệu năng có thể khác. |
| SQL tự bảo đảm thứ tự dòng. | Cần `ORDER BY` nếu thứ tự là một phần của yêu cầu. |
| Stream song song luôn xử lý theo thứ tự danh sách. | Lịch xử lý không được bảo đảm; chỉ một số thao tác giữ encounter order theo hợp đồng. |
| Solver luôn trả cùng một nghiệm. | Nhiều nghiệm có thể hợp lệ; chiến lược tìm kiếm có thể chọn nghiệm khác. |
| Tệp YAML hợp lệ là cấu hình có cùng ý nghĩa ở mọi nơi. | Schema, phiên bản API, giá trị mặc định và controller quyết định cách diễn giải. |
| Cố định seed là đủ để tái lập hoàn toàn. | Phiên bản, nền tảng, dữ liệu, cấu hình và hành vi triển khai cũng có thể ảnh hưởng. |
| Môi trường khác nhau luôn là lỗi. | Khác biệt có thể hợp lệ nếu thuộc phần đặc tả để ngỏ hoặc đầu vào thay đổi. |

## Kết luận

Đặc tả khai báo xác định quy tắc và những bảo đảm mà người viết có thể dựa vào. Hành vi quan sát được còn phụ thuộc dữ liệu, snapshot, schema, phiên bản engine, cấu hình runtime và những lựa chọn thực thi mà ngôn ngữ để ngỏ. Vì thế, giữ nguyên văn bản đặc tả không đồng nghĩa với giữ nguyên kết quả hoặc hiệu năng.

Khi thiết kế và vận hành SQL, Java Stream, chương trình logic, mô hình constraint, DSL và cấu hình desired state, hãy ghi rõ giả thiết môi trường, quy định các chi tiết ảnh hưởng kết quả, tránh phụ thuộc vào hành vi không được bảo đảm và lưu đủ thông tin để tái lập. Cách làm này giúp phân biệt một thay đổi hợp lệ do dữ liệu hoặc môi trường với lỗi thực sự trong đặc tả hay engine.
