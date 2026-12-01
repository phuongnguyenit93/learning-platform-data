# Parameterized LDAP API: truyền giá trị an toàn trong truy vấn LDAP

> **Chương:** LDAP injection  
> **Bài học:** Parameterized LDAP API  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Module bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau khi học bài này, người học có thể:

1. Giải thích **LDAP injection** và xác định đúng nơi đầu vào được diễn giải như cú pháp LDAP search filter hoặc distinguished name.
2. Phân biệt **parameterized LDAP API**, escape giá trị filter theo RFC 4515 và xử lý DN/RDN theo RFC 4514.
3. Sử dụng `DirContext.search` với `filterExpr`/`filterArgs` trong Java JNDI để không ghép dữ liệu người dùng vào filter.
4. Áp dụng cách tiếp cận tương đương bằng **query/filter builder** hoặc hàm escape theo grammar, khi thư viện không hỗ trợ binding.
5. Hiểu tại sao **tên thuộc tính, toán tử, base DN, search scope** và quyền truy cập phải do ứng dụng quyết định; không được cho chúng đi theo một giá trị filter đã escape.
6. Thiết kế kiểm thử dữ liệu đặc biệt, truy vấn lồng nhau, authentication/group lookup, second-order injection và quyền LDAP service account.

## 1. Vì sao cần parameterized LDAP API?

**LDAP (Lightweight Directory Access Protocol)** là giao thức truy cập dịch vụ thư mục, thường được dùng để tra cứu người dùng, nhóm, thiết bị, thuộc tính định danh và các đối tượng trong hệ thống tổ chức.

Một thao tác LDAP search thường bao gồm:

- **Search base:** DN gốc nơi bắt đầu tìm, ví dụ `ou=people,dc=example,dc=org`.
- **Search scope:** chỉ base object, một cấp con hoặc toàn bộ subtree.
- **Search filter:** biểu thức lọc như `(&(objectClass=person)(uid=alice))`.
- **Requested attributes:** tập thuộc tính muốn nhận, ví dụ `cn`, `mail`.
- **Controls và giới hạn:** size, time limit, paging, referral behavior, kết nối và quyền bind account.

Nếu ứng dụng nhận `username` từ request rồi nối trực tiếp vào **search filter string**, ký tự có ý nghĩa với filter có thể làm thay đổi cấu trúc truy vấn.

Ví dụ cần tránh:

```java
String filter = "(&(objectClass=person)(uid=" + username + "))";
NamingEnumeration<SearchResult> results =
    ctx.search("ou=people,dc=example,dc=org", filter, controls);
```

Đoạn này trao cho chuỗi `username` cơ hội ảnh hưởng tới dấu ngoặc, wildcard hoặc phần biểu thức LDAP khác.

**Parameterized LDAP API** là cách truyền dữ liệu đầu vào tại **vị trí giá trị** của filter, để thư viện thay thế và mã hóa đúng grammar LDAP, thay vì lập trình viên tự ghép một chuỗi filter hoàn chỉnh. Trong hệ sinh thái LDAP, cách thực hiện cụ thể **không đồng nhất** như SQL prepared statements: một số API có placeholder/binding, một số chỉ nhận filter string và yêu cầu escape giá trị đúng chuẩn.

## 2. Mô hình source → sink → interpreter

```text
HTTP / form / CSV / queue / DB đã lưu
                  |
                  v
        username, email, group
                  |
                  v
      Controller / service / DAO
                  |
         +--------+---------+
         |                  |
         v                  v
   Ghép giá trị vào       Query/filter builder
   chuỗi LDAP filter      hoặc parameterized API
         |                  |
         v                  v
    LDAP filter parser    LDAP filter parser
         |                  |
         v                  v
    Có thể hiểu input     Input được coi là
    như cú pháp filter    một giá trị assertion
```

Các thành phần:

- **Source:** dữ liệu người dùng hoặc hệ thống ngoài kiểm soát, kể cả header, queue, cấu hình lưu trong database hoặc kết quả từ dịch vụ khác.
- **Sink:** lời gọi tạo/thực thi search filter, tạo DN, thực hiện modify/add/delete, hoặc dùng dữ liệu ngoài điều khiển search base/scope.
- **Interpreter:** LDAP server phân tích biểu thức filter, DN và các thành phần khác của thao tác; một phần phân tích cũng có thể diễn ra ở client library.
- **Trust boundary:** nơi dữ liệu lẽ ra chỉ là giá trị lại được đưa vào vị trí cú pháp, selector hoặc cấu hình có quyền.

Lỗi này thuộc nhóm **injection**, giống SQLi ở nguyên lý nhưng **khác grammar**. Không thể dùng SQL parameter placeholder, HTML encoding hoặc câu lệnh escape SQL để bảo vệ LDAP filter.

## 3. Cú pháp cơ bản của LDAP search filter

Các biểu thức filter LDAP có dạng nhiều tầng, chẳng hạn:

```text
(uid=alice)
(mail=alice@example.org)
(&(objectClass=person)(uid=alice))
(|(uid=alice)(mail=alice@example.org))
(!(accountStatus=disabled))
```

Trong đó:

| Cú pháp | Ý nghĩa |
|---|---|
| `(attr=value)` | Phép so sánh theo attribute và matching rule cụ thể |
| `&` | AND giữa các filter con |
| `&#124;` | OR giữa các filter con |
| `!` | NOT của filter con |
| `*` | Wildcard hoặc marker presence, tùy vị trí trong filter |
| `>=`, `<=`, `~=` | Các phép so sánh được LDAP filter grammar hỗ trợ |
| `(attr:matchingRule:=value)` | Extensible matching trong cú pháp LDAP khi được hỗ trợ |

Ví dụ `(&(objectClass=person)(uid=alice))` có nghĩa ứng dụng tìm entry là `person` và có `uid` tương ứng.

Filter là **ngôn ngữ truy vấn có cấu trúc**. Nếu `alice` là dữ liệu, nó phải ở vị trí **assertion value**, không được tự quyết định một filter `(|(...)(...))` hay lựa chọn tên attribute.

**Lưu ý:** Tùy attribute schema, matching rule, phân biệt chữ hoa/thường, normalization và directory server, kết quả so sánh có thể khác nhau. Escape đúng ngữ cảnh bảo vệ cú pháp nhưng **không xác nhận rằng một identity hay đối tượng được phép truy cập**.

## 4. Ví dụ cơ chế LDAP filter injection

Giả sử API tìm một entry theo mã `uid`:

```java
String filter =
    "(&(objectClass=person)(uid=" + input + "))";
```

Với `input = "alice"`, kết quả:

```ldap
(&(objectClass=person)(uid=alice))
```

Nhưng nếu input chứa một chuỗi đóng biểu thức và thêm logic khác, phần text sau khi ghép có thể thay đổi **cây biểu thức filter**.

Điều quan trọng là:

1. **Dấu ngoặc** trong filter là cú pháp, không phải ký tự trang trí.
2. `*` có thể mang ý nghĩa wildcard, không phải lúc nào cũng chỉ là ký tự trong username.
3. Nối string tạo ra **một văn bản filter mới** để LDAP parser phân tích.
4. Khi dữ liệu được escape hoặc bind đúng cách, những ký tự ấy chỉ là **nội dung của một giá trị**.

Lỗi LDAP filter injection có thể dẫn đến tìm thêm entry ngoài ý định, sai logic group lookup, lộ thuộc tính hoặc làm sai quy trình xác thực **nếu** ứng dụng còn có các lỗi thiết kế liên quan. Không nên khẳng định chỉ một filter injection tự động làm mất yêu cầu mật khẩu: việc LDAP bind/xác thực, quyền của service account và cách code dùng kết quả tìm kiếm quyết định tác động thực tế.

Các ví dụ trong bài dành cho môi trường thử nghiệm được phép, với dữ liệu mẫu; không áp dụng trên hệ thống thư mục của bên thứ ba.

## 5. RFC 4515: escape giá trị trong LDAP filter

RFC 4515 mô tả biểu diễn chuỗi của LDAP search filter, bao gồm các ký tự phải được escape trong **assertion value**. Một số ký tự quan trọng:

| Ký tự trong giá trị | Biểu diễn filter escaped | Lý do |
|---|---|---|
| `*` | `\2a` | Không trở thành wildcard |
| `(` | `\28` | Không mở filter con |
| `)` | `\29` | Không đóng filter con |
| `\` | `\5c` | Không bắt đầu escape sequence khác |
| NUL (byte 0) | `\00` | Không trở thành ký tự điều khiển không được phép |

Ví dụ username dữ liệu là:

```text
a*b(c)\d
```

Khi đưa vào **giá trị** của filter, biểu diễn được escape có thể là:

```ldap
(uid=a\2ab\28c\29\5cd)
```

Nếu directory có một `uid` đúng chuỗi `a*b(c)\d`, phép so sánh có thể tìm entry đó theo matching rule. Escape không biến dữ liệu thành một cấu trúc OR/AND mới.

Điều cần chú ý:

- Escape chỉ áp dụng cho **giá trị assertion**, không phải toàn bộ chuỗi filter sau khi đã lắp ráp.
- Không cố escape tên attribute, toán tử hoặc dấu ngoặc cấu trúc bằng cùng một hàm rồi kỳ vọng giữ được ý nghĩa filter.
- RFC 4515 còn có yêu cầu biểu diễn octet và UTF-8; với chuỗi Unicode hoặc byte không hợp lệ, hãy dùng hàm của thư viện hiểu đúng quy tắc thay vì tự xử lý tùy ý.
- Escape **không thay validation nghiệp vụ** (độ dài, định dạng mã, identity, quyền).
- Nếu đã escape một lần, tránh escape lần nữa qua các lớp khác; double escaping có thể tạo sai lệch dữ liệu và so sánh.

Một hàm tự viết chỉ thay `*` và `(` mà quên `)`, `\` hoặc NUL là không đủ. Ưu tiên **API hỗ trợ filter argument hoặc thư viện chuyên dụng** thay vì tự tái triển khai RFC.

## 6. Java JNDI: DirContext.search có filter arguments

JNDI cung cấp overload:

```java
DirContext.search(
    String name,
    String filterExpr,
    Object[] filterArgs,
    SearchControls cons
)
```

Với overload này:

- `name` là **search base**.
- `filterExpr` là mẫu filter, do code đáng tin định nghĩa.
- `filterArgs` chứa các **giá trị** được thay vào marker như `{0}`.
- `SearchControls` quy định scope, attributes, count/time limit và các tùy chọn liên quan.

Cơ chế JNDI này mã hóa/escape giá trị filter argument theo quy tắc filter expression, giúp tránh việc lập trình viên tự chèn chuỗi input vào grammar.

### 6.1. Ví dụ Java đầy đủ

Giả sử ứng dụng chỉ tra cứu người theo `uid` trong `ou=people`:

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public final class DirectoryLookup {
    private static final String BASE_DN =
        "ou=people,dc=example,dc=org";

    private static final String FILTER =
        "(&(objectClass=person)(uid={0}))";

    public static List<String> findUids(
            DirContext ctx, String uid) throws NamingException {

        if (uid == null || uid.isEmpty() || uid.length() > 80) {
            throw new IllegalArgumentException("Invalid uid");
        }

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
        controls.setReturningAttributes(new String[] {"uid"});
        controls.setCountLimit(2);
        controls.setTimeLimit(3000);

        NamingEnumeration<SearchResult> results = ctx.search(
            BASE_DN,
            FILTER,
            new Object[] {uid},
            controls
        );

        List<String> matches = new ArrayList<>();
        try {
            while (results.hasMore()) {
                SearchResult result = results.next();
                Attributes attrs = result.getAttributes();
                Attribute value = attrs.get("uid");
                if (value != null) {
                    matches.add((String) value.get());
                }
            }
        } finally {
            results.close();
        }
        return matches;
    }
}
```

Điểm quan trọng:

1. `FILTER` và `BASE_DN` là hằng do server kiểm soát; client **không thể thay tên attribute hoặc dấu ngoặc của filter**.
2. `uid` nằm trong `filterArgs`, không bị nối vào text của filter.
3. Scope `ONELEVEL_SCOPE`, tập attribute trả về và số kết quả được cấu hình phía server.
4. `setTimeLimit(3000)` là yêu cầu giới hạn phía API, nhưng không thay quản lý timeout mạng, server-side limits và tổng thời gian thao tác.
5. `NamingEnumeration` được đóng trong `finally`. Kết nối/context do caller quản lý cũng cần đóng theo vòng đời tương ứng.
6. Ví dụ chỉ trả danh sách UID để minh họa tìm kiếm; ứng dụng xác thực người dùng cần **quy trình xác thực và quyền riêng**.

Tùy Java/JNDI LDAP provider, có chi tiết về việc biểu diễn binary data, referral và parsing. Kiểm thử với provider và LDAP server phiên bản thực tế, không mặc định mọi implementation JNDI của bên thứ ba đều hành xử hệt nhau.

### 6.2. Cách sử dụng sai dù đã biết placeholder

Không làm:

```java
// Sai: chỉ tự thay marker bằng string input.
String filter = "(&(objectClass=person)(uid={0}))"
    .replace("{0}", uidFromRequest);

ctx.search(BASE_DN, filter, controls);
```

`String.replace` hoặc `MessageFormat` là **thay văn bản**, không phải filter argument binding. Chúng không tự bảo đảm escape đúng LDAP grammar.

Không làm:

```java
// Sai: filterExpr chứa cấu trúc do request quyết định.
String filterExpr = request.getParameter("ldapFilter");
ctx.search(BASE_DN, filterExpr, new Object[0], controls);
```

Ở ví dụ thứ hai, `filterArgs` rỗng không làm cho **filterExpr không tin cậy** trở thành an toàn. Parameterization chỉ bảo vệ những **vị trí giá trị** mà framework thật sự nhận qua cơ chế binding.

## 7. Spring LDAP: filter builder và query object

Trong hệ sinh thái Spring LDAP, có thể dùng các filter builder hoặc `LdapQueryBuilder` để tạo filter bằng **các node/điều kiện do code định nghĩa**.

Ví dụ:

```java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;

AndFilter filter = new AndFilter();
filter.and(new EqualsFilter("objectClass", "person"));
filter.and(new EqualsFilter("uid", usernameFromRequest));

String encodedFilter = filter.encode();
```

`EqualsFilter` cung cấp cơ chế encode giá trị filter theo LDAP grammar. Ở đây, tên thuộc tính `objectClass` và `uid` là hằng do server định nghĩa, còn `usernameFromRequest` được đặt làm **giá trị**.

Ví dụ theo `LdapQueryBuilder`:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery ldapQuery = query()
    .base("ou=people")
    .where("objectClass").is("person")
    .and("uid").is(usernameFromRequest);
```

Với `LdapTemplate`, truy vấn có thể được gửi qua overload search nhận `LdapQuery` và mapper phù hợp; ví dụ này tập trung vào **cách tạo query an toàn**. Cần kiểm tra API và import cụ thể theo phiên bản Spring LDAP đang dùng.

**Cảnh báo:** filter builder có thể hỗ trợ cả các biểu thức raw. Không cho phép client tự chọn toàn bộ filter, tên attribute hoặc search base chỉ vì builder sẽ xuất ra một chuỗi hợp lệ. **Cú pháp hợp lệ không đồng nghĩa với quyền sử dụng cấu trúc ấy**.

### 7.1. Dựng OR từ các lựa chọn server định nghĩa

Một chức năng cho phép tra theo UID hoặc email có thể có cây filter như:

```text
AND
├─ objectClass = person
└─ OR
   ├─ uid  = value
   └─ mail = value
```

Điều kiện `objectClass`, `uid` và `mail` do server chọn; giá trị `value` phải được encode/bind. Không lấy chuỗi `(|(...)(...))` trực tiếp từ request rồi gọi parser như một query hoàn chỉnh.

Nếu người dùng được chọn `field="email"`, hãy map `"email"` sang tên attribute `"mail"` bằng allowlist, **không** dùng raw `field` làm tên thuộc tính.

## 8. Python ldap3: escape_filter_chars khi API nhận filter string

Một số client LDAP phổ biến trong Python nhận `search_filter` là **chuỗi filter**, không có API placeholder tương đương overload `filterArgs` của JNDI. Với `ldap3`, có tiện ích `escape_filter_chars` để mã hóa giá trị assertion trước khi ghép vào một **filter template đáng tin**.

```python
from ldap3 import SUBTREE
from ldap3.utils.conv import escape_filter_chars

BASE_DN = "ou=people,dc=example,dc=org"

def search_uid(connection, uid: str):
    if not isinstance(uid, str) or not (1 <= len(uid) <= 80):
        raise ValueError("Invalid uid")

    safe_uid = escape_filter_chars(uid)
    search_filter = (
        f"(&(objectClass=person)(uid={safe_uid}))"
    )

    connection.search(
        search_base=BASE_DN,
        search_filter=search_filter,
        search_scope=SUBTREE,
        attributes=["uid", "cn"],
        size_limit=2,
        time_limit=5,
    )
    return connection.entries
```

Hàm `escape_filter_chars` phù hợp với **giá trị filter**, không phải một hàm “sanitize LDAP nói chung”. Đây là **escape chính xác ngữ cảnh**, không phải server-side parameter binding giống SQL.

Với code production:

- Quản lý connection lifecycle, TLS, bind principal và timeout.
- Kiểm tra kết quả/search status và lỗi LDAP; không giả định mọi tìm kiếm thành công chỉ vì client không throw exception.
- Không trả trực tiếp mọi attribute hay trạng thái tìm kiếm chi tiết cho người gọi.
- Nếu xác thực người dùng, không xem `connection.entries` có phần tử là bằng chứng đã xác thực mật khẩu.
- Kiểm thử unicode, ký tự escape, matching rule và hành vi của directory cụ thể.

Nếu ứng dụng cần nhiều lựa chọn query, ưu tiên một **DSL filter nhỏ**, mỗi giá trị được escape đúng khi biên dịch, thay vì nhận filter string trực tiếp.

## 9. Filter value và DN/RDN khác nhau

Đây là một trong những phân biệt quan trọng nhất của LDAP injection.

**LDAP search filter** và **Distinguished Name (DN)** là hai ngôn ngữ/cú pháp khác nhau:

- Filter là biểu thức như `(uid=alice)`, có toán tử boolean, matching và ký tự escape theo RFC 4515.
- DN định vị entry, ví dụ `uid=alice,ou=people,dc=example,dc=org`; có các **Relative Distinguished Name (RDN)** nối nhau, escape theo RFC 4514.
- Một chuỗi an toàn ở vị trí filter assertion **chưa chắc an toàn để ghép thành DN**.
- Ngược lại, DN được escape/quote không tự trở thành giá trị filter an toàn.

Ví dụ so sánh:

| Ngữ cảnh | Dữ liệu | Cần xử lý |
|---|---|---|
| `(uid=VALUE)` | `alice*(test)` | Escape assertion value theo **RFC 4515** |
| `uid=VALUE,ou=people,...` | `Doe, John` | Xây RDN/DN theo **RFC 4514** hoặc API `Rdn`/`LdapName` |
| Search base | `ou=people,dc=example,dc=org` | Chọn từ cấu hình/allowlist, không lấy DN tùy ý |
| Attribute name | `uid` hoặc `mail` | Chọn từ allowlist, không dùng hàm escape value |
| Search scope | base/one-level/subtree | Chọn theo chức năng và quyền, không lấy trực tiếp một option tự do |

DN có các ký tự đặc biệt và quy tắc escape khác filter, như dấu phẩy phân tách RDN, dấu cộng của multi-valued RDN, dấu bằng, backslash, khoảng trắng đầu/cuối hoặc ký tự `#` đầu giá trị tùy vị trí.

**Không tự ghép DN** bằng cách:

```java
String dn = "uid=" + username + ",ou=people,dc=example,dc=org";
```

Khi username có ký tự có nghĩa với DN, câu đó có thể thay đổi cách parser phân định RDN hoặc gây lỗi. Hãy dùng API dựng DN.

## 10. Java: tạo DN bằng LdapName và Rdn

`javax.naming.ldap.LdapName` và `javax.naming.ldap.Rdn` hỗ trợ thao tác trên cấu trúc DN và encode giá trị RDN phù hợp.

```java
import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

public static LdapName userDn(String username)
        throws InvalidNameException {

    if (username == null || username.isEmpty() ||
        username.length() > 80) {
        throw new IllegalArgumentException("Invalid username");
    }

    LdapName dn = new LdapName(
        "ou=people,dc=example,dc=org"
    );

    // Thêm một RDN mới; giá trị username không phải DN fragment.
    dn.add(new Rdn("uid", username));
    return dn;
}
```

Nếu `username` chứa dấu phẩy hoặc ký tự đặc biệt, `Rdn` biểu diễn nó như **giá trị của RDN**, không để nó tạo thêm RDN cấu trúc.

Điều vẫn cần kiểm soát:

1. `"uid"` là tên attribute **do code chọn**, không phải đầu vào tự do.
2. Base DN lấy từ cấu hình tin cậy, không từ request.
3. Việc tạo được DN hợp lệ **không chứng minh entry tồn tại**, caller có quyền truy cập hoặc username thuộc đúng tenant.
4. Với multi-valued RDN hay schema đặc biệt, cần builder tương ứng và kiểm thử với thư mục thật.
5. Không “escape filter” rồi đưa giá trị vào `Rdn`; điều đó có thể thành **double escaping hoặc sai dữ liệu**.

**DN parsing/escaping và LDAP filter binding là hai biện pháp riêng**. Một API thường cần cả hai nếu vừa tìm entry bằng filter vừa bind tới DN của entry đó.

## 11. Auth flow: tìm người dùng và xác thực mật khẩu là hai việc

Một quy trình xác thực với LDAP đôi khi gồm:

1. Service account có quyền **search tối thiểu** tìm entry theo username.
2. Ứng dụng xác định **duy nhất một entry** phù hợp, trong base/scope đúng.
3. Thực hiện LDAP bind hoặc xác thực qua cơ chế đã thiết kế để kiểm tra thông tin đăng nhập của người đó.
4. Chỉ sau **bind success/identity validation** mới cấp phiên ứng dụng theo policy.

Ví dụ luồng:

```text
Username + password từ form
           |
           v
Validate username theo hợp đồng
           |
           v
Search filter cố định (uid={0})
           |
           v
0 / 1 / nhiều entry?
           |
           +-- không đúng 1 -> từ chối
           |
           v
Tạo/nhận DN entry đáng tin
           |
           v
LDAP bind kiểm tra credential
           |
           +-- thất bại -> từ chối
           |
           v
Map user / role / tenant + cấp session
```

Bảo vệ quan trọng:

- Không cho username thay đổi filter để tìm **entry khác** ngoài ý định.
- Không coi **search tìm thấy entry** là đã đăng nhập thành công.
- Không dùng tài khoản search service có quyền quản trị để thực hiện bind thay user.
- Không coi null, empty hoặc missing password là một lần bind xác thực thành công; kiểm tra contract trước và dùng cơ chế xác thực được thư viện hỗ trợ.
- Không suy quyền admin chỉ từ một attribute mà caller có thể tự sửa hoặc một group lookup thiếu kiểm tra.
- Cấu hình LDAPS/StartTLS, xác thực chứng chỉ, không tắt hostname validation để “cho chạy”, và bảo vệ credential.
- Giới hạn số lần thử, rate limit và tránh user enumeration qua response khác nhau không cần thiết.

**LDAP injection không đồng nghĩa với “đăng nhập không cần mật khẩu”.** Điều đó còn phụ thuộc code auth flow, cách kiểm tra bind result và phân quyền ứng dụng. Parameterized search filter là một mắt xích cần thiết, chưa phải toàn bộ authentication security.

## 12. Attribute name, base DN và search scope không phải filter value

`filterArgs` hoặc `escape_filter_chars` giúp bảo vệ **giá trị**. Những thành phần sau có ý nghĩa **cấu trúc** và phải được chọn từ phần code tin cậy:

- Tên attribute `uid`, `mail`, `memberOf`, `cn`...
- Toán tử, cấu trúc AND/OR/NOT của filter.
- Search base như `ou=people,dc=example,dc=org`.
- Scope: `OBJECT_SCOPE`, `ONELEVEL_SCOPE`, `SUBTREE_SCOPE`.
- Danh sách thuộc tính trả về và filter cho group/role.
- Referral mode, alias dereferencing, pagination và limits.

Ví dụ API cho chọn trường tìm kiếm:

```java
Map<String, String> SEARCH_ATTRIBUTES = Map.of(
    "username", "uid",
    "email", "mail"
);

String attribute = SEARCH_ATTRIBUTES.get(requestedField);
if (attribute == null) {
    throw new IllegalArgumentException("Unsupported search field");
}

String filterExpr =
    "(&(objectClass=person)(" + attribute + "={0}))";

ctx.search(
    "ou=people,dc=example,dc=org",
    filterExpr,
    new Object[] {inputValue},
    controls
);
```

Trong ví dụ này, `attribute` được lấy từ **hằng do server định nghĩa**, nên phép ghép ở vị trí attribute là **cấu trúc đáng tin**, còn `inputValue` đi qua cơ chế binding.

Đừng dùng:

```java
String filterExpr =
    "(" + requestedField + "={0})"; // Không an toàn về cấu trúc.
```

Một tên attribute có cú pháp hợp lệ vẫn có thể là trường nhạy cảm hoặc ngoài chức năng; allowlist theo nghiệp vụ chứ không chỉ regex tên thuộc tính.

## 13. Filter builder dạng AST và tổ hợp điều kiện

Khi query phức tạp hơn, cố ghép các đoạn filter string dễ làm sai dấu ngoặc, escape và độ ưu tiên. Một **filter builder** giúp biểu diễn cây điều kiện:

```text
AND
├── objectClass = person
├── accountStatus = active
└── OR
    ├── uid = searchValue
    └── mail = searchValue
```

Có hai cách triển khai:

- **Mẫu filter cố định + nhiều filterArgs**: ví dụ `(&(objectClass=person)(|(uid={0})(mail={0})))`.
- **Builder có node rõ ràng**: `AndFilter`, `OrFilter`, `EqualsFilter` hoặc query DSL của LDAP framework.

Ví dụ JNDI:

```java
String filterExpr =
    "(&(objectClass=person)(accountStatus=active)" +
    "(|(uid={0})(mail={0})))";

ctx.search(
    "ou=people,dc=example,dc=org",
    filterExpr,
    new Object[] {searchValue},
    controls
);
```

Các dấu ngoặc và attribute trong filter là **hằng số**, còn searchValue dùng làm **giá trị assertion** ở hai vị trí.

Nếu nghiệp vụ cho phép người dùng kết hợp rule, hãy tự định nghĩa DSL hữu hạn:

```json
{
  "field": "email",
  "operator": "equals",
  "value": "alice@example.org"
}
```

Khi biên dịch DSL:

1. `field` được map từ key công khai sang attribute được phép.
2. `operator` thuộc enum đã định, không phải toàn bộ LDAP filter grammar.
3. `value` được validate rồi bind/escape theo vị trí assertion.
4. Server quyết định AND/OR, base, scope, attributes trả về và giới hạn.
5. Giới hạn số node, độ sâu, số nhánh và độ dài đầu vào.

Không cho client gửi trực tiếp một chuỗi `"(|(...)(...))"` rồi coi nó là một DSL an toàn chỉ vì filter parser chấp nhận.

## 14. Wildcard search và điều kiện presence

LDAP filter thường dùng dấu `*` để tạo substring match hoặc presence filter. Cần quyết định **API có hỗ trợ wildcard hay không**.

### 14.1. Tìm đúng giá trị

Nếu người dùng nhập username `a*b` mà nghiệp vụ cần tìm **đúng chuỗi `a*b`**, `*` phải được coi là ký tự dữ liệu, chẳng hạn được escape thành `\2a`.

### 14.2. Tìm tiền tố theo thiết kế

Nếu nghiệp vụ cố tình cần prefix search, cấu trúc wildcard có thể do **server thêm**:

```text
Search input: ali
Filter template: (uid={0}*)
```

Trong thiết kế này, phải bảo đảm API binding có quy tắc phù hợp khi marker đứng trong assertion của substring filter, và chỉ dấu `*` **do server thêm** mang nghĩa wildcard. Kiểm thử với JNDI provider thật; nếu không chắc về hỗ trợ placeholder trong vị trí này, dùng một builder substring chuyên dụng hoặc escape giá trị rồi ghép wildcard **hằng** do server kiểm soát.

Điểm quan trọng là **không cho người dùng dùng một dấu `*` để âm thầm đổi tìm exact sang tìm tất cả**. Nếu cần tìm nhiều dạng, định nghĩa hai endpoint/mode rõ ràng:

- `mode="exact"` → filter so sánh đúng giá trị.
- `mode="prefix"` → server xây substring filter, kiểm soát độ dài tối thiểu và số kết quả.

Tìm kiếm substring có thể tốn chi phí và hỗ trợ index khác nhau giữa directory. Cần giới hạn độ dài tiền tố, số lượng kết quả, tốc độ gọi và quyền truy cập.

## 15. Không dùng escaping sai ngữ cảnh

Các loại injection trong module đều liên quan dữ liệu bị diễn giải như cú pháp, nhưng mỗi parser có quy tắc riêng.

| Ngữ cảnh | Đầu vào được diễn giải bởi | Cách xử lý chính |
|---|---|---|
| **LDAP filter** | LDAP search filter grammar | Filter arguments hoặc escape assertion value theo RFC 4515 |
| **LDAP DN/RDN** | Distinguished Name grammar | `LdapName`/`Rdn` hoặc builder đúng RFC 4514 |
| **SQL** | SQL parser của DBMS | Prepared statement/bind values; allowlist identifier |
| **NoSQL** | Query selector/operator/aggregation DSL | Schema/DSL allowlist, server tạo query |
| **XPath** | XPath expression parser | Bind XPath variable hoặc API tạo expression |
| **OS shell** | Shell command grammar | Không ghép shell; argv có cấu trúc, kiểm soát option |
| **Template** | Template engine | Template đáng tin, truyền dữ liệu qua biến |
| **XSS** | HTML/DOM/JavaScript parser | Output encoding theo ngữ cảnh, DOM text API |
| **Prompt injection** | LLM/agent xử lý văn bản thành chỉ thị | Phân tách nội dung, kiểm soát tool và quyền tại server |

Ví dụ:

- Một username đã được HTML-encoded thành `&amp;` không đồng nghĩa an toàn để ghép vào LDAP filter.
- Một DN escaped bằng dấu backslash cho dấu phẩy không nhất thiết dùng được nguyên vẹn ở vị trí LDAP filter assertion.
- Một filter assertion value được escaped đúng vẫn cần encode lại nếu sau đó hiển thị vào HTML.
- Không có hàm chung `sanitize(input)` có thể thay các biện pháp theo **từng sink**.

**Luôn xác định parser cuối cùng sẽ tiêu thụ dữ liệu** trước khi chọn phương pháp escape/binding.

## 16. SearchControls và giới hạn tài nguyên

Parameterized filter ngăn thay đổi cấu trúc do input, nhưng không tự bảo đảm search nhanh hoặc chỉ trả dữ liệu được phép.

Trong JNDI, `SearchControls` có thể cấu hình:

```java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn"});
controls.setCountLimit(25);
controls.setTimeLimit(3000);
```

Cần cân nhắc:

- **Scope:** tránh mặc định search toàn directory khi chỉ cần một tổ chức/nhánh.
- **Base:** lấy từ cấu hình đáng tin, có thể khác theo tenant đã xác thực.
- **Attributes:** chỉ xin những trường cần, tránh thu password/hash, token hoặc dữ liệu cá nhân không cần thiết.
- **Count limit:** ngăn trả số lượng entry quá lớn; kiểm thử hành vi khi server/client cắt kết quả.
- **Time limit:** thêm các timeout cấp kết nối/network; không coi một setting là bảo đảm tuyệt đối mọi request hoàn thành đúng thời gian.
- **Paging:** nếu cần đọc nhiều entry, dùng control thích hợp và giới hạn tổng số trang/kết quả.
- **Referral:** cơ chế theo referral có thể đưa request ra server khác; cần kiểm soát theo kiến trúc và quyền.
- **Alias dereference:** hiểu cách alias ảnh hưởng phạm vi lookup theo provider/server.
- **Rate limit:** giới hạn các search tốn chi phí, đặc biệt với wildcard/subtree và các trường không được index.

Giới hạn tài nguyên là phòng vệ bổ sung cho **denial of service và data exposure**, không phải thay thế filter parameterization.

## 17. Quyền LDAP service account và ranh giới tenant

Ứng dụng thường tạo kết nối LDAP bằng service account. Nếu account này có thể đọc nhiều tổ chức/OU, một filter injection hoặc lỗi cấp quyền có thể khiến việc search đi quá xa.

Nguyên tắc:

1. Cấp quyền LDAP ACL **tối thiểu** cho service account: chỉ đọc các OU và thuộc tính cần thiết.
2. Tách account phục vụ login, directory search, group provisioning hoặc quản trị nếu chức năng có quyền khác nhau.
3. Không sử dụng tài khoản có quyền modify/delete cho một endpoint chỉ đọc người dùng.
4. Nếu dùng nhiều tenant, xác định **base DN và group domain** theo tenant đã được xác thực/ủy quyền, không nhận DN tùy ý do client chỉ định.
5. Kiểm tra kết quả search theo phạm vi quyền thực tế, không mặc định tất cả entry được trả về đều là đối tượng mà caller có quyền thao tác.
6. Bảo vệ credential, dùng kết nối mã hóa, xác thực chứng chỉ và không log password.
7. Khi dùng LDAP group membership để cấp quyền ứng dụng, chỉ tin attribute/group đã được quản lý và xác minh theo chính sách.

**Một filter được escape đúng có thể vẫn trả dữ liệu ngoài quyền nghiệp vụ** nếu scope/ACL quá rộng. Đây là vấn đề **authorization**, khác với cú pháp filter injection.

## 18. Second-order LDAP injection

Không phải LDAP injection nào cũng bắt đầu từ request hiện tại. Input đã lưu vào DB hoặc queue có thể được dùng làm filter ở giai đoạn sau.

```text
Người dùng lưu searchPreference trong DB
                    |
                    v
                Bản ghi hợp lệ
                    |
                    v
           Scheduled job đọc bản ghi
                    |
                    v
      Ghép searchPreference vào LDAP filter
                    |
                    v
               LDAP parser
```

Việc lưu bản ghi bằng prepared SQL không làm chuỗi bên trong trở thành **đáng tin để ghép vào LDAP filter**.

Ví dụ nguy cơ:

```java
String filter =
    "(uid=" + savedReport.getSearchValue() + ")";

ctx.search(BASE_DN, filter, controls);
```

Sửa bằng:

```java
ctx.search(
    BASE_DN,
    "(uid={0})",
    new Object[] {savedReport.getSearchValue()},
    controls
);
```

Nên kiểm tra kiểu/độ dài khi **ghi dữ liệu** để bảo vệ contract, đồng thời bảo vệ lại tại **điểm sử dụng** để xử lý dữ liệu cũ hoặc nguồn khác. Với cấu hình filter tùy biến được lưu, hãy lưu **DSL có schema** thay vì mảnh LDAP filter do người dùng tự viết.

## 19. LDAP search injection và LDAP DN injection

Hai nhánh dễ bị nhầm:

### 19.1. Filter injection

Sink là **search filter**: `(&(uid=VALUE)(objectClass=person))`. Dấu ngoặc, wildcard và toán tử boolean có thể bị tác động nếu nối raw text. Phòng vệ chính: **filterArgs/builder/escape RFC 4515** cho giá trị.

### 19.2. DN injection

Sink là **tên đối tượng**: `uid=VALUE,ou=people,...`. Dấu phẩy, dấu cộng, dấu bằng và cú pháp RDN có thể làm thay đổi cách phân tích tên. Phòng vệ chính: **DN/RDN builder** và quyền thao tác tại DN cụ thể.

Cả hai có thể cùng xuất hiện trong một workflow:

```text
Search username theo filter
           |
           v
Nhận entry và DN
           |
           v
Bind hoặc modify đúng DN
```

Lỗi thứ nhất có thể làm tìm nhầm entry, lỗi thứ hai có thể làm tác động sai object. Nhưng việc **đã xử lý đúng filter** không tự bảo vệ một đoạn code khác tự tạo DN bằng phép nối raw username.

DN được trả về từ LDAP server cũng phải được xử lý như dữ liệu không tin cậy nếu sau đó dùng ở một sink khác (log HTML, query SQL, shell, URL...). Tính đúng và quyền phải được xác định theo cách dùng thực tế.

## 20. Kiểm thử parameterized LDAP API

Test cần chứng minh **dữ liệu không thể thay đổi cây filter**, đồng thời hệ thống tìm đúng đối tượng, giữ scope và quyền.

### 20.1. Ma trận kiểm thử

| Trường hợp | Kỳ vọng |
|---|---|
| UID đơn giản `alice` | Tìm đúng entry trong base/scope được phép |
| UID có dấu `*` như `a*b` | Dấu sao là dữ liệu trong tìm exact, không phải wildcard |
| UID có `(` và `)` | Không làm sai cấu trúc filter |
| UID chứa backslash | Không tạo escape sequence ngoài ý định |
| UID chứa NUL | Được escape đúng nếu nghiệp vụ chấp nhận; thường nên reject theo contract |
| UID Unicode hợp lệ | Không bị hỏng encoding; so sánh theo schema/matching rule |
| Giá trị quá dài | Bị từ chối trước search |
| Filter key `field=mail` hợp lệ | Map sang attribute đã công bố |
| Filter key `field=userPassword` | Bị từ chối dù attribute tồn tại |
| Caller gửi raw `ldapFilter` | Không có quyền thay `filterExpr` |
| Search base do request gửi | Không được dùng trực tiếp, chỉ chọn qua policy |
| Search scope ngoài enum | Bị từ chối |
| Search không tìm thấy entry | Không xác thực thành công |
| Search tìm nhiều entry trong auth flow | Không tự chọn một entry bất kỳ |
| Tìm thấy entry nhưng bind password thất bại | Không cấp session |
| User hợp lệ nhưng ngoài tenant | Không truy cập/không cấp quyền sai phạm vi |
| Dữ liệu lưu từ trước có ký tự filter | Được bind tại điểm search của job |
| DN có dấu phẩy/khoảng trắng đặc biệt | RDN builder biểu diễn đúng value |
| Directory search chậm hoặc nhiều kết quả | Có size/time/paging limit và kiểm soát tải |
| LDAP server trả lỗi hoặc referral bất thường | Không lộ secret/stack trace; xử lý theo policy |

### 20.2. Unit test cho query shape

Với JNDI, có thể viết test cho lớp adapter tạo truy vấn, xác minh:

- `filterExpr` là chuỗi **cố định** do code cung cấp.
- `filterArgs[0]` chứa **nguyên giá trị input**, không bị lắp vào filter text.
- Base DN, scope, returning attributes và limit không thay theo request ngoài policy.
- Mapper chỉ đọc trường được phép.
- Không có fallback `search(base, rawFilter, controls)` khi query có ký tự đặc biệt.

Ví dụ kiểm tra thiết kế:

```java
String username = "a*b(c)\\d";
String filterExpr = "(&(objectClass=person)(uid={0}))";
Object[] filterArgs = new Object[] {username};

assertEquals("(&(objectClass=person)(uid={0}))", filterExpr);
assertEquals(username, filterArgs[0]);
```

Test này chỉ thể hiện **sự phân tách ở tầng ứng dụng**. Nó chưa chứng minh provider encode đúng tại runtime, vì vậy cần integration test với LDAP server thích hợp.

### 20.3. Integration test với directory thử nghiệm

Thiết lập directory fixture:

- Một entry UID thông thường.
- Một entry có ký tự đặc biệt trong UID nếu schema/server cho phép.
- Một entry tương tự nhưng thuộc OU/tenant khác.
- Một group được phép và một group không được phép.

Sau đó chạy qua **cùng code path** với production nhưng bằng credential thử nghiệm:

1. Kiểm tra exact match trả đúng entry.
2. Đầu vào có wildcard/dấu ngoặc không mở rộng search.
3. Filter nhiều điều kiện giữ cấu trúc AND/OR do server tạo.
4. Auth flow không coi kết quả search là password validation.
5. Group lookup không dùng filter do client viết.
6. Tài khoản service không thể đọc OU/attribute bị cấm.
7. Thời gian/kích thước/cách xử lý referral hợp lý.

Không chạy test injection trái phép trên LDAP directory thật của tổ chức hoặc của bên thứ ba; cần môi trường staging được cho phép và dữ liệu mẫu.

## 21. Những sai lầm thường gặp

### “LDAP parameterized API giống SQL prepared statement ở mọi thư viện”

Không đúng. JNDI hỗ trợ `filterArgs`, Spring LDAP có builder và các thư viện khác có thể chỉ nhận filter string. Phải biết **API nào thật sự tự escape/bind giá trị**, không chỉ tên method.

### “Escape filter value xong thì có thể nối vào bất kỳ chỗ nào”

Không đúng. RFC 4515 áp cho **assertion value**, không áp cho tên attribute, search base, DN hoặc toàn bộ filter expression. Với DN cần builder/RFC 4514.

### “Chỉ cấm dấu ngoặc là đủ”

Không đủ: wildcard, backslash, NUL và sự khác nhau về UTF-8/encoding đều quan trọng. Quan trọng hơn, client có thể vẫn được quyền chọn attribute/base/scope không hợp lệ. Dùng binding và allowlist cấu trúc.

### “MessageFormat hoặc String.replace là parameterization”

Không đúng. Chúng thay văn bản, không cung cấp ranh giới LDAP filter grammar. Dùng overload `filterArgs` hoặc filter builder/escaping đúng.

### “Kết quả LDAP search không rỗng là đăng nhập thành công”

Không đúng. Search xác định entry, nhưng authentication yêu cầu bind/verification tương ứng và kiểm tra trạng thái tài khoản. Cần chống null/empty credential và identity ambiguity.

### “Escaping đã giải quyết quyền truy cập”

Không đúng. Filter an toàn vẫn có thể đọc OU ngoài tenant nếu base/scope/service credential quá rộng. Authorization và least privilege là ranh giới riêng.

### “Dữ liệu đã đọc từ LDAP hoặc DB là đáng tin”

Không đúng. Thuộc tính có thể do người dùng hoặc hệ thống ngoài quản lý; khi đưa sang HTML/SQL/shell/LDAP filter khác cần bảo vệ theo sink. Second-order injection có thể xảy ra qua cache hoặc job.

### “Tất cả ký tự đặc biệt đều phải loại bỏ”

Không đúng. Tên người, email hoặc ID có thể hợp lệ với dấu sao, dấu ngoặc hoặc Unicode theo schema. **Encode/escape để giữ nghĩa dữ liệu**, chỉ từ chối những giá trị thực sự trái contract nghiệp vụ.

## 22. Checklist triển khai

- [ ] Có inventory các điểm dựng LDAP filter, DN, search base, search scope và modify/add/delete.
- [ ] Dữ liệu ngoài không được nối trực tiếp vào filter string.
- [ ] Dùng JNDI `search(filterExpr, filterArgs, controls)`, filter builder hoặc escape **giá trị** theo RFC 4515.
- [ ] Không dùng `String.replace`, `MessageFormat` hoặc blacklist ký tự như một giải pháp parameter binding.
- [ ] Attribute, toán tử, cấu trúc AND/OR/NOT được chọn từ hằng/allowlist server.
- [ ] DN/RDN được dựng qua `LdapName`/`Rdn` hoặc builder theo RFC 4514; không dùng filter escape thay DN escape.
- [ ] Base DN và search scope từ cấu hình/role/tenant đã xác thực, không từ input tự do.
- [ ] SearchControls/tương đương giới hạn attributes, count, time, referral và paging.
- [ ] Service account chỉ có quyền search/modify tối thiểu; dùng TLS và xác thực chứng chỉ.
- [ ] Auth flow kiểm tra bind/password riêng, không tin kết quả search là đã xác thực.
- [ ] Group membership, tenant và role mapping được kiểm tra theo policy riêng.
- [ ] Có xử lý rõ null, empty, duplicate/multiple matches, invalid encoding và lỗi LDAP server.
- [ ] Nếu có dynamic filter, dùng DSL/AST hữu hạn với giới hạn độ sâu, số node và loại attribute.
- [ ] Các job/queue/config đã lưu cũng dùng parameterization ở **điểm thực thi**.
- [ ] Unit test kiểm tra query template/value tách biệt; integration test với provider/server thật.
- [ ] Kiểm thử dấu `*`, `(`, `)`, `\`, NUL, Unicode, DN đặc biệt và object ngoài scope.
- [ ] Không phản hồi lỗi directory/stack trace/secret ra client; log an toàn và output encode khi hiển thị.

## 23. Case study: tra cứu nhân viên và phân quyền nhóm

### Bối cảnh

Một API nội bộ nhận username để tìm LDAP entry và xác định người dùng có thuộc nhóm nhân viên được phép hay không. Hệ thống trước đây dùng:

```java
String filter =
    "(&(objectClass=person)(uid=" + username + "))";
ctx.search(
    "dc=example,dc=org",
    filter,
    controls
);
```

### Vấn đề

- `username` đi thẳng vào **cú pháp filter**.
- Search base quá rộng so với chỉ cần `ou=people`.
- Service account đọc được quá nhiều thuộc tính.
- Nếu code chỉ cần “có entry trả về” để quyết định được truy cập, đó còn là lỗi **authorization/authentication** độc lập.

### Thiết kế cải thiện

1. Xác định đúng yêu cầu: username là **giá trị**, không phải filter expression.
2. Thay phép nối bằng `ctx.search(BASE, "(&(objectClass=person)(uid={0}))", new Object[]{username}, controls)`.
3. Chọn base `ou=people,dc=example,dc=org` từ cấu hình đáng tin và scope phù hợp.
4. Chỉ yêu cầu các attribute cần thiết như `uid`, `memberOf`, tránh trả toàn entry nếu không cần.
5. Giới hạn số kết quả; yêu cầu **đúng một identity** nếu logic xác thực cần điều đó.
6. Kiểm tra mật khẩu bằng quy trình bind/identity provider đúng, không chỉ tìm entry.
7. Kiểm tra group membership theo cấu trúc query do server tạo và **nguồn group tin cậy**, không cho client tự gửi group filter.
8. Giảm quyền của service account đến OU và thuộc tính cần dùng; dùng kết nối được xác thực.
9. Thêm test với username có ký tự wildcard/dấu ngoặc, user ở OU khác và tìm kiếm trả nhiều entry.
10. Theo dõi logs của search lỗi nhưng không in password, raw secret hay filter nhạy cảm vào response.

**Kết luận tình huống:** parameterization sửa ranh giới **dữ liệu/cú pháp**, còn search base/scope, group membership và service credentials bảo vệ **ranh giới quyền**.

## 24. Kết luận

**Parameterized LDAP API** là cách ngăn dữ liệu không tin cậy bị LDAP parser hiểu thành biểu thức filter. Với JNDI, sử dụng **filter template + filter arguments**; với thư viện không có binding tương đương, dùng **builder hoặc escape assertion value đúng RFC 4515**. Không thay hai cách này bằng phép nối string hay escape sai ngữ cảnh.

Bên cạnh filter, cần phân biệt **DN/RDN theo RFC 4514**, giữ tên attribute/base/scope trong allowlist của ứng dụng, giới hạn kết quả và chạy bằng LDAP service account ít quyền. Trong luồng xác thực và phân quyền, một kết quả tìm kiếm **không tự đồng nghĩa với đăng nhập thành công hay được phép truy cập**.

Nguyên lý xuyên suốt module injection prevention là: **giữ dữ liệu ở vị trí giá trị, để ứng dụng đáng tin quyết định cấu trúc truy vấn và kiểm tra quyền tại nơi hành động thật sự diễn ra**.
