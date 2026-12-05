# Chi phí cấp phát, giữ lại, tái sử dụng và thu hồi tài nguyên

Một ứng dụng không chỉ tiêu tốn tài nguyên khi đang xử lý yêu cầu. Nó còn tiêu tốn tài nguyên để tạo ra tài nguyên, khởi tạo chúng, giữ chúng ở trạng thái sẵn sàng, đưa chúng trở lại vùng dùng chung và cuối cùng giải phóng chúng. Một kết nối cơ sở dữ liệu đang nằm yên trong pool vẫn chiếm socket và một slot phía máy chủ. Một thread đang chờ vẫn giữ stack và cần được bộ lập lịch quản lý. Một buffer không còn được xử lý vẫn chiếm bộ nhớ nếu còn tham chiếu hoặc chưa được trả về pool.

Vì vậy, quản lý tài nguyên runtime cần nhìn vào toàn bộ vòng đời thay vì chỉ đo mức sử dụng tại thời điểm xử lý. Quyết định cấp phát mới, giữ lại hay tái sử dụng đều có lợi ích và chi phí. Mục tiêu là giữ đủ tài nguyên để đáp ứng tải với độ trễ phù hợp, đồng thời giới hạn lượng tài nguyên nhàn rỗi, áp lực lên bộ nhớ và hệ điều hành, cũng như độ phức tạp của việc quản lý vòng đời.

## 1. Nhìn tài nguyên theo vòng đời

Một tài nguyên thường trải qua các trạng thái sau:

1. **Cấp phát hoặc thu nhận:** ứng dụng tạo đối tượng, xin vùng nhớ, mở file, tạo socket, khởi tạo thread hoặc mượn một phần tử từ pool.
2. **Khởi tạo:** thiết lập cấu trúc dữ liệu, cấu hình, kết nối mạng, xác thực, cấp phát buffer phụ hoặc chuẩn bị trạng thái ban đầu.
3. **Sử dụng:** tài nguyên tham gia xử lý công việc và tiêu thụ CPU, bộ nhớ, I/O hoặc năng lực của dịch vụ bên ngoài.
4. **Giữ lại:** tài nguyên được duy trì sau một lần sử dụng để dùng tiếp, chẳng hạn kết nối nhàn rỗi trong pool, buffer trong cache hoặc thread trong executor.
5. **Tái sử dụng:** ứng dụng lấy tài nguyên đã có, kiểm tra tính hợp lệ, đặt lại trạng thái cần thiết rồi dùng cho công việc tiếp theo.
6. **Thu hồi:** tài nguyên được trả về pool, đóng, hủy tham chiếu hoặc giải phóng vùng nhớ và các tài nguyên hệ điều hành liên quan.

Không phải loại tài nguyên nào cũng có đủ các trạng thái này. Một đối tượng Java ngắn hạn thường được cấp phát, sử dụng rồi để bộ thu gom rác xử lý. Một socket cần được đóng rõ ràng. Một kết nối trong pool được mượn, sử dụng và trả lại; chỉ pool mới quyết định khi nào đóng kết nối vật lý.

| Thành phần chi phí | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Cấp phát | Cần bao nhiêu công việc để có tài nguyên? | Tạo object, cấp vùng nhớ native, mở file descriptor |
| Khởi tạo | Cần chuẩn bị những gì trước khi dùng? | Nạp cấu hình, bắt tay TLS, xác thực, cấp buffer |
| Sử dụng | Tài nguyên tiêu thụ gì trong lúc hoạt động? | CPU, băng thông, I/O, slot kết nối |
| Giữ lại | Tài nguyên nhàn rỗi chiếm gì và trong bao lâu? | Heap, off-heap, thread stack, socket, bộ nhớ cache |
| Tái sử dụng | Lấy lại và đặt lại tài nguyên có tốn kém không? | Chờ pool, kiểm tra kết nối, xóa dữ liệu cũ |
| Thu hồi | Cần thao tác nào để giải phóng an toàn? | `close()`, trả buffer, hủy thread, giải phóng native memory |

Chi phí không chỉ là thời gian CPU. Có thể xem nó như một tập hợp nhiều chiều:

- **CPU:** công việc cấp phát, khởi tạo, đặt lại trạng thái, đồng bộ và thu hồi.
- **Bộ nhớ:** dung lượng đang dùng và dung lượng bị giữ lại theo thời gian.
- **Độ trễ:** thời gian chờ để tạo mới, mượn tài nguyên, chờ pool hoặc đóng tài nguyên.
- **Năng lực hệ thống:** số thread, file descriptor, socket, kết nối và buffer mà tiến trình hoặc dịch vụ phụ thuộc có thể phục vụ.
- **Độ phức tạp vận hành:** nguy cơ rò rỉ, cạn pool, tranh chấp, trạng thái cũ và lỗi khi đóng.

Một cách mô hình hóa hữu ích là xét tổng chi phí của một vòng đời:

\[
C_{lifecycle} = C_{allocate} + C_{initialize} + C_{use} + C_{retain} + C_{reuse} + C_{release}
\]

Đây là mô hình tư duy, không phải phép cộng trực tiếp các đại lượng có đơn vị khác nhau. Khi đo thực tế, cần tách CPU time, byte-second hoặc memory footprint, thời gian chờ và số lượng tài nguyên đang giữ. Một phương án giảm CPU có thể làm tăng bộ nhớ nhàn rỗi; một phương án giảm bộ nhớ có thể làm tăng độ trễ do phải tạo lại kết nối.

## 2. Chi phí cấp phát và khởi tạo

Cấp phát là bước làm cho tài nguyên tồn tại và thuộc quyền quản lý của một thành phần. Khởi tạo là bước đưa tài nguyên về trạng thái có thể sử dụng. Hai bước thường xảy ra gần nhau nhưng có chi phí rất khác nhau.

### 2.1. Đối tượng trên Java heap

Khi tạo một object hoặc array, JVM cần tìm vùng nhớ phù hợp, thiết lập header, bảo đảm vùng nhớ có giá trị ban đầu theo quy định của Java và chạy constructor. Trong nhiều trường hợp, việc cấp phát object nhỏ rất nhanh vì JVM có thể cấp phát từ Thread-Local Allocation Buffer (TLAB) bằng cách dịch chuyển con trỏ. Tuy nhiên, điều đó không có nghĩa cấp phát luôn miễn phí.

Tạo nhiều object ngắn hạn làm tăng allocation rate. Khi object hết vòng đời, garbage collector cần xác định và thu hồi chúng. Nếu tốc độ tạo object cao hơn khả năng xử lý của GC, ứng dụng có thể gặp nhiều lần collection hơn, tăng thời gian pause hoặc tiêu tốn CPU cho GC. Object sống lâu còn có thể được promote sang vùng heap có vòng đời dài hơn và làm tăng chi phí collection về sau.

Ví dụ, tạo một object nhỏ cho mỗi phần tử trong một vòng lặp có thể đơn giản và dễ đọc. Nếu vòng lặp chạy hàng triệu lần mỗi giây, cần đo allocation rate và GC trước khi quyết định tối ưu. Không nên mặc định rằng mọi object đều cần được đưa vào object pool: JVM thường xử lý object ngắn hạn hiệu quả, trong khi pool có thể giữ chúng sống lâu hơn và tạo thêm đồng bộ.

### 2.2. Bộ nhớ off-heap và buffer

Bộ nhớ off-heap nằm ngoài Java heap. Nó có thể giảm áp lực lên heap hoặc phục vụ I/O hiệu quả, nhưng vẫn tiêu tốn bộ nhớ vật lý và giới hạn bộ nhớ của container. Cấp phát native memory thường đắt hơn cấp phát một object nhỏ trên heap, đồng thời cần quản lý vòng đời rõ ràng.

Với direct buffer, chi phí có thể gồm cấp vùng nhớ native, khởi tạo vùng nhớ, tạo wrapper object trên heap và giải phóng vùng nhớ native. Việc wrapper không còn được tham chiếu không đảm bảo vùng nhớ native được trả lại ngay lập tức. Thời điểm thu hồi phụ thuộc cơ chế triển khai và GC; vì vậy không nên dùng việc chờ GC như một cơ chế đóng tài nguyên có thời hạn xác định.

Buffer lớn hoặc được tạo thường xuyên có thể khiến RSS của tiến trình tăng dù Java heap vẫn còn nhiều chỗ trống. Khi theo dõi cần quan sát cả heap, direct memory, native memory và giới hạn bộ nhớ của container.

### 2.3. Thread, file và socket

Tạo một thread mới cần cấp phát cấu trúc quản lý thread, stack và tài nguyên liên quan của hệ điều hành. Thread còn tham gia lập lịch, chuyển ngữ cảnh và cạnh tranh CPU. Tạo thread theo từng request có thể làm số thread tăng nhanh khi tải tăng, kéo theo stack memory và chi phí lập lịch.

Mở file hoặc socket thường đi qua lời gọi hệ điều hành và nhận về một handle hoặc file descriptor. Socket còn có thể cần DNS lookup, TCP handshake, TLS handshake, xác thực và thiết lập giao thức ứng dụng. Với kết nối từ xa, phần khởi tạo thường lớn hơn nhiều so với thao tác lấy một kết nối đã có từ pool.

| Tài nguyên | Phần cấp phát/khởi tạo thường gặp | Chi phí có thể bị bỏ sót |
| --- | --- | --- |
| Java object/array | Cấp vùng heap, khởi tạo trường, constructor | Allocation rate và công việc GC về sau |
| Direct/off-heap buffer | Cấp vùng nhớ native và wrapper | Bộ nhớ ngoài heap, thời điểm giải phóng không xác định |
| Thread | Tạo thread, stack và trạng thái scheduler | Stack memory, chuyển ngữ cảnh, giới hạn thread của hệ thống |
| File | Mở file và nhận descriptor | Giới hạn descriptor, trạng thái file và lỗi I/O khi đóng |
| Socket/connection | Mở socket, handshake, xác thực | Tài nguyên phía peer, cổng mạng, timeout và chi phí kết nối lại |

Điểm quan trọng là phải đo riêng chi phí tạo tài nguyên và chi phí chuẩn bị nó. Một kết nối có thể được tạo nhanh ở tầng ứng dụng nhưng mất nhiều thời gian ở DNS, TLS hoặc dịch vụ từ xa. Một object có thể được cấp phát nhanh nhưng constructor lại thực hiện I/O hoặc khởi tạo cấu trúc lớn.

## 3. Chi phí giữ lại tài nguyên

Giữ lại tài nguyên giúp tránh tạo mới, nhưng tài nguyên nhàn rỗi vẫn có chi phí. Có thể hình dung chi phí giữ bộ nhớ tăng theo dung lượng nhân với thời gian giữ. Với tài nguyên có giới hạn số lượng như socket, thread hoặc kết nối, chi phí còn là cơ hội sử dụng mà tài nguyên đó chiếm mất.

### 3.1. Bộ nhớ được giữ bởi tham chiếu

Một object còn có thể truy cập từ GC root thì chưa đủ điều kiện thu hồi. Cache không giới hạn, collection tĩnh, listener không được hủy đăng ký hoặc ThreadLocal gắn với thread sống lâu đều có thể giữ object lâu hơn dự kiến.

Không phải mọi bộ nhớ còn được dùng đều là rò rỉ. Cache có chủ đích giữ dữ liệu để tăng tốc. Vấn đề xuất hiện khi giới hạn dung lượng, thời gian sống hoặc chính sách loại bỏ không phù hợp với tải. Cache cần có giới hạn rõ ràng, chiến lược eviction và chỉ số theo dõi dung lượng, hit rate cùng số lần loại bỏ.

### 3.2. Thread và CPU

Thread đang idle không nhất thiết tiêu thụ CPU liên tục, nhưng vẫn giữ stack, cấu trúc quản lý và vị trí trong hệ thống lập lịch. Quá nhiều thread có thể làm tăng bộ nhớ native, thời gian chuyển ngữ cảnh và tranh chấp lock. Một thread pool không giới hạn số thread có thể biến đợt tăng tải ngắn thành mức tiêu thụ tài nguyên kéo dài.

Thread pool cần giới hạn số worker, hàng đợi và thời gian chờ. Nếu hàng đợi tăng liên tục, tăng số thread chưa chắc giải quyết được nguyên nhân; dịch vụ downstream có thể đã bão hòa. Khi đó cần giới hạn tải đầu vào hoặc từ chối công việc có kiểm soát để tránh giữ quá nhiều request và dữ liệu trong bộ nhớ.

### 3.3. Socket và connection pool

Một kết nối nhàn rỗi trong pool vẫn giữ socket, file descriptor, bộ nhớ đệm và trạng thái giao thức. Máy chủ cơ sở dữ liệu hoặc dịch vụ từ xa cũng có thể dành một phần năng lực cho kết nối đó. Pool quá lớn làm tăng số kết nối nhàn rỗi và có thể vượt giới hạn của dịch vụ downstream.

Pool quá nhỏ lại khiến request phải chờ dù hệ thống còn CPU. Vì thế cần chọn giới hạn dựa trên năng lực thực tế của cả ứng dụng và dịch vụ được gọi. Pool nên có các chính sách như:

- Số kết nối tối thiểu và tối đa.
- Thời gian chờ mượn kết nối.
- Thời gian sống tối đa và thời gian idle tối đa.
- Kiểm tra sức khỏe hoặc xác thực kết nối trước khi dùng khi phù hợp.
- Loại bỏ kết nối lỗi và tạo lại theo giới hạn.
- Đóng toàn bộ kết nối khi ứng dụng hoặc pool dừng.

Timeout giúp tránh giữ tài nguyên vô thời hạn. Tuy nhiên, đặt timeout quá ngắn có thể làm kết nối liên tục bị đóng và tạo lại, khiến chi phí handshake tăng và hệ thống dao động. Cần phân biệt connection timeout, acquisition timeout, read timeout, write timeout và idle timeout vì chúng kiểm soát những giai đoạn khác nhau.

### 3.4. Buffer và cache

Giữ buffer đã cấp phát có thể giảm chi phí tạo buffer cho lần I/O tiếp theo. Đổi lại, pool giữ bộ nhớ ngay cả khi lưu lượng giảm. Nếu buffer được giữ theo kích thước cực đại của một đợt tải, ứng dụng có thể duy trì footprint cao trong thời gian dài.

Chính sách giữ buffer cần có giới hạn tổng dung lượng, giới hạn số buffer theo kích thước, thời gian idle và cơ chế loại bỏ. Pool buffer cũng cần tránh giữ buffer lớn cho tác vụ nhỏ khi có thể dùng kích thước phù hợp hơn.

## 4. Khi nào tái sử dụng có lợi?

Tái sử dụng là đưa một tài nguyên đã được tạo trở lại trạng thái sẵn sàng để phục vụ công việc khác. Lợi ích lớn nhất xuất hiện khi chi phí tạo và khởi tạo cao hơn chi phí lấy lại, đặt lại và giữ tài nguyên.

Một so sánh đơn giản cho một lần sử dụng:

\[
C_{new} = C_{allocate} + C_{initialize} + C_{use} + C_{release}
\]

\[
C_{reuse} = C_{borrow} + C_{reset} + C_{use} + C_{return} + C_{retention}
\]

Tái sử dụng có lợi khi phần chi phí tạo mới được tiết kiệm lớn hơn chi phí mượn, đặt lại, trả lại và giữ tài nguyên. Cần so sánh trên cùng khoảng thời gian và cùng tải; `C_retention` còn phụ thuộc số tài nguyên idle và thời gian chúng được giữ.

### 4.1. Những trường hợp thường phù hợp

- **Database connection pool:** tạo kết nối thường có chi phí mạng, xác thực và thiết lập session. Mượn kết nối đã có thường rẻ hơn tạo kết nối mới cho từng truy vấn.
- **HTTP client và connection pool:** tái sử dụng kết nối có thể tránh DNS, TCP và TLS handshake, đồng thời tận dụng keep-alive.
- **Thread pool:** tái sử dụng worker tránh tạo và hủy thread liên tục. Hàng đợi và số worker phải được giới hạn.
- **Buffer pool:** phù hợp khi buffer có kích thước đáng kể, được dùng lặp lại và có thể đặt lại trạng thái an toàn.
- **Cache:** giữ kết quả hoặc dữ liệu tính toán tốn kém khi có khả năng truy cập lại cao và có chính sách giới hạn dung lượng, thời gian sống.

### 4.2. Khi tái sử dụng làm hệ thống tốn kém hơn

Object nhỏ, rẻ và có vòng đời ngắn thường không cần pool. Pool có thể tạo thêm lock, queue, thao tác reset, nhánh kiểm tra và tham chiếu giữ object sống lâu. Một object được pool giữ lại có thể không được GC thu hồi dù không có công việc.

Tái sử dụng còn có rủi ro về trạng thái. Buffer có thể chứa dữ liệu của request trước; connection có thể giữ transaction hoặc session state chưa được reset; object có thể giữ tham chiếu đến request, user hoặc class loader cũ. Nếu trả tài nguyên khi vẫn còn người dùng, hai tác vụ có thể truy cập cùng một tài nguyên và gây lỗi khó tái hiện.

Với tài nguyên được chia sẻ, cần quy định rõ quyền sở hữu: ai được mượn, ai chịu trách nhiệm trả, thời điểm nào tài nguyên được xem là hợp lệ và điều gì xảy ra khi tác vụ thất bại. Tài nguyên chỉ được trả về pool sau khi đã hoàn tất thao tác và xóa hoặc khôi phục trạng thái cần thiết.

### 4.3. Chọn kích thước pool

Pool nhỏ làm tăng thời gian chờ mượn. Pool lớn làm tăng tài nguyên nhàn rỗi và có thể gây quá tải cho hệ thống phụ thuộc. Một điểm bắt đầu để ước lượng số tài nguyên đang được sử dụng trung bình là định luật Little:

\[
L = \lambda \times W
\]

Trong đó `L` là số công việc trung bình đang ở trong hệ thống, `λ` là tốc độ đến trung bình và `W` là thời gian trung bình một công việc ở trong hệ thống. Ví dụ, nếu một dịch vụ nhận trung bình 40 thao tác mỗi giây và mỗi thao tác giữ kết nối trung bình 0,2 giây, số kết nối đang bận trung bình xấp xỉ 8.

Con số trung bình không phải giới hạn pool cuối cùng. Tải đột biến, phân bố thời gian xử lý, request chậm và giới hạn của downstream đều ảnh hưởng đến kích thước cần thiết. Hãy quan sát mức sử dụng theo thời gian, percentile của thời gian chờ và thời gian giữ tài nguyên, sau đó thử nghiệm với giới hạn có kiểm soát. Không tăng pool vượt quá năng lực dịch vụ phía sau chỉ để loại bỏ hàng đợi ở phía ứng dụng.

## 5. Thu hồi tài nguyên đúng thời điểm

Thu hồi trả tài nguyên về nơi có thể sử dụng lại hoặc trả nó về hệ thống. Cách thu hồi phụ thuộc loại tài nguyên.

### 5.1. Heap object và garbage collection

Với object thông thường, ứng dụng thường không gọi hàm giải phóng bộ nhớ. Khi object không còn reachable, GC có thể thu hồi vùng heap của nó trong một chu kỳ collection thích hợp. Việc bỏ tham chiếu chỉ làm object đủ điều kiện thu hồi; nó không bảo đảm bộ nhớ được trả ngay cho hệ điều hành.

Nếu object giữ file, socket hoặc native resource, việc chờ GC có thể khiến tài nguyên bên ngoài bị giữ quá lâu. GC quản lý heap object, không thay thế cho quy trình đóng tài nguyên có vòng đời độc lập.

### 5.2. File, socket và kết nối

Các tài nguyên có thao tác đóng rõ ràng nên được đóng theo cấu trúc bảo đảm chạy cả khi có exception. Trong Java, `try-with-resources` phù hợp với các kiểu triển khai `AutoCloseable` hoặc `Closeable`:

```java
try (var input = Files.newInputStream(path)) {
    // Đọc và xử lý dữ liệu.
}
```

Khi khối lệnh kết thúc, kể cả khi có exception, Java gọi `close()` cho tài nguyên. Nếu có nhiều tài nguyên, nên khai báo chúng trong cùng cấu trúc hoặc quản lý thứ tự đóng rõ ràng.

Với JDBC, `Connection.close()` thường trả kết nối về pool nếu connection được cấp bởi một `DataSource` có pooling. Ứng dụng nên đóng connection sau mỗi đơn vị công việc; pool sẽ quyết định giữ lại hay đóng kết nối vật lý. Không nên giữ connection trong biến toàn cục hoặc dùng chung tùy tiện giữa các request.

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
         "select name from account where id = ?")) {
    statement.setLong(1, accountId);
    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            return result.getString("name");
        }
    }
}
```

Ở ví dụ này, `ResultSet`, `PreparedStatement` và `Connection` đều được đóng theo thứ tự ngược với thứ tự khai báo. Với pool, đóng connection trả nó về pool; nếu connection hỏng hoặc pool đã dừng, implementation có thể loại bỏ kết nối vật lý.

### 5.3. Thread và executor

Thread do executor quản lý nên được kết thúc thông qua vòng đời của executor. Khi ứng dụng dừng, cần ngừng nhận công việc mới, chờ công việc đang chạy hoàn tất trong thời hạn phù hợp rồi mới yêu cầu dừng cưỡng bức nếu cần.

```java
executor.shutdown();
try {
    if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
        executor.shutdownNow();
    }
} catch (InterruptedException e) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
```

`shutdown()` ngừng nhận task mới nhưng cho phép task đã gửi tiếp tục. `shutdownNow()` cố gắng dừng các task đang chạy và trả về task đang chờ; nó không bảo đảm mọi task sẽ dừng nếu task không phản hồi interruption. Việc khôi phục interrupt status giúp thành phần gọi phía trên biết thread đã bị ngắt.

Nếu dùng `ThreadLocal` trên worker thread sống lâu, cần gọi `remove()` khi dữ liệu theo request đã hoàn tất. Nếu không, dữ liệu có thể tồn tại qua nhiều request vì worker được tái sử dụng.

### 5.4. Off-heap và tài nguyên native

Vùng nhớ native cần cơ chế giải phóng tương ứng với API đã cấp phát. Nếu dùng thư viện quản lý bộ nhớ, phải tuân thủ hợp đồng vòng đời của thư viện, ví dụ đóng arena hoặc trả buffer theo cơ chế reference counting. Không giải phóng thủ công khi vẫn còn tác vụ hoặc thread đang truy cập vùng nhớ.

Với direct buffer tiêu chuẩn, không nên dựa vào API nội bộ của JVM để ép giải phóng. Hãy dùng API hoặc thư viện có hợp đồng vòng đời được hỗ trợ, giới hạn tổng lượng direct memory và theo dõi mức sử dụng. `Cleaner` hoặc GC có thể hỗ trợ thu hồi trong một số triển khai, nhưng không phải cam kết về thời điểm giải phóng xác định.

### 5.5. Thu hồi an toàn

Một quy trình thu hồi tốt cần bảo đảm:

- Tài nguyên có một chủ sở hữu rõ ràng tại mỗi thời điểm.
- Đường đi thành công, lỗi và timeout đều đi qua bước đóng hoặc trả tài nguyên.
- Không trả tài nguyên về pool khi vẫn còn thao tác đang sử dụng nó.
- Trạng thái nhạy cảm được xóa trước khi tài nguyên phục vụ tác vụ khác.
- Đóng nhiều lần không gây hỏng trạng thái; nếu API không bảo đảm idempotent thì chỉ một nơi chịu trách nhiệm đóng.
- Lỗi khi đóng được ghi nhận phù hợp, không làm mất lỗi gốc của công việc.

## 6. Chọn chiến lược theo từng loại tài nguyên

| Loại tài nguyên | Chiến lược thường phù hợp | Điều cần kiểm soát |
| --- | --- | --- |
| Object Java nhỏ, ngắn hạn | Cấp phát trực tiếp, để GC quản lý | Allocation rate, GC và tham chiếu giữ object sống lâu |
| Object lớn hoặc cấu trúc tái sử dụng đắt | Chỉ cân nhắc pool/cache sau khi đo | Dung lượng tối đa, reset, contention và stale state |
| Direct/off-heap buffer | Tái sử dụng có giới hạn hoặc dùng abstraction quản lý vòng đời | Tổng native memory, kích thước buffer, thời điểm release |
| Worker thread | Executor có số worker và queue giới hạn | Số thread, queue wait, task timeout và shutdown |
| File | Mở gần nơi dùng, đóng ngay sau đơn vị công việc | Descriptor, exception path và thời gian mở |
| Socket/kết nối DB/HTTP | Dùng client hoặc connection pool được quản lý | Max connections, idle lifetime, acquisition timeout, health check |
| Cache | Giữ lại theo chính sách có giới hạn | Dung lượng, TTL, eviction, hit rate và dữ liệu lỗi thời |

Không có một chính sách chung cho tất cả tài nguyên. Object heap ngắn hạn thường phù hợp với GC. File thường nên được mở gần thời điểm sử dụng và đóng sớm. Kết nối mạng có thể đáng để giữ trong pool vì khởi tạo đắt. Thread thường nên tái sử dụng qua executor nhưng phải giới hạn số lượng và hàng đợi.

## 7. Giới hạn tải để bảo vệ vòng đời tài nguyên

Tài nguyên thường bị cạn khi tốc độ yêu cầu vượt khả năng xử lý hoặc thời gian giữ tài nguyên tăng bất thường. Nếu ứng dụng tiếp tục nhận công việc và xếp hàng vô hạn, mỗi request có thể giữ object, buffer, context và dữ liệu đầu vào trong heap. Nếu mỗi request mở một kết nối mới, số socket có thể tăng nhanh. Nếu mỗi tác vụ tạo thread mới, bộ nhớ stack và chi phí lập lịch có thể vượt giới hạn.

Các cơ chế giới hạn tải giúp vòng đời tài nguyên có điểm dừng:

1. **Giới hạn đồng thời:** giới hạn số tác vụ được phép giữ tài nguyên cùng lúc.
2. **Giới hạn hàng đợi:** tránh giữ số lượng request không giới hạn trong bộ nhớ.
3. **Timeout và deadline:** giới hạn thời gian chờ pool, chờ I/O và thực hiện công việc.
4. **Backpressure:** làm chậm hoặc từ chối đầu vào khi năng lực xử lý đã đạt giới hạn.
5. **Giới hạn pool:** đặt số lượng tối đa cho thread, connection và buffer.
6. **Shutdown có trật tự:** ngừng nhận việc mới, hoàn tất hoặc hủy việc đang chạy và giải phóng tài nguyên.

Ví dụ executor có giới hạn worker và hàng đợi:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    4,
    8,
    30,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(200),
    new ThreadPoolExecutor.AbortPolicy()
);
```

Các con số trên chỉ minh họa cấu hình có giới hạn. Số worker, dung lượng queue và chính sách từ chối phải dựa trên thời gian xử lý, CPU, bộ nhớ, tải đỉnh và hành vi của caller. `AbortPolicy` làm cho việc quá tải được thể hiện bằng một lần từ chối rõ ràng; tầng gọi cần xử lý kết quả này, chẳng hạn trả lỗi có thể thử lại hoặc đưa công việc vào một hệ thống hàng đợi khác có giới hạn.

## 8. Đo lường chi phí vòng đời

Chỉ nhìn CPU hoặc heap usage tổng thể thường không đủ để phân biệt cấp phát quá nhiều, giữ tài nguyên quá lâu hay pool bị nghẽn. Cần đo cả tốc độ tạo, số lượng đang tồn tại, thời gian giữ và kết quả thu hồi.

| Nhóm | Chỉ số nên theo dõi | Điều chỉ số giúp phát hiện |
| --- | --- | --- |
| Heap | Allocation rate, bytes allocated/request, heap occupancy, object lifetime | Tạo object quá nhiều hoặc object sống lâu bất thường |
| GC | Tần suất collection, pause time, promotion, GC CPU | Áp lực cấp phát, giữ object lâu hoặc heap không đủ |
| Off-heap/native | Direct memory, native memory, process RSS, container memory | Bộ nhớ ngoài heap tăng hoặc không được giải phóng |
| Thread | Số thread, trạng thái thread, stack usage, queue depth | Tạo thread quá mức, thread bị kẹt hoặc pool thiếu worker |
| File/socket | Open file descriptors, socket state, connection count | Quên đóng hoặc giữ kết nối quá lâu |
| Connection pool | Active, idle, pending borrowers, acquisition timeout, connection lifetime | Pool quá nhỏ, quá lớn, kết nối lỗi hoặc downstream chậm |
| Buffer pool/cache | Dung lượng, số phần tử, hit/miss, eviction, thời gian giữ | Giữ bộ nhớ quá nhiều hoặc tái sử dụng không hiệu quả |
| Hiệu năng | Throughput, p50/p95/p99 latency, error/rejection rate | Tác động của quản lý tài nguyên lên người dùng |

Trong JVM, có thể kết hợp Java Flight Recorder (JFR), GC logs, JMX và Native Memory Tracking khi được bật. Ở cấp tiến trình và container, cần đối chiếu RSS, giới hạn memory, số thread và file descriptor với số liệu trong JVM. Các số liệu này đo những phạm vi khác nhau nên không nên cộng heap và RSS như hai phần độc lập; heap thường đã nằm trong không gian bộ nhớ của tiến trình.

Với pool, tối thiểu nên theo dõi số phần tử active, idle, số tác vụ đang chờ, thời gian chờ mượn, thời gian giữ và số lần timeout. Chỉ số `active` luôn bằng giới hạn tối đa không tự động chứng minh pool quá nhỏ; cần xem đồng thời queue wait, thời gian xử lý và năng lực downstream.

Đo trong điều kiện tải đại diện và quan sát cả lúc tăng tải lẫn lúc tải giảm. Nếu bộ nhớ không giảm ngay sau khi tải giảm, hãy xác định đó là heap đã commit, object còn reachable, cache/pool giữ lại hay native memory chưa được giải phóng. Các nguyên nhân này cần cách xử lý khác nhau.

## 9. Phân biệt các dạng vấn đề thường gặp

| Hiện tượng | Nguyên nhân có thể có | Cách kiểm tra |
| --- | --- | --- |
| GC chạy dày khi throughput tăng | Allocation rate cao, nhiều object trung gian | JFR allocation profiling, bytes allocated/request, GC logs |
| Heap tăng dần qua nhiều chu kỳ tải | Tham chiếu còn giữ, cache không giới hạn, listener/ThreadLocal chưa dọn | Heap dump, dominator tree, đường tham chiếu từ GC root |
| RSS tăng nhưng heap ổn định | Direct buffer, native allocation, thread stack hoặc thư viện native | Native Memory Tracking, direct memory metrics, số thread và RSS |
| Số thread tăng liên tục | Tạo thread theo request, executor không giới hạn hoặc thread không kết thúc | Thread dump, thread count theo thời gian, vòng đời executor |
| File descriptor hoặc socket tăng | Thiếu `close()`, timeout không phù hợp hoặc kết nối không được loại bỏ | Theo dõi descriptor/socket, kiểm tra mọi nhánh exception và timeout |
| Request chờ pool lâu | Pool nhỏ, tài nguyên bị giữ quá lâu hoặc downstream chậm | Active/idle/pending, acquisition latency, thời gian giữ và latency downstream |
| Pool có nhiều phần tử idle nhưng memory vẫn cao | Giới hạn idle lớn hoặc thời gian giữ quá dài | Pool size theo thời gian, idle lifetime, eviction và footprint mỗi phần tử |
| Lỗi dữ liệu xuất hiện khi tái sử dụng | Reset thiếu, trả tài nguyên quá sớm hoặc truy cập đồng thời | Kiểm tra quyền sở hữu, reset logic và đường đi trả pool |

Khi điều tra, nên xác định trước tài nguyên nào tăng, tăng ở trạng thái nào và chủ sở hữu của nó là ai. Sau đó đối chiếu thời điểm tăng với tải, deploy, lỗi downstream và các thao tác tạo/đóng. Một con số bộ nhớ cao tại một thời điểm không đủ để kết luận có rò rỉ; cần xem xu hướng, giới hạn và khả năng giải phóng sau khi tải giảm.

## 10. Quy trình ra quyết định

Khi cân nhắc cấp phát mới, giữ lại, tái sử dụng hoặc thu hồi, có thể đi theo trình tự sau:

1. **Xác định chủ sở hữu và vòng đời:** thành phần nào tạo tài nguyên, ai được sử dụng và ai chịu trách nhiệm đóng hoặc trả lại?
2. **Đo chi phí tạo mới:** thời gian cấp phát, khởi tạo, CPU, memory và chi phí hệ thống bên ngoài.
3. **Đo chi phí giữ lại:** dung lượng, số lượng, thời gian idle và giới hạn của JVM, container hoặc dịch vụ downstream.
4. **Đo chi phí tái sử dụng:** thời gian chờ, reset, đồng bộ, kiểm tra tính hợp lệ và rủi ro trạng thái cũ.
5. **Đặt giới hạn:** số lượng tối đa, dung lượng tối đa, queue, timeout, TTL hoặc idle lifetime.
6. **Bảo đảm thu hồi:** mọi đường đi thành công, lỗi, hủy và shutdown đều đóng hoặc trả tài nguyên đúng cách.
7. **Kiểm chứng dưới tải:** so sánh throughput, p95/p99 latency, allocation rate, GC, RSS, pool wait và error rate trước/sau.

Ví dụ, nếu một ứng dụng tạo kết nối DB mới cho mỗi thao tác, connection pool có thể giảm chi phí handshake và ổn định thời gian xử lý. Nhưng nếu pool được đặt quá lớn, ứng dụng có thể giữ nhiều kết nối nhàn rỗi và làm DB cạn giới hạn connection. Cần đo thời gian tạo kết nối, thời gian giữ, tỷ lệ active/idle và thời gian chờ mượn để chọn giới hạn phù hợp.

Tương tự, nếu ứng dụng tạo nhiều object nhỏ, pool object chưa chắc là giải pháp. Trước hết hãy dùng profiler để tìm allocation hot spot, giảm object trung gian khi điều đó làm mã rõ ràng hơn và đo lại. Nếu pool làm tăng contention hoặc giữ object lâu, tổng chi phí có thể cao hơn cấp phát trực tiếp.

## 11. Nguyên tắc thực hành

- Cấp phát gần nơi sử dụng và giữ vòng đời ngắn khi chi phí tạo mới thấp.
- Chỉ tái sử dụng khi phần chi phí khởi tạo tiết kiệm được lớn hơn chi phí giữ, mượn, reset và trả tài nguyên.
- Giới hạn mọi pool, cache và hàng đợi có thể tăng theo tải.
- Đặt timeout cho các thao tác chờ tài nguyên và I/O; chọn timeout theo deadline của request và đặc tính dịch vụ.
- Dùng cấu trúc quản lý vòng đời như `try-with-resources` cho file, socket, statement và tài nguyên `AutoCloseable`.
- Tách việc trả tài nguyên về pool khỏi việc đóng tài nguyên vật lý; tuân thủ hợp đồng của thư viện quản lý pool.
- Không dựa vào GC để đóng file, socket, connection hoặc giải phóng native memory đúng thời điểm.
- Xóa dữ liệu theo request trước khi tái sử dụng buffer, object hoặc worker context.
- Theo dõi cả heap, off-heap, thread, file descriptor, socket và pool metrics trong cùng một bức tranh vận hành.
- Đánh giá bằng tải đại diện và số liệu trước/sau, không tối ưu chỉ dựa trên cảm giác hoặc một chỉ số đơn lẻ.

Quản lý tốt vòng đời tài nguyên là cân bằng giữa chi phí tạo mới và chi phí giữ lại. Tạo mới quá thường xuyên gây áp lực cấp phát, GC, I/O và khởi tạo. Giữ lại quá nhiều làm tăng footprint và chiếm năng lực hữu hạn. Tái sử dụng đúng chỗ giúp giảm công việc lặp lại, còn thu hồi đúng lúc giúp hệ thống phục hồi sau tải và duy trì giới hạn an toàn. Quyết định phù hợp phải dựa trên loại tài nguyên, đặc tính tải, giới hạn của môi trường chạy và số liệu đo được.
