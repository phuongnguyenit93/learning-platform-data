# Giảm công việc lặp lại bằng batching và tái sử dụng kết quả

CPU thường bị tiêu tốn vào những thao tác nhỏ lặp đi lặp lại: gửi từng bản ghi qua một API, tính lại cùng một biểu thức, đọc lại cùng một dữ liệu, tạo lại cùng một cấu trúc hoặc thực hiện nhiều lần chuyển đổi giống nhau. Mỗi thao tác riêng lẻ có thể rẻ, nhưng chi phí gọi hàm, điều phối, đồng bộ, truy cập bộ nhớ và giao tiếp với hệ thống khác sẽ cộng dồn khi số lượng công việc tăng.

Hai kỹ thuật quan trọng để giảm phần chi phí lặp lại là **batching** và **tái sử dụng kết quả**. Batching gom nhiều đơn vị công việc thành một lượt xử lý để chia sẻ chi phí cố định. Tái sử dụng kết quả giữ lại kết quả đã tính hoặc đã lấy được để những lần cần sau không phải thực hiện lại toàn bộ công việc. Cả hai kỹ thuật đều có thể giảm CPU, nhưng cần kiểm soát kích thước lô, độ trễ, tính nhất quán, bộ nhớ và hành vi khi lỗi.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, các kỹ thuật này giúp giảm CPU time trên mỗi đơn vị công việc, giảm số lần gọi phụ thuộc ngoài, hạn chế allocation không cần thiết và cải thiện thông lượng trong ngân sách tài nguyên đã định.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận diện chi phí cố định và chi phí biến đổi trong một đơn vị công việc.
- Giải thích cách batching phân bổ chi phí cố định cho nhiều đơn vị.
- Chọn kích thước lô và thời gian chờ phù hợp với thông lượng, độ trễ và giới hạn bộ nhớ.
- Áp dụng bulk operations cho JDBC, API, message và xử lý dữ liệu.
- Nhận diện phép tính hoặc dữ liệu có thể tái sử dụng an toàn.
- Chọn phạm vi reuse: trong một phép xử lý, trong một request hoặc giữa nhiều request.
- Thiết kế cache/memoization với key chính xác, giới hạn dung lượng và chính sách invalidation.
- Kiểm soát tính đồng thời, cache stampede, lỗi từng phần và thứ tự xử lý.
- Đo hiệu quả bằng CPU time trên mỗi đơn vị, throughput, latency, allocation và cache hit ratio.

## 1. Nhận diện công việc đang bị lặp lại

Trước khi tối ưu, hãy tìm phần công việc thực sự lặp lại và xác định nó lặp ở đâu. Một thao tác có thể lặp theo từng bản ghi, theo từng request, theo từng message hoặc theo từng instance.

Các dạng thường gặp:

| Dạng lặp | Ví dụ | Chi phí có thể giảm |
|---|---|---|
| Gọi từng phần tử | Gửi một HTTP request cho mỗi bản ghi | Chi phí gọi mạng, serialize, xác thực và điều phối |
| Truy vấn lặp | Mỗi dòng đơn hàng lại truy vấn cùng thông tin khách hàng | CPU xử lý query, network round trip và DB work |
| Tính lại cùng đầu vào | Tính thuế suất hoặc quyền truy cập giống nhau nhiều lần | CPU cho phép tính và tạo đối tượng trung gian |
| Chuyển đổi lặp | Parse cùng cấu hình hoặc mẫu dữ liệu trong mỗi request | CPU parse, allocation và GC |
| Đồng bộ từng phần tử | Mỗi phần tử lại lấy lock hoặc ghi log riêng | Chi phí lock, context switching và logging |
| Tạo cấu trúc giống nhau | Tạo lại formatter, parser hoặc metadata bất biến | CPU khởi tạo và allocation |
| Tìm kiếm tuyến tính lặp | Quét cùng danh sách để tìm một khóa nhiều lần | Số phép so sánh và truy cập bộ nhớ |

Không phải mọi thao tác giống nhau đều có thể gộp hoặc tái sử dụng. Cần phân biệt:

- **Công việc thuần và xác định:** cùng đầu vào, cùng phiên bản quy tắc và cùng ngữ cảnh luôn cho cùng kết quả. Đây là ứng viên tốt cho memoization.
- **Công việc phụ thuộc trạng thái:** kết quả thay đổi theo dữ liệu, thời gian, người dùng, quyền hoặc cấu hình. Chỉ reuse khi key và chính sách hiệu lực bao phủ đủ các yếu tố đó.
- **Công việc có side effect:** gửi thanh toán, ghi giao dịch, phát sự kiện hoặc tăng bộ đếm. Không được bỏ qua lần thực thi chỉ vì đầu vào giống nhau, trừ khi nghiệp vụ có cơ chế idempotency và deduplication được thiết kế rõ.

### 1.1. Tách chi phí cố định và chi phí theo phần tử

Một lượt xử lý thường có hai nhóm chi phí:

- **Chi phí cố định:** thiết lập kết nối, khởi tạo context, parse header, kiểm tra quyền chung, tạo transaction hoặc thực hiện một lần gọi API.
- **Chi phí biến đổi:** xử lý từng phần tử, tính toán theo từng bản ghi, kiểm tra từng giá trị hoặc ghi từng kết quả.

Gọi F là chi phí cố định của một lượt, V là chi phí biến đổi trung bình trên mỗi phần tử, n là số phần tử. Nếu xử lý riêng từng phần tử, chi phí gần đúng là:

**C riêng lẻ = n × (F + V)**

Nếu gom n phần tử vào một lô và chia sẻ chi phí cố định:

**C theo lô = F + n × V + B(n)**

Trong đó B(n) là chi phí bổ sung để tạo, quản lý và xử lý lô. Chi phí trung bình mỗi phần tử là:

**C mỗi phần tử = V + (F + B(n)) / n**

Khi n tăng, phần chi phí cố định phân bổ cho mỗi phần tử có thể giảm. Tuy nhiên, B(n) cũng có thể tăng do cấp phát buffer lớn, copy dữ liệu, giữ bộ nhớ lâu, xử lý kết quả hoặc retry một lô lớn. Vì vậy, lô lớn hơn không luôn tốt hơn.

## 2. Batching là gì?

**Batching** là gom nhiều đơn vị công việc độc lập hoặc có thể xử lý cùng nhau thành một nhóm, sau đó thực hiện một lượt xử lý chung. Thay vì gọi hàm, gửi request, ghi dữ liệu hoặc đồng bộ từng phần tử, hệ thống chuyển một tập phần tử trong một thao tác.

Ví dụ:

- Ghi 500 bản ghi bằng một số lệnh batch thay vì 500 lần round trip.
- Gửi một request chứa danh sách ID thay vì gọi endpoint tra cứu từng ID.
- Đưa nhiều message vào một lần poll hoặc một lần commit offset.
- Tính tổng, đếm hoặc phân nhóm một tập dữ liệu trong một lượt quét.
- Gom log hoặc metric trước khi flush ra sink.

Batching giảm số lần đi qua các tầng xử lý. Nó đặc biệt hữu ích khi chi phí cố định của mỗi lần gọi lớn so với chi phí xử lý từng phần tử.

### 2.1. Những chi phí batching có thể giảm

Batching có thể giảm:

- Số lần gọi hàm hoặc đi qua ranh giới module.
- Số network round trip và lần thiết lập request.
- Số lần parse header, xác thực chung hoặc kiểm tra metadata.
- Số lần lấy connection, mở transaction hoặc flush buffer.
- Số lần lock/unlock hoặc đồng bộ giữa thread.
- Số lần ghi log, gửi metric hoặc cập nhật trạng thái chung.
- Số đối tượng trung gian được tạo cho mỗi đơn vị công việc.

Batching không tự động làm giảm số phép tính cần thực hiện trên từng phần tử. Nếu mỗi bản ghi vẫn phải chạy cùng một thuật toán phức tạp, lợi ích chủ yếu đến từ việc giảm overhead bao quanh các phép tính đó.

### 2.2. Batching trong xử lý CPU

Với xử lý dữ liệu trong bộ nhớ, có thể gom phần tử để:

- Quét mảng hoặc danh sách một lần thay vì nhiều lần.
- Tính nhiều kết quả trong cùng một vòng lặp.
- Tái sử dụng biến tạm và buffer theo phạm vi lô.
- Gom cập nhật vào cấu trúc cục bộ rồi hợp nhất một lần.
- Giảm số lần gọi lock hoặc cập nhật bộ đếm dùng chung.

Ví dụ, nếu cần tổng hợp số lượng và giá trị của các đơn hàng, hãy tính cả hai trong một lượt:

~~~java
long totalQuantity = 0;
long totalAmount = 0;

for (Order order : orders) {
    totalQuantity += order.quantity();
    totalAmount += order.amountInMinorUnits();
}
~~~

Nếu viết hai vòng lặp riêng, chương trình phải duyệt cùng tập dữ liệu hai lần. Gộp hai phép tổng hợp vào một lượt giúp giảm số lần đọc cấu trúc dữ liệu và cải thiện locality. Chỉ nên gộp khi các phép tính có thể thực hiện độc lập trong cùng một lần duyệt và không làm code khó hiểu hơn đáng kể.

### 2.3. Batching trong JDBC

Với JDBC, PreparedStatement hỗ trợ addBatch() và executeBatch(). Thay vì gửi từng lệnh insert riêng lẻ, ứng dụng có thể gom nhiều lệnh tương tự vào một batch. Điều này giảm số lần trao đổi giữa ứng dụng và database, đồng thời cho phép driver tối ưu việc gửi lệnh.

~~~java
public void insertOrders(
        DataSource dataSource,
        List<Order> orders,
        int batchSize) throws SQLException {

    if (batchSize <= 0) {
        throw new IllegalArgumentException("batchSize must be positive");
    }

    String sql = "insert into orders(id, customer_id, amount) values (?, ?, ?)";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {

        connection.setAutoCommit(false);

        try {
            int pending = 0;

            for (Order order : orders) {
                statement.setLong(1, order.id());
                statement.setLong(2, order.customerId());
                statement.setLong(3, order.amountInMinorUnits());
                statement.addBatch();
                pending++;

                if (pending == batchSize) {
                    statement.executeBatch();
                    statement.clearBatch();
                    pending = 0;
                }
            }

            if (pending > 0) {
                statement.executeBatch();
                statement.clearBatch();
            }

            connection.commit();
        } catch (SQLException | RuntimeException failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
~~~

Ví dụ dùng một transaction cho toàn bộ danh sách để minh họa batching và rollback. Với danh sách rất lớn, một transaction kéo dài có thể giữ lock, log và connection quá lâu. Có thể chia thành nhiều transaction theo lô nếu nghiệp vụ cho phép, nhưng khi đó cần chấp nhận rằng các lô trước có thể đã commit nếu lô sau thất bại. Cũng cần kiểm tra cách driver báo update counts, batch failure và khả năng hỗ trợ batch thực tế. Nếu DataSource trả lease từ connection pool, hãy xác nhận pool khôi phục trạng thái transaction và auto-commit khi connection được trả về; với connection được giữ qua nhiều phạm vi xử lý, ứng dụng phải khôi phục trạng thái ban đầu theo hợp đồng của pool.

### 2.4. Batching qua API hoặc message

Nếu một API hỗ trợ nhận danh sách ID, hãy cân nhắc gọi một lần cho cả nhóm thay vì gửi từng ID. Với message broker, một lần poll có thể trả nhiều message; consumer có thể parse và xử lý chúng theo lô, sau đó xác nhận offset theo semantics của broker.

Batch API cần định nghĩa:

- Kích thước tối đa của request hoặc message batch.
- Kết quả theo từng phần tử hay chỉ một kết quả chung.
- Cách xử lý khi một phần tử không hợp lệ.
- Thứ tự xử lý và thứ tự trả kết quả.
- Chính sách retry khi một phần lô thất bại.
- Tính idempotent khi client gửi lại cả lô.

Không nên giả định một lỗi trong batch có nghĩa mọi phần tử đều thất bại. Một số hệ thống xử lý một phần thành công; một số hệ thống rollback toàn bộ. Caller phải hiểu rõ hợp đồng để tránh ghi trùng hoặc bỏ sót dữ liệu.

## 3. Chọn kích thước lô và thời gian gom

Kích thước lô ảnh hưởng trực tiếp đến CPU, bộ nhớ và độ trễ. Lô quá nhỏ không chia sẻ được nhiều chi phí cố định. Lô quá lớn có thể làm tăng allocation, thời gian xử lý một lượt, queueing delay, lock duration và chi phí retry.

### 3.1. Hai điều kiện flush phổ biến

Trong hệ thống gom công việc liên tục, thường dùng hai điều kiện:

1. Flush khi số phần tử đạt batch size tối đa.
2. Flush khi thời gian chờ từ phần tử đầu tiên đạt max wait.

Kết hợp hai điều kiện giúp tránh hai thái cực: lô không bao giờ đầy khi traffic thấp, hoặc lô chờ quá lâu mới được xử lý. Ví dụ, hệ thống có thể flush khi đủ 100 message hoặc khi message đầu tiên đã chờ 20 ms, tùy điều kiện nào đến trước. Con số thực tế phải được chọn từ SLO và số đo của hệ thống.

### 3.2. Giới hạn theo byte

Chỉ giới hạn số phần tử là chưa đủ nếu kích thước payload thay đổi lớn. Một batch gồm 100 ID nhỏ khác nhiều so với 100 payload chứa tài liệu lớn.

Nên cân nhắc đồng thời:

- Số phần tử tối đa.
- Tổng số byte tối đa.
- Thời gian chờ tối đa.
- Số batch đang xử lý đồng thời.
- Số byte đang chờ trong queue.

Giới hạn theo byte giúp tránh một batch có ít phần tử nhưng chiếm quá nhiều heap hoặc direct memory.

### 3.3. Đánh đổi giữa CPU và latency

Batching thường giảm overhead trên mỗi phần tử nhưng có thể tăng thời gian chờ để gom đủ lô. Với công việc tương tác cần phản hồi nhanh, thời gian gom lô phải nằm trong ngân sách latency. Với batch job chạy nền, có thể ưu tiên thông lượng và kích thước lô lớn hơn nếu deadline cho phép.

Không đánh giá batching chỉ bằng CPU utilization. Cần xem đồng thời:

- CPU time trên mỗi phần tử hoàn tất.
- Throughput của batch và throughput của từng phần tử.
- p50, p95, p99 end-to-end latency.
- Thời gian chờ trong buffer trước khi batch bắt đầu.
- Heap, off-heap và số byte đang chờ.
- Tỷ lệ batch lỗi, retry và thời gian phục hồi.

### 3.4. Giới hạn concurrency

Nếu mỗi batch tiêu thụ nhiều CPU hoặc bộ nhớ, chạy quá nhiều batch cùng lúc có thể làm hệ thống quá tải. Hãy giới hạn số batch đang chạy và số byte đang được giữ trong các batch đó. Queue cần có giới hạn và hành vi rõ ràng khi đầy: backpressure, từ chối, ghi bền vững hoặc drop theo chính sách nghiệp vụ.

Một batch lớn chạy đồng thời với nhiều batch khác có thể tạo ra đỉnh CPU và heap cao hơn nhiều so với mức trung bình. Kiểm thử phải bao gồm tình huống nhiều batch bắt đầu gần cùng thời điểm.

## 4. Xử lý lỗi, retry và thứ tự trong batching

Batching thay đổi đơn vị xử lý lỗi. Khi từng phần tử được gửi riêng, caller dễ biết request nào thất bại. Khi nhiều phần tử nằm trong một batch, cần hiểu hệ thống xử lý lỗi ở cấp batch hay cấp phần tử.

### 4.1. Batch thành công một phần

Một số API trả về kết quả riêng cho từng phần tử. Ví dụ, JDBC executeBatch() trả về mảng update counts và có thể ném BatchUpdateException chứa kết quả đã thực hiện trước khi lỗi. Không được diễn giải mọi batch exception thành rollback tự động nếu transaction hoặc driver không đảm bảo điều đó.

Hãy xác định:

- Phần tử nào đã thành công?
- Phần tử nào chưa được xử lý?
- Có thể retry phần thất bại mà không tạo tác dụng phụ trùng lặp không?
- Có cần lưu kết quả từng phần tử để tiếp tục từ điểm lỗi không?

### 4.2. Idempotency và deduplication

Nếu retry cả batch, các phần tử đã thành công có thể bị thực thi lại. Với thao tác ghi hoặc phát sự kiện, nên có khóa idempotency hoặc cơ chế deduplication ở nơi nhận. Khóa phải đại diện cho một thao tác nghiệp vụ duy nhất và được lưu đủ lâu để bao phủ cửa sổ retry.

Không dùng cache kết quả thuần túy để bỏ qua side effect. Ví dụ, hai yêu cầu tạo đơn hàng có payload giống nhau chưa chắc là cùng một thao tác nghiệp vụ. Chỉ loại bỏ thao tác trùng khi có định danh nghiệp vụ hoặc idempotency key được xác định rõ.

### 4.3. Thứ tự và tính cô lập

Gom lô có thể làm thay đổi thứ tự hoàn tất nếu nhiều batch chạy song song. Nếu nghiệp vụ yêu cầu thứ tự theo khách hàng, tài khoản hoặc partition, cần giữ thứ tự trong phạm vi khóa đó. Không khóa toàn hệ thống nếu chỉ một nhóm dữ liệu cần thứ tự; có thể phân batch theo key để vừa bảo toàn thứ tự cục bộ vừa xử lý song song giữa các nhóm độc lập.

## 5. Tái sử dụng kết quả là gì?

**Tái sử dụng kết quả** là giữ một giá trị đã được tính hoặc lấy từ nguồn để dùng lại khi gặp cùng nhu cầu, thay vì thực hiện lại công việc. Cách triển khai có thể là:

- Lưu biến hoặc kết quả trung gian trong phạm vi một vòng lặp.
- Tính một lần trong một request rồi chia sẻ cho các bước tiếp theo.
- Dùng memoization cho hàm xác định.
- Dùng cache có giới hạn để phục vụ nhiều request.
- Tiền tính dữ liệu hoặc bảng tra cứu khi dữ liệu nguồn thay đổi ít.
- Gộp các yêu cầu trùng nhau đang chạy đồng thời để chỉ thực hiện một lần.

Tái sử dụng có thể tiết kiệm CPU, I/O và allocation. Đổi lại, hệ thống phải trả chi phí lưu giữ, tra cứu, đồng bộ, invalidation và xử lý dữ liệu cũ.

### 5.1. Reuse trong phạm vi một lần xử lý

Đây thường là phạm vi an toàn và đơn giản nhất. Nếu một request cần cùng thông tin khách hàng ở nhiều bước, hãy lấy một lần rồi truyền kết quả xuống các bước đó thay vì truy vấn lặp lại.

~~~java
Customer customer = customerRepository.findById(order.customerId());

validateOrder(order, customer);
calculateDiscount(order, customer);
buildReceipt(order, customer);
~~~

Trong ví dụ, cùng một đối tượng Customer được dùng cho nhiều bước trong một request. Nếu dữ liệu cần nhất quán trong toàn bộ thao tác, việc giữ một snapshot cũng giúp các bước không đọc các phiên bản khác nhau. Tuy nhiên, nếu dữ liệu có thể thay đổi trong lúc xử lý và yêu cầu đọc mới nhất ở từng bước, cần chọn transaction hoặc chính sách nhất quán phù hợp.

### 5.2. Memoization cho hàm thuần

Memoization lưu kết quả theo đầu vào của một hàm. Nó phù hợp nhất với hàm:

- Có cùng kết quả cho cùng bộ đầu vào.
- Không tạo side effect.
- Không phụ thuộc vào thời gian hiện tại, trạng thái toàn cục hoặc dữ liệu thay đổi mà key không thể hiện.
- Có kết quả đủ nhỏ hoặc đủ giá trị để lưu.

Ví dụ, một hàm chuyển mã tiền tệ sang nhóm hiển thị hoặc phân loại một cấu hình bất biến có thể được memoize nếu quy tắc và phiên bản dữ liệu được cố định.

~~~java
private final Map<String, TaxRule> rulesByRegion = new ConcurrentHashMap<>();

public TaxRule ruleFor(String regionCode) {
    String key = normalizeRegion(regionCode);
    return rulesByRegion.computeIfAbsent(key, this::loadTaxRule);
}
~~~

Ví dụ này giả định tập region code hữu hạn, quy tắc ổn định trong vòng đời ứng dụng và loadTaxRule có thể gọi trong mapping function. Nếu hàm tải có thể block lâu, cần đánh giá ảnh hưởng của việc tính toán trong computeIfAbsent và cân nhắc cache chuyên dụng hoặc cơ chế single-flight. Với dữ liệu thay đổi, phải có phiên bản key, TTL hoặc invalidation.

Không dùng ConcurrentHashMap không giới hạn làm cache toàn cục cho đầu vào tùy ý. Số key có thể tăng theo traffic, khiến cache chiếm heap liên tục.

### 5.3. Cache cho dữ liệu dùng chung

Cache giữ dữ liệu để nhiều request có thể dùng lại. Một cache cần xác định:

- Key đại diện chính xác cho dữ liệu.
- Nguồn dữ liệu có thẩm quyền.
- TTL hoặc điều kiện invalidation.
- Giới hạn số phần tử hoặc dung lượng byte.
- Hành vi khi cache miss hoặc cache lỗi.
- Chính sách khi dữ liệu cũ không được chấp nhận.

Cache có thể đặt trong tiến trình để truy cập nhanh, hoặc dùng hệ thống phân tán để chia sẻ giữa nhiều instance. Cache local giảm network overhead nhưng mỗi instance có bản sao riêng và có thể lệch nhau. Cache phân tán chia sẻ tốt hơn nhưng mỗi lần truy cập có chi phí mạng, serialization và phụ thuộc ngoài.

Chọn vị trí cache theo tổng chi phí và yêu cầu nhất quán, không chỉ theo tốc độ tra cứu.

## 6. Thiết kế cache đúng và có giới hạn

Cache chỉ có ích nếu hit rate đủ cao, lookup rẻ và kết quả còn hợp lệ. Một cache có hit rate cao nhưng trả dữ liệu sai hoặc giữ quá nhiều heap là một tối ưu không đạt yêu cầu.

### 6.1. Thiết kế key chính xác

Key phải chứa mọi yếu tố có thể làm thay đổi kết quả. Ví dụ, kết quả tính giá có thể phụ thuộc vào:

- Mã sản phẩm.
- Số lượng.
- Khu vực giao hàng.
- Loại khách hàng.
- Đồng tiền.
- Phiên bản bảng giá hoặc thời điểm hiệu lực.

Nếu bỏ khu vực hoặc loại khách hàng khỏi key, cache có thể trả giá của người khác. Nếu key chứa quá nhiều giá trị không liên quan, hit rate giảm và cache phình ra.

Hãy chuẩn hóa key: xử lý chữ hoa/thường, khoảng trắng, đơn vị, thứ tự phần tử trong tập hợp và giá trị mặc định. Hai đầu vào tương đương về nghiệp vụ nên có cùng biểu diễn key; hai đầu vào có thể tạo kết quả khác nhau phải có key khác nhau.

### 6.2. TTL và invalidation

TTL giới hạn thời gian một entry được xem là hợp lệ. TTL phù hợp khi dữ liệu có thể cũ trong một khoảng thời gian chấp nhận được và hệ thống không có sự kiện invalidation đáng tin cậy.

Invalidation chủ động phù hợp khi hệ thống biết lúc nào dữ liệu nguồn thay đổi, chẳng hạn cập nhật cấu hình hoặc bảng giá. Có thể dùng version key để mỗi phiên bản dữ liệu tạo một key mới; cách này giảm việc xóa nhiều entry nhưng cần cơ chế dọn các phiên bản cũ.

TTL không bảo đảm tính nhất quán tức thời. Nếu nghiệp vụ yêu cầu dữ liệu mới ngay sau cập nhật, cần transaction, invalidation đồng bộ hoặc đọc trực tiếp từ nguồn có thẩm quyền.

### 6.3. Giới hạn dung lượng

Cache phải có giới hạn rõ:

- Maximum entries.
- Maximum weight/bytes nếu kích thước entry khác nhau.
- TTL hoặc expire-after-access phù hợp.
- Chính sách eviction như LRU hoặc LFU nếu thư viện hỗ trợ.
- Giới hạn kích thước một value.

Không cache toàn bộ payload lớn chỉ vì chúng có thể được dùng lại. So sánh CPU/I/O tiết kiệm được với heap, GC, serialization và chi phí giữ object.

### 6.4. Negative caching

Trong một số trường hợp, kết quả không tồn tại cũng có thể được cache trong thời gian ngắn. Ví dụ, truy vấn một mã cấu hình không có trong hệ thống có thể bị lặp liên tục. Cache kết quả không tìm thấy giúp tránh truy vấn nguồn nhiều lần.

Negative cache cần TTL ngắn hoặc invalidation khi bản ghi được tạo. Nếu giữ kết quả không tồn tại quá lâu, ứng dụng có thể không nhìn thấy dữ liệu vừa được thêm.

### 6.5. Cache hit ratio chưa đủ

Hit ratio được tính gần đúng:

**Hit ratio = số lần hit / tổng số lần lookup**

Nhưng hit ratio không cho biết cache có tiết kiệm CPU hay không. Một hit có thể chỉ tránh một phép tra cứu rất rẻ, trong khi một miss có thể cần tính toán rất đắt. Nên theo dõi thêm:

- CPU time tiết kiệm ước tính theo loại key.
- Miss rate và thời gian tính khi miss.
- Lookup latency.
- Kích thước cache và eviction rate.
- Tỷ lệ dữ liệu hết hạn hoặc invalidation.
- Tỷ lệ lỗi và dữ liệu stale được phát hiện.

## 7. Khử trùng lặp công việc đồng thời

Cache thông thường vẫn có thể tạo ra nhiều phép tính giống nhau nếu nhiều request cùng miss tại một thời điểm. Hiện tượng này thường gọi là cache stampede hoặc thundering herd.

Ví dụ, một entry vừa hết hạn. 100 request đồng thời cùng yêu cầu một key; nếu mỗi request tự tải dữ liệu, hệ thống sẽ tạo 100 lần gọi nguồn giống nhau. Cần một cơ chế để một request thực hiện tải, các request khác chờ kết quả chung hoặc dùng stale value theo chính sách.

### 7.1. Single-flight

Single-flight gom các yêu cầu đồng thời có cùng key vào một lần tính. Kết quả của lần tính được chia sẻ cho các caller đang chờ. Cơ chế này khác với cache:

- Cache tái sử dụng kết quả đã hoàn tất.
- Single-flight tái sử dụng một phép tính đang diễn ra.

Khi thiết kế, cần xác định timeout chờ, hủy request, xử lý exception, giới hạn số key đang tính và hành vi khi computation thất bại. Một caller bị hủy không nên vô tình hủy phép tính dùng chung nếu các caller khác vẫn cần kết quả.

### 7.2. Tránh khóa toàn cục

Không dùng một synchronized block bao quanh mọi key nếu các phép tính độc lập. Một key chậm có thể chặn tất cả key khác. Cơ chế đồng bộ nên giới hạn theo key hoặc partition và phải có giới hạn số tác vụ đang chạy.

### 7.3. Làm mới cache có kiểm soát

Với dữ liệu có thể dùng tạm khi hơi cũ, stale-while-revalidate cho phép trả entry cũ trong một cửa sổ chấp nhận được trong khi một tác vụ nền làm mới dữ liệu. Cách này giảm latency đột biến khi cache hết hạn.

Chỉ áp dụng khi nghiệp vụ cho phép stale data. Với quyền truy cập, số dư, giá giao dịch hoặc trạng thái bảo mật, dữ liệu cũ có thể gây hậu quả nghiêm trọng; phải dùng nguồn có thẩm quyền hoặc cơ chế nhất quán phù hợp.

## 8. Kết hợp batching và tái sử dụng kết quả

Hai kỹ thuật có thể bổ trợ nhau. Batching giảm số lần gọi; cache hoặc memoization giảm số lần tính và tải dữ liệu trùng lặp.

Ví dụ, một request cần thông tin của 200 sản phẩm:

1. Loại bỏ ID trùng trong request.
2. Tra cache cho toàn bộ ID.
3. Tạo danh sách các ID còn thiếu.
4. Gọi bulk API hoặc một truy vấn IN theo từng nhóm ID.
5. Ghép kết quả về đúng ID và lưu cache theo chính sách.
6. Trả kết quả theo thứ tự hoặc định danh mà caller yêu cầu.

Cách làm này giảm số lần lookup và số round trip. Tuy nhiên, phải giữ được quan hệ giữa kết quả và ID đầu vào, xử lý ID không tìm thấy, giới hạn số ID mỗi query và tránh query quá lớn.

### 8.1. Ví dụ xử lý danh sách ID

~~~java
public Map<Long, Product> findProducts(
        List<Long> requestedIds,
        ProductCache cache,
        ProductRepository repository,
        int chunkSize) {

    if (chunkSize <= 0) {
        throw new IllegalArgumentException("chunkSize must be positive");
    }

    Set<Long> uniqueIds = new LinkedHashSet<>(requestedIds);
    Map<Long, Product> result = new HashMap<>();
    List<Long> missingIds = new ArrayList<>();

    for (Long id : uniqueIds) {
        Product cached = cache.get(id);
        if (cached != null) {
            result.put(id, cached);
        } else {
            missingIds.add(id);
        }
    }

    for (int start = 0; start < missingIds.size(); start += chunkSize) {
        int end = Math.min(start + chunkSize, missingIds.size());
        List<Long> chunk = missingIds.subList(start, end);
        Map<Long, Product> loaded = repository.findByIds(chunk);

        for (Map.Entry<Long, Product> entry : loaded.entrySet()) {
            result.put(entry.getKey(), entry.getValue());
            cache.put(entry.getKey(), entry.getValue());
        }
    }

    return result;
}
~~~

Ví dụ minh họa luồng xử lý; ProductCache và ProductRepository là abstraction của ứng dụng. Cần quy định riêng cách biểu diễn sản phẩm không tồn tại để tránh truy vấn lặp lại cho cùng ID. Nếu caller yêu cầu giữ cả ID trùng trong kết quả, hãy dựng danh sách kết quả từ requestedIds sau khi đã tạo map tra cứu.

## 9. Khi nào không nên batching hoặc reuse?

Không nên áp dụng máy móc:

- Công việc cần phản hồi ngay và thời gian gom lô làm vi phạm SLO.
- Payload rất lớn khiến batch giữ quá nhiều heap hoặc off-heap.
- Các phần tử có chi phí hoặc semantics khác nhau, khiến một batch khó tối ưu.
- Thao tác có side effect và không có idempotency/deduplication rõ ràng.
- Kết quả phụ thuộc dữ liệu thay đổi nhanh mà hệ thống không thể invalidation chính xác.
- Tỷ lệ lặp thấp, chi phí tính lại rẻ hơn chi phí lookup hoặc lưu cache.
- Cache key có cardinality quá cao, gần như mỗi request là một key mới.
- Dữ liệu nhạy cảm không được phép chia sẻ giữa người dùng hoặc tenant.
- Batching làm thay đổi thứ tự xử lý mà nghiệp vụ yêu cầu.

Với dữ liệu theo người dùng hoặc tenant, key phải chứa tenant/user scope và quyền liên quan. Không dùng chung cache entry giữa hai phạm vi bảo mật chỉ vì payload giống nhau.

## 10. Đo hiệu quả của batching và reuse

Một tối ưu chỉ có giá trị khi giảm chi phí thực tế mà vẫn đáp ứng chất lượng dịch vụ. Cần so sánh trên cùng workload và môi trường.

### 10.1. Chỉ số cho batching

- Số phần tử trung bình và p95 trong mỗi batch.
- Số lần gọi API, query hoặc round trip trên mỗi phần tử.
- CPU time trên mỗi phần tử hoàn tất.
- Throughput tổng và latency end-to-end.
- Thời gian chờ trước khi flush.
- Số byte trong buffer và số batch đồng thời.
- Batch failure, partial success, retry và thời gian phục hồi.

### 10.2. Chỉ số cho cache và memoization

- Hit ratio, miss ratio và lookup latency.
- CPU time hoặc thời gian nguồn được tránh nhờ hit.
- Số lần tính cho cùng key trong cùng cửa sổ.
- Cache size, estimated bytes, eviction và expiration.
- Tỷ lệ stale data, invalidation và lỗi tải nguồn.
- Số computation đồng thời trên cùng key.

### 10.3. So sánh chi phí kỳ vọng

Giả sử:

- h là tỷ lệ cache hit.
- L là chi phí lookup cache cho mỗi request.
- C là chi phí tính hoặc tải dữ liệu khi miss.
- M là chi phí duy trì cache phân bổ trên mỗi request.

Chi phí trung bình ước tính khi có cache:

**E = L + (1 − h) × C + M**

Cache có lợi khi E nhỏ hơn chi phí thực hiện công việc trực tiếp. Công thức là mô hình gần đúng; nó chưa tính đầy đủ chi phí invalidation, stale data, contention, network và GC. Dùng nó để sàng lọc ứng viên, sau đó xác minh bằng benchmark hoặc production metrics.

### 10.4. Thiết kế phép đo trước/sau

Để đánh giá công bằng:

1. Khóa phiên bản ứng dụng, cấu hình runtime, dataset và môi trường.
2. Giữ nguyên tốc độ đến, cơ cấu công việc, payload và concurrency.
3. Đo baseline khi chưa áp dụng kỹ thuật.
4. Warm-up cache hoặc chủ động đo riêng cold-cache và warm-cache.
5. Chạy nhiều lần và ghi lại phân bố latency, CPU time/work và allocation.
6. Kiểm tra cả tải đỉnh, burst và tải kéo dài.
7. Xác minh correctness, dữ liệu stale, partial failure và thứ tự.
8. So sánh mức tiết kiệm CPU với bộ nhớ và chi phí vận hành mới.

Không so sánh cache warm của phiên bản mới với cache cold của phiên bản cũ. Không kết luận batching hiệu quả nếu workload của phiên bản sau có ít phần tử hoặc payload nhỏ hơn.

## 11. Ví dụ: giảm chi phí tra cứu lặp trong một request

Giả sử một request tạo báo cáo cần thông tin của 300 dòng đơn hàng. Mỗi dòng cần đọc thông tin khách hàng và nhóm sản phẩm. Trong dữ liệu có 30 khách hàng và 40 nhóm sản phẩm khác nhau.

Nếu truy vấn riêng cho từng dòng, ứng dụng có thể thực hiện tới 300 lần tra khách hàng và 300 lần tra nhóm sản phẩm. Nếu loại bỏ ID trùng và truy vấn theo lô, số nhóm cần lấy giảm xuống còn 30 khách hàng và 40 nhóm sản phẩm, sau đó kết quả được reuse cho 300 dòng.

Số lần gọi nguồn giảm từ tối đa 600 xuống hai lượt bulk trong trường hợp repository hỗ trợ cả hai loại truy vấn. Số phép tính nghiệp vụ theo từng dòng vẫn cần thực hiện, nhưng phần lookup lặp đã giảm đáng kể.

Đây là ví dụ minh họa. Trong thực tế, cần xét giới hạn số tham số của database, kích thước kết quả, cache hit, quyền truy cập và khả năng dữ liệu thay đổi giữa các truy vấn.

## 12. Những sai lầm thường gặp

- **Tạo batch quá lớn:** tăng heap, latency, thời gian giữ connection và chi phí retry.
- **Chỉ giới hạn số phần tử:** bỏ qua payload lớn và tổng byte đang giữ.
- **Không có max wait:** khi tải thấp, phần tử đầu tiên có thể chờ quá lâu.
- **Không giới hạn batch concurrency:** nhiều batch lớn cùng chạy tạo đỉnh CPU và memory.
- **Giả định batch là all-or-nothing:** bỏ sót partial success và tạo dữ liệu trùng khi retry.
- **Cache thiếu thành phần trong key:** trả kết quả sai tenant, quyền, phiên bản hoặc ngữ cảnh.
- **Cache không có giới hạn:** làm heap tăng và gây áp lực GC.
- **TTL quá dài:** dữ liệu cũ tồn tại lâu hơn mức nghiệp vụ cho phép.
- **Cache dữ liệu thay đổi nhanh mà không invalidation:** kết quả không nhất quán.
- **Cache side effect:** bỏ qua thao tác nghiệp vụ chỉ vì đầu vào giống nhau.
- **Dùng cache không đo hit ratio:** thêm một tầng phức tạp nhưng không tiết kiệm được công việc.
- **Bỏ qua cache stampede:** nhiều request cùng miss và tải nguồn đồng thời.
- **Không đo latency:** CPU giảm nhưng thời gian chờ gom lô hoặc cache lookup làm request chậm hơn.
- **Không kiểm tra tải kéo dài:** queue, cache hoặc buffer tích lũy và làm cạn tài nguyên.

## 13. Checklist triển khai

- [ ] Đã xác định thao tác lặp và đo chi phí của nó.
- [ ] Đã tách chi phí cố định khỏi chi phí theo từng phần tử.
- [ ] Batching chỉ áp dụng cho công việc có thể gom mà vẫn giữ đúng semantics.
- [ ] Có giới hạn batch size, byte size, max wait và concurrency.
- [ ] Có chính sách flush khi tải thấp và khi shutdown.
- [ ] Có quy tắc xử lý partial failure, retry, thứ tự và idempotency.
- [ ] Reuse chỉ áp dụng cho kết quả xác định hoặc có ngữ cảnh/key đầy đủ.
- [ ] Cache có giới hạn dung lượng, TTL hoặc invalidation phù hợp.
- [ ] Key bao phủ tenant, quyền, phiên bản và các yếu tố ảnh hưởng kết quả.
- [ ] Có cách xử lý negative cache và cache stampede khi cần.
- [ ] Không chia sẻ dữ liệu nhạy cảm ngoài phạm vi được phép.
- [ ] Đã đo CPU time/work, throughput, latency, allocation và bộ nhớ.
- [ ] Đã so sánh trên workload tương đương và kiểm tra correctness.
- [ ] Đã kiểm tra burst, tải kéo dài và khả năng phục hồi sau lỗi.

Batching giúp chia sẻ chi phí cố định giữa nhiều đơn vị công việc; tái sử dụng kết quả giúp loại bỏ những lần tính hoặc tải dữ liệu trùng lặp. Khi chọn đúng phạm vi, giới hạn và chính sách nhất quán, hai kỹ thuật này giảm CPU time trên mỗi đơn vị, tăng thông lượng và giữ cho tài nguyên runtime nằm trong ngân sách vận hành.
