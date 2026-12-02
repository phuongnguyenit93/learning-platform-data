# Test LDAP special characters

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện **ký tự đặc biệt trong LDAP search filter** theo RFC 4515 và phân biệt chúng với ký tự đặc biệt của **Distinguished Name (DN/RDN)** theo RFC 4514.
- Giải thích tại sao dấu `*`, `(`, `)`, dấu gạch chéo ngược `\` và NUL có thể làm thay đổi cách LDAP diễn giải dữ liệu khi ứng dụng ghép chuỗi tạo filter.
- Viết **bộ test có đầu vào và kỳ vọng rõ ràng** để chứng minh filter escaping bảo toàn một giá trị nguyên văn, kể cả khi giá trị giống toán tử, wildcard hoặc escape sequence.
- Sử dụng API của thư viện LDAP phù hợp, ví dụ `ldap3.utils.conv.escape_filter_chars`, thay vì tự tạo một blacklist hoặc dùng escaping cho ngôn ngữ khác.
- Thiết kế kiểm thử tích hợp cho exact match, substring search, DN, Unicode/UTF-8, canonicalization, query scope và giới hạn tài nguyên.
- Phân biệt **LDAP injection**, **authorization failure**, lỗi đăng nhập và truy vấn quá rộng, đồng thời biết những điều không thể kết luận chỉ từ một lần tìm kiếm không báo lỗi.

Bài thuộc chương **LDAP injection** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Trong bức tranh phòng ngừa injection của module, LDAP filter là một **ngôn ngữ truy vấn** giống SQL/NoSQL theo nghĩa dữ liệu có thể bị diễn giải nhầm thành cú pháp. Tuy nhiên, SQL parameters, HTML encoding, escaping LDAP DN và phòng vệ prompt injection **không thay thế** cho escaping đúng ngữ pháp LDAP filter. Trọng tâm của bài là **kiểm thử ký tự đặc biệt** để phát hiện và ngăn lỗi đó.

## 1. Vì sao phải test ký tự đặc biệt trong LDAP?

LDAP (Lightweight Directory Access Protocol) thường được sử dụng để tra cứu tài khoản, nhóm, thuộc tính nhân sự hoặc định danh trong directory như Active Directory và các máy chủ LDAP khác.

Một thao tác tìm kiếm thường dùng:

- **Search base DN:** bắt đầu tìm từ phần nào của cây directory.
- **Search scope:** tìm chính entry đó, một cấp bên dưới hoặc toàn bộ cây con.
- **Search filter:** biểu thức điều kiện, chẳng hạn `(uid=alice)`.
- **Attributes:** những thuộc tính cần trả về.
- **Size/time limits:** giới hạn tác vụ, kết quả và chi phí.

Ví dụ:

~~~text
Base DN:     ou=people,dc=example,dc=org
Scope:       SUBTREE
Filter:      (&(objectClass=person)(uid=alice))
Attributes:  uid,cn
~~~

Trong LDAP filter, ký tự có vai trò cú pháp. Nếu ứng dụng tự nối chuỗi do người dùng gửi vào `(uid=...)` mà không xử lý theo ngữ pháp, một chuỗi đầu vào có thể trở thành **toán tử, dấu ngoặc, wildcard hoặc escape**.

Tình huống điển hình:

~~~text
Mục tiêu ứng dụng: tìm đúng user có uid bằng chuỗi người dùng nhập

Input:       *
Ghép sai:    (uid=*)
Ý nghĩa:     kiểm tra uid có hiện diện (presence match)

Escape đúng: (uid=\2a)
Ý nghĩa:     uid có giá trị là ký tự "*" nguyên văn
~~~

Đây là một ví dụ rất hữu ích khi viết test, vì **cả hai filter có thể đúng cú pháp**, nhưng nghĩa của chúng khác nhau. Chỉ kiểm tra “server có trả lỗi parser không?” sẽ bỏ sót sai phạm này.

## 2. Hiểu hai ngôn ngữ khác nhau: LDAP filter và LDAP DN

Trước khi viết test, cần xác định **sink** thực tế nhận dữ liệu. Trong LDAP, hai vị trí thường bị nhầm lẫn:

| Vị trí | Ví dụ | Chuẩn biểu diễn | Cách bảo vệ |
| --- | --- | --- | --- |
| **Search filter assertion value** | `(uid=alice)` | RFC 4515 | Escape giá trị theo LDAP filter; ưu tiên API thư viện |
| **DN/RDN attribute value** | `uid=alice,ou=people,dc=example,dc=org` | RFC 4514 | Escape RDN/DN theo ngữ pháp tên phân biệt |
| **Attribute name trong filter** | `uid`, `mail` | Schema và ngữ pháp attribute description | **Allowlist** tên thuộc tính; không coi nó là giá trị để escape |
| **Operator/filter structure** | `&`, `|`, `!`, `=`, substring, presence | Ngữ pháp search filter | Do ứng dụng tạo từ các nhánh được phép |
| **Search base/scope** | `ou=people,...`, `SUBTREE` | Giao diện tìm kiếm LDAP | Quy định bởi server và chính sách quyền |
| **Bind DN và credential** | DN tài khoản và mật khẩu | API bind | Kiểm tra định danh, xử lý credential, tránh bind nhầm danh tính |

**Không tồn tại một hàm `ldapEscape` duy nhất đúng cho mọi trường.** Một dấu phẩy `,` thường là ký tự dữ liệu bình thường ở filter assertion value nhưng có vai trò phân tách RDN trong DN. Một dấu sao `*` là wildcard quan trọng trong filter nhưng không được hiểu như wildcard của LDAP DN theo cùng ngữ pháp.

Quy tắc học thuật quan trọng: **escape cho ngữ cảnh sử dụng cuối cùng**. Nếu cùng một tên hiển thị được dùng cả trong filter tìm entry và khi dựng DN, nó cần đi qua hai cơ chế đúng ngữ pháp riêng.

## 3. Các ký tự bắt buộc xem xét trong filter theo RFC 4515

Với một **giá trị assertion** trong search filter dạng chuỗi RFC 4515, năm loại ký tự sau cần escape khi xuất hiện ở dạng nguyên văn:

| Ký tự gốc | Unicode / mô tả | Chuỗi escape biểu diễn trong filter | Tác dụng nếu không escape |
| --- | --- | --- | --- |
| `*` | U+002A ASTERISK | `\2a` | Có thể thành wildcard hoặc presence |
| `(` | U+0028 LEFT PARENTHESIS | `\28` | Làm thay đổi cấu trúc nhóm hoặc gây filter sai cú pháp |
| `)` | U+0029 RIGHT PARENTHESIS | `\29` | Đóng biểu thức sai vị trí, có thể góp phần thay đổi cấu trúc |
| `\` | U+005C REVERSE SOLIDUS | `\5c` | Bắt đầu biểu diễn escape; có thể dẫn đến xử lý khác kỳ vọng |
| NUL | U+0000 NULL | `\00` | Byte/ký tự điều khiển cần biểu diễn qua escape |

Trong filter string, `\hh` biểu diễn một **octet** có mã hexadecimal `hh`. Với năm ký tự ASCII ở bảng trên, octet tương ứng có giá trị như đã ghi. Chữ `a–f` trong mã hex có thể xuất hiện viết hoa hoặc thường; khi so sánh kết quả test phải xác định có chuẩn hóa chữ hoa/thường hay không.

**Không nhất thiết phải escape mọi ký tự trông giống SQL.** Dấu nháy đơn `'`, dấu chấm phẩy `;` hoặc dấu phẩy `,` không thuộc danh sách năm ký tự **bắt buộc escape** ở vị trí LDAP filter assertion value như bảng trên. Chúng vẫn có thể không hợp lệ theo **hợp đồng dữ liệu** của một trường cụ thể, nhưng không nên xây blacklist dựa vào những ký tự “nghe nguy hiểm”.

### Ví dụ một giá trị có nhiều ký tự đặc biệt

Giả sử một giá trị text nguyên văn:

~~~text
a*(b)\c
~~~

Khi đưa vào filter như **một giá trị so sánh bằng**, dạng biểu diễn phù hợp là:

~~~text
(uid=a\2a\28b\29\5cc)
~~~

Dạng đã escape phải làm LDAP parser hiểu giá trị là đúng chuỗi gốc `a*(b)\c`, chứ không tạo wildcard, nhánh lọc mới hay thay đổi thuộc tính được tìm.

## 4. Test quan trọng nhất: literal asterisk và presence filter

Hãy so sánh hai truy vấn:

~~~text
(uid=*)
(uid=\2a)
~~~

Chúng có ý nghĩa khác nhau:

- `(uid=*)`: presence filter, tìm entry có thuộc tính `uid`.
- `(uid=\2a)`: equality filter, tìm entry có giá trị `uid` đúng là ký tự dấu sao.

Nếu API tìm tài khoản theo `uid` nhận đầu vào `*`, test mong đợi **không phải** “filter có thể chạy”, mà là **không được chuyển thành truy vấn tìm tất cả entry có uid**.

Với thư mục test chứa:

~~~text
uid=alice    uid=alice
uid=bob      uid=bob
uid=star     uid=*
~~~

kỳ vọng:

| Input người dùng | Filter được tạo | Kết quả mong đợi khi so khớp uid chính xác |
| --- | --- | --- |
| `alice` | `(uid=alice)` | Chỉ entry có uid `alice` |
| `*` | `(uid=\2a)` | Chỉ entry có uid literal `*`, nếu tồn tại |
| `a*b` | `(uid=a\2ab)` | Chỉ entry có uid literal `a*b`, nếu tồn tại |
| `(` | `(uid=\28)` | Chỉ entry có uid literal `(`, nếu tồn tại |
| `\` | `(uid=\5c)` | Chỉ entry có uid literal `\`, nếu tồn tại |

Nếu directory có chính sách **không cho tạo uid chứa những ký tự này**, phép tra cứu có thể trả **0 entry**, nhưng không được mở rộng thành hàng loạt entry khác. Đừng tạo kỳ vọng “phải match entry dấu sao” nếu schema/dữ liệu thử không cho phép entry đó tồn tại.

## 5. Một anti-pattern cần đưa vào test hồi quy

Ví dụ Node.js tạo filter bằng nối chuỗi:

~~~js
function unsafeUserFilter(uid) {
  // KHÔNG AN TOÀN: dữ liệu được nối thẳng vào filter syntax.
  return "(&(objectClass=inetOrgPerson)(uid=" + uid + "))";
}
~~~

Với `uid = "*"`, hàm trên tạo:

~~~text
(&(objectClass=inetOrgPerson)(uid=*))
~~~

Điều kiện `uid=*` trở thành **presence test**, không còn là so khớp đúng giá trị uid. Đây là lỗi ngữ nghĩa có thể làm rộng tập kết quả ngay cả khi toàn bộ filter vẫn được LDAP parser chấp nhận.

Một cách viết đúng về nguyên tắc:

~~~js
function userFilter(uid) {
  return "(&(objectClass=inetOrgPerson)(uid=" +
    escapeFilterAssertionValue(uid) + "))";
}
~~~

Ở đây cấu trúc `AND`, `objectClass` và tên thuộc tính `uid` là các hằng số do ứng dụng kiểm soát. Chỉ giá trị uid được encode theo ngữ cảnh **LDAP filter assertion value**.

**Không nên kết luận an toàn chỉ bằng cách kiểm tra có từ “escape” trong mã.** Cần biết hàm escape xử lý đúng vị trí cú pháp hay không, có bị gọi hai lần không và liệu client có thể chọn thêm tên thuộc tính, toán tử hoặc base DN hay không.

## 6. Ví dụ escape để hiểu cơ chế và tạo test

Đoạn JavaScript dưới đây minh họa cách thay năm loại ký tự bắt buộc theo RFC 4515 đối với **chuỗi Unicode hợp lệ đã được parser ứng dụng giải mã**:

~~~js
// Minh họa cho mục tiêu học và kiểm thử;
// ứng dụng production nên dùng encoder đã kiểm chứng của thư viện LDAP.
function escapeFilterAssertionValue(value) {
  if (typeof value !== "string") {
    throw new TypeError("LDAP assertion value must be a string");
  }

  const replacements = {
    "\u0000": "\\00",
    "*": "\\2a",
    "(": "\\28",
    ")": "\\29",
    "\\": "\\5c"
  };

  return value.replace(/[\u0000()*\\]/g, ch => replacements[ch]);
}

function buildExactUidFilter(uid) {
  return "(&(objectClass=inetOrgPerson)(uid=" +
    escapeFilterAssertionValue(uid) + "))";
}
~~~

Đoạn này dành cho test và giảng giải, **không phải một encoder tổng quát xử lý mọi trường hợp byte/Unicode**. Trong hệ thống thực, hãy ưu tiên hàm filter-escape của thư viện LDAP đang dùng, kiểm tra đầu vào là Unicode hợp lệ, dùng encoding nhất quán và xác nhận các ca với directory thực.

Ví dụ về kỳ vọng:

~~~js
console.log(escapeFilterAssertionValue("*"));      // \2a
console.log(escapeFilterAssertionValue("("));      // \28
console.log(escapeFilterAssertionValue(")"));      // \29
console.log(escapeFilterAssertionValue("\\"));     // \5c
console.log(escapeFilterAssertionValue("\u0000")); // \00
console.log(escapeFilterAssertionValue("\\2a"));   // \5c2a
~~~

Trường hợp `\2a` rất quan trọng: đó là **ba ký tự đầu vào** gồm dấu backslash và hai ký tự `2`, `a`. Nếu không escape backslash, parser có thể hiểu chúng thành octet `2a`, tức dấu sao. Khi escape đúng backslash, giá trị nguyên văn cần tìm vẫn là `\2a`.

## 7. Bảng test vector cốt lõi

Bảng dưới đây dành cho **giá trị assertion**, không áp dụng nguyên xi cho DN hoặc tên thuộc tính:

| # | Input gốc | Giá trị sau filter escaping | Lý do kiểm thử |
| --- | --- | --- | --- |
| 1 | `alice` | `alice` | Không phá dữ liệu bình thường |
| 2 | `*` | `\2a` | Chống wildcard/presence ngoài ý định |
| 3 | `a*b` | `a\2ab` | Dấu sao giữa chuỗi phải là literal |
| 4 | `(` | `\28` | Không tạo dấu mở nhóm |
| 5 | `)` | `\29` | Không đóng nhóm ngoài ý định |
| 6 | `\` | `\5c` | Backslash nguyên văn |
| 7 | U+0000 (NUL) | `\00` | Escape ký tự điều khiển |
| 8 | `a*(b)\c` | `a\2a\28b\29\5cc` | Nhiều loại ký tự trong một input |
| 9 | `\2a` (ký tự văn bản) | `\5c2a` | Chống việc diễn giải lại escape string từ input |
| 10 | `'` | `'` | Tránh nhầm quy tắc SQL escaping với LDAP filter |
| 11 | `,` | `,` | Phân biệt quy tắc filter với DN |
| 12 | `a b` | `a b` | Khoảng trắng giữa chuỗi là dữ liệu |
| 13 | `Nguyễn` | `Nguyễn` hoặc mã UTF-8 hợp lệ tương đương | Không làm hỏng Unicode |
| 14 | Chuỗi rỗng | Theo contract của ứng dụng | Không tự suy thành “tìm tất cả” |

Đối với Unicode ở dòng 13, RFC 4515 yêu cầu biểu diễn filter UTF-8 hợp lệ; các ký tự không phải ASCII có thể được thể hiện nguyên văn khi encoding hợp lệ, hoặc dưới dạng escape octet UTF-8 khi cần. **Không áp dụng bảng so sánh bằng ký tự với mọi encoder** nếu thư viện chủ động escape thêm các byte hợp lệ.

## 8. Viết unit test bằng JavaScript

Giả sử sử dụng `node:test`. Các test xác nhận hàm encode bảo toàn nội dung đặc biệt và builder không nhúng trực tiếp input ở vị trí cú pháp.

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("escape năm loại ký tự đặc biệt của filter", () => {
  const vectors = [
    ["*", "\\2a"],
    ["(", "\\28"],
    [")", "\\29"],
    ["\\", "\\5c"],
    ["\u0000", "\\00"],
    ["a*b", "a\\2ab"],
    ["a*(b)\\c", "a\\2a\\28b\\29\\5cc"],
    ["\\2a", "\\5c2a"]
  ];

  for (const [input, expected] of vectors) {
    assert.equal(escapeFilterAssertionValue(input), expected);
  }
});

test("filter chính xác không biến dấu sao thành presence", () => {
  const filter = buildExactUidFilter("*");

  assert.equal(
    filter,
    "(&(objectClass=inetOrgPerson)(uid=\\2a))"
  );
  assert.notEqual(
    filter,
    "(&(objectClass=inetOrgPerson)(uid=*))"
  );
});

test("không làm thay đổi dữ liệu bình thường", () => {
  assert.equal(escapeFilterAssertionValue("Nguyễn"), "Nguyễn");
  assert.equal(escapeFilterAssertionValue("alice@example.org"), "alice@example.org");
});

test("từ chối kiểu không phải chuỗi", () => {
  assert.throws(
    () => escapeFilterAssertionValue({ $or: ["x"] }),
    TypeError
  );
  assert.throws(
    () => escapeFilterAssertionValue(["alice", "bob"]),
    TypeError
  );
});
~~~

**Giới hạn của unit test:** Kiểm tra chuỗi đầu ra từ một hàm encoder minh họa **không tự chứng minh** toàn bộ thư viện/LDAP server sẽ diễn giải đúng hoặc tài khoản có quyền hợp lệ. Cần thêm test tích hợp trên API thật và directory test.

Khi dùng encoder của thư viện, đôi khi case mã hex khác nhau hoặc một số ký tự UTF-8 được escape thêm. Tốt hơn hết là kiểm tra theo **nghĩa của filter** và đặc tính không đổi cấu trúc, bên cạnh các vector chuẩn cho năm ký tự quan trọng.

## 9. Sử dụng encoder thư viện: ví dụ với Python ldap3

Trong Python, thư viện `ldap3` cung cấp `escape_filter_chars` để tạo **giá trị an toàn trong filter**, và `escape_rdn` cho ngữ cảnh **RDN**. Ví dụ:

~~~python
from ldap3 import SUBTREE
from ldap3.utils.conv import escape_filter_chars

BASE_DN = "ou=people,dc=example,dc=org"

def search_user_by_uid(conn, uid):
    if not isinstance(uid, str) or not (1 <= len(uid) <= 128):
        raise ValueError("invalid uid")

    # Ký tự '*' và ngoặc được đưa vào dưới dạng giá trị,
    # không được hiểu là một filter expression mới.
    safe_uid = escape_filter_chars(uid)
    ldap_filter = (
        "(&(objectClass=inetOrgPerson)(uid=" +
        safe_uid +
        "))"
    )

    # conn phải được bind với service account có quyền phù hợp.
    ok = conn.search(
        search_base=BASE_DN,
        search_filter=ldap_filter,
        search_scope=SUBTREE,
        attributes=["uid", "cn"],
        size_limit=2,
        time_limit=5
    )

    if not ok:
        raise RuntimeError("LDAP search failed")

    if len(conn.entries) != 1:
        # 0 hoặc nhiều hơn 1 entry: không chọn đại entry đầu tiên.
        return None

    return conn.entries[0]
~~~

**Các điều kiện an toàn của ví dụ:**

- `BASE_DN` và `SUBTREE` do server chọn.
- Tên thuộc tính `uid` là hằng số, không lấy từ client.
- `uid` đi qua filter escaping trước khi chèn vào vị trí assertion value.
- `size_limit`/`time_limit` hỗ trợ giới hạn truy vấn, nhưng không thay chính sách quota ở tầng API và server.
- Kết quả tìm một user cần có ngữ nghĩa **duy nhất**; không sử dụng “entry đầu tiên” làm đại diện nếu bộ lọc mở rộng phạm vi.
- Quyền của service account, trạng thái bind, TLS, lỗi directory và xác thực người dùng cần được quản lý riêng.

Nếu ứng dụng dùng thư viện khác, hãy sử dụng **API encode đúng loại của thư viện đó**. Không copy một hàm escaping SQL, URL hay HTML để dùng cho LDAP.

## 10. Unit test cho ldap3: tập trung vào ký tự chuẩn

Một bộ test Python có thể so sánh các ký tự đặc biệt với dạng escape theo RFC 4515:

~~~python
import pytest
from ldap3.utils.conv import escape_filter_chars

@pytest.mark.parametrize(
    "raw, expected",
    [
        ("*", r"\2a"),
        ("(", r"\28"),
        (")", r"\29"),
        ("\\", r"\5c"),
        ("\x00", r"\00"),
        ("a*b", r"a\2ab"),
        (r"\2a", r"\5c2a"),
    ]
)
def test_filter_escape_vectors(raw, expected):
    # So sánh không phân biệt hex uppercase/lowercase.
    assert escape_filter_chars(raw).lower() == expected.lower()

def test_plain_text_is_not_broken():
    assert escape_filter_chars("alice") == "alice"
    assert escape_filter_chars("Nguyễn") == "Nguyễn"
~~~

Bộ test là **ví dụ minh họa**, cần chạy với phiên bản thư viện mà dự án sử dụng. Hàm thư viện có thể chọn biểu diễn byte UTF-8 khác nhau cho một số ký tự ngoài ASCII; khi đó phần Unicode nên kiểm tra semantic equality hoặc encode/decode được hỗ trợ thay vì buộc chuỗi encoded phải giống hệt một biểu diễn văn bản.

Đối với test thực tế, quản lý phiên bản thư viện, cấu hình encoding và cách parser request tạo chuỗi trước khi gọi `escape_filter_chars` để tránh trường hợp test một code path nhưng production dùng đường khác.

## 11. Kiểm thử tích hợp: không chỉ test chuỗi filter

Kiểm thử tích hợp cần có directory giả lập hoặc directory test được cấp phép, với tập entry **có thể phân biệt kết quả mong đợi**.

### 11.1. Chuẩn bị fixture

Có thể tạo các entry thử:

~~~text
dn: uid=alice,ou=people,dc=example,dc=org
uid: alice
cn: Alice Example
objectClass: inetOrgPerson

dn: uid=bob,ou=people,dc=example,dc=org
uid: bob
cn: Bob Example
objectClass: inetOrgPerson
~~~

Đây là **minh họa dữ liệu LDIF**, không phải file LDIF hoàn chỉnh cho mọi server (có server yêu cầu thêm `sn` hoặc các objectClass/attribute bắt buộc). Cần tạo fixture hợp lệ theo schema của server test.

Một ca kiểm thử không cần user có uid `*`: input `*` phải **không trả về cả Alice và Bob**. Nếu directory cho phép lưu uid literal dấu sao, có thể tạo một entry riêng và kiểm tra rằng filter đã escape chỉ khớp entry đó.

### 11.2. Ma trận hành vi

| Input API | Điều kiểm tra tại LDAP sink | Kỳ vọng với fixture Alice/Bob |
| --- | --- | --- |
| `alice` | Filter equality trên uid | Chỉ Alice |
| `bob` | Filter equality trên uid | Chỉ Bob |
| `*` | Không phải presence `(uid=*)` | Không trả cả Alice và Bob |
| `a*b` | Không phải substring wildcard | Không vô tình khớp `alice` hoặc nhiều user khác |
| `(`, `)` | Parser không tách nhóm mới | 0 kết quả hoặc match literal nếu tồn tại |
| `\`, `\2a` | Không bị diễn giải thành escape do client điều khiển | 0 kết quả hoặc match literal |
| NUL | Bị từ chối theo contract hoặc escape `\00` | Không cắt chuỗi, không đổi filter |
| Chuỗi nhiều ký tự đặc biệt | Không thay scope/filter tree | Chỉ so khớp literal |
| Kiểu ngoài contract | Object, array, number | API trả lỗi input, không thực hiện LDAP search |
| Nhiều account có cùng thuộc tính tìm | Không tự lấy entry đầu tiên | Fail closed hoặc xử lý đa kết quả theo contract |

### 11.3. Quan sát hành vi chứ không chỉ status

Một test có giá trị nên xác minh:

1. **Filter thực tế** mà ứng dụng chuyển cho LDAP client.
2. **Search base, scope, attributes, size/time limits** có bị client thay đổi không.
3. **Tập entry trả về**, đặc biệt không bị mở rộng ngoài giá trị nguyên văn.
4. **Nhận dạng người dùng** sau tìm kiếm có khớp chính xác với ý định đăng nhập/tra cứu không.
5. **Mã lỗi và log** khi filter bị từ chối, hết thời gian hoặc không có kết quả.
6. **Authorization** của người gọi và quyền service account có giới hạn đúng không.

Một filter bị LDAP parser từ chối có thể chứng minh *có lỗi xử lý input*, nhưng chưa chứng minh hệ thống chống injection tốt. Mục tiêu là **giữ ngữ nghĩa truy vấn và phạm vi quyền**.

## 12. Test substring search: wildcard do ứng dụng tạo phải khác wildcard do người dùng nhập

Một tính năng “tìm người có uid chứa đoạn text” khác với “tìm uid bằng đúng text”. Với substring search, ứng dụng **chủ động** thêm dấu sao ở ngoài giá trị đã escape:

~~~python
from ldap3.utils.conv import escape_filter_chars

def build_uid_contains_filter(keyword: str) -> str:
    if not isinstance(keyword, str) or not (1 <= len(keyword) <= 64):
        raise ValueError("invalid keyword")

    encoded = escape_filter_chars(keyword)

    # Dấu * bên ngoài do ứng dụng chủ động thêm.
    # Dấu * bên trong keyword đã được escape thành \2a.
    return "(uid=*" + encoded + "*)"
~~~

Nếu input `a*b`:

~~~text
Input:    a*b
Filter:   (uid=*a\2ab*)
Ý nghĩa:  uid chứa chuỗi nguyên văn "a*b"
~~~

Nếu input `*`:

~~~text
Input:    *
Filter:   (uid=*\2a*)
Ý nghĩa:  uid có chứa dấu sao nguyên văn ở đâu đó
~~~

Khác biệt bảo mật:

- Dấu `*` ở ngoài là wildcard **do code định nghĩa**.
- Dấu `*` từ client đã được encode nên không thể làm rộng wildcard expression tùy ý.

Test nên bao gồm trường hợp giá trị nằm ở đầu/giữa/cuối, dấu sao nhập vào, dấu ngoặc, backslash và chuỗi Unicode. Với tìm kiếm quá rộng, cần thêm giới hạn độ dài, số kết quả, quota và kế hoạch index/scope phù hợp; escape đúng vẫn có thể cho một truy vấn tốn tài nguyên.

## 13. Test DN/RDN: đừng dùng filter escaping cho tên phân biệt

Một DN như:

~~~text
uid=alice,ou=people,dc=example,dc=org
~~~

có ngữ pháp **khác** search filter. Những ký tự quan trọng trong DN/RDN gồm dấu phẩy, dấu cộng, dấu nháy kép, backslash, dấu nhỏ hơn/lớn hơn, dấu chấm phẩy, NUL, khoảng trắng ở đầu/cuối giá trị và dấu `#` ở đầu theo RFC 4514.

Ví dụ khi tên RDN chứa dấu phẩy:

~~~text
Giá trị uid nguyên văn:   alice,bob
RDN được escape:          uid=alice\,bob
~~~

Nếu ghép raw `uid=alice,bob`, phần dấu phẩy có thể bị hiểu như dấu phân cách RDN. Đây không phải kiểu lỗi giống `(uid=*)`, vì hai đầu vào đi vào **hai parser khác nhau**.

Trong Python `ldap3`:

~~~python
from ldap3.utils.dn import escape_rdn

def build_user_dn(uid: str) -> str:
    if not isinstance(uid, str) or not (1 <= len(uid) <= 128):
        raise ValueError("invalid uid")

    return (
        "uid=" + escape_rdn(uid) +
        ",ou=people,dc=example,dc=org"
    )
~~~

Khi thực tế cần bind user, các thư viện thường cung cấp API xử lý DN hoặc chọn entry từ kết quả search; nên sử dụng những API đã được kiểm chứng theo contract. Ví dụ trên chỉ minh họa **escape một giá trị RDN**, không chứng minh một người dùng có quyền bind thành bất kỳ DN nào.

### Ma trận test DN/RDN

| Input RDN | Điều cần test | Không được xảy ra |
| --- | --- | --- |
| `alice,bob` | Dấu phẩy được escape | Bị tách thành RDN mới |
| `alice+bob` | Dấu cộng được xử lý theo DN | Bị hiểu thành multi-valued RDN ngoài ý định |
| ` alice` | Dấu cách ở đầu được xử lý | Bị thay đổi định danh do trim tùy tiện |
| `alice ` | Dấu cách cuối được xử lý | Bị gộp với định danh khác |
| `#alice` | Dấu `#` ở đầu được xử lý | Bị hiểu nhầm thành hexstring |
| `alice\bob` | Backslash được escape | Tạo escape ngoài ý định |
| Ký tự Unicode | Giữ nguyên giá trị DN hợp lệ | Hỏng encoding hoặc đổi định danh |
| Ký tự NUL | Từ chối hoặc xử lý theo encoder chuẩn | Chuỗi bị cắt hoặc parser lệch |

Test DN nên có **round-trip** nếu thư viện hỗ trợ: encode RDN → parse DN → xác nhận giá trị thuộc tính ban đầu và số lượng RDN/AVA không đổi. Đừng dùng `escape_filter_chars` để xử lý DN.

## 14. Unicode, UTF-8 và ký tự không hợp lệ

LDAP filter string theo RFC 4515 là một biểu diễn của filter, thường dùng **UTF-8**. Dữ liệu tiếng Việt, ký tự tổ hợp, emoji hoặc tên người quốc tế có thể được lưu hợp lệ trong directory theo schema tương ứng.

Ba điều cần tách:

1. **Encoding:** chuỗi có thể được chuyển thành UTF-8 hợp lệ hay không?
2. **Normalization:** các chuỗi nhìn giống nhau có được coi là bằng nhau theo chính sách ứng dụng/directory không?
3. **Matching rule:** directory so sánh thuộc tính theo quy tắc nào, có phân biệt hoa/thường hoặc dạng Unicode không?

Không tự khẳng định `Nguyễn` ở hai biểu diễn Unicode khác nhau sẽ được LDAP server coi là cùng giá trị. Điều đó phụ thuộc matching rule, cấu hình và cách ứng dụng chuẩn hóa. Khi thiết kế test, ghi rõ input/byte và expected behavior.

### Bộ trường hợp Unicode nên có

- Chuỗi tiếng Việt có dấu và ký tự Unicode thông dụng.
- Một ký tự có thể biểu diễn theo dạng composed/decomposed.
- Emoji hoặc ký tự ngoài BMP nếu schema thuộc tính chấp nhận.
- Khoảng trắng ở đầu/cuối và khoảng trắng Unicode theo contract.
- Chuỗi chứa ký tự điều khiển bị cấm theo nghiệp vụ.
- Chuỗi có unpaired UTF-16 surrogate trong môi trường JavaScript, nếu đầu vào có thể tồn tại trước bước UTF-8 encode.
- Dữ liệu byte UTF-8 không hợp lệ từ hệ thống import.

**Cách xử lý:** xác định rõ nơi parse và decode, từ chối chuỗi không hợp lệ hoặc chuẩn hóa một cách có chủ đích **trước khi tạo filter**. Đừng để một tầng validate dạng chuỗi A còn thư viện LDAP thực thi dạng chuỗi B sau khi đã decode/normalize khác.

### Lưu ý NUL

Ký tự NUL phải có dạng `\00` trong filter assertion value nếu được biểu diễn ở ngữ pháp RFC 4515. Tuy nhiên, đối với `uid` hoặc username, phần lớn sản phẩm có thể chọn **từ chối NUL ngay ở validation**, vì nó không thuộc hợp đồng tên người dùng. Unit test encoder vẫn nên xác nhận xử lý NUL đúng trong trường hợp dữ liệu loại khác cần giữ nguyên.

## 15. Double decoding, escape sequence và canonicalization

Một chuỗi có thể trải qua nhiều lớp:

~~~text
HTTP bytes
  → URL decoding hoặc JSON parsing
  → Validation
  → Normalization theo nghiệp vụ
  → LDAP filter escaping
  → LDAP client
  → LDAP server/parser
~~~

Nếu một tầng validate input **trước** khi giải mã URL, còn tầng sau lại giải mã thêm lần nữa, dữ liệu thực tế đưa vào LDAP có thể khác giá trị đã được kiểm tra.

Ví dụ minh họa:

~~~text
Raw HTTP representation:   %2A
Sau URL decoding:          *
Sau filter escaping:       \2a
Đưa vào LDAP filter:       (uid=\2a)
~~~

Nếu ứng dụng escape trước khi decode một lần nữa, dấu sao có thể xuất hiện **sau** bước escaping. Vì vậy cần kiểm thử **toàn bộ đường request** chứ không chỉ encoder function.

Các ca cần có:

- Giá trị `*` gửi trực tiếp.
- Dấu sao được URL-encode trong query parameter rồi đi qua parser chuẩn.
- Chuỗi có backslash và chữ số hex, ví dụ văn bản `\2a`.
- Chuỗi tương tự escape sequence nhưng bị thiếu chữ số hex hoặc có ký tự lạ.
- Dữ liệu gửi bằng JSON so với URL query/form, nếu API chấp nhận cả hai.
- Unicode composed/decomposed sau normalization theo hợp đồng.

**Không áp dụng “decode lặp đến khi hết mã hóa”.** Ứng dụng cần định nghĩa rõ mỗi lớp decode và chỉ escape **một lần tại sink** theo giá trị cuối cùng.

## 16. Test filter structure: tên thuộc tính và operator không được đến từ client

Escaping đúng **giá trị** không tự ngăn việc client đổi tên thuộc tính hoặc toán tử.

Anti-pattern:

~~~js
function unsafeAdvancedSearch(filter) {
  return "(" + filter.attribute + "=" +
    escapeFilterAssertionValue(filter.value) + ")";
}
~~~

Dù `value` được escape, `attribute` có thể là một thuộc tính ngoài chức năng hoặc chứa cú pháp không mong muốn. Không nên giao cho client một ngôn ngữ filter tùy ý chỉ vì ứng dụng đã bảo vệ phần value.

### Thiết kế allowlist

~~~js
const ATTRIBUTES = Object.freeze({
  username: "uid",
  email: "mail",
  displayName: "cn"
});

function buildAttributeEqualsFilter(field, value) {
  if (typeof field !== "string" ||
      !Object.hasOwn(ATTRIBUTES, field)) {
    throw new Error("Unsupported LDAP field");
  }

  if (typeof value !== "string" ||
      value.length < 1 || value.length > 254) {
    throw new Error("Invalid LDAP value");
  }

  return "(" + ATTRIBUTES[field] + "=" +
    escapeFilterAssertionValue(value) + ")";
}
~~~

Ở đây:

- Client chỉ chọn một **khóa nghiệp vụ** trong allowlist.
- Tên thuộc tính thực trong LDAP do server xác định.
- Toán tử **equality** cố định; nếu muốn `contains` hoặc `startsWith` phải định nghĩa nhánh riêng.
- Dữ liệu được escape đúng filter assertion context.
- Base DN, scope, attributes trả về và quyền tra cứu vẫn phải kiểm tra riêng.

Đặc biệt, **không cho một field như `userPassword` hoặc thuộc tính bí mật vào allowlist** chỉ vì LDAP schema có thuộc tính đó. Allowed search fields, returned attributes và quyền đọc phải được đánh giá độc lập.

## 17. Test base DN, scope và returned attributes

Một filter đã escape đúng vẫn có thể truy vấn ngoài phạm vi nếu các tham số khác chịu input không tin cậy.

| Tham số | Anti-pattern | Test cần có |
| --- | --- | --- |
| Search base | Client gửi bất kỳ DN để làm base | Không thể vượt khỏi subtree đã định nghĩa |
| Search scope | Client đổi `BASE` thành `SUBTREE` tùy ý | Scope đúng từng chức năng |
| Returned attributes | Client yêu cầu `*`, `+` hoặc thuộc tính nội bộ | Danh sách trả về theo allowlist/permission |
| Filter name/operator | Client gửi raw filter expression | Chỉ hỗ trợ trường/toán tử đã định nghĩa |
| Size/time limit | Client đặt giới hạn rất cao hoặc vô hạn | Server giữ ngưỡng giới hạn hữu hạn |
| Service bind account | Tài khoản LDAP có quyền đọc quá rộng | Least privilege và kiểm tra theo môi trường |
| Referral behavior | Follow referral ngoài phạm vi tin cậy | Chính sách referral/TLS/host đã xác định |

Các test này không thay test special characters; chúng bảo đảm cùng một input không thể làm **truy vấn mở rộng phạm vi** qua những kênh khác ngoài `search_filter`.

Một test tích hợp hữu ích: giữ `uid = "alice"` nhưng cố thay base DN hoặc attribute list ở request. API phải bỏ qua/từ chối trường ngoài hợp đồng, không chuyển thẳng sang thư viện LDAP.

## 18. Liên quan tới đăng nhập và authorization

LDAP injection đặc biệt đáng chú ý khi một ứng dụng dùng LDAP để **tìm danh tính** trước khi kiểm tra mật khẩu hoặc xác nhận quyền.

Dạng luồng sai phổ biến:

~~~text
username từ form
  → ghép vào search filter
  → filter quá rộng, trả nhiều entry
  → ứng dụng lấy entry đầu tiên
  → dùng DN tìm được làm danh tính
  → tạo session hoặc áp quyền sai
~~~

**Điểm cần kiểm thử:** một filter chứa dấu sao hoặc ký tự đặc biệt có làm kết quả từ **1 người dự định** biến thành **nhiều người** không, và ứng dụng có đang chọn entry đầu tiên mà không kiểm tra tính duy nhất không?

Các yêu cầu phòng vệ:

1. Escape username như filter value, hoặc dùng API thư viện xây filter an toàn.
2. Giới hạn base/scope và số entry trả về; nếu kết quả không chính xác một entry theo chính sách thì **fail closed**.
3. Không coi tìm thấy một entry là bằng chứng người nhập đã xác thực. Phải có cơ chế **kiểm tra credential** phù hợp.
4. Không bind theo user DN với mật khẩu rỗng nếu server có thể hiểu thành anonymous/unauthenticated bind theo cấu hình; ứng dụng nên chủ động từ chối input credential rỗng và kiểm tra trạng thái xác thực.
5. Sau xác thực, quyền ứng dụng vẫn cần tính theo principal/nhóm và chính sách tin cậy; không chỉ dựa vào input form.
6. Không phát hành session có đặc quyền nếu directory search trả nhiều match, có lỗi parser, referral ngoài dự kiến hoặc lỗi máy chủ.

Một lỗi **IDOR/authorization failure** vẫn có thể xảy ra khi filter được escape đúng nhưng API cho người dùng tra cứu thuộc tính mật của một tài khoản khác. Đây là **một loại lỗi khác** với injection và cần test riêng.

## 19. Second-order LDAP injection: dữ liệu lưu rồi mới bị diễn giải

Một đường tấn công có thể kéo dài qua database, cache, queue hoặc import:

~~~text
Người dùng nhập tên thuộc tính/username
  → ứng dụng lưu như string vào database bằng SQL parameter
  → job nền đọc giá trị đã lưu
  → job ghép giá trị vào LDAP search filter
  → LDAP parser diễn giải ký tự thành cú pháp
~~~

Dù lần **lưu SQL** đã an toàn, lần **tạo LDAP filter** vẫn có thể bị injection. Đây là rủi ro **second-order injection** do một giá trị được diễn giải trong ngữ cảnh mới.

Test nên có ít nhất hai đường:

- **Direct input:** gọi API với giá trị có ký tự đặc biệt rồi quan sát filter.
- **Stored input:** lưu giá trị bằng luồng hợp lệ, chạy worker/scheduler/đồng bộ dữ liệu, quan sát filter thực sự được tạo.

Đừng coi dữ liệu từ admin, bảng cấu hình, dịch vụ đối tác hoặc file import là “safe LDAP syntax” chỉ vì nó đã đi qua một nguồn nội bộ.

## 20. Giới hạn tài nguyên và lỗi từ LDAP server

Ngay cả khi escaped đúng, truy vấn vẫn có thể bị lạm dụng:

- Substring search dạng rộng có thể tốn tài nguyên.
- Search base rộng và `SUBTREE` có thể trả nhiều entry.
- Filter phức tạp nhiều nhánh `OR` do nghiệp vụ cho phép có thể ảnh hưởng hiệu năng.
- Nhiều request tìm kiếm đồng thời có thể gây quá tải directory.
- Kết quả có thể bị giới hạn phía server, trả partial response hoặc referral; ứng dụng phải xử lý đúng.

Định hướng phòng vệ:

- Giới hạn độ dài input, số filter, số kết quả và thời gian truy vấn.
- Ưu tiên exact match cho chức năng định danh/đăng nhập; không dùng contains search để xác thực.
- Thu hẹp base DN, scope và returned attributes.
- Áp rate limit và quota theo người dùng/ứng dụng.
- Không retry vô hạn khi directory trả lỗi.
- Bảo vệ giao tiếp LDAP bằng transport phù hợp, ví dụ TLS theo chính sách môi trường.
- Không ghi credential, toàn bộ DN nhạy cảm hoặc payload chứa PII vào log một cách không cần thiết.

Các giới hạn này **bổ trợ** cho filter escaping. Không có giới hạn độ dài nào tự bảo đảm một filter được xây bằng string concatenation là an toàn.

## 21. Review code và điểm dễ kiểm thử sai

### 21.1. Dấu hiệu cần tìm trong code

| Mẫu code | Vì sao cần review? |
| --- | --- |
| `"(" + attr + "=" + input + ")"` | Nối trực tiếp field và value vào filter |
| `"(&(uid=" + username + ")...)"` | Username có thể chứa wildcard/ngoặc |
| `searchFilter = request.filter` | Client điều khiển cả ngôn ngữ filter |
| `baseDn = req.query.base` | Client chọn search subtree tùy ý |
| `userDn = "uid=" + input + ",..."` | Dựng DN mà không escape RDN |
| `escapeHtml(input)` trước `ldap.search` | Dùng encoding sai ngữ cảnh |
| `sanitizeSql(input)` cho LDAP | SQL escaping không đồng nghĩa LDAP escaping |
| Chỉ kiểm tra input bằng regex blacklist | Không chứng minh cấu trúc filter không đổi |
| `conn.entries[0]` cho login flow | Có thể chọn nhầm danh tính khi filter quá rộng |
| Filter từ dữ liệu trong DB/queue | Cần phòng vệ second-order injection |

### 21.2. Một bộ test chưa đủ khi nào?

- **Chỉ test encoder**: chưa biết endpoint thật có gọi encoder đúng không.
- **Chỉ test 200/404/500**: chưa biết kết quả bị mở rộng hoặc chọn nhầm account không.
- **Chỉ test dấu nháy đơn**: bỏ qua `*`, `(`, `)`, backslash và NUL.
- **Chỉ test tìm user không tồn tại**: thiếu fixture phân biệt presence/substring search.
- **Chỉ test với admin LDAP account**: có thể bỏ qua rủi ro quyền quá rộng.
- **Chỉ test tìm kiếm**: không kiểm tra luồng bind credential hoặc role mapping sau search.
- **Chỉ test ASCII**: bỏ qua lỗi Unicode/UTF-8, canonicalization và chuyển đổi kiểu.
- **Chỉ test dữ liệu trực tiếp**: bỏ qua job dùng dữ liệu lưu trước đó.

## 22. Kế hoạch test theo tầng

Một quy trình test hiệu quả có thể gồm:

~~~mermaid
flowchart LR
    U["Unit tests\nRFC 4515 vectors"] --> B["Builder tests\nFilter structure cố định"]
    B --> I["Integration tests\nLDAP fixture + search semantics"]
    I --> A["Auth tests\nDanh tính, scope, quyền"]
    A --> E["End-to-end\nHTTP decode → LDAP"]
    E --> R["Regression\nNguồn lưu + job nền"]
~~~

**Tầng 1 — Unit tests:** xác minh `*`, `(`, `)`, `\`, NUL và chuỗi kết hợp được escape đúng, không làm hỏng dữ liệu bình thường.

**Tầng 2 — Filter-builder tests:** xác minh tên thuộc tính, toán tử, dấu ngoặc cấu trúc, base và scope đến từ cấu hình server. Input phải chỉ nằm trong assertion value.

**Tầng 3 — Integration tests:** dùng fixture ít nhất hai user để phát hiện trường hợp wildcard mở rộng kết quả; kiểm tra exact match, substring search, Unicode và xử lý entry count.

**Tầng 4 — Authentication/authorization tests:** kiểm tra không đăng nhập nhầm user, không anonymous bind ngoài ý muốn, không đọc thuộc tính nhạy cảm của người khác.

**Tầng 5 — End-to-end tests:** gửi HTTP/JSON/query thật để xác nhận decoding, validation và escaping diễn ra đúng thứ tự trước LDAP client.

**Tầng 6 — Regression tests:** lưu dữ liệu rồi sử dụng lại qua job/queue/worker; mọi lần tạo filter đều escape ở sink mới.

Mỗi tầng chứng minh một thuộc tính khác nhau. Một unit test pass không thay thế được test quyền và test kết quả trả về.

## 23. Tình huống thực hành

**Tình huống A — Người dùng nhập dấu sao.** Endpoint đăng nhập xây filter `(uid=*)` và nhận nhiều entry rồi chọn entry đầu tiên. Có vấn đề gì?

**Phân tích:** `*` từ input đã trở thành **presence filter**, không còn là uid literal. Cần escape thành `\2a`, kiểm tra số kết quả đúng chính sách và không coi việc tìm entry là xác thực.

**Tình huống B — Đã escape dấu ngoặc nhưng không escape backslash.** Hàm sanitizer chỉ xử lý `(`, `)` và `*`. Input chứa văn bản `\2a`. Còn nguy cơ?

**Phân tích:** Có. Dấu `\` có vai trò bắt đầu escape sequence. Thiếu xử lý backslash có thể làm parser hiểu lại dữ liệu; RFC 4515 yêu cầu `\5c` để biểu diễn backslash nguyên văn.

**Tình huống C — Dùng filter escape để dựng DN.** Ứng dụng muốn tạo `uid=alice,bob,ou=people,...` từ username `alice,bob`, nhưng chỉ gọi hàm filter escaping. Đã đủ?

**Phân tích:** Không. Dấu phẩy có vai trò phân tách DN/RDN theo RFC 4514. Cần escape **RDN** đúng ngữ pháp và kiểm tra mô hình định danh/quyền riêng.

**Tình huống D — Tìm chuỗi con.** API tạo `(cn=* + escapedKeyword + *)`; người dùng nhập `*`, output là `(cn=*\2a*)`. Điều này có đúng ý định không?

**Phân tích:** Nếu nghiệp vụ là “cn chứa ký tự dấu sao nguyên văn”, đúng. Hai wildcard bao ngoài là do ứng dụng chủ động, dấu sao từ input là literal.

**Tình huống E — Unicode có hai biểu diễn.** User A có tên được lưu dưới một dạng Unicode, ứng dụng nhận dạng khác rồi kiểm tra mà không có quy tắc normalization. Đây có phải injection?

**Phân tích:** Không nhất thiết. Có thể là lỗi so khớp/chuẩn hóa danh tính. Cần test theo matching rule và contract; không tự quy kết thành injection khi cấu trúc filter vẫn được giữ.

**Tình huống F — Search đã escape nhưng base DN lấy từ client.** Filter `(uid=\2a)` an toàn về cú pháp, nhưng user có thể đổi base DN sang nhánh quản trị. Kết luận?

**Phân tích:** Filter escaping đúng nhưng **phạm vi tra cứu** chưa được kiểm soát. Base DN/scope và quyền service account phải đến từ chính sách server.

**Tình huống G — NUL trong username.** Unit test xác nhận encoder biến NUL thành `\00`, nhưng API yêu cầu username không chứa control characters. Có cần chấp nhận input NUL?

**Phân tích:** Không. Test encoder và validation nghiệp vụ là hai tầng độc lập. API có thể từ chối NUL trước khi tìm kiếm, đồng thời bộ encoder vẫn phải xử lý đúng nếu một tính năng khác cho phép dữ liệu phù hợp.

**Tình huống H — Đã dùng SQL parameters để lưu username.** Đêm hôm sau worker lấy username ra và ghép vào LDAP filter. Còn nguy cơ không?

**Phân tích:** Có. An toàn khi lưu SQL không bảo đảm an toàn khi dùng lại ở LDAP. Worker cần escape assertion value tại chính LDAP sink.

## 24. Checklist kiểm thử LDAP special characters

- [ ] Đã xác định **LDAP filter** hay **DN/RDN** là ngữ cảnh xử lý; không dùng sai encoder.
- [ ] Đã test năm ký tự/filter octet bắt buộc: **`*`, `(`, `)`, `\`, NUL** theo RFC 4515.
- [ ] Input `*` **không biến** equality match thành presence hoặc substring wildcard ngoài ý định.
- [ ] Input gồm nhiều ký tự đặc biệt như `a*(b)\c` được bảo toàn như một giá trị nguyên văn.
- [ ] Input văn bản `\2a` được xử lý như backslash + hai ký tự, không tự giải mã thành dấu sao.
- [ ] Các ký tự bình thường, dấu tiếng Việt và Unicode được bảo toàn theo encoding/matching rule.
- [ ] Chuỗi rỗng, control characters, input sai kiểu và quá dài có hành vi rõ theo contract.
- [ ] Encoding/decoding/normalization diễn ra theo một quy tắc nhất quán; không decode thêm sau khi escape.
- [ ] Với substring search, wildcard **do ứng dụng tạo** tách biệt wildcard người dùng nhập.
- [ ] RDN có test riêng cho dấu phẩy, cộng, nháy, backslash, khoảng trắng biên và `#` ở đầu.
- [ ] Tên thuộc tính và toán tử đến từ **allowlist server**, không từ raw filter client.
- [ ] Base DN, scope, returned attributes, referral policy và giới hạn kết quả không bị input tùy ý thay đổi.
- [ ] LDAP lookup trong luồng đăng nhập không tự lấy entry đầu tiên khi có nhiều match; credential và kết quả bind được kiểm tra đúng.
- [ ] Service account/role có quyền tối thiểu; hệ thống không tự nâng một kết quả tìm thấy thành quyền truy cập.
- [ ] Test tích hợp có ít nhất hai user để phát hiện query bị mở rộng.
- [ ] Test end-to-end có payload sau HTTP URL decoding và JSON parsing; test job dùng dữ liệu đã lưu.
- [ ] Lỗi và log được xử lý an toàn, không lộ credential hoặc dữ liệu cá nhân không cần thiết.
- [ ] Kiểm thử được chạy trong directory/môi trường **được cấp phép**, không thử tài khoản thực hoặc hệ thống bên ngoài tùy tiện.

## 25. Ghi nhớ

- **Test LDAP special characters** phải kiểm tra **ngữ nghĩa truy vấn**, không chỉ kiểm tra filter có parse được hay không.
- Với **LDAP search filter assertion value** theo RFC 4515, ký tự bắt buộc xử lý đặc biệt gồm `*`, `(`, `)`, `\`, `)` và NUL; ví dụ `* → \2a`, `\ → \5c`.
- **LDAP DN/RDN** theo RFC 4514 có ngữ pháp escape khác. Không dùng filter escaping để xây DN.
- Ưu tiên **API thư viện đã kiểm chứng** cho escaping; nếu tự viết mã, phải có test vectors đầy đủ và xác minh Unicode/encoding tại sink.
- Escaping bảo vệ **giá trị**; allowlist bảo vệ **tên thuộc tính, toán tử và cấu trúc filter**; authorization bảo vệ **quyền người gọi**.
- Một lookup an toàn cần kiểm tra số lượng entry, đúng danh tính, scope, quyền và giới hạn tài nguyên; **tìm thấy entry không tự chứng minh đã xác thực người dùng**.
- Dữ liệu từ database, queue, file hay AI vẫn phải được xử lý như dữ liệu không tin cậy khi tạo LDAP filter ở lần sử dụng tiếp theo.
