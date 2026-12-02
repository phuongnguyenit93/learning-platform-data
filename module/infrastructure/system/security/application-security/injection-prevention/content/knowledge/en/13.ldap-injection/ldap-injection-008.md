# LDAP authentication query: truy vấn xác thực an toàn trước LDAP injection

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả **LDAP authentication query** và phân biệt truy vấn tìm tài khoản (*search*) với thao tác **bind** để xác minh mật khẩu.
2. Giải thích LDAP injection khi dữ liệu từ HTTP, mobile, webhook hoặc cấu hình được ghép thành **LDAP search filter** hay **Distinguished Name (DN)**.
3. Xây dựng luồng xác thực **service bind → search an toàn → xác minh đúng một kết quả → user bind** mà không đặt password vào filter.
4. Phân biệt escaping của **LDAP search filter** theo RFC 4515 với escaping của **DN/RDN** theo RFC 4514; sử dụng API theo ngữ cảnh thay vì tự thay thế chuỗi.
5. Nhận diện rủi ro **empty-password/unauthenticated bind**, tìm kiếm mơ hồ, alias/referral, TLS không kiểm chứng, quyền service account và lỗi cấp quyền sau khi đăng nhập.
6. Thiết kế bảng kiểm, bài test và cách xử lý lỗi chứng minh người dùng không thể thay đổi biểu thức lọc hoặc đăng nhập thành danh tính khác.

## 1. LDAP authentication query nằm ở đâu trong quy trình đăng nhập?

**LDAP (Lightweight Directory Access Protocol)** là giao thức truy cập directory, thường dùng để tìm tài khoản, thuộc tính, nhóm và tổ chức danh tính. Một entry được định danh bằng **Distinguished Name (DN)**, ví dụ:

```text
uid=alice,ou=people,dc=example,dc=test
```

Một dịch vụ có thể nhận `username` và `password`, dùng tài khoản dịch vụ để tra DN của user, rồi thực hiện **bind** với DN đó cùng password để xác minh thông tin đăng nhập.

```mermaid
flowchart TD
    A["Client gửi username + password qua TLS"] --> B["API parse, kiểm tra input và rate limit"]
    B --> C["Service bind vào LDAP bằng kết nối bảo mật"]
    C --> D["Search filter: uid bằng username đã encode/bind"]
    D --> E{"Tìm thấy đúng một entry hợp lệ?"}
    E -- "Không" --> X["Từ chối đăng nhập"]
    E -- "Có" --> F["Lấy DN từ kết quả directory"]
    F --> G["User bind với password không rỗng"]
    G --> H{"Bind được xác thực?"}
    H -- "Không" --> X
    H -- "Có" --> I["Kiểm tra account policy + authorization"]
    I --> J["Tạo session/token với scope phù hợp"]
```

Điểm đặc biệt: **LDAP search không tự xác minh mật khẩu**. Kết quả tìm thấy entry chỉ nói rằng một entry phù hợp filter. Việc xác thực password trong mô hình này nằm ở **user bind** và các chính sách của hệ thống danh tính. Ngược lại, một kết quả bind thành công cũng chưa tự động cấp quyền vào mọi chức năng của ứng dụng.

Một số directory sử dụng cơ chế khác, chẳng hạn Active Directory, SASL/Kerberos hoặc identity provider đứng trước LDAP. Khi đó kiến trúc và cấu hình cụ thể có thể khác, nhưng nguyên tắc cốt lõi vẫn là **không biến dữ liệu người dùng thành cú pháp lọc hoặc danh tính có quyền**.

## 2. Lỗ hổng xảy ra khi ghép username vào LDAP filter

Một LDAP search filter hợp lệ có thể trông như sau:

```text
(&(objectClass=person)(uid=alice))
```

Ở đây `&` là phép AND; `(objectClass=person)` và `(uid=alice)` là các điều kiện. `uid` là **tên thuộc tính trong cú pháp filter**, còn `alice` là **giá trị cần tìm**.

Nếu ứng dụng tạo filter bằng nối chuỗi:

```python
# KHÔNG AN TOÀN: username do client kiểm soát làm thay đổi cú pháp LDAP.
username = request_json["username"]
ldap_filter = "(&(objectClass=person)(uid=" + username + "))"
directory.search(search_filter=ldap_filter)
```

thì dữ liệu từ request được chèn vào ngôn ngữ điều khiển. Ví dụ payload minh họa:

```text
*)(|(uid=*))
```

Filter được tạo có thể trở thành:

```text
(&(objectClass=person)(uid=*)(|(uid=*)))
```

Biểu thức này không còn kiểm tra một `uid` cụ thể: `uid=*` là presence filter và nhánh OR cũng chỉ cần có thuộc tính `uid`. Tùy directory/schema, kết quả có thể mở rộng ra nhiều entry.

**Không đồng nhất filter injection với việc tự động vượt qua mật khẩu.** Nếu ứng dụng vẫn chọn đúng một DN và yêu cầu user bind bằng password hợp lệ, việc thay filter chưa đủ để tự xác thực thành người khác. Tuy nhiên, hệ thống có thể nguy hiểm nếu:

- Chỉ cần `search` tìm thấy entry là cho đăng nhập, không kiểm tra user bind.
- Lấy entry đầu tiên trong danh sách kết quả và gán danh tính/role không đúng.
- Bind bằng password rỗng, rồi coi kết nối thành công là user đã được xác thực.
- Ghép thêm điều kiện nhóm hoặc trạng thái tài khoản vào filter rồi để input phá vỡ logic đó.
- Trả dữ liệu directory quá rộng, tạo rò rỉ thông tin hoặc gây tải tìm kiếm.

Lỗi bảo mật xuất hiện ở **ranh giới filter syntax / assertion value**. Chỉ cấm từ khóa SQL hay dấu nháy đơn là không đủ, bởi ngữ pháp LDAP dùng những ký tự điều khiển khác.

## 3. Hai ngữ cảnh escaping khác nhau: filter và DN

LDAP có **ít nhất hai ngữ cảnh** cần xử lý riêng:

| Ngữ cảnh | Vai trò | Các ký tự cần lưu ý | Cơ chế phù hợp |
| --- | --- | --- | --- |
| **LDAP search filter** | Điều kiện như `(uid=value)` | `*`, `(`, `)`, backslash và NUL | Filter builder/parameterized search; filter escaping theo RFC 4515 |
| **DN/RDN** | Tên entry như `uid=value,ou=people,...` | Dấu phẩy, cộng, nháy kép, backslash, `<`, `>`, `;`, `=`, khoảng trắng đầu/cuối, `#` đầu | DN/RDN builder hoặc escaping theo RFC 4514 |

### LDAP filter escaping theo RFC 4515

Những ký tự sau phải được biểu diễn đúng ngữ cảnh khi xuất hiện như **giá trị literal** trong filter:

| Giá trị literal cần tìm | Biểu diễn escape trong filter |
| --- | --- |
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| Backslash | `\5c` |
| NUL | `\00` |

Ví dụ username là một dấu sao literal, filter đúng phải tìm **ký tự `*`**, không được vô tình chuyển thành presence filter:

```text
Sai nếu muốn khớp literal:
  (uid=*)

Đúng về ngữ nghĩa filter literal:
  (uid=\2a)
```

RFC 4515 còn quy định cách biểu diễn octet UTF-8 và xử lý chuỗi không hợp lệ. Không tự viết hàm thay thế từng ký tự nếu thư viện LDAP đã cung cấp **filter escaping** đáng tin: các trường hợp backslash, thứ tự escaping, Unicode và NUL dễ gây lỗi.

### DN escaping theo RFC 4514 không thay thế filter escaping

Một chuỗi như `Smith, Jane` có dấu phẩy mang ý nghĩa phân tách **RDN** nếu ghép thẳng vào DN. Nhưng escaping dấu phẩy của DN không bảo vệ các phép `&`, `|` hay wildcard trong **filter**. Tương tự, encoding cho HTML, URL, SQL hoặc JSON không thay thế encoding dành riêng cho LDAP.

Quy tắc thực hành: **search filter nhận filter-encoded assertion value; DN nhận thành phần DN được escape theo RFC 4514; password truyền trực tiếp qua API bind**, không được đưa vào một biểu thức LDAP do developer ghép chuỗi.

## 4. Quy trình xác thực an toàn: tìm DN, rồi bind như người dùng

Giả sử ứng dụng quản lý tài khoản dưới `ou=people,dc=example,dc=test`, theo username là thuộc tính `uid`. Một luồng chuẩn có thể gồm:

1. Nhận request qua HTTPS, giới hạn độ dài và loại dữ liệu. Nếu `username` là object, array, `null` hoặc chuỗi ngoài hợp đồng thì từ chối.
2. **Từ chối password rỗng trước mọi bind**; không dùng phép kiểm tra như `if password is not None` vì nó vẫn chấp nhận chuỗi rỗng.
3. Thiết lập kết nối directory đã xác thực chứng chỉ TLS bằng LDAPS hoặc StartTLS đúng chuẩn.
4. Dùng tài khoản **service account chỉ có quyền tìm thuộc tính tối thiểu**, không dùng directory admin.
5. Chọn một base DN và search scope do ứng dụng quản lý; tìm qua filter có giá trị `uid` được encode/bind đúng cách, kết hợp điều kiện object class nếu cần.
6. Yêu cầu **đúng một entry** theo hợp đồng. Trả về 0 hoặc nhiều hơn 1 entry đều không được chọn tùy tiện bản ghi đầu tiên.
7. Lấy DN thực tế của entry từ LDAP API, không dựng bằng cách nối input chưa xử lý vào DN.
8. Trên một connection bind riêng (hoặc connection được quản lý tách biệt), thực hiện **user bind với DN và password do người dùng cung cấp**. Chỉ chấp nhận khi cơ chế xác thực phù hợp thành công.
9. Kiểm tra trạng thái/khóa tài khoản, role hoặc group membership theo chính sách. Xác thực thành công **không** có nghĩa có quyền vào mọi tài nguyên.
10. Tạo session/token ngắn hạn với scope thích hợp; ghi audit event không chứa password hoặc LDAP credential.

Điểm cần chú ý: không chạy user bind trên connection service chung rồi tái sử dụng connection ấy cho request khác. Việc thay đổi identity của connection pool nếu không reset đúng có thể gây nhầm quyền và rò rỉ ngữ cảnh.

## 5. Ví dụ Python ldap3: escape filter và bind riêng

Ví dụ giáo dục sau dùng thư viện `ldap3` và các API có tên phổ biến. Cấu hình thực tế cần certificate trust, timeout, rate limit, chính sách tài khoản và xử lý lỗi phù hợp.

```python
import ssl
from ldap3 import (
    Server, Connection, Tls, SIMPLE, SUBTREE, NONE
)
from ldap3.utils.conv import escape_filter_chars

DIRECTORY_HOST = "directory.example.test"
BASE_DN = "ou=people,dc=example,dc=test"
SERVICE_DN = "uid=app-reader,ou=services,dc=example,dc=test"

def authenticate_with_ldap(username: str, password: str, service_password: str) -> bool:
    if not isinstance(username, str) or not (1 <= len(username) <= 128):
        return False
    if "\x00" in username:
        return False
    if not isinstance(password, str) or not password:
        # Một số cấu hình LDAP hỗ trợ unauthenticated bind nếu password rỗng.
        return False

    tls = Tls(validate=ssl.CERT_REQUIRED)
    server = Server(
        DIRECTORY_HOST, port=636, use_ssl=True,
        tls=tls, get_info=NONE, connect_timeout=5
    )

    safe_uid = escape_filter_chars(username)
    search_filter = "(&(objectClass=person)(uid=" + safe_uid + "))"
    # Base DN, thuộc tính uid và cấu trúc logic filter do server quyết định.

    with Connection(
        server, user=SERVICE_DN, password=service_password,
        authentication=SIMPLE, auto_bind=True
    ) as service:
        ok = service.search(
            search_base=BASE_DN,
            search_filter=search_filter,
            search_scope=SUBTREE,
            attributes=["uid"],
            size_limit=2,
            time_limit=5,
        )
        if not ok or len(service.entries) != 1:
            return False
        user_dn = service.entries[0].entry_dn

    user_connection = Connection(
        server, user=user_dn, password=password,
        authentication=SIMPLE, auto_bind=False
    )
    try:
        return bool(user_connection.bind())
    finally:
        user_connection.unbind()
```

Điểm được minh họa:

- `escape_filter_chars` là API **filter escaping**, không phải DN escaping.
- `search_filter` chỉ chứa cú pháp cố định và một giá trị `uid` đã được encode.
- `size_limit=2` giúp phát hiện nhiều kết quả; không phải cơ chế thay thế kiểm tra `len(...)=1`.
- `entry_dn` lấy từ kết quả directory, không được tạo từ username raw.
- User bind dùng **password nguyên vẹn**, không ghép password vào filter, không escape password như filter.
- Service bind và user bind dùng các connection tách biệt.

Đây là **ví dụ mô phỏng luồng cơ bản**, chưa phải hàm production hoàn chỉnh: cần xử lý exception để không phân biệt user tồn tại hay không, bảo đảm danh sách CA/hostname verification trong hạ tầng thực, giới hạn connection và request, kiểm tra trạng thái tài khoản, xử lý referral/alias theo policy, giám sát sự cố directory và audit. Ngoài ra, `True` ở cuối chỉ biểu thị user bind đã được xác thực; ứng dụng vẫn phải thực thi **authorization**.

Không nên bỏ TLS hay đặt `validate=ssl.CERT_NONE` chỉ để kết nối LDAP “chạy được”. Việc xác minh certificate chain, hostname và phiên bản TLS phải được kiểm tra trên cấu hình thực tế.

## 6. Ví dụ Java JNDI: filter có tham số thay cho nối chuỗi

Java JNDI cung cấp overload của `DirContext.search` với **filter expression và filter arguments**. LDAP provider xử lý những phần tử `{0}`, `{1}` theo ngữ cảnh argument của filter, thay vì developer tự nối dữ liệu không tin cậy thành cú pháp.

```java
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;
import javax.naming.NamingEnumeration;

String username = validatedUsername;
String baseDn = "ou=people,dc=example,dc=test";
String filter = "(&(objectClass=person)(uid={0}))";

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setCountLimit(2);
controls.setTimeLimit(5000); // Mili-giây theo JNDI.
controls.setReturningAttributes(new String[] {"uid"});

// serviceContext đã được bind bằng service account trên LDAPS/StartTLS
// với xác minh certificate và quyền tìm kiếm tối thiểu.
NamingEnumeration<SearchResult> entries =
    serviceContext.search(
        baseDn, filter, new Object[] {username}, controls
    );

String userDn;
try {
    if (!entries.hasMore()) {
        throw new SecurityException("Invalid credentials");
    }
    SearchResult result = entries.next();
    if (entries.hasMore()) {
        throw new SecurityException("Ambiguous directory identity");
    }
    userDn = result.getNameInNamespace();
} finally {
    entries.close();
}
```

Đoạn này **chỉ minh họa phần search**; bước tiếp theo vẫn phải tạo user bind riêng với `userDn` và password **không rỗng**, đóng context sau khi xác minh. `serviceContext` là một `DirContext` đã được cấu hình trước, còn `validatedUsername` đến từ lớp parse/runtime validation.

Các phương thức trong từng LDAP SDK có thể khác nhau; với thư viện có **filter builder** hoặc API equality filter, nên dùng API đó khi có thể. Nếu tự escape khi dùng JNDI filter arguments, có thể gây **double escaping**, làm thay đổi username hợp lệ. Hãy xác định chính xác layer nào chịu trách nhiệm escaping.

## 7. Password không được đặt trong search filter

Một anti-pattern nguy hiểm là tìm tài khoản bằng filter chứa cả tên đăng nhập và password:

```text
KHÔNG NÊN:
  (&(uid=<username>)(userPassword=<password>))
```

Cách này có nhiều vấn đề: trường mật khẩu có thể không truy cập được hoặc được lưu dưới dạng hash, cách so sánh khác chính sách authentication của directory, dễ làm lộ bí mật trong filter/log, và tạo thêm bề mặt injection nếu nối chuỗi.

**Directory bind** (hoặc cơ chế xác thực được nhà cung cấp directory hỗ trợ) mới là nơi xác minh mật khẩu theo chính sách. Nên nhớ:

- Không log, đưa vào URL query hoặc giữ lâu password dưới dạng text.
- Đặt kết nối bảo mật và kiểm chứng server trước khi chuyển password.
- Từ chối password rỗng **trước** thao tác bind. Trong LDAP, “unauthenticated bind” có thể cho phép truyền DN cùng password rỗng nhưng **không xác thực** danh tính đó; client không được coi response thành công là user đã đăng nhập.
- Phân biệt “invalid credentials” với lỗi TLS/network/LDAP unavailable **ở log nội bộ**, nhưng phản hồi bên ngoài nên thống nhất, tránh tiết lộ account enumeration.
- Không dùng thành công của **service bind** làm bằng chứng user đã được xác thực. Service bind chỉ xác thực tài khoản ứng dụng dùng để tìm người dùng.

Nếu doanh nghiệp yêu cầu MFA, lockout hoặc xác thực liên kết, luồng đăng nhập phải tích hợp những cơ chế tương ứng; một bước LDAP bind thành công không tự chứng minh đã qua mọi kiểm soát bắt buộc.

## 8. Lookup đúng một entry và bảo vệ danh tính

Đối với authentication query, tính **đơn trị** của kết quả quan trọng không kém việc escape filter.

```text
0 entry   → tài khoản không được tìm thấy theo chính sách
1 entry   → có thể tiếp tục thử user bind
2+ entry  → cấu hình/identity không rõ ràng, phải từ chối
```

Không nên gọi `entries[0]` rồi bỏ qua các kết quả khác. Trong directory thực tế, nhiều OU hoặc domain có thể có `uid` trùng nhau; filter có thể không đủ ràng buộc object class hoặc scope. Việc chọn “bản ghi đầu tiên” phụ thuộc thứ tự trả về không ổn định và có thể dẫn tới nhầm principal.

Các biện pháp:

1. Định nghĩa **thuộc tính đăng nhập** và base DN cố định theo chính sách (ví dụ `uid`, `userPrincipalName` hoặc thuộc tính do directory quản lý).
2. Kiểm tra uniqueness trong phạm vi được chấp nhận; thay đổi schema/process nếu directory có tên không duy nhất.
3. Xác định rõ quy tắc chuyển hoa/thường, Unicode normalization, whitespace và alias; không tự diễn giải username theo một chuẩn rồi để LDAP dùng chuẩn khác mà không test.
4. Không cho client quyết định search base, search scope, filter attribute hoặc các phép OR/NOT tùy ý.
5. Giới hạn số kết quả và thời gian; xử lý size limit exceeded/referral theo chính sách an toàn. **Không** coi một kết quả bị cắt do size limit là bằng chứng duy nhất.
6. Chọn account hợp lệ theo chính sách tổ chức: disabled/locked/expired, điều kiện nhóm, chính sách password và các yêu cầu MFA nếu áp dụng.

Tình huống đặc biệt: directory có alias hoặc referral sang hệ thống khác. Nếu ứng dụng tự động đi theo referral không kiểm soát, nó có thể gửi credential hoặc truy vấn đến server ngoài danh sách tin cậy. Hãy xác định rõ nhà cung cấp, referral policy, TLS và domain hợp lệ; kiểm thử cả trường hợp bị đổi đích.

## 9. Search filter cho nhóm và điều kiện nghiệp vụ

Trong hệ thống doanh nghiệp, ứng dụng có thể cần lọc người dùng thuộc `objectClass=person`, đang hoạt động hoặc thuộc một tổ chức nhất định. Không cho client quyết định phần logic này:

```text
Mẫu filter do server quy định:
  (&
     (objectClass=person)
     (uid={login})
     (accountStatus=active)
  )
```

`{login}` ở trên là placeholder ở mức **minh họa**, không phải cú pháp LDAP chuẩn; khi triển khai phải dùng filter builder/JNDI args hoặc escape RFC 4515.

Không nên tự nối `(&(uid=` + username + `)(memberOf=` + clientRole + `))`. Khi đó `clientRole` có thể phá filter hoặc tự tuyên bố nhóm có quyền.

Nếu kiểm tra group membership từ directory:

- Chỉ dùng kết quả từ directory đã xác thực và chỉ ánh xạ **các nhóm được cấu hình tin cậy** sang role ứng dụng.
- Xác định có theo nested groups/referrals hay không; mỗi cách có ngữ nghĩa và chi phí khác nhau.
- Kiểm tra quyền theo **hành động và đối tượng**, không chỉ kiểm tra user có thuộc một nhóm “admin” chung chung.
- Group membership có thể thay đổi sau khi tạo session: định nghĩa thời gian hiệu lực, revoke và revalidation phù hợp.
- Tránh đưa cả DN nhóm do client gửi vào filter hoặc so sánh với tên nhóm chưa chuẩn hóa.

**Authentication** và **authorization** vẫn khác nhau: user bind có thể thành công, nhưng principal đó có thể không được phép sử dụng chức năng admin hoặc xem dữ liệu tenant khác.

## 10. Direct DN bind: tránh ghép DN từ username raw

Một số directory cho phép xác thực trực tiếp bằng DN được xác định theo mẫu (ví dụ `uid=<login>,ou=people,...`). Khi đó ứng dụng có thể không cần service search, nhưng lại tạo một **DN construction sink**:

```python
# KHÔNG AN TOÀN: dấu phẩy hoặc ký tự DN có thể thay đổi cấu trúc.
user_dn = "uid=" + username + ",ou=people,dc=example,dc=test"
```

Nếu phải dựng DN:

1. Dùng **RDN/DN builder** của thư viện hoặc escaping theo RFC 4514, không dùng hàm escape filter.
2. Cố định tên thuộc tính `uid`, OU và các thành phần domain theo cấu hình đáng tin.
3. Bảo đảm mapping username ↔ DN là một-một theo chính sách. Nếu directory có thể di chuyển entry qua OU hoặc có nhiều alias, search lấy DN thực tế thường phù hợp hơn.
4. Từ chối password rỗng, xác minh TLS và xác thực bằng bind đúng cơ chế.
5. Giữ việc xác thực tách khỏi cấp quyền; không trao role chỉ vì DN có vẻ thuộc `ou=admins`.

Một username chứa `(` có thể cần xử lý trong filter, nhưng dấu phẩy, khoảng trắng và `+` có ý nghĩa đáng chú ý trong DN. **Dùng nhầm hàm escape** là lỗi thường gặp khi cố tái sử dụng một “sanitizeLDAP” cho cả hai nơi.

## 11. TLS, LDAP bind, pooling và quyền tài khoản dịch vụ

Truy vấn LDAP authentication liên quan trực tiếp đến password; bảo vệ đường truyền và vòng đời kết nối là bắt buộc.

| Kiểm soát | Vì sao quan trọng | Gợi ý thực hiện |
| --- | --- | --- |
| LDAPS hoặc StartTLS | Tránh truyền credential và directory data trên kênh không bảo mật | Xác thực CA, tên host, phiên bản TLS; không tắt kiểm chứng |
| Service account quyền tối thiểu | Giới hạn dữ liệu có thể đọc và tác động khi lộ credential | Chỉ cho đọc thuộc tính cần tra user |
| Separate user bind | Không làm hỏng service connection pool | Tạo/đóng kết nối user theo phạm vi request |
| Reject empty password | Tránh nhầm unauthenticated bind thành login | Kiểm tra tại API boundary và trước mọi bind |
| Kết quả đúng một entry | Tránh gán sai identity | Count limit, check uniqueness, fail closed |
| Timeout và giới hạn tìm kiếm | Chặn lạm dụng truy vấn directory | Search time/size limit, connection timeout và rate limit |
| Referral/alias policy | Tránh gửi credential hoặc truy vấn đến đích không tin cậy | Giới hạn target directory và TLS, đánh giá referrals |
| Audit log an toàn | Điều tra brute force, enumeration và lỗi cấu hình | Ghi event/result, không ghi password, token hoặc filter nhạy cảm |

Khi dùng StartTLS, kết nối phải hoàn thành TLS handshake và xác minh server **trước khi simple bind bằng mật khẩu**. Với LDAPS, sử dụng URL/port và trust configuration phù hợp. Không fallback âm thầm về LDAP cleartext nếu TLS lỗi.

Kết nối LDAP có trạng thái **bind identity**. Nếu một connection được dùng để search dưới service account rồi rebind như một user mà vẫn trả vào pool, request kế tiếp có thể chạy với identity không mong muốn. Thiết kế pool cần định nghĩa rõ cách tạo, tái sử dụng, reset và đóng connection. Đối với user bind nhạy cảm, connection riêng thường giúp mô hình an toàn dễ đánh giá hơn.

## 12. Lỗi phản hồi và chống account enumeration

Một hệ thống xác thực có thể vô tình tiết lộ account tồn tại qua sự khác biệt:

```text
404 "Username không tồn tại"
401 "Sai mật khẩu"
403 "Tài khoản bị khóa"
```

Những thông điệp khác nhau cùng chênh lệch thời gian xử lý có thể giúp người ngoài dò danh sách user. Để giảm rủi ro:

- Trả thông báo xác thực thất bại **nhất quán** cho các trường hợp không tìm thấy và mật khẩu sai, phù hợp với UX và chính sách bảo mật.
- Ghi lý do nội bộ bằng mã sự kiện, không ghi credential hoặc raw password.
- Áp dụng rate limit, lockout phù hợp và cảnh báo thử đăng nhập bất thường, tránh tạo điều kiện DoS vào directory bằng lockout hàng loạt.
- Phân biệt lỗi kết nối directory hoặc lỗi TLS trong giám sát nội bộ; không cho phép “fail open” khi LDAP không sẵn sàng.
- Đặt thời gian chờ và xử lý retry có kiểm soát; không biến mỗi request thành hàng trăm truy vấn LDAP.

Không thể bảo đảm mọi trường hợp có độ trễ giống hệt nhau chỉ bằng một thông báo lỗi. Vì vậy cần đánh giá cả timing side channels và chính sách rate limiting, thay vì chỉ ẩn chuỗi lỗi.

## 13. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai | Phương án đúng |
| --- | --- | --- |
| “LDAP không phải SQL nên không injection” | Filter và DN vẫn có cú pháp điều khiển | Filter builder/arguments; DN builder đúng ngữ cảnh |
| “Cấm dấu nháy đơn là đủ” | LDAP dùng `*`, `(`, `)`, backslash, NUL | Escape RFC 4515 hoặc API chuyên dụng |
| “Escape filter dùng được cho DN” | Filter và DN có ngữ pháp khác nhau | Phân biệt RFC 4515 và RFC 4514 |
| “Search thấy user là đăng nhập thành công” | Tìm entry không xác minh password | User bind hoặc cơ chế auth của directory |
| “Bind trả success luôn nghĩa là có danh tính user” | Empty password có thể tạo unauthenticated bind | Từ chối password rỗng, xác minh auth mode |
| “Kết quả đầu tiên luôn là đúng user” | Filter có thể khớp nhiều entry | Yêu cầu unique, fail closed |
| “Bind user hợp lệ là có quyền admin” | Authentication khác authorization | Kiểm tra role/group/scope theo policy |
| “Header X-Role, X-Tenant-Id là metadata tin cậy” | Client có thể tự tạo header | Lấy danh tính/quyền từ nguồn được xác minh |
| “LDAP qua mạng nội bộ không cần TLS” | Credential vẫn có thể bị nghe lén/MITM | LDAPS/StartTLS với certificate validation |
| “Service account quyền cao giúp đơn giản” | Tăng hậu quả khi lộ credential hoặc injection | Least privilege và audit |
| “Đã validate trên frontend nên LDAP filter an toàn” | Request có thể gửi trực tiếp; validation chưa tách syntax | Runtime validation + filter API đúng |
| “Dữ liệu lấy từ LDAP luôn an toàn để render” | Thuộc tính directory vẫn có thể chứa input không tin cậy | Output encoding theo sink, ví dụ DOM text |

## 14. Bộ kiểm thử cho LDAP authentication query

Kiểm thử chỉ nên thực hiện trên **directory thử nghiệm được phép** với ít nhất hai tài khoản và những tình huống có chủ đích. Dùng account giả, password thử nghiệm và dữ liệu không nhạy cảm.

| Tình huống | Dữ liệu/hành vi | Kết quả kỳ vọng |
| --- | --- | --- |
| User hợp lệ | Username đúng + password đúng | Search đúng một DN, user bind thành công |
| Sai password | Username tồn tại + password sai | Từ chối, không tạo session |
| Password rỗng | `password=""` | Từ chối trước khi gọi bind |
| Không có user | Username không tồn tại | Từ chối, không lộ sự tồn tại qua thông báo |
| Username sai kiểu | JSON object, array, null | Từ chối tại parser/runtime validation |
| Dấu sao literal | `username="*"` | Không trở thành presence filter `(uid=*)` |
| Ký tự filter | `(`, `)`, backslash, NUL | Escape/reject theo contract; không đổi cấu trúc |
| Filter injection | `*)(|(uid=*))` | Không nới rộng điều kiện; không đăng nhập bằng kết quả tìm kiếm |
| Dấu phẩy trong tên | `Smith, Jane` | Không đổi DN nếu dùng direct DN bind |
| Unicode | Username có dấu/chuỗi Unicode hợp lệ | Hành vi theo normalization/charset policy, không double escape |
| Nhiều entry trùng uid | Hai entry trong base DN | Từ chối ambiguity; không chọn entry đầu |
| Search quá rộng | Giá trị dài hoặc pattern nặng | Giới hạn scope, thời gian và kết quả |
| Referral | Entry trỏ sang LDAP server khác | Không gửi credential tới server ngoài policy |
| TLS sai | Certificate không đáng tin/hostname mismatch | Không gửi password; không fallback cleartext |
| Service account lỗi | Service bind thất bại | Không coi đó là user authenticated; xử lý lỗi |
| Group chưa đủ quyền | User bind thành công nhưng không thuộc nhóm | Login/feature bị chặn theo policy |
| Tenant khác | User tenant A cố truy cập B | Không được cấp scope tenant B |
| Session/pool | Login A rồi B trên connection tái sử dụng | Không rò identity hoặc quyền của A sang B |
| Brute force | Nhiều request thất bại | Rate limit/audit/alert hoạt động theo chính sách |
| Logging | Request chứa credential | Password và secret không xuất hiện trong log |

### Cách xác nhận filter an toàn

Test tại lớp repository/search có thể ghi nhận:

```text
Filter logic do server quyết định:
  AND(objectClass=person, uid=assertionValue)

Input:
  username = "*)(|(uid=*))"

Kỳ vọng:
  giá trị uid được encode như literal; AST của filter vẫn là
  một phép AND với đúng hai điều kiện ban đầu.
```

Nếu sử dụng JNDI filter arguments, test cần kiểm chứng API tự escape value. Nếu sử dụng ldap3 `escape_filter_chars`, kiểm tra các ký tự đặc biệt được encode đúng một lần. **Không chỉ dựa vào chuỗi log**: kết hợp test tích hợp với directory mẫu để xác minh số DN khớp, bind password và quyền cuối cùng.

Đối với kiểm thử account enumeration và timing, nên chạy trong môi trường được phép có rate limit thích hợp, tránh tác động đến tài khoản thật.

## 15. Bài tập tình huống: endpoint đăng nhập tích hợp LDAP

Một ứng dụng có endpoint `POST /login` nhận:

```json
{
  "username": "*)(|(uid=*))",
  "password": ""
}
```

Mã hiện tại (pseudocode) hoạt động như sau:

```python
username = body["username"]
password = body["password"]

ldap_filter = "(&(objectClass=person)(uid=" + username + "))"
users = ldap.search("ou=people,dc=example,dc=test", ldap_filter)

if users:
    user = users[0]
    if ldap.bind(user.dn, password):
        create_session(user.uid, role=user.role)
```

**Yêu cầu:** tìm các lỗ hổng, đề xuất luồng sửa và ít nhất năm ca kiểm thử.

**Gợi ý lời giải:**

1. `username` được ghép vào filter, có thể thay đổi điều kiện LDAP. Dùng filter builder/JNDI argument hoặc escape RFC 4515 khi chèn vào vị trí assertion value.
2. `password` rỗng chưa được từ chối; một số directory chấp nhận unauthenticated bind. Phải kiểm tra password không rỗng và đúng kiểu **trước** bind.
3. Chỉ kiểm tra `if users` rồi lấy `users[0]` làm identity là không đủ: phải giới hạn search, yêu cầu **đúng một entry**, xử lý duplicate và search lỗi theo hướng từ chối.
4. Service bind cần chạy trên kênh TLS đã xác thực và bằng tài khoản chỉ được quyền tìm kiếm tối thiểu. User bind phải dùng connection tách biệt, không đổi identity của pool dùng chung.
5. `user.role` không được tin mù quáng nếu mapping group/role chưa được kiểm soát. Xác thực xong vẫn phải kiểm tra role, group membership, tenant scope và account policy.
6. Không cho client chọn `base DN`, tên thuộc tính hay filter operator; mọi điều kiện cố định thuộc code server.
7. Trả lỗi login chung cho invalid username/password, log theo mã sự kiện, không lộ raw password; có rate limit/alert và không fail open khi directory unavailable.
8. Test: password rỗng; `*` literal; payload biến đổi filter; username có `(`/`)`/backslash; hai entry trùng uid; TLS invalid; user bind đúng nhưng thiếu nhóm; và session/pool giữa hai principal.

Mô hình sửa ở mức ý tưởng:

```text
parse body -> validate username/password
    -> verified service bind over TLS
    -> search with filter value encoding
    -> require exactly one unique DN
    -> user bind with non-empty password on separate connection
    -> account/group/tenant authorization
    -> issue scoped session
```

**Không coi bước tìm DN thành công là kết luận đăng nhập thành công.** Luồng xác thực chỉ hoàn tất khi user bind được xác minh và những yêu cầu account policy liên quan đã được đáp ứng.

## Ghi nhớ

**LDAP authentication query phải giữ cú pháp filter/DN tách biệt với dữ liệu từ client.** Đối với search, dùng filter builder hoặc argument binding, hay escape assertion value theo RFC 4515; đối với DN, dùng RDN/DN API theo RFC 4514. Tìm tài khoản bằng service account ít quyền và kết quả duy nhất, rồi thực hiện user bind với **password không rỗng** qua TLS được xác minh. Không đặt mật khẩu vào filter, không lấy entry đầu tiên tùy tiện và không coi user bind thành công là đủ quyền sử dụng mọi chức năng. Kết hợp validation ở API boundary, chính sách nhóm/tenant, quản lý connection, log không lộ bí mật, rate limit và kiểm thử để bảo vệ cả **LDAP injection** lẫn **vượt quyền khi đăng nhập**.
