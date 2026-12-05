# Quản lý wrapper và tài nguyên gốc trong chuỗi stream

Trong Java, một luồng xử lý dữ liệu thường được tạo từ nhiều lớp bọc (*wrapper*). Ví dụ, một `BufferedReader` có thể bọc `InputStreamReader`, lớp này lại bọc `InputStream` đọc file hoặc socket. Mỗi lớp bổ sung một chức năng như buffering, chuyển byte thành ký tự, giải nén hoặc giải mã. Khi kết thúc, việc đóng wrapper có thể đồng thời đóng tài nguyên gốc mà nó đang sử dụng.

Điểm quan trọng là phải xác định **ai sở hữu tài nguyên gốc và wrapper có quyền đóng delegate hay không**. Nếu wrapper sở hữu delegate, đóng wrapper ngoài cùng thường là đủ để thu hồi cả chuỗi. Nếu wrapper chỉ mượn tài nguyên do caller sở hữu, nó không được tự ý đóng tài nguyên đó. Quản lý đúng quan hệ này giúp tránh rò rỉ file descriptor/socket, tránh đóng sớm một stream vẫn còn người dùng và tránh nhiều thành phần cùng nhận trách nhiệm đóng một tài nguyên.

Trong quản lý tài nguyên runtime, các quyết định này liên quan trực tiếp tới vòng đời cấp phát/thu hồi, bộ đệm, file, socket, timeout và xử lý lỗi. Cần xem hợp đồng của từng API cụ thể thay vì giả định mọi wrapper đều có cùng hành vi `close()`.

## 1. Wrapper và tài nguyên gốc là gì?

Một wrapper là đối tượng cung cấp giao diện hoặc hành vi bổ sung dựa trên một đối tượng khác. Đối tượng bên trong thường được gọi là *delegate* hoặc tài nguyên gốc.

Ví dụ một chuỗi đọc file:

```mermaid
flowchart TD
    A[File trên hệ điều hành] --> B[FileInputStream]
    B --> C[InputStreamReader]
    C --> D[BufferedReader]
    D --> E[Code đọc từng dòng]
```

- `FileInputStream` mở file và giữ tài nguyên hệ điều hành tương ứng.
- `InputStreamReader` chuyển byte thành ký tự theo charset.
- `BufferedReader` bổ sung bộ đệm ký tự và các hàm tiện ích như `readLine()`.
- Code nghiệp vụ đọc dữ liệu thông qua wrapper ngoài cùng.

Chuỗi ghi có cấu trúc tương tự:

```mermaid
flowchart TD
    A[Code ghi dữ liệu] --> B[BufferedWriter]
    B --> C[OutputStreamWriter]
    C --> D[FileOutputStream]
    D --> E[File trên hệ điều hành]
```

Wrapper có thể bọc một wrapper khác hoặc bọc trực tiếp tài nguyên gốc. Một số lớp thường gặp:

| Wrapper | Chức năng bổ sung | Delegate thường gặp |
|---|---|---|
| `BufferedInputStream` | Đệm byte khi đọc | `InputStream` |
| `BufferedOutputStream` | Đệm byte khi ghi | `OutputStream` |
| `InputStreamReader` | Giải mã byte thành ký tự | `InputStream` |
| `OutputStreamWriter` | Mã hóa ký tự thành byte | `OutputStream` |
| `BufferedReader` | Đệm ký tự, đọc từng dòng | `Reader` |
| `DataInputStream` / `DataOutputStream` | Đọc/ghi kiểu dữ liệu nguyên thủy | Stream byte |
| `GZIPInputStream` / `GZIPOutputStream` | Giải nén/nén GZIP | Stream byte |
| `ZipInputStream` / `ZipOutputStream` | Đọc/ghi luồng ZIP | Stream byte |
| `CipherInputStream` / `CipherOutputStream` | Mã hóa/giải mã | Stream byte |

Nhiều wrapper chuẩn kế thừa từ `FilterInputStream`, `FilterOutputStream`, `FilterReader` hoặc `FilterWriter`. Các lớp này chuyển tiếp thao tác tới delegate và thường chuyển tiếp cả thao tác đóng. Tuy nhiên, hành vi chính xác vẫn phải được kiểm tra trong tài liệu API của lớp cụ thể.

## 2. Quan hệ ownership trong chuỗi wrapper

### 2.1. Wrapper sở hữu delegate

Trong nhiều API stream của JDK, wrapper được tạo để quản lý một stream khác. Khi caller đóng wrapper, wrapper đóng delegate bên dưới. Ví dụ, đóng `BufferedReader` sẽ đóng reader mà nó bọc; nếu reader đó là `InputStreamReader`, việc đóng tiếp tục tới `InputStream`.

Với chuỗi ở ví dụ trên, nếu `BufferedReader` sở hữu toàn bộ chuỗi delegate thì caller chỉ cần quản lý wrapper ngoài cùng. Đóng wrapper ngoài cùng sẽ lần lượt giải phóng các lớp bên trong theo hợp đồng của chúng.

```java
try (BufferedReader reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
```

`Files.newBufferedReader` trả về reader đã bao gồm các lớp cần thiết để đọc file theo charset. Caller sở hữu reader được trả về và đóng reader khi hoàn tất. Không cần tự mở thêm `FileInputStream` chỉ để đóng nó ở một scope riêng.

### 2.2. Wrapper chỉ mượn delegate

Không phải wrapper nào cũng được quyền đóng tài nguyên gốc. Một thành phần có thể nhận stream từ caller để xử lý tạm thời; caller vẫn giữ ownership và sẽ tiếp tục sử dụng hoặc tự đóng stream sau đó.

Ví dụ, hàm sau chỉ đọc dữ liệu từ stream được truyền vào:

```java
long countLines(InputStream input) throws IOException {
    BufferedReader reader = new BufferedReader(
            new InputStreamReader(input, StandardCharsets.UTF_8));

    long count = 0;
    while (reader.readLine() != null) {
        count++;
    }
    return count;
}
```

Trong hợp đồng của hàm này, `input` thuộc caller. Nếu hàm tự đóng `reader`, nó cũng có thể đóng `input` thông qua chuỗi delegate. Vì vậy, hàm cần nói rõ rằng nó chỉ mượn stream và không đóng wrapper sở hữu delegate. Một cách triển khai rõ ràng hơn là chỉ dùng reader trong phạm vi hàm và không gọi `close()` trên reader đó; caller đóng `input` sau khi gọi hàm.

Nếu hàm cần sở hữu stream, hãy thể hiện điều đó trong API: hàm tự mở stream từ `Path` hoặc nhận ownership được chuyển giao theo hợp đồng đã nêu rõ. Tránh để caller và callee cùng nghĩ mình là owner.

### 2.3. Không suy đoán quyền sở hữu từ tên lớp

Tên `Wrapper`, `Reader` hay `Stream` không đủ để xác định `close()` có đóng delegate hay không. Cần kiểm tra:

- Javadoc của phương thức `close()` trên lớp cụ thể.
- Lớp có kế thừa `FilterInputStream`/`FilterOutputStream` hoặc lớp chuyển tiếp tương tự không.
- Constructor nhận delegate có chuyển giao ownership hay chỉ mượn nó.
- Có cờ hoặc chế độ cấu hình để đóng delegate hay không.
- API có tài liệu riêng về việc đóng stream/channel/socket liên quan hay không.

Đối với thư viện bên thứ ba, phải đọc hợp đồng của phiên bản đang dùng. Không nên dựa vào hành vi tình cờ quan sát được trong một phiên bản để thiết kế ownership lâu dài.

## 3. Đóng wrapper ngoài cùng bằng try-with-resources

Java hỗ trợ `try-with-resources` cho đối tượng triển khai `AutoCloseable`. `Closeable` là một interface con của `AutoCloseable` dành cho tài nguyên có thể đóng. Khi rời khỏi khối `try`, các resource được đóng theo thứ tự ngược với thứ tự khởi tạo.

Với một chuỗi wrapper có quan hệ sở hữu lồng nhau, cách đơn giản là đưa wrapper ngoài cùng vào resource scope:

```java
try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(
                Files.newInputStream(path), StandardCharsets.UTF_8))) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
```

Ở đây, `reader` là owner của chuỗi wrapper. Khi `reader.close()` chạy, nó đóng reader bên trong, rồi `InputStreamReader` đóng `InputStream`. File descriptor được giải phóng khi stream gốc đóng.

Có thể đơn giản hóa bằng API cấp cao như `Files.newBufferedReader`, `Files.newBufferedWriter` hoặc `Files.lines` (với `Stream` cần được đóng). Ưu tiên API thể hiện rõ resource scope và ownership để code ít có cơ hội đóng nhầm.

### 3.1. Tránh đăng ký cùng delegate nhiều lần

Xem ví dụ:

```java
try (InputStream raw = Files.newInputStream(path);
     InputStream buffered = new BufferedInputStream(raw)) {
    consume(buffered);
}
```

Khi rời scope, Java đóng `buffered` trước. `BufferedInputStream.close()` thường đóng `raw` bên dưới. Sau đó resource `raw` được đóng lần nữa bởi `try-with-resources`.

Các stream chuẩn của JDK thường có hành vi đóng lặp phù hợp với hợp đồng `Closeable`, nhưng không nên biến điều đó thành giả định chung cho mọi `AutoCloseable` hoặc wrapper tùy chỉnh. Đóng lặp có thể gây lỗi hoặc side effect nếu lớp tự viết không hỗ trợ idempotency.

Nếu wrapper sở hữu delegate, chỉ đăng ký wrapper ngoài cùng làm resource owner. Nếu caller cần giữ delegate mở, dùng một wrapper không đóng delegate hoặc một API có chế độ ownership được tài liệu hóa. Đừng vừa tuyên bố wrapper sở hữu delegate vừa để một scope khác tiếp tục đóng delegate độc lập.

### 3.2. Lỗi khi tạo wrapper

Một tình huống cần chú ý là tài nguyên gốc đã mở nhưng constructor của wrapper có thể thất bại. Ví dụ, `GZIPInputStream` cần đọc header ngay trong lúc khởi tạo. Nếu constructor ném exception trước khi wrapper được tạo xong, biến resource của wrapper chưa được đăng ký với `try-with-resources`; stream gốc có thể chưa được đóng.

Có thể dùng helper để chuyển ownership chỉ sau khi wrapper được tạo thành công:

```java
static InputStream openGzip(Path path) throws IOException {
    InputStream raw = Files.newInputStream(path);
    try {
        return new GZIPInputStream(raw);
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
    consume(input);
}
```

Helper chịu trách nhiệm đóng `raw` nếu tạo wrapper thất bại. Khi trả về thành công, ownership được chuyển cho wrapper và caller quản lý wrapper bằng `try-with-resources`. Với các wrapper khác, hãy xác minh constructor có thể thất bại sau khi nhận tài nguyên hay không và liệu nó có tự đóng delegate trong trường hợp thất bại hay không.

## 4. `close()`, `flush()` và `finish()` có vai trò khác nhau

Ba thao tác này không thể thay thế cho nhau:

| Thao tác | Mục đích | Có giải phóng delegate? |
|---|---|---|
| `flush()` | Đẩy dữ liệu đang đệm xuống lớp bên dưới khi API hỗ trợ | Không; stream vẫn mở |
| `finish()` | Hoàn tất định dạng hoặc phép biến đổi đang ghi, ví dụ GZIP/ZIP | Thường không đóng stream nền |
| `close()` | Kết thúc vòng đời tài nguyên; wrapper có thể flush/finalize rồi đóng delegate | Có thể, tùy hợp đồng lớp |

Với `BufferedOutputStream` hoặc `BufferedWriter`, dữ liệu có thể còn nằm trong buffer. Đóng wrapper thường thực hiện flush cần thiết trước khi đóng delegate. Chỉ gọi `flush()` sẽ không giải phóng file descriptor hoặc socket.

Một số stream nén cung cấp `finish()`. Ví dụ, `GZIPOutputStream.finish()` hoàn tất dữ liệu GZIP và ghi phần kết thúc định dạng nhưng không tự đóng stream nền. Điều này hữu ích khi cần ghi thêm dữ liệu khác vào cùng stream gốc sau phần GZIP. Sau khi hoàn tất toàn bộ nội dung, vẫn cần đóng wrapper và chủ sở hữu của stream gốc theo ownership đã thiết kế.

```java
try (OutputStream raw = Files.newOutputStream(path)) {
    try (GZIPOutputStream gzip = new GZIPOutputStream(
            new NonClosingOutputStream(raw))) {
        gzip.write(payload);
        gzip.finish();
    }
    // gzip đã đóng; close shield giữ raw mở để ghi phần tiếp theo.
    // Có thể ghi phần tiếp theo theo giao thức bao ngoài.
    raw.write(footer);
}
```

Ví dụ dùng `NonClosingOutputStream` được định nghĩa ở phần tiếp theo. `GZIPOutputStream.close()` hoàn tất và đóng wrapper trung gian; close shield chỉ flush nên `raw` vẫn mở để caller ghi phần tiếp theo. Khi scope ngoài kết thúc, caller đóng `raw` đúng một lần.

## 5. Giữ tài nguyên gốc mở bằng close-shield wrapper

Đôi khi một thành phần cần wrapper để đọc/ghi nhưng không được đóng tài nguyên gốc. Ví dụ, một hàm tạo `GZIPOutputStream` để ghi một phần nội dung nén vào stream do caller sở hữu. Nếu hàm đóng `GZIPOutputStream`, stream gốc cũng có thể bị đóng theo.

Có thể dùng một wrapper trung gian có `close()` chỉ flush mà không đóng delegate:

```java
final class NonClosingOutputStream extends FilterOutputStream {
    NonClosingOutputStream(OutputStream delegate) {
        super(delegate);
    }

    @Override
    public void close() throws IOException {
        flush();
    }
}
```

Sau đó:

```java
void writeCompressedPart(OutputStream callerOwned, byte[] data)
        throws IOException {
    try (GZIPOutputStream gzip = new GZIPOutputStream(
            new NonClosingOutputStream(callerOwned))) {
        gzip.write(data);
    }
    // callerOwned vẫn mở; caller chịu trách nhiệm flush/close cuối cùng.
}
```

Khi `gzip.close()` chạy, GZIP stream hoàn tất dữ liệu nén rồi đóng `NonClosingOutputStream`. Wrapper này chỉ flush và giữ `callerOwned` mở. Caller tiếp tục chịu trách nhiệm đóng stream gốc.

Đây là kỹ thuật *close shielding*. Java SE không cung cấp một lớp tên `CloseShieldOutputStream` phổ quát trong `java.io`; một số thư viện bên thứ ba có lớp tương tự. Nếu tự viết, cần ghi rõ hợp đồng rằng `close()` không đóng delegate. Với output stream, wrapper nên xử lý flush theo mục tiêu giao thức. Không dùng close shield để che giấu ownership mơ hồ hoặc để giữ socket/file mở ngoài dự kiến.

Có thể tạo `NonClosingInputStream` tương tự nếu cần cho phép wrapper đọc kết thúc mà không đóng input do caller sở hữu:

```java
final class NonClosingInputStream extends FilterInputStream {
    NonClosingInputStream(InputStream delegate) {
        super(delegate);
    }

    @Override
    public void close() {
        // Cố ý không đóng delegate; caller vẫn là owner.
    }
}
```

Chỉ áp dụng khi API được gọi có thể hoạt động đúng mà không cần sở hữu input. Nếu wrapper cần giữ tài nguyên nền sống trong thời gian dài, caller phải bảo đảm delegate không bị đóng cho tới khi wrapper kết thúc.

## 6. Socket, channel và stream adapter

Không phải mọi stream đều bắt đầu từ file. Nhiều stream được lấy từ socket hoặc channel và việc đóng adapter có thể đóng tài nguyên nền.

### 6.1. Socket stream

`Socket.getInputStream()` và `Socket.getOutputStream()` trả về stream gắn với socket. Theo hợp đồng của `Socket`, đóng stream liên quan có thể đóng socket. Vì vậy, cần quyết định socket hay stream là owner ở scope hiện tại.

Ví dụ, nếu scope sở hữu socket:

```java
try (Socket socket = new Socket(host, port)) {
    InputStream input = socket.getInputStream();
    OutputStream output = socket.getOutputStream();
    exchange(input, output);
}
```

Ở đây, code chỉ mượn các stream; đóng socket khi rời scope sẽ giải phóng kết nối và các stream liên quan. Nếu API yêu cầu đóng stream để kết thúc giao thức, cần thực hiện theo hợp đồng socket và giao thức ứng dụng. Với kết nối dùng chung nhiều thread, phải dừng các thao tác đang chạy trước khi đóng socket.

### 6.2. Channel adapter

`Channels.newInputStream(channel)` và `Channels.newOutputStream(channel)` tạo stream adapter trên một channel. Việc đóng adapter có thể đóng channel theo hợp đồng API. Khi tạo adapter, cần coi nó là một phần của cùng chuỗi ownership hoặc giữ channel do caller sở hữu và thiết kế wrapper không đóng channel nếu cần tiếp tục sử dụng.

Không nên đóng đồng thời channel và adapter ở các scope độc lập nếu không có chủ sở hữu rõ ràng. Cần kiểm tra Javadoc của adapter cụ thể, nhất là khi làm việc với selectable channel hoặc channel dùng chung.

## 7. Stream API cấp cao cũng cần được đóng

Một số API trả về đối tượng không có tên `InputStream` nhưng vẫn giữ tài nguyên bên dưới:

- `Files.lines(path)` trả về `Stream<String>` gắn với file; cần gọi `close()` sau khi xử lý.
- `Files.list(path)` và `Files.walk(path)` trả về stream cần đóng để giải phóng directory resource.
- `Scanner` có thể đóng underlying source khi `Scanner.close()` được gọi.
- `BufferedReader.lines()` trả về stream đọc trên reader; stream không tự động thay thế trách nhiệm đóng reader, nên quản lý `BufferedReader` trong `try-with-resources`.

Ví dụ:

```java
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    lines.filter(line -> !line.isBlank())
         .forEach(this::process);
}
```

Đối tượng `Stream` trong Java không tự động đóng chỉ vì terminal operation như `forEach()` hoàn tất. Khi stream được tạo từ API giữ tài nguyên, hãy quản lý nó bằng `try-with-resources`.

## 8. Xử lý lỗi khi đóng wrapper và delegate

Khi đóng một chuỗi wrapper, lỗi có thể xảy ra ở lớp ngoài hoặc delegate bên dưới. Ví dụ, flush buffer thất bại, ghi trailer GZIP lỗi hoặc đóng file/socket ném `IOException`.

Với `try-with-resources`, Java cố gắng đóng các resource đã đăng ký. Nếu thân `try` đã ném exception, exception đó là lỗi chính; lỗi phát sinh trong quá trình đóng được lưu dưới dạng suppressed exception. Nếu thân `try` không lỗi nhưng `close()` lỗi, lỗi đóng có thể được ném ra caller.

Khi tự viết wrapper:

- Quy định rõ wrapper có sở hữu delegate không.
- Đảm bảo `close()` thực hiện cleanup theo thứ tự và chỉ đóng delegate theo hợp đồng.
- Nếu wrapper cần flush/finalize, thực hiện trước khi đóng delegate.
- Nếu nhiều bước cleanup có thể lỗi, cố gắng hoàn thành các bước cần thiết và giữ lại lỗi gốc cùng suppressed errors.
- Chỉ đảm bảo close idempotent nếu lớp được thiết kế và kiểm thử cho hành vi đó.
- Không nuốt `IOException` mà không có lý do và không ghi nhận lỗi.

Một số lớp như `PrintWriter` có hành vi đặc biệt: chúng có thể ghi nhận lỗi I/O thay vì ném `IOException` trực tiếp từ các phương thức ghi. Sau khi ghi hoặc flush, dùng `checkError()` nếu cần xác nhận lỗi theo hợp đồng lớp.

## 9. Các lỗi ownership thường gặp

- **Đóng wrapper ngoài rồi đóng delegate lần nữa ở scope khác.** Điều này tạo double-close và có thể gây side effect với wrapper tùy chỉnh.
- **Không đóng wrapper vì nghĩ chỉ tài nguyên gốc mới cần đóng.** Wrapper có thể giữ buffer hoặc trạng thái cần giải phóng.
- **Đóng wrapper mượn tài nguyên của caller.** Caller tiếp tục dùng stream đã bị đóng.
- **Giữ delegate mở nhưng không có owner rõ ràng.** File descriptor hoặc socket bị rò rỉ.
- **Đóng stream gắn với socket/channel mà không biết nó đóng luôn tài nguyên nền.** Kết nối dùng chung bị ngắt ngoài dự kiến.
- **Chỉ flush mà không close.** Buffer được đẩy xuống nhưng tài nguyên hệ điều hành vẫn còn mở.
- **Đóng raw stream trước wrapper.** Wrapper có thể không flush được dữ liệu còn đệm hoặc không hoàn tất định dạng.
- **Constructor wrapper thất bại sau khi mở raw stream.** Tài nguyên gốc có thể bị bỏ quên nếu ownership chưa được chuyển giao an toàn.
- **Coi mọi `AutoCloseable` là idempotent.** Một số implementation có thể lỗi hoặc thực hiện side effect khi close nhiều lần.
- **Không đóng `Stream` từ `Files.lines`, `Files.walk` hoặc `Files.list`.** Tài nguyên file/directory có thể tiếp tục bị giữ.

## 10. Checklist trước khi đóng chuỗi stream

- [ ] Xác định tài nguyên gốc và tất cả wrapper đang bọc nó.
- [ ] Xác định wrapper nào sở hữu delegate và wrapper nào chỉ mượn.
- [ ] Chỉ có một owner chịu trách nhiệm đóng tài nguyên gốc.
- [ ] Đóng wrapper ngoài cùng trước để nó hoàn tất và đóng delegate theo hợp đồng.
- [ ] Không đăng ký cùng delegate ở nhiều scope độc lập trừ khi đóng lặp đã được chủ động thiết kế.
- [ ] Với wrapper constructor có thể thất bại, bảo đảm raw resource vẫn được đóng.
- [ ] Phân biệt rõ `flush()`, `finish()` và `close()`.
- [ ] Với socket/channel adapter, xác minh đóng stream có đóng luôn socket/channel không.
- [ ] Với stream cấp cao từ `Files`, quản lý stream bằng `try-with-resources`.
- [ ] Ghi nhận lỗi cleanup và giữ exception chính.
- [ ] Dùng close shield chỉ khi caller cần giữ delegate mở và ownership đã được xác định rõ.

Khi làm việc với chuỗi stream, hãy lần từ wrapper ngoài cùng về delegate để hiểu luồng dữ liệu, rồi xác định quyền sở hữu theo chiều ngược lại. Nếu wrapper sở hữu delegate, quản lý wrapper ngoài cùng trong một scope và để nó đóng các lớp bên dưới theo hợp đồng API. Nếu delegate thuộc caller, wrapper phải được thiết kế để mượn tài nguyên hoặc dùng close shield phù hợp. Kết hợp `try-with-resources`, hiểu rõ `flush`/`finish`/`close` và kiểm tra hợp đồng của socket/channel adapter sẽ giúp giải phóng đúng tài nguyên mà không đóng nhầm tài nguyên gốc.
