# LDAP wildcard handling: xử lý ký tự `*` an toàn trong bộ lọc LDAP

## 1. Vì sao wildcard trong LDAP cần được xử lý riêng?

**LDAP (Lightweight Directory Access Protocol)** cho phép ứng dụng tìm và quản lý thông tin trong dịch vụ thư mục như tài khoản người dùng, nhóm và đơn vị tổ chức. Các truy vấn tìm kiếm thường dùng **LDAP search filter**: một biểu thức mô tả những entry cần trả về.

Ký tự dấu sao `*` có **hai vai trò rất khác nhau** tùy cách xuất hiện trong filter:

- **Wildcard do ứng dụng chủ động tạo:** `(cn=An*)` có thể dùng để tìm những tên bắt đầu bằng `An`.
- **Dấu sao do người dùng nhập và muốn tìm như văn bản:** nếu tên thực sự chứa `*`, nó phải được escape thành `\2a` trong phần *giá trị filter* để không bị parser hiểu thành wildcard.

Nếu backend nối thẳng dữ liệu từ HTTP request vào LDAP filter, một từ khóa có `*` hoặc các dấu ngoặc của filter có thể thay đổi phạm vi tìm kiếm. Với chức năng xác thực, quản trị danh bạ hay tra cứu người dùng, hệ quả có thể là **mở rộng kết quả, liệt kê tài khoản, bỏ qua điều kiện dự định hoặc truy vấn tốn tài nguyên**.

Đây là một trường hợp cụ thể của **LDAP injection** trong mô-đun **Injection Prevention**: dữ liệu không tin cậy bị diễn giải thành cú pháp truy vấn thay vì giá trị. Cùng nguyên tắc phân tách dữ liệu và cú pháp xuất hiện trong SQL/NoSQL, OS command, XPath, template, XSS và prompt injection, nhưng **cách escape của LDAP filter có quy tắc riêng**; không dùng HTML encoding hay SQL escaping thay thế.

Sau bài học, người học có thể nhận diện wildcard trong LDAP filter, escape đúng theo RFC 4515, phân biệt LDAP filter và Distinguished Name (DN), xây các chế độ tìm chính xác/tìm tiền tố an toàn, và kiểm thử tác động tới quyền truy cập cũng như hiệu năng.

## 2. Ba loại filter dễ nhầm lẫn: equality, presence và substring

LDAP search filter dùng cú pháp chuỗi theo **RFC 4515**, thường biểu diễn điều kiện trong cặp ngoặc đơn. Dấu sao không được escape có ý nghĩa đặc biệt trong các dạng lọc sau:

| Filter | Ý nghĩa dự định | Điều cần chú ý |
| --- | --- | --- |
| `(uid=alice)` | Tìm entry có `uid` bằng giá trị `alice` theo matching rule của thuộc tính. | Không có wildcard. |
| `(uid=*)` | **Presence filter:** entry có thuộc tính `uid`. | Không phải tìm username là một dấu `*`. |
| `(cn=An*)` | **Substring filter:** giá trị `cn` bắt đầu bằng `An`. | Dấu `*` cuối chuỗi là wildcard có chủ đích. |
| `(cn=*son)` | **Substring filter:** giá trị `cn` kết thúc bằng `son`. | Có thể tìm nhiều entry. |
| `(cn=*ann*)` | **Substring filter:** giá trị `cn` chứa `ann`. | Wildcard đầu chuỗi có thể gây tìm kiếm rộng/tốn kém. |
| `(cn=An*son)` | **Substring filter:** phần đầu `An` và phần cuối `son`. | Dấu `*` ngăn các đoạn substring. |
| `(uid=\2a)` | Tìm **giá trị literal `*`** theo equality matching. | `\2a` là dạng escape của dấu sao theo RFC 4515. |
| `(cn=An\2ason)` | Tìm tên chứa một dấu sao **literal**, không dùng sao làm wildcard. | Không có `*` chưa escape, nên không phải substring filter. |

Một filter như `(cn=Jo*n)` có thể khớp nhiều giá trị khác nhau, trong khi `(cn=Jo\2an)` biểu diễn giá trị có dấu sao ở giữa. Khái niệm “bằng” còn tùy *matching rule* của attribute: chẳng hạn quy tắc so khớp có thể không phân biệt chữ hoa/thường. **Escape wildcard không bảo đảm phép so sánh byte-for-byte hoặc không phân biệt hoa/thường theo ý muốn**; đó là hợp đồng/schema của dịch vụ thư mục.

Cấu trúc LDAP filter còn bao gồm kết hợp logic:

```text
(&(objectClass=person)(uid=alice))
(|(department=engineering)(department=support))
(!(accountStatus=disabled))
```

Các ký hiệu `&`, `|` và `!` có ý nghĩa ở những **vị trí cú pháp nhất định** trong filter. Nếu ứng dụng cho phép caller cung cấp cả filter string, họ có thể can thiệp cấu trúc logic. **Escape giá trị và giữ cấu trúc do server quyết định** là mục tiêu quan trọng hơn việc chỉ tìm và chặn một ký tự đáng ngờ.

## 3. RFC 4515: những ký tự bắt buộc phải escape trong filter value

Trong biểu diễn chuỗi LDAP filter theo RFC 4515, các ký tự đặc biệt trong **giá trị assertion** phải được escape bằng dấu `\` theo sau là hai chữ số hexa biểu diễn octet tương ứng.

| Ký tự trong giá trị người dùng | Mã/ý nghĩa | Biểu diễn trong filter string |
| --- | --- | --- |
| `*` | `0x2A`: wildcard nếu xuất hiện không escape | `\2a` |
| `(` | `0x28`: ký tự mở nhóm filter | `\28` |
| `)` | `0x29`: ký tự đóng nhóm filter | `\29` |
| `\` | `0x5C`: ký tự bắt đầu escape | `\5c` |
| NUL | `0x00`: octet null | `\00` |

Một số điểm cần nhớ:

1. **Escape *giá trị*, không phải toàn bộ filter.** Nếu escape cả dấu ngoặc của cấu trúc `(&(uid=...)(objectClass=...))`, filter có thể không còn hợp lệ. Nếu không escape phần giá trị, input có thể thay đổi cách parser hiểu biểu thức.
2. **`\2a` khác `%2A`.** `%2A` là percent-encoding trong URL; HTTP parser có thể chuyển nó về `*` trước khi LDAP filter được tạo. RFC 4515 dùng chuỗi escape riêng.
3. **NUL không được bỏ qua.** Một số runtime/API không chấp nhận NUL trực tiếp hoặc có cách xử lý khác nhau. Cần validate dữ liệu trước khi gọi thư viện, đặc biệt khi chương trình qua nhiều lớp/native API.
4. **UTF-8 phải hợp lệ.** RFC 4515 quy định giá trị filter string liên quan tới biểu diễn UTF-8; khi dùng JavaScript, cần chú ý chuỗi UTF-16 có lone surrogate, và không tự tạo escape octet Unicode bằng cách thay mỗi code unit.
5. **Không nhầm cơ chế escape với chính sách nghiệp vụ.** Một wildcard được escape đúng không đồng nghĩa người dùng có quyền tìm bất kỳ account/attribute nào.

Ví dụ với một giá trị `A*(B)\C`, giá trị đã được escape theo filter sẽ trở thành:

```text
Giá trị đầu vào:         A*(B)\C
Giá trị sau filter-escape: A\2a\28B\29\5cC
Equality filter:        (cn=A\2a\28B\29\5cC)
```

Khi LDAP server phân tích filter, `\2a` tương ứng với **ký tự dấu sao nằm trong giá trị**, không phải một chỗ để mở rộng tìm kiếm.

### LDAP filter escaping không phải DN escaping

**Distinguished Name (DN)** như `cn=Alice,ou=People,dc=example,dc=org` là một định danh entry; cú pháp chuỗi của DN được mô tả trong **RFC 4514**, khác với filter string trong RFC 4515.

Ví dụ một giá trị CN có dấu phẩy khi đưa vào DN có thể cần biểu diễn:

```text
DN:     cn=Alice\, Bob,ou=People,dc=example,dc=org
Filter: (cn=Alice, Bob)
```

Dấu phẩy có ý nghĩa phân tách các phần trong DN nhưng không phải một ký tự bắt buộc phải escape trong **filter assertion value**. Ngược lại, dấu sao cần escape trong filter khi muốn literal nhưng không phải wildcard của cú pháp DN. Không dùng `escapeFilterValue` để tạo DN, hoặc dùng hàm escape DN làm bảo vệ filter. Khi tạo DN, ưu tiên API DN builder/escape của thư viện LDAP hoặc xử lý đúng RFC 4514.

## 4. Rủi ro khi nối raw input vào LDAP filter

### 4.1. Đổi ý nghĩa từ tìm một giá trị sang tìm sự hiện diện

Giả sử API tra cứu hồ sơ bằng username:

```ts
// KHÔNG AN TOÀN: minh họa anti-pattern.
function unsafeUserFilter(rawUsername: string): string {
  return "(&(objectClass=person)(uid=" + rawUsername + "))";
}
```

Nếu `rawUsername` là `*`, filter có thể trở thành `(&(objectClass=person)(uid=*))`. Thay vì tìm entry có username literal `*`, điều kiện `uid=*` yêu cầu thuộc tính `uid` **có tồn tại**. Một service không xử lý kết quả nhiều entry đúng cách có thể mở rộng truy vấn hơn dự kiến.

Nếu dữ liệu còn chứa `(`, `)` hoặc `\`, việc nối raw có thể làm đổi cấu trúc/độ hợp lệ của filter. Chỉ chặn dấu sao không xử lý hết các ký tự đặc biệt của RFC 4515.

### 4.2. Wildcard được cố tình thêm trong chức năng tìm kiếm

Một tính năng *autocomplete* thường cần prefix search: ví dụ tên bắt đầu bằng `An`. Đây là trường hợp wildcard hợp lệ, nhưng cần xác định ranh giới:

- **Không an toàn:** `"(cn=" + rawPrefix + "*)"` vì `rawPrefix` có thể tự chứa wildcard hoặc ký tự cú pháp khác.
- **An toàn theo cấu trúc:** `"(cn=" + escapeFilterValue(validatedPrefix) + "*)"`. Chỉ dấu `*` cuối cùng do **server tự thêm** có ý nghĩa wildcard.

Nếu người dùng nhập `An*`, biểu thức sau escape sẽ chứa `An\2a*`: tìm prefix literal `An*`, rồi mới cho phép phần sau bất kỳ. Người dùng không được quyền thêm wildcard khác bằng cách gõ `*` vào ô tìm kiếm.

### 4.3. LDAP injection không đồng nghĩa authentication bypass

Wildcard injection có thể **mở rộng hoặc thay đổi tập entry được trả về**, nhưng kết quả bảo mật còn phụ thuộc logic sau đó. Một hệ thống xác thực đúng phải kiểm tra danh tính **duy nhất** và xác minh mật khẩu bằng cơ chế bind/chính sách xác thực phù hợp; không được coi “search trả về ít nhất một entry” là đã đăng nhập.

Với thư mục chứa nhiều account, kết quả nhiều entry phải bị xử lý theo hợp đồng, không lấy entry đầu tiên rồi mặc định đó là caller cần tìm. Mật khẩu không được đưa vào query filter như cách thay cho cơ chế authentication bind.

## 5. Ví dụ TypeScript: escape giá trị filter theo RFC 4515

Nếu thư viện LDAP được sử dụng có API **escape filter value** hoặc filter builder an toàn, ưu tiên API đó thay vì viết lại chuẩn escaping. Để thấy cơ chế hoạt động, ví dụ sau minh họa hàm escape cho **chuỗi Unicode hợp lệ**:

```ts
function escapeLdapFilterValue(input: string): string {
  return input.replace(/[\u0000()*\\]/g, (ch) => {
    switch (ch) {
      case "*": return "\\2a";
      case "(": return "\\28";
      case ")": return "\\29";
      case "\\": return "\\5c";
      default: return "\\00"; // NUL
    }
  });
}

console.log(escapeLdapFilterValue("An*"));     // An\2a
console.log(escapeLdapFilterValue("(admin)")); // \28admin\29
console.log(escapeLdapFilterValue("A\\B"));    // A\5cB

const exactValue = escapeLdapFilterValue("An*");
const exactFilter = "(cn=" + exactValue + ")";
// (cn=An\2a) : dấu sao là dữ liệu literal
```

Đây là minh họa cơ chế escape các ký tự ASCII đặc biệt theo RFC 4515, **không phải thư viện LDAP parser hoàn chỉnh**. Trong sản phẩm, cần thêm giới hạn input, kiểm tra Unicode hợp lệ, chính sách ký tự, normalize theo hợp đồng và thử tương thích với thư viện LDAP/directory thực tế. Không dùng hàm này để escape DN hay giá trị dạng byte nhị phân; những dữ liệu đó cần API phù hợp.

### 5.1. Build filter từ schema, không cho client nhập filter thô

Giả sử backend có endpoint tra cứu người dùng theo username, chỉ chấp nhận username ASCII theo hợp đồng, lấy base DN từ cấu hình server và chỉ trả các thuộc tính công khai đã được phân quyền:

```ts
import { z } from "zod";

const usernameSchema = z.string()
  .min(1)
  .max(64)
  .regex(/^[A-Za-z0-9._-]+$/);

const BASE_DN = "ou=people,dc=example,dc=org";

type DirectorySearch = {
  baseDN: string;
  scope: "sub";
  filter: string;
  attributes: string[];
  sizeLimit: number;
  timeLimit: number;
};

export function buildExactUserSearch(
  rawUsername: unknown,
): DirectorySearch {
  const username = usernameSchema.parse(rawUsername);

  return {
    baseDN: BASE_DN,
    scope: "sub",
    filter: "(&(objectClass=person)(uid=" +
      escapeLdapFilterValue(username) + "))",
    attributes: ["uid", "cn"],
    sizeLimit: 2,
    timeLimit: 3,
  };
}
```

Đoạn code tạo **đối tượng yêu cầu truy vấn minh họa**, không phụ thuộc một tên thư viện LDAP cụ thể. Ứng dụng thực sẽ chuyển nó vào LDAP client đúng với kiểu dữ liệu và hợp đồng của thư viện được dùng.

**Các lớp bảo vệ trong ví dụ:**

1. `rawUsername` là `unknown`, buộc kiểm tra runtime bằng `z.string()` và regex allowlist.
2. Filter có cấu trúc cố định `(&(objectClass=person)(uid=...))`. Giá trị username được escape trước khi đưa vào assertion.
3. Base DN là cấu hình server, không do người dùng truyền. Nếu multi-tenant có nhiều base DN, tenant phải được xác thực và ánh xạ qua registry đáng tin cậy.
4. Danh sách attributes cố định, tránh tự trả về các thuộc tính nhạy cảm như thông tin xác thực.
5. `sizeLimit` nhỏ giúp phát hiện logic chỉ mong đợi một account; khi tìm identity duy nhất, ứng dụng phải kiểm tra thực tế có đúng **một** entry.
6. `timeLimit` và các hạn mức phía client/server chỉ hỗ trợ kiểm soát tài nguyên; chúng không thay thế quyền đọc LDAP hay rate limiting.

### 5.2. Prefix search có wildcard do server kiểm soát

Nếu nghiệp vụ cần gợi ý tên, không nên nhận một chuỗi filter pattern tùy ý. Chỉ chấp nhận **giá trị prefix**, escape toàn bộ prefix rồi **thêm đúng một wildcard cuối**:

```ts
const prefixSchema = z.string()
  .trim()
  .min(2)
  .max(48)
  .refine((v) => !/[\u0000-\u001f\u007f]/u.test(v));

export function buildPrefixSearch(rawPrefix: unknown): DirectorySearch {
  const prefix = prefixSchema.parse(rawPrefix);
  const safePrefix = escapeLdapFilterValue(prefix);

  return {
    baseDN: BASE_DN,
    scope: "sub",
    filter: "(&(objectClass=person)(cn=" + safePrefix + "*))",
    attributes: ["cn", "uid"],
    sizeLimit: 30,
    timeLimit: 3,
  };
}

console.log(buildPrefixSearch("An*").filter);
// (&(objectClass=person)(cn=An\2a*))
```

Trong output này, `\2a` là dấu sao **literal do người dùng nhập**, còn dấu `*` cuối cùng là wildcard **do code server thêm** để thực hiện prefix matching. Nếu sản phẩm không cần hỗ trợ dấu sao literal trong tên, có thể dùng schema từ chối `*` hoàn toàn; nhưng vẫn nên escape phần giá trị để bảo vệ theo nhiều lớp.

**Cần phân biệt kết quả đúng cú pháp với chi phí hợp lý:** prefix rất ngắn, wildcard đầu chuỗi hoặc filter liên tục trên một base DN quá rộng có thể gây tải lớn. Cần giới hạn độ dài và tần suất, scope, size/time limit, index trên attribute tìm kiếm (nếu directory hỗ trợ), và kiểm soát quyền/khả năng enumeration.

## 6. Ví dụ Python với thư viện LDAP

Trong hệ sinh thái Python, thư viện như `ldap3` cung cấp helper cho escaping theo LDAP filter, ví dụ `ldap3.utils.conv.escape_filter_chars`. API cụ thể cần được xác minh theo phiên bản thư viện sử dụng; điều quan trọng là **escape value trước khi lắp vào filter cố định**.

```python
from ldap3 import SUBTREE
from ldap3.utils.conv import escape_filter_chars

BASE_DN = "ou=people,dc=example,dc=org"

def user_filter(username: str) -> str:
    if not isinstance(username, str):
        raise ValueError("Username must be a string")
    if not (1 <= len(username) <= 64):
        raise ValueError("Invalid length")

    safe_uid = escape_filter_chars(username)
    return "(&(objectClass=person)(uid=" + safe_uid + "))"

# conn là một LDAP connection được xác thực, TLS và cấp quyền đúng mức.
def search_user(conn, username: str):
    conn.search(
        search_base=BASE_DN,
        search_filter=user_filter(username),
        search_scope=SUBTREE,
        attributes=["uid", "cn"],
        size_limit=2,
        time_limit=3,
    )
    # Xử lý trường hợp 0 / 1 / nhiều kết quả theo chính sách ứng dụng.
    return conn.entries
```

Ví dụ minh họa không bao gồm kết nối, bind, xử lý referrals, exception hay chuyển đổi entries ra kiểu API; những phần đó phụ thuộc triển khai. Trước khi dùng kết quả cho đăng nhập/phân quyền, cần xác nhận entry duy nhất và quyền thực sự của người gọi. Với username nghiệp vụ có allowlist cụ thể, thêm regex/schema tương ứng; `escape_filter_chars` xử lý cú pháp LDAP, **không** quyết định username nào hợp lệ hoặc được phép truy vấn.

## 7. Wildcard, Unicode, URL decoding và các ngữ cảnh LDAP khác

### 7.1. Không dùng URL encoding hoặc HTML escaping thay LDAP filter escaping

Nếu một request chứa `?name=%2A`, parser URL thường cung cấp giá trị `*`. Lúc đó phải thực hiện **LDAP filter escaping** để có `\2a` trong assertion value. `encodeURIComponent()` và HTML entities giải quyết ngữ cảnh khác, không phải cú pháp RFC 4515.

Nếu ứng dụng percent-decode ở nhiều tầng, cần chỉ định một lớp chịu trách nhiệm parse/decode và validate trên **giá trị cuối cùng được sử dụng**. Không nên viết logic “thử decode thêm cho tới khi không còn phần trăm” vì có thể tạo khác biệt giữa validation và lúc truy vấn thực tế.

### 7.2. Unicode normalization không thay LDAP escaping

Một số tên chứa Unicode có thể có nhiều biểu diễn tương đương; matching rule của LDAP attribute lại có các quy tắc riêng. Nếu ứng dụng quyết định chuẩn hóa bằng NFC hay thay đổi chữ hoa/thường, chính sách phải nhất quán giữa tạo entry và tìm kiếm.

Thứ tự thường hợp lý là: parse/decode đúng giao thức → validate/normalize theo hợp đồng field → **escape LDAP filter assertion value** → ghép vào cấu trúc cố định → gửi qua client. Không dùng Unicode normalization như bộ lọc chống injection và không giả định chuỗi giống nhau về hình dáng sẽ khớp theo mọi directory schema.

### 7.3. DN, filter, attribute name và search scope có quy tắc khác nhau

- **Filter value:** escape theo RFC 4515.
- **DN value:** escape theo RFC 4514, dùng DN builder/helper chuyên dụng.
- **Attribute name:** không phải một nơi để “escape rồi cho nhập tùy ý”. Chọn từ allowlist như `uid`, `cn`, `mail`.
- **Base DN và scope:** là lựa chọn tài nguyên/quyền, phải đến từ cấu hình hoặc mapping được server kiểm soát, không từ raw request.
- **Các control/filter mở rộng:** có thể có cú pháp và semantics riêng. Chỉ mở qua API chuyên dụng, không cho caller nhập filter DSL hoàn chỉnh khi không có yêu cầu và phân quyền rõ ràng.

LDAP filter có thể kết hợp `&`, `|`, `!`, dấu ngoặc và matching rules. Escaping chỉ dấu sao trong giá trị **không đủ** để ngăn việc dữ liệu thay đổi filter nếu còn ký tự cú pháp khác chưa được xử lý.

## 8. Quản lý rủi ro liệt kê tài khoản và lạm dụng truy vấn

Ngay cả một prefix filter được dựng an toàn cũng có thể được dùng để thu thập danh sách tài khoản nếu endpoint cho phép gọi liên tục hoặc công khai nhiều attributes.

| Rủi ro | Biện pháp phù hợp |
| --- | --- |
| Presence filter trả quá nhiều người dùng | Không cho phép client chọn `uid=*`; truy vấn exact hoặc prefix có giới hạn. |
| Prefix quá ngắn / tìm quá rộng | Min length, limit số kết quả, time limit, index, throttle và scope hẹp. |
| Lộ thông tin thư mục | Chỉ trả các field được phép; giới hạn base DN và ACL LDAP. |
| Tìm theo tên của tenant khác | Xác thực người gọi, ánh xạ tenant sang base DN/scope theo registry phía server, kiểm tra quyền ở kết quả nếu cần. |
| Brute-force / account enumeration | Rate limit, audit, phản hồi xác thực phù hợp, hạn chế tính khác biệt của lỗi. |
| LDAP server bị chậm | Timeout, paging có kiểm soát, circuit breaker và giới hạn số truy vấn đồng thời. |
| Lộ thông tin nhạy cảm qua log | Không ghi mật khẩu/bind secret/raw PII; lọc CR/LF/control trong log. |
| Rò rỉ hoặc sửa truy vấn trên đường truyền | Dùng LDAPS/StartTLS với kiểm tra chứng chỉ, cấu hình kết nối/bind an toàn. |

**Đừng biến `sizeLimit=1` thành logic “có bản ghi là đăng nhập thành công”.** Mục tiêu của hạn mức là kiểm soát kết quả, không phải xác thực danh tính. Nếu một query exact trả nhiều entry bất thường, phải xử lý theo quy tắc uniqueness của directory, không tự chọn người đầu tiên.

## 9. Ma trận kiểm thử LDAP wildcard handling

Kiểm thử trong môi trường cô lập, với directory giả/instance thử nghiệm và dữ liệu không nhạy cảm. Mục tiêu là xác nhận **wildcard chỉ xuất hiện ở vị trí do ứng dụng cho phép** và dữ liệu người dùng không điều khiển cấu trúc filter.

| Ca thử | Input hoặc chế độ | Kỳ vọng |
| --- | --- | --- |
| Exact username thông thường | `alice` | `(uid=alice)` trong cấu trúc server đã định nghĩa. |
| Exact literal asterisk | `*` khi field cho phép ký tự này | `(uid=\2a)`, không biến thành `(uid=*)`. |
| Prefix bình thường | `An` | `(cn=An*)`, wildcard cuối do server thêm. |
| Prefix có sao trong dữ liệu | `An*` | `(cn=An\2a*)`, sao do client nhập được escape. |
| Presence filter do caller thử gửi | Chuỗi filter-like `(uid=*)` | Được xử lý như một **giá trị đã escape** hoặc bị schema từ chối; không thay filter do server dựng. |
| Dấu ngoặc | `(admin)` | Giá trị được mã thành `\28admin\29`. |
| Backslash | `A\B` | Giá trị được mã thành `A\5cB`. |
| NUL | String chứa ký tự NUL | Bị validator từ chối hoặc được encode `\00` theo hợp đồng; không bị cắt/ngầm biến đổi. |
| Dấu sao đã escape dạng text | Input ký tự `\2a` (backslash + 2 + a) | Escape backslash thành `\5c` để không tự giải mã thành dấu sao có ý nghĩa mới. |
| Ký tự Unicode | Tên có dấu, combining marks | Được decode/normalize theo policy rồi escape theo RFC 4515, không phá Unicode. |
| URL encoded asterisk | `%2A` trong GET query | HTTP parse đúng một lần; filter assertion mang `\2a` nếu tìm literal. |
| Input quá dài | Prefix vượt giới hạn | Bị từ chối trước LDAP request. |
| Filter do client tự chọn | Request có `filter=...` | Schema từ chối field không được phép; không chuyển raw filter vào LDAP API. |
| Attribute không thuộc allowlist | `attribute=userPassword` | Không cho chọn raw attribute; chỉ lấy attribute được quyền. |
| Base DN không được phép | Client gửi DN của đơn vị khác | Không làm thay đổi base DN hoặc vượt phạm vi phân quyền. |
| Truy vấn ra nhiều entry | Filter khớp >1 tài khoản cho exact username | Không coi tài khoản đầu tiên là danh tính hợp lệ. |
| Rate/time/size limit | Request lặp và wildcard quá rộng | Áp dụng giới hạn tài nguyên và phát hiện enumeration. |
| Xác thực với mật khẩu | Input từ màn hình login | Quy trình xác thực thực sự kiểm tra bind/password, không dựa vào search match. |

### Unit test cho filter string

Một bộ kiểm thử đơn giản có thể xác nhận chính chuỗi filter được dựng thay vì thực hiện truy vấn tấn công trên production:

```ts
// Pseudocode/Jest-style assertions.
expect(escapeLdapFilterValue("*")).toBe("\\2a");
expect(escapeLdapFilterValue("(x)")).toBe("\\28x\\29");
expect(escapeLdapFilterValue("a\\b")).toBe("a\\5cb");

expect(buildExactUserSearch("alice").filter)
  .toBe("(&(objectClass=person)(uid=alice))");

expect(buildPrefixSearch("An*").filter)
  .toBe("(&(objectClass=person)(cn=An\\2a*))");
```

Vì `buildExactUserSearch` có allowlist ASCII không cho dấu sao nên kiểm thử literal `*` được thực hiện **trực tiếp trên hàm escape**; nếu sản phẩm cần username chứa `*`, phải thay hợp đồng schema theo nghiệp vụ và giữ escaping. Unit test cần được bổ sung integration test trên LDAP server để kiểm tra matching rules, result limits, ACL, Unicode và lỗi parser thực tế.

## 10. Các lỗi thiết kế thường gặp

- **“LDAP wildcard giống SQL `%`.”** LDAP dùng dấu sao `*` theo grammar filter riêng; SQL `LIKE`, XPath, regex và LDAP không thể chia sẻ một hàm escaping.
- **“Chỉ escape dấu sao là đủ.”** Giá trị LDAP filter còn phải xử lý `(`, `)`, `\` và NUL theo RFC 4515.
- **“`%2A` trong URL là đã vô hiệu hóa wildcard.”** Parser URL thường giải mã `%2A` thành `*` trước khi tạo LDAP filter.
- **“Escape toàn bộ filter string.”** Cấu trúc filter phải do ứng dụng dựng; escaping chỉ áp dụng cho assertion value.
- **“Dùng hàm escape DN để bảo vệ filter.”** RFC 4514 và RFC 4515 khác nhau; dấu phẩy, dấu sao và quy tắc quote không giống nhau.
- **“Đã escape thì được cho phép mọi search.”** Escaping không xác thực quyền xem user/OU/attribute, cũng không ngăn tìm kiếm quá rộng.
- **“Autocomplete có thể chấp nhận wildcard từ caller.”** Chức năng prefix search nên chỉ nhận prefix; wildcard được server thêm vào đúng vị trí.
- **“Trả về một kết quả bất kỳ là xác thực thành công.”** LDAP search không thay thế password verification và uniqueness checks.
- **“Chỉ dùng regex blacklist để chặn injection.”** Một allowlist nghiệp vụ có thể hợp lý, nhưng filter escaping và quyền LDAP vẫn cần được áp dụng tại sink.
- **“Dữ liệu từ directory đã an toàn cho mọi nơi.”** Kết quả LDAP còn có thể đi sang SQL, HTML, template hoặc prompt; từng sink vẫn cần phòng vệ riêng.

## 11. Checklist khi review endpoint LDAP

1. Đã phân biệt rõ *exact*, *prefix*, *contains* và *presence search* trong hợp đồng API chưa?
2. Client có được phép điều khiển cả filter/attribute name/base DN/scope hay chỉ cung cấp các giá trị theo schema?
3. Mọi giá trị filter có được escape đúng RFC 4515 hoặc qua safe filter builder không?
4. Nếu server chủ động thêm `*` để tìm prefix, wildcard có chỉ được thêm **sau khi escape toàn bộ input** không?
5. Có test cho `*`, `(`, `)`, `\`, NUL, URL percent-encoding và các chuỗi đã mang dấu backslash không?
6. DN có dùng RFC 4514/API DN builder thay vì dùng nhầm escape filter không?
7. Có validation kiểu/độ dài/Unicode, cùng chính sách normalization nhất quán giữa tìm và ghi không?
8. Base DN, search scope, result attributes và account quyền truy cập LDAP có được giới hạn theo caller/tenant không?
9. Có size/time limit, rate limit, index, giám sát enumeration, TLS và log che PII/secret không?
10. Với luồng xác thực, có xác nhận account duy nhất và cơ chế xác minh mật khẩu thật sự, không dựa vào “search có kết quả”, không?

**Nguyên tắc cốt lõi:** trong LDAP filter, **dấu `*` từ dữ liệu người dùng phải là dữ liệu literal (`\2a`), không phải wildcard**. Hãy xác định chế độ tìm kiếm bằng API, escape giá trị theo RFC 4515, chỉ cho phép wildcard do server chủ động chèn ở vị trí hợp lệ, và kết hợp validation, phân quyền cùng giới hạn truy vấn.
