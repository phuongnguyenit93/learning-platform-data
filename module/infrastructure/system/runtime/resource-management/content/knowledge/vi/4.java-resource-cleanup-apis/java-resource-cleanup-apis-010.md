# Kiểm chứng đường đóng tài nguyên khi ném exception

Một đoạn mã có thể đóng tài nguyên đúng khi chạy thành công nhưng để rò rỉ khi một thao tác ở giữa ném exception. Lỗi thường xuất hiện ở những đường đi ít được chú ý: mở được file thứ nhất nhưng mở file thứ hai thất bại, truy vấn ném lỗi trước khi đọc hết kết quả, callback bị hủy, hoặc chính thao tác `close()` cũng ném exception.

Với Java, `try-with-resources` là cơ chế chính để bảo đảm tài nguyên được đóng khi luồng điều khiển rời khỏi phạm vi sử dụng. Tuy nhiên, dùng cú pháp này chưa đủ để chứng minh vòng đời an toàn. Cần hiểu thứ tự khởi tạo và đóng, cách Java giữ exception gốc, cách xử lý nhiều tài nguyên, và cách kiểm thử để xác nhận mọi nhánh đều cleanup đúng.

## 1. Đường đóng tài nguyên là gì?

Đường đóng tài nguyên là mọi luồng thực thi có thể dẫn đến việc kết thúc quyền sử dụng một tài nguyên. Một phương thức có thể rời khỏi phạm vi sử dụng theo nhiều cách:

- Chạy đến cuối khối lệnh bình thường.
- Ném exception từ thân khối lệnh.
- Ném exception khi khởi tạo một tài nguyên tiếp theo.
- Thực hiện `return`, `break` hoặc `continue`.
- Gặp lỗi trong lúc đóng một tài nguyên.
- Bị hủy hoặc timeout trong một API bất đồng bộ.

Với tài nguyên có vòng đời xác định như file, socket, stream, JDBC statement, connection hoặc buffer lease, mỗi đường đi cần có kết quả cleanup được định nghĩa. “Đã gọi `close()`” cũng chưa luôn đồng nghĩa tài nguyên vật lý đã được giải phóng: `Connection.close()` có thể trả connection về pool, còn một wrapper có thể chỉ đóng handle đại diện.

### 1.1. Các điều kiện cần chứng minh

| Điều kiện | Điều cần xác nhận |
| --- | --- |
| Không rò rỉ | Tài nguyên được đóng hoặc trả lại khi scope kết thúc |
| Đóng đúng owner | Chỉ thành phần chịu trách nhiệm mới đóng tài nguyên |
| Đúng thứ tự | Tài nguyên phụ thuộc được đóng trước tài nguyên mà nó cần dùng |
| Giữ exception gốc | Lỗi trong công việc không bị lỗi cleanup che mất |
| Không bỏ sót cleanup | Một lần đóng lỗi không ngăn các tài nguyên còn lại được đóng |
| Trạng thái rõ ràng | Sau khi đóng, handle không bị tiếp tục sử dụng ngoài hợp đồng |
| Có thể quan sát | Kiểm thử hoặc metrics phát hiện được cleanup thất bại |

### 1.2. Xác định resource nào thuộc phạm vi đóng

Trước khi kiểm thử, cần xác định chính xác tài nguyên được tạo hoặc mượn ở đâu. Ví dụ, khi gọi `DataSource.getConnection()`, caller sở hữu vòng đời của handle `Connection` được mượn và phải gọi `close()`. Nếu connection đến từ pool, thao tác đó thường trả handle về pool; pool vẫn sở hữu connection vật lý.

Ngược lại, caller không được tự đóng `DataSource` nếu nó chỉ được inject từ application container. Kiểm thử phải xác minh đúng đối tượng được quản lý đóng, tránh nhầm việc đóng một handle với việc shutdown owner cấp cao hơn.

## 2. `try-with-resources` bảo đảm điều gì?

Java hỗ trợ `try-with-resources` từ Java 7. Cú pháp này nhận các biến tài nguyên có kiểu triển khai `AutoCloseable` hoặc `Closeable`, rồi tự gọi `close()` khi rời khỏi khối `try`.

```java
try (InputStream input = Files.newInputStream(path)) {
    return input.readAllBytes();
}
```

Khi thân khối lệnh kết thúc, Java gọi `input.close()`, kể cả khi `readAllBytes()` ném exception hoặc câu lệnh `return` được thực hiện. Caller không cần tự viết một `finally` chỉ để đóng stream.

`InputStream.readAllBytes()` có từ Java 9; cú pháp `try-with-resources` có từ Java 7. Với Java 7 hoặc 8, có thể thay thao tác đọc bằng vòng lặp dùng một mảng byte trung gian mà vẫn giữ nguyên cơ chế đóng.

### 2.1. Thứ tự khởi tạo và đóng

Khi khai báo nhiều tài nguyên trong cùng một `try`, Java khởi tạo chúng theo thứ tự từ trái sang phải và đóng theo thứ tự ngược lại.

```java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
```

`InputStream.transferTo()` cũng có từ Java 9. Điểm cần kiểm chứng ở đây là thứ tự khởi tạo và đóng, độc lập với cách copy dữ liệu.

Thứ tự là:

1. Mở `input`.
2. Mở `output`.
3. Chạy thân khối lệnh.
4. Đóng `output`.
5. Đóng `input`.

Thứ tự đóng ngược giúp tài nguyên phụ thuộc được đóng trước. Nếu `output` cần `input` để hoàn tất thao tác, việc đóng output trước input thường là thứ tự phù hợp.

### 2.2. Khởi tạo tài nguyên thứ hai thất bại

Nếu `input` được mở thành công nhưng `output` không mở được, thân khối lệnh không chạy. Java vẫn đóng `input` đã khởi tạo thành công.

Đây là một trường hợp rất quan trọng khi kiểm chứng. Nếu chỉ kiểm thử exception trong thân `try`, có thể bỏ sót rò rỉ xảy ra khi một phần quá trình khởi tạo thất bại.

### 2.3. `return`, `break` và `continue`

Các câu lệnh chuyển luồng điều khiển ra khỏi khối `try` vẫn kích hoạt việc đóng tài nguyên.

```java
static byte[] readFirstNonEmpty(Path path) throws IOException {
    try (InputStream input = Files.newInputStream(path)) {
        byte[] data = input.readAllBytes();
        if (data.length == 0) {
            return new byte[0];
        }
        return data;
    }
}
```

Dù có `return` ở bất kỳ nhánh nào, `close()` vẫn chạy trước khi phương thức trả kết quả. Kiểm thử nên có ít nhất một trường hợp thoát sớm nếu logic thực tế có các nhánh như vậy.

### 2.4. Dùng biến tài nguyên đã có

Từ Java 9, biến đã được khai báo là `final` hoặc effectively final có thể được tham chiếu trực tiếp trong phần khai báo tài nguyên:

```java
InputStream input = Files.newInputStream(path);
try (input) {
    return input.readAllBytes();
}
```

Phạm vi ownership vẫn cần rõ. Sau khi khối `try` kết thúc, stream đã đóng; code không được tiếp tục sử dụng biến `input` như thể nó còn mở.

## 3. Exception gốc và suppressed exception

Một trong những lý do quan trọng để ưu tiên `try-with-resources` là cách Java xử lý khi cả thân khối lệnh và `close()` đều ném exception.

Giả sử thao tác đọc ném `IOException`, rồi `close()` cũng ném `IOException`. Lỗi đọc là exception chính được ném ra cho caller. Lỗi đóng được gắn vào exception chính dưới dạng suppressed exception.

```java
try (InputStream input = openInput()) {
    readData(input); // Ném IOException: lỗi chính
} // close() cũng ném IOException: suppressed
```

Caller có thể đọc các lỗi phụ bằng `getSuppressed()`:

```java
try {
    processFile(path);
} catch (IOException primary) {
    logger.error("Không xử lý được file", primary);
    for (Throwable suppressed : primary.getSuppressed()) {
        logger.warn("Lỗi khi đóng tài nguyên", suppressed);
    }
    throw primary;
}
```

Không nên chỉ log exception chính rồi bỏ qua suppressed exception nếu mục tiêu là điều tra lỗi cleanup. Stack trace thông thường của Java cũng hiển thị phần suppressed, nhưng hệ thống log hoặc telemetry cần được cấu hình để giữ thông tin đó.

### 3.1. Bảng hành vi exception

| Thân `try` | `close()` | Kết quả quan sát |
| --- | --- | --- |
| Thành công | Thành công | Khối lệnh hoàn tất bình thường |
| Ném `E1` | Thành công | `E1` được ném ra |
| Thành công | Ném `E2` | `E2` được ném ra |
| Ném `E1` | Ném `E2` | `E1` là exception chính, `E2` là suppressed |
| Ném `E1` | Nhiều close cùng lỗi | `E1` chính; các lỗi close được gắn suppressed theo thứ tự phát sinh |
| Khởi tạo resource sau ném `E1` | Đóng resource đã khởi tạo trước đó ném `E2` | `E1` là exception chính, `E2` là suppressed |

Nếu có nhiều tài nguyên, Java đóng chúng theo thứ tự ngược. Nếu thân khối lệnh đã ném exception, các exception từ từng lần đóng được thêm vào danh sách suppressed của exception chính. Nếu thân khối lệnh thành công nhưng nhiều lần đóng thất bại, exception từ lần đóng đầu tiên được ném ra và các lỗi đóng tiếp theo được thêm suppressed vào exception đó.

### 3.2. Không nhầm suppressed với cause

`getCause()` trả về nguyên nhân được gắn vào exception theo cơ chế wrapping. `getSuppressed()` trả về các lỗi phụ xảy ra trong quá trình xử lý hoặc cleanup. Đây là hai quan hệ khác nhau.

Khi kiểm thử, cần xác nhận lỗi cleanup nằm trong suppressed list, không chỉ kiểm tra `getCause()`. Nếu code bắt exception rồi bọc exception mới, phải quyết định có giữ exception gốc làm cause và có bảo toàn suppressed list hay không.

## 4. `AutoCloseable` và `Closeable`

`AutoCloseable` là hợp đồng tổng quát cho đối tượng có thao tác kết thúc vòng đời bằng `close()`. Phương thức `close()` của interface này khai báo có thể ném `Exception`.

`Closeable` mở rộng `AutoCloseable` và thu hẹp kiểu exception của `close()` thành `IOException`. Hợp đồng `Closeable` cũng quy định rằng nếu đối tượng đã đóng thì gọi `close()` lần nữa không có tác dụng.

| Đặc điểm | `AutoCloseable` | `Closeable` |
| --- | --- | --- |
| Mục đích | Tài nguyên cần cleanup nói chung | Tài nguyên I/O |
| Kiểu lỗi khai báo | `Exception` | `IOException` |
| Gọi đóng lặp | Không tự bảo đảm idempotent; implementation nên cân nhắc hỗ trợ | Hợp đồng quy định đóng lặp không có tác dụng |
| Dùng với try-with-resources | Có | Có |
| Ví dụ | JDBC `Connection`, executor wrapper, resource scope | `InputStream`, `OutputStream`, `Reader`, `Writer`, `Channel` |

Khi tự thiết kế API, nên khai báo exception cụ thể thay vì để `close()` ném `Exception` nếu có thể. Điều này giúp caller xử lý đúng loại lỗi và tránh bắt exception quá rộng.

Một implementation `AutoCloseable` nên cân nhắc làm `close()` idempotent để dễ quản lý ở nhiều tầng, nhưng điều đó không thay thế việc xác định owner. Nếu đóng lặp không an toàn do semantics của tài nguyên nền, hợp đồng phải giới hạn nơi được gọi.

## 5. Vì sao `finally` thủ công dễ làm mất lỗi?

Mẫu sau có thể che exception xảy ra trong thân khối lệnh:

```java
InputStream input = openInput();
try {
    readData(input);
} finally {
    input.close();
}
```

Nếu `readData()` ném `IOException A` và `close()` ném `IOException B`, exception `B` từ `finally` có thể thay thế exception `A` đang được truyền ra. Người gọi chỉ nhìn thấy lỗi đóng và mất lỗi đọc ban đầu.

Nếu phải cleanup thủ công, cần giữ exception chính và thêm lỗi cleanup làm suppressed. Tuy nhiên, với tài nguyên phù hợp `AutoCloseable`, `try-with-resources` là cách đơn giản và ít sai sót hơn.

### 5.1. Mẫu thủ công giữ exception chính

```java
InputStream input = openInput();
Throwable primary = null;
try {
    readData(input);
} catch (Throwable failure) {
    primary = failure;
    throw failure;
} finally {
    if (primary == null) {
        input.close();
    } else {
        try {
            input.close();
        } catch (Throwable closeFailure) {
            primary.addSuppressed(closeFailure);
        }
    }
}
```

Đây là ví dụ để giải thích semantics, không phải mẫu mặc định nên chép vào mọi codebase. Việc bắt `Throwable` cần được cân nhắc vì bao gồm cả `Error`; nếu tự triển khai cleanup thủ công, phải bảo đảm không nuốt lỗi nghiêm trọng và không làm sai hợp đồng exception của phương thức. Ưu tiên `try-with-resources` để compiler tạo logic tương đương.

### 5.2. Những lỗi thường gặp khi viết `finally`

- Gọi `close()` mà không kiểm tra tài nguyên có được tạo thành công hay chưa.
- Đóng một tài nguyên chưa được caller chuyển ownership.
- Chỉ đóng tài nguyên đầu tiên trong khi có nhiều tài nguyên đã được mở.
- Để exception từ `close()` che exception chính.
- Ghi log rồi bỏ qua cleanup failure mà không có metric hoặc thông tin vận hành.
- Gọi close hai lần ở cả nhánh `catch` và `finally`.

Nếu có nhiều tài nguyên cần đóng thủ công, mỗi tài nguyên phải được bảo vệ riêng để lỗi đóng một tài nguyên không ngăn cleanup các tài nguyên còn lại. Cấu trúc `try-with-resources` thường giải quyết điều này rõ ràng hơn.

## 6. Nhiều tài nguyên và lỗi khởi tạo từng phần

Một khối `try` có thể quản lý nhiều tài nguyên. Ví dụ, thao tác copy cần stream đầu vào và stream đầu ra:

```java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
```

Các trường hợp cần kiểm chứng:

1. Mở input lỗi: không có tài nguyên nào cần đóng.
2. Mở input thành công, mở output lỗi: input phải được đóng.
3. Cả hai mở thành công, copy lỗi: output rồi input đều phải đóng.
4. Copy thành công, output close lỗi: input vẫn phải được đóng.
5. Copy lỗi và cả hai close lỗi: lỗi copy là chính, lỗi close được giữ dưới dạng suppressed.

### 6.1. Kiểm tra thứ tự đóng

Thứ tự đóng thường quan trọng khi tài nguyên có quan hệ phụ thuộc. Ví dụ, một writer có thể flush vào stream nền khi đóng. Nếu stream nền bị đóng trước writer, thao tác flush có thể thất bại.

Đặt các tài nguyên trong thứ tự khai báo sao cho thứ tự đóng ngược lại đáp ứng quan hệ phụ thuộc. Nếu thứ tự phức tạp hơn, dùng các khối `try-with-resources` lồng nhau hoặc một resource scope có thứ tự cleanup rõ ràng.

### 6.2. Khởi tạo tài nguyên phụ thuộc

Đôi khi tài nguyên thứ hai được tạo dựa trên tài nguyên thứ nhất. Nếu khởi tạo thứ hai thất bại, tài nguyên thứ nhất vẫn phải được đóng.

```java
try (Socket socket = new Socket(host, port);
     InputStream input = socket.getInputStream();
     OutputStream output = socket.getOutputStream()) {
    exchange(input, output);
}
```

Nếu lấy `InputStream` hoặc `OutputStream` thất bại sau khi socket đã mở, try-with-resources đóng các tài nguyên đã khởi tạo thành công. Cần xác định API của tài nguyên con có thực sự sở hữu socket hay chỉ là view của socket; tránh đóng cùng tài nguyên vật lý theo nhiều đường không phối hợp.

## 7. Kiểm thử cleanup bằng resource giả có thể quan sát

Kiểm thử đường đóng cần biết `close()` đã được gọi bao nhiêu lần, theo thứ tự nào và có ném exception hay không. Cách đơn giản là tạo một resource giả có bộ đếm và cấu hình lỗi.

```java
final class TrackingResource implements AutoCloseable {
    private final String name;
    private final List<String> events;
    private final RuntimeException closeFailure;
    private boolean closed;

    TrackingResource(
            String name,
            List<String> events,
            RuntimeException closeFailure) {
        this.name = name;
        this.events = events;
        this.closeFailure = closeFailure;
    }

    @Override
    public void close() {
        events.add("close:" + name);
        closed = true;
        if (closeFailure != null) {
            throw closeFailure;
        }
    }

    boolean isClosed() {
        return closed;
    }
}
```

Resource giả này cho phép kiểm tra hành vi đóng mà không cần tạo file, socket hoặc kết nối thật. Trong test thực tế, nên giữ lại tham chiếu đến từng resource để xác nhận trạng thái sau khi khối `try` kết thúc.

### 7.1. Kiểm thử đóng khi thân khối lệnh ném exception

Ví dụ dùng JUnit 5:

```java
@Test
void closesResourceWhenBodyThrows() {
    List<String> events = new ArrayList<>();
    TrackingResource resource =
            new TrackingResource("input", events, null);

    IllegalStateException thrown = assertThrows(
            IllegalStateException.class,
            () -> {
                try (resource) {
                    throw new IllegalStateException("processing failed");
                }
            });

    assertEquals("processing failed", thrown.getMessage());
    assertTrue(resource.isClosed());
    assertEquals(List.of("close:input"), events);
}
```

Test chứng minh exception trong thân `try` không bỏ qua cleanup. Nếu resource đã được khai báo trước đó, cú pháp `try (resource)` yêu cầu biến effectively final hoặc final.

### 7.2. Kiểm thử giữ exception chính và suppressed exception

```java
@Test
void keepsBodyFailureAndSuppressesCloseFailure() {
    List<String> events = new ArrayList<>();
    IOException closeFailure = new IOException("close failed");
    TrackingIoResource resource =
            new TrackingIoResource(events, closeFailure);

    IOException thrown = assertThrows(
            IOException.class,
            () -> {
                try (resource) {
                    throw new IOException("read failed");
                }
            });

    assertEquals("read failed", thrown.getMessage());
    assertEquals(1, thrown.getSuppressed().length);
    assertSame(closeFailure, thrown.getSuppressed()[0]);
    assertTrue(resource.isClosed());
}
```

Trong ví dụ này, `TrackingIoResource` là resource giả tương tự nhưng triển khai `AutoCloseable` hoặc `Closeable` và ném đúng `IOException` đã được truyền vào. Test cần dùng cùng instance exception để `assertSame` xác nhận suppressed exception chính là lỗi do `close()` tạo ra.

Một implementation tối thiểu của resource giả này:

```java
final class TrackingIoResource implements AutoCloseable {
    private final List<String> events;
    private final IOException closeFailure;
    private boolean closed;

    TrackingIoResource(List<String> events, IOException closeFailure) {
        this.events = events;
        this.closeFailure = closeFailure;
    }

    @Override
    public void close() throws IOException {
        events.add("close:input");
        closed = true;
        if (closeFailure != null) {
            throw closeFailure;
        }
    }

    boolean isClosed() {
        return closed;
    }
}
```

### 7.3. Kiểm thử khi chỉ có lỗi đóng

Khi thân khối lệnh thành công, exception từ `close()` phải được truyền ra caller:

```java
@Test
void propagatesCloseFailureWhenBodySucceeds() {
    List<String> events = new ArrayList<>();
    IOException closeFailure = new IOException("close failed");
    TrackingIoResource resource =
            new TrackingIoResource(events, closeFailure);

    IOException thrown = assertThrows(
            IOException.class,
            () -> {
                try (resource) {
                    events.add("body");
                }
            });

    assertSame(closeFailure, thrown);
    assertTrue(resource.isClosed());
    assertEquals(List.of("body", "close:input"), events);
}
```

### 7.4. Kiểm thử lỗi khi khởi tạo tài nguyên thứ hai

Có thể dùng factory giả để buộc bước mở thứ hai thất bại:

```java
@Test
void closesFirstResourceWhenSecondInitializationFails() {
    List<String> events = new ArrayList<>();
    TrackingResource first =
            new TrackingResource("first", events, null);

    IOException thrown = assertThrows(
            IOException.class,
            () -> {
                try (first;
                     TrackingResource second =
                             throwOpenFailure()) {
                    fail("body must not run");
                }
            });

    assertEquals("second open failed", thrown.getMessage());
    assertTrue(first.isClosed());
    assertEquals(List.of("close:first"), events);
}
```

`throwOpenFailure()` là factory giả ném `IOException` trước khi trả về resource thứ hai. Test này xác nhận resource đầu tiên được đóng khi quá trình khởi tạo chưa hoàn tất. Không nên chỉ mock toàn bộ khối try; cần để Java thực thi cơ chế try-with-resources thật.

Helper dùng trong test:

```java
static TrackingResource throwOpenFailure() throws IOException {
    throw new IOException("second open failed");
}
```

### 7.5. Kiểm thử thứ tự đóng và nhiều lỗi đóng

```java
@Test
void closesInReverseOrder() {
    List<String> events = new ArrayList<>();
    TrackingResource first =
            new TrackingResource("first", events, null);
    TrackingResource second =
            new TrackingResource("second", events, null);

    try (first; second) {
        events.add("body");
    }

    assertEquals(
            List.of("body", "close:second", "close:first"),
            events);
}
```

Khi kiểm tra nhiều lỗi đóng, cần xác nhận lỗi từ lần close đầu tiên theo thứ tự ngược là exception được ném ra nếu thân khối lệnh thành công; các lỗi close sau đó là suppressed. Nếu thân khối lệnh đã ném lỗi, tất cả lỗi close được thêm vào exception thân khối lệnh.

## 8. Kiểm thử `finally` và các đường thoát khác

Nếu code cũ đang dùng `finally`, cần có test mô tả hành vi hiện tại trước khi refactor sang try-with-resources. Điều này giúp phát hiện thay đổi semantics về exception hoặc thứ tự cleanup.

Các tình huống nên kiểm tra:

- Thân khối lệnh hoàn tất bình thường.
- Thân khối lệnh ném checked exception.
- Thân khối lệnh ném unchecked exception.
- Có `return` trước cuối khối lệnh.
- Có nhánh `break` hoặc `continue` trong vòng lặp sử dụng resource.
- Một bước khởi tạo sau thất bại.
- Một hoặc nhiều thao tác close thất bại.

Không nhất thiết cần viết test riêng cho mọi câu lệnh nếu compiler đã bảo đảm semantics của try-with-resources. Hãy tập trung vào các nhánh có logic ứng dụng, factory có thể lỗi, cleanup có thể lỗi hoặc thứ tự đóng có ý nghĩa.

## 9. Kiểm chứng resource wrapper và pool

Một wrapper có thể triển khai `AutoCloseable` nhưng chỉ ủy quyền việc đóng cho tài nguyên bên trong. Khi test, cần xác định đang kiểm tra wrapper, lease hay tài nguyên vật lý.

Ví dụ với connection pool:

1. Mượn connection từ pool.
2. Chạy thao tác thành công hoặc ném exception.
3. Đóng connection handle trong try-with-resources.
4. Xác nhận active count giảm và connection được trả về pool hoặc bị evict nếu lỗi.
5. Xác nhận pool vẫn hoạt động và có thể cấp connection cho borrower khác.

Không nên chỉ xác nhận `Connection.close()` được gọi. Cần xác nhận hiệu ứng đúng theo hợp đồng pool. Một connection proxy có thể đánh dấu handle đã đóng nhưng connection vật lý vẫn ở trạng thái idle.

Với buffer pool hoặc reference-counted buffer, kiểm tra số reference sau mọi nhánh. Một lỗi ở pipeline stage không được làm thiếu release hoặc release hai lần. Với resource có thể bị hủy, cần xác nhận borrower không thể truy cập buffer sau khi lease hết hiệu lực.

## 10. Kiểm thử cleanup bất đồng bộ

Trong async code, cleanup thường gắn với thời điểm task thực sự kết thúc, không phải lúc phương thức gửi task trả về. Các nhánh cần quan tâm gồm:

- Task được nhận và hoàn thành thành công.
- Task được nhận nhưng ném exception.
- Executor từ chối task.
- Task bị cancel trước khi bắt đầu.
- Task bị cancel khi đang chạy.
- Deadline hết hạn trong lúc đang chờ I/O.
- Executor shutdown khi task còn đang giữ resource.

### 10.1. Executor từ chối task

Nếu caller tạo resource rồi submit task, nhưng executor từ chối task, task sẽ không chạy để đóng resource. Thành phần gửi phải giữ trách nhiệm cleanup.

```java
InputStream input = openInput();
try {
    executor.execute(() -> {
        try (input) {
            process(input);
        } catch (IOException e) {
            reportFailure(e);
        }
    });
} catch (RejectedExecutionException rejected) {
    try {
        input.close();
    } catch (IOException closeFailure) {
        rejected.addSuppressed(closeFailure);
    }
    throw rejected;
}
```

Đoạn mã minh họa việc giữ exception rejection làm lỗi chính và thêm lỗi đóng thành suppressed. Trong hệ thống thực tế, cần bảo đảm resource không bị đóng đồng thời bởi một task đã được nhận. Với executor chuẩn, nếu `execute()` trả về bình thường, task đã được nhận; nếu ném `RejectedExecutionException`, task không được nhận theo hợp đồng rejection handler phù hợp. Một rejection handler tùy biến không nên âm thầm bỏ task nếu caller vẫn kỳ vọng task chịu trách nhiệm cleanup.

### 10.2. Cancellation khi task đang chạy

`Future.cancel(true)` yêu cầu interrupt thread đang thực hiện nếu task đã chạy. Nó không bảo đảm mọi I/O hoặc native call dừng tức thì. Resource cần được đóng ở `finally` của task khi task thực sự thoát khỏi phần sử dụng.

Test cancellation nên dùng latch để biết task đã bắt đầu và đang giữ resource, sau đó cancel và xác nhận:

- Task quan sát interruption hoặc cơ chế cancellation của API.
- Task thoát khỏi vùng sử dụng.
- `close()` được gọi đúng theo hợp đồng.
- Caller nhận trạng thái cancellation.
- Không có task khác dùng resource sau khi nó đã đóng.

Nếu API thiết kế để đóng resource từ thread hủy nhằm làm I/O đang chặn thoát ra, cần kiểm tra hành vi đó được hỗ trợ bởi loại resource cụ thể và tránh double close ngoài hợp đồng.

## 11. Kiểm tra shutdown và cleanup theo lifecycle

Tài nguyên ở application scope thường được đóng khi ứng dụng dừng. Kiểm thử shutdown cần xác nhận trình tự và thời hạn, đặc biệt khi có request hoặc task đang chạy.

Một trình tự thường gặp:

1. Ngừng nhận công việc mới.
2. Ngừng cấp lease mới từ pool.
3. Chờ công việc đang chạy hoàn tất trong thời hạn cho phép.
4. Yêu cầu hủy công việc còn lại theo chính sách.
5. Đóng resource do component sở hữu.
6. Đóng pool, client và executor theo quan hệ phụ thuộc.
7. Ghi nhận cleanup failure và số resource còn mở.

Test nên xác nhận một dependency dùng chung không bị component borrower đóng nhầm. Ví dụ, service nhận `Executor` qua constructor không nên gọi `shutdown()` nếu nó không sở hữu executor đó.

Shutdown hook của JVM chỉ nên là lớp bảo vệ cho một số tình huống dừng tiến trình. Không nên dùng shutdown hook thay thế lifecycle quản lý tường minh của framework hoặc application. Hook cũng không được bảo đảm chạy khi tiến trình bị kill cưỡng bức hoặc máy chủ mất điện.

## 12. Checklist kiểm chứng đường đóng

Trước khi review hoặc phát hành một API quản lý tài nguyên, có thể dùng checklist sau:

### Vòng đời bình thường

- [ ] Tài nguyên được đóng khi thân khối lệnh hoàn tất.
- [ ] Tài nguyên được đóng khi có `return`, `break` hoặc `continue`.
- [ ] Nhiều tài nguyên được đóng theo thứ tự ngược với thứ tự khởi tạo.
- [ ] Tài nguyên đã mở được đóng khi khởi tạo tài nguyên tiếp theo thất bại.

### Đường đi exception

- [ ] Exception từ thân khối lệnh vẫn là exception chính khi close cũng lỗi.
- [ ] Close failure được giữ trong `getSuppressed()`.
- [ ] Khi thân khối lệnh thành công nhưng close lỗi, close failure được truyền ra.
- [ ] Lỗi đóng một resource không ngăn đóng các resource còn lại.
- [ ] Không có `finally` hoặc catch block che mất exception gốc.

### Pool và wrapper

- [ ] Đóng handle trả tài nguyên về đúng owner/pool.
- [ ] Pool không bị shutdown khi borrower chỉ trả lease.
- [ ] Tài nguyên được reset hoặc evict trước khi cấp lại.
- [ ] Active lease và resource vật lý được phân biệt trong assertion/metrics.

### Async và shutdown

- [ ] Task bị từ chối không làm resource bị bỏ quên.
- [ ] Task lỗi hoặc bị cancel vẫn cleanup theo hợp đồng.
- [ ] Resource còn sống trong toàn bộ thời gian task sử dụng.
- [ ] Shutdown có giới hạn thời gian và đóng đúng thứ tự.
- [ ] Dependency được inject không bị đóng nhầm nếu component không sở hữu nó.

### Chất lượng kiểm thử

- [ ] Dùng resource giả có thể quan sát close count, thứ tự và lỗi.
- [ ] Có kiểm thử cho lỗi trong thân, lỗi khởi tạo và lỗi close.
- [ ] Kiểm thử suppressed exception thay vì chỉ kiểm tra exception chính.
- [ ] Kiểm thử nhiều resource và các trường hợp cạnh tranh khi API hỗ trợ đồng thời.
- [ ] Test không phụ thuộc vào `sleep()` hoặc timing ngẫu nhiên.

## 13. Quy trình review và điều tra lỗi cleanup

Khi phát hiện resource leak hoặc lỗi đóng, hãy đi theo trình tự có thể kiểm chứng:

1. Xác định loại resource và owner vật lý.
2. Tìm nơi resource được tạo hoặc acquire.
3. Liệt kê tất cả đường thoát khỏi phạm vi sử dụng: success, exception, timeout, rejection, cancellation và shutdown.
4. Xác định thao tác release tương ứng và thứ tự đóng.
5. Kiểm tra liệu cleanup failure có che exception chính hoặc bị bỏ qua không.
6. Viết test tái hiện từng đường đi quan trọng bằng resource giả hoặc test double.
7. Kiểm tra hiệu ứng ở tầng owner: pool active count, descriptor, socket, thread hoặc native memory.
8. Chạy lại test và quan sát chỉ số sau nhiều chu kỳ acquire/use/release.

Nếu số lượng resource không trở về mức nền, phân biệt resource đang active, idle được pool giữ hợp lệ và resource thực sự bị mất tham chiếu quản lý. Không kết luận rò rỉ chỉ từ việc bộ nhớ tiến trình không giảm ngay; GC, allocator và pool có thể giữ vùng nhớ để tái sử dụng.

## 14. Nguyên tắc thực hành

- Dùng `try-with-resources` cho tài nguyên triển khai `AutoCloseable` hoặc `Closeable` có vòng đời xác định.
- Khai báo resource theo thứ tự sao cho thứ tự đóng ngược đáp ứng quan hệ phụ thuộc.
- Kiểm tra cả lỗi trong thân `try`, lỗi khởi tạo tài nguyên và lỗi trong `close()`.
- Bảo toàn exception chính và đọc suppressed exception khi điều tra cleanup failure.
- Tránh `finally` thủ công nếu có thể dùng try-with-resources; nếu bắt buộc, phải giữ exception gốc.
- Phân biệt `AutoCloseable` và `Closeable`, đồng thời công bố rõ semantics của `close()`.
- Với pool, xác nhận đóng lease trả resource về pool và không đóng owner vật lý.
- Với async, xử lý rejection, cancellation, timeout và shutdown để luôn có bên chịu trách nhiệm cleanup.
- Dùng resource giả có thể quan sát để kiểm thử close count, thứ tự, trạng thái và exception.
- Theo dõi hiệu ứng cleanup ở tầng hệ thống bằng active lease, pool metrics, file descriptor, socket, thread và native memory.

Một đường đóng tài nguyên chỉ đáng tin cậy khi được chứng minh trong cả điều kiện thành công và thất bại. `try-with-resources` cung cấp nền tảng tốt cho việc đó, còn kiểm thử cần xác nhận thứ tự đóng, exception chính, suppressed exception và hiệu ứng ở owner thực sự. Khi các nhánh khởi tạo, sử dụng, lỗi và shutdown đều có kiểm chứng, ứng dụng sẽ giảm nguy cơ rò rỉ và dễ điều tra hơn khi cleanup gặp sự cố.
