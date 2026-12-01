# Backtracking control trong Regex: Kiểm soát đường thử để phòng chống ReDoS

## 1. Backtracking control là gì?

**Backtracking control** là tập hợp các kỹ thuật giới hạn, loại bỏ hoặc kiểm soát số **đường thử** mà regex engine có thể phải khám phá khi khớp một mẫu với dữ liệu. Biện pháp có thể nằm ngay trong **cấu trúc pattern**, cú pháp của engine như *atomic groups* và *possessive quantifiers*, việc dùng **non-backtracking engine**, hoặc giới hạn tài nguyên của tiến trình xử lý.

Trong nhiều regex engines, một pattern ngắn và hợp lệ có thể tiêu tốn thời gian rất lớn với một số đầu vào nhất định. Nếu người dùng hoặc đối tác có thể cung cấp input kích hoạt hành vi ấy, dịch vụ có thể gặp **Regular Expression Denial of Service (ReDoS)**: CPU bị chiếm dụng, hàng đợi kéo dài, request timeout hoặc worker không còn phục vụ được yêu cầu khác.

Đây là bài **“Backtracking control”** thuộc chương **Regex và ReDoS** trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu injection khi dữ liệu chưa tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi, bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

**ReDoS không nhất thiết là code injection:** input không cần chạy một dòng mã tùy ý; nó có thể **điều khiển chi phí xử lý của regex interpreter** tới mức phá vỡ tính sẵn sàng.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích backtracking, catastrophic backtracking và near-miss inputs.
2. Nhận ra **nested quantifiers, overlapping alternations, adjacent ambiguous repeats**, backreferences và retry khi search.
3. Phân biệt **đổi thuật toán tìm kiếm** với **đổi tập chuỗi được chấp nhận**.
4. Áp dụng **structural simplification**, atomic groups và possessive quantifiers khi phù hợp.
5. Chọn đúng công cụ theo Python, Java, JavaScript, .NET và linear-time regex engines.
6. Thiết kế input caps, timeout, worker isolation và response policy.
7. Kiểm thử worst-case một cách an toàn, không thực thi regex nguy hiểm trên chuỗi rất dài.
8. Review code để tránh ReDoS trong validators, log parsing, search và các endpoints có input chưa tin cậy.

## 2. Backtracking engine khác non-backtracking engine

| Cơ chế | Cách tiếp cận | Ý nghĩa |
| --- | --- | --- |
| **Backtracking regex VM** | Thử một lựa chọn; khi thất bại có thể quay lại để thử nhánh khác. | Với pattern mơ hồ, số lựa chọn có thể rất lớn. |
| **Automata simulation / non-backtracking** | Theo dõi trạng thái theo thuật toán tránh thử lại nhiều đường tuần tự, trong tập tính năng hỗ trợ. | Có thể đem lại cam kết hoặc thiết kế thời gian tuyến tính theo chiều dài input. |

Không nên đánh đồng thuật ngữ **NFA** với **backtracking**: nhiều thuật toán mô phỏng NFA theo trạng thái không có tính chất thời gian giống một backtracking VM.

Các engine/khả năng thường gặp:

- **JavaScript RegExp:** thường có hành vi backtracking, có tối ưu hóa tùy engine; không mặc định có per-match timeout chuẩn.
- **Python `re`:** backtracking engine; từ **Python 3.11** hỗ trợ atomic groups và possessive quantifiers.
- **Java `Pattern`:** hỗ trợ atomic groups và possessive quantifiers; không có tham số per-match timeout chuẩn trong API này.
- **.NET `Regex`:** hỗ trợ atomic groups, match timeout và `RegexOptions.NonBacktracking` trong những phiên bản/feature phù hợp.
- **PCRE/PCRE2:** hỗ trợ cú pháp atomic/possessive và các giới hạn xử lý qua API/config tương ứng; không có bảo đảm tuyến tính cho mọi pattern.
- **RE2 và các engine tuyến tính:** tránh những features khó duy trì bảo đảm tuyến tính, ví dụ backreferences, nhưng có khác biệt syntax/tính năng.

**Không thể khẳng định một regex O(n) chỉ vì pattern trông đơn giản.** Cần biết engine, version, flags, cách gọi search/fullmatch và ngữ cảnh input.

### 2.1. Regex engine có thể tối ưu hóa, nhưng optimization không phải hợp đồng

Một engine có thể phát hiện trường hợp lặp đặc biệt và tránh thử nhiều đường; engine/version khác có thể không. Một lần benchmark nhanh **không chứng minh worst-case an toàn**. Nên sử dụng cấu trúc ít mơ hồ và engine có đặc tính chi phí phù hợp ngay từ thiết kế.

## 3. Catastrophic backtracking hình thành thế nào?

Xét regex minh họa:

~~~regex
^(a+)+$
~~~

Nó gồm hai lượng từ lồng nhau: `a+` và nhóm `(a+)+`. Với chuỗi gồm nhiều `a`, engine có thể phân chia theo nhiều cách:

~~~text
aaaa
[aaaa]
[a][aaa]
[aa][aa]
[aaa][a]
[a][a][aa]
[a][aa][a]
...
~~~

Nếu input là `aaaa!`, ký tự `!` làm toàn bộ pattern thất bại. Một backtracking engine có thể quay lại thử các cách chia ký tự `a` trước khi kết luận không khớp.

Một chuỗi \(n\) chữ `a` có \(2^{n-1}\) cách phân chia thành các nhóm liên tiếp không rỗng. **Đó là kích thước không gian lựa chọn minh họa**, không phải số bước thực tế của mọi engine. Trong một số engines, việc khám phá nhiều đường thất bại có thể gây **thời gian tăng theo cấp số mũ**.

### 3.1. Near-miss thường nguy hiểm hơn input hợp lệ

- `aaaa` thường khớp trên đường thử đầu.
- `aaaa!` thất bại **sau một tiền tố dài gần như hợp lệ**.
- Để chứng minh thất bại, engine có thể thử lại nhiều cách phân chia.

Bởi vậy, test chỉ với input hợp lệ không đủ. Cần các **negative near-miss test cases**, nhưng giới hạn rất ngắn khi chưa biết mức độ phức tạp của pattern.

### 3.2. Exponential và polynomial đều cần quan tâm

| Chi phí ví dụ | Hành vi khi input tăng | Hậu quả |
| --- | --- | --- |
| O(n) | Tăng xấp xỉ theo chiều dài. | Dễ budget hơn, vẫn cần giới hạn request. |
| O(n²), O(n³) | Một input dài gấp đôi có thể làm tăng việc xử lý nhiều lần. | Đe dọa latency và throughput. |
| O(2^n) | Không gian tìm kiếm bùng nổ theo chiều dài. | Input tương đối ngắn cũng có thể gây DoS. |

Số mũ và hệ số **phụ thuộc pattern/engine/cách gọi**; không gán Big-O cố định cho mọi pattern chỉ dựa vào hình dạng.

## 4. Nhận diện những cấu trúc đáng nghi

| Dạng | Ví dụ | Vì sao cần review? |
| --- | --- | --- |
| Nested quantifiers | `(a+)+` | Nhiều cách chia đoạn giữa inner/outer repeat. |
| Nested stars | `(a*)*` | Còn có lựa chọn khớp rỗng trong vòng lặp. |
| Overlapping alternation | `(a|aa)+` | Các nhánh cùng tiêu thụ tiền tố giống nhau. |
| Repeated wildcard | `(.*a)+` | `.*` có thể điều chỉnh ranh giới theo nhiều cách. |
| Adjacent repeats | `a*a*b` | Hai đoạn lặp đều có thể tiêu thụ chữ `a`. |
| Optional repeated group | `(a?)+` | Nhóm lặp có thể khớp rỗng. |
| Backreferences | `(.+)\1` | Tính năng làm complexity khó giới hạn theo mô hình regex tuyến tính. |
| Lookarounds lồng phức tạp | Nested lookahead/repeat | Có thể tạo nhiều lần kiểm tra phụ thuộc engine. |
| Unanchored search | Regex thử tại nhiều offset | Có thể tăng chi phí ngay cả khi mỗi lần thử khá đơn giản. |

**Đây là tín hiệu để phân tích, không phải bản án:** không phải mọi pattern trong bảng đều gây ReDoS trên mọi engine hoặc mọi input.

### 4.1. Overlapping alternation và false branch

~~~regex
^(a|aa)+$
~~~

Một chuỗi nhiều chữ `a` theo sau `!` có thể khiến engine thử:

~~~text
[a][a][a][a] ...
[aa][a][a] ...
[a][aa][a] ...
...
~~~

Nếu mục đích chỉ là chấp nhận **một hoặc nhiều chữ a**, pattern sau có cùng tập giá trị khớp toàn bộ nhưng không cần phân nhánh:

~~~regex
^a+$
~~~

### 4.2. Nhóm có thể khớp rỗng

~~~regex
^(a?)+$
~~~

Thành phần `a?` có thể khớp **0 ký tự**. Lặp một nhóm có thể khớp rỗng đòi hỏi engine tránh zero-length infinite loops và có thể tạo các đường thử thừa. Cố gắng **không đặt repetition quanh một thành phần có thể khớp rỗng** nếu không cần.

### 4.3. Sắp xếp alternatives không tự giải quyết worst-case

Đặt nhánh “hay gặp nhất” lên trước có thể cải thiện thời gian trung bình, nhưng **không xóa sự mơ hồ**. Một input thất bại muộn vẫn có thể buộc thử các nhánh còn lại.

## 5. Ưu tiên sửa cấu trúc thay vì thêm một cú pháp tối ưu

Cách hiệu quả nhất thường là **giảm số lựa chọn không cần thiết trong pattern**.

### 5.1. Bỏ nested repetition dư thừa

~~~regex
# Dễ có nhiều cách phân chia:
^(a+)+$

# Nếu chỉ chấp nhận một hoặc nhiều chữ a:
^a+$
~~~

Hai pattern có thể chấp nhận cùng tập string trong **full-match context**, nhưng capturing groups/match metadata có thể khác. Nếu code đọc captures, phải test kết quả từng nhóm sau khi sửa.

### 5.2. Bỏ alternation chồng lấn khi cùng ngôn ngữ

~~~regex
# Có những cách tách token khác nhau:
^(?:a|aa)+$

# Tương đương về tập chuỗi chấp nhận:
^a+$
~~~

Nếu hai nhánh đại diện cho **hai token có ngữ nghĩa khác nhau**, không bỏ nhánh chỉ để tăng tốc. Cần xác nhận hợp đồng và downstream behavior.

### 5.3. Viết grammar hẹp

Ví dụ identifier chỉ gồm ký tự ASCII chữ/số, underscore, hyphen, dài từ 1 đến 64:

~~~regex
[A-Za-z0-9_-]{1,64}
~~~

Dùng **full-match API**, thay vì một regex lớn nhận mọi thứ rồi cố loại trừ các ngoại lệ bằng lookarounds phức tạp.

### 5.4. Dùng parser dành riêng cho dữ liệu phức tạp

- URL → URL parser theo chuẩn và destination allowlist.
- JSON → JSON parser/schema.
- XML → XML parser/schema với XXE controls.
- IP → thư viện xử lý IP address.
- Date/time → parser theo format/timezone contract.
- E-mail → thư viện/validation phù hợp workflow thay regex khổng lồ.

Parser còn giúp kiểm tra **ngữ nghĩa** thay vì chỉ cú pháp, và không bắt regex tự xử lý một grammar quá phức tạp.

### 5.5. Đừng đổi semantics trong lúc sửa ReDoS

Sửa pattern có thể vô tình:

1. Cho phép input trước đây bị từ chối.
2. Từ chối input hợp lệ.
3. Đổi captures hoặc vị trí match.
4. Đổi Unicode/newline/flag semantics.
5. Đổi search thành full-match hoặc ngược lại.

Mỗi bản sửa nên có **positive/negative regression tests** và mô tả ngôn ngữ được chấp nhận.

## 6. Atomic groups: chốt những lựa chọn đã khớp

**Atomic group** thường có cú pháp:

~~~regex
(?>...)
~~~

Sau khi nhóm atomic khớp, engine **không quay vào những lựa chọn bên trong nhóm đó** nếu phần pattern phía sau thất bại. Nó làm giảm số nhánh có thể thử, nhưng **có thể thay đổi kết quả khớp**.

### 6.1. Ví dụ khác biệt về semantics

~~~regex
# Nhóm backtracking thông thường:
(a|ab)c

# Nhóm atomic:
(?>a|ab)c
~~~

Trên chuỗi `abc`:

1. Nhóm thường thử `a` rồi thấy `c` không khớp với `b`.
2. Nó quay lại, chọn `ab`, sau đó `c` khớp → thành công.
3. Nhóm atomic đã chốt `a` nên không thử `ab` → thất bại.

**Không thêm atomic group một cách máy móc** để “làm nhanh”: nó có thể thay đổi tập giá trị hợp lệ.

### 6.2. Minh họa atomic đối với nested repetition

~~~regex
# Có thể thử lại việc chia nhóm:
^(a+)+$

# Chốt phần a+ đã khớp ở mỗi nhóm:
^(?>a+)+$

# Nhưng trường hợp này viết đơn giản vẫn tốt hơn:
^a+$
~~~

Atomic group giúp **giới hạn vùng backtracking**, nhưng cấu trúc đơn giản tương đương thường dễ review hơn.

### 6.3. Atomic group không phải capturing group thông thường

Trong những engines hỗ trợ, `(?>...)` là nhóm điều khiển; nó không có semantics capturing giống `(...)`. Nếu code dùng `group(1)` hoặc capture indexes, kiểm tra numbering và values khi rewrite.

### 6.4. Khả năng hỗ trợ

- Java `Pattern`: hỗ trợ atomic groups.
- Python `re`: hỗ trợ từ **Python 3.11**.
- PCRE/PCRE2 và .NET backtracking regex: hỗ trợ trong API liên quan.
- JavaScript RegExp: **không mặc định `(?>...)` hoạt động ở mọi runtime**; kiểm tra engine/version và tiêu chuẩn tương ứng, ưu tiên rewrite hoặc engine phù hợp nếu cần tương thích rộng.

## 7. Possessive quantifiers: không trả lại ký tự đã ăn

Một số engines hỗ trợ lượng từ possessive:

| Greedy | Possessive | Ý nghĩa |
| --- | --- | --- |
| `a*` | `a*+` | Ăn 0 hoặc nhiều `a` rồi không trả lại. |
| `a+` | `a++` | Ăn 1 hoặc nhiều `a` rồi không trả lại. |
| `a?` | `a?+` | Ăn 0/1 `a` rồi không trả lại. |
| `a{m,n}` | `a{m,n}+` | Ăn trong khoảng và không giảm lại. |

### 7.1. So sánh greedy và possessive

~~~regex
# Greedy:
a*a

# Possessive:
a*+a
~~~

Trên `aaa`:

- `a*a` có thể ăn cả ba chữ, rồi **trả lại một chữ `a`** để phần cuối khớp → thành công.
- `a*+a` **không trả lại ký tự** nên thất bại.

**Thêm `+` có thể thay đổi ngôn ngữ được chấp nhận**.

### 7.2. Khi nào possessive phù hợp?

Nếu phần lặp tiêu thụ một tập ký tự **không giao** với ký tự mà phần tiếp theo cần, khả năng backtrack có thể là vô ích. Ví dụ cú pháp hỗ trợ trong Java/Python 3.11+/PCRE:

~~~regex
^[A-Za-z]++:[0-9]++$
~~~

Phần letters không thể ăn dấu `:`, phần digits không thể ăn ký tự ngoài số. Trong use case này, possessive có thể hợp lý. Tuy nhiên, nếu pattern vốn đã không có branching tốn kém, không nhất thiết cần possessive; ưu tiên **sự rõ ràng và kiểm thử**.

### 7.3. Mối liên hệ với atomic group

Trong nhiều engines, possessive quantifier `a++` có tác dụng chặn backtracking vào repeat tương tự `(?>a+)`. Tuy nhiên, capture/engine behavior phải được kiểm thử theo từng API; không mặc định mọi rewrite tương đương ở mọi khía cạnh.

## 8. Greedy, lazy, atomic, possessive khác nhau như thế nào?

| Kiểu | Ví dụ | Cơ chế | Bảo đảm cho toàn pattern? |
| --- | --- | --- | --- |
| Greedy | `a+` | Ưu tiên khớp nhiều, có thể trả lại. | Không. |
| Lazy | `a+?` | Ưu tiên khớp ít, có thể mở rộng. | Không. |
| Atomic | `(?>a+)` | Không quay lại lựa chọn bên trong nhóm đã chốt. | Không. |
| Possessive | `a++` | Không trả lại ký tự của lượng từ. | Không. |
| Structural rewrite | `(a+)+` → `a+` | Xóa ambiguity không cần thiết. | Cần xem toàn bộ pattern/API. |
| Non-backtracking engine | RE2 hoặc .NET NonBacktracking trong phạm vi hỗ trợ | Thay thuật toán matching. | Có thể có bảo đảm trong tập tính năng hỗ trợ. |
| Input cap | Giới hạn n | Giảm kích thước bài toán. | Không tự ngăn exponential CPU khi n vẫn lớn. |

### 8.1. Lazy không phải thuốc chữa ReDoS

~~~regex
^(.*?a)+$
~~~

`.*?` vẫn có thể thử nhiều cách mở rộng khi suffix thất bại. Giảm tham lam **không xóa không gian lựa chọn**. Cần phân tích tương tác giữa repeats, alternatives, suffix và engine.

### 8.2. Atomic ở sai vị trí không giải quyết vùng mơ hồ

Nếu vùng tạo chi phí lớn nằm trong một alternation khác, atomic hóa một nhóm không liên quan có thể không giúp worst-case. **Tìm nơi các nhánh trùng lặp và điều kiện thất bại muộn**, rồi sửa đúng vùng đó.

## 9. Tư duy phòng vệ theo luồng dữ liệu

~~~mermaid
flowchart TD
    A["Dữ liệu chưa tin cậy: URL, form, API, log, file"] --> B["Giới hạn bytes/ký tự, schema, normalization"]
    B --> C["Regex engine + pattern + flags + match API"]
    C --> D{"Pattern có đường thử mơ hồ?"}
    D -->|"Có"| E["Near-miss làm tăng backtracking"]
    E --> F["CPU/latency/worker queue tăng"]
    D -->|"Đã sửa cấu trúc"| G["Runtime dễ budget hơn"]
    C --> H["Engine tuyến tính trong tập hỗ trợ"]
    H --> G
    B --> I["Timeout / isolation / concurrency quotas"]
    F --> I
    I --> J["Giảm nguy cơ mất tính sẵn sàng"]
~~~

Một đánh giá ReDoS đầy đủ phải biết:

1. **Source:** ai kiểm soát input, chiều dài và tần suất gửi?
2. **Pattern:** người dùng có điều khiển pattern hay chỉ điều khiển input?
3. **Engine:** version, flags và cách engine xử lý backtracking?
4. **Invocation:** gọi `search`, `fullmatch`, `findall` hay `replace`? Có lặp lại trên nhiều record không?
5. **Containment:** input cap, match timeout, worker budget, queue limit?
6. **Business impact:** regex chạy ở API request thread, cron job, login middleware hay log processor?

**ReDoS là lỗi về chi phí của interpreter**, không nhất thiết cần payload chứa ký tự injection truyền thống.

## 10. Thiết kế validator dễ chứng minh thay vì regex khổng lồ

### 10.1. Định nghĩa đúng hợp đồng dữ liệu

Một trường "identifier" có thể yêu cầu:

~~~text
1–64 ký tự ASCII
A–Z, a–z, 0–9, underscore và hyphen
Không khoảng trắng hoặc newline
Phải khớp toàn bộ giá trị
~~~

Pattern cục bộ:

~~~regex
[A-Za-z0-9_-]{1,64}
~~~

Dùng full-match API, không chỉ kiểm tra substring. Một regex rất lớn gồm nhiều alternatives/backreferences không cần thiết có thể làm tăng bề mặt ReDoS và gây sai semantics.

### 10.2. Ưu tiên parser chuyên dụng

Nếu input là URL, JSON, XML, IP address hoặc date, hãy dùng **parser phù hợp** rồi validation field riêng. Regex có thể dùng cho những **ràng buộc nhỏ và rõ ràng**, không thay toàn bộ grammar parser.

### 10.3. Bỏ tính năng động không cần thiết

Một endpoint chỉ cho tìm theo "email" hoặc "orderId" không nên nhận **mẫu regex do client chọn** rồi chạy trực tiếp trên dataset. Thay vào đó, gửi enum filter:

~~~json
{
  "filter": "orderId",
  "query": "ORD-2026-001"
}
~~~

Backend map `filter` sang code và field đã được duyệt. Với những tính năng **regex search thật sự cần thiết**, chọn engine có giới hạn tính năng/chi phí phù hợp, giới hạn pattern/input/calls và quota theo user.

### 10.4. Phân tách validation khỏi authorization

Một giá trị đúng regex không đồng nghĩa được phép sử dụng: `orderId` đúng format vẫn có thể thuộc tenant khác. Các bước là **parse → validate shape → check actor/tenant/resource/action → use safe downstream API**.

## 11. Python 3.11+: ví dụ atomic và possessive

**Python `re` từ phiên bản 3.11** hỗ trợ atomic group `(?>...)` và possessive quantifiers như `a++`. Không dùng nguyên cú pháp này với Python 3.10 trở xuống.

### 11.1. Validator không có nested repeats

~~~python
import re

ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,64}")

def valid_id(value: str) -> bool:
    return (
        isinstance(value, str)
        and ID_PATTERN.fullmatch(value) is not None
    )

assert valid_id("user_2026")
assert not valid_id("user 2026")
assert not valid_id("user_2026\n")
~~~

`fullmatch` yêu cầu **toàn bộ string** phù hợp, không dùng `search` để chỉ tìm đoạn con. Tuy nhiên, **fullmatch không tự làm một pattern mơ hồ trở thành tuyến tính**.

### 11.2. Atomic thay semantics

~~~python
import re

ordinary = re.compile(r"(a|ab)c")
atomic = re.compile(r"(?>a|ab)c")

assert ordinary.fullmatch("abc") is not None
assert atomic.fullmatch("abc") is None
~~~

Lý do: với pattern thường, engine thử lại `ab` sau khi lựa chọn `a` thất bại. Nhóm atomic từ chối quay vào lựa chọn ấy.

### 11.3. Possessive thay semantics

~~~python
import re

greedy = re.compile(r"a*a")
possessive = re.compile(r"a*+a")

assert greedy.fullmatch("aaa") is not None
assert possessive.fullmatch("aaa") is None
~~~

Không thêm `+` vào mọi quantifier chỉ vì đọc được rằng possessive giúp giảm backtracking.

### 11.4. Giới hạn quan trọng của Python re

`re.fullmatch` trong thư viện chuẩn không cung cấp một tham số **per-match wall-clock timeout**. Nếu cần xử lý regex người dùng tự viết hoặc pattern không thể kiểm chứng chi phí, hãy dùng engine tuyến tính phù hợp hoặc **tách việc khớp vào process/worker có thể bị kết thúc**, kèm input caps, CPU quota và concurrency limits.

Một timeout ở HTTP layer **không nhất thiết dừng CPU work** mà một thread đang thực hiện; client có thể đã nhận 504 nhưng regex vẫn tiếp tục chạy.

## 12. Java Pattern: chốt lựa chọn khi đúng nghĩa

Java `java.util.regex.Pattern` hỗ trợ atomic groups và possessive quantifiers.

### 12.1. Full-match cho identifier

~~~java
import java.util.regex.Pattern;

public final class IdValidator {
    private static final Pattern ID =
        Pattern.compile("[A-Za-z0-9_-]{1,64}");

    public static boolean valid(String value) {
        return value != null && ID.matcher(value).matches();
    }
}
~~~

`Matcher.matches()` kiểm tra toàn bộ chuỗi. Nếu nghiệp vụ là tìm substring, dùng `find()` có thể đúng nhưng phải đánh giá chi phí search và retry.

### 12.2. Atomic group Java

~~~java
Pattern ordinary = Pattern.compile("(a|ab)c");
Pattern atomic = Pattern.compile("(?>a|ab)c");

boolean a = ordinary.matcher("abc").matches(); // true
boolean b = atomic.matcher("abc").matches();     // false
~~~

### 12.3. Possessive quantifier Java

~~~java
Pattern greedy = Pattern.compile("a*a");
Pattern possessive = Pattern.compile("a*+a");

boolean a = greedy.matcher("aaa").matches();    // true
boolean b = possessive.matcher("aaa").matches(); // false
~~~

### 12.4. Không tin interrupt là timeout cứng

`java.util.regex.Matcher` không có tham số match-timeout chuẩn. Dùng `Future.cancel(true)` hoặc interrupt một thread **không bảo đảm** dừng regex đang tính toán trong mọi engine/phiên bản. Nếu pattern/user input có tính đối kháng, ưu tiên engine không backtrack trong tập feature hỗ trợ, **process isolation** hoặc cách giới hạn tài nguyên được bảo đảm bởi runtime/OS.

## 13. .NET Regex: NonBacktracking và match timeout

Từ **.NET 7**, `RegexOptions.NonBacktracking` hỗ trợ matching theo cách **tránh backtracking** cho một tập tính năng regex được hỗ trợ. Không coi nó tương đương mọi cú pháp/semantics của engine mặc định.

### 13.1. Validator tuyến tính cho contract đơn giản

~~~csharp
using System;
using System.Text.RegularExpressions;

public static class IdValidator
{
    private static readonly Regex IdRegex = new Regex(
        @"\A[A-Za-z0-9_-]{1,64}\z",
        RegexOptions.NonBacktracking |
        RegexOptions.CultureInvariant,
        TimeSpan.FromMilliseconds(100));

    public static bool Valid(string value)
    {
        return value is not null && IdRegex.IsMatch(value);
    }
}
~~~

`\A` và `\z` chỉ ranh giới **toàn chuỗi** trong cú pháp .NET, tránh phụ thuộc vào hành vi `^`/`$` với newline/multiline. Timeout 100 ms chỉ là ví dụ; cần đặt theo SLA và workload, không sao chép nguyên cho mọi ứng dụng.

**Lưu ý:** NonBacktracking không hỗ trợ toàn bộ những cấu trúc của regex engine backtracking (ví dụ các feature như backreferences, lookarounds hoặc atomic groups trong những cấu hình liên quan). Một pattern không tương thích cần được **viết lại hoặc từ chối**, không silently fallback sang engine backtracking không có kiểm soát.

### 13.2. Match timeout cho backtracking regex

Khi nghiệp vụ bắt buộc tính năng backtracking, có thể dùng match timeout:

~~~csharp
using System;
using System.Text.RegularExpressions;

public static bool CheckLegacy(string input)
{
    var regex = new Regex(
        @"\A[a-z]{1,64}\z",
        RegexOptions.CultureInvariant,
        TimeSpan.FromMilliseconds(100));

    try
    {
        return regex.IsMatch(input);
    }
    catch (RegexMatchTimeoutException)
    {
        // Không retry với cùng input/pattern và timeout cao hơn
        // mà không có policy; từ chối và ghi security metric.
        return false;
    }
}
~~~

Ví dụ sử dụng pattern đơn giản chỉ để minh họa API timeout; **không có lý do chọn pattern nguy hiểm để thử timeout ngoài lab**. Exception handler nên có observability phù hợp và không trả raw input/tokens ra log.

### 13.3. Timeout không có nghĩa tuyến tính

Timeout **giới hạn thời gian cố gắng match**, không sửa pattern thành O(n). Nếu nhiều request cùng tới ngưỡng timeout, hệ thống vẫn có thể mất đáng kể CPU và throughput. Cần input length limits, rate/concurrency budgets và cách match an toàn.

### 13.4. Capture semantics có thể khác

Khi chuyển từ backtracking sang NonBacktracking, cần kiểm tra **capture groups, repeated captures, lookarounds/unsupported constructs và match results**. Nếu code dựa vào danh sách captures của một nhóm lặp, không chỉ test bool match; cần test output.

## 14. JavaScript RegExp: bảo vệ khi không có cú pháp atomic phổ quát

Đối với ứng dụng JavaScript/Node.js chạy trên nhiều phiên bản/runtime, **không mặc định atomic groups hoặc possessive quantifiers được hỗ trợ**. Thay vì dựa vào một cú pháp không tương thích, ưu tiên **pattern không mơ hồ** hoặc chuyển tác vụ sang service/engine phù hợp.

### 14.1. Ví dụ validator đơn giản

~~~javascript
const ID_RE = /^[A-Za-z0-9_-]{1,64}$/u;

function validId(value) {
  if (typeof value !== "string" || value.length > 64) {
    return false;
  }

  // Trong JavaScript, $ có thể khớp trước line terminator cuối.
  // Từ chối rõ những ký tự newline trước khi test.
  if (/[\r\n\u2028\u2029]/u.test(value)) {
    return false;
  }

  return ID_RE.test(value);
}
~~~

Với `u` flag và không dùng `g`/`y`, mẫu có cách kiểm tra ổn định theo lần gọi. Tránh tái sử dụng một global regex có state `lastIndex` trong validator mà không hiểu semantics.

### 14.2. Tránh xây RegExp từ raw user input

~~~javascript
// KHÔNG NÊN: user tự chọn pattern tùy ý chạy trên server data.
function searchData(patternText, records) {
  const regex = new RegExp(patternText);
  return records.filter((record) => regex.test(record.name));
}
~~~

Việc user điều khiển **pattern** nguy hiểm hơn chỉ điều khiển data. Nếu tính năng là tìm một đoạn text literal, dùng API như `includes` hoặc escape **đúng mục đích literal search** (có test) thay vì cho cú pháp regex; nếu cần regex search, phải áp engine/feature policy và ngân sách cụ thể.

### 14.3. Synchronous RegExp có thể chặn event loop

Trong Node.js hoặc browser main thread, một `RegExp.test()` đồng bộ có thể chiếm event loop khi pattern gây backtracking nặng. **HTTP timeout ở proxy hoặc `Promise.race` trong cùng thread không buộc phép match đồng bộ dừng.**

Trong kiến trúc xử lý input đối kháng, cân nhắc **worker thread/Web Worker hoặc process riêng**, nơi parent có thể terminate worker và giới hạn số lượng jobs, cùng engine/pattern an toàn.

### 14.4. Worker timeout là lớp containment, không thay pattern review

Một browser có thể dùng Web Worker để thực thi tác vụ regex không tin cậy và `terminate()` worker khi vượt budget. Nhưng cần thiết kế **worker lifecycle, cancellation, maximum jobs, memory quota ở môi trường phù hợp và timeout phía main thread**. Không biến worker thành nơi chạy arbitrary user regex vô hạn chỉ vì nó không làm nghẽn UI trực tiếp.

## 15. RE2 và các linear-time engines: đổi cơ chế thay vì dò backtracking

Các engine như **RE2** được thiết kế cho matching theo thời gian tuyến tính trong phạm vi tính năng và chi phí hỗ trợ, tránh những feature như backreferences khó bảo đảm.

### 15.1. Khi nào nên ưu tiên RE2-like engines?

- Validation hoặc log filtering trên dữ liệu **có thể bị đối kháng**.
- Regex search do user nhập vào SaaS/observability platform.
- Dịch vụ có throughput cao và SLA chặt.
- Pipeline batch xử lý dữ liệu lớn từ nhiều tenant.

### 15.2. Những giới hạn cần chấp nhận

- Không hỗ trợ mọi cú pháp của PCRE, Python hoặc Java.
- Backreferences và nhiều forms of lookaround thường không được hỗ trợ.
- Kết quả matching/captures có thể khác nếu port pattern không có ngữ nghĩa tương đương.
- Regex chạy tuyến tính **theo chiều dài input cho một số toán tử** không có nghĩa tổng workload có chi phí thấp khi app chạy hàng triệu matches, nhiều patterns hoặc tạo automata lớn.

### 15.3. Không có silent fallback

Nếu người dùng gửi một pattern không được engine chấp nhận, nên trả lỗi **unsupported feature** rõ ràng. Không tự fallback sang `java.util.regex` hoặc JS RegExp không kiểm soát chỉ để "tương thích" vì như vậy chính những pattern khó mới vào engine dễ gây ReDoS.

### 15.4. Lựa chọn không phải lúc nào cũng "một engine cho tất cả"

Một hệ thống có thể dùng:

- **RE2-like engine** cho filters do user định nghĩa.
- **Backtracking engine** cho một số patterns nội bộ đã review, có timeout và input caps.
- **Parser/typed validation** cho những trường không cần regex.

**Engine choice là một chính sách dữ liệu và tài nguyên**, không chỉ một thay đổi library.

## 16. PCRE/PCRE2: atomic, possessive và giới hạn khớp

PCRE/PCRE2 hỗ trợ những kỹ thuật như atomic groups và possessive quantifiers. Chúng có thể giúp giảm backtracking ở các vùng cụ thể, nhưng **không làm mọi regex trở thành tuyến tính**.

Những biện pháp cần đánh giá theo API/version:

- Match operation limits/step limits do engine hoặc embedding library hỗ trợ.
- Depth/stack limits ở các chế độ xử lý phù hợp.
- JIT behavior và giới hạn tài nguyên.
- Timeouts ở layer gọi hoặc process isolation nếu cần.
- Policy không cho phép arbitrary backreferences/lookarounds phức tạp từ users.

**Không dùng một hằng số limit làm bằng chứng đủ:** patterns có thể khác nhau rất nhiều về số bước cần để xử lý input hợp lệ. Đặt limits theo SLA và test cả positive/negative cases.

## 17. Quan hệ giữa anchoring, full match và backtracking

### 17.1. Full-match có thể giảm retry bên ngoài

Nếu endpoint cần kiểm tra toàn bộ identifier, dùng `fullmatch` (Python), `matches` (Java), `\A...\z` (.NET) hoặc một cách full-match được kiểm chứng cho JavaScript. Tránh dùng `search` hoặc `find()` chỉ để xác minh một substring rồi vô tình chấp nhận dữ liệu thừa.

### 17.2. Anchoring không sửa nested ambiguity

~~~regex
^(a+)+$
~~~

Pattern đã có anchors nhưng vẫn có thể backtrack thảm họa. **Đặt `^`/`$` không phải biện pháp thay structural rewrite**.

### 17.3. $ không phải end-of-input tuyệt đối ở mọi engine

Một số engines cho `$` khớp trước line terminator cuối hoặc có behavior khác khi bật multiline. Trong validation, nếu API có `fullmatch`/`matches`, ưu tiên API đó. Khi dùng anchors, hiểu chính xác `\A`, `\Z`, `\z` tùy engine; **không copy nguyên một anchor giữa các ngôn ngữ** mà chưa kiểm tra semantics.

### 17.4. Unanchored search có thể thử nhiều vị trí

Khi pattern thất bại ở một vị trí, engine tìm kiếm có thể khởi động lại ở vị trí kế tiếp. Một mẫu không có nested quantifiers vẫn có thể tốn nhiều việc khi lặp lại trên chuỗi lớn. Đánh giá **pattern + invocation + input length**, không chỉ pattern string.

## 18. Input limits: cần thiết nhưng không đủ một mình

Một pattern exponential có thể tốn CPU ngay cả khi chỉ nhận **vài chục ký tự**; bởi vậy giới hạn input **không thay việc sửa pattern**. Tuy nhiên, không có size limit thì kể cả regex tuyến tính cũng có thể tiêu tốn nhiều tài nguyên với đầu vào cực lớn.

### 18.1. Giới hạn theo từng boundary

| Boundary | Loại giới hạn | Vì sao? |
| --- | --- | --- |
| HTTP ingress | Request body bytes, URL/header lengths | Ngăn nạp input quá lớn trước khi parse. |
| Sau khi decode | Length theo code units/code points phù hợp | Encoding có thể thay đổi độ dài biểu diễn. |
| Trước regex | Max string length theo use case | Giảm số ký tự mà engine cần kiểm tra. |
| Pattern compiler | Pattern length/feature restrictions | Không cho user gửi pattern cực lớn hoặc phức tạp. |
| Search job | Số records, bytes scanned, number of matches | Tránh tổng công việc khổng lồ qua nhiều lần gọi. |
| Worker pool | Concurrent matches, per-tenant quotas | Ngăn một người dùng chiếm hết CPU. |

Ví dụ với trường `displayName` có length tối đa 80 code points, giới hạn **byte size ở request boundary** và **logical length sau decode**. Nếu áp Unicode normalization như NFC/NFKC, phải quy định **chính xác thời điểm normalization** và bảo đảm data contract/các tầng cùng hiểu như nhau.

### 18.2. Đừng coi `string.length` là số ký tự Unicode ở mọi runtime

- JavaScript `string.length` đếm **UTF-16 code units**, không luôn tương đương số Unicode code points.
- Python `len(str)` thường đếm Unicode code points, không phải grapheme clusters hiển thị.
- Java `String.length()` đếm UTF-16 code units.
- .NET `string.Length` đếm UTF-16 code units.

Nếu contract dùng “ký tự hiển thị”, cần một quy tắc grapheme/Unicode riêng. Với identifier ASCII như bài ví dụ, vấn đề đơn giản hơn vì chỉ chấp nhận ký tự trong một tập hẹp.

### 18.3. Giới hạn trước và sau các phép biến đổi

Nội dung có thể đi qua percent-decoding, base64, decompression, JSON string escapes hoặc Unicode processing trước regex. Một giới hạn bytes trước decode **không tự bảo đảm** kích thước logical data sau decode nhỏ. Hãy đặt giới hạn **ở những tầng có thể làm tăng kích thước**, nhưng không decode lặp ngoài hợp đồng.

### 18.4. Tránh input truncation không được mô tả

Cắt ngắn chuỗi rồi chạy regex có thể tạo **false acceptance**: prefix hợp lệ nhưng suffix không hợp lệ bị bỏ mất. Trong validation, tốt hơn là **từ chối input vượt giới hạn**, không tự cắt để "regex chạy nhanh hơn", trừ khi sản phẩm cố ý định nghĩa truncation là một phần của contract.

## 19. Timeouts: chặn tác động chứ không sửa nguyên nhân

Timeout có nhiều tầng:

| Timeout | Chặn điều gì? | Điều không tự bảo đảm |
| --- | --- | --- |
| HTTP gateway timeout | Giới hạn thời gian gateway đợi backend response. | Không chắc dừng regex trên backend. |
| Application request deadline | Không tiếp tục workflow sau deadline nếu code hợp tác. | Regex đồng bộ có thể bỏ qua cancellation. |
| Regex engine match timeout | Engine ngắt match khi vượt thời gian/chi phí theo API. | Không tự làm pattern tuyến tính và có thể vẫn tốn CPU trước timeout. |
| Worker/process timeout | Parent kết thúc worker sau deadline. | Cần bảo đảm thu hồi process và giới hạn concurrency. |
| CPU/memory limits | Hạn chế tài nguyên trên worker/container. | Không thay pattern validation hoặc business policy. |

### 19.1. Vì sao Promise timeout không dừng RegExp đồng bộ?

Ví dụ **không phải cơ chế bảo vệ**:

~~~javascript
// Đừng dựa vào Promise.race để dừng một regex test()
// đang chiếm chính event loop.
const job = Promise.resolve().then(() => unsafeRegex.test(input));
const deadline = new Promise((_, reject) => {
  setTimeout(() => reject(new Error("deadline")), 100);
});

await Promise.race([job, deadline]);
~~~

Nếu `unsafeRegex.test(input)` là phép tính đồng bộ kéo dài trên event loop chính, timer có thể **không chạy** cho đến khi CPU work kết thúc. `Promise.race` chỉ chọn Promise hoàn thành trước; nó **không hủy** computation đang diễn ra.

### 19.2. Worker/process isolation

Khi không thể bảo đảm pattern tuyến tính hoặc pattern đến từ user:

1. Đưa matching vào **worker/process riêng**, không chạy trên thread phục vụ request chính.
2. Parent đặt deadline và có khả năng **terminate** worker thực sự.
3. Giới hạn số workers/jobs đồng thời, CPU/RAM và input bytes.
4. Không cấp worker quyền filesystem/network/secrets không cần thiết.
5. Sau timeout, **từ chối job**, dọn tài nguyên và ghi metric.
6. Không tự retry cùng input/pattern với timeout ngày càng cao.
7. Kiểm thử cả khi worker chết, bị kill hoặc gửi response muộn.

**Isolate không miễn phí:** tạo process/worker nhiều lần tốn tài nguyên; dùng pool có quota và không để queue không giới hạn.

### 19.3. Timeout không biến lỗi thành xác thực thành công

Một regex validator timeout phải dẫn tới **rejection hoặc error an toàn**, không fallback sang `true` hoặc bỏ qua validation. Với service tìm kiếm, có thể trả kết quả lỗi/partial results nếu hợp đồng cho phép, nhưng cần cho user biết độ đầy đủ của kết quả và tránh âm thầm dùng kết quả thiếu trong quyết định quyền.

## 20. Concurrency, rate limits và ngân sách theo tenant

Một regex chạy 50 ms có thể có vẻ chấp nhận được nếu chỉ có một request, nhưng **hàng nghìn request cùng lúc** vẫn có thể làm nghẽn pool.

### 20.1. Ngân sách phải theo cả chiều rộng và chiều sâu

- **Input budget:** số ký tự/bytes được phép.
- **Pattern budget:** complexity features, number of patterns, compile costs.
- **Per-match budget:** timeout/match steps khi engine hỗ trợ.
- **Per-job budget:** records scanned, matches returned, total elapsed time.
- **Per-tenant budget:** concurrent regex jobs, rate, queue depth.
- **Service budget:** worker slots, CPU, memory và backpressure.

### 20.2. Caching pattern đã compile

Với các pattern **được developer quản lý**, có thể compile một lần rồi tái sử dụng theo đúng thread-safety contract của engine. Điều này tiết kiệm compile overhead nhưng **không sửa ReDoS do matching**.

Với **pattern do user tạo**, không giữ cache không giới hạn theo pattern string; có thể gây **memory exhaustion hoặc cache cardinality explosion**. Cần cache quotas, eviction policy và tối đa số pattern mỗi tenant.

### 20.3. Không đặt regex tốn tài nguyên ở tầng xác thực sớm

Nếu login/rate-limit middleware chạy một regex phức tạp **trước khi xác thực và throttling**, endpoint rất dễ bị gọi lặp từ Internet. Ưu tiên **cheap checks** trước, sau đó đến parsing/regex, rồi business action. Tuy nhiên, không dùng cheap checks như biện pháp duy nhất nếu regex sau đó vẫn có worst-case nguy hiểm.

## 21. Case study: sửa validator có nested quantifiers

Một ứng dụng demo dùng regex để cho phép tên gồm một hoặc nhiều chữ `a`:

~~~regex
# Pattern cũ, có nested ambiguous repetition:
^(a+)+$
~~~

Yêu cầu nghiệp vụ thực sự đơn giản:

~~~text
- Ít nhất một ký tự.
- Tất cả ký tự đều là a.
- Không có trailing punctuation/newline.
~~~

### 21.1. Viết lại pattern

~~~regex
# Pattern mới:
a+
~~~

Dùng **full-match API**, không phụ thuộc `$` cho ranh giới cuối string.

~~~python
import re

VALID_A = re.compile(r"a+")

def accepts_a_only(text: str) -> bool:
    return (
        isinstance(text, str)
        and 1 <= len(text) <= 64
        and VALID_A.fullmatch(text) is not None
    )
~~~

### 21.2. Vì sao rewrite tốt hơn chỉ atomic hóa?

- Không còn nested repeats mơ hồ.
- Hợp đồng được diễn đạt bằng một character class/lượng từ đơn.
- Dễ chuyển sang một engine khác mà không cần feature atomic.
- Dễ test correctness và review.
- Không đòi hỏi developer hiểu capture semantics của hai nhóm lồng.

### 21.3. Regression phải so semantics

~~~python
def test_a_only_contract():
    accepted = ["a", "aa", "aaaa"]
    rejected = ["", "b", "a!", "aa\n", "ab", "a a"]

    for value in accepted:
        assert accepts_a_only(value)

    for value in rejected:
        assert not accepts_a_only(value)
~~~

Nếu code cũ sử dụng **capture group** hoặc cho phép Unicode/line-ending khác, cần test behavior ấy riêng. Đây chỉ là một ví dụ có contract hẹp; **không tuyên bố mọi nested regex đều có thể thay bằng một token đơn**.

### 21.4. Không dùng một input thật dài để "chứng minh" pattern cũ chậm

Đối với regex cũ có nguy cơ exponential, thử trên một chuỗi tăng không giới hạn có thể làm treo tiến trình. Nếu cần so sánh, chỉ dùng **small bounded fixtures trong worker cô lập** hoặc phân tích tĩnh; trước hết xác minh pattern mới đúng chức năng.

## 22. Case study: log parsing và repetition quanh wildcard

Một hệ thống phân tích log cần lấy timestamp và level từ một dòng có dạng:

~~~text
2026-11-30T09:10:00Z|INFO|User logged in
~~~

Một regex quá tổng quát có thể dùng `.*` lặp/lồng để tìm delimiter `|` và cuối dòng. Khi log line dài hoặc thiếu delimiter, các cách thử lại phạm vi `.*` có thể tạo chi phí cao, tùy pattern/engine.

### 22.1. Dùng parser delimiter đơn giản

~~~python
def parse_log_line(line: str):
    if not isinstance(line, str) or len(line) > 4096:
        raise ValueError("Invalid log line")

    parts = line.split("|", maxsplit=2)
    if len(parts) != 3:
        raise ValueError("Missing delimiters")

    timestamp, level, message = parts

    if level not in {"DEBUG", "INFO", "WARN", "ERROR"}:
        raise ValueError("Invalid level")

    if not timestamp or len(timestamp) > 40:
        raise ValueError("Invalid timestamp field")

    return timestamp, level, message
~~~

Hàm chỉ minh họa một grammar **nếu format đảm bảo `|` không xuất hiện trong hai trường đầu**. Trong production, timestamp cần parser có timezone/range và log schema có escaping nếu delimiter có thể nằm trong field. **Không đổi từ regex sang split nếu nó làm mất rules của format**.

### 22.2. Lợi ích

- Không cần regex wildcard lồng nhau.
- Có limit tổng chiều dài và số field.
- Tách validation của level/timestamp khỏi parsing.
- Dễ phân biệt malformed input với missing data.

### 22.3. Log data vẫn chưa tin cậy

Dù regex được thay bằng split, `message` có thể chứa CRLF, HTML, SQL-like strings hoặc dữ liệu do user tạo. Khi xuất ra log UI, dùng **output encoding/safe DOM sink**; khi ghi log, structured format chống log forging; khi query database, parameterized APIs.

## 23. Case study: tìm kiếm văn bản thay vì tự nhận user regex

Một search box chỉ cần tìm **chuỗi literal** trong tên sản phẩm. Code như:

~~~javascript
// Không nên nếu query do user chọn mà semantics yêu cầu literal.
const re = new RegExp(query, "i");
return products.filter((item) => re.test(item.name));
~~~

Vấn đề không chỉ ReDoS; các ký tự `.`, `*`, `[` cũng thay đổi ý nghĩa search ngoài ý định.

Một lựa chọn nếu hợp đồng là **case-insensitive substring search đơn giản**:

~~~javascript
function searchNames(products, query) {
  if (typeof query !== "string" || query.length > 100) {
    throw new TypeError("Invalid search query");
  }

  const needle = query.toLocaleLowerCase();
  return products.filter((item) => {
    if (typeof item.name !== "string") return false;
    return item.name.toLocaleLowerCase().includes(needle);
  });
}
~~~

**Giới hạn:** Đây là search đơn giản; Unicode case folding/locale, accents, canonical equivalence và giới hạn số products đều cần hợp đồng riêng nếu sản phẩm yêu cầu. `includes` tránh **user-controlled regex grammar**, nhưng quét một dataset khổng lồ vẫn cần pagination, indexing và quotas.

### 23.1. Khi người dùng thật sự cần regex

Một log-search SaaS có thể cần regex filter. Hướng triển khai:

1. Chọn **RE2-like engine** hoặc engine có cost guarantee theo feature được hỗ trợ.
2. Định nghĩa allowlist regex features và pattern length.
3. Reject backreferences/lookarounds không tương thích, không fallback không kiểm soát.
4. Giới hạn bytes/records/CPU/matches mỗi job.
5. Cache patterns theo quota, giới hạn jobs/tenant.
6. Trả lỗi rõ khi feature bị từ chối và ghi telemetry an toàn.

Không dùng một regex escaping helper chung cho cả **literal search và regex search**: đó là hai chức năng với semantics khác nhau.

## 24. Kiểm tra bằng công cụ: static lint chỉ là tín hiệu

Static analyzers, regex linters và SAST có thể giúp tìm:

- Nested quantifiers.
- Overlapping alternatives.
- Repeat có thể khớp chuỗi rỗng.
- Backreference hoặc lookaround phức tạp.
- Regex patterns được build từ untrusted strings.
- Các call sites xử lý input không giới hạn.

Nhưng có hai giới hạn:

1. **False positives:** một pattern có hình dạng đáng nghi có thể được engine tối ưu hóa hoặc chỉ chạy với input được giới hạn nhỏ.
2. **False negatives:** tool không mô hình hóa một custom regex wrapper, pattern được ghép từ config, Unicode rules hoặc engine version cụ thể.

Kết quả lint tốt là **đầu mối review**, không chứng nhận hiệu năng/độ an toàn. Với pattern được tạo động trong code, cần xem **biểu thức sau ghép và cách engine chạy**.

### 24.1. Security review cần đánh giá reachability

Một regex bị nghi ReDoS trong code chưa chắc người dùng bên ngoài điều khiển input. Nhưng nếu nó dùng trong middleware log processing, file import hoặc API metadata, input vẫn có thể bị kiểm soát **gián tiếp**. Phải truy vết source, transforms, gọi regex và số lần thực thi.

### 24.2. Test trong giới hạn an toàn

Nếu một pattern nghi ngờ exponential, **đừng benchmark bằng chuỗi tăng lên 10.000, 100.000 ký tự**. Có thể:

- Phân tích cấu trúc trước.
- Dùng input near-miss rất ngắn trong sandbox.
- Đặt timeout/CPU limits của process test.
- So kết quả correctness và performance với pattern đã sửa.
- Dừng test khi thời gian bắt đầu tăng bất thường.

## 25. Ma trận kiểm thử Backtracking control

| Nhóm | Đầu vào / điều kiện | Bất biến cần xác nhận |
| --- | --- | --- |
| Short valid | Value đúng schema và ngắn | Match thành công, kết quả/capture đúng. |
| Long valid trong giới hạn | Input gần max length | Chi phí trong budget, kết quả đúng. |
| Near-miss | Tiền tố dài hợp lệ và một suffix sai | Bị từ chối trong thời gian quy định. |
| Empty input | Chuỗi rỗng | Đúng contract; không loop vào zero-length repeat. |
| Repeated symbols | Nhiều ký tự trùng | Không gây retry không giới hạn. |
| Overlapping branches | Input có thể khớp nhiều alternative | Không có exponential path do thiết kế. |
| Unicode input | Ký tự nhiều code units/combining marks | Length và match semantics nhất quán. |
| Trailing newline | Input có `\n`/`\r\n` | Full-match behavior đúng; không chấp nhận nhầm. |
| Different flags | Case-insensitive/multiline/unicode | Không đổi bảo mật ngoài hợp đồng. |
| Unanchored search | Pattern được gọi bằng find/search | Chi phí retry theo offset được đánh giá. |
| Captures | Có groups lặp/atomic | Giá trị capture đúng sau rewrite. |
| Possessive mismatch | Downstream cần ký tự mà repeat đã ăn | Không bị từ chối nhầm. |
| Unsupported features | Pattern có lookaround/backreference trong linear engine | Fail closed, không fallback sang engine yếu. |
| Oversized input | Vượt request/field length | Bị từ chối trước match. |
| Oversized pattern | User gửi regex dài/phức tạp | Compiler policy từ chối hoặc giới hạn. |
| Match timeout | Regex vượt per-match deadline | Engine/worker abort; không coi là accepted. |
| Worker cancellation | Worker không phản hồi kịp | Terminate/cleanup, không leak processes. |
| Concurrency | Nhiều jobs một tenant | Quotas và fair scheduling giữ ổn định. |
| Parser after regex | Value được đưa vào URL/HTML/SQL tiếp | Contextual protections vẫn giữ. |
| Performance regression | Cập nhật runtime/engine | Test worst-case bounded được chạy lại. |

## 26. Benchmark có kiểm soát: đo mà không làm treo hệ thống

Một bản sửa ReDoS cần bằng chứng **đúng semantics** và **chi phí phù hợp**. Nhưng chính việc benchmark pattern cũ trên input quá dài có thể kích hoạt DoS trong môi trường kiểm thử.

### 26.1. Quy tắc an toàn

1. Test trong **môi trường được phép, cô lập**, không dùng production worker.
2. Bắt đầu bằng **phân tích cấu trúc** và lint; không cần chứng minh bằng payload dài.
3. Nếu cần đo pattern cũ, dùng **input rất ngắn**, process timeout và CPU limits.
4. Dùng tập input tăng dần nhưng có **hard maximum**; dừng ngay khi xuất hiện tín hiệu tăng latency bất thường.
5. Đo cả near-miss, negative cases, Unicode/multiline/capture cases và common legitimate inputs.
6. So sánh **pattern mới** trên nhiều độ dài hợp lệ và gần giới hạn.
7. Ghi engine/runtime version, flags, warm-up, host CPU và số lần gọi.
8. Không coi một biểu đồ đẹp ở máy phát triển là bằng chứng đảm bảo worst-case.

### 26.2. Ví dụ benchmark pattern đã sửa, không chạy pattern nguy hiểm

~~~python
import re
from time import perf_counter

# Pattern đã đơn giản hóa: không có nested repetition.
SAFE = re.compile(r"a+")

def measure_safe(n: int) -> float:
    if not (1 <= n <= 4096):
        raise ValueError("Invalid benchmark size")

    near_miss = "a" * n + "!"
    start = perf_counter()
    matched = SAFE.fullmatch(near_miss) is not None
    elapsed = perf_counter() - start

    assert not matched
    return elapsed

for size in (32, 64, 128, 256, 512, 1024):
    print(size, measure_safe(size))
~~~

**Giới hạn ví dụ:** Thời gian một match rất ngắn có thể bị nhiễu bởi hệ điều hành/clock; đây chỉ là minh họa phương pháp **test input bounded** sau khi sửa. Nếu cần thống kê hiệu năng, dùng benchmark framework phù hợp, warm-up, nhiều lần chạy, percentiles và kiểm soát môi trường.

### 26.3. Ratio không phải bằng chứng toán học

Nếu thời gian tăng xấp xỉ gấp đôi khi n gấp đôi, đó là tín hiệu tốt nhưng **không chứng minh tuyến tính với mọi n hoặc mọi input**. Complexity guarantees cần dựa vào **thuật toán engine, pattern features và hợp đồng API**, không chỉ số liệu.

### 26.4. Test throughput thay vì chỉ một match

Một regex chạy vài ms có thể vẫn là vấn đề nếu endpoint gọi hàng trăm lần mỗi request. Đo:

- Tổng matches/job và thời gian thực thi.
- P95/P99 latency khi có concurrency.
- CPU utilization và worker queue delay.
- Timeout rate và cancellation success rate.
- Memory/compiled-pattern cache consumption.
- Fairness giữa tenants.

## 27. Kiểm thử tương đương ngữ nghĩa sau rewrite

Một thay đổi như `^(a+)+$` → `a+` đơn giản về **tập chuỗi được chấp nhận**, nhưng có thể đổi captures và anchor semantics. Do đó cần test **cả matching decisions lẫn outputs**.

### 27.1. Test trên tập nhỏ được kiểm soát

~~~python
import re
from itertools import product

OLD = re.compile(r"^(a+)+$")
NEW = re.compile(r"a+")

def examples():
    alphabet = ("a", "!", "\n")
    for length in range(0, 7):
        for chars in product(alphabet, repeat=length):
            yield "".join(chars)

def test_small_contract_equivalence():
    for value in examples():
        # Dùng fullmatch của cả hai để thống nhất semantics.
        old_result = OLD.fullmatch(value) is not None
        new_result = NEW.fullmatch(value) is not None
        assert old_result == new_result, repr(value)
~~~

**Chỉ dùng input cực ngắn** cho pattern có nested repetition. Đây là phép kiểm tra trên **một tập hữu hạn**, không chứng minh tương đương với mọi string. Ví dụ có alphabet ba ký tự và độ dài tối đa sáu nên quy mô được chặn. Đối với hệ thống thực, cần thêm cases theo domain, Unicode, flags, captures, boundary conditions và property-based testing có giới hạn.

### 27.2. Captures và replace behavior

Nếu code dùng `re.sub`, `String.replace`, `Matcher.group` hoặc .NET `Groups/Captures`, hãy test:

- Numbering và named captures.
- Nội dung của repeated captures.
- Greedy/lazy/atomic selection.
- First match vs global/multiple matches.
- Match position, zero-length matches và output sau replacement.

**Tương đương về boolean match chưa chắc tương đương về ứng dụng.**

### 27.3. Tài liệu hóa quyết định

Ghi một câu có thể review:

~~~text
Original behavior required:
  - whole string of 1..64 ASCII letters
New design:
  - exactly [A-Za-z]{1,64} via fullmatch
Backtracking-control decision:
  - replace ambiguous nested alternatives with one bounded class
Compatibility:
  - no groups used downstream
Resource policy:
  - max input bytes/characters and per-request budget
~~~

Tài liệu ngắn này thường giúp reviewer hiểu **vì sao rewrite là đúng**, hơn là một comment “regex optimized” thiếu chứng cứ.

## 28. Rollout: phòng thủ nhiều lớp và theo dõi regression

Sửa ReDoS không chỉ là một PR thay regex string. Với validator nhạy cảm, cần xem cách đầu vào đi qua hệ thống.

### 28.1. Chuỗi phòng vệ

~~~text
Internet / partner / stored data
         |
         v
Input byte limit và request quota
         |
         v
Decode/parser đúng giao thức
         |
         v
Type + character length + business schema
         |
         v
Simple regex / restricted linear-time engine
         |
         v
Match deadline + worker isolation khi cần
         |
         v
Business authorization, safe downstream APIs
         |
         v
Metrics: latency, timeout, rejection, CPU
~~~

### 28.2. Failure mode phải fail closed

- **Pattern compilation lỗi:** từ chối job hoặc không cho service khởi tạo nếu pattern là security-critical.
- **Unsupported feature:** trả lỗi rõ; không fallback vô điều kiện sang backtracking engine.
- **Match timeout:** trả lỗi hoặc không hợp lệ theo hợp đồng; không coi như match thành công.
- **Worker không phản hồi:** terminate/cleanup, không để queue dồn vô hạn.
- **Input vượt limit:** từ chối trước regex; không cắt chuỗi rồi xác thực prefix.
- **Unexpected exception:** không log raw PII/token, không bypass validation.

### 28.3. Trường hợp cache pattern

Một ứng dụng log search có thể compile nhiều regex do người dùng gửi. Cache pattern đã compile có thể giúp hiệu năng trung bình, nhưng cần **max entries/tenant, memory budget, TTL/eviction** và kiểm soát patterns không tương thích. Không tăng vô hạn cache để tránh compile lại: đó có thể trở thành một đường DoS khác.

### 28.4. Khi nâng cấp runtime

Một nâng cấp Python, Java, .NET, Node.js hoặc regex library có thể thay cách parse syntax, tối ưu hóa, flags và hành vi timeout/capture. Chạy lại **near-miss bounded tests, compatibility tests và resource metrics**. Không coi kết quả lần trước là bằng chứng bất biến.

## 29. Những ngộ nhận thường gặp

**“Regex ngắn thì luôn nhanh.”** Sai. Một pattern ngắn có nested quantifiers vẫn có thể có không gian backtracking rất lớn.

**“Đã đặt `^` và `$` thì không còn ReDoS.”** Sai. Anchors không loại bỏ ambiguity bên trong pattern.

**“Lazy quantifier `.*?` chắc chắn nhanh hơn greedy `.*`.”** Sai. Lazy vẫn có thể backtrack và thử nhiều nhánh khi phần sau thất bại.

**“Atomic group chỉ cải thiện tốc độ, không đổi kết quả.”** Sai. Nó có thể ngăn engine thử alternative cần thiết để match, như `(?>a|ab)c` trên `abc`.

**“Possessive quantifier có thể thay mọi greedy quantifier.”** Sai. `a*+a` khác `a*a` trên `aaa`.

**“Bất cứ pattern có hai dấu `+` là exponential.”** Không. Cần phân tích cấu trúc, feature và engine; hai quantifiers độc lập không tự chứng minh rủi ro.

**“Nested quantifier nào cũng bị exploit trên mọi engine.”** Không. Engine optimizations và input/flags ảnh hưởng; tuy vậy đây là tín hiệu review đáng ưu tiên.

**“Đổi toàn bộ regex sang non-backtracking mà không cần test.”** Không. Feature coverage, capture behavior và matching semantics có thể khác; cần compatibility tests.

**“RE2 hỗ trợ mọi tính năng PCRE và vẫn tuyến tính.”** Không. RE2 chủ ý giới hạn một số features như backreferences.

**“Timeout làm regex thành O(n).”** Không. Timeout chỉ giới hạn công việc được phép diễn ra; một pattern có thể vẫn tiêu tốn CPU trước khi bị ngắt.

**“HTTP proxy timeout tự dừng regex CPU trên backend.”** Không chắc. Request có thể đã timeout nhưng worker vẫn chạy.

**“Promise.race luôn hủy tác vụ JavaScript đang xử lý.”** Không. Một phép match đồng bộ có thể chặn event loop, timer không được chạy đúng hạn.

**“Chỉ giới hạn input 10.000 ký tự là đủ.”** Không. Với exponential backtracking, số ký tự nhỏ hơn nhiều vẫn có thể gây timeout.

**“Giới hạn input bằng cách cắt chuỗi là an toàn.”** Không mặc định. Truncation có thể biến input sai thành prefix hợp lệ.

**“Dữ liệu từ database không thể gây ReDoS.”** Sai. Giá trị stored có thể bắt nguồn từ user hoặc đối tác; persistence không biến đầu vào thành an toàn.

**“Regex match thành công nhanh thì không có ReDoS.”** Không. Near-miss failures thường mới kích hoạt nhiều đường thử.

**“Benchmark một lần chạy nhanh là bằng chứng worst-case.”** Không. Cần phân tích engine/semantics và test có giới hạn, không tin một con số.

**“Regex đã validate nên string an toàn để đưa vào HTML/SQL.”** Không. ReDoS control và injection prevention ở downstream sink là hai vấn đề khác nhau.

**“Không có user-controlled pattern thì không có rủi ro.”** Sai. User có thể chỉ điều khiển **input** và kích hoạt pattern tĩnh nhưng mơ hồ.

**“Bật regex timeout là xong, không cần rate limit.”** Không. Nhiều requests đồng thời tới sát deadline vẫn gây CPU pressure; cần quota và fairness.

## 30. Checklist trước khi merge

1. **Inventory:** Có những regex nào trên input user/partner/file/log/stored data?
2. **Engine:** Runtime, version, flags và Regex API được xác định rõ?
3. **Pattern ownership:** User có thể chọn pattern hay chỉ có thể chọn input?
4. **Source limits:** Request bytes, decoded chars, pattern length và records/job có giới hạn?
5. **Grammar:** Regex có đang xử lý bài toán phù hợp hay nên dùng parser/typed validation?
6. **Nested repeats:** Có `(X+)+`, `(X*)*` hoặc quantifier quanh nhóm có thể match empty?
7. **Overlaps:** Có alternations chung tiền tố hoặc nhiều repeats ăn cùng tập ký tự?
8. **Wildcards:** `.*` có bị lặp/lồng hoặc đi trước suffix khó xác định?
9. **Backreferences:** Có feature khiến không dùng được engine tuyến tính?
10. **Search mode:** `search`/`find`/`findall`/`replace` có tạo nhiều lần retry không?
11. **Anchoring:** Validation bắt buộc full input, không chỉ một substring?
12. **Semantics:** Rewrites có giữ accepted language và capture/replace output?
13. **Atomic:** Nếu dùng `(?>...)`, đã test cases phần sau cần backtrack không?
14. **Possessive:** Nếu dùng `*+`/`++`, có bảo đảm không cần trả lại ký tự?
15. **Compatibility:** Cú pháp được engine/version chạy production hỗ trợ?
16. **Linear engine:** Có thể chọn RE2-like hoặc .NET NonBacktracking cho use case?
17. **Fallback:** Unsupported regex features có bị reject thay vì silently fallback?
18. **Time limits:** Có per-match deadline hoặc process containment thực sự enforce?
19. **Cancellation:** Worker timeout có terminate/cleanup và không retry vô hạn?
20. **Concurrency:** Có quota per-user/tenant và giới hạn queue/workers?
21. **Caching:** Compiled-pattern cache có max size/eviction?
22. **Testing:** Có near-miss, long-valid, empty, Unicode, newline, flags, capture tests?
23. **Benchmark:** Test có hard cap, sandbox và được dừng khi latency tăng bất thường?
24. **Observability:** Có regex timeout, CPU/latency, rejection metrics mà không log secrets?
25. **Downstream:** Validation không thay authorization hay safe SQL/HTML/shell APIs?
26. **Failure mode:** Lỗi/timeout không trở thành “validation passed”?
27. **Dependency updates:** Runtime/regex engine upgrades chạy regression suite?
28. **Documentation:** Có mô tả contract, rationale và resource budget cho pattern quan trọng?

## 31. Câu hỏi ôn tập

**Câu 1.** Vì sao `^(a+)+$` có thể chậm với nhiều chữ `a` rồi một ký tự sai?

**Trả lời:** Vì inner và outer repetition có nhiều cách phân chia chuỗi. Khi suffix làm match thất bại, backtracking engine có thể thử rất nhiều phân chia trước khi kết luận không khớp.

**Câu 2.** Khi chỉ muốn chấp nhận nhiều chữ `a`, vì sao `a+` cùng full-match API tốt hơn nested repeats?

**Trả lời:** Nó diễn đạt đúng contract mà không tạo nhiều nhóm phân chia thừa; đơn giản để review và ít phụ thuộc các feature engine đặc biệt.

**Câu 3.** `(?>a|ab)c` có cùng behavior với `(a|ab)c` không?

**Trả lời:** Không. Với input `abc`, nhóm thường có thể quay lại thử `ab`; nhóm atomic đã chốt `a` nên thất bại.

**Câu 4.** `a*+a` có thể được dùng thay `a*a` ở mọi nơi không?

**Trả lời:** Không. Possessive `a*+` không trả lại ký tự để `a` cuối khớp, nên có thể đổi kết quả.

**Câu 5.** Lazy quantifier có luôn chữa ReDoS không?

**Trả lời:** Không. Lazy vẫn có thể mở rộng và backtrack; cần giảm ambiguity và kiểm tra worst-case.

**Câu 6.** Vì sao timeout HTTP ở reverse proxy không đảm bảo backend regex dừng?

**Trả lời:** Timeout có thể chỉ ngừng chờ response. Nếu regex đang chạy đồng bộ, computation có thể tiếp tục chiếm CPU trừ khi runtime/worker bị hủy thực sự.

**Câu 7.** Một ứng dụng dùng .NET `RegexOptions.NonBacktracking` có thể chuyển nguyên mọi regex cũ sang không?

**Trả lời:** Không. Một số features không hỗ trợ và capture behavior có thể khác; cần kiểm tra compile compatibility và regression semantics.

**Câu 8.** Vì sao input limit không đủ để phòng exponential backtracking?

**Trả lời:** Vì một số pattern có thể gây chi phí rất lớn ở input tương đối ngắn. Cần sửa pattern hoặc chọn engine có đặc tính phù hợp cùng limits.

**Câu 9.** Nếu người dùng chỉ cần tìm tên sản phẩm chứa một chuỗi literal, có nên dùng `new RegExp(userInput)` không?

**Trả lời:** Không cần. Nó trao quyền dùng regex grammar và gây nguy cơ sai ý nghĩa/ReDoS. Có thể dùng string search API với length/dataset quotas và Unicode rules thích hợp.

**Câu 10.** Sau khi sửa regex khỏi ReDoS, có thể tin giá trị khớp regex để đưa vào HTML/SQL không?

**Trả lời:** Không. Regex kiểm tra định dạng/chi phí; downstream interpreters vẫn cần parameter binding, safe DOM sinks và authorization theo ngữ cảnh.

## 32. Ghi nhớ

**Backtracking control là cách hạn chế không gian thử của regex interpreter để input chưa tin cậy không biến một phép kiểm tra đơn giản thành công việc CPU khổng lồ.** Dấu hiệu cần review gồm nested quantifiers, overlapping alternatives, repeated wildcards, zero-length repeats, backreferences, unanchored retries và các near-miss inputs.

**Ưu tiên đầu tiên là viết pattern có cấu trúc không mơ hồ hoặc dùng parser chuyên dụng; sau đó cân nhắc atomic groups, possessive quantifiers và non-backtracking engines theo đúng tính năng của runtime.** Atomic/possessive có thể đổi semantics, trong khi input limits/timeouts chỉ là lớp bổ sung và phải được enforce thực sự. Kiểm thử correctness cùng bounded worst-case, quota theo tenant, worker isolation và monitoring là những thành phần bảo vệ tính sẵn sàng.

Điều này thống nhất với nguyên tắc của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: **dữ liệu có độ tin cậy thấp không được tự điều khiển cú pháp, số đường thực thi hoặc ngân sách tài nguyên của interpreter**, và việc kiểm soát ReDoS **không thay** kiểm tra quyền hoặc phòng injection ở các sinks khác.
