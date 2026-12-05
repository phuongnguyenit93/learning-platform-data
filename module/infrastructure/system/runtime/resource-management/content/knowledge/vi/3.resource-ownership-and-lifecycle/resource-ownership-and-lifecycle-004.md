# Phạm vi sống của tài nguyên và nguyên tắc thu hồi theo phạm vi

## Mục tiêu

Một tài nguyên runtime cần có thời điểm bắt đầu sử dụng, chủ thể chịu trách nhiệm quản lý và điều kiện kết thúc rõ ràng. Nếu tài nguyên được cấp phát trong một phạm vi nhưng không được thu hồi khi phạm vi đó kết thúc, ứng dụng có thể giữ file descriptor, socket, kết nối cơ sở dữ liệu, buffer hoặc bộ nhớ native lâu hơn nhu cầu. Khi lỗi lặp lại theo từng request hay từng tác vụ, lượng tài nguyên bị giữ lại có thể tăng dần cho đến khi hệ thống nghẽn hoặc cạn giới hạn.

Trong module quản lý tài nguyên runtime, ownership và lifecycle là nền tảng để kiểm soát CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm. Bài học này giúp người học:

- Phân biệt phạm vi biến, phạm vi sống của đối tượng và vòng đời của tài nguyên bên ngoài JVM.
- Xác định ai sở hữu tài nguyên, ai chỉ mượn tài nguyên và khi nào quyền sở hữu được chuyển giao.
- Thiết kế việc cấp phát, sử dụng và thu hồi theo phạm vi của request, task, transaction, session hoặc ứng dụng.
- Dùng cơ chế đóng tài nguyên có tính xác định, kể cả khi có lỗi, timeout hoặc hủy tác vụ.
- Nhận diện các trường hợp tài nguyên được chia sẻ, quản lý bởi pool hoặc sử dụng bất đồng bộ.

## 1. Phạm vi sống và vòng đời tài nguyên

**Phạm vi sống (lifetime)** là khoảng thời gian một tài nguyên còn hợp lệ và được phép sử dụng. **Vòng đời (lifecycle)** mô tả các trạng thái và chuyển tiếp của tài nguyên, từ lúc được tạo hoặc nhận quyền sử dụng đến lúc được đóng, trả lại, giải phóng hoặc chuyển giao.

Một vòng đời điển hình gồm các bước:

1. **Acquire**: cấp phát tài nguyên mới hoặc nhận quyền sử dụng tài nguyên từ một chủ sở hữu khác.
2. **Use**: sử dụng tài nguyên trong phạm vi được phép.
3. **Release**: đóng, giải phóng hoặc trả tài nguyên về nơi quản lý.
4. **Verify**: xác nhận tài nguyên đã được thu hồi hoặc không còn được sử dụng.

Ví dụ, một request mở file cấu hình, đọc nội dung rồi kết thúc. File cần được đóng ngay sau khi thao tác đọc hoàn tất, kể cả khi quá trình đọc phát sinh ngoại lệ. Một request khác mượn kết nối từ connection pool thì cần trả kết nối về pool khi hoàn thành; request đó không sở hữu pool và không được đóng pool dùng chung.

Phạm vi sống không nhất thiết trùng với phạm vi khai báo biến. Một biến có thể ra khỏi block nhưng đối tượng vẫn còn được tham chiếu ở nơi khác. Ngược lại, một file hoặc socket có thể đã bị đóng dù biến Java vẫn còn tham chiếu đến wrapper của nó. Vì vậy, không thể chỉ nhìn vào việc biến còn tồn tại hay đã ra khỏi scope để kết luận tài nguyên đã được giải phóng.

### Các phạm vi thường gặp

| Phạm vi | Ví dụ | Thời điểm kết thúc phù hợp |
| --- | --- | --- |
| Biểu thức hoặc block | File tạm chỉ dùng để đọc một lần | Khi block xử lý hoàn tất |
| Một thao tác | Buffer phục vụ một lần mã hóa hoặc giải mã | Khi thao tác kết thúc |
| Một request | Kết nối được mượn, context và bộ đếm của request | Khi response hoàn tất hoặc request bị hủy |
| Một transaction | Statement, cursor và tài nguyên giao dịch | Khi commit hoặc rollback hoàn tất |
| Một task | Tài nguyên riêng của tác vụ nền | Khi task hoàn tất, thất bại hoặc bị hủy |
| Một session | Trạng thái và tài nguyên gắn với phiên người dùng | Khi session hết hạn hoặc được đóng |
| Toàn ứng dụng | Connection pool, scheduler, client dùng chung | Khi ứng dụng dừng theo quy trình |

Chọn phạm vi nhỏ nhất vẫn đáp ứng nhu cầu sử dụng. Tài nguyên sống quá ngắn có thể bị tạo và hủy liên tục, làm tăng chi phí. Tài nguyên sống quá dài có thể chiếm dung lượng, giữ kết nối nhàn rỗi hoặc mang trạng thái cũ sang request khác. Mục tiêu là để thời gian sống khớp với thời gian sở hữu thực tế.

## 2. Ownership: ai chịu trách nhiệm thu hồi?

**Ownership (quyền sở hữu)** xác định thành phần chịu trách nhiệm quản lý vòng đời của tài nguyên. Một thiết kế rõ ràng cần trả lời được ba câu hỏi:

- Ai tạo tài nguyên hoặc nhận nó từ pool?
- Thành phần nào được phép sử dụng và thành phần nào chỉ mượn?
- Ai phải đóng, giải phóng hoặc trả tài nguyên khi công việc kết thúc?

Một nguyên tắc dễ áp dụng là: mỗi tài nguyên có một chủ sở hữu chịu trách nhiệm thu hồi tại một thời điểm. Các thành phần khác có thể mượn tài nguyên trong thời hạn và điều kiện do chủ sở hữu quy định. Nếu chuyển quyền sở hữu, việc chuyển giao phải rõ ràng để bên nhận tiếp tục chịu trách nhiệm.

### Sở hữu và mượn tài nguyên

Giả sử một dịch vụ có một connection pool dùng chung:

- Thành phần khởi tạo ứng dụng tạo pool và sở hữu vòng đời của pool.
- Một request mượn một connection từ pool.
- Request sử dụng connection trong transaction rồi đóng wrapper connection để trả nó về pool.
- Thành phần quản lý ứng dụng đóng pool khi shutdown.

Request không được đóng pool vì điều đó sẽ ảnh hưởng đến các request khác. Ngược lại, nếu request không trả connection, pool dần cạn connection khả dụng.

Có thể mô tả hợp đồng bằng bảng:

| Hành động | Chủ sở hữu | Bên mượn |
| --- | --- | --- |
| Tạo tài nguyên | Được phép | Thường không |
| Sử dụng trong thời hạn được cấp | Có | Có |
| Đóng toàn bộ tài nguyên | Có trách nhiệm | Không, trừ khi hợp đồng chuyển quyền quy định |
| Trả lease hoặc handle về chủ sở hữu | Không áp dụng nếu đang sở hữu | Có trách nhiệm |
| Chuyển quyền sở hữu | Phải bàn giao rõ ràng | Chỉ trở thành chủ sở hữu sau khi nhận bàn giao |

Với API có tên phương thức dễ gây hiểu nhầm, hãy đọc hợp đồng của API. Chẳng hạn, close trên một connection do pool cấp thường có nghĩa là trả connection về pool, trong khi close trên pool có nghĩa là dừng và giải phóng chính pool đó.

### Tránh ownership mơ hồ

Các lỗi thiết kế thường xuất hiện khi nhiều thành phần cùng nghĩ thành phần khác sẽ thu hồi tài nguyên:

- Hàm tạo socket nhưng không nói rõ ai đóng socket.
- Hàm trả về một stream đã mở nhưng tài liệu không nói bên gọi phải đóng.
- Một callback lưu lại buffer sau khi hàm gọi đã trả buffer về pool.
- Nhiều thành phần cùng gọi close trên một đối tượng mà không có quy ước an toàn.

Hãy làm rõ ownership trong tên API, kiểu trả về, tài liệu và cấu trúc code. Nếu một hàm trả về tài nguyên đã mở, hợp đồng cần nêu bên nhận có quyền sở hữu và phải đóng nó. Nếu hàm chỉ mượn tài nguyên, cần nêu thời hạn mượn và cấm lưu hoặc sử dụng sau khi phạm vi kết thúc.

## 3. Thu hồi theo phạm vi trong Java

Với tài nguyên triển khai giao diện **AutoCloseable**, Java cung cấp câu lệnh **try-with-resources** để đóng tài nguyên một cách xác định khi block kết thúc. Cơ chế này xử lý cả luồng chạy bình thường lẫn trường hợp có exception hoặc return.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public class ConfigReader {
    public String readFirstLine(Path path) throws IOException {
        try (BufferedReader reader = Files.newBufferedReader(path)) {
            return reader.readLine();
        }
    }
}
~~~

Trong ví dụ, reader được tạo và sở hữu trong phạm vi try. Khi phương thức trả kết quả hoặc phát sinh IOException, Java vẫn gọi close trên reader trước khi rời block. Người đọc không cần viết nhánh đóng riêng cho từng đường đi.

Khi có nhiều tài nguyên trong cùng câu lệnh try-with-resources, chúng được đóng theo thứ tự ngược với thứ tự khởi tạo. Ví dụ, nếu mở stream rồi bọc stream trong reader, reader sẽ đóng trước, sau đó stream gốc được đóng. Cần lưu ý wrapper có thể đã đóng tài nguyên bên dưới; hãy sử dụng các lớp và hợp đồng đóng được thiết kế để phối hợp với nhau.

### Dùng finally khi API không hỗ trợ AutoCloseable

Nếu tài nguyên không triển khai AutoCloseable hoặc cần gọi thao tác trả tài nguyên chuyên biệt, dùng try/finally:

~~~java
Lock lock = sharedLock;
lock.lock();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
~~~

Khóa không phải file hay socket, nhưng cũng là tài nguyên đồng bộ cần được trả lại. Nếu bỏ qua unlock khi có exception, các thread khác có thể chờ vô hạn. Với semaphore, permit đã acquire cũng cần được release trong finally.

### Đóng theo thứ tự phụ thuộc

Khi tài nguyên A phụ thuộc vào tài nguyên B, cần đóng A trước B. Ví dụ, một reader phụ thuộc vào stream nền. Khi dùng try-with-resources, khai báo tài nguyên theo thứ tự tạo để Java đóng theo thứ tự ngược lại.

~~~java
try (java.io.InputStream input = Files.newInputStream(path);
     java.io.BufferedReader reader = new java.io.BufferedReader(
         new java.io.InputStreamReader(input))) {
    process(reader.readLine());
}
~~~

Ở đây reader được tạo sau input nên được đóng trước. Trong thực tế, wrapper thường đóng luôn stream nền; khai báo riêng stream chỉ cần thiết nếu hợp đồng hoặc cấu trúc xử lý yêu cầu. Tránh đóng lặp một tài nguyên nếu API không đảm bảo close idempotent.

## 4. Áp dụng scope cho từng loại tài nguyên runtime

Không phải mọi tài nguyên đều được thu hồi bằng cùng một thao tác. Cần phân biệt bộ nhớ do garbage collector quản lý, tài nguyên native có thao tác đóng rõ ràng, tài nguyên được quản lý bởi pool và năng lực được cấp theo hạn mức.

### Heap object và tham chiếu

Đối tượng trên heap thường được JVM thu hồi bộ nhớ khi không còn reachable và collector quyết định thực hiện garbage collection. Thời điểm thu hồi không được bảo đảm trùng với thời điểm block kết thúc. Rời khỏi scope chỉ làm biến cục bộ không còn được sử dụng; đối tượng vẫn có thể sống nếu còn tham chiếu từ field, collection, cache, listener, callback hoặc task nền.

Ví dụ, một cache không có giới hạn có thể giữ hàng triệu object dù mỗi request đã hoàn tất. Vấn đề ở đây là tham chiếu giữ object sống quá lâu, không phải thiếu lệnh close. Cách xử lý là xác định owner của cache, đặt giới hạn kích thước hoặc thời gian sống, loại bỏ entry khi hết hạn và tránh giữ tham chiếu request trong đối tượng sống lâu.

Không gọi System.gc() như một cơ chế thu hồi theo scope. Đây không phải cam kết rằng object cụ thể sẽ được giải phóng ngay. Hãy quản lý tham chiếu và giới hạn dung lượng theo đúng vòng đời nghiệp vụ.

### Off-heap và native memory

Off-heap có thể đến từ direct ByteBuffer, thư viện native, bộ nhớ được ánh xạ hoặc API quản lý vùng nhớ riêng. Bộ nhớ loại này có thể không nằm trong heap nhưng vẫn tiêu thụ RAM và bị giới hạn bởi container hoặc tiến trình.

Không giả định rằng bỏ tham chiếu Java sẽ giải phóng native memory ngay lập tức. Với API có cơ chế close hoặc arena/scope, hãy tạo vùng nhớ trong phạm vi rõ ràng và đóng vùng đó khi toàn bộ thao tác sử dụng đã kết thúc. Với API khác, tuân thủ chính xác cơ chế giải phóng do thư viện cung cấp; không dùng thủ thuật nội bộ của JVM để ép thu hồi.

Nếu buffer được truyền sang tác vụ bất đồng bộ, phạm vi sở hữu phải kéo dài cho đến khi tác vụ cuối cùng ngừng truy cập buffer. Trả buffer về pool hoặc đóng arena trước thời điểm đó có thể gây lỗi dữ liệu, truy cập vùng nhớ đã giải phóng hoặc hỏng tiến trình.

### File, stream và socket

File descriptor và socket là tài nguyên hữu hạn của hệ điều hành. Mỗi thao tác mở cần có đường đi đóng tương ứng. Dùng try-with-resources cho stream, reader, writer, channel hoặc socket khi API hỗ trợ AutoCloseable.

~~~java
import java.io.IOException;
import java.net.Socket;

public class ClientCall {
    public void sendRequest(String host, int port) throws IOException {
        try (Socket socket = new Socket(host, port)) {
            socket.setSoTimeout(2_000);
            writeRequest(socket.getOutputStream());
            readResponse(socket.getInputStream());
        }
    }

    private void writeRequest(java.io.OutputStream out) throws IOException {
        out.write("ping\n".getBytes(java.nio.charset.StandardCharsets.UTF_8));
        out.flush();
    }

    private void readResponse(java.io.InputStream in) throws IOException {
        int firstByte = in.read();
        if (firstByte == -1) {
            throw new IOException("Peer closed the connection");
        }
    }
}
~~~

Socket được đóng khi phương thức hoàn tất hoặc thất bại. Timeout đọc giúp tránh chờ vô hạn trong thao tác đọc; timeout không thay thế việc đóng socket. Với kết nối dài hạn, owner có thể là một client hoặc session; cần có chính sách đóng khi session hết hạn hoặc ứng dụng shutdown.

### Connection pool và lease

Pool là chủ sở hữu các kết nối vật lý và quản lý việc tái sử dụng. Request chỉ nhận một lease hoặc handle trong thời gian cần dùng. Khi hoàn tất, request đóng handle theo hợp đồng của pool để trả connection về trạng thái có thể tái sử dụng.

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        performDatabaseWork(connection);
        connection.commit();
    } catch (Exception error) {
        connection.rollback();
        throw error;
    }
}
~~~

Với JDBC, đóng Connection lấy từ DataSource/pool thường trả connection về pool thay vì đóng kết nối vật lý. Cấu hình pool thuộc phạm vi ứng dụng và cần được đóng khi ứng dụng dừng. Không tạo pool mới cho mỗi request, và không đóng pool từ code xử lý request.

Transaction cũng có phạm vi riêng. Statement, ResultSet và connection cần được đóng hoặc trả về đúng lúc; transaction cần commit hoặc rollback trước khi connection quay lại pool. Trả connection khi transaction còn dang dở có thể làm rò rỉ trạng thái hoặc gây lỗi cho request tiếp theo.

### Buffer và tài nguyên mượn từ pool

Một buffer được cấp từ pool có thể phải trả bằng release(), close() hoặc thao tác riêng của thư viện. Hãy theo đúng hợp đồng thay vì giả định mọi buffer đều có thể tự giải phóng.

~~~java
BufferLease lease = bufferPool.acquire();
try {
    ByteBuffer buffer = lease.buffer();
    encodeMessage(buffer);
    send(buffer);
} finally {
    lease.close();
}
~~~

Ví dụ minh họa lease có thể đóng để trả buffer. Nếu send() chỉ xếp buffer vào hàng đợi bất đồng bộ và sẽ đọc buffer sau khi phương thức trả về, việc đóng lease ở đây là quá sớm. Khi đó cần chuyển ownership của lease sang callback hoặc task gửi và chỉ đóng sau khi tác vụ đã hoàn tất hoặc bị hủy an toàn.

### Thread, task và CPU

CPU không phải đối tượng có thể close như file, nhưng thời gian CPU là năng lực hữu hạn cần được giới hạn. Một task cần có phạm vi thực thi, deadline, điều kiện hủy và chủ thể chịu trách nhiệm chờ hoặc thu hồi nó.

Thread hoặc executor cũng có vòng đời. Executor dùng chung thường do ứng dụng sở hữu; request gửi task vào executor chỉ sở hữu task của mình. Request không được shutdown executor dùng chung khi hoàn tất.

~~~java
ExecutorService executor = Executors.newFixedThreadPool(8);
try {
    runApplication(executor);
} finally {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            executor.shutdownNow();
        }
    } catch (InterruptedException interrupted) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

Đoạn mã minh họa vòng đời executor ở phạm vi ứng dụng. Trong dịch vụ thực tế, phần khởi tạo và shutdown nên nằm trong lifecycle hook của framework hoặc thành phần quản lý ứng dụng. Không đặt đoạn shutdown này trong từng request nếu executor được chia sẻ.

Task bị hủy cần hợp tác dừng: kiểm tra interrupt, đặt timeout cho I/O và giải phóng tài nguyên trong finally hoặc try-with-resources. Gọi cancel không đảm bảo mọi thao tác I/O hoặc mã native dừng ngay. Chỉ thu hồi buffer hay connection sau khi chắc chắn task không còn truy cập chúng.

## 5. Scope lồng nhau và chuyển giao ownership

Ứng dụng thường có nhiều phạm vi lồng nhau. Một ứng dụng sở hữu pool; một request mượn connection; một transaction sử dụng connection; một truy vấn tạo statement và result set. Khi transaction kết thúc, statement và result set phải đóng trước khi connection được trả lại pool. Khi ứng dụng shutdown, pool mới được đóng.

<pre>
Ứng dụng
└── Connection pool (ứng dụng sở hữu)
    └── Request (mượn connection)
        └── Transaction
            ├── Statement
            └── ResultSet

Kết thúc truy vấn: đóng ResultSet và Statement
Kết thúc transaction: commit/rollback
Kết thúc request: trả connection về pool
Shutdown ứng dụng: đóng connection pool
</pre>

Một phạm vi con không được giữ tài nguyên sau khi phạm vi cha đã kết thúc, trừ khi ownership được chuyển giao rõ ràng. Nếu request tạo task nền tiếp tục dùng connection sau khi response hoàn tất, connection không còn thuộc thời gian sống của request. Cần chuyển quyền sở hữu sang task và bảo đảm task có deadline, cancellation và cleanup riêng; thường tốt hơn là task nền tự mượn tài nguyên trong phạm vi thực thi của nó.

### Quy tắc chuyển giao

Khi chuyển ownership, cần xác định:

1. Thời điểm bên nhận bắt đầu chịu trách nhiệm.
2. Bên giao có còn được phép sử dụng tài nguyên hay không.
3. Ai thu hồi nếu quá trình chuyển giao thất bại.
4. Điều gì xảy ra khi task nhận bị hủy hoặc không thể khởi chạy.

Nếu không có chuyển giao, bên tạo hoặc bên đã acquire vẫn là owner và phải đóng tài nguyên. Không dựa vào quy ước ngầm như “callback chắc chắn sẽ đóng”; phải có xử lý cho trường hợp callback không chạy.

### Tài nguyên dùng chung

Một số tài nguyên được nhiều request sử dụng đồng thời. Trong trường hợp đó, một owner quản lý vòng đời chung, còn người dùng nhận handle hoặc quyền truy cập có giới hạn. Ví dụ:

- Một HTTP client dùng chung được ứng dụng tạo và đóng khi shutdown.
- Mỗi request dùng client để gửi yêu cầu nhưng không đóng client.
- Một cache dùng chung có chính sách eviction và giới hạn dung lượng.
- Một scheduler dùng chung nhận task; mỗi task vẫn có trạng thái và thời hạn riêng.

Nếu thư viện dùng reference counting, mỗi lần retain/acquire phải có một release tương ứng. Cần tránh release hai lần hoặc quên release trên nhánh lỗi. Reference counting chỉ an toàn khi hợp đồng API và cách đồng bộ được hiểu rõ.

## 6. Lỗi thường gặp khi quản lý scope

| Lỗi | Hậu quả | Cách thiết kế lại |
| --- | --- | --- |
| Mở file/socket nhưng không đóng ở nhánh exception | Tăng số file descriptor hoặc socket đang mở | Dùng try-with-resources hoặc finally |
| Request đóng pool dùng chung | Các request khác mất kết nối | Chỉ owner ở phạm vi ứng dụng đóng pool |
| Request quên trả connection | Pool cạn connection khả dụng | Đặt connection trong try-with-resources; cấu hình timeout lấy connection |
| Task nền dùng buffer sau khi buffer đã trả pool | Dữ liệu bị ghi đè hoặc truy cập vùng nhớ không còn hợp lệ | Chuyển lease cho task và trả sau khi task kết thúc |
| Cache giữ object vô thời hạn | Heap tăng và GC hoạt động nhiều | Đặt giới hạn kích thước, TTL và chính sách eviction |
| Task không kiểm tra interrupt hoặc timeout | Task sống dai, giữ thread và tài nguyên | Thiết kế cancellation hợp tác và deadline cho I/O |
| Executor dùng chung bị shutdown theo từng request | Các request sau không thể submit task | Đưa executor vào lifecycle của ứng dụng |
| Tài nguyên được đóng ở nhiều nơi không thống nhất | Đóng lặp, lỗi trạng thái hoặc race condition | Quy định một owner và hợp đồng chuyển giao |
| Chỉ dựa vào garbage collection để giải phóng native resource | Tài nguyên bên ngoài JVM bị giữ lâu hơn dự kiến | Dùng API close/release có tính xác định |

Một lỗi phổ biến khác là tạo tài nguyên ở một scope rồi lưu nó vào static field hoặc singleton mà không có chính sách kết thúc. Việc chuyển tham chiếu sang đối tượng sống lâu đã kéo dài lifetime của tài nguyên. Nếu thật sự cần chia sẻ, owner dài hạn phải có giới hạn, health check, timeout và lifecycle shutdown rõ ràng.

## 7. Quan sát và xác minh vòng đời

Ownership chỉ hữu ích khi có thể kiểm tra trong lúc ứng dụng chạy. Hãy ghi nhận số lượng tài nguyên được mở, đang được sử dụng, đang chờ và đã trả lại. Các chỉ số nên có nhãn theo loại tài nguyên và phạm vi, nhưng tránh đưa ID người dùng hoặc dữ liệu nhạy cảm vào metric label.

| Loại tài nguyên | Chỉ số nên theo dõi | Dấu hiệu bất thường |
| --- | --- | --- |
| File descriptor/socket | Số đang mở, số tạo/đóng, lỗi mở mới | Số đang mở tăng liên tục dù tải đã giảm |
| Connection pool | Active, idle, pending, acquire timeout, thời gian giữ connection | Active chạm max lâu, pending tăng hoặc thời gian giữ tăng |
| Buffer/off-heap | Dung lượng cấp phát, đang dùng, số lease, số lần release | Dung lượng không giảm sau khi tác vụ kết thúc |
| Heap | Used heap, allocation rate, GC pause, số object giữ lại | Live set tăng qua các chu kỳ tải tương tự |
| Thread/task | Số thread, task đang chạy/chờ, task bị hủy, thời gian hoàn tất | Hàng đợi tăng, thread không giảm hoặc task quá deadline |
| Semaphore/permit | Permit đã dùng, permit còn lại, thời gian chờ | Permit không được trả hoặc thời gian chờ kéo dài |

Một phép kiểm tra thực tế là chạy tải ổn định, dừng tải, chờ hệ thống hoàn tất công việc còn lại rồi quan sát tài nguyên. Số lượng tài nguyên tạm thời có thể tăng trong lúc tải cao; điều cần chú ý là sau khi tải kết thúc, các tài nguyên theo scope ngắn có quay về mức nền hay không.

Để điều tra một pool:

1. Ghi nhận giới hạn tối đa và timeout acquire.
2. Quan sát active, idle và pending trong lúc tải.
3. Ghi thời gian giữ lease hoặc connection.
4. Dừng tải và chờ request/task đang chạy kết thúc.
5. Kiểm tra tài nguyên có được trả về và số pending có trở về không.

Với file và socket, so sánh số handle đang mở trước và sau một chu kỳ tải. Với heap, phân biệt object còn reachable với native memory; heap dump không thể hiện đầy đủ mọi vùng off-heap. Với task, kiểm tra cả task hoàn tất lẫn task bị hủy và bảo đảm cleanup xảy ra ở cả hai trường hợp.

Không kết luận có memory leak chỉ từ một lần đo heap cao. Heap có thể giữ vùng đã cấp phát để tái sử dụng; cần xem xu hướng live set sau GC, số tham chiếu giữ object và các chỉ số native/container. Tương tự, connection pool giữ một lượng connection idle theo cấu hình không tự động là leak; cần so với giới hạn và hành vi mong đợi.

## 8. Thiết kế một scope an toàn

Khi thiết kế một thao tác có sử dụng tài nguyên, có thể áp dụng trình tự sau:

1. **Chọn owner**: xác định thành phần tạo hoặc nhận tài nguyên và chịu trách nhiệm kết thúc vòng đời.
2. **Chọn phạm vi**: đặt phạm vi sống vừa đủ cho công việc, chẳng hạn một request, transaction hoặc task.
3. **Acquire có giới hạn**: đặt timeout, giới hạn số lượng hoặc deadline phù hợp để không chờ vô hạn.
4. **Giữ quyền sử dụng trong scope**: không lưu handle ra ngoài nếu chưa chuyển ownership.
5. **Cleanup trong mọi đường đi**: dùng try-with-resources, finally hoặc lifecycle hook; xử lý cả exception, timeout, cancellation và shutdown.
6. **Đóng theo thứ tự phụ thuộc**: tài nguyên con được đóng trước tài nguyên cha.
7. **Xác minh**: đo số lượng được acquire và release, phát hiện chênh lệch kéo dài.

Ví dụ một phương thức xử lý request mượn connection và semaphore permit:

~~~java
public Result handle(Request request) throws Exception {
    if (!concurrencyLimit.tryAcquire(500, TimeUnit.MILLISECONDS)) {
        throw new TimeoutException("Request capacity is exhausted");
    }

    try {
        try (Connection connection = dataSource.getConnection()) {
            connection.setNetworkTimeout(
                commandExecutor,
                2_000
            );
            return executeRequest(connection, request);
        }
    } finally {
        concurrencyLimit.release();
    }
}
~~~

Trong ví dụ, request mượn một permit và một connection. Permit luôn được trả trong finally; connection được trả về pool khi block try kết thúc. Pool và semaphore được giả định là tài nguyên dùng chung do thành phần ở phạm vi ứng dụng sở hữu. Ví dụ cần điều chỉnh theo API thực tế: không phải driver nào cũng hỗ trợ network timeout, và timeout của một thao tác không thay thế deadline tổng thể của request.

## 9. Checklist rà soát ownership và lifecycle

- [ ] Mỗi tài nguyên có owner được xác định rõ.
- [ ] API phân biệt rõ tài nguyên được sở hữu với tài nguyên chỉ được mượn.
- [ ] Phạm vi sống không vượt quá nhu cầu sử dụng thực tế.
- [ ] Mọi thao tác acquire đều có thao tác release tương ứng.
- [ ] Cleanup chạy khi hoàn tất bình thường, exception, timeout và cancellation.
- [ ] Tài nguyên con được đóng trước tài nguyên cha.
- [ ] Không trả buffer, lease hoặc connection khi task vẫn còn sử dụng.
- [ ] Tài nguyên dùng chung chỉ được đóng bởi owner ở phạm vi phù hợp.
- [ ] Task và thread có deadline, cancellation và quy trình shutdown.
- [ ] Có metric hoặc log để đối chiếu số lượng acquire/release và thời gian giữ tài nguyên.

Khi ownership, phạm vi sống và thao tác thu hồi được thiết kế đồng bộ, ứng dụng có thể giải phóng tài nguyên đúng thời điểm, hạn chế rò rỉ và tránh giữ tài nguyên dùng chung ngoài ý muốn. Đây là cơ sở để kiểm soát tải, đặt timeout và chẩn đoán nghẽn tài nguyên ở cấp JVM lẫn container.
