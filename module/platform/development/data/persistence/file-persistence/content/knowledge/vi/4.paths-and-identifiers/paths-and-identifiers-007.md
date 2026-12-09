# Xử lý Unicode, chữ hoa chữ thường và ký tự tên tệp

Tên tệp là một phần của giao diện lưu trữ. Cùng một chuỗi Unicode có thể được biểu diễn bằng nhiều dãy code point tương đương; hai tên chỉ khác chữ hoa/chữ thường có thể là hai tệp trên filesystem này nhưng lại trỏ đến cùng một tên trên filesystem khác. Một ký tự hợp lệ trên Linux cũng có thể bị từ chối hoặc được diễn giải đặc biệt trên Windows.

Vì vậy, ứng dụng Java không nên xem tên tệp là một chuỗi tùy ý rồi ghép trực tiếp vào đường dẫn. Cần xác định chính sách tên tệp, chuẩn hóa Unicode nhất quán, quyết định quy tắc phân biệt hoa thường, kiểm tra ký tự và độ dài, phát hiện va chạm trước khi tạo tệp, đồng thời bảo vệ đường dẫn khỏi thoát khỏi thư mục dữ liệu.

## 1. Chuỗi Java và tên tệp Unicode

Java biểu diễn `String` bằng UTF-16. Một ký tự Unicode có thể chiếm một hoặc hai code unit; một ký tự người dùng nhìn thấy cũng có thể được tạo bởi nhiều code point kết hợp.

Ba khái niệm cần phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| UTF-16 code unit | Đơn vị mà `String.length()` đếm. | Ký tự ngoài BMP thường chiếm hai code unit. |
| Unicode code point | Giá trị ký tự trong không gian Unicode. | Emoji có thể là một code point hoặc chuỗi nhiều code point. |
| Grapheme cluster | Đơn vị gần với một ký tự mà người dùng cảm nhận. | Chữ cái cộng dấu kết hợp có thể hiển thị như một ký tự. |

Do đó, `String.length()` không phải số ký tự người dùng nhìn thấy, cũng không phải số byte được lưu trong filesystem. Khi kiểm tra giới hạn tên, cần nói rõ giới hạn được tính theo code unit, code point hay byte sau khi mã hóa. Filesystem còn có thể áp dụng giới hạn riêng cho mỗi thành phần đường dẫn.

### 1.1. Hai cách biểu diễn tương đương

Unicode cho phép một số ký tự có nhiều cách biểu diễn tương đương về mặt chuẩn tắc (canonical equivalence). Ví dụ chữ `é` có thể được biểu diễn bằng:

- Một code point dựng sẵn: `U+00E9` (LATIN SMALL LETTER E WITH ACUTE).
- Hai code point: `U+0065` (LATIN SMALL LETTER E) theo sau bởi `U+0301` (COMBINING ACUTE ACCENT).

Hai chuỗi có thể hiển thị giống nhau nhưng không bằng nhau khi so sánh chuỗi thô bằng `String.equals`. Nếu dùng chúng làm tên tệp, kết quả phụ thuộc filesystem và cách provider xử lý Unicode. Một số filesystem giữ nguyên dạng nhập; một số có quy tắc chuẩn hóa hoặc so sánh tương đương riêng.

### 1.2. Chuẩn hóa NFC và NFD

Java cung cấp `java.text.Normalizer` để chuyển chuỗi về một dạng chuẩn hóa:

```java
import java.text.Normalizer;

String nfc = Normalizer.normalize(input, Normalizer.Form.NFC);
String nfd = Normalizer.normalize(input, Normalizer.Form.NFD);
```

- **NFC** ưu tiên dạng kết hợp chuẩn tắc khi có thể. Đây thường là lựa chọn thực tế cho tên hiển thị và tên được lưu trong metadata ứng dụng.
- **NFD** phân rã ký tự thành các thành phần chuẩn tắc.
- **NFKC/NFKD** còn áp dụng tương đương tương thích (compatibility). Chúng có thể gộp các ký tự có hình thức hoặc ý nghĩa trình bày gần nhau, nên không nên áp dụng tùy tiện lên tên hiển thị hay dữ liệu gốc.

Chuẩn hóa không làm cho mọi ký tự trông giống nhau trở thành một. Ví dụ chữ Latin `a` và chữ Cyrillic `а` là hai code point khác nhau dù hình dạng có thể rất giống. Chuẩn hóa cũng không giải quyết các ký tự điều khiển hướng văn bản, ký tự zero-width hoặc mọi vấn đề giả mạo tên.

### 1.3. Chọn chính sách chuẩn hóa

Nếu ứng dụng cho phép tên Unicode, nên chọn một dạng chuẩn hóa duy nhất cho tên dùng làm khóa nghiệp vụ. Một chính sách phổ biến là:

1. Nhận chuỗi Unicode từ đầu vào.
2. Kiểm tra null và giới hạn kích thước đầu vào trước khi xử lý tốn tài nguyên.
3. Chuẩn hóa sang NFC.
4. Kiểm tra ký tự bị cấm, tên đặc biệt và giới hạn độ dài.
5. Kiểm tra va chạm theo chính sách so sánh của ứng dụng.
6. Chỉ sau đó mới tạo `Path` và thực hiện thao tác filesystem.

Không nên chuẩn hóa tên đang tồn tại bằng cách đổi tên hàng loạt mà không có kế hoạch va chạm và phục hồi. Hai tệp cũ có thể trở thành cùng một tên sau chuẩn hóa. Hãy phát hiện và xử lý xung đột trước khi di chuyển dữ liệu.

## 2. Chữ hoa, chữ thường và quy tắc so sánh

### 2.1. Filesystem có thể phân biệt hoa thường hoặc không

Không có một quy tắc chung cho mọi máy:

| Môi trường thường gặp | Hành vi thường thấy | Lưu ý |
|---|---|---|
| Linux với ext4, XFS và nhiều filesystem Unix | Phân biệt hoa thường. | `Report.txt` và `report.txt` có thể là hai tệp khác nhau. |
| Windows với NTFS mặc định | Thường không phân biệt hoa thường nhưng giữ cách viết hoa đã tạo. | Tính năng case-sensitive có thể được bật cho từng thư mục. |
| macOS với APFS mặc định | Thường không phân biệt hoa thường. | Có thể tạo volume APFS phân biệt hoa thường; quy tắc Unicode cũng cần kiểm tra trên volume thực tế. |
| Filesystem mạng hoặc provider tùy chỉnh | Phụ thuộc máy chủ và provider. | Client Java không thể tự suy ra chính sách chỉ từ tên hệ điều hành. |

Ví dụ `Data.bin` và `data.bin` có thể cùng chỉ đến một đối tượng trên volume không phân biệt hoa thường. Nếu ứng dụng phát triển trên filesystem phân biệt hoa thường rồi triển khai lên môi trường không phân biệt, hai tên từng hợp lệ có thể va chạm.

Filesystem có thể giữ nguyên chữ hoa/chữ thường được nhập nhưng vẫn so sánh theo quy tắc không phân biệt hoa thường. Vì thế “case-preserving” không đồng nghĩa với “case-sensitive”.

### 2.2. Không dùng locale mặc định để tạo khóa tên

Chuyển chữ thường bằng `String.toLowerCase()` không tham số phụ thuộc locale mặc định của tiến trình. Kết quả có thể khác giữa các máy có locale khác nhau. Với khóa văn bản không phụ thuộc ngôn ngữ giao diện, ít nhất hãy dùng `Locale.ROOT`:

```java
import java.util.Locale;

String key = name.toLowerCase(Locale.ROOT);
```

Tuy nhiên, `toLowerCase(Locale.ROOT)` vẫn không phải phép mô phỏng chính xác quy tắc so sánh của mọi filesystem. Unicode case folding và quy tắc so sánh tên của từng filesystem có thể khác nhau; phép đổi chữ thường cũng không giải quyết toàn bộ các trường hợp mở rộng hoặc tương đương Unicode.

`String.equalsIgnoreCase` hữu ích cho một số phép so sánh không phân biệt hoa thường ở tầng ứng dụng, nhưng cũng không phải cam kết rằng hai tên sẽ va chạm trên filesystem đích. Không nên dùng một trong hai API này để khẳng định trước rằng một đường dẫn chắc chắn duy nhất trên mọi nền tảng.

### 2.3. Xác định rõ chính sách định danh

Có ba nhu cầu khác nhau thường bị trộn lẫn:

- **Tên hiển thị:** giữ nguyên cách viết người dùng chọn, có thể chứa Unicode.
- **Khóa nghiệp vụ:** xác định hai tên có được coi là cùng một mục trong ứng dụng hay không.
- **Tên vật lý:** thành phần tên được dùng để tạo tệp trên filesystem.

Với dữ liệu quan trọng, cách an toàn là dùng ID ổn định do ứng dụng sinh ra làm tên vật lý, còn tên Unicode được lưu trong metadata:

```text
data/
  objects/
    2f8a...c91.dat
    90bd...2a4.dat
  metadata/
    2f8a...c91.json
    90bd...2a4.json
```

ID có thể là UUID hoặc một định danh ngẫu nhiên đủ mạnh. Tên hiển thị được lưu như một trường dữ liệu và có thể thay đổi mà không phải đổi tên tệp. Cách này giảm phụ thuộc vào quy tắc Unicode và hoa thường của filesystem, đồng thời tránh việc tên do người dùng cung cấp trở thành một phần trực tiếp của đường dẫn.

Nếu nghiệp vụ bắt buộc dùng tên người dùng làm tên tệp, phải công bố một chính sách so sánh cụ thể. Với tập tên chỉ dùng ASCII, có thể áp dụng quy tắc chữ thường ASCII rõ ràng. Với Unicode đầy đủ, cần một quy tắc case folding được xác định, kiểm thử và duy trì nhất quán; có thể cần thư viện Unicode chuyên dụng. Đừng tuyên bố quy tắc đó giống mọi filesystem.

## 3. Ký tự hợp lệ trong tên tệp

### 3.1. Khác biệt giữa các hệ điều hành

Trên hệ thống kiểu POSIX, `/` là dấu phân cách đường dẫn và byte NUL không thể xuất hiện trong tên thành phần. Nhiều ký tự khác được phép ở cấp filesystem, dù có thể không phù hợp với công cụ shell hoặc giao thức trao đổi.

Windows áp dụng nhiều hạn chế hơn ở giao diện Win32 thông thường. Các ký tự thường không được phép trong tên thành phần gồm:

```text
< > : " / \ | ? *
```

Ngoài ra, tên Windows thông thường không được kết thúc bằng dấu chấm hoặc dấu cách. Một số tên thiết bị được dành riêng, chẳng hạn `CON`, `PRN`, `AUX`, `NUL`, `COM1` đến `COM9` và `LPT1` đến `LPT9`; các tên này vẫn có thể bị dành riêng khi có phần mở rộng, ví dụ `CON.txt`. Một số biến thể tên thiết bị khác còn phụ thuộc phiên bản và quy tắc Windows.

Các quy tắc trên mô tả tính tương thích thực tế của đường dẫn Windows thông thường, không phải danh sách đầy đủ cho mọi API mức thấp hoặc mọi filesystem. Nếu ứng dụng phải chạy trên nhiều nền tảng, nên chọn tập tên portable hẹp hơn giao của các môi trường mục tiêu.

### 3.2. Ký tự điều khiển và ký tự khó vận hành

Ngay cả khi filesystem chấp nhận, các ký tự sau thường gây khó khăn:

- Ký tự điều khiển như newline, tab và các ký tự C0/C1.
- Ký tự zero-width hoặc ký tự định dạng có thể làm tên hiển thị khác với nội dung thực.
- Ký tự điều khiển hướng văn bản như RIGHT-TO-LEFT OVERRIDE, có thể làm phần mở rộng hiển thị ở vị trí gây nhầm lẫn.
- Dấu cách hoặc dấu chấm ở cuối tên trên môi trường Windows.
- Tên bắt đầu bằng dấu chấm nếu công cụ vận hành coi đó là tệp ẩn.
- Tên quá dài so với giới hạn của filesystem hoặc công cụ sao lưu.

Không nhất thiết phải cấm mọi ký tự Unicode. Thay vào đó, hãy xác định rõ ký tự nào có ý nghĩa trong nghiệp vụ, ký tự nào có thể gây nhầm lẫn khi hiển thị và ký tự nào không tương thích với môi trường triển khai.

### 3.3. Độ dài tên

Giới hạn độ dài có thể tính theo byte, code unit hoặc quy tắc riêng của filesystem. Một số filesystem đặt giới hạn cho từng thành phần tên, một số còn giới hạn tổng đường dẫn. Trên Windows, giới hạn đường dẫn còn phụ thuộc API được dùng và cấu hình hỗ trợ đường dẫn dài.

Không nên giả định một giới hạn cố định áp dụng cho mọi môi trường. Ứng dụng nên đặt giới hạn nghiệp vụ thấp hơn giới hạn của các filesystem và công cụ cần hỗ trợ, đồng thời đo theo nhiều thước đo:

- Số Unicode code point để giới hạn trải nghiệm người dùng.
- Số byte sau khi mã hóa UTF-8 nếu định dạng metadata hoặc giao thức yêu cầu.
- Giới hạn thực tế do provider/filesystem đích áp dụng khi tạo tệp.

Kiểm tra độ dài trước giúp thông báo lỗi dễ hiểu, nhưng thao tác tạo tệp vẫn có thể thất bại do giới hạn thực tế, quyền truy cập, quota hoặc thay đổi môi trường.

## 4. Xây dựng chính sách tên tệp portable

Một chính sách portable không cần cấm Unicode. Nó cần tách tên hiển thị khỏi tên lưu trữ, chuẩn hóa nhất quán và loại bỏ những cấu trúc dễ gây sai khác giữa nền tảng.

Ví dụ, nếu buộc phải lưu tên người dùng trực tiếp, một chính sách cơ bản có thể:

1. Chuẩn hóa sang NFC.
2. Từ chối chuỗi rỗng, `.` và `..`.
3. Từ chối cả `/` và `\\` để tên luôn là một thành phần trên các nền tảng.
4. Từ chối ký tự điều khiển và các ký tự không hợp lệ phổ biến trên Windows.
5. Từ chối dấu chấm hoặc dấu cách ở cuối.
6. Từ chối tên thiết bị Windows dành riêng.
7. Áp dụng giới hạn code point và byte UTF-8 do ứng dụng định nghĩa.
8. Kiểm tra va chạm sau chuẩn hóa và theo quy tắc uniqueness của ứng dụng.

Ví dụ Java:

```java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Locale;
import java.util.Set;

public final class FileNamePolicy {
    private static final Set<String> WINDOWS_RESERVED = Set.of(
            "CON", "PRN", "AUX", "NUL");

    private FileNamePolicy() {}

    public static String validate(String raw, int maxCodePoints,
                                  int maxUtf8Bytes) {
        if (raw == null) {
            throw new IllegalArgumentException("Name is required");
        }

        String name = Normalizer.normalize(raw, Normalizer.Form.NFC);
        if (name.isBlank() || name.equals(".") || name.equals("..")) {
            throw new IllegalArgumentException("Invalid empty or dot name");
        }

        for (int offset = 0; offset < name.length();) {
            int cp = name.codePointAt(offset);
            if (Character.isISOControl(cp)
                    || cp == '/' || cp == '\\'
                    || cp == '<' || cp == '>' || cp == ':'
                    || cp == '"' || cp == '|' || cp == '?'
                    || cp == '*') {
                throw new IllegalArgumentException(
                        "Name contains a prohibited character");
            }
            offset += Character.charCount(cp);
        }

        if (name.endsWith(".") || name.endsWith(" ")) {
            throw new IllegalArgumentException(
                    "Name cannot end with dot or space");
        }

        int dot = name.indexOf('.');
        String deviceBase = (dot >= 0 ? name.substring(0, dot) : name)
                .toUpperCase(Locale.ROOT);
        if (WINDOWS_RESERVED.contains(deviceBase)
                || deviceBase.matches("COM[1-9]")
                || deviceBase.matches("LPT[1-9]")) {
            throw new IllegalArgumentException("Reserved device name");
        }

        int codePoints = name.codePointCount(0, name.length());
        int utf8Bytes = name.getBytes(StandardCharsets.UTF_8).length;
        if (codePoints > maxCodePoints || utf8Bytes > maxUtf8Bytes) {
            throw new IllegalArgumentException("Name is too long");
        }

        return name;
    }
}
```

Đây là chính sách minh họa, không phải bộ kiểm tra đầy đủ mọi quy tắc của mọi phiên bản Windows hoặc filesystem. Nếu cần tương thích Windows nghiêm ngặt, cần bổ sung các biến thể tên thiết bị được nền tảng dành riêng, xác minh giới hạn đường dẫn và kiểm thử trên Windows thật. Giới hạn code point và byte trong ví dụ phải do ứng dụng cấu hình; chúng không thay thế giới hạn của filesystem.

Hàm trả về tên đã chuẩn hóa. Caller cần sử dụng chính chuỗi trả về này để kiểm tra uniqueness và tạo đường dẫn; nếu kiểm tra một chuỗi rồi lưu chuỗi đầu vào khác, quy tắc sẽ không nhất quán.

## 5. Kiểm tra trùng tên và va chạm

### 5.1. Chuẩn hóa trước khi kiểm tra uniqueness

Nếu chính sách của ứng dụng coi hai dạng Unicode chuẩn tắc là cùng một tên, hãy chuẩn hóa cả tên mới lẫn tên đã lưu về cùng dạng trước khi so sánh. Ví dụ, với chính sách NFC, khóa có thể bắt đầu bằng:

```java
String normalized = Normalizer.normalize(name, Normalizer.Form.NFC);
```

Nếu nghiệp vụ còn không phân biệt hoa thường, cần thêm một quy tắc case folding được xác định rõ. Không nên chỉ dựa vào `toLowerCase(Locale.ROOT)` rồi khẳng định kết quả giống Windows, macOS, Linux và mọi network filesystem.

Một cách đơn giản để giảm rủi ro là tạo ID lưu trữ riêng và đặt ràng buộc uniqueness trên ID. Nếu tên hiển thị phải duy nhất, quản lý một index nghiệp vụ theo chính sách Unicode đã chọn và cập nhật index cùng journal hoặc manifest trong cùng giao thức commit.

### 5.2. Path.equals không chứng minh cùng một tệp

`Path.equals` so sánh biểu diễn đường dẫn theo provider. Nó không phải phép kiểm tra danh tính vật lý. Hai đường dẫn khác nhau có thể trỏ đến cùng tệp qua symbolic link hoặc hard link; hai cách viết khác nhau cũng có thể được filesystem không phân biệt hoa thường xem là cùng một đối tượng.

Khi cả hai đường dẫn đã tồn tại, `Files.isSameFile(pathA, pathB)` có thể kiểm tra chúng có cùng tệp hay không theo provider:

```java
boolean same = Files.isSameFile(pathA, pathB);
```

Phép kiểm tra này có thể cần truy cập filesystem và ném `IOException`. Nó không dùng để dành trước một tên chưa tồn tại, cũng không loại bỏ race condition giữa kiểm tra và tạo tệp.

### 5.3. Dùng CREATE_NEW để tránh ghi đè ngoài ý muốn

Nếu mục tiêu là tạo tệp mới và từ chối khi tên đã tồn tại, hãy dùng `CREATE_NEW`:

```java
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

try (OutputStream out = Files.newOutputStream(
        target,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE)) {
    out.write(content);
}
```

`CREATE_NEW` yêu cầu thao tác tạo thất bại nếu tệp đã tồn tại; việc kiểm tra và tạo được thực hiện như một thao tác filesystem theo provider. Đây là cách tốt hơn cho mẫu “kiểm tra `exists`, sau đó mới tạo”, vì một tiến trình khác có thể tạo tệp giữa hai bước đó.

Nếu ứng dụng cần thay thế một phiên bản đã tồn tại, hãy dùng quy trình ghi tệp tạm, đồng bộ và công bố nguyên tử đã được thiết kế cho filesystem đích. Không dùng `CREATE` hoặc `TRUNCATE_EXISTING` một cách vô tình trên đường dẫn do người dùng kiểm soát.

## 6. Dùng Path an toàn với tên do người dùng cung cấp

`Path` biểu diễn đường dẫn theo provider. Nó giúp ghép và chuẩn hóa thành phần đường dẫn, nhưng không tự xác thực quyền truy cập hoặc bảo đảm một đường dẫn nằm trong thư mục gốc.

### 6.1. Chỉ nhận một thành phần tên

Nếu API chỉ cần tên tệp, đừng nhận một đường dẫn đầy đủ từ người dùng. Hãy xác thực đó là một thành phần duy nhất, sau đó ghép với thư mục gốc đã cấu hình:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static Path createUnder(Path dataDirectory, String rawName,
                        byte[] content) throws IOException {
    String safeName = FileNamePolicy.validate(rawName, 120, 240);

    Path root = dataDirectory.toRealPath();
    Path namePath = root.getFileSystem().getPath(safeName);
    if (namePath.isAbsolute() || namePath.getRoot() != null
            || namePath.getNameCount() != 1) {
        throw new IllegalArgumentException("Expected one file-name component");
    }

    Path target = root.resolve(namePath).normalize();
    if (!root.equals(target.getParent())) {
        throw new IllegalArgumentException("Path escapes data directory");
    }

    try (var out = Files.newOutputStream(
            target,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        out.write(content);
    }
    return target;
}
```

Ví dụ giả định thư mục gốc đã tồn tại và caller muốn tạo một tệp mới. `FileNamePolicy.validate` là chính sách ở phần trước. Nếu cần cho phép tên con trong các thư mục con, phải thiết kế riêng quy tắc từng thành phần và cách tạo thư mục; không nên nới lỏng bằng cách nhận tùy ý chuỗi đường dẫn.

### 6.2. normalize không giải quyết symbolic link

`Path.normalize()` chỉ xử lý các thành phần `.` và `..` về mặt từ vựng. Nó không truy cập filesystem để giải quyết symbolic link. Ví dụ, một đường dẫn có thể nằm về mặt chuỗi dưới `data/` nhưng một thư mục con là symbolic link trỏ ra ngoài.

`toRealPath()` giải quyết đường dẫn tới đối tượng thực và thường yêu cầu đối tượng tồn tại. Nó hữu ích để xác định thư mục gốc thực trước khi thao tác, nhưng kiểm tra một đường dẫn rồi mở lại sau đó vẫn có thể gặp race condition nếu tiến trình khác thay đổi thư mục hoặc link.

Nếu thư mục dữ liệu có thể bị người không tin cậy sửa đổi, cần kiểm soát quyền trên thư mục cha, không cho họ thay thế thư mục hoặc symlink trong lúc thao tác và cân nhắc `SecureDirectoryStream` khi provider hỗ trợ. Kiểm tra `normalize().startsWith(root)` một mình không phải ranh giới bảo mật đầy đủ.

### 6.3. Không tự ghép dấu phân cách

Không nên dùng nối chuỗi như `base + "/" + name`. Dấu phân cách và quy tắc phân tích đường dẫn thuộc về provider. Dùng `Path.resolve` để ghép thành phần và dùng `getFileName`, `getParent`, `getRoot` để kiểm tra cấu trúc.

Đối với tên do người dùng nhập, cần từ chối cả `/` lẫn `\\` nếu chính sách yêu cầu tên portable một thành phần. Trên một nền tảng, một trong hai ký tự có thể không phải dấu phân cách; khi dữ liệu được chuyển sang nền tảng khác, nó có thể trở thành dấu phân cách.

## 7. Unicode và an toàn hiển thị

Tên tệp có thể hợp lệ theo filesystem nhưng gây nhầm lẫn cho người vận hành hoặc người dùng. Đây là vấn đề đặc biệt quan trọng khi tên xuất hiện trong giao diện quản trị, log, đường dẫn tải xuống hoặc danh sách file.

### 7.1. Ký tự đồng hình (homoglyph)

Một số chữ cái từ các hệ chữ khác nhau có hình dạng gần giống nhau. Ví dụ chữ Latin `a` và chữ Cyrillic `а` không phải cùng code point. Chuẩn hóa NFC không gộp chúng.

Với hệ thống có tên định danh nhạy cảm, hãy:

- Hiển thị ID ổn định bên cạnh tên người dùng.
- Cảnh báo khi tên chứa nhiều hệ chữ bất thường nếu phù hợp với nghiệp vụ.
- Dùng quy tắc uniqueness ở tầng ứng dụng.
- Không dùng tên hiển thị làm bằng chứng danh tính hoặc quyền sở hữu.

### 7.2. Ký tự điều khiển hướng văn bản

Unicode có các ký tự định dạng điều khiển hướng hiển thị. Chúng có thể khiến một chuỗi trông khác với thứ tự code point thực tế, đặc biệt trong tên có phần mở rộng. Với tên tệp hiển thị trong log hoặc công cụ quản trị, cân nhắc từ chối các ký tự điều khiển định dạng không cần thiết hoặc hiển thị chúng dưới dạng escape.

### 7.3. Ký tự zero-width và dấu kết hợp

Ký tự zero-width có thể không nhìn thấy nhưng vẫn là một phần của tên. Dấu kết hợp có thể làm tên hiển thị giống nhau dù chuỗi khác nhau. Nếu nghiệp vụ không cần những ký tự này, có thể áp dụng chính sách từ chối có chọn lọc. Không nên xóa mọi ký tự không thuộc ASCII một cách tự động, vì có thể làm hỏng tên hợp lệ trong nhiều ngôn ngữ.

Khi ghi log, nên ghi cả dạng hiển thị đã escape và định danh ổn định của đối tượng. Nhờ vậy, hai tên nhìn giống nhau vẫn có thể phân biệt trong quá trình điều tra.

## 8. Lưu trữ tên Unicode ổn định qua nhiều nền tảng

Một thiết kế có thể tách ba trường:

```json
{
  "storageId": "2f8a5f1c-...",
  "displayName": "Báo cáo quý I – Đà Nẵng",
  "normalizedName": "Báo cáo quý I – Đà Nẵng",
  "namePolicyVersion": 1
}
```

- `storageId` quyết định tên tệp vật lý và không phụ thuộc cách viết Unicode.
- `displayName` giữ tên người dùng nhập theo chính sách hiển thị của ứng dụng.
- `normalizedName` là dạng đã chuẩn hóa được dùng để tìm kiếm hoặc kiểm tra uniqueness theo chính sách.
- `namePolicyVersion` giúp nhận diện quy tắc đã dùng nếu chính sách thay đổi trong tương lai.

Không nhất thiết phải lưu cả `displayName` và `normalizedName` nếu có thể tính lại an toàn. Tuy nhiên, nếu kết quả chuẩn hóa phụ thuộc phiên bản thư viện hoặc quy tắc case folding được nâng cấp, lưu phiên bản chính sách giúp migration có kiểm soát.

Nếu cần đổi chính sách tên:

1. Đọc và lập danh sách tên hiện tại.
2. Tính khóa theo chính sách mới mà chưa ghi đè dữ liệu.
3. Phát hiện mọi va chạm trước khi migration.
4. Quyết định tên nào được giữ, đổi hoặc cần người dùng xử lý.
5. Ghi mapping mới bằng snapshot/journal có thể phục hồi.
6. Chỉ xóa metadata cũ sau khi mapping mới đã được xác minh.

Đừng âm thầm đổi tên vật lý của hàng nghìn tệp chỉ vì một phiên bản Java hoặc thư viện Unicode mới tạo ra kết quả chuẩn hóa khác.

## 9. Kiểm thử chính sách tên trên filesystem thực tế

Kiểm thử đơn vị cho hàm chuẩn hóa và validate có thể xác nhận logic ứng dụng. Tuy nhiên, các hành vi như phân biệt hoa thường, giới hạn tên, ký tự cấm và Unicode normalization còn phụ thuộc provider và filesystem. Cần kiểm thử tích hợp trên các nền tảng triển khai.

Các nhóm kiểm thử nên có:

| Nhóm | Ví dụ | Điều cần xác nhận |
|---|---|---|
| Unicode normalization | NFC và NFD của cùng một tên. | Ứng dụng chuẩn hóa và phát hiện va chạm đúng chính sách. |
| Case sensitivity | `Report.txt` và `report.txt`. | Kết quả phù hợp với uniqueness ở tầng ứng dụng và filesystem đích. |
| Ký tự cấm | Slash, backslash, colon, control characters. | Tên bị từ chối trước khi tạo tệp. |
| Tên thiết bị | `CON`, `NUL.txt`, `COM1.log`. | Chính sách portable từ chối tên dành riêng. |
| Độ dài | Tên nhiều code point, ký tự ngoài BMP, UTF-8 dài. | Giới hạn code point/byte và giới hạn filesystem được xử lý. |
| Va chạm | Hai tên sau NFC hoặc case folding thành cùng khóa. | Không ghi đè hoặc tạo mapping nhập nhằng. |
| Path traversal | `../x`, đường dẫn tuyệt đối, separator lẫn trong tên. | Đầu vào không thể thoát khỏi thư mục dữ liệu. |
| Symbolic link | Thành phần thư mục trỏ ra ngoài. | Chính sách link và quyền thư mục ngăn truy cập ngoài phạm vi. |
| Đồng thời | Hai tiến trình tạo cùng tên. | Chỉ một thao tác `CREATE_NEW` thành công. |

Hãy giữ một bộ dữ liệu kiểm thử gồm tên Unicode dựng sẵn, tên có dấu kết hợp, chữ hoa/thường, ký tự ngoài BMP, ký tự điều khiển và tên dành riêng. Chạy bộ đó trên Windows, Linux, macOS hoặc network filesystem nếu các môi trường đó thuộc phạm vi hỗ trợ.

## 10. Những giả định dễ gây lỗi

| Giả định | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| Hai chuỗi hiển thị giống nhau luôn bằng nhau. | Unicode có nhiều biểu diễn chuẩn tắc và ký tự đồng hình. | Chuẩn hóa và dùng khóa nghiệp vụ rõ ràng. |
| `String.length()` là số ký tự. | Nó đếm UTF-16 code unit. | Dùng `codePointCount` hoặc đo grapheme theo nhu cầu. |
| Mọi filesystem đều phân biệt hoa thường. | Windows/macOS thường có cấu hình không phân biệt; cấu hình có thể thay đổi. | Đặt uniqueness ở tầng ứng dụng. |
| `toLowerCase()` tạo khóa ổn định. | Kết quả phụ thuộc locale mặc định. | Dùng `Locale.ROOT` và chính sách case folding đã định. |
| `toLowerCase(Locale.ROOT)` mô phỏng filesystem. | Quy tắc filesystem không đồng nhất với lowercase của Java. | Không dựa vào nó để khẳng định không va chạm vật lý. |
| `normalize()` chặn path traversal hoàn toàn. | Nó không giải quyết symlink hoặc race condition. | Chỉ nhận một thành phần, kiểm soát thư mục và quyền. |
| `Path.equals()` xác định cùng tệp. | Nó so sánh biểu diễn đường dẫn theo provider. | Dùng `Files.isSameFile` khi cả hai đối tượng tồn tại. |
| Tên hợp lệ trên máy phát triển sẽ hợp lệ khi triển khai. | Quy tắc ký tự, hoa thường và giới hạn khác nhau. | Dùng chính sách portable và kiểm thử trên filesystem đích. |

## 11. Checklist thiết kế

- [ ] Đã tách tên hiển thị, khóa nghiệp vụ và tên tệp vật lý.
- [ ] Đã chọn dạng chuẩn hóa Unicode, thường là NFC, và áp dụng nhất quán.
- [ ] Không dùng NFKC/NFKD lên tên gốc nếu chưa đánh giá thay đổi ngữ nghĩa.
- [ ] Đã xác định quy tắc phân biệt hoa thường ở tầng ứng dụng.
- [ ] Không dùng locale mặc định để tạo khóa tên.
- [ ] Đã kiểm tra ký tự điều khiển, separator, ký tự cấm và tên thiết bị.
- [ ] Đã đặt giới hạn code point/byte phù hợp với các nền tảng mục tiêu.
- [ ] Đã kiểm tra uniqueness sau chuẩn hóa và theo chính sách đã công bố.
- [ ] Dùng ID ổn định cho tên vật lý nếu dữ liệu quan trọng.
- [ ] Chỉ nhận một thành phần tên khi API không cần đường dẫn tùy ý.
- [ ] Dùng `CREATE_NEW` khi cần tạo mới mà không ghi đè.
- [ ] Đã xử lý symbolic link, TOCTOU và quyền của thư mục gốc.
- [ ] Đã kiểm thử trên filesystem/provider thực tế.

## Kết luận

Unicode, chữ hoa chữ thường và ký tự tên tệp là các quy tắc của cả ứng dụng lẫn filesystem. Java cung cấp `String`, `Normalizer`, `Path`, `Files` và các API liên quan để thao tác, nhưng không thể làm cho mọi nền tảng có cùng cách chuẩn hóa, so sánh hoặc giới hạn tên.

Thiết kế bền vững cần chọn chính sách rõ ràng: chuẩn hóa Unicode nhất quán, quy định cách so sánh tên, kiểm tra ký tự và độ dài, phát hiện va chạm, tạo tệp theo cách không ghi đè ngoài ý muốn và bảo vệ thư mục gốc. Với dữ liệu quan trọng, hãy dùng ID ổn định làm tên vật lý và giữ tên Unicode trong metadata. Khi những quyết định này được kiểm thử trên filesystem thực tế, ứng dụng sẽ tránh được nhiều lỗi mất dữ liệu, ghi đè nhầm và khác biệt giữa môi trường triển khai.
