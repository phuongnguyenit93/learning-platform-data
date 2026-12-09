# Ghi đủ nội dung và kiểm tra trước khi công bố

Khi cập nhật một tệp dữ liệu đang được ứng dụng sử dụng, ghi trực tiếp lên tệp đích có thể làm mất bản hợp lệ trước đó nếu tiến trình dừng giữa chừng. Ví dụ, ứng dụng mở `settings.json` với chế độ cắt nội dung cũ, ghi được một nửa JSON rồi gặp lỗi. Lần khởi động tiếp theo không còn cấu hình cũ để đọc, trong khi cấu hình mới cũng chưa hoàn chỉnh.

Một cách thiết kế an toàn hơn là tách việc tạo dữ liệu mới khỏi việc công bố dữ liệu đó. Ứng dụng ghi vào một tệp tạm, hoàn tất và đồng bộ nội dung, kiểm tra dữ liệu đã ghi, rồi mới thay thế tên tệp đang được sử dụng. Quy trình này thường được gọi là **safe replace** hoặc **write-then-publish**.

Trong module lưu trữ bền vững bằng tệp trong Java, quy trình này kết hợp `Path`, `Files`, `FileChannel`, `ByteBuffer`, checksum, `force` và thao tác di chuyển nguyên tử. Mục tiêu là để người đọc nhìn thấy một phiên bản dữ liệu đã được kiểm tra, đồng thời giữ khả năng phục hồi khi quá trình chuẩn bị thất bại.

## 1. Tách chuẩn bị dữ liệu khỏi công bố dữ liệu

Giả sử ứng dụng đang có tệp `data/settings.json` chứa cấu hình hợp lệ. Khi cập nhật, không nên mở trực tiếp tệp này bằng `TRUNCATE_EXISTING`. Thay vào đó, hãy thực hiện theo các giai đoạn:

1. **Prepare:** tạo biểu diễn dữ liệu mới và kiểm tra các điều kiện nghiệp vụ trước khi ghi.
2. **Stage:** tạo một tệp tạm riêng, tốt nhất trong cùng thư mục với tệp đích, rồi ghi toàn bộ byte mới vào đó.
3. **Flush:** gọi `FileChannel.force(true)` nếu yêu cầu độ bền cần yêu cầu hệ điều hành đồng bộ nội dung và metadata của tệp.
4. **Validate:** đóng kênh ghi, mở lại tệp tạm và xác minh kích thước, checksum, cú pháp định dạng và bất biến nghiệp vụ.
5. **Publish:** thay thế tệp đích bằng thao tác di chuyển nguyên tử nếu provider hỗ trợ.
6. **Reconcile:** xử lý tệp tạm còn sót lại, trạng thái không rõ sau crash và việc dọn phiên bản cũ theo chính sách.

```mermaid
flowchart TD
    A[Bắt đầu cập nhật] --> B[Chuẩn bị và tuần tự hóa dữ liệu]
    B --> C[Tạo tệp tạm cạnh tệp đích]
    C --> D[Ghi hết byte]
    D --> E[force và đóng kênh]
    E --> F[Đọc lại và kiểm tra tệp tạm]
    F --> G{Dữ liệu hợp lệ?}
    G -- Không --> H[Giữ nguyên tệp đích, dọn hoặc cách ly tệp tạm]
    G -- Có --> I[Atomic move sang tên đích]
    I --> J{Publish thành công?}
    J -- Không --> K[Báo lỗi, giữ bản cũ và xử lý trạng thái tạm]
    J -- Có --> L[Phiên bản mới được công bố]
```

Điểm quan trọng là tên tệp đích chỉ được thay đổi sau khi dữ liệu mới đã được ghi đầy đủ và kiểm tra. Tệp tạm là nơi chứa trạng thái chưa công bố; tệp đích là tên mà reader dùng để tìm phiên bản hiện hành.

## 2. Vì sao ghi trực tiếp dễ làm mất dữ liệu?

Giả sử tệp cũ chứa 10 KB. Ứng dụng mở tệp với `CREATE`, `TRUNCATE_EXISTING`, `WRITE`, làm kích thước tệp về 0 rồi bắt đầu ghi nội dung mới. Nếu chỉ ghi được 4 KB trước khi hết dung lượng hoặc tiến trình bị dừng, tệp đích còn 4 KB dữ liệu mới không hoàn chỉnh. Bản cũ đã bị xóa ngay từ đầu.

| Thời điểm lỗi | Ghi trực tiếp lên đích | Ghi vào tệp tạm rồi publish |
|---|---|---|
| Trước khi ghi byte | Tệp đích có thể đã bị truncate | Tệp đích cũ vẫn còn |
| Giữa lúc ghi | Tệp đích chứa nội dung mới một phần | Tệp đích cũ vẫn còn; tệp tạm có thể dở dang |
| Sau khi ghi xong nhưng dữ liệu chưa được kiểm tra | Nội dung mới đã nằm ở tên đích dù có thể sai định dạng | Tệp tạm chưa được công bố |
| Kiểm tra dữ liệu thất bại | Bản cũ có thể đã mất | Có thể bỏ tệp tạm và tiếp tục dùng bản cũ |
| Publish thành công | Tên đích trỏ tới dữ liệu mới | Tên đích trỏ tới dữ liệu mới đã được chuẩn bị |

Safe replace không tự sửa được dữ liệu nguồn đã hỏng, nhưng tạo ra một ranh giới rõ ràng giữa phiên bản đang dùng và phiên bản đang chuẩn bị.

## 3. Tạo tệp tạm cùng thư mục với tệp đích

Tệp tạm nên nằm trong cùng thư mục với tệp đích. Cách này thường đặt hai tệp trên cùng file store và tăng khả năng thay tên bằng một thao tác rename nguyên tử. Nếu tạo tệp tạm trong thư mục tạm chung của hệ điều hành, thư mục đó có thể nằm trên volume khác; khi di chuyển sang thư mục đích, provider có thể phải copy rồi xóa, hoặc từ chối `ATOMIC_MOVE`.

Java NIO có thể tạo tệp tạm bằng `Files.createTempFile`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static Path createSiblingTempFile(Path target) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();
    if (parent == null) {
        throw new IOException("Target must have a parent directory");
    }

    Files.createDirectories(parent);
    String prefix = "." + absoluteTarget.getFileName() + ".";
    return Files.createTempFile(parent, prefix, ".pending");
}
```

`createTempFile` tạo một tên duy nhất và tạo tệp ngay trong thư mục được chỉ định. Prefix có dấu chấm giúp tệp tạm ít gây nhầm với dữ liệu chính khi liệt kê thư mục; phần mở rộng `.pending` giúp công cụ phục hồi nhận diện trạng thái chưa công bố.

Không tự tạo tên tạm chỉ bằng timestamp hoặc bộ đếm trong bộ nhớ rồi giả định tên đó chưa tồn tại. Dùng API tạo tệp mới để tránh hai writer vô tình dùng cùng tên. Nếu thư mục đích do người dùng không tin cậy sửa được, cần bảo vệ thư mục và quyền truy cập; tên ngẫu nhiên không thay thế kiểm soát quyền.

## 4. Ghi đầy đủ byte vào tệp tạm

`FileChannel.write` có thể ghi ít byte hơn số byte còn lại trong `ByteBuffer`. Vì vậy cần lặp cho tới khi buffer hết dữ liệu. Với tệp thường ở chế độ blocking, nếu một lần gọi không tạo tiến triển trong khi buffer còn byte, nên báo lỗi thay vì lặp vô hạn.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFully(FileChannel channel, ByteBuffer source) throws IOException {
    while (source.hasRemaining()) {
        int count = channel.write(source);
        if (count == 0) {
            throw new IOException("File write made no progress");
        }
    }
}
```

Sau khi buffer được ghi hết, gọi `force(true)` khi cần yêu cầu hệ điều hành đồng bộ nội dung và metadata của tệp:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeTempAndForce(Path temporary, byte[] content) throws IOException {
    try (FileChannel channel = FileChannel.open(
            temporary,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        writeFully(channel, ByteBuffer.wrap(content));
        channel.force(true);
    }
}
```

Đóng `FileChannel` trước khi validate và move giúp giải phóng handle ghi. Điều này cũng quan trọng trên các nền tảng có quy tắc chia sẻ tệp chặt hơn, nơi một tệp đang mở có thể không được đổi tên hoặc thay thế.

`force(true)` yêu cầu đồng bộ nội dung và metadata của tệp qua hệ điều hành. Nó không đảm bảo tuyệt đối rằng mọi thiết bị, bộ điều khiển hoặc tầng ảo hóa đã lưu dữ liệu vào môi trường vật lý ổn định; mức bảo đảm cuối cùng phụ thuộc nền tảng và phần cứng. Nó cũng không tự đồng bộ metadata của thư mục chứa tệp.

## 5. Kiểm tra tệp tạm trước khi công bố

Không nên coi việc ghi đủ số byte là bằng chứng dữ liệu hợp lệ. Trước khi publish, hãy mở lại tệp tạm và kiểm tra theo hợp đồng định dạng.

Các lớp kiểm tra có thể gồm:

- **Kích thước:** tệp có đúng số byte mong đợi hoặc nằm trong giới hạn cho phép không?
- **Checksum hoặc hash:** byte đọc lại có trùng với nội dung đã chuẩn bị không?
- **Định dạng:** JSON, CSV, XML hoặc cấu trúc nhị phân có parse được không?
- **Phiên bản:** header và version có được hỗ trợ không?
- **Ngữ nghĩa:** trường bắt buộc, miền giá trị và các bất biến nghiệp vụ có hợp lệ không?
- **Liên kết dữ liệu:** ID hoặc tham chiếu tới bản ghi khác có tồn tại và nhất quán không?

Ví dụ kiểm tra SHA-256 của nội dung đã ghi:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;

static byte[] sha256(byte[] bytes) {
    try {
        return MessageDigest.getInstance("SHA-256").digest(bytes);
    } catch (NoSuchAlgorithmException impossible) {
        throw new IllegalStateException("SHA-256 is unavailable", impossible);
    }
}

static byte[] sha256(Path path) throws IOException {
    try {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream input = Files.newInputStream(path)) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) {
                digest.update(buffer, 0, count);
            }
        }
        return digest.digest();
    } catch (NoSuchAlgorithmException impossible) {
        throw new IllegalStateException("SHA-256 is unavailable", impossible);
    }
}

static void verifyBytes(Path temporary, byte[] expected) throws IOException {
    if (Files.size(temporary) != expected.length) {
        throw new IOException("Unexpected staged file size");
    }
    if (!Arrays.equals(sha256(expected), sha256(temporary))) {
        throw new IOException("Staged file checksum mismatch");
    }
}
```

Checksum ở đây giúp phát hiện nội dung tệp tạm khác với byte đã chuẩn bị. SHA-256 không phải chữ ký xác thực nguồn gốc và không ngăn một tác nhân có quyền sửa cả dữ liệu lẫn hash mong đợi. Nếu cần chống sửa đổi có chủ ý, phải dùng MAC hoặc chữ ký số với khóa được bảo vệ.

Với payload lớn, không giữ toàn bộ nội dung trong một `byte[]`. Hãy tính hash trong lúc stream dữ liệu vào tệp tạm, rồi đọc lại tệp để xác minh. Bộ nhớ dùng cho mỗi lần đọc nên được giới hạn và parser phải có giới hạn kích thước bản ghi.

### Kiểm tra ngữ nghĩa

Giả sử tệp chứa một snapshot người dùng. Sau khi checksum đúng, ứng dụng vẫn cần parse và xác nhận:

- Phiên bản định dạng được hỗ trợ.
- Số lượng bản ghi không vượt giới hạn.
- ID không trùng.
- Mọi tham chiếu cần thiết đều hợp lệ.
- Các trường số nằm trong miền cho phép.
- Tổng và quan hệ giữa các trường thỏa bất biến nghiệp vụ.

Chỉ khi toàn bộ kiểm tra cần thiết hoàn tất, tệp tạm mới đủ điều kiện được công bố.

## 6. Publish bằng `ATOMIC_MOVE`

Sau khi tệp tạm đã được ghi, force, đóng và validate, ứng dụng có thể di chuyển tệp đó sang tên đích:

```java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void publishAtomically(Path temporary, Path target) throws IOException {
    try {
        Files.move(temporary, target, StandardCopyOption.ATOMIC_MOVE);
    } catch (AtomicMoveNotSupportedException unsupported) {
        throw new IOException(
            "The file store does not support the required atomic move", unsupported);
    }
}
```

`ATOMIC_MOVE` yêu cầu thao tác di chuyển được thực hiện nguyên tử theo khả năng của provider. Đặt tệp tạm cùng thư mục với đích giúp tránh vượt qua ranh giới file store. Tuy nhiên, Java không bảo đảm mọi provider đều hỗ trợ atomic move; ứng dụng cần xử lý `AtomicMoveNotSupportedException`.

Khi chỉ định `ATOMIC_MOVE`, các tùy chọn di chuyển khác bị bỏ qua theo hợp đồng API. Nếu tệp đích đã tồn tại, việc provider thay thế hay từ chối thay thế là hành vi phụ thuộc implementation. Vì thế, cần kiểm thử chính xác hành vi replace trên hệ điều hành và file store triển khai. Không nên cho rằng thêm `REPLACE_EXISTING` luôn buộc provider thay thế đích khi `ATOMIC_MOVE` được dùng.

Nếu tính nguyên tử là yêu cầu bắt buộc, không tự động fallback sang copy rồi delete và vẫn báo thành công. Copy có thể để lộ tệp đích mới chỉ được ghi một phần. Hãy báo lỗi, giữ tệp đích cũ và áp dụng phương án triển khai khác đã được thiết kế, chẳng hạn lưu phiên bản bất biến rồi đổi một manifest nhỏ.

## 7. Ví dụ ghép quy trình write, validate và publish

Đoạn mã sau thể hiện cấu trúc tổng thể. Hàm validator được truyền từ lớp biết định dạng cụ thể để kiểm tra nội dung tệp tạm.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

@FunctionalInterface
interface StagedFileValidator {
    void validate(Path stagedFile) throws IOException;
}

static void safeReplace(
        Path target,
        byte[] content,
        StagedFileValidator validator) throws IOException {
    if (target == null || content == null || validator == null) {
        throw new IllegalArgumentException("Target, content and validator are required");
    }

    Path destination = target.toAbsolutePath().normalize();
    Path parent = destination.getParent();
    if (parent == null) {
        throw new IOException("Target must have a parent directory");
    }
    Files.createDirectories(parent);

    Path temporary = Files.createTempFile(
        parent,
        "." + destination.getFileName() + ".",
        ".pending"
    );
    boolean published = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                int count = channel.write(buffer);
                if (count == 0) {
                    throw new IOException("File write made no progress");
                }
            }
            channel.force(true);
        }

        if (Files.size(temporary) != content.length) {
            throw new IOException("Staged file size does not match expected size");
        }
        validator.validate(temporary);

        try {
            Files.move(temporary, destination, StandardCopyOption.ATOMIC_MOVE);
            published = true;
        } catch (AtomicMoveNotSupportedException unsupported) {
            throw new IOException("Atomic replace is not supported", unsupported);
        }
    } catch (IOException | RuntimeException failure) {
        if (!published) {
            try {
                Files.deleteIfExists(temporary);
            } catch (IOException cleanupFailure) {
                failure.addSuppressed(cleanupFailure);
            }
        }
        throw failure;
    }
}
```

Hàm trên minh họa quy trình với payload nằm trong `byte[]`, phù hợp dữ liệu nhỏ có giới hạn. Với tệp lớn, thay phần ghi bằng streaming và tính checksum theo từng chunk. Validator nên đọc lại tệp tạm bằng parser strict và kiểm tra các bất biến cần thiết.

Ví dụ gọi:

```java
safeReplace(
    Path.of("data", "settings.json"),
    serializedSettings,
    staged -> {
        if (Files.size(staged) > 1_000_000) {
            throw new IOException("Settings file is too large");
        }
        validateSettingsJson(staged); // parser và kiểm tra nghiệp vụ của ứng dụng
    }
);
```

`validateSettingsJson` là hàm của ứng dụng, chịu trách nhiệm parse JSON, kiểm tra version, trường bắt buộc và miền giá trị. Nếu validation ném lỗi, tệp đích chưa được publish; tệp tạm sẽ được dọn nếu có thể. Nếu dọn tệp tạm cũng lỗi, lỗi dọn được đính kèm dưới dạng suppressed exception để caller không mất nguyên nhân ban đầu.

Ví dụ vẫn cần chính sách khi target đã tồn tại mà provider không cho phép atomic replacement. Đây là điều cần kiểm tra trên môi trường thật; không thể suy ra chỉ từ việc code chạy trên máy phát triển.

## 8. Điều gì xảy ra khi có crash ở từng giai đoạn?

Thiết kế safe replace cần mô tả trạng thái còn lại trên đĩa nếu tiến trình dừng tại mỗi điểm:

| Điểm dừng | Tệp đích | Tệp tạm | Hành động khi khởi động lại |
|---|---|---|---|
| Trước khi tạo tệp tạm | Bản cũ | Không có | Tiếp tục dùng bản cũ |
| Trong lúc ghi tệp tạm | Bản cũ | Có thể thiếu byte | Nhận diện và dọn hoặc cách ly tệp tạm |
| Sau khi ghi nhưng trước force | Bản cũ | Nội dung có thể chưa bền vững | Không công bố; kiểm tra hoặc dọn tệp tạm |
| Sau force nhưng trước validate | Bản cũ | Nội dung đã được yêu cầu đồng bộ | Chạy lại validation hoặc dọn theo chính sách |
| Validation thất bại | Bản cũ | Tệp mới không hợp lệ | Giữ bản cũ, ghi nhận lỗi và dọn/cách ly tệp tạm |
| Trước atomic move | Bản cũ | Bản mới hợp lệ nhưng chưa công bố | Dùng bản cũ; có thể tiếp tục hoặc dọn bản tạm theo journal |
| Sau atomic move | Tên đích trỏ tới bản mới nếu thao tác đã hoàn tất | Tên tạm không còn | Xác minh phiên bản hiện hành khi khởi động |
| Sau move nhưng trước đồng bộ metadata thư mục | Kết quả sau mất điện phụ thuộc nền tảng | Không còn tên tạm nếu rename đã tồn tại | Kiểm tra manifest/version và phục hồi nếu cần |

Một atomic move giúp reader không nhìn thấy trạng thái rename nửa chừng theo bảo đảm của provider. Nó không tự bảo đảm rename đã bền vững sau mất điện. Để đạt yêu cầu durability, cần hiểu cả đồng bộ nội dung tệp lẫn metadata của thư mục chứa tên tệp.

## 9. Đồng bộ thư mục và giới hạn portability

`FileChannel.force(true)` trên tệp yêu cầu đồng bộ nội dung và metadata của tệp. Sau khi rename, tên tệp và entry thư mục đã thay đổi. Trên một số hệ thống Unix, để tăng độ bền của thay đổi tên sau mất điện, người ta còn đồng bộ thư mục cha. Java NIO không cung cấp một cơ chế đồng bộ thư mục portable được bảo đảm trên mọi provider và hệ điều hành.

Một số môi trường cho phép mở thư mục bằng `FileChannel` rồi gọi `force(true)`, nhưng hành vi đó không được hỗ trợ đồng nhất ở mọi nền tảng. Có thể nhận `IOException` hoặc `UnsupportedOperationException`. Nếu yêu cầu durability sau mất điện là bắt buộc, cần xác định nền tảng triển khai và dùng API hoặc thư viện phù hợp với nền tảng đó; đồng thời kiểm thử trên filesystem và thiết bị thật.

Phân biệt ba mức bảo đảm:

- **Ghi đủ qua API:** mọi byte đã được tiêu thụ khỏi `ByteBuffer` và không còn pending ở lớp gọi.
- **Yêu cầu đồng bộ tệp:** `force(true)` đã được gọi thành công trên channel của tệp.
- **Bền vững sau crash/mất điện:** phụ thuộc hệ điều hành, hệ thống tệp, đồng bộ metadata thư mục, bộ điều khiển và thiết bị lưu trữ.

Không nên báo “đã lưu bền vững tuyệt đối” chỉ vì vòng lặp write kết thúc hoặc `force(true)` trả về.

## 10. Reader nhìn thấy phiên bản nào?

Khi provider hỗ trợ atomic move, việc thay tên đích được quan sát như một chuyển đổi nguyên tử ở cấp directory entry. Một reader mở đường dẫn trước thời điểm publish có thể vẫn đang đọc handle của tệp cũ; reader mở sau publish sẽ phân giải tên sang tệp mới. Chi tiết handle và chia sẻ tệp khác nhau giữa hệ điều hành.

Trên hệ thống kiểu Unix, reader đã mở tệp cũ thường có thể tiếp tục đọc inode cũ sau khi tên được thay thế. Trên Windows, quy tắc chia sẻ handle có thể khiến thao tác thay thế thất bại nếu reader mở tệp mà không cho phép delete/rename. Vì vậy, cần đóng stream sớm, xác định chính sách reader và kiểm thử trên hệ điều hành triển khai.

Atomic replace không bảo vệ các cấu trúc phụ thuộc ngoài tệp. Nếu ứng dụng đồng thời cập nhật `settings.json` và `settings.idx`, hai lần move riêng lẻ không phải một giao dịch nguyên tử chung. Khi nhiều tệp phải cùng có hiệu lực, hãy dùng manifest/generation, journal hoặc cơ chế lưu trữ có transaction.

## 11. Nhiều writer và khóa cập nhật

Nếu hai tiến trình cùng chạy safe replace cho một target, mỗi tiến trình có thể tạo tệp tạm riêng, ghi và validate thành công. Sau đó cả hai lần lượt move vào cùng tên đích. Kết quả có thể là “last writer wins”; thao tác nguyên tử không ngăn mất cập nhật nghiệp vụ.

Với thao tác read-modify-write, khóa phải bao trùm toàn bộ chu trình:

1. Lấy khóa ổn định cho tài nguyên.
2. Đọc phiên bản hiện hành.
3. Tạo dữ liệu mới từ phiên bản đã đọc.
4. Ghi, force, validate và publish.
5. Giải phóng khóa.

Không nên khóa chính tệp đích rồi thay thế nó, vì sau rename tên đích có thể trỏ tới một đối tượng tệp khác trong khi lock vẫn gắn với handle cũ. Thường dùng một tệp khóa riêng có tên ổn định, ví dụ `settings.lock`, và yêu cầu mọi writer tuân thủ cùng giao thức.

`FileLock` có ngữ nghĩa phụ thuộc nền tảng và file store; trên một số hệ thống khóa mang tính advisory. Trong cùng JVM, khóa chồng lấn có thể gây `OverlappingFileLockException`, nên vẫn cần phối hợp thread bằng `Lock` hoặc cơ chế đồng bộ phù hợp. Nếu ứng dụng có nhiều writer, hãy kiểm thử bằng nhiều tiến trình độc lập trên đúng loại filesystem sẽ triển khai.

## 12. Tệp tạm còn sót lại và quy trình phục hồi

Nếu JVM bị kill, khối `finally` không chạy. Tệp `.pending` có thể còn lại sau crash. Không nên xóa mọi tệp tạm chỉ vì tên có hậu tố `.pending`: có thể một tiến trình khác vẫn đang ghi hoặc validate nó.

Một quy trình phục hồi an toàn có thể:

1. Lấy khóa phục hồi hoặc bảo đảm không có writer đang hoạt động.
2. Đọc manifest/journal nếu ứng dụng có ghi trạng thái giao dịch.
3. Liệt kê tệp tạm theo quy ước tên đã định nghĩa.
4. Kiểm tra tuổi, transaction ID, kích thước, checksum và trạng thái commit.
5. Chỉ xóa tệp chắc chắn chưa được công bố và không còn writer sở hữu.
6. Nếu tệp tạm hợp lệ và journal cho biết có thể tiếp tục commit, thực hiện theo giao thức; nếu không, giữ bản cũ và cách ly tệp tạm.
7. Ghi log kết quả phục hồi để có thể kiểm toán.

Với hệ thống quan trọng, nên lưu transaction ID hoặc generation ID trong nội dung/manifest. Timestamp đơn lẻ không đủ để xác định phiên bản mới nhất vì đồng hồ có thể lệch, timestamp có thể bị sao chép và tệp mới hơn có thể chưa commit.

## 13. Các lỗi cần xử lý rõ ràng

| Lỗi | Tác động | Phản ứng phù hợp |
|---|---|---|
| Hết dung lượng khi ghi tạm | Tệp tạm có thể chưa đủ byte; bản cũ còn nguyên | Dừng publish, dọn/cách ly tệp tạm và báo lỗi |
| `force(true)` thất bại | Không đạt mức đồng bộ yêu cầu | Không publish nếu durability là điều kiện bắt buộc |
| Checksum hoặc parser thất bại | Dữ liệu mới không hợp lệ | Giữ bản cũ, giữ bằng chứng hoặc dọn tệp tạm theo chính sách |
| `AtomicMoveNotSupportedException` | Provider không đáp ứng yêu cầu atomic move | Không âm thầm copy/delete; báo lỗi hoặc dùng kiến trúc thay thế đã kiểm thử |
| Target đã tồn tại và provider từ chối atomic replacement | Không thể publish theo thao tác đã chọn | Giữ bản cũ; chọn chiến lược version/manifest hoặc API nền tảng phù hợp |
| `AccessDeniedException` | Không tạo, ghi hoặc rename được | Kiểm tra quyền thư mục cha, ACL và mount read-only |
| Cleanup tệp tạm thất bại | Rác tạm còn lại | Giữ lỗi cleanup dưới dạng suppressed/log; để recovery xử lý |
| Hai writer cùng publish | Có thể mất cập nhật | Dùng khóa và version check trong toàn bộ read-modify-write |

Không nên bắt mọi `IOException` rồi trả về thành công vì “tệp đích cũ vẫn còn”. Caller cần biết cập nhật chưa được công bố. Đồng thời, nếu lỗi xảy ra quanh thời điểm move hoặc process crash, lần khởi động sau nên xác minh generation/checksum thay vì dựa hoàn toàn vào trạng thái trong bộ nhớ của tiến trình đã chết.

## 14. Kiểm thử quy trình safe replace

Kiểm thử cần xác nhận cả nội dung mới lẫn việc bảo toàn phiên bản cũ:

1. Ghi thành công: tệp đích sau publish chứa đúng nội dung mới.
2. Lỗi giữa lúc ghi: tệp đích cũ vẫn đọc được; tệp tạm được dọn hoặc được recovery nhận diện.
3. Lỗi `force`: không publish dữ liệu mới.
4. Validator từ chối: tệp đích cũ không thay đổi.
5. Atomic move không hỗ trợ: thao tác báo lỗi và không dùng fallback không nguyên tử ngoài chính sách.
6. Target đã tồn tại: xác minh hành vi atomic replacement trên provider triển khai.
7. Reader đang mở: xác minh hành vi trên Windows/Linux hoặc hệ điều hành đích.
8. Hai writer đồng thời: kiểm tra khóa, version conflict và chính sách last-writer-wins nếu được chấp nhận.
9. Crash trước và sau publish: khởi động lại, xác định phiên bản hiện hành bằng generation/checksum.
10. Tệp tạm còn sót: recovery không xóa tệp của writer còn hoạt động.

Một cách kiểm thử hữu ích là tiêm lỗi tại các hook sau khi tạo temp, sau một phần write, sau force, sau validate và ngay trước move. Để kiểm tra mất điện hoặc độ bền phần cứng, kill tiến trình chỉ mô phỏng được một phần; cần môi trường kiểm thử thích hợp cho filesystem và thiết bị.

## 15. Checklist trước khi công bố dữ liệu mới

- Dữ liệu mới đã được tuần tự hóa và kiểm tra đầu vào chưa?
- Tệp tạm có được tạo cùng thư mục/file store với tệp đích không?
- Tên tạm có duy nhất và được tạo bằng API an toàn không?
- Vòng lặp ghi có xử lý partial write và phát hiện zero progress không?
- Kênh ghi đã được `force(true)` theo yêu cầu và đóng trước khi validate chưa?
- Kích thước, checksum, version, cú pháp và bất biến nghiệp vụ đã được kiểm tra chưa?
- Atomic move có được provider hỗ trợ trên môi trường đích không?
- Hành vi khi target đã tồn tại đã được kiểm thử chưa?
- Có khóa ổn định bao phủ toàn bộ read-modify-write nếu có nhiều writer không?
- Có quy trình nhận diện và dọn tệp tạm sau crash không?
- Yêu cầu durability của directory metadata đã được xác định theo nền tảng chưa?
- Có kiểm thử bảo toàn bản cũ khi mọi bước trước publish thất bại không?

## Kết luận

Ghi thay thế an toàn tách dữ liệu mới khỏi phiên bản đang được sử dụng: tạo tệp tạm cạnh đích, ghi đủ byte, force và đóng tệp, xác minh kích thước/checksum/định dạng/ngữ nghĩa, rồi publish bằng atomic move nếu provider hỗ trợ. Quy trình này bảo vệ bản cũ khi bước chuẩn bị hoặc validation thất bại và tạo ranh giới công bố rõ ràng. Tuy nhiên, atomic move không tự giải quyết nhiều writer, giao dịch nhiều tệp hay độ bền metadata thư mục sau mất điện. Các yêu cầu đó cần khóa, manifest/journal, kiểm thử theo nền tảng và quy trình phục hồi riêng.
