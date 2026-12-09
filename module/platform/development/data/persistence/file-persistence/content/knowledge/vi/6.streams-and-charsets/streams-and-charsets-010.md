# Xử lý lỗi khi đóng luồng mà vẫn giữ nguyên nguyên nhân chính

Đóng một stream là một phần của thao tác I/O, không chỉ là bước dọn dẹp. Khi đóng `BufferedWriter`, Java có thể phải đẩy các byte còn nằm trong buffer xuống stream bên dưới; thao tác đó có thể thất bại. `InputStream`, `OutputStream`, reader, writer và channel cũng có thể báo lỗi khi giải phóng tài nguyên. Nếu phần xử lý dữ liệu đã ném ngoại lệ rồi thao tác `close()` tiếp tục thất bại, ứng dụng cần giữ được cả hai thông tin.

Java cung cấp *try-with-resources* để xử lý trường hợp này. Ngoại lệ phát sinh trong thân `try` được giữ làm nguyên nhân chính; ngoại lệ phát sinh khi đóng tài nguyên được gắn vào ngoại lệ chính dưới dạng **suppressed exception**. Nếu thân `try` không có lỗi, lỗi đóng tài nguyên sẽ được ném ra như ngoại lệ chính. Cơ chế này giúp chẩn đoán đầy đủ mà không làm mất lỗi ban đầu.

Bài học thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`, tập trung vào stream, charset và độ tin cậy khi ghi dữ liệu bền vững. Các ví dụ dùng Java 7 trở lên vì try-with-resources và suppressed exceptions được giới thiệu từ Java 7. Một số ví dụ dùng `Path.of` hoặc `Files.readString` thì yêu cầu Java 11 trở lên.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vì sao thao tác đóng stream có thể phát sinh lỗi.
- Phân biệt ngoại lệ chính với ngoại lệ bị suppressed.
- Dùng try-with-resources để bảo toàn nguyên nhân chính khi `close()` thất bại.
- Hiểu thứ tự đóng khi có nhiều tài nguyên và cách Java xử lý nhiều lỗi đóng.
- Đọc suppressed exceptions khi ghi log, chuyển đổi hoặc xử lý ngoại lệ.
- Tránh các mẫu `finally` làm che khuất lỗi ban đầu.

## 1. Vì sao `close()` có thể thất bại?

Một stream thường có nhiều lớp bao quanh nhau. Ví dụ, `BufferedWriter` giữ ký tự trong buffer; khi `close()` được gọi, nó phải hoàn tất việc ghi dữ liệu đã đệm và đóng writer bên dưới. Nếu đĩa đầy, thiết bị gặp lỗi, kết nối filesystem bị ngắt hoặc provider từ chối thao tác, quá trình đóng có thể ném `IOException`.

Một số trường hợp thực tế:

- `BufferedWriter.close()` đẩy phần dữ liệu còn lại xuống `OutputStreamWriter` nhưng thao tác ghi thất bại.
- `OutputStream.close()` gặp lỗi thiết bị hoặc lỗi filesystem khi hoàn tất ghi.
- `InputStream.close()` báo lỗi khi provider giải phóng tài nguyên.
- `FileChannel.close()` có thể báo lỗi I/O khi đóng channel.
- Một tài nguyên tùy biến triển khai `AutoCloseable.close()` và phát hiện lỗi khi flush, commit hoặc trả khóa.

`AutoCloseable` là abstraction chung cho tài nguyên có thể đóng; `Closeable` kế thừa `AutoCloseable` và thường dùng `IOException` cho lỗi đóng. Try-with-resources xử lý cả hai loại. Với tài nguyên tùy biến, hãy khai báo kiểu ngoại lệ đóng phù hợp để tầng gọi biết nhóm lỗi có thể xảy ra.

Vì vậy, không nên bỏ qua lỗi đóng. Với luồng ghi, lỗi ở giai đoạn đóng có thể cho biết dữ liệu cuối cùng chưa được ghi thành công. `close()` thành công cũng không tự chứng minh dữ liệu đã bền vững qua mất điện; yêu cầu durability còn liên quan đến `FileChannel.force`, filesystem và thiết bị lưu trữ.

## 2. Lỗi bị che khuất trong `finally`

Một mẫu dễ mắc lỗi là tự đóng tài nguyên trong `finally`:

```java
BufferedReader reader = null;
try {
    reader = Files.newBufferedReader(path, StandardCharsets.UTF_8);
    process(reader);
} finally {
    if (reader != null) {
        reader.close();
    }
}
```

Giả sử `process(reader)` ném `IOException("Không phân tích được bản ghi")`, sau đó `reader.close()` cũng ném `IOException("Không đóng được tệp")`. Ngoại lệ phát sinh trong `finally` có thể thay thế ngoại lệ ban đầu trên đường thoát khỏi phương thức. Người gọi chỉ nhìn thấy lỗi đóng và mất dấu lỗi phân tích đã khiến thao tác thất bại trước đó.

Vấn đề này cũng xuất hiện khi dùng nhiều tài nguyên hoặc khi một khối `finally` thực hiện nhiều thao tác dọn dẹp. Nếu thao tác dọn dẹp sau cùng ném lỗi, nó có thể che lỗi trước đó.

Không nên giải quyết bằng cách bỏ qua mọi lỗi trong `finally`:

```java
finally {
    try {
        if (reader != null) {
            reader.close();
        }
    } catch (IOException ignored) {
        // Không làm vậy: lỗi đóng bị mất hoàn toàn.
    }
}
```

Lỗi đóng có thể quan trọng đối với tính toàn vẹn dữ liệu. Cần giữ lại nó và đồng thời bảo toàn ngoại lệ đã xảy ra trước đó.

## 3. Try-with-resources giữ nguyên ngoại lệ chính

Try-with-resources tự động đóng các đối tượng triển khai `AutoCloseable`. Nếu phần thân `try` ném ngoại lệ và `close()` cũng ném ngoại lệ, Java giữ ngoại lệ từ thân `try` làm ngoại lệ chính, rồi gắn lỗi đóng vào danh sách suppressed của ngoại lệ chính.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

void importFile(Path path) throws IOException {
    try (var reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
        String line;
        while ((line = reader.readLine()) != null) {
            processRecord(line);
        }
    }
}
```

Nếu `processRecord` ném `IOException` và `reader.close()` cũng thất bại, ngoại lệ từ `processRecord` vẫn là ngoại lệ được ném ra. Lỗi đóng được lưu trong `getSuppressed()` của ngoại lệ đó.

### Ví dụ quan sát suppressed exception

Để thấy rõ hành vi, ta dùng một tài nguyên minh họa mà cả thao tác xử lý và thao tác đóng đều có thể thất bại:

```java
import java.io.IOException;

final class DemoResource implements AutoCloseable {
    void process() throws IOException {
        throw new IOException("Lỗi chính khi xử lý dữ liệu");
    }

    @Override
    public void close() throws IOException {
        throw new IOException("Lỗi phụ khi đóng tài nguyên");
    }
}

void demonstrateSuppressed() {
    try (DemoResource resource = new DemoResource()) {
        resource.process();
    } catch (IOException primary) {
        System.out.println("Ngoại lệ chính: " + primary.getMessage());

        for (Throwable suppressed : primary.getSuppressed()) {
            System.out.println("Ngoại lệ bị suppressed: "
                    + suppressed.getMessage());
        }
    }
}
```

Kết quả có dạng:

```text
Ngoại lệ chính: Lỗi chính khi xử lý dữ liệu
Ngoại lệ bị suppressed: Lỗi phụ khi đóng tài nguyên
```

`getSuppressed()` trả về mảng các `Throwable` đã bị suppressed. Phương thức này có từ Java 7. Các suppressed exceptions không phải là `cause` của ngoại lệ chính: `getCause()` và `getSuppressed()` biểu diễn hai quan hệ khác nhau.

## 4. Khi thân `try` không có lỗi

Nếu xử lý dữ liệu kết thúc bình thường nhưng `close()` thất bại, không có ngoại lệ chính nào từ thân `try` để bảo toàn. Khi đó, ngoại lệ đóng được ném ra như ngoại lệ chính:

```java
try (DemoResource resource = new DemoResource()) {
    System.out.println("Xử lý thành công");
} catch (IOException closeFailure) {
    System.err.println("Đóng tài nguyên thất bại: "
            + closeFailure.getMessage());
}
```

Trong ví dụ này, `process()` không được gọi, nên chỉ `close()` ném lỗi. Ngoại lệ đóng không nằm trong danh sách suppressed của một ngoại lệ khác; nó chính là ngoại lệ được bắt.

Điều này đặc biệt quan trọng với writer: thân `try` có thể đã gọi `write()` mà chưa gặp lỗi, nhưng `close()` thất bại khi flush phần dữ liệu còn đệm. Ứng dụng phải xem thao tác ghi là thất bại và không báo thành công chỉ vì các lệnh `write()` trước đó đã trả về bình thường.

## 5. Nhiều tài nguyên được đóng theo thứ tự ngược

Khi khai báo nhiều tài nguyên trong một câu lệnh try-with-resources, Java đóng chúng theo thứ tự ngược với thứ tự khởi tạo. Tài nguyên được khai báo cuối cùng sẽ được đóng trước.

```java
try (var input = Files.newInputStream(source);
     var output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
```

Trình tự đóng là `output` trước, rồi đến `input`. Điều này hữu ích khi tài nguyên sau phụ thuộc vào tài nguyên trước trong quá trình sử dụng, ví dụ writer bao ngoài stream hoặc một tài nguyên được tạo dựa trên tài nguyên khác.

Nếu thân `try` ném ngoại lệ:

1. Ngoại lệ từ thân `try` là ngoại lệ chính.
2. Java gọi `close()` trên `output`; nếu lỗi, thêm lỗi đó vào suppressed list.
3. Java gọi `close()` trên `input`; nếu lỗi, thêm tiếp lỗi đó vào suppressed list.
4. Ngoại lệ chính được ném ra cùng danh sách lỗi đóng theo thứ tự các thao tác đóng.

Nếu thân `try` kết thúc bình thường nhưng cả hai lần đóng đều thất bại, lỗi đóng `output` xảy ra trước và trở thành ngoại lệ chính; lỗi đóng `input` được suppressed trên lỗi đóng `output`.

### Minh họa nhiều lỗi đóng

```java
import java.io.IOException;

final class NamedResource implements AutoCloseable {
    private final String name;

    NamedResource(String name) {
        this.name = name;
    }

    @Override
    public void close() throws IOException {
        throw new IOException("Không đóng được " + name);
    }
}

void demonstrateSeveralCloseFailures() {
    try (NamedResource first = new NamedResource("first");
         NamedResource second = new NamedResource("second")) {
        throw new IOException("Lỗi trong thân try");
    } catch (IOException primary) {
        System.out.println(primary.getMessage());
        for (Throwable suppressed : primary.getSuppressed()) {
            System.out.println(suppressed.getMessage());
        }
    }
}
```

Trong trường hợp này, `second` đóng trước `first`. Vì thân `try` đã ném lỗi, cả hai lỗi đóng được gắn vào ngoại lệ chính theo thứ tự `second`, rồi `first`.

## 6. Tài nguyên được khởi tạo từng bước

Các biểu thức khởi tạo tài nguyên trong phần `try (...)` được đánh giá từ trái sang phải. Nếu một lần khởi tạo thất bại, các tài nguyên đã khởi tạo thành công trước đó vẫn được đóng.

Ví dụ:

```java
try (var input = Files.newInputStream(source);
     var output = Files.newOutputStream(target)) {
    copy(input, output);
}
```

Nếu mở `input` thành công nhưng mở `output` thất bại, Java vẫn đóng `input`. Nếu thao tác đóng `input` cũng thất bại, lỗi đóng được suppressed trên ngoại lệ phát sinh khi khởi tạo `output`. Điều này giúp không rò rỉ tài nguyên đã mở trước khi một bước khởi tạo tiếp theo thất bại.

Tài nguyên có thể được khai báo trực tiếp trong phần resource specification. Từ Java 9, cũng có thể dùng một biến đã được khai báo trước đó nếu biến đó là `final` hoặc effectively final:

```java
var input = Files.newInputStream(source);
try (input) {
    process(input);
}
```

Với mã cần chạy trên Java 7 hoặc Java 8, khai báo biến tài nguyên ngay trong `try (...)` là cách tương thích rộng hơn.

## 7. Đọc suppressed exceptions khi xử lý và ghi log

Khi bắt ngoại lệ chính, hãy ghi nhận cả suppressed exceptions. `Throwable.printStackTrace()` mặc định hiển thị các ngoại lệ bị suppressed. Tuy nhiên, một số logger hoặc hệ thống giám sát chỉ hiển thị message/cause ở mức nông; khi đó cần kiểm tra `getSuppressed()` một cách rõ ràng.

```java
try (var reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    process(reader);
} catch (IOException primary) {
    logger.error("Không xử lý được tệp {}", path, primary);

    for (Throwable closeFailure : primary.getSuppressed()) {
        logger.warn("Có lỗi khi đóng tài nguyên của tệp {}", path,
                closeFailure);
    }

    throw primary;
}
```

`logger` là logger của ứng dụng. Nếu logger đã in toàn bộ stack trace gồm suppressed exceptions, không cần ghi cùng lỗi hai lần; hãy xác minh cách logger đang cấu hình hiển thị `Throwable`.

### Phân biệt cause và suppressed

| Quan hệ | Ý nghĩa | Cách truy cập |
|---|---|---|
| Cause | Một ngoại lệ khác giải thích vì sao ngoại lệ hiện tại được tạo hoặc ném ra | `getCause()` |
| Suppressed | Lỗi phụ xảy ra trong khi một ngoại lệ khác đã là lỗi chính, thường là lỗi đóng tài nguyên | `getSuppressed()` |

Ví dụ, nếu tầng lưu trữ chuyển lỗi I/O sang ngoại lệ miền nghiệp vụ:

```java
try {
    readAndValidate(path);
} catch (IOException primary) {
    throw new RecordStoreException("Không đọc được bản ghi", primary);
}
```

Các suppressed exceptions vẫn gắn với `primary`, và có thể truy cập qua `RecordStoreException.getCause().getSuppressed()`. Khi bọc ngoại lệ, hãy giữ nguyên cause. Không tạo ngoại lệ mới chỉ chứa message vì như vậy sẽ làm mất thông tin lỗi gốc và các suppressed exceptions của nó.

## 8. Tự quản lý đóng tài nguyên khi không thể dùng try-with-resources

Với tài nguyên triển khai `AutoCloseable`, ưu tiên try-with-resources. Chỉ dùng quy trình đóng thủ công khi có lý do cụ thể khiến tài nguyên không thể đặt trực tiếp trong resource specification.

Nếu buộc phải đóng thủ công, quy tắc là:

- Ghi nhớ ngoại lệ đầu tiên đã xảy ra trong quá trình xử lý.
- Thử đóng tài nguyên trong mọi trường hợp.
- Nếu đã có ngoại lệ chính, thêm lỗi đóng vào suppressed list và giữ nguyên ngoại lệ chính.
- Nếu chưa có lỗi trước đó, để lỗi đóng trở thành lỗi được ném ra.
- Không tự suppressed một ngoại lệ lên chính nó.

Mẫu sau minh họa quy tắc đó; nó dùng `throws Throwable` để thể hiện đầy đủ cả lỗi checked, unchecked và `Error`, nên không phải chữ ký thường dùng cho API nghiệp vụ:

```java
void processManually(AutoCloseable resource) throws Throwable {
    Throwable primary = null;
    try {
        performWork();
    } catch (Throwable failure) {
        primary = failure;
        throw failure;
    } finally {
        if (primary == null) {
            resource.close();
        } else {
            try {
                resource.close();
            } catch (Throwable closeFailure) {
                if (closeFailure != primary) {
                    primary.addSuppressed(closeFailure);
                }
            }
        }
    }
}
```

`performWork()` là phương thức nghiệp vụ minh họa. Đoạn mã trên cho thấy logic bảo toàn ngoại lệ, nhưng dễ sai khi có nhiều tài nguyên, nhiều nhánh return hoặc nhiều bước cleanup. Try-with-resources đã triển khai logic này và xử lý thứ tự đóng, vì vậy nên dùng nó trong mã thông thường.

## 9. Các tình huống cần chú ý với luồng ghi

### Writer có buffer

`BufferedWriter.write()` có thể chỉ ghi vào buffer Java. Lỗi thiết bị hoặc filesystem có thể chỉ xuất hiện khi buffer được flush hoặc khi writer đóng. Do đó, chỉ đánh giá ghi thành công sau khi khối try-with-resources kết thúc bình thường.

```java
try (var writer = Files.newBufferedWriter(
        path, StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING)) {
    writer.write("record=1001");
    writer.newLine();
}
// Chỉ đến đây khi write và close đều hoàn tất bình thường.
```

Nếu `write()` ném lỗi và `close()` tiếp tục ném lỗi, lỗi `write()` vẫn là lỗi chính và lỗi đóng được suppressed. Nếu `write()` thành công nhưng `close()` thất bại khi flush, lỗi đóng được ném ra và khối lệnh sau `try` không được thực hiện.

### Flush không thay thế close hoặc force

`flush()` đẩy dữ liệu khỏi buffer của writer/stream xuống lớp bên dưới. Nó không giải phóng handle và không bảo đảm dữ liệu đã bền vững trên thiết bị. `close()` hoàn tất và giải phóng tài nguyên; `FileChannel.force(true)` là API yêu cầu đồng bộ nội dung cùng metadata của tệp theo khả năng provider. Các mức bảo đảm này khác nhau.

### Không báo thành công trước khi đóng xong

Tránh cập nhật trạng thái nghiệp vụ thành `COMPLETED`, gửi thông báo thành công hoặc công bố tệp mới trước khi tài nguyên ghi đã đóng thành công. Nếu close thất bại, thao tác ghi chưa thể được coi là hoàn tất. Với quy trình ghi nguyên tử, hãy chỉ công bố tệp tạm sau khi ghi, đóng/force và kiểm tra theo chính sách đã định.

## 10. Những lỗi thường gặp

### Đóng trong `finally` mà không giữ lỗi chính

Lỗi đóng có thể che lỗi trong thân `try`. Dùng try-with-resources hoặc triển khai đầy đủ quy tắc suppressed khi thật sự cần quản lý thủ công.

### Bắt lỗi đóng rồi bỏ qua

Điều này có thể che giấu việc buffer chưa được ghi hết hoặc tài nguyên chưa được giải phóng. Chỉ bỏ qua khi chính sách nghiệp vụ đã đánh giá rõ hậu quả và có ghi nhận phù hợp.

### Chỉ kiểm tra `getCause()`

Lỗi đóng trong try-with-resources thường nằm trong `getSuppressed()`, không phải `getCause()`. Khi điều tra, kiểm tra cả hai quan hệ.

### Cho rằng lỗi đóng luôn là suppressed

Nếu thân `try` kết thúc bình thường, lỗi đóng là ngoại lệ chính. Nó chỉ bị suppressed khi đã có một ngoại lệ chính khác đang được truyền ra.

### Không biết thứ tự đóng nhiều tài nguyên

Tài nguyên đóng theo thứ tự ngược với thứ tự khai báo. Điều này ảnh hưởng đến thứ tự và vị trí của suppressed exceptions.

### Tạo ngoại lệ mới nhưng bỏ cause

Chỉ giữ message làm mất stack trace, kiểu lỗi và suppressed exceptions ban đầu. Khi bọc lỗi, truyền ngoại lệ gốc vào constructor nhận `cause`.

## 11. Quy trình kiểm thử lỗi đóng

Không nên chỉ kiểm thử trường hợp đọc/ghi thành công. Tạo một tài nguyên giả triển khai `AutoCloseable` để chủ động làm `close()` thất bại, từ đó xác minh cách chương trình giữ lỗi.

Các ca kiểm thử nên có:

1. Thân `try` thành công, `close()` thành công: không có ngoại lệ.
2. Thân `try` thất bại, `close()` thành công: ngoại lệ thân `try` được ném ra.
3. Thân `try` thành công, `close()` thất bại: ngoại lệ đóng được ném ra làm lỗi chính.
4. Thân `try` thất bại, `close()` thất bại: lỗi thân `try` là chính, lỗi đóng nằm trong `getSuppressed()`.
5. Nhiều tài nguyên cùng thất bại khi đóng: xác minh thứ tự đóng và thứ tự suppressed.
6. Khởi tạo tài nguyên thứ hai thất bại: xác minh tài nguyên thứ nhất vẫn được đóng và lỗi đóng được suppressed trên lỗi khởi tạo.
7. Writer có buffer gặp lỗi khi flush/close: xác minh ứng dụng không báo ghi thành công.
8. Ngoại lệ được bọc ở tầng lưu trữ: xác minh cause và suppressed vẫn có thể truy xuất.

Với kiểm thử tích hợp, có thể dùng filesystem giả lập lỗi hoặc môi trường thử nghiệm có quota/thiết bị riêng để quan sát lỗi I/O thật. Không cố gây lỗi bằng cách làm hỏng dữ liệu production. Ghi nhận cả ngoại lệ chính, cause, suppressed list và thứ tự đóng.

## 12. Nguyên tắc thực hành

- Xem `close()` là một phần của thao tác I/O; nó có thể thất bại.
- Ưu tiên try-with-resources cho mọi tài nguyên triển khai `AutoCloseable`.
- Khi thân `try` và `close()` cùng lỗi, ngoại lệ thân `try` được giữ làm chính, lỗi đóng được suppressed.
- Khi thân `try` thành công nhưng `close()` lỗi, lỗi đóng là ngoại lệ chính.
- Nhiều tài nguyên được đóng theo thứ tự ngược với thứ tự khai báo.
- Kiểm tra `getSuppressed()` khi chẩn đoán lỗi; phân biệt nó với `getCause()`.
- Khi bọc ngoại lệ, giữ nguyên cause để không làm mất suppressed exceptions của lỗi gốc.
- Không báo hoàn tất thao tác ghi trước khi việc đóng tài nguyên ghi kết thúc thành công.

## Bài tập thực hành

Tạo lớp `FailingCloseResource` triển khai `AutoCloseable`. Cho phương thức `process()` có thể ném `IOException`, và cho `close()` có thể ném một `IOException` khác. Viết bốn ca kiểm thử tương ứng với hai thao tác thành công/thất bại. Xác minh ngoại lệ nào là chính và nội dung `getSuppressed()` trong từng ca.

Tiếp theo, tạo hai tài nguyên có tên khác nhau, khai báo chúng trong một try-with-resources và làm cả hai `close()` thất bại. Xác minh thứ tự đóng và thứ tự suppressed. Thử để khởi tạo tài nguyên thứ hai thất bại để xác nhận tài nguyên thứ nhất vẫn được đóng.

Cuối cùng, dùng `BufferedWriter` ghi một tệp tạm và thiết kế lớp lưu trữ chỉ báo thành công sau khi try-with-resources kết thúc bình thường. Viết kiểm thử để đảm bảo lỗi trong `write()` không bị lỗi `close()` che khuất, đồng thời lỗi chỉ xuất hiện lúc đóng cũng khiến thao tác được báo thất bại.
