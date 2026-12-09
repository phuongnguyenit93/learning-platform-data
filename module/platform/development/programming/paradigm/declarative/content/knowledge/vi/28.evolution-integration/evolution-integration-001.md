# Đặt ranh giới giữa phần mô tả khai báo và phần xử lý mệnh lệnh

## Mục tiêu bài học

Trong một hệ thống thực tế, lập trình khai báo và lập trình mệnh lệnh thường cùng tồn tại. Phần khai báo mô tả kết quả, quy tắc, ràng buộc hoặc trạng thái cần đạt; phần mệnh lệnh điều phối những thao tác cụ thể để hệ thống đạt được mục tiêu đó. Bài học này giúp bạn xác định ranh giới giữa hai phần, tổ chức việc tích hợp và kiểm soát các tác dụng phụ khi engine thực thi mô tả khai báo.

Sau bài học, bạn có thể:

- Phân biệt ý định khai báo với trình tự thao tác mệnh lệnh trong cùng một luồng xử lý.
- Xác định phần nào nên thuộc về SQL, Java Stream, bộ luật, bộ giải ràng buộc, DSL hoặc cấu hình desired state.
- Thiết kế lớp điều phối và adapter để thực thi mô tả khai báo mà không làm rò rỉ tác dụng phụ vào biểu thức hoặc quy tắc.
- Đặt rõ trách nhiệm về giao dịch, thứ tự, retry, idempotency và xử lý lỗi.
- Kiểm thử riêng đặc tả, engine và các thao tác có tác dụng phụ; đánh giá tính đúng đắn trước khi tối ưu.

## 1. Vì sao cần một ranh giới rõ ràng?

Một chương trình khai báo tập trung vào **điều cần đúng**. Ví dụ, câu SQL mô tả tập bản ghi cần truy vấn; một quy tắc logic mô tả khi nào một kết luận được suy ra; một manifest mô tả trạng thái mong muốn của dịch vụ. Engine chịu trách nhiệm diễn giải mô tả và chọn cách thực thi phù hợp với ngữ nghĩa của nó.

Một chương trình mệnh lệnh tập trung vào **các bước cần thực hiện**. Nó có thể mở kết nối, gọi API, ghi dữ liệu, bắt lỗi, chờ một điều kiện, retry hoặc phối hợp nhiều dịch vụ theo thứ tự xác định.

Hai cách tiếp cận giải quyết hai loại vấn đề khác nhau. Mô tả khai báo giúp tách chính sách và ý định khỏi chi tiết thực thi. Điều phối mệnh lệnh giúp thể hiện rõ những bước có thứ tự, phụ thuộc thời gian hoặc tác động ra bên ngoài. Nếu trộn lẫn chúng, hệ thống dễ gặp các vấn đề sau:

- Quy tắc nghiệp vụ bị rải trong callback, vòng lặp và nhánh điều khiển, khiến khó xem xét hoặc thay đổi chính sách.
- Một biểu thức tưởng như chỉ biến đổi dữ liệu lại gọi mạng hoặc ghi cơ sở dữ liệu, làm kết quả phụ thuộc vào thứ tự và số lần engine gọi biểu thức.
- Logic điều phối bị nhúng trong DSL hoặc cấu hình, khiến đặc tả khó kiểm tra và khó tái sử dụng.
- Không rõ ai sở hữu retry, transaction, thứ tự thực thi và phục hồi khi một thao tác thất bại.

Ranh giới tốt không có nghĩa mọi thứ phải được viết theo một phong cách duy nhất. Nó làm rõ nơi mô tả ý định kết thúc và nơi hệ thống bắt đầu thực hiện các hiệu ứng cụ thể.

## 2. Nhận diện phần khai báo và phần mệnh lệnh

| Thành phần | Thường thuộc phần khai báo | Thường thuộc phần mệnh lệnh |
|---|---|---|
| Truy vấn dữ liệu | Điều kiện lọc, phép chiếu, phép nối, nhóm và thứ tự kết quả trong SQL | Mở kết nối, quản lý vòng đời statement, ánh xạ lỗi driver và quyết định thời điểm chạy truy vấn |
| Xử lý collection | Pipeline lọc, ánh xạ và gom nhóm trong Java Stream | Điều phối I/O, ghi kết quả, gửi thông điệp và xử lý từng lần thử |
| Logic và ràng buộc | Sự kiện, luật suy diễn, miền giá trị và điều kiện hợp lệ | Nạp dữ liệu, gọi solver, áp dụng nghiệm và xử lý trường hợp không có nghiệm |
| DSL | Cú pháp mô tả chính sách hoặc workflow ở mức miền nghiệp vụ | Đọc đầu vào, kiểm tra quyền, gọi engine, ánh xạ kết quả và quản lý lỗi tích hợp |
| Desired state | Trạng thái mục tiêu, phiên bản, số replica hoặc cấu hình mong muốn | Quan sát trạng thái thực, tạo hành động điều chỉnh và theo dõi kết quả |

Đây là cách phân loại theo trách nhiệm, không phải ranh giới tuyệt đối của từng công nghệ. Java Stream có thể chứa callback có tác dụng phụ, nhưng điều đó không làm tác dụng phụ trở thành một phần an toàn của mô hình khai báo. Một DSL cũng có thể mô tả thứ tự workflow; khi đó cần xác định rõ engine nào sở hữu ngữ nghĩa thứ tự và ai thực hiện các hiệu ứng.

Một câu hỏi hữu ích khi xem xét một đoạn mã là: **nếu engine đánh giá lại, đổi thứ tự hoặc chạy song song phần này khi ngữ nghĩa cho phép, kết quả quan sát được có còn đúng không?** Nếu câu trả lời phụ thuộc vào việc callback được gọi đúng một lần, đúng thứ tự hoặc trên đúng thread, đoạn mã có thể đang chứa tác dụng phụ không phù hợp với phần khai báo.

## 3. Các nguyên tắc đặt ranh giới

### 3.1. Giữ ý định và chính sách ở dạng có thể kiểm tra

Đưa các điều kiện nghiệp vụ ổn định vào truy vấn, luật, constraint, schema hoặc DSL phù hợp. Ví dụ, điều kiện một đơn hàng đủ tiêu chuẩn giảm giá nên được biểu diễn thành một quy tắc có tên và có thể kiểm thử, thay vì lặp lại các nhánh `if` ở nhiều adapter.

Không phải mọi quy tắc đều cần một DSL riêng. Một hàm thuần có tên rõ ràng đôi khi là biểu diễn đơn giản và dễ bảo trì nhất. Chỉ đưa quy tắc vào engine chuyên dụng khi hệ thống thực sự cần khả năng như suy diễn, giải ràng buộc, tối ưu truy vấn hoặc cấu hình do bên ngoài quản lý.

### 3.2. Để engine sở hữu cách thực thi

Khi dùng SQL, mô tả quan hệ và điều kiện; để bộ tối ưu của cơ sở dữ liệu lựa chọn kế hoạch truy vấn. Khi dùng bộ giải constraint, cung cấp biến, miền và ràng buộc; để solver tìm nghiệm theo thuật toán của nó. Khi dùng bộ điều khiển desired state, cung cấp trạng thái mục tiêu; để vòng lặp reconcile so sánh và điều chỉnh trạng thái thực.

Không dựa vào một kế hoạch vật lý cụ thể nếu hợp đồng của engine không cam kết điều đó. Chẳng hạn, thứ tự các hàng SQL không được bảo đảm nếu truy vấn không có `ORDER BY`; thứ tự gọi callback trong pipeline song song cũng không nên được dùng làm cơ chế điều phối nghiệp vụ.

### 3.3. Giữ biểu thức và quy tắc không có tác dụng phụ

Ưu tiên hàm thuần: cùng đầu vào cho cùng đầu ra, không ghi trạng thái bên ngoài và không gọi dịch vụ khác. Tính thuần giúp engine có thể đánh giá, cache, tối ưu hoặc song song hóa trong phạm vi ngữ nghĩa cho phép.

Đưa thao tác đọc/ghi, gọi mạng, phát sự kiện và cập nhật trạng thái vào lớp điều phối hoặc adapter. Nếu một engine yêu cầu callback, callback đó nên chuyển đổi dữ liệu hoặc trả về quyết định; tránh biến callback thành nơi thực hiện công việc bên ngoài.

### 3.4. Làm rõ hợp đồng ở hai phía

Đầu vào của phần khai báo cần có kiểu, đơn vị, miền giá trị và quy tắc mặc định rõ ràng. Đầu ra cần xác định cách biểu diễn kết quả hợp lệ, không có kết quả và lỗi đánh giá. Lớp mệnh lệnh chịu trách nhiệm chuyển đổi dữ liệu từ hệ thống bên ngoài sang mô hình miền và ngược lại.

### 3.5. Đặt tác dụng phụ sau quyết định

Một luồng thường dễ hiểu hơn khi chia thành ba pha:

1. **Chuẩn bị:** nạp dữ liệu cần thiết và kiểm tra đầu vào.
2. **Đánh giá:** chạy truy vấn, pipeline, luật hoặc solver để tạo kết quả hay quyết định.
3. **Áp dụng:** ghi dữ liệu, phát thông điệp hoặc gọi dịch vụ theo một chính sách thực thi rõ ràng.

Trong một số hệ thống, các pha có thể xen kẽ vì giới hạn bộ nhớ, streaming hoặc yêu cầu độ trễ. Khi đó cần ghi rõ điểm phát sinh tác dụng phụ và ngữ nghĩa khi dừng giữa chừng.

## 4. Ví dụ: SQL mô tả tập dữ liệu, ứng dụng điều phối việc truy cập

Giả sử một dịch vụ cần lấy các đơn hàng đã thanh toán của một khách hàng. SQL mô tả kết quả mong muốn:

```sql
SELECT id, customer_id, total_amount, created_at
FROM orders
WHERE customer_id = ?
  AND status = 'PAID'
ORDER BY created_at DESC;
```

Truy vấn nói rõ cột cần lấy, điều kiện và thứ tự kết quả. Nó không buộc ứng dụng phải chỉ định cơ sở dữ liệu dùng index nào, đọc bảng theo cách nào hoặc kết hợp các toán tử vật lý ra sao. Bộ tối ưu truy vấn có thể chọn kế hoạch dựa trên thống kê và index hiện có.

Phần mệnh lệnh bao quanh truy vấn quản lý tham số và tài nguyên:

```java
String sql = """
    SELECT id, customer_id, total_amount, created_at
    FROM orders
    WHERE customer_id = ?
      AND status = 'PAID'
    ORDER BY created_at DESC
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setObject(1, customerId);

    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            // Ánh xạ từng hàng sang đối tượng kết quả của ứng dụng.
        }
    }
}
```

Đoạn Java quyết định khi nào lấy kết nối, truyền tham số và đóng tài nguyên. Dùng `PreparedStatement` giúp truyền dữ liệu như tham số, tránh ghép trực tiếp giá trị đầu vào vào chuỗi SQL. Với thao tác ghi hoặc một nhóm thao tác cần tính nguyên tử, lớp dịch vụ còn phải xác định ranh giới transaction và cách xử lý lỗi.

Không nên chuyển một truy vấn thành nhiều lần đọc đơn lẻ trong vòng lặp nếu có thể biểu diễn cùng nhu cầu bằng một truy vấn quan hệ. Làm như vậy có thể tạo ra lỗi N+1 và khiến chi phí truy cập dữ liệu tăng theo số bản ghi.

## 5. Ví dụ: Java Stream biến đổi dữ liệu, vòng điều phối thực hiện tác dụng phụ

Java Stream cho phép mô tả pipeline xử lý collection. Ví dụ sau lọc hóa đơn quá hạn và tạo phiên bản đã tính phí phạt:

```java
List<Invoice> chargeCandidates = invoices.stream()
    .filter(Invoice::isOverdue)
    .map(invoice -> invoice.withPenalty(calculatePenalty(invoice)))
    .toList(); // toList() có từ Java 16
```

Ví dụ giả định `isOverdue`, `calculatePenalty` và `withPenalty` không sửa trạng thái bên ngoài; `withPenalty` tạo ra một giá trị mới. Pipeline mô tả cách biến đổi dữ liệu. Engine Stream quyết định cách duyệt phần tử theo chế độ tuần tự hoặc song song đã chọn.

Việc ghi dữ liệu nên nằm trong phần điều phối có thể nhìn thấy:

```java
for (Invoice invoice : chargeCandidates) {
    invoiceRepository.save(invoice);
    outboxRepository.save(OutboxMessage.chargeRequested(invoice));
}
```

Trong ứng dụng dùng transactional outbox, hai thao tác lưu cần nằm trong cùng transaction cơ sở dữ liệu. Một tiến trình phát outbox riêng sẽ gửi yêu cầu thanh toán ra ngoài sau khi transaction commit. Cách tổ chức này tránh gọi cổng thanh toán trực tiếp bên trong pipeline và giúp xử lý trường hợp tiến trình dừng sau khi ghi dữ liệu nhưng trước khi gửi thông điệp.

Khi gửi yêu cầu thanh toán, adapter cần dùng mã định danh ổn định làm idempotency key nếu nhà cung cấp hỗ trợ. Nếu một lần gửi bị timeout, ứng dụng có thể không biết nhà cung cấp đã xử lý yêu cầu hay chưa; gửi lại cùng khóa giúp hạn chế việc thu tiền hai lần. Retry, backoff, giới hạn số lần thử và trạng thái cuối cùng phải thuộc về chính sách điều phối được thiết kế rõ ràng.

## 6. Ví dụ: luật, ràng buộc, DSL và desired state

### 6.1. Logic và constraint

Một luật logic mô tả quan hệ giữa các sự kiện. Ví dụ giả lập dưới đây dùng ký hiệu kiểu Datalog; cú pháp chính xác phụ thuộc engine:

```text
eligible_for_review(Order) :-
    order_is_paid(Order),
    order_total(Order, Amount),
    Amount >= review_threshold.
```

Luật xác định khi nào đơn hàng đủ điều kiện xem xét. Engine logic chịu trách nhiệm suy diễn kết luận từ tập sự kiện và luật. Phần ứng dụng nạp dữ liệu, gọi engine và quyết định sẽ làm gì với danh sách kết luận. Không nên để luật tự gửi email hoặc cập nhật hệ thống bên ngoài.

Constraint thường mô tả điều kiện mà một nghiệm phải thỏa mãn. Ví dụ, lịch phân công có thể yêu cầu:

```text
start_time + duration <= deadline
assigned(Worker, Task) -> has_required_skill(Worker, Task)
```

Solver tìm một phương án thỏa các ràng buộc hoặc báo không tìm được nghiệm trong giới hạn đã đặt. Lớp điều phối cần xác định cách phản ứng khi không có nghiệm, khi vượt thời gian hoặc khi có nhiều nghiệm tương đương; không nên giả định solver luôn trả về đúng một phương án.

### 6.2. DSL

DSL có thể cho chuyên gia nghiệp vụ khai báo chính sách bằng ngôn ngữ gần với miền vấn đề. Một DSL tốt có ngữ pháp, kiểu dữ liệu, quy tắc kiểm tra và ngữ nghĩa thực thi được xác định. Kiến trúc thường gồm các bước: phân tích cú pháp, kiểm tra ngữ nghĩa, tạo mô hình trung gian, rồi chuyển mô hình đó cho engine.

Phần tích hợp mệnh lệnh chịu trách nhiệm đọc tài liệu DSL, xác thực người gửi, kiểm tra phiên bản, gọi engine và chuyển lỗi về dạng mà người dùng có thể xử lý. Không nên cho phép một biểu thức DSL tùy ý gọi trực tiếp mọi API của ứng dụng; điều đó làm mất khả năng kiểm soát quyền và tác dụng phụ.

### 6.3. Cấu hình desired state

Ví dụ một cấu hình mô tả trạng thái mục tiêu:

```yaml
workload:
  image: registry.example.com/billing:2.4.0
  replicas: 3
```

Tài liệu khai báo rằng workload cần chạy image đã chỉ định với ba replica. Bộ điều khiển reconcile quan sát trạng thái thực, so sánh với trạng thái mục tiêu rồi thực hiện các thay đổi cần thiết. Vì vòng lặp có thể chạy nhiều lần, thao tác điều chỉnh nên idempotent: chạy lại khi trạng thái đã đạt mục tiêu không tạo thêm tác dụng phụ ngoài dự kiến.

Người viết cấu hình không cần mô tả tuần tự từng lệnh tạo replica, nhưng vẫn cần biết engine có hỗ trợ trường cấu hình đó hay không, phiên bản nào được chấp nhận và trạng thái lỗi được báo ở đâu.

## 7. Đặt ranh giới trong kiến trúc tích hợp

Một cấu trúc thường hữu ích là giữ mô tả khai báo ở gần miền nghiệp vụ, đặt engine sau một cổng rõ ràng và cô lập hệ thống bên ngoài trong adapter:

```mermaid
flowchart TD
    A[Ứng dụng hoặc API] --> B[Điều phối mệnh lệnh]
    B --> C[Đặc tả khai báo]
    C --> D[Engine đánh giá]
    D --> E[Kết quả hoặc quyết định]
    E --> B
    B --> F[Cổng tích hợp]
    F --> G[Adapter cơ sở dữ liệu, API hoặc message broker]
    G --> H[Hệ thống bên ngoài]
```

Điều phối viên biết khi nào đánh giá đặc tả và khi nào áp dụng kết quả. Engine biết ngữ nghĩa của đặc tả nhưng không cần biết chi tiết xác thực HTTP, thông tin đăng nhập hoặc cách gửi email. Adapter biết cách giao tiếp với hệ thống bên ngoài nhưng không tự quyết định chính sách nghiệp vụ.

Trong kiến trúc ports and adapters, cổng (port) là hợp đồng mà phần lõi sử dụng; adapter triển khai hợp đồng đó cho một công nghệ cụ thể. Cách tổ chức này giúp thay cơ sở dữ liệu, nhà cung cấp API hoặc engine mà không phải viết lại toàn bộ quy tắc miền.

Khi tích hợp DSL hoặc định dạng cấu hình của hệ thống khác, có thể cần một lớp chống ăn mòn (anti-corruption layer). Lớp này chuyển khái niệm, kiểu và lỗi từ mô hình bên ngoài sang mô hình nội bộ. Nó ngăn thuật ngữ và giả định của hệ thống ngoài lan rộng vào lõi miền.

## 8. Những quyết định phải thuộc về phần điều phối

Mô tả khai báo không tự giải quyết mọi vấn đề vận hành. Trước khi triển khai, cần chỉ rõ nơi sở hữu các quyết định sau:

| Vấn đề | Câu hỏi cần trả lời |
|---|---|
| Thứ tự | Những bước nào bắt buộc tuần tự? Những bước nào được phép chạy song song? |
| Giao dịch | Những thay đổi nào phải commit hoặc rollback cùng nhau? Ranh giới transaction nằm ở đâu? |
| Retry | Lỗi nào có thể thử lại? Có backoff, giới hạn lần thử và thời hạn hay không? |
| Idempotency | Nếu một yêu cầu được gửi nhiều lần, làm sao tránh tạo hiệu ứng lặp? |
| Timeout và hủy | Khi engine hoặc dịch vụ ngoài chạy quá lâu, ai đặt timeout và dừng công việc? |
| Lỗi một phần | Nếu một số thao tác đã thành công, hệ thống tiếp tục, bù trừ hay đưa công việc vào hàng chờ xử lý? |
| Quan sát | Làm sao liên kết đặc tả, lần đánh giá, quyết định và thao tác bên ngoài trong log hoặc trace? |
| Quyền hạn | Ai được phép cung cấp đặc tả và đặc tả được phép tác động lên tài nguyên nào? |

Không có một lựa chọn đúng cho mọi hệ thống. Ví dụ, retry phù hợp với một truy vấn đọc có thể không an toàn với thao tác tạo thanh toán nếu không có idempotency key. Một transaction cơ sở dữ liệu cũng không thể tự bảo đảm tính nguyên tử với một lời gọi HTTP đến dịch vụ khác.

Nếu workflow cần nhiều bước kéo dài qua nhiều dịch vụ, hãy cân nhắc mô hình saga hoặc một bộ điều phối workflow. Mô tả các bước và điều kiện chuyển trạng thái có thể mang tính khai báo, nhưng các hành động, timeout, retry và thao tác bù trừ vẫn cần hợp đồng thực thi cụ thể.

## 9. Các lỗi thiết kế thường gặp

**Đưa tác dụng phụ vào callback khai báo.** Một callback của Stream hoặc rule engine gửi email, ghi log nghiệp vụ hoặc cập nhật cơ sở dữ liệu. Engine có thể đánh giá callback nhiều lần hoặc song song, dẫn đến kết quả khó dự đoán. Hãy để callback trả về giá trị và chuyển quyết định sang lớp điều phối.

**Để adapter quyết định chính sách.** Một adapter thanh toán tự áp dụng điều kiện miễn phí vận chuyển hoặc tự chọn mức phạt. Khi có adapter thứ hai, chính sách bị sao chép và dễ lệch nhau. Đưa chính sách vào mô hình miền hoặc đặc tả có thể kiểm thử; adapter chỉ chuyển đổi và thực thi yêu cầu.

**Để DSL trở thành ngôn ngữ lập trình không giới hạn.** Nếu đặc tả có thể gọi tùy ý filesystem, mạng hoặc mã ứng dụng, quyền hạn và tác dụng phụ rất khó kiểm soát. Hãy cung cấp tập thao tác được phép, kiểu dữ liệu rõ ràng, kiểm tra tĩnh và giới hạn tài nguyên.

**Giả định engine bảo đảm thứ tự hoặc chỉ đánh giá một lần.** Nhiều engine tối ưu cách thực thi và không cam kết những chi tiết đó. Chỉ dựa vào bảo đảm được ghi trong hợp đồng của engine; nếu thứ tự là yêu cầu nghiệp vụ, biểu diễn nó bằng cấu trúc hoặc điều phối có ngữ nghĩa rõ ràng.

**Khai báo quá mức.** Một đoạn xử lý tuần tự ngắn, có nhiều bước phụ thuộc lẫn nhau có thể dễ hiểu hơn khi viết mệnh lệnh. Đừng tạo DSL hoặc engine riêng nếu chi phí học, vận hành và debug lớn hơn lợi ích thu được.

## 10. Kiểm thử ranh giới và đánh giá engine

Nên kiểm thử từng trách nhiệm riêng, sau đó kiểm thử đường tích hợp đầy đủ:

1. **Kiểm thử đặc tả:** xác nhận truy vấn, luật, constraint, DSL hoặc cấu hình cho kết quả đúng với các trường hợp biên. Với luật, kiểm tra cả trường hợp đủ và không đủ điều kiện; với constraint, kiểm tra nghiệm hợp lệ và tình huống vô nghiệm.
2. **Kiểm thử hàm biến đổi:** kiểm tra hàm thuần với đầu vào đại diện, giá trị rỗng, dữ liệu biên và dữ liệu không hợp lệ. Kết quả không nên phụ thuộc vào trạng thái toàn cục hoặc thứ tự gọi trước đó.
3. **Kiểm thử hợp đồng engine:** xác nhận engine đang dùng hỗ trợ cú pháp, kiểu, phiên bản và ngữ nghĩa mà ứng dụng kỳ vọng. Kiểm tra hành vi khi timeout, lỗi phân tích hoặc không có kết quả.
4. **Kiểm thử adapter:** kiểm tra ánh xạ dữ liệu, tham số truy vấn, lỗi kết nối, timeout và đóng tài nguyên. Với thao tác ghi, kiểm tra transaction và tính idempotent ở mức hợp đồng phù hợp.
5. **Kiểm thử tích hợp và phục hồi:** mô phỏng lỗi sau khi một phần công việc đã hoàn thành, tiến trình dừng giữa chừng và thông điệp được gửi lại. Xác nhận trạng thái cuối cùng không tạo hiệu ứng trùng lặp.

Khi đánh giá hiệu năng, đo cả thời gian đánh giá của engine và chi phí I/O do lớp điều phối tạo ra. Với SQL, xem kế hoạch truy vấn và số lần truy cập dữ liệu. Với Stream, xem lượng dữ liệu trung gian, khả năng song song và chi phí gom kết quả. Với solver, đo thời gian tìm nghiệm và hành vi khi vượt giới hạn. Với reconcile, theo dõi số vòng lặp và số lần cập nhật thực tế.

Chỉ tối ưu sau khi xác nhận ngữ nghĩa đúng. Ví dụ, song song hóa một pipeline có callback ghi dữ liệu có thể tăng tốc trong một phép đo đơn lẻ nhưng làm phát sinh race condition hoặc ghi trùng. Tối ưu hợp lệ phải giữ nguyên kết quả quan sát được theo hợp đồng của hệ thống.

## 11. Quy trình tiến hóa từ mã mệnh lệnh sang ranh giới rõ ràng

Khi một phần mềm hiện có đang trộn quy tắc và thao tác, có thể tách dần theo các bước:

1. **Theo dấu một luồng nghiệp vụ:** ghi lại đầu vào, quyết định, dữ liệu đầu ra và mọi tác dụng phụ. Xác định nơi có truy vấn, quy tắc, điều kiện và lời gọi hệ thống ngoài.
2. **Đặt tên cho chính sách:** rút điều kiện nghiệp vụ thành hàm thuần, truy vấn có tên hoặc quy tắc có thể kiểm thử. Chưa cần xây DSL mới.
3. **Xác định hợp đồng:** quy định kiểu đầu vào/đầu ra, lỗi, phiên bản và các giới hạn mà engine phải tuân theo.
4. **Tách adapter:** gom thao tác cơ sở dữ liệu, HTTP, message broker hoặc filesystem sau các cổng tích hợp. Giữ điều phối ở một nơi có thể đọc được.
5. **Đặt lại ranh giới giao dịch và phục hồi:** xác định commit, rollback, retry, idempotency và cách xử lý lỗi một phần.
6. **So sánh hành vi trước và sau:** dùng cùng bộ dữ liệu kiểm thử hoặc chạy chế độ shadow nếu phù hợp. Đối chiếu quyết định và tác dụng phụ dự kiến trước khi chuyển luồng chính.
7. **Đo và tinh chỉnh:** kiểm tra hiệu năng, khả năng quan sát và chi phí vận hành. Chỉ thêm engine chuyên dụng khi lợi ích của nó đã được chứng minh.

Trong quá trình chuyển đổi, cần giữ khả năng truy vết từ một quyết định về đúng phiên bản đặc tả đã tạo ra quyết định đó. Điều này đặc biệt quan trọng khi DSL, luật hoặc cấu hình được thay đổi độc lập với mã ứng dụng.

## 12. Checklist rà soát thiết kế

Trước khi đưa một phần khai báo vào production, hãy tự kiểm tra:

- [ ] Đặc tả mô tả một ý định, quy tắc hoặc trạng thái mục tiêu có tên và có ý nghĩa rõ ràng.
- [ ] Đầu vào, đầu ra, kiểu dữ liệu, đơn vị và giá trị mặc định được xác định.
- [ ] Callback và biểu thức không dựa vào tác dụng phụ, thứ tự gọi hoặc số lần đánh giá ngoài hợp đồng.
- [ ] Engine và phiên bản engine được xác định; giới hạn và ngữ nghĩa lỗi đã được hiểu.
- [ ] Phần điều phối sở hữu rõ transaction, thứ tự, timeout, retry và hủy.
- [ ] Thao tác có thể được gửi lại có cơ chế idempotency hoặc cơ chế phát hiện trùng phù hợp.
- [ ] Adapter cô lập chi tiết của hệ thống ngoài và không tự quyết định chính sách nghiệp vụ.
- [ ] Có kiểm thử đặc tả, kiểm thử adapter và kiểm thử phục hồi khi xảy ra lỗi một phần.
- [ ] Có log hoặc trace liên kết phiên bản đặc tả với lần đánh giá và các thao tác được thực hiện.

## 13. Bài tập vận dụng

Một dịch vụ xử lý yêu cầu hoàn tiền đang dùng vòng lặp Java để đọc từng đơn hàng, kiểm tra điều kiện, truy vấn lịch sử thanh toán và gọi API hoàn tiền ngay trong vòng lặp.

Hãy đề xuất cách chia trách nhiệm:

1. Điều kiện nào nên trở thành truy vấn hoặc quy tắc khai báo?
2. Dữ liệu nào cần được nạp trước khi đánh giá? Có thể tránh truy vấn N+1 như thế nào?
3. Phần nào thuộc điều phối mệnh lệnh và adapter thanh toán?
4. Cần dùng idempotency key, transaction hoặc outbox ở đâu để xử lý timeout và gửi lại?
5. Bạn sẽ kiểm thử thế nào để chứng minh việc tách ranh giới không làm thay đổi quyết định hoàn tiền?

Một thiết kế tốt cần giải thích được cả kết quả nghiệp vụ lẫn cách hệ thống xử lý khi một bước thất bại. Mục tiêu của việc đặt ranh giới là làm cho ý định dễ xem xét, engine dễ thay thế trong phạm vi hợp đồng và tác dụng phụ dễ kiểm soát khi hệ thống tiến hóa.
