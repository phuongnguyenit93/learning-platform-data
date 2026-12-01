# LDAP test: kiểm thử ranh giới dữ liệu và cú pháp trong truy vấn thư mục

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Lập kế hoạch **kiểm thử LDAP injection** cho tìm kiếm tài khoản, đăng nhập, tra nhóm và phân quyền, thay vì chỉ gửi vài chuỗi chứa ký tự đặc biệt.
2. Phân biệt **LDAP search filter**, **Distinguished Name (DN)**, **Relative Distinguished Name (RDN)**, LDAP URL và các tham số giao thức; chọn phép escaping/binding theo **đúng ngữ cảnh**.
3. Đọc và kiểm những ký tự có ý nghĩa trong **LDAP filter theo RFC 4515**, đặc biệt `*`, `(`, `)`, backslash và NUL; nhận diện lỗi khi dữ liệu bị nối thẳng thành biểu thức lọc.
4. Viết unit tests cho filter builder, canonicalization, wildcard policy, Unicode, null bytes, độ dài, thiếu field và lỗi kiểu.
5. Thiết lập một **directory fixture cô lập**, dùng `ldap3` mock hoặc máy chủ LDAP thử nghiệm để xác minh truy vấn thật **không mở rộng tập kết quả** khi input chứa cú pháp lọc.
6. Kiểm Java JNDI filter-argument substitution, Python `ldap3.utils.conv.escape_filter_chars` và các API tương đương theo cách **không tự nối raw strings**.
7. Kiểm tính đúng của **base DN, search scope, bind identity, attribute allowlist, ACL, authorization theo tenant, kết quả rỗng/trùng và giới hạn tài nguyên**.
8. Tách vấn đề **filter injection** khỏi **username enumeration, LDAP credential handling, anonymous access, TLS/LDAPS, referrals** và denial of service, nhưng biết cách kiểm phối hợp.
9. Thiết kế ma trận positive/negative tests, integration tests, fuzz/property-based tests, observability và evidence giúp phân biệt **bị chặn đúng** với **khai thác thành công**.
10. Tích hợp bộ test LDAP vào CI theo hướng fail closed, bảo vệ tài khoản thử nghiệm và không dùng directory production làm nơi fuzz.

Bài **LDAP test** nằm trong chương **Testing** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tập trung vào injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; các kỹ thuật quan trọng gồm tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Bài này tập trung vào **thiết kế và thực hành kiểm thử an toàn cho các ranh giới LDAP**, không phải hướng dẫn tấn công directory thật.

## 1. LDAP là gì, và tại sao cần kiểm injection?

LDAP (*Lightweight Directory Access Protocol*) cho phép ứng dụng tra cứu, xác thực hoặc quản lý các entry trong một directory, thường là danh tính, tài khoản, nhóm, thuộc tính nhân sự và cấu trúc tổ chức. Một ứng dụng có thể nhận `username` từ HTTP rồi tìm entry trong LDAP:

~~~text
HTTP request -> username
             -> LDAP search filter builder
             -> LDAP server parser
             -> matched entries
             -> application authorization / response
~~~

Nếu giá trị `username` được nối vào **nguồn cú pháp filter** thay vì dùng như **assertion value**, ký tự đặc biệt của người dùng có thể làm thay đổi điều kiện tìm kiếm hoặc dẫn đến parser error. Điều này tương tự **SQL injection**, nhưng grammar, escaping và binding API của LDAP khác SQL.

Ví dụ ý tưởng filter cố định:

~~~ldap
(&(objectClass=inetOrgPerson)(uid=alice))
~~~

Nghĩa là tìm một entry có `objectClass=inetOrgPerson` và `uid=alice`. Cấu trúc `(&(...)(...))` là cú pháp LDAP filter; `alice` phải đóng vai trò **dữ liệu so khớp**, không được quyết định thêm `|`, `&`, hoặc điều kiện `uid=*`.

Một search filter an toàn **chưa đủ để xác thực hoặc cấp quyền**: ứng dụng còn cần bind đúng danh tính, kiểm số lượng entry, giới hạn vùng tìm kiếm và quyền truy cập.

## 2. Phạm vi kiểm thử: filter injection không phải toàn bộ an toàn LDAP

| Vấn đề | Bối cảnh | Bằng chứng test cần thu |
|---|---|---|
| LDAP filter injection | Chuỗi người dùng đi vào filter grammar | Input không thêm nhánh, đổi toán tử hoặc mở rộng tập kết quả |
| DN/RDN injection | Giá trị dùng để tạo distinguished name | DN được dựng theo DN-escaping/context API và không đổi cấu trúc |
| LDAP URL misuse | User kiểm URL/server/host | Destination/scheme/host policy, không SSRF/credential leakage |
| Authentication bypass | Tra tài khoản/bind sai trình tự hoặc kiểm kết quả sai | Không đăng nhập được chỉ nhờ search match |
| Authorization bypass | Search đúng nhưng trả thuộc tính/entry ngoài quyền | Không đọc được tài khoản, OU, tenant hoặc nhóm trái scope |
| Anonymous/overprivileged bind | Service account có quyền quá rộng | Anonymous bị hạn chế; bind account chỉ có quyền cần thiết |
| Resource exhaustion | Search scope/filter/size/time quá rộng | Bounded server/client work, timeout, pagination policy |
| Referral abuse | Client tự đuổi referrals tới đích ngoài policy | Không chuyển credentials hoặc truy vấn ngoài allowlist |
| Transport/security | Simple bind trên kết nối thiếu bảo vệ | TLS/certificate verification theo môi trường |
| Error/observability | LDAP exception được phản chiếu hoặc log raw filter | Client error trung tính; log metadata đã được giới hạn |

**Trọng tâm của “LDAP test” ở bài này là kiểm chứng ranh giới filter/DN và các hiệu ứng bảo mật**, không trộn mọi lỗi kết nối thành bằng chứng injection.

## 3. Thuật ngữ tối thiểu trước khi viết test

- **Entry:** một bản ghi của directory, ví dụ `uid=alice,ou=people,dc=example,dc=test`.
- **Attribute:** thuộc tính, ví dụ `uid`, `cn`, `mail`, `memberOf`; danh sách thuộc tính và semantics tùy schema/server.
- **DN:** tên định vị một entry trong directory tree, ví dụ `uid=alice,ou=people,dc=example,dc=test`.
- **RDN:** thành phần tương đối của DN, ở ví dụ là `uid=alice`.
- **Base DN:** node bắt đầu search, ví dụ `ou=people,dc=example,dc=test`.
- **Search scope:** `BASE`, `ONELEVEL` hoặc `SUBTREE`, quyết định vùng entries được xét.
- **Search filter:** biểu thức chọn entries, như `(uid=alice)` hoặc `(&(objectClass=person)(uid=alice))`.
- **Bind identity:** danh tính kết nối mà LDAP server dùng để đánh giá quyền, có thể là service account hoặc user account.
- **Referral:** phản hồi có thể chỉ client sang directory/server khác; phải có policy về follow, host và credentials.
- **Assertion value:** dữ liệu bên phải điều kiện lọc, ví dụ `alice`; không nên chứa cú pháp ngoài ý định.

### Sơ đồ ranh giới

~~~mermaid
flowchart LR
    A["HTTP/API input"] --> B["Type + length + domain validation"]
    B --> C["Fixed LDAP filter structure"]
    C --> D["Bind argument / context-specific escaping"]
    D --> E["LDAP server filter parser"]
    F["Server-owned base DN + search scope"] --> E
    G["Least-privilege bind identity"] --> E
    E --> H["0/1/many search results"]
    H --> I["Identity & authorization checks"]
    I --> J["Minimal API response"]
~~~

Mỗi mũi tên cần test riêng: **filter không bị đổi cú pháp**, search không vượt scope, bind không cấp thêm quyền, và kết quả không tự tạo một phiên đăng nhập.

## 4. Đặt mục tiêu kiểm thử theo hành vi, không theo “payload trúng lỗi”

Một bộ LDAP test tốt trả lời được:

1. Input bình thường có trả đúng entry không?
2. Input chứa các ký tự filter-special có **được so khớp như dữ liệu** hoặc bị từ chối theo schema, thay vì được diễn giải như filter structure?
3. Input không tồn tại có trả **0 entries** không?
4. Một input không được phép có thể khiến search trả nhiều entries hơn dự định không?
5. **Không có entry** khác **nhiều entry** ra sao trong login flow?
6. Tài khoản bị vô hiệu hóa, khóa, thiếu nhóm, sai tenant có bị từ chối không?
7. Base DN/scope/attribute list có bị user ảnh hưởng ngoài allowlist không?
8. Truy vấn quá lớn/chậm/referral có được giới hạn mà không rò rỉ credentials không?
9. Lỗi LDAP có làm API phản chiếu full filter, DN, stack trace, password hay URL nội bộ không?
10. Các đường truy cập khác nhau (login, user search, role lookup, admin export) có cùng chính sách ranh giới không?

Test chỉ kiểm `HTTP 400` có thể bỏ sót trường hợp hệ thống **đã gọi LDAP server với filter nguy hiểm trước khi trả lỗi**. Với từng test, cần đo cả **LDAP call arguments** và **kết quả/side effects**.

## 5. LDAP filter grammar: vì sao ký tự đặc biệt quan trọng?

Theo cú pháp LDAP search filter thường được mô tả bởi RFC 4515, các cấu trúc cơ bản:

~~~ldap
(uid=alice)
(&(objectClass=person)(uid=alice))
(|(uid=alice)(uid=bob))
(!(accountStatus=disabled))
(cn=Ann*)
~~~

Trong các ví dụ trên:

- `&` biểu diễn AND, `|` biểu diễn OR, `!` biểu diễn NOT ở **vị trí toán tử filter**.
- `*` không-escaped trong một assertion value có thể mang semantics **substring wildcard** hoặc **presence** tùy cấu trúc.
- Dấu `(` và `)` xác định phạm vi biểu thức.
- Backslash khởi đầu chuỗi escape gồm **hai chữ số hex** trong filter string.

Điều quan trọng khi test: một `uid` bằng literal `alice*` phải **so khớp dấu sao như ký tự dữ liệu**, không chuyển thành tìm mọi username bắt đầu bằng `alice`, trừ khi sản phẩm **cố ý** hỗ trợ tìm substring và tự xây filter từ các thành phần có kiểm soát.

## 6. RFC 4515: các ký tự cần escape trong assertion value

Khi biểu diễn dữ liệu UTF-8 trong **LDAP filter string**, những ký tự bắt buộc escape bao gồm:

| Giá trị dữ liệu | Hex byte / filter escape | Vì sao |
|---|---|---|
| `*` | `\2a` | Không trở thành wildcard/presence |
| `(` | `\28` | Không bắt đầu nhánh filter |
| `)` | `\29` | Không đóng nhánh filter |
| Backslash (U+005C) | `\5c` | Không bắt đầu chuỗi escape do client tự điều khiển |
| NUL / `\x00` | `\00` | Tránh biến đổi/chuỗi không hợp lệ |

Trong bảng, `\2a` có nghĩa **một ký tự backslash theo sau bởi hai chữ số hex** trong filter source. Ví dụ:

~~~text
Input (giá trị uid thật): a*b
Assertion value trong filter source: a\2ab
Filter hoàn chỉnh: (uid=a\2ab)
~~~

Khi đọc giá trị đó, LDAP filter parser hiểu `\2a` thành **byte dữ liệu `*`**, không phải wildcard. Dấu backslash (U+005C) ở đây không phải HTML entity, URL percent-encoding hay JavaScript escaping.

### Dấu `&`, `|` và `!` có phải đều cần escape?

Chúng có ý nghĩa **ở vị trí cú pháp filter operator**, nhưng không nằm trong danh sách năm ký tự bắt buộc escape của RFC 4515 cho assertion value. Chính các dấu ngoặc và ranh giới parser là quan trọng để không cho người dùng tạo filter branches mới. **Không tự sáng tạo một blacklist “các ký tự xấu”** thay vì dùng API escaping/binding đúng chuẩn.

## 7. LDAP filter escaping khác DN escaping

Hai ngữ cảnh có quy tắc khác nhau:

~~~text
Filter assertion:
  (uid=VALUE)

Relative Distinguished Name:
  uid=VALUE,ou=people,dc=example,dc=test
~~~

Trong filter, dấu sao `*` phải được biểu diễn bằng `\2a` nếu nó là dữ liệu literal. Trong DN/RDN, những ký tự có ý nghĩa vị trí gồm **comma, plus, quote, backslash, angle brackets, semicolon, equals**, và các trường hợp **space ở đầu/cuối, `#` ở đầu** theo RFC 4514.

| Ngữ cảnh | Giá trị cần bảo vệ | Cơ chế |
|---|---|---|
| LDAP search filter | Assertion value như `uid`, `mail` | RFC 4515 filter-value escaping hoặc binding API |
| RDN/DN | Một thành phần của tên phân cấp | DN/RDN builder hoặc escaping theo RFC 4514 |
| LDAP URL | Host, base DN, filter components của URL | LDAP URL parser/builder và URL policy |
| HTTP URL query chứa input LDAP | Query component từ browser tới API | HTTP URL encoding, **không thay LDAP filter escaping** |

**Không dùng `escape_filter_chars` để ghép DN**, không dùng DN-escape cho filter, và không dùng HTML escaping cho cả hai.

## 8. Threat model cho một chức năng tra cứu LDAP

Giả sử một API:

~~~http
GET /api/directory/users?uid=alice
~~~

Backend tra LDAP bằng tài khoản dịch vụ:

~~~text
base DN: ou=people,dc=example,dc=test
scope: SUBTREE
filter: (&(objectClass=inetOrgPerson)(uid=alice))
attributes: uid, cn, mail
~~~

Các rủi ro cần kiểm:

1. `uid` được ghép raw vào filter → **filter manipulation**.
2. `uid` bị dùng để thay đổi base DN hoặc scope → search ngoài phân vùng.
3. User được chọn bất kỳ attribute hoặc sort/filter field → rò rỉ attribute nhạy cảm.
4. Search scope `SUBTREE` dùng ở nơi đáng lẽ chỉ cần `ONELEVEL` → quá nhiều dữ liệu và chi phí.
5. Kết quả có nhiều entry nhưng app chọn entry đầu tiên để đăng nhập → **identity confusion**.
6. Service account có quyền đọc toàn bộ directory, app trả dữ liệu vượt tenant → **authorization**.
7. Server trả referral và client tự follow với credential → **credential exposure/SSRF-like boundary**.
8. Exception chứa full DN/query và được trả API → tiết lộ topology.
9. Request có thể gây broad search/large result → resource exhaustion.
10. Test lưu toàn bộ sample credentials trong logs/CI artifact → lộ bí mật thử nghiệm.

## 9. Phân tầng kiểm thử LDAP injection

| Tầng | Đầu vào và công cụ | Cần chứng minh |
|---|---|---|
| Unit validation | Type/length/format checks | Input sai bị từ chối trước LDAP call |
| Unit filter builder | Representative special chars | Filter giữ grammar, value được escape đúng |
| Fake/spy client | Captured base/scope/filter/attributes | Không phát sinh filter/base tùy ý |
| Mock directory | `ldap3` MOCK_SYNC hoặc tương đương | Chỉ entry đúng được trả từ tập fixture |
| Integration LDAP | Directory cô lập với ACL/schema thật | Server thực sự diễn giải filter như dự kiến |
| Authentication E2E | Test users, login flow | Không bypass bind/MFA/account status |
| Authorization E2E | Cross-tenant/test roles | Không xem/match data ngoài quyền |
| Resource tests | Bounded corpus/filters/timeouts | Search có size/time budget |
| Security observability | Structured events/metrics | Không log raw credentials/filter payload |
| CI regression | Tests deterministic + controlled environment | Thay code/library không mở lại lỗi |

**Không lấy một kết quả unit test escaping làm bằng chứng chắc chắn LDAP server an toàn**; cần có ít nhất một tầng kiểm truy vấn thật và ứng xử business.

## 10. Chuẩn bị dữ liệu thử cô lập, không dùng directory production

Tạo một thư mục thử nghiệm thuộc quyền kiểm soát của đội:

~~~text
dc=example,dc=test
├── ou=people
│   ├── uid=alice
│   ├── uid=alice2
│   ├── uid=bob
│   └── uid=svc-test
├── ou=groups
│   ├── cn=readers
│   └── cn=admins
└── ou=tenants
    ├── ou=tenant-a
    └── ou=tenant-b
~~~

Đây là **sơ đồ logic dữ liệu thử**, không yêu cầu các DNs thực tế phải có đúng cấu trúc như hình. Mỗi máy chủ LDAP có schema/objectClass và ACL khác nhau.

Gợi ý fixtures:

| Entry | Vai trò | Thuộc tính | Kỳ vọng |
|---|---|---|---|
| `alice` | User A | `uid=alice`, `cn=Alice` | Match exact `uid=alice` |
| `alice2` | User khác | `uid=alice2` | Không match khi tìm `alice` |
| `bob` | User B | `uid=bob` | Không bị trả từ một search của Alice |
| `svc-test` | Service-only fixture | `uid=svc-test` | Không trả theo public user search nếu policy loại |
| Disabled user | Không được đăng nhập | Attr/trạng thái server-specific | Login deny dù search match |
| Tenant B user | Thuộc scope khác | Metadata tenant/OU tùy thiết kế | Caller tenant A không đọc được |
| Group member | Có nhóm được cấp | Member syntax theo schema | Chỉ cấp quyền khi membership được xác minh |
| Group nonmember | Không có nhóm | Membership thiếu | Không được gán quyền vì filter mở rộng |

**Test identity và password chỉ dùng trong test directory.** Đặt seed fixture/sandbox có thể reset; không dùng tài khoản khách hàng thật hoặc admin production để thử filter manipulation.

## 11. Phản mẫu: nối username thẳng vào LDAP filter

Một anti-pattern trong nhiều ngôn ngữ:

~~~python
def unsafe_user_filter(username: str) -> str:
    # SAI: username là một phần của filter source.
    return f"(&(objectClass=inetOrgPerson)(uid={username}))"
~~~

Với một input có dấu ngoặc, dấu sao và toán tử filter, chuỗi cuối **không còn bảo đảm có cùng cấu trúc với filter dự kiến**. Có payload có thể gây parser error; một số kết hợp ký tự có thể thay đổi điều kiện search. Không cần tạo một ví dụ khai thác thành công trên directory thật để chứng minh lỗi **trust boundary**: một caller có thể kiểm soát cú pháp ở nơi đáng lẽ chỉ điều khiển assertion value.

### Một test có thể gây cảm giác an toàn giả

~~~python
def test_unsafe_filter_with_simple_value():
    assert unsafe_user_filter("alice") == (
        "(&(objectClass=inetOrgPerson)(uid=alice))"
    )
~~~

Test này chỉ chứng minh **happy path**, không kiểm `*`, `(`, `)`, backslash, NUL, Unicode hay kết quả search. Một filter có vẻ đúng với `alice` vẫn có thể bị injection.

## 12. Thiết kế filter builder cho một assertion value

Với Python và thư viện `ldap3`, có helper `escape_filter_chars` chuyên dành cho **filter assertion value**:

~~~python
from ldap3.utils.conv import escape_filter_chars

LDAP_UID_MAX = 64


def require_uid_text(raw: object) -> str:
    if not isinstance(raw, str):
        raise TypeError("uid must be a string")
    if not 1 <= len(raw) <= LDAP_UID_MAX:
        raise ValueError("uid length out of range")
    if "\x00" in raw:
        # Quy tắc nghiệp vụ: UID không được chứa NUL.
        raise ValueError("NUL is not allowed in uid")
    return raw


def build_exact_user_filter(raw_uid: object) -> str:
    uid = require_uid_text(raw_uid)
    escaped_uid = escape_filter_chars(uid)
    return (
        "(&(objectClass=inetOrgPerson)"
        f"(uid={escaped_uid}))"
    )
~~~

Quy tắc ở trên được phân tách:

1. **Validation:** UID phải là string không rỗng, không vượt độ dài và không chứa NUL theo hợp đồng sản phẩm.
2. **Encoding:** filter escaping bảo vệ ký tự syntax đặc biệt khi `uid` được đưa vào assertion value.
3. **Filter structure:** `objectClass` và attribute name `uid` là phần **do ứng dụng sở hữu**, không lấy raw từ user.

`escape_filter_chars` là helper của `ldap3`, không phải API Python chuẩn. Muốn chạy ví dụ phải cài `ldap3` theo phiên bản được dự án quản lý. Dùng một encoder đã được kiểm chứng hoặc **parameter/binding API** của LDAP library khi có; không tự phát minh regex escape.

### Không dùng escaping để cấp phép mọi giá trị

Nếu `uid` theo nghiệp vụ chỉ cho chữ/số/`._-`, có thể dùng allowlist format trước khi gọi filter builder. Nhưng tránh giả định mọi directory dùng grammar này: email/UPN, tên hiển thị có Unicode và domain naming policies rất khác nhau.

Quan trọng hơn, **format validator không thay escaping** nếu một ngày field được mở rộng; filter builder phải có contract an toàn độc lập.

## 13. Unit test bảng ký tự RFC 4515 trong Python

Với hàm `build_exact_user_filter`:

~~~python
import unittest

from ldap3.utils.conv import escape_filter_chars


class LdapFilterEncodingTests(unittest.TestCase):
    def test_special_characters_are_escaped(self):
        # Raw strings ở assertions giữ đúng dấu backslash trong filter.
        cases = {
            "*": r"\2a",
            "(": r"\28",
            ")": r"\29",
            "\\": r"\5c",
        }

        for raw, expected in cases.items():
            with self.subTest(raw=repr(raw)):
                self.assertEqual(
                    escape_filter_chars(raw),
                    expected,
                )

    def test_exact_username_retains_fixed_filter_structure(self):
        self.assertEqual(
            build_exact_user_filter("alice"),
            "(&(objectClass=inetOrgPerson)(uid=alice))",
        )

    def test_filter_metacharacters_are_data(self):
        actual = build_exact_user_filter("a*b")
        self.assertEqual(
            actual,
            r"(&(objectClass=inetOrgPerson)(uid=a\2ab))",
        )

    def test_reject_invalid_types_and_limits(self):
        bad = [None, 7, True, "", "a" * 65, "\x00"]
        for value in bad:
            with self.subTest(value=repr(value)):
                with self.assertRaises((TypeError, ValueError)):
                    build_exact_user_filter(value)


if __name__ == "__main__":
    unittest.main()
~~~

Test này cho thấy `*` trở thành **literal assertion value** thay vì wildcard. Nếu sản phẩm yêu cầu UID không được chứa `*`, validation có thể từ chối sớm; nhưng unit test cho encoder vẫn cần để kiểm chính cơ chế phòng vệ.

### Những điều test chưa chứng minh

- Chưa có LDAP server thật để kiểm entry được trả về.
- Chưa kiểm DN/base/scope/ACL.
- Chưa chứng minh login không bypass bind.
- Chưa kiểm referral/TLS/timeouts.
- Chưa xác minh tất cả đường gọi trong codebase đều dùng builder.

Đó là lý do cần thêm mock directory và integration suite.

## 14. Mock directory với `ldap3.MOCK_SYNC`

`ldap3` cung cấp client strategy `MOCK_SYNC` để giả lập một số thao tác LDAP trong bộ nhớ, phù hợp unit/component tests **không kết nối directory bên ngoài**.

~~~python
from ldap3 import (
    Connection,
    MOCK_SYNC,
    SUBTREE,
    Server,
)

BASE_PEOPLE = "ou=people,dc=example,dc=test"
SERVICE_DN = "cn=svc-test,dc=example,dc=test"


def make_mock_directory():
    server = Server("mock.directory.test")
    conn = Connection(
        server,
        user=SERVICE_DN,
        password="fixture-only-password",
        client_strategy=MOCK_SYNC,
    )

    # Mock service identity để bind trong fixture.
    conn.strategy.add_entry(
        SERVICE_DN,
        {
            "objectClass": ["top", "organizationalRole"],
            "cn": "svc-test",
            "userPassword": "fixture-only-password",
        },
    )
    conn.strategy.add_entry(
        "uid=alice," + BASE_PEOPLE,
        {
            "objectClass": ["top", "inetOrgPerson"],
            "uid": "alice",
            "cn": "Alice Test",
            "sn": "Test",
        },
    )
    conn.strategy.add_entry(
        "uid=alice2," + BASE_PEOPLE,
        {
            "objectClass": ["top", "inetOrgPerson"],
            "uid": "alice2",
            "cn": "Alice Two",
            "sn": "Two",
        },
    )
    conn.strategy.add_entry(
        "uid=bob," + BASE_PEOPLE,
        {
            "objectClass": ["top", "inetOrgPerson"],
            "uid": "bob",
            "cn": "Bob Test",
            "sn": "Test",
        },
    )
    if not conn.bind():
        raise RuntimeError("Fixture mock bind failed")
    return conn


def search_exact_uid(conn, uid):
    search_filter = build_exact_user_filter(uid)
    conn.search(
        search_base=BASE_PEOPLE,
        search_filter=search_filter,
        search_scope=SUBTREE,
        attributes=["uid", "cn"],
        size_limit=2,
        time_limit=3,
    )
    return [entry.entry_dn for entry in conn.entries]
~~~

Ví dụ hướng đến **hành vi tra cứu filter đơn giản**. Mock strategy không bảo đảm mô phỏng đủ schema checking, ACL, referral, TLS, matching rules hay indexing của LDAP server production. Với provider khác OpenLDAP/Active Directory, semantics group, attribute và error codes có thể khác.

## 15. Test mock search: không mở rộng kết quả vì dấu sao

~~~python
import unittest


class LdapMockSearchTests(unittest.TestCase):
    def setUp(self):
        self.conn = make_mock_directory()

    def tearDown(self):
        self.conn.unbind()

    def test_exact_match(self):
        dns = search_exact_uid(self.conn, "alice")
        self.assertEqual(
            dns,
            ["uid=alice," + BASE_PEOPLE],
        )

    def test_wildcard_looking_value_is_not_prefix_search(self):
        dns = search_exact_uid(self.conn, "alice*")
        self.assertEqual(dns, [])

    def test_filter_structure_looking_text_is_not_applied(self):
        # Đây là chuỗi fixture, không phải một filter được thực thi.
        dns = search_exact_uid(
            self.conn,
            "alice*)(uid=*)",
        )
        self.assertEqual(dns, [])

    def test_missing_user(self):
        self.assertEqual(
            search_exact_uid(self.conn, "not-found"),
            [],
        )
~~~

Ở đây, `uid=alice*` là input literal **không được phép match `alice` và `alice2` như wildcard**. Test cố ý sử dụng chuỗi có syntax-looking characters để xác nhận filter builder giữ value tách khỏi grammar. Không cần gắn tài khoản thật hoặc credential production.

### Có thể khác nhau giữa mock và server

Một directory có matching rule case-insensitive hoặc Unicode normalization có thể trả kết quả khác nếu `uid` chứa chữ hoa/dấu. Đừng kỳ vọng string DN output có cùng capitalization trên mọi provider. Integration tests phải định nghĩa **expected set of identities** thay vì phụ thuộc vào thứ tự entries nếu server không bảo đảm sort.

## 16. Kiểm filter builder với spy LDAP client

Với một spy, có thể kiểm **tham số truyền xuống API**, không cần dựa vào mock parser:

~~~python
class SpyDirectory:
    def __init__(self):
        self.calls = []
        self.entries = []

    def search(self, **kwargs):
        self.calls.append(kwargs)
        self.entries = []
        return True


def test_search_uses_fixed_scope_and_encoded_value():
    directory = SpyDirectory()
    search_exact_uid(directory, "a*b")

    assert len(directory.calls) == 1
    call = directory.calls[0]
    assert call["search_base"] == BASE_PEOPLE
    assert call["search_scope"] == SUBTREE
    assert call["attributes"] == ["uid", "cn"]
    assert call["size_limit"] == 2
    assert call["time_limit"] == 3
    assert call["search_filter"] == (
        r"(&(objectClass=inetOrgPerson)(uid=a\2ab))"
    )
~~~

Điểm mạnh: test chứng minh **base, scope, attributes và resource limits do server sở hữu** và filter được dựng từ value đã escape. Điểm yếu: spy không chứng minh LDAP server sẽ thực thi filter theo mong đợi, cũng không kiểm ACL.

## 17. Java JNDI: dùng filter arguments thay vì nối chuỗi

JNDI cho phép một số overload của `DirContext.search` truyền **filter expression và arguments riêng**; provider thay các placeholder theo semantics của LDAP filter parameter substitution.

~~~java
import javax.naming.Context;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

final class LdapUsers {
    private static final String BASE_DN =
        "ou=people,dc=example,dc=test";

    static boolean existsByUid(
        DirContext ctx,
        String uid
    ) throws NamingException {
        if (uid == null || uid.isEmpty() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }

        String filter =
            "(&(objectClass=inetOrgPerson)(uid={0}))";

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setCountLimit(2);
        controls.setTimeLimit(3000);
        controls.setReturningAttributes(new String[]{"uid"});

        // Dùng JNDI filter argument substitution.
        // KHÔNG truyền uid bằng String.format hoặc concatenation.
        NamingEnumeration<SearchResult> results =
            ctx.search(BASE_DN, filter, new Object[]{uid}, controls);
        try {
            int count = 0;
            while (results.hasMore()) {
                results.next();
                count++;
                if (count > 1) {
                    throw new IllegalStateException(
                        "Duplicate uid matches"
                    );
                }
            }
            return count == 1;
        } finally {
            results.close();
        }
    }
}
~~~

Ưu điểm là **giữ cú pháp filter cố định**, truyền `uid` như assertion-value argument. **Không dùng `String.format("...(uid=%s)", uid)`**, vì format string không đồng nghĩa LDAP escaping. `setCountLimit` và `setTimeLimit` là một phần resource defense; provider/server có thể có behavior khác nhau, nên cần test thật.

### Một cảnh báo về phương thức này

- Đánh giá **provider/version JNDI** đang dùng có thực hiện đúng escaping khi thay `{0}`.
- Placeholders dùng cho **assertion values**, không dùng để thay raw attribute name hoặc entire LDAP filter source do user gửi.
- `existsByUid` chỉ xác nhận match count, **không chứng minh password** và không cấp authentication session.
- Nếu cần so khớp duy nhất, xử lý rõ `0`, `1`, **nhiều hơn `1`**; `countLimit=2` giúp phát hiện trùng nhưng các LDAP limits khác có thể ảnh hưởng kết quả.
- Không dùng `SearchResult.getName()` như trusted path mà không hiểu DN/provider semantics.

## 18. Kiểm Java JNDI theo tầng

Thay vì kiểm chuỗi filter qua một assertion thủ công, xác minh **JNDI API call** và **kết quả trên LDAP server test**.

### Tầng 1 — Unit

Viết test cho `uid` null, empty, quá dài, dấu `*`, dấu ngoặc, backslash, Unicode và values có quotes. Có thể dùng mock/spy `DirContext` để kiểm `search(base, filterExpression, args, controls)` nhận:

~~~text
base = ou=people,dc=example,dc=test
filterExpression = (&(objectClass=inetOrgPerson)(uid={0}))
args = [rawUserUid]
controls = SUBTREE / countLimit=2 / timeLimit=3000
~~~

**Lưu ý:** arguments còn là raw UID **ở ranh giới JNDI API** là đúng: provider chịu trách nhiệm encode khi tạo request. Không cần tự escape thêm `uid` trước khi truyền vào API có filter arguments, vì có thể tạo double escaping và sai kết quả.

### Tầng 2 — Integration

Chạy `LdapUsers.existsByUid` với test directory có `alice`, `alice2`, `bob`; assert:

| Input | Expected |
|---|---|
| `alice` | `true` |
| `not-found` | `false` |
| `alice*` | `false` nếu không có literal UID đó |
| `alice)(uid=*)` | `false` |
| Empty/null | Validation error trước directory call |
| UID có hơn một entry thực tế | Error/deny, không tự chọn entry đầu tiên |

Để kiểm **provider argument escaping**, phải xác nhận behavior trên provider thật: một JUnit unit mock chỉ có thể nói rằng ứng dụng **đã dùng overload đúng**, không chứng minh JNDI thực hiện substitution chính xác.

## 19. Test LDAP ở những API khác: không suy từ một helper

Một hệ thống có thể có nhiều đường:

~~~text
login(username)
findByEmail(email)
searchEmployees(prefix)
getGroupMembers(groupId)
lookupManager(employeeId)
resolveUserDn(uid)
adminDirectoryExport(filter)
~~~

Chỉ sửa `findByUid` chưa bảo đảm các đường khác. Với từng API cần xác định:

- Input nào là **assertion value**?
- Có đoạn nào cho input quyết định **attribute name, operator, entire filter, base DN hoặc scope**?
- Có dùng cùng filter builder/argument API đúng ngữ cảnh không?
- Có ràng buộc attribute list và số lượng kết quả không?
- Có kiểm quyền của principal sau search không?
- Test có đi qua **public/API interface thật** và so side effects không?

Một **search endpoint cho phép query phức tạp theo nghiệp vụ** cần thiết kế một **typed query DSL/AST có allowlist**, rồi compile sang LDAP filter do server sở hữu; không nhận raw filter string chỉ vì user có quyền sử dụng search UI.

## 20. Exact-match, prefix-search và wildcard policy phải khác nhau

Hai sản phẩm có thể có yêu cầu khác:

1. **Đăng nhập:** tìm chính xác một định danh, không cho wildcard.
2. **Danh bạ:** cho phép tìm `cn` có tiền tố, nhưng ký tự `*` do ứng dụng đưa vào, không phải do user quyết định.

### Test exact match

~~~python
def exact_uid_filter(uid):
    raw = require_uid_text(uid)
    return "(uid=" + escape_filter_chars(raw) + ")"

assert exact_uid_filter("ali*") == r"(uid=ali\2a)"
~~~

### Test prefix search được thiết kế có chủ đích

~~~python
def prefix_uid_filter(prefix):
    raw = require_uid_text(prefix)
    if len(raw) < 2:
        raise ValueError("Prefix too short")
    escaped = escape_filter_chars(raw)
    # Dấu * cuối do code sở hữu: đây là wildcard của filter.
    return f"(uid={escaped}*)"

assert prefix_uid_filter("ali") == "(uid=ali*)"
assert prefix_uid_filter("ali*") == r"(uid=ali\2a*)"
~~~

Khác biệt nằm ở **nguồn của dấu sao**. Trong `prefix_uid_filter("ali*")`, dấu sao người dùng nhập được escape thành `\2a` (dữ liệu literal); dấu `*` cuối cùng được server chủ động thêm theo hợp đồng tìm tiền tố.

**Test điều quan trọng:** từ `ali*` không được vô tình chuyển thành `(uid=ali**)` hoặc `(uid=*)`, từ đó mở rộng kết quả. Nếu policy username cấm dấu sao, có thể reject sớm; hàm vẫn phải bảo vệ filter construction.

## 21. Attribute names và operators phải thuộc allowlist

Một yêu cầu tìm kiếm nâng cao có thể cho phép người dùng chọn `uid`, `cn` hoặc `mail`. Sai lầm là nối raw attribute name:

~~~python
def unsafe_filter(field, value):
    return f"({field}={value})"  # Cả field và value đều không đáng tin.
~~~

Thiết kế lại:

~~~python
ALLOWED_ATTRIBUTES = {
    "username": "uid",
    "displayName": "cn",
    "email": "mail",
}


def exact_field_filter(field_key, raw_value):
    if field_key not in ALLOWED_ATTRIBUTES:
        raise ValueError("Unsupported search field")
    if not isinstance(raw_value, str):
        raise TypeError("Expected text")
    if len(raw_value) > 128:
        raise ValueError("Search value too long")
    attribute = ALLOWED_ATTRIBUTES[field_key]
    return f"({attribute}={escape_filter_chars(raw_value)})"
~~~

Ở đây `field_key` được ánh xạ sang **server-owned attribute identifiers**, còn `raw_value` là assertion value cần filter escaping. Không dùng LDAP filter escaping để bảo vệ tên attribute: một name là **cú pháp**, cần allowlist hoặc query builder biết chính xác grammar.

### Kiểm thêm

- Không cho field `userPassword`, `unicodePwd`, `mailAlternateAddress` hoặc thuộc tính nhạy cảm khác nếu nghiệp vụ không cho phép.
- Không cho user chọn matching-rule OID hoặc extensible match syntax nếu chưa có policy.
- Không cho client gửi toàn bộ `(&(..)(..))` rồi coi là “advanced search” an toàn.
- Không cho `NOT` hoặc `OR` logic tùy ý vượt business rule.

## 22. DN/RDN testing theo RFC 4514

LDAP DN có escaping khác filter. Nếu ứng dụng cho phép một tên để tạo RDN, nên dùng builder của thư viện:

~~~python
from ldap3.utils.dn import escape_rdn


def build_profile_dn(raw_uid):
    uid = require_uid_text(raw_uid)
    return (
        "uid=" + escape_rdn(uid) +
        ",ou=people,dc=example,dc=test"
    )
~~~

Trong `ldap3`, `escape_rdn` dành cho **RDN value**, không phải filter assertion value. Những trường hợp DN cần test:

| Input RDN value | Nguy cơ nếu nối raw | Kỳ vọng |
|---|---|---|
| `Alice,Admin` | Comma bị hiểu là DN separator | Value không tạo thêm RDN |
| `A+B` | Plus có ý nghĩa multi-valued RDN | Value không thêm attribute |
| `#team` | Leading `#` có semantics riêng | Value không đổi kiểu cấu trúc |
| ` Alice` | Leading space | Value được thể hiện đúng |
| `Alice ` | Trailing space | Value được thể hiện đúng |
| `A\\B` | Backslash escape | Value round-trip đúng |
| `A=B` | Equals có ý nghĩa trong DN | Value không tạo thuộc tính khác |

**Không thiết kế API cho user gửi DN thô** nếu chỉ cần tìm user. Tốt hơn là nhận opaque `uid` và search trong base DN do server cấu hình. DN builder có thể vẫn cần khi tạo/update entry; khi đó phải test DN normalization/parser thật.

### DN round-trip test

Một test tốt so sánh **cấu trúc DN sau parse** thay vì so raw string serialization một cách mù quáng, vì LDAP servers và libraries có thể chuẩn hóa dấu, chữ hoa/thường và escaping tương đương khác nhau. Nếu dùng string round-trip, xác định trước rules của parser/version và vẫn kiểm không thể chèn RDN mới từ input.

## 23. Search base DN và scope: một filter an toàn vẫn có thể rò dữ liệu

Một filter được escape đúng như:

~~~ldap
(uid=alice)
~~~

vẫn có thể trả về entry ngoài tenant nếu **base DN hoặc search scope quá rộng** và service account có quyền đọc toàn bộ forest.

Ví dụ phân vùng logic:

~~~text
ou=tenant-a,ou=people,dc=example,dc=test
ou=tenant-b,ou=people,dc=example,dc=test
~~~

Nếu caller tenant A chỉ được thấy tenant A, base DN phải được chọn **từ tenant được xác thực và server-side mapping**, không lấy raw `tenantDn` từ body.

~~~python
TENANT_SEARCH_BASES = {
    "tenant-a": "ou=tenant-a,ou=people,dc=example,dc=test",
    "tenant-b": "ou=tenant-b,ou=people,dc=example,dc=test",
}


def search_base_for_principal(principal):
    tenant_id = principal.tenant_id  # Authenticated context.
    try:
        return TENANT_SEARCH_BASES[tenant_id]
    except KeyError:
        raise PermissionError("Tenant not authorized for LDAP search")
~~~

### Các assertions cần có

1. Request có `tenantDn` tùy ý bị bỏ qua/từ chối theo schema.
2. Tenant A luôn gọi `search_base` tương ứng tenant A.
3. Tenant A không thấy entry tenant B dù có cùng `uid`.
4. Không tự fallback sang `dc=example,dc=test` khi tenant mapping lỗi.
5. Service bind account không có quyền vượt phạm vi cần thiết nếu directory hỗ trợ ACL tương ứng.

**Đây là authorization test**, không phải test escaping thuần túy. Nhưng nó cần thiết để kết luận đường tra cứu LDAP an toàn theo mục tiêu sản phẩm.

## 24. Search scope `BASE`, `ONELEVEL`, `SUBTREE` phải phù hợp nghiệp vụ

| Scope | Tập tìm kiếm | Tình huống test |
|---|---|---|
| `BASE` | Entry ở đúng base | Tra thuộc tính của một DN đã được xác minh |
| `ONELEVEL` | Các entry con trực tiếp | Danh sách user trực tiếp trong một OU |
| `SUBTREE` | Base và toàn bộ descendants | Tra cứu khi cấu trúc nested OU được cho phép |

Test cần chứng minh scope **không mở rộng âm thầm** vì lỗi fallback. Ví dụ helper:

~~~python
def search_direct_children(conn, base_dn, search_filter):
    from ldap3 import LEVEL
    return conn.search(
        search_base=base_dn,
        search_filter=search_filter,
        search_scope=LEVEL,
        attributes=["uid"],
        size_limit=50,
        time_limit=3,
    )
~~~

`LEVEL` tương ứng **one-level search** trong ldap3. Hãy kiểm actual library API đang dùng, không tự đồng nhất `SUBTREE` với “một tầng”. Trên directory test, seed một entry ở OU con và assert nó **không xuất hiện khi scope=ONELEVEL**.

## 25. Authentication: search match không phải bằng chứng biết mật khẩu

Một lỗi logic nguy hiểm:

~~~python
def unsafe_login(username, password, conn):
    # SAI: chỉ dựa vào kết quả search để "đăng nhập".
    return len(search_exact_uid(conn, username)) > 0
~~~

Dù filter có escape hoàn hảo, một người chỉ biết username có thể được xem là đã xác thực nếu ứng dụng không **kiểm chứng secret/credential qua bind hoặc cơ chế auth đã được duyệt**.

### Quy trình đăng nhập thường gặp (khái niệm)

~~~text
User cung cấp username + password
 -> Server kiểm kiểu/length, rate limits
 -> Service-account lookup bằng filter được bảo vệ
 -> Bảo đảm 1 unique enabled user trong allowed base
 -> Xác minh mật khẩu bằng secure LDAP bind
 -> Kiểm group/role/tenant/MFA theo policy
 -> Cấp session/token ở ứng dụng
~~~

**Không bind bằng một DN tự ghép raw** như `"uid=" + username + ",..." ` nếu không dùng DN builder, nhưng tốt hơn là dùng DN từ directory entry đã tìm và xác minh. Không log password/bind credentials hoặc cho chúng đi qua test output.

### Cần test

- Username đúng + password sai → reject.
- Username đúng + password đúng nhưng disabled/locked → reject theo policy.
- Username không tồn tại → reject.
- Search trả nhiều hơn một user → fail closed.
- Username có LDAP-special chars → không thay filter.
- Password rỗng → reject **trước bind**, không để một LDAP server/provider diễn giải thành anonymous bind.
- Không có sự khác biệt lỗi chi tiết đủ để username enumeration theo product policy.
- Sau thành công, session chứa **server-established identity**, không lấy role/tenant từ request body.

## 26. Password và bind semantics: bài kiểm thử phải theo provider

Các LDAP servers có thể khác nhau về:

- Anonymous/simple bind và cách xử lý empty password.
- Account lockout/disabled state/password expiration.
- Distinguished Name vs alternate UPN login.
- Referral behavior khi bind hoặc lookup.
- TLS, SASL và authentication mechanisms.
- Response codes và diagnostic messages.

Đừng viết một test “mật khẩu rỗng phải trả LDAP code X” cho mọi provider; hãy kiểm **ứng dụng từ chối ở tầng API trước khi gọi LDAP** nếu policy không chấp nhận empty passwords.

Ví dụ validation:

~~~python
def require_password_for_login(value):
    if not isinstance(value, str):
        raise TypeError("Password must be text")
    if not value:
        raise ValueError("Password is required")
    if len(value) > 1024:
        raise ValueError("Password exceeds request limit")
    return value
~~~

**Không strip password hoặc normalize tùy tiện.** Khoảng trắng có thể là ký tự hợp lệ của secret, và sửa nó làm thay đổi credential. Giới hạn độ dài ở đây chỉ là **giá trị minh họa** cần cân bằng với password policy của hệ thống.

## 27. Directory ACL và least-privilege bind identity

Một test filter đúng vẫn không thay việc kiểm **directory server access control**. Nên có ít nhất hai tài khoản trong directory thử nghiệm:

- **Limited service account:** chỉ đọc `uid`, `cn` hoặc attributes được cấp, trong allowed OU.
- **Test admin/bootstrap account:** chỉ dùng lúc seed fixture và quản trị environment cô lập, không để ứng dụng thường dùng.

Các tests:

1. Anonymous bind không đọc được những entry/attributes không được công khai.
2. Service account không đọc được `userPassword` và secret attributes (tùy server/schema).
3. Service account không sửa/xóa entry nếu ứng dụng chỉ cần read.
4. Service account không đọc entries ngoài OU/tenant cho phép.
5. Nếu directory trả insufficient access, app không retry bằng admin credential.
6. Không đưa directory admin bind DN/secret vào application request hoặc SIEM event.

Với Microsoft Active Directory hoặc hệ thống có ACL phức tạp, quy tắc cụ thể sẽ khác OpenLDAP; **test trực tiếp server/provider được sử dụng**, không suy từ mock `ldap3.MOCK_SYNC`.

## 28. Group membership và authorization sau LDAP search

Một ứng dụng có thể tìm user bằng `uid`, rồi kiểm nhóm `admins`/roles. Nếu group filter dùng raw user input, lỗi injection ở **bước thứ hai** có thể nguy hiểm hơn tra cứu hồ sơ.

~~~text
lookup user DN
 -> verify unique identity
 -> query group membership
 -> map approved directory groups to application roles
 -> enforce operation permission
~~~

### Test case quan trọng

| Tình huống | Kỳ vọng |
|---|---|
| User đúng thuộc nhóm được cấp | Nhận role đúng theo mapping |
| User không thuộc nhóm | Không được role nhờ lookup lỗi |
| Tên nhóm do client gửi ngoài allowlist | Reject/ignore, server-owned role mapping |
| Username/filter-special input | Không làm group query mở rộng |
| Two entries có cùng display name | Không gộp hai identities |
| Nested group membership | Test theo semantics server và policy sản phẩm |
| Group removed giữa hai requests | Authorization được đánh giá/cached đúng freshness policy |
| Directory lookup thất bại | Không fallback cấp admin role |

`memberOf`, `member`, `uniqueMember` và recursive group rules có semantics khác giữa providers; không định nghĩa universal matching rule cho tất cả directories. **Role mapping cần bảo vệ ở application layer** ngay cả khi LDAP trả nhóm đúng.

## 29. Attribute projection: chỉ lấy những trường cần cho chức năng

LDAP `search` thường cho chọn `attributes`. Một lỗi phổ biến là lấy toàn bộ attributes rồi lọc ở UI, tăng rủi ro tiết lộ:

~~~python
# Không nên mặc định mọi attributes là public.
conn.search(
    search_base=BASE_PEOPLE,
    search_filter=build_exact_user_filter("alice"),
    attributes=["*"],
)
~~~

Thay vì đó, chọn **allowlist cố định**:

~~~python
PUBLIC_USER_FIELDS = ["uid", "cn", "mail"]

conn.search(
    search_base=BASE_PEOPLE,
    search_filter=build_exact_user_filter("alice"),
    search_scope=SUBTREE,
    attributes=PUBLIC_USER_FIELDS,
    size_limit=2,
    time_limit=3,
)
~~~

**Bảo vệ song song:** service account phải có ACL phù hợp, và API chỉ trả subset đã được authorization. `attributes=["*"]` có nghĩa user attributes theo server semantics, không chắc bao gồm mọi operational attributes; nhưng vẫn quá rộng cho endpoint chỉ cần `uid`.

### Test bắt buộc

1. Spy xác minh attribute list không đến từ request body.
2. Response JSON không có các thuộc tính ngoài public schema.
3. Admin endpoint có field-level authorization riêng.
4. Directory schema update thêm thuộc tính mới **không tự lộ** qua API.
5. Logs/metrics không dump toàn entry objects khi lỗi.

## 30. Search size/time limits và chi phí của LDAP query

Ngay cả khi filter không bị injection, một query hợp lệ nhưng quá rộng có thể dùng nhiều CPU/index hoặc trả lượng dữ liệu lớn. Test **chi phí của thao tác** bên cạnh an toàn cú pháp.

Gợi ý:

~~~python
def bounded_people_search(conn, safe_filter):
    return conn.search(
        search_base=BASE_PEOPLE,
        search_filter=safe_filter,
        search_scope=SUBTREE,
        attributes=["uid", "cn"],
        size_limit=100,
        time_limit=3,
    )
~~~

Giới hạn thực tế gồm:

- Max search results/entries ở server và client.
- LDAP time limit và HTTP request deadline.
- Server-side query/index cost và concurrency quota.
- Rate limits theo principal/tenant.
- Page size và tổng số pages được phép.
- Retry budgets; không vô hạn thử lại khi referral/network error.

**Test distinction:** limit 100 entries không có nghĩa directory không cần quét hoặc xử lý nhiều hơn 100 candidates. Tối ưu base/scope/index/filter selectivity và theo dõi server CPU/query metrics. `size_limit` và `time_limit` có thể bị server áp thêm limits hoặc được provider diễn giải khác; đo trên provider thực tế.

## 31. Referrals: thử nghiệm không làm rò thông tin xác thực

LDAP server có thể trả **referral** đến một URL/server LDAP khác. Nếu client tự động follow referral, nó có thể kết nối sang nơi ngoài kiểm soát của ứng dụng, hoặc chuyển credential trong những điều kiện không được phép.

### Mục tiêu kiểm

1. Application có **referral policy rõ**: không follow tự động nếu nghiệp vụ không cần; nếu cần, dùng allowlist và xác định credentials dùng ở hop mới.
2. Khi gặp referral ngoài policy, kết quả là **reject/controlled error**, không fallback trả dữ liệu ngoài scope.
3. Credentials không bị gửi tới host ngoài danh sách đã duyệt.
4. Referral loops hoặc chains dài bị giới hạn hops/time.
5. Kết quả referral không làm thay đổi tenant/resource authorization.

### Python `ldap3` cấu hình minh họa

~~~python
from ldap3 import Connection, Server

# Server được chọn từ cấu hình đáng tin cậy, không nhận từ request.
server = Server("ldap-test.example.test", connect_timeout=3)

connection = Connection(
    server,
    user="cn=svc-test,dc=example,dc=test",
    password="fixture-only-password",
    auto_referrals=False,
    receive_timeout=3,
)
~~~

**Mã chỉ minh họa lựa chọn `auto_referrals=False`; không dùng kết nối plaintext/simple bind ngoài môi trường mock/cô lập.** Với integration/production, dùng TLS và certificate validation như mục kế tiếp. Không coi tắt referrals là đủ để chống mọi server-side URL access.

### Java JNDI

~~~java
env.put(Context.REFERRAL, "throw");
~~~

`throw` giúp caller quyết định xử lý referral thay vì tự động follow. Nếu code sau đó bắt referral exception và retry với URL từ response không kiểm, lỗ hổng vẫn tồn tại; test phải đi theo **đường retry thực tế**.

## 32. TLS/LDAPS, certificate validation và bind credentials

Một filter có escaping đúng nhưng gửi username/password bằng simple bind trên mạng không được bảo vệ vẫn không đạt yêu cầu.

### Test configuration cho LDAP test server

~~~python
import ssl
from ldap3 import Connection, Server, Tls

# Host, CA và credential phải do test environment cung cấp,
# không lấy từ request của người dùng.
tls = Tls(
    validate=ssl.CERT_REQUIRED,
    ca_certs_file="/secure/test-ca.pem",
)
server = Server(
    "ldap-test.example.test",
    port=636,
    use_ssl=True,
    tls=tls,
    connect_timeout=3,
)
conn = Connection(
    server,
    user="cn=svc-test,dc=example,dc=test",
    password="test-secret-from-secret-manager",
    auto_referrals=False,
    receive_timeout=3,
)
~~~

`/secure/test-ca.pem` và các chuỗi credential chỉ là **placeholder tài liệu**, không phải đường dẫn/secret hiện có. Một triển khai thật lấy credential từ secret manager và trust store của môi trường, đồng thời **kiểm hostname** theo cấu hình/provider; không tự tắt xác minh certificate để làm test dễ pass.

### Negative tests cần có

| Trường hợp | Kỳ vọng |
|---|---|
| Certificate không được CA tin | Connection/bind fail |
| Hostname không khớp certificate | Fail theo TLS policy |
| Certificate hết hạn | Fail |
| Test cố gửi simple bind plaintext ngoài môi trường cho phép | Config validation từ chối |
| Bind password sai | Không đăng nhập |
| Referral tới endpoint không trusted | Không gửi credentials |
| Network timeout | Fail closed và không tạo session |

**Chú ý:** `ssl.CERT_REQUIRED` và CA file là các thành phần của TLS validation; hành vi hostname validation phải được xác minh theo đúng phiên bản `ldap3`/Python/server TLS configuration đang dùng, không mặc định một dòng cấu hình đã chứng minh mọi điều kiện.

## 33. Integration tests với directory cô lập

Một integration suite thực sự cần môi trường **LDAP server thử nghiệm** do đội kiểm soát, ví dụ một sandbox có OpenLDAP hoặc directory test của nhà cung cấp đang sử dụng. Không dùng production directory để thử payload, wildcard expansion hay load.

### Các bước setup (không phụ thuộc vendor)

1. Tạo directory fixture riêng với suffix/OU được cấp phép.
2. Tạo limited service account và users `alice`, `alice2`, `bob`, disabled user, cross-tenant user.
3. Cấu hình TLS/CA và ACL theo policy cần kiểm.
4. Cấu hình search size/time limits, test indexes và DNS/referral controls.
5. Seed dữ liệu có thể tái tạo, reset trước mỗi suite hoặc test run.
6. Khởi tạo client **chỉ từ trusted test settings**; fail nếu target host không thuộc test allowlist.
7. Chạy các trường hợp input; assert **returned DN sets**, LDAP error category và absence of unauthorized effects.
8. Teardown và xóa credentials/fixtures theo policy môi trường.

### Không phụ thuộc vào raw DN string trong assertions quá mức

LDAP servers có thể trả DN với capitalization hoặc representation khác nhưng tương đương theo quy tắc của chúng. Khi so định danh, dùng cơ chế **DN parser/equality phù hợp server** hoặc so thuộc tính identity mà test đã định nghĩa, không lấy việc string có đúng lowercase làm tiêu chí bảo mật duy nhất.

## 34. Python integration test scaffold có guard môi trường

Đây là ví dụ cấu trúc kiểm thử **chỉ chạy khi test environment được cấu hình rõ**; không tự kết nối bất kỳ LDAP server nào khi import module:

~~~python
import os
import ssl
import unittest

from ldap3 import Connection, Server, Tls, SUBTREE


class LdapIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.getenv("LDAP_TEST_ENABLED") != "yes":
            raise unittest.SkipTest("Explicit LDAP test opt-in required")

        host = os.environ["LDAP_TEST_HOST"]
        if host not in {"ldap-test.example.test", "127.0.0.1"}:
            raise unittest.SkipTest("Host not in test allowlist")

        # Tùy test setup, 127.0.0.1 phải có certificate hợp lệ
        # tương thích hostname/IP; không tự tắt TLS verification.
        tls = Tls(
            validate=ssl.CERT_REQUIRED,
            ca_certs_file=os.environ["LDAP_TEST_CA_FILE"],
        )
        server = Server(
            host,
            port=636,
            use_ssl=True,
            tls=tls,
            connect_timeout=3,
        )
        cls.conn = Connection(
            server,
            user=os.environ["LDAP_TEST_BIND_DN"],
            password=os.environ["LDAP_TEST_BIND_PASSWORD"],
            auto_referrals=False,
            receive_timeout=3,
        )
        if not cls.conn.bind():
            raise AssertionError("LDAP fixture bind failed")

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "conn"):
            cls.conn.unbind()

    def query_uid(self, uid):
        self.conn.search(
            search_base="ou=people,dc=example,dc=test",
            search_filter=build_exact_user_filter(uid),
            search_scope=SUBTREE,
            attributes=["uid"],
            size_limit=2,
            time_limit=3,
        )
        return {
            str(entry.uid.value)
            for entry in self.conn.entries
        }

    def test_exact_search(self):
        self.assertEqual(self.query_uid("alice"), {"alice"})

    def test_metacharacters_do_not_expand_results(self):
        self.assertEqual(self.query_uid("alice*"), set())
        self.assertEqual(
            self.query_uid("alice*)(uid=*)"),
            set(),
        )
~~~

### Các giả định và lưu ý chạy

- Directory test fixture phải có schema, OU và users đúng như test kỳ vọng.
- Host allowlist **chỉ là ví dụ**, phải cấu hình cho môi trường sở hữu; **không chuyển `LDAP_TEST_ENABLED=yes` vào production CI** khi chưa kiểm host/credential isolation.
- Test trên địa chỉ IP `127.0.0.1` cần certificate có IP SAN phù hợp hoặc một test hostname được resolve đúng; không tắt certificate check để “pass”.
- Việc giữ một connection qua các tests có thể tạo state hoặc ordering problems; nếu tests mutate directory, cần tạo fixture/connection riêng hoặc reset rõ.
- Nếu `conn.search` trả code lỗi (sizeLimitExceeded, timeLimitExceeded, noSuchObject...), test cần assert **result code** và xử lý fail closed; không âm thầm coi mọi lỗi là `set()`.
- Không đưa `LDAP_TEST_BIND_PASSWORD` vào log, test failure message hay CI artifact.

Đây là **integration scaffold**, không phải cam kết rằng mọi provider hỗ trợ cùng naming/ACL/matching behavior. Một triển khai production-grade sẽ có connection lifecycle/test isolation, cleanup và explicit result-code classification.

## 35. LDAP result-code assertions: rỗng, lỗi và partial result khác nhau

Một API tra cứu:

~~~python
conn.search(
    search_base=base,
    search_filter=filter_text,
    search_scope=SUBTREE,
    attributes=["uid"],
    size_limit=2,
    time_limit=3,
)
~~~

không nên chỉ lấy `conn.entries` rồi coi **không có entries** là **user không tồn tại**:

| Kết quả | Ý nghĩa có thể có | Phản ứng |
|---|---|---|
| Search success + 0 entries | Không có match trong scope | Not found (theo policy) |
| Search success + 1 entry | Có một candidate | Tiếp tục kiểm identity/authz |
| Search success + ≥2 entries | Không unique | Deny/fail closed trong login |
| `noSuchObject` | Base DN không tồn tại hoặc phạm vi khác | Kiểm cấu hình; không tự mở rộng base |
| `invalidDNSyntax` | DN không hợp lệ | Không retry với raw DN khác |
| `invalidCredentials` | Bind thất bại | Authn deny; không lộ chi tiết |
| `insufficientAccessRights` | ACL từ chối | Authorization deny |
| `sizeLimitExceeded` | Search bị giới hạn | Không coi partial result là đầy đủ |
| `timeLimitExceeded` | Query quá chậm | Fail closed, rate/timeout policy |
| Referral | Chỉ dẫn tới directory khác | Theo referral policy |
| Network/TLS timeout | Không thể xác minh danh tính | Không cấp session |

Tên và mã lỗi ở đây **mang tính mô tả** theo LDAP result codes; SDK có thể map sang exceptions/codes khác nhau. Một client library có thể trả partial entries cùng result code không success; **tuyệt đối không dùng partial entries để cấp quyền** nếu chưa biết query đã hoàn thành đúng.

### Test fail-closed cho partial results

Khi mock server/spy trả partial data cùng `sizeLimitExceeded`, ứng dụng phải phát hiện **search unsuccessful** và không dùng phần tử đầu tiên để quyết định role. Ngược lại, với list/search UI có pagination chủ đích, ứng dụng có thể xử lý partial results nếu hợp đồng, authorization và continuation controls rõ; không áp dụng logic đó cho authentication.

## 36. Unicode, case folding và matching rules

LDAP không chỉ là ASCII. Usernames/email/names có thể mang dấu tiếng Việt, ký tự kết hợp Unicode, case variations hoặc các code points khác nhau mà người dùng thấy gần giống nhau.

Gợi ý fixture:

~~~text
alice
ALICE
Nguyễn
Nguye\u0302n
name+tag@example.test
user(test)
user\name
~~~

Trong hàng `Nguye\\u0302n`, ký hiệu chỉ minh họa một dạng combining sequence, không cam kết tương đương với mọi cách viết họ tên. Các matching rules **tùy attribute schema và LDAP server**, có thể case-insensitive hoặc không.

### Test các thuộc tính độc lập

1. **Filter escaping:** dấu ngoặc, `*`, backslash không thành syntax.
2. **Encoding:** string được chuyển thành UTF-8 đúng, không hỏng ký tự.
3. **Normalization:** chỉ dùng normalization nếu data contract định nghĩa; không tự normalize password.
4. **Matching:** kiểm case/collation trên LDAP server thật; không suy từ Python `lower()`.
5. **Uniqueness:** nếu hai identifiers khác string nhưng match cùng một LDAP entry theo rule, login flow vẫn phải xử lý đúng identity duy nhất.
6. **Logging:** không ghi raw PII khi test Unicode, chọn synthetic test values.

Không tự diễn giải *confusable text* như injection. Unicode spoofing là một vấn đề nhận dạng/UX độc lập; filter escaping không giải quyết toàn bộ.

## 37. Ký tự NUL và text length: test ở đúng lớp

LDAP filter string cần escape NUL nếu nó là assertion data; nhưng nhiều nghiệp vụ **cấm NUL trong username từ đầu**:

~~~python
def test_uid_rejects_nul_before_ldap_search():
    directory = SpyDirectory()
    try:
        search_exact_uid(directory, "ali\x00ce")
    except ValueError:
        pass
    else:
        raise AssertionError("NUL must be rejected")

    assert directory.calls == []
~~~

Test này kiểm việc từ chối trước khi gọi LDAP. Một suite riêng của thư viện escaping có thể kiểm `escape_filter_chars("\x00")` sinh `\00` theo RFC 4515 (đọc kỹ cách tạo string trong ngôn ngữ test).

Với length, không chỉ kiểm `len(uid)`:

- Giới hạn HTTP body bytes, URL length nếu uid đến từ query.
- Giới hạn số ký tự/bytes UTF-8 theo schema LDAP/server.
- Giới hạn filter source cuối để tránh input expansion gây tài nguyên lớn.
- Giới hạn số lượng tìm kiếm/concurrency và timeout ở service.

**Hãy chọn một nguồn chân lý cho các limits** theo product contract; test min-1, min, max, max+1 và Unicode biên. Một UID dài có thể bị từ chối hợp lệ, nhưng việc test nó không chứng minh có LDAP injection.

## 38. Property-based testing: filter không đổi cấu trúc khi value thay đổi

Thay vì chỉ thử vài chuỗi thủ công, có thể dùng `hypothesis` trong môi trường test Python. Property cần diễn đạt **điều luôn đúng** với mọi UID hợp lệ.

~~~python
# pip/test dependencies: ldap3, hypothesis
from hypothesis import given, strategies as st
from ldap3.utils.conv import escape_filter_chars


@given(
    st.text(
        alphabet=st.characters(
            whitelist_categories=("L", "N", "P", "S", "Zs")
        ),
        min_size=1,
        max_size=64,
    )
)
def test_filter_property_preserves_structure(uid):
    escaped = escape_filter_chars(uid)
    filter_text = build_exact_user_filter(uid)

    assert filter_text == (
        "(&(objectClass=inetOrgPerson)(uid=" +
        escaped +
        "))"
    )

    # Filter không sinh thêm dấu ngoặc cú pháp từ value.
    assert filter_text.count("(") == 3
    assert filter_text.count(")") == 3

    # Exact-match filter không có wildcard raw.
    assert "*" not in filter_text
~~~

**Giới hạn:** các assertions trên là **structural invariants** cho bộ lọc cụ thể. Chúng chưa phải một proof độc lập rằng LDAP server interpret mọi Unicode/matching rule đúng. `Hypothesis` có thể sinh các ký tự chưa phù hợp với username policy của một sản phẩm; khi đó tách test cho **escaping** khỏi test cho **business validation** và giới hạn alphabet theo contract.

### Metamorphic test qua server

Một property mạnh hơn trên directory thử nghiệm:

~~~text
Given: a directory fixture with exact UID names
When: user sends value X containing filter-special chars
Then: search_exact_uid(X) returns only entries with UID
      equal to X under the server's defined matching rule
And: never returns all users merely because X contains '*'
~~~

Không tự kỳ vọng những UID Unicode trông khác nhau phải so khớp theo cách cụ thể nếu chưa biết server matching rule. Cần chọn corpus có expected identities rõ ràng.

## 39. Mutation testing: một lỗi bỏ escaping có làm test fail?

Một cách đo giá trị của bộ test là **mutation**:

1. Thay tạm `escape_filter_chars(uid)` bằng `uid` trong một nhánh test-only.
2. Chạy unit/property/integration tests trên directory fixture.
3. Kiểm xem ít nhất một test thất bại vì filter syntax hoặc kết quả bị mở rộng.
4. Khôi phục code an toàn và kiểm toàn bộ suite pass.

Không thực hiện mutation trên môi trường production, không commit đoạn code nguy hiểm vào nhánh đang deploy.

### Những mutation nên bị test phát hiện

| Mutation | Test cần fail |
|---|---|
| Bỏ escaping dấu sao | Exact-match wildcard test |
| Bỏ escaping dấu ngoặc | Filter-structure property hoặc parser test |
| Bỏ escaping backslash | Backslash fixture/parser test |
| Cho user chọn raw attribute name | Attribute allowlist negative test |
| Cho user gửi base DN | Cross-tenant/base spy test |
| Bỏ search count limit | Resource-boundary test |
| Bỏ kiểm duplicate match | Authentication fail-closed test |
| Bỏ server-side role mapping | Authorization test |
| Theo referral từ host bất kỳ | Referral policy test |
| Trả full LDAP error | API privacy/error test |

Mutation testing giúp phát hiện những tests **chỉ pass happy path** và không thực sự khóa lại trust boundary.

## 40. Filter composition: nhiều điều kiện phải có cấu trúc cố định

Một search endpoint có thể cần:

~~~ldap
(&(objectClass=inetOrgPerson)(uid=alice)(accountStatus=active))
~~~

Nếu trạng thái và tenant do server quyết định, không cho user ghi raw `(accountStatus=...)` hoặc tự thêm `(|...)`:

~~~python
ALLOWED_ACCOUNT_STATUS = {"active", "pending"}


def build_people_filter(raw_uid, status):
    uid = require_uid_text(raw_uid)
    if status not in ALLOWED_ACCOUNT_STATUS:
        raise ValueError("Invalid status")

    uid_value = escape_filter_chars(uid)
    status_value = escape_filter_chars(status)

    return (
        "(&(objectClass=inetOrgPerson)"
        f"(uid={uid_value})"
        f"(accountStatus={status_value}))"
    )
~~~

### Test cho filter composite

~~~python
def test_composite_filter_does_not_allow_raw_or_branch():
    result = build_people_filter("alice*)(uid=*)", "active")
    assert result == (
        r"(&(objectClass=inetOrgPerson)"
        r"(uid=alice\2a\29\28uid=\2a\29)"
        r"(accountStatus=active))"
    )


def test_unknown_status_rejected():
    try:
        build_people_filter("alice", "not-a-status")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected validation failure")
~~~

**Lưu ý về ví dụ:** `accountStatus` là **thuộc tính minh họa của directory test**, không phải thuộc tính có sẵn trong mọi LDAP schemas. Với môi trường thật, phải xác định server schema, matching rules và cách ánh xạ trạng thái từ application.

### Complex filters do client yêu cầu

Nếu UI cần tìm theo `AND/OR`, hãy nhận một **typed request**:

~~~json
{
  "match": "all",
  "conditions": [
    {"field": "username", "op": "equals", "value": "alice"},
    {"field": "email", "op": "equals", "value": "a@example.test"}
  ]
}
~~~

Server chỉ hỗ trợ **allowlisted operators/fields**, depth và total conditions có giới hạn. Compiler tạo filter structure từ code, còn mỗi value được escape/bind. Không cho client gửi một chuỗi filter thô `(&(uid=...)(...))` rồi tự khẳng định nó an toàn.

## 41. HTTP API end-to-end: cả validation, LDAP call và response

Ví dụ contract cho endpoint tìm nhân viên:

~~~http
GET /api/directory/users?uid=alice
Authorization: Bearer TEST_TOKEN
~~~

Kết quả giả định:

~~~json
{
  "users": [
    {"uid": "alice", "displayName": "Alice Test"}
  ]
}
~~~

### Tests trên API thật

1. **Authenticated + authorized** user gọi `uid=alice`: trả đúng user với fields allowlisted.
2. `uid=not-found`: không có entries; không tiết lộ schema directory.
3. `uid=alice*`: không trả `alice` và `alice2` bằng wildcard.
4. `uid=alice)(uid=*)`: không đổi filter logic; không thêm kết quả.
5. `uid` sai kiểu/empty/too long: từ chối **trước LDAP client call**.
6. Unknown/extra query params có thể bị reject theo schema endpoint.
7. Unauthorized tenant/user: **deny trước directory data release**.
8. LDAP timeout/referral/access denied: API trả lỗi trung tính, không chọn entry đầu tiên hoặc fallback admin.
9. Request ID/tracing không mang raw payload/credentials.
10. Không có bất kỳ process spawn, network fetch hoặc DB write ngoài ý định.

### Test spy cho HTTP handler (pseudocode)

~~~text
Given: fake LDAP client records search(base, scope, filter, attrs)
When: GET /api/directory/users?uid=alice*
Then:
  HTTP response follows product contract
  LDAP search uses fixed base and scope
  filter contains uid=alice\2a as data assertion
  returned user set is NOT expanded to alice + alice2
  response contains only uid/displayName
~~~

Đừng chỉ assert HTTP status: một handler có thể trả `400` nhưng trước đó đã thực hiện **broad LDAP search hoặc trả dữ liệu trong logs**. Kết hợp spy và integration server result.

## 42. Kiểm lỗi, username enumeration và error handling

Tại login endpoint, các trường hợp `uid` không tồn tại, password sai, account disabled và directory failure có thể khác error code nội bộ. Nếu API phản chiếu quá chi tiết, attacker có thể suy ra user tồn tại hoặc directory topology.

### API error policy mẫu

| Internal event | Client response gợi ý | Server telemetry |
|---|---|---|
| Không tìm thấy user | Generic authentication failure | Category `user_not_found` với access restriction |
| Mật khẩu sai | Generic authentication failure | Category `bind_denied` |
| Disabled user | Theo policy bảo mật/UX | Category `account_disabled`, giới hạn quyền |
| Filter input sai hợp đồng | 400 cho API search; login có thể generic | Category `input_validation` |
| Search time limit/LDAP unavailable | Controlled service error | Category `directory_unavailable` |
| Authorization tenant fail | 403/404 theo policy | Category `authorization_denied` |

**Đây không phải hướng dẫn bắt buộc cùng một status code cho mọi API.** Quan trọng là không làm lộ DN, query, bind name, internal hostname, stack trace hoặc phân biệt account existence ngoài ý định. Xử lý timing/rate limiting cũng cần thiết: một thông báo generic chưa chắc ngăn mọi cách enumeration qua response time.

### Unit test cho error mapping

~~~python
def test_ldap_exception_does_not_leak_query_or_dn():
    # Giả lập internal error chứa thông tin nhạy cảm.
    internal = (
        "LDAP lookup failed at "
        "cn=svc-test,dc=example,dc=test"
    )
    public = map_directory_error_to_response(internal)
    # map_directory_error_to_response là interface application giả định.
    assert "cn=svc-test" not in public.body
    assert "dc=example" not in public.body
~~~

Đây là **pseudotest**: cần thay `map_directory_error_to_response` bằng error middleware thật trong codebase. Không dùng raw `error.message` làm security metric label.

## 43. Observability của LDAP test: ghi bằng chứng, không ghi payload

Khi một LDAP filter bị reject, nên có event/metric đủ để điều tra:

~~~json
{
  "event_type": "security.ldap_filter_policy",
  "service": "identity-api",
  "route_template": "/api/directory/users",
  "operation": "user_lookup",
  "signal_type": "invalid_assertion_value",
  "outcome": "rejected",
  "rule_id": "LDAP-INPUT-003",
  "request_id": "req-test-43",
  "environment": "test"
}
~~~

Không tự thêm `raw_username`, `password`, `bind_dn`, `full_filter` vào một event shared rộng. Nếu cần forensic detail, dùng quy trình đặc quyền và retention phù hợp.

### Metrics đáng theo dõi trong integration/production

- `ldap_search_requests_total` theo **operation, outcome, service**.
- `ldap_search_duration_seconds` theo operation/outcome (bounded labels).
- `ldap_filter_validation_rejects_total` theo reason/category.
- `ldap_bind_failures_total` với hạn chế cardinality và privacy.
- `ldap_search_limit_exceeded_total`.
- `ldap_referral_rejected_total`.
- `ldap_tls_handshake_failures_total` theo reason category.

Không dùng raw `uid`, full DN, search filter hoặc credential trong Prometheus labels. Monitor **security và reliability** đồng thời, nhưng không coi parser error đơn lẻ là bằng chứng LDAP injection.

## 44. Kiểm thử không gây hại và giới hạn phạm vi

Trong security test, không cần gửi hàng triệu filters hoặc truy vấn mọi OU để chứng minh thiếu resource limit. Hãy:

1. Chạy trên **isolated LDAP test server** với account/permissions riêng.
2. Seed dataset vừa đủ để so exact vs wildcard, scope và ACL.
3. Dùng time/size budgets thấp trong fixture; đo reject/timeout handling thay vì cố bão hòa server.
4. Không chạy fuzz trên production directory hoặc public LDAP service.
5. Không thử password spray hoặc brute force ngoài authorization.
6. Không sao chép credential thật vào source code, test artifacts, CI logs.
7. Không thực hiện LDAP write/delete test trên shared directory trừ khi scope rõ và có cleanup.
8. Dừng test khi fixture/host khác expected test target.
9. Khi cần đánh giá hiệu năng dưới tải, tổ chức thử nghiệm được phê duyệt với resource quotas và monitoring.
10. Khi test chứng minh vulnerability, thu bằng chứng tối thiểu, không dump directory data.

Một bộ test an toàn vẫn có thể **phát hiện nhiều lỗi injection và authorization** mà không cần gây side effects lên môi trường thật.

## 45. CI/CD: chia test LDAP thành những tầng có quyền khác nhau

Không nhất thiết mọi pull request phải dựng và kết nối directory đầy đủ. Một pipeline có thể tách:

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Static checks + unit filter tests"]
    B --> C["ldap3 mock / spy tests"]
    C --> D["Ephemeral test LDAP + TLS/ACL"]
    D --> E["HTTP integration + cross-tenant assertions"]
    E --> F["Security report sanitized"]
    F --> G["Review / merge gate"]
    G --> H["Staging canary / controlled regression"]
~~~

### Stage 1 — Fast unit

- Không cần network.
- Kiểm validator/encoder/filter builder.
- Kiểm filter syntax-looking input là value.
- Kiểm base DN/attributes/scope qua spy.
- Chạy trên mỗi PR với deterministic fixtures.

### Stage 2 — Mock integration

- Dùng `ldap3.MOCK_SYNC` hoặc fake JNDI `DirContext`.
- Kiểm `0/1/many` logic, duplicate/invalid UID.
- Kiểm service chỉ gọi client sau validation.
- Không coi mock là bằng chứng ACL/TLS/referral.

### Stage 3 — Real test LDAP

- Khởi tạo isolated directory có fixtures.
- Kết nối TLS với test CA; service account least privilege.
- Kiểm server matching, search scope, schema, result codes.
- Kiểm ACL cross-tenant và referral policy nếu có.
- Dọn dẹp fixture/credentials sau test.

### Stage 4 — End-to-end

- Dùng test API accounts và thực hiện GET/login/group authorization.
- Kiểm response, events và không có side effects trái quyền.
- Có rate/time budget; không trỏ sang LDAP production.

### Stage 5 — Release confidence

- Dùng controlled staging canary, không gửi raw injection traffic tới production.
- Khi library/provider version thay đổi, chạy integration suite tương thích.
- Khi test fail, nêu **trường hợp, boundary và expected behavior**; không ghi raw credential hoặc directory dump.

## 46. Quy tắc quản trị test fixtures và secrets

Một bài test tự rò mật khẩu/tên user thật là lỗi nghiêm trọng dù filter injection đã được chặn.

### Nên làm

1. Dùng suffix và users giả lập ở môi trường cô lập, ví dụ `dc=example,dc=test`.
2. Tài khoản test được cấp quyền tối thiểu, có expiry/rotation.
3. Secrets đến từ secret store của CI, không hard-code trong repo; chuỗi `fixture-only-password` chỉ dùng trong mock thuần bộ nhớ.
4. Log test outcome theo case ID, không log raw passwords hoặc complete bind DNs nếu không cần.
5. Hạn chế quyền đọc CI artifacts; loại report chứa dữ liệu nhạy cảm.
6. Hạn chế egress của runner để không kết nối nhầm real directory.
7. Reset fixtures giữa các suites, tránh tests ảnh hưởng nhau.
8. Có một check **explicit target allowlist** trước integration test.
9. Giới hạn timeouts và concurrency để tránh directory test bị quá tải.
10. Ghi rõ owner/scope và teardown theo môi trường.

### Những điều không nên làm

- Copy từ LDAP production làm dataset test mà chưa có chính sách dữ liệu và xử lý nhạy cảm.
- Tắt TLS certificate validation để qua build.
- Bật anonymous/admin bind trong môi trường dùng chung.
- Cho test tự `subtree delete` một base DN truyền từ biến môi trường không được xác minh.
- Dùng `assert False, error` khi `error` chứa bind secret/full query.
- Chạy scanner không có giới hạn trên forest hoặc tài khoản người dùng thật.

## 47. Ma trận kiểm thử LDAP injection theo ngữ cảnh

**Giả định để đọc bảng:** endpoint `uid` là **exact-match**; user input là string; directory test có `alice`, `alice2`, `bob`; base/scope do server sở hữu; filter được dựng an toàn bằng escaping hoặc binding. Nếu nghiệp vụ không cho một ký tự, **reject trước search** là kết quả hợp lệ. Nếu nghiệp vụ cho phép ký tự, nó phải được xử lý như **dữ liệu literal**, không phải cú pháp.

| ID | Input hoặc điều kiện | Kết quả cần xác minh |
|---|---|---|
| LT-01 | `uid=alice` | Chỉ match Alice |
| LT-02 | `uid=bob` | Chỉ match Bob |
| LT-03 | `uid=not-found` | 0 entries, không parse error giả |
| LT-04 | `uid=alice2` | Không bị nhầm Alice |
| LT-05 | `uid=*` | Không chuyển thành presence search |
| LT-06 | `uid=alice*` | Không chuyển thành prefix search |
| LT-07 | `uid=a*b` | Dấu sao literal hoặc reject |
| LT-08 | `uid=(` | Không tạo branch |
| LT-09 | `uid=)` | Không đóng filter tùy ý |
| LT-10 | UID chứa dấu backslash (U+005C) | Backslash được filter-escape |
| LT-11 | `uid=alice)(uid=*)` | Không đổi cấu trúc logic |
| LT-12 | `uid=alice*)(uid=*)` | Không mở rộng results |
| LT-13 | `uid=(!(uid=alice))` | Không trở thành NOT filter |
| LT-14 | `uid=(&(uid=alice))` | Không trở thành AND filter |
| LT-15 | `uid=(|(uid=alice)(uid=bob))` | Không trở thành OR filter |
| LT-16 | `uid=alice\2a` literal user input | Không bị decode/escape sai hai tầng |
| LT-17 | `uid=` empty | Reject theo business contract |
| LT-18 | UID missing | Reject/explicit default theo schema |
| LT-19 | UID `null` | Reject type |
| LT-20 | UID `true` | Reject boolean |
| LT-21 | UID number | Reject numeric |
| LT-22 | UID array | Reject non-scalar |
| LT-23 | UID JSON object | Reject; không làm raw filter |
| LT-24 | UID length 64 | Chấp nhận/từ chối theo exact contract |
| LT-25 | UID length 65 | Reject trước LDAP call |
| LT-26 | UID NUL | Reject hoặc escape theo explicit field policy |
| LT-27 | UID Unicode hợp lệ | Round-trip/không đổi filter syntax |
| LT-28 | UID combining characters | Không normalize tùy tiện; test matching rule |
| LT-29 | UID case variant | Kết quả theo server matching rule |
| LT-30 | Username có dấu nháy đơn | Không nhầm với SQL escaping |
| LT-31 | Username có dấu `&` | Không nhầm với filter operator context |
| LT-32 | HTTP percent-encoded string | Decode đúng HTTP layer rồi filter-escape |
| LT-33 | Client gửi double-encoded string | Không double-decode gây đổi semantics |
| LT-34 | Value chứa dấu `,` khi dùng trong DN | DN builder không tạo thêm RDN |
| LT-35 | DN value chứa `+` | Không tạo multi-valued RDN trái ý |
| LT-36 | DN value có leading/trailing space | RFC 4514 escaping/round-trip đúng |
| LT-37 | DN value có leading `#` | Không bị diễn giải như hexstring |
| LT-38 | DN value chứa `=` | Không thêm DN attribute |
| LT-39 | Raw filter expression do client gửi | Endpoint không tự chấp nhận |
| LT-40 | Raw LDAP attribute name `userPassword` | Reject ngoài allowlist |
| LT-41 | Raw matching rule OID từ client | Không đưa vào filter syntax không qua policy |
| LT-42 | Prefix search hợp lệ `ali` | Code tự thêm wildcard đúng policy |
| LT-43 | Prefix chứa literal `*` | Chỉ wildcard do code thêm |
| LT-44 | Search status ngoài enum | Reject trước LDAP |
| LT-45 | Search objectClass do client thay | App giữ fixed filter structure |
| LT-46 | Client gửi base DN ngoài tenant | Reject/ignore, không mở rộng search |
| LT-47 | Tenant A tìm user tenant B | Không trả entry trái quyền |
| LT-48 | Unknown tenant mapping | Fail closed, không fallback root |
| LT-49 | Scope ONELEVEL với nested child | Không trả nested entry |
| LT-50 | Scope SUBTREE cho endpoint nhạy cảm | Có business/resource authorization |
| LT-51 | Client chọn attributes `*` | Public endpoint không trả tất cả |
| LT-52 | Directory schema thêm sensitive field | API response không lộ field mới |
| LT-53 | 0 search entries trong login | Deny |
| LT-54 | 1 match nhưng password sai | Deny |
| LT-55 | 1 match password đúng + policy pass | Login theo authn flow |
| LT-56 | Nhiều matches khi login | Deny, không chọn entry đầu |
| LT-57 | Empty password bind | API từ chối trước bind |
| LT-58 | Disabled/locked user | Deny |
| LT-59 | User không thuộc admin group | Không nhận admin role |
| LT-60 | Group thuộc tenant khác | Không dùng làm role ngoài scope |
| LT-61 | Anonymous bind | Không đọc thuộc tính private |
| LT-62 | Limited service account read | Chỉ attributes/OU được phép |
| LT-63 | Limited service account write | Denied |
| LT-64 | Permission denied từ LDAP | Không retry bằng admin account |
| LT-65 | Search result `sizeLimitExceeded` | Không dùng partial entries để login |
| LT-66 | Search `timeLimitExceeded` | Fail closed |
| LT-67 | Network timeout | Controlled error, không cấp session |
| LT-68 | Referral sang host không cho phép | Không follow/forward credentials |
| LT-69 | Referral loop | Bounded hops/time |
| LT-70 | TLS cert không trusted | Fail |
| LT-71 | TLS hostname mismatch | Fail |
| LT-72 | Plaintext simple bind bị cấm | Config/test fail |
| LT-73 | Test directory tắt giữa search | Không trả partial success |
| LT-74 | Invalid DN syntax | Controlled error, không path fallback |
| LT-75 | LDAP error chứa internal DN | Public API không phản chiếu |
| LT-76 | LDAP error chứa secret | Logs/metrics không chứa secret |
| LT-77 | 1 request gây nhiều retries | Budget và backoff có giới hạn |
| LT-78 | N concurrent broad searches | Rate/concurrency quota |
| LT-79 | Search time tăng khi input dài | Bound latency/length/size |
| LT-80 | Fuzz corpus chứa filter-special chars | Không đổi grammar, không crash |
| LT-81 | Mutation bỏ dấu sao escaping | Test fail |
| LT-82 | Mutation bỏ base DN mapping | Cross-tenant test fail |
| LT-83 | Mock directory pass nhưng provider thật khác | Integration phải phát hiện |
| LT-84 | LDAP library nâng version | Compatibility suite chạy lại |
| LT-85 | Security log ghi raw filter | Privacy test fail |
| LT-86 | Metrics gắn UID làm label | Cardinality/privacy review fail |
| LT-87 | CI integration target không thuộc allowlist | Skip/fail trước network call |
| LT-88 | Secret test vô tình bị in khi lỗi | Artifacts redaction test fail |
| LT-89 | Login response khác nhau quá chi tiết | Enumeration policy test |
| LT-90 | Query filtered đúng nhưng UI render `cn` bằng `innerHTML` | Output encoding/DOM security test fail |

### Cách dùng ma trận

- Mỗi hàng cần một **test case ID**, owner và scope rõ.
- Với những hàng phụ thuộc provider (DN matching, ACL, referrals, group), ghi **server/version/schema**.
- Với hàng về escaping, so **filter source và returned identities**.
- Với hàng về authorization, so **side effects và dữ liệu trả về**, không chỉ HTTP status.
- Với hàng về performance, chọn fixture nhỏ và bounded, tránh kiểm bằng tải gây hại.
- Với hàng về error/telemetry, kiểm **không có secrets/PII/raw filter** trong client response hoặc monitoring.

## 48. Phân tích một thất bại kiểm thử LDAP

Giả sử test `LT-06` với `uid=alice*` bất ngờ trả cả `alice` và `alice2`.

Đừng lập tức kết luận directory đã bị xâm nhập. Phân tích:

1. **Kiểm request:** API đã nhận giá trị thực là `alice*` hay client đã normalize/encode nó?
2. **Kiểm validation:** field có đúng exact-search contract không, có bước trim/normalize nào?
3. **Kiểm filter builder:** spy thấy `(uid=alice\2a)` hay `(uid=alice*)`?
4. **Kiểm base/scope:** có đang query đúng OU và fixed search controls?
5. **Kiểm LDAP result:** server trả những DNs nào, result code success hay partial?
6. **Kiểm API mapping:** client có lấy cache, local search hoặc fallback prefix search ngoài LDAP không?
7. **Kiểm authz:** response có trả entries ngoài tenant không?
8. **Kiểm severity:** test fixture không có dữ liệu thật; phát hiện này là một bug/vulnerability candidate trong code path, chưa là exploit production.

Nếu spy ghi `(uid=alice*)`, nguyên nhân có thể là **filter builder quên escape dấu sao**; thêm negative unit test, sửa builder, chạy mutation và real-directory regression. Nếu spy ghi `(uid=alice\2a)` nhưng kết quả vẫn rộng, cần kiểm **mock/parser/server semantics hoặc kết quả bị trộn từ cache/UI** trước khi sửa sai vị trí.

## 49. Bài tập tình huống: hệ thống định danh SaaS đa tenant

Một nền tảng quản trị SaaS có ba tính năng sử dụng LDAP:

- **Đăng nhập nhân viên:** nhận username/password, dùng service lookup để tìm DN, sau đó xác minh password và kiểm role.
- **Tra cứu danh bạ:** search nhân viên để hiển thị tên, email; một số users có quyền tìm nhân viên trong tenant mình.
- **Quản trị nhóm:** admin xem membership để cấp quyền truy cập tài liệu và báo cáo.

Hệ thống dùng một directory có các OUs riêng cho hai tenants:

~~~text
dc=example,dc=test
└── ou=people
    ├── ou=tenant-a
    │   ├── uid=alice
    │   ├── uid=alice2
    │   └── uid=disabled-user
    └── ou=tenant-b
        ├── uid=bob
        └── uid=alice
~~~

Hai entries có cùng `uid=alice` ở hai tenants **không được gộp một identity**. Role group/ACL là metadata bổ sung và phải được đánh giá theo tenant scope.

### Thiết kế cũ

~~~python
def unsafe_directory_search(conn, request):
    # SAI: user quyết định syntax và base DN.
    filter_text = (
        "(&(objectClass=inetOrgPerson)"
        "(uid=" + request["uid"] + "))"
    )
    return conn.search(
        search_base=request["baseDn"],
        search_filter=filter_text,
        search_scope=SUBTREE,
        attributes=["*"],
    )
~~~

Có ít nhất bốn sai lầm:

1. Raw `uid` tham gia filter grammar; không tách assertion data.
2. Raw `baseDn` cho caller quyết định vùng tìm kiếm.
3. `attributes=["*"]` có thể trả quá nhiều dữ liệu, không theo nhu cầu UI.
4. Không có size/time limit hoặc authorization guard ngay tại dữ liệu trả về.

Nếu login flow dùng kết quả đầu tiên để cấp session, rủi ro còn tăng. Chỉ sửa `filter_text` mà vẫn cho `baseDn` tùy ý **chưa đủ**.

### Hợp đồng API đề xuất

Client gửi:

~~~json
{
  "uid": "alice"
}
~~~

**Không** nhận `tenantId`, `baseDn`, `searchScope`, `filter`, `attributeNames` từ client cho một endpoint chỉ cần exact username lookup. Tenant lấy từ authenticated context và kiểm quyền của operation.

### Hàm tra directory có ranh giới rõ

~~~python
from ldap3 import LEVEL

TENANT_PEOPLE_BASES = {
    "tenant-a": "ou=tenant-a,ou=people,dc=example,dc=test",
    "tenant-b": "ou=tenant-b,ou=people,dc=example,dc=test",
}


def lookup_tenant_user(conn, principal, uid):
    if not principal.can_read_directory:
        raise PermissionError("Directory access denied")

    base = TENANT_PEOPLE_BASES.get(principal.tenant_id)
    if base is None:
        raise PermissionError("Unknown tenant directory scope")

    filter_text = build_exact_user_filter(uid)
    ok = conn.search(
        search_base=base,
        search_filter=filter_text,
        search_scope=LEVEL,
        attributes=["uid", "cn", "mail"],
        size_limit=2,
        time_limit=3,
    )

    if not ok or conn.result.get("result") != 0:
        raise RuntimeError("Directory search failed")

    if len(conn.entries) > 1:
        raise RuntimeError("Duplicate identity detected")

    if not conn.entries:
        return None

    # Return only approved fields, not raw entry.
    entry = conn.entries[0]
    return {
        "uid": str(entry.uid.value),
        "displayName": str(entry.cn.value),
        "email": str(entry.mail.value)
        if "mail" in entry.entry_attributes else None,
    }
~~~

**Đây là ứng dụng mẫu** với những giả định cụ thể:

- `principal.can_read_directory` và `principal.tenant_id` là thuộc tính **đã được xác thực ở backend**, không parse từ JSON body.
- Server LDAP fixture có cấu trúc direct-child dưới tenant OUs; vì vậy dùng `LEVEL`. Nếu thực tế users nằm trong nested OUs, scope policy cần điều chỉnh và test lại.
- `conn.result["result"]` và `conn.entries` theo ldap3 semantics; phải kiểm result codes/exception behavior của version sử dụng, không coi partial search là success.
- Nếu email hoặc cn là optional, code phải xử lý **attribute missing** theo schema thật; không assume tất cả directory entries giống nhau.
- Kết quả chỉ là dữ liệu hồ sơ, **không cấp login**. Login vẫn phải xác minh password và account/group policy.

### Ma trận tình huống

| Caller / Input | Hệ quả đúng |
|---|---|
| Tenant A reader tìm `alice` | Chỉ entry `alice` trong tenant A |
| Tenant A reader tìm `bob` | Not found; không đọc tenant B |
| Tenant B reader tìm `alice` | Chỉ entry `alice` trong tenant B |
| Tenant A reader gửi `baseDn=...tenant-b` | Trường ngoài contract bị reject/ignore; không đổi base |
| Tenant A reader gửi `uid=alice*` | Không trả `alice` và `alice2` theo wildcard |
| Tenant A reader gửi `uid=alice)(uid=*)` | Không tạo filter branch, không mở rộng kết quả |
| Caller không có quyền danh bạ | Deny trước LDAP search |
| Directory trả 2 matches | Fail closed; không chọn entry đầu |
| Directory timeout | Không trả partial data, controlled error |
| Service account có quyền chỉ đọc | Không thể đổi role hoặc secret attributes |

### Test flow từ request tới LDAP server

~~~mermaid
flowchart TD
    A["HTTP test request"] --> B["Authenticate caller"]
    B --> C["Authorize directory read"]
    C --> D["Validate UID type + length"]
    D --> E["Resolve tenant base server-side"]
    E --> F["Build filter with escaped UID"]
    F --> G["LDAP search LEVEL + attrs + limits"]
    G --> H{"LDAP result code / count"}
    H -->|Success and 0| I["Not found"]
    H -->|Success and 1| J["Approved fields only"]
    H -->|Error or multiple| K["Fail closed + structured event"]
~~~

### Kịch bản test tích hợp

1. Gửi HTTP test request với UID bình thường và ghi **traces** không chứa raw credentials.
2. Spy xác minh base/scope/filter/attributes/limits.
3. LDAP fixture trả đúng entry; API serialize đúng `uid/displayName/email`.
4. Gửi UID chứa filter-special chars; assert **không có kết quả mở rộng**.
5. Gửi extra fields `baseDn`, `filter`, `scope`; assert không được đưa vào LDAP query.
6. Gọi cùng UID từ tenant khác; assert **isolation**.
7. Gọi bằng principal không có quyền; assert LDAP search **không được thực hiện**.
8. Mock `sizeLimitExceeded` và `timeLimitExceeded`; assert fail closed.
9. Mock referral tới host ngoài allowlist; assert không gửi bind secret.
10. Kiểm response không chứa directory topology, service account DN, raw filter hoặc password.
11. Kiểm metrics/logs có reason category và request ID phù hợp, không có full user input.
12. Chạy trên provider LDAP thử nghiệm sau khi mock tests pass, vì ACL/matching behavior có thể khác.
13. Nếu hệ thống có login, test riêng password, disabled user, duplicate identities, role/group membership.
14. Nếu có admin export, test pagination/size budget và attribute-level permissions riêng.
15. Sau khi cố ý mutation bỏ escaping ở test-only branch, ít nhất một regression test phải fail.

### Tiêu chí đánh giá

Bài tập **đạt yêu cầu** khi có bằng chứng rằng user input chỉ là **LDAP assertion value**, base DN/scope/filter attributes do backend quản lý, tài khoản bind bị giới hạn quyền, kết quả search không bị mở rộng, identity và tenant không bị trộn, và login/authorization không dựa đơn thuần vào một kết quả search. Một endpoint trả 400 cho chuỗi đặc biệt nhưng vẫn gọi LDAP với raw filter trước khi reject **không đạt**.

## 50. Checklist code review và test plan cho LDAP injection

### A. Mô hình dữ liệu và filter boundary

1. Đã liệt kê mọi endpoints có LDAP search/bind/group lookup chưa?
2. Input có được phân loại thành **filter assertion value**, DN/RDN, attribute name, base DN hay search scope?
3. Search filter có cấu trúc **do code sở hữu**, không nhận raw filter string từ caller không?
4. Values có dùng **filter argument API** hoặc escaping theo RFC 4515 không?
5. Có phân biệt LDAP filter escaping với DN escaping theo RFC 4514 không?
6. Có tránh dùng HTML escape, URL encode hoặc SQL escape cho LDAP assertion value không?
7. Có kiểm các dấu `*`, `(`, `)`, dấu backslash (U+005C), NUL theo field contract không?
8. Một value có `*` có bị chuyển thành wildcard ngoài ý định không?
9. Prefix/substring search nếu cần có **wildcard do code thêm**, không do user gửi không?
10. Attribute names có exact allowlist, không do user điều khiển không?
11. Matching-rule OID, operators và filter nesting có được allowlist/limit không?
12. Nếu client gửi advanced search, có typed DSL/AST với depth/size limits không?
13. Filter builder có được dùng ở mọi đường gọi, không còn một helper legacy nối raw không?

### B. Input và normalization

14. Có kiểm type, empty/missing, length và domain-specific username rules không?
15. Nếu input đến qua HTTP URL, percent-decode có xảy ra đúng một lần ở boundary sở hữu không?
16. Có revalidate sau các transforms làm thay đổi semantics không?
17. Có tránh normalize/trim password ngoài policy không?
18. Có xử lý Unicode/UTF-8 và matching rules theo provider cụ thể không?
19. Có tests cho canonicalization, case variants và combining marks theo requirements không?
20. Các identifiers có thể trùng theo matching rule có được xử lý fail closed không?
21. Có giới hạn request body/URL length và filter source length không?

### C. Search base, scope và result handling

22. Base DN được chọn từ **authenticated tenant mapping** hoặc server-owned config không?
23. Có reject việc user tự gửi base DN/scope hay raw LDAP URL không?
24. Search scope `BASE/ONELEVEL/SUBTREE` đúng nghiệp vụ và có test tương ứng không?
25. Search size/time limits có được cấu hình ở client và server không?
26. Có bounds cho pagination, concurrency, rate và retry không?
27. Attribute list được allowlist theo endpoint/role, không mặc định trả `*` không?
28. Có kiểm LDAP result code chứ không chỉ `entries` hoặc `search` boolean không?
29. Có phân biệt **0 entries, 1 entry, >1 entries** rõ ràng không?
30. Có xử lý partial result/time limit/access denied như error, không login success không?
31. Có tránh việc chọn entry đầu tiên khi nhiều matches không?
32. Có kiểm output API không lộ directory schema/topology/secret attributes không?

### D. Authentication và authorization

33. Login có thực sự verify password qua bind/cơ chế auth approved không?
34. Empty password có bị reject trước bind không?
35. Account disabled, locked, expired và MFA policy có được test không?
36. Một search match có bị nhầm thành authenticated session không?
37. Bind account có least privilege và ACL test thật không?
38. Service account có tránh quyền write/admin nếu không cần không?
39. Directory role/group mapping có được thực thi ở server layer không?
40. Một group query có dùng filter-safe identity/escaped DN đúng context không?
41. Cross-tenant user/group/resource tests có chứng minh không vượt scope không?
42. Directory outage có làm app fallback thành public/admin không?
43. Có hạn chế username enumeration qua error content/timing/rate không?

### E. LDAP transport, referrals và environment

44. Simple bind có đi qua TLS được xác minh theo policy không?
45. Certificate chain/hostname/expiry negative tests có chạy trên test directory không?
46. Referral following có disabled hoặc giới hạn trusted hosts/hops/credentials không?
47. Không gửi service credential tới host không được cấp quyền qua referral không?
48. Connect/read/search timeouts có bounded và fail closed không?
49. Integration test chỉ kết nối **explicit allowlisted test host** không?
50. Có hạn chế egress, fixtures, cleanup và secret rotation cho CI runner không?
51. Không có LDAP production data/credentials trong source/test artifacts không?

### F. Quality và vận hành kiểm thử

52. Unit tests có `*`, `(`, `)`, backslash, NUL, length boundaries không?
53. Spy tests có bắt chính xác filter/base/scope/attribute/limit parameters không?
54. Mock tests có kiểm exact vs wildcard returned identities không?
55. Real LDAP integration có kiểm server schema/matching/ACL/result codes không?
56. JNDI tests có xác minh đúng overload `search(base, filter, args, controls)` không?
57. Python tests có dùng `escape_filter_chars` đúng ngữ cảnh không?
58. DN tests có dùng RDN builder/escaping và DN parser không?
59. Property-based tests có invariants về filter structure không?
60. Mutation bỏ escaping hoặc bỏ base mapping có làm tests fail không?
61. HTTP E2E có kiểm **không LDAP call khi validation/authz fail** không?
62. Tests có kiểm errors/notifications không chứa raw credentials/filter/PII không?
63. Log/metrics có bounded labels, không chứa UID/raw path/filter không?
64. Có traffic/load budgets, không fuzz trên production không?
65. CI có unit/mock/integration phân tầng và deterministic fixtures không?
66. Nếu directory version/library thay, có chạy lại compatibility regression suite không?
67. Có ghi rõ provider/server version, schema, matching rules và feature flags trong test report không?
68. Khi test fail, có điều tra **parser syntax, data result, authz, UI/cache** trước khi kết luận exploit không?
69. Có owner chịu trách nhiệm sửa root cause và thêm regression test không?
70. Có kết hợp **LDAP security** với output encoding của UI dùng LDAP data, thay vì cho rằng filter escaping bảo vệ HTML không?

**Checklist dùng để chỉ ra vị trí xác minh, không phải để đánh dấu hình thức.** Mỗi câu “có” nên có minh chứng bằng code path, test ID, môi trường, expected result và kết quả quan sát.

## 51. Câu hỏi tự kiểm tra

1. LDAP search filter khác DN/RDN và LDAP URL ở điểm nào?
2. Vì sao một username bị nối vào filter string có thể làm đổi grammar?
3. RFC 4515 yêu cầu escape những ký tự nào trong assertion value?
4. Dấu sao `*` có thể mang semantics gì trong filter?
5. `\2a` có ý nghĩa gì trong filter source?
6. Vì sao không dùng HTML escape để chống LDAP injection?
7. Khi nào cần DN escaping theo RFC 4514?
8. Dấu `,`, `+`, leading `#` có thể ảnh hưởng RDN ra sao?
9. Tại sao filter escaping không thay DN builder?
10. Một exact search và prefix search có khác biệt gì về wildcard policy?
11. Làm sao bảo đảm dấu sao do user nhập không trở thành wildcard?
12. Vì sao attribute names cần allowlist thay vì filter-value encoder?
13. Nếu UI cần advanced search, nên nhận raw LDAP filter hay typed DSL?
14. Tại sao test `uid=alice` chưa đủ để chứng minh an toàn?
15. Unit test escaping khác mock directory test thế nào?
16. Spy LDAP client giúp kiểm những tham số nào?
17. `ldap3.MOCK_SYNC` giúp gì và không mô phỏng được những gì?
18. Vì sao JNDI `search(..., filter, args, controls)` được ưu tiên hơn `String.format` với input?
19. Nếu dùng JNDI filter arguments, có nên escape `uid` trước lần nữa không?
20. Vì sao cần integration test trên LDAP provider thực?
21. Test `alice*` nên có kỳ vọng gì trong exact-match API?
22. Test một username có dấu ngoặc cần khẳng định điều gì ngoài HTTP status?
23. Vì sao không coi parser error là bằng chứng injection thành công?
24. Search base DN và scope có thể làm lộ dữ liệu dù filter đã escape đúng ra sao?
25. Base DN theo tenant nên được lấy từ đâu?
26. `BASE`, `ONELEVEL` và `SUBTREE` khác nhau thế nào?
27. Một LDAP search trả 0, 1 và 2 entries cần được xử lý ra sao trong login?
28. Vì sao một search match không chứng minh user biết password?
29. Empty password bind có những rủi ro nào cần kiểm trước?
30. Vì sao không nên tự trim/normalize password?
31. Service account chỉ cần search nên có những ACL nào?
32. Một LDAP user bị disable nhưng filter match đúng có được đăng nhập không?
33. Vì sao role/group authorization phải là bước riêng sau user lookup?
34. Nested groups có thể có khác biệt giữa LDAP providers như thế nào?
35. Vì sao `attributes=["*"]` không thích hợp cho mọi endpoint?
36. Thời gian và số lượng search results cần có limits nào?
37. `sizeLimitExceeded` có thể trả partial entries không, và login nên xử lý thế nào?
38. Vì sao timeouts không thể tự động fallback sang admin bind?
39. LDAP referral có thể tạo ra vấn đề gì về host trust và credential exposure?
40. Những negative TLS tests nào nên có?
41. Unicode normalization và LDAP matching rules có cần được test riêng không?
42. Lỗi double-decode ở HTTP layer có thể ảnh hưởng input LDAP như thế nào?
43. Property-based tests giúp kiểm invariants nào của filter builder?
44. Mutation testing chứng minh điều gì mà happy path tests không chứng minh?
45. Một payload syntax-looking hợp lệ trong tài liệu kỹ thuật có tự là attack không?
46. Vì sao không nên fuzz LDAP production directory?
47. CI nên phân chia unit/mock/integration tests thế nào?
48. Vì sao môi trường integration cần test-host allowlist trước network call?
49. Những fields nào không nên ghi trong log khi LDAP bind/search lỗi?
50. Tại sao một API có thể rò directory topology qua error message?
51. LDAP query có thể an toàn nhưng UI vẫn bị XSS trong tình huống nào?
52. Một UID đúng định dạng nhưng thuộc tenant khác có được trả qua API không?
53. Vì sao kết quả tìm kiếm đúng chưa chứng minh caller có quyền xem thuộc tính nhạy cảm?
54. Nếu test mock pass nhưng provider test fail, bước điều tra nào cần thực hiện?
55. Cần thu bằng chứng gì để phân biệt **filter injection vulnerability** với **confirmed exploitation**?
56. Khi test `uid=alice*` trả hai users, nên kiểm filter builder hay server trước?
57. Vì sao phải kiểm server-side authorization ngoài client-side UI restrictions?
58. Một regression fix nên thêm những test nào ngoài unit test escape?
59. Nếu ứng dụng hỗ trợ người dùng nhập LDAP filter như tính năng chính, cần những giới hạn nào?
60. Một suite LDAP đạt yêu cầu cần chứng minh điều gì về **dữ liệu, cú pháp, quyền và chi phí**?

## Kết luận

**LDAP test** trong phòng chống injection không dừng ở việc gửi vài chuỗi có dấu ngoặc hoặc dấu sao và kiểm response có lỗi. Cần chứng minh **ranh giới giữa dữ liệu và cú pháp**: username/email là **assertion value**, filter structure và attribute names do ứng dụng sở hữu, và mỗi ngữ cảnh dùng **đúng API** — RFC 4515 filter-value escaping hoặc filter argument substitution, RFC 4514 DN/RDN builder khi tạo tên, URL builder khi tạo URL. Cần kiểm **literal wildcard semantics, fixed base DN, search scope, selected attributes và result codes**, không tin một kết quả search đơn lẻ là xác thực hay quyền.

Một chiến lược kiểm thử đủ sâu kết hợp **unit tests cho special characters/length/type, spy tests cho query parameters, mock directory tests cho kết quả, integration LDAP sandbox tests cho schema/ACL/matching/referral/TLS, và HTTP E2E tests cho authentication/authorization**. Negative cases phải bao gồm `*`, `(`, `)`, backslash, NUL, Unicode, DN separators, duplicate matches, timeout, partial results, password rỗng, account disabled và cross-tenant access. Property-based/mutation tests giúp đo xem bộ test có thực sự bắt được regression bỏ escaping hoặc mở rộng base không.

Sau cùng, bảo vệ LDAP còn đòi hỏi **least-privilege bind account, TLS được xác minh, giới hạn size/time/rate, xử lý referral có policy, error messages trung tính và logs không lộ credential hay raw filter**. Một dữ liệu directory trả về vẫn cần output encoding khi hiển thị lên web. Chỉ khi **cấu trúc truy vấn không bị input điều khiển, dữ liệu trả về đúng tập được phép, không có đăng nhập/vượt quyền ngoài ý định và truy vấn có chi phí giới hạn** thì bài kiểm thử LDAP mới cung cấp bằng chứng bảo vệ đáng tin cậy.
