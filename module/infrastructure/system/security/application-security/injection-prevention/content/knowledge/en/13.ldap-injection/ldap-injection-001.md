# LDAP injection là gì? Nguyên nhân, tác động và cách phòng chống

## 1. Tổng quan

**LDAP injection** là một dạng lỗ hổng injection xảy ra khi ứng dụng đưa dữ liệu không đáng tin vào **cú pháp truy vấn hoặc tên đối tượng LDAP** mà không giữ được ranh giới giữa *giá trị dữ liệu* và *biểu thức điều khiển*. Kẻ tấn công có thể khiến ứng dụng tìm sai đối tượng, thay đổi ý nghĩa bộ lọc, trả về nhiều bản ghi hơn dự kiến, hoặc thao tác trên một đối tượng thư mục không đúng mục tiêu.

LDAP là viết tắt của **Lightweight Directory Access Protocol**, giao thức thường dùng để truy cập dịch vụ thư mục như danh sách người dùng, nhóm, đơn vị tổ chức, thuộc tính tài khoản và các thực thể quản trị. Nhiều ứng dụng doanh nghiệp dùng LDAP hoặc sản phẩm hỗ trợ LDAP để tra cứu tài khoản, tìm nhóm, đồng bộ hồ sơ và tham gia quy trình đăng nhập.

Trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, chủ đề chung là **ngăn dữ liệu ngoài bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi**. Những nguyên tắc như kiểm tra kiểu dữ liệu, giữ cấu trúc do server kiểm soát, dùng API an toàn, escaping theo đúng ngữ cảnh và kiểm tra quyền xuất hiện ở SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Riêng bài **LDAP injection là gì** tập trung vào cú pháp LDAP filter, tên DN/RDN, đường đi của dữ liệu và những lỗi phổ biến trong tìm kiếm/xác thực thư mục.

Ví dụ một service nhận tên đăng nhập và muốn tìm đúng một người dùng có `uid=alice`:

~~~text
Input mong đợi:
  alice

LDAP filter dự kiến:
  (&(objectClass=person)(uid=alice))
~~~

Nếu lập trình viên ghép nguyên chuỗi từ request thành filter, người gửi có thể tác động đến cách LDAP server **phân tích filter**, đặc biệt nếu input chứa các ký tự mang ý nghĩa trong ngôn ngữ filter. Chẳng hạn ký tự `*` trong một filter được dùng như wildcard hoặc bộ lọc hiện diện tùy vị trí; vì vậy `(uid=*)` không có cùng nghĩa với việc tìm một user có giá trị uid là ký tự `*`.

**Cần phân biệt hai khẳng định:**

- Một chuỗi user-controlled làm thay đổi filter chỉ vì được nối vào text truy vấn là **lỗ hổng thiết kế**.
- Lỗ hổng đó có thực sự cho phép bỏ qua xác thực hoặc truy cập dữ liệu ngoài quyền hay không còn phụ thuộc vào **cấu trúc filter, quyền service account, cách ứng dụng xử lý kết quả và các kiểm soát độc lập**.

### Mục tiêu sau bài học

1. Hiểu LDAP, entry, attribute, DN, RDN, search base, scope và filter.
2. Giải thích vì sao nối input vào filter hoặc DN có thể tạo LDAP injection.
3. Phân biệt **escaping giá trị trong LDAP search filter** với **escaping thành phần DN**.
4. Sử dụng thư viện/API phù hợp thay cho tự ghép cú pháp LDAP.
5. Biết cách kiểm tra quyền, xử lý kết quả và thiết kế đăng nhập mà không nhầm tra cứu LDAP với xác thực danh tính.
6. Xây ma trận kiểm thử cho ký tự đặc biệt, quyền tenant, Unicode, parser và trường hợp dữ liệu đã lưu được dùng lại.

## 2. Những khái niệm LDAP tối thiểu

Một LDAP directory thường lưu dữ liệu dạng cây. Mỗi đối tượng là một **entry**, được nhận diện bằng **Distinguished Name (DN)** và có tập **attributes**.

Ví dụ một entry minh họa:

~~~ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
~~~

| Thuật ngữ | Nghĩa | Liên quan đến bảo mật |
| --- | --- | --- |
| **Entry** | Một đối tượng trong thư mục | Cần kiểm tra entry được trả về có đúng tài khoản/tài nguyên dự kiến không |
| **Attribute** | Trường dữ liệu như `uid`, `mail`, `member` | Không cho client quyết định tên attribute/query structure tùy ý |
| **DN** | Tên phân biệt đầy đủ của entry | Cú pháp riêng, **không dùng filter escaping** để tạo DN |
| **RDN** | Một thành phần của DN, ví dụ `uid=alice` | Giá trị RDN phải được escape/compose đúng quy tắc DN |
| **Search base** | DN gốc của vùng tìm kiếm | Phải do server chọn và giới hạn theo quyền |
| **Search scope** | Tìm trong base, một cấp hoặc subtree | Scope quá rộng có thể lộ nhiều entry hơn dự kiến |
| **Filter** | Biểu thức quyết định entry nào khớp | Dữ liệu không tin cậy phải ở vai trò **assertion value** |
| **Bind** | Thao tác xác lập danh tính cho LDAP connection | Không đồng nghĩa chỉ cần tìm thấy một entry là đã đăng nhập |
| **ACL** | Quyền đọc/ghi entry và attribute | Lớp hạn chế hậu quả ngay cả khi filter bị thao túng |

Một thao tác tìm kiếm LDAP thường có ít nhất ba thành phần quan trọng:

~~~text
search_base:  ou=people,dc=example,dc=org
search_scope: SUBTREE
search_filter: (&(objectClass=person)(uid=alice))
~~~

Kết quả còn phụ thuộc vào quyền của kết nối, quy tắc so khớp của directory schema, cách server xử lý alias/referral và những giới hạn tài nguyên được cấu hình.

### 2.1. LDAP filter khác SQL và khác DN

LDAP filter không phải SQL. Nó có ngữ pháp riêng, thường biểu diễn dạng tiền tố (*prefix notation*):

~~~text
(uid=alice)                                      Equality
(uid=*)                                          Presence: có thuộc tính uid
(cn=Ali*)                                        Substring: bắt đầu bằng "Ali"
(&(objectClass=person)(uid=alice))               AND
(|(uid=alice)(mail=alice@example.org))           OR
(!(accountStatus=disabled))                      NOT
~~~

Các ví dụ chỉ minh họa cú pháp; **attribute và quy tắc matching** thực tế phụ thuộc schema và LDAP server. Không phải mọi attribute đều hỗ trợ cùng các phép so sánh hoặc matching rule.

Đồng thời, một DN như `uid=alice,ou=people,dc=example,dc=org` không phải biểu thức filter. Dấu phẩy, dấu cộng, dấu bằng hoặc khoảng trắng có thể có ý nghĩa trong biểu diễn tên LDAP. **Hai ngữ cảnh này dùng hai bộ quy tắc escaping khác nhau**.

## 3. LDAP injection xảy ra ở đâu?

Nguồn dữ liệu không tin cậy có thể là:

- Form đăng nhập, tự tìm kiếm nhân viên hoặc khôi phục tài khoản.
- API lấy email, mã nhân viên, bộ phận hoặc tên nhóm từ HTTP query.
- Webhook, file CSV, hàng đợi sự kiện hoặc dữ liệu đồng bộ từ hệ thống nhân sự.
- Giá trị đã được lưu trong database rồi được tái sử dụng để tạo một LDAP query khác.
- Đầu ra từ trợ lý AI hoặc công cụ tìm kiếm nếu được đưa vào một LDAP client.

Điểm nguy hiểm nằm ở **ranh giới từ dữ liệu sang cú pháp LDAP**:

~~~mermaid
flowchart TD
    A["Input không tin cậy<br/>HTTP, file, webhook, AI"] --> B["Parse và kiểm tra kiểu"]
    B --> C{"Lắp LDAP query thế nào?"}
    C --> D["Ghép raw input vào<br/>filter hoặc DN text"]
    C --> E["Escape/bind theo context<br/>+ cấu trúc server kiểm soát"]
    D --> F["LDAP parser<br/>có thể đổi nghĩa filter/DN"]
    E --> G["LDAP parser<br/>giá trị vẫn là data"]
    F --> H["Directory search/bind/modify"]
    G --> H
    I["ACL, search base, scope,<br/>least privilege"] -. "giảm phạm vi" .-> H
~~~

Ví dụ thao tác nguy hiểm trong Python:

~~~python
# Ví dụ ANTI-PATTERN, không dùng cho input từ bên ngoài.
username = request_data["username"]

search_filter = "(&(objectClass=person)(uid=" + username + "))"
connection.search(
    search_base="ou=people,dc=example,dc=org",
    search_filter=search_filter,
)
~~~

Chuỗi `username` được đặt thẳng vào **LDAP filter grammar**. Nếu người dùng gửi một giá trị có ký tự đặc biệt, ứng dụng có thể tìm sai kiểu đối tượng hoặc tạo expression không còn tương ứng với tra cứu bằng chuỗi literal.

Một số kết quả có thể xảy ra:

1. Query bị lỗi cú pháp, có thể gây từ chối dịch vụ ở mức nghiệp vụ hoặc làm lộ thông tin qua thông báo lỗi.
2. Bộ lọc có thể trả **nhiều entry** hơn dự kiến.
3. Nếu ứng dụng “lấy bản ghi đầu tiên” rồi xem là tài khoản đã xác thực, kết quả sai có thể dẫn đến **nhầm danh tính**.
4. Nếu query dùng cho nhóm/quyền, ứng dụng có thể gắn sai membership hoặc quyết định sai quyền truy cập.
5. Nếu thao tác cập nhật dùng DN do người dùng kiểm soát, có thể tác động **nhầm entry**.

Không phải mọi đầu vào đặc biệt đều tạo được một filter hợp lệ. Hãy đánh giá **đường dữ liệu và parser thực tế**, không suy diễn mức tác động chỉ từ một ký tự.

## 4. Vì sao ký tự đặc biệt trong filter quan trọng?

Cú pháp LDAP search filter được mô tả trong **RFC 4515**. Khi một chuỗi được dùng làm **giá trị để so sánh** trong filter, một số ký tự có vai trò cú pháp và phải được escape.

| Ký tự gốc trong giá trị | Dạng escape ở LDAP filter | Giải thích |
| --- | --- | --- |
| `*` | `\2a` | Không cho dấu sao bị hiểu như wildcard/presence |
| `(` | `\28` | Không cho dấu mở ngoặc bị hiểu như cấu trúc filter |
| `)` | `\29` | Không cho dấu đóng ngoặc kết thúc cấu trúc filter |
| `\` | `\5c` | Không cho backslash kích hoạt escape sequence ngoài ý muốn |
| NUL (byte `0x00`) | `\00` | Mã hóa ký tự NUL theo cú pháp assertion value |

Các chuỗi `\2a`, `\28`, `\29`, `\5c` và `\00` là **escape sequence của LDAP filter**, không phải HTML entity, URL encoding hoặc escape của SQL.

Ví dụ tìm người dùng có ký tự `*` trong giá trị uid:

~~~text
Input cần được xem là giá trị literal:
  team*

Không an toàn nếu nối trực tiếp:
  (uid=team*)

Sau khi escape filter value:
  (uid=team\2a)
~~~

- `(uid=team*)` là filter substring theo cú pháp LDAP.
- `(uid=team\2a)` biểu diễn **ký tự dấu sao literal** trong assertion value, không phải wildcard.

**Lưu ý về biểu diễn:** RFC 4515 sử dụng escape theo octet/UTF-8 khi cần. Với Unicode, không nên phát minh cách escape ký tự bằng regex hoặc thao tác từng ký tự theo giả định ASCII. Dùng thư viện LDAP có hỗ trợ chuỗi Unicode và filter escaping đúng phiên bản.

### 4.1. Vì sao “chặn dấu sao” chưa đủ?

Một denylist chỉ cấm `*` không giải quyết các ký tự đặc biệt khác và không xử lý lỗi **DN construction**, **search scope** hoặc **authorization**. Nó còn có thể chặn nhầm dữ liệu hợp lệ nếu một thuộc tính cho phép ký tự đó.

Cách đúng là:

- Kiểm tra **hợp đồng nghiệp vụ**: field username cho phép ký tự nào, độ dài bao nhiêu, có bắt buộc thuộc tính duy nhất không?
- Encode/escape giá trị **đúng ngữ cảnh LDAP filter** khi tạo query.
- Không dùng raw input để quyết định toàn bộ biểu thức filter.
- Giới hạn search base, scope, thuộc tính được trả về và quyền của LDAP service account.

### 4.2. Không được tự decode sau khi đã escape

Giả sử lớp API URL-decode, lớp ứng dụng kiểm tra input, sau đó một helper lại decode hoặc Unicode-normalize khác đi **sau bước escaping**. Giá trị ở LDAP sink có thể khác giá trị được kiểm tra.

Hãy xác định pipeline rõ ràng: **parse transport → validate/normalize theo hợp đồng → tạo LDAP filter value đúng context → gọi LDAP API**. Sau khi escape, không coi chuỗi đã escape là “raw user value” để tiếp tục biến đổi rồi nối vào filter khác.

## 5. Phân biệt LDAP filter escaping và DN escaping

Đây là một trong những điểm dễ gây lỗi nhất. Có hai vấn đề riêng:

1. **LDAP search filter:** diễn giải biểu thức như `(&(objectClass=person)(uid=...))`. Giá trị trong filter phải dùng escaping theo **RFC 4515**.
2. **DN/RDN:** diễn giải tên đối tượng như `cn=Alice,ou=people,dc=example,dc=org`. Giá trị RDN phải dùng escaping/quoting theo **RFC 4514** hoặc API tạo DN của thư viện.

Ví dụ tên hiển thị có dấu phẩy:

~~~text
Giá trị cần lưu làm RDN:
  Smith, Alice

RDN được tạo theo quy tắc DN:
  cn=Smith\, Alice

DN:
  cn=Smith\, Alice,ou=people,dc=example,dc=org
~~~

Dấu phẩy ở `Smith\, Alice` là **phần giá trị cn**, không phải dấu phân cách giữa hai RDN. Nếu ứng dụng ghép chuỗi `"cn=" + user_input + ",ou=people,..."` mà không dùng DN-aware API, tên có dấu phẩy hoặc một số ký tự đặc biệt khác có thể làm thay đổi cách phân tích tên.

Bộ quy tắc DN có các trường hợp như dấu phẩy, dấu cộng, dấu nháy, backslash, dấu `<`, `>`, dấu chấm phẩy, dấu bằng trong các ngữ cảnh, và cách biểu diễn khoảng trắng hoặc dấu `#` ở vị trí đặc biệt. Không nên lấy **hàm escape filter** áp dụng cho DN rồi giả định an toàn.

| Nếu dữ liệu sẽ đi vào... | Nên dùng | Không nên dùng |
| --- | --- | --- |
| `(uid=VALUE)` | LDAP **filter assertion-value escaping** hoặc API filter parameter | Raw interpolation, URL encoding, HTML escaping |
| `cn=VALUE,ou=...` | **DN/RDN escaping** hoặc DN builder | Filter escaping thay cho DN escaping |
| Tên attribute | Fixed attribute name hoặc allowlist | Input tự do rồi escape như một value |
| Search base | DN cố định/có kiểm soát; DN builder đúng context | Raw `baseDn` từ request |
| Scope search | Enum do server quyết định | Cho client chọn unrestricted subtree/global search |
| Group membership | DN đã xác minh và membership check của server | Tin vào chuỗi `memberOf` do client gửi |

**Không tồn tại một hàm `escapeLDAP()` chung cho mọi ngữ cảnh.** Tên hàm và hợp đồng của thư viện rất quan trọng.

## 6. Ví dụ phòng vệ bằng Python ldap3

Thư viện `ldap3` cung cấp `escape_filter_chars` cho giá trị được đưa vào search filter. Dưới đây là một ví dụ **truy vấn tài khoản**, không phải một hàm đăng nhập hoàn chỉnh.

~~~python
from ldap3 import SUBTREE
from ldap3.utils.conv import escape_filter_chars

PEOPLE_BASE = "ou=people,dc=example,dc=org"

def find_user_by_uid(connection, raw_uid: object):
    # Contract của ứng dụng: chỉ nhận một chuỗi uid đơn.
    if type(raw_uid) is not str:
        raise ValueError("uid must be a string")
    if not 1 <= len(raw_uid) <= 64:
        raise ValueError("uid length out of range")
    if "\x00" in raw_uid:
        raise ValueError("NUL not allowed")

    escaped_uid = escape_filter_chars(raw_uid)

    # Chỉ phần assertion value động; cấu trúc filter là literal.
    search_filter = (
        "(&(objectClass=inetOrgPerson)(uid="
        + escaped_uid
        + "))"
    )

    connection.search(
        search_base=PEOPLE_BASE,
        search_filter=search_filter,
        search_scope=SUBTREE,
        attributes=["uid", "mail"],
        size_limit=2,
    )

    # Tùy nhu cầu, xử lý tình trạng lỗi từ kết nối và search result.
    entries = list(connection.entries)
    if len(entries) == 0:
        return None
    if len(entries) != 1:
        raise ValueError("Ambiguous uid")
    return entries[0]
~~~

Điểm phòng vệ trong code:

- `raw_uid` được kiểm tra kiểu và giới hạn độ dài; ví dụ không cho NUL.
- `escape_filter_chars` giữ ký tự đặc biệt là **giá trị** thay vì filter syntax.
- `objectClass`, `uid`, cấu trúc `AND`, search base và scope không đến từ client.
- Chỉ yêu cầu một số attribute cần thiết.
- Không xem kết quả 2 entry hoặc nhiều hơn là tương đương một người dùng duy nhất.
- Giới hạn số entry trả về giúp kiểm soát cardinality, nhưng vẫn cần time limit, paging và ACL theo môi trường thực tế.

**Giới hạn:** `size_limit=2` trong ví dụ là yêu cầu gửi cho LDAP server, không thay một kiểm soát tải toàn hệ thống. Không nên dựa vào một giới hạn do server thực hiện để suy luận rằng tất cả kết quả tìm kiếm đều được trả đầy đủ. Trạng thái từ server như `sizeLimitExceeded`, timeout, referral hoặc lỗi kết nối phải được xử lý **phân biệt với “không tìm thấy”**. Với search chỉ cần một entry duy nhất, cần cơ chế nhận diện và kiểm tra kết quả/metadata thích hợp thay vì âm thầm chấp nhận bản ghi đầu tiên.

### 6.1. Tại sao không chỉ dùng regex chữ và số?

Một schema có thể có `uid` chỉ chấp nhận chữ cái, số, gạch nối; trong trường hợp đó, allowlist có thể hữu ích như **input policy**. Tuy nhiên:

- Nó không có nghĩa giá trị đã được “escape cho LDAP”.
- Những hệ thống khác có thể hỗ trợ ký tự Unicode hoặc định danh khác.
- Một field như `displayName` hoặc `mail` cần tập giá trị rộng hơn.
- Khi code được tái sử dụng với field khác, nếu nối filter mà không escape, lỗi vẫn xuất hiện.

**Validation và context-specific escaping là hai lớp bổ sung**, không thay thế nhau.

## 7. Ví dụ an toàn với Java JNDI: filter arguments

JNDI có một biến thể `DirContext.search` cho phép truyền **filter expression có placeholder** và **mảng giá trị**. Với LDAP provider hỗ trợ đúng hợp đồng, API này thực hiện xử lý/escaping cần thiết cho filter arguments thay vì tự nối chuỗi raw input.

~~~java
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public final class UserLookup {
    public static SearchResult findOne(
            DirContext context, String uid) throws NamingException {

        if (uid == null || uid.isEmpty() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[]{"uid", "mail"});
        controls.setCountLimit(2);
        controls.setTimeLimit(3000);

        // Cấu trúc filter cố định, {0} đại diện cho assertion value.
        String filter = "(&(objectClass=inetOrgPerson)(uid={0}))";

        NamingEnumeration<SearchResult> results =
            context.search(
                "ou=people,dc=example,dc=org",
                filter,
                new Object[]{uid},
                controls
            );

        try {
            if (!results.hasMore()) {
                return null;
            }
            SearchResult first = results.next();
            if (results.hasMore()) {
                throw new IllegalStateException("Ambiguous uid");
            }
            return first;
        } finally {
            results.close();
        }
    }
}
~~~

Hàm trên chỉ minh họa **lookup**. Khi triển khai thực tế phải xử lý lỗi size limit/time limit, referral, unique-identity mapping và resource cleanup của connection; không coi một kết quả từ `SearchResult` là bằng chứng người gửi đã xác thực.

### 7.1. Đúng API quan trọng hơn tên “prepared”

Một số SDK có API filter builder, parameter binding hoặc object search criteria; một số khác chỉ nhận filter string. Cần đọc docs theo phiên bản:

1. Placeholder dùng cho **value** hay thay cả expression?
2. API có escape ký tự đặc biệt theo **RFC 4515** không?
3. Nó nhận `String`, `byte[]` hay một kiểu attribute object?
4. Search base và DN có dùng parser riêng không?
5. Có đường code nào vẫn ghép raw filter ở helper hoặc thư viện khác không?

Đừng suy ra rằng SQL prepared statement có thể dùng trực tiếp cho LDAP. **Filter grammar, DN grammar và API thực thi khác nhau**.

## 8. Xây DN/RDN bằng API thay vì nối text

Khi cần tạo DN cho một entry mới, nên sử dụng **DN-aware API**. Ví dụ với Java JNDI, có thể escape giá trị RDN:

~~~java
import javax.naming.ldap.Rdn;

// Chỉ minh họa xây tên entry dưới một base DN cố định.
String userProvidedCn = "Smith, Alice";
String escapedCn = Rdn.escapeValue(userProvidedCn);

String dn = "cn=" + escapedCn
          + ",ou=people,dc=example,dc=org";
~~~

`Rdn.escapeValue` xử lý giá trị theo ngữ cảnh RDN, không phải filter. Với các thao tác phức tạp hơn, dùng `LdapName`/`Rdn` để parse/compose tên và tránh lỗi thứ tự thành phần hoặc những thành phần được escape hai lần.

Khi **modify/delete/rename**, ứng dụng còn phải:

- Xác định entry đích qua ID/DN đã được server kiểm chứng và đúng base/tenant.
- Kiểm tra quyền thao tác theo user, nhóm và tenant, không chỉ dựa vào việc DN có đúng cú pháp.
- Không cho client tự quyết định thuộc tính nhạy cảm, object class hoặc vùng thư mục.
- Kiểm tra conflict và invariant khi đổi RDN, chuyển OU hoặc sửa membership.
- Dùng connection với quyền ghi tối thiểu thay vì service account toàn quyền.

**Escaping ngăn input phá cú pháp tên; authorization ngăn thao tác trên đối tượng ngoài quyền.** Cả hai đều cần.

## 9. LDAP injection trong luồng xác thực

LDAP thường được dùng như một thành phần trong đăng nhập, nhưng cần phân biệt:

- **User lookup:** tìm entry hoặc DN ứng với định danh người dùng.
- **Authentication/bind:** LDAP server xác minh credential theo cơ chế được cấu hình.
- **Authorization:** ứng dụng quyết định tài khoản đó được phép làm gì, dựa trên nhóm/role/tenant được kiểm chứng.

Một **lỗi thiết kế nghiêm trọng** là tìm thấy bất kỳ entry nào khớp rồi xem đó là đăng nhập thành công, hoặc đưa user ID/password vào một filter rồi coi việc filter trả về record là xác minh mật khẩu.

### 9.1. Luồng khuyến nghị ở mức khái niệm

~~~mermaid
flowchart TD
    A["Nhận username + password"] --> B["Kiểm tra kiểu, giới hạn<br/>và password không rỗng"]
    B --> C["Service connection ít quyền<br/>lookup bằng filter escaped/bound"]
    C --> D{"Có đúng một identity?"}
    D -->|Không| E["Từ chối theo chính sách<br/>không lộ tài khoản tồn tại"]
    D -->|Có| F["Lấy DN chính xác đã tìm được"]
    F --> G["Thực hiện LDAP bind/xác thực<br/>qua TLS với credential"]
    G --> H{"Bind thành công?"}
    H -->|Không| E
    H -->|Có| I["Map sang internal user ID<br/>và kiểm tra trạng thái/quyền"]
    I --> J["Tạo session theo chính sách"]
~~~

Đây là sơ đồ nguyên tắc, không phải quy trình dùng chung cho mọi directory. Một số sản phẩm hỗ trợ SASL, Kerberos, OIDC hoặc các kiến trúc identity federation; nên dùng cơ chế xác thực được tổ chức phê duyệt và thư viện phù hợp.

### 9.2. Những lỗi cần tránh

1. **Dựng DN trực tiếp từ username** mà không dùng DN escaping và xác minh phạm vi.
2. **Ghép username/password vào LDAP search filter** như thể filter là nơi kiểm chứng password.
3. **Chấp nhận anonymous bind hoặc empty password** như bằng chứng đăng nhập. Tùy cấu hình server, thao tác bind với credential rỗng có thể mang ngữ nghĩa khác xác thực tài khoản; hãy từ chối mật khẩu rỗng theo contract và kiểm tra kết quả bind thật.
4. **Chọn entry đầu tiên** nếu nhiều kết quả, thay vì kiểm tra định danh duy nhất.
5. **Cho phép fallback** từ bind thất bại sang một search rộng hoặc quyền cũ.
6. **Để client tự khai group/role**, thay vì xác minh membership qua directory và chính sách ứng dụng.
7. **Gửi credential qua kết nối không được bảo vệ** hoặc ghi password/secret vào log.
8. **Không giới hạn tốc độ**, khiến dịch vụ bị lạm dụng brute force, enumeration hoặc quá tải.

### 9.3. Cách xử lý lỗi tránh enumeration

Lỗi “người dùng không tồn tại” và “sai mật khẩu” có thể vô tình cung cấp tín hiệu enumeration qua response hoặc thời gian xử lý. Ứng dụng nên có thông điệp lỗi phù hợp, rate limiting, monitoring và chính sách phản hồi được thiết kế. Tuy nhiên, không nên che giấu những lỗi hạ tầng như timeout như thể đó là một lần đăng nhập thất bại vĩnh viễn; ở log nội bộ phải giữ mã lỗi/trace đủ cho vận hành nhưng **không lộ dữ liệu nhạy cảm** ra client.

## 10. LDAP injection trong tra cứu nhóm và cấp quyền

Một ứng dụng có thể truy vấn group membership để quyết định quyền vào màn hình quản trị. Rủi ro tăng lên khi input từ request được phép thay đổi:

- Tên nhóm/OU tìm kiếm.
- Điều kiện `member` hoặc `memberOf`.
- Scope `SUBTREE` hoặc search base.
- Attribute cần truy xuất.
- Logic chuyển membership thành quyền trong ứng dụng.

Ví dụ mô hình tìm kiếm nhóm:

~~~text
Mục tiêu hợp lệ:
  Xác định group mà user DN đã xác thực là thành viên.

Filter minh họa:
  (&(objectClass=groupOfNames)(member=USER_DN_VALUE))
~~~

`USER_DN_VALUE` phải được đưa vào **filter như một assertion value** bằng escaping phù hợp, dù bản thân nó là một DN đã được tạo đúng. Nếu xây filter bằng cách ghép trực tiếp một DN chứa dấu ngoặc, backslash hoặc dấu sao, việc DN đã “escape theo DN” không có nghĩa nó đã escape đúng **LDAP filter**.

Một luồng phân quyền an toàn cần:

1. Xác thực người dùng; lấy **định danh/DN từ nguồn đã xác minh**.
2. Tra cứu membership theo schema thực tế của directory và API query an toàn.
3. Đọc đúng thuộc tính hoặc cơ chế nested group mà directory hỗ trợ; không mặc định `memberOf` luôn có sẵn hoặc phản ánh mọi nested membership.
4. Map group được phép sang **role nội bộ** bằng cấu hình do server quyết định.
5. Đảm bảo account/tenant được phép sử dụng group đó.
6. Dùng authorization ở endpoint/service, không chỉ ẩn UI.

**Một filter được escaped đúng vẫn có thể sai quyền** nếu ứng dụng đồng nhất hai user có tên gần giống, lấy nhầm group hoặc trao role theo một tên group do client cung cấp.

## 11. Multi-tenant, search base và scope

Khi nhiều tổ chức cùng sử dụng một directory, search base và ACL trở thành biện pháp quan trọng chống **lộ dữ liệu ngang tenant**.

Ví dụ:

~~~text
Tenant A:
  ou=people,ou=tenant-a,dc=example,dc=org

Tenant B:
  ou=people,ou=tenant-b,dc=example,dc=org
~~~

Nếu client có thể tự gửi một `base_dn` rộng hơn như `dc=example,dc=org`, kết quả tìm kiếm có thể mở ra ngoài tenant, **ngay cả khi filter assertion value đã escape chính xác**.

Hướng thiết kế:

- Backend ánh xạ **tenant đã xác thực** sang search base cố định hoặc một cấu hình được kiểm soát.
- Search scope được giới hạn theo nhu cầu: `BASE`, `LEVEL`/one-level hoặc `SUBTREE` tương ứng SDK.
- Service account chỉ có quyền đọc các subtree/attributes cần thiết; dùng connection/role riêng cho thao tác ghi.
- Xác định cách xử lý referrals, alias dereferencing và kết quả từ server khác; tránh tự động mở rộng vùng tin cậy ngoài dự kiến.
- Giới hạn thời gian, kích thước kết quả, số lượng query, phân trang và rate limit.
- Kiểm tra authorization trên internal user ID/resource; không xem search base là bằng chứng duy nhất về quyền nghiệp vụ.

### 11.1. Escaping không giải quyết IDOR

Ví dụ người dùng nhập một mã nhân viên hợp lệ và được escape đúng. Nếu backend tra cứu và trả hồ sơ **của bất kỳ ai có mã đó**, đây có thể là lỗi **Broken Object Level Authorization (BOLA/IDOR)** chứ không phải LDAP filter injection. Cách sửa là **kiểm tra quyền của actor đối với entry/thuộc tính**, không phải thêm ký tự vào denylist.

### 11.2. Quyền LDAP service account ảnh hưởng tới mức tác động

Nếu ứng dụng tìm kiếm bằng tài khoản có quyền đọc toàn bộ directory, một lỗi query có thể làm lộ nhiều dữ liệu hơn. Nếu service account chỉ đọc vùng và thuộc tính cần thiết, phạm vi hậu quả bị hạn chế. Với thao tác ghi, quyền hạn chế càng quan trọng để tránh lạm dụng modify, move, delete hoặc update group membership.

## 12. Canonicalization và các khác biệt parser

Một dữ liệu LDAP có thể đi qua nhiều lớp: URL decode, JSON parse, Unicode normalization, application validation, filter escaping, directory schema matching và kiểm soát quyền. Mỗi lớp có thể định nghĩa tính “tương đương” khác nhau.

Những câu hỏi cần xem xét:

- Input đến từ URL query đã được framework decode chưa? Có helper nào **decode lại** không?
- Chuỗi Unicode được lưu/so sánh theo quy tắc nào? Có case folding hoặc normalization ở tầng ứng dụng không?
- Attribute `uid`, `cn`, `mail` có matching rule nào theo schema?
- Nếu username case-insensitive theo directory, điều đó có được ứng dụng xác minh đúng và xử lý account collision không?
- Có null byte, invalid encoding hoặc ký tự điều khiển nào bị từ chối theo input contract không?
- Giá trị đã escape có bị một lớp khác coi như raw text rồi ghép sang **ngữ cảnh DN** không?

Đừng dùng `lower()`, NFKC hoặc “bỏ ký tự đặc biệt” trên mọi trường rồi mặc định đó là cùng một identity. Việc đồng nhất tên đăng nhập, email, display name và DN phải theo quy tắc thực tế của directory và chính sách tài khoản.

**Pipeline nên thống nhất:**

~~~text
Transport decoding
    -> Parse thành đúng kiểu dữ liệu
    -> Validate theo field contract
    -> Normalize có chủ đích nếu cần
    -> Chọn search base/scope/filter structure trên server
    -> Escape/bind đúng LDAP filter/DN context
    -> Thực thi LDAP operation
    -> Kiểm tra số entry, danh tính và authorization
~~~

Trong pipeline này, không được tái sử dụng một chuỗi đã escape cho LDAP filter như một chuỗi “đã an toàn cho mọi sink”. Khi đưa cùng giá trị sang SQL, HTML, shell, template hoặc AI tool, phải áp dụng biện pháp của **sink mới**.

## 13. Phòng thủ theo chiều sâu

Không có một lớp duy nhất đảm bảo mọi lỗi LDAP injection và rủi ro liên quan biến mất.

| Lớp | Biện pháp | Ngăn hoặc giới hạn điều gì? |
| --- | --- | --- |
| **Input contract** | Kiểu dữ liệu, độ dài, field hợp lệ | Object/array bất ngờ, quá tải, sai định dạng |
| **Filter construction** | API filter binding/escaping RFC 4515 | Giá trị trở thành filter operator/cấu trúc |
| **DN construction** | DN/RDN parser/builder RFC 4514 | Giá trị thay đổi cấu trúc DN |
| **Server-controlled query** | Fixed base/scope/attributes và allowlist | Client chọn vùng tìm kiếm/thuộc tính nhạy cảm |
| **Directory ACL** | Least privilege cho bind/service account | Giới hạn dữ liệu đọc/ghi khi query lỗi |
| **Authentication** | Bind/identity provider chuẩn, xử lý empty password | Nhầm query result với xác thực |
| **Authorization** | Kiểm tra role, tenant, membership và resource | BOLA/IDOR, nhầm group/role |
| **Transport security** | LDAP qua TLS và kiểm tra chứng chỉ | Lộ credential/directory data trên đường truyền |
| **Resource control** | Size/time limit, rate limiting | Enumeration/DoS và truy vấn quá rộng |
| **Observability** | Log metadata, audit, error classification | Điều tra lỗi mà không lộ secret/PII |

### 13.1. TLS không thay thế escaping

Dùng LDAPS hoặc StartTLS với kiểm tra chứng chỉ giúp bảo vệ đường truyền và giảm rủi ro nghe lén/giả mạo kết nối. Nó **không** ngăn một filter bị ghép sai ở tầng ứng dụng. Ngược lại, escaping đúng không bảo vệ password gửi qua kết nối không an toàn.

### 13.2. Không tự động cho phép mọi referral

LDAP referrals có thể chỉ client tới server khác. Tùy SDK, referral handling được cấu hình khác nhau. Cần định nghĩa các endpoint được tin cậy, credential forwarding, yêu cầu TLS và chính sách cho phép đi qua vùng directory khác. Điều này liên quan đến **trust boundary** và bảo vệ bí mật, không đơn thuần là filter injection.

### 13.3. Log và thông báo lỗi

Không ghi raw password, bind credential hoặc toàn bộ thông tin thư mục vào log ứng dụng. Có thể ghi metadata như trace ID, thao tác lookup, kết quả theo loại, thời gian và mã lỗi LDAP sau khi loại bí mật. Nếu dashboard hiển thị một giá trị từ LDAP, **HTML output encoding** hoặc safe DOM API vẫn cần thiết để chống stored XSS.

## 14. Ma trận kiểm thử LDAP injection

Kiểm thử cần xác nhận **kết quả cuối cùng và quyền**, không chỉ “filter parse thành công”.

| Trường hợp | Input hoặc điều kiện | Kỳ vọng |
| --- | --- | --- |
| Tài khoản thông thường | `alice` | Trả đúng entry của `alice` |
| Dấu sao literal | `team*` | Không biến thành wildcard tìm nhiều user |
| Dấu ngoặc | Giá trị có `(` hoặc `)` | Không thay cấu trúc filter |
| Backslash | Giá trị chứa `\` | Không kích hoạt escape không dự kiến |
| NUL/control | Chuỗi chứa ký tự điều khiển | Xử lý theo contract, không cắt chuỗi hay đổi semantics |
| Unicode | Tên/thuộc tính quốc tế hóa | Encoding/normalization theo schema và thư viện |
| Cú pháp giống LDAP filter | Dữ liệu dạng `(uid=*)` | Được coi là literal hoặc từ chối theo contract |
| DN có dấu phẩy | `Smith, Alice` | Tạo đúng RDN, không tạo thêm DN component |
| DN có khoảng trắng đầu/cuối | Tên hợp lệ theo chính sách | RDN escaping/validation nhất quán |
| Không tìm thấy | Username không tồn tại | Không coi là xác thực thành công |
| Nhiều kết quả | Filter trả hơn một entry | Từ chối mơ hồ, không lấy entry đầu tiên |
| Password rỗng | `""` hoặc null | Không chấp nhận anonymous/unauthenticated bind là đăng nhập |
| Tenant khác | Cùng uid/mail giữa hai subtree | Không trả hoặc gắn sai entry ngoài tenant |
| Scope/basedn ngoài phạm vi | Input cố chọn global base | Bị server policy từ chối/không cho điều khiển |
| Group lookup | DN chứa ký tự filter đặc biệt | Group membership xác minh đúng, không tự cấp role |
| Directory error | Timeout, referral, size limit | Fail closed theo thao tác nhạy cảm, không nhầm “không tồn tại” |
| Cường độ tìm kiếm | Query lặp, filter rộng | Rate/time/size limits hoạt động |
| Dữ liệu lưu rồi dùng lại | Email/uid từ DB hoặc webhook | Vẫn escape/bind tại LDAP sink mới |
| Output HTML | Display name từ LDAP | Render như text hoặc encode theo context |

### 14.1. Test giữ nguyên filter structure

Để kiểm tra thư viện filter escaping ở đơn vị nhỏ, dùng dữ liệu giả có ký tự đặc biệt:

~~~python
from ldap3.utils.conv import escape_filter_chars

assert escape_filter_chars("*") == r"\2a"
assert escape_filter_chars("(") == r"\28"
assert escape_filter_chars(")") == r"\29"
assert escape_filter_chars("\\") == r"\5c"

def make_uid_filter(uid: str) -> str:
    return "(&(objectClass=inetOrgPerson)(uid=" + escape_filter_chars(uid) + "))"

assert make_uid_filter("alice") == "(&(objectClass=inetOrgPerson)(uid=alice))"
assert make_uid_filter("*") == r"(&(objectClass=inetOrgPerson)(uid=\2a))"
~~~

Đây là test **hành vi escaping với một thư viện/phiên bản cụ thể**, không phải proof rằng toàn bộ ứng dụng không thể LDAP injection. Để tránh phụ thuộc vào định dạng hex uppercase/lowercase nếu thư viện thay đổi cách biểu diễn tương đương, trong test production nên kiểm tra theo hợp đồng parser và hành vi tra cứu thực tế, không chỉ snapshot một chuỗi.

### 14.2. Test tích hợp với directory sandbox

Một bộ test tích hợp nên:

1. Khởi tạo LDAP directory **cô lập** với hai subtree tenant và các entry giả.
2. Tạo một tài khoản có ký tự đặc biệt trong thuộc tính được phép, nếu schema hỗ trợ.
3. Tra cứu bằng connection/service role tương ứng production.
4. So sánh **DN/ID chính xác** và số entry trả về.
5. Test bind thất bại/thành công theo cơ chế authentication được chọn; từ chối mật khẩu rỗng.
6. Test group membership và trường hợp cùng uid/mail ở tenant khác.
7. Xác minh search base, scope, size limit, time limit và referral policy.
8. Xác nhận không lộ password/secret vào response/log.

Không cần truy vấn directory doanh nghiệp thật hoặc dùng payload phá hoại để học nguyên tắc. Môi trường test phải được cấu hình không thể ghi nhầm vào thư mục production.

## 15. Những lỗi thiết kế dễ nhầm với LDAP injection

### 15.1. Tìm thấy một entry không chứng minh đã xác thực

Một endpoint tìm user có thể trả một entry đúng. Điều đó chỉ chứng minh **entry tồn tại và service account được phép đọc nó**. Nếu ứng dụng tự đánh dấu session là đã đăng nhập, đây là lỗi authentication logic. Injection có thể làm nó nghiêm trọng hơn nhưng không phải nguyên nhân duy nhất.

### 15.2. Filter đã escape vẫn có thể thiếu authorization

Một request tìm mã nhân viên khác có thể hoàn toàn đúng cú pháp và không phải injection. Nhưng nếu actor không có quyền xem hồ sơ đó, việc trả dữ liệu vẫn là lỗi authorization. Kiểm tra quyền theo actor/resource và chỉ trả các attribute cần thiết.

### 15.3. Raw DN được parse hợp lệ nhưng vẫn ngoài quyền

Một DN có thể hợp lệ về cú pháp và nằm ngoài subtree người gọi được phép thao tác. DN escaping chỉ bảo đảm **cách đặt tên**, không bảo đảm quyền truy cập.

### 15.4. Case-insensitive matching và account collision

LDAP matching rules có thể không phân biệt hoa/thường với một số attribute. Nếu ứng dụng lại dùng thuật toán canonicalization khác để map `uid` sang user ID nội bộ, có thể liên kết sai tài khoản. Cần dùng định danh ổn định, ràng buộc issuer/directory và quy tắc unique mapping.

### 15.5. Dữ liệu từ LDAP không tự an toàn để hiển thị

`cn`, `displayName` hoặc thuộc tính mô tả có thể chứa ký tự HTML hoặc văn bản mạo danh hướng dẫn AI. Khi hiển thị trên web cần output encoding; khi đưa vào agent cần kiểm soát nguồn, tool ACL và quyền hành động. Không coi “đã ở directory” là đủ đáng tin cho mọi sink.

## 16. Case study: tìm nhân viên qua LDAP

Giả sử một cổng nội bộ có endpoint:

~~~text
GET /api/people?uid=<user_input>
~~~

Hệ thống kết nối directory bằng service account để tìm hồ sơ rồi trả tên, email và nhóm công việc.

### 16.1. Thiết kế ban đầu

~~~python
# Anti-pattern: user input đi thẳng vào LDAP filter.
uid = request.args["uid"]

filter_text = "(uid=" + uid + ")"
ldap_connection.search(
    search_base="dc=example,dc=org",
    search_filter=filter_text,
)
return ldap_connection.entries[0]
~~~

Các lỗi có thể có:

- Input có thể thay đổi filter grammar.
- Search base rộng hơn nhu cầu.
- Không kiểm tra số lượng kết quả hoặc trạng thái LDAP.
- Không áp dụng tenant/actor ACL.
- Trả nguyên entry có thể vô tình lộ attribute không được phép.
- Không kiểm tra kết quả trả về có đúng user yêu cầu theo identity policy.

### 16.2. Thiết kế cải tiến

~~~python
from ldap3 import SUBTREE
from ldap3.utils.conv import escape_filter_chars

ALLOWED_RETURN_ATTRIBUTES = ["uid", "cn", "mail"]

def search_visible_person(connection, authenticated_actor, uid):
    if type(uid) is not str or not 1 <= len(uid) <= 64:
        raise ValueError("Invalid uid")

    # Server lấy base theo tenant đã xác minh, không tin base từ request.
    base = directory_base_for_actor(authenticated_actor)
    filter_text = (
        "(&(objectClass=inetOrgPerson)(uid="
        + escape_filter_chars(uid)
        + "))"
    )

    connection.search(
        search_base=base,
        search_filter=filter_text,
        search_scope=SUBTREE,
        attributes=ALLOWED_RETURN_ATTRIBUTES,
        size_limit=2,
    )

    # Pseudocode kiểm tra trạng thái LDAP và kết quả:
    ensure_search_succeeded_without_truncation(connection)
    entries = list(connection.entries)
    if len(entries) != 1:
        return None  # Hoặc lỗi ambiguous theo API contract.

    entry = entries[0]
    authorize_view_directory_entry(authenticated_actor, entry)
    return serialize_allowed_fields(entry, ALLOWED_RETURN_ATTRIBUTES)
~~~

Ba helper cuối là **điểm tích hợp nghiệp vụ cần tự triển khai**, không phải API có sẵn của `ldap3`. Họ nhắc rằng escaping chỉ giải quyết **filter value**, còn error handling, authorization và response schema phải được thiết kế thêm.

Khi trả response JSON, API cần serialize kiểu dữ liệu an toàn; khi frontend hiển thị `cn`, dùng `textContent` hoặc autoescaping phù hợp, không tự nối `innerHTML` từ thuộc tính LDAP.

### 16.3. Kết quả cần chứng minh bằng test

- Tra cứu `alice` trả đúng ID của Alice trong tenant của actor.
- Giá trị có `*` không biến thành presence/substring search ngoài ý định.
- Actor tenant A không xem được entry của tenant B dù biết uid.
- Không trả bản ghi đầu tiên nếu nhiều entry cùng khớp.
- Timeout/size-limit lỗi không được xem là một lookup thành công.
- Response chỉ gồm các trường được công bố, không có password hash, secret hoặc cấu trúc directory không cần thiết.

## 17. Checklist review LDAP injection

1. **Nguồn không tin cậy:** username, email, tên nhóm, DN, file import, webhook hoặc kết quả AI đến từ đâu?
2. **Ngữ cảnh chính xác:** chuỗi được dùng làm filter assertion value, DN/RDN, attribute name, search base hay một LDAP control?
3. **Filter escaping:** dùng RFC 4515 hoặc API filter parameter, không nối raw input?
4. **DN escaping:** dùng RFC 4514/DN builder riêng; có tránh áp nhầm filter escaping?
5. **Cấu trúc server-controlled:** attribute, operator, filter tree, base, scope và returning attributes có allowlist không?
6. **Validation:** type, độ dài, NUL/điều khiển, Unicode, null, empty và duplicate input có contract rõ?
7. **Canonicalization:** decode/normalize diễn ra trước khi escape, có nhất quán giữa các tầng không?
8. **LDAP server semantics:** schema/matching rules, alias/referral, search result limit và lỗi đã được hiểu đúng chưa?
9. **Authentication:** không xem search hit là đăng nhập; không chấp nhận anonymous/empty-password bind?
10. **Authorization:** identity mapping, tenant, role/group membership và ACL được kiểm tra độc lập chưa?
11. **Transport:** TLS, chứng chỉ, credential forwarding và endpoint referrals có chính sách không?
12. **Least privilege:** service account chỉ có quyền thao tác trên entry/attribute cần thiết?
13. **Hiệu năng:** timeout, size limit, rate limit, số lượng query và logging có giới hạn?
14. **Kiểm thử:** có case `*`, dấu ngoặc, backslash, DN comma, Unicode, nhiều tenant và multiple matches?
15. **Sink tiếp theo:** dữ liệu LDAP được đưa vào SQL, HTML, shell, template hoặc agent có được bảo vệ theo ngữ cảnh mới không?

## 18. Câu hỏi luyện tập

**Câu 1 — Khác biệt giữa hai filter.** Vì sao `(uid=team*)` và `(uid=team\2a)` có ý nghĩa khác nhau? Nếu người dùng nhập `team*` nhưng muốn tìm đúng ký tự `*`, ứng dụng cần làm gì?

*Gợi ý:* ký tự sao là wildcard trong filter, còn `\2a` biểu diễn literal value. Dùng filter-value escaping hoặc API binding phù hợp.

**Câu 2 — DN có dấu phẩy.** Người dùng có tên `Smith, Alice` và ứng dụng muốn tạo entry mới dưới `ou=people,dc=example,dc=org`. Có thể dùng chuỗi `"cn=" + name + ",ou=people,..."` mà không escape không?

*Gợi ý:* dấu phẩy có ý nghĩa phân cách RDN. Dùng DN/RDN builder hoặc escaping theo DN context, không phải filter escaping.

**Câu 3 — Search rồi login.** Một endpoint thực hiện LDAP search theo username, nếu có kết quả thì tạo phiên đăng nhập. Đây có phải xác thực hợp lệ không?

*Gợi ý:* search hit chỉ chứng minh entry tồn tại. Cần cơ chế bind/identity provider xác thực credential, sau đó map identity và authorization.

**Câu 4 — Tenant boundary.** Search filter đã escape nhưng client được gửi `base_dn=dc=example,dc=org`. Vấn đề gì còn lại?

*Gợi ý:* phạm vi tìm kiếm có thể bị mở rộng; search base/scope và ACL phải được quyết định theo authenticated tenant, không chỉ filter assertion value.

**Câu 5 — Stored data.** Email người dùng được lưu bằng SQL parameterization, sau đó service đồng bộ đọc lại và ghép vào LDAP filter. Có thể bỏ escaping vì dữ liệu đã nằm trong database không?

*Gợi ý:* không. Tại **LDAP sink**, giá trị vẫn là dữ liệu không tin cậy; SQL parameterization không áp dụng cho cú pháp LDAP.

## 19. Tổng kết

**LDAP injection xảy ra khi ứng dụng để dữ liệu không tin cậy thay đổi cách LDAP server diễn giải filter hoặc tên đối tượng**, thay vì giữ dữ liệu ở vai trò giá trị. Hai ranh giới quan trọng nhất là **LDAP search filter (RFC 4515)** và **DN/RDN (RFC 4514)**, có quy tắc biểu diễn/escaping khác nhau. Không dùng một hàm escape chung hay denylist ký tự để thay thế việc chọn đúng API theo ngữ cảnh.

Phòng vệ bền vững kết hợp **strict input contract, filter parameter/escaping, DN builder, cấu trúc filter do server kiểm soát, search base/scope hạn chế, least-privilege LDAP ACL, TLS, xác thực danh tính đúng quy trình và authorization theo resource/tenant**. Kiểm thử phải đối chiếu entry thực tế và phạm vi quyền; không dừng ở việc filter parse được hoặc chỉ kiểm tra một chuỗi dấu sao.

Cuối cùng, một giá trị đọc từ LDAP vẫn có thể gây SQL injection, XSS, template injection, command injection hoặc prompt injection nếu bị đưa sang sink khác mà không có kiểm soát tương ứng. **Nguyên tắc xuyên suốt là không cho dữ liệu trở thành cú pháp hay chỉ dẫn có thẩm quyền ở bất kỳ ranh giới tin cậy nào.**
