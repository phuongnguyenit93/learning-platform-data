# Thứ tự là một phần hợp đồng hay chi tiết triển khai?

Khi một chương trình trả về nhiều kết quả hoặc thực hiện nhiều thao tác, ta thường nhìn thấy chúng xuất hiện theo một thứ tự nào đó. Nhưng thứ tự quan sát được trong một lần chạy chưa chắc là điều chương trình cam kết. Có khi thứ tự là yêu cầu nghiệp vụ: đơn mới nhất phải đứng trước, công việc A phải hoàn tất trước công việc B. Có khi đó chỉ là hệ quả của cách engine quét dữ liệu, cách luồng xử lý được lập lịch hoặc cấu trúc của một collection.

Trong lập trình khai báo, phân biệt hai trường hợp này đặc biệt quan trọng. Người viết mô tả kết quả, quan hệ hoặc trạng thái mong muốn; engine có thể tự chọn kế hoạch thực thi. Nếu thứ tự ảnh hưởng đến điều người dùng nhìn thấy hoặc hành vi của hệ thống, nó phải được đưa vào đặc tả. Nếu thứ tự không ảnh hưởng đến ngữ nghĩa, để engine tự do sắp xếp thường giúp tối ưu và mở rộng khả năng thực thi.

## 1. Trước hết, cần nói rõ ta đang hỏi về thứ tự nào

Từ “thứ tự” thường được dùng cho nhiều khái niệm khác nhau:

| Loại thứ tự | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Thứ tự kết quả | Các phần tử được trả về hoặc hiển thị theo thứ tự nào? | Đơn mới nhất đứng đầu danh sách |
| Thứ tự thực thi | Engine chạy các phép toán hoặc tác vụ theo trình tự nào? | Lọc trước hay sắp xếp trước trong kế hoạch truy vấn |
| Thứ tự tác dụng phụ | Các thay đổi bên ngoài xảy ra theo trình tự nào? | Ghi hồ sơ trước khi gửi thông báo |
| Thứ tự ưu tiên | Khi có nhiều lựa chọn hợp lệ, lựa chọn nào được ưu tiên? | Chọn phương án có chi phí thấp nhất |

Bốn loại này có liên quan nhưng không đồng nhất. Một truy vấn có thể trả về kết quả theo thứ tự đã quy định dù database thực hiện các bước nội bộ theo một kế hoạch khác. Một pipeline có thể giữ thứ tự phần tử đầu ra trong khi các hàm xử lý từng phần tử được gọi song song. Một bộ giải ràng buộc có thể tìm thấy một nghiệm trước các nghiệm khác, nhưng điều đó không có nghĩa nghiệm đầu tiên là nghiệm tốt nhất.

Vì vậy, khi đọc một đặc tả, hãy hỏi cụ thể: thứ tự của dữ liệu trả về, thứ tự của thao tác, hay thứ tự ưu tiên giữa các lựa chọn? Tránh dùng một câu chung như “xử lý theo thứ tự” nếu chưa xác định loại thứ tự và phạm vi áp dụng.

## 2. Hợp đồng kết quả: tập hợp, đa tập hay chuỗi?

Một yêu cầu chỉ nói “trả về các đơn đã thanh toán” thường xác định thành viên của kết quả, nhưng không xác định thứ tự. Nếu kết quả là một tập hợp, hai kết quả có cùng thành viên được xem là tương đương dù cách liệt kê khác nhau. Nếu dữ liệu cho phép phần tử trùng, ta cần phân biệt đa tập (multiset), nơi số lần xuất hiện có ý nghĩa, với tập hợp thông thường. Nếu kết quả là một chuỗi (sequence), cả thành viên lẫn vị trí của từng phần tử đều thuộc hợp đồng.

Ví dụ, ba kết quả sau có cùng các mã đơn nhưng thứ tự khác nhau:

```text
[A12, B07, C31]
[C31, A12, B07]
[B07, C31, A12]
```

Nếu màn hình chỉ cần hiển thị mọi đơn đủ điều kiện và người dùng có thể tự sắp xếp, ba chuỗi có thể tương đương về nghiệp vụ. Nếu màn hình cam kết “đơn mới nhất trước”, chúng không còn tương đương.

Một đặc tả tốt nên ghi rõ một trong các dạng sau:

- **Không yêu cầu thứ tự:** mọi phần tử hợp lệ đều được trả về; vị trí không có ý nghĩa.
- **Có thứ tự một phần:** chỉ một số quan hệ trước/sau được yêu cầu, ví dụ công việc B chỉ bắt đầu sau A, còn C có thể chạy độc lập.
- **Có thứ tự toàn phần:** mọi phần tử có vị trí xác định trong chuỗi; nếu khóa sắp xếp có thể trùng, cần thêm khóa phụ để kết quả tái lập.

Thứ tự toàn phần thường cần khóa phụ để phá hòa. Nếu chỉ sắp xếp theo ngày tạo, hai bản ghi cùng ngày có thể đổi vị trí giữa các lần chạy. Nếu cần kết quả ổn định, bổ sung một khóa duy nhất như mã bản ghi.

## 3. SQL: quan hệ không có thứ tự mặc định

Trong mô hình quan hệ, một quan hệ không mang thứ tự dòng mặc định. Câu truy vấn sau mô tả những đơn hàng cần lấy, nhưng không cam kết đơn nào xuất hiện trước:

```sql
SELECT order_id, total, created_at
FROM orders
WHERE status = 'PAID';
```

Database có thể đọc bảng theo thứ tự vật lý, dùng chỉ mục, chọn một kế hoạch song song hoặc thay đổi kế hoạch sau khi thống kê được cập nhật. Thứ tự dòng quan sát được ở một lần chạy không phải hợp đồng ổn định nếu truy vấn không có `ORDER BY`.

Nếu nghiệp vụ yêu cầu đơn mới nhất trước và chỉ lấy năm đơn, hãy nêu cả thứ tự lẫn giới hạn:

```sql
SELECT order_id, total, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
FETCH FIRST 5 ROWS ONLY;
```

`ORDER BY` xác định thứ tự kết quả. `order_id DESC` là khóa phụ để xử lý các đơn có cùng thời điểm tạo. Vì `order_id` được giả định là duy nhất, thứ tự đã xác định cho mọi dòng. Một số hệ quản trị dùng `LIMIT 5` thay cho `FETCH FIRST 5 ROWS ONLY`; cú pháp có thể khác nhưng ý nghĩa cần giữ nguyên.

Nếu chỉ viết `ORDER BY created_at DESC`, các dòng có cùng `created_at` vẫn hòa nhau. Database được tự do trả chúng theo bất kỳ thứ tự nào trong nhóm hòa. Điều đó có thể làm phân trang hoặc lựa chọn “năm đơn đầu tiên” thay đổi giữa các lần chạy. Khi lấy top-k, khóa phá hòa thường là một phần của hợp đồng, không phải chi tiết trang trí.

Có hai điểm dễ nhầm khác:

1. `ORDER BY` trong truy vấn con không tự động đảm bảo thứ tự của truy vấn bên ngoài. Nếu kết quả cuối cùng cần được sắp xếp, hãy đặt `ORDER BY` ở truy vấn ngoài cùng trả dữ liệu cho người gọi.
2. `ORDER BY` trong mệnh đề `OVER (...)` của hàm cửa sổ quy định thứ tự dùng để tính hàm như `ROW_NUMBER()` hoặc `RANK()`. Nó không tự cam kết thứ tự trình bày các dòng cuối cùng; truy vấn ngoài vẫn cần `ORDER BY` nếu người dùng cần thứ tự hiển thị.

Ví dụ, `ROW_NUMBER() OVER (ORDER BY created_at DESC, order_id DESC)` tạo số thứ tự theo quy tắc đã chọn. Nhưng nếu ứng dụng muốn nhận các dòng theo số thứ tự đó, truy vấn ngoài vẫn phải sắp xếp theo `row_number` hoặc các khóa tương ứng.

## 4. Java Stream: encounter order không đồng nghĩa với thứ tự thực thi

Java Stream phân biệt nguồn có thứ tự gặp (encounter order) với nguồn không có thứ tự được đảm bảo. Một `List` thường có encounter order theo vị trí phần tử. Một `HashSet` không cam kết thứ tự lặp ổn định. Pipeline có thể giữ, tạo hoặc bỏ yêu cầu về thứ tự tùy nguồn và phép toán được dùng.

Ví dụ, với danh sách đầu vào có thứ tự:

```java
List<Order> newestFirst = orders.stream()
    .filter(order -> order.status() == OrderStatus.PAID)
    .sorted(
        Comparator.comparing(Order::createdAt)
            .reversed()
            .thenComparing(Order::id, Comparator.reverseOrder())
    )
    .limit(5)
    .toList();
```

Ở đây, `sorted` đặt ra thứ tự nghiệp vụ; `limit(5)` chọn năm phần tử đầu theo thứ tự ấy. Khóa phụ `id` giúp kết quả xác định khi hai đơn có cùng thời điểm. Nếu bỏ `sorted`, pipeline chỉ có thể giữ encounter order của nguồn khi nguồn có thứ tự; nó không tự biến encounter order thành “mới nhất trước”.

Khi xử lý song song, thứ tự kết quả và thứ tự gọi hàm có thể khác nhau. Với một stream có encounter order, thao tác kết thúc như `toList()` giữ thứ tự phần tử theo hợp đồng của stream. Nhưng `forEach` không cam kết gọi hành động theo encounter order, đặc biệt với stream song song. Nếu hành động cần được gọi theo encounter order, `forEachOrdered` thể hiện yêu cầu đó:

```java
orders.parallelStream()
    .filter(Order::isEligible)
    .forEach(order -> audit(order));       // Thứ tự gọi audit không được đảm bảo

orders.parallelStream()
    .filter(Order::isEligible)
    .forEachOrdered(order -> audit(order)); // Gọi theo encounter order
```

Hai ví dụ này chỉ phù hợp nếu nguồn `orders` có encounter order xác định. `forEachOrdered` không thể tạo ra thứ tự nghiệp vụ khi nguồn vốn không có thứ tự. Ngoài ra, yêu cầu giữ thứ tự có thể làm giảm cơ hội xử lý song song; chỉ nên áp đặt nó khi hành vi thực sự cần.

Một số thao tác thể hiện rõ lựa chọn ngữ nghĩa:

- `findFirst()` chọn phần tử đầu theo encounter order nếu có.
- `findAny()` cho phép trả về phần tử bất kỳ và có thể thuận lợi hơn cho xử lý song song.
- `unordered()` thông báo rằng pipeline không cần duy trì ràng buộc encounter order từ thời điểm đó.
- `sorted(comparator)` thiết lập thứ tự theo comparator. Java bảo đảm phép sắp xếp ổn định với stream có encounter order; với stream không có thứ tự, không có bảo đảm ổn định giữa các phần tử mà comparator xem là bằng nhau.

Nếu kết quả phải tái lập giữa các lần chạy, hãy dùng comparator phân biệt được các phần tử cần phân biệt, thường bằng cách thêm khóa duy nhất. Đừng dựa vào thứ tự tình cờ của `HashSet`, thứ tự thread hoàn tất hoặc thứ tự một lần chạy thử.

## 5. Logic và constraint: nghiệm đầu tiên không nhất thiết là nghiệm tốt nhất

Trong lập trình logic, một truy vấn thường mô tả quan hệ hoặc điều kiện để tìm các nghiệm. Tập nghiệm là điều quan trọng; thứ tự liệt kê nghiệm có thể phụ thuộc chiến lược tìm kiếm của engine. Ví dụ, truy vấn “tìm các lịch làm việc không vi phạm ràng buộc” không tự nói lịch nào phải được trả về trước.

Constraint solver cũng có thể tìm một hoặc nhiều cấu hình thỏa các ràng buộc. Nếu mô hình chỉ yêu cầu mọi ràng buộc đều đúng, nhiều cấu hình có thể cùng hợp lệ. Thứ tự solver tìm thấy chúng thường là chi tiết của thuật toán tìm kiếm, heuristic, cấu hình hoặc mức độ song song.

Giả sử cần chọn tuyến giao hàng có tổng chi phí thấp nhất. Đặc tả tối ưu hóa có thể nói:

```text
Tìm tuyến hợp lệ sao cho tổng chi phí là nhỏ nhất.
```

Nếu có ba tuyến cùng chi phí thấp nhất, mô hình chưa quy định phải chọn tuyến nào trong ba tuyến đó. Nếu người dùng cần kết quả ổn định, hãy bổ sung quy tắc phá hòa, chẳng hạn ưu tiên thời gian giao ngắn hơn, rồi đến mã tuyến theo thứ tự từ điển. Có thể biểu diễn mục tiêu theo thứ tự từ điển (lexicographic): trước hết tối thiểu hóa chi phí, trong nhóm cùng chi phí thì tối thiểu hóa thời gian, cuối cùng chọn mã tuyến nhỏ nhất.

Không nên hiểu “nghiệm đầu tiên solver tìm được” là “nghiệm tối ưu” trừ khi tài liệu của công cụ và cách cấu hình mô hình bảo đảm điều đó. Nếu nghiệp vụ cần một nghiệm tối ưu, phải khai báo mục tiêu tối ưu và kiểm tra trạng thái solver xác nhận đã chứng minh tối ưu hay chỉ tìm được một nghiệm khả thi. Nếu nghiệp vụ không quan tâm nghiệm nào trong số các nghiệm hợp lệ, không cần áp đặt một thứ tự liệt kê giả tạo.

## 6. DSL và pipeline: thứ tự biểu thức có thể mang ngữ nghĩa

Một DSL có thể cho phép viết các phép toán gần với ngôn ngữ nghiệp vụ. Chẳng hạn:

```text
orders
  .where(status == PAID)
  .orderBy(createdAt DESC, id DESC)
  .take(5)
  .select(id, total)
```

Ở DSL giả định này, `orderBy` trước `take(5)` là một phần ngữ nghĩa: sắp xếp toàn bộ tập hợp lệ rồi mới chọn năm phần tử đầu. Nếu đổi thành `take(5)` trước `orderBy`, tập được chọn có thể khác. Thứ tự viết các phép toán do đó thuộc hợp đồng của pipeline.

Tuy nhiên, thứ tự biểu thức trong mã không phải lúc nào cũng là thứ tự engine phải thực thi. Nếu hai phép toán thuần túy có thể đổi chỗ mà vẫn giữ nguyên kết quả, optimizer có thể biến đổi kế hoạch. Ví dụ, điều kiện lọc độc lập với thứ tự có thể được đẩy xuống sớm hơn để giảm số dòng cần sắp xếp. Nhưng chuyển `take(5)` qua `orderBy` thường làm thay đổi kết quả và không được phép nếu không có chứng minh tương đương.

Đây là lý do cần phân biệt **thứ tự ngữ nghĩa** với **thứ tự vật lý**. Thứ tự ngữ nghĩa quy định kết quả phải như thế nào. Thứ tự vật lý là cách engine chọn để tạo kết quả đó. Optimizer được tự do thay đổi thứ tự vật lý trong giới hạn bảo toàn ngữ nghĩa.

Với biểu thức có tác dụng phụ, việc đổi thứ tự có thể làm thay đổi hành vi quan sát được. Một DSL hoặc API chỉ có thể tối ưu an toàn khi biết các phép toán là thuần túy, hoặc khi hợp đồng cho phép thay đổi thứ tự. Nếu một biểu thức vừa lọc dữ liệu vừa gửi yêu cầu mạng, không nên giả định engine có thể sắp xếp lại nó như một phép lọc thuần túy.

## 7. Desired state: thứ tự thao tác có thể là chi tiết của controller

Trong mô hình desired state, người dùng mô tả trạng thái đích; controller quan sát trạng thái thực tế rồi thực hiện các hành động để đưa hệ thống đến trạng thái mong muốn. Nếu cấu hình khai báo ba bản sao của một dịch vụ, hợp đồng có thể chỉ yêu cầu cuối cùng có ba bản sao khỏe mạnh. Controller được tự chọn tạo bản sao nào trước, phân bổ lên máy nào hoặc thực hiện các bước nội bộ theo cách nào, miễn là các bất biến và giới hạn đã khai báo được giữ.

Nhưng nếu có phụ thuộc, thứ tự hoặc quan hệ trước-sau phải được thể hiện. Ví dụ, một dịch vụ chỉ được nhận lưu lượng sau khi kiểm tra sức khỏe thành công; một migration phải hoàn tất trước khi phiên bản ứng dụng mới sử dụng schema. Chỉ liệt kê hai tài nguyên trong một file cấu hình không nhất thiết tạo ra quan hệ phụ thuộc giữa chúng. Cần dùng cơ chế dependency, readiness, phase hoặc điều kiện tương ứng mà nền tảng hỗ trợ.

Không phải mọi yêu cầu đều cần một thứ tự toàn phần. Nếu hai tác vụ độc lập, chỉ định rằng cả hai phải hoàn tất trước bước C là đủ. Mô hình quan hệ phụ thuộc này cho phép controller thực hiện A và B song song, trong khi vẫn bảo đảm cả hai hoàn tất trước C. Đây thường là cách đặc tả đúng hơn việc ép mọi thao tác vào một danh sách tuần tự.

## 8. Thứ tự tác dụng phụ: khi nào cần tuần tự hóa?

Các thao tác độc lập và thuần túy thường có thể thực hiện theo bất kỳ thứ tự nào. Ngược lại, nếu hành động tạo ra tác dụng phụ có thể quan sát được, thứ tự có thể trở thành yêu cầu nghiệp vụ.

Ví dụ, quy trình đăng ký tài khoản có thể yêu cầu:

1. Lưu tài khoản.
2. Phát sự kiện `AccountCreated` sau khi giao dịch lưu thành công.
3. Gửi email dựa trên sự kiện đó.

Nếu gửi email trước khi giao dịch lưu thành công, người dùng có thể nhận thông báo về một tài khoản chưa tồn tại. Nếu các bước được chạy song song mà không có ràng buộc, lỗi tương tự có thể xảy ra. Đặc tả cần nêu quan hệ phụ thuộc hoặc ranh giới giao dịch phù hợp.

Trong khi đó, hai email thông báo độc lập cho hai người nhận có thể không cần thứ tự. Tuần tự hóa chúng chỉ làm tăng thời gian xử lý mà không đem lại giá trị nghiệp vụ. Hãy mô tả chính xác các phụ thuộc cần thiết thay vì mặc định mọi thao tác phải chạy lần lượt.

Với Java Stream, tránh đặt tác dụng phụ phụ thuộc thứ tự vào `map`, `filter` hoặc `forEach` trên pipeline song song nếu hợp đồng không bảo đảm thứ tự gọi. Với SQL, thứ tự dòng trả về không đồng nghĩa với thứ tự các thao tác ghi hoặc thứ tự trigger được kích hoạt. Với controller desired state, thứ tự các lần reconcile không nên được dùng làm cơ chế đồng bộ ngầm. Hãy dùng transaction, dependency, workflow hoặc cơ chế đồng bộ mà hệ thống cung cấp.

## 9. Engine có thể tối ưu đến đâu?

Engine khai báo được phép chọn kế hoạch khác nhau khi kết quả quan sát được vẫn thỏa hợp đồng. Một optimizer truy vấn có thể đổi thứ tự join, đẩy điều kiện lọc xuống gần nguồn dữ liệu hoặc chọn chỉ mục khác. Một runtime có thể chia dữ liệu thành nhiều phần và xử lý song song. Một solver có thể đổi heuristic tìm kiếm. Một controller có thể chọn thứ tự reconcile khác.

Những thay đổi này không làm sai chương trình nếu đặc tả không yêu cầu thứ tự nội bộ đó. Ngược lại, nếu người viết vô tình dựa vào thứ tự tình cờ, thay đổi kế hoạch có thể làm lỗi xuất hiện dù engine vẫn tuân thủ hợp đồng.

Một số nguyên tắc hữu ích:

- Cho phép engine tự do với các phần tử độc lập khi thứ tự không ảnh hưởng kết quả.
- Đặc tả thứ tự ở ranh giới đầu ra khi người gọi cần chuỗi kết quả ổn định.
- Bổ sung khóa phá hòa khi cần thứ tự xác định giữa các phần tử cùng hạng.
- Dùng quan hệ phụ thuộc hoặc thứ tự một phần cho các thao tác có điều kiện trước-sau.
- Tránh tác dụng phụ trong biểu thức mà engine có thể đánh giá lại, song song hoặc sắp xếp lại.
- Chỉ đánh đổi hiệu năng để giữ thứ tự khi yêu cầu nghiệp vụ thật sự cần nó.

## 10. Kiểm thử theo hợp đồng, không theo tình cờ của một lần chạy

Kiểm thử cần phản ánh đúng mức cam kết của đặc tả.

| Hợp đồng | Cách kiểm thử phù hợp |
|---|---|
| Không yêu cầu thứ tự | So sánh tập hoặc đa tập kết quả, không so vị trí phần tử |
| Thứ tự toàn phần | So sánh toàn bộ chuỗi và kiểm tra khóa sắp xếp |
| Top-k có phá hòa | Tạo dữ liệu trùng khóa sắp xếp, xác nhận khóa phụ quyết định kết quả |
| Thứ tự một phần | Kiểm tra các quan hệ trước/sau bắt buộc; cho phép các tác vụ độc lập đổi chỗ |
| Thứ tự tác dụng phụ | Ghi nhận sự kiện hoặc trạng thái và xác nhận các phụ thuộc cần thiết |
| Nghiệm tối ưu | Kiểm tra tính khả thi, giá trị mục tiêu và trạng thái chứng minh tối ưu |

Với truy vấn SQL, không nên viết kiểm thử chỉ chạy nhiều lần rồi hy vọng database trả về thứ tự khác để phát hiện lỗi. Hãy kiểm tra rằng truy vấn có `ORDER BY` ở đúng cấp và có khóa phá hòa khi yêu cầu cần kết quả xác định. Với Java Stream, thử cả nguồn có thứ tự và không có thứ tự; nếu dùng parallel stream, kiểm tra riêng những hành vi được API cam kết. Với solver, kiểm tra điều kiện và mục tiêu của nghiệm thay vì mặc định nghiệm đầu tiên phải giống nhau.

Một kỹ thuật hữu ích là xáo trộn thứ tự đầu vào. Nếu đặc tả không yêu cầu thứ tự và kết quả thay đổi về mặt thành viên hoặc giá trị, có thể có sự phụ thuộc ngầm vào thứ tự nguồn. Nếu đặc tả yêu cầu sắp xếp theo khóa cụ thể, việc xáo trộn đầu vào không được làm thay đổi chuỗi kết quả cuối cùng. Hãy đưa cả trường hợp khóa trùng, dữ liệu rỗng và nhiều nghiệm cùng tối ưu vào bộ kiểm thử.

Không nên kiểm thử chi tiết kế hoạch thực thi như một phần hợp đồng ứng dụng, trừ khi đó là kiểm thử hiệu năng hoặc vận hành có mục tiêu riêng. Database đổi từ table scan sang index scan không làm sai kết quả nếu ngữ nghĩa được giữ. Tương tự, thread hoàn tất theo thứ tự khác không phải lỗi nếu kết quả và tác dụng phụ vẫn thỏa đặc tả.

## 11. Quyết định thứ tự có thuộc hợp đồng hay không

Trước khi thêm `ORDER BY`, `sorted`, `forEachOrdered`, một chuỗi dependency hoặc một mục tiêu phá hòa, hãy trả lời các câu hỏi sau:

1. Người dùng hoặc thành phần gọi có quan sát vị trí phần tử không?
2. Nếu đổi vị trí hai phần tử độc lập, kết quả nghiệp vụ có thay đổi không?
3. Có thao tác giới hạn như top-k, phân trang hoặc chọn phần tử đầu tiên không? Nếu có, cần quy định thứ tự trước khi giới hạn.
4. Có nhiều phần tử cùng khóa hoặc nhiều nghiệm cùng giá trị tối ưu không? Có cần quy tắc phá hòa ổn định không?
5. Các tác dụng phụ có phụ thuộc vào việc một hành động hoàn tất trước hành động khác không?
6. Có thể mô tả một thứ tự một phần thay vì tuần tự hóa toàn bộ công việc không?

Nếu câu trả lời cho thấy thứ tự làm thay đổi kết quả mà người gọi quan sát, hãy đưa nó vào hợp đồng và kiểm thử. Nếu thứ tự chỉ phản ánh cách engine đang thực hiện, hãy để nó là chi tiết triển khai và tránh viết mã phụ thuộc vào nó.

Một đặc tả tốt không cố định mọi bước nội bộ. Nó xác định rõ điều gì phải đúng ở đầu ra, những quan hệ trước-sau nào phải được giữ và những lựa chọn nào được phép thay đổi. Ranh giới đó giúp engine tối ưu mà không làm thay đổi ý nghĩa của chương trình.
