# Phân biệt định danh UUID với bí mật xác thực

## 1. UUID trả lời câu hỏi nào?

UUID (Universally Unique Identifier) là định danh 128 bit được thiết kế để tạo ra các giá trị có xác suất trùng lặp rất thấp trên nhiều máy và nhiều hệ thống. Java cung cấp lớp `java.util.UUID` từ Java 5 để tạo, phân tích, so sánh và đọc các trường của UUID.

UUID thường dùng để định danh bản ghi, request, event, job, tài nguyên hoặc thực thể được trao đổi giữa các dịch vụ. Một UUID có thể được đưa vào URL, log hoặc message để tham chiếu đến một đối tượng.

Bí mật xác thực giải quyết một vấn đề khác: chứng minh người gọi đang sở hữu một thông tin bí mật hoặc credential được cấp. Ví dụ gồm access token, refresh token, session secret hoặc API key.

**Một UUID là định danh. Nó không tự cấp quyền truy cập và không mặc nhiên là bí mật xác thực.** Dùng UUID khó đoán làm lớp bảo vệ duy nhất cho một tài nguyên sẽ tạo ra rủi ro kiểm soát truy cập.

## 2. Cấu trúc UUID và dạng biểu diễn

UUID có 128 bit. Dạng văn bản chuẩn thường gồm 32 chữ số hexadecimal chia thành năm nhóm:

~~~text
xxxxxxxx-xxxx-Mxxx-Nxxx-xxxxxxxxxxxx
~~~

Trong đó:

- Các nhóm có độ dài 8-4-4-4-12 ký tự hexadecimal.
- Trường version nằm trong nhóm thứ ba.
- Các bit variant nằm trong nhóm thứ tư.
- Tổng cộng có 36 ký tự nếu tính cả bốn dấu gạch nối.

Ví dụ:

~~~text
550e8400-e29b-41d4-a716-446655440000
~~~

UUID có thể được lưu thành kiểu UUID native của database, 16 byte nhị phân hoặc chuỗi canonical. Chọn một dạng thống nhất cho API và persistence; không tự ý bỏ dấu gạch nối hoặc đổi thứ tự byte nếu các hệ thống phải trao đổi cùng một định danh.

## 3. Tạo UUID bằng Java

`UUID.randomUUID()` tạo UUID version 4 dựa trên bộ sinh số giả ngẫu nhiên có tính chất mật mã mạnh theo hợp đồng API Java:

~~~java
import java.util.UUID;

UUID id = UUID.randomUUID();

System.out.println(id);
System.out.println(id.version()); // 4
System.out.println(id.variant()); // 2 với UUID theo layout RFC
~~~

Đây là cách thông dụng để tạo định danh ngẫu nhiên cho bản ghi hoặc request. Version 4 dành phần lớn bit cho dữ liệu ngẫu nhiên; một số bit được cố định để chỉ version và variant.

UUID version 4 có 122 bit ngẫu nhiên. Tính ngẫu nhiên mạnh làm xác suất đoán trúng rất thấp, nhưng không biến mọi nơi chứa UUID thành một cơ chế xác thực. Quyền truy cập vẫn phải được kiểm tra theo người dùng, tenant và hành động.

## 4. Xác suất trùng UUID không bằng tuyệt đối không

UUID version 4 có 122 bit ngẫu nhiên. Với n UUID được sinh độc lập và phân bố tốt, xấp xỉ xác suất có ít nhất một va chạm theo birthday bound là:

\[
P(\text{collision}) \approx \frac{n(n-1)}{2^{123}}
\]

Khi n nhỏ hơn rất nhiều so với không gian UUID, xác suất rất thấp nhưng không bằng zero. Chất lượng nguồn ngẫu nhiên và cách triển khai cũng ảnh hưởng giả định này.

Database vẫn nên có unique constraint cho cột UUID. Nếu insert gặp xung đột khóa, ứng dụng có thể tạo UUID khác và thử lại theo chính sách có giới hạn. Không dùng xác suất thấp làm lý do bỏ kiểm tra tính duy nhất ở tầng lưu trữ.

## 5. Version và variant có ý nghĩa gì?

Version mô tả cách UUID được tạo hoặc cách các bit của nó được diễn giải. Variant mô tả layout/nhóm định dạng của UUID.

Một số version được định nghĩa trong RFC 9562:

| Version | Ý tưởng chính | Đặc điểm cần lưu ý |
| --- | --- | --- |
| v1 | Timestamp và node identifier | Có thể làm lộ thời gian và thông tin node |
| v3 | Name-based, hash MD5 | Cùng namespace/name bytes cho kết quả xác định |
| v4 | Random | Không mang timestamp tạo UUID |
| v5 | Name-based, hash SHA-1 | Cùng namespace/name bytes cho kết quả xác định |
| v6 | Timestamp được sắp xếp lại | Hỗ trợ thứ tự theo thời gian tốt hơn v1 |
| v7 | Unix timestamp milliseconds kết hợp dữ liệu ngẫu nhiên/counter | Có tính chất time-ordered, tiết lộ thời điểm gần đúng |
| v8 | Layout tùy biến theo đặc tả | Ý nghĩa phụ thuộc quy ước của hệ thống |

RFC 9562 là đặc tả UUID hiện hành thay thế RFC 4122. Không phải mọi version đều được JDK tự tạo bằng một factory method. Lớp `UUID` cung cấp sẵn tạo v4 và name-based v3; các định dạng khác có thể được parse/giữ như UUID nếu hợp lệ theo API, nhưng việc tạo chúng cần implementation phù hợp.

## 6. Java UUID API hỗ trợ gì?

Các phương thức thường dùng của `java.util.UUID`:

| API | Công dụng |
| --- | --- |
| `UUID.randomUUID()` | Tạo UUID version 4 |
| `UUID.fromString(String)` | Phân tích UUID từ dạng văn bản |
| `UUID.nameUUIDFromBytes(byte[])` | Tạo name-based UUID version 3 từ byte đầu vào |
| `toString()` | Trả về dạng văn bản canonical |
| `version()` | Đọc version |
| `variant()` | Đọc variant |
| `getMostSignificantBits()` | Đọc 64 bit cao |
| `getLeastSignificantBits()` | Đọc 64 bit thấp |
| `timestamp()`, `clockSequence()`, `node()` | Trường dành cho UUID version 1; không dùng như accessor chung cho mọi version |

Java API không cung cấp factory chuẩn `UUID.randomUUIDv7()`. Nếu hệ thống chọn UUID v7, dùng thư viện hoặc implementation đã được đánh giá theo RFC 9562, đồng thời thống nhất cách tạo và parse giữa các dịch vụ.

## 7. Parse và xác thực định dạng UUID

Có thể parse chuỗi bằng `UUID.fromString`. Chuỗi không parse được sẽ gây `IllegalArgumentException`.

~~~java
import java.util.UUID;

String text = "550e8400-e29b-41d4-a716-446655440000";
UUID id = UUID.fromString(text);

System.out.println(id.toString());
System.out.println(id.version());
~~~

Nếu API yêu cầu đúng dạng canonical 36 ký tự, hãy kiểm tra quy tắc định dạng tại boundary thay vì dựa vào mọi chi tiết hành vi parser giữa các JDK. Sau khi parse, có thể chuẩn hóa đầu ra bằng `toString()`.

Không xem parse thành công là kiểm tra quyền truy cập. UUID hợp lệ chỉ chứng minh chuỗi có thể được diễn giải thành UUID; nó không chứng minh caller sở hữu tài nguyên hoặc được phép thao tác.

## 8. UUID public identifier có thể xuất hiện ở đâu?

UUID thích hợp làm định danh có thể trao đổi:

- Primary key hoặc public ID của bản ghi.
- ID của job, event, request hoặc correlation.
- Định danh tài nguyên trong REST API.
- Khóa idempotency được cấp theo hợp đồng API.
- ID tham chiếu giữa các dịch vụ độc lập.

Ví dụ endpoint:

~~~text
GET /api/orders/550e8400-e29b-41d4-a716-446655440000
~~~

UUID trong URL giúp xác định order. Server vẫn phải kiểm tra người dùng hiện tại có quyền đọc order đó hay không. Biết hoặc đoán được ID không phải điều kiện đủ để truy cập.

Không đưa dữ liệu bí mật, thông tin cá nhân hoặc quyền hạn vào các bit UUID tùy biến nếu không có đặc tả và kiểm soát phù hợp.

## 9. Vì sao UUID không thay thế authorization?

Giả sử một API nhận `orderId` từ URL. Nếu server chỉ tải order theo ID rồi trả dữ liệu mà không kiểm tra chủ sở hữu, người gọi có thể thay ID bằng UUID của order khác và đọc dữ liệu trái phép.

Đây là dạng lỗi Broken Object Level Authorization (BOLA), thường được gọi là IDOR trong một số ngữ cảnh.

Luồng xử lý cần có:

1. Xác thực caller bằng session/token/credential.
2. Lấy danh tính và tenant từ ngữ cảnh đã xác thực.
3. Tải tài nguyên theo UUID.
4. Kiểm tra caller có quyền thực hiện hành động trên đúng tài nguyên đó.
5. Chỉ trả dữ liệu sau khi authorization thành công.

Không dùng UUID khó đoán để thay thế bước 4. Kiểm soát quyền phải được thực thi ở server cho từng đối tượng và từng hành động.

## 10. UUID v4 khó đoán vẫn không nên mặc định là secret

UUID v4 có 122 bit ngẫu nhiên và Java tạo nó bằng nguồn giả ngẫu nhiên mạnh về mật mã. Điều này khiến việc đoán một UUID chưa biết rất khó nếu nguồn ngẫu nhiên hoạt động đúng.

Tuy nhiên, một định danh thường xuất hiện trong log, URL, trace, analytics, referrer hoặc dữ liệu hỗ trợ. Những nơi đó có thể bị chia sẻ hoặc lưu giữ ngoài phạm vi credential. Khi coi cùng giá trị vừa là ID vừa là bearer secret, mọi lần lộ ID đều có thể trở thành sự cố xác thực.

Thiết kế rõ ràng hơn là:

- UUID công khai để tra cứu bản ghi.
- Credential riêng để xác thực.
- Authorization riêng để quyết định quyền trên tài nguyên.

Nếu một hệ thống chủ đích dùng bearer capability, phải thiết kế và quản lý nó như credential: entropy, scope, expiry, revocation, transport, storage và logging. Không tự suy ra semantics đó từ việc chuỗi có dạng UUID.

## 11. Token xác thực cần nguồn ngẫu nhiên và vòng đời riêng

Một token bí mật nên được sinh bằng `SecureRandom`, với độ dài entropy được chọn theo threat model. Ví dụ Java 5-compatible tạo 32 byte ngẫu nhiên rồi mã hóa hexadecimal:

~~~java
import java.security.SecureRandom;

static String newSecretToken(SecureRandom random) {
    byte[] bytes = new byte[32];
    random.nextBytes(bytes);

    char[] hex = "0123456789abcdef".toCharArray();
    char[] result = new char[bytes.length * 2];

    for (int i = 0; i < bytes.length; i++) {
        int value = bytes[i] & 0xff;
        result[i * 2] = hex[value >>> 4];
        result[i * 2 + 1] = hex[value & 0x0f];
    }

    return new String(result);
}
~~~

32 byte tạo 256 bit ngẫu nhiên trước khi encode. Chuỗi hexadecimal có 64 ký tự nhưng entropy vẫn là 256 bit, không phải 64 ký tự độc lập.

Token cần được truyền qua TLS, không ghi vào log, có thời hạn và khả năng thu hồi. Với browser session cookie, cần cấu hình thuộc tính cookie phù hợp như Secure, HttpOnly và SameSite theo kiến trúc ứng dụng.

## 12. Tách selector UUID khỏi secret token

Một mẫu thiết kế hữu ích là chia credential thành hai phần:

- Selector công khai, ví dụ UUID, dùng để tìm record token.
- Secret ngẫu nhiên, dùng để chứng minh caller sở hữu credential.

Server lưu selector, hash của secret, subject, scope, thời hạn và trạng thái thu hồi. Khi nhận request, server tìm record bằng selector, hash secret được gửi lên rồi so sánh với hash lưu trữ.

~~~java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(byte[] value)
        throws NoSuchAlgorithmException {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    return digest.digest(value);
}

static boolean matchesSecret(byte[] storedHash, byte[] presentedSecret)
        throws NoSuchAlgorithmException {
    byte[] presentedHash = sha256(presentedSecret);
    return MessageDigest.isEqual(storedHash, presentedHash);
}
~~~

Ví dụ chỉ minh họa bước hash và so sánh. Hệ thống thực tế còn phải kiểm tra record tồn tại, hết hạn, revoked, scope, audience và trạng thái subject. Với secret ngẫu nhiên đủ entropy, hash SHA-256 phù hợp để lưu verifier; password do người dùng tự chọn cần password hashing chuyên dụng có salt và cost factor.

Không lưu token plaintext nếu không cần đọc lại token. Chỉ hiển thị secret cho caller ở thời điểm cấp phát và yêu cầu tạo token mới nếu bị mất.

## 13. UUID v1 và v7 có thể tiết lộ metadata

UUID không phải lúc nào cũng che giấu thời điểm tạo:

- v1 chứa timestamp và node identifier theo layout của version.
- v6 sắp xếp lại trường timestamp để có thứ tự tốt hơn.
- v7 chứa Unix timestamp milliseconds ở phần đầu, cùng các bit random/counter theo cách tạo.

UUID v7 hữu ích cho hệ thống cần định danh có xu hướng sắp xếp theo thời gian và locality tốt hơn khi lưu trữ. Đổi lại, người quan sát có thể suy ra thời điểm tạo gần đúng và một số thông tin về tốc độ phát sinh ID.

Không dùng v7 làm secret chỉ vì phần còn lại có random bits. Nếu thời điểm tạo là thông tin nhạy cảm, cân nhắc mức độ lộ metadata và chính sách ID của hệ thống.

## 14. Name-based UUID không phải token bí mật

UUID v3 và v5 được tạo xác định từ namespace và name bytes theo thuật toán tương ứng. Cùng đầu vào sẽ cho cùng UUID.

- v3 dùng MD5.
- v5 dùng SHA-1.
- Chúng hữu ích khi nhiều hệ thống cần tạo cùng ID từ một định danh logic ổn định.
- Chúng không cung cấp tính bí mật; người biết namespace và name có thể tính lại UUID.

Không dùng v3/v5 làm token xác thực hoặc bằng chứng rằng caller biết một secret. MD5 và SHA-1 cũng không còn là lựa chọn phù hợp cho mục đích bảo mật chống va chạm hiện đại.

Java `UUID.nameUUIDFromBytes` tạo UUID name-based version 3 từ byte đầu vào. Nếu cần UUID theo quy tắc namespace/name của RFC, caller phải xây dựng byte đầu vào theo đúng quy ước namespace và encoding; không giả định phương thức tự nhận namespace riêng.

## 15. Kiểm soát truy cập khi UUID nằm trong URL hoặc message

Mọi API nhận UUID do client cung cấp cần coi nó là input tham chiếu không đáng tin cậy:

- Parse và validate định dạng.
- Tải đối tượng trong phạm vi tenant phù hợp nếu có.
- Kiểm tra quyền trên đối tượng và hành động.
- Trả lỗi theo chính sách để không làm lộ dữ liệu của đối tượng khác.
- Ghi audit event cần thiết nhưng không ghi secret token.

Không dựa vào việc UUID “không thể đoán” để bỏ authorization. Kẻ tấn công có thể lấy ID từ response, log, browser history, message hoặc một endpoint khác.

Với multi-tenant, không chỉ kiểm tra caller đã đăng nhập; cần kiểm tra tài nguyên thuộc tenant mà caller được phép truy cập.

## 16. Lưu UUID trong database và index

UUID có thể được lưu bằng kiểu UUID native, 16 byte binary hoặc dạng text. Một số cân nhắc:

| Cách lưu | Ưu điểm | Cân nhắc |
| --- | --- | --- |
| UUID native | Kiểu dữ liệu thể hiện rõ ý nghĩa | Phụ thuộc database và driver |
| 16 byte binary | Nhỏ gọn hơn text | Cần thống nhất byte order giữa hệ thống |
| Canonical text | Dễ đọc và debug | Tốn dung lượng/index hơn binary |

UUID v4 phân bố ngẫu nhiên nên thứ tự insert có thể tạo locality kém hơn khóa tăng dần ở một số index. UUID v7 được thiết kế có phần timestamp ở đầu để hỗ trợ sắp xếp theo thời gian, nhưng phải đánh giá database, generator và yêu cầu metadata.

Không tự đổi byte order theo một convention riêng. Nếu dùng binary, ghi rõ cách chuyển đổi ở mọi service và test round-trip.

## 17. Không nhầm UUID với idempotency key

UUID có thể được dùng làm idempotency key nếu API quy định client hoặc server tạo một ID duy nhất cho một thao tác logic. Nhưng bản thân UUID không tự tạo semantics idempotency.

Server cần lưu key cùng phạm vi áp dụng, ví dụ caller/tenant, operation, request fingerprint và kết quả đã xử lý. Khi nhận lại key:

- Nếu request tương đương và đã hoàn tất, trả lại kết quả phù hợp.
- Nếu cùng key nhưng payload khác, xử lý theo hợp đồng lỗi.
- Nếu request đang xử lý, áp dụng chính sách chờ hoặc trả trạng thái.
- Dọn dữ liệu key theo thời hạn retention.

Không dùng UUID của resource làm idempotency key cho mọi thao tác nếu các operation có vòng đời khác nhau.

## 18. Kiểm thử và vận hành UUID

Một bộ kiểm thử UUID nên bao gồm:

- Tạo nhiều UUID v4 và kiểm tra version/variant.
- Parse rồi serialize để xác minh round-trip.
- Từ chối chuỗi sai định dạng theo hợp đồng API.
- Kiểm tra unique constraint và xử lý conflict.
- Kiểm tra phân quyền khi caller thay UUID bằng ID của tài nguyên khác.
- Xác minh token secret không xuất hiện trong log hoặc response không liên quan.
- Kiểm tra hết hạn, revoke, scope và tenant của credential.
- Nếu dùng v7, xác minh timestamp ordering và metadata exposure theo generator đã chọn.

Không thể chứng minh không có collision chỉ bằng cách sinh một số lượng test hữu hạn. Test kiểm tra implementation và persistence behavior; unique constraint vẫn là lớp bảo vệ cuối ở database.

## 19. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi UUID là secret xác thực | Lộ ID có thể dẫn đến lộ quyền nếu API thiếu kiểm soát | Tách ID, credential và authorization |
| Nghĩ UUID v4 khó đoán nên không cần kiểm tra quyền | Dễ tạo BOLA/IDOR | Kiểm tra quyền trên từng object/action |
| Dùng UUID v3/v5 làm token | Giá trị xác định từ đầu vào, không bí mật | Dùng SecureRandom cho secret |
| Dùng UUID v1/v7 làm secret | Có thể lộ timestamp hoặc metadata | Dùng credential ngẫu nhiên riêng |
| Nghĩ random UUID không thể collision | Bỏ qua unique constraint | Enforce uniqueness và xử lý conflict |
| Ghi token vào log | Secret có thể bị sao chép hoặc tái sử dụng | Redact token; chỉ log selector/correlation ID |
| Chỉ kiểm tra caller đã đăng nhập | Người dùng có thể truy cập object của tenant khác | Kiểm tra authorization và tenant |
| Dùng UUID làm idempotency mà không lưu trạng thái | Request lặp vẫn có thể thực thi nhiều lần | Lưu key, fingerprint và kết quả |
| Dùng binary UUID không thống nhất byte order | Các service diễn giải ID khác nhau | Chuẩn hóa serialization và test round-trip |
| Giả định JDK có sẵn UUID v7 generator | Code phụ thuộc API không tồn tại trong UUID class chuẩn | Dùng generator đã đánh giá hoặc v4 API |

## 20. Bài tập thực hành

**Bài tập 1 — UUID v4.** Sinh UUID bằng `UUID.randomUUID()`. In version, variant, chuỗi canonical và kiểm tra parse/serialize round-trip.

**Bài tập 2 — Định danh và quyền truy cập.** Thiết kế endpoint lấy order theo UUID. Viết luồng xác thực caller, tải order và kiểm tra quyền/tenant. Tạo test thay UUID sang order của user khác.

**Bài tập 3 — Token riêng.** Sinh 32 byte bằng SecureRandom và encode hexadecimal. Chứng minh token secret có vòng đời riêng với UUID định danh record token.

**Bài tập 4 — Lưu verifier.** Hash secret bằng SHA-256, lưu hash cùng selector UUID, expiry, scope và revoked state. Viết test secret đúng/sai và kiểm tra không lưu plaintext.

**Bài tập 5 — Version và metadata.** So sánh v1, v4, v7 về nguồn dữ liệu, thứ tự, khả năng suy ra thời gian và mục đích sử dụng. Không dùng metadata UUID làm authorization.

**Bài tập 6 — Name-based UUID.** Dùng `nameUUIDFromBytes` với cùng byte đầu vào để quan sát tính xác định. Thử namespace/name encoding khác nhau và giải thích vì sao kết quả thay đổi.

**Bài tập 7 — Database uniqueness.** Tạo unique constraint cho UUID, mô phỏng insert conflict và thiết kế retry có giới hạn.

**Bài tập 8 — Idempotency.** Dùng UUID làm idempotency key cho một operation. Lưu request fingerprint và kết quả; kiểm tra request lặp và request khác payload cùng key.

## 21. Ghi nhớ

- UUID là định danh 128 bit; nó không tự xác thực caller và không tự cấp quyền truy cập.
- `UUID.randomUUID()` tạo version 4 bằng nguồn giả ngẫu nhiên mạnh về mật mã theo API Java.
- UUID v4 có 122 bit ngẫu nhiên; xác suất va chạm rất thấp nhưng không bằng zero, vì vậy database vẫn cần unique constraint.
- RFC 9562 định nghĩa các version hiện hành như v1, v3, v4, v5, v6, v7 và v8; Java UUID API chuẩn tạo sẵn v4 và name-based v3.
- UUID v1/v7 có thể tiết lộ timestamp hoặc metadata; UUID v3/v5 là deterministic, không phải secret.
- Dùng UUID trong URL vẫn phải kiểm tra quyền trên từng đối tượng và từng hành động để tránh BOLA/IDOR.
- Token xác thực cần được sinh bằng SecureRandom, có entropy, scope, expiry, revocation và chính sách lưu trữ riêng.
- Nếu cần selector UUID và secret token, lưu hash của secret thay vì plaintext; không ghi token vào log.
- UUID làm idempotency key chỉ có ý nghĩa khi server lưu trạng thái, fingerprint và kết quả theo hợp đồng.
- Chọn UUID text, native hay binary theo hệ thống; nếu dùng binary phải thống nhất byte order và kiểm thử round-trip.

