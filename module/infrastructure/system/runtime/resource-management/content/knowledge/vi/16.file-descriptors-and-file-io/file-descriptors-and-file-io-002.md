# Ownership của InputStream, OutputStream, Reader và Writer

Một stream trong Java thường là mặt giao tiếp tới một tài nguyên có vòng đời riêng: file descriptor, socket, pipe, file, buffer native hoặc một luồng dữ liệu do framework cung cấp. Đọc xong dữ liệu không có nghĩa tài nguyên đã được giải phóng. Nếu không đóng đúng lúc, file descriptor và socket có thể bị giữ lâu hơn cần thiết, buffer chưa được flush, kết nối không được trả về pool hoặc tác vụ khác không nhận được tín hiệu kết thúc.

Điểm cần xác định trước khi gọi close() là **ai sở hữu stream**. Chủ sở hữu chịu trách nhiệm kết thúc vòng đời và đóng tài nguyên. Một method chỉ mượn stream để đọc hoặc ghi thường không được tự ý đóng nó; method tạo stream hoặc nhận quyền sở hữu rõ ràng phải bảo đảm stream được đóng trên mọi đường đi.

Ownership còn ảnh hưởng tới wrapper. BufferedInputStream, InputStreamReader, BufferedWriter, GZIPInputStream và nhiều lớp tương tự bọc một stream khác. Đóng wrapper thường đóng luôn stream bên dưới. Vì vậy, nếu không xác định rõ owner ở từng tầng, code có thể đóng nhầm tài nguyên dùng chung hoặc đóng lặp một chuỗi wrapper.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, bài học tập trung vào vòng đời InputStream, OutputStream, Reader và Writer; cách truyền ownership qua API đồng bộ/bất đồng bộ; đóng wrapper; xử lý lỗi khi close; và bảo vệ các stream có vòng đời do process hoặc framework quản lý.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích ownership và phân biệt stream do mình sở hữu với stream được mượn.
- Xác định ai đóng stream khi tạo, nhận tham số, trả về hoặc chuyển task bất đồng bộ.
- Dùng try-with-resources để đóng stream trên cả đường thành công và lỗi.
- Hiểu thứ tự đóng resource và suppressed exception.
- Giải thích close cascade từ wrapper xuống stream bên dưới.
- Phân biệt flush() với close() trên OutputStream và Writer.
- Quản lý stream dùng chung như System.in, System.out, socket và stream do framework cấp.
- Xử lý lazy I/O như Files.lines() mà không làm rò rỉ file descriptor.
- Thiết kế API có ownership contract rõ ràng.
- Tránh double close, premature close và resource leak.

## 1. Ownership là trách nhiệm quản lý vòng đời

Ownership không đơn giản là biến nào đang giữ reference tới stream. Nhiều object có thể cùng giữ một reference, nhưng cần có một chủ sở hữu chịu trách nhiệm quyết định khi nào stream được đóng.

Chủ sở hữu thường có ba trách nhiệm:

1. Bảo đảm stream được đóng khi operation hoàn tất hoặc thất bại.
2. Không đóng stream trong khi code khác vẫn được phép sử dụng.
3. Xử lý lỗi phát sinh khi đóng và không làm mất lỗi chính của operation.

### 1.1. Stream do method tạo ra

Nếu method gọi Files.newInputStream(), new FileInputStream(), Socket.getInputStream() hoặc mở một resource mới theo hợp đồng của API, method hoặc object quản lý resource đó phải xác định owner.

Ví dụ method tự mở file để xử lý:

~~~java
public long countBytes(Path path) throws IOException {
    try (InputStream input =
                 new BufferedInputStream(Files.newInputStream(path))) {
        return input.transferTo(OutputStream.nullOutputStream());
    }
}
~~~

Method tạo stream và đóng stream trong cùng scope. Khi đóng BufferedInputStream, nó đóng stream được bọc bên dưới. Chỉ cần quản lý wrapper ngoài cùng trong try-with-resources.

### 1.2. Stream được truyền vào method

Một method nhận InputStream hoặc Writer từ caller thường chỉ mượn stream. Caller đã mở resource và vẫn chịu trách nhiệm đóng sau khi method hoàn tất.

~~~java
public long countBytes(InputStream input) throws IOException {
    // Đọc tới EOF nhưng không đóng input.
    return input.transferTo(OutputStream.nullOutputStream());
}
~~~

Hợp đồng của method trên là tiêu thụ dữ liệu nhưng không nhận ownership. InputStream.transferTo() không tự đóng stream nguồn hoặc đích.

Nếu method cần nhận ownership, phải nói rõ trong tên hoặc tài liệu API. Ví dụ:

~~~java
public void importAndClose(InputStream ownedInput) throws IOException {
    try (InputStream input = ownedInput) {
        parseAndStore(input);
    }
}
~~~

Caller chuyển quyền sở hữu khi gọi method và không được tiếp tục dùng hoặc đóng stream sau khi chuyển quyền. Tên tham số ownedInput chỉ mang tính gợi ý; Javadoc và contract vẫn cần nói rõ.

### 1.3. Stream được trả về cho caller

Method mở resource rồi trả stream thường chuyển ownership cho caller:

~~~java
public InputStream openDocument(Path path) throws IOException {
    return Files.newInputStream(path);
}

try (InputStream input = repository.openDocument(path)) {
    parseDocument(input);
}
~~~

Method mở stream có trách nhiệm xử lý lỗi nếu không thể trả stream cho caller. Sau khi trả thành công, caller chịu trách nhiệm đóng.

### 1.4. Stream được mượn từ framework hoặc process

Không phải stream nào cũng thuộc quyền sở hữu của method đang sử dụng nó. System.in, System.out, System.err và một số stream trong request/response lifecycle do process hoặc container quản lý.

Nếu method đóng một stream dùng chung, code khác có thể mất khả năng đọc/ghi. Với các stream này, hãy tuân theo contract của framework và chỉ đóng nếu API quy định caller nhận ownership.

## 2. Bốn tình huống ownership phổ biến

| Tình huống | Owner thông thường | Trách nhiệm của method |
|---|---|---|
| Method tự mở stream | Method hoặc object quản lý resource | Đóng trên mọi đường đi |
| Caller truyền stream để method xử lý | Caller | Method dùng nhưng không đóng |
| Method trả stream mới cho caller | Caller sau khi nhận thành công | Method chuyển ownership; caller đóng |
| Framework/process cung cấp stream dùng chung | Framework/process | Không tự đóng nếu contract không giao ownership |

### 2.1. Quy ước cho API nhận stream

Một API nên mô tả rõ:

- Method chỉ mượn stream hay nhận ownership.
- Method có đọc tới EOF hay dừng ở một phần.
- Method có flush output hay không.
- Method có đóng wrapper do chính nó tạo hay không.
- Nếu operation bất đồng bộ, ownership thuộc caller hay task sau khi submit.

Không để người gọi phải suy luận ownership từ tên biến hoặc implementation nội bộ.

### 2.2. Ownership và quyền sử dụng không giống nhau

Một object có thể được phép đọc stream nhưng không được phép đóng. Một callback có thể dùng stream trong thời gian callback chạy nhưng không được giữ reference sau khi callback kết thúc. Đây là borrowed access: được dùng trong một khoảng thời gian, nhưng không có quyền kết thúc vòng đời resource.

Ngược lại, khi ownership đã chuyển sang task bất đồng bộ, caller không còn được đóng stream ngay sau khi submit. Task mới là owner cho tới khi hoàn tất hoặc cleanup sau cancellation.

## 3. try-with-resources là cơ chế mặc định

InputStream, OutputStream, Reader và Writer đều triển khai Closeable, kế thừa AutoCloseable. try-with-resources giúp gọi close() tự động khi rời scope, kể cả khi phần thân ném exception hoặc return sớm.

### 3.1. Đọc file

~~~java
try (InputStream input = Files.newInputStream(path)) {
    byte[] content = input.readAllBytes();
    process(content);
}
~~~

### 3.2. Ghi file

~~~java
try (OutputStream output = Files.newOutputStream(path)) {
    output.write(payload);
}
~~~

Đóng OutputStream cũng hoàn tất việc ghi và flush dữ liệu theo contract của implementation. Không cần gọi close() thủ công thêm lần nữa sau khối try.

### 3.3. Đọc text qua nhiều wrapper

~~~java
try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(
                Files.newInputStream(path),
                StandardCharsets.UTF_8))) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
~~~

BufferedReader là wrapper ngoài cùng. Khi đóng nó, close cascade đi qua InputStreamReader rồi tới InputStream được mở từ file.

### 3.4. Đóng nhiều resource

~~~java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
~~~

Các resource được đóng theo thứ tự ngược với thứ tự khai báo: output đóng trước, sau đó input. Điều này thường phù hợp vì dữ liệu đích được hoàn tất trước khi nguồn được đóng.

Nếu khởi tạo resource thứ hai thất bại, resource thứ nhất đã khởi tạo vẫn được đóng. Đây là một lợi ích quan trọng so với việc mở nhiều resource trước rồi mới đặt chúng trong try.

## 4. Wrapper và close cascade

Các lớp wrapper thêm buffering, encoding, compression, checksum hoặc cách đọc/ghi tiện lợi. Nhiều wrapper sở hữu stream bên dưới và chuyển lời gọi close() xuống stream đó.

### 4.1. Chuỗi wrapper đầu vào

Một chuỗi thường gặp là Files.newInputStream() được bọc bởi BufferedInputStream, rồi GZIPInputStream. GZIPInputStream là wrapper ngoài cùng; đóng nó sẽ đóng chuỗi stream bên dưới.

Với wrapper có constructor thực hiện I/O và có thể ném exception, lồng nhiều constructor trong một resource initializer vẫn có một tình huống cần xử lý: stream gốc có thể đã mở nhưng wrapper ngoài cùng chưa được tạo thành công. Có thể đóng gói bước mở chuỗi wrapper trong factory để đóng stream gốc nếu khởi tạo thất bại:

~~~java
static InputStream openGzip(Path path) throws IOException {
    InputStream raw = Files.newInputStream(path);
    try {
        return new GZIPInputStream(new BufferedInputStream(raw));
    } catch (IOException | RuntimeException | Error failure) {
        try {
            raw.close();
        } catch (IOException closeFailure) {
            failure.addSuppressed(closeFailure);
        }
        throw failure;
    }
}

try (InputStream input = openGzip(path)) {
    parseCompressedDocument(input);
}
~~~

Factory chuyển ownership của chuỗi wrapper cho caller chỉ khi khởi tạo thành công. Nếu constructor thất bại, factory đóng stream gốc và giữ lỗi close dưới dạng suppressed exception.

### 4.2. Wrapper đầu ra

~~~java
try (Writer writer = new BufferedWriter(
        new OutputStreamWriter(
                Files.newOutputStream(path),
                StandardCharsets.UTF_8))) {
    writer.write("runtime resource ownership");
}
~~~

Đóng BufferedWriter sẽ flush dữ liệu còn trong buffer, đóng OutputStreamWriter để hoàn tất encoding, rồi đóng OutputStream phía dưới.

### 4.3. Chỉ quản lý một owner ở chuỗi wrapper

Tránh khai báo cả stream gốc và wrapper của nó thành hai resource độc lập:

~~~java
// Không nên: wrapper đóng underlying rồi try-with-resources lại đóng input.
try (InputStream input = Files.newInputStream(path);
     InputStream buffered = new BufferedInputStream(input)) {
    parse(buffered);
}
~~~

Khi rời scope, buffered đóng input trước; sau đó try-with-resources gọi close() trên input lần nữa. Nhiều stream chuẩn chịu được close lặp, nhưng không nên dựa vào điều đó với implementation tùy biến hoặc resource có semantics đặc biệt.

Ưu tiên để biến resource đại diện cho wrapper ngoài cùng làm owner duy nhất. Nếu cần giữ reference tới stream gốc cho mục đích khác, hãy thiết kế ownership rõ thay vì đăng ký cả hai như hai owner.

### 4.4. Không giả định mọi wrapper đều giống nhau

Hầu hết wrapper stream chuẩn chuyển close() xuống resource bên dưới, nhưng contract cụ thể vẫn phụ thuộc class. Một số stream trong bộ nhớ có thể không giữ OS resource; một số adapter có thể đóng channel hoặc socket liên quan. Đọc Javadoc của implementation đang dùng, đặc biệt với thư viện bên thứ ba.

## 5. close(), flush() và hoàn tất dữ liệu

close() và flush() có mục đích khác nhau:

- flush() yêu cầu đẩy dữ liệu đang được buffer tới tầng tiếp theo trong khi stream vẫn mở.
- close() kết thúc vòng đời stream; wrapper thường flush dữ liệu cần thiết rồi giải phóng resource bên dưới.

### 5.1. Khi nào cần flush?

Có thể cần flush khi producer vẫn tiếp tục sử dụng stream nhưng consumer cần thấy dữ liệu đã ghi tới thời điểm hiện tại. Ví dụ, giao thức cần gửi một message rồi chờ phản hồi trên cùng socket.

~~~java
writer.write(message);
writer.flush();
Response response = readResponse(reader);
~~~

Flush không trả file descriptor, không đóng socket và không kết thúc writer. Nó chỉ đẩy dữ liệu đang được buffer theo semantics của implementation.

### 5.2. close() có thể thực hiện công việc cuối

Một số wrapper cần close() để hoàn tất định dạng dữ liệu, ví dụ compression stream ghi trailer/checksum, encoder hoàn tất ký tự hoặc writer đẩy phần dữ liệu cuối. Chỉ gọi flush() không thay thế close() trong các trường hợp này.

### 5.3. PrintWriter có điểm đặc biệt

PrintWriter thường không ném IOException từ các phương thức ghi. Nó ghi nhận lỗi nội bộ; caller có thể dùng checkError() để kiểm tra. Nếu cần phát hiện lỗi ghi, không giả định lời gọi println() không ném exception nghĩa là dữ liệu đã được ghi thành công.

## 6. Exception khi đóng resource

close() có thể ném IOException. Việc xử lý lỗi đóng cần giữ được exception chính của operation.

### 6.1. Suppressed exception trong try-with-resources

Nếu phần thân try ném exception và close() cũng ném exception, exception từ phần thân được giữ làm primary exception; exception từ close() được gắn vào danh sách suppressed.

~~~java
try (InputStream input = Files.newInputStream(path)) {
    parse(input); // Có thể ném IOException
} catch (IOException e) {
    logPrimaryFailure(e);
    for (Throwable suppressed : e.getSuppressed()) {
        logCloseFailure(suppressed);
    }
    throw e;
}
~~~

Nếu phần thân hoàn tất nhưng close() thất bại, lỗi close có thể được ném ra trực tiếp. Vì vậy, không bỏ qua exception của try-with-resources nếu việc ghi/đóng dữ liệu quan trọng.

### 6.2. Tránh finally che mất exception gốc

Mẫu thủ công dễ mắc lỗi:

~~~java
InputStream input = Files.newInputStream(path);
try {
    parse(input);
} finally {
    input.close(); // Lỗi close có thể che lỗi từ parse().
}
~~~

try-with-resources xử lý suppressed exception nhất quán hơn. Nếu phải quản lý close thủ công vì một contract đặc biệt, cần giữ exception chính và gắn lỗi close bằng addSuppressed().

### 6.3. Close nhiều resource

Với nhiều resource trong cùng try, Java đóng theo thứ tự ngược. Nếu nhiều close() cùng thất bại, exception đầu tiên trong quá trình đóng sẽ được báo theo quy tắc try-with-resources; các lỗi close tiếp theo được gắn suppressed.

Khi điều tra sự cố, hãy xem cả primary exception và getSuppressed(), không chỉ log message đầu tiên.

## 7. Ownership của API nhận InputStream hoặc Reader

Method nhận stream cần nói rõ stream được mượn hay ownership được chuyển giao.

### 7.1. Method chỉ mượn stream

~~~java
public Document parseDocument(InputStream input) throws IOException {
    // Method đọc dữ liệu nhưng không đóng input.
    return parser.parse(input);
}
~~~

Caller quản lý:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    Document document = parseDocument(input);
    store(document);
}
~~~

Method parse không đóng input để caller có thể đọc tiếp, dùng stream cho nhiều bước hoặc quyết định thời điểm kết thúc.

### 7.2. Method nhận ownership

~~~java
public Document parseAndClose(InputStream ownedInput) throws IOException {
    try (InputStream input = ownedInput) {
        return parser.parse(input);
    }
}
~~~

Contract phải nói rõ method sẽ đóng stream kể cả khi parse thất bại. Caller không được tiếp tục sử dụng stream sau lời gọi.

### 7.3. Reader và Writer được truyền vào

Quy tắc borrowed áp dụng giống nhau cho cả character stream. Method nhận Reader thường không đóng reader của caller; method nhận Writer thường ghi vào writer nhưng không tự đóng nó:

~~~java
public Document parse(Reader input) throws IOException {
    // Đọc dữ liệu nhưng không đóng Reader do caller sở hữu.
    return parser.parse(input);
}

public void writeSummary(Report report, Writer output) throws IOException {
    output.write(render(report));
    output.flush();
    // Không close output của caller.
}
~~~

Nếu Reader hoặc Writer được method tự mở từ file, method phải quản lý chúng bằng try-with-resources. Khi Reader/Writer là wrapper như BufferedReader hoặc OutputStreamWriter, close() có thể đóng stream ký tự hoặc byte bên dưới.

### 7.4. OutputStream được truyền vào

Một method ghi dữ liệu vào OutputStream do caller cung cấp thường không đóng stream:

~~~java
public void writeReport(Report report, OutputStream output)
        throws IOException {
    Writer writer = new OutputStreamWriter(
            output, StandardCharsets.UTF_8);
    writer.write(render(report));
    writer.flush();
    // Không close writer vì close sẽ đóng output của caller.
}
~~~

Method có thể flush nếu contract yêu cầu dữ liệu phải được đẩy ra trước khi trả về. Nó không được đóng writer wrapper trong ví dụ này vì close cascade sẽ đóng OutputStream do caller sở hữu.

Nếu method cần buffer, có thể bọc output bằng BufferedWriter và flush trước khi trả về. Tuy nhiên, phải bảo đảm wrapper không đóng stream gốc; có thể dùng một non-closing wrapper có contract rõ ràng hoặc để caller chịu trách nhiệm tạo và đóng wrapper ngoài cùng.

### 7.5. API copy hai stream

~~~java
public void copy(InputStream input, OutputStream output)
        throws IOException {
    input.transferTo(output);
}
~~~

Method copy mượn cả hai stream và không đóng chúng. Caller sở hữu cả nguồn lẫn đích:

~~~java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(target)) {
    copy(input, output);
}
~~~

Tên method hoặc Javadoc nên nói rõ rằng copy không đóng stream. Nếu muốn API tự mở và đóng cả hai resource, nhận Path hoặc resource factory có thể diễn tả ownership rõ hơn.

## 8. Không đóng stream dùng chung của process

System.in, System.out và System.err là stream dùng chung trong suốt vòng đời process. Một helper đóng các stream này có thể làm hỏng phần còn lại của ứng dụng.

### 8.1. System.in

Nếu cần tạo Reader cục bộ nhưng không muốn đóng System.in khi reader kết thúc, dùng một wrapper không đóng stream gốc:

~~~java
InputStream borrowedInput = new FilterInputStream(System.in) {
    @Override
    public void close() {
        // Không đóng System.in do process quản lý.
    }
};

try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(
                borrowedInput, StandardCharsets.UTF_8))) {
    processConsoleInput(reader);
}
~~~

Đóng BufferedReader sẽ gọi close() trên wrapper; wrapper không chuyển lệnh đóng xuống System.in. Chỉ dùng mẫu này khi contract xác định helper không sở hữu stream gốc.

### 8.2. System.out và System.err

Không đóng PrintWriter hoặc OutputStreamWriter bọc System.out nếu phần khác của process còn cần ghi. Nếu cần đóng wrapper cục bộ, dùng adapter có close() chỉ flush mà không đóng stream gốc, hoặc để owner cấp cao quản lý wrapper xuyên suốt.

### 8.3. Không thay đổi ownership bằng cách giữ reference tĩnh

Lưu System.in hoặc System.out vào static field không tạo ra ownership mới. Vòng đời vẫn thuộc process. Một class không được tự cho rằng nó có quyền đóng resource chỉ vì đang giữ reference.

## 9. Socket và stream có vòng đời liên kết

InputStream và OutputStream lấy từ Socket thường gắn với vòng đời của chính Socket. Socket là owner cấp cao hơn; đóng socket sẽ đóng các stream liên quan và giải phóng tài nguyên kết nối.

Theo contract của Socket, đóng InputStream hoặc OutputStream lấy từ socket cũng đóng socket liên quan. Vì thế, đóng riêng một stream có thể làm mất khả năng sử dụng stream còn lại. Nếu giao thức cần kết thúc một chiều nhưng vẫn giữ chiều kia, dùng shutdownInput() hoặc shutdownOutput() thay vì close() stream.

~~~java
try (Socket socket = new Socket(host, port)) {
    InputStream input = socket.getInputStream();
    OutputStream output = socket.getOutputStream();

    sendRequest(output);
    readResponse(input);
}
~~~

Trong ví dụ, socket là resource được quản lý. Không cần đăng ký input và output như các owner độc lập trong cùng try-with-resources.

Socket có các thao tác half-close như shutdownInput() và shutdownOutput(). Chúng thay đổi một chiều giao tiếp nhưng không tương đương với việc đóng toàn bộ socket. Chọn API theo giao thức và để owner quản lý thời điểm đóng socket hoàn toàn.

## 10. Stream do framework cấp

Framework có thể cấp stream trong một lifecycle lớn hơn request hoặc response. Ứng dụng phải đọc contract của framework trước khi đóng.

### 10.1. Servlet request và response

Servlet container quản lý vòng đời request/response. InputStream của request và OutputStream của response thường gắn với request hiện tại. Không đóng chúng tùy tiện ở helper dùng chung nếu contract của framework yêu cầu container hoàn tất lifecycle.

Nếu framework hoặc API cụ thể yêu cầu application đóng stream, làm theo contract đó. Không áp dụng quy tắc chung của Files.newInputStream() cho stream do container quản lý.

### 10.2. HTTP response body dạng InputStream

Một HTTP client có thể trả response body dưới dạng InputStream. Caller thường phải đóng body stream để giải phóng hoặc tái sử dụng connection theo contract client:

~~~java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    processResponse(body);
}
~~~

Đọc tới EOF không thay thế việc đóng body. Nếu body không được tiêu thụ hết, việc close vẫn cần thiết để client giải phóng resource theo chính sách của implementation.

### 10.3. Callback và framework adapter

Nếu framework truyền stream vào callback, xác định callback được phép dùng stream trong bao lâu và ai đóng nó. Không giữ reference để đọc sau khi callback kết thúc nếu framework chỉ bảo đảm stream hợp lệ trong callback scope.

Nếu callback cần tiếp tục xử lý bất đồng bộ, phải chuyển ownership theo contract hoặc sao chép dữ liệu sang resource do ứng dụng quản lý trước khi callback trả về.

## 11. Lazy I/O và stream trả về từ API

Một số API trả về object có vẻ như collection nhưng thực tế giữ resource mở và đọc dữ liệu khi phần tử được tiêu thụ.

### 11.1. Files.lines()

Files.lines() trả về Stream<String> được đọc lười từ file. Stream này giữ file mở và phải được đóng:

~~~java
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    lines.filter(line -> !line.isBlank())
         .forEach(this::process);
}
~~~

Không giả định terminal operation như forEach() tự đóng stream. try-with-resources là cách rõ ràng để kết thúc file handle.

### 11.2. BufferedReader.lines()

BufferedReader.lines() tạo stream đọc lười từ reader. Owner vẫn là BufferedReader; đóng reader trong try-with-resources sau khi xử lý xong.

~~~java
try (BufferedReader reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {
    reader.lines().forEach(this::process);
}
~~~

### 11.3. Không trả lazy stream sau khi đóng resource nguồn

Sai lầm thường gặp là mở file, tạo stream lazy, đóng file rồi trả stream cho caller. Khi caller tiêu thụ, nguồn đã đóng:

~~~java
// Sai: resource bị đóng trước khi caller tiêu thụ stream.
public Stream<String> lines(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(this::isRelevant);
    }
}
~~~

Nếu trả lazy stream, ownership của stream và resource nền phải được chuyển cho caller; caller phải đóng stream. Hoặc method nên materialize dữ liệu thành collection rồi đóng file trước khi trả kết quả.

## 12. Ownership trong xử lý bất đồng bộ

Vòng đời bất đồng bộ làm ranh giới ownership dễ bị nhầm. Caller có thể submit task rồi kết thúc method, trong khi task vẫn đang đọc hoặc ghi stream.

### 12.1. Chuyển ownership cho task

~~~java
Future<?> task = executor.submit(() -> {
    try (InputStream input = ownedInput) {
        parseAndStore(input);
    } catch (IOException e) {
        throw new UncheckedIOException(e);
    }
});
~~~

Khi submit thành công, task nhận ownership và đóng stream sau khi hoàn tất. Caller không được đóng stream ngay sau submit.

Nếu submit bị từ chối trước khi task nhận ownership, caller vẫn là owner và phải đóng resource. Hãy thiết kế ranh giới chuyển giao rõ, nhất là khi executor có thể reject hoặc shutdown.

### 12.2. Cancellation không đồng nghĩa stream đã ngừng được sử dụng

Future.cancel(true) có thể interrupt thread chạy task, nhưng không bảo đảm mọi InputStream hoặc native I/O lập tức dừng. Task phải kết thúc việc dùng stream trước khi owner đóng hoặc tái sử dụng resource.

Nếu caller cần hủy operation, hãy xác định ai đang giữ ownership, cơ chế interrupt/close có được API hỗ trợ không và khi nào có thể xác nhận resource đã an toàn để giải phóng.

### 12.3. Không chia sẻ cùng một stream cho nhiều consumer tùy tiện

InputStream và Reader thường có vị trí đọc thay đổi theo thời gian. Nhiều consumer cùng đọc có thể tranh nhau dữ liệu, làm hỏng framing hoặc gây close sớm. Nếu cần nhiều consumer, dùng một owner đọc và phân phối message/dữ liệu đã tách, hoặc tạo stream độc lập từ nguồn có thể đọc lại.

## 13. API contract và thiết kế helper an toàn

Ownership cần được diễn tả ngay trong API. Có thể dùng các quy ước:

| Dạng API | Contract đề xuất |
|---|---|
| openX() trả InputStream | Caller sở hữu và phải close |
| parse(InputStream borrowed) | Method chỉ mượn, không close |
| parseAndClose(InputStream owned) | Method nhận ownership và close |
| write(OutputStream borrowed) | Method ghi/flush theo contract, không close |
| copy(input, output) | Mượn cả hai, không close |
| submit(InputStream owned) | Task nhận ownership sau khi submit thành công |
| withReader(callback) | Factory/helper mở, callback dùng trong scope; helper đóng sau callback |

### 13.1. Helper mở và đóng trong cùng scope

~~~java
public void withReader(
        Path path,
        Consumer<BufferedReader> action) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(
            path, StandardCharsets.UTF_8)) {
        action.accept(reader);
    }
}
~~~

Callback chỉ được dùng reader trong lúc callback đang chạy. Không giữ reader để dùng sau khi action trả về. Với callback có thể ném checked exception hoặc cần trả kết quả, thiết kế functional interface phù hợp thay vì làm mất exception.

### 13.2. Non-closing wrapper

Khi một thư viện được gọi có contract tự đóng stream nhưng ứng dụng vẫn sở hữu stream gốc, có thể truyền wrapper có close() không đóng underlying stream:

~~~java
OutputStream nonClosing = new FilterOutputStream(callerOutput) {
    @Override
    public void close() throws IOException {
        flush();
    }
};

thirdPartyWriter.writeDocument(nonClosing);
~~~

Ví dụ này cho phép thư viện đóng wrapper mà chỉ flush output do caller sở hữu. Chỉ dùng khi contract của thư viện thực sự yêu cầu hoặc có thể gọi close(); wrapper không thay thế việc caller đóng callerOutput sau khi toàn bộ operation hoàn tất.

## 14. Các lỗi ownership thường gặp

- **Method mở stream nhưng không đóng:** file descriptor, socket hoặc native resource bị giữ lại.
- **Method đóng stream của caller:** caller không thể tiếp tục dùng resource theo contract.
- **Đóng wrapper và stream gốc như hai owner:** có thể close lặp hoặc lỗi trên implementation tùy biến.
- **Đọc xong nhưng không close:** EOF không tự giải phóng mọi resource.
- **Chỉ flush output:** dữ liệu có thể đã được đẩy nhưng resource vẫn mở.
- **Đóng System.in/System.out trong helper:** làm hỏng process-wide stream.
- **Đóng stream framework quản lý:** phá lifecycle request/response.
- **Trả lazy stream sau khi đóng nguồn:** caller nhận stream không còn dùng được.
- **Submit task rồi caller đóng stream:** task bất đồng bộ có thể đọc resource đã đóng.
- **Cancel task rồi release resource ngay:** operation có thể vẫn đang dùng stream.
- **Nuốt lỗi close:** lỗi ghi/hoàn tất dữ liệu bị che giấu.
- **Dùng PrintWriter mà không checkError():** lỗi ghi có thể không được báo qua IOException.
- **Không ghi rõ ownership trong Javadoc:** caller và callee cùng nghĩ bên kia sẽ đóng.

## 15. Quy trình xác định owner

**1. Xác định nguồn stream.** Ghi rõ stream được mở từ file, socket, process, HTTP response, servlet container hay do caller truyền vào.

**2. Xác định ai tạo resource.** Method tạo stream thường bắt đầu với ownership, trừ khi resource thuộc lifecycle của object/framework cấp cao hơn.

**3. Xác định contract API.** Stream là borrowed, owned hay ownership được chuyển giao? Ghi rõ trong Javadoc và tên method khi cần.

**4. Xác định wrapper chain.** Liệt kê wrapper ngoài cùng và underlying resource; hiểu close cascade của từng lớp.

**5. Đặt scope đóng.** Dùng try-with-resources ở đúng owner và giữ resource trong scope sử dụng.

**6. Xử lý lỗi.** Giữ primary exception, kiểm tra suppressed exceptions và không bỏ qua lỗi close có ý nghĩa.

**7. Kiểm tra async lifecycle.** Nếu task bất đồng bộ dùng stream, xác định thời điểm chuyển ownership và xử lý rejection/cancellation.

**8. Kiểm tra resource dùng chung.** Không đóng process/framework stream nếu contract không giao ownership.

**9. Quan sát leak.** Theo dõi file descriptor, socket, connection và số resource mở theo thời gian.

## 16. Checklist vận hành

- [ ] Đã xác định owner cho từng InputStream, OutputStream, Reader và Writer.
- [ ] API nhận stream ghi rõ borrowed hay ownership transfer.
- [ ] API trả stream nói rõ caller phải đóng.
- [ ] Resource do method mở được quản lý bằng try-with-resources.
- [ ] Wrapper ngoài cùng đóng chuỗi underlying đúng cách.
- [ ] Không khai báo wrapper và underlying như hai owner độc lập khi không cần.
- [ ] Đã phân biệt flush() với close().
- [ ] Đã xử lý IOException và suppressed exceptions khi close thất bại.
- [ ] Không đóng System.in, System.out hoặc System.err tùy tiện.
- [ ] Đã theo contract của socket, HTTP client và framework stream.
- [ ] Lazy stream như Files.lines() được đóng rõ ràng.
- [ ] Ownership bất đồng bộ chỉ chuyển sau khi submit thành công.
- [ ] Cancellation không làm resource bị đóng khi task vẫn đang sử dụng.
- [ ] Không chia sẻ stream mutable cho nhiều consumer nếu chưa đồng bộ.
- [ ] Đã theo dõi file descriptor, socket và resource mở trong production.

Ownership quyết định ai chịu trách nhiệm kết thúc vòng đời stream. Method tạo resource phải đóng nó; method mượn stream phải tôn trọng owner; method trả stream phải chuyển trách nhiệm cho caller; wrapper thường chuyển close xuống underlying resource. Dùng try-with-resources tại đúng ranh giới ownership và ghi rõ contract cho API giúp tránh leak, premature close và double close trong cả xử lý đồng bộ lẫn bất đồng bộ.
