# Chọn SQL, Stream, bộ máy luật, bộ giải hoặc mã trực tiếp theo yêu cầu

## Mục tiêu

Sau bài học này, bạn có thể:

- Chọn công cụ thực thi dựa trên hình dạng dữ liệu, loại quyết định và yêu cầu vận hành.
- Phân biệt truy vấn quan hệ, pipeline xử lý collection, suy luận luật, giải bài toán ràng buộc và điều khiển tuần tự.
- Đánh giá hiệu năng, tính đúng đắn, khả năng kiểm thử, khả năng giải thích và tác dụng phụ của từng lựa chọn.
- Nhận ra khi nên kết hợp nhiều cách tiếp cận trong cùng một hệ thống.
- Viết được một bản nhận xét thiết kế có nêu rõ lý do chọn, phương án thay thế và rủi ro cần kiểm soát.

## 1. Bắt đầu từ yêu cầu, không bắt đầu từ công nghệ

Một hệ thống điều phối giao hàng có thể cần thực hiện nhiều việc: lấy các đơn đủ điều kiện, tính thông tin hiển thị, áp dụng chính sách giao hàng, phân xe cho các đơn và cuối cùng ghi nhận việc nhận chuyến rồi gửi thông báo. Những việc này có hình dạng khác nhau. Chọn một công cụ duy nhất để xử lý tất cả có thể làm mô hình khó hiểu hoặc khó vận hành.

Lập trình khai báo giúp diễn đạt dữ liệu cần lấy, phép biến đổi, quy tắc hoặc trạng thái mong muốn. Tuy vậy, từng kiểu khai báo có một miền phù hợp riêng:

- **SQL** diễn đạt tập dữ liệu quan hệ cần truy vấn hoặc cập nhật.
- **Java Stream** diễn đạt pipeline biến đổi các phần tử trong một luồng dữ liệu đang được xử lý bởi chương trình Java.
- **Bộ máy luật** đánh giá nhiều quy tắc nghiệp vụ trên facts và đưa ra kết luận hoặc sự kiện.
- **Bộ giải ràng buộc/tối ưu** tìm cách gán giá trị cho các quyết định có quan hệ phụ thuộc lẫn nhau.
- **Mã điều khiển trực tiếp** diễn đạt thứ tự thao tác, vòng đời, trạng thái và các tác dụng phụ cần được phối hợp rõ ràng.

Trước khi chọn, hãy làm rõ năm câu hỏi:

1. Dữ liệu đang nằm ở đâu: trong cơ sở dữ liệu, trong bộ nhớ ứng dụng hay trong một mô hình quyết định cần dựng lên?
2. Công việc chủ yếu là lọc/tổng hợp dữ liệu, biến đổi từng phần tử, áp dụng chính sách, tìm phương án toàn cục hay điều phối một quy trình?
3. Các điều kiện độc lập với nhau hay một lựa chọn có thể làm thay đổi tính hợp lệ của nhiều lựa chọn khác?
4. Quy tắc thay đổi thường xuyên đến mức nào, ai chịu trách nhiệm thay đổi và ai cần xem lý do của kết quả?
5. Hệ thống cần bảo đảm điều gì khi có lỗi, chạy lại, xử lý đồng thời hoặc ghi dữ liệu ra bên ngoài?

Không có một công nghệ thắng trong mọi tiêu chí. Quyết định tốt là quyết định phù hợp với ngữ nghĩa nghiệp vụ và chi phí vận hành có thể chấp nhận.

## 2. Khi nào nên dùng SQL?

SQL thường là lựa chọn đầu tiên khi dữ liệu đã nằm trong cơ sở dữ liệu quan hệ và công việc chủ yếu là lọc, nối, nhóm, sắp xếp hoặc cập nhật theo tập hợp.

Ví dụ, dịch vụ điều phối cần tìm đơn đang chờ giao trong một khu vực và có thời hạn nhận chuyến gần nhất:

```sql
SELECT order_id, destination_zone, promised_at, package_weight
FROM delivery_order
WHERE status = 'READY'
  AND destination_zone = :zone
  AND promised_at >= CURRENT_TIMESTAMP
ORDER BY promised_at, order_id;
```

Đặc tả nói rõ tập hàng cần lấy. Database optimizer có thể chọn chỉ mục, thứ tự join, phương thức truy cập và kế hoạch thực thi dựa trên thống kê, cấu trúc dữ liệu và chi phí ước lượng.

Ký hiệu tham số `:zone` phụ thuộc thư viện hoặc driver dùng để gửi truy vấn. Hãy bind tham số qua API của driver thay vì ghép chuỗi đầu vào vào câu SQL.

SQL phù hợp khi:

- Phép tính có thể biểu diễn tự nhiên bằng thao tác quan hệ.
- Dữ liệu lớn và việc chuyển toàn bộ dữ liệu sang ứng dụng sẽ tốn mạng hoặc bộ nhớ.
- Cần tận dụng chỉ mục, transaction và ràng buộc toàn vẹn của cơ sở dữ liệu.
- Muốn lọc và tổng hợp dữ liệu gần nơi lưu trữ.

Hãy cân nhắc phương án khác khi logic có nhiều bước điều khiển phức tạp, cần gọi dịch vụ bên ngoài hoặc phải tìm một phương án thỏa nhiều điều kiện toàn cục. Đưa một thuật toán điều phối dài vào một truy vấn khổng lồ thường làm khó kiểm thử, quan sát và thay đổi.

Khi review SQL, kiểm tra thêm:

- Điều kiện lọc có tận dụng được chỉ mục không; kế hoạch truy vấn thực tế có phù hợp với kích thước dữ liệu không?
- Truy vấn có trả về nhiều cột hoặc hàng không cần thiết không?
- Phép nối có làm nhân bản hàng hoặc thay đổi ngữ nghĩa khi có `NULL` không?
- Transaction isolation có đáp ứng yêu cầu khi nhiều worker cùng nhận đơn không?
- Cập nhật theo lô có khóa quá nhiều hàng hoặc giữ transaction quá lâu không?

Đặc biệt, việc đọc một đơn là `READY` không đồng nghĩa worker có quyền nhận đơn đó. Cần một thao tác ghi có điều kiện hoặc cơ chế khóa/đồng bộ phù hợp để tránh hai worker cùng nhận một đơn.

## 3. Khi nào nên dùng Java Stream?

Java Stream phù hợp khi dữ liệu đã ở trong bộ nhớ ứng dụng và cần mô tả một chuỗi thao tác như lọc, ánh xạ, sắp xếp hoặc tổng hợp.

Ví dụ, sau khi đã tải một tập đơn phù hợp, ứng dụng tạo danh sách mã đơn có khối lượng vượt ngưỡng:

```java
List<String> heavyOrderIds = orders.stream()
    .filter(order -> order.packageWeightKg() >= 10.0)
    .sorted(Comparator.comparing(Order::promisedAt))
    .map(Order::id)
    .toList();
```

Các thao tác trung gian như `filter`, `sorted` và `map` mô tả pipeline. Pipeline thường chỉ được thực thi khi có thao tác kết thúc như `toList`, `collect`, `count` hoặc `forEach`. Điều này cho phép Stream kết hợp các bước xử lý và tránh tạo một collection trung gian sau mỗi thao tác đơn giản.

Ví dụ dùng `Stream.toList()` có từ Java 16. Với phiên bản Java cũ hơn, có thể dùng `collect(Collectors.toList())` và import collector tương ứng.

Stream phù hợp khi:

- Đầu vào đã được tải vào bộ nhớ và có thể duyệt như một luồng phần tử.
- Các phép biến đổi độc lập trên từng phần tử hoặc có thể kết hợp theo quy tắc rõ ràng.
- Muốn biểu diễn pipeline ngắn, dễ đọc và dễ kiểm thử bằng dữ liệu mẫu.

Stream không thay thế database engine. Nếu có hàng triệu hàng trong database, tải tất cả về rồi mới `filter` thường lãng phí tài nguyên và bỏ lỡ khả năng tối ưu của SQL. Hãy đẩy điều kiện lọc và tổng hợp phù hợp xuống database, sau đó dùng Stream cho phần xử lý thực sự cần ở tầng ứng dụng.

Không nên đưa tác dụng phụ không kiểm soát vào các bước pipeline:

```java
// Không nên: thay đổi trạng thái dùng chung trong một pipeline.
orders.parallelStream().forEach(order -> sharedTotal.add(order.amount()));
```

Với xử lý song song, thứ tự thực thi có thể khác thứ tự phần tử đầu vào; trạng thái dùng chung có thể gây race condition nếu bộ tích lũy không thread-safe hoặc gây tranh chấp nếu dùng cơ chế đồng bộ. Kể cả khi thay bằng `AtomicLong`, phép cập nhật vẫn là tác dụng phụ dùng chung và có thể trở thành điểm nghẽn. Nếu phép tổng hợp có thể biểu diễn bằng `reduce` hoặc collector phù hợp, hãy dùng cách kết hợp đó và xác định rõ tính kết hợp của phép toán. Chỉ dùng parallel stream sau khi đo đạc cho thấy lợi ích lớn hơn chi phí chia việc, đồng bộ và ghép kết quả.

Khi review Stream, kiểm tra:

- Pipeline có dễ đọc hơn vòng lặp tương đương không?
- Có thao tác nào tiêu thụ stream nhiều lần hoặc dùng lại stream đã kết thúc không?
- Lambda có phụ thuộc vào biến mutable bên ngoài không?
- Có yêu cầu thứ tự ổn định mà `forEach` song song không bảo đảm không?
- Có thể xử lý dữ liệu theo lô hoặc stream từ nguồn thay vì giữ toàn bộ trong bộ nhớ không?

## 4. Khi nào nên dùng bộ máy luật?

Bộ máy luật phù hợp khi nghiệp vụ gồm nhiều quy tắc có thể thay đổi độc lập, được đánh giá trên một tập facts và cần biết quy tắc nào đã kích hoạt.

Ví dụ, chính sách ưu tiên giao hàng có thể phụ thuộc vào hạng khách hàng, loại hàng và khu vực. Một cách mô tả quy tắc ở dạng giả mã:

```text
RULE "Ưu tiên khách hàng thành viên"
WHEN
    order.memberTier = GOLD
    AND order.status = READY
THEN
    emit PriorityDecision(order.id, HIGH)

RULE "Không giao hàng dễ vỡ bằng tuyến thường"
WHEN
    order.fragile = true
    AND route.serviceLevel = STANDARD
THEN
    emit RouteRestriction(order.id, route.id)
```

Đây là cú pháp minh họa, không phải mã có thể chạy trực tiếp trên một engine cụ thể. Ý tưởng là quy tắc nhận dữ liệu đầu vào và phát ra kết luận hoặc sự kiện. Một ứng dụng có thể dùng các kết luận đó để tạo quyết định cuối cùng.

Bộ máy luật hữu ích khi:

- Số lượng quy tắc tăng và các quy tắc có chủ sở hữu nghiệp vụ khác nhau.
- Quy tắc thường xuyên thay đổi theo chính sách hoặc cấu hình.
- Cần giải thích quyết định bằng danh sách quy tắc đã khớp.
- Nhiều điều kiện có thể cùng áp dụng lên một fact hoặc một nhóm facts.

Cần đánh giá kỹ khi:

- Logic thực chất chỉ là vài nhánh `if` ổn định; thêm một rule engine sẽ tăng chi phí triển khai và vận hành.
- Quy tắc có quan hệ ưu tiên, loại trừ hoặc kích hoạt lẫn nhau phức tạp.
- Kết quả phụ thuộc thứ tự kích hoạt, agenda hoặc chiến lược giải quyết xung đột của engine.
- Quy tắc có thể lặp kích hoạt và tạo vòng lặp nếu fact được cập nhật liên tục.

Một rule engine không tự động làm nghiệp vụ dễ hiểu. Cần quy định cách xử lý khi nhiều luật cùng khớp, cách ưu tiên, cách ngăn kích hoạt lặp, cách phiên bản hóa bộ luật và cách lưu dấu vết quyết định. Tránh gọi dịch vụ thanh toán, gửi email hoặc ghi dữ liệu từ bên trong rule action nếu điều đó làm lần đánh giá lại có thể lặp tác dụng phụ. Nên để engine tạo decision/event, sau đó một lớp điều phối thực hiện tác dụng phụ có kiểm soát.

## 5. Khi nào nên dùng bộ giải ràng buộc hoặc tối ưu?

Bộ giải phù hợp khi cần chọn nhiều giá trị có quan hệ phụ thuộc toàn cục. Mỗi lựa chọn riêng lẻ có thể hợp lệ nhưng tổ hợp của chúng lại vi phạm sức chứa, xung đột tài nguyên, thời hạn hoặc giới hạn chi phí.

Ví dụ, phân đơn cho xe giao hàng cần thỏa mãn:

- Mỗi đơn được gán cho một xe phù hợp.
- Tổng khối lượng đơn trên xe không vượt tải trọng.
- Xe phải phục vụ khu vực được phép.
- Các đơn có khung giờ giao chồng lấn không thể được xếp cho cùng một xe nếu thời gian di chuyển không đủ.
- Tổng quãng đường hoặc chi phí cần được giảm thiểu.

Ta có thể mô tả ý tưởng bằng mô hình constraint:

```text
decision vehicle[order] in eligibleVehicles(order)

for each vehicle:
    sum(weight[order] for assigned orders) <= vehicle.capacity

for each conflicting pair of orders:
    assignedVehicle[first] != assignedVehicle[second]
    OR deliveryWindowsDoNotOverlap(first, second)

minimize totalTravelCost(assignments)
```

Đây là giả mã để diễn đạt cấu trúc mô hình; hàm `deliveryWindowsDoNotOverlap` cần được định nghĩa theo dữ liệu thời gian và thời gian di chuyển thực tế. Bộ giải sẽ tìm phép gán thỏa các ràng buộc và tối ưu hàm mục tiêu nếu có.

Bộ giải phù hợp khi:

- Có nhiều biến quyết định liên kết với nhau.
- Cần tìm nghiệm khả thi hoặc nghiệm tối ưu theo một hàm mục tiêu.
- Viết thuật toán vét cạn hoặc nhiều nhánh `if` sẽ khó duy trì và khó chứng minh đúng.
- Nghiệp vụ có thể diễn đạt thành biến, miền giá trị và ràng buộc kiểm tra được.

Hãy thận trọng khi số biến và cấu trúc ràng buộc khiến thời gian giải khó dự đoán. Nhiều bài toán tối ưu tổ hợp có độ khó tăng rất nhanh khi kích thước đầu vào tăng. Cần đặt giới hạn thời gian, theo dõi trạng thái solver và xác định chính sách khi chỉ tìm được nghiệm khả thi nhưng chưa chứng minh tối ưu.

Phân biệt rõ các kết quả:

- **Feasible:** đã tìm được ít nhất một nghiệm thỏa ràng buộc.
- **Optimal:** đã tìm được nghiệm và chứng minh nó đạt mục tiêu tối ưu theo mô hình.
- **Infeasible/unsatisfiable:** solver chứng minh không có nghiệm.
- **Unknown/timeout:** chưa có kết luận trong giới hạn chạy; không được diễn giải thành không có nghiệm.

Nếu nghiệp vụ chấp nhận phương án gần tối ưu, hãy nêu rõ giới hạn thời gian, chất lượng nghiệm chấp nhận được và cách ứng dụng xử lý khi solver chưa chứng minh tối ưu. Không được âm thầm bỏ một ràng buộc cứng để có kết quả nhanh hơn.

## 6. Khi nào nên dùng mã điều khiển trực tiếp?

Mã trực tiếp phù hợp khi công việc cần thứ tự thao tác rõ ràng, quản lý trạng thái, xử lý lỗi, gọi dịch vụ bên ngoài hoặc phối hợp tác dụng phụ.

Ví dụ, sau khi đã có quyết định phân xe, việc nhận chuyến cần kiểm tra trạng thái hiện tại và ghi nhận thay đổi một cách nguyên tử:

```java
transaction.execute(() -> {
    boolean claimed = orderRepository.claimIfReady(orderId, vehicleId);
    if (!claimed) {
        throw new OrderAlreadyClaimedException(orderId);
    }

    outboxRepository.append(
        new DeliveryAssignedEvent(orderId, vehicleId)
    );
});
```

Đây là mã minh họa cho một transaction có cập nhật có điều kiện và ghi sự kiện vào outbox. Một worker khác có thể đọc outbox để gửi thông báo hoặc phát sự kiện. Cách tổ chức cụ thể phụ thuộc vào cơ sở dữ liệu và thư viện transaction của ứng dụng.

Mã trực tiếp phù hợp khi:

- Trình tự bước xử lý là một phần quan trọng của hợp đồng nghiệp vụ.
- Cần retry, timeout, bù trừ, khóa, transaction hoặc điều phối nhiều dịch vụ.
- Thuật toán có trạng thái thay đổi theo thời gian hoặc phụ thuộc tương tác với hệ thống bên ngoài.
- Một mô hình khai báo sẽ che khuất luồng điều khiển hoặc khiến việc gỡ lỗi khó hơn.

Không nên viết lại một truy vấn tập hợp đơn giản thành vòng lặp xử lý từng hàng nếu database có thể thực hiện tốt hơn. Cũng không nên tự viết bộ giải ràng buộc phức tạp bằng hàng loạt nhánh lồng nhau nếu có solver phù hợp. Mã trực tiếp là một lựa chọn đúng khi luồng điều khiển thực sự là điều cần mô tả.

Khi review mã trực tiếp, kiểm tra trạng thái trước và sau mỗi bước, tính idempotent khi retry, ranh giới transaction, khả năng phục hồi sau lỗi giữa chừng và cách tránh gửi sự kiện trùng. Nếu một thao tác bên ngoài không thể nằm trong cùng transaction với database, cần một giao thức phối hợp phù hợp như outbox/inbox hoặc cơ chế bù trừ.

## 7. Bảng so sánh để review

| Tiêu chí | SQL | Java Stream | Bộ máy luật | Bộ giải | Mã trực tiếp |
|---|---|---|---|---|---|
| Đơn vị xử lý tự nhiên | Tập hàng quan hệ | Phần tử trong pipeline | Facts và quy tắc | Biến, miền và ràng buộc | Bước xử lý và trạng thái |
| Nơi thực thi thường gặp | Database engine | JVM | Rule engine | Constraint/optimization engine | Runtime ứng dụng |
| Công việc mạnh | Lọc, join, nhóm, cập nhật tập hợp | Biến đổi và tổng hợp dữ liệu trong bộ nhớ | Áp dụng nhiều chính sách | Tìm phép gán khả thi/tối ưu | Điều phối và tác dụng phụ |
| Tối ưu điển hình | Chỉ mục, join order, query plan | Pipeline, collector, có thể song song | Indexing facts, agenda, matching | Propagation, search, heuristics | Thuật toán và cấu trúc dữ liệu do lập trình viên chọn |
| Giải thích kết quả | Query và dữ liệu nguồn; plan hỗ trợ hiệu năng | Các bước pipeline và dữ liệu đầu vào | Có thể lưu quy tắc đã kích hoạt | Có thể cung cấp nghiệm, mục tiêu và trạng thái | Trace/log do ứng dụng thiết kế |
| Rủi ro thường gặp | Truy vấn kém, khóa và isolation | Bộ nhớ, stream side effect, song song | Xung đột/vòng lặp luật, khó theo dõi agenda | Thời gian giải, mô hình sai, timeout | Nhánh phức tạp, retry và lỗi trạng thái |
| Chi phí vận hành | Schema, chỉ mục, transaction | JVM và quản lý pipeline | Quản lý rule set, phiên bản, agenda | Tài nguyên solver, giới hạn chạy | Code, quan sát và phục hồi quy trình |

Bảng này mô tả xu hướng chung. Một thư viện hoặc engine cụ thể có thể có đặc tính khác; hãy đo đạc và kiểm tra tài liệu triển khai trước khi cam kết về hiệu năng hoặc khả năng giải thích.

## 8. Chọn theo hình dạng của bài toán

Có thể dùng chuỗi câu hỏi sau như một bộ lọc ban đầu:

```text
                         Công việc cần giải quyết
                                    |
                    Dữ liệu quan hệ cần truy vấn/tổng hợp?
                         / Có              \ Không
                       SQL                   |
                              Collection trong bộ nhớ cần biến đổi?
                                   / Có          \ Không
                                 Stream            |
                             Nhiều chính sách độc lập, thay đổi thường xuyên?
                                   / Có          \ Không
                              Rule engine           |
                         Nhiều lựa chọn liên kết, cần tìm phương án?
                                   / Có          \ Không
                                Solver          Mã trực tiếp
```

Sơ đồ là gợi ý định hướng, không phải thứ tự loại trừ cứng. Một hệ thống thực tế thường đi qua nhiều nhánh. Ví dụ, SQL tải tập đơn ứng viên, Stream chuẩn hóa một số thuộc tính trong bộ nhớ, rule engine đánh giá chính sách, solver phân xe và mã điều phối ghi nhận kết quả.

Khi một công việc có thể làm bằng hai cách, hãy so sánh tổng chi phí từ đầu đến cuối. Một phép lọc có thể viết bằng Stream rất ngắn, nhưng nếu phải tải hàng triệu hàng qua mạng thì truy vấn SQL có thể tốt hơn đáng kể. Một số điều kiện có thể viết bằng `if`, nhưng nếu chính sách được cập nhật bởi nhiều nhóm và cần giải thích từng quyết định thì rule engine có thể đáng giá. Ngược lại, nếu chỉ có vài điều kiện ổn định, một hàm Java có tên rõ ràng có thể là lựa chọn dễ bảo trì hơn.

## 9. Một thiết kế kết hợp cho dịch vụ giao hàng

Giả sử dịch vụ có các yêu cầu sau:

1. Tìm đơn sẵn sàng giao theo khu vực và thời hạn.
2. Đánh giá ưu tiên và giới hạn dịch vụ theo chính sách.
3. Phân các đơn cho xe theo tải trọng, khu vực và thời gian.
4. Ghi nhận việc nhận chuyến, phát sự kiện và thông báo cho người dùng.

Một phân chia trách nhiệm có thể là:

| Bước | Công cụ đề xuất | Lý do |
|---|---|---|
| Lấy đơn ứng viên | SQL | Lọc theo trạng thái, khu vực và thời hạn gần dữ liệu nguồn |
| Chuẩn hóa hoặc tổng hợp thuộc tính đã tải | Java Stream | Pipeline trên tập đơn trong bộ nhớ |
| Đánh giá chính sách ưu tiên | Bộ máy luật | Nhiều quy tắc có thể thay đổi và cần lưu dấu vết |
| Phân xe và kiểm tra xung đột | Bộ giải | Các quyết định cùng phụ thuộc tải trọng và thời gian |
| Nhận chuyến, ghi outbox và điều phối retry | Mã trực tiếp | Cần transaction, kiểm tra trạng thái và quản lý tác dụng phụ |

Các ranh giới giữa những bước này phải có hợp đồng dữ liệu rõ ràng. Ví dụ, rule engine phát ra `PriorityDecision`, solver nhận danh sách đơn cùng thuộc tính và ràng buộc, rồi trả về `VehicleAssignment`. Lớp điều phối xác minh kết quả còn phù hợp với trạng thái hiện tại trước khi ghi nhận. Nếu một đơn đã được worker khác nhận, hệ thống cần loại hoặc giải lại phần bị xung đột theo chính sách đã định.

Đặc biệt, không nên giả định kết quả của một bước vẫn đúng mãi sau khi bước đó kết thúc. Dữ liệu có thể thay đổi giữa lúc truy vấn, đánh giá luật, giải bài toán và ghi nhận chuyến. Cần xác định thời điểm chốt dữ liệu, phiên bản chính sách, thời hạn hiệu lực của nghiệm và cách xử lý khi kiểm tra cuối thất bại.

## 10. Đánh giá hiệu năng và chi phí vận hành

Không nên chọn chỉ dựa trên số dòng code hoặc một benchmark nhỏ. Hãy xác định tải đại diện và đo ở ranh giới thực tế.

### Hiệu năng

- Với SQL, đo thời gian truy vấn, số hàng đọc, số hàng trả về, kế hoạch thực thi, mức sử dụng chỉ mục và thời gian giữ khóa.
- Với Stream, đo số phần tử, cấp phát bộ nhớ, boxing/unboxing, chi phí sắp xếp và lợi ích thực tế của xử lý song song.
- Với rule engine, đo thời gian nạp facts, số rule match, số lần kích hoạt, kích thước agenda và chi phí giải thích/lưu trace.
- Với solver, đo thời gian tìm nghiệm, thời gian chứng minh tối ưu, bộ nhớ, kích thước mô hình, tỷ lệ timeout và chất lượng nghiệm theo mục tiêu.
- Với mã trực tiếp, đo độ trễ từng bước, số lần gọi dịch vụ, tranh chấp khóa, retry và thời gian phục hồi sau lỗi.

### Khả năng thay đổi và vận hành

Hãy tính cả chi phí triển khai, đào tạo, quan sát, debug, nâng cấp, quản lý phiên bản và xử lý sự cố. Một engine riêng có thể làm quy tắc linh hoạt hơn nhưng cũng tạo thêm một runtime, mô hình dữ liệu, quy trình phát hành và nhóm kỹ năng cần duy trì.

Hãy hỏi ai được phép thay đổi quy tắc, ai duyệt thay đổi, thay đổi có cần triển khai ứng dụng không và có thể quay lại phiên bản trước bằng cách nào. Nếu không có câu trả lời rõ, lợi ích về khả năng cấu hình có thể đi kèm rủi ro vận hành lớn.

## 11. Kiểm thử tính đúng đắn theo từng công cụ

Mỗi cách tiếp cận cần loại kiểm thử phù hợp với ngữ nghĩa của nó:

| Công cụ | Kiểm thử trọng tâm |
|---|---|
| SQL | Kết quả trên dữ liệu biên, `NULL`, join trùng, transaction đồng thời và kế hoạch truy vấn trên dữ liệu đại diện |
| Java Stream | Đầu vào rỗng, một phần tử, phần tử trùng, thứ tự, phép tổng hợp và tính an toàn khi chạy song song nếu có |
| Bộ máy luật | Từng rule, nhiều rule cùng khớp, ưu tiên, rule xung đột, kích hoạt lặp, phiên bản luật và trace giải thích |
| Bộ giải | Nghiệm hợp lệ, bài toán vô nghiệm, nghiệm biên, tính đúng của hàm mục tiêu, timeout và khả năng kiểm tra nghiệm độc lập |
| Mã trực tiếp | Chuyển trạng thái, lỗi giữa chừng, retry, idempotency, timeout, transaction và tác dụng phụ trùng lặp |

Với quyết định quan trọng, hãy xây dựng bộ kiểm tra độc lập từ hợp đồng nghiệp vụ. Ví dụ, sau khi solver phân xe, một validator riêng kiểm tra tải trọng, khu vực và xung đột thời gian. Validator không nên chỉ gọi lại cùng hàm hoặc cùng biểu thức nội bộ của solver, vì như vậy có thể lặp lại chính lỗi mô hình.

Nếu có hai cách triển khai cùng một quy tắc, có thể dùng differential testing: chạy cùng dữ liệu qua cả hai, so sánh kết quả và phân tích khác biệt. Cách này hữu ích khi chuyển từ mã `if` sang rule engine hoặc khi đẩy phép lọc từ Stream xuống SQL. Cần định nghĩa trước những khác biệt được phép, chẳng hạn thứ tự hàng không xác định nếu truy vấn không có `ORDER BY`.

## 12. Mẫu nhận xét thiết kế

Một review hữu ích cần ghi lại quyết định và bằng chứng để nhóm khác có thể đánh giá lại khi tải, nghiệp vụ hoặc tổ chức thay đổi.

```text
Yêu cầu:
  Công việc cần giải quyết và điều kiện đúng là gì?

Đặc điểm đầu vào:
  Nguồn dữ liệu, kích thước, tốc độ thay đổi, độ trễ và tính nhất quán.

Lựa chọn:
  SQL / Stream / Rule Engine / Solver / Mã trực tiếp / Kết hợp.

Lý do:
  Công cụ phù hợp với hình dạng phép tính và ngữ nghĩa nào?

Phương án thay thế:
  Có thể dùng cách nào khác và vì sao không chọn?

Tối ưu và giới hạn:
  Kích thước tải, ngân sách thời gian, bộ nhớ, timeout và ngưỡng cảnh báo.

Tác dụng phụ:
  Nơi ghi dữ liệu, transaction, retry, idempotency và xử lý lỗi.

Kiểm thử:
  Ca biên, ca xung đột, dữ liệu đại diện và validator độc lập.

Quan sát và giải thích:
  Log, metric, trace, phiên bản chính sách và lý do ra quyết định.

Điều kiện xem xét lại:
  Khi nào tải, số lượng quy tắc hoặc yêu cầu nghiệp vụ khiến lựa chọn hiện tại không còn phù hợp?
```

Ví dụ, nếu chọn solver để phân xe, review nên ghi rõ giới hạn thời gian giải, số đơn tối đa trong một đợt, cách xử lý `unknown`, validator sau giải và chính sách khi đơn đã bị nhận trước lúc ghi kết quả. Nếu chọn rule engine, review nên nêu cách xử lý nhiều luật cùng khớp, phiên bản rule set và cách ngăn tác dụng phụ bị lặp.

## 13. Những dấu hiệu cần xem xét lại thiết kế

- SQL trả quá nhiều dữ liệu để ứng dụng lọc lại; hãy xem xét đẩy phép lọc phù hợp xuống database.
- Stream chứa nhiều thao tác cập nhật trạng thái bên ngoài; hãy tách phần tính toán thuần khỏi bước thực thi tác dụng phụ.
- Rule engine chỉ chứa vài điều kiện ít thay đổi; hãy so sánh chi phí engine với một module chính sách đơn giản.
- Rule engine có nhiều luật kích hoạt lẫn nhau nhưng không có chính sách ưu tiên hoặc giới hạn vòng lặp; cần làm rõ ngữ nghĩa thực thi.
- Solver thường xuyên timeout hoặc chỉ được dùng cho các lựa chọn độc lập; hãy xem lại mô hình và liệu có cần solver hay không.
- Solver trả nghiệm nhưng ứng dụng không kiểm tra lại trước khi ghi; cần thêm validator và xử lý cạnh tranh tài nguyên.
- Mã trực tiếp có nhiều nhánh lồng nhau để tìm một tổ hợp toàn cục; hãy cân nhắc mô hình constraint.
- Mỗi thay đổi chính sách đều cần sửa nhiều nơi; hãy tìm điểm tập trung hóa quy tắc và xác định chủ sở hữu.

## 14. Bài tập áp dụng

### Bài 1 — Chọn công cụ cho từng việc

Một dịch vụ cần:

1. Lấy 500 đơn mới nhất theo khu vực từ database.
2. Chuẩn hóa tên người nhận và tạo nhãn hiển thị từ 500 đơn đó.
3. Áp dụng 30 quy tắc ưu tiên do nhóm vận hành thay đổi hàng tháng.
4. Phân 500 đơn cho các xe theo tải trọng và khung giờ.
5. Ghi nhận việc nhận chuyến và phát thông báo.

Hãy chọn công cụ cho từng việc, ghi lý do và chỉ ra ranh giới dữ liệu giữa các bước. Một phương án hợp lý có thể kết hợp SQL, Stream, rule engine, solver và mã điều phối. Hãy giải thích điều kiện nào có thể khiến bạn thay đổi lựa chọn.

### Bài 2 — Nhận diện rủi ro

Một nhóm triển khai `parallelStream().forEach(...)` để vừa tính tổng tiền vừa cập nhật số dư dùng chung. Hãy liệt kê ít nhất ba rủi ro và đề xuất cách tách phép tính khỏi tác dụng phụ.

### Bài 3 — Đọc kết quả solver

Một solver trả `unknown` khi hết giới hạn 2 giây và chưa tìm được nghiệm. Một thành viên nhóm kết luận rằng không thể phân xe cho tập đơn này. Hãy giải thích vì sao kết luận chưa có căn cứ và đề xuất metric hoặc bước xử lý tiếp theo.

### Bài 4 — Review một rule engine

Hai luật cùng khớp một đơn: một luật nâng mức ưu tiên, luật còn lại hạn chế tuyến giao. Hãy xác định thông tin cần biết về agenda, thứ tự kích hoạt, cách kết hợp kết luận và cách kiểm thử xung đột. Đề xuất một kiểu đầu ra giúp ứng dụng ghi lại lý do quyết định mà không gửi thông báo trực tiếp trong lúc đánh giá luật.

## Kết luận

SQL phù hợp với dữ liệu quan hệ và phép xử lý tập hợp; Java Stream phù hợp với pipeline trên dữ liệu trong bộ nhớ; bộ máy luật phù hợp với chính sách có thể thay đổi và cần theo dõi quy tắc đã khớp; bộ giải phù hợp với quyết định có nhiều ràng buộc phụ thuộc lẫn nhau; mã trực tiếp phù hợp với điều phối, trạng thái và tác dụng phụ. Trong hệ thống thực tế, hãy kết hợp chúng theo ranh giới có hợp đồng rõ, kiểm tra kết quả trước khi ghi và đánh giá lại lựa chọn bằng dữ liệu tải cùng yêu cầu nghiệp vụ thực tế.
