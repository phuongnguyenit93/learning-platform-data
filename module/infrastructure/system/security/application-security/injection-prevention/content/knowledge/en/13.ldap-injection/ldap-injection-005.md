# Allowlist LDAP attribute: Kiểm soát tên thuộc tính để phòng chống LDAP injection

## 1. Tổng quan

**Allowlist LDAP attribute** là kỹ thuật chỉ cho phép ứng dụng sử dụng **những thuộc tính LDAP đã được định nghĩa và phê duyệt** khi xây dựng bộ lọc tìm kiếm, chọn trường trả về, sắp xếp hoặc cập nhật entry. Thay vì lấy nguyên tên thuộc tính do người dùng gửi rồi đưa vào ngôn ngữ truy vấn LDAP, ứng dụng cho người dùng chọn một **khóa nghiệp vụ** và ánh xạ khóa đó sang tên thuộc tính cố định do server sở hữu.

Trong LDAP, thông tin người dùng được lưu dưới dạng các **entry** có **distinguished name (DN)** và tập **attribute** như `uid`, `cn`, `mail` hoặc `sn`. Một LDAP search filter có thể dùng cú pháp `(uid=alice)`; phía bên trái dấu `=` là **attribute description**, còn phía bên phải là **assertion value**. Hai phần này thuộc **hai vị trí ngữ pháp khác nhau** và cần hai cách bảo vệ khác nhau.

Bài này thuộc chương **LDAP injection** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**, vốn nghiên cứu injection khi dữ liệu không đáng tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Module còn bao quát SQL/NoSQL, OS command, XPath, template, XSS và prompt injection, cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Ở đây, trọng tâm là **attribute allowlist trong LDAP**, kết hợp **escaping giá trị filter**, bảo vệ DN, phân quyền, giới hạn phạm vi truy vấn và kiểm thử.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận biết điểm khác nhau giữa **attribute name**, **filter value**, **DN/RDN** và **tên trường API**.
- Giải thích vì sao **escape giá trị filter không làm an toàn tên thuộc tính động**.
- Dùng **allowlist mapping** để giới hạn attribute trong filter, projection, sort, compare và modify.
- Tạo truy vấn LDAP an toàn với ví dụ Python `ldap3` và Java JNDI.
- Phân biệt **LDAP injection** với **đọc/ghi sai thuộc tính do phân quyền**, dù cú pháp filter hợp lệ.
- Kiểm thử attribute lạ, attribute nhạy cảm, cú pháp option/OID và giá trị chứa ký tự đặc biệt.

## 2. Nền tảng: LDAP attribute nằm ở đâu trong filter?

Một LDAP search filter ở dạng văn bản có thể biểu diễn:

~~~text
(uid=alice)
(mail=alice@example.test)
(&(objectClass=inetOrgPerson)(uid=alice))
(|(uid=alice)(mail=alice@example.test))
~~~

Trong ví dụ thứ ba:

- `&` là phép kết hợp **AND**.
- `objectClass` và `uid` là **tên thuộc tính**.
- `inetOrgPerson` và `alice` là **giá trị so sánh**.
- Dấu ngoặc `(`, `)` và dấu `=` là **cú pháp filter**.

Tùy loại filter, LDAP còn hỗ trợ các biểu thức như equality, presence, substring, approximate, greater-or-equal và less-or-equal. Ngữ pháp chi tiết được mô tả trong LDAP search filter string representation (RFC 4515). Attribute description và schema được mô tả trong các tài liệu LDAP liên quan, trong đó có RFC 4512.

**Điểm bảo mật:** Nếu ứng dụng muốn tìm email, người dùng nên chỉ quyết định **email cần tìm**, chứ không được tùy ý biến `mail` thành một attribute khác, một fragment cú pháp, hoặc một trường nhạy cảm ngoài hợp đồng.

### 2.1. Mô hình dữ liệu đơn giản

Giả sử LDAP directory chứa entry:

~~~ldif
dn: uid=alice,ou=people,dc=example,dc=test
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.test
~~~

Một API tìm kiếm danh bạ có thể hỗ trợ lựa chọn:

| Khóa API công khai | Thuộc tính LDAP do server chọn | Mục đích |
| --- | --- | --- |
| `login` | `uid` | Tìm theo định danh đăng nhập. |
| `email` | `mail` | Tìm theo địa chỉ email. |
| `name` | `cn` | Tìm theo tên hiển thị. |

Khóa API như `email` **không nhất thiết trùng** tên attribute thật `mail`. Việc tách hai lớp giúp ứng dụng không để client biết hoặc điều khiển tùy ý schema LDAP nội bộ.

## 3. Vì sao tên thuộc tính động là một trust boundary?

Một API linh hoạt có thể nhận:

~~~json
{
  "field": "email",
  "value": "alice@example.test"
}
~~~

Thiết kế nguy hiểm là cho phép `field` trở thành **nguyên văn attribute description**:

~~~python
# KHÔNG AN TOÀN: client trực tiếp chọn vị trí thuộc tính trong filter.
attribute_from_client = payload["field"]
value_from_client = payload["value"]

ldap_filter = (
    f"({attribute_from_client}={value_from_client})"
)
~~~

Có hai vấn đề độc lập:

1. **Injection vào cú pháp LDAP:** dữ liệu thô đưa vào vị trí attribute hoặc value có thể làm hỏng hay thay đổi cấu trúc filter nếu chứa ký tự ngữ pháp.
2. **Lạm dụng trường hợp lệ:** ngay cả một tên attribute đúng cú pháp cũng có thể không thuộc tập API cho phép, ví dụ một thuộc tính cấu hình, quyền hoặc danh tính nhạy cảm.

Không phải mọi chuỗi attribute lạ đều làm filter parser hiểu thành biểu thức hợp lệ. Một giá trị sai cú pháp có thể chỉ khiến tìm kiếm thất bại. Tuy nhiên, không được dựa vào hành vi lỗi của parser làm cơ chế an toàn: ứng dụng phải **không trao quyền xây cú pháp truy vấn** cho client.

~~~mermaid
flowchart TD
    A["Client gửi field và value"] --> B{"Server kiểm soát field?"}
    B -->|"Không: chèn raw field"| C["Tên thuộc tính hoặc cấu trúc filter từ input"]
    C --> D["LDAP parser / directory search"]
    D --> E["Lỗi cú pháp, sai phạm vi hoặc injection"]
    B -->|"Có: ánh xạ allowlist"| F["Tên attribute cố định do server định nghĩa"]
    F --> G["Escape assertion value đúng RFC 4515"]
    G --> H["Lắp filter với schema cố định"]
    H --> I["Search trong base/scope/quyền được phép"]
~~~

## 4. Allowlist attribute khác escaping filter value

Đây là nội dung quan trọng nhất của bài.

**Allowlist attribute** giải quyết câu hỏi: *ứng dụng cho phép dùng những tên attribute nào trong vị trí cấu trúc?*

**Filter value escaping** giải quyết câu hỏi: *làm sao giữ dữ liệu tìm kiếm ở vai trò giá trị, thay vì có thể bị parser hiểu thành cú pháp filter?*

Hai bước phải **kết hợp**, không thay thế nhau.

| Thành phần | Ví dụ | Kiểm soát chính | Không nên làm |
| --- | --- | --- | --- |
| Tên thuộc tính | `mail`, `uid`, `cn` | Map lựa chọn API sang tập tên cố định. | Chèn trực tiếp `req.body.field` vào filter. |
| Giá trị equality | `alice@example.test` | Escape theo LDAP filter syntax hoặc API builder hỗ trợ value. | Nối raw value vào filter. |
| Giá trị substring | Chuỗi tìm kiếm có `*` | Escape text theo semantics literal; wildcard do server quyết định. | Để `*` của người dùng vô tình thành wildcard. |
| Search base DN | `ou=people,dc=example,dc=test` | Cố định base, hoặc chọn từ allowlist DN; kiểm tra quyền. | Cho client gửi tùy ý base DN. |
| RDN component | `uid=alice` | Dùng DN/RDN escaping đúng RFC 4514 hoặc API DN builder. | Dùng filter escaping để dựng DN. |
| Projection | `mail`, `cn` | Allowlist trường được phép trả về. | Dùng raw danh sách attributes từ client. |
| Sort attribute | `cn` | Allowlist trường sắp xếp/controls, giới hạn chi phí. | Dùng raw sort key của client. |
| Modify attribute | `telephoneNumber` | Allowlist riêng cho ghi + authorization. | Cho client cập nhật mọi tên attribute trong request. |

### 4.1. Escaping theo RFC 4515 dành cho assertion value

Các ký tự sau cần được escape ở ngữ cảnh filter value khi dùng string representation:

| Ký tự | Dạng escape thường dùng | Vì sao? |
| --- | --- | --- |
| `*` | `\2a` | Có vai trò wildcard/presence trong filter. |
| `(` | `\28` | Mở một nhóm biểu thức. |
| `)` | `\29` | Đóng một nhóm biểu thức. |
| `\` | `\5c` | Là ký tự escape. |
| NUL | `\00` | Không được đưa thô vào giá trị string representation. |

Thư viện có thể chọn biểu diễn escaped tương đương theo chuẩn, đặc biệt với các octet và xử lý UTF-8. Hãy dùng hàm do thư viện LDAP cung cấp, thay vì tự triển khai escape bằng vài lệnh thay chuỗi.

Ví dụ ý nghĩa:

~~~text
Input literal:   Alice (QA)*
Filter value:    Alice \28QA\29\2a
Filter equality: (cn=Alice \28QA\29\2a)
~~~

Ở đây dấu sao của người dùng phải là **dấu sao literal**, không phải ký hiệu tìm kiếm substring. Chuỗi dấu nháy đơn `'` không có cùng vai trò như trong SQL; **đừng dùng SQL escaping cho LDAP**.

### 4.2. Tại sao không áp dụng escape_filter_chars lên attribute?

Vị trí attribute description tuân theo ngữ pháp **tên thuộc tính**, không phải ngữ pháp **filter value**. Escape mọi ký tự trong tên theo cơ chế dành cho value có thể tạo tên không hợp lệ, hoặc không giới hạn được quyền tìm kiếm thuộc tính.

Ngay cả khi một tên attribute có cú pháp hợp lệ, nó **vẫn có thể bị cấm bởi hợp đồng API**. Do vậy giải pháp ưu tiên là **mapping chính xác**:

~~~python
SEARCH_ATTRIBUTES = {
    "login": "uid",
    "email": "mail",
    "name": "cn",
}

attribute = SEARCH_ATTRIBUTES.get(requested_field)
if attribute is None:
    raise ValueError("Unsupported search field")
~~~

Nếu chỉ cho phép ba lựa chọn này, client không thể tự đưa các thuộc tính khác vào filter, bất kể tên đó có khớp một regex “chỉ chữ và số” hay không.

## 5. Ví dụ Python ldap3: tìm kiếm với allowlist và escape đúng ngữ cảnh

`ldap3` là thư viện LDAP client cho Python, có hàm `escape_filter_chars` dành cho giá trị filter.

### 5.1. Hàm service an toàn

~~~python
from ldap3 import SUBTREE
from ldap3.utils.conv import escape_filter_chars

SEARCH_ATTRIBUTES = {
    "login": "uid",
    "email": "mail",
    "name": "cn",
}

# Những thuộc tính output được chủ động cho phép.
RETURN_ATTRIBUTES = ["uid", "cn", "mail"]

# Search base phải thuộc vùng mà service được phép tra cứu.
PEOPLE_BASE_DN = "ou=people,dc=example,dc=test"

def search_people(connection, requested_field, requested_value):
    if type(requested_field) is not str:
        raise ValueError("Field must be a string")
    attribute = SEARCH_ATTRIBUTES.get(requested_field)
    if attribute is None:
        raise ValueError("Unsupported search field")

    if type(requested_value) is not str:
        raise ValueError("Search value must be a string")
    if not (1 <= len(requested_value) <= 128):
        raise ValueError("Invalid value length")

    escaped_value = escape_filter_chars(requested_value)

    # attribute từ mapping cố định; escaped_value là value.
    ldap_filter = (
        f"(&(objectClass=inetOrgPerson)"
        f"({attribute}={escaped_value}))"
    )

    ok = connection.search(
        search_base=PEOPLE_BASE_DN,
        search_filter=ldap_filter,
        search_scope=SUBTREE,
        attributes=RETURN_ATTRIBUTES,
        size_limit=50,
        time_limit=5,
    )
    if not ok:
        # Nên phân biệt kết quả rỗng, timeout và lỗi LDAP
        # theo API response/result của phiên bản thư viện.
        raise RuntimeError("LDAP search failed")

    return connection.entries
~~~

**Phân tích:**

1. `requested_field` chỉ được phép là một key như `email`, không phải LDAP attribute name trực tiếp.
2. `SEARCH_ATTRIBUTES` ánh xạ sang `mail`/`uid`/`cn` là các chuỗi **do code ứng dụng định nghĩa**.
3. `requested_value` được kiểm tra kiểu và chiều dài trước khi escape.
4. `escape_filter_chars` bảo vệ giá trị theo ngữ pháp filter, không dùng để bảo vệ tên attribute.
5. `PEOPLE_BASE_DN` cố định; ứng dụng không để client tự đổi phạm vi tìm kiếm.
6. `RETURN_ATTRIBUTES` là danh sách output cố định; client không thể yêu cầu trường bí mật.
7. `size_limit` và `time_limit` hỗ trợ kiểm soát tài nguyên, nhưng không thay cho hạn chế quyền.

Lưu ý về `ldap3`: giá trị boolean trả về, `connection.result`, exception và kết quả `connection.entries` có thể khác tùy chiến lược client, quyền và chính sách server. Ví dụ minh họa kỹ thuật xây filter; trong ứng dụng thực cần xử lý **không tìm thấy entry** khác với **LDAP operation failure**, giới hạn dữ liệu trả về và quản lý vòng đời kết nối.

### 5.2. So sánh anti-pattern

~~~python
# SAI: escaped_value có thể đã an toàn, nhưng raw_attr vẫn
# do client quyết định vị trí thuộc tính.
raw_attr = payload["field"]
safe_value = escape_filter_chars(payload["value"])
ldap_filter = f"({raw_attr}={safe_value})"
~~~

Đoạn trên vẫn để client chọn **ngữ pháp hoặc một trường ngoài quyền**, vì chỉ `value` được escape. Không thể coi một filter an toàn chỉ từ việc nhìn thấy `escape_filter_chars` ở đâu đó trong code path.

### 5.3. Không nên sửa bằng một regex cú pháp duy nhất

Ví dụ kiểm tra:

~~~python
# Chỉ minh họa loại kiểm tra KHÔNG ĐỦ:
# re.fullmatch(r"[A-Za-z][A-Za-z0-9-]*", raw_attr)
~~~

Một tên được regex chấp nhận như `userPassword` hoặc `memberOf` vẫn có thể không được API cho phép tìm kiếm. Ngoài ra, LDAP schema có **OID**, alias và option; regex tự viết vừa có thể không khớp ngữ pháp thực tế, vừa không giải quyết authorization. **Allowlist theo nghiệp vụ** mới là tiêu chí quyết định.

## 6. Java JNDI: filter arguments và attribute allowlist

Trong Java JNDI, `DirContext.search` có overload cho phép truyền **filter expression có placeholder** và **filter arguments**:

~~~java
NamingEnumeration<SearchResult> search(
    String name,
    String filterExpr,
    Object[] filterArgs,
    SearchControls cons
)
~~~

Ví dụ với những lựa chọn đã được giới hạn:

~~~java
import java.util.Map;
import javax.naming.NamingEnumeration;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public class PeopleSearch {
    private static final Map<String, String> FIELDS = Map.of(
        "login", "uid",
        "email", "mail",
        "name", "cn"
    );

    public static NamingEnumeration<SearchResult> search(
            DirContext context,
            String selectedField,
            String value
    ) throws Exception {
        String ldapAttribute = FIELDS.get(selectedField);
        if (ldapAttribute == null) {
            throw new IllegalArgumentException("Invalid field");
        }
        if (value == null || value.isEmpty() || value.length() > 128) {
            throw new IllegalArgumentException("Invalid value");
        }

        String filter =
            "(&(objectClass=inetOrgPerson)(" +
            ldapAttribute + "={0}))";

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(
            new String[] {"uid", "cn", "mail"}
        );
        controls.setCountLimit(50);
        controls.setTimeLimit(5000);

        return context.search(
            "ou=people,dc=example,dc=test",
            filter,
            new Object[] {value},
            controls
        );
    }
}
~~~

Trong JNDI search overload này, `{0}` là placeholder cho **giá trị filter argument**; thư viện chịu trách nhiệm biểu diễn giá trị khi tạo filter. Tên thuộc tính vẫn phải được chọn qua `FIELDS`; **không có lý do để giả định filter argument placeholder có thể thay tên attribute**.

### 6.1. Những điều ví dụ Java chưa thay thế

- `DirContext` phải được tạo với kết nối và **cơ chế xác thực** thích hợp, qua TLS khi vận chuyển credentials hoặc dữ liệu nhạy cảm.
- Caller phải có quyền truy vấn và xem những entry/attribute được trả về.
- `NamingEnumeration` cần được xử lý và đóng đúng API sau khi sử dụng.
- Khi xác định DN, referral, search scope và trang kết quả, phải theo chính sách của hệ thống LDAP thực tế.
- Cần quản lý error handling để không tiết lộ DN nội bộ hoặc thông tin xác thực trong HTTP response.

## 7. Một allowlist cho mọi thao tác là chưa đủ

**Quyền tìm kiếm theo thuộc tính**, **quyền đọc giá trị trả về** và **quyền sửa thuộc tính** có thể khác nhau.

Ví dụ:

| Thao tác | Có thể cho phép | Thường cần hạn chế |
| --- | --- | --- |
| Tìm user theo field | `uid`, `mail`, `cn` | Field nhạy cảm hoặc không cần cho API. |
| Trả về profile | `uid`, `cn`, `mail` | `userPassword`, secrets, thuộc tính cấu hình nội bộ. |
| Sắp xếp | `cn`, `uid` | Attribute tính toán đắt đỏ, nội bộ hoặc không hỗ trợ sort. |
| Cập nhật profile | `displayName`, `telephoneNumber` theo role | `memberOf`, `userPassword`, `objectClass` hoặc quyền tài khoản nếu không được cấp. |
| Điều kiện phân quyền | Các thuộc tính nhóm/role được policy engine kiểm chứng | Dữ liệu raw hoặc nhóm do client tự khai. |

Không nên tạo một allowlist chung chứa mọi attribute từng xuất hiện trong hệ thống rồi cho tất cả endpoint tìm, trả về và cập nhật chúng. Thiết kế các **allowlist theo thao tác, role và nghiệp vụ**; kiểm tra server-side authorization độc lập với khả năng hợp lệ của tên thuộc tính.

### 7.1. Projection cũng là một ranh giới dữ liệu

Ở LDAP search API, đối số `attributes` hoặc `SearchControls.setReturningAttributes(...)` quyết định **tên những thuộc tính được yêu cầu trả về**.

~~~python
# KHÔNG AN TOÀN về phạm vi dữ liệu nếu raw danh sách từ client
# được chuyển tiếp mà không kiểm tra.
requested_attrs = payload["attributes"]
connection.search(
    search_base=PEOPLE_BASE_DN,
    search_filter="(objectClass=inetOrgPerson)",
    attributes=requested_attrs,
)
~~~

Giải pháp là ánh xạ các tên công khai thành tên LDAP được phép:

~~~python
PUBLIC_PROFILE_FIELDS = {
    "login": "uid",
    "name": "cn",
    "email": "mail",
}

def make_projection(requested_keys):
    if type(requested_keys) is not list or len(requested_keys) > 10:
        raise ValueError("Invalid attribute selection")
    if any(type(key) is not str for key in requested_keys):
        raise ValueError("Invalid attribute type")

    unknown = set(requested_keys) - set(PUBLIC_PROFILE_FIELDS)
    if unknown:
        raise ValueError("Unsupported output field")

    # Không nhận raw LDAP attribute name từ client.
    return [PUBLIC_PROFILE_FIELDS[key] for key in requested_keys]
~~~

API thực tế có thể luôn trả về một tập cố định, đơn giản hơn việc cho client tùy chọn. Nếu client không cần chọn attributes thì **không cung cấp tùy chọn** là giải pháp dễ kiểm soát hơn.

### 7.2. Không dùng yêu cầu trả về “tất cả attributes” một cách vô thức

Một số client/server cho phép các cú pháp hoặc giá trị đặc biệt để yêu cầu nhiều thuộc tính. Việc đó có thể hữu ích cho công cụ quản trị nhưng không phù hợp API công khai mặc định. Cần quản lý cả **user attributes** và **operational attributes** theo chính sách server, tránh lấy nhiều hơn dữ liệu được phép tiết lộ. Không suy rằng “LDAP server sẽ chặn nên ứng dụng không cần giới hạn projection”.

## 8. Sort key và tìm kiếm nâng cao

Nếu UI cho phép người dùng sắp xếp danh bạ theo tên hoặc email, cần dùng allowlist riêng cho các khóa sắp xếp:

~~~python
SORT_ATTRIBUTES = {
    "name": "cn",
    "email": "mail",
    "login": "uid",
}

sort_attribute = SORT_ATTRIBUTES.get(requested_sort)
if sort_attribute is None:
    raise ValueError("Unsupported sort")
~~~

Tùy server và thư viện LDAP, việc sắp xếp có thể diễn ra:

- Phía ứng dụng sau khi nhận một tập kết quả đã giới hạn.
- Qua LDAP **server-side sorting control**, nếu được server hỗ trợ và caller có quyền.
- Bằng một API tìm kiếm khác có mô hình index/phân trang rõ ràng.

Trong mọi trường hợp, **attribute dùng để sắp xếp** cũng phải được chọn từ tập được phép. Đồng thời giới hạn số lượng kết quả, kiểu dữ liệu và chi phí tìm kiếm. Cố định tên attribute chưa đủ nếu cho phép truy vấn một subtree rất rộng không có size/time limit.

### 8.1. Tìm kiếm substring có chủ đích

Nếu sản phẩm cần chức năng “tên chứa từ khóa”, wildcard `*` có thể là **cú pháp do server quyết định**:

~~~python
def build_contains_cn_filter(text):
    if type(text) is not str or not (1 <= len(text) <= 64):
        raise ValueError("Invalid text")
    escaped = escape_filter_chars(text)
    return f"(cn=*{escaped}*)"
~~~

Trong filter này:

- Hai dấu `*` ngoài cùng là **wildcard do server thêm có chủ đích**.
- Dấu `*` trong `text` của người dùng đã được escape thành literal.
- Attribute `cn` là hằng số do server viết.
- Cần tính tới hiệu năng; tìm substring không có index phù hợp có thể tốn tài nguyên.

Nếu sản phẩm chỉ cho phép exact match, không thêm wildcard. **Giữ ngữ nghĩa tìm kiếm theo hợp đồng**, không để người dùng vô tình kiểm soát loại so khớp.

## 9. Allowlist khi cập nhật LDAP attribute

LDAP `ModifyRequest` chứa một tập **thao tác cập nhật** trên các attribute. Nếu một API nhận tùy ý tên attribute và giá trị, người gọi có thể cố sửa dữ liệu ngoài quyền, ngay cả khi không làm parser thay đổi ngữ pháp filter.

Ví dụ anti-pattern:

~~~python
# KHÔNG AN TOÀN về quyền cập nhật:
# name/value được chuyển nguyên từ client vào modify operation.
connection.modify(
    entry_dn,
    {payload["attribute"]: [(MODIFY_REPLACE, [payload["value"]])]},
)
~~~

Một thiết kế tốt hơn:

~~~python
from ldap3 import MODIFY_REPLACE

EDITABLE_ATTRIBUTES = {
    "display_name": "displayName",
    "phone": "telephoneNumber",
}

def modify_profile_field(connection, entry_dn, field, new_value,
                         authenticated_actor):
    ldap_attribute = EDITABLE_ATTRIBUTES.get(field)
    if ldap_attribute is None:
        raise ValueError("Unsupported editable field")
    if type(new_value) is not str or not (1 <= len(new_value) <= 100):
        raise ValueError("Invalid field value")

    # Hàm kiểm tra quyền minh họa: phải triển khai trong service.
    if not actor_can_edit(authenticated_actor, entry_dn, field):
        raise PermissionError("Not authorized")

    return connection.modify(
        entry_dn,
        {ldap_attribute: [(MODIFY_REPLACE, [new_value])]},
    )
~~~

**Phải xác minh DN đích** thuộc tài nguyên mà actor được phép sửa, không chỉ kiểm tra field. `entry_dn` nên được resolve từ identity/database đáng tin và kiểm chứng quyền với entry thực tế; không tin một DN raw mà client đưa tới.

Các attribute chứa credential, membership, role hoặc policy thường cần **luồng cập nhật riêng** với quyền và quy trình kiểm soát tương ứng. **Allowlist không thay thế quyền của directory server**: service account LDAP vẫn nên có ACL tối thiểu cho các thao tác đọc/ghi được phép.

## 10. LDAP schema, alias, OID và attribute options

LDAP có hệ thống schema để mô tả attribute type. Một **attribute description** có thể dựa trên tên mô tả hoặc **numeric OID**, và trong một số ngữ cảnh có thêm **option** (ví dụ liên quan ngôn ngữ hoặc cách truyền giá trị). Nhiều schema hỗ trợ alias cho cùng attribute type.

Các vấn đề cần chú ý:

1. **Tên attribute đúng cú pháp không đồng nghĩa hợp lệ về nghiệp vụ.** Một attribute có thể tồn tại trong directory nhưng không được API này cho phép.
2. **OID và alias** có thể là cách gọi khác cho một attribute type; nếu API để client nhập tên raw rồi chỉ so khớp cú pháp, có thể bỏ sót mục tiêu chính sách.
3. **Chữ hoa/chữ thường** trong LDAP attribute description thường không mang ý nghĩa phân biệt, nhưng ứng dụng không nên dựa vào các phép normalize tự chế để hợp thức hóa một tên raw không có trong hợp đồng.
4. **Attribute options** như `;lang-en` hoặc `;binary` có ngữ nghĩa tùy loại attribute/schema/server. Không cho client ghép tùy ý option sau một tên đã cho phép.
5. **Schema drift** có thể khiến những attribute khác nhau giữa LDAP server, Active Directory hoặc phiên bản schema. Mapping cần được xác minh trên hệ directory đang dùng.

Ví dụ, nếu API public chỉ có `email` và `name`, hãy map trực tiếp sang các **chuỗi canonical ổn định**:

~~~python
SEARCH_ATTRIBUTES = {
    "email": "mail",
    "name": "cn",
}
~~~

Không có lý do cần cho client gửi `mail;lang-en` hoặc OID thay thế chỉ để tìm email, trừ khi đó là yêu cầu nghiệp vụ đã được định nghĩa và cấp quyền riêng. Với server có alias hoặc option cần hỗ trợ, hãy **liệt kê cụ thể từng lựa chọn** trong mapping thay vì mở rộng tùy ý.

### 10.1. Regex hợp lệ cú pháp không thay cho allowlist

Một đoạn code có thể dùng regex để kiểm tra tên attribute theo một tập ký tự trông hợp lệ. Nhưng:

- Có thể loại nhầm OID hoặc option hợp lệ trong schema.
- Có thể chấp nhận một tên attr hoàn toàn không được chức năng cho phép.
- Không kiểm tra được attribute thuộc trường nhạy cảm hay thuộc quyền role nào.
- Không xác minh được liệu attribute có thể được dùng trong filter, sort hoặc modify với semantics mong muốn.

**Schema validation** trả lời “có dùng được ở LDAP không?”; **application allowlist và authorization** trả lời “chức năng/người gọi này có được phép dùng không?”. Cần cả hai khi xây API phức tạp.

## 11. DN/RDN escaping khác với filter escaping

Ngoài tìm kiếm filter, LDAP dùng **DN** để định danh entry. Ví dụ:

~~~text
uid=alice,ou=people,dc=example,dc=test
~~~

Nếu ứng dụng cần xây **RDN** từ một phần giá trị, phải dùng cơ chế escape đúng ngữ pháp **LDAP DN/RDN (RFC 4514)** hoặc API DN builder của thư viện. **Không dùng hàm escape cho filter value để tạo DN**.

| Ngữ cảnh | Ví dụ | Cách xử lý |
| --- | --- | --- |
| LDAP filter assertion value | `(uid=...)` | Filter value escaping theo RFC 4515. |
| LDAP filter attribute description | Phần `uid` trong `(uid=alice)` | Application allowlist cho attribute. |
| LDAP DN/RDN | `uid=alice,ou=people,...` | DN/RDN escaping/builder theo RFC 4514; kiểm tra base và quyền. |
| SQL sau khi đọc LDAP data | Trường LDAP được đưa vào SQL query | SQL parameter binding. |
| HTML render kết quả LDAP | `cn` hoặc `mail` hiển thị trên website | Contextual output encoding hoặc DOM text API. |

Ví dụ một mã xử lý DN không đúng:

~~~python
# SAI: escape filter không bảo vệ ngữ pháp DN/RDN.
unsafe_rdn = "uid=" + escape_filter_chars(user_supplied_uid)
~~~

Thay vào đó, ưu tiên **tìm entry bằng filter có parameter/escaping** và dùng **DN do directory trả về**, sau đó kiểm tra DN đó thuộc base và tài nguyên được phép. Khi buộc phải dựng DN mới, dùng hàm DN/RDN builder được tài liệu thư viện khuyến nghị và kiểm tra input theo hợp đồng.

## 12. Scope, base DN và LDAP ACL là lớp bảo vệ độc lập

Giả sử ứng dụng chỉ được tra cứu danh bạ nhân viên trong:

~~~text
ou=people,dc=example,dc=test
~~~

Một người có thể thử tìm trong `ou=admins`, `ou=serviceAccounts` hoặc rộng hơn cả domain nếu API nhận raw base DN. Dù **attribute và value đều an toàn về cú pháp**, mở rộng search base vẫn có thể làm lộ dữ liệu ngoài chức năng.

Các biện pháp:

- Cố định **search base** hoặc chọn từ một tập base DN do server định nghĩa.
- Chọn `BASE`, `LEVEL` hay `SUBTREE` theo đúng yêu cầu nghiệp vụ; chỉ dùng subtree khi cần.
- Áp dụng ACL của directory server, phân quyền application-level và identity của caller.
- Giới hạn số kết quả/độ dài thời gian query, phân trang khi phù hợp.
- Dùng TLS cho kết nối chứa credentials hoặc dữ liệu nhạy cảm và bảo vệ credential của bind account.
- Không giả định rằng một entry đọc được bằng tài khoản service là entry mà **người dùng HTTP** được quyền xem.

**Least privilege** hỗ trợ giới hạn hậu quả nếu còn lỗi injection hoặc lỗ hổng nghiệp vụ. Nhưng một bind account chỉ có quyền đọc vẫn có thể làm lộ những entry/attribute được account đó nhìn thấy. Phải giới hạn projection và authorization tại service.

## 13. Xác thực và kiểm tra quyền: một search filter đúng chưa đủ

LDAP thường được dùng cho xác thực, tra cứu tài khoản và membership. Nếu một service xây filter theo tên đăng nhập:

~~~text
(&(objectClass=inetOrgPerson)(uid=<user-input>))
~~~

Nên:

1. Giữ `uid` là tên attribute **cố định do server xác định**.
2. Escape `user-input` theo filter value grammar hoặc dùng API builder chuyên dụng.
3. Giới hạn base DN, scope và số entry được phép khớp; xử lý không tìm thấy hoặc trùng tên đúng chính sách.
4. Kiểm tra chứng thực bằng cơ chế thích hợp, không coi chỉ “tìm thấy entry” là đã xác thực.
5. Sau khi xác thực, kiểm tra **authorization** độc lập theo role/group/tenant và chính sách ứng dụng.

**Không dùng tên attribute hay nhóm raw do người dùng khai để quyết định đặc quyền.** Nếu ứng dụng tra cứu membership, cách giải thích `memberOf` hoặc các nhóm lồng nhau tùy directory; cần chính sách rõ và kiểm thử, không chỉ ghép một filter rồi quyết định quyền từ một string.

### 13.1. Một ví dụ sai ngữ cảnh

~~~python
# Query có thể đúng cú pháp nhưng vẫn sai quyền nghiệp vụ:
attribute = "mail"
value = escape_filter_chars(requested_email)
ldap_filter = f"({attribute}={value})"

# Không đồng nghĩa user HTTP được xem mọi entry khớp email.
~~~

Cấu trúc LDAP an toàn chỉ giải quyết **một lớp injection**. Cần hạn chế dữ liệu trả về và actor được phép tra cứu thông tin đó.

## 14. Dữ liệu được lưu hoặc đi qua nhiều hệ thống vẫn chưa đáng tin mặc định

Một attribute value có thể đến từ:

- HTTP request, user profile hoặc SSO claim;
- database hoặc cache;
- event/queue xử lý đồng bộ hóa user;
- log hoặc báo cáo cũ;
- import LDAP/CSV;
- kết quả tra cứu từ một LDAP directory khác.

Nếu service đọc tên field từ cấu hình bên ngoài hoặc một record trong database rồi dùng làm **LDAP attribute name**, nó vẫn cần allowlist. Đó có thể là **second-order injection hoặc lỗi vượt phạm vi truy vấn** tùy điểm sink.

~~~python
# KHÔNG AN TOÀN: cấu hình/record bên ngoài chọn attribute trực tiếp.
ldap_filter = f"({stored_record['lookup_attr']}={escaped_value})"
~~~

An toàn hơn: lưu một **khóa nghiệp vụ** như `email`, sau đó map lại theo allowlist hiện tại trước khi dùng:

~~~python
lookup_key = stored_record["lookup_kind"]
attribute = SEARCH_ATTRIBUTES.get(lookup_key)
if attribute is None:
    raise ValueError("Unsupported stored lookup type")
~~~

Việc record đã nằm trong database hoặc được gửi từ service nội bộ **không biến nó thành SQL/LDAP/HTML syntax tin cậy**. Mỗi nơi diễn giải lại dữ liệu cần lớp kiểm soát đúng ngữ cảnh.

## 15. Phân biệt LDAP injection với các lỗi liên quan

| Tình huống | Bản chất | Cách phòng vệ |
| --- | --- | --- |
| Raw value làm biến đổi filter | **LDAP filter injection** | Escape/filter builder cho assertion value. |
| Raw attribute name/chunk được nối vào filter | **Injection vào cấu trúc filter** hoặc truy vấn ngoài hợp đồng | Attribute allowlist; tránh raw fragment. |
| Attribute hợp lệ nhưng nhạy cảm được dùng để tra cứu | **Lỗi phạm vi dữ liệu/quyền**; không nhất thiết injection | Allowlist theo chức năng và authorization. |
| Client tự chọn base DN ngoài phạm vi | **Broken access control/scope abuse** | Base allowlist, ACL, xác minh DN. |
| Input được dùng để dựng DN sai cách | **DN injection hoặc DN parsing mismatch** | DN/RDN builder và kiểm soát base. |
| Update một field không được cấp quyền | **Broken field-level authorization** | Allowlist ghi riêng + ACL. |
| Giá trị từ LDAP được render thành HTML | **XSS** ở output sink | Contextual output encoding/DOM text API. |
| Giá trị LDAP đưa vào SQL query động | **SQL injection** ở SQL sink | Parameterized SQL API. |
| Nội dung LDAP được LLM đọc như lệnh | **Prompt injection** trong workflow AI | Phân cấp chỉ dẫn và kiểm soát tool. |

**Cùng một giá trị có thể an toàn ở filter LDAP nhưng không an toàn khi chuyển sang interpreter khác**. Không áp dụng duy nhất một hàm escape cho toàn hệ thống.

## 16. Phòng thủ nhiều lớp cho LDAP search và modify

| Lớp | Biện pháp | Ý nghĩa |
| --- | --- | --- |
| Thiết kế API | API chỉ nhận business key `email`, `login`, `name` | Không cho client nhập LDAP filter/attribute raw. |
| Schema/type validation | Field là enum, value là string phù hợp, giới hạn độ dài | Chặn dữ liệu sai hợp đồng. |
| Attribute allowlist | Map khóa nghiệp vụ sang attribute canonical cố định | Giữ phần cấu trúc do server kiểm soát. |
| Filter value escaping/builder | Escape `*`, `(`, `)`, `\`, NUL | Giữ assertion value là literal. |
| Search scope/limits | Base DN, scope, size/time limit hợp lý | Hạn chế miền dữ liệu và tài nguyên. |
| LDAP ACL/least privilege | Bind account với quyền đọc/ghi tối thiểu | Giảm tác động khi còn lỗi. |
| Application authorization | Kiểm tra actor, target, field, action | Ngăn lộ hoặc sửa entry ngoài quyền. |
| Audit/monitoring | Theo dõi search rộng, modify nhạy cảm, lỗi lọc | Hỗ trợ phát hiện/điều tra. |
| Tests | Kiểm tra attribute lạ, value đặc biệt, quyền chéo phạm vi | Ngăn regression và xác minh bất biến. |

**WAF hoặc blacklist ký tự chỉ là lớp phụ.** Một LDAP query có thể được tạo bởi worker nội bộ hoặc nhận dữ liệu đã lưu, không đi qua WAF. Kiểm soát quan trọng nhất nằm tại **điểm dựng filter, projection, sort, modify và kiểm tra quyền**.

## 17. Case study: API danh bạ có chọn trường tìm kiếm

Một endpoint cho phép tìm nhân viên theo email hoặc login:

~~~http
GET /directory/search?field=email&value=alice%40example.test
~~~

Các bước hợp lý:

1. HTTP framework parse query string, cung cấp `field` và `value` dưới dạng dữ liệu.
2. Schema yêu cầu `field` thuộc `email`/`login`/`name`; `value` là string có giới hạn.
3. Map `field=email` thành `mail` bằng allowlist.
4. Escape `value` theo ngữ pháp filter assertion value.
5. Dựng filter với `objectClass=inetOrgPerson` cố định và điều kiện `mail`.
6. Search dưới `ou=people,dc=example,dc=test`, giới hạn số kết quả và thời gian.
7. Trả về chỉ `uid`, `cn`, `mail` nếu actor được quyền xem.
8. Render vào HTML bằng text API/contextual encoding; không coi dữ liệu LDAP là HTML an toàn.

| Dữ liệu thử | Xử lý mong muốn |
| --- | --- |
| `field=email` | Chọn `mail` do server định nghĩa. |
| `field=name` | Chọn `cn` do server định nghĩa. |
| `field=userPassword` | Từ chối dù attribute có thể tồn tại trong schema. |
| `field=mail;lang-en` | Từ chối nếu không có lựa chọn nghiệp vụ riêng cho option này. |
| `field=1.2.3.4` | Từ chối nếu OID đó không được allowlist. |
| `value=Alice (QA)*` | Escape thành literal; không biến dấu `*` thành wildcard ngoài ý muốn. |
| `value` là object/array | Từ chối vì API yêu cầu string. |
| Client chọn base DN khác | Không cho phép thay search base từ raw input. |

### 17.1. Tính đúng đắn và tính an toàn phải cùng tồn tại

Một tên hợp lệ có thể chứa dấu ngoặc hoặc dấu sao. Loại bỏ toàn bộ ký tự đặc biệt sẽ làm hỏng dữ liệu và tạo trải nghiệm sai. Hãy **giữ dữ liệu hợp lệ**, escape nó khi đưa vào LDAP filter và xác định rõ tìm kiếm exact hay substring. Ngược lại, một tên attribute đúng ngữ pháp nhưng nằm ngoài mục đích API cần bị từ chối.

## 18. Kiểm thử allowlist LDAP attribute

Kiểm thử trong môi trường directory thử nghiệm được phép, với entry giả lập, bind account ít quyền và dữ liệu không nhạy cảm. Mục tiêu là chứng minh **người dùng không điều khiển attribute ngoài allowlist**, value không đổi cấu trúc filter, và query không vượt quyền.

| Ca thử | Đầu vào | Bất biến cần kiểm tra |
| --- | --- | --- |
| Field hợp lệ | `email` | Filter dùng attribute `mail` cố định. |
| Field không tồn tại | `unknown` | API từ chối trước khi gọi directory. |
| Field nhạy cảm | `userPassword` | Không xuất hiện trong filter/projection/modify. |
| Field có ngữ pháp filter | Chuỗi chứa dấu ngoặc/toán tử | Không được nối vào filter. |
| Field có ký tự hoa khác | `EMAIL` | Chấp nhận/từ chối theo schema API đã công bố; không tự mở rộng quyền. |
| Field là OID/alias/option | OID, `mail;lang-en` | Chỉ dùng nếu mapping đã quy định cụ thể. |
| Value chứa `*` | `A*B` | Khi exact match, dấu sao được escape literal. |
| Value chứa `(`, `)`, `\` | Chuỗi hợp lệ | Filter không đổi cấu trúc, không vỡ parser. |
| Value rỗng/đại lượng lớn | Empty hoặc vượt giới hạn | Xử lý theo hợp đồng, tránh search toàn bộ. |
| Projection raw field | `memberOf` hoặc field nhạy cảm | Không bị lộ nếu không thuộc output allowlist. |
| Sort lạ | `password` hoặc attribute ngoài scope | Từ chối, không dùng control với raw attr. |
| Modify field lạ | `memberOf` từ endpoint đổi profile | Không cập nhật; kiểm tra quyền ghi độc lập. |
| Search base ngoài phạm vi | DN của nhánh admin | Không mở rộng search từ raw input. |
| Dữ liệu đã lưu | Lookup key đến từ queue/DB | Map lại allowlist ở sink LDAP mới. |
| Directory error | Bind thất bại, timeout | Phản hồi an toàn; không lộ bind credentials. |

### 18.1. Unit test không cần kết nối LDAP thật

Có thể tách chức năng dựng filter ra khỏi hàm thực hiện network query. Ví dụ:

~~~python
from ldap3.utils.conv import escape_filter_chars

FIELDS = {"email": "mail", "login": "uid"}

def build_safe_filter(field, value):
    if type(field) is not str or field not in FIELDS:
        raise ValueError("Unsupported field")
    if type(value) is not str or not (1 <= len(value) <= 128):
        raise ValueError("Invalid value")
    return f"({FIELDS[field]}={escape_filter_chars(value)})"
~~~

Một số assertion minh họa:

~~~python
def test_attribute_allowlist():
    assert build_safe_filter("email", "a@example.test") == (
        "(mail=a@example.test)"
    )

    # Input là value string, không phải wildcard LDAP.
    assert build_safe_filter("login", "a*b") == r"(uid=a\2ab)"

    for rejected in ("userPassword", "mail;binary", "unknown"):
        try:
            build_safe_filter(rejected, "alice")
            raise AssertionError("Invalid attribute was allowed")
        except ValueError:
            pass
~~~

Trong test thật, cân nhắc thêm framework assertion và integration test với directory đã cấu hình đúng schema. Unit test trên chuỗi không chứng minh quyền LDAP server đã được triển khai đúng.

### 18.2. Integration test và side effects

~~~text
Arrange:
  - Tạo ou=people và ou=admins trong test directory.
  - Tạo user thường với mail, uid, cn và một entry admin khác.
  - Tạo service bind identity chỉ có ACL theo yêu cầu API.
Act:
  - Search email hợp lệ có ký tự đặc biệt.
  - Search field ngoài allowlist.
  - Cố xem hoặc sửa field nhạy cảm qua endpoint thông thường.
  - Thử chọn base DN ngoài nhánh people.
Assert:
  - Attribute được dùng đúng mapping, filter giữ cấu trúc.
  - Input bị từ chối không gây LDAP search/modify ngoài dự kiến.
  - Entry admin không bị đọc/ghi trái quyền.
  - Giá trị hợp lệ được trả về đúng, không bị phá vì blacklist.
  - Audit và kết quả tìm kiếm phản ánh đúng actor/target.
~~~

**Không chỉ kiểm tra HTTP status.** Một endpoint có thể trả lỗi nhưng đã gọi directory hoặc cập nhật entry trước khi từ chối. Test phải đo **các lời gọi LDAP thực tế và trạng thái dữ liệu sau yêu cầu**.

## 19. Code review: điểm nào cần tìm?

Tìm các nơi ứng dụng nhận **tên attribute hoặc cấu trúc filter** từ bên ngoài:

~~~text
HTTP field / report config / message / DB row
              |
              v
      parse + schema validate
              |
              v
       map allowlisted field
              |
              +------> filter attribute
              +------> output projection
              +------> sort attribute
              +------> modify attribute
              |
              v
       directory + ACL / scope
~~~

Câu hỏi review quan trọng:

1. API có chấp nhận nguyên **LDAP filter string**, tên attribute, search base hay DN từ client?
2. Nếu có field động, nó đã được **map qua hằng số server-side** theo chức năng chưa?
3. Giá trị filter đã được escape theo RFC 4515 hoặc chuyển vào builder đúng cách chưa?
4. Có nhầm **DN escaping** với **filter escaping** không?
5. Projection, sort và modify có allowlist riêng, đúng role không?
6. Có code dùng raw attribute để tìm group/role rồi trực tiếp quyết định authorization không?
7. LDAP bind account có quyền vượt quá chức năng này không?
8. Search base, scope, size limit, time limit và paging có hợp đồng rõ ràng không?
9. Alias, OID, option hoặc khác biệt schema có khiến mapping sai nghĩa không?
10. Dữ liệu từ DB/queue/config có bị dùng lại như tên attribute mà không qua mapping?
11. Có log giá trị nhạy cảm hoặc render log không encode an toàn không?
12. Có regression test cho input hợp lệ chứa ký tự đặc biệt và attribute nhạy cảm bị từ chối không?

## 20. Những hiểu nhầm thường gặp

**“Escaped value rồi nên toàn bộ filter an toàn.”** Không. Attribute, base DN, scope và fragment khác có thể vẫn do input chưa tin cậy điều khiển.

**“Tên attribute đúng regex là có thể cho phép.”** Không. Regex chỉ phản ánh một phần cú pháp; không biết chức năng này được đọc/ghi field nào.

**“Đã có LDAP ACL nên không cần kiểm tra attribute tại API.”** ACL giảm phạm vi đọc/ghi, nhưng service account vẫn có thể thấy nhiều dữ liệu hơn người dùng HTTP. Cần application-level policy và output allowlist.

**“Cấm mọi dấu sao sẽ chống injection.”** Dấu sao có thể là dữ liệu hợp lệ. Escape `*` trong value khi exact search; chỉ dùng wildcard do ứng dụng chủ đích thêm vào.

**“Dùng SQL escaping cho LDAP cũng đủ.”** Không. SQL, LDAP filter và LDAP DN có ngữ pháp và cách escape khác nhau.

**“Đặt tên field giống attribute trong directory giúp API linh hoạt hơn.”** Nó làm client gắn chặt với schema nội bộ và dễ mở rộng quyền ngoài hợp đồng. Ánh xạ business key → attribute thường an toàn hơn.

**“Chỉ filter mới cần allowlist.”** Projection, sort và modify cũng sử dụng attribute names và có ảnh hưởng tới dữ liệu/quyền.

**“Tên OID hoặc alias hợp lệ chắc chắn tương đương một key công khai.”** Không. Phải có mapping và chính sách rõ ràng; không chấp nhận raw OID/option nếu không được định nghĩa.

**“Tài khoản bind chỉ đọc nên không có rủi ro.”** Vẫn có nguy cơ đọc dữ liệu nhạy cảm hoặc tìm kiếm quá rộng; cần hạn chế scope, projection và authorization.

**“Dữ liệu đến từ service nội bộ có thể dùng làm LDAP filter syntax.”** Không mặc định. Dữ liệu từ cache, event, queue và DB có thể bắt nguồn từ client hoặc cấu hình có thể thay đổi; vẫn cần allowlist tại sink.

## 21. Checklist triển khai

1. **API contract:** Có dùng business key cho lựa chọn field thay vì nhận raw attribute?
2. **Allowlist filter:** Tên attribute trong search filter là hằng số/mapping có giới hạn?
3. **Escaping value:** Assertion value được escape theo ngữ pháp LDAP filter?
4. **Search semantics:** Exact/substring/presence đã được định nghĩa rõ?
5. **DN handling:** Search base cố định; RDN được build/escape bằng API đúng loại?
6. **Projection:** Chỉ yêu cầu và trả những attribute được phép?
7. **Sort/controls:** Các sort keys, match rules hoặc controls động đều được giới hạn?
8. **Modify:** Allowlist trường ghi riêng và kiểm tra actor/entry/field/action?
9. **Schema:** OID, alias, option và thay đổi directory schema được xử lý rõ ràng?
10. **Authorization:** Caller có quyền với entry và thuộc tính được dùng?
11. **Least privilege:** LDAP bind identity, network transport và secrets được bảo vệ?
12. **Resources:** Search scope, size/time limit và pagination phù hợp?
13. **Second-order:** Config/DB/queue có được map lại trước khi dùng thành attribute?
14. **Tests:** Đã test field lạ/nhạy cảm, value đặc biệt, base ngoài phạm vi và LDAP side effect?
15. **Monitoring:** Có audit lỗi search/modify với log an toàn, không tiết lộ credentials?

## 22. Câu hỏi ôn tập

**Câu 1.** Vì sao `escape_filter_chars(value)` không bảo vệ được một `attribute` do client cung cấp tùy ý?

**Trả lời:** Hàm này dùng cho **assertion value** theo ngữ pháp LDAP filter, không quyết định tên attribute nào được phép trong **cấu trúc filter**. Attribute phải được chọn từ allowlist ứng dụng.

**Câu 2.** Nếu input là `field=userPassword` và tên đó đúng cú pháp LDAP, API tra cứu email nên xử lý thế nào?

**Trả lời:** Từ chối vì không thuộc mapping được phép của chức năng. Một tên hợp lệ về cú pháp hoặc tồn tại trong schema vẫn có thể là trường nhạy cảm ngoài quyền.

**Câu 3.** Dấu `*` trong tên `Alice*QA` phải được xử lý thế nào khi API yêu cầu exact match?

**Trả lời:** Escape thành giá trị literal theo RFC 4515; không được để nó thành wildcard. Nếu API hỗ trợ substring, wildcard phải do **ứng dụng thêm có chủ đích**.

**Câu 4.** Có thể dùng filter escaping để ghép `uid=<input>,ou=people,...` thành DN không?

**Trả lời:** Không. DN/RDN theo ngữ pháp RFC 4514 khác filter RFC 4515. Hãy dùng DN builder/escaper phù hợp hoặc lấy DN đã được directory trả về, đồng thời kiểm tra quyền.

**Câu 5.** Vì sao cần allowlist riêng cho search, projection và modify?

**Trả lời:** Quyền lọc theo một field không đồng nghĩa quyền đọc giá trị field đó hoặc sửa field đó. Mỗi thao tác có phạm vi nghiệp vụ, quyền và hậu quả khác nhau.

**Câu 6.** Nếu mapping attribute an toàn nhưng client được chọn base DN ngoài nhánh người dùng, hệ thống đã an toàn chưa?

**Trả lời:** Chưa. Query có thể đúng cú pháp nhưng mở rộng phạm vi dữ liệu. Cần base DN/scope cố định hoặc allowlist, directory ACL và application authorization.

## 23. Ghi nhớ

**Allowlist LDAP attribute giữ tên thuộc tính ở phía cấu trúc do ứng dụng kiểm soát.** Người dùng chỉ chọn những khóa nghiệp vụ đã công bố; server ánh xạ chúng sang các tên LDAP cố định. **Assertion value phải được escape hoặc bind bằng API LDAP phù hợp**, trong khi DN/RDN cần cơ chế escaping khác. Escape đúng giá trị mà bỏ qua attribute, projection, sort hoặc modify vẫn chưa đủ bảo vệ.

Phòng chống LDAP injection hiệu quả phải kết hợp **attribute allowlist theo chức năng**, input schema, filter value escaping, kiểm soát DN/base/scope, LDAP ACL, authorization theo actor/entry/field/action, quyền tối thiểu, kiểm thử và giám sát. Nguyên tắc có thể khái quát cho các loại injection khác trong module: **dữ liệu không tin cậy không được tự quyết định cú pháp hay tài nguyên mà interpreter được phép thao tác**.
