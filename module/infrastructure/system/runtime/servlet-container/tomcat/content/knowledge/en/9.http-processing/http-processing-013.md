# Xử lý client ngắt kết nối giữa chừng

Trong một request HTTP, client có thể đóng kết nối trước khi Tomcat xử lý xong hoặc trước khi nhận đủ response. Người dùng có thể đóng tab, chuyển trang, bấm hủy download, mất mạng hoặc ứng dụng mobile hết timeout. Reverse proxy cũng có thể đóng kết nối upstream khi request vượt timeout hoặc client phía trước đã ngắt.

Đây là tình huống bình thường trong hệ thống web có lưu lượng thực tế. Ứng dụng cần nhận biết lỗi I/O phù hợp, dừng công việc không còn cần thiết khi có thể, giải phóng tài nguyên và ghi log đủ để điều tra. Đồng thời, cần hiểu rằng việc client rời đi không tự động hủy transaction database hay dừng mọi tác vụ Java đang chạy.

## 1. Client disconnect là gì?

### 1.1. Kết nối có thể bị đóng ở nhiều thời điểm

Một request có thể bị ngắt trong các giai đoạn khác nhau:

1. Client đang gửi request line hoặc header.
2. Client đang upload request body.
3. Tomcat đã nhận request và servlet đang xử lý nghiệp vụ.
4. Server đang gửi response header.
5. Server đang truyền response body.
6. Response đã gửi xong nhưng client đóng connection.

Mỗi giai đoạn có cách biểu hiện khác nhau. Khi client ngắt trong lúc upload, server có thể không đọc đủ request body. Khi client ngắt trong lúc download, lần ghi tiếp theo của server có thể thất bại. Nếu servlet đang chạy CPU hoặc truy vấn database mà chưa đọc/ghi mạng, ứng dụng có thể chưa biết client đã rời đi.

### 1.2. Những nguyên nhân phổ biến

| Nguyên nhân | Ví dụ | Hệ quả có thể thấy ở Tomcat |
|---|---|---|
| Người dùng chủ động hủy | Đóng tab, bấm Stop, hủy download | Socket đóng hoặc reset |
| Mạng client thay đổi | Wi-Fi mất, chuyển 4G, laptop sleep | Kết nối bị mất hoặc timeout |
| Client timeout | HTTP client hết thời gian chờ | Client đóng socket |
| Ứng dụng client bị dừng | Mobile app bị hệ điều hành đóng | Peer không còn đọc hoặc gửi dữ liệu |
| Reverse proxy timeout | Nginx hoặc load balancer hết upstream timeout | Proxy đóng kết nối tới Tomcat |
| Mạng trung gian lỗi | Firewall, NAT hoặc gateway loại bỏ connection | Kết nối bị reset hoặc mất phản hồi |

Không phải mọi trường hợp đều có nguyên nhân là người dùng. Từ góc nhìn Tomcat, peer trực tiếp có thể là reverse proxy hoặc load balancer, chứ không phải browser cuối cùng.

### 1.3. FIN, RST và lỗi ghi socket

Ở tầng TCP, một peer có thể đóng kết nối theo quy trình bình thường hoặc reset kết nối. Tùy thời điểm và trạng thái socket, phía server có thể nhận tín hiệu đóng, nhận reset hoặc chỉ phát hiện lỗi khi thực hiện I/O tiếp theo.

Một số thông báo thường gặp trong log Java:

- Broken pipe: server ghi dữ liệu vào socket mà phía bên kia không còn nhận.
- Connection reset by peer: socket bị peer reset.
- Connection aborted: kết nối bị hủy trong quá trình truyền.
- ClientAbortException: Tomcat nhận diện một lỗi I/O do phía remote abort request.

Tên thông báo phụ thuộc hệ điều hành, JVM, connector và lớp trung gian. Không nên dùng chuỗi thông báo như Broken pipe hoặc Connection reset by peer làm tiêu chí duy nhất để phân loại lỗi.

## 2. Tomcat nhận biết client disconnect như thế nào?

### 2.1. Không có callback disconnect chung trong Servlet API

Jakarta Servlet API không cung cấp một phương thức chung như request.isClientConnected() hoặc một listener onDisconnect được gọi cho mọi request khi client đóng socket.

Ứng dụng thường nhận biết disconnect thông qua hoạt động I/O:

- Đọc request body và gặp IOException.
- Ghi response body hoặc flush và gặp IOException.
- Xử lý bất đồng bộ và nhận thông báo lỗi qua AsyncListener.
- Nhận lỗi từ một thư viện HTTP, streaming hoặc upload đang sử dụng.

Việc kiểm tra kết nối chỉ có thể phản ánh trạng thái tại thời điểm kiểm tra và không bảo đảm lần ghi tiếp theo sẽ thành công. Vì vậy, không nên xây dựng logic nghiệp vụ dựa trên một phép kiểm tra kết nối giả định.

### 2.2. ClientAbortException của Tomcat

Tomcat cung cấp class:

~~~java
org.apache.catalina.connector.ClientAbortException
~~~

Class này kế thừa IOException và dùng để nhận diện lỗi do request bị remote client hủy.

Ví dụ xử lý:

~~~java
import org.apache.catalina.connector.ClientAbortException;

try {
    ServletOutputStream output = response.getOutputStream();
    output.write(buffer);
    output.flush();
} catch (IOException ex) {
    if (ex instanceof ClientAbortException) {
        // Phía remote đã hủy request.
        return;
    }

    throw ex;
}
~~~

ClientAbortException là API riêng của Tomcat, không thuộc Jakarta Servlet API. Ứng dụng cần cân nhắc dependency này nếu muốn nhận diện chính xác exception của Tomcat.

Trong một số đường xử lý, lỗi có thể được bọc trong exception khác. Nếu cần phân loại theo class, hãy kiểm tra cause chain một cách thận trọng. Không nên phân loại chỉ bằng cách tìm từ khóa trong getMessage(), vì nội dung thông báo có thể thay đổi theo hệ điều hành và phiên bản.

### 2.3. IOException không phải lúc nào cũng là client disconnect

IOException có thể xuất phát từ nhiều nguyên nhân:

- Client đóng kết nối.
- Reverse proxy đóng kết nối.
- Lỗi mạng hoặc socket.
- File nguồn không đọc được.
- Disk đầy hoặc lỗi filesystem.
- Lỗi ghi vào storage.
- Lỗi trong một stream hoặc thư viện trung gian.

Chỉ xem lỗi là client abort khi có đủ bằng chứng từ exception, stack trace hoặc trạng thái kết nối. Với IOException chưa xác định nguyên nhân, hãy giữ lại thông tin lỗi và xử lý theo chính sách lỗi I/O của ứng dụng.

### 2.4. Lỗi có thể xuất hiện muộn

Khi servlet gọi write(), dữ liệu có thể mới được đưa vào buffer của servlet container, TLS layer hoặc hệ điều hành. Lỗi có thể chỉ xuất hiện ở lần ghi tiếp theo hoặc khi flush dữ liệu ra socket.

Do đó:

- Việc write() trả về thành công không chứng minh client đã nhận đủ byte.
- Một response nhỏ có thể được buffer và hoàn tất trước khi server nhận ra client đã đóng.
- Một response lớn hoặc streaming thường dễ bộc lộ lỗi hơn khi buffer mạng đầy.
- Server không thể bảo đảm biết chính xác byte cuối cùng mà client đã nhận.

Nếu cần xác nhận client đã xử lý một dữ liệu nghiệp vụ, hãy dùng acknowledgement ở tầng ứng dụng, chẳng hạn client gửi một request xác nhận riêng. HTTP response đã được ghi không đồng nghĩa client đã lưu hoặc xử lý thành công nội dung.

## 3. Client ngắt kết nối khi upload request body

### 3.1. Đọc request body có thể thất bại

Khi servlet đọc dữ liệu từ HttpServletRequest.getInputStream(), client có thể đóng kết nối trước khi gửi hết body.

Ví dụ upload file:

~~~java
protected void doPost(
        HttpServletRequest request,
        HttpServletResponse response) throws IOException {

    Path temporaryFile = Files.createTempFile("upload-", ".part");
    boolean uploadCompleted = false;

    try {
        try (InputStream input = request.getInputStream();
             OutputStream output = Files.newOutputStream(temporaryFile)) {

            byte[] buffer = new byte[16 * 1024];
            int count;

            while ((count = input.read(buffer)) != -1) {
                output.write(buffer, 0, count);
            }
        }

        processCompletedUpload(temporaryFile);
        uploadCompleted = true;
        response.setStatus(HttpServletResponse.SC_CREATED);

    } finally {
        if (!uploadCompleted) {
            try {
                Files.deleteIfExists(temporaryFile);
            } catch (IOException cleanupError) {
                LOGGER.log(Level.WARNING,
                        "Unable to remove incomplete upload file", cleanupError);
            }
        }
    }
}
~~~

Ví dụ minh họa việc đóng stream trước khi xử lý file hoàn chỉnh và dọn file tạm nếu bất kỳ bước nào thất bại. LOGGER và processCompletedUpload() thuộc ứng dụng. Trong ứng dụng thực tế, cần phân biệt file upload hoàn chỉnh với file tạm, kiểm tra kích thước và nội dung, đồng thời chỉ chuyển file sang vùng lưu trữ chính thức sau khi upload hoàn tất. Nếu thao tác xóa file tạm cũng thất bại, cần ghi nhận để job dọn file mồ côi có thể xử lý sau.

Nếu request bị ngắt giữa chừng, ứng dụng có thể nhận EOF sớm trong một số tình huống hoặc nhận IOException. Không nên mặc định rằng mọi disconnect đều được biểu diễn bằng cùng một exception.

### 3.2. Dọn file upload chưa hoàn chỉnh

Với upload lớn, ứng dụng thường ghi dữ liệu vào file tạm hoặc object storage. Khi upload bị hủy:

- Đóng stream và file handle do ứng dụng mở.
- Xóa file tạm chưa hoàn chỉnh.
- Hủy multipart upload ở object storage nếu dịch vụ hỗ trợ.
- Giải phóng quota hoặc reservation đã cấp.
- Ghi nhận trạng thái upload bị hủy nếu nghiệp vụ cần theo dõi.

Không xóa file chỉ dựa trên tên do client gửi. Hãy dùng tên tạm do server sinh ra và kiểm tra đường dẫn nằm trong vùng lưu trữ được phép.

Nếu upload được xử lý bởi request.getParts(), parser multipart hoặc framework, lỗi có thể xuất hiện khi parser đọc body hoặc khi ứng dụng lấy Part. Cần xử lý cả lỗi parsing, giới hạn kích thước và lỗi I/O, đồng thời cleanup dữ liệu tạm theo API của thư viện đang dùng.

### 3.3. Tomcat xử lý phần request body còn lại như thế nào?

Có trường hợp Tomcat quyết định bỏ qua request body, chẳng hạn request vượt giới hạn kích thước hoặc ứng dụng trả về status 413. Nếu client vẫn tiếp tục gửi body, Tomcat có thể đọc bỏ phần dữ liệu còn lại để client có cơ hội nhận response lỗi và để connection có thể được xử lý theo đúng trạng thái giao thức.

Hai thuộc tính liên quan:

| Thuộc tính | Phạm vi | Ý nghĩa |
|---|---|---|
| maxSwallowSize | HTTP Connector | Giới hạn số byte request body (không tính transfer-encoding overhead) Tomcat đọc bỏ khi upload bị hủy và body vẫn tiếp tục được gửi |
| swallowAbortedUploads | Context | Quyết định Tomcat có tiếp tục đọc phần body còn lại trong một số trường hợp upload bị hủy do giới hạn hay không |

Theo cấu hình Tomcat 11:

- maxSwallowSize mặc định là 2 MiB.
- Giá trị nhỏ hơn 0 có nghĩa là không áp dụng giới hạn kích thước swallow.
- swallowAbortedUploads mặc định là true.
- Đặt swallowAbortedUploads=false khiến Tomcat không đọc thêm body trong các trường hợp được mô tả và thay vào đó đóng kết nối.
- Khi xử lý lỗi 5xx, phần request data chưa đọc sẽ bị bỏ qua và connection được đóng sau khi response lỗi được ghi.

swallowAbortedUploads được dùng trong các trường hợp như Tomcat tự parse request body để tạo parameter nhưng vượt maxPostSize, multipart upload chạm giới hạn kích thước, hoặc servlet đặt response status 413. Khi đặt false, Tomcat giải phóng request processing thread sớm hơn nhưng client có thể không đọc được response nếu nó chưa gửi xong request body.

Ví dụ cấu hình:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxSwallowSize="2097152" />
~~~

Cấu hình Context có thể đặt trong context descriptor phù hợp:

~~~xml
<Context swallowAbortedUploads="true" />
~~~

Cần hiểu đúng mục đích: swallowAbortedUploads và maxSwallowSize điều khiển cách Tomcat xử lý phần request body còn lại khi container đã quyết định không dùng body nữa. Chúng không phải cơ chế phát hiện một browser đã mất mạng, và cũng không làm cho một upload thực sự bị ngắt có thể tiếp tục từ byte đã gửi.

Không đặt maxSwallowSize=-1 một cách tùy tiện trên endpoint công khai. Nếu Tomcat phải đọc bỏ một lượng body không giới hạn từ client chậm hoặc không đáng tin cậy, request processing thread và tài nguyên kết nối có thể bị giữ lâu hơn.

## 4. Client ngắt kết nối khi server gửi response

### 4.1. Lỗi thường xuất hiện lúc write hoặc flush

Đây là tình huống phổ biến với endpoint trả file lớn, video, export CSV hoặc dữ liệu streaming.

Ví dụ:

~~~java
protected void doGet(
        HttpServletRequest request,
        HttpServletResponse response) throws IOException {

    Path file = locateReportFile();

    response.setContentType("application/octet-stream");
    response.setHeader(
            "Content-Disposition",
            "attachment; filename=\"report.bin\"");

    try (InputStream input = Files.newInputStream(file)) {
        ServletOutputStream output = response.getOutputStream();

        byte[] buffer = new byte[16 * 1024];
        int count;

        while ((count = input.read(buffer)) != -1) {
            output.write(buffer, 0, count);
        }

        output.flush();
    }
}
~~~

Nếu client đóng kết nối trong lúc tải, output.write() hoặc output.flush() có thể ném IOException. Lỗi có thể xảy ra ngay lập tức hoặc sau một khoảng thời gian do buffer.

Trong ví dụ, InputStream của file là tài nguyên ứng dụng mở nên được đóng bằng try-with-resources. ServletOutputStream được lấy từ response và thuộc vòng đời xử lý response của container; không nên đóng tài nguyên response một cách tùy tiện trước khi container hoàn tất xử lý.

### 4.2. Không gửi error response sau khi socket đã hỏng

Một lỗi phổ biến là bắt IOException rồi cố gửi thêm response:

~~~java
try {
    writeLargeResponse(response);
} catch (IOException ex) {
    response.sendError(HttpServletResponse.SC_INTERNAL_SERVER_ERROR);
}
~~~

Cách này không đáng tin cậy vì:

- Connection có thể đã bị đóng.
- Response có thể đã được commit.
- Header hoặc một phần body có thể đã được gửi.
- sendError() có thể tiếp tục ném IOException.
- Client đã rời đi nên không thể nhận được response thay thế.

Nếu response đã commit hoặc connection không còn hoạt động, không thể thay đổi response thành một status khác có ý nghĩa cho client. Hãy dừng việc ghi, cleanup tài nguyên ứng dụng và ghi log phù hợp.

### 4.3. Phân biệt client abort và lỗi nguồn dữ liệu

Giả sử servlet đọc file trên disk rồi gửi ra client:

- IOException từ Files.newInputStream() có thể là lỗi đọc file.
- IOException từ response output stream có thể là client/proxy disconnect hoặc lỗi socket.
- Nếu cả hai cùng xuất hiện trong quá trình xử lý, cần giữ exception gốc và exception cleanup theo đúng thứ tự.

Không bỏ qua mọi IOException trong một khối try lớn. Tách ranh giới đọc nguồn và ghi response giúp log chỉ ra lỗi xảy ra ở đâu.

## 5. Xử lý ClientAbortException mà không làm nhiễu log

### 5.1. Phân loại lỗi tại ranh giới I/O

Nếu ứng dụng phụ thuộc trực tiếp vào Tomcat, có thể phân loại ClientAbortException:

~~~java
try {
    streamReport(response);
} catch (ClientAbortException ex) {
    LOGGER.log(Level.FINE,
            "Remote peer aborted report download");
    return;
} catch (IOException ex) {
    LOGGER.log(Level.SEVERE,
            "Unable to stream report response", ex);
    throw ex;
}
~~~

ClientAbortException kế thừa IOException nên có thể được bắt bằng catch IOException. Bắt class riêng trước catch tổng quát giúp tách một trường hợp hủy kết nối thường gặp khỏi lỗi I/O chưa xác định.

Nếu ứng dụng cần chạy trên nhiều servlet container, tránh phụ thuộc class Tomcat trong tầng nghiệp vụ. Có thể để một adapter ở tầng web/container nhận diện lỗi đặc thù rồi chuyển thành một loại kết quả nội bộ như CLIENT_DISCONNECTED.

### 5.2. Không log stack trace ở mức ERROR cho mọi lần hủy

Người dùng đóng tab hoặc hủy download là hành vi bình thường. Nếu mỗi lần như vậy tạo một stack trace ERROR, log production sẽ bị nhiễu và làm khó phát hiện lỗi thật.

Gợi ý phân loại:

| Trường hợp | Mức log gợi ý |
|---|---|
| ClientAbortException đã xác nhận trong download | DEBUG hoặc FINE |
| IOException chưa rõ nguyên nhân | WARN hoặc ERROR tùy tác động |
| Lỗi đọc file/storage | ERROR |
| Lỗi cleanup file tạm | WARN hoặc ERROR |
| Client disconnect vượt ngưỡng bất thường | Metric, cảnh báo hoặc log tổng hợp |

Không ghi token, cookie, nội dung file, request body nhạy cảm hoặc thông tin xác thực vào log để chẩn đoán disconnect.

### 5.3. Ghi log có ngữ cảnh

Thông tin hữu ích gồm:

- HTTP method và route template.
- Request ID hoặc trace ID.
- Tên tác vụ như report-download hoặc upload-document.
- Số byte đã đọc hoặc ghi thành công tại thời điểm phát hiện lỗi.
- Thời gian xử lý trước khi lỗi xuất hiện.
- Loại exception và nguyên nhân gốc.
- Peer trực tiếp của Tomcat và thông tin proxy đã được xác thực/cấu hình.

Remote address mà Tomcat nhìn thấy có thể là IP của reverse proxy. Chỉ dùng forwarded header cho mục đích quan sát khi proxy tin cậy đã được cấu hình để xử lý header đó; không tin giá trị do client tùy ý gửi.

## 6. Client disconnect trong Servlet asynchronous processing

### 6.1. AsyncListener không phải listener disconnect chuyên biệt

Khi servlet gọi request.startAsync(), ứng dụng có thể đăng ký AsyncListener để nhận callback:

- onComplete(): asynchronous operation hoàn tất.
- onTimeout(): asynchronous operation hết thời gian chờ.
- onError(): asynchronous operation gặp lỗi.
- onStartAsync(): bắt đầu một asynchronous cycle mới.

AsyncListener là cơ chế chuẩn để quan sát vòng đời xử lý async. onError có thể cung cấp Throwable qua AsyncEvent.getThrowable(), nhưng callback này không phải một tín hiệu chỉ dành riêng cho client disconnect. Lỗi có thể do I/O hoặc nguyên nhân khác.

onTimeout cũng không chứng minh client đã ngắt kết nối. Nó chỉ cho biết async operation vượt timeout được cấu hình.

### 6.2. Ví dụ đăng ký AsyncListener

~~~java
AsyncContext async = request.startAsync();
async.setTimeout(30_000);

async.addListener(new AsyncListener() {
    @Override
    public void onComplete(AsyncEvent event) {
        releaseRequestRegistration();
    }

    @Override
    public void onTimeout(AsyncEvent event) {
        cancelApplicationTask();
    }

    @Override
    public void onError(AsyncEvent event) {
        Throwable error = event.getThrowable();

        if (error instanceof IOException) {
            LOGGER.log(Level.FINE,
                    "Async request failed during I/O", error);
        } else {
            LOGGER.log(Level.WARNING,
                    "Async request failed", error);
        }

        cancelApplicationTask();
    }

    @Override
    public void onStartAsync(AsyncEvent event) {
        event.getAsyncContext().addListener(this);
    }
});
~~~

Đây là ví dụ minh họa. releaseRequestRegistration() và cancelApplicationTask() thuộc ứng dụng. Callback timeout/error chỉ gửi yêu cầu hủy; tài nguyên mà task đang sử dụng phải được giải phóng trong finally của chính task sau khi nó kết thúc. Không đóng các tài nguyên đó đồng thời trong listener khi task có thể vẫn đang chạy. Các thao tác cleanup cần idempotent vì có thể được kích hoạt từ nhiều đường kết thúc khác nhau.

Khi một asynchronous cycle mới bắt đầu, listener cần được đăng ký lại cho cycle mới nếu muốn tiếp tục nhận các callback. Ví dụ trên thực hiện điều đó trong onStartAsync().

### 6.3. Hủy tác vụ ứng dụng khi request không còn cần thiết

Để gắn yêu cầu hủy với Future của tác vụ, có thể đăng ký listener trên AsyncContext:

Giả sử async là AsyncContext đã được tạo. Có thể giữ Future của tác vụ và yêu cầu hủy khi chu kỳ async gặp timeout hoặc lỗi:

~~~java
Future<?> task = executor.submit(this::generateResponseData);

async.addListener(new AsyncListener() {
    @Override
    public void onTimeout(AsyncEvent event) {
        task.cancel(true);
    }

    @Override
    public void onError(AsyncEvent event) {
        task.cancel(true);
    }

    @Override
    public void onComplete(AsyncEvent event) {
        releaseRequestRegistration();
    }

    @Override
    public void onStartAsync(AsyncEvent event) {
        event.getAsyncContext().addListener(this);
    }
});
~~~

Ví dụ cho thấy cách nối vòng đời AsyncContext với Future của tác vụ. Nếu client disconnect được container nhận diện như một lỗi async, onError có thể yêu cầu task dừng. Timeout cũng có thể hủy task nhưng không chứng minh client đã rời đi. releaseRequestRegistration() chỉ dọn đăng ký hoặc trạng thái request không còn được task sử dụng; tài nguyên riêng của task vẫn cần được đóng trong finally của task.

Không phải mọi client disconnect đều tự động gọi Future.cancel(). Ứng dụng phải nối sự kiện lỗi/timeout mà nó quan sát được với cơ chế hủy task của chính mình.

Nếu task đang chạy CPU-bound hoặc gọi API không hỗ trợ interrupt, cancel(true) có thể không dừng nó ngay. Task cần kiểm tra interrupt, sử dụng timeout I/O và cleanup trong finally.

## 7. Non-blocking I/O và WriteListener

Servlet API hỗ trợ non-blocking output qua ServletOutputStream.setWriteListener(). Cách này cho phép container thông báo khi output stream có thể ghi mà không block request thread.

Một WriteListener có hai callback chính:

- onWritePossible(): stream có thể ghi thêm dữ liệu.
- onError(Throwable): quá trình ghi bất đồng bộ gặp lỗi.

Ví dụ khung xử lý:

~~~java
AsyncContext async = request.startAsync();
ServletOutputStream output = response.getOutputStream();

output.setWriteListener(new WriteListener() {
    @Override
    public void onWritePossible() throws IOException {
        while (output.isReady()) {
            byte[] chunk = nextChunk();
            if (chunk == null) {
                closeApplicationInput();
                async.complete();
                return;
            }
            output.write(chunk);
        }
    }

    @Override
    public void onError(Throwable error) {
        closeApplicationInput();
        LOGGER.log(Level.FINE,
                "Non-blocking response output failed", error);
        async.complete();
    }
});
~~~

Ví dụ giả định servlet đã được cấu hình asyncSupported=true. nextChunk() trả về null khi hết dữ liệu; các hàm nextChunk() và closeApplicationInput() là logic của ứng dụng. nextChunk() cần lấy dữ liệu từ buffer hoặc nguồn không blocking, không thực hiện đọc file/mạng/database có thể chờ lâu ngay trong callback. Cần bảo đảm trạng thái đọc dữ liệu an toàn khi callback được gọi nhiều lần, gọi complete() đúng một lần và cleanup không thực hiện trùng.

Trong non-blocking I/O, không được gọi write() khi isReady() trả false. Không thực hiện thao tác block dài trong onWritePossible() hoặc onError(), vì callback được gọi trong cơ chế I/O của container.

onError() có thể phản ánh client disconnect nhưng cũng có thể là lỗi ghi khác. Hãy kiểm tra Throwable và ngữ cảnh trước khi phân loại.

## 8. Client disconnect không tự động rollback nghiệp vụ

### 8.1. Request đã ghi database có thể vẫn commit

Giả sử client gửi POST tạo đơn hàng. Server đã:

1. Nhận request.
2. Kiểm tra dữ liệu.
3. Ghi đơn hàng vào database.
4. Commit transaction.
5. Bắt đầu gửi response.

Nếu client đóng kết nối ở bước 5, đơn hàng vẫn có thể đã được tạo thành công. Việc browser không nhận được response không chứng minh transaction thất bại.

Đây là nguyên nhân phổ biến khiến người dùng bấm gửi lại và tạo giao dịch trùng.

### 8.2. Dùng idempotency key cho thao tác có side effect

Với các thao tác tạo đơn hàng, thanh toán hoặc tạo tài nguyên, hãy cân nhắc idempotency key:

- Client gửi một mã duy nhất cho thao tác.
- Server lưu mã cùng kết quả nghiệp vụ.
- Nếu client gửi lại cùng mã, server trả kết quả đã có thay vì tạo thao tác mới.
- Mã cần được kiểm tra trong cùng transaction hoặc cơ chế lưu trữ đảm bảo tính nhất quán.

Không dùng việc client còn kết nối hay không làm điều kiện quyết định commit/rollback. Quyết định transaction phải dựa trên quy tắc nghiệp vụ và trạng thái thực tế.

### 8.3. Phân biệt hủy response với hủy công việc

Một client có thể không còn cần response nhưng tác vụ phía server vẫn có giá trị:

- Đơn hàng đã được chấp nhận và cần hoàn tất.
- Email xác nhận cần được gửi.
- Job đã được ghi vào message broker.
- Thanh toán đã qua bước commit.

Ngược lại, một báo cáo tạm thời chỉ phục vụ download có thể được hủy khi không còn người nhận.

Hãy xác định chính sách theo loại công việc. Không hủy một side effect nghiệp vụ chỉ vì response socket bị đóng.

## 9. Reverse proxy và load balancer

Trong production, đường đi thường gồm nhiều connection:

~~~text
Browser / Mobile Client
        |
        | Client connection
        v
Reverse Proxy / Load Balancer
        |
        | Upstream connection
        v
Tomcat Connector
        |
        v
Servlet / Application
~~~

Khi browser ngắt kết nối, proxy có thể đóng upstream connection ngay, hoặc tiếp tục đọc/ghi dữ liệu trong buffer trước khi Tomcat phát hiện. Hành vi phụ thuộc cấu hình proxy và kiểu streaming.

### 9.1. Timeout ở từng chặng

Cần xem xét:

- Client timeout.
- Proxy client-side timeout.
- Proxy upstream read/send timeout.
- Load balancer idle timeout.
- Tomcat upload/read timeout.
- Timeout của servlet async.
- Timeout của database hoặc dịch vụ ngoài.

Một proxy có thể hết timeout và đóng connection trong khi servlet vẫn đang chạy. Tomcat khi đó có thể chỉ phát hiện lỗi khi ghi response tiếp theo.

### 9.2. Buffering làm chậm thời điểm phát hiện

Nếu proxy buffer request body, Tomcat có thể vẫn nhận dữ liệu từ proxy sau khi browser đã ngắt. Nếu proxy buffer response, Tomcat có thể ghi xong vào proxy mà chưa biết browser đã rời đi.

Vì vậy, log ClientAbortException tại Tomcat thường mô tả lỗi ở connection peer trực tiếp của Tomcat. Nó không phải bằng chứng tuyệt đối rằng browser đã đóng socket tại cùng thời điểm.

### 9.3. Xử lý theo đúng peer

Khi điều tra:

1. Xác định peer kết nối trực tiếp tới Tomcat.
2. Kiểm tra log của proxy tại cùng request ID và thời điểm.
3. So sánh timeout hai chặng.
4. Kiểm tra buffering, retry và streaming policy.
5. Đối chiếu số byte proxy đã nhận với số byte Tomcat đã ghi.

Không mặc định mọi 499, 502 hoặc 504 đều do Tomcat. Các status này có thể được tạo bởi proxy và cần đối chiếu log của từng tầng.

## 10. Streaming, download lớn và long polling

### 10.1. Kiểm tra lỗi theo từng chunk

Với response lớn, không nên đọc toàn bộ file vào heap rồi mới ghi ra response. Streaming theo chunk giúp giới hạn bộ nhớ và phát hiện lỗi ghi trong quá trình truyền.

Một vòng lặp streaming nên:

- Đọc chunk từ nguồn.
- Ghi chunk ra response.
- Không giữ toàn bộ dữ liệu trong heap.
- Đóng nguồn dữ liệu khi kết thúc hoặc khi gặp lỗi.
- Dừng đọc file khi output đã thất bại.

Nếu ứng dụng nén hoặc transform dữ liệu, hãy kiểm tra lỗi ở từng lớp stream và bảo đảm đóng tài nguyên theo đúng thứ tự.

### 10.2. Long polling và SSE

Với long polling hoặc Server-Sent Events (SSE), connection có thể tồn tại lâu. Khi client rời đi, lỗi có thể chỉ xuất hiện ở lần ghi event tiếp theo hoặc khi flush.

Nên có:

- Timeout phù hợp ở client, proxy và server.
- Heartbeat nếu giao thức ứng dụng cần giữ connection hoạt động.
- Cơ chế dọn subscriber khi output lỗi.
- Giới hạn số connection và subscriber.
- Cơ chế hủy subscription khi không còn người nhận.

Heartbeat không bảo đảm phát hiện disconnect ngay lập tức. Nó chỉ tạo thêm cơ hội thực hiện I/O và phát hiện lỗi khi peer không còn nhận dữ liệu.

### 10.3. WebSocket

Sau khi HTTP upgrade thành WebSocket, ứng dụng cần quản lý vòng đời WebSocket session theo API WebSocket đang sử dụng. Khi peer đóng hoặc network lỗi, endpoint có thể nhận callback đóng/error tương ứng.

Không dùng logic ClientAbortException của response HTTP thông thường để thay thế WebSocket lifecycle. Cần phân biệt đóng WebSocket theo giao thức, timeout ping/pong và lỗi TCP.

## 11. Cleanup tài nguyên khi client rời đi

Khi nhận ra một request không thể tiếp tục, ứng dụng nên giải phóng các tài nguyên thuộc quyền sở hữu của nó:

| Tài nguyên | Hành động |
|---|---|
| InputStream đọc file | Đóng stream |
| File upload tạm | Xóa nếu chưa hoàn chỉnh |
| Multipart upload ngoài hệ thống | Hủy upload hoặc xóa phần chưa commit |
| Database cursor/ResultSet | Đóng theo transaction và JDBC resource scope |
| Transaction | Commit hoặc rollback theo nghiệp vụ và trạng thái transaction |
| Executor task | Yêu cầu cancel nếu công việc thực sự không còn cần |
| Subscription/event listener | Gỡ đăng ký |
| Lock hoặc semaphore | Giải phóng trong finally |
| Metrics/tracing span | Đóng span với trạng thái lỗi hoặc cancelled phù hợp |

Không gọi close() lên resource mà ứng dụng không sở hữu. Với connection pool, thường đóng logical Connection đã mượn để trả về pool, không đóng trực tiếp pool dùng chung.

Cleanup nên idempotent: có thể được gọi từ đường success, error, timeout hoặc disconnect mà không gây lỗi khi thực hiện nhiều lần.

Nếu một tài nguyên vẫn đang được background task sử dụng, hãy chờ task kết thúc hoặc để chính task đóng tài nguyên trong finally. Future.cancel(true) chỉ gửi yêu cầu interrupt và không chứng minh task đã dừng tại thời điểm callback trả về.

## 12. Kiểm thử client disconnect

### 12.1. Kiểm thử download bị hủy

Tạo endpoint trả một file lớn trong môi trường thử nghiệm. Dùng curl tải chậm:

~~~bash
curl --limit-rate 50k -o /dev/null \
  http://localhost:8080/reports/large-file
~~~

Sau khi bắt đầu tải, nhấn Ctrl+C để hủy client. Quan sát log Tomcat và log ứng dụng.

Có thể cần tăng kích thước file hoặc giảm tốc độ tải để lỗi xuất hiện trong lúc server đang ghi. Nếu file nhỏ và response đã được buffer hoàn tất trước khi client hủy, server có thể không thấy exception.

### 12.2. Kiểm thử upload bị hủy

Dùng file lớn và giới hạn tốc độ upload:

~~~bash
curl --limit-rate 50k \
  -X POST \
  --data-binary @large-upload.bin \
  http://localhost:8080/upload
~~~

Hủy tiến trình curl khi đang gửi. Kiểm tra:

- Servlet có gặp lỗi đọc request body không.
- File tạm có được xóa không.
- Dung lượng vùng upload có được giải phóng không.
- Có transaction hoặc reservation nào bị bỏ dở không.
- Tomcat có ghi log liên quan tới socket hoặc request parsing không.

### 12.3. Kiểm thử qua reverse proxy

Chạy cùng bài kiểm thử theo hai đường:

1. Gọi trực tiếp Tomcat.
2. Gọi qua reverse proxy hoặc load balancer.

So sánh thời điểm phát hiện lỗi, status ở access log và log upstream. Nếu chỉ lỗi qua proxy, kiểm tra timeout và buffering trước khi thay đổi code servlet.

### 12.4. Kiểm tra sau sự cố

Sau khi hủy nhiều request đồng thời, kiểm tra:

- Số file tạm còn lại.
- Số task hoặc thread nền còn chạy.
- Số connection database đang mượn.
- Số subscriber chưa được gỡ.
- Heap, direct memory và file descriptor.
- Tỷ lệ IOException, ClientAbortException, 499/502/504.
- Thời gian cleanup và số tác vụ bị hủy thành công.

Kiểm thử cần được thực hiện trong môi trường có thể quan sát log và tài nguyên. Không dùng tải thử phá kết nối trên production nếu chưa có kế hoạch kiểm soát tác động.

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Broken pipe khi ghi response | Client hoặc proxy đã đóng kết nối | Kiểm tra peer, request ID và thời điểm write/flush |
| ClientAbortException khi download | Remote peer hủy response | Cleanup nguồn dữ liệu và giảm log noise |
| IOException khi đọc upload | Client ngắt trước khi gửi đủ body hoặc lỗi mạng | Dọn file tạm và kiểm tra upload flow |
| Response 413 nhưng client không nhận được | Tomcat không đọc hết body hoặc peer đóng kết nối | Kiểm tra swallowAbortedUploads và maxSwallowSize |
| CPU vẫn cao sau khi browser đóng tab | Servlet đang chạy CPU hoặc tác vụ chưa nhận tín hiệu hủy | Xem thread dump, cancellation policy và task lifecycle |
| Database vẫn commit sau client disconnect | Transaction đã commit trước khi response bị hủy | Dùng idempotency key và status endpoint |
| Log 499 ở proxy nhưng Tomcat không có ClientAbortException | Proxy tự xử lý disconnect hoặc buffering | Đối chiếu log proxy và upstream |
| File tạm còn sau upload lỗi | Cleanup không chạy trên mọi đường exception | Dùng finally và job dọn file mồ côi |
| Subscriber SSE tăng dần | Không gỡ subscription khi output lỗi | Cleanup trong onError và lifecycle tương ứng |
| Async task tiếp tục sau timeout | Timeout không nối với Future.cancel hoặc task không hỗ trợ interrupt | Quản lý Future, timeout I/O và interrupt |

## 14. Checklist triển khai production

Trước khi đưa endpoint upload, download hoặc streaming vào production, hãy kiểm tra:

1. Ứng dụng có phân biệt lỗi đọc request và lỗi ghi response không?
2. Có nhận diện ClientAbortException của Tomcat khi cần thiết không?
3. Có xử lý IOException chưa xác định nguyên nhân như lỗi I/O thật không?
4. Có tránh gửi sendError sau khi response đã commit hoặc socket đã hỏng không?
5. File upload chưa hoàn chỉnh có được cleanup không?
6. maxSwallowSize và swallowAbortedUploads có phù hợp với chính sách upload không?
7. Có giới hạn kích thước body và thời gian upload không?
8. AsyncListener hoặc WriteListener có cleanup khi lỗi và timeout không?
9. Task nền có cơ chế cancellation và timeout I/O không?
10. Transaction nghiệp vụ có được quyết định độc lập với việc client còn kết nối không?
11. Có idempotency cho thao tác có side effect không?
12. Timeout của client, proxy, load balancer và Tomcat đã được đối chiếu không?
13. Log có phân biệt client abort với lỗi storage hoặc server không?
14. Có metric cho số byte truyền, abort count và cleanup failure không?
15. Đã kiểm thử hủy upload/download trực tiếp và qua reverse proxy chưa?

## 15. Kết luận

Client có thể ngắt kết nối ở bất kỳ giai đoạn nào của HTTP request. Tomcat và ứng dụng thường phát hiện điều đó khi đọc hoặc ghi socket, chứ không qua một callback disconnect chung của Servlet API. ClientAbortException là dấu hiệu riêng của Tomcat; IOException vẫn cần được phân tích theo nguyên nhân thực tế.

Với upload, hãy dọn file tạm và hiểu rõ cách Tomcat xử lý phần request body còn lại qua maxSwallowSize và swallowAbortedUploads. Với download và streaming, dừng ghi khi I/O thất bại, giải phóng nguồn dữ liệu và tránh cố gửi response lỗi qua connection đã đóng. Với async, kết hợp AsyncListener hoặc WriteListener với cleanup và cancellation có kiểm soát.

Quan trọng nhất, client disconnect không tự động hủy transaction hoặc side effect nghiệp vụ. Hãy xác định công việc nào có thể hủy, công việc nào phải hoàn tất, và dùng idempotency hoặc acknowledgement khi client cần biết kết quả chắc chắn.

## Tài liệu tham khảo

- [Apache Tomcat 11 – ClientAbortException](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/connector/ClientAbortException.html): exception Tomcat dùng để nhận diện request bị remote client abort.
- [Apache Tomcat 11 – HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): các thuộc tính maxSwallowSize, connectionTimeout, connectionUploadTimeout và cấu hình Connector.
- [Apache Tomcat 11 – Context Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html): thuộc tính swallowAbortedUploads và hành vi xử lý upload bị hủy.
- [Jakarta Servlet API – AsyncListener](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/AsyncListener.html): callback onComplete, onTimeout, onError và onStartAsync.
- [Jakarta Servlet API – WriteListener](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/WriteListener.html): callback cho non-blocking response output.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html): request/response, asynchronous processing và non-blocking I/O.

