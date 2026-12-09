# Ánh xạ khóa nghiệp vụ thành tên tệp an toàn

## Mục tiêu của bài học

Khi ứng dụng lưu một đối tượng thành một tệp riêng, nó cần chuyển khóa nghiệp vụ (business key) thành một tên tệp có thể sử dụng an toàn trên hệ thống tệp. Khóa nghiệp vụ có thể là mã khách hàng, mã đơn hàng, tên người dùng, email hoặc một định danh do hệ thống bên ngoài cung cấp. Những giá trị này được tạo ra vì mục đích nghiệp vụ, không phải vì quy tắc đặt tên của Windows, Linux hay macOS.

Ánh xạ sai có thể dẫn đến nhiều lỗi: đường dẫn thoát khỏi thư mục dữ liệu, hai khóa khác nhau trỏ vào cùng một tệp, tên tệp không dùng được trên một hệ điều hành, hoặc ứng dụng không tìm lại được dữ liệu sau khi quy tắc chuẩn hóa thay đổi.

Bài học này trình bày cách thiết kế ánh xạ có thể dự đoán, kiểm tra và duy trì lâu dài trong Java. Trọng tâm gồm:

- Phân biệt khóa nghiệp vụ, định danh nội bộ và đường dẫn.
- Xác định quy tắc chuẩn hóa khóa theo ngữ nghĩa nghiệp vụ.
- Mã hóa khóa thành một thành phần tên tệp an toàn.
- Kiểm soát độ dài, ký tự đặc biệt, Unicode và va chạm.
- Ngăn path traversal và các rủi ro từ symbolic link.
- Giữ ánh xạ ổn định khi cập nhật, di trú và khôi phục dữ liệu.

## 1. Phân biệt khóa nghiệp vụ, định danh và đường dẫn

Ba giá trị sau có quan hệ với nhau nhưng không nên xem là một:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Khóa nghiệp vụ | Giá trị mà nghiệp vụ dùng để nhận diện hoặc tra cứu đối tượng | Mã đơn hàng, email, mã khách hàng |
| Định danh nội bộ | ID do ứng dụng tạo và quản lý để nhận diện đối tượng ổn định | UUID |
| Đường dẫn | Vị trí vật lý của dữ liệu trong hệ thống tệp | data/orders/… |

Một email có thể thay đổi khi người dùng cập nhật thông tin. Mã khách hàng có thể có dấu gạch, khoảng trắng hoặc ký tự Unicode. Đường dẫn lại phải tuân theo giới hạn và quy tắc của hệ điều hành cùng hệ thống tệp.

Không nên nối trực tiếp khóa nghiệp vụ vào đường dẫn:

~~~java
Path file = dataRoot.resolve(customerEmail + ".json");
~~~

Nếu email chứa dấu phân cách đường dẫn hoặc chuỗi điều hướng thư mục, kết quả có thể nằm ngoài thư mục dự kiến. Nếu tên chứa ký tự không được hệ thống tệp chấp nhận, thao tác tạo tệp có thể thất bại. Hai giá trị chỉ khác nhau về chữ hoa/thường cũng có thể trùng trên hệ thống tệp không phân biệt hoa thường.

Một thiết kế tốt giữ khóa nghiệp vụ trong nội dung bản ghi hoặc chỉ mục, còn tên tệp được tạo bằng một quy tắc ánh xạ riêng. Mã ứng dụng gọi một hàm duy nhất để chuyển khóa thành đường dẫn; không để mỗi nơi tự ghép chuỗi.

## 2. Xác định ngữ nghĩa của khóa trước khi mã hóa

Trước khi viết hàm ánh xạ, cần xác định hai khóa nào được xem là cùng một đối tượng.

### Khóa phân biệt hoa thường hay không?

Ví dụ, hệ thống có thể xem hai mã sau là khác nhau:

~~~text
AbC-100
abc-100
~~~

Một hệ thống khác có thể xem chúng là cùng một mã vì quy tắc nghiệp vụ không phân biệt hoa thường.

Đây là quyết định của miền nghiệp vụ. Không nên tự ý gọi toLowerCase() chỉ vì tên tệp thường được viết chữ thường. Nếu khóa phân biệt hoa thường, phép chuẩn hóa phải giữ nguyên sự khác biệt. Nếu khóa không phân biệt hoa thường, hãy xác định một quy tắc chuẩn hóa thống nhất trước khi lưu và tra cứu.

Khi cần chuyển chữ hoa/thường, tránh phụ thuộc locale mặc định của máy. Locale mặc định có thể khiến cùng một chuỗi được chuyển đổi khác nhau trên các máy khác nhau. Locale.ROOT ổn định hơn cho một số phép chuyển đổi chữ hoa/thường, nhưng vẫn không thay thế quy tắc case-folding đầy đủ nếu miền nghiệp vụ cần xử lý Unicode phức tạp. Với mã định danh quốc tế, hãy định nghĩa rõ bộ quy tắc và kiểm thử các ký tự có cách viết đặc biệt.

### Khoảng trắng có ý nghĩa không?

Các giá trị sau có thể được xem là khác hoặc giống nhau tùy quy tắc nghiệp vụ:

~~~text
"ORD-42"
" ORD-42"
"ORD-42 "
~~~

Nếu khoảng trắng ở đầu và cuối không có ý nghĩa, hãy trim tại ranh giới nhận dữ liệu và lưu khóa đã chuẩn hóa. Nếu khoảng trắng có ý nghĩa, phải giữ nguyên. Không được âm thầm trim trong hàm tạo tên tệp khi nơi khác vẫn dùng khóa gốc để so sánh.

### Unicode và chuẩn hóa NFC

Một ký tự nhìn thấy giống nhau có thể được biểu diễn bằng các chuỗi code point khác nhau. Chẳng hạn một chữ có dấu có thể được biểu diễn bằng ký tự dựng sẵn hoặc ký tự gốc kết hợp dấu.

Unicode normalization cung cấp các dạng chuẩn như NFC và NFD. Nếu miền nghiệp vụ xem những biểu diễn tương đương là cùng một khóa, có thể chuẩn hóa về NFC trước khi mã hóa. Nếu khóa là chuỗi opaque có ý nghĩa byte chính xác do hệ thống ngoài cấp, không được tự ý chuẩn hóa vì điều đó có thể làm thay đổi khóa.

Ví dụ Java:

~~~java
import java.text.Normalizer;

static String canonicalizeKey(String rawKey) {
    if (rawKey == null) {
        throw new IllegalArgumentException("Khóa không được null");
    }

    String normalized = Normalizer.normalize(
        rawKey,
        Normalizer.Form.NFC
    );

    if (normalized.isBlank()) {
        throw new IllegalArgumentException("Khóa không được rỗng");
    }

    return normalized;
}
~~~

Ví dụ này giả định quy tắc nghiệp vụ coi các biểu diễn Unicode tương đương theo NFC là cùng một khóa và dùng Java 11 trở lên vì String.isBlank(). Nếu khóa không có quy tắc đó, hãy bỏ bước normalization thay vì áp dụng một cách máy móc.

### Lưu khóa chuẩn hóa như dữ liệu chính thức

Sau khi xác định canonical key, hãy dùng cùng giá trị cho tất cả thao tác:

- Tạo tên tệp.
- Tra cứu đối tượng.
- Kiểm tra trùng lặp.
- Tạo chỉ mục.
- So sánh khóa khi đọc lại.
- Ghi log và xử lý yêu cầu cập nhật.

Nếu một thành phần dùng khóa gốc còn thành phần khác dùng khóa đã trim hoặc đổi chữ hoa/thường, ứng dụng có thể tạo hai tệp cho cùng một đối tượng hoặc ghi nhầm lên dữ liệu của đối tượng khác.

## 3. Những giới hạn của tên tệp trên hệ điều hành

Tên tệp không phải chuỗi tùy ý. Các hệ điều hành và hệ thống tệp có những quy tắc khác nhau.

### Ký tự không an toàn hoặc không được hỗ trợ

Trên Windows, các ký tự sau không được dùng trong một thành phần tên tệp thông thường:

~~~text
< > : " / \ | ? *
~~~

Một số ký tự điều khiển cũng không được phép. Trên Unix-like, dấu gạch chéo là ký tự phân cách đường dẫn; byte NUL không thể xuất hiện trong tên tệp. Các giới hạn cụ thể khác nhau theo hệ thống tệp.

### Tên dành riêng trên Windows

Windows có các tên thiết bị dành riêng như:

~~~text
CON
PRN
AUX
NUL
COM1 ... COM9
LPT1 ... LPT9
~~~

Các tên thiết bị vẫn được coi là dành riêng khi thêm phần mở rộng, chẳng hạn CON.txt. Vì vậy, chỉ thêm hậu tố .json là chưa đủ. Một quy tắc tạo tên tệp nên thêm tiền tố an toàn để tránh vô tình tạo thành tên dành riêng.

### Dấu chấm và khoảng trắng ở cuối

Windows có hành vi đặc biệt với dấu chấm và khoảng trắng ở cuối thành phần tên. Hai tên nhìn có vẻ khác nhau có thể bị chuẩn hóa hoặc xử lý không như mong đợi. Không nên để tên tệp kết thúc bằng dấu chấm hoặc khoảng trắng.

### Phân biệt hoa thường

Một số hệ thống tệp phân biệt chữ hoa/thường, một số cấu hình khác thì không. Không nên giả định rằng hai tên chỉ khác chữ hoa/thường sẽ luôn trỏ đến hai tệp độc lập.

### Giới hạn độ dài

Hệ thống tệp thường giới hạn độ dài một thành phần tên và tổng đường dẫn. Giới hạn có thể được tính theo byte hoặc đơn vị ký tự tùy nền tảng. Trên nhiều hệ thống tệp phổ biến, giới hạn một thành phần thường ở khoảng 255 byte hoặc đơn vị tương ứng, nhưng không nên coi đó là cam kết phổ quát.

Ngoài giới hạn của từng thành phần, đường dẫn tuyệt đối còn chịu giới hạn theo hệ điều hành, cấu hình runtime và API. Vì vậy, cần giữ tên tệp ngắn, giới hạn kích thước khóa đầu vào và tránh lồng thư mục quá sâu.

## 4. Thiết kế một quy tắc ánh xạ an toàn

Một quy tắc ánh xạ cần đáp ứng các thuộc tính:

1. **An toàn:** kết quả chỉ là một thành phần tên tệp, không thể chứa dấu phân cách đường dẫn.
2. **Ổn định:** cùng một khóa chuẩn hóa luôn tạo cùng một tên trên mọi máy triển khai.
3. **Không nhập nhằng:** hai khóa chuẩn hóa khác nhau không bị ánh xạ thành cùng tên; các khóa được quy tắc nghiệp vụ xác định là tương đương sẽ dùng chung một dạng chuẩn.
4. **Tương thích hệ điều hành:** tránh ký tự bị cấm, tên dành riêng và khác biệt hoa thường.
5. **Giới hạn độ dài:** từ chối khóa vượt giới hạn hoặc dùng một chiến lược thay thế có kiểm soát.
6. **Có thể kiểm tra:** khi đọc tệp, ứng dụng có thể xác minh bản ghi thực sự thuộc khóa đang tra cứu.

Có ba hướng thường gặp: mã hóa có thể đảo ngược, dùng ID nội bộ, hoặc dùng hash kèm cơ chế xác minh.

## 5. Mã hóa khóa thành chuỗi hex

Nếu khóa có độ dài vừa phải, mã hóa byte UTF-8 thành chuỗi hex chữ thường là một cách đơn giản và có thể đảo ngược.

Ví dụ:

| Khóa chuẩn hóa | Byte UTF-8 (minh họa) | Phần mã hóa |
|---|---|---|
| ABC-42 | 41 42 43 2D 34 32 | 4142432d3432 |
| user_7 | 75 73 65 72 5f 37 | 757365725f37 |
| A/B | 41 2F 42 | 412f42 |

Mã hóa hex chỉ dùng các chữ số 0–9 và chữ cái a–f. Nếu luôn xuất chữ thường, tên tệp không bị xung đột chỉ vì hệ thống tệp không phân biệt hoa thường. Dấu phân cách đường dẫn và ký tự cấm được biểu diễn bằng các chữ số hex, không xuất hiện trực tiếp.

Để tránh tên rỗng và tên dành riêng, thêm tiền tố cố định, ví dụ k-. Phần mở rộng có thể là .json.

### Hàm mã hóa bằng Java

Ví dụ sau dùng Java 11 trở lên:

~~~java
import java.nio.charset.StandardCharsets;

static String toSafeFileStem(String rawKey) {
    String key = canonicalizeKey(rawKey);

    byte[] bytes = key.getBytes(StandardCharsets.UTF_8);

    // Giới hạn bảo thủ cho ví dụ; cần kiểm tra hệ thống tệp mục tiêu.
    if (bytes.length > 100) {
        throw new IllegalArgumentException(
            "Khóa quá dài để mã hóa trực tiếp thành tên tệp"
        );
    }

    char[] hexDigits = "0123456789abcdef".toCharArray();
    char[] output = new char[2 + bytes.length * 2];

    output[0] = 'k';
    output[1] = '-';

    for (int i = 0; i < bytes.length; i++) {
        int value = bytes[i] & 0xff;
        output[2 + i * 2] = hexDigits[value >>> 4];
        output[3 + i * 2] = hexDigits[value & 0x0f];
    }

    return new String(output);
}
~~~

Với giới hạn 100 byte, phần tên gồm tiền tố 2 ký tự, tối đa 200 ký tự hex và phần mở rộng .json dài 5 ký tự, tổng cộng tối đa 207 ký tự ASCII. Đây là giới hạn bảo thủ cho ví dụ, không thay thế việc kiểm tra giới hạn thực tế của hệ thống tệp và tổng đường dẫn.

### Vì sao không chỉ thay ký tự cấm bằng dấu gạch dưới?

Một cách làm thường thấy là thay ký tự không hợp lệ thành dấu gạch dưới:

~~~text
A/B  -> A_B
A:B  -> A_B
~~~

Hai khóa khác nhau có thể tạo cùng một tên. Khi đó một đối tượng có thể ghi đè dữ liệu của đối tượng khác.

Nếu dùng phép thay thế, cần có quy tắc escape có thể đảo ngược và không nhập nhằng. Mã hóa hex tránh vấn đề này vì mỗi byte có đúng hai chữ số biểu diễn.

### Giải mã tên tệp về khóa

Vì hex giữ nguyên byte, có thể giải mã để lấy khóa chuẩn hóa:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;

static int lowercaseHexValue(char c) {
    if (c >= '0' && c <= '9') {
        return c - '0';
    }
    if (c >= 'a' && c <= 'f') {
        return c - 'a' + 10;
    }
    return -1;
}

static String keyFromFileStem(String stem)
        throws CharacterCodingException {
    if (stem == null || !stem.startsWith("k-")) {
        throw new IllegalArgumentException("Tên tệp không đúng định dạng");
    }

    String hex = stem.substring(2);
    if (hex.isEmpty() || hex.length() > 200 || hex.length() % 2 != 0) {
        throw new IllegalArgumentException("Chuỗi hex không hợp lệ");
    }

    byte[] bytes = new byte[hex.length() / 2];

    for (int i = 0; i < bytes.length; i++) {
        int high = lowercaseHexValue(hex.charAt(i * 2));
        int low = lowercaseHexValue(hex.charAt(i * 2 + 1));

        if (high < 0 || low < 0) {
            throw new IllegalArgumentException("Chuỗi hex không hợp lệ");
        }

        bytes[i] = (byte) ((high << 4) | low);
    }

    String decoded = StandardCharsets.UTF_8
        .newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(ByteBuffer.wrap(bytes))
        .toString();

    if (!Normalizer.isNormalized(decoded, Normalizer.Form.NFC)
            || decoded.isBlank()) {
        throw new IllegalArgumentException("Khóa giải mã không ở dạng chuẩn");
    }
    return decoded;
}
~~~

Giải mã UTF-8 theo chế độ REPORT giúp ứng dụng từ chối byte không hợp lệ thay vì âm thầm thay bằng ký tự thay thế. Nếu dùng quy tắc canonicalization, sau khi giải mã có thể chuẩn hóa lại và kiểm tra kết quả có đúng dạng chuẩn mà hệ thống đã quy định hay không.

## 6. Tạo Path từ thành phần tên tệp đã mã hóa

Sau khi có tên tệp an toàn, dùng Path để ghép các thành phần. Không ghép đường dẫn bằng dấu gạch chéo thủ công vì dấu phân cách khác nhau giữa các hệ điều hành.

~~~java
import java.nio.file.Path;

static Path pathForKey(Path dataRoot, String businessKey) {
    String stem = toSafeFileStem(businessKey);

    return dataRoot
        .toAbsolutePath()
        .normalize()
        .resolve("records")
        .resolve(stem + ".json");
}
~~~

Ở đây, businessKey chỉ được đưa qua hàm mã hóa; kết quả được dùng làm một thành phần tên tệp. Tên thư mục records là hằng số do ứng dụng kiểm soát.

### Kiểm tra đường dẫn nằm trong thư mục gốc

Có thể chuẩn hóa đường dẫn rồi kiểm tra bằng Path.startsWith:

~~~java
Path root = dataRoot.toAbsolutePath().normalize();
Path candidate = pathForKey(root, businessKey).normalize();

if (!candidate.startsWith(root)) {
    throw new SecurityException("Đường dẫn nằm ngoài thư mục dữ liệu");
}
~~~

Path.startsWith so sánh các thành phần đường dẫn, phù hợp hơn so với kiểm tra chuỗi bằng startsWith. Kiểm tra chuỗi có thể nhầm giữa data và data-backup.

Tuy nhiên, normalize chỉ xử lý cấu trúc đường dẫn về mặt từ vựng. Nó không tự giải quyết symbolic link, junction hoặc việc một thư mục bị thay thế đồng thời. Khi cần kiểm tra đường dẫn thực, có thể lấy real path của thư mục đã tồn tại và xác nhận thư mục dữ liệu nằm dưới root thực:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static Path checkedRecordsDirectory(Path configuredRoot)
        throws IOException {
    Path root = configuredRoot.toAbsolutePath().normalize();
    Path records = root.resolve("records");

    Files.createDirectories(records);

    Path realRoot = root.toRealPath();
    Path realRecords = records.toRealPath();

    if (!realRecords.startsWith(realRoot)) {
        throw new SecurityException(
            "Thư mục records nằm ngoài thư mục dữ liệu"
        );
    }

    return realRecords;
}
~~~

Kiểm tra real path giúp phát hiện một thư mục con đã trỏ qua symbolic link ra ngoài root tại thời điểm kiểm tra. Nếu tác nhân không tin cậy có thể thay đổi thư mục đồng thời, vẫn có nguy cơ TOCTOU (time-of-check to time-of-use): đường dẫn có thể bị thay đổi sau lúc kiểm tra nhưng trước lúc mở tệp. Hãy giới hạn quyền ghi vào thư mục dữ liệu; với mô hình đe dọa cao, cân nhắc SecureDirectoryStream khi provider hỗ trợ và các API mở tệp không theo symbolic link phù hợp.

## 7. Dùng ID nội bộ thay cho khóa nghiệp vụ

Mã hóa khóa nghiệp vụ trực tiếp phù hợp khi khóa ổn định, ngắn và cần tra cứu thuận tiện. Nếu khóa có thể thay đổi, rất dài hoặc chứa dữ liệu nhạy cảm, nên cân nhắc dùng ID nội bộ.

Ví dụ bản ghi:

~~~json
{
  "id": "7f7d9b2e-1b65-4d1a-9d1c-52aab74f4c10",
  "businessKey": "customer@example.test",
  "displayName": "An"
}
~~~

Đường dẫn dựa trên ID nội bộ:

~~~text
records/
  7f7d9b2e-1b65-4d1a-9d1c-52aab74f4c10.json
~~~

Khóa nghiệp vụ có thể đổi mà không phải di chuyển tệp. Ứng dụng cập nhật trường businessKey và chỉ mục tra cứu để trỏ tới ID nội bộ.

### Ưu điểm

- Đường dẫn ổn định trong suốt vòng đời đối tượng.
- Khóa nghiệp vụ có thể thay đổi mà không đổi tên tệp.
- Tên tệp ngắn và có định dạng dễ kiểm soát.
- Không để lộ trực tiếp email, số điện thoại hoặc dữ liệu nghiệp vụ trên tên tệp.
- Dễ phân phối dữ liệu và tạo tham chiếu giữa các bản ghi bằng ID.

### Chi phí cần quản lý

Ứng dụng cần một chỉ mục ánh xạ từ khóa nghiệp vụ sang ID nội bộ. Chỉ mục là dữ liệu cần được cập nhật nhất quán với bản ghi. Nếu tiến trình dừng giữa lúc tạo bản ghi và cập nhật chỉ mục, có thể xuất hiện bản ghi mồ côi hoặc khóa trỏ đến tệp không tồn tại.

Cần xác định nguồn nào là dữ liệu chính, cách tái tạo chỉ mục, cách phát hiện trùng khóa và quy trình đổi khóa. Nếu không có yêu cầu giữ khóa nghiệp vụ trong tên tệp, ID nội bộ thường là lựa chọn dễ duy trì hơn.

## 8. Dùng hash khi khóa quá dài

Với khóa rất dài, mã hóa hex có thể tạo tên tệp quá dài. Có thể tính hash của khóa chuẩn hóa rồi dùng chuỗi hex của digest làm tên.

Ví dụ ý tưởng:

~~~text
business key
    |
    v
UTF-8 bytes
    |
    v
SHA-256
    |
    v
lowercase hex digest
    |
    v
k-<digest>.json
~~~

SHA-256 tạo digest có kích thước cố định. Tuy nhiên, hash không phải phép mã hóa có thể đảo ngược: không thể khôi phục khóa gốc chỉ từ digest.

### Ví dụ tính SHA-256

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(String canonicalKey)
        throws NoSuchAlgorithmException {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    return digest.digest(canonicalKey.getBytes(StandardCharsets.UTF_8));
}
~~~

Khi chuyển digest sang tên tệp, dùng hex chữ thường và tiền tố cố định. Có thể chia thư mục theo một phần đầu digest để tránh một thư mục chứa quá nhiều tệp.

### Hash vẫn cần xử lý va chạm

Hai đầu vào khác nhau về lý thuyết có thể tạo cùng digest. Với SHA-256, xác suất va chạm ngẫu nhiên rất thấp, nhưng thiết kế lưu trữ không nên xem xác suất thấp là quy tắc duy nhất bảo vệ tính đúng đắn.

Khi mở tệp theo digest, ứng dụng cần đọc khóa chuẩn hóa được lưu trong bản ghi hoặc metadata và so sánh với khóa đang tra cứu. Nếu digest giống nhau nhưng khóa gốc khác nhau, không được ghi đè tệp hiện có. Hệ thống phải báo va chạm và dùng cơ chế phân giải đã thiết kế, chẳng hạn chỉ mục collision bucket hoặc một ID nội bộ riêng.

Nếu dùng hash như tên tệp, cần có một trong các cách sau:

- Lưu khóa gốc trong bản ghi và xác minh trước mọi cập nhật.
- Duy trì chỉ mục từ khóa chuẩn hóa sang ID/tệp, có kiểm tra nhất quán.
- Có quy trình phân giải va chạm và kiểm thử được tình huống này.

Hash không che giấu dữ liệu một cách tuyệt đối. Nếu khóa có không gian giá trị nhỏ như số điện thoại hoặc mã ngắn, người có quyền đọc thư mục có thể thử hash các giá trị dự đoán được. Nếu cần bảo vệ tên tệp khỏi việc dò đoán, hãy dùng ID ngẫu nhiên hoặc HMAC với khóa bí mật được quản lý an toàn; không nhúng bí mật vào tên hoặc mã nguồn.

## 9. Chia thư mục theo tiền tố để quản lý số lượng tệp

Khi có nhiều đối tượng, không nên mặc định đặt tất cả trong một thư mục. Có thể lấy một phần đầu của chuỗi mã hóa hoặc digest làm thư mục phân vùng.

Ví dụ:

~~~text
data/
  records/
    1a/
      k-1a02....json
    1b/
      k-1b73....json
    1c/
      k-1c44....json
~~~

Hàm tạo đường dẫn cần tạo thư mục phân vùng và bảo đảm tên file vẫn được sinh từ một quy tắc duy nhất:

~~~java
static Path shardedPath(Path recordsRoot, String stem) {
    String bucket = stem.substring(2, 4);

    return recordsRoot
        .resolve(bucket)
        .resolve(stem + ".json");
}
~~~

Đoạn mã giả định stem được tạo từ hàm mã hóa đã xác thực và có ít nhất hai ký tự hex sau tiền tố. Nếu dùng ID ngắn hoặc hash có định dạng khác, cần kiểm tra độ dài và cấu trúc trước khi lấy substring.

Số lượng bucket là một phần của định dạng lưu trữ. Đổi cách chia shard có thể làm ứng dụng tìm sai tệp cũ. Nếu cần đổi, hãy tạo phiên bản quy tắc ánh xạ hoặc viết công cụ di trú có thể đọc vị trí cũ và ghi vị trí mới an toàn.

## 10. Lưu phiên bản của quy tắc ánh xạ

Quy tắc tên tệp có thể thay đổi khi nghiệp vụ thay đổi. Ví dụ:

- Phiên bản đầu dùng mã khách hàng nguyên bản.
- Phiên bản tiếp theo chuẩn hóa Unicode về NFC.
- Phiên bản sau chuyển sang ID nội bộ.
- Phiên bản khác thêm phân vùng thư mục.

Nếu ứng dụng không ghi nhận quy tắc nào đã tạo ra tên tệp, việc đọc dữ liệu cũ có thể trở nên khó khăn.

Có thể lưu metadata của kho:

~~~json
{
  "storageFormatVersion": 2,
  "keyMappingVersion": 1,
  "keyNormalization": "NFC",
  "filenameEncoding": "lowercase-hex-utf8"
}
~~~

Thông tin này giúp ứng dụng xác định cách diễn giải đường dẫn và nội dung bản ghi. Không nên chỉ đổi hàm tạo tên tệp rồi triển khai ngay vì dữ liệu cũ vẫn nằm ở vị trí cũ.

### Quy trình đổi quy tắc

1. Xác định phiên bản ánh xạ hiện tại và quy tắc mới.
2. Tạo bộ đọc có thể tìm dữ liệu theo cả vị trí cũ và mới trong giai đoạn chuyển tiếp.
3. Kiểm tra khóa chuẩn hóa và phát hiện các trường hợp hai khóa cũ trở thành một khóa mới.
4. Di trú theo lô hoặc tạo bản sao generation mới.
5. Xác thực số lượng bản ghi, khóa duy nhất, checksum và khả năng đọc.
6. Công bố phiên bản ánh xạ mới bằng một thao tác metadata an toàn.
7. Chỉ dọn dữ liệu cũ sau khi backup và kiểm thử restore đã thành công.

Nếu hai khóa trước đây được xem là khác nhau nhưng sau chuẩn hóa mới trở thành giống nhau, không thể tự động gộp dữ liệu mà không có quy tắc nghiệp vụ. Hãy đưa trường hợp đó vào danh sách xung đột để xử lý có kiểm soát.

## 11. Xử lý đổi khóa nghiệp vụ

Giả sử đối tượng có khóa là email. Người dùng đổi email từ địa chỉ cũ sang địa chỉ mới.

Nếu tên tệp được tạo trực tiếp từ email, đổi khóa đồng nghĩa với đổi đường dẫn. Quy trình cần tránh trạng thái chỉ có tệp cũ hoặc chỉ có tệp mới mà chỉ mục lại trỏ sai.

Nếu dùng ID nội bộ, đường dẫn không thay đổi; ứng dụng chỉ cần cập nhật trường email và chỉ mục tra cứu.

### Các bước đổi khóa khi tên tệp phụ thuộc khóa

1. Khóa vùng dữ liệu liên quan để ngăn hai thao tác đổi khóa đồng thời.
2. Đọc tệp cũ và xác minh khóa bên trong đúng với khóa cũ.
3. Kiểm tra khóa mới chưa thuộc về một đối tượng khác.
4. Tạo nội dung mới với khóa mới và ghi vào tệp tạm.
5. Công bố tệp mới.
6. Cập nhật chỉ mục hoặc alias theo một giao thức commit đã xác định.
7. Dọn tệp cũ sau khi trạng thái mới đã được xác nhận.
8. Nếu lỗi xảy ra giữa các bước, chạy recovery dựa trên journal hoặc trạng thái chuyển tiếp.

Việc rename một tệp chỉ nguyên tử cho tệp đó. Nếu phải cập nhật thêm chỉ mục hoặc bản ghi liên quan, toàn bộ nghiệp vụ vẫn cần giao thức nhất quán.

## 12. Xác minh khóa khi đọc dữ liệu

Tên tệp là một gợi ý định vị, không phải bằng chứng rằng nội dung bên trong thuộc đúng đối tượng.

Khi đọc một tệp, nên kiểm tra:

- Tệp có đúng định dạng và phiên bản hỗ trợ không?
- ID hoặc khóa chuẩn hóa bên trong có khớp với khóa đang tra cứu không?
- Nội dung có đúng kiểu và có đủ trường bắt buộc không?
- Checksum hoặc độ dài bản ghi có hợp lệ không?
- Đối tượng có vi phạm quy tắc nghiệp vụ không?

Ví dụ quy trình:

~~~java
byte[] bytes = Files.readAllBytes(file);
UserRecord record = codec.decode(bytes);

String expectedKey = canonicalizeKey(requestedKey);
String storedKey = canonicalizeKey(record.businessKey());

if (!expectedKey.equals(storedKey)) {
    throw new IllegalStateException(
        "Khóa trong bản ghi không khớp với khóa tra cứu"
    );
}

record.validate();
~~~

Việc xác minh này giúp phát hiện tệp bị đặt sai tên, chỉ mục lỗi, va chạm hash hoặc thao tác di trú không hoàn chỉnh. Không nên chỉ dựa vào tên tệp rồi trả nội dung mà không kiểm tra định danh bên trong.

## 13. Xóa dữ liệu và dọn tệp mồ côi

Khi xóa một đối tượng, ứng dụng có thể cần cập nhật nhiều nơi: tệp dữ liệu, chỉ mục, cache, journal và bản backup theo chính sách lưu giữ.

Với file-per-object, cần phân biệt:

- Tệp không tồn tại vì đối tượng chưa từng được tạo.
- Tệp không tồn tại nhưng chỉ mục vẫn tham chiếu.
- Tệp tồn tại nhưng không còn chỉ mục tham chiếu.
- Tệp tạm còn sót do thao tác ghi bị gián đoạn.
- Tệp cũ còn lại sau khi đổi khóa.

Không nên dọn tệp mồ côi chỉ dựa trên việc không thấy ID trong cache. Cache có thể chưa tải đầy đủ. Hãy xác định nguồn dữ liệu chính và dùng công cụ quét, đối chiếu có thể chạy lại an toàn.

Nếu thao tác xóa phải có thể phục hồi, có thể dùng trạng thái tombstone hoặc vùng cách ly trước khi xóa vật lý. Chính sách này giúp tránh việc xóa nhầm dữ liệu do lỗi chỉ mục hoặc sự cố giữa các bước.

## 14. Bảo mật và quyền truy cập

Tên tệp có thể tiết lộ thông tin nghiệp vụ. Ví dụ, nếu email hoặc số điện thoại được dùng trực tiếp trong tên tệp, người có quyền liệt kê thư mục có thể nhìn thấy dữ liệu đó ngay cả khi nội dung tệp được mã hóa.

Một số nguyên tắc:

- Dùng ID ngẫu nhiên hoặc tên đã hash khi không cần để lộ khóa nghiệp vụ.
- Không ghi khóa bí mật, token truy cập hoặc dữ liệu xác thực vào tên tệp.
- Giới hạn quyền đọc và ghi của thư mục dữ liệu.
- Không cho request tự chọn thư mục gốc hoặc phần mở rộng tùy ý.
- Xác thực khóa trước khi tạo đường dẫn.
- Xử lý symbolic link và quyền truy cập theo mô hình đe dọa của ứng dụng.
- Không đưa toàn bộ khóa nhạy cảm vào log lỗi hoặc log đường dẫn nếu không cần.

Hash không phải mã hóa. Nếu cần khôi phục khóa, hãy lưu nó trong bản ghi được bảo vệ hoặc dùng một chỉ mục phù hợp. Nếu cần ngăn dò đoán, cân nhắc HMAC với bí mật quản lý ngoài mã nguồn hoặc ID ngẫu nhiên.

## 15. Ma trận kiểm thử cho ánh xạ khóa

| Nhóm kiểm thử | Đầu vào hoặc tình huống | Kết quả mong đợi |
|---|---|---|
| Giá trị cơ bản | Khóa chữ và số, dấu gạch, dấu gạch dưới | Tạo được tên ổn định |
| Rỗng | null, chuỗi rỗng, chuỗi chỉ có khoảng trắng | Bị từ chối theo chính sách |
| Ký tự đặc biệt | Dấu slash, backslash, dấu hai chấm, dấu hỏi, dấu sao | Được mã hóa thành ký tự an toàn, không tạo thêm thành phần đường dẫn |
| Unicode | Tiếng Việt có dấu, ký tự dựng sẵn và dạng kết hợp | Kết quả đúng theo chính sách normalization |
| Hoa thường | Hai khóa chỉ khác chữ hoa/thường | Được giữ riêng hoặc hợp nhất theo quy tắc nghiệp vụ |
| Tên dành riêng | CON, NUL, AUX, COM1 | Không tạo tên thiết bị dành riêng |
| Độ dài | Khóa ngay dưới và trên giới hạn byte | Chấp nhận hoặc từ chối rõ ràng |
| Va chạm | Hai khóa sau chuẩn hóa giống nhau; hai khóa có cùng digest trong test double | Phát hiện và không ghi đè dữ liệu khác |
| Path traversal | Chuỗi chứa ../ hoặc dấu phân cách | Không thể thoát khỏi thư mục gốc |
| Symbolic link | Thư mục con trỏ ra ngoài root | Phát hiện hoặc từ chối theo chính sách bảo mật |
| Round-trip | Mã hóa rồi giải mã | Thu lại đúng khóa chuẩn hóa |
| Di trú | Quy tắc mapping version cũ và mới | Đọc được dữ liệu cũ và xác thực dữ liệu mới |
| Đổi khóa | Khóa mới đã tồn tại hoặc tiến trình dừng giữa chừng | Không ghi đè đối tượng khác; recovery xác định được trạng thái |
| Xóa | Tệp mồ côi, chỉ mục mồ côi, tombstone | Dọn đúng theo nguồn dữ liệu chính |

Kiểm thử nên chạy trên hệ điều hành và hệ thống tệp mục tiêu. Một tên hợp lệ trên Linux chưa chắc dùng được trên Windows. Kiểm thử path traversal cần bao gồm cả đường dẫn chuẩn hóa, symbolic link và quyền truy cập thư mục.

## 16. Trình tự triển khai đề xuất

Có thể triển khai tính năng ánh xạ theo từng bước:

1. Viết đặc tả khóa: phân biệt hoa thường, khoảng trắng, Unicode và độ dài.
2. Viết hàm canonicalization và kiểm thử các trường hợp biên.
3. Chọn cách biểu diễn tên: hex, ID nội bộ hoặc hash kèm chỉ mục.
4. Viết hàm tạo Path duy nhất, chỉ nhận root đã cấu hình và khóa nghiệp vụ.
5. Kiểm tra root, thư mục con và các điều kiện symbolic link phù hợp.
6. Lưu khóa chuẩn hóa trong bản ghi để xác minh khi đọc.
7. Thiết kế khóa đồng thời, cập nhật chỉ mục và quy trình recovery.
8. Ghi phiên bản quy tắc ánh xạ trong metadata.
9. Viết công cụ kiểm tra, backup và di trú trước khi triển khai thay đổi.
10. Đo hiệu năng với số lượng tệp và kích thước khóa đại diện.

Đừng để logic ánh xạ rải rác ở nhiều lớp. Một API như KeyToPathMapper hoặc RecordPathResolver giúp quy tắc được kiểm tra tập trung và dễ thay đổi có kiểm soát.

## Checklist thiết kế

Trước khi đưa ánh xạ khóa vào sử dụng, hãy xác nhận:

- Khóa nghiệp vụ có thể thay đổi không?
- Khóa có phân biệt hoa thường không?
- Khoảng trắng đầu/cuối có ý nghĩa không?
- Có cần chuẩn hóa Unicode không?
- Tên tệp được tạo theo mã hóa có thể đảo ngược, ID nội bộ hay hash?
- Hai khóa khác nhau có thể tạo cùng tên trên hệ thống tệp mục tiêu không?
- Độ dài khóa tối đa và tên tệp tối đa được quy định ở đâu?
- Tên tệp có thể tiết lộ thông tin nhạy cảm không?
- Nội dung bản ghi có lưu khóa để xác minh khi đọc không?
- Đường dẫn có được ghép từ một thành phần đã mã hóa và root đáng tin cậy không?
- Có kiểm soát symbolic link và quyền ghi thư mục không?
- Quy tắc ánh xạ có phiên bản và kế hoạch di trú không?
- Đổi khóa, xóa và khôi phục có giao thức rõ ràng không?

## Kết luận

Khóa nghiệp vụ được tạo ra để nhận diện dữ liệu trong miền nghiệp vụ; tên tệp phải tuân theo quy tắc của hệ thống tệp. Giữa hai khái niệm cần có một hàm ánh xạ rõ ràng, ổn định và được kiểm thử.

Với khóa ngắn, mã hóa UTF-8 sang hex chữ thường có thể tạo tên tệp an toàn và đảo ngược. Với khóa có thể thay đổi hoặc chứa thông tin nhạy cảm, ID nội bộ thường giúp đường dẫn ổn định hơn. Với khóa quá dài, hash có thể rút gọn tên nhưng phải xác minh khóa gốc và có chiến lược xử lý va chạm.

Dù chọn cách nào, hãy thống nhất quy tắc canonicalization, kiểm soát độ dài, ghép Path từ thành phần đã mã hóa, xác minh khóa bên trong bản ghi và quản lý phiên bản ánh xạ. Những quy tắc này giúp ứng dụng tìm đúng dữ liệu qua nhiều lần chạy, nhiều hệ điều hành và các lần nâng cấp định dạng.

