# LDAP search base: giới hạn phạm vi truy vấn thư mục để phòng chống injection

LDAP (Lightweight Directory Access Protocol) được dùng để tìm và quản lý dữ liệu dạng cây như tài khoản nhân viên, nhóm, tổ chức, thiết bị hoặc chính sách. Một ứng dụng có thể truy vấn LDAP khi người dùng đăng nhập, khi cần tìm một đồng nghiệp hoặc khi xác định nhóm và quyền. Để tìm đúng nơi, LDAP search request cần một **search base**: distinguished name (DN) của nút gốc mà truy vấn bắt đầu.

**LDAP search base** không chỉ là một chuỗi cấu hình kỹ thuật. Nó xác định **vùng cây thư mục** mà lệnh tìm kiếm có thể duyệt, kết hợp với **search scope** và **search filter**. Nếu ứng dụng để dữ liệu không tin cậy tự chọn search base, người dùng có thể làm truy vấn chạy ở nhánh quá rộng hoặc ở một nhánh khác với mục đích nghiệp vụ. Nếu chuỗi DN được ghép tùy tiện từ input, cấu trúc đường dẫn LDAP cũng có thể bị thay đổi ngoài dự kiến.

Bài học thuộc chương **LDAP injection** của module phòng chống injection. Trọng tâm là phân biệt **base DN**, **filter** và **scope**; thiết kế allowlist vùng tìm kiếm; sử dụng API LDAP đúng cách; xử lý DN và filter escaping theo các quy tắc khác nhau; đồng thời kiểm soát quyền, referral, alias và tải truy vấn. Đây là một trường hợp cụ thể của nguyên tắc chung: **không để dữ liệu không tin cậy trở thành cú pháp điều khiển hoặc quyền truy cập**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích search base DN, relative distinguished name (RDN), search scope và filter trong một LDAP search request.
- Phân biệt **baseObject**, **singleLevel** và **wholeSubtree**, cùng ảnh hưởng của từng lựa chọn đối với vùng dữ liệu được tìm.
- Nhận diện rủi ro khi client chọn trực tiếp base DN, ghép DN từ tham số, mở rộng scope hoặc xử lý referral ngoài chính sách.
- Phân biệt escaping cho **LDAP DN/RDN** theo RFC 4514 và escaping cho **LDAP filter assertion value** theo RFC 4515.
- Thiết kế mapping enum → base DN **được server sở hữu**, gắn với quyền của user/tenant thay vì tin input.
- Sử dụng Java JNDI để tìm kiếm với base DN tin cậy, filter argument binding, scope cố định, danh sách attribute và giới hạn kết quả.
- Thiết kế kiểm thử cho giá trị chứa ký tự đặc biệt, cấu trúc DN, chọn nhánh ngoài quyền, scope mở rộng, referral và dữ liệu cross-tenant.

## 2. Cây LDAP và distinguished name

Dữ liệu trong LDAP được tổ chức thành các **entry** liên kết theo cấu trúc phân cấp. Mỗi entry có một **DN** định danh vị trí của nó trong cây. Các thành phần DN thường biểu diễn bằng **RDN** như **dc=example**, **ou=people**, **uid=alice**.

Giả sử một directory có cấu trúc:

~~~text
dc=example,dc=org
└── ou=people
    ├── ou=staff
    │   ├── uid=alice
    │   └── uid=bob
    └── ou=contractors
        └── uid=carol
~~~

DN đầy đủ của Alice có thể là:

~~~text
uid=alice,ou=staff,ou=people,dc=example,dc=org
~~~

Các khái niệm chính:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **RDN** | Thành phần định danh một entry tương đối với entry cha | **uid=alice** |
| **DN** | Định danh đường đi của entry trong cây LDAP | **uid=alice,ou=staff,ou=people,dc=example,dc=org** |
| **Search base** | DN của nút dùng làm gốc cho thao tác tìm kiếm | **ou=staff,ou=people,dc=example,dc=org** |
| **Search scope** | Những cấp nào trong cây được xét | baseObject, singleLevel, wholeSubtree |
| **Search filter** | Điều kiện chọn entry trong vùng scope | **(&(objectClass=person)(uid=alice))** |
| **Requested attributes** | Những thuộc tính ứng dụng muốn nhận | uid, cn, mail |
| **Directory ACL** | Quyền server LDAP áp dụng khi tìm/đọc entry và thuộc tính | Role được đọc mail nhưng không đọc trường nhạy cảm |

**Search base không phải là search filter**. Filter có thể rất chặt, nhưng nếu base DN trỏ tới vùng không được phép hoặc scope được mở rộng, ứng dụng vẫn có thể thực hiện tìm kiếm ngoài ý định. Ngược lại, một base DN hợp lệ chưa đủ khi filter đến từ input không tin cậy hoặc quyền LDAP quá rộng.

### 2.1. Ví dụ một yêu cầu tìm kiếm

Giả sử hệ thống muốn tìm tài khoản nhân viên Alice:

~~~text
Base DN:
  ou=staff,ou=people,dc=example,dc=org

Scope:
  wholeSubtree (SUBTREE)

Filter:
  (&(objectClass=person)(uid=alice))

Attributes:
  uid, cn, mail
~~~

LDAP server sẽ xét các entry thuộc phạm vi search base và scope, sau đó áp dụng filter với quyền của identity đang kết nối. Thực tế còn phụ thuộc cấu hình directory, quyền truy cập, referral, alias, size/time limits và cách xử lý từng attribute.

## 3. Search scope quyết định phạm vi lớn tới đâu

Theo mô hình LDAP search của RFC 4511, các lựa chọn scope phổ biến là:

| LDAP scope | Ý nghĩa | Khi base là **ou=staff,...** |
| --- | --- | --- |
| **baseObject** | Chỉ xét chính entry có DN bằng search base | Chỉ xét entry **ou=staff** |
| **singleLevel** | Xét các entry con trực tiếp của search base, không gồm base | Xét Alice, Bob nếu là con trực tiếp |
| **wholeSubtree** | Xét search base và mọi entry bên dưới nó | Xét staff và các entry con, kể cả OU lồng sâu |

Trong Java JNDI, các hằng tương ứng là:

~~~java
SearchControls.OBJECT_SCOPE
SearchControls.ONELEVEL_SCOPE
SearchControls.SUBTREE_SCOPE
~~~

Chọn scope là một phần của **cấu trúc truy vấn**, không phải một chuỗi tìm kiếm thông thường. Nếu màn hình chỉ được liệt kê tài khoản trực tiếp dưới **ou=staff**, việc tự ý chuyển sang subtree có thể làm lộ các entry trong OU con vốn không thuộc chức năng.

Ví dụ về khác biệt:

~~~text
ou=staff,ou=people,dc=example,dc=org
├── uid=alice
├── uid=bob
└── ou=archived
    └── uid=former-user
~~~

- **ONELEVEL_SCOPE** trên **ou=staff** chỉ xét các con trực tiếp như Alice, Bob và entry **ou=archived** (nếu filter khớp).
- **SUBTREE_SCOPE** có thể xét thêm **uid=former-user** dưới OU archived.
- **OBJECT_SCOPE** chỉ xét chính entry **ou=staff**.

**Scope rộng hơn không mặc nhiên là sai**, nhưng phải phù hợp use case và quyền. Không để client tùy ý chuyển từ OBJECT/ONELEVEL sang SUBTREE nếu chức năng không hỗ trợ.

### 3.1. Base rộng + filter đúng có luôn an toàn không?

Không nên dựa vào giả định đó. Filter có thể bị sửa ở một phiên bản code khác, có thể dùng nhánh OR, alias hoặc referral, và một truy vấn trả về attribute nhạy cảm dù tìm đúng người. **Base** và **scope** là các giới hạn phạm vi độc lập, giúp giảm tác động nếu filter hoặc logic nghiệp vụ có lỗi.

Tuy nhiên, search base/scope **không thay thế authorization**. LDAP server vẫn cần áp dụng ACL đúng; ứng dụng phải kiểm tra người dùng được quyền truy cập nhánh, entry và thuộc tính nào.

## 4. LDAP search base bị điều khiển như thế nào?

### 4.1. Client tự gửi base DN

Một endpoint tìm kiếm có thể được viết như sau:

~~~javascript
// Sai về thiết kế quyền: user được quyết định nơi tìm trong directory.
const searchBase = req.body.baseDn;
const searchFilter = "(uid=" + req.body.uid + ")";

ldapClient.search(searchBase, {
  scope: "sub",
  filter: searchFilter
});
~~~

Có **hai lỗi riêng**:

1. **baseDn** do client kiểm soát: người dùng có thể chọn một nhánh rộng hơn hoặc khác nhánh được phép.
2. **uid** được nối vào LDAP filter: ký tự thuộc grammar filter có thể làm thay đổi ý nghĩa điều kiện.

Ngay cả khi sửa lỗi filter bằng filter-escaping hoặc parameter binding, **searchBase vẫn không nên lấy trực tiếp từ request**.

### 4.2. Ghép RDN từ input nhưng không kiểm soát cấu trúc

Một chương trình có thể xây search base:

~~~text
"ou=" + userChosenDepartment + ",ou=people,dc=example,dc=org"
~~~

Nếu **userChosenDepartment** được hiểu như một phần của DN mà không áp dụng quy tắc RDN/DN phù hợp, ký tự đặc biệt như dấu phẩy hoặc dấu cộng có thể làm thay đổi cách DN được phân tích, hoặc gây lỗi.

Vấn đề không chỉ là escaping. Giả sử ứng dụng đã tạo được DN hợp lệ cho **ou=finance**; nếu user không có quyền tìm kiếm nhánh finance thì request vẫn phải bị từ chối.

**Thiết kế ưu tiên:** client gửi một khóa nghiệp vụ như **directoryArea = staff**, ứng dụng xác thực quyền rồi map khóa đó sang DN cố định trong cấu hình server.

### 4.3. Thay đổi scope hoặc mở fallback quá rộng

Một số ứng dụng nếu không tìm thấy người ở nhánh dự định sẽ tự thử tiếp ở **dc=example,dc=org** với **SUBTREE_SCOPE**. Cơ chế fallback có thể vô tình bỏ qua ranh giới chức năng.

Không coi kết quả không tìm thấy là lý do tự động mở rộng base và scope. Nếu cần tìm toàn directory, hãy thiết kế một **use case riêng**, chỉ cấp cho đúng role và áp dụng giới hạn tương ứng.

### 4.4. User điều khiển LDAP URL

LDAP URL có thể mang DN, danh sách attribute, scope và filter. Nếu ứng dụng nhận một LDAP URL tùy ý rồi để library quyết định endpoint và nội dung tìm kiếm, nguy cơ không chỉ là LDAP injection mà còn có thể liên quan kết nối mạng, credential exposure hoặc SSRF tùy ngữ cảnh.

Ứng dụng thường nên chọn **LDAP server endpoint, search base, scope, attributes và filter template** từ cấu hình đáng tin cậy. Client chỉ cung cấp những giá trị nghiệp vụ có kiểu.

## 5. LDAP filter escaping khác DN escaping

LDAP có nhiều ngữ pháp. Hai ngữ cảnh dễ bị nhầm nhất là **filter assertion value** và **distinguished name/RDN**.

### 5.1. Escape cho LDAP filter: RFC 4515

Khi dữ liệu nằm trong một LDAP search filter, các ký tự đặc biệt của assertion value cần được encode theo quy tắc filter. Những ví dụ phổ biến:

| Ký tự trong dữ liệu | Biểu diễn khi escape filter value |
| --- | --- |
| **\*** | **\2a** |
| **(** | **\28** |
| **)** | **\29** |
| **\\** | **\5c** |
| Byte NUL | **\00** |

Ví dụ muốn tìm UID chứa dấu sao literal:

~~~text
Giá trị dữ liệu:
  ali*ce

Filter được tạo đúng ngữ cảnh:
  (uid=ali\2ace)
~~~

Nếu đặt dấu **\*** thẳng vào assertion value trong filter, nó có thể được diễn giải là wildcard/substrings filter thay vì dấu sao literal.

**Ưu tiên API bind filter arguments** của thư viện LDAP nếu có. Không nên tự viết một sanitizer cho mọi ngữ cảnh.

### 5.2. Escape cho distinguished name: RFC 4514

DN sử dụng dấu phẩy để phân cách RDN, dấu bằng để phân cách loại attribute và giá trị, cùng một số ký tự đặc biệt khác. Ví dụ một giá trị CN chứa dấu phẩy:

~~~text
Tên hiển thị mong muốn:
  Doe, Jane

RDN được biểu diễn đúng:
  cn=Doe\, Jane

DN đầy đủ:
  cn=Doe\, Jane,ou=people,dc=example,dc=org
~~~

Trong DN/RDN còn phải xét backslash, dấu cộng, dấu ngoặc kép, dấu nhỏ hơn/lớn hơn, dấu chấm phẩy, khoảng trắng ở đầu/cuối, dấu **#** ở đầu và ký tự điều khiển. Cách encode phụ thuộc chuẩn DN và API thư viện.

**Không áp dụng bảng filter-escaping trực tiếp cho RDN.** Ví dụ **\2a** là cách biểu diễn filter value, còn DN/RDN có grammar và semantics riêng.

### 5.3. Bảng so sánh

| Yếu tố | LDAP filter | LDAP DN/RDN |
| --- | --- | --- |
| Mục đích | Chọn entry theo thuộc tính | Định danh entry/vị trí trong cây |
| Ngữ cảnh cú pháp | **(&(uid=...)(objectClass=person))** | **uid=alice,ou=staff,dc=example,dc=org** |
| Ký tự nhạy cảm | **\***, **(**, **)**, **\\**, NUL | Dấu phẩy, dấu cộng, dấu bằng, backslash và một số vị trí đặc biệt |
| Chuẩn tham chiếu | RFC 4515 | RFC 4514 |
| API nên dùng | Filter template với argument binding hoặc escape filter value chuyên dụng | DN parser/RDN builder đáng tin cậy |
| Có quyết định quyền không? | Không | Không |

**Escaping là bảo vệ cú pháp, không phải authorization.** Một DN được escape chính xác vẫn có thể trỏ tới nhánh bí mật. Một filter được escape đúng vẫn có thể tìm quá nhiều entry nếu base/scope quá rộng.

### 5.4. LDAP DN không phải đường dẫn filesystem

DN có dấu phân cách và cấu trúc dạng cây, nhưng không phải path hệ điều hành. Không sử dụng **path.normalize()**, URL decode, SQL quote hoặc HTML escape làm bộ chuẩn hóa DN. Nếu cần parse/canonicalize DN, hãy dùng API DN của LDAP và kiểm tra theo semantics của server.

Các directory có thể so sánh DN dựa trên quy tắc matching/normalization; phép so sánh **substring** hoặc **startsWith()** đơn giản trên chuỗi DN không phải cách đáng tin để chứng minh một entry nằm dưới base được cấp quyền.

## 6. Thiết kế ưu tiên: server-owned search base allowlist

Giả sử ứng dụng có hai chức năng tìm kiếm:

- **STAFF**: tìm nhân viên dưới **ou=staff,ou=people,dc=example,dc=org**.
- **CONTRACTORS**: tìm cộng tác viên dưới **ou=contractors,ou=people,dc=example,dc=org**.

Request chỉ mang một lựa chọn có kiểu:

~~~json
{
  "area": "STAFF",
  "uid": "alice"
}
~~~

Server quyết định:

| Lựa chọn từ client | Base DN do server cấu hình | Kiểm soát |
| --- | --- | --- |
| STAFF | **ou=staff,ou=people,dc=example,dc=org** | Chỉ role được tìm staff |
| CONTRACTORS | **ou=contractors,ou=people,dc=example,dc=org** | Chỉ role được tìm contractors |
| Một DN bất kỳ | Không có mapping | Từ chối |

Mapping phải **được code/config đáng tin cậy sở hữu**, không lấy từ object map do client gửi. Chọn enum **STAFF** chưa chứng minh user được phép tìm STAFF; phải kiểm tra permission theo danh tính thật.

### 6.1. Một contract API rõ ràng

~~~text
Request:
  area = STAFF | CONTRACTORS
  uid  = chuỗi kỹ thuật 1..64 ký tự,
         theo pattern ASCII đã công bố

Server:
  identity lấy từ middleware xác thực
  kiểm tra identity có quyền tìm area hay không
  chọn base DN từ map cố định
  scope = SUBTREE (đã xét và chấp thuận theo use case)
  filter = (&(objectClass=person)(uid=<bound value>))
  attributes = uid, cn, mail
  limit = 50 kết quả
  time budget = 2 giây theo cơ chế LDAP/JNDI
~~~

Đây là một hợp đồng minh họa. Với ứng dụng chỉ tìm người trực tiếp trong OU, chọn **ONELEVEL_SCOPE** có thể phù hợp hơn **SUBTREE_SCOPE**. Với tìm một DN cụ thể, **OBJECT_SCOPE** có thể giảm phạm vi hơn nữa.

### 6.2. Search base là cấu hình, không phải dữ liệu danh tính

Không tự chọn base bằng cách lấy OU từ tên người dùng, địa chỉ email hoặc một trường **department** chưa được xác thực. Cấu hình từng tenant có thể được lưu trong database, nhưng chỉ nên đến từ luồng cấu hình có quyền quản trị; không coi nó như input nghiệp vụ thông thường.

Nếu multi-tenant được phân vùng theo OU, quyền trên tenant phải xác định những OU nào được phép, chứ không chỉ kiểm tra DN có cùng hậu tố **dc=example,dc=org**.

## 7. Ví dụ Java JNDI: base tin cậy, filter có tham số

Ví dụ dùng Java 17 và API **javax.naming.directory** để tìm UID trong nhánh đã được server ánh xạ. **DirectoryAccess** đại diện cho quyết định quyền do tầng ứng dụng cung cấp sau khi xác thực; nó không phải một field từ request.

~~~java
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.regex.Pattern;

public final class DirectorySearchService {

    public enum DirectoryArea {
        STAFF, CONTRACTORS
    }

    public interface DirectoryAccess {
        boolean maySearch(DirectoryArea area);
    }

    public record DirectoryUser(
        String uid,
        String commonName,
        String mail
    ) {}

    private static final Map<DirectoryArea, String> BASE_DNS = Map.of(
        DirectoryArea.STAFF,
        "ou=staff,ou=people,dc=example,dc=org",
        DirectoryArea.CONTRACTORS,
        "ou=contractors,ou=people,dc=example,dc=org"
    );

    private static final Pattern UID_PATTERN =
        Pattern.compile("[A-Za-z0-9._-]{1,64}");

    public List<DirectoryUser> searchByUid(
        DirContext directory,
        DirectoryAccess access,
        DirectoryArea area,
        String uid
    ) throws NamingException {
        Objects.requireNonNull(directory);
        Objects.requireNonNull(access);
        Objects.requireNonNull(area);

        if (!access.maySearch(area)) {
            throw new SecurityException("Directory area not permitted");
        }

        if (uid == null || !UID_PATTERN.matcher(uid).matches()) {
            throw new IllegalArgumentException("Invalid uid");
        }

        String baseDn = BASE_DNS.get(area);
        if (baseDn == null) {
            throw new IllegalArgumentException("Unsupported directory area");
        }

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(
            new String[] { "uid", "cn", "mail" }
        );
        controls.setCountLimit(50);
        controls.setTimeLimit(2000);

        // {0} là tham số của API JNDI search filter, không phải
        // placeholder SQL. Provider xử lý argument trong filter.
        String filter = "(&(objectClass=person)(uid={0}))";

        NamingEnumeration<SearchResult> results =
            directory.search(
                baseDn,
                filter,
                new Object[] { uid },
                controls
            );

        List<DirectoryUser> users = new ArrayList<>();
        try {
            while (results.hasMore()) {
                SearchResult entry = results.next();
                Attributes attributes = entry.getAttributes();

                users.add(new DirectoryUser(
                    readText(attributes, "uid"),
                    readText(attributes, "cn"),
                    readText(attributes, "mail")
                ));
            }
        } finally {
            results.close();
        }

        return users;
    }

    private static String readText(
        Attributes attributes,
        String attributeName
    ) throws NamingException {
        Attribute attribute = attributes.get(attributeName);
        if (attribute == null || attribute.size() == 0) {
            return null;
        }

        Object value = attribute.get();
        return value instanceof String ? (String) value : null;
    }
}
~~~

### 7.1. Phân tích từng lớp bảo vệ

**Base DN:** Không có tham số **baseDn** từ HTTP request. **area** là một enum đã được xác định, sau đó mapping chọn DN từ cấu hình cố định.

**Authorization:** **access.maySearch(area)** chạy trước lệnh tìm. Trong ứng dụng thật, implementer phải sử dụng identity/scope đã được xác thực. Nếu user được xem STAFF nhưng không được xem CONTRACTORS, cùng một search filter UID cũng không cấp được quyền tìm contractors.

**Filter:** Chuỗi filter do code viết cố định. Dạng **{0}** là cơ chế filter argument của **DirContext.search(filterExpr, filterArgs, controls)** trong JNDI. API này được thiết kế để xử lý các giá trị tham số theo ngữ cảnh LDAP filter thay vì buộc lập trình viên nối chuỗi.

**UID:** Pattern ASCII hẹp phù hợp ví dụ **technical account ID**. Với tên người hoặc danh mục hỗ trợ Unicode, policy có thể rộng hơn; kể cả khi UID cho phép ký tự đặc biệt, filter binding vẫn phải được giữ. Không xem regex cho UID là biện pháp chính chống injection.

**Scope:** **SUBTREE_SCOPE** được cố định theo use case. Chỉ chuyển sang **ONELEVEL_SCOPE** hoặc **OBJECT_SCOPE** khi nghiệp vụ cần và đã kiểm tra tác động.

**Attributes:** Chỉ yêu cầu **uid**, **cn**, **mail**. Tài khoản LDAP cũng phải có ACL chặn các thuộc tính nhạy cảm; một returning-attributes list không tự thay thế quyền server.

**Resource limits:** **setCountLimit(50)** và **setTimeLimit(2000)** yêu cầu giới hạn ở JNDI search theo provider. Đây là lớp giảm tải, không phải cam kết mọi thao tác trên mọi LDAP server luôn dừng chính xác ở 50 entry hoặc 2 giây. Cần cấu hình server-side limits, rate limit và connection timeout phù hợp.

**Quản lý tài nguyên:** **NamingEnumeration** được đóng trong finally. Kết nối **DirContext** do caller quản lý và phải được đóng hoặc trả về pool đúng cách; ví dụ không mô tả vòng đời kết nối.

**Scope của bài:** Chưa cài đặt kết nối TLS, bind credentials, referral policy, logging hay error translation. Những phần đó phải được thiết kế riêng cho môi trường production.

### 7.2. Lưu ý về placeholder trong JNDI

**{0}** là cú pháp dành riêng cho API search có **filterExpr + filterArgs**. Không giả định một LDAP library bất kỳ cũng hỗ trợ cùng placeholder. Nếu thư viện không có filter argument binding, hãy dùng API xây dựng filter có cấu trúc hoặc hàm escape filter value đã được kiểm chứng theo RFC 4515.

Giống như **SQL parameterization**, không được dùng placeholder để thay nguyên một đoạn **filter grammar** hoặc tên attribute tùy ý. Những phần cấu trúc đó phải do server quyết định.

## 8. Nếu phải tạo RDN động, dùng builder đúng ngữ cảnh

Một số hệ thống thực sự phải tạo base dưới một suffix tin cậy cho các tổ chức được đăng ký động. Khi đó phải phân biệt:

1. **Giá trị RDN được encode thành một thành phần DN**;
2. **Tổ chức/nhánh này có thuộc quyền user hay không**.

Java có **javax.naming.ldap.Rdn** và **LdapName** để làm việc với distinguished name. Ví dụ:

~~~java
import javax.naming.ldap.Rdn;

String departmentName = validatedDepartmentName;

// Biến giá trị OU thành một RDN, không tự nối
// ký tự DN metacharacter theo input gốc.
String departmentRdn = new Rdn(
    "ou",
    departmentName
).toString();

String baseDn = departmentRdn
    + ",ou=departments,dc=example,dc=org";
~~~

Ví dụ này tạo RDN theo API, rồi gắn vào một suffix **do server sở hữu**. Nó **không** tự chứng minh user được tìm department ấy. **validatedDepartmentName** vẫn phải được kiểm tra từ danh sách đơn vị hợp lệ, thuộc quyền user, không chỉ có format hợp lệ.

Trong ứng dụng thật, việc xây DN có thể dùng **LdapName** hoặc DN builder phù hợp provider để tránh các lỗi canonicalization/escaping khi nối nhiều RDN. Không dùng thư viện path filesystem hoặc filter escaping để tự lắp DN.

### 8.1. Vì sao không kiểm tra bằng chuỗi startsWith/endsWith?

DN có cấu trúc và quy tắc biểu diễn riêng: thành phần có thể được escape, một số attribute/value có matching rule riêng, và biểu diễn string của hai DN tương đương có thể không giống từng byte.

Một phép kiểm tra kiểu:

~~~java
// KHÔNG nên dùng làm bằng chứng authorization.
boolean isAllowed = requestedBaseDn.endsWith(
    "dc=example,dc=org"
);
~~~

không xác nhận đúng nhánh tenant, quan hệ RDN hoặc quyền của user. Nếu bắt buộc đánh giá quan hệ giữa các DN, hãy parse bằng API DN và áp dụng chính sách **cây thư mục + quyền** rõ ràng; với chức năng có tập khu vực hữu hạn, mapping enum → DN cố định vẫn dễ kiểm chứng hơn.

## 9. Search scope, alias và referral: phạm vi thực tế có thể phức tạp hơn DN

LDAP server và client library có thể hỗ trợ **alias entries** và **referral**. Đây là những cơ chế có thể ảnh hưởng đến việc một tìm kiếm truy cập những entry hoặc máy chủ nào.

### 9.1. Alias dereferencing

Alias có thể tham chiếu tới một entry khác. Khi client/server được cấu hình theo alias, một tìm kiếm có thể có ngữ nghĩa khác với việc chỉ nhìn đường DN xuất hiện trong cây. Cần xác định chính sách có được dereference alias hay không, trong thao tác nào, và có chấp nhận đích ngoài phạm vi không.

Không giả định rằng **SUBTREE_SCOPE** cùng một base được phép luôn bảo đảm tất cả dữ liệu trả về đều có đường đi nằm trực tiếp trong subtree ấy theo cách nhìn chuỗi. Kiểm tra kết quả và quyền phải dựa trên semantics của directory server/provider.

### 9.2. Referral chasing

Một LDAP server có thể trả **referral** hướng client đến nơi khác trong hệ thống thư mục. Nếu client tự động theo referral đến endpoint không tin cậy, có thể phát sinh rủi ro:

- Tìm kiếm vượt khu vực quản trị ban đầu;
- Gửi thông tin truy vấn hoặc credential theo cách không mong muốn;
- Tăng số kết nối, tải mạng, độ trễ hoặc lỗi khó kiểm soát;
- Thay đổi ranh giới dữ liệu mà API được phép nhìn thấy.

Cần quy định **referral policy** rõ ràng: không theo referral nếu không cần, hoặc chỉ chấp nhận endpoint thuộc allowlist, dùng TLS và thông tin đăng nhập/authorization phù hợp. Hành vi thực tế phụ thuộc LDAP server và client library.

### 9.3. Naming contexts và directory federation

Một tổ chức có thể có nhiều naming context như **dc=example,dc=org**, **dc=partner,dc=example,dc=org** hoặc các máy chủ LDAP riêng cho tenant. Search base không tự quyết định endpoint hay credential: ứng dụng phải chọn đúng kết nối và chính sách dữ liệu.

Nếu có cơ chế federated directory, mỗi nhánh/endpoint cần được cấp quyền rõ, thay vì cho client gửi một DN hoặc LDAP URL tùy ý và tự động tìm khắp hệ thống.

## 10. Quyền truy cập, bind account và phân tách tenant

Một LDAP search có thể an toàn về cú pháp nhưng vẫn lộ thông tin nếu tài khoản kết nối có quyền quá rộng hoặc API bỏ kiểm tra authorization.

### 10.1. Tài khoản đọc LDAP cần quyền tối thiểu

Ứng dụng tra cứu user thường chỉ cần quyền đọc một số entry và attribute. Đừng mặc định dùng directory administrator để phục vụ mọi request.

Nên thiết kế:

- Tài khoản tìm kiếm riêng với ACL giới hạn nhánh và thuộc tính;
- Kết nối bảo vệ bằng LDAPS hoặc StartTLS phù hợp với server, xác minh chứng chỉ;
- Không log bind password, token hay thông tin nhạy cảm;
- Timeout, kết nối và connection pool được quản lý an toàn;
- Tách chức năng đọc khỏi chức năng ghi/sửa/xóa directory.

Đặc biệt, một API tìm danh bạ không nên có quyền thay đổi group membership hoặc đọc credential material.

### 10.2. Search không tự xác thực danh tính

Một kết quả **uid=alice** tìm thấy trong LDAP **không chứng minh người đang gọi API là Alice**. Search filter chỉ chọn entry; xác thực có thể liên quan bind hoặc cơ chế định danh đáng tin cậy khác. Không dùng một trường **uid**, **mail** hay **memberOf** do client tự cung cấp làm bằng chứng quyền.

Ngay cả khi LDAP được dùng cho xác thực, authorization của ứng dụng vẫn phải kiểm tra role/group/scope có nguồn gốc đáng tin cậy, thời hạn hiệu lực và chính sách riêng của sản phẩm.

### 10.3. Multi-tenant theo OU

Giả sử hai tenant có OU riêng:

~~~text
ou=tenant-a,ou=customers,dc=example,dc=org
ou=tenant-b,ou=customers,dc=example,dc=org
~~~

Một user tenant A không được phép chọn base tenant B chỉ vì cả hai đều thuộc suffix **dc=example,dc=org**. Mapping phải được tra từ **tenant đã xác thực**, không lấy nguyên từ JSON body.

Một cách thiết kế:

~~~text
authenticatedPrincipal
  -> authorizedTenantIds
  -> tenantId đã được kiểm tra quyền
  -> server-managed LDAP connection/base DN
  -> scope và filter cố định
~~~

Nếu một tài khoản LDAP phục vụ nhiều tenant, ranh giới quyền ở ứng dụng đặc biệt quan trọng; nên bổ sung ACL phía directory nếu kiến trúc cho phép.

## 11. Search base và search filter phải được bảo vệ độc lập

Nhiều lỗi xuất phát từ việc sửa đúng một phần rồi tin rằng cả truy vấn đã an toàn.

| Trường hợp | Search base | Filter | Rủi ro còn lại |
| --- | --- | --- | --- |
| Base cố định, filter tự ghép | Đáng tin | Có thể injection | Filter grammar bị điều khiển |
| Base từ client, filter đã escape | Không tin cậy | An toàn về ký tự filter | Tìm ngoài vùng được phép |
| Base và filter đều cố định | Đáng tin | Đáng tin | Còn phải kiểm tra quyền, scope, attributes |
| Base map theo enum, filter dùng argument binding | Theo allowlist | Giá trị được bind | Thiết kế tốt hơn, vẫn cần ACL/authorization |
| Base hẹp, scope tùy ý | Đáng tin | Có thể đúng | Scope thay đổi vùng duyệt |
| Base hẹp, referral tự do | Đáng tin | Có thể đúng | Có thể truy cập endpoint/entry ngoài chính sách |

**Không có một hàm “sanitizeLDAP()”** làm cho cả DN, filter, scope, LDAP URL, credential và quyền cùng an toàn. Mỗi trường có grammar và trách nhiệm bảo mật riêng.

### 11.1. Lỗi trong filter có thể kết hợp với base rộng

Ví dụ một application search ở base **dc=example,dc=org** và để client điều khiển filter **(uid=...)**. Nếu filter xây bằng nối chuỗi, một giá trị chứa ký tự filter có thể làm mở rộng tập kết quả. Dùng base hẹp hơn sẽ giảm blast radius nhưng **không khắc phục nguyên nhân injection**.

Ngược lại, filter do server xây và bind tham số tốt vẫn không nên bị dùng ở base **ou=executives,...** chỉ vì client gửi tên nhánh đó.

## 12. Giới hạn kết quả và chi phí tìm kiếm

LDAP search có thể tạo tải đáng kể khi base quá rộng, scope là subtree, filter không tận dụng index hoặc attribute nhiều. Ngoài khả năng lộ dữ liệu, đây còn là vấn đề hiệu năng và DoS.

| Thành phần | Rủi ro | Kiểm soát |
| --- | --- | --- |
| Search base | Quá rộng hoặc khác vùng được phép | Server allowlist, authorization theo area/tenant |
| Scope | Subtree thay vì onelevel | Scope cố định theo use case |
| Filter | Wildcard/OR rộng, thuộc tính không index | Filter template cố định, bind giá trị, kiểm tra index |
| Requested attributes | Trả quá nhiều trường hoặc dữ liệu lớn | Chỉ lấy attribute cần thiết, ACL directory |
| Result count | Trả hàng nghìn entry | Count limit, paging có quota |
| Search time | Truy vấn chậm, referral vòng | Time limit ở client/server, giới hạn referral |
| Kết nối | Nhiều request đồng thời | Pool, rate limit, concurrency limit |
| Client payload | UID/filter value quá dài | Byte/string length, schema và parser limit |

LDAP server có thể áp đặt **sizeLimit** và **timeLimit** độc lập. Client cũng có các giới hạn riêng. Không xem một giá trị count/time ở JNDI là sự bảo đảm cứng cho mọi provider, referral hoặc quá trình xử lý sau khi dữ liệu đã được nhận.

### 12.1. Paging không làm một query ngoài quyền trở thành an toàn

Nếu cần duyệt danh bạ lớn, có thể dùng LDAP paged results theo API/provider phù hợp. Tuy nhiên, paging chỉ chia kết quả thành các phần; nó không ngăn việc duyệt toàn bộ vùng directory nếu base/scope quá rộng. Vẫn cần quyền, quota, time limit và giới hạn tổng số entry được lấy.

### 12.2. Không log DN và filter tùy tiện

DN, uid và attribute có thể chứa thông tin nhân sự, cấu trúc tổ chức hoặc tên tài khoản. Log nên có request ID, mã lỗi, area đã được authorize, thời gian truy vấn và số entry trả về theo chính sách. Không log bind password, credential, toàn bộ kết quả hoặc filter chứa dữ liệu nhạy cảm nếu không cần.

Thông báo lỗi trả về client cũng không nên tiết lộ chi tiết base DN nhạy cảm, topology directory, credential hoặc stack trace.

## 13. Xử lý lỗi mà không mở rộng quyền

Trong thực tế, LDAP search có thể gặp:

- **No such object**: base DN không tồn tại hoặc không truy cập được tùy ngữ cảnh server;
- **Insufficient access rights**: credential không có quyền;
- **Size limit exceeded** hoặc **time limit exceeded**;
- Referral, kết nối mất, TLS/certificate error;
- Filter không hợp lệ hoặc thuộc tính không hỗ trợ;
- Tài nguyên không tìm thấy trong vùng cho phép.

Không tự đổi sang một base DN rộng hơn khi gặp lỗi. Nếu một tìm kiếm ở **ou=staff** trả không có kết quả, đó không phải lý do thử **dc=example,dc=org** với quyền rộng hơn.

### 13.1. Phân biệt lỗi đầu vào và lỗi hạ tầng

- **Sai area hoặc uid schema:** từ chối ở API trước khi gọi directory.
- **Không có quyền tìm area:** trả lỗi authorization phù hợp; không tiết lộ chi tiết cấu hình DN.
- **Không tìm thấy entry:** trả kết quả rỗng hoặc thông báo nghiệp vụ được kiểm soát.
- **Directory unavailable/time limit:** xử lý như lỗi hạ tầng, có retry hạn chế nếu phù hợp; không fallback sang server hoặc base chưa được cấp phép.
- **Referral ngoài allowlist:** chặn hoặc xử lý theo chính sách kết nối, không tự theo.

Một ứng dụng xác thực không nên biến **lỗi LDAP tạm thời** thành “đăng nhập thành công” hoặc cấp quyền tạm mà không có chính sách an toàn rõ ràng.

## 14. Kiểm thử LDAP search base

Kiểm thử phải bao gồm **vùng cây thực sự được tìm** chứ không chỉ việc filter escape đúng. Có thể dùng test directory cô lập với các OU/entry mẫu và quyền khác nhau.

### 14.1. Cây dữ liệu mẫu

~~~text
dc=example,dc=org
└── ou=people
    ├── ou=staff
    │   ├── uid=alice
    │   ├── uid=bob
    │   └── ou=archived
    │       └── uid=former-user
    └── ou=contractors
        └── uid=carol
~~~

Chuẩn bị hai principal:

- **StaffSearcher** được tìm nhánh STAFF, không được tìm CONTRACTORS.
- **ContractorSearcher** được tìm nhánh CONTRACTORS, không được tìm STAFF.

Nếu sản phẩm cho role quản trị tìm cả hai nhánh, kiểm thử thêm admin và xác minh role này thực sự có quyền tương ứng, thay vì chỉ cho mọi user chọn enum bất kỳ.

### 14.2. Ma trận kiểm thử

| Ca | Input/tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| Base đúng | area=STAFF, uid=alice | Chỉ tìm trong OU staff, đúng quyền |
| Area sai enum | area=EXECUTIVES | Từ chối trước LDAP call |
| Area khác quyền | ContractorSearcher chọn STAFF | Authorization từ chối |
| User tự gửi DN | Field **baseDn** ngoài schema | Bị từ chối/không sử dụng |
| Search root rộng | Client cố chọn **dc=example,dc=org** | Không thay đổi base do server map |
| Scope tùy ý | Client gửi **scope=SUBTREE** khi không được phép | Không thay đổi scope cố định |
| Ký tự đặc biệt filter | uid có **\***, **(**, **)**, **\\** | Bind/escape theo filter context; không nới filter |
| Ký tự đặc biệt DN | Giá trị OU có dấu phẩy hoặc dấu cộng | RDN được xử lý đúng hoặc bị từ chối theo policy |
| Entry sâu | uid=former-user trong archived | Được hay không tùy ONELEVEL/SUBTREE đã thiết kế |
| Thuộc tính nhạy cảm | Client yêu cầu attribute không công bố | Không trả thuộc tính ngoài policy |
| Referral | Directory trả referral tới endpoint khác | Không theo ngoài allowlist/referral policy |
| Alias | Entry alias trỏ ra ngoài vùng dự kiến | Không lộ dữ liệu ngoài policy |
| Không tồn tại | UID không có trong base cho phép | Không tự fallback sang base rộng |
| Dữ liệu quá dài | UID vượt giới hạn/field lạ | Schema từ chối trước LDAP |
| Query rất rộng | Nhiều yêu cầu hoặc filter kém chọn lọc | Count/time/rate limit bảo vệ tài nguyên |
| Multi-tenant | User tenant A thử tìm tenant B | Không truy cập vùng B |
| Saved DN/filter | Cấu hình lưu trước từ partner/user | Revalidate theo policy tại consumer |

### 14.3. Test filter argument trong JNDI

Một test đáng làm là gọi **DirContext.search(baseDn, filterExpr, filterArgs, controls)** với những UID chứa ký tự filter đặc biệt trong môi trường test nếu schema cho phép chúng. Kết quả phải khớp giá trị literal, không khiến search filter trở thành wildcard/OR tùy ý.

Với UID kỹ thuật dùng allowlist ASCII hẹp như ví dụ ở mục 7, những ký tự ấy bị schema từ chối; test riêng lớp thư viện bind nếu ứng dụng có các field hỗ trợ tên Unicode hoặc dấu đặc biệt.

Không thay thế kiểm thử LDAP server bằng một unit test thuần string khi hành vi của provider/referral/alias ảnh hưởng tới phạm vi thực tế.

### 14.4. Test quyền và tính chất bất biến

Những bất biến nên được kiểm tra:

1. **Mọi searchBase thực thi nằm trong map đã cấu hình**, không đến từ input nguyên văn.
2. **Scope** chỉ có những lựa chọn đã công bố cho mỗi chức năng.
3. **Filter attribute** và các toán tử do ứng dụng định nghĩa, còn giá trị được bind/escape đúng.
4. **Tenant/area authorization** chạy trước LDAP search.
5. **Không mở rộng base khi gặp noSuchObject, no result hoặc timeout**.
6. **Không trả dữ liệu/attribute ngoài quyền** của cả application và directory.
7. **Referral/alias** không làm truy vấn chạy ra endpoint hoặc vùng dữ liệu không được phép.
8. Hạn mức thời gian, số entry và kết nối vẫn giữ khi có input bất thường.

## 15. Những sai lầm thường gặp

### “Escape filter là đã đủ bảo vệ LDAP search”

Không đúng. Filter escaping giải quyết **cú pháp filter value**. Search base DN và scope là thành phần khác của search request; chúng phải được chọn bởi code và quyền ứng dụng.

### “Base DN là chuỗi giống đường dẫn nên cứ normalize()”

Không đúng. LDAP DN có quy tắc RDN/escaping/matching riêng; nó không phải filesystem path. Cần API DN chuyên dụng nếu phải thao tác cấu trúc DN.

### “DN được escape nên user có quyền tìm nhánh đó”

Không đúng. Escape làm DN hợp lệ về cú pháp; authorization quyết định ai được tìm nhánh và attribute nào được trả.

### “SUBTREE luôn tốt vì dễ tìm đủ kết quả”

Không nhất thiết. SUBTREE có thể bao gồm OU con, entry lưu trữ cũ và dữ liệu ngoài use case. Chọn **ONELEVEL** hoặc **OBJECT** nếu phù hợp, còn SUBTREE chỉ khi nghiệp vụ thật sự cần.

### “Lỗi tìm kiếm thì retry ở base rộng nhất”

Nguy hiểm. Fallback từ area được phép sang toàn directory có thể phá ranh giới phân quyền. Lỗi hạ tầng nên được xử lý như lỗi, không đổi quyền truy vấn.

### “Trả về ít attribute thì không cần ACL”

Sai. Requested attributes giúp giảm dữ liệu trả về, nhưng tài khoản LDAP vẫn có thể có quyền đọc rộng và endpoint khác có thể cấu hình sai. Cần ACL và service account ít quyền.

### “Bất kỳ entry nào có uid phù hợp đều chứng minh đã xác thực người dùng”

Sai. Search chỉ xác định bản ghi theo filter. Authentication và authorization là quá trình riêng, không thể suy ra từ việc tìm thấy DN.

### “StartsWith/endsWith trên chuỗi DN đủ để chứng minh containment”

Không an toàn về mặt mô hình. DN phải được parse theo cấu trúc, matching rules và chính sách server. Với lựa chọn nghiệp vụ hữu hạn, map enum sang base DN cố định là cách dễ kiểm soát hơn.

### “Đã lưu baseDN trong database thì chắc chắn đáng tin”

Không hẳn. Nếu bản ghi có nguồn gốc từ user, partner hoặc quy trình cấu hình không kiểm soát, consumer vẫn cần kiểm tra quyền và mapping. Đây là dạng rủi ro **second-order injection/structure abuse** khi dữ liệu trước đây được lưu như giá trị nhưng sau được dùng để điều khiển search.

## 16. Checklist review thiết kế và code

- [ ] Đã tách rõ **search base**, **scope**, **filter**, **requested attributes** và **LDAP endpoint**.
- [ ] Base DN chỉ đến từ code/cấu hình tin cậy hoặc mapping đã kiểm soát; không nhận nguyên baseDN từ client.
- [ ] Mỗi lựa chọn area/tenant có authorization trên identity đáng tin cậy.
- [ ] Search scope được chọn theo use case; không mặc định mở rộng subtree hoặc fallback sang base rộng.
- [ ] Giá trị filter dùng API argument binding hoặc escaping đúng RFC 4515.
- [ ] Nếu cần tạo RDN/DN động, sử dụng DN/RDN builder theo RFC 4514 và kiểm tra quyền riêng.
- [ ] Không dùng một sanitizer cho filter, DN, LDAP URL, SQL, HTML và shell.
- [ ] Tránh lấy tên attribute, filter operator, attribute list hoặc LDAP URL tùy ý từ request.
- [ ] Có chính sách xử lý alias, referral, endpoint và TLS rõ ràng.
- [ ] Tài khoản LDAP có quyền tối thiểu; không dùng directory admin cho tìm kiếm thông thường.
- [ ] Hạn chế số entry, thời gian, kích thước input, concurrency và rate; kiểm tra index/hiệu năng.
- [ ] Không tự retry sang base rộng khi no result/noSuchObject/timeout.
- [ ] Kết quả LDAP vẫn được encode khi hiển thị hoặc xử lý bằng các sink khác.
- [ ] Có integration test với OU/tenant/role khác nhau và ký tự đặc biệt của filter/DN.
- [ ] Saved search/config và consumer của queue được kiểm tra lại trước khi thực thi LDAP query.

## 17. Câu hỏi tự đánh giá

**Câu 1.** Search base DN khác LDAP search filter ở điểm nào?

**Trả lời:** Base DN xác định nút gốc của vùng tìm kiếm; scope xác định độ sâu; filter chọn các entry khớp điều kiện trong vùng đó. Chúng là ba thành phần khác nhau của search request.

**Câu 2.** Một ứng dụng đã escape UID theo RFC 4515, nhưng vẫn nhận **baseDn** trực tiếp từ client. Đã chống LDAP injection đầy đủ chưa?

**Trả lời:** Chưa. Filter value có thể đã an toàn về cú pháp, nhưng client vẫn điều khiển vị trí tìm kiếm và có thể chọn vùng ngoài quyền. Base phải do server xác định từ mapping và authorization.

**Câu 3.** Khi base là **ou=staff**, khác nhau giữa ONELEVEL và SUBTREE là gì?

**Trả lời:** ONELEVEL chỉ xét các entry con trực tiếp, không gồm base. SUBTREE xét base cùng toàn bộ hậu duệ, bao gồm entry nằm sâu trong OU con như archived.

**Câu 4.** Vì sao không thể dùng hàm escape LDAP filter cho giá trị **cn=Doe, Jane** trong một DN?

**Trả lời:** LDAP filter và DN/RDN có ngữ pháp khác nhau. Dấu phẩy trong RDN phải được encode theo DN syntax như **cn=Doe\, Jane**, không lấy filter escaping làm quy tắc chung.

**Câu 5.** Ứng dụng dùng **Rdn** để tạo DN từ tên phòng ban của user. Có thể bỏ authorization không?

**Trả lời:** Không. Rdn giúp tạo cấu trúc DN đúng, nhưng không quyết định người dùng có được tìm phòng ban đó hay không. Phải xác minh quyền trên area/tenant.

**Câu 6.** Vì sao tự động theo LDAP referral có thể là rủi ro bảo mật?

**Trả lời:** Referral có thể hướng truy vấn sang endpoint hoặc naming context khác, thay đổi nơi dữ liệu và credential được sử dụng. Cần policy rõ: chặn, hoặc chỉ theo endpoint đáng tin với bảo vệ kết nối và quyền tương ứng.

**Câu 7.** Một query LDAP dùng base hẹp, filter cố định, nhưng tài khoản kết nối có quyền đọc mọi thuộc tính nhạy cảm. Đã đủ an toàn chưa?

**Trả lời:** Chưa. Cần service account ít quyền, requested attributes phù hợp, ACL tại directory và kiểm tra quyền ở ứng dụng. Base/filter không thay thế các lớp ấy.

**Câu 8.** Search tại OU staff không tìm thấy UID; hệ thống tự retry tại **dc=example,dc=org**. Vấn đề là gì?

**Trả lời:** Fallback mở rộng vùng tìm kiếm mà không có quyết định authorization mới. Điều này có thể làm lộ entry ngoài area được phép và tạo tải lớn. Nên trả kết quả rỗng hoặc lỗi theo hợp đồng, không tự nới base.

**Câu 9.** Vì sao không nên dùng **endsWith("dc=example,dc=org")** làm bằng chứng một DN thuộc tenant A?

**Trả lời:** Suffix chung chỉ cho biết biểu diễn string có phần đuôi giống nhau, không chứng minh nằm trong OU tenant A hoặc có quyền. DN có cú pháp/matching semantics riêng; mapping tenant sang base và authorization rõ ràng đáng tin hơn.

## Kết luận

**LDAP search base xác định nơi tìm kiếm, còn search scope quyết định độ rộng và search filter quyết định entry nào khớp.** Phòng chống LDAP injection không chỉ là escape ký tự của filter: ứng dụng phải kiểm soát **base DN, scope, attribute list và endpoint** bằng cấu trúc do server sở hữu, gắn với authorization theo user/tenant. Nếu phải xử lý dữ liệu động, dùng API đúng ngữ cảnh cho **DN/RDN** và **filter assertion value**, không lẫn RFC 4514 với RFC 4515. Kết hợp ACL ít quyền, referral policy, giới hạn truy vấn và integration test để bảo đảm một tìm kiếm hợp lệ về cú pháp cũng chỉ nhìn thấy dữ liệu mà người gọi thực sự được phép truy cập.
