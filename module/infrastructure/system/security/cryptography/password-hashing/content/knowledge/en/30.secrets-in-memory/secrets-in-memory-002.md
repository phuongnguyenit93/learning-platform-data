# String immutable: vì sao bí mật có thể còn trong RAM sau khi sử dụng?

**Chương:** Secret và bộ nhớ  
**Chủ đề:** String immutable  
**Phạm vi module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa hai chiều; so sánh Argon2id, bcrypt, scrypt, PBKDF2; sử dụng salt, work factor, nâng cấp hash và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **immutable string** là gì trong Java, C#, Python, JavaScript và Go; không khái quát sai sang mọi kiểu dữ liệu có tên String trong mọi ngôn ngữ.
2. Phân biệt **xóa một biến tham chiếu**, **để garbage collector thu hồi** và **ghi đè vùng nhớ thật sự**; hiểu vì sao ba thao tác này không tương đương.
3. Xác định các bản sao bí mật có thể xuất hiện khi decode HTTP, chuẩn hóa Unicode, nối chuỗi, log, serialize, encode UTF-8 hoặc gọi password KDF.
4. Đánh giá lợi ích và giới hạn của **char[]**, **byte[]**, **bytearray**, **Buffer**, **Span<byte>** và các API zeroization.
5. Thiết kế đường xử lý password/pepper/token trong RAM với **vòng đời ngắn nhất khả thi**, không log và không lưu lại bản rõ.
6. Nắm các lớp giảm rủi ro từ crash dump, swap, heap inspection, APM, tracing, queue và dữ liệu nhạy cảm trong exception.
7. Thực hành qua ví dụ Java, Python và Node.js; xây dựng checklist và ma trận kiểm thử an toàn cho luồng đăng nhập, đổi và khôi phục mật khẩu.

## 1. Tình huống: password đã hash, tại sao vẫn phải lo RAM?

Một ứng dụng tiếp nhận yêu cầu đăng nhập:

~~~text
POST /login
  username = alice@example.test
  password = [bí mật người dùng nhập]

Server:
  đọc request
  → xác định account
  → lấy Argon2id verifier + salt + parameters
  → verify password
  → trả thành công hoặc thất bại
~~~

Nếu mật khẩu được lưu trong DB bằng **Argon2id** với salt riêng và work factor phù hợp, máy chủ đã có một lớp quan trọng chống **dò đoán mật khẩu ngoại tuyến từ dữ liệu DB bị lộ**.

Nhưng trong khoảng thời gian xử lý request, máy chủ vẫn phải **tiếp nhận mật khẩu dạng có thể sử dụng để verify**. Tùy ngôn ngữ và thư viện, bí mật có thể tồn tại dưới các dạng:

- String chứa password do HTTP framework tạo.
- Byte array UTF-8 được dùng khi gọi KDF.
- Một chuỗi khác sau khi chuẩn hóa Unicode.
- Bản sao tạm do serialization hoặc middleware.
- Buffer nội bộ của native cryptography library.
- Dữ liệu bị đưa vào log, trace, error report hoặc heap dump ngoài ý muốn.

**Hashing an toàn khi lưu trữ không tự xóa mọi bản sao password khỏi bộ nhớ.** Một hệ thống cần đồng thời bảo vệ password verifier trên đĩa và bí mật đang đi qua RAM.

### Điều quan trọng cần phân biệt

| Tình huống | Dữ liệu có nguy cơ | Phòng vệ chủ yếu |
| --- | --- | --- |
| Đối phương có bản sao database hash | Salt, encoded verifier, metadata | Password KDF, salt riêng, cost phù hợp, bảo vệ DB |
| Đối phương đọc RAM trong lúc xác minh | Password candidate, pepper, token, buffer trung gian | Giảm vòng đời, hạn chế bản sao, phân quyền process/host |
| Crash dump hoặc heap dump bị lộ | Nội dung RAM tại thời điểm snapshot | Chính sách dump, ACL, mã hóa/lưu giữ ngắn, scrub ở các nơi kiểm soát được |
| APM/request logging ghi body | Password plaintext trong log lưu dài | Redaction/allowlist telemetry, không thu request body |
| Secret manager hoặc KMS bị xâm phạm | Pepper/HMAC key, token dịch vụ | Quyền tối thiểu, isolation, rotation và audit |

Giảm thời gian tồn tại trong RAM là **giảm bề mặt tấn công**, không phải bảo đảm tuyệt đối rằng mọi dấu vết bí mật đã biến mất.

## 2. Immutable string nghĩa là gì?

Một đối tượng **immutable** không cho phép thay đổi nội dung của chính đối tượng đó sau khi nó được tạo qua API bình thường. Khi lập trình viên thực hiện một phép “thay đổi” như nối thêm chuỗi hay thay thế ký tự, runtime thường tạo **giá trị chuỗi mới** hoặc duy trì biểu diễn nội bộ tương đương.

Ví dụ khái niệm:

~~~python
password = "example-secret"
password = "masked"   # Gán biến sang chuỗi khác.
~~~

Sau dòng thứ hai, tên biến **password** trỏ tới một giá trị khác. Nhưng điều này **không nói rằng các byte của chuỗi cũ đã bị ghi đè**. Chuỗi cũ có thể:

- Còn tham chiếu từ nơi khác.
- Nằm trong bộ nhớ cho đến khi garbage collector xử lý.
- Được runtime intern, cache hoặc chia sẻ.
- Đã bị sao chép vào vùng nhớ khác trong quá trình encode/concatenate.
- Xuất hiện trong một snapshot RAM đã được chụp trước đó.

Vì thế:

> **Gán lại biến, đặt biến bằng null hoặc gọi garbage collector không phải thao tác xóa bí mật có bảo đảm.**

### Những ngôn ngữ có hành vi khác nhau

| Ngôn ngữ/kiểu | Có immutable theo API thông thường? | Điểm cần chú ý |
| --- | --- | --- |
| **Java String** | Có | Nội dung String không được thay tại chỗ; String có thể tồn tại/copy trong heap |
| **C# string** | Có | Không thể chủ động zero nội dung bằng một assignment thông thường |
| **Python str** | Có | str là immutable; encode sang bytes thường tạo dữ liệu khác |
| **JavaScript string** | Có | JS engine có thể quản lý chuỗi bằng nhiều biểu diễn nội bộ; không có API wipe nội dung string |
| **Go string** | Có | Byte sequence của string bất biến; đổi sang []byte có thể tạo bản sao |
| **Rust String** | **Không** cùng nghĩa trên | Rust String là bộ đệm chuỗi UTF-8 sở hữu được và có thể sửa, nhưng reallocation/copy và tối ưu compiler vẫn cần chú ý |

**Không nên phát biểu “mọi String trong mọi ngôn ngữ đều immutable”.** Tiêu đề bài này nói về nhóm kiểu immutable thường gặp trong những runtime ứng dụng web/backend; riêng Rust String cần đánh giá theo đặc tính ownership và thư viện zeroization.

## 3. Reassignment, garbage collection và zeroization khác nhau thế nào?

Giả sử mật khẩu vừa được dùng để verify:

~~~text
RAM (minh họa):
  Vùng A: chuỗi "correct horse ..." (immutable String)
  Vùng B: byte UTF-8 dùng cho Argon2id
  Vùng C: buffer tạm của thư viện native

password = null
  -> chỉ bỏ một tham chiếu ở ứng dụng
  -> chưa chắc thay đổi Vùng A, B hoặc C

GC chạy
  -> runtime có thể thu hồi Vùng A khi không còn tham chiếu
  -> không cam kết từng byte trong vùng nhớ được overwrite ngay
  -> vẫn không tự xử lý Vùng B/C nếu chúng có vòng đời khác

wipe bytearray B
  -> cố ghi đè đúng Vùng B mà ứng dụng đang sở hữu
  -> không bảo đảm A/C hoặc bản sao khác đã bị xóa
~~~

### Ba khái niệm

**Reassignment / bỏ tham chiếu:** biến không còn giữ địa chỉ/giá trị cũ. Đây là thao tác quản lý logic, không phải thanh tẩy dữ liệu.

**Garbage collection (GC):** runtime quyết định khi nào vùng nhớ không còn tham chiếu được thu hồi để tái sử dụng. Thời điểm GC và nội dung byte còn lại có thể không được bảo đảm; GC cũng có thể di chuyển/sao chép object.

**Zeroization / scrubbing:** chủ động ghi giá trị trung tính (thường là 0) lên một vùng nhớ được kiểm soát. Đây là một kỹ thuật giảm rủi ro nhưng chỉ có hiệu lực trong **phạm vi buffer cụ thể** và còn phụ thuộc việc compiler/runtime có giữ thao tác ghi đè hay không.

Bởi vậy, câu “đã xóa biến password khỏi bộ nhớ” là khẳng định quá mạnh nếu chỉ có lệnh gán lại hoặc gọi GC.

## 4. Vì sao immutable string đặc biệt bất lợi khi giữ bí mật?

Immutable string mang nhiều lợi ích lập trình: dễ dùng, ít thao tác sửa trạng thái, có thể dùng trong collections hoặc caching. Nhưng với dữ liệu nhạy cảm, immutable string có những giới hạn:

1. Không có API chung để **ghi đè nội dung tại chỗ** bằng 0 một cách được hỗ trợ và bảo đảm.
2. Phép cộng/nối chuỗi có thể tạo **chuỗi mới**, trong khi chuỗi cũ vẫn tồn tại một thời gian.
3. Unicode normalization, encode/decode, format, slicing có thể tạo **các biểu diễn bổ sung** của cùng bí mật.
4. Một số runtime có **interning** hoặc chia sẻ chuỗi; bí mật được viết thành string literal thậm chí có thể đi vào binary/constant pool.
5. Framework có thể giữ request DTO, context, closure hoặc exception chứa chuỗi đến sau khi handler kết thúc.
6. Garbage collector không phải công cụ xóa an toàn theo thời gian thực.
7. Không thể suy ra từ một lần heap dump “không thấy mật khẩu” rằng mọi thời điểm đều không có nó.

### Ví dụ Java

~~~java
String password = new String(suppliedChars);
String extra = password + "!";

// password và extra là các String riêng về mặt logic.
// password = null không xóa nội dung cả hai.
password = null;
extra = null;
~~~

Đây chỉ là **ví dụ để hiểu vấn đề**, không phải khuyến nghị tạo String từ mật khẩu thật. Trong production, không nên đưa mật khẩu vào String một cách không cần thiết nếu có thể dùng API tiếp nhận buffer có thể xóa.

### Ví dụ Python

~~~python
secret = "not-a-real-password"
other = secret + "-suffix"

secret = None
other = None

# Không có cơ sở để khẳng định mọi byte trước đó đã được zero.
~~~

Nếu có ý định zero, phải chọn **kiểu dữ liệu và API phù hợp từ lúc tiếp nhận**, nhưng vẫn đánh giá các bản sao ở HTTP parser và thư viện.

## 5. Bản sao phát sinh ở đâu trong một luồng login?

Hãy theo dõi dữ liệu thay vì chỉ nhìn vào biến cuối cùng:

~~~mermaid
flowchart TD
    A["Browser/mobile: password input"] --> B["TLS termination/proxy"]
    B --> C["HTTP body buffer"]
    C --> D["Framework parser / request DTO"]
    D --> E["String password"]
    E --> F["Unicode normalization nếu profile quy định"]
    F --> G["UTF-8 bytes"]
    G --> H["Password KDF verify"]
    H --> I["Kết quả đúng/sai"]
    D -. "Rủi ro" .-> J["Debug log / tracing / APM"]
    E -. "Rủi ro" .-> K["Exception / string interpolation"]
    F -. "Bản sao" .-> L["Temporary text object"]
    G -. "Bản sao" .-> M["Native KDF buffer"]
~~~

Một lệnh wipe ở bước G không thể xóa mọi nơi khác. Các bản sao có thể phát sinh bởi:

| Nơi phát sinh | Ví dụ | Hướng phòng vệ |
| --- | --- | --- |
| Proxy/load balancer | Debug dump raw request | Không bật body capture với auth routes |
| HTTP framework | JSON field được tạo thành String | Minimize lifecycle; không lưu DTO lâu |
| Middleware | Log request body hoặc exception | Redact/allowlist; không dựa vào tự động che mọi trường |
| Unicode normalization | NFC tạo chuỗi mới | Thực hiện thống nhất một lần, giảm biến đổi dư |
| Encoding | String.encode / getBytes | Kiểm soát buffer trả về và thời điểm giải phóng |
| Application logic | Concatenate password vào message | Không nối password vào chuỗi log/SQL/error |
| Password KDF | Copy sang native stack/heap | Dùng thư viện đáng tin, nghiên cứu cam kết clear memory |
| Telemetry/APM | Trace attributes chứa headers/body | Chặn từ nguồn thu thập, lọc secrets |
| Queue/cache | Retry job lưu raw password | Không đưa password vào hàng đợi hoặc cache |
| Crash dump/heap dump | Snapshot vùng nhớ process | Bảo vệ/giảm lưu trữ dump và quyền truy cập |

Điều quan trọng là **data flow**. Không thể bảo vệ password chỉ bằng việc đổi một biến từ String sang byte[] nếu ba middleware trước đó vẫn giữ plaintext trong nhiều request objects.

## 6. Có nên dùng char[], byte[] hoặc Buffer thay String?

Trong một số ngôn ngữ, có thể chọn vùng nhớ **mutable**, tức nội dung của buffer có thể được thay đổi sau khi dùng.

| Kiểu | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Java char[] | Có thể fill zero; nhiều API nhập password hỗ trợ | Thư viện KDF có thể tạo String/byte[]; char là UTF-16 code unit |
| Java byte[] | Giữ bytes đầu vào KDF, có thể ghi đè | JVM/GC/JNI có thể sao chép; không bảo đảm mọi bản sao |
| Python bytearray | Có thể sửa byte; phù hợp một số API bytes-like | Nếu nguồn là str immutable thì str vẫn tồn tại |
| Node.js Buffer | Có thể fill zero sau khi dùng | JavaScript string gốc và native copies vẫn còn |
| C# byte[] / Span<byte> | Có thể clear bằng API phù hợp | Không xóa mọi string/copy khác, phụ thuộc managed/native boundary |
| Go []byte | Có thể ghi đè phần tử | Chuyển từ string thường không làm string gốc bị xóa |
| Rust Vec<u8> + zeroization library | Chủ động quản lý buffer, có hỗ trợ zeroization | Không đảm bảo không có bản sao, snapshot, optimizer/runtime ngoài phạm vi |

**Mutable buffer là một công cụ giảm rủi ro, không phải lời hứa “bảo đảm bí mật biến mất khỏi RAM”.** Phải xem cả đường dữ liệu từ lúc request được nhận và cách thư viện xử lý input.

### Nguyên tắc thiết kế

1. Tránh chuyển password sang nhiều đối tượng trung gian không cần thiết.
2. Ưu tiên API KDF uy tín chấp nhận dữ liệu phù hợp mà không cần nối chuỗi hoặc serialize.
3. Nếu dùng mutable buffer, xóa **trong finally/defer/dispose** hoặc cơ chế lifecycle tương đương.
4. Không dùng zeroization thay cho rate limit, MFA, memory isolation và phòng leak ở log/dump.
5. Không kỳ vọng xóa buffer là đủ nếu còn String gốc trong request DTO hoặc một native copy.

## 7. Ví dụ Java: nhận char[] và xóa bản sao mình kiểm soát

Java String là immutable. Java Console cung cấp readPassword để đọc mật khẩu vào **char[]**, tránh buộc ứng dụng tạo String mới ngay tại bước nhập từ terminal.

~~~java
import java.io.Console;
import java.util.Arrays;

public class PasswordInputExample {
    public static void main(String[] args) {
        Console console = System.console();
        if (console == null) {
            throw new IllegalStateException("Requires a real console");
        }

        char[] passwordChars = console.readPassword("Password: ");
        if (passwordChars == null) {
            return;
        }

        try {
            // Ví dụ: giao passwordChars tới API verify hỗ trợ char[].
            // Không chuyển thành new String(passwordChars) chỉ để tiện log.
            // passwordKdf.verify(passwordChars, storedVerifier);
            System.out.println("Password received for a protected operation");
        } finally {
            Arrays.fill(passwordChars, '\0');
        }
    }
}
~~~

### Phải hiểu đúng điều gì?

- **readPassword** không in lại mật khẩu như terminal input thông thường.
- **Arrays.fill** làm việc với đúng mảng char[] do ví dụ quản lý.
- Nó **không chứng minh** không có bản sao ở JVM/console/native layer.
- Đoạn code **không tự xác minh password**; dòng passwordKdf.verify chỉ là placeholder để minh họa cách truyền dữ liệu.
- Trong web server, framework thường đã decode form/JSON thành String **trước khi** ứng dụng nhận biến. Không thể áp dụng trực tiếp mẫu terminal rồi kết luận web server đã tránh String.

### Một lưu ý về char và Unicode

Java char là **UTF-16 code unit**, không phải một Unicode code point bất kỳ. Chữ ngoài BMP như emoji có thể dùng **surrogate pair** gồm hai char.

Nếu ứng dụng chuẩn hóa Unicode trước KDF, chuyển char[] sang String có thể tạo một String immutable mới. Khi đó cần cân nhắc lợi ích/chi phí của lựa chọn profile, cách encoder xử lý đầu vào, và giới hạn những bản sao do chương trình tự tạo.

**Không đổi Unicode normalization chỉ để tránh String tạm** nếu điều đó làm thay đổi mật khẩu được chấp nhận. Tính tương thích của verifier vẫn là điều kiện bảo mật quan trọng.

## 8. Ví dụ Python: str, bytes và bytearray

Python có **str** immutable và **bytes** immutable. **bytearray** cho phép thay đổi từng byte.

~~~python
import hashlib
import hmac
from secrets import token_bytes

# Chỉ fixture giả; không lấy từ người dùng thật.
password_text = "demo-passphrase-do-not-use"
password_bytes = password_text.encode("utf-8")

# bytes không hỗ trợ sửa từng byte tại chỗ.
mutable_copy = bytearray(password_bytes)

try:
    salt = token_bytes(16)
    derived_key = hashlib.scrypt(
        mutable_copy,
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
        maxmem=64 * 1024 * 1024,
    )
    # Chỉ để minh họa; trong verify thật expected cần lấy từ
    # password verifier đã lưu, cùng scheme/salt/parameters.
    expected = derived_key
    matched = hmac.compare_digest(derived_key, expected)
    assert matched
finally:
    # Xóa buffer mutable_copy mà ứng dụng sở hữu.
    for i in range(len(mutable_copy)):
        mutable_copy[i] = 0

# password_text và password_bytes là immutable và có thể còn
# tồn tại trong RAM; việc xóa mutable_copy KHÔNG xóa chúng.
~~~

**Không sử dụng code trên làm chức năng xác thực production.** Đoạn demo đặt expected bằng derived_key để cho thấy thao tác kỹ thuật, không kiểm chứng bí mật nào cả; trong ứng dụng thật, expected phải được lấy từ record có format/metadata đã validate, và password input phải theo profile thống nhất.

### Làm sao giảm bản sao ở Python?

Có thể tránh tạo một đối tượng bytes trung gian không cần thiết bằng cách tạo bytearray trực tiếp từ text:

~~~python
password_text = "demo-passphrase-only"
buf = bytearray(password_text, "utf-8")
try:
    # Giao buf cho API nhận bytes-like object, theo thư viện.
    pass
finally:
    for i in range(len(buf)):
        buf[i] = 0
~~~

Nhưng **password_text vẫn là str immutable**. Nếu nguồn vào là getpass.getpass hoặc JSON request parser, string nguồn có thể đã được tạo trước khi bytearray xuất hiện.

Trong Python cấp cao, không có API phổ quát bảo đảm zero toàn bộ mọi bản sao của str; không nên đưa ra lời cam kết đó. Nếu yêu cầu mức kiểm soát bộ nhớ nghiêm ngặt, cần đánh giá kiến trúc/ngôn ngữ/thư viện và môi trường thực thi chuyên biệt.

### Vì sao không cố gọi del và gc.collect?

~~~python
password_text = "secret-example"
password_text = None

# gc.collect() không phải secure memory wipe.
~~~

del hoặc gán None chủ yếu loại bỏ reference. Bộ nhớ có thể tồn tại hoặc được tái sử dụng vào lúc runtime chọn, không có cam kết byte được overwrite ngay.

## 9. Ví dụ Node.js: Buffer có thể fill, string gốc thì không

Trong Node.js, JavaScript string là immutable, còn Buffer cho phép thay đổi byte.

~~~javascript
// Ví dụ minh họa, không phải login handler hoàn chỉnh.
async function verifyWithMutableBuffer(passwordText, storedVerifier, verifyKdf) {
  // passwordText là JavaScript string do layer gọi đã tạo.
  const inputBuffer = Buffer.from(passwordText, "utf8");

  try {
    // verifyKdf là API thư viện KDF thực, đã được cấu hình an toàn.
    // Không dùng so sánh trực tiếp với plaintext.
    return await verifyKdf(inputBuffer, storedVerifier);
  } finally {
    // Chỉ ghi đè vùng byte của inputBuffer hiện tại.
    inputBuffer.fill(0);
  }
}
~~~

**Giới hạn:**

- Buffer.fill(0) không xóa JavaScript string passwordText.
- verifyKdf có thể đã copy dữ liệu vào native layer hoặc buffer khác.
- Nếu ghi nội dung passwordText vào log/trace thì Buffer.fill không tác động tới dữ liệu đó.
- Không dùng Buffer.from("real-password") trong source code: string literal có thể nằm trong code/bundle và sống lâu.
- Kiểm tra API thư viện có thật sự chấp nhận Buffer không; đừng thêm chuyển đổi Buffer → String nếu không cần thiết.

**Không tự viết password hashing bằng một SHA-256 đơn giản** chỉ vì muốn tránh String. Hãy dùng thư viện Argon2id/scrypt/bcrypt/PBKDF2 uy tín, với salt và cost được duyệt.

## 10. Một số khác biệt .NET, Go và Rust

### .NET

C# string immutable, không phù hợp khi cần chủ động xóa từng byte password. Mảng byte hoặc Span<byte> có thể xóa trong phạm vi ứng dụng sở hữu. Với vùng nhớ byte phù hợp, .NET có API CryptographicOperations.ZeroMemory nhằm hỗ trợ xóa nội dung buffer.

Tuy nhiên, nếu trước đó password được chứa trong string của ASP.NET request DTO hoặc đã được encode thành nhiều byte arrays, xóa một Span<byte> không xóa những vùng khác.

**Không coi SecureString là câu trả lời mặc định cho mọi ứng dụng .NET hiện đại.** Cần đọc hướng dẫn nền tảng và đánh giá thực tế vì việc quản lý/interop vẫn có thể tạo các bản sao, và SecureString không bảo đảm an toàn trước mọi mô hình tấn công.

### Go

Go string có nội dung bất biến, còn []byte có thể sửa. Chuyển từ string sang []byte để xử lý sẽ không làm string ban đầu bị xóa; runtime, compiler và GC có thể tạo những bản sao khác. Nếu dùng []byte, xóa đúng buffer sau khi không cần, nhưng không tuyên bố đã zero toàn bộ process memory.

### Rust

Rust String là bộ đệm UTF-8 sở hữu có thể được sửa; nó khác Java String. Nhưng resize, allocation, buffer growth, clone và format! vẫn có thể sinh bản sao. Những crate zeroization chuyên biệt như zeroize giúp xử lý việc compiler tối ưu xóa memory trong các trường hợp được hỗ trợ.

**Ngay cả ở Rust, zeroization không chứng minh bí mật chưa từng được copy hoặc swap ra nơi khác.** Cần đánh giá toàn bộ boundary với thư viện KDF và hệ điều hành.

## 11. UTF-8, Unicode normalization và bản sao bí mật

Trong module password hashing, việc hỗ trợ Unicode nhất quán có thể đòi các bước:

~~~text
HTTP text password
  ↓ strict Unicode handling
NFC text hoặc input profile khác
  ↓ UTF-8 encode
password byte buffer
  ↓ password KDF
verify result
~~~

Mỗi bước có thể sinh object mới, đặc biệt trong runtime sử dụng immutable string.

### Đừng chọn giải pháp xóa memory bằng cách phá input profile

Không được âm thầm bỏ normalization hoặc thay encoding vì mục tiêu giảm bản sao nếu điều đó làm mất khả năng đăng nhập của người dùng hiện có. Một password verifier đã tạo từ NFC UTF-8 cần được verify với **cùng profile**.

Một số rủi ro khi muốn “giảm cấp phát”:

- Encode sai giữa Java UTF-16 và bytes UTF-8.
- Cắt chuỗi Unicode tại code unit làm hỏng surrogate pair.
- Dùng trim/casefold làm thay đổi bí mật.
- Thay NFC bằng NFKC khi chưa version hóa.
- Cắt bytes để tránh giới hạn bcrypt 72 byte.
- Chọn giải pháp native tự viết có lỗi bảo mật hơn thư viện đã được kiểm thử.

**Ưu tiên tính đúng đắn của password KDF và input profile, sau đó tối ưu data flow để giảm bản sao một cách có kiểm chứng.**

### Bcrypt và giới hạn 72 byte

Nhiều triển khai bcrypt lịch sử chỉ xét **72 byte đầu tiên** của password, không phải 72 ký tự. Chuỗi có tiếng Việt hoặc emoji có thể vượt ngưỡng dù số ký tự trông ngắn.

Trong ứng dụng mới, không tự cắt buffer ở 72 byte. Nếu thư viện từ chối input dài, xử lý theo chính sách rõ. Nếu legacy từng cắt âm thầm, việc verify một password dài chỉ chứng minh phần đã được sử dụng, **không chứng minh suffix**. Khi nâng cấp sang Argon2id, cần quy trình step-up/đặt lại mật khẩu có kiểm soát.

## 12. Password hash một chiều không đồng nghĩa “password không bao giờ ở RAM”

Cần phân biệt:

**At rest (trong DB):** lưu password verifier một chiều bằng Argon2id/scrypt/bcrypt/PBKDF2, salt riêng, work factor. Không lưu password plaintext và không mã hóa hai chiều password chỉ để “quên đi có thể lấy lại”.

**In transit:** bảo vệ kết nối bằng TLS; cân nhắc TLS termination ở proxy, không để middleware dump request body.

**In use (trong RAM):** password candidate tồn tại trong thời gian cần hash/verify; có thể được copy qua nhiều runtime boundary; cần giảm lifetime và số nơi chạm vào nó.

~~~text
Argon2id(password, salt, params) = verifier

Không suy ra:
  "password đã bị xóa khỏi mọi RAM buffer"

Chỉ suy ra:
  verifier được tính bằng hàm password KDF đúng,
  với đầu vào được cung cấp vào lúc xử lý.
~~~

Argon2id dùng nhiều RAM nhằm tăng chi phí đoán mật khẩu offline. Không nên hiểu memory-hardness là cơ chế “xóa password cho sạch RAM”; đó là hai thuộc tính bảo mật khác nhau.

## 13. Pepper và HMAC key: bí mật có vòng đời dài hơn password candidate

Password ứng viên thường chỉ cần trong một request. **Pepper** hoặc HMAC key của hệ thống có thể được nhiều request dùng lại và nằm trong memory lâu hơn.

Ví dụ:

~~~text
DB:
  account_id
  argon2id_verifier
  salt/parameters
  pepper_id (nếu hệ thống có dùng)

Secret manager / KMS / HSM:
  pepper secret thực tế
~~~

Quy tắc bảo vệ:

1. **Không lưu pepper cùng password hash trong DB** và không nhét pepper vào log/error.
2. Quản lý truy cập theo quyền tối thiểu; xác định account/service nào được phép dùng key.
3. Khi ứng dụng cần pepper trong RAM, giảm nơi lưu/copy, hạn chế cache ngoài ý muốn.
4. Nếu dùng KMS/HSM có API **thực hiện phép toán trong vùng bảo vệ** mà không trả raw key, cân nhắc kiến trúc đó khi phù hợp và benchmark.
5. Có kế hoạch rotation, phiên bản khóa, xử lý pepper bị lộ và thất bại truy cập secret manager.
6. Nếu pepper bị thiếu hoặc KMS lỗi, **fail closed**; không tự bypass pepper rồi verify password bằng đường yếu hơn.
7. Không biến request rate-limit thành vô số cuộc gọi KMS đắt tiền; cần capacity và admission controls.

### Khi nào có thể giữ pepper trong cache RAM?

Đôi khi secret manager latency hoặc quota khiến hệ thống cần cache key trong một thành phần đáng tin. Đây là **đánh đổi bảo mật–khả dụng**. Nếu cache, phải có:

- Phạm vi process/container và quyền truy cập rõ ràng.
- TTL/rotation/invalidations có kiểm soát.
- Chính sách xử lý memory dump, hibernation và debugging.
- Bảo vệ secret khi lỗi crash/deploy.
- Audit và giám sát truy cập.

Không thể nói “chỉ cần lấy pepper từ secret manager là pepper không xuất hiện trong RAM”. Nếu ứng dụng tự tính HMAC hoặc đưa pepper vào KDF, tại thời điểm dùng vẫn có một dạng secret trên máy, trừ khi thiết kế dùng các phép toán được thực hiện trong boundary chuyên dụng.

## 14. Những nguồn rò rỉ RAM ngoài lập trình viên tưởng tượng

### 14.1. Heap dump và crash dump

Khi một ứng dụng gặp lỗi, runtime hoặc công cụ vận hành có thể tạo heap dump/core dump. Snapshot có thể chứa object với password, token hoặc pepper ở thời điểm được chụp.

Phòng vệ:

- Chỉ cho phép dump trong môi trường/luồng được phê duyệt.
- Hạn chế người được kích hoạt, đọc và tải dump.
- Mã hóa dump khi lưu/chuyển và áp dụng retention ngắn.
- Không tự động đính kèm heap dump vào ticket công khai.
- Cân nhắc tắt dump ở môi trường nhạy cảm nếu nhu cầu vận hành cho phép.
- Nếu xảy ra sự cố lộ dump, đánh giá khả năng rò plaintext password, token phiên hoặc khóa.

### 14.2. Swap, hibernation và pagefile

Hệ điều hành có thể chuyển những trang bộ nhớ sang bộ nhớ phụ hoặc tạo hibernation image. Khi đó bí mật từng ở RAM có thể xuất hiện trên thiết bị lưu trữ, tùy hệ điều hành và cấu hình.

Các lựa chọn như mã hóa swap, hạn chế paging đối với vùng nhớ rất nhạy cảm, tắt hibernation hoặc memory locking **có đánh đổi tài nguyên/vận hành**. Không bật mlock cho mọi buffer Argon2id mà không tính giới hạn RAM và sự cố OOM.

### 14.3. Tracing, monitoring và profiling

APM, tracing và framework debugging có thể thu request body hoặc biến môi trường. Đây là đường leak phổ biến hơn kịch bản attacker đọc byte dư trong heap.

**Đối với endpoint mật khẩu, cách tốt là không thu plaintext ngay từ đầu**, thay vì thu rồi hy vọng một regex redaction sẽ bắt được mọi biến thể trường.

### 14.4. Swap của tư duy: đưa password vào queue để retry

Một hàng đợi xử lý bất đồng bộ có thể lưu plaintext password nhiều giờ. Việc serialize password vào queue hoặc cache đồng nghĩa mở rộng thời gian và phạm vi lộ.

Thông thường **không nên queue raw password** cho mục đích “retry login”. Password verify phải diễn ra trong request/session được bảo vệ và có hạn thời gian. Nếu xử lý KDF dưới tải cao, dùng hàng đợi trong bộ nhớ có giới hạn và lifetime ngắn, không lưu plaintext bền vững.

### 14.5. Container và multi-tenancy

Containerization giúp cô lập nhưng **không mặc định loại bỏ khả năng process/host administrator hoặc kernel-level attacker đọc dữ liệu**. Cần hardening host, quyền tối thiểu, giới hạn debugger/proc access, bản vá và giám sát.

## 15. Threat model: xóa buffer giải quyết được gì và không giải quyết được gì?

Một kỹ thuật zeroization tốt phải phù hợp với mô hình đe dọa thực tế.

| Đối phương có thể làm gì? | Xóa mutable buffer có thể giúp? | Biện pháp bổ sung |
| --- | --- | --- |
| Đọc snapshot sau khi request đã kết thúc | Có thể giảm xác suất thấy buffer đã được xóa | Hạn chế dump và bản sao |
| Đọc memory đúng lúc verify đang chạy | **Không ngăn hoàn toàn** vì bí mật cần dùng | Cô lập process/host, hạn chế quyền đọc |
| Đọc logs hoặc traces | Không, nếu log đã ghi plaintext | Không thu secrets, redaction tại nguồn |
| Có bản sao DB hash | Không trực tiếp | Argon2id/scrypt/bcrypt/PBKDF2, salt, cost |
| Đọc swap/hibernation cũ | Không đảm bảo xóa bản ghi đã xuất ra disk | Hệ điều hành/storage encryption policy |
| Có RCE trong cùng process | Có thể tiếp tục đọc dữ liệu live hoặc hook trước wipe | Ngăn RCE, least privilege, isolation |
| Có quyền admin trên host | Có thể vượt nhiều lớp bảo vệ tại process | Host/hardware isolation, quy trình truy cập đặc biệt |
| Có quyền xem APM dashboard | Wipe buffer không xóa telemetry đã gửi | Chặn capture và bảo vệ retention |

**Zeroization là defense-in-depth.** Không được trình bày nó như biện pháp thay thế việc ngăn RCE, bảo vệ host, MFA hoặc password hashing.

## 16. Quy trình xử lý password candidate thực tế

Một luồng verify nên được thiết kế để không làm secret sống lâu không cần thiết:

~~~mermaid
flowchart TD
    A["Nhận request có password"] --> B["Kiểm tra body size và source/account rate limit"]
    B --> C["Lookup account/verifier"]
    C --> D["Validate scheme, version, cost bounds"]
    D --> E["Tạo input bytes theo Unicode profile"]
    E --> F["Giới hạn KDF concurrency"]
    F --> G["Gọi thư viện verify Argon2id/bcrypt/scrypt/PBKDF2"]
    G --> H["Ghi kết quả đúng/sai, không ghi password"]
    H --> I["Giải phóng tham chiếu; wipe mutable buffers sở hữu"]
    I --> J["MFA / risk policy / cấp session"]
~~~

### Giảm dữ liệu phải di chuyển

- Không trả password từ service sang service chỉ để lấy kết quả verify nếu có thể đặt verifier ở boundary hợp lý.
- Không đẩy password vào event bus hoặc audit pipeline.
- Không dùng password làm cache key hoặc tracing attribute.
- Không ghép password vào SQL string, HTTP URL, error message, exception cause hay log interpolation.
- Hạn chế lưu request body trong middleware sau khi auth handler đã xử lý.
- Giới hạn thời gian KDF task được chờ trong queue để không giữ nhiều password candidates lâu hơn cần thiết.
- Đảm bảo cleanup trong cả đường đúng, sai, exception và timeout.

### Không làm hại cơ chế xác thực vì mục tiêu wipe

Một đoạn code gọi GC liên tục sau mỗi login có thể làm dịch vụ chậm, không bảo đảm wipe và tăng DoS. Xóa mutable buffer đúng phạm vi nên được kết hợp với input limit, KDF admission và thư viện đáng tin, không phải với việc thay password KDF bằng SHA-256 nhanh một vòng.

## 17. Độ dài và chi phí KDF liên quan tới vòng đời RAM

Password KDF được thiết kế tiêu tốn tài nguyên để làm chậm **offline guessing**:

| KDF | Điểm chính | Liên quan bộ nhớ |
| --- | --- | --- |
| **Argon2id** | Memory-hard với m/t/p | Vùng làm việc lớn, concurrency phải được giới hạn |
| **scrypt** | Memory-hard với N/r/p | Tiêu thụ RAM và CPU theo tham số |
| **bcrypt** | CPU work factor gần lũy thừa theo cost | Thận trọng 72-byte input legacy |
| **PBKDF2-HMAC** | Iterations chủ yếu làm tốn CPU | Không memory-hard như Argon2id/scrypt |

Ví dụ một verify Argon2id dùng 64 MiB vùng làm việc và có 40 phép chạy đồng thời có thể cần khoảng **2,5 GiB RAM cho KDF** chưa kể overhead. Đây là lý do cần rate limiting và giới hạn concurrent KDF. Không nhầm **làm KDF đắt** với **giữ password plaintext trong RAM càng lâu càng tốt**.

Thư viện Argon2id có thể sử dụng vùng nhớ lớn chứa state mật mã, nhưng việc nó có xóa vùng làm việc hay không phụ thuộc implementation và cấu hình; cần xem cam kết cụ thể của thư viện, không tự suy đoán từ tên thuật toán.

## 18. Những anti-pattern phổ biến

| Anti-pattern | Vì sao có vấn đề | Cách thay thế |
| --- | --- | --- |
| Reassign String sang null rồi tuyên bố đã wipe | Chỉ bỏ reference | Đánh giá mutable buffers và bản sao; giảm lifetime |
| Gọi GC ngay sau verify | GC không bảo đảm zero bytes | Không dùng GC như secure erase |
| Ghi password vào request log rồi redact sau | Bản plaintext có thể đã lưu hoặc chuyển đi | Không capture ở nguồn |
| Nối password vào exception message | Crash report có thể giữ secrets | Lỗi chung, correlation ID |
| Lưu password trong queue retry | Kéo dài thời gian và phạm vi lộ | Không persist raw password |
| Hardcode password/pepper bằng String literal | Có thể sống trong binary/constant pool | Secret manager và đường cấp bí mật an toàn |
| Chỉ wipe một bytearray rồi nói toàn process sạch | String và native copies có thể còn | Threat model toàn data flow |
| Dùng char[] nhưng lại gọi new String(char[]) để hash | Tạo immutable copy | Chọn API KDF nhận dữ liệu phù hợp |
| Chuyển toàn bộ Unicode sang ASCII để tránh copy | Thay đổi bí mật, mất passphrase quốc tế | Profile Unicode đúng, nhất quán |
| Cắt input bcrypt ở 72 byte một cách im lặng | Suffix không được kiểm tra | Từ chối/đường migration có kiểm soát |
| Chạy nhiều KDF trong mỗi fallback | Tốn CPU/RAM và mở rộng thời gian giữ secret | Dispatch theo metadata đáng tin |
| Dùng SHA-256 trực tiếp cho password để đỡ memory | Offline guessing rất nhanh | Password KDF an toàn |
| Bỏ pepper khi KMS lỗi | Tạo đường hạ cấp xác thực | Fail closed |
| In secret ra console để debug rồi xóa biến | Log tồn tại độc lập với bộ nhớ | Test fixture giả, telemetry không chứa secret |
| Bật heap dump tự động gửi qua email/ticket | Snapshot có thể chứa secret | ACL, retention, encryption, hạn chế xuất |
| Dùng string interning cho secret | Có thể kéo dài thời gian sống | Tránh cố ý intern secret values |
| Tin rằng container tự bảo vệ RAM hoàn toàn | Host/admin/RCE vẫn có quyền đọc | Isolation và least privilege |

## 19. Kiểm thử tính đúng đắn và giảm rò rỉ

Không thể chứng minh bằng một unit test đơn giản rằng **mọi byte từng chứa secret đều đã biến mất**. Tuy nhiên có thể kiểm tra những cam kết cụ thể.

### Ma trận kiểm thử

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| Login thành công với Argon2id | Verify đúng, không ghi password vào log |
| Login sai | Không log password, không giữ request body trong cache |
| KDF ném exception | Cleanup mutable buffer vẫn chạy |
| Client timeout giữa verify | Cơ chế hủy/timeout và cleanup được thiết kế phù hợp |
| Python bytearray được wipe | Buffer sở hữu bị overwrite sau finally |
| Java char[] được wipe | Mảng do ứng dụng quản lý được fill zero |
| Node Buffer được wipe | Buffer sở hữu bị fill zero |
| Python str/Java String/JS string còn tồn tại | Không tuyên bố xóa được nội dung bằng assignment |
| UTF-8 / NFC tạo object mới | Có inventory data flow và không log bản trung gian |
| Bcrypt legacy >72 bytes | Không silently truncate trong đường mới |
| Pepper mất hoặc KMS lỗi | Fail closed, không log/serialize pepper |
| Crash dump ở staging | Đường dump được kiểm soát, không tự gửi tới hệ thống công khai |
| APM tracing auth endpoint | Không capture password/form field |
| GraphQL/JSON error | Không echo input password hoặc full request body |
| Debug middleware bật ngoài ý muốn | Test config phát hiện/khóa capture secrets |
| Multi-instance login | Không đưa password qua queue bền vững |
| Password reset/change | Cùng chính sách quản lý memory và logging như login |
| Argon2id high cost | Resource limits trước KDF và giới hạn concurrent |
| Session/token issuance | Không reuse password buffer làm session key |
| Code review | Không có hardcoded secret String literals |
| KDF library update | Đọc tài liệu về input types, native copies và memory wiping |
| Production observability | Logs/metrics/audit không chứa password, hash/candidate, pepper, reset token |
| Sự cố RCE/heap dump | Runbook đánh giá exposure và thu hồi bí mật có thể đã lộ |

### Test cleanup theo phạm vi buffer

Ví dụ Python dùng dữ liệu giả:

~~~python
def process_fixture(password_text: str) -> bytearray:
    buffer = bytearray(password_text, "utf-8")
    try:
        # Demo logic; không hash thật và không ghi secret ra log.
        assert len(buffer) > 0
    finally:
        for idx in range(len(buffer)):
            buffer[idx] = 0
    return buffer

result = process_fixture("fixture-password-only")
assert all(byte == 0 for byte in result)
~~~

**Kết luận hợp lệ của test:** vùng bytearray trả về được điền toàn số 0 sau cleanup.  
**Kết luận không hợp lệ:** toàn bộ RAM của process không còn mật khẩu.

Test này không đo native copies, không kiểm tra String gốc, không thay thế threat model hoặc review thư viện.

## 20. Kiểm thử kiểm soát telemetry

Mục tiêu là bảo đảm **không có secret trong nơi lưu trữ tập trung**:

1. Tạo account thử nghiệm, password và token giả có chuỗi đánh dấu riêng.
2. Gọi login đúng/sai, change password, reset và recovery với môi trường thử được phép.
3. Thu log, trace, error reports và các bản ghi audit của môi trường kiểm thử.
4. Tìm chuỗi đánh dấu **của fixture giả**, xem những kênh nào đang lưu plaintext.
5. Sửa middleware/config để không thu trường nhạy cảm ngay từ nguồn.
6. Kiểm tra lại sau thay đổi, kể cả đường exception, timeout và validation error.
7. Xác định retention/ACL cho dữ liệu telemetry đã từng bị ghi.

**Không thử bằng password người dùng thật.** Một test không tìm thấy chuỗi marker trong log cũng không chứng minh mọi phiên bản serializer hoặc đường code đều an toàn, nhưng là bằng chứng hữu ích để ngăn regression.

### Logging allowlist tốt hơn logging nguyên request

Thay vì ghi:

~~~text
auth_failed:
  request_body = {"username":"alice","password":"..."}
~~~

hãy ghi tối thiểu:

~~~text
auth_failed:
  correlation_id = "example-id"
  outcome        = "bad_credentials"
  source_class   = "web"
  kdf_scheme     = "argon2id"
  duration_band  = "configured-bucket"
~~~

Ngay cả username, IP hoặc account ID cũng có thể là thông tin cá nhân; lưu theo chính sách quyền riêng tư và không đưa chúng làm nhãn metric high-cardinality.

## 21. Vòng đời của secret trong đăng ký, đổi và khôi phục mật khẩu

### Đăng ký

- Nhận password qua kết nối an toàn.
- Validate chính sách input/Unicode và breached-password policy nếu có.
- Tạo salt mới và hash bằng Argon2id/scrypt/bcrypt/PBKDF2 phù hợp.
- Lưu verifier + metadata, không lưu raw password.
- Không gửi password trong email chào mừng.
- Giải phóng tham chiếu và wipe những mutable buffers thuộc quyền kiểm soát.

### Đăng nhập

- Đặt source/account rate limit trước KDF.
- Lookup record, validate scheme/version/cost và profile input.
- Verify bằng API uy tín.
- Không dùng password để tạo token hoặc log debug.
- Phân biệt password verified với MFA-completed; chỉ cấp full session khi đủ policy.
- Tránh giữ password trong session state hoặc cache để dùng lại.

### Đổi mật khẩu

- Xác minh người yêu cầu, fresh step-up khi cần.
- Hash password mới bằng salt mới và work factor hiện hành.
- Cập nhật credential có điều kiện theo credential version, quản lý revocation.
- Gửi notification từ event đã commit, **không đính kèm password**.
- Đảm bảo cả password cũ/mới đều không được log và có cleanup phù hợp.

### Reset và account recovery

- Token/reset/recovery code cần entropy, thời hạn, purpose và single-use phù hợp.
- Không phục hồi password cũ từ hash.
- Không gửi plaintext password mới qua email.
- Khi người dùng đặt password mới, áp dụng input profile/KDF hiện hành.
- Xóa/revoke token và giới hạn phiên theo chính sách, không serialize secrets vào queue.

## 22. Bài tập tình huống

Một nền tảng sử dụng Java cho authentication service, Node.js cho API gateway và Python cho một dịch vụ nội bộ. Password lưu trong DB bằng Argon2id. Sau một lần debug production, nhóm vận hành phát hiện APM có khả năng thu toàn bộ request body.

Các đề xuất được đưa ra:

- **A:** Sau login, đặt biến Java String password bằng null và gọi System.gc() để “xóa mật khẩu”.
- **B:** Ở Node.js, chuyển password String sang Buffer, chạy verify và gọi fill(0) cho Buffer.
- **C:** Không thu request body ở auth endpoints, chỉ ghi mã lỗi; xem lại crash dump và quyền truy cập APM.
- **D:** Dùng char[] hoặc byte[] khi API phù hợp, cleanup trong finally; thừa nhận framework có thể tạo String trước đó.
- **E:** Giảm Argon2id xuống SHA-256 một vòng để password không phải ở memory lâu.
- **F:** Đưa raw password vào message queue để worker có thể verify lại sau khi instance crash.

### Câu hỏi 1. Vì sao A không bảo đảm xóa bí mật?

**Gợi ý:** Java String immutable; gán null bỏ tham chiếu, GC không có cam kết zero bytes và runtime có thể giữ bản sao.

### Câu hỏi 2. B có giúp ích không? Có đủ không?

**Gợi ý:** Buffer.fill(0) có thể overwrite buffer sở hữu, giảm rủi ro ở vùng nhớ đó. Nhưng JS string gốc, gateway body buffer và native copies vẫn có thể tồn tại; không thể coi là cleanup toàn bộ.

### Câu hỏi 3. Vì sao C thường quan trọng hơn tranh luận một String còn bao nhiêu mili giây trong heap?

**Gợi ý:** Nếu APM persist plaintext vào hệ thống khác, secret có thể sống rất lâu và nhiều nhân sự có quyền đọc. Không thu secrets ở nguồn trực tiếp giảm rủi ro.

### Câu hỏi 4. D có rủi ro gì khi dùng với Unicode?

**Gợi ý:** Java char[] chứa UTF-16 code units; khi chuyển sang UTF-8 hoặc NFC có thể phát sinh bản sao. Cần input profile nhất quán, không tự cắt hay đổi Unicode behavior.

### Câu hỏi 5. Vì sao E nguy hiểm?

**Gợi ý:** SHA-256 một vòng làm offline guessing rẻ khi DB hash bị lộ. Khả năng kiểm soát bộ nhớ là bài toán khác với chi phí KDF, không được đổi bảo mật lưu trữ lấy tốc độ.

### Câu hỏi 6. Vì sao F không nên dùng?

**Gợi ý:** Queue thường tồn tại lâu và có nhiều consumer/storage/backup, làm plaintext password bị lưu bền vững. Verify phải được thực hiện trong flow xác thực có giới hạn.

### Câu hỏi 7. Nếu một test xác nhận bytearray được điền zero, có thể viết “không còn password trong RAM” không?

**Gợi ý:** Không. Chỉ vùng bytearray đó đã bị overwrite. Nguồn str, bytes tạm, thư viện native và snapshot trước đó nằm ngoài bằng chứng.

### Câu hỏi 8. Nếu pepper lấy từ KMS và KMS lỗi, có nên verify bỏ pepper để giữ đăng nhập không?

**Gợi ý:** Không. Fail closed, xử lý sự cố, không mở nhánh hạ cấp. Pepper ngoài DB vẫn có thể hiện diện trong RAM nếu được trả về cho process.

## 23. Câu hỏi tự kiểm tra

**1. Vì sao Java String không thích hợp cho secure wipe?**  
Vì nó immutable theo API thông thường, nên không thể chủ động ghi đè nội dung cũ tại chỗ bằng assignment.

**2. Gán password = null có xóa password khỏi RAM không?**  
Không có bảo đảm. Nó chỉ loại bỏ tham chiếu ở một vị trí.

**3. GC có bảo đảm vùng nhớ cũ được điền zero ngay không?**  
Không. GC quản lý vòng đời object, không phải chức năng xóa bí mật có thời hạn được cam kết.

**4. Mutable char[]/byte[] có bảo đảm xóa mọi bản sao không?**  
Không. Chỉ có thể chủ động thay vùng mà chương trình sở hữu và còn tùy thư viện/runtime.

**5. Python bytearray khác str ở điểm nào?**  
bytearray cho phép sửa byte tại chỗ; str immutable. Nhưng bytearray tạo từ str không xóa str nguồn.

**6. Node.js Buffer.fill(0) có xóa JS string nguồn không?**  
Không. Nó chỉ thay nội dung Buffer cụ thể.

**7. Vì sao không hardcode pepper bằng String literal?**  
Bí mật có thể nằm trong binary, constant pool hoặc log/code, khó rotation và mở rộng phạm vi lộ.

**8. Nếu password đã được lưu bằng Argon2id, còn cần bảo vệ RAM không?**  
Có. Password candidate, pepper và các bản sao vẫn xuất hiện lúc sử dụng.

**9. Có thể dùng SHA-256 thay Argon2id để giảm thời gian giữ password trong RAM không?**  
Không. Điều đó làm phòng vệ offline guessing yếu đi nghiêm trọng; phải tối ưu vòng đời memory mà không hạ KDF.

**10. Một test không tìm thấy password trong heap dump chứng minh điều gì?**  
Chỉ cho biết không thấy trong phạm vi snapshot/phương pháp test đó, không chứng minh không có mọi lúc/mọi buffer.

## Ghi nhớ cốt lõi

**Immutable String thuận tiện cho lập trình nhưng không thể được xem là vùng nhớ có thể xóa bí mật một cách bảo đảm.** Reassign, null hoặc GC không tương đương secure erase. Mutable char[]/byte[]/bytearray/Buffer giúp ghi đè **vùng dữ liệu mà ứng dụng sở hữu**, nhưng vẫn có các bản sao ở HTTP parser, Unicode conversion, thư viện KDF và native runtime. Hãy giảm vòng đời secret, hạn chế chuyển đổi, không ghi password/pepper/token vào log/queue, kiểm soát dump/swap và quyền truy cập process. Đồng thời duy trì **Argon2id/scrypt/bcrypt/PBKDF2 với salt và work factor phù hợp, MFA, rate limit và kiểm soát phiên**: bảo vệ RAM bổ sung chứ không thay thế bảo vệ password hash khi lưu trữ.

## Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — password KDF, salt, pepper và giới hạn tấn công offline.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — vòng đời secret, quyền truy cập, rotation và xử lý bộ nhớ.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — bảo vệ dữ liệu nhạy cảm và không ghi secret vào log.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — xác minh password, MFA, rate limit, user enumeration và luồng đăng nhập.
- [MITRE CWE-316 — Cleartext Storage of Sensitive Information in Memory](https://cwe.mitre.org/data/definitions/316.html) — rủi ro lưu dữ liệu nhạy cảm dạng rõ trong bộ nhớ.
- [MITRE CWE-532 — Insertion of Sensitive Information into Log File](https://cwe.mitre.org/data/definitions/532.html) — rủi ro lưu secret trong log.
- [Java String documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html) — immutable String.
- [Java Console.readPassword documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/Console.html#readPassword()) — nhập password vào char[].
- [Python getpass documentation](https://docs.python.org/3/library/getpass.html) — đọc password tại terminal, lưu ý kiểu str.
- [Python hashlib documentation](https://docs.python.org/3/library/hashlib.html) — PBKDF2-HMAC và scrypt.
- [Node.js Buffer documentation](https://nodejs.org/api/buffer.html) — mutable buffers và fill.
- [Microsoft CryptographicOperations.ZeroMemory](https://learn.microsoft.com/en-us/dotnet/api/system.security.cryptography.cryptographicoperations.zeromemory) — API zero memory cho Span<byte> trong .NET.
- [Rust zeroize crate](https://docs.rs/zeroize/latest/zeroize/) — zeroization có kiểm soát trong Rust.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — memory-hard hashing, khác vấn đề xóa plaintext RAM.
