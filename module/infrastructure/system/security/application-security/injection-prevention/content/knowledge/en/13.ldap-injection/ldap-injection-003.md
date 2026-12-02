# LDAP DN encoding — bảo vệ Distinguished Name khỏi dữ liệu không tin cậy

> **Chương:** LDAP injection  
> **Bài học:** LDAP DN encoding  
> **Phạm vi:** Application Security — Injection Prevention

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **Distinguished Name (DN)**, **Relative Distinguished Name (RDN)** và tại sao DN là một cấu trúc có cú pháp chứ không đơn thuần là chuỗi định danh.
2. Phân biệt **LDAP DN encoding/escaping** theo RFC 4514 với **LDAP search filter escaping** theo RFC 4515; biết vì sao không được dùng lẫn.
3. Nhận diện các ký tự và tình huống đặc biệt trong giá trị RDN: dấu phẩy, dấu cộng, dấu nháy, dấu gạch chéo ngược, khoảng trắng đầu/cuối, dấu `#` đầu chuỗi và ký tự điều khiển.
4. Ưu tiên API dựng DN có cấu trúc như `LdapName` / `Rdn` của Java thay vì nối chuỗi rồi tự viết hàm escape.
5. Xây dựng kiểm thử về **một giá trị không được biến thành RDN mới**, ranh giới search base, quyền truy cập, việc đổi tên/di chuyển entry và Unicode.
6. Hiểu rằng DN encoding giảm nguy cơ **LDAP DN injection**, nhưng không thay thế validation, authorization, hạn chế quyền bind account và kiểm soát kết quả tìm kiếm.

## 1. DN là gì và vì sao phải encoding?

LDAP (Lightweight Directory Access Protocol) quản lý đối tượng dạng **entry** trong cây thư mục. Mỗi entry được định danh bằng một **Distinguished Name (DN)**, biểu thị vị trí của nó trong cây.

Ví dụ DN biểu diễn dưới dạng chuỗi:

```text
uid=lan,ou=employees,dc=example,dc=org
```

Ta đọc cấu trúc này như sau:

| Thành phần | Ý nghĩa minh họa |
| --- | --- |
| `uid=lan` | RDN gần entry nhất: định danh theo thuộc tính `uid` |
| `ou=employees` | Nhánh tổ chức chứa entry |
| `dc=example,dc=org` | Các thành phần của nhánh domain trong cây |
| Dấu phẩy giữa các RDN | Phân tách những mức của tên phân cấp |

Đây là một **chuỗi biểu diễn DN**, không phải chuỗi văn bản tùy ý. Nếu phần `lan` được lấy từ request rồi chèn trực tiếp vào chuỗi DN, các ký tự có ý nghĩa đối với DN parser có thể thay đổi **cấu trúc phân cấp**.

Ví dụ nghiệp vụ định tìm người dùng có `uid` đúng bằng văn bản `lan,ou=admins`. Nếu ghép không an toàn:

```text
uid=lan,ou=admins,ou=employees,dc=example,dc=org
```

Parser DN có thể hiểu `ou=admins` thành một RDN riêng, thay vì phần còn lại của giá trị `uid`. DN thu được không còn biểu thị đúng entry mà ứng dụng dự định.

Với DN encoding đúng cách, dấu phẩy trong **giá trị** phải được biểu diễn sao cho nó là ký tự dữ liệu, không phải dấu ngăn cách cấu trúc.

**Điểm cốt lõi:** DN encoding không tạo ra một DN "được cấp quyền". Nó chỉ giữ **cấu trúc tên** như ứng dụng dự định; quyền sử dụng tên đó là vấn đề riêng.

## 2. DN, RDN, attribute type và attribute value

Một DN gồm nhiều RDN được phân cách bởi dấu phẩy trong biểu diễn chuỗi phổ biến của RFC 4514.

- **DN:** tên đầy đủ, ví dụ `uid=lan,ou=employees,dc=example,dc=org`.
- **RDN:** thành phần tương đối tại một cấp, ví dụ `uid=lan`.
- **Attribute type:** tên thuộc tính bên trái dấu `=`, ví dụ `uid`, `cn`, `ou`.
- **Attribute value:** giá trị của thuộc tính bên phải `=`, ví dụ `lan`.
- **Base DN:** nhánh gốc được ứng dụng chọn làm phạm vi làm việc, ví dụ `ou=employees,dc=example,dc=org`.

Một RDN có thể có **nhiều attribute-value assertions (AVA)**. Ví dụ:

```text
cn=Lan+uid=employee42,ou=employees,dc=example,dc=org
```

Trong ví dụ, dấu `+` là dấu phân tách các AVA của cùng một RDN, **không nhất thiết là ký tự bình thường trong tên**. Vì vậy, nếu `cn` của một người là chuỗi `Lan+uid=employee42` thì dấu cộng cần được xử lý như dữ liệu trong giá trị `cn`, không tạo thêm một AVA.

### Một DN có nhiều biểu diễn chuỗi

LDAP DN mang **ngữ nghĩa tên**, không đồng nhất với đúng một chuỗi byte. Cùng một ký tự đặc biệt có thể có nhiều cách biểu diễn escape hợp lệ, và DN parser có thể áp dụng quy tắc so sánh tên theo schema.

Điều này dẫn đến hai nguyên tắc:

1. **Dùng parser và builder của thư viện**, không tự tách DN bằng dấu phẩy.
2. **Không dùng so sánh chuỗi đơn giản** (`startsWith`, `endsWith`, regex) để xác định một DN thuộc đúng nhánh khi quyết định bảo mật. Cần dùng API tên LDAP có cấu trúc và chính sách truy cập tại server.

## 3. Hai ngữ pháp dễ nhầm: DN string và search filter

Đây là phân biệt quan trọng nhất của bài.

| Ngữ cảnh | Mục đích | Chuẩn/cơ chế điển hình | Ví dụ |
| --- | --- | --- | --- |
| **DN string representation** | Biểu diễn tên một entry hoặc một search base | **RFC 4514** | `uid=lan,ou=employees,dc=example,dc=org` |
| **LDAP search filter** | Biểu diễn điều kiện tìm kiếm entry | **RFC 4515** | `(&(objectClass=person)(uid=lan))` |
| **LDAP protocol encoding** | Mã hóa thông điệp trao đổi LDAP | BER theo giao thức LDAP | Thư viện LDAP chịu trách nhiệm |
| **LDIF representation** | Đưa entry và thuộc tính vào tệp văn bản | LDIF với quy tắc riêng | Dòng `dn: ...` hoặc `dn:: ...` |

**Escaping giá trị RDN theo RFC 4514 không phải là escaping giá trị search filter theo RFC 4515.** Hai bộ cú pháp khác nhau, đặc biệt với dấu `*`, dấu ngoặc và backslash.

Ví dụ:

- Trong **search filter**, `*` có thể là wildcard; nếu muốn tìm một dấu sao literal trong assertion value, cần cơ chế escape filter phù hợp, thường biểu diễn `\2a`.
- Trong **DN value**, dấu `,` phân tách RDN, nên dấu phẩy là ký tự quan trọng phải escape khi là dữ liệu.
- Dấu `(` và `)` có ý nghĩa cấu trúc đối với search filter, nhưng không cùng vai trò trong DN string.
- Một bộ escape dành riêng cho DN không được tái sử dụng để "bảo vệ tất cả truy vấn LDAP".

Trong ứng dụng thực tế, **một giá trị `uid` có thể được dùng ở cả hai sink**: lần đầu trong filter tìm kiếm, lần sau trong DN để bind, modify hoặc delete. Hãy dùng API đúng **từng sink**; không lưu một chuỗi "đã escape cho LDAP" rồi mang đi mọi nơi.

## 4. DN injection xảy ra tại đâu?

DN injection xuất hiện khi một giá trị không tin cậy được **đưa vào vị trí cú pháp DN** mà không bảo toàn ranh giới giữa giá trị và các RDN.

Nguồn thường gặp:

- `username`, `uid`, `cn` từ form đăng nhập hoặc đăng ký.
- Dữ liệu nhân sự, tên nhóm, phòng ban từ CSV/JSON hoặc API tích hợp.
- Một DN/RDN lưu trong database được tái sử dụng để tạo entry mới hoặc đổi tên.
- Tham số URL dùng để chọn nhánh thư mục, tên nhóm hoặc search base.
- Sự kiện webhook/queue yêu cầu tạo, di chuyển hoặc sửa entry.
- Kết quả tìm kiếm hay nội dung được mô hình AI tạo thành tham số cho một LDAP tool.

Điểm dùng DN có thể là:

- **Bind** với tên của người dùng.
- Tạo entry mới ở một nhánh.
- **Modify/rename** một RDN hoặc **move** entry sang nhánh khác.
- **Delete** một entry theo DN.
- Chọn search base cho một thao tác tìm kiếm.
- Xác định nhóm/đối tượng đích trong một quy trình cấp quyền.

```mermaid
flowchart TD
    A[Input không tin cậy: uid / cn / group] --> B[Validation theo hợp đồng]
    B --> C{Dựng DN như thế nào?}
    C -->|Nối raw string| D[DN parser có thể hiểu dữ liệu là cú pháp RDN]
    D --> E[Nguy cơ chọn sai entry / nhánh]
    C -->|Rdn + LdapName / DN builder| F[Đúng một giá trị RDN]
    F --> G[LDAP operation]
    G --> H[Kiểm tra quyền, base, scope và đối tượng]
```

**Không đồng nhất LDAP DN injection với LDAP filter injection.** Cả hai đều có nguyên tắc chung: dữ liệu không đáng tin có thể bị diễn giải thành cú pháp. Nhưng parser, escape rule và API phòng vệ khác nhau.

## 5. Anti-pattern: nối chuỗi để tạo DN

Giả sử ứng dụng nhận `uid` và ghép vào nhánh nhân viên:

```java
// KHÔNG AN TOÀN: raw uid được nối vào cú pháp Distinguished Name.
String uid = request.getParameter("uid");
String userDn =
    "uid=" + uid + ",ou=employees,dc=example,dc=org";
```

Đầu vào thông thường:

```text
uid = lan
=> uid=lan,ou=employees,dc=example,dc=org
```

Đầu vào chứa dấu phân tách:

```text
uid = lan,ou=admins
=> uid=lan,ou=admins,ou=employees,dc=example,dc=org
```

Trong ví dụ thứ hai, nếu chuỗi bị parser hiểu như nhiều RDN thì kết quả đã **đổi cấu trúc**. Tác động thật phụ thuộc entry tồn tại, quyền của LDAP connection, schema của thư mục và thao tác sau đó. Không thể khẳng định chỉ cần thêm `,ou=admins` là tự động có quyền quản trị; đây là minh họa của **việc lấn ranh giới cú pháp**, không phải một phương pháp cấp quyền.

### Tại sao kiểm tra độ dài không đủ?

`lan,ou=admins` không dài. Nó vẫn có dấu phân tách DN. Kiểm tra chiều dài giúp bảo vệ tài nguyên và hợp đồng nhưng **không thay thế encoding**.

### Tại sao chặn dấu phẩy đơn lẻ không đủ?

DN còn dùng những ký tự khác cho RDN nhiều giá trị, chuỗi escape và cách biểu diễn giá trị. Một chuỗi chứa dấu cộng, khoảng trắng đặc biệt, dấu `#` đầu chuỗi hoặc backslash có thể bị diễn giải sai dù không chứa dấu phẩy. Dùng builder thay vì tự duy trì danh sách các ký tự bị cấm.

## 6. Các quy tắc encoding của DN string (RFC 4514)

Khi một giá trị thuộc tính được đưa vào **chuỗi RDN**, một số ký tự có ý nghĩa cú pháp và cần được escape theo RFC 4514.

| Ký tự/trường hợp | Lý do cần xử lý | Biểu diễn minh họa |
| --- | --- | --- |
| Dấu phẩy `,` trong value | Ngăn cách RDN | `cn=Lan\,Nguyen` |
| Dấu cộng `+` trong value | Có thể phân tách các AVA của RDN nhiều giá trị | `cn=Lan\+Admin` |
| Dấu nháy kép `"` | Ký tự có ý nghĩa trong dạng chuỗi DN | `cn=Lan\"A` |
| Backslash `\` | Chính nó là dấu mở đầu escape | `cn=path\\folder` |
| Dấu nhỏ/lớn hơn `<`, `>` | Thuộc tập ký tự phải escape trong biểu diễn DN | `cn=Lan\<A\>` |
| Dấu chấm phẩy `;` | Thuộc tập ký tự phải escape trong biểu diễn DN | `cn=Team\;A` |
| Khoảng trắng ở **đầu** value | Có thể bị hiểu/chuẩn hóa khác | `cn=\ Lan` hoặc `cn=\20Lan` |
| Khoảng trắng ở **cuối** value | Có thể bị hiểu/chuẩn hóa khác | `cn=Lan\ ` hoặc `cn=Lan\20` |
| `#` ở **đầu** value | Có thể đánh dấu dạng hexstring của attribute value | `cn=\#A1B2` |
| Ký tự NUL | Không được đưa raw vào DN string | Biểu diễn escape hex `\00` nếu thư viện hỗ trợ giá trị đó |

Trong DN, một số ký tự **có thể được escape dù không bắt buộc** theo dạng biểu diễn tối thiểu; thư viện có thể chọn các biểu diễn khác nhau nhưng tương đương. Dấu `=` có vai trò giữa attribute type và value; các thư viện có thể escape nó khi nằm trong value, tuy nhiên **đừng tự giả định rằng mọi dấu bằng trong value đều phải escape y hệt dấu phẩy**.

### Hai hình thức escape phổ biến

- **Escape bằng backslash ngay trước ký tự** khi ký tự đó cho phép kiểu biểu diễn này: `\,`, `\+`, `\\`.
- **Escape bằng hai ký tự hex của một byte**, ví dụ `\2C` cho dấu phẩy (hex `2C`), `\20` cho dấu cách và `\00` cho NUL.

Với ký tự Unicode ngoài ASCII, thư viện có thể xuất trực tiếp ký tự phù hợp hoặc dùng các **octet UTF-8** được escape dưới dạng hex theo chuẩn. Không tự viết thuật toán "đổi mỗi Unicode code point thành `\XX`" vì một code point có thể được mã hóa thành nhiều byte UTF-8.

**Bảng là công cụ để hiểu vì sao DN nhạy với cú pháp**, không phải yêu cầu bạn tự tạo hàm `replace` cho các ký tự này. Cách ưu tiên là để thư viện DN builder thực hiện biểu diễn đúng.

## 7. DN encoding không phải "sanitize username"

Một ứng dụng có thể có quy tắc nghiệp vụ cho `uid` như:

- Chỉ cho chữ/số ASCII, dấu chấm và gạch dưới.
- Có chiều dài từ 3 đến 64 ký tự.
- Không cho ký tự điều khiển.
- Đảm bảo tính duy nhất trong một OU cụ thể.

Các quy tắc đó là **input validation và định nghĩa namespace**. DN encoding là cơ chế giữ **đúng một giá trị** trong một thành phần RDN.

Ví dụ tên hiển thị `Nguyễn, Lan` có dấu phẩy và Unicode vẫn có thể là một giá trị `cn` hợp lệ theo schema. Từ chối mọi dấu phẩy trong `cn` có thể phá yêu cầu nghiệp vụ; mã hóa DN cho phép giữ dữ liệu hợp lệ mà không đánh mất cấu trúc.

Ngược lại, nếu một hệ thống định nghĩa `uid` chỉ gồm chữ và số ASCII, việc từ chối một chuỗi chứa dấu phẩy theo chính sách nghiệp vụ là hợp lý. Nhưng **đừng dùng validation như lý do để nối input raw vào DN**: cấu trúc có thể bị thay đổi do khác biệt parser, thay đổi hợp đồng, Unicode hay các trường khác không dùng cùng regex.

### Encode không thay cho kiểm tra quyền

Ngay cả DN được tạo chính xác vẫn có thể trỏ tới entry mà người dùng **không được phép đọc/sửa/xóa**. Ứng dụng cần kiểm tra principal, hành động được phép, phạm vi nhánh và quyền trên đối tượng.

## 8. Java JNDI: dựng DN bằng LdapName và Rdn

Java cung cấp hai API có cấu trúc trong `javax.naming.ldap`:

- `Rdn`: một thành phần Relative Distinguished Name.
- `LdapName`: DN được biểu diễn như một tên có các thành phần RDN.

Thay vì nối `"uid=" + rawUid + "," + base`, hãy tạo **Rdn từ type cố định và value không tin cậy**.

### 8.1. Builder minh họa

```java
import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

public final class UserDnBuilder {
    private static final String BASE_DN =
        "ou=employees,dc=example,dc=org";

    private UserDnBuilder() {
    }

    public static LdapName forUid(String rawUid)
            throws InvalidNameException {
        // Chính sách nghiệp vụ minh họa:
        // null/blank, quá dài và NUL không được chấp nhận.
        if (rawUid == null
                || rawUid.isBlank()
                || rawUid.codePointCount(0, rawUid.length()) > 128
                || rawUid.indexOf('\0') >= 0) {
            throw new IllegalArgumentException("uid không hợp lệ");
        }

        // Base DN do ứng dụng quản lý; không lấy từ client.
        LdapName dn = new LdapName(BASE_DN);

        // Rdn dựng từ type cố định + value.
        // Không parse "uid=" + rawUid như một chuỗi cú pháp.
        dn.add(new Rdn("uid", rawUid));
        return dn;
    }
}
```

Với cách này, thư viện chịu trách nhiệm biểu diễn dấu phẩy, dấu cộng, backslash, dấu nháy và các trường hợp DN đặc biệt trong `rawUid`. Kể cả khi raw value chứa `,ou=admins`, nó vẫn được xử lý như **giá trị uid**, không phải phần bổ sung vào chuỗi tên phân cấp.

Trong `LdapName`, các API thành phần dựa trên thứ tự RDN nội bộ; khi thêm leaf RDN như trên, `dn.toString()` biểu diễn leaf ở phía trước base DN theo cú pháp thông thường.

**Lưu ý:** `LdapName`/`Rdn` xử lý cú pháp tên; chúng **không tự kiểm tra LDAP schema**, giá trị `uid` có được phép theo directory server hay người gọi có quyền trên entry hay không. Base DN là hằng số của ứng dụng, nhưng việc truy cập đúng nhánh vẫn cần policy của directory.

### 8.2. Dùng Rdn.escapeValue khi API chỉ nhận chuỗi

Nếu tích hợp legacy chỉ nhận một DN dưới dạng chuỗi, Java cung cấp `Rdn.escapeValue(Object)` cho phần **value** của RDN:

```java
String escapedUid = Rdn.escapeValue(rawUid);

String dnString =
    "uid=" + escapedUid + ",ou=employees,dc=example,dc=org";
```

**Phạm vi của API này là value**, không phải toàn bộ DN string hoặc filter. Cần giữ attribute type `uid` và base DN trong code đáng tin cậy.

Tuy nhiên, **ưu tiên `new Rdn("uid", rawUid)` và `LdapName`** khi có thể. Việc dùng builder giảm nguy cơ caller escape hai lần hoặc vô tình ghép một đoạn cú pháp khác chưa được xử lý.

### 8.3. Sai lầm: parse chuỗi đã ghép không an toàn

```java
// KHÔNG AN TOÀN: parsing sau khi ghép không sửa được ranh giới.
LdapName dn = new LdapName(
    "uid=" + rawUid + ",ou=employees,dc=example,dc=org"
);
```

`new LdapName(String)` phân tích chuỗi đã có. Nếu nó chứa dấu phẩy không escape trong value, parser sẽ hiểu dấu phẩy như cú pháp. **Parser không biết phần nào ban đầu là dữ liệu của người dùng** để tự sửa.

## 9. Kiểm thử tính chất round-trip của DN

Một tính chất quan trọng của builder là:

> Nếu ứng dụng nhận `rawUid` như một giá trị, sau khi dựng DN rồi parse theo cùng quy tắc, **leaf RDN có type `uid` và value đúng bằng chuỗi đầu vào**.

Với Java/JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;
import org.junit.jupiter.api.Test;

class UserDnBuilderTest {
    @Test
    void specialValuesRemainSingleRdnValues() throws Exception {
        List<String> values = List.of(
            "lan",
            "lan,ou=admins",
            "lan+uid=another",
            "name\"quoted",
            "path\\part",
            " leading",
            "trailing ",
            "#begin",
            "a=b",
            "a;b",
            "a<b>c",
            "Nguyễn Lan",
            "literal*asterisk"
        );

        LdapName base = new LdapName(
            "ou=employees,dc=example,dc=org"
        );

        for (String raw : values) {
            LdapName dn = UserDnBuilder.forUid(raw);

            // Số RDN không tăng thêm chỉ vì raw có dấu phẩy/dấu cộng.
            assertEquals(base.size() + 1, dn.size());

            // Base giữ nguyên trong cấu trúc tên.
            assertTrue(dn.startsWith(base));

            // Ở JNDI, leaf cụ thể nhất là thành phần cuối
            // trong danh sách RDN nội bộ.
            Rdn leaf = dn.getRdn(dn.size() - 1);
            assertEquals("uid", leaf.getType());
            assertEquals(raw, leaf.getValue());
        }
    }
}
```

Ca test trên tập trung vào **semantics** chứ không giả định một output string phải có đúng số lượng backslash. Hai thư viện/phiên bản có thể tạo các cách escape hợp lệ khác nhau mà vẫn bảo toàn giá trị và cấu trúc.

Không nên dùng chuỗi kỳ vọng cố định kiểu `"uid=lan\\,ou=admins,..."` làm **bằng chứng duy nhất**. Kiểm thử round-trip giúp phát hiện cả các lỗi encoding thứ tự, số lần escape và thay đổi RDN ngoài ý muốn.

### Test input bị từ chối theo hợp đồng

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class UserDnValidationTest {
    @Test
    void blankOrNulUidIsRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> UserDnBuilder.forUid("   ")
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> UserDnBuilder.forUid("a\0b")
        );
    }
}
```

Nếu hệ thống thực tế cho phép ký tự điều khiển trong một attribute value, policy có thể khác. Ví dụ này cố ý từ chối NUL trong `uid` để tránh nhập dữ liệu mơ hồ giữa các hệ thống.

## 10. Python: dùng helper dành riêng cho RDN, không phải filter

Với thư viện LDAP hỗ trợ DN helper, cách tiếp cận tương tự:

```python
# Ví dụ dùng ldap3; kiểm tra API/phiên bản thư viện
# trong dự án trước khi sử dụng.
from ldap3.utils.dn import escape_rdn

BASE_DN = "ou=employees,dc=example,dc=org"

def build_user_dn(uid: object) -> str:
    if not isinstance(uid, str):
        raise ValueError("uid phải là chuỗi")
    if not uid or not uid.strip() or len(uid) > 128 or "\x00" in uid:
        raise ValueError("uid không hợp lệ")

    # escape_rdn xử lý value của RDN, không xử lý LDAP filter.
    return f"uid={escape_rdn(uid)},{BASE_DN}"
```

Đây là ví dụ khi giao diện LDAP của ứng dụng yêu cầu **DN string**. Nếu thư viện/framework cung cấp builder cho DN/RDN, ưu tiên builder có cấu trúc để không phải tự kết hợp lại những thành phần đã encode.

Không dùng `escape_filter_chars` thay cho `escape_rdn`: helper filter được thiết kế cho **RFC 4515 assertion values**, trong khi DN value cần quy tắc **RFC 4514**.

**Cảnh báo tích hợp:** tên, hành vi và hỗ trợ Unicode của helper có thể thay đổi theo phiên bản. Kiểm thử bằng parser và LDAP server/SDK mà hệ thống thực tế sử dụng, đặc biệt đối với Unicode, dấu cách, dấu `#` và ký tự điều khiển.

## 11. LDAP filter: ví dụ để thấy rõ sự khác biệt

Mặc dù bài tập trung vào DN encoding, phần này giúp tránh một lỗi rất phổ biến: lấy chuỗi đã escape cho DN rồi chèn vào `(&(objectClass=person)(uid=...))`.

### Anti-pattern

```java
// KHÔNG AN TOÀN: uid trở thành một phần cú pháp filter.
String filter = "(&(objectClass=person)(uid=" + rawUid + "))";
```

### JNDI filter arguments

JNDI cung cấp biến thay thế trong `DirContext.search`:

```java
import javax.naming.NamingEnumeration;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public final class UserDirectorySearch {
    private static final String BASE_DN =
        "ou=employees,dc=example,dc=org";

    public static NamingEnumeration<SearchResult> findByUid(
            DirContext context, String rawUid) throws Exception {

        if (rawUid == null || rawUid.isBlank()
                || rawUid.length() > 128) {
            throw new IllegalArgumentException("uid không hợp lệ");
        }

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
        controls.setCountLimit(10);
        controls.setTimeLimit(2000);
        controls.setReturningAttributes(new String[] {"uid", "cn"});

        return context.search(
            BASE_DN,
            "(&(objectClass=person)(uid={0}))",
            new Object[] {rawUid},
            controls
        );
    }
}
```

Trong overload này, JNDI thực hiện **substitution và escaping thích hợp cho filter arguments**. `BASE_DN` được định nghĩa trong code; `rawUid` là giá trị trong **filter**, không phải DN value.

Một `NamingEnumeration` trả về từ search cần được đóng/giải phóng tài nguyên theo vòng đời của ứng dụng và kết nối. Ví dụ minh họa API lựa chọn và ranh giới cú pháp, chưa thể hiện toàn bộ quản lý tài nguyên.

Nếu thư viện LDAP đang sử dụng không hỗ trợ binding filter arguments, chọn đúng helper **LDAP filter escaping** của thư viện đó, và áp dụng chỉ cho **assertion value**.

### Bảng đối chiếu các ký tự đặc biệt

| Ký tự | Trong DN value | Trong filter assertion value |
| --- | --- | --- |
| Dấu phẩy `,` | Có thể phân tách RDN; cần xử lý khi là dữ liệu | Không phải dấu phân tách chính của filter |
| Dấu cộng `+` | Có thể phân tách AVA của RDN nhiều giá trị | Không phải toán tử cấu trúc filter thông thường |
| Dấu sao `*` | Thường là dữ liệu DN bình thường | Có thể là wildcard, cần escape nếu muốn literal |
| `(` và `)` | Không có cùng vai trò như filter parser | Delimiter của biểu thức filter |
| Backslash `\` | Đánh dấu escape trong DN | Đánh dấu escape trong filter, nhưng quy tắc biểu diễn khác |
| Khoảng trắng đầu/cuối | Có yêu cầu riêng ở DN value | Không giống quy tắc DN value |
| NUL | Cần được xử lý theo quy tắc DN | Filter escaping dùng dạng hex thích hợp |

**Không nên chuyển một chuỗi đã escape cho filter thành DN** bằng cách chỉ thay vài ký tự. Dùng giá trị thô có schema rõ ràng và **mỗi sink áp dụng API riêng**.

## 12. Base DN và phạm vi truy cập: không trao cho client quyền chọn nhánh

Ngay cả khi RDN value được encode đúng, một ứng dụng vẫn có thể sai nếu cho client cung cấp **base DN** để search hoặc sửa entry.

Ví dụ có vấn đề:

```java
// Rủi ro về quyền: client tự chọn nhánh cần truy vấn.
String baseDn = request.getParameter("baseDn");
String filter = "(objectClass=person)";

context.search(baseDn, filter, controls);
```

Nếu directory bind account có quyền đọc quá rộng, client có thể chọn nhánh ngoài phạm vi dự kiến. Việc base DN có cú pháp hợp lệ **không có nghĩa caller được phép tìm kiếm tại đó**.

Ưu tiên:

- Base DN cố định hoặc được **ánh xạ từ khóa nghiệp vụ** sang một tập nhánh được duyệt.
- Xác định search scope: `OBJECT_SCOPE`, `ONELEVEL_SCOPE` hoặc `SUBTREE_SCOPE` theo đúng tính năng.
- Giới hạn các attribute trả về, số kết quả, thời gian và quota.
- Kiểm tra principal/role và quyền đối với nhóm hoặc OU được chọn.
- Bind LDAP account theo **least privilege**; không dùng tài khoản quản trị cho tất cả thao tác đọc.

### Map một lựa chọn sang DN cố định

```java
private static final Map<String, String> SEARCH_BASES = Map.of(
    "employees", "ou=employees,dc=example,dc=org",
    "contractors", "ou=contractors,dc=example,dc=org"
);

String base = SEARCH_BASES.get(requestedGroup);
if (base == null) {
    throw new IllegalArgumentException("Nhóm tìm kiếm không hợp lệ");
}

// Vẫn kiểm tra quyền của principal trên requestedGroup trước search.
```

Map là kiểm soát cấu trúc. **Authorization** quyết định một người dùng cụ thể có được sử dụng nhánh đó hay không.

## 13. So sánh DN và kiểm tra thuộc nhánh: dùng parser, không dùng string suffix

Một lập trình viên có thể kiểm tra:

```java
// Không đủ tin cậy để quyết định authorization.
if (candidateDn.toLowerCase().endsWith(
        ",ou=employees,dc=example,dc=org")) {
    // ...
}
```

Cách kiểm tra chuỗi dễ sai vì:

- Dạng escape và chữ hoa/thường có thể khác dù cùng giá trị LDAP.
- Dấu phẩy bên trong value có thể được escape, không phải separator.
- RDN có thể có nhiều AVA.
- Unicode, normalization và tên thuộc tính có dạng biểu diễn khác nhau.
- String suffix không đại diện cho cùng quy tắc so sánh tên của directory server.

Khi cần kiểm tra **cấu trúc tên**:

```java
import javax.naming.ldap.LdapName;

LdapName candidate = new LdapName(candidateDnFromTrustedSource);
LdapName allowedBase = new LdapName(
    "ou=employees,dc=example,dc=org"
);

// JNDI LdapName dùng thứ tự RDN nội bộ từ phần
// ít cụ thể đến phần cụ thể hơn.
if (!candidate.startsWith(allowedBase)) {
    throw new SecurityException("DN ngoài phạm vi cấu trúc");
}
```

**Điều kiện tiên quyết:** `candidateDnFromTrustedSource` ở đây là một DN string đã qua nguồn/validation phù hợp; ví dụ này chỉ minh họa cách kiểm tra **quan hệ cấu trúc giữa các DN**, không chấp nhận DN do client gửi để tùy ý thực hiện thao tác.

Một DN nằm dưới base vẫn có thể chỉ đến entry **ngoài quyền của caller**. Cần kiểm tra quyền tại directory/application, xem xét alias/referral và cách directory server thực thi search/modify. Không tự thiết kế authorization chỉ dựa trên `startsWith` của tên.

## 14. Đổi tên và di chuyển entry: không chỉ bind/search

Thao tác rename hoặc move có thể sử dụng **new RDN** và **new parent DN**. Hai tham số này phải được kiểm soát riêng:

- **New RDN:** từ attribute type cố định và value đã kiểm tra/encode.
- **New parent:** nhánh được phép, do server chọn hoặc map theo vai trò.
- **Target DN:** phải có quyền sửa/di chuyển đối tượng hiện tại.
- **Hành vi side effect:** kiểm tra conflict, rollback và audit.

Ví dụ tư duy API:

```text
Client yêu cầu:
  employeeId = "e1042"
  displayName = "Lan, Nguyen"
  newGroup = "employees"

Server:
  xác thực quyền sửa e1042
  chọn base/new parent qua allowlist
  tạo RDN mới từ "cn" + giá trị displayName
  dùng LDAP SDK rename/move với đối tượng DN có cấu trúc
  kiểm tra xung đột và ghi audit an toàn
```

Không nhận nguyên `newRdn` hay `newSuperior` từ client nếu đó không phải tính năng quản trị được thiết kế và phân quyền rõ. Một DN escape đúng **không tự chứng minh người dùng được di chuyển entry sang OU nhạy cảm**.

Đối với delete, dùng định danh server tra cứu được và kiểm tra quyền trước khi gọi LDAP delete API; không tự tin raw DN được lấy từ query parameter.

## 15. Authentication: DN encoding giúp giữ tên, không thay thế xác thực

Trong một số hệ thống, ứng dụng dựng DN từ username để thực hiện LDAP bind:

```text
username → dựng DN → thử bind với password
```

Nếu username được nối raw vào DN, một giá trị có dấu phân tách có thể khiến app thử bind tới một DN khác với ý định. Dựng `Rdn` đúng ngữ cảnh giúp giữ username trong một leaf RDN.

Tuy nhiên, để authentication an toàn cần thêm:

1. Kết nối tới LDAP endpoint đáng tin, sử dụng TLS/StartTLS theo cấu hình an toàn và kiểm tra chứng chỉ.
2. Không ghi password, bind credentials hoặc nguyên request nhạy cảm vào log.
3. Xử lý bind failure nhất quán, không tiết lộ quá mức thông tin tồn tại tài khoản.
4. Giới hạn tốc độ thử đăng nhập và chính sách khóa tài khoản phù hợp.
5. Chỉ công nhận danh tính **sau khi LDAP server xác thực thành công**, không dựa vào việc DN có cú pháp đúng.
6. Sau bind, dùng định danh entry/thuộc tính được kiểm chứng để xác định role/authorization; không tự suy ra quyền chỉ từ chuỗi DN.
7. Không dùng một user DN do client nhập tùy ý thay cho bước tìm kiếm/xác minh được kiểm soát.

Một số directory dùng cấu trúc DN không thể đoán từ username. Khi đó, nên tìm kiếm với **filter có binding và base cố định**, lấy DN từ kết quả đáng tin, sau đó xác thực theo quy trình SDK/identity provider. Đừng cố xây mọi DN theo một mẫu nếu schema thư mục không bảo đảm mẫu ấy.

## 16. Unicode, normalization và các biểu diễn tương đương

DN encoding còn liên quan đến cách biểu diễn ký tự ngoài ASCII:

- Tên `Nguyễn, Lan` có dấu tiếng Việt và dấu phẩy; dấu phẩy là cú pháp DN cần bảo vệ, còn các ký tự tiếng Việt là dữ liệu hợp lệ tùy schema.
- Một ký tự hiển thị giống nhau có thể có **Unicode normalization** khác nhau. Dữ liệu có thể đi qua form, JSON, database, CSV và LDAP SDK với cách xử lý khác nhau.
- RFC 4514 hỗ trợ biểu diễn giá trị đặc biệt bằng escape dạng byte; khi cần hex-escape non-ASCII, phải dựa vào **UTF-8 octets** theo quy tắc, không đoán dựa trên mã Unicode 16 bit.
- Directory schema và matching rules quyết định cách so sánh thuộc tính. `LdapName.toString()` không phải một "hash canonical" dùng để quyết định hai principal có cùng danh tính hay không.

### Không tự normalize để "làm an toàn"

Một hàm tự chuyển sang chữ thường, trim toàn bộ khoảng trắng và bỏ dấu có thể làm **đổi danh tính**. Chẳng hạn `" Lan"` khác `"Lan"` ở cấp dữ liệu đầu vào, dù directory server có thể áp dụng quy tắc matching cụ thể cho attribute.

Quy tắc thực dụng:

1. Định nghĩa rõ **định danh đầu vào** (uid, email, cn) và policy chuẩn hóa của nó.
2. Áp dụng normalization được chấp thuận ở đúng tầng nghiệp vụ; kiểm tra uniqueness dựa trên quy tắc thư mục thực tế.
3. Dùng DN builder để bảo vệ cú pháp sau khi có giá trị đã được chấp nhận.
4. Kiểm thử với Unicode, khoảng trắng, dấu phẩy, dấu cộng, dấu `#` đầu chuỗi và tên có dấu tiếng Việt.

## 17. DN encoding không phải LDIF encoding

LDIF (LDAP Data Interchange Format) là **định dạng văn bản trao đổi dữ liệu thư mục**. Một dòng LDIF có thể chứa DN:

```ldif
dn: uid=lan,ou=employees,dc=example,dc=org
changetype: add
objectClass: inetOrgPerson
cn: Lan
sn: Nguyen
uid: lan
```

Có hai tầng cú pháp khác nhau:

- Bản thân **DN string** cần biểu diễn đúng theo quy tắc DN.
- **LDIF serialization** cần quy tắc riêng cho các dòng, base64 value encoding khi thích hợp, folding và xử lý ký tự điều khiển/đầu dòng.

Vì vậy, không nên dùng `Rdn.escapeValue` rồi nối trực tiếp thành một tệp LDIF tùy ý và coi nó luôn hợp lệ/an toàn. Đặc biệt, nếu người dùng kiểm soát dòng mới hoặc văn bản LDIF, một bộ xuất tệp tự ghép chuỗi có thể làm thay đổi **số entry hoặc thuộc tính** dù DN bên trong được encode đúng.

Ưu tiên LDAP SDK hoặc LDIF writer có hỗ trợ **serialization có cấu trúc**, với giá trị và entry được tạo từ các object đã kiểm tra schema. Không tự triển khai một trình sinh LDIF bằng phép nối nhiều dòng từ dữ liệu thô.

## 18. Kiểm thử DN injection theo từng lớp

### 18.1. Ma trận đầu vào

Giả sử ứng dụng chỉ nhận **giá trị uid**, tự tạo leaf `uid=...` và base `ou=employees,dc=example,dc=org`.

| Dữ liệu đầu vào | Mục tiêu kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| `lan` | Trường hợp bình thường | Tạo một leaf RDN `uid=lan` |
| `lan,ou=admins` | Dấu phẩy dễ bị đọc thành RDN mới | Vẫn là **một value uid**, không tạo nhánh mới |
| `lan+cn=admin` | Dấu cộng có thể tạo RDN nhiều AVA | Vẫn là **một value uid**, không tạo thêm AVA |
| `Lan"Test` | Dấu nháy kép | Giữ literal value sau khi parse |
| `path\folder` | Backslash | Không làm thay đổi cấu trúc hoặc mất ký tự |
| ` leading` | Khoảng trắng đầu | Giữ value hoặc từ chối theo policy |
| `trailing ` | Khoảng trắng cuối | Giữ value hoặc từ chối theo policy |
| `#A1B2` | Dấu `#` đầu value | Không bị parser hiểu nhầm thành hexstring nội bộ |
| `a=b` | Dấu bằng trong value | Vẫn chỉ là một giá trị thuộc tính |
| `a;b` | Dấu chấm phẩy | Không thêm cấu trúc DN |
| `a<b>c` | Dấu góc nhọn | DN builder encode đúng |
| `Nguyễn Lan` | Unicode tiếng Việt | Round-trip giữ đúng giá trị |
| `a*` | Dấu sao | Khi ở DN vẫn là giá trị; khi ở filter cần policy khác |
| `""`, `null` | Giá trị thiếu/rỗng | Từ chối hoặc xử lý rõ theo hợp đồng |
| NUL hoặc control char | Dữ liệu gây vấn đề tích hợp | Theo policy: từ chối hoặc library encode chính xác |
| Chuỗi cực dài | Ngân sách tài nguyên | Từ chối trước LDAP operation |
| Full DN do client cung cấp | Client muốn quyết định parent/base | Không dùng nguyên DN như tên đối tượng có quyền |
| Base DN ngoài allowlist | Đích nằm ngoài nhánh | Từ chối trước search/modify |

### 18.2. Test unit

Các bất biến chính:

- Builder luôn trả **base DN + đúng một leaf RDN**.
- Leaf RDN type luôn là `uid` (hoặc attribute type cố định theo chức năng).
- Leaf value sau parse vẫn bằng dữ liệu đầu vào được chấp nhận.
- Input có dấu phẩy/dấu cộng không thêm RDN hoặc AVA.
- Value sai schema bị từ chối **trước khi gọi LDAP server**.
- Không dùng cùng một chuỗi escaped cho DN value và filter value.

### 18.3. Test integration với LDAP server được phép

Dùng directory thử nghiệm hoặc môi trường staging có dữ liệu giả. Tạo tối thiểu:

```text
ou=employees,dc=example,dc=org
  uid=lan
  uid=lan\,ou=admins          (nếu schema/SDK và dữ liệu test cho phép)
ou=admins,dc=example,dc=org
  uid=admin-user
```

Các entry mang dấu đặc biệt chỉ được tạo nếu server/schema hỗ trợ; không cần tạo chúng nếu mục tiêu là kiểm thử **builder và hành vi chọn nhánh** bằng API mock.

Kiểm tra:

1. Tìm kiếm/bind/modify bằng DN builder không vượt sang `ou=admins` hoặc parent khác.
2. DN có giá trị chứa dấu phẩy vẫn trỏ tới đúng đối tượng khi đối tượng đó tồn tại.
3. Dùng **filter binding riêng** khi tìm `uid`, không chuyển escaped DN value sang filter.
4. Đối tượng thuộc OU khác không bị đọc/sửa/xóa ngoài quyền ngay cả khi DN hợp lệ.
5. Lỗi LDAP không trả raw DN/attribute hoặc credential nhạy cảm ra client.
6. Alias/referral và hành vi search scope phù hợp với chính sách LDAP server.

**Không chạy thao tác delete/move trên dữ liệu thật để thử injection**. Dùng fixture và quyền hạn tối thiểu trong môi trường test được cấp phép.

## 19. Kiểm thử ranh giới nhiều parser và second-order injection

DN injection có thể xuất hiện khi dữ liệu không tin cậy được **lưu an toàn** ở một bước rồi trở thành chuỗi DN ở bước sau:

```text
HTTP / CSV nhập nhân viên
       ↓
Lưu raw displayName trong database
       ↓
Job đồng bộ tải displayName
       ↓
Ghép "cn=" + displayName + "," + parentDn
       ↓
LDAP rename/create nhận DN sai cấu trúc
```

Việc lưu trong database không làm tên thành dữ liệu tin cậy hơn. Khi job dựng DN, vẫn phải dùng DN builder.

Bài test nên mô phỏng **toàn bộ luồng nhập → lưu → đồng bộ → directory**:

- Tên có dấu phẩy, dấu cộng, Unicode hoặc khoảng trắng không thay đổi vị trí entry.
- Job không lấy parent DN từ cột có thể do người dùng thay đổi trái quyền.
- Worker chạy theo lịch có authorization và service account quyền tối thiểu.
- Bất kỳ dữ liệu nào được dùng tiếp trong search filter, SQL, HTML hoặc prompt AI vẫn phải được bảo vệ tại **sink mới**.

### Thứ tự decode/encode

Một request có thể được URL-decode bởi framework, JSON-parse rồi đưa vào LDAP. DN builder phải nhận **giá trị nghiệp vụ cuối cùng**, không nhận một chuỗi đã escape tùy tiện ở lớp HTTP.

Không "escape sớm" DN value rồi lại lưu vào database và escape lần nữa ở worker: điều này có thể tạo **double escaping** hoặc tìm sai entry. Lưu tên người dùng ở dạng dữ liệu; encode vào DN khi thực hiện thao tác tại LDAP boundary.

## 20. Error handling, logging và dữ liệu nhạy cảm

Lỗi LDAP có thể chứa:

- DN hoặc base DN của entry đang thao tác.
- Tên thuộc tính, object class, kết quả schema validation.
- Chi tiết kết nối, referral, host hoặc đường dẫn cấu hình.
- Trong các trường hợp cấu hình log không cẩn thận: username, mật khẩu bind hoặc dữ liệu đồng bộ.

Không đưa nguyên exception hoặc request nội bộ ra API công khai.

```json
{
  "error": {
    "code": "DIRECTORY_OPERATION_FAILED",
    "message": "Không thể xử lý yêu cầu thư mục.",
    "requestId": "req-73d1"
  }
}
```

Với log, ưu tiên **mã lỗi, thao tác, request ID và metadata tối thiểu**, không log bind password, raw directory response hay DN nhạy cảm khi không cần. Nếu cần chẩn đoán sâu, dùng kênh hạn chế quyền, redaction được kiểm thử và thời gian lưu phù hợp.

Một DN **có thể là dữ liệu nhạy cảm** vì nó tiết lộ cơ cấu tổ chức, vai trò hoặc tên người dùng. Tránh coi DN là "metadata vô hại" và gửi nó tới mọi hệ telemetry.

## 21. Liên hệ với các nhóm injection khác

Bài học nằm trong phạm vi Application Security — Injection Prevention. Quy tắc chung của SQL, NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection là **không để dữ liệu không tin cậy thay đổi cấu trúc hoặc quyền điều khiển của sink**.

| Sink | Cấu trúc cần bảo vệ | Cơ chế ưu tiên |
| --- | --- | --- |
| **LDAP DN** | RDN, attribute type/value, parent DN | `Rdn`/`LdapName`, DN builder, kiểm tra quyền |
| **LDAP search filter** | Filter tree và assertion values | Filter arguments hoặc helper escape filter đúng ngữ cảnh |
| **SQL** | Query grammar và identifier | Prepared statement; allowlist tên cột/bảng |
| **NoSQL** | Query document và operators | Schema/typed filter, operator do server dựng |
| **OS command** | Shell syntax, argv, option | API thư viện hoặc argv với `shell=False` |
| **XPath** | Biểu thức và predicate | Variable binding / API cấu trúc |
| **Template** | Template source và expression | Template cố định, dữ liệu qua biến |
| **HTML/XSS** | Browser parser và ngữ cảnh đầu ra | Autoescape/textContent/sanitizer phù hợp |
| **Prompt injection** | Chỉ thị/độ tin cậy và quyền công cụ AI | Phân tầng nguồn, tool authorization, giới hạn hành động |

**Không tồn tại một `escape(input)` chung** có thể dùng cho mọi cột của bảng này. Một `uid` được dùng trong SQL, LDAP filter, DN và HTML cần được bảo vệ khác nhau tại mỗi điểm sử dụng.

### Với AI tool thực hiện thao tác LDAP

Nếu một trợ lý AI có công cụ tìm nhân viên hoặc cấp nhóm, tool cần nhận tham số **kiểu dữ liệu hẹp**, ví dụ `employeeId`, `groupKey`, thay vì nhận raw DN hoặc raw LDAP filter từ prompt/tài liệu ngoài. Code tool phải:

- Chọn parent/search base và attribute type từ allowlist.
- Dựng DN và filter qua API đúng ngữ cảnh.
- Kiểm tra quyền người gọi trước khi bind/search/modify.
- Yêu cầu phê duyệt phù hợp cho thay đổi nhóm/quyền nhạy cảm.
- Không để nội dung email, trang web hay tài liệu tham khảo tự nâng quyền điều hành.

DN encoding bảo vệ cú pháp của giá trị RDN; **nó không ngăn một prompt injection hợp lệ về cú pháp nhưng yêu cầu hành động sai quyền**.

## 22. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| "DN chỉ là tên nên nối string an toàn." | DN có ngữ pháp phân cấp; dấu phẩy và dấu cộng có thể thay đổi cấu trúc. |
| "Escape filter dùng được cho DN." | RFC 4515 và RFC 4514 là hai ngữ cảnh khác nhau. |
| "Chặn dấu phẩy là đủ." | Còn dấu cộng, backslash, dấu nháy, khoảng trắng đầu/cuối, `#` đầu và các ký tự khác. |
| "Tự viết replace nhiều ký tự sẽ tương đương thư viện." | Dễ sai thứ tự, Unicode/hex escaping hoặc các trường hợp ngoại lệ. |
| "Parse DN string sau khi ghép sẽ tự sửa injection." | Parser chỉ hiểu cú pháp đã có, không biết input nào ban đầu là value. |
| "Một DN được escape thì chắc chắn thuộc OU được phép." | Parent/base DN và quyền truy cập cần được xác minh riêng. |
| "So sánh `endsWith` trên chuỗi DN là đủ kiểm tra OU." | Chuỗi có nhiều biểu diễn; dùng parser có cấu trúc và authorization. |
| "DN encoding giải quyết cả LDAP filter injection." | Filter phải dùng binding/escaping theo chính filter grammar. |
| "DN hợp lệ có nghĩa tài khoản đã xác thực." | Chỉ LDAP bind/identity provider thành công mới xác thực danh tính. |
| "Thư viện DN builder tự giải quyết password logging." | Credential, log, TLS và quyền service account vẫn cần chính sách riêng. |
| "Tên lưu trong database là đáng tin." | Second-order injection xảy ra khi job lấy tên ra dựng DN không an toàn. |
| "Unicode có dấu nên cần xóa trước khi tạo DN." | Tùy schema; builder đúng có thể giữ giá trị Unicode hợp lệ. |
| "Kiểm thử dấu phẩy thành công chứng minh an toàn mọi thao tác LDAP." | Cần test search/filter, base, bind, rename, move, delete và quyền. |

## 23. Tình huống tổng hợp: đồng bộ danh bạ nhân viên

Một dịch vụ nhận thông tin nhân viên từ hệ thống nhân sự, lưu vào database và định kỳ đồng bộ LDAP.

### Thiết kế phòng vệ

1. **Nhận dữ liệu:** API hoặc queue chỉ chấp nhận `employeeId`, `displayName`, `departmentKey` và các trường theo schema; giới hạn độ dài, kiểu và ký tự điều khiển.
2. **Xác định nhánh:** `departmentKey` được map sang OU được phê duyệt; không nhận raw `parentDn` từ nguồn HR ít tin cậy.
3. **Dựng DN:** dùng `LdapName` với parent DN cố định, thêm `Rdn` bằng giá trị đã validate; không nối raw `displayName`.
4. **Tra cứu:** khi cần tìm entry trước khi tạo, dùng `DirContext.search` với **filter arguments**; không dùng một chuỗi escaped cho DN ở vị trí filter.
5. **Quyền:** service account chỉ được tạo/sửa entry trong các nhánh liên quan; phân quyền nghiệp vụ xác định phòng ban nào được phép chuyển nhân viên.
6. **Rename/move:** dùng thao tác SDK phù hợp, kiểm tra new RDN và new parent riêng; không chấp nhận DN tự do từ payload.
7. **Quan sát:** ghi request/job ID và kết quả an toàn, không công bố tên DN nhạy cảm, credentials hoặc chi tiết directory.
8. **Kiểm thử:** các tên như `Lan, Nguyen`, `A+B`, `#Team`, Unicode và khoảng trắng đầu/cuối phải được giữ thành value hoặc bị từ chối đúng policy; không làm entry chuyển nhánh ngoài ý định.

### Sơ đồ kết hợp

```mermaid
flowchart LR
    A[HR payload] --> B[Schema validation]
    B --> C[Map departmentKey sang OU hằng số]
    B --> D[Giữ displayName như dữ liệu]
    C --> E[LdapName + Rdn builder]
    D --> E
    E --> F[Kiểm tra quyền thao tác LDAP]
    F --> G[Create / rename / modify entry]
    G --> H[Đối chiếu kết quả + audit an toàn]
```

### Một tiêu chí thành công rõ ràng

Với `displayName = "Lan, Nguyen"`, hệ thống phải hoặc:

- Cho phép giá trị theo schema và dựng đúng một leaf RDN chứa nguyên giá trị đó; **hoặc**
- Từ chối theo quy tắc tên đã công bố trước khi tạo entry.

Hệ thống **không được** tự hiểu phần `Nguyen` thành một DN component mới hoặc âm thầm trim/biến đổi giá trị khiến định danh khác với chủ đích.

## 24. Checklist review mã LDAP DN encoding

- [ ] Source của mọi giá trị DN/RDN đã được nhận diện chưa (HTTP, CSV, queue, database, AI tool)?
- [ ] Dữ liệu từ client có được xem là **value**, không phải raw DN hoặc RDN fragment?
- [ ] Attribute type `uid`/`cn`/`ou` và parent DN có đến từ code/allowlist không?
- [ ] Có dùng `Rdn`/`LdapName` hoặc DN builder đúng ngữ cảnh thay cho nối chuỗi không?
- [ ] Nếu dùng helper escaping, có chắc nó dành cho **DN value theo RFC 4514**, không phải filter theo RFC 4515?
- [ ] Có kiểm thử dấu phẩy, dấu cộng, backslash, dấu nháy, dấu `#` đầu, space đầu/cuối, Unicode và NUL không?
- [ ] Test round-trip có xác minh **giữ nguyên số RDN, attribute type và raw value** không?
- [ ] Search filter có sử dụng filter arguments hoặc filter escaper riêng không?
- [ ] Search base và scope có cố định hoặc được map từ lựa chọn đã phê duyệt không?
- [ ] Có xác minh quyền của principal với entry/nhánh và quyền service account tối thiểu không?
- [ ] Có quy tắc với alias/referral, timeout, số kết quả và thuộc tính trả về không?
- [ ] Rename/move/delete có kiểm tra đúng đối tượng, parent mới và tác dụng phụ không?
- [ ] Dữ liệu đã lưu được encode lại **tại điểm sử dụng** thay vì tin vào chuỗi đã escape trước đó không?
- [ ] LDIF export/import có dùng serializer đúng định dạng, không nối tùy ý từ raw data không?
- [ ] Error, log, trace và job status có tránh lộ DN nhạy cảm hoặc bind credential không?
- [ ] Các sink tiếp theo (SQL/HTML/XPath/prompt) có cơ chế riêng, không dùng lại DN-escaped string không?

## 25. Ghi nhớ

**LDAP DN encoding** là cách biểu diễn **giá trị trong Relative Distinguished Name** sao cho dữ liệu không tin cậy không bị DN parser hiểu thành dấu phân tách RDN, nhiều AVA hoặc thành phần cú pháp khác. DN theo **RFC 4514** khác với **LDAP search filter theo RFC 4515**; không thể lấy một hàm escaping dùng chung cho cả hai.

Ưu tiên **API dựng tên có cấu trúc** như `Rdn` và `LdapName`. Nếu bắt buộc dùng DN string, áp dụng helper encode dành riêng cho **RDN value** được thư viện hỗ trợ, giữ attribute type và parent DN thuộc quyền kiểm soát của ứng dụng. Kết hợp validation, allowlist nhánh, authorization, least privilege, kiểm thử Unicode/ký tự đặc biệt, quản lý lỗi và giới hạn tài nguyên.

**Bất biến quan trọng nhất:** Một giá trị người dùng được chấp nhận phải tiếp tục là **một giá trị của một RDN**, không trở thành **cấu trúc DN mới** chỉ vì chứa dấu phẩy, dấu cộng hoặc ký tự escape.
