# LDAP filter encoding: mã hóa giá trị an toàn để chống LDAP injection

> **Chương:** LDAP injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Chủ đề:** LDAP filter encoding – cách biểu diễn giá trị do người dùng cung cấp trong LDAP search filter theo RFC 4515, không để giá trị bị diễn giải như dấu phân cách, toán tử hay biểu thức lọc.

## Mục tiêu học tập

Sau khi hoàn thành bài học, bạn có thể:

1. Giải thích **LDAP injection** là gì, vì sao nó có thể xảy ra dù ứng dụng không sử dụng SQL và vì sao chuỗi filter phải được xây dựng cẩn thận.
2. Phân biệt **cấu trúc LDAP filter** do ứng dụng quyết định với **assertion value** do người dùng cung cấp.
3. Áp dụng quy tắc escape theo **RFC 4515** cho các ký tự `*`, `(`, `)`, dấu gạch chéo ngược (`\`) và byte NUL; hiểu cách xử lý UTF-8.
4. Phân biệt **LDAP filter escaping (RFC 4515)** và **LDAP distinguished name/RDN escaping (RFC 4514)**; không dùng hai cơ chế thay cho nhau.
5. Sử dụng API an toàn: **JNDI search với filter arguments** trong Java hoặc `escape_filter_chars` của thư viện `ldap3` trong Python.
6. Thiết kế filter equality, presence, substring và phép kết hợp AND/OR theo hướng **cấu trúc cố định, giá trị được escape**.
7. Kết hợp encoding với schema validation, search scope, giới hạn tài nguyên, xác thực/phân quyền, TLS và kiểm thử đầu-cuối.

## 1. LDAP và search filter là gì?

**LDAP (Lightweight Directory Access Protocol)** là giao thức để truy cập và thao tác dịch vụ thư mục. Ứng dụng có thể dùng LDAP để tìm nhân viên, nhóm, thuộc tính người dùng, cấu trúc tổ chức hoặc hỗ trợ một bước trong quy trình đăng nhập.

Mỗi entry trong thư mục có **DN (Distinguished Name)** và các thuộc tính như `uid`, `cn`, `mail`, `memberOf`. Một truy vấn LDAP thường có:

- **Base DN**: vị trí bắt đầu tìm kiếm, ví dụ `ou=people,dc=example,dc=com`.
- **Search scope**: chỉ base entry, một cấp hoặc toàn bộ cây con.
- **Search filter**: điều kiện chọn entry.
- **Danh sách thuộc tính cần trả về** và giới hạn thời gian/số kết quả.

Ví dụ filter tìm entry có objectClass `person` và `uid` chính xác bằng `mai`:

```text
(&(objectClass=person)(uid=mai))
```

Đọc theo cấu trúc:

- `(& ... )`: AND giữa các filter con.
- `(objectClass=person)`: điều kiện thuộc tính.
- `(uid=mai)`: so sánh uid với giá trị `mai`.

Trong ứng dụng, `uid` có thể đến từ request. Nếu backend ghép nguyên giá trị chưa kiểm soát vào filter, nó có thể bị LDAP hiểu như **một phần cú pháp truy vấn** chứ không còn là dữ liệu.

### Mối nguy nằm ở ranh giới dữ liệu/cú pháp

```mermaid
flowchart TD
    A["Input từ URL / body / SSO / file"] --> P["Parse và validation"]
    P --> F{"Cách tạo LDAP filter"}
    F -->|Nối input thẳng| U["Input có thể trở thành operator / dấu phân cách"]
    U --> R["Filter thay đổi ý nghĩa hoặc bị lỗi cú pháp"]
    F -->|Bind hoặc RFC 4515 escape| S["Cấu trúc filter do server kiểm soát"]
    S --> D["LDAP search với scope và quyền giới hạn"]
    D --> X["Kiểm tra kết quả / authorization"]
```

**LDAP filter encoding** là một trong các biện pháp giữ giá trị ở vai trò dữ liệu. Nó không tự bảo đảm rằng base DN, tên thuộc tính, scope và quyền trên entry đã đúng.

## 2. LDAP injection phát sinh như thế nào?

Giả sử một API nhận username rồi tìm entry:

```java
// KHÔNG AN TOÀN: input được nối thẳng vào filter.
String filter =
    "(&(objectClass=person)(uid=" + userInput + "))";

NamingEnumeration<SearchResult> results =
    context.search(BASE_DN, filter, controls);
```

Khi `userInput = "mai"`, filter có vẻ đúng:

```text
(&(objectClass=person)(uid=mai))
```

Nhưng LDAP search filter có cú pháp riêng. Một giá trị chứa dấu sao `*`, dấu ngoặc hoặc ký tự escape có thể làm thay đổi ý nghĩa nếu được nối nguyên vào filter.

Ví dụ rất nhỏ:

```text
Giá trị người dùng mong tìm đúng: *
Filter ghép thẳng:              (uid=*)
Ý nghĩa LDAP:                  thuộc tính uid tồn tại
Filter để so khớp dấu * thật:   (uid=\2a)
Ý nghĩa LDAP:                  giá trị uid bằng ký tự *
```

Trong RFC 4515, `(uid=*)` là **presence filter** – chọn entry có thuộc tính `uid`, không phải equality filter với dấu sao. Đối với ứng dụng muốn tìm người có `uid` bằng `*` (nếu hệ thống thực sự cho phép giá trị này), phải escape dấu sao trong **assertion value**.

Các chuỗi có `(`, `)` và `\` có thể gây lỗi parse hoặc tác động đến cây filter nếu ứng dụng ghép sai. Không phải mọi chuỗi lạ đều tạo một filter hợp lệ hay dẫn tới khai thác; kết quả phụ thuộc cấu trúc quanh input, parser, quyền của tài khoản kết nối và cách ứng dụng dùng kết quả. **Lỗ hổng cốt lõi là ứng dụng đã để đầu vào quyết định một phần ngôn ngữ truy vấn.**

### Tác động có thể xảy ra

- **Mở rộng phạm vi kết quả:** filter trả nhiều entry hơn dự kiến.
- **Sai quyết định đăng nhập/ủy quyền:** ứng dụng coi một entry đầu tiên được tìm thấy là người dùng đã được xác thực, thay vì kiểm tra danh tính và bí mật hợp lệ.
- **Rò thông tin thư mục:** ứng dụng trả thuộc tính nhạy cảm của entry nằm ngoài phạm vi được phép.
- **Lỗi/DoS:** filter không hợp lệ hoặc quá phức tạp gây lỗi, tốn CPU hoặc làm quá hạn tìm kiếm.
- **Lạm dụng quyền service account:** nếu kết nối LDAP có quyền rộng, query bị điều khiển có thể tiếp cận dữ liệu không nên lộ.

Tác động cụ thể còn phụ thuộc vào cấu hình directory server, ACL, hạn mức tìm kiếm, cấu trúc dữ liệu và logic ứng dụng phía sau.

## 3. Cấu trúc filter LDAP cơ bản

Filter string trong LDAP được đặc tả tại **RFC 4515**. Một số mẫu thường gặp:

| Cú pháp filter | Ý nghĩa |
|---|---|
| `(uid=mai)` | Equality: uid bằng `mai`. |
| `(uid=*)` | Presence: có thuộc tính uid. |
| `(cn=Mai*)` | Substring: cn bắt đầu bằng `Mai`. |
| `(cn=*Mai*)` | Substring: cn có chứa `Mai`. |
| `(age>=18)` | Điều kiện lớn hơn hoặc bằng theo quy tắc matching của thuộc tính. |
| `(&(objectClass=person)(uid=mai))` | AND giữa hai filter. |
| `(|(uid=mai)(mail=mai@example.test))` | OR giữa hai filter. |
| `(!(status=disabled))` | NOT một điều kiện. |

Ký hiệu trong chuỗi này là **cú pháp filter** do người viết query thiết lập. Đặc biệt, các dấu `&`, `|` và `!` có vai trò toán tử **ở vị trí cấu trúc phù hợp**, không phải mọi lần xuất hiện trong một chuỗi giá trị đều tự là toán tử.

Một filter hợp lệ cũng không có nghĩa **được phép về nghiệp vụ**. Ví dụ, server có thể cố định filter người dùng theo `(objectClass=person)` nhưng quên giới hạn đơn vị/tenant; khi đó dù encoding đúng, dữ liệu ngoài quyền vẫn có thể được trả.

### Cấu trúc phải thuộc quyền kiểm soát của server

Ở endpoint chỉ cho phép tìm bằng `uid`, server nên giữ filter expression cố định:

```text
(&(objectClass=person)(uid=<GIÁ_TRỊ_ĐÃ_ESCAPE>))
```

Nếu sản phẩm cho phép tìm theo `uid` *hoặc* `mail`, tên thuộc tính phải đến từ **enum/allowlist**, không lấy nguyên tên do client tự gửi. Các biểu thức AND/OR cũng phải được dựng bằng **cấu trúc do ứng dụng xác định**, thay vì nhận cả filter string như đầu vào tự do.

## 4. Quy tắc LDAP filter encoding theo RFC 4515

Điều quan trọng nhất trong bài là cách biểu diễn **assertion value** bên trong một chuỗi LDAP search filter.

RFC 4515 dùng dạng **backslash + hai chữ số hexadecimal** để escape một **octet** (byte):

```text
\HH
```

Trong đó `HH` là hai chữ số hex. Khi xây filter string, tối thiểu phải escape các ký tự/byte đặc biệt sau:

| Giá trị đầu vào | Mã ký tự/byte | Biểu diễn trong filter value |
|---|---|---|
| `*` | 0x2A | `\2a` |
| `(` | 0x28 | `\28` |
| `)` | 0x29 | `\29` |
| `\` | 0x5C | `\5c` |
| NUL | 0x00 | `\00` |

Các ký tự này không được đưa nguyên văn vào **assertion value filter string** theo cách làm thay đổi cú pháp. Dùng escaping đúng nghĩa để biểu diễn **giá trị ký tự**, không phải chỉ xóa chúng.

### 4.1. Ví dụ với dấu sao

Giả sử ứng dụng cần tìm giá trị literal `dev*ops`:

```text
Giá trị dữ liệu:      dev*ops
Giá trị đã escape:    dev\2aops
Filter hoàn chỉnh:    (uid=dev\2aops)
```

Filter này tìm một giá trị uid chứa **dấu sao thật**. Nếu ghép nguyên `dev*ops` vào filter thì nó có thể trở thành **substring matching** với wildcard, thay đổi ý nghĩa tìm kiếm.

### 4.2. Ví dụ với dấu ngoặc

```text
Giá trị dữ liệu:      team(blue)
Giá trị đã escape:    team\28blue\29
Filter hoàn chỉnh:    (cn=team\28blue\29)
```

Dữ liệu vẫn có thể giữ nguyên các ký tự `(` và `)` sau khi directory diễn giải chuỗi filter; encoding ở đây là cách bảo vệ ngữ cảnh truy vấn, không phải làm mất nội dung.

### 4.3. Ví dụ với dấu gạch chéo ngược

```text
Giá trị dữ liệu:      corp\dev
Giá trị đã escape:    corp\5cdev
Filter hoàn chỉnh:    (uid=corp\5cdev)
```

Đây là dấu gạch chéo ngược thật trong giá trị, không phải chuỗi điều khiển có chủ đích.

### 4.4. NUL và các byte đặc biệt

NUL có giá trị byte `0x00`, phải được biểu diễn `\00` khi ở trong filter string. Một số ngôn ngữ/runtime có thể chứa NUL bên trong string, trong khi những hệ thống phụ trợ có thể xử lý NUL theo cách khác. Vì vậy, ngoài escaping, schema nghiệp vụ có thể **từ chối NUL** nếu uid/mail không cho phép ký tự này.

Không nên tự đưa NUL vào chuỗi tìm kiếm chỉ để “kiểm tra chống injection” ở hệ thống thật; hãy dùng unit/integration test trong môi trường cho phép và đảm bảo parser không cắt chuỗi bất ngờ.

## 5. UTF-8 và khác biệt giữa escape ký tự với escape octet

RFC 4515 quy định cú pháp filter string theo **UTF-8**. Có hai trường hợp cần phân biệt:

1. Một chuỗi Unicode hợp lệ chứa ký tự như `Đ`, `ô`, `é` có thể được đưa vào filter string dưới dạng **UTF-8 hợp lệ** (không bắt buộc escape toàn bộ ký tự phi ASCII).
2. Nếu cần biểu diễn một octet đặc biệt bằng escape, phải dùng dạng `\HH` cho **byte**. Với một ký tự Unicode có nhiều byte UTF-8, nếu chọn escape tất cả các byte của nó thì phải escape **từng byte**, không phải viết một mã điểm Unicode như `\uXXXX` vào LDAP filter.

Ví dụ với `é` (U+00E9), biểu diễn UTF-8 có hai byte `C3 A9`:

```text
Giá trị Unicode:          é
UTF-8 bytes (hex):        C3 A9
LDAP filter value UTF-8:  é
Hoặc octet-escaped:       \c3\a9
```

Đây **không phải** cú pháp JavaScript/JSON `\u00e9`. Trong LDAP filter string, `\c3\a9` biểu diễn hai byte UTF-8; sự khác biệt này quan trọng khi code sử dụng API xử lý byte hoặc tự viết encoder.

### Các tình huống Unicode cần chú ý

- **Không tự chuyển mọi chuỗi sang ASCII** hoặc tự động loại bỏ dấu tiếng Việt nếu nghiệp vụ cần tìm đúng tên.
- **Unicode normalization** như NFC có thể hữu ích cho username/email theo chính sách riêng, nhưng RFC 4515 escaping **không tự thực hiện** normalization. Nếu phía lưu và phía tìm có chính sách khác nhau, truy vấn có thể không khớp.
- **Unicode không hợp lệ:** runtime có thể chứa lone UTF-16 surrogate hoặc dữ liệu byte không phải UTF-8 hợp lệ. Nên từ chối/chuyển đổi theo hợp đồng rõ ràng trước khi xây filter; không để các tầng tự thay ký tự theo cách không nhất quán.
- **Double escaping:** nếu giá trị đã escape một lần rồi escape lần nữa, tìm kiếm có thể khớp literal `\2a` thay vì `*`. Encode đúng **một lần tại điểm xây filter**, trên giá trị dữ liệu chưa bị biến thành cú pháp.

**Nguyên tắc:** escape theo định dạng **LDAP filter string**, trên dữ liệu đã được parse thành giá trị hợp lệ, sau đó gửi qua thư viện và kết nối được cấu hình chính xác.

## 6. Quan trọng: LDAP filter escaping khác LDAP DN escaping

Đây là một trong các lỗi phổ biến nhất khi lập trình LDAP.

**LDAP search filter** theo RFC 4515 và **Distinguished Name (DN)** theo RFC 4514 là **hai ngữ cảnh cú pháp khác nhau**, dùng các quy tắc escaping khác nhau.

| Trường hợp | Ví dụ | Quy tắc thích hợp |
|---|---|---|
| Giá trị của filter `(uid=...)` | `(uid=dev\2aops)` | LDAP filter escaping – RFC 4515. |
| Thành phần RDN của DN | `cn=Mai\, An,ou=people,dc=example,dc=com` | DN/RDN escaping – RFC 4514. |
| Giá trị được lưu trong database | `dev*ops` | Lưu theo schema, không lưu sẵn dưới dạng filter syntax. |
| Chuỗi hiển thị lên HTML | `dev*ops` | Output encoding theo HTML context, không phải LDAP encoding. |

Trong DN, những ký tự như dấu phẩy, dấu cộng, ký tự đặc biệt ở đầu/cuối RDN và một số trường hợp khác có quy tắc riêng. Trong filter assertion value, dấu `*` và dấu ngoặc là các trường hợp đáng chú ý.

### Ví dụ Java xây RDN riêng

Nếu một ứng dụng thật sự cần tạo một DN từ `uid` đã validate, hãy dùng API chuyên dụng:

```java
import javax.naming.ldap.Rdn;

// new Rdn tự escape phần giá trị RDN theo quy tắc DN.
String relativeDn = new Rdn("uid", verifiedUid).toString();

String fullDn =
    relativeDn + ",ou=people,dc=example,dc=com";
```

Trong ví dụ này, base DN do ứng dụng quyết định; không được cho client tự chỉ định suffix tùy ý. Nếu ứng dụng chỉ cần **tìm người dùng**, cách phù hợp thường là search bằng **filter** với giá trị được bind/escape, không tự suy đoán DN từ một username không đáng tin.

**Không dùng hàm DN escaping để tạo filter value, và không dùng hàm filter escaping để xây DN.** Tên hai chức năng có thể giống nhau trong thư viện, nhưng chúng bảo vệ những bộ phân tích cú pháp khác nhau.

## 7. Java JNDI: dùng filter arguments thay vì nối chuỗi

Java JNDI có API search hỗ trợ **filter expression** và **mảng filter arguments**. Với API này, thư viện chịu trách nhiệm thay các vị trí `{0}`, `{1}` thành giá trị được biểu diễn an toàn cho filter.

Đây là lựa chọn nên ưu tiên so với tự viết encoder nếu thư viện/provider đang dùng hỗ trợ đúng API.

### 7.1. Ví dụ search theo uid

```java
import javax.naming.NamingEnumeration;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public final class DirectoryLookup {
    private static final String PEOPLE_BASE =
        "ou=people,dc=example,dc=com";

    public static void findPeopleByUid(
        DirContext ctx,
        String uid
    ) throws Exception {
        // Validate nghiệp vụ trước khi gọi, ví dụ độ dài và kiểu.
        if (uid == null || uid.isBlank() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setCountLimit(20);
        controls.setTimeLimit(3000);
        controls.setReturningAttributes(
            new String[] {"uid", "cn", "mail"}
        );

        String filter =
            "(&(objectClass=person)(uid={0}))";

        // JNDI filterArgs xử lý biểu diễn giá trị theo cú pháp filter.
        NamingEnumeration<SearchResult> results = ctx.search(
            PEOPLE_BASE,
            filter,
            new Object[] {uid},
            controls
        );

        try {
            while (results.hasMore()) {
                SearchResult entry = results.next();
                // Chỉ sử dụng field đã cho phép; kiểm tra quyền.
                // Không ghi thông tin nhạy cảm ra log.
            }
        } finally {
            results.close();
        }
    }
}
```

**Vì sao ví dụ an toàn hơn mẫu ghép chuỗi?**

- Filter expression có cấu trúc **cố định**: `(&(objectClass=person)(uid={0}))`.
- `uid` được truyền qua **mảng tham số** thay vì chèn nguyên văn vào filter.
- Base DN và danh sách thuộc tính trả về do ứng dụng kiểm soát.
- SearchControls giới hạn scope, số kết quả và thời gian thực hiện.
- Giá trị được validate theo hợp đồng riêng; việc JNDI escape không tự xác định độ dài hoặc quyền của uid.

**Lưu ý:** phải cấu hình `DirContext`/provider với kết nối LDAP bảo mật và account có quyền tối thiểu; đoạn mã minh họa chỉ là phần search. Hành vi của provider, chính sách referral, TLS và xử lý lỗi cần được kiểm thử trên directory thật của hệ thống.

### 7.2. Filter OR nhiều giá trị

Nếu API cho phép tìm theo uid hoặc email:

```java
String filter =
    "(&(objectClass=person)(|(uid={0})(mail={1})))";

NamingEnumeration<SearchResult> results = ctx.search(
    PEOPLE_BASE,
    filter,
    new Object[] {verifiedUid, verifiedEmail},
    controls
);
```

Cả hai giá trị đều được truyền riêng; `|` và tên field thuộc **cấu trúc do server kiểm soát**. Phải xác định có cho phép hai giá trị rỗng không, có yêu cầu chính xác một giá trị hay không, và cách phân quyền kết quả.

Nếu chỉ được tìm theo một trong hai field tại một thời điểm, có thể chọn **một trong hai filter expression cố định** sau khi validate enum `searchBy`; không cho client tự nhập tên thuộc tính.

## 8. Python ldap3: `escape_filter_chars` cho assertion value

Với thư viện `ldap3` trong Python, có thể dùng `escape_filter_chars` để escape các ký tự đặc biệt trong filter value.

```python
from ldap3 import SUBTREE
from ldap3.utils.conv import escape_filter_chars

PEOPLE_BASE = "ou=people,dc=example,dc=com"

def lookup_by_uid(conn, raw_uid: object) -> list[dict]:
    if not isinstance(raw_uid, str):
        raise ValueError("uid must be a string")
    if not 1 <= len(raw_uid) <= 64:
        raise ValueError("uid is outside allowed length")

    escaped_uid = escape_filter_chars(raw_uid)

    # Chỉ phần assertion value thay đổi.
    ldap_filter = (
        "(&(objectClass=person)(uid=" + escaped_uid + "))"
    )

    ok = conn.search(
        search_base=PEOPLE_BASE,
        search_filter=ldap_filter,
        search_scope=SUBTREE,
        attributes=["uid", "cn", "mail"],
        size_limit=20,
        time_limit=3,
    )

    if not ok:
        # Phân loại lỗi theo kết quả thực của thư viện.
        return []

    # Mỗi response cần qua chính sách quyền và xuất dữ liệu riêng.
    return [entry.entry_attributes_as_dict for entry in conn.entries]
```

Ví dụ giả định `conn` đã kết nối/bind thành công với directory, sử dụng transport phù hợp. Không xem `conn.search` trả `False` là bằng chứng “không tìm thấy” trong mọi tình huống: cần phân biệt lỗi timeout, quyền, referral và các mã lỗi trả về. Phần return `[]` trong ví dụ chỉ minh họa luồng kết quả; trong ứng dụng thật nên xử lý các lỗi directory theo chính sách và không nuốt lỗi xác thực/kết nối thành kết quả rỗng.

### Khi muốn tìm theo prefix

Nếu một chức năng nghiệp vụ thật sự cho phép tìm `cn` bắt đầu bằng một chuỗi, **wildcard nên được code thêm vào** sau giá trị đã escape:

```python
def build_cn_prefix_filter(raw_prefix: str) -> str:
    if not isinstance(raw_prefix, str):
        raise ValueError("prefix must be a string")
    if not 1 <= len(raw_prefix) <= 40:
        raise ValueError("Invalid prefix")

    safe_prefix = escape_filter_chars(raw_prefix)

    # Dấu * cuối là cú pháp do server thêm có chủ đích.
    return "(cn=" + safe_prefix + "*)"
```

Ví dụ người dùng nhập `Ma*` thì dấu sao của họ được escape như dữ liệu; dấu sao cuối do server đặt là wildcard được phép. Tránh prefix rỗng vì `(cn=*)` trở thành presence filter và có thể gây truy vấn rộng ngoài dự kiến.

Cần áp dụng rate limit, giới hạn kết quả và time limit: substring/prefix search có thể rất tốn tài nguyên khi cây LDAP lớn hoặc index không phù hợp.

### Đừng trộn hàm encode của thư viện

Thư viện LDAP thường có các hàm tương tự:

- `escape_filter_chars(...)`: dành cho **assertion value trong LDAP search filter**.
- Hàm escape DN/RDN: dành cho **thành phần Distinguished Name**.

Không dùng cách escape của DN để tạo `(uid=...)`; không dùng filter escaping để ghép một chuỗi DN.

## 9. Tự viết filter encoder khi thật sự cần: mẫu minh họa TypeScript

**Ưu tiên dùng thư viện LDAP đáng tin cậy** có API bind hoặc hàm filter escaping. Tuy nhiên, đọc một thuật toán nhỏ giúp hiểu chính xác những byte nào cần bảo vệ và kiểm thử đầu vào.

Đoạn dưới đây minh họa escaping **giá trị JavaScript string hợp lệ về Unicode** cho cú pháp RFC 4515. Nó không có nhiệm vụ parse toàn bộ LDAP filter và không thay thế kiểm thử tích hợp với LDAP server.

```ts
function escapeLdapFilterValue(value: unknown): string {
  if (typeof value !== "string") {
    throw new TypeError("LDAP filter value must be a string");
  }

  // Từ chối lone UTF-16 surrogate; ký tự ngoài BMP hợp lệ
  // được duyệt qua for...of dưới dạng cặp surrogate.
  for (const scalar of value) {
    if (scalar.length === 1) {
      const code = scalar.charCodeAt(0);
      if (code >= 0xd800 && code <= 0xdfff) {
        throw new TypeError("Invalid Unicode string");
      }
    }
  }

  return value.replace(/[\x00()*\\]/g, (char) => {
    switch (char) {
      case "\x00": return "\\00";
      case "*":    return "\\2a";
      case "(":    return "\\28";
      case ")":    return "\\29";
      case "\\":   return "\\5c";
      default:     throw new Error("Unexpected character");
    }
  });
}

// Tên field và cấu trúc filter đều do ứng dụng cố định.
function uidEqualityFilter(uid: string): string {
  if (uid.length < 1 || uid.length > 64) {
    throw new Error("Invalid uid");
  }
  return "(uid=" + escapeLdapFilterValue(uid) + ")";
}
```

**Các giới hạn của mẫu:**

- Nó nhận **string Unicode hợp lệ**, escape năm ký tự/byte đặc biệt và để lại Unicode khác dưới dạng ký tự sẽ được truyền UTF-8. Với dữ liệu **byte thô** hoặc chuỗi không hợp lệ, cần encoder đúng quy tắc octet của RFC 4515, không tự thay ký tự lỗi bằng ký tự khác.
- Việc escape không tự kiểm tra liệu `uid` có đúng bảng chữ cái, format hay thuộc tính thực tế mà directory hỗ trợ.
- Hàm này chỉ được gọi ở **vị trí assertion value**, không dùng để escape toàn bộ filter expression, tên thuộc tính hoặc DN.
- Đừng **escape hai lần**. Một giá trị được lưu lâu dài nên giữ dạng dữ liệu gốc/canonical theo nghiệp vụ; escape tại thời điểm tạo filter.
- Khi có thư viện hỗ trợ bind/escape, hãy dùng và kiểm thử thư viện đó thay cho duy trì nhiều encoder tự viết không đồng nhất.

### Những ca kiểm thử đơn vị cho encoder

```ts
import { strict as assert } from "node:assert";

assert.equal(escapeLdapFilterValue("mai"), "mai");
assert.equal(escapeLdapFilterValue("*"), "\\2a");
assert.equal(escapeLdapFilterValue("a(b)"), "a\\28b\\29");
assert.equal(escapeLdapFilterValue("corp\\dev"), "corp\\5cdev");
assert.equal(escapeLdapFilterValue("\x00"), "\\00");
assert.equal(escapeLdapFilterValue("Đặng"), "Đặng");

assert.equal(uidEqualityFilter("*"), "(uid=\\2a)");
assert.throws(() => escapeLdapFilterValue({ $ne: null }));
assert.throws(() => escapeLdapFilterValue("\ud800"));
```

Các test trên kiểm tra việc tạo **chuỗi filter value**. Còn phải kiểm tra **hành vi tìm kiếm thật**: giá trị dấu sao literal không biến thành presence/substring; người dùng không thể sửa cấu trúc filter; các từ khóa/đối tượng LDAP khác không được đọc trái quyền.

## 10. Equality, presence và substring: đừng đánh đồng

Đây là nhóm lỗi đặc biệt liên quan đến dấu sao.

### 10.1. Equality với dữ liệu do người dùng nhập

Mục đích: tìm đúng uid bằng chuỗi `alice*`.

```text
Giá trị input:             alice*
Assertion value escaped:   alice\2a
Filter:                    (uid=alice\2a)
```

Dấu sao từ input **không** được mang nghĩa wildcard.

### 10.2. Presence filter do ứng dụng quyết định

Mục đích: tìm mọi entry có thuộc tính `mail`:

```text
(mail=*)
```

Đây là tính năng query do server quyết định, không được suy ra từ một trường email mà người dùng nhập `*`.

### 10.3. Prefix search có chủ đích

Mục đích: tìm các tên bắt đầu bằng `Mai`:

```text
(cn=Mai*)
```

Trong ứng dụng, hãy escape prefix từ người dùng, rồi thêm wildcard do code sở hữu. Với phần prefix có dấu sao literal, ví dụ `Ma*`, kết quả:

```text
(cn=Ma\2a*)
```

Có nghĩa: bắt đầu bằng literal `Ma*`, sau đó có thể là các ký tự khác. Điều này khác với việc ghép raw input thành `(cn=Ma**)` và để hai dấu sao đều được hiểu như wildcard.

### 10.4. Tránh chuyển equality thành tìm kiếm “rộng”

Nếu endpoint tìm người dùng theo email để cấp lại mật khẩu, **không** nên tự động chuyển sang substring match khi không có kết quả. Điều đó có thể trả nhiều người và dẫn tới lựa chọn nhầm entry. Đối với các quy trình nhạy cảm như định danh và xác thực, nên dùng equality với key/identifier đã canonicalize theo một quy tắc thống nhất và kiểm tra số kết quả mong đợi.

## 11. Filter structure động: khi có AND, OR và nhiều thuộc tính

Một API tra cứu nhân viên có thể nhận `department`, `status` và lựa chọn `searchBy`. Được phép cho giá trị thay đổi, nhưng **cấu trúc logic** phải do server xác định.

### 11.1. Mẫu không an toàn

```java
// Không an toàn: client được quyền gửi cả biểu thức LDAP.
String filter = request.getParameter("filter");
context.search(BASE_DN, filter, controls);
```

Mẫu trên biến endpoint thành một giao diện truy vấn LDAP tổng quát. Nếu mục tiêu sản phẩm chỉ là tìm nhân viên trong một phòng ban, hành vi đó vượt quá nhu cầu, có thể làm lộ field và làm tăng chi phí search.

Một biến thể cũng nguy hiểm:

```java
String attribute = request.getParameter("field");
String value = request.getParameter("value");

// Chỉ escape value chưa đủ khi attribute vẫn là raw input.
String filter =
    "(" + attribute + "=" + escapeFilterValue(value) + ")";
```

Tên attribute có vị trí **cú pháp**, không phải assertion value. Phải chọn nó từ allowlist, hoặc dựng câu filter hoàn toàn cố định theo từng mục đích.

### 11.2. Chọn filter cấu trúc cố định

```java
String filter;
Object[] args;

switch (searchBy) {
    case UID:
        filter = "(&(objectClass=person)(uid={0}))";
        args = new Object[] {value};
        break;

    case EMAIL:
        filter = "(&(objectClass=person)(mail={0}))";
        args = new Object[] {value};
        break;

    default:
        throw new IllegalArgumentException("Unsupported search mode");
}

NamingEnumeration<SearchResult> results =
    context.search(PEOPLE_BASE, filter, args, controls);
```

Ở đây `searchBy` là enum đã parse theo hợp đồng, không nhận tên thuộc tính tùy ý; cấu trúc filter chỉ có hai lựa chọn do ứng dụng định nghĩa.

### 11.3. Giới hạn độ phức tạp

Với một bộ lọc nhiều điều kiện, tránh nhận một cây JSON tùy ý rồi chuyển toàn bộ thành `(& ... )`/`(| ... )` không có giới hạn.

Nếu sản phẩm cần DSL tìm kiếm nâng cao:

- Xác định **field được tìm** và toán tử nào có thể dùng với từng field.
- Giới hạn **số điều kiện, độ sâu AND/OR/NOT, độ dài giá trị, kết quả và thời gian**.
- Escape từng **assertion value** theo RFC 4515 và tạo dấu ngoặc/toán tử từ builder phía server.
- Luôn gắn **điều kiện phạm vi bắt buộc** như organizational unit, objectClass và chính sách được phép xem.
- Không cho một nhánh OR tùy ý làm vô hiệu các điều kiện bảo vệ; nên dựng cấu trúc rõ ràng để phạm vi bắt buộc bao trùm mọi nhánh.

Một bộ lọc đúng về cú pháp vẫn có thể sai về phân quyền nếu cấu trúc được ghép thiếu các điều kiện phạm vi.

## 12. Validation, normalization và filter encoding có vai trò khác nhau

Một ứng dụng có thể định nghĩa `uid` chỉ gồm chữ cái Latin, số, dấu chấm, gạch dưới và gạch ngang, dài 1–64 ký tự. Khi đó validation có thể **từ chối** `*` vì nó không thuộc miền giá trị nghiệp vụ.

Nhưng đừng suy ra “regex validation đã chống LDAP injection cho mọi trường hợp”. Những trường như `cn`, `description`, `mail`, tên công ty hoặc tên hiển thị có thể chứa nhiều ký tự Unicode/dấu câu hợp lệ. Cơ chế escaping vẫn phải có mặt tại điểm tạo filter.

| Biện pháp | Mục đích | Có thay thế filter escaping không? |
|---|---|---|
| Runtime type validation | Đảm bảo field là string, không phải object/array/null | Không. |
| Allowlist format `uid` | Chỉ nhận identifier trong miền đã công bố | Là lớp hạn chế tốt, nhưng escaping vẫn là quy tắc tại sink. |
| Unicode normalization | Biểu diễn cùng logic định danh theo chính sách lưu/tìm | Không. |
| RFC 4515 escaping | Giữ giá trị khỏi trở thành cú pháp của LDAP filter | Chính là cơ chế bảo vệ ngữ cảnh filter. |
| DN/RDN escaping | Giữ giá trị khỏi thành cú pháp DN | Không, ngữ cảnh khác. |
| TLS | Bảo vệ đường truyền và danh tính server khi xác minh chứng chỉ đúng | Không. |
| Authorization | Xác định người gọi được phép xem/sửa entry nào | Không. |

### Thứ tự xử lý khuyến nghị

```mermaid
flowchart LR
    A["Raw input"] --> B["Parse một lần theo giao thức"]
    B --> C["Type/schema/length validation"]
    C --> N["Normalization nghiệp vụ nếu có"]
    N --> F["Bind/escape tại vị trí LDAP filter value"]
    F --> Q["Search với base/scope/attributes cố định"]
    Q --> R["Kiểm tra quyền và trả kết quả tối thiểu"]
```

Nếu ứng dụng tự normalize Unicode hoặc case-fold username, phải thống nhất với cách directory lưu/so khớp thuộc tính. Các matching rule LDAP có thể có quy tắc riêng (ví dụ phân biệt hoặc không phân biệt chữ hoa/thường tùy attribute). Escape **không quyết định** matching rule đó.

**Không decode hoặc unescape thêm sau khi đã tạo filter**, vì điều đó có thể đưa cú pháp đặc biệt trở lại trước khi gửi tới LDAP parser.

## 13. Search an toàn chưa đủ cho xác thực và phân quyền

Một hệ thống có thể tìm đúng entry bằng filter an toàn nhưng vẫn có lỗi nếu coi “tìm thấy account” là “đã đăng nhập”.

### 13.1. Phân biệt lookup và authentication

- **Lookup:** tìm DN/entry phù hợp với identifier.
- **Authentication:** xác minh người dùng biết secret hoặc sở hữu credential phù hợp.
- **Authorization:** quyết định identity đã xác thực có quyền trên tài nguyên/hành động nào.

Nếu ứng dụng dùng LDAP để đăng nhập, mô hình thông dụng là:

1. Validate định danh và password (ít nhất xác định kiểu, độ dài, **không cho password rỗng**).
2. Dùng account tìm kiếm giới hạn quyền, với filter được bind/escape, để xác định **đúng một** DN ứng viên trong phạm vi được phép.
3. Thử **LDAP bind** bằng credential người dùng trên kết nối bảo mật và kiểm tra kết quả bind thành công theo cơ chế của thư viện.
4. Ánh xạ identity vào user nội bộ, áp dụng MFA/authorization và chính sách session của ứng dụng nếu có.

**Không so password plaintext bằng cách nối password vào LDAP filter**; filter lookup không phải bằng chứng mật khẩu hợp lệ. Một số LDAP server có hành vi đặc biệt đối với anonymous/unauthenticated bind khi password rỗng, nên code phải xử lý chặt trường hợp này, không coi “bind không báo lỗi” là đủ nếu danh tính chưa được xác lập đúng cách.

### 13.2. Quyền service account và danh sách thuộc tính

Tài khoản mà ứng dụng dùng tìm kiếm nên có **quyền tối thiểu**, chỉ đọc OU/attribute cần thiết. Không nên dùng tài khoản quản trị directory cho mọi API tìm kiếm.

Hạn chế:

- Base DN thuộc khu vực/tenant cần tìm.
- Search scope phù hợp; `ONELEVEL_SCOPE` khi chỉ cần một cấp, tránh `SUBTREE_SCOPE` rộng không cần thiết.
- Danh sách attributes trả về như `uid`, `cn`, `mail`; không lấy tất cả khi không cần.
- Kích thước, thời gian và tần suất truy vấn; timeout mạng và quota tại ứng dụng.
- Referral/alias chasing và truy cập directory ngoài phạm vi đã định nghĩa theo chính sách bảo mật.

Ngay cả với filter được escape đúng, một search rộng hoặc tài khoản LDAP có quyền đọc nhiều OU vẫn có thể tạo rò rỉ nếu ứng dụng không kiểm tra authorization ở kết quả.

### 13.3. TLS và chứng chỉ

Sử dụng LDAPS hoặc StartTLS theo cấu hình hỗ trợ của server/client, xác minh chứng chỉ và hostname. Không “tạm tắt TLS verification” để xử lý lỗi kết nối. Mật khẩu, DN dùng để xác thực và dữ liệu thư mục nhạy cảm không nên truyền qua kết nối không được bảo vệ.

TLS ngăn một số rủi ro trên đường truyền, nhưng **không thay** escaping, validation hay authorization.

## 14. LDAP filter encoding và các dạng injection khác

Bài học nằm trong module ngăn chặn injection nói chung. LDAP injection có cùng gốc rễ với những dạng injection khác, nhưng **không dùng chung một bộ escape**.

| Đích dữ liệu | Ngôn ngữ/cú pháp bị diễn giải | Kiểm soát chính |
|---|---|---|
| LDAP search filter | RFC 4515 filter assertion value và cây filter | Bind/filter escaping theo RFC 4515; cấu trúc và attribute allowlist. |
| LDAP DN | RFC 4514 Distinguished Name | DN/RDN builder và DN escaping riêng. |
| SQL | SQL text/parameter | Prepared statement và bind giá trị, allowlist identifier. |
| NoSQL | JSON/BSON query operator/DSL | Schema kiểu chặt, server dựng query, kiểm soát operator. |
| OS command | Shell grammar / argument parser | Tránh shell, API arguments tách biệt, kiểm soát option/path. |
| XPath | XPath expression | Bind biến/parameter, biểu thức cố định. |
| Template | Template source/expression | Không biên dịch input thành template; sandbox khi cần. |
| HTML/XSS | HTML/DOM/JS context | Output encoding đúng context, text node, sanitizer khi cần. |
| Prompt AI | Ngôn ngữ tự nhiên trong nội dung chưa tin cậy | Giữ ranh giới chỉ thị/dữ liệu và quyền tool. |

Ví dụ: một giá trị `cn` đọc từ LDAP có thể an toàn trong filter **nhưng không an toàn nếu đưa thẳng vào `innerHTML`**. Khi chuyển dữ liệu từ LDAP sang SQL, phải bind tham số SQL; khi xuất ra HTML, render như text hoặc encode theo context.

Đây là nguyên tắc **phòng vệ tại sink**: dữ liệu không trở thành “trusted forever” chỉ vì đã qua một encoder ở nơi khác.

## 15. Các sai lầm phổ biến

### 15.1. Blacklist dấu sao hoặc dấu ngoặc thay cho escaping

Chặn mọi dấu `*` hay `(` có thể phá dữ liệu hiển thị hợp lệ. Nếu field thực sự chỉ cho phép ASCII username, có thể validate theo allowlist; nhưng để bảo vệ **ngữ cảnh filter**, vẫn nên dùng bind/escape.

### 15.2. Escape toàn bộ filter string

Không áp dụng `escape_filter_chars` lên toàn bộ `"(&(objectClass=person)(uid=...))"`, vì bạn sẽ biến cả dấu ngoặc/toán tử cần thiết thành ký tự dữ liệu. **Chỉ escape các assertion value do nguồn ngoài cung cấp**, sau đó kết hợp với cấu trúc cố định.

### 15.3. Dùng DN escaping cho filter value

Hai ngữ cảnh có ký tự đặc biệt khác nhau. Việc dùng nhầm có thể dẫn đến filter sai hoặc còn ký tự có ý nghĩa. Tên hàm phải gắn với cú pháp đích, không chỉ có chữ “LDAP escape”.

### 15.4. Escape ở frontend rồi tin client

Client có thể bỏ qua UI, sửa request hoặc gửi trực tiếp API. Backend phải validate và encode/bind tại sink. Không dựa vào JavaScript minify, tên endpoint khó đoán hoặc Base64.

### 15.5. Escape hai lần, sau đó tự unescape

Nếu dữ liệu được lưu ở dạng đã escaped rồi escape lần nữa lúc search, hệ thống có thể tìm nhầm chuỗi literal như `\2a`. Nếu code tự unescape trước khi gửi, nó có thể phục hồi dấu sao theo nghĩa toán tử. Nên lưu dữ liệu gốc/canonical theo nghiệp vụ và escape đúng một lần khi tạo filter.

### 15.6. Tin rằng filter đúng nghĩa là người dùng có quyền

`(uid=mai)` có thể tìm đúng entry, nhưng API chưa chắc được phép trả `memberOf`, số điện thoại hay dữ liệu tổ chức. Phải giới hạn attribute và xác minh quyền theo identity/nhóm/phạm vi.

### 15.7. Đặt base DN hoặc attribute tùy ý từ request

Dù value đã escape, nếu client được chọn `search_base`, `search_scope` hoặc tên attribute, query vẫn có thể đọc dữ liệu ngoài nhu cầu. Những phần cấu trúc này phải do ứng dụng cố định hoặc ánh xạ từ lựa chọn allowlist kèm authorization.

### 15.8. Đưa giá trị đã lưu trở lại filter không an toàn

Một `displayName` đã được lưu từ trước hoặc nhận qua webhook vẫn là dữ liệu bên ngoài về mặt bảo mật. Khi dùng làm filter ở job sau, cần bind/escape lại theo ngữ cảnh hiện tại để tránh **second-order injection**.

### 15.9. Chỉ xem HTTP 200/400 để đánh giá bảo mật

Một API có thể trả lỗi sau khi đã chạy search quá rộng, log nhiều entry hoặc phát tác vụ khác. Kiểm thử phải quan sát **filter cuối cùng, số entry được đọc, thuộc tính được sử dụng và side effects**, không chỉ status code.

## 16. Kiểm thử LDAP filter encoding

Mục tiêu không phải tìm một vài chuỗi “nguy hiểm”, mà là chứng minh **bất biến cấu trúc**: thay đổi assertion value từ client không được làm thay đổi cây filter, tên attribute hoặc điều kiện phạm vi do server chọn.

### Ma trận kiểm thử

| Nhóm test | Input | Kỳ vọng |
|---|---|---|
| Giá trị bình thường | `mai` | Filter equality chính xác, kết quả đúng. |
| Dấu sao literal | `*` | Tạo `\2a` trong assertion value; **không** tạo presence filter ngoài ý định. |
| Dấu sao giữa giá trị | `dev*ops` | `dev\2aops`; không vô tình tạo substring filter. |
| Dấu ngoặc | `team(blue)` | `team\28blue\29`; cây filter không đổi. |
| Backslash | `corp\dev` | `corp\5cdev`. |
| NUL | Byte NUL trong input | Được escape `\00` hoặc bị validation từ chối theo schema. |
| Unicode hợp lệ | `Đặng`, `é`, emoji | Tìm/escape nhất quán với UTF-8 và matching rule. |
| Unicode không hợp lệ | Lone surrogate hoặc byte hỏng | Từ chối/chuẩn hóa theo chính sách, không im lặng thay dữ liệu. |
| Giá trị rỗng | `""` | Từ chối nếu uid/prefix bắt buộc; không trở thành presence filter vô ý. |
| Giá trị dài | Trên ngưỡng endpoint | Từ chối trước khi search. |
| Kiểu sai | Array/object/null thay string | Runtime validation từ chối. |
| Key trùng | Hai giá trị `uid` trong query | Tầng parse có quy tắc nhất quán; không tự chọn ngẫu nhiên. |
| Field/attribute động | Client yêu cầu tìm field không cho phép | Bị từ chối bằng allowlist. |
| Prefix search | `Ma*` làm prefix | Dấu `*` của client là literal; chỉ wildcard do server tạo có tác dụng. |
| Quyền ngoài OU | Entry thuộc khu vực không được phép | Không nằm trong search scope hoặc bị authorization từ chối. |
| Filter OR | Tìm theo uid hoặc email | Các giá trị đều bind/escape, AND scope bắt buộc giữ nguyên. |
| Thư mục lớn | Prefix phổ biến, nhiều entry | Có count limit, time limit, rate limit và phân trang đúng chính sách. |
| Referral/alias | Directory trả referral ngoài phạm vi | Client tuân chính sách, không tự truy cập server không tin cậy. |
| Đăng nhập | Password rỗng, DN không rõ hoặc nhiều kết quả | Không coi là authenticated; xử lý kết quả an toàn. |
| Kết quả trả HTML | `cn` có ký tự HTML đặc biệt | Được output encoding/text rendering theo context. |

### Kiểm thử encoder riêng

Với ví dụ TypeScript ở trên, so sánh chuỗi output một cách **chính xác theo byte** hoặc so sánh dưới dạng escaped text:

```text
raw:       *
escaped:   \2a

raw:       a(b)
escaped:   a\28b\29

raw:       corp\dev
escaped:   corp\5cdev
```

Những test này hữu ích, nhưng **không chứng minh** toàn bộ truy vấn an toàn. Một người viết code vẫn có thể encode value đúng nhưng nối raw `attribute`, `baseDN` hoặc một filter fragment khác do client cung cấp.

### Integration test trên directory thử nghiệm

1. Dùng một directory **dành riêng cho kiểm thử** hoặc dữ liệu giả; tránh chạy filter thử nghiệm trên hệ thống production.
2. Tạo vài entry có `uid`/`cn` chứa dấu sao literal, ngoặc, dấu gạch chéo ngược và Unicode hợp lệ nếu schema directory cho phép.
3. Với equality search, xác minh input `*` không tìm tất cả entry có `uid`.
4. Với prefix search, xác minh chỉ wildcard do code sở hữu được dùng.
5. Thử tìm entry ngoài OU/quyền, xác minh giới hạn scope và quyền đọc.
6. Kiểm tra time/count limit, lỗi directory/referral, hành vi TLS/bind và cách ứng dụng báo lỗi.
7. Quan sát trường hợp LDAP trả nhiều entry hoặc 0 entry khi quy trình mong đúng một entry; không tự chọn entry đầu rồi coi là đã xác thực.
8. Dùng instrumentation trong test để khẳng định filter expression cố định, tham số được escape và số lượng thuộc tính trả về đúng hợp đồng.

Khi log, không ghi password, credential, session token hoặc toàn bộ thuộc tính thư mục nhạy cảm. Có thể log tên chức năng, thời gian search, số kết quả, mã lỗi và metadata được phép.

## 17. Bài tập tình huống: API tra cứu nhân viên và đăng nhập

Một hệ thống có hai chức năng:

- `GET /directory/people?uid=...`: tra cứu nhân viên theo uid.
- `POST /auth/login`: nhận uid/password, xác thực qua LDAP.

Đoạn code hiện tại:

```java
String uid = request.getParameter("uid");

String filter = "(&(objectClass=person)(uid=" + uid + "))";

NamingEnumeration<SearchResult> matches =
    ctx.search("dc=example,dc=com", filter, controls);

// Sai thiết kế nếu coi "tìm được người" là "đăng nhập thành công".
if (matches.hasMore()) {
    issueSessionToken();
}
```

**Câu hỏi:**

1. Điều gì xảy ra về mặt ngữ nghĩa nếu `uid` là dấu `*` mà không được escape?
2. Hãy nêu filter cần tạo để tìm một uid có dấu sao literal.
3. Cần thay đoạn nối chuỗi bằng API JNDI nào?
4. Vì sao dùng `dc=example,dc=com` rộng có thể tạo rủi ro ngay cả khi filter được escape đúng?
5. Vì sao `matches.hasMore()` không chứng minh người gửi biết password?
6. Nếu bổ sung tìm theo email, tên attribute nên lấy từ đâu?
7. Nếu entry tìm thấy có `cn` chứa ký tự HTML, cần gì khi đưa vào giao diện?
8. Những ca test nào giúp xác minh không có rò rỉ danh sách nhân viên và không đăng nhập nhầm?

**Gợi ý lời giải:**

- `(uid=*)` là presence filter; `(uid=\2a)` mới tìm literal `*`.
- Dùng `ctx.search(base, "(&(objectClass=person)(uid={0}))", new Object[]{uid}, controls)` hoặc builder/encoder filter chuyên dụng tương đương.
- Giới hạn base DN, scope, count/time và attributes theo nhu cầu; account LDAP có quyền tối thiểu.
- Để đăng nhập, phải xác minh credential bằng cơ chế LDAP bind/chính sách xác thực phù hợp trên kết nối bảo mật; không coi kết quả search là xác thực.
- Chỉ chọn attribute từ enum/allowlist của server; không nhận raw filter string từ client.
- Render kết quả LDAP vào HTML bằng text node hoặc output encoding theo context.
- Test với input literal `*`, ngoặc, backslash, Unicode, password rỗng, nhiều entry, entry ngoài OU, timeouts và quyền người dùng.

## 18. Checklist code review

- [ ] Đã xác định rõ LDAP search filter là ngôn ngữ truy vấn cần bảo vệ, không chỉ một chuỗi văn bản.
- [ ] Mọi input từ query/body/headers/file/service khác/database đã lưu được coi là chưa tin cậy tại thời điểm đưa vào filter.
- [ ] Giá trị filter được bind bằng API đáng tin hoặc escape theo **RFC 4515**.
- [ ] Khi tự escape, xử lý đúng `*`, `(`, `)`, `\`, NUL và byte UTF-8 theo hợp đồng.
- [ ] Không nhầm RFC 4515 filter escaping với RFC 4514 DN/RDN escaping.
- [ ] Không escape toàn bộ filter expression và không decode/unescape thêm sau khi đã escape value.
- [ ] Cấu trúc AND/OR/NOT, tên attribute, objectClass, toán tử, filter fragment do server xác định hoặc được giới hạn bằng allowlist.
- [ ] Với wildcard search, ký tự `*` do server thêm có chủ đích, còn dấu sao từ input được escape.
- [ ] Runtime validation kiểm tra kiểu, độ dài, giá trị rỗng, Unicode và định dạng nghiệp vụ.
- [ ] Base DN, search scope, các thuộc tính trả về và referral policy bị giới hạn theo quyền.
- [ ] Search có count/time limit, quota/rate limit và xử lý lỗi riêng; query rộng không làm cạn tài nguyên.
- [ ] Kết nối LDAP sử dụng TLS với chứng chỉ được xác minh, account chỉ có quyền tối thiểu.
- [ ] Lookup LDAP không được xem là authentication; password rỗng và bind không rõ danh tính bị từ chối.
- [ ] Authorization được kiểm tra độc lập trước khi tiết lộ entry hoặc thuộc tính nhạy cảm.
- [ ] Dữ liệu LDAP đưa sang HTML/SQL/NoSQL/template/AI được bảo vệ theo **ngữ cảnh đích mới**.
- [ ] Test bao gồm dấu sao literal, ngoặc, backslash, NUL, Unicode, key lặp, prefix search, cross-OU, referral, login và data exposure.

## Ghi nhớ

**LDAP filter encoding giữ dữ liệu đầu vào ở vai trò assertion value, không để nó trở thành cú pháp truy vấn.** Theo RFC 4515, các ký tự `*`, `(`, `)`, `\` và NUL có biểu diễn escape tương ứng `\2a`, `\28`, `\29`, `\5c` và `\00`. Ưu tiên **API bind filter arguments** hoặc encoder được thư viện LDAP duy trì; không dùng DN escaping cho filter, cũng không ghép raw input vào tên attribute, base DN hoặc filter fragment. Sau bước encoding, vẫn phải validate, giới hạn scope/tài nguyên, xác thực credential đúng cách, phân quyền kết quả và bảo vệ theo ngữ cảnh khi dữ liệu được dùng ở SQL, HTML hoặc những sink khác.
