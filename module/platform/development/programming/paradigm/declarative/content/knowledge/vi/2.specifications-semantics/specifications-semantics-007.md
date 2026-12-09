# Tính xác định và các trường hợp có nhiều kết quả đều đúng

Một đặc tả khai báo thường mô tả điều kiện mà kết quả phải thỏa mãn. Đặc tả có thể xác định duy nhất một kết quả, nhưng cũng có thể cho phép nhiều kết quả khác nhau cùng hợp lệ. Ví dụ, một truy vấn SQL có thể trả về đúng tập dòng nhưng không quy định thứ tự; một bài toán ràng buộc có thể có nhiều nghiệm; một bộ lập lịch có thể đặt cùng một ứng dụng lên nhiều máy khác nhau mà vẫn đáp ứng mọi yêu cầu.

Điều quan trọng là phân biệt **kết quả được đặc tả cho phép** với **kết quả mà một lần chạy cụ thể tình cờ tạo ra**. Nếu đặc tả cho phép nhiều kết quả, việc hai lần chạy trả về hai kết quả khác nhau chưa đủ để kết luận có lỗi. Ngược lại, nếu chương trình cần một kết quả ổn định mà đặc tả chưa nói rõ cách chọn, hệ thống có thể xuất hiện lỗi khó tái hiện khi đổi dữ liệu, engine, phiên bản hoặc mức độ song song.

Trong lập trình khai báo, sự phân biệt này đặc biệt quan trọng với SQL, Java Stream, lập trình logic, bộ giải ràng buộc, DSL và cấu hình trạng thái mong muốn. Các công cụ có thể tự chọn kế hoạch hoặc lời giải, nên người thiết kế phải xác định chính xác thuộc tính nào cần ổn định và thuộc tính nào được phép thay đổi.

## 1. Tính xác định là gì?

Một hệ thống có tính xác định đối với một đầu vào khi cùng đầu vào và cùng các điều kiện môi trường liên quan luôn tạo ra cùng một kết quả quan sát được. Các điều kiện môi trường có thể bao gồm dữ liệu, phiên bản engine, cấu hình, thời điểm, trạng thái bên ngoài, thứ tự sự kiện và nguồn ngẫu nhiên.

Ta có thể mô hình hóa đặc tả bằng tập kết quả được phép:

\[
S(x) = \{y \mid y \text{ thỏa mãn đặc tả với đầu vào } x\}
\]

Trong đó:

- Nếu \(S(x)\) có đúng một kết quả quan sát được, đặc tả xác định duy nhất kết quả đó.
- Nếu \(S(x)\) có nhiều kết quả, đặc tả cho phép nhiều cách đáp ứng.
- Nếu \(S(x)\) rỗng, không có kết quả nào thỏa mãn; bài toán có thể vô nghiệm hoặc các ràng buộc mâu thuẫn.

Đây là cách nhìn ở mức hợp đồng. Một đặc tả có thể cho phép nhiều kết quả cụ thể nhưng vẫn xác định duy nhất một số thuộc tính chung. Chẳng hạn, hai kế hoạch thực thi SQL có thể khác nhau nhưng cùng trả về một đa tập dòng. Hai cách bố trí ứng dụng có thể khác nhau nhưng đều bảo đảm đủ số bản sao và giới hạn tài nguyên. Khi đó, cần hỏi tính xác định đang được xét ở mức nào.

### Kết quả cụ thể và tương đương quan sát

Không phải mọi khác biệt nội bộ đều có ý nghĩa đối với người dùng. Hai kết quả được xem là tương đương quan sát nếu mọi thuộc tính mà hợp đồng công khai quan tâm đều giống nhau.

Ví dụ, cơ sở dữ liệu có thể dùng index scan ở lần chạy này và sequential scan ở lần chạy khác. Nếu nội dung kết quả giống nhau theo ngữ nghĩa truy vấn, khác biệt kế hoạch không làm thay đổi kết quả nghiệp vụ. Tương tự, hai node khác nhau có thể chạy cùng một workload mà vẫn đáp ứng yêu cầu về số bản sao, vùng triển khai và tài nguyên.

Vì vậy, khi nói một đặc tả có tính xác định, cần nêu rõ **đang xác định phần nào của kết quả**: giá trị, tập phần tử, số lượng, thứ tự, lựa chọn một nghiệm, trạng thái cuối hay cả kế hoạch thực thi.

## 2. Phân biệt nhiều kết quả hợp lệ với hành vi chưa được quy định

Hai tình huống này thường bị nhầm lẫn:

**Đặc tả chủ động cho phép nhiều kết quả.** Đây là lựa chọn thiết kế có chủ ý. Hệ thống chỉ cần bảo đảm mọi kết quả đều thỏa mãn các ràng buộc đã nêu. Ví dụ, bài toán xếp lịch cho phép bất kỳ lịch nào không xung đột và đáp ứng giới hạn nguồn lực.

**Đặc tả bỏ sót một thuộc tính cần thiết.** Người viết có thể nghĩ rằng kết quả luôn có một thứ tự hoặc một cách chọn ổn định, nhưng hợp đồng thực tế không quy định điều đó. Khi ấy, các triển khai hoặc các lần chạy có thể thể hiện hành vi khác nhau. Đây là thiếu sót của đặc tả nếu thuộc tính bị bỏ sót thực sự quan trọng đối với người gọi.

Một số nền tảng còn phân biệt hành vi *implementation-defined* và *unspecified*. Hành vi implementation-defined được triển khai lựa chọn theo cách có quy định hoặc tài liệu hóa; hành vi unspecified để triển khai tự chọn trong phạm vi cho phép mà không nhất thiết phải cam kết một lựa chọn cụ thể. Chi tiết thuật ngữ phụ thuộc vào ngôn ngữ hoặc chuẩn đang xét, vì vậy cần tra tài liệu của nền tảng thay vì mặc định mọi khác biệt đều là ngẫu nhiên.

**Không xác định (nondeterministic) cũng không đồng nghĩa với ngẫu nhiên (random).** Một scheduler có thể chọn tác vụ tùy theo thời điểm luồng được cấp CPU, tải máy hoặc sự kiện đến trước. Lựa chọn đó không nhất thiết được lấy mẫu ngẫu nhiên; nó chỉ không được hợp đồng cố định thành một kết quả duy nhất.

## 3. Ví dụ với SQL: kết quả không có thứ tự mặc định

SQL mô tả dữ liệu cần lấy. Nếu truy vấn không có `ORDER BY`, ứng dụng không được giả định các dòng sẽ luôn xuất hiện theo thứ tự chèn, thứ tự khóa chính hay thứ tự của lần chạy trước.

```sql
SELECT order_id, customer_id, amount
FROM orders
WHERE status = 'PAID';
```

Truy vấn trên xác định điều kiện chọn dòng, nhưng không xác định thứ tự hiển thị. Cơ sở dữ liệu có thể trả các dòng theo một thứ tự khác sau khi tạo chỉ mục, cập nhật thống kê, thay đổi dữ liệu, nâng cấp phiên bản hoặc chọn kế hoạch thực thi khác. Nếu hợp đồng chỉ yêu cầu đúng các dòng phù hợp, đây vẫn có thể là kết quả hợp lệ.

Khi giao diện hoặc API cần thứ tự ổn định, hãy ghi rõ thứ tự:

```sql
SELECT order_id, customer_id, amount
FROM orders
WHERE status = 'PAID'
ORDER BY order_id ASC;
```

Nếu khóa sắp xếp không duy nhất, thứ tự giữa các dòng có cùng giá trị vẫn chưa được xác định. Ví dụ:

```sql
SELECT order_id, customer_id, amount
FROM orders
WHERE status = 'PAID'
ORDER BY amount DESC;
```

Nhiều đơn hàng có thể cùng `amount`. Nếu ứng dụng cần thứ tự toàn phần và ổn định, thêm một khóa phân xử duy nhất:

```sql
SELECT order_id, customer_id, amount
FROM orders
WHERE status = 'PAID'
ORDER BY amount DESC, order_id ASC;
```

`ORDER BY amount DESC, order_id ASC` quy định cả tiêu chí chính lẫn tiêu chí phụ. Với truy vấn phân trang, điều này đặc biệt quan trọng: nếu thứ tự không ổn định, một dòng có thể xuất hiện ở nhiều trang hoặc bị bỏ sót khi dữ liệu thay đổi. Trong hệ thống có cập nhật đồng thời, cần xem thêm mức cô lập giao dịch hoặc cơ chế snapshot để bảo đảm các trang được đọc trên một góc nhìn dữ liệu nhất quán.

### Tập hợp, đa tập và thứ tự là ba khái niệm khác nhau

SQL thường dùng ngữ nghĩa đa tập (bag/multiset): một dòng có thể xuất hiện nhiều lần nếu truy vấn tạo ra bản sao. `SELECT DISTINCT` mới loại các dòng trùng theo các cột được chọn. Vì thế, cần tách ba câu hỏi:

- Những giá trị nào được trả về?
- Mỗi giá trị xuất hiện bao nhiêu lần?
- Các dòng được sắp xếp theo thứ tự nào?

Một kiểm thử chỉ so sánh hai kết quả như danh sách có thứ tự có thể thất bại dù truy vấn vẫn đáp ứng hợp đồng không yêu cầu thứ tự. Ngược lại, chuyển kết quả thành set để so sánh có thể che giấu lỗi mất hoặc nhân đôi dòng. Cách so sánh phải khớp với ngữ nghĩa được đặc tả: so sánh theo thứ tự, theo đa tập hay theo tập hợp.

## 4. Ví dụ với Java Stream: lựa chọn một phần tử và xử lý song song

Java Stream cho phép mô tả pipeline xử lý dữ liệu. Một số thao tác giữ ngữ nghĩa encounter order của nguồn có thứ tự; một số thao tác cho phép engine tự chọn kết quả hoặc xử lý phần tử theo nhiều thứ tự.

Ví dụ, `findAny()` chỉ yêu cầu lấy một phần tử bất kỳ:

```java
Optional<Order> selected = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .findAny();
```

Nếu có nhiều đơn hàng thỏa điều kiện, bất kỳ đơn hàng nào trong số đó đều có thể là kết quả hợp lệ. Khi pipeline chạy song song, `findAny()` có thể trả về phần tử được tìm thấy thuận tiện trước. Nếu nghiệp vụ cần phần tử đầu tiên theo encounter order của một stream có thứ tự, dùng `findFirst()`:

```java
Optional<Order> firstPaid = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .findFirst();
```

`findFirst()` có hợp đồng lựa chọn phần tử đầu tiên theo thứ tự gặp; `findAny()` ưu tiên sự linh hoạt hơn. Việc chọn thao tác nào là quyết định ngữ nghĩa, không chỉ là lựa chọn hiệu năng.

### Thứ tự xử lý không luôn giống thứ tự đầu ra

Với stream có encounter order, `forEach()` trên một parallel stream không bảo đảm hành động được gọi theo thứ tự gặp. Nếu thứ tự hành động là yêu cầu, `forEachOrdered()` biểu đạt yêu cầu đó:

```java
orders.parallelStream()
    .filter(order -> order.status() == Status.PAID)
    .forEachOrdered(this::publish);
```

Yêu cầu giữ thứ tự có thể làm giảm cơ hội thực thi song song. Chỉ nên áp đặt khi thứ tự có ý nghĩa đối với hợp đồng, chẳng hạn gửi các sự kiện cần tuần tự hóa. Nếu các phần tử độc lập, để pipeline tự do xử lý có thể giúp runtime tận dụng nhiều lõi hơn.

### Phép reduce phải phù hợp với cách chia nhóm

Một phép rút gọn dùng trong xử lý song song cần có tính chất đại số phù hợp, đặc biệt là tính kết hợp (associativity) và giá trị identity theo hợp đồng của API. Ví dụ, phép cộng số nguyên không tràn có tính kết hợp:

\[
(a+b)+c = a+(b+c)
\]

Nhờ đó, engine có thể chia dữ liệu thành các nhóm, tính từng phần rồi kết hợp kết quả. Với số thực dấu phẩy động, phép cộng có thể không kết hợp do sai số làm tròn:

\[
(a+b)+c \ne a+(b+c)
\]

trong một số trường hợp. Vì vậy, thay đổi cách chia nhóm khi chạy song song có thể làm tổng số thực khác đôi chút. Nếu yêu cầu nghiệp vụ đòi hỏi kết quả tái lập chính xác, cần chọn biểu diễn số và chiến lược tính toán phù hợp, hoặc quy định mức sai số chấp nhận được.

Ngoài ra, không nên dùng lambda có tác dụng phụ lên trạng thái dùng chung trong pipeline song song nếu không có cơ chế đồng bộ và hợp đồng rõ ràng. Một pipeline khai báo dễ đọc vẫn có thể tạo ra kết quả khó dự đoán nếu hành động bên trong phụ thuộc vào thứ tự thực thi.

## 5. Logic và constraint: nhiều nghiệm đều có thể đúng

Trong lập trình logic và giải bài toán ràng buộc, đặc tả thường xác định quan hệ giữa các biến. Engine tìm các giá trị thỏa mãn quan hệ đó. Không phải bài toán nào cũng có đúng một nghiệm.

Xét hệ ràng buộc:

\[
x+y=10, \quad x\geq 0, \quad y\geq 0
\]

Nếu \(x\) và \(y\) là số nguyên, các cặp \((0,10)\), \((1,9)\), ..., \((10,0)\) đều là nghiệm. Nếu đặc tả chỉ yêu cầu tìm một nghiệm, solver trả về bất kỳ cặp nào trong số đó đều đáp ứng. Nếu nghiệp vụ muốn cân bằng hai giá trị, cần bổ sung tiêu chí tối ưu hoặc ràng buộc:

\[
\text{minimize } |x-y|
\]

Khi đó, bài toán đã có thêm mục tiêu lựa chọn. Nếu vẫn còn nhiều nghiệm tối ưu tương đương, muốn một kết quả duy nhất thì cần thêm quy tắc phân xử, chẳng hạn ưu tiên \(x\) nhỏ nhất.

Trong Prolog, một quan hệ có thể sinh ra nhiều lời giải:

```prolog
member(X, [red, green, blue]).
```

Truy vấn `member(X, [red, green, blue]).` có thể lần lượt tìm các giá trị `red`, `green`, `blue` khi người gọi yêu cầu tiếp tục tìm lời giải. Thứ tự liệt kê có thể chịu ảnh hưởng của thứ tự mệnh đề và chiến lược tìm kiếm của hệ thống. Nếu hợp đồng chỉ quan tâm tập giá trị thỏa mãn, không nên coi thứ tự liệt kê là quy tắc nghiệp vụ trừ khi tài liệu của môi trường cam kết điều đó.

### Nghiệm đầu tiên không nhất thiết là nghiệm tốt nhất

Solver có thể được yêu cầu:

- Tìm một nghiệm bất kỳ để xác nhận bài toán khả thi.
- Liệt kê mọi nghiệm để người dùng hoặc bước sau lựa chọn.
- Tối ưu một hàm mục tiêu để tìm nghiệm tốt nhất.
- Tìm nghiệm tốt trong giới hạn thời gian hoặc tài nguyên.

Các yêu cầu này khác nhau. “Có một nghiệm” không đồng nghĩa với “đã tìm được nghiệm tối ưu”. “Đã tìm được nghiệm tối ưu” cũng chưa chắc xác định duy nhất một cấu hình nếu có nhiều nghiệm cùng giá trị mục tiêu. Đặc tả cần nêu rõ yêu cầu dừng, tiêu chí tối ưu và cách xử lý khi có nhiều nghiệm đồng hạng.

## 6. Desired state: cùng mục tiêu, nhiều cách triển khai hợp lệ

Một cấu hình desired state mô tả trạng thái mong muốn. Controller hoặc orchestrator tìm cách đưa trạng thái thực tế tiến gần trạng thái đó. Nhiều cách triển khai có thể cùng thỏa mãn một đặc tả.

Ví dụ, yêu cầu chạy ba bản sao của dịch vụ có thể được đáp ứng bằng nhiều cách bố trí trên các node khác nhau, miễn là các ràng buộc về tài nguyên, vùng sẵn sàng, affinity và chính sách triển khai được thỏa mãn. Nếu đặc tả không chỉ định node cụ thể, scheduler được tự do lựa chọn vị trí phù hợp.

Điều này có lợi vì hệ thống có thể thích nghi khi node hỏng, tải thay đổi hoặc tài nguyên được bổ sung. Nhưng ứng dụng không nên phụ thuộc vào một bản sao luôn nằm trên một node cụ thể nếu cấu hình không đặt ra yêu cầu đó.

### Hội tụ không đồng nghĩa với mọi bước đều giống nhau

Controller có thể quan sát trạng thái hiện tại, tính phần chênh lệch và áp dụng thay đổi. Thứ tự các bước có thể khác giữa các lần reconcile; điều cần quan tâm là trạng thái cuối có thỏa mãn bất biến và mục tiêu hay không.

Một hệ thống có tính hội tụ khi các lần áp dụng quy tắc cuối cùng đưa trạng thái đến một trạng thái ổn định phù hợp, dưới các giả định về tài nguyên và lỗi. Một khái niệm liên quan là tính hội tụ độc lập thứ tự (confluence): nhiều thứ tự áp dụng các bước có thể dẫn đến cùng kết quả cuối. Tính chất này hữu ích nhưng không tự động có ở mọi controller hay mọi pipeline.

Không nên nhầm tính hội tụ với tính idempotent. Một thao tác idempotent khi áp dụng lặp lại không làm thay đổi kết quả sau lần áp dụng đầu tiên theo định nghĩa của thao tác. Idempotence giúp retry an toàn hơn, nhưng một tập thao tác idempotent vẫn có thể phụ thuộc thứ tự nếu chúng ghi đè cùng một trạng thái. Muốn hệ thống hội tụ ổn định, cần xem cả xung đột, thứ tự, retry và quy tắc giải quyết khác biệt.

## 7. Khi nào nhiều kết quả là ưu điểm, khi nào là vấn đề?

Cho phép nhiều kết quả có thể là thiết kế tốt khi hệ thống có thể tự do tối ưu hoặc thích nghi mà vẫn giữ đúng yêu cầu. Một số lợi ích thường gặp:

- Engine được quyền chọn kế hoạch truy vấn phù hợp với thống kê và tài nguyên hiện tại.
- Solver có thể trả lời bài toán khả thi mà không cần tối ưu hóa tốn kém.
- Scheduler có thể phân bố workload linh hoạt khi hạ tầng thay đổi.
- Runtime song song có thể chọn thứ tự thực thi phù hợp để tăng thông lượng.

Tuy nhiên, nhiều kết quả trở thành vấn đề khi người gọi ngầm dựa vào một lựa chọn chưa được đặc tả:

- Giao diện hiển thị thứ tự dòng ổn định dù truy vấn không có `ORDER BY`.
- Chương trình chọn `findAny()` nhưng nghiệp vụ mong muốn đơn hàng mới nhất.
- Bộ giải trả về một nghiệm khả thi trong khi hệ thống cần nghiệm tối ưu.
- Bộ lập lịch đặt workload ở bất kỳ đâu trong khi yêu cầu vùng dữ liệu chưa được khai báo.
- Kiểm thử chỉ chạy một lần và vô tình phụ thuộc vào lựa chọn của engine ở môi trường đó.

Một câu hỏi hữu ích là: **nếu engine chọn một kết quả hợp lệ khác vào ngày mai, hệ thống vẫn đúng theo yêu cầu nghiệp vụ không?** Nếu câu trả lời là có, giữ đặc tả linh hoạt có thể là lựa chọn tốt. Nếu câu trả lời là không, cần bổ sung quy tắc lựa chọn hoặc thuộc tính ràng buộc còn thiếu.

## 8. Thiết kế đặc tả rõ ràng khi có nhiều kết quả

Khi viết đặc tả, hãy mô tả điều kiện đúng trước, rồi mới quyết định có cần cố định cách chọn kết quả hay không.

### Nêu rõ bất biến và điều kiện hợp lệ

Ví dụ, thay vì nói “chọn một node tốt”, hãy nêu các điều kiện có thể kiểm chứng:

- Node phải có đủ CPU và bộ nhớ còn trống.
- Workload phải chạy trong một vùng được phép.
- Không đặt hai bản sao cùng nhóm lỗi lên một miền lỗi nếu yêu cầu cần tính sẵn sàng cao.
- Số bản sao sẵn sàng phải đạt ngưỡng yêu cầu.

Các điều kiện này xác định tập lựa chọn hợp lệ. Nếu nhiều node vẫn thỏa mãn, scheduler có thể lựa chọn theo chiến lược riêng.

### Thêm quy tắc phân xử khi cần kết quả duy nhất

Nếu cần thứ tự ổn định, dùng khóa sắp xếp phụ duy nhất. Nếu cần chọn một bản ghi, nêu tiêu chí ưu tiên và cách xử lý khi hòa. Nếu cần nghiệm tối ưu duy nhất, bổ sung tiêu chí phân xử giữa các nghiệm có cùng giá trị mục tiêu.

Ví dụ, yêu cầu “đơn hàng có số tiền lớn nhất” vẫn có thể trả về nhiều đơn hàng nếu số tiền bằng nhau. Một đặc tả duy nhất có thể là: chọn đơn hàng có `amount` lớn nhất, nếu bằng nhau thì chọn `order_id` nhỏ nhất. Quy tắc phụ biến lựa chọn mơ hồ thành quy tắc có thể kiểm thử.

### Phân biệt yêu cầu kết quả với yêu cầu triển khai

Đặc tả thường nên tập trung vào điều người gọi quan sát được. Chỉ cố định thứ tự thực thi, kế hoạch truy vấn hoặc vị trí triển khai khi chúng có ý nghĩa nghiệp vụ, vận hành hoặc tuân thủ. Việc ràng buộc quá nhiều chi tiết nội bộ có thể làm engine mất cơ hội tối ưu và khiến nâng cấp công cụ khó hơn.

## 9. Kiểm thử tính xác định và nhiều kết quả hợp lệ

Chiến lược kiểm thử phải khớp với hợp đồng. Nếu đặc tả cho phép nhiều kết quả, kiểm thử không nên chỉ so sánh với một đầu ra cố định. Hãy kiểm tra các thuộc tính mà mọi kết quả hợp lệ đều phải giữ.

| Loại hợp đồng | Cách kiểm thử phù hợp | Điều cần tránh |
|---|---|---|
| Kết quả duy nhất | So sánh chính xác với kết quả mong đợi | Bỏ qua môi trường hoặc dữ liệu ảnh hưởng đến kết quả |
| Tập phần tử không có thứ tự | So sánh theo set nếu không có trùng lặp, hoặc theo multiset nếu số lần xuất hiện quan trọng | So sánh thứ tự danh sách khi hợp đồng không quy định |
| Một trong nhiều nghiệm hợp lệ | Kiểm tra nghiệm trả về thỏa tất cả ràng buộc | Cố định một nghiệm bất kỳ thành chuẩn duy nhất |
| Nhiều nghiệm cần liệt kê đầy đủ | Kiểm tra tập nghiệm và không bỏ sót hoặc sinh nghiệm sai | Chỉ kiểm tra một vài nghiệm đầu tiên |
| Kết quả tối ưu | Kiểm tra tính khả thi và giá trị mục tiêu tối ưu | Đồng nhất nghiệm khả thi với nghiệm tối ưu |
| Trạng thái hội tụ | Kiểm tra bất biến, điều kiện sẵn sàng và khả năng phục hồi | Giả định mọi bước trung gian luôn có cùng thứ tự |

Một số kỹ thuật hỗ trợ:

- **Property-based testing:** sinh nhiều đầu vào và kiểm tra các bất biến thay vì chỉ so sánh một ví dụ.
- **Kiểm thử lặp lại và song song:** chạy với nhiều mức đồng thời, thứ tự đầu vào hoặc cấu hình để phát hiện phụ thuộc ngầm.
- **Kiểm thử tương thích:** chạy trên các phiên bản engine được hỗ trợ để tìm giả định phụ thuộc triển khai.
- **Kiểm thử đối chiếu:** so sánh các triển khai bằng cùng hợp đồng, chuẩn hóa đầu ra theo đúng ngữ nghĩa trước khi đối chiếu.
- **Kiểm thử biên:** kiểm tra trường hợp không có nghiệm, nhiều nghiệm, nhiều phần tử đồng hạng, dữ liệu rỗng và dữ liệu trùng lặp.

Với kết quả có yếu tố ngẫu nhiên hoặc phụ thuộc lịch thực thi, có thể ghi lại seed, đầu vào, phiên bản và thông tin môi trường để tái hiện khi cần. Tuy nhiên, seed chỉ giúp tái lập khi các nguồn gây khác biệt khác cũng được kiểm soát; nó không tự biến một thuật toán song song hoặc một hợp đồng cho phép nhiều kết quả thành thuật toán xác định.

## 10. Checklist khi đọc hoặc viết một đặc tả khai báo

Trước khi xem một kết quả là đúng hoặc sai, hãy trả lời:

1. Đầu vào nào được coi là giống nhau? Có phụ thuộc dữ liệu, thời gian, trạng thái bên ngoài, phiên bản hay cấu hình không?
2. Đặc tả xác định giá trị, số lượng, thứ tự, nghiệm, trạng thái cuối hay kế hoạch thực thi?
3. Có nhiều kết quả cùng thỏa mãn không? Nếu có, các kết quả tương đương ở thuộc tính nào?
4. Nhiều kết quả là chủ ý hay do đặc tả bỏ sót một tiêu chí quan trọng?
5. Người gọi có cần một kết quả duy nhất, ổn định giữa các lần chạy hoặc tối ưu theo tiêu chí cụ thể không?
6. Nếu có nhiều kết quả, kiểm thử sẽ xác nhận bất biến nào thay vì phụ thuộc vào một ví dụ đầu ra?
7. Engine có thể thay đổi lựa chọn khi nâng cấp, thay dữ liệu hoặc chạy song song không?

Nếu cần tái lập kết quả, hãy xác định rõ phạm vi cần tái lập: cùng giá trị nghiệp vụ, cùng thứ tự đầu ra, cùng nghiệm, hay cùng kế hoạch thực thi. Mỗi mức đòi hỏi ràng buộc khác nhau. Đừng yêu cầu toàn bộ hệ thống xác định tuyệt đối nếu chỉ một thuộc tính đầu ra cần ổn định.

## Kết luận

Tính xác định là thuộc tính của hợp đồng ở một mức quan sát cụ thể. Một đặc tả có thể cho phép nhiều kết quả mà tất cả đều đúng; điều đó tạo không gian cho engine tối ưu, song song hóa và thích nghi. Vấn đề xuất hiện khi người gọi dựa vào một lựa chọn mà đặc tả chưa cam kết. Hãy xác định bất biến, phân biệt kết quả duy nhất với tập kết quả hợp lệ, bổ sung quy tắc phân xử khi nghiệp vụ cần và kiểm thử đúng theo ngữ nghĩa của hợp đồng.
