# Chuyển đổi bằng fromString và toString

## 1. Bối cảnh và mục tiêu

`UUID` (Universally Unique Identifier) là định danh 128 bit thường được dùng cho khóa bản ghi, correlation ID, mã tài nguyên và định danh trao đổi giữa các hệ thống. Java cung cấp lớp bất biến `java.util.UUID` từ Java 5, trong đó:

- `UUID.fromString(String)` phân tích chuỗi biểu diễn UUID thành một object UUID.
- `UUID.toString()` chuyển UUID thành dạng chuỗi chuẩn để lưu trữ, log hoặc truyền qua API.

Hai phương thức tạo thành cặp chuyển đổi thường gặp: nhận UUID từ dữ liệu bên ngoài, kiểm tra hợp đồng định dạng, parse thành kiểu UUID để xử lý, rồi format lại khi cần xuất dữ liệu.

Điều quan trọng là phân biệt cú pháp chuỗi với ý nghĩa của UUID. Chuỗi chuẩn có 32 chữ số hexadecimal và 4 dấu gạch nối; còn version và variant là các bit bên trong 128 bit. Việc parse thành công không tự chứng minh UUID thuộc version mà ứng dụng mong đợi.

Sau bài học, bạn có thể:

- Hiểu cấu trúc chuỗi UUID chuẩn và quan hệ với 128 bit.
- Dùng `fromString` để parse và `toString` để format.
- Kiểm tra round-trip và so sánh UUID bằng `equals`.
- Chuẩn hóa chữ hoa/chữ thường khi chuyển chuỗi thành UUID.
- Xây dựng validation nghiêm ngặt cho input bên ngoài.
- Phân biệt định dạng UUID với version/variant.
- Trao đổi UUID qua database, JSON, URL và log một cách nhất quán.

## 2. Dạng chuỗi UUID chuẩn

Biểu diễn dạng văn bản thông dụng có 5 nhóm hexadecimal theo mẫu:

~~~text
xxxxxxxx-xxxx-Mxxx-Nxxx-xxxxxxxxxxxx
|------| |--| |--| |--| |----------|
   8      4    4    4       12
~~~

Ví dụ:

~~~text
f81d4fae-7dec-11d0-a765-00a0c91e6bf6
~~~

Đặc điểm:

- UUID chứa 128 bit.
- Dạng chuỗi chuẩn có 36 ký tự: 32 chữ số hexadecimal và 4 dấu gạch nối.
- Các nhóm có độ dài lần lượt 8-4-4-4-12.
- Ký tự hexadecimal có thể được viết bằng chữ thường hoặc chữ hoa khi nhập.
- Dấu gạch nối nằm tại vị trí 8, 13, 18 và 23 nếu đếm index từ 0.

Mỗi chữ số hexadecimal biểu diễn 4 bit. Vì có 32 chữ số hex nên tổng cộng là 128 bit. Bốn dấu gạch nối chỉ giúp con người đọc, không mang thêm dữ liệu.

Các ký tự M và N trong sơ đồ minh họa vùng chứa các bit version và variant theo bố cục UUID; chúng vẫn là chữ số hex trong chuỗi thực tế.

## 3. UUID.fromString: parse chuỗi thành UUID

Chữ ký:

~~~java
public static UUID fromString(String name)
~~~

Ví dụ:

~~~java
import java.util.UUID;

String text = "f81d4fae-7dec-11d0-a765-00a0c91e6bf6";
UUID id = UUID.fromString(text);

System.out.println(id);
~~~

`fromString` là phương thức static của `UUID`. Nó nhận biểu diễn dạng chuỗi và trả về một object UUID. UUID là immutable, vì vậy parse không tạo ra một object có thể chỉnh sửa từng trường bit sau đó.

Nếu chuỗi không phù hợp định dạng UUID mà API yêu cầu, phương thức ném `IllegalArgumentException`. Với input có thể null, nên kiểm tra null ở lớp validation của ứng dụng trước khi gọi để trả thông báo lỗi đầu vào ổn định.

Không dùng `fromString` để sinh UUID mới. Phương thức này chỉ parse định danh đã có; nếu cần tạo UUID ngẫu nhiên, API riêng là `UUID.randomUUID()`.

## 4. UUID.toString: chuyển UUID thành chuỗi

Chữ ký được kế thừa từ `Object` và được `UUID` ghi đè:

~~~java
public String toString()
~~~

Ví dụ:

~~~java
UUID id = UUID.fromString(
        "f81d4fae-7dec-11d0-a765-00a0c91e6bf6");

String text = id.toString();
System.out.println(text);
~~~

`toString` trả về dạng văn bản UUID theo nhóm 8-4-4-4-12. Cách biểu diễn chuẩn của Java dùng chữ số hexadecimal thường. Nó không thêm tiền tố như `urn:uuid:`, dấu ngoặc nhọn hoặc tiền tố riêng của ứng dụng.

Không nhầm `UUID.toString()` với `Object.toString()` mặc định. Kết quả của UUID là biểu diễn định danh có thể parse lại bằng `UUID.fromString`.

## 5. Round-trip: parse rồi format lại

Một kiểm tra quan trọng là chuyển chuỗi thành UUID rồi chuyển ngược về chuỗi:

~~~java
String originalText =
        "f81d4fae-7dec-11d0-a765-00a0c91e6bf6";

UUID parsed = UUID.fromString(originalText);
String formatted = parsed.toString();
UUID parsedAgain = UUID.fromString(formatted);

System.out.println(parsed.equals(parsedAgain)); // true
System.out.println(formatted);
~~~

Round-trip cần bảo đảm giá trị UUID không thay đổi. Khi so sánh định danh, nên dùng `UUID.equals` thay vì phụ thuộc vào cách viết chuỗi ban đầu.

Nếu input dùng chữ hoa, `toString` vẫn tạo lại biểu diễn chuẩn của object, thường là chữ thường:

~~~java
String upper =
        "F81D4FAE-7DEC-11D0-A765-00A0C91E6BF6";

UUID id = UUID.fromString(upper);
String canonical = id.toString();

System.out.println(canonical);
~~~

Hai chuỗi khác casing có thể biểu diễn cùng UUID. So sánh trực tiếp hai chuỗi bằng `String.equals` sẽ phân biệt chữ hoa/chữ thường; parse thành UUID rồi so sánh `UUID.equals` sẽ so sánh giá trị định danh.

## 6. Kiểm tra định dạng chuẩn trước khi parse

`UUID.fromString` được thiết kế để parse biểu diễn UUID. Với API công khai, dữ liệu từ người dùng hoặc giao thức có hợp đồng yêu cầu đúng dạng canonical 36 ký tự, nên xác thực cấu trúc đó một cách tường minh trước khi parse.

Việc kiểm tra riêng giúp hợp đồng input không phụ thuộc vào cách một runtime xử lý các biến thể chuỗi không canonical. Nó cũng cho phép ứng dụng từ chối khoảng trắng, thiếu dấu gạch nối, nhóm hex sai độ dài hoặc ký tự ngoài ASCII.

Ví dụ validator tương thích Java 5:

~~~java
public static boolean isCanonicalUuidText(String value) {
    if (value == null || value.length() != 36) {
        return false;
    }

    for (int i = 0; i < value.length(); i++) {
        char ch = value.charAt(i);

        if (i == 8 || i == 13 || i == 18 || i == 23) {
            if (ch != '-') {
                return false;
            }
        } else {
            boolean digit = ch >= '0' && ch <= '9';
            boolean lowerHex = ch >= 'a' && ch <= 'f';
            boolean upperHex = ch >= 'A' && ch <= 'F';

            if (!digit && !lowerHex && !upperHex) {
                return false;
            }
        }
    }

    return true;
}
~~~

Validator chỉ kiểm tra cú pháp canonical: đúng 36 ký tự, dấu gạch nối đúng vị trí và các vị trí còn lại là ASCII hexadecimal. Nó không xác nhận version, variant, quyền sở hữu hay nguồn gốc của UUID.

Có thể kết hợp validator với parser:

~~~java
public static UUID parseCanonicalUuid(String value) {
    if (!isCanonicalUuidText(value)) {
        throw new IllegalArgumentException(
                "UUID must use the canonical 36-character form");
    }

    return UUID.fromString(value);
}
~~~

Nếu hợp đồng cho phép input có khoảng trắng đầu/cuối, hãy quy định rõ có trim hay không. Không tự động trim mọi input nếu khoảng trắng phải được xem là dữ liệu sai; validation nên phản ánh chính xác giao thức.

### 6.1. Canonical syntax không đồng nghĩa với UUID version cụ thể

Validator ở trên chấp nhận mọi mẫu 128 bit có cú pháp đúng. Nếu ứng dụng chỉ chấp nhận một nhóm UUID nhất định, phải kiểm tra thêm sau parse bằng `version()` hoặc `variant()` theo hợp đồng.

Không nên mặc định mọi UUID đều là version 4. UUID có nhiều version và variant; `fromString` chuyển đổi biểu diễn bit thành object, không phải bộ xác thực chính sách nghiệp vụ.

## 7. Xử lý input không hợp lệ

Các trường hợp nên được kiểm tra:

| Input | Vấn đề |
| --- | --- |
| `null` | Không có chuỗi để parse. |
| Chuỗi rỗng | Không có biểu diễn UUID. |
| Thiếu một nhóm | Không đúng cấu trúc canonical. |
| Dấu gạch nối sai vị trí | Không đúng cấu trúc canonical. |
| Có ký tự không phải hex | Không phải chữ số hexadecimal hợp lệ. |
| Có khoảng trắng đầu/cuối | Không phải dạng canonical nếu hợp đồng không cho phép. |
| Có tiền tố `urn:uuid:` | Không phải chuỗi UUID thuần theo dạng 36 ký tự. |
| Có dấu ngoặc nhọn | Không phải dạng canonical 36 ký tự. |

Ví dụ xử lý ở biên hệ thống:

~~~java
public static UUID readUuid(String input) {
    if (!isCanonicalUuidText(input)) {
        throw new IllegalArgumentException("Invalid UUID input");
    }

    try {
        return UUID.fromString(input);
    } catch (IllegalArgumentException e) {
        throw new IllegalArgumentException(
                "UUID text cannot be parsed", e);
    }
}
~~~

Validator đã loại các lỗi cú pháp thông thường; vẫn giữ xử lý exception quanh parser để biên ứng dụng không phụ thuộc vào giả định rằng mọi input đều hợp lệ. Trong code thật, không cần bắt rồi bọc lại nếu tầng gọi đã có chính sách xử lý exception rõ ràng; tránh bắt quá rộng và làm mất thông tin nguyên nhân.

## 8. UUID trong API, database và log

### 8.1. API và JSON

Trong JSON, UUID thường được truyền dưới dạng string:

~~~json
{
  "id": "f81d4fae-7dec-11d0-a765-00a0c91e6bf6"
}
~~~

Ở tầng nhận request:

1. Đọc trường chuỗi theo schema.
2. Kiểm tra null và cấu trúc canonical nếu hợp đồng yêu cầu.
3. Parse bằng `UUID.fromString`.
4. Dùng object UUID trong domain/service.
5. Khi serialize, xuất `uuid.toString()`.

Không parse UUID từ một chuỗi đã được format theo locale; UUID chỉ dùng hexadecimal ASCII và dấu gạch nối theo cấu trúc xác định.

### 8.2. Database

Tùy hệ quản trị cơ sở dữ liệu, có thể lưu bằng kiểu UUID native hoặc chuỗi ký tự với độ dài cố định. Khi lưu chuỗi, cần thống nhất casing và canonical format; khi đọc, parse về UUID ở ranh giới persistence hoặc mapper.

Không dùng chuỗi hiển thị tùy ý làm khóa so sánh nếu dữ liệu có thể chứa nhiều casing. Cách an toàn là chuẩn hóa theo hợp đồng khi ghi và dùng kiểu UUID/native hoặc biểu diễn canonical nhất quán.

### 8.3. Log và correlation ID

UUID thường được đưa vào log để liên kết các sự kiện giữa service. Dùng `toString` tạo một biểu diễn dễ đọc và có thể tìm kiếm. Không tạo một UUID mới khi cần log lại ID của request hiện tại; phải truyền cùng object hoặc giá trị UUID xuyên suốt luồng xử lý.

## 9. Version và variant: parse thành công chưa đủ

UUID có các bit mô tả variant và version. Java cung cấp:

- `version()` trả version number được mã hóa trong UUID.
- `variant()` trả variant number mô tả bố cục UUID.

Ví dụ:

~~~java
UUID id = UUID.fromString(
        "f81d4fae-7dec-11d0-a765-00a0c91e6bf6");

System.out.println(id.version());
System.out.println(id.variant());
~~~

Các giá trị cụ thể phụ thuộc bit pattern của UUID. Nếu giao thức yêu cầu version/variant nhất định, hãy kiểm tra rõ ràng và từ chối giá trị không phù hợp.

Không dùng riêng việc parse thành công để kết luận UUID được sinh bởi thuật toán hoặc nguồn đáng tin cậy. Cú pháp hợp lệ chỉ chứng minh chuỗi có thể biểu diễn một UUID.

## 10. So sánh UUID

Dùng `equals` để kiểm tra hai UUID có cùng giá trị:

~~~java
UUID first = UUID.fromString(
        "f81d4fae-7dec-11d0-a765-00a0c91e6bf6");
UUID second = UUID.fromString(
        "F81D4FAE-7DEC-11D0-A765-00A0C91E6BF6");

System.out.println(first.equals(second)); // true
~~~

`UUID` cũng triển khai `Comparable<UUID>`, nên có thể sắp xếp hoặc so sánh thứ tự bằng `compareTo` khi cần thứ tự ổn định. Thứ tự đó không biểu thị thời điểm tạo, mức độ ưu tiên hay thứ tự nghiệp vụ.

Nếu đang giữ hai chuỗi, không nên chỉ dùng `String.equalsIgnoreCase` làm mô hình domain. Parse về UUID giúp so sánh theo giá trị 128 bit và tránh phụ thuộc cách viết.

## 11. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| `fromString` tạo UUID mới. | Nó parse chuỗi có sẵn; `randomUUID` mới tạo UUID ngẫu nhiên. |
| `toString` trả chỉ số hoặc byte array. | Nó trả biểu diễn văn bản UUID dạng canonical. |
| UUID chuẩn có 32 ký tự. | Có 32 chữ số hex cộng 4 dấu gạch nối, tổng 36 ký tự. |
| Các dấu gạch nối chỉ cần có đủ bốn dấu. | Chúng phải nằm đúng vị trí trong dạng canonical. |
| So sánh chuỗi là đủ cho mọi UUID. | Casing có thể khác; parse rồi dùng `UUID.equals` để so sánh giá trị. |
| Parse thành công có nghĩa là version 4. | Version/variant là các bit riêng; kiểm tra theo yêu cầu nếu cần. |
| Chuỗi canonical hợp lệ chứng minh nguồn tin cậy. | Validation cú pháp không xác thực quyền sở hữu hoặc nguồn gốc. |
| Có thể tự động trim mọi input. | Trim là chính sách giao thức; không nên âm thầm sửa dữ liệu sai. |
| Có thể parse tiền tố URN hoặc dấu ngoặc như UUID thuần. | Các dạng đó cần được xử lý theo hợp đồng riêng trước khi gọi parser. |
| Mỗi log event nên gọi randomUUID để có ID. | Correlation ID phải được truyền xuyên suốt luồng; tạo mới sẽ làm đứt liên kết. |

## 12. Bài tập tự kiểm tra

**Câu 1.** Chuỗi UUID canonical có bao nhiêu ký tự?

**Đáp án:** 36 ký tự: 32 chữ số hexadecimal và 4 dấu gạch nối.

**Câu 2.** `UUID.fromString` làm nhiệm vụ gì?

**Đáp án:** Parse biểu diễn UUID dạng chuỗi thành object `UUID`.

**Câu 3.** `UUID.toString` trả về dạng nào?

**Đáp án:** Dạng UUID chuẩn theo nhóm 8-4-4-4-12.

**Câu 4.** Vì sao nên parse UUID rồi dùng `equals` thay vì so sánh hai chuỗi đầu vào?

**Đáp án:** Hai chuỗi có thể khác casing nhưng biểu diễn cùng 128 bit; `UUID.equals` so sánh giá trị định danh.

**Câu 5.** Validator canonical có cần kiểm tra version 4 không?

**Đáp án:** Không. Validator cú pháp chỉ kiểm tra độ dài, dấu gạch nối và hex; version/variant là kiểm tra chính sách riêng.

**Câu 6.** Parse thành công có chứng minh UUID được sinh ngẫu nhiên an toàn không?

**Đáp án:** Không. Parse chỉ chuyển đổi định dạng, không xác minh thuật toán sinh hoặc nguồn gốc.

**Câu 7.** Có nên trim input trước khi parse trong mọi API không?

**Đáp án:** Không mặc định. Chỉ trim nếu hợp đồng API cho phép khoảng trắng; nếu yêu cầu canonical nghiêm ngặt thì từ chối.

## Ghi nhớ

`UUID.fromString(String)` parse chuỗi biểu diễn UUID thành object UUID; `UUID.toString()` trả dạng văn bản chuẩn theo nhóm 8-4-4-4-12 với 32 chữ số hex và 4 dấu gạch nối. Round-trip parse rồi format phải giữ nguyên giá trị UUID; dùng `equals` để so sánh object thay vì so sánh chuỗi khác casing. Với input bên ngoài cần đúng canonical form, kiểm tra 36 ký tự, vị trí dấu gạch nối và ASCII hex trước khi parse. Cú pháp hợp lệ không đồng nghĩa version/variant cụ thể hay nguồn gốc đáng tin cậy.

### Tài liệu tham khảo

- [Java SE API — UUID](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/UUID.html): `fromString`, `toString`, version, variant, equals và randomUUID.
- [RFC 9562 — Universally Unique IDentifiers (UUIDs)](https://www.rfc-editor.org/rfc/rfc9562): định dạng UUID và các trường bit hiện hành.
