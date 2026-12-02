# Non-blocking Servlet I/O và callback đọc ghi

Một ứng dụng web có thể xử lý request bất đồng bộ nhưng vẫn bị chặn khi đọc hoặc ghi dữ liệu. Ví dụ, Servlet gọi một dịch vụ xử lý lâu bằng AsyncContext nhưng sau đó dùng ServletInputStream.read() hoặc ServletOutputStream.write() theo cách blocking; thread thực thi vẫn có thể phải chờ client gửi dữ liệu hoặc nhận dữ liệu.

Servlet 3.1 bổ sung **non-blocking I/O** cho request và response thông qua **ReadListener** và **WriteListener**. Container gọi callback khi thao tác đọc hoặc ghi có thể tiến hành mà không chặn thread. Ứng dụng cần kiểm tra trạng thái isReady(), đọc/ghi phần dữ liệu có thể xử lý, rồi trả quyền điều khiển cho container khi phải chờ I/O tiếp theo.

Non-blocking I/O hữu ích cho upload/download lớn, streaming, proxy và client có tốc độ truyền không ổn định. Tuy nhiên, nó đòi hỏi quản lý trạng thái, buffer và backpressure cẩn thận. Chuyển sang callback không tự động làm logic nghiệp vụ nhanh hơn; nếu callback chạy truy vấn database lâu hoặc giữ dữ liệu không giới hạn trong bộ nhớ, hệ thống vẫn có thể nghẽn.

## 1. Phân biệt asynchronous processing và non-blocking I/O

Hai khả năng này giải quyết hai phần khác nhau của request lifecycle:

| Cơ chế | Có từ | Mục tiêu | API tiêu biểu |
|---|---|---|---|
| Asynchronous request processing | Servlet 3.0 | Cho phép Servlet nhường thread xử lý request trong khi chờ công việc khác hoàn tất | AsyncContext, startAsync(), dispatch(), complete() |
| Non-blocking Servlet I/O | Servlet 3.1 | Đọc request body và ghi response body khi I/O sẵn sàng, không chặn thread chờ socket | ReadListener, WriteListener, isReady(), isFinished() |

AsyncContext không đồng nghĩa với non-blocking I/O. AsyncContext cho phép request tiếp tục tồn tại sau khi phương thức service ban đầu trả về. Nhưng nếu một thread trong tác vụ bất đồng bộ gọi API đọc/ghi blocking, thread đó vẫn bị giữ trong lúc chờ.

Ngược lại, non-blocking I/O sử dụng callback để xử lý dữ liệu khi stream sẵn sàng. Trong thực tế, ứng dụng thường kết hợp hai cơ chế: bắt đầu async request, đăng ký ReadListener hoặc WriteListener, sau đó hoàn tất request khi đã đọc/xử lý/ghi xong.

~~~mermaid
flowchart TD
    A[HTTP request enters Servlet] --> B{Need asynchronous work?}
    B -->|No| C[Blocking Servlet flow]
    B -->|Yes| D[startAsync]
    D --> E{Need non-blocking body I/O?}
    E -->|No| F[AsyncContext.start or dispatch]
    E -->|Yes| G[Register ReadListener / WriteListener]
    G --> H[Container invokes callback when ready]
    H --> I[Read or write while isReady]
    I --> J{More data?}
    J -->|Yes| H
    J -->|No| K[complete or dispatch]
~~~

Tomcat có thể dùng NIO ở tầng Connector để theo dõi nhiều socket, nhưng điều đó không tự chuyển mọi thao tác ServletInputStream/ServletOutputStream của ứng dụng thành non-blocking. Ứng dụng phải sử dụng đúng API Servlet 3.1.

## 2. Điều kiện để dùng non-blocking I/O

Non-blocking Servlet I/O chỉ hoạt động trong ngữ cảnh được Servlet specification cho phép, thông thường là sau khi request chuyển sang asynchronous mode hoặc trong một HTTP upgrade connection. Với ứng dụng web thông thường, cần bảo đảm:

1. Servlet hỗ trợ async.
2. Tất cả Filter trong chuỗi xử lý request cũng cho phép async.
3. Request đã gọi startAsync() trước khi đăng ký listener.
4. Listener được đăng ký trên đúng stream và không đăng ký lặp.
5. Ứng dụng chỉ đọc/ghi khi stream báo sẵn sàng.
6. Request chưa bị complete hoặc dispatch theo một luồng khác làm mất hiệu lực thao tác hiện tại.

Ví dụ khai báo async support trong web.xml:

~~~xml
<filter>
    <filter-name>traceFilter</filter-name>
    <filter-class>com.example.TraceFilter</filter-class>
    <async-supported>true</async-supported>
</filter>
<filter-mapping>
    <filter-name>traceFilter</filter-name>
    <url-pattern>/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
</filter-mapping>

<servlet>
    <servlet-name>streamServlet</servlet-name>
    <servlet-class>com.example.StreamServlet</servlet-class>
    <async-supported>true</async-supported>
</servlet>
<servlet-mapping>
    <servlet-name>streamServlet</servlet-name>
    <url-pattern>/stream/*</url-pattern>
</servlet-mapping>
~~~

Nếu dùng annotation:

~~~java
@WebServlet(urlPatterns = "/stream/*", asyncSupported = true)
public class StreamServlet extends HttpServlet {
    // ...
}

@WebFilter(urlPatterns = "/*", asyncSupported = true)
public class TraceFilter implements Filter {
    // ...
}
~~~

Nếu một Filter trong chain không hỗ trợ async, request.isAsyncSupported() có thể trả về false và lời gọi startAsync() sẽ thất bại bằng IllegalStateException. Kiểm tra toàn bộ Filter mapping, kể cả Filter được framework hoặc thư viện đăng ký động.

## 3. ServletInputStream và ReadListener

### 3.1. Ba phương thức cần nắm

ServletInputStream cung cấp các phương thức:

- isReady(): cho biết hiện tại có thể đọc mà không chặn thread hay không.
- isFinished(): cho biết toàn bộ request body đã được đọc xong hay chưa.
- setReadListener(ReadListener): đăng ký callback để container thông báo khi dữ liệu có thể đọc.

ReadListener có ba callback:

| Callback | Thời điểm và mục đích |
|---|---|
| onDataAvailable() | Có dữ liệu sẵn sàng để đọc mà không blocking |
| onAllDataRead() | Đã đọc hết request body |
| onError(Throwable) | Xảy ra lỗi trong quá trình đọc hoặc xử lý non-blocking input |

Trong onDataAvailable(), ứng dụng đọc trong khi isReady() là true và stream chưa isFinished(). Khi isReady() chuyển thành false, callback phải trả quyền điều khiển; container sẽ gọi lại khi có dữ liệu tiếp theo.

Không gọi read() trong vòng lặp blocking để chờ dữ liệu mới. Không dùng Thread.sleep() để polling. Cả hai cách đều làm mất lợi ích của non-blocking I/O.

### 3.2. Ví dụ đọc body bằng callback

Ví dụ sau minh họa một Servlet nhận request body theo từng khối nhỏ. Hàm consumeChunk đại diện cho parser streaming hoặc bộ xử lý có giới hạn; nó không được thực hiện truy vấn blocking hoặc giữ toàn bộ body trong heap.

~~~java
import jakarta.servlet.AsyncContext;
import jakarta.servlet.ReadListener;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletInputStream;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebServlet(urlPatterns = "/stream/in", asyncSupported = true)
public class NonBlockingUploadServlet extends HttpServlet {

    @Override
    protected void doPost(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException, ServletException {

        if (!request.isAsyncSupported()) {
            response.sendError(HttpServletResponse.SC_INTERNAL_SERVER_ERROR,
                    "Async processing is not supported");
            return;
        }

        AsyncContext async = request.startAsync();
        async.setTimeout(30_000);

        ServletInputStream input = request.getInputStream();
        input.setReadListener(new ReadListener() {
            private final byte[] buffer = new byte[8192];
            private long totalBytes;
            private static final long MAX_BYTES = 10L * 1024 * 1024;

            @Override
            public void onDataAvailable() throws IOException {
                while (input.isReady() && !input.isFinished()) {
                    int count = input.read(buffer);
                    if (count < 0) {
                        break;
                    }
                    if (count == 0) {
                        break;
                    }

                    totalBytes += count;
                    if (totalBytes > MAX_BYTES) {
                        response.sendError(
                                HttpServletResponse.SC_REQUEST_ENTITY_TOO_LARGE,
                                "Request body too large");
                        async.complete();
                        return;
                    }

                    consumeChunk(buffer, count);
                }
            }

            @Override
            public void onAllDataRead() throws IOException {
                response.setStatus(HttpServletResponse.SC_NO_CONTENT);
                async.complete();
            }

            @Override
            public void onError(Throwable error) {
                getServletContext().log("Non-blocking request read failed", error);
                async.complete();
            }
        });
    }

    private void consumeChunk(byte[] buffer, int length) {
        // Chuyển dữ liệu sang parser/consumer dạng streaming có giới hạn.
        // Không giữ tham chiếu buffer sau khi callback tiếp tục đọc.
    }
}
~~~

Đây là khung minh họa, cần bổ sung xử lý lỗi và quản lý trạng thái phù hợp với ứng dụng thực tế. Nếu consumeChunk cần giữ dữ liệu, phải sao chép đúng phần byte cần thiết vào buffer do ứng dụng sở hữu; buffer dùng lại trong callback sẽ bị ghi đè ở lần đọc tiếp theo. Nếu xử lý chunk có thể blocking, hãy thiết kế hàng đợi có giới hạn và cơ chế phối hợp đọc/tiêu thụ, không đưa dữ liệu vào một queue không giới hạn.

Khi vượt giới hạn body, ví dụ trả 413 rồi complete có thể khiến phần body chưa đọc còn lại phải được xử lý theo chính sách connection của container, bao gồm maxSwallowSize. Ứng dụng nên phối hợp giới hạn ở reverse proxy để từ chối request quá lớn sớm hơn.

### 3.3. Quy tắc đọc an toàn

- Chỉ gọi read() khi isReady() trả true.
- Đọc theo buffer có kích thước hữu hạn.
- Thoát callback ngay khi stream không còn ready.
- Xử lý dữ liệu theo kiểu streaming và giới hạn tổng byte.
- Không giữ buffer tái sử dụng sau khi callback tiếp tục đọc.
- Hoàn tất request khi onAllDataRead() hoặc khi xử lý lỗi đã được quyết định.
- Đóng tài nguyên parser, file tạm hoặc stream đích khi hoàn tất, lỗi hoặc timeout.

onAllDataRead() là tín hiệu container thông báo đã đọc hết body. Không dựa vào một callback onDataAvailable() duy nhất để kết luận body đã hoàn tất.

## 4. ServletOutputStream và WriteListener

### 4.1. isReady() và onWritePossible()

ServletOutputStream cung cấp:

- isReady(): cho biết hiện tại có thể ghi mà không chặn thread hay không.
- setWriteListener(WriteListener): đăng ký callback để container thông báo khi có thể ghi tiếp.

WriteListener có hai callback:

| Callback | Mục đích |
|---|---|
| onWritePossible() | Output stream sẵn sàng nhận thêm dữ liệu |
| onError(Throwable) | Có lỗi trong quá trình ghi non-blocking output |

Trong onWritePossible(), ghi dữ liệu khi output.isReady() vẫn true. Nếu stream chuyển sang not-ready, dừng ghi và trả quyền điều khiển. Container sẽ gọi lại callback khi có thể ghi tiếp.

Nếu ghi khi isReady() là false, thao tác có thể ném IllegalStateException. Không dùng một vòng lặp vô hạn hoặc sleep để đợi socket có thể ghi.

### 4.2. Ví dụ ghi response theo callback

~~~java
import jakarta.servlet.AsyncContext;
import jakarta.servlet.WriteListener;
import jakarta.servlet.ServletOutputStream;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

@WebServlet(urlPatterns = "/stream/out", asyncSupported = true)
public class NonBlockingDownloadServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        byte[] payload = createPayload();
        response.setContentType("application/octet-stream");
        response.setContentLengthLong(payload.length);

        AsyncContext async = request.startAsync();
        async.setTimeout(30_000);

        ServletOutputStream output = response.getOutputStream();
        output.setWriteListener(new WriteListener() {
            private int offset;
            private boolean completed;

            @Override
            public void onWritePossible() throws IOException {
                while (output.isReady() && offset < payload.length) {
                    int count = Math.min(8192, payload.length - offset);
                    output.write(payload, offset, count);
                    offset += count;
                }

                if (offset == payload.length && !completed) {
                    completed = true;
                    async.complete();
                }
            }

            @Override
            public void onError(Throwable error) {
                getServletContext().log("Non-blocking response write failed", error);
                if (!completed) {
                    completed = true;
                    async.complete();
                }
            }
        });
    }

    private byte[] createPayload() {
        return "stream response".getBytes(StandardCharsets.UTF_8);
    }
}
~~~

Ví dụ sử dụng payload nhỏ đã có sẵn trong bộ nhớ để minh họa offset và callback. Với tệp lớn hoặc dữ liệu được tạo dần, không tạo một byte array chứa toàn bộ nội dung. Hãy đọc theo chunk từ nguồn dữ liệu và dùng một buffer/queue có giới hạn; callback ghi sẽ lấy chunk kế tiếp khi output sẵn sàng.

Trong ứng dụng production, cần quản lý lỗi, timeout, response đã commit và việc giải phóng nguồn dữ liệu. Cờ completed trong ví dụ minh họa tránh gọi complete hai lần trong đường đi thông thường; nếu có nhiều thread cùng tác động tới trạng thái, cần đồng bộ hoặc dùng atomic state.

### 4.3. Quy tắc ghi an toàn

- Chỉ ghi khi isReady() là true.
- Ghi một lượng dữ liệu hữu hạn trong mỗi callback.
- Dừng ngay khi output không còn ready.
- Duy trì offset để không gửi lặp hoặc bỏ mất byte.
- Chỉ gọi async.complete() sau khi dữ liệu cuối cùng đã được ghi hoặc khi request kết thúc do lỗi.
- Không ghi thêm vào response sau khi complete.
- Đặt header và status trước khi response bị commit; không cố thay đổi header sau khi đã gửi body.

## 5. Backpressure và quản lý buffer

Non-blocking I/O tách tốc độ producer và tốc độ socket. Một producer có thể tạo dữ liệu nhanh hơn tốc độ client nhận. Nếu ứng dụng tiếp tục tạo chunk và đưa vào queue không giới hạn, heap sẽ tăng cho tới khi GC thrash hoặc OutOfMemoryError.

~~~mermaid
flowchart LR
    P[Data producer] --> Q[Bounded queue]
    Q --> W[WriteListener]
    W --> S[Socket output]
    S --> C[Slow client]
    W -. output not ready .-> B[Pause or throttle producer]
    B -. capacity available .-> P
~~~

Backpressure là cách điều tiết producer theo khả năng tiêu thụ của downstream:

1. Đặt giới hạn dung lượng queue theo số chunk hoặc số byte.
2. Khi queue đầy, tạm dừng producer hoặc giảm tốc độ tạo dữ liệu.
3. Khi WriteListener lấy bớt dữ liệu và queue có chỗ, đánh thức producer.
4. Hủy producer nếu client ngắt kết nối, request timeout hoặc có lỗi.
5. Giải phóng buffer và nguồn dữ liệu sau khi complete.

Một queue giới hạn số phần tử chưa chắc giới hạn bộ nhớ nếu kích thước từng phần tử thay đổi. Với upload/download, nên giới hạn cả tổng byte được giữ.

### 5.1. Buffer pooling

Buffer pooling có thể giảm cấp phát lặp lại khi stream nhiều chunk, nhưng cần quản lý ownership rõ ràng. Không tái sử dụng buffer khi consumer vẫn đang đọc dữ liệu từ buffer đó. Không đưa một buffer mutable vào nhiều callback hoặc thread mà không có quy tắc đồng bộ.

Nếu dùng ByteBuffer, nhớ phân biệt position, limit và capacity. Sau khi producer ghi dữ liệu, cần flip hoặc chuẩn bị view phù hợp trước khi consumer đọc. Khi buffer được dùng lại, phải clear/compact đúng thời điểm.

### 5.2. Slow client

Một client có thể mở connection nhưng đọc response rất chậm. Khi đó, output stream thường chuyển sang not-ready; WriteListener sẽ chỉ được gọi lại khi có thể ghi tiếp. Ứng dụng không nên tiếp tục tạo dữ liệu vô hạn trong lúc chờ client.

Đặt timeout, giới hạn thời gian streaming, giới hạn số stream đồng thời và quota theo người dùng. Với dịch vụ tải tệp, cân nhắc object storage hoặc CDN để giảm áp lực lên worker và heap của Tomcat.

## 6. Kết hợp ReadListener và WriteListener trong một request

Một gateway hoặc ứng dụng streaming có thể đọc từ request rồi ghi sang response. Cần quản lý hai trạng thái độc lập:

- Input có thể đọc hay chưa.
- Output có thể ghi hay chưa.

Không nên đọc body thật nhanh vào một queue lớn rồi mới bắt đầu ghi response. Nếu downstream chậm, queue tăng không giới hạn. Một thiết kế an toàn dùng buffer nhỏ và chỉ tiếp tục đọc khi có dung lượng để giữ dữ liệu; khi output sẵn sàng, callback ghi tiêu thụ dữ liệu rồi báo cho phía đọc tiếp tục.

~~~mermaid
flowchart TD
    I[ReadListener: input ready] --> R[Read bounded chunk]
    R --> Q[Bounded byte queue]
    Q --> O[WriteListener: output ready]
    O --> W[Write available bytes]
    W --> C{Queue has capacity?}
    C -->|Yes| I
    C -->|No| P[Pause input consumption]
    W --> E{Input finished and queue empty?}
    E -->|Yes| F[Complete AsyncContext]
~~~

Đây là sơ đồ điều phối khái quát. Servlet API không cung cấp một thao tác chung để pause socket theo mọi implementation; ứng dụng phải tuân thủ quy tắc readiness của stream và thiết kế bộ đệm có giới hạn. Với proxy hoặc streaming phức tạp, framework reactive hoặc gateway chuyên dụng có thể cung cấp abstraction backpressure an toàn hơn.

## 7. AsyncContext và vòng đời request

### 7.1. startAsync()

request.startAsync() chuyển request sang asynchronous mode và trả về AsyncContext. Khi Servlet service method trả về, container không kết thúc request ngay; request và response còn tồn tại cho tới khi ứng dụng gọi complete() hoặc dispatch() theo quy trình async.

startAsync() chỉ hợp lệ nếu async được hỗ trợ trong toàn bộ filter chain. Có thể kiểm tra bằng request.isAsyncSupported() trước khi bắt đầu.

### 7.2. complete() và dispatch()

- complete() báo cho container rằng xử lý bất đồng bộ đã xong; response được hoàn tất và tài nguyên request được giải phóng theo vòng đời container.
- dispatch() chuyển tiếp xử lý request tới một servlet path hoặc context để tiếp tục trong container. Nó không tương đương với gửi dữ liệu trực tiếp ra socket.
- start(Runnable) yêu cầu container chạy tác vụ bất đồng bộ. Runnable vẫn có thể block nếu gọi API blocking.

Không gọi complete ngay sau khi đăng ký listener đọc/ghi; làm vậy sẽ kết thúc request trước khi callback xử lý dữ liệu. Cũng không gọi complete nhiều lần từ các nhánh callback độc lập mà không có cơ chế quản lý trạng thái.

### 7.3. Timeout và AsyncListener

AsyncContext có timeout. Nếu ứng dụng không hoàn tất trước timeout, container phát sinh sự kiện timeout cho AsyncListener. Ứng dụng có thể đăng ký listener để dọn dẹp và quyết định complete hoặc dispatch theo trạng thái response.

Ví dụ:

~~~java
async.addListener(new AsyncListener() {
    @Override
    public void onComplete(AsyncEvent event) {
        releaseResources();
    }

    @Override
    public void onTimeout(AsyncEvent event) {
        cancelProducer();
        // Nếu response chưa commit, ứng dụng có thể thiết lập lỗi phù hợp.
        // Sau đó hoàn tất hoặc dispatch theo chính sách của ứng dụng.
    }

    @Override
    public void onError(AsyncEvent event) {
        cancelProducer();
        releaseResources();
    }

    @Override
    public void onStartAsync(AsyncEvent event) {
        // Đăng ký lại listener nếu request bắt đầu một async cycle mới.
    }
});
~~~

Đây là skeleton minh họa; cần triển khai releaseResources() theo cơ chế idempotent vì lỗi, timeout và complete có thể cùng tham gia đường dọn dẹp. Nếu dùng dispatch() để bắt đầu async cycle mới, listener cần được đăng ký lại theo quy tắc AsyncListener.

Không đặt timeout bằng 0 hoặc vô hạn chỉ để tránh lỗi timeout. Request streaming cần giới hạn thời gian và tốc độ tối thiểu phù hợp, nếu không client có thể giữ connection và tài nguyên rất lâu.

## 8. Threading và callback

Container gọi các callback non-blocking khi điều kiện I/O phù hợp. Không nên giả định callback luôn chạy trên cùng thread, hoặc có thể giữ lock trong thời gian dài. Hãy thiết kế state machine rõ ràng và giới hạn công việc thực hiện trong callback.

Các nguyên tắc:

- Không chạy truy vấn database blocking trong onDataAvailable() hoặc onWritePossible().
- Không gọi HTTP client blocking trong callback.
- Không chờ Future bằng get() hoặc join() trong callback I/O.
- Không sleep hoặc polling isReady().
- Không giữ synchronized lock lâu khi callback cần tiến triển.
- Nếu offload công việc sang Executor, quản lý vòng đời Executor và truyền dữ liệu qua cấu trúc thread-safe có giới hạn.
- Chỉ có một luồng điều phối việc ghi response tại một thời điểm.

AsyncContext.start(Runnable) có thể dùng để chạy công việc async trên thread do container quản lý, nhưng không biến API blocking thành non-blocking. Nếu tác vụ dùng JDBC blocking, thread thực thi vẫn bị giữ trong lúc chờ database.

## 9. Xử lý lỗi và client disconnect

Trong streaming, client có thể đóng tab, hủy upload hoặc mất mạng. Khi đó, thao tác đọc/ghi có thể phát sinh IOException hoặc callback onError().

Ứng dụng cần:

1. Ngừng producer hoặc consumer liên quan.
2. Hủy truy vấn, stream hoặc tác vụ downstream nếu có thể.
3. Đóng file, cursor, connection và buffer do ứng dụng sở hữu.
4. Không cố ghi thêm response nếu socket đã lỗi hoặc response đã complete.
5. Ghi log với request ID và nguyên nhân, tránh log toàn bộ body hoặc token.
6. Đảm bảo cleanup có thể gọi nhiều lần mà không giải phóng cùng tài nguyên hai lần.

Nếu lỗi xảy ra sau khi response đã commit, ứng dụng không thể đổi status code hoặc header để gửi một response lỗi mới. Có thể chỉ đóng connection và ghi log/metric.

## 10. Ví dụ chọn mô hình theo use case

| Use case | Mô hình thường phù hợp | Lý do |
|---|---|---|
| JSON nhỏ, xử lý nhanh | Servlet blocking thông thường | Đơn giản, chi phí callback không cần thiết |
| Gọi dịch vụ ngoài mất thời gian | AsyncContext hoặc async framework | Có thể nhường request thread trong lúc chờ |
| Upload lớn từ client chậm | ReadListener và streaming parser | Đọc khi dữ liệu sẵn sàng, tránh giữ thread chờ socket |
| Download lớn cho client chậm | WriteListener và bounded buffer | Ghi theo readiness và điều tiết producer |
| Proxy streaming hai chiều | ReadListener + WriteListener + backpressure | Cần phối hợp tốc độ hai phía |
| Tác vụ CPU-bound | Executor có giới hạn hoặc worker pool | Tách xử lý CPU khỏi callback I/O |
| Truy vấn JDBC blocking | JDBC pool và worker có giới hạn | Non-blocking Servlet I/O không biến JDBC thành async |

Không nên dùng non-blocking API cho mọi endpoint chỉ vì nó hiện đại hơn. Với request ngắn và body nhỏ, code Servlet thông thường dễ đọc và dễ bảo trì hơn. Non-blocking I/O phát huy tác dụng khi thời gian chờ mạng hoặc lượng dữ liệu stream là yếu tố chi phối.

## 11. Quan sát và kiểm thử

Khi đưa non-blocking I/O vào production, theo dõi:

- Số request async đang mở và thời gian sống của chúng.
- Số callback đọc/ghi, lỗi I/O và timeout.
- Số byte upload/download và tốc độ truyền.
- Kích thước queue và tổng byte đang buffer.
- Số client chậm, connection bị reset và thời gian chờ output readiness.
- Heap, GC, direct buffer và file tạm.
- Số thread bận, queue của Executor và công việc blocking.

Kiểm thử các trường hợp:

1. Body rỗng, body nhỏ và body sát giới hạn.
2. Client gửi chậm theo từng chunk.
3. Client ngắt kết nối giữa lúc upload.
4. Client đọc response rất chậm.
5. Body vượt giới hạn và queue đầy.
6. Timeout xảy ra trong lúc đang chờ dữ liệu.
7. Lỗi parser hoặc lỗi downstream.
8. Nhiều request streaming đồng thời.

Một bài kiểm thử chỉ với client nhanh trên localhost không thể đại diện cho hành vi khi client qua mạng di động hoặc proxy có buffer nhỏ. Cần mô phỏng độ trễ và tốc độ thấp trong môi trường test.

## 12. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| IllegalStateException khi gọi setReadListener/setWriteListener | Request chưa async, async không được hỗ trợ hoặc listener đăng ký sai thời điểm | Kiểm tra asyncSupported toàn chain và thứ tự startAsync |
| IllegalStateException khi đọc/ghi | Thao tác khi stream chưa ready hoặc đã complete | Kiểm tra isReady và trạng thái async |
| Callback không được gọi như mong đợi | Listener không được đăng ký đúng, request đã kết thúc hoặc stream chưa có dữ liệu | Kiểm tra log callback, timeout và lifecycle |
| Upload bị treo | Callback đọc blocking hoặc không thoát khi isReady=false | Kiểm tra vòng lặp onDataAvailable |
| Download ngốn heap | Producer tạo dữ liệu nhanh hơn client nhận và queue không giới hạn | Đo queue bytes, thêm backpressure |
| Response bị thiếu hoặc lặp byte | Offset/buffer state cập nhật sai | Kiểm tra offset và ownership của buffer |
| Complete bị gọi hai lần | Timeout, error và callback success cạnh tranh | Dùng trạng thái kết thúc atomic/idempotent |
| Thread pool vẫn cạn dù dùng AsyncContext | Tác vụ async vẫn chạy JDBC/HTTP blocking hoặc callback quá lâu | Thread dump và profiling |
| Tài nguyên còn sau undeploy | Producer, executor hoặc listener không cleanup | Kiểm tra AsyncListener và contextDestroyed |

## 13. Tương thích namespace và phiên bản

Non-blocking I/O có từ Servlet 3.1. Các nhánh Tomcat hỗ trợ các phiên bản Servlet/Jakarta Servlet khác nhau; cần kiểm tra bảng tương thích của đúng nhánh Tomcat và Java runtime.

Namespace Java thay đổi theo thế hệ nền tảng:

| Nền tảng | Package API |
|---|---|
| Servlet 3.1 và 4.0 | javax.servlet.* |
| Jakarta Servlet 5.0 trở lên | jakarta.servlet.* |

Ví dụ trong bài dùng jakarta.servlet.*, phù hợp với runtime hỗ trợ Jakarta Servlet. Nếu ứng dụng chạy trên Tomcat 9 hoặc nền tảng Servlet cũ, đổi import và dependency về javax.servlet.* tương ứng; không trộn hai namespace trong cùng một ứng dụng.

Kiểm tra phiên bản Tomcat, Java và Servlet API của ứng dụng trước khi sao chép code mẫu. API non-blocking có cùng ý tưởng nhưng dependency, annotation và package phải khớp runtime.

## 14. Ghi nhớ

Non-blocking Servlet I/O cho phép ứng dụng xử lý request body và response body theo readiness callback:

- **ReadListener:** đọc trong onDataAvailable() khi ServletInputStream.isReady() là true; hoàn tất input tại onAllDataRead() và xử lý lỗi trong onError().
- **WriteListener:** ghi trong onWritePossible() khi ServletOutputStream.isReady() là true; dừng ngay khi output không còn sẵn sàng.
- **AsyncContext:** giữ request tồn tại sau khi service method trả về; gọi complete() khi công việc kết thúc hoặc dispatch() để quay lại xử lý trong container.
- **Backpressure:** giới hạn buffer và điều tiết producer theo tốc độ tiêu thụ của socket.

Không blocking trong callback, không polling readiness, không tạo queue không giới hạn và không để tài nguyên sống quá vòng đời request. Hãy chọn non-blocking I/O cho workload streaming hoặc client chậm, còn request ngắn thông thường vẫn có thể dùng Servlet blocking đơn giản. Cấu hình đúng, quản lý trạng thái rõ và kiểm thử client chậm mới giúp non-blocking I/O đem lại lợi ích vận hành thực tế.
