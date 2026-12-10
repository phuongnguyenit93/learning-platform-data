# Bulkhead để cô lập tài nguyên giữa nhóm tác vụ

## Mục tiêu bài học

Trong kiểm thử độ tin cậy (VALIDATION_TESTING_TYPE_RELIABILITY_TEST), một tác vụ chậm hoặc lỗi có thể chiếm hết thread, connection, bộ nhớ hoặc năng lực xử lý dùng chung. Khi đó, những tác vụ vốn vẫn khỏe cũng phải chờ hoặc thất bại. Bulkhead là mẫu thiết kế cô lập tài nguyên theo nhóm tác vụ, tenant, dependency hoặc mức độ ưu tiên để giới hạn phạm vi ảnh hưởng khi một nhóm bị quá tải.

Bài học này giải thích cách chọn ranh giới cô lập, phân bổ và giới hạn tài nguyên, phối hợp bulkhead với timeout, backpressure và circuit breaker, rồi kiểm chứng bằng fault injection và tải kéo dài. Trọng tâm là bảo vệ các chức năng thiết yếu, giữ hành vi suy giảm có kiểm soát và chứng minh rằng lỗi ở một nhóm không làm sụp đổ toàn bộ hệ thống.

Sau bài học, bạn có thể:

- Giải thích bulkhead và cách nó giới hạn phạm vi lan truyền của sự cố.
- Chọn đơn vị cô lập phù hợp theo tác vụ, dependency, tenant và mức ưu tiên.
- Thiết kế pool, semaphore, queue và quota với giới hạn rõ ràng.
- Ước lượng năng lực, mức dự phòng và hành vi khi tài nguyên của một nhóm cạn.
- Phân biệt bulkhead với circuit breaker, timeout, rate limiting và backpressure.
- Xây dựng kịch bản kiểm thử để xác minh tác vụ bị lỗi không chiếm tài nguyên của nhóm khác.
- Đánh giá metric, SLI/SLO và bằng chứng phục hồi khi bulkhead mở rộng, thu hẹp hoặc từ chối công việc.

## 1. Bulkhead là gì và bảo vệ điều gì?

Bulkhead (vách ngăn) lấy ý tưởng từ các khoang kín trên tàu: nếu một khoang bị ngập, vách ngăn hạn chế nước lan sang các khoang còn lại. Trong phần mềm, bulkhead chia tài nguyên dùng chung thành các phần riêng hoặc có hạn mức riêng. Khi một nhóm tác vụ bị chậm, lỗi hoặc tăng tải, nhóm đó chỉ có thể tiêu thụ phần tài nguyên đã cấp cho nó.

Ví dụ, một dịch vụ thương mại điện tử có ba loại công việc:

- Xác nhận đơn hàng và ghi nhận thanh toán.
- Tạo gợi ý sản phẩm.
- Xuất báo cáo phân tích.

Nếu cả ba dùng chung một thread pool và connection pool, một báo cáo truy vấn dài có thể giữ nhiều kết nối và thread. Request xác nhận đơn sau đó phải chờ dù logic đặt hàng không có lỗi. Bulkhead có thể tách năng lực xử lý thành các nhóm: pool ưu tiên cho đơn hàng, pool giới hạn cho gợi ý và pool riêng cho báo cáo. Khi báo cáo bị chậm, nhóm này đạt giới hạn và từ chối hoặc xếp hàng trong phạm vi của nó; tài nguyên dành cho đơn hàng vẫn còn.

Mục tiêu của bulkhead là **giới hạn phạm vi ảnh hưởng**, không phải làm cho mọi tác vụ luôn thành công. Một nhóm có thể bị từ chối yêu cầu khi hết hạn mức. Điều quan trọng là việc từ chối đó có kiểm soát, có thể quan sát và không làm cạn tài nguyên của nhóm khác.

Bulkhead thường bảo vệ bốn khía cạnh:

1. **Tài nguyên:** thread, connection, CPU, bộ nhớ, worker, file handle hoặc số request đồng thời.
2. **Thời gian:** giới hạn số tác vụ có thể chờ và thời gian chúng giữ tài nguyên.
3. **Phạm vi ảnh hưởng:** phân tách theo dependency, tenant, loại công việc hoặc mức độ quan trọng.
4. **Khả năng phục hồi:** giữ đủ năng lực cho tác vụ thiết yếu và cho phép nhóm bị lỗi phục hồi độc lập.

## 2. Khi nào cần áp dụng bulkhead?

Bulkhead hữu ích khi các luồng công việc có đặc tính tải hoặc mức độ quan trọng khác nhau nhưng đang cạnh tranh cùng tài nguyên. Các dấu hiệu thường gặp:

- Một dependency chậm làm tăng số thread đang chờ và kéo theo nhiều route khác tăng latency.
- Tác vụ nền chiếm connection pool khiến request tương tác phải chờ lấy kết nối.
- Một tenant có lưu lượng đột biến làm giảm chất lượng dịch vụ của tenant khác.
- Truy vấn báo cáo dài giữ CPU, I/O hoặc connection trong khi giao dịch ghi cần phản hồi nhanh.
- Retry hoặc backlog của một nhóm công việc chiếm hết worker.
- Một nhóm request không quan trọng làm cạn năng lực trước khi chức năng cốt lõi được phục vụ.

Không phải mọi ứng dụng đều cần chia nhỏ tài nguyên. Nếu các tác vụ có tải tương tự, ít cạnh tranh và hệ thống có giới hạn toàn cục hiệu quả, thêm nhiều pool có thể làm tăng độ phức tạp mà không đem lại lợi ích. Trước khi thiết kế, hãy dùng metric, trace và lịch sử tải để xác định nơi xảy ra contention.

Một câu hỏi thực tế là: “Nếu nhóm tác vụ A bị treo hoặc tăng tải gấp nhiều lần, nhóm B có còn đủ tài nguyên để hoàn thành hành trình thiết yếu không?” Nếu câu trả lời phụ thuộc vào việc A có tiêu thụ tài nguyên vô hạn hay không, bulkhead có thể giúp đặt ranh giới rõ ràng.

## 3. Chọn ranh giới cô lập

Ranh giới bulkhead cần phản ánh cách hệ thống có thể gặp sự cố và cách sản phẩm muốn phân bổ năng lực. Một ranh giới quá rộng không ngăn được lan truyền; ranh giới quá nhỏ tạo ra nhiều pool ít được sử dụng và khó vận hành.

### 3.1 Cô lập theo loại tác vụ

Tách các nhóm xử lý có đặc tính khác nhau:

- **Tác vụ tương tác:** cần độ trễ thấp, thường do người dùng chờ.
- **Tác vụ giao dịch:** cần tính đúng đắn và xác nhận rõ ràng.
- **Tác vụ nền:** có thể xử lý trễ trong giới hạn đã thống nhất.
- **Tác vụ batch hoặc báo cáo:** thường dùng nhiều CPU, I/O hoặc thời gian truy vấn.
- **Tác vụ bảo trì:** backup, đồng bộ, dọn dữ liệu và reindex.

Ví dụ, tạo báo cáo không nên chiếm hết worker đang phục vụ tra cứu đơn. Có thể dùng executor hoặc queue riêng cho báo cáo, đồng thời giới hạn số job chạy đồng thời.

### 3.2 Cô lập theo dependency

Mỗi dịch vụ ngoài có đặc tính latency, giới hạn và lỗi riêng. Nếu nhiều dependency dùng chung một pool, dependency chậm nhất có thể giữ hết tài nguyên. Có thể tạo pool riêng theo dependency hoặc nhóm dependency có cùng đặc tính.

Ví dụ, lời gọi đến cổng thanh toán và dịch vụ gợi ý sản phẩm nên có giới hạn đồng thời độc lập. Khi dịch vụ gợi ý chậm, nó không nên chiếm hết thread của lời gọi thanh toán.

Ranh giới theo dependency đặc biệt hữu ích khi một lời gọi có thể chờ mạng lâu. Tuy nhiên, cần tránh tạo pool riêng cho mọi endpoint nhỏ nếu chúng thực sự dùng chung một dependency và cùng chính sách.

### 3.3 Cô lập theo tenant hoặc khách hàng

Trong hệ thống nhiều tenant, một tenant có thể tạo tải vượt mức do lỗi tích hợp, job chạy lặp hoặc lưu lượng đột biến. Giới hạn theo tenant giúp một khách hàng không chiếm toàn bộ năng lực của dịch vụ.

Có thể kết hợp:

- quota đồng thời theo tenant;
- tốc độ yêu cầu tối đa;
- giới hạn số tác vụ nền;
- quota lưu trữ hoặc dung lượng hàng đợi;
- giới hạn tài nguyên theo nhóm tenant hoặc tier dịch vụ.

Cần quyết định cách xử lý tenant lớn và nhỏ. Cô lập cứng theo từng tenant có thể tạo nhiều pool và lãng phí tài nguyên khi một số tenant ít hoạt động. Một mô hình phân tầng hoặc quota động có thể phù hợp hơn, miễn là có giới hạn toàn cục và không để một tenant chiếm toàn bộ năng lực.

### 3.4 Cô lập theo mức độ ưu tiên

Tác vụ thiết yếu có thể được bảo vệ bằng ngân sách tài nguyên tối thiểu hoặc pool riêng. Tác vụ ít quan trọng dùng phần năng lực còn lại và có thể bị từ chối trước khi hệ thống cạn tài nguyên.

Ví dụ:

| Nhóm tác vụ | Mức ưu tiên | Hành vi khi nhóm đạt giới hạn |
|---|---|---|
| Xác nhận giao dịch | Cao | Giữ năng lực dự phòng; trả lỗi có thể thử lại nếu vượt giới hạn |
| Tra cứu trạng thái | Cao hoặc trung bình | Giới hạn đồng thời, ưu tiên request ngắn |
| Gửi thông báo | Trung bình | Xếp hàng trong quota và xử lý trễ |
| Gợi ý nội dung | Thấp | Có thể bỏ qua hoặc trả nội dung thay thế |
| Báo cáo lớn | Thấp | Giới hạn job đồng thời, trì hoãn hoặc từ chối có kiểm soát |

Mức ưu tiên cần dựa trên hậu quả nghiệp vụ. Không nên đánh dấu mọi tác vụ là cao, vì như vậy không còn cơ chế bảo vệ khi quá tải.

## 4. Các cách triển khai bulkhead

Bulkhead có thể được thực hiện ở nhiều lớp. Một hệ thống thường kết hợp nhiều cơ chế.

### 4.1 Thread pool hoặc executor riêng

Mỗi nhóm tác vụ có một pool thread riêng với giới hạn số thread và queue chờ. Nếu một dependency chậm khiến toàn bộ thread trong pool của nó bị chiếm, nhóm khác vẫn còn thread riêng.

Ví dụ cấu hình minh họa:

~~~yaml
executors:
  order-critical:
    max_workers: 24
    queue_capacity: 48
    rejection_policy: fail_fast
  recommendations:
    max_workers: 6
    queue_capacity: 12
    rejection_policy: return_fallback
  reporting:
    max_workers: 3
    queue_capacity: 20
    rejection_policy: defer
~~~

Các con số trên chỉ minh họa cách khai báo giới hạn, không phải khuyến nghị mặc định. Cần tính theo tải, thời gian xử lý, số instance và ngân sách tài nguyên của môi trường.

Ưu điểm của thread pool riêng là ranh giới rõ và dễ quan sát. Nhược điểm là nhiều pool có thể làm tăng số thread, bộ nhớ stack và chi phí chuyển đổi ngữ cảnh. Một pool có queue quá lớn cũng chỉ chuyển vấn đề từ thread sang bộ nhớ và độ trễ chờ.

### 4.2 Semaphore hoặc giới hạn đồng thời

Semaphore giới hạn số thao tác có thể đi vào một vùng xử lý cùng lúc. Khi đủ permit, yêu cầu mới bị từ chối hoặc chờ trong thời gian ngắn đã quy định.

~~~java
Semaphore paymentPermits = new Semaphore(12);

Result authorize(PaymentRequest request) {
    boolean acquired = paymentPermits.tryAcquire();
    if (!acquired) {
        return Result.overloaded();
    }

    try {
        return paymentClient.authorize(request);
    } finally {
        paymentPermits.release();
    }
}
~~~

Đoạn mã là ví dụ khái niệm. Trong triển khai thực tế, cần bảo đảm permit được giải phóng trong mọi đường đi, kể cả exception, cancellation và timeout. Nếu thao tác bất đồng bộ, permit phải được giữ đến khi công việc thực sự kết thúc; giải phóng ngay sau khi tạo future/promise sẽ làm giới hạn không còn phản ánh số thao tác đang chạy.

Semaphore thường nhẹ hơn một thread pool riêng khi chỉ cần giới hạn số lời gọi đồng thời. Tuy nhiên, nó không tự tạo worker hoặc queue riêng. Nếu caller giữ thread trong lúc chờ permit, cần đánh giá liệu thread của caller có trở thành điểm nghẽn hay không.

### 4.3 Connection pool riêng

Tách pool kết nối giúp một nhóm truy vấn không lấy hết kết nối của nhóm khác. Ví dụ, giao dịch ghi và báo cáo đọc có thể có pool riêng hoặc có quota riêng trên cùng pool.

Cần tính tổng kết nối từ tất cả instance. Nếu mỗi instance tạo một pool lớn, tổng số kết nối có thể vượt giới hạn của database dù từng pool riêng lẻ có vẻ hợp lý.

Cũng cần xét các tài nguyên liên quan: connection pool riêng không ngăn hai nhóm cạnh tranh CPU, I/O, lock hoặc buffer cache của cùng database. Bulkhead ở lớp ứng dụng chỉ giới hạn một phần contention; có thể cần quota truy vấn, workload group hoặc replica đọc riêng ở lớp dữ liệu.

### 4.4 Queue và worker riêng

Tách queue theo nhóm công việc giúp backlog của một nhóm không chặn consumer của nhóm khác. Mỗi queue nên có giới hạn chiều sâu, tuổi thông điệp tối đa, số worker và chính sách retry riêng.

Ví dụ:

- Queue giao dịch: dung lượng nhỏ, thời hạn xử lý chặt, cảnh báo sớm.
- Queue thông báo: có thể giữ công việc lâu hơn và xử lý theo tốc độ giới hạn.
- Queue báo cáo: giới hạn job đồng thời và có thể tạm dừng khi tài nguyên thấp.

Không chỉ giới hạn số thông điệp. Một queue chứa payload lớn có thể làm cạn bộ nhớ trước khi đạt giới hạn số lượng. Cần theo dõi cả dung lượng byte, oldest message age, retry và dead-letter.

### 4.5 Quota CPU, bộ nhớ và I/O

Ở cấp container, process hoặc nền tảng điều phối, có thể giới hạn CPU, memory, I/O hoặc số tiến trình cho workload. Điều này giảm khả năng tác vụ batch chiếm hết tài nguyên máy.

Quota cần đi cùng request/limit và capacity planning. Giới hạn quá thấp làm nhóm thường xuyên throttling; giới hạn quá cao không tạo được vùng bảo vệ. Nếu các container cùng chạy trên một node, cần xem xét tài nguyên node, eviction và khả năng chuyển workload khi node gặp vấn đề.

## 5. Phân bổ và tính kích thước tài nguyên

Bulkhead chỉ hữu ích khi phần tài nguyên được chia có đủ năng lực cho nhóm quan trọng và tổng mức cấp phát không vượt năng lực hệ thống. Việc đặt con số tùy ý có thể tạo ra một hệ thống nhiều pool nhưng vẫn quá tải.

### 5.1 Ước lượng concurrency

Với một nhóm tác vụ, có thể bắt đầu bằng định luật Little:

\[
L = \lambda W
\]

Trong đó:

- \(L\) là số công việc trung bình đang ở trong hệ thống;
- \(\lambda\) là tốc độ đến trung bình (công việc/giây);
- \(W\) là thời gian trung bình một công việc ở trong hệ thống (giây).

Ví dụ, nếu nhóm nhận trung bình 40 lời gọi/giây và mỗi lời gọi mất 0,2 giây, số lời gọi đang xử lý trung bình xấp xỉ:

\[
L = 40 \times 0,2 = 8
\]

Đây là ước lượng điểm bắt đầu, không phải kích thước pool cuối cùng. Phân bố latency, burst, retry, thời gian chờ dependency, mục tiêu p95/p99 và năng lực dự phòng đều ảnh hưởng đến mức đồng thời cần thiết.

### 5.2 Tính theo tổng năng lực

Khi có nhiều instance, tổng tài nguyên cấp phát phải được tính ở cấp hệ thống:

\[
C_{\text{total}} = \sum_{i=1}^{n} C_i
\]

Nếu mỗi instance có ba pool thread, hãy cộng giới hạn của tất cả pool trên tất cả instance rồi so sánh với CPU, bộ nhớ và giới hạn kết nối thực tế. Không nên coi giới hạn cục bộ là giới hạn toàn hệ thống.

Với database, cần tính tổng connection pool tối đa của mọi service replica, job worker và tác vụ quản trị. Phải để lại dung lượng cho kết nối vận hành, migration, health check và tình huống failover.

### 5.3 Dự phòng và phân bổ linh hoạt

Có thể dùng một trong các cách:

- **Cấp phát cứng:** mỗi nhóm có quota riêng. Dễ dự đoán và cô lập mạnh, nhưng có thể lãng phí khi một nhóm rảnh.
- **Cấp phát tối thiểu cộng phần chia sẻ:** bảo đảm nhóm thiết yếu có năng lực nền, phần còn lại được chia theo nhu cầu với giới hạn.
- **Pool chung có semaphore theo nhóm:** giảm số thread/pool nhưng vẫn giới hạn mức đồng thời từng nhóm. Cần xác minh pool chung không trở thành điểm nghẽn chung.
- **Quota động có trần:** thay đổi hạn mức theo tải hoặc chính sách, nhưng phải có giới hạn cứng, hysteresis và metric để tránh dao động liên tục.

Dù chọn cách nào, luôn xác định phần năng lực dành cho tác vụ thiết yếu khi nhóm khác đạt giới hạn. Cũng cần có headroom cho biến động tải và thao tác phục hồi; nếu tất cả tài nguyên được phân bổ hết trong điều kiện bình thường, một lần failover có thể làm cụm còn lại quá tải.

## 6. Hành vi khi bulkhead đầy

Khi một nhóm chạm giới hạn, hệ thống cần quyết định yêu cầu mới sẽ được xử lý thế nào. Một bulkhead tốt có chính sách từ chối hoặc trì hoãn rõ ràng.

Các lựa chọn thường gặp:

- **Fail fast:** từ chối ngay để caller không phải chờ và giữ tài nguyên.
- **Bounded queue:** đưa yêu cầu vào hàng đợi có giới hạn; khi đầy thì từ chối.
- **Fallback:** trả kết quả thay thế nếu nghiệp vụ cho phép, ví dụ bỏ gợi ý sản phẩm.
- **Defer:** ghi nhận công việc để xử lý sau, có thời hạn và cơ chế chống trùng.
- **Priority admission:** chỉ nhận công việc ưu tiên cao khi năng lực còn lại thấp.
- **Load shedding:** loại bỏ có chủ đích công việc ít quan trọng để bảo vệ luồng cốt lõi.

Không nên mặc định rằng chờ là an toàn. Một request nằm trong queue vẫn chiếm bộ nhớ, có thể hết hạn trước khi được xử lý và tạo độ trễ đầu cuối lớn. Nếu dùng queue, cần giới hạn số lượng, dung lượng, thời gian chờ và chính sách hết hạn.

Khi từ chối yêu cầu, cần trả tín hiệu có thể phân biệt với lỗi nghiệp vụ khác. Ví dụ, một mã lỗi quá tải có thể cho caller biết nên thử lại sau khoảng thời gian phù hợp. Tránh retry tức thì từ mọi client vì điều đó có thể tạo một đợt tải mới ngay khi pool vừa đầy.

## 7. Bulkhead phối hợp với các cơ chế bảo vệ khác

Bulkhead không thay thế các mẫu bảo vệ khác. Chúng xử lý những khía cạnh khác nhau và cần phối hợp để tránh biến một lỗi nhỏ thành sự cố diện rộng.

| Cơ chế | Vai trò | Quan hệ với bulkhead |
|---|---|---|
| Timeout | Giới hạn thời gian chờ một thao tác | Giải phóng tài nguyên nhanh hơn khi dependency không phản hồi |
| Circuit breaker | Ngừng gọi dependency đang lỗi trong một khoảng thời gian | Ngăn pool tiếp tục bị chiếm bởi lời gọi chắc chắn thất bại |
| Rate limiting | Giới hạn tốc độ yêu cầu | Giảm lượng công việc đi vào một nhóm trước khi pool cạn |
| Backpressure | Báo ngược cho upstream giảm tốc độ | Giúp điều chỉnh tải theo năng lực xử lý thực tế |
| Retry with backoff | Thử lại có khoảng chờ và giới hạn | Tránh retry dồn dập làm cạn quota của bulkhead |
| Load shedding | Loại bỏ công việc ít quan trọng khi quá tải | Bảo vệ phần năng lực dành cho tác vụ thiết yếu |

Ví dụ, một pool dành cho dịch vụ gợi ý có 6 slot. Dependency gợi ý bắt đầu timeout. Timeout giải phóng slot sau thời hạn; circuit breaker mở để ngừng các lời gọi tiếp theo; rate limiter giới hạn lưu lượng mới; bulkhead bảo đảm nhóm gợi ý không lấy slot của nhóm thanh toán. Nếu có fallback, hệ thống có thể bỏ gợi ý mà vẫn phục vụ trang sản phẩm.

Cần kiểm tra thứ tự các cơ chế. Nếu retry được thực hiện bên trong pool và mỗi lần thử giữ slot lâu, một yêu cầu logic có thể chiếm tài nguyên trong thời gian dài. Nếu retry nằm ngoài pool nhưng không có backoff, nhiều lần thử có thể liên tục tranh slot. Hãy xác định rõ retry budget, timeout tổng và timeout mỗi lần gọi.

## 8. Quan sát hiệu quả của bulkhead

Không thể đánh giá bulkhead chỉ bằng việc thấy nhiều pool trong cấu hình. Cần chứng minh ranh giới hoạt động khi một nhóm đạt giới hạn.

### 8.1 Metric ở cấp pool hoặc nhóm tác vụ

Theo dõi cho từng bulkhead:

- số slot hoặc worker đang sử dụng;
- số slot còn trống;
- số lần acquire thành công và thất bại;
- thời gian chờ lấy slot;
- queue depth và oldest item age;
- số request bị từ chối, fallback hoặc defer;
- thời gian xử lý và tỷ lệ lỗi;
- số tác vụ đang chạy quá thời hạn;
- tỷ lệ retry và cancellation.

### 8.2 Metric ở cấp toàn hệ thống

Đồng thời theo dõi:

- tỷ lệ hoàn tất hành trình thiết yếu;
- p95/p99 latency của từng hành trình;
- CPU, memory, thread và connection toàn cụm;
- throughput theo từng loại tác vụ;
- mức sử dụng database, lock wait và I/O;
- số công việc tồn, số bản ghi chưa đối soát;
- SLI/SLO trước, trong và sau khi một bulkhead bị bão hòa.

Một nhóm có thể giữ được số slot trong giới hạn nhưng queue của nó vẫn tăng không ngừng. Do đó, cần nhìn cả concurrency và tốc độ xử lý. Nếu arrival rate cao hơn completion rate kéo dài, queue sẽ tích tụ dù bulkhead đang ngăn tác vụ chiếm tài nguyên nhóm khác.

### 8.3 Dashboard so sánh nhóm bị tác động và nhóm đối chứng

Một dashboard hữu ích đặt các nhóm cạnh nhau:

| Chỉ số | Nhóm bị fault | Nhóm không bị fault |
|---|---|---|
| Slot đang dùng | Có thể đạt giới hạn | Nằm trong vùng bình thường |
| Request bị từ chối | Tăng theo chính sách | Không tăng bất thường |
| p95/p99 | Có thể tăng trong nhóm | Nằm trong SLO |
| Throughput | Suy giảm có giới hạn | Duy trì mức mục tiêu |
| Tài nguyên dùng chung | Không bị chiếm hết | Còn headroom cho tác vụ thiết yếu |
| Kết quả nghiệp vụ | Có trạng thái lỗi/fallback rõ | Hành trình vẫn hoàn tất |

Đây là cách kiểm chứng isolation: nhóm chịu fault có thể suy giảm, nhưng nhóm đối chứng tiếp tục hoạt động trong giới hạn.

## 9. Thiết kế kịch bản kiểm thử bulkhead

Một bài kiểm thử cần nêu giả thuyết, nhóm chịu tác động, nhóm đối chứng, tải nền, tín hiệu quan sát và tiêu chí dừng. Bắt đầu với một ranh giới và một dạng lỗi, sau đó mới mở rộng nếu cần.

### 9.1 Kiểm tra một dependency bị chậm

**Giả thuyết:** khi dependency gợi ý phản hồi chậm, pool gợi ý sẽ đạt giới hạn và từ chối hoặc dùng fallback; pool thanh toán vẫn có năng lực để hoàn thành giao dịch.

Các bước:

1. Đo baseline của hai nhóm tác vụ và toàn hệ thống.
2. Duy trì tải đại diện cho cả gợi ý và thanh toán.
3. Làm chậm dependency gợi ý trong phạm vi đã chọn.
4. Theo dõi số slot, thời gian chờ, timeout và request bị từ chối của pool gợi ý.
5. Xác nhận pool thanh toán còn slot, latency và tỷ lệ hoàn tất nằm trong SLO.
6. Gỡ fault, theo dõi pool gợi ý phục hồi và backlog được xử lý theo chính sách.

### 9.2 Kiểm tra queue của tác vụ nền đầy

**Giả thuyết:** khi consumer thông báo bị chậm, queue thông báo sẽ đạt giới hạn; giao dịch đặt hàng vẫn được ghi nhận và queue không chiếm worker của giao dịch.

Các bước:

1. Ghi nhận tốc độ publish/consume và tuổi thông điệp.
2. Giảm tốc độ consumer hoặc mô phỏng dependency thông báo chậm.
3. Tăng tải đặt hàng ở mức đại diện.
4. Xác minh queue thông báo có bounded capacity và chính sách defer/reject rõ ràng.
5. Xác nhận worker xử lý đơn và SLI đặt hàng không bị ảnh hưởng vượt giới hạn.
6. Phục hồi consumer, quan sát backlog drain và đối soát thông điệp.

### 9.3 Kiểm tra một tenant gây tải bất thường

**Giả thuyết:** một tenant gửi tải vượt quota sẽ bị giới hạn trong phần tài nguyên của tenant đó; tenant khác vẫn được phục vụ.

Các bước:

1. Tạo lưu lượng nền từ nhiều tenant thử nghiệm.
2. Tăng tải riêng tenant mục tiêu.
3. Theo dõi quota, request bị giới hạn và latency theo tenant.
4. Xác minh tenant đối chứng giữ tỷ lệ hoàn tất và p95/p99 trong mục tiêu.
5. Giảm tải tenant mục tiêu và kiểm tra quota được giải phóng.
6. Đối soát không có dữ liệu chéo tenant hoặc request bị xử lý nhầm phạm vi.

### 9.4 Kiểm tra pool cạn và phục hồi

Chủ động đưa một pool đến giới hạn bằng tải hoặc fault có kiểm soát. Xác minh:

- yêu cầu mới nhận đúng hành vi từ chối hoặc fallback;
- số thread/connection của nhóm không vượt giới hạn;
- nhóm khác còn tài nguyên;
- queue không tăng vô hạn;
- timeout và cancellation giải phóng slot;
- sau khi bỏ fault, slot được giải phóng và throughput trở lại;
- không có permit bị mất, tác vụ treo hoặc request xử lý hai lần.

### 9.5 Soak test với nhiều nhóm tác vụ

Duy trì tải dài hạn để kiểm tra liệu ranh giới cô lập có còn đúng sau nhiều giờ. Theo dõi số pool, thread, connection, queue và tài nguyên sau mỗi chu kỳ. Một bulkhead có thể hoạt động trong bài thử ngắn nhưng gặp lỗi tích lũy do permit không được giải phóng hoặc worker bị giữ lại sau exception.

## 10. Ví dụ tổng hợp: bảo vệ hành trình đặt hàng

Giả sử một ứng dụng có bốn nhóm công việc:

- đặt hàng và thanh toán;
- tra cứu trạng thái;
- gợi ý sản phẩm;
- báo cáo và tổng hợp.

Nếu tất cả dùng chung một executor và connection pool, báo cáo lớn có thể làm cạn tài nguyên và khiến đặt hàng chậm. Thiết kế bulkhead có thể tách executor theo nhóm, giới hạn concurrency và áp dụng chính sách khi pool đầy.

~~~text
                    Incoming requests
                           |
                    Request router
                           |
          +----------------+----------------+
          |                |                |
       Orders           Search         Recommendations
      pool/quota       pool/quota         pool/quota
          |                |                |
    Order database    Read service      Suggestion service
          |
      Event queue
          |
    Background workers
          |
    Reporting queue
~~~

Bảng ví dụ phân bổ:

| Nhóm | Cơ chế cô lập | Chính sách khi đầy | Kết quả cần bảo vệ |
|---|---|---|---|
| Đặt hàng/thanh toán | Executor và connection quota riêng | Từ chối có kiểm soát khi hết năng lực | Giao dịch có trạng thái xác định |
| Tra cứu | Pool riêng hoặc semaphore | Giới hạn chờ, có thể trả trạng thái thử lại | Không bị báo cáo chiếm toàn bộ thread |
| Gợi ý | Pool nhỏ, timeout, fallback | Bỏ gợi ý hoặc trả nội dung mặc định | Không ảnh hưởng đặt hàng |
| Báo cáo | Queue và worker riêng | Defer khi queue đạt giới hạn | Không chiếm worker giao dịch |

Trong thử nghiệm, nhóm làm chậm dịch vụ gợi ý và tăng khối lượng báo cáo. Dấu hiệu thành công không phải tất cả request đều thành công: gợi ý có thể trả fallback và báo cáo có thể được trì hoãn. Điều cần chứng minh là đặt hàng và thanh toán vẫn nằm trong SLO, tài nguyên của nhóm này không bị chiếm bởi nhóm khác và dữ liệu được xử lý đúng khi các nhóm phục hồi.

Sau khi bỏ fault, kiểm tra queue báo cáo và thông báo được drain trong thời hạn, pool trả lại đủ slot, connection không bị rò rỉ và không có tác vụ bị thực hiện trùng. Nếu nhóm đặt hàng vẫn chậm dù pool riêng còn slot, cần điều tra tài nguyên dùng chung như database, CPU hoặc network; bulkhead ở lớp ứng dụng không bảo vệ được mọi loại contention.

## 11. Các lỗi thiết kế bulkhead thường gặp

- **Chia pool nhưng vẫn dùng tài nguyên chung không giới hạn:** các pool có thể độc lập ở thread nhưng cùng làm cạn database connection hoặc CPU. Cần xét toàn bộ chuỗi tài nguyên.
- **Queue quá lớn:** yêu cầu không bị từ chối nhưng chờ lâu, giữ bộ nhớ và hết hạn trước khi xử lý. Đặt giới hạn chiều sâu, dung lượng và tuổi.
- **Pool quá nhỏ:** từ chối cả tải bình thường, gây giảm throughput không cần thiết. Đo tải và thời gian xử lý trước khi chọn quota.
- **Pool quá lớn:** nhiều pool cộng lại vượt năng lực máy hoặc database. Tính tổng giới hạn trên tất cả instance.
- **Không giải phóng permit:** exception, cancellation hoặc xử lý bất đồng bộ làm slot bị giữ mãi. Dùng cấu trúc bảo đảm giải phóng và kiểm thử các đường lỗi.
- **Retry không giới hạn:** caller liên tục thử lại khi pool đầy, làm tải tăng thêm. Giới hạn retry, backoff và ngân sách thử lại.
- **Thiếu timeout:** một tác vụ có thể giữ slot vô thời hạn khi dependency không phản hồi. Đặt timeout phù hợp với thời gian nghiệp vụ cho phép.
- **Không có chính sách ưu tiên:** công việc ít quan trọng vẫn lấy hết quota trước tác vụ thiết yếu. Xác định admission policy và phần năng lực dự phòng.
- **Chỉ kiểm tra nhóm bị lỗi:** không đo nhóm đối chứng nên không chứng minh được khả năng cô lập. Theo dõi cả hai phía và SLI toàn hệ thống.
- **Không kiểm tra sau phục hồi:** pool có thể vẫn bị rò rỉ permit hoặc backlog không được xử lý. Xác minh drain, tài nguyên và dữ liệu sau fault.
- **Quá nhiều ranh giới:** nhiều pool nhỏ làm tăng chi phí vận hành và gây phân mảnh năng lực. Chỉ tạo ranh giới có lý do và metric chứng minh.

## 12. Tiêu chí đánh giá và bằng chứng

Trước khi chạy, hãy thống nhất điều kiện đạt. Ví dụ, khi pool gợi ý bị bão hòa:

- số slot của pool gợi ý không vượt giới hạn;
- request gợi ý mới nhận fallback hoặc từ chối theo chính sách;
- pool đặt hàng còn năng lực đã cam kết;
- tỷ lệ hoàn tất và p95/p99 của hành trình đặt hàng vẫn trong SLO;
- CPU, connection pool và queue dùng chung không vượt ngưỡng an toàn;
- sau khi dependency phục hồi, pool gợi ý giải phóng slot và backlog giảm theo thời hạn;
- dữ liệu và kết quả nghiệp vụ không bị mất hoặc nhân đôi.

Không dùng một bộ số liệu chung cho mọi sản phẩm. Các giới hạn phải gắn với tải dự kiến, năng lực hạ tầng, mức dự phòng và hậu quả nghiệp vụ.

Hồ sơ bằng chứng nên bao gồm:

| Nhóm | Nội dung |
|---|---|
| Cấu hình | Ranh giới bulkhead, quota, pool size, queue capacity, timeout và rejection policy |
| Tải | Offered rate, concurrency, tỷ lệ hành trình và dữ liệu thử |
| Fault | Dependency hoặc nhóm bị tác động, thời điểm bắt đầu/kết thúc, scope |
| Tài nguyên | Thread, connection, CPU, memory, queue depth và oldest age |
| Chất lượng dịch vụ | SLI/SLO, p95/p99, tỷ lệ lỗi và fallback |
| Đối chứng | Metric của nhóm không bị fault và hành trình thiết yếu |
| Phục hồi | Thời gian giải phóng slot, drain queue, kết quả probe và đối soát |
| Kết luận | Tiêu chí đạt/trượt, giới hạn phép thử và hành động tiếp theo |

Khi cần xác định nguyên nhân, nối metric với trace và log bằng run ID, request ID hoặc trace ID. Ghi lại thời điểm pool đạt giới hạn, thời điểm bắt đầu từ chối, thời điểm fault được gỡ và thời điểm nhóm đối chứng trở về trạng thái bình thường.

## 13. Checklist hoàn tất

Trước khi kết luận bulkhead hoạt động đúng, hãy xác nhận:

- [ ] Đã xác định nhóm tác vụ, dependency hoặc tenant cần cô lập và lý do nghiệp vụ.
- [ ] Mỗi nhóm có giới hạn tài nguyên, queue và thời gian chờ rõ ràng.
- [ ] Tổng thread, connection, worker và quota không vượt năng lực toàn hệ thống.
- [ ] Có hành vi từ chối, fallback hoặc defer khi nhóm đạt giới hạn.
- [ ] Timeout, retry, backpressure và circuit breaker phối hợp đúng chính sách.
- [ ] Có metric cho từng bulkhead và SLI ở cấp hành trình.
- [ ] Có nhóm đối chứng để xác minh phạm vi ảnh hưởng được giới hạn.
- [ ] Đã thử pool cạn, dependency chậm, backlog, tenant tải cao và đường phục hồi phù hợp.
- [ ] Tải dài hạn xác minh permit, connection và worker được giải phóng.
- [ ] Sau fault, backlog được drain và dữ liệu được đối soát.
- [ ] Bằng chứng ghi lại cấu hình, tải, fault, metric, trace và thời điểm phục hồi.
- [ ] Kết luận dựa trên tiêu chí đã thống nhất và nêu rõ giới hạn còn lại.

## Kết luận

Bulkhead chia tài nguyên thành các nhóm có giới hạn để một tác vụ chậm hoặc quá tải không chiếm hết năng lực của các tác vụ khác. Thiết kế tốt bắt đầu từ ranh giới nghiệp vụ và failure domain, sau đó xác định pool, semaphore, queue, quota, timeout và chính sách từ chối phù hợp. Kiểm thử cần làm bão hòa có kiểm soát một nhóm, đo nhóm đối chứng và xác minh cả quá trình phục hồi. Khi SLI của chức năng thiết yếu vẫn được bảo vệ, tài nguyên không vượt giới hạn và dữ liệu được xử lý đúng sau fault, nhóm có bằng chứng rằng bulkhead đang giới hạn được phạm vi ảnh hưởng như mong đợi.

