# ReDoS: Từ regex backtracking đến từ chối dịch vụ và cách phòng vệ theo ngữ cảnh

## 1. ReDoS là gì?

**ReDoS (Regular Expression Denial of Service)** là tình huống một phép xử lý **regular expression (regex)** tiêu thụ quá nhiều CPU, thời gian hoặc tài nguyên khi gặp một input hoặc pattern bất lợi. Trong một số regex engine, cùng một biểu thức có thể trả kết quả rất nhanh với dữ liệu thông thường nhưng mất thời gian tăng đột biến khi input **gần khớp nhưng thất bại ở cuối**.

Ví dụ, một ứng dụng dùng regex để kiểm tra tên, định dạng email, mã sản phẩm, URL, nội dung log hoặc một rule do người dùng cấu hình. Nếu một request có thể khiến bộ regex so khớp cực lâu, worker bị chiếm dụng. Nhiều request như vậy có thể làm hàng đợi phình ra, timeout dây chuyền và giảm khả năng phục vụ của toàn bộ hệ thống.

Một mẫu minh họa nổi tiếng:

```regex
^(a+)+$
```

Mẫu này có **quantifier lồng nhau**: một nhóm `a+` được lặp lại bằng `+` ở bên ngoài. Với một số backtracking engines, chuỗi gồm nhiều `a` và một ký tự khác ở cuối có thể làm engine thử rất nhiều cách chia nhóm trước khi kết luận không khớp. Ví dụ **minh họa an toàn về kích thước**:

```text
Pattern: ^(a+)+$
Input:   aaaaaaaa!
Result:  không khớp
```

Không nên chạy input rất dài với mẫu này trong tiến trình production hoặc công cụ benchmark không có cơ chế ngắt thực sự. Bài học không đòi hỏi tạo một payload lớn; điểm chính là **cấu trúc tìm kiếm của regex engine có thể làm thời gian xử lý tăng phi tuyến**.

Một pattern đơn giản hơn, phù hợp khi yêu cầu chỉ là “một hoặc nhiều ký tự `a`”:

```regex
^a+$
```

Nó tránh cấu trúc lượng từ lồng nhau và có ngữ nghĩa rõ ràng hơn.

Bài thuộc chương **Regex và ReDoS** trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi trong SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, với các phòng vệ như tham số hóa, output encoding, kiểm thử và kiểm soát theo ngữ cảnh. **ReDoS không nhất thiết là code injection hoặc regex injection**: kể cả khi regex source cố định trong code, **một chuỗi dữ liệu không tin cậy** vẫn có thể khai thác hành vi so khớp tốn tài nguyên của engine. Tác động trọng tâm là **availability**.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích ReDoS, các loại **regex engines**, cơ chế **backtracking**, và vì sao một phép match có thể tăng thời gian theo input.
2. Phân biệt trường hợp attacker kiểm soát **input**, kiểm soát **pattern**, hoặc cả hai.
3. Nhận diện các dấu hiệu như **nested quantifiers**, **overlapping alternatives**, các nhánh mơ hồ và anchor/end-condition không phù hợp.
4. Hiểu vì sao **giới hạn độ dài** là cần thiết nhưng không đủ nếu regex vốn có độ phức tạp xấu.
5. Phân biệt tối ưu pattern, chuyển sang parser/validator đơn giản, **linear-time regex engine**, timeout và isolation.
6. Cấu hình, thiết kế và kiểm thử với JavaScript/Node.js, Python, Java và các engine kiểu RE2 mà không gây treo môi trường test.
7. Thiết lập resource budget, concurrency limits, monitoring và kiểm soát rủi ro khi cho người dùng tạo regex.
8. Hiểu mối liên hệ giữa ReDoS, validation bypass, input normalization, logging và các bước xử lý khác.

## 2. Regular expression là dữ liệu hay là cú pháp?

Regex là một ngôn ngữ mô tả mẫu khớp chuỗi. Một ví dụ kiểm tra ID:

```regex
^[A-Za-z0-9_-]{1,64}$
```

Một engine sẽ parse pattern thành cấu trúc thích hợp rồi thực hiện so khớp với chuỗi input. Pattern có thể gồm literals, character classes, groups, quantifiers và một số tính năng nâng cao như lookaround/backreferences tùy engine.

Trong ứng dụng web, regex thường xuất hiện ở:

- Form validation: username, email, mã đơn, số điện thoại.
- API request validation hoặc JSON Schema pattern constraints.
- HTTP routing và gateway rewrite rules.
- Search/filter/rule engine hoặc cấu hình cảnh báo.
- Log parsers, SIEM rules và monitoring dashboards.
- Email/body filtering, content moderation, anti-spam.
- Sanitizer, text extraction hoặc HTML processing.
- ETL/import pipeline với dữ liệu từ webhook, CSV, DB hoặc queue.
- IDE/plugins, automation workflow cho người dùng tự viết pattern.

Một regex hợp lệ **về cú pháp** vẫn có thể tốn nhiều thời gian hoặc bộ nhớ. Do đó **“compile được” không phải bằng chứng an toàn**.

### 2.1. Ba mô hình quyền kiểm soát

| Mô hình | Attacker kiểm soát gì? | Nơi cần phòng vệ |
| --- | --- | --- |
| **Fixed pattern, untrusted input** | Văn bản được match | Audit pattern, giới hạn input, engine và ngân sách |
| **Untrusted pattern, trusted/limited input** | Regex source | Allowlist syntax/capability, compile budget, isolation |
| **Untrusted pattern và input** | Cả grammar lẫn dữ liệu | Thiết kế engine hạn chế, quota, parser riêng |
| **Stored pattern/input** | Dữ liệu lưu rồi dùng lại sau | Validate tại nơi chạy, quyền sở hữu, lifecycle |

Với pattern cố định, ReDoS là **lỗi hiệu năng thuật toán tại validation sink**. Với pattern do user nhập, còn có **regex injection**: dữ liệu được dùng như regex syntax. Hai vấn đề có giao nhau nhưng không đồng nghĩa.

## 3. Backtracking là gì?

Một số regex engines thực hiện match bằng cách thử lựa chọn khả dĩ; khi một nhánh không dẫn đến kết quả, chúng **quay lại (backtrack)** và thử lựa chọn khác.

Ví dụ pattern:

```regex
^a+b$
```

và input:

```text
aaab
```

Engine có thể kiểm tra `a+`, thấy `b` rồi thành công. Nếu input là `aaaa!`, nó phải kiểm tra không khớp, nhưng cấu trúc đơn giản thường không tạo số cách phân chia bùng nổ.

Điểm khó xuất hiện khi **cùng một vùng input có thể được tiêu thụ theo nhiều cách tương đương**.

Ví dụ:

```regex
^(a+)+$
```

Dãy `aaaa` có thể được chia thành:
- Một nhóm `aaaa`.
- Hai nhóm `a` và `aaa`.
- Hai nhóm `aa` và `aa`.
- Ba nhóm `a`, `a`, `aa`.
- Và nhiều cách chia khác.

Nếu input kết thúc bằng ký tự khiến match thất bại, một backtracking engine có thể khám phá nhiều phương án phân nhóm trước khi kết luận. Với số ký tự tăng, **số lựa chọn có thể tăng theo cấp số nhân** trong engine/đường thực thi dễ tổn thương.

### 3.1. Match thành công và match thất bại có thể khác xa

```text
Pattern: ^(a+)+$

Input A: aaaaaaaa
Input B: aaaaaaaa!
```

Input A có thể khớp sớm; Input B buộc engine kiểm tra nhiều cách chia nhóm rồi vẫn thất bại. Đây là lý do chỉ benchmark **dữ liệu hợp lệ** thường bỏ sót ReDoS.

### 3.2. Catastrophic backtracking

**Catastrophic backtracking** là tình huống số bước thử tăng rất nhanh theo input, thường gắn với các lựa chọn regex mơ hồ. Với mẫu `^(a+)+$` trên các backtracking engines không tối ưu hóa được trường hợp này, số đường tìm kiếm có thể tăng gần cấp số nhân theo số `a` trước ký tự kết thúc không hợp lệ.

**Lưu ý về engine:** không phải mọi runtime đều thực thi pattern giống nhau. Một số có tối ưu hóa, tự động phát hiện trường hợp đặc biệt hoặc dùng thuật toán khác. Không khẳng định một pattern nhất định luôn có thời gian `O(2^n)` trên mọi engine và mọi phiên bản.

## 4. Độ phức tạp: tuyến tính, đa thức và cấp số nhân

Độ phức tạp của regex không thể suy chỉ từ độ dài pattern. Tùy grammar và engine, phép match có thể gần tuyến tính hoặc tăng phi tuyến.

| Đặc điểm | Ví dụ minh họa | Rủi ro |
| --- | --- | --- |
| Literal/character class đơn | `^[A-Za-z0-9_-]{1,64}$` | Thường dễ giới hạn và tối ưu |
| Nested repetition mơ hồ | `^(a+)+$` | Có thể gây backtracking cấp số nhân |
| Alternation có tiền tố chồng lấp | `^(a\|aa)+$` | Có thể có nhiều nhánh dẫn đến cùng prefix |
| Quá nhiều thử điểm bắt đầu | Unanchored search trên input lớn | Có thể tăng số phép thử |
| Lookaround phức tạp | Nhiều điều kiện trùng lặp | Chi phí phụ thuộc engine/pattern |
| Backreference | So khớp dựa trên nội dung nhóm trước | Có thể đòi hỏi thuật toán khó tối ưu |
| Regex do user cung cấp | Source dài hoặc phức tạp | Cả compile cost, match cost, feature abuse |
| Match lặp cho từng record | Pattern tốn chi phí x số record | Có thể khuếch đại chi phí |

Trong bảng, ký tự `\|` được dùng để trình bày dấu `|` bên trong regex và tránh làm vỡ định dạng bảng; pattern gốc là `^(a|aa)+$`. Đây là ví dụ cấu trúc **alternation mơ hồ**, không phải mẫu được khuyên dùng.

### 4.1. Big-O phải gắn với mô hình engine

Với một regex pattern **cố định** và một implementation hỗ trợ tập regex chính quy thuần kiểu finite automata, matching có thể có độ phức tạp tuyến tính theo độ dài input trong điều kiện đã xác định.

Với **backtracking regex** hỗ trợ backreferences, lookaround và các đặc trưng mở rộng, không thể tuyên bố mọi pattern đều match tuyến tính. Một số engine có tối ưu hóa rất tốt cho các pattern phổ biến, nhưng bảo đảm worst-case có thể khác.

Khi nêu một kết quả như `O(n)`, `O(n²)` hay `O(2^n)`, cần nói rõ:
- Pattern cụ thể.
- Thuật toán/engine/phiên bản.
- Dạng input dùng trong phân tích.
- Đo theo chiều dài input hay còn tính chiều dài pattern.
- Hoạt động là compile, search, match hay replace.

Không lấy kết quả benchmark một input để khẳng định độ phức tạp tổng quát.

## 5. Dấu hiệu pattern dễ gây ReDoS

### 5.1. Quantifier lồng nhau

```regex
^(a+)+$
```

Đây là mô hình nhận diện cơ bản. Một biểu thức có nhóm lặp bên trong rồi tiếp tục lặp nhóm bên ngoài có thể tạo nhiều cách phân chia.

**Không phải mọi nested quantifier đều dễ tổn thương.** Cần xem ngữ nghĩa, mức chồng lấp, các ký tự chặn và khả năng tối ưu của engine. Nhưng đây là tín hiệu đáng review.

### 5.2. Alternation với các nhánh chồng lấp

```regex
^(a|aa)+$
```

Hai nhánh đều có thể bắt đầu bằng `a`. Với input phù hợp và kết thúc không khớp, backtracking engine có thể thử nhiều cách chia ký tự `a` thành nhóm một hoặc hai ký tự.

Nếu ngôn ngữ cần chấp nhận một chuỗi chỉ có `a`, dùng:

```regex
^a+$
```

thường phản ánh nghiệp vụ rõ hơn.

### 5.3. Wildcard không giới hạn

Một pattern chứa nhiều `.*`, `.+` hoặc nhóm wildcard lặp có thể làm engine thử nhiều ranh giới khi một điều kiện sau đó thất bại.

Ví dụ một sanitizer cố tìm một marker bằng pattern tổng quát qua nhiều đoạn văn bản; nếu dữ liệu lớn, chi phí có thể tăng do nhiều điểm backtrack.

Không nên sửa bằng cách “thêm dấu hỏi lazy `.*?`” rồi cho rằng đã hết vấn đề. **Lazy quantifier đổi thứ tự thử, không tự loại bỏ mọi backtracking hoặc bảo đảm linear-time.**

### 5.4. Pattern unanchored áp dụng quá nhiều lần

Khi dùng `search` thay vì `fullmatch`, engine có thể thử pattern ở nhiều vị trí bắt đầu của input. Kết hợp với pattern có backtracking, một payload dài có thể làm chi phí lớn.

Nếu nghiệp vụ kiểm tra **toàn bộ ID**, hãy dùng `fullmatch` hoặc anchors phù hợp, chứ không dùng `search` rồi chỉ kiểm tra có match ở một đoạn bất kỳ.

### 5.5. Backreferences và tính năng nâng cao

Backreferences cho phép một phần regex tham chiếu nội dung đã match trước đó. Đây là khả năng mạnh nhưng cũng làm phân tích worst-case phức tạp hơn; các engine giới hạn/linear-time thường không hỗ trợ một số tính năng này.

Nếu chức năng chỉ là validator ID, email đơn giản hoặc token, việc cần backreference, lookbehind phức tạp hoặc nested groups là dấu hiệu nên **đặt lại yêu cầu nghiệp vụ**.

## 6. Vì sao “giới hạn input 64 ký tự” chưa chắc đủ?

Giới hạn input có giá trị: nó đặt trần kích thước dữ liệu và có thể giảm tác động thực tế. Nhưng với một pattern mà số bước có thể tăng cấp số nhân, ngay cả vài chục ký tự cũng có thể quá đắt trong một runtime cụ thể.

Ví dụ minh họa sự khác nhau giữa:
- Pattern đơn giản, 64 ký tự được kiểm tra bằng một lần scan.
- Pattern có rất nhiều cách phân nhóm, 64 ký tự có thể tạo không gian thử lớn.

**Không nên bỏ giới hạn độ dài** chỉ vì đã sửa pattern: input dài vẫn làm tiêu tốn memory, thời gian parse, network, logs và số lần kiểm tra ở downstream.

Chính sách đầy đủ phải kết hợp:
1. Sửa hoặc thay pattern có worst-case xấu.
2. Giới hạn input theo yêu cầu nghiệp vụ.
3. Giới hạn số pattern, match attempts và số record.
4. Đặt ngân sách CPU/wall time hoặc cô lập worker khi cần.
5. Giới hạn concurrency và rate theo principal/tenant.
6. Đo và giám sát latency thực tế.

### 6.1. Không cắt chuỗi một cách âm thầm

```javascript
// KHÔNG NÊN nếu cắt thay đổi ngữ nghĩa của identifier.
const checked = userId.slice(0, 64);
```

Hai định danh khác nhau có thể trùng khi bị cắt. Nếu ID tối đa 64 ký tự, hãy **từ chối input dài hơn 64**, không tự ý đổi dữ liệu.

### 6.2. Giới hạn bytes và characters

Với Unicode, một chuỗi có thể có số bytes UTF-8, code units và grapheme clusters khác nhau. Một API có thể đặt trần:
- **Request bytes** để bảo vệ transport/parse.
- **Số code points hoặc code units** theo cách engine xử lý regex.
- **Số ký tự nghiệp vụ** nếu cần UX.
- **Tổng số phép đánh giá** để bảo vệ CPU.

Đừng ghi một ngưỡng `length <= 1000` rồi giả định mọi runtime đo cùng đơn vị. Đặt và test chính xác ngưỡng theo parser/engine được dùng.

## 7. Rủi ro xuất hiện ở đâu trong pipeline?

```mermaid
flowchart TD
    A["Client / webhook / logs / DB / queue"] --> B["API parser + body limit"]
    B --> C{"Regex source do ai quyết định?"}
    C -->|"Developer"| D["Audit fixed pattern"]
    C -->|"User hoặc tenant"| E["Pattern policy / restricted grammar"]
    D --> F["Input schema + length limit"]
    E --> F
    F --> G["Bounded match engine hoặc isolated worker"]
    G --> H{"Trong ngân sách?"}
    H -->|"Không"| I["Reject / timeout / metric"]
    H -->|"Có"| J["Kết quả validation"]
    J --> K["Authorization + business action"]
    L["Rate/concurrency/resource limits"] --> G
```

Cần hỏi rõ:
- Regex chạy **trước authentication** hay sau authentication?
- Input đến từ người dùng trực tiếp hay từ dữ liệu đã lưu?
- Cùng pattern được chạy **mấy lần cho mỗi request**?
- Có bao nhiêu regex được chạy cho mỗi record/field?
- Các pattern có được compile một lần hay compile lại theo request?
- Engine chạy trên event loop, một request thread, batch worker hay database?
- Timeout ở HTTP layer có thực sự dừng regex đang chạy không?

Nếu một request time out ở gateway nhưng backend vẫn đang match, khả năng phục vụ của service vẫn có thể bị suy giảm.

## 8. ReDoS và regex injection: không nên nhầm

**Regex injection** là khi dữ liệu điều khiển cấu trúc regex pattern. Ví dụ một ứng dụng tạo regex bằng cách nối trực tiếp chuỗi tìm kiếm của user:

```javascript
// KHÔNG NÊN: queryText trở thành regex source.
const pattern = new RegExp(queryText, "i");
const found = pattern.test(documentText);
```

Người dùng có thể đưa những ký tự được regex parser hiểu như group, repetition, alternation hoặc anchors. Khi ứng dụng định tìm **literal text**, việc dùng `RegExp` động thay vì string search đã mở một ngôn ngữ biểu thức mạnh hơn nhu cầu.

**ReDoS** là tác động hiệu năng có thể phát sinh từ regex mơ hồ. Nó có thể xảy ra ngay cả khi:

```javascript
// Regex source cố định, input chưa tin cậy.
const pattern = /^(a+)+$/;
const ok = pattern.test(untrustedInput);
```

Tóm lại:
- **Regex injection** nói về quyền điều khiển *pattern source*.
- **ReDoS** nói về *chi phí đánh giá regex*.
- Regex injection có thể dẫn tới ReDoS nếu pattern do user đưa vào quá tốn tài nguyên.
- Một pattern cố định dễ tổn thương vẫn có thể bị ReDoS chỉ với input.

### 8.1. Nếu tìm literal, tránh dynamic regex

```javascript
function containsLiteral(haystack, needle) {
  if (typeof haystack !== "string" ||
      typeof needle !== "string") {
    throw new TypeError("Text required");
  }

  if (haystack.length > 20_000 || needle.length > 100) {
    throw new RangeError("Input outside policy");
  }

  return haystack.includes(needle);
}
```

`String.prototype.includes` tìm một chuỗi literal, không giải thích `needle` như regex source. Nếu bài toán chỉ là tìm “có chứa từ khóa không”, đây thường là lựa chọn **ít chức năng hơn và dễ review hơn**.

Đôi khi cần regex có khả năng match biến thể. Khi đó hãy giới hạn cú pháp hoặc dùng một bộ chọn mẫu đã được định nghĩa từ trước.

## 9. Giải pháp ưu tiên: thay regex bằng validation rõ nghĩa

Nhiều regex trở nên phức tạp vì nó đang cố gắng biểu đạt **toàn bộ luật nghiệp vụ** bằng một ngôn ngữ so khớp.

Ví dụ một mã ticket có hợp đồng:
- Bắt đầu `T-`.
- Sau đó là 1–12 chữ số ASCII.
- Không có khoảng trắng.
- Không có ký tự khác.

Có thể viết regex đơn giản:

```regex
^T-[0-9]{1,12}$
```

Hoặc một validator thủ công nhỏ:

```javascript
function isTicketId(value) {
  if (typeof value !== "string") return false;
  if (value.length < 3 || value.length > 14) return false;
  if (!value.startsWith("T-")) return false;

  for (let i = 2; i < value.length; i++) {
    const code = value.charCodeAt(i);
    if (code < 48 || code > 57) return false;
  }
  return true;
}
```

Code này chạy với số bước tỷ lệ độ dài chuỗi đầu vào và **không có regex backtracking**. Với hợp đồng nghiệp vụ rất hẹp, nó dễ phân tích hơn một regex đa nhóm/multi-alternation.

### 9.1. Thử trình phân tích chuyên dụng thay vì regex khổng lồ

- **Email:** dùng library parse/validate theo tiêu chuẩn và **email verification flow** khi cần; một regex “RFC-complete” có thể vừa phức tạp vừa sai semantics.
- **URL:** dùng URL parser, scheme/host/path allowlist; regex duy nhất không xử lý hết các quy tắc URL.
- **Số điện thoại:** dùng parser theo vùng/quốc gia với schema và normalization rõ.
- **JSON/XML:** dùng parser đúng định dạng, không viết regex trích toàn bộ cấu trúc.
- **Path và filename:** dùng path parser và authorization, không chỉ regex.
- **HTML:** dùng DOM parser/sanitizer phù hợp, không cố lọc markup bằng regex tổng quát.

Không có nghĩa regex luôn nguy hiểm. Vấn đề là **cho regex gánh vai trò của một parser và chính sách nghiệp vụ quá rộng**.

## 10. Refactor một regex có backtracking mơ hồ

Bắt đầu từ ví dụ:

```regex
^(a+)+$
```

Đặt lại yêu cầu: “Chuỗi chỉ gồm một hoặc nhiều chữ `a`.” Biểu thức phù hợp:

```regex
^a+$
```

Các nguyên tắc refactor:

1. **Bỏ lặp chồng lặp** nếu ngữ nghĩa không cần.
2. **Làm các nhánh tách biệt** khi có thể; tránh alternatives tiêu thụ cùng tiền tố theo nhiều cách.
3. **Dùng character classes rõ ràng** thay cho wildcard quá rộng.
4. **Giới hạn repetitions** theo hợp đồng nghiệp vụ, nhưng nhớ rằng bound quá lớn vẫn có thể tốn chi phí.
5. **Anchor toàn bộ chuỗi** cho validator toàn chuỗi; không dùng `search` khi cần `fullmatch`.
6. **Bỏ lookaround/backreference không cần** và cân nhắc parser riêng.
7. **Kiểm thử giá trị thất bại gần match**, không chỉ happy path.
8. **Đảm bảo refactor giữ đúng ngôn ngữ chấp nhận** trước khi deploy.

### 10.1. Possessive quantifier và atomic group

Một số backtracking engines hỗ trợ **possessive quantifiers** hoặc **atomic grouping** để ngăn engine quay lại một số lựa chọn. Đây có thể là biện pháp có ích **trong engine hỗ trợ**, nhưng:
- Cú pháp và tính năng khác giữa Java, Python và JavaScript.
- Có thể thay đổi tập chuỗi được chấp nhận.
- Không tự giải quyết mọi regex phức tạp.
- Cần test syntax, semantics và performance theo phiên bản engine.
- Nếu bài toán chỉ cần ký tự đơn giản, **simplify pattern** thường dễ kiểm chứng hơn.

Không sao chép `++` hoặc `(?>...)` vào mọi runtime với giả định engine nào cũng hỗ trợ hoặc có hiệu quả tương đương.

### 10.2. Lazy quantifier không phải “bật safe mode”

```regex
.*?
```

Dấu `?` làm repetition *lazy* trong những engine tương ứng, tức ưu tiên khớp ít hơn trước. Nó **không áp đặt số bước tối đa**, không chặn mọi backtracking và không thay thế kiểm tra cấu trúc.

## 11. Chọn regex engine có bảo đảm độ phức tạp phù hợp

Một số engine được thiết kế quanh finite automata và có **bảo đảm linear-time matching theo độ dài input đối với pattern cố định trong tập cú pháp hỗ trợ**, hoặc có bound worst-case rõ ràng hơn backtracking engines.

Các ví dụ thường được nhắc tới:
- **RE2** (C++, các binding tương ứng): tránh backtracking cấp số nhân trong tập tính năng hỗ trợ.
- **RE2/J** (Java): engine Java theo hướng linear-time regex, không tương đương mọi tính năng `java.util.regex`.
- **Go `regexp`**: sử dụng implementation theo mô hình RE2, hướng tới thời gian match tuyến tính trong giới hạn mô hình engine.
- **Rust `regex` crate**: tập tính năng được giới hạn để hỗ trợ bounded/linear-time searching với cấu hình mặc định và pattern cố định.

### 11.1. Những đánh đổi

| Tiêu chí | Backtracking engine giàu tính năng | Linear-time/automata-style engine |
| --- | --- | --- |
| Backreferences/lookaround | Có thể được hỗ trợ | Thường giới hạn hoặc không hỗ trợ |
| Tính biểu đạt | Rộng | Cố ý hẹp |
| Worst-case backtracking | Có thể phi tuyến mạnh | Tránh kiểu catastrophic backtracking truyền thống |
| Pattern user nhập | Cần đánh giá kỹ | Vẫn cần syntax/size/compile resource limits |
| Porting regex | Có thể dùng cú pháp hiện có | Có thể phải viết lại pattern |
| Availability | Cần timeout/quota/test | Vẫn cần resource budget tổng thể |

**Không đánh đồng linear-time matching với tài nguyên vô hạn.** Một pattern dài vẫn có thể tốn compile time/memory; text rất lớn vẫn tốn scan; gọi match hàng triệu lần vẫn gây DoS. Cần ngân sách cho **pattern length, input length, compilation và số lượt đánh giá**.

### 11.2. Không có cờ “đổi engine” phổ quát

JavaScript `RegExp`, Python `re` và Java `Pattern` không mặc nhiên đổi sang RE2 khi thêm một flag. Muốn bảo đảm theo mô hình RE2 phải **dùng thư viện/engine thực sự**, xử lý differences và test feature compatibility.

Không cho user nhập một regex có backreference rồi silently chuyển thành một regex khác. Nếu engine không hỗ trợ, nên **từ chối rõ ràng**, tránh thay đổi semantics một cách bí mật.

## 12. JavaScript/Node.js: event loop có thể bị chặn bởi regex đồng bộ

Trong Node.js, `RegExp.prototype.test` thường chạy **đồng bộ**. Nếu một phép match quá lâu, nó có thể chiếm event loop và làm:
- Request khác không được xử lý.
- Timer và callbacks không được chạy đúng lúc.
- Health checks bị trễ.
- Thời gian phản hồi p95/p99 tăng mạnh.
- Proxy thấy timeout trong khi backend vẫn bận CPU.

Ví dụ code có nguy cơ:

```javascript
// KHÔNG NÊN: pattern tốn chi phí trên input từ request.
const vulnerable = /^(a+)+$/;
function accepts(value) {
  return vulnerable.test(value);
}
```

**Không dùng `Promise.race` với `setTimeout` để khẳng định đã đặt timeout cho regex đồng bộ.** Một regex đang chạy trên chính event loop có thể khiến callback timer **không có cơ hội thực thi** cho đến khi match kết thúc.

### 12.1. Dùng pattern đơn giản và input schema cho ID

```javascript
function parseSafeId(input) {
  if (
    typeof input !== "string" ||
    input.length === 0 ||
    input.length > 64
  ) {
    throw new TypeError("Invalid identifier");
  }

  // Một character class đơn, được giới hạn độ dài.
  if (!/^[A-Za-z0-9_-]{1,64}$/.test(input)) {
    throw new TypeError("Invalid identifier");
  }

  return input;
}
```

Đây là ví dụ **validation chặt theo nghiệp vụ**, không phải hàm sanitize mọi input. Ký tự Unicode, email và tên người không nên dùng cùng regex chỉ vì nó dễ chứng minh hiệu năng.

### 12.2. Cô lập trong Worker Thread khi thực sự cần chạy regex rủi ro

Nếu sản phẩm buộc hỗ trợ regex do user/tenant cấu hình trong Node.js, một lớp phòng vệ có thể là **chạy match trong Worker Thread riêng**, giới hạn kích thước input/pattern, đặt deadline ở thread điều phối và **terminate worker** khi quá ngân sách.

**File minh họa `regex-worker.mjs`:**

```javascript
import { parentPort, workerData } from "node:worker_threads";

try {
  const { patternSource, value } = workerData;

  // Worker không có access tới secret hoặc service objects của app.
  // Việc compile vẫn có thể tốn tài nguyên: cần budget/isolation.
  const expression = new RegExp(patternSource, "u");
  const result = expression.test(value);

  parentPort.postMessage({ ok: true, result });
} catch {
  parentPort.postMessage({
    ok: false,
    error: "Regex cannot be evaluated",
  });
}
```

**File minh họa `bounded-regex.mjs`:**

```javascript
import { Worker } from "node:worker_threads";

export function testRegexWithBudget(
  patternSource,
  value,
  deadlineMs = 100
) {
  if (
    typeof patternSource !== "string" ||
    typeof value !== "string" ||
    patternSource.length === 0 ||
    patternSource.length > 256 ||
    value.length > 4096
  ) {
    return Promise.reject(new Error("Input exceeds policy"));
  }

  return new Promise((resolve, reject) => {
    const worker = new Worker(
      new URL("./regex-worker.mjs", import.meta.url),
      { workerData: { patternSource, value } }
    );

    let settled = false;

    const finish = (error, result) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      if (error) reject(error);
      else resolve(result);
    };

    const timer = setTimeout(() => {
      finish(new Error("Regex deadline exceeded"));
      void worker.terminate();
    }, deadlineMs);

    worker.once("message", (message) => {
      if (!message.ok) {
        finish(new Error(message.error));
      } else {
        finish(null, message.result);
      }
    });

    worker.once("error", (error) => finish(error));
    worker.once("exit", (code) => {
      if (!settled) {
        finish(new Error("Worker ended with code " + code));
      }
    });
  });
}
```

**Giới hạn của ví dụ:**

- Đây là minh họa về **deadline và isolation**, không phải một sandbox an toàn đầy đủ cho regex do attacker điều khiển.
- Worker Thread dùng chung process và nhiều tài nguyên; không nên trao worker các object/secret đặc quyền.
- `worker.terminate()` là cơ chế ngắt worker, nhưng chi phí khởi tạo, chấm dứt và xử lý lỗi vẫn cần kiểm thử ở môi trường thật.
- Một attacker gửi nhiều requests có thể tạo quá nhiều workers. **Phải có worker pool/concurrency cap, request rate limit, CPU/RAM budget và job queue**.
- Hạn 100 ms chỉ là giá trị minh họa; thực tế phụ thuộc latency SLO và máy chủ.
- Pattern rất dài hoặc nhiều jobs còn gây compile/memory DoS. Cần quota cả **compilation và matching**.
- Nếu được, tốt hơn **không nhận regex tự do** hoặc dùng engine có bound phù hợp.
- Worker threads không tương đương process/VM sandbox đối với code thực thi; không dùng như cơ chế cách ly bí mật.
- Để dễ kiểm thử, tạo worker/file theo phiên bản Node hỗ trợ `new URL(..., import.meta.url)` và cấu hình module phù hợp.

Một giải pháp production có thể dùng process/container job runner với CPU limit và deadline được quản lý ngoài tiến trình nếu muốn giảm blast radius hơn.

## 13. Python: `re` không có timeout tổng quát cho mọi `match`

Python `re` cung cấp API phổ biến như `fullmatch`, `search` và `findall`. Trên các pattern dễ backtrack, một match đồng bộ có thể mất nhiều thời gian.

Ví dụ validator đơn giản:

```python
import re

SAFE_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")

def parse_id(value: object) -> str:
    if type(value) is not str or not (1 <= len(value) <= 64):
        raise ValueError("Invalid ID")
    if SAFE_ID.fullmatch(value) is None:
        raise ValueError("Invalid ID")
    return value
```

`fullmatch` yêu cầu toàn bộ chuỗi phù hợp; pattern không có nhóm lặp mơ hồ và đã giới hạn kích thước. Không lặp match hàng triệu lần trên collection mà thiếu budget tổng.

### 13.1. Không dùng thread timeout giả để “kill” regex

Một cấu trúc như:

```python
# PSEUDOCODE: KHÔNG được xem là giải pháp hủy regex chắc chắn.
future = executor.submit(regex.fullmatch, user_text)
future.result(timeout=0.05)
```

có thể khiến thread chờ timeout, nhưng **không bảo đảm worker thread đang chạy regex đã dừng**. Nếu thread tiếp tục chiếm CPU, service vẫn có nguy cơ mất availability. Tương tự, timeout ở HTTP request không tự dừng việc xử lý đang chạy ở background.

Nếu buộc phải đánh giá pattern có rủi ro, dùng **process isolation thực sự có thể terminate** hoặc một engine/thư viện có hỗ trợ timeout phù hợp và đã được test, kết hợp quotas.

### 13.2. Thư viện `regex` bên thứ ba có timeout

Một số thư viện ngoài Python standard library, như package `regex`, hỗ trợ timeout cho thao tác so khớp. Ví dụ minh họa:

```python
import regex

def match_with_timeout(pattern: str, value: str) -> bool:
    if type(pattern) is not str or len(pattern) > 256:
        raise ValueError("Pattern outside policy")
    if type(value) is not str or len(value) > 4096:
        raise ValueError("Value outside policy")

    try:
        return regex.fullmatch(
            pattern,
            value,
            timeout=0.05,  # Giây, theo API của package regex.
        ) is not None
    except TimeoutError as exc:
        raise ValueError("Regex budget exceeded") from exc
```

**Đây không phải lời khẳng định package `regex` tự cô lập mọi tài nguyên**. Cần kiểm tra phiên bản/package cụ thể, khả năng timeout khi match/compile, CPU/memory/quota và concurrency. Không dùng timeout duy nhất để cho phép regex của user chạm vào đối tượng hệ thống khác.

### 13.3. Nếu input là dữ liệu định danh, bỏ regex động

```python
def is_ticket_code(value: object) -> bool:
    if type(value) is not str:
        return False
    if not (3 <= len(value) <= 14):
        return False
    if not value.startswith("T-"):
        return False
    return value[2:].isascii() and value[2:].isdigit()
```

Ví dụ trên thực hiện validation theo schema nhỏ, tránh một pattern phức tạp hoặc có thể bị thay đổi bởi user. Nếu hệ thống chỉ cần chữ số ASCII, phải kiểm tra rõ vì `str.isdigit()` có thể chấp nhận ký tự Unicode ngoài ASCII.

## 14. Java: `java.util.regex.Pattern` và quản trị thời gian chạy

Java `Pattern`/`Matcher` hỗ trợ regex khá giàu tính năng và có thể backtrack. Nếu pattern mơ hồ và input bất lợi, một thread xử lý request có thể chiếm CPU lâu, đặc biệt khi web thread pool có số lượng hạn chế.

Ví dụ định danh an toàn theo hợp đồng hẹp:

```java
import java.util.regex.Pattern;

public final class TicketIds {
    private TicketIds() {}

    private static final Pattern ID =
        Pattern.compile("[A-Za-z0-9_-]{1,64}");

    public static boolean isValid(String value) {
        return value != null
            && value.length() >= 1
            && value.length() <= 64
            && ID.matcher(value).matches();
    }
}
```

**Lưu ý:** `matches()` áp dụng pattern lên toàn bộ input, còn `find()` tìm match ở một phần. Dùng đúng semantics theo yêu cầu.

### 14.1. Thread interruption không phải regex timeout đáng tin mặc định

Một `Future.get(timeout, ...)` có thể hết thời gian chờ mà `Matcher.matches()` vẫn đang chạy; hủy task hoặc interrupt thread **không bảo đảm** mọi regex implementation sẽ ngừng ngay tại thời điểm mong muốn.

Nếu ứng dụng cần quyền kiểm soát thời gian nghiêm ngặt, ưu tiên:
- Tránh pattern có nguy cơ ReDoS.
- Dùng engine có bound như **RE2/J** nếu đáp ứng tính năng.
- Cô lập trong process với budget/hủy thực sự khi cần.
- Giới hạn input/pattern/concurrency và giám sát CPU.

### 14.2. Chọn RE2/J khi pattern không cần tính năng phức tạp

`RE2/J` là một thư viện Java thay thế một phần chức năng regex với mô hình phù hợp hơn cho worst-case matching. Cú pháp/API không hoàn toàn giống `java.util.regex`; hãy lập danh mục pattern hiện có, test compatibility và từ chối tính năng unsupported.

Không chỉ đổi import rồi coi như giữ nguyên semantics. Các tính năng như backreferences có thể không có và một số behavior Unicode/captures có thể khác.

## 15. Go `regexp` và Rust `regex`: tuyến tính không có nghĩa không cần quota

Go `regexp` triển khai tập regex hướng RE2, nhằm tránh catastrophic backtracking truyền thống. Tuy nhiên, nếu một API cho user nhập pattern:
- Pattern cần được compile, có thể có chi phí.
- Input rất dài vẫn cần scan.
- Nhiều lần match/replace trên một request vẫn tiêu thụ CPU.
- Memory và số jobs cần giới hạn.
- Cần kiểm tra các tính năng hỗ trợ và không hỗ trợ.

Ví dụ Go với pattern cố định:

```go
package validation

import "regexp"

var idPattern = regexp.MustCompile("^[A-Za-z0-9_-]{1,64}$")

func ValidID(s string) bool {
    if len(s) == 0 || len(s) > 64 {
        return false
    }
    return idPattern.MatchString(s)
}
```

Ở Go, `len(s)` đo bytes của UTF-8 string. Với ID ASCII theo schema ở trên điều đó phù hợp. Với văn bản Unicode, byte length và ký tự hiển thị không tương đương.

Rust `regex` crate cũng được thiết kế để tránh backtracking cấp số nhân đối với tập regex mà nó hỗ trợ. Nhưng vẫn cần giới hạn pattern/input/compile/call volume, đặc biệt khi người dùng tự cấu hình patterns.

**Không nói “dùng RE2 thì không thể bị DoS”**: ngay cả một phép duyệt tuyến tính cũng có thể làm cạn tài nguyên nếu bị gọi quá nhiều lần hoặc xử lý dữ liệu vô hạn.

## 16. Regex cho URL/email/HTML: nhiều nơi nên thay bằng parser

Một số pattern ReDoS thường nằm trong các validators được copy từ blog hoặc thư viện cũ, nhất là regex cố mô tả email/URL “đầy đủ” với nhiều groups và alternations.

Các vấn đề:
- Regex không mô hình hóa chính xác mọi luật canonicalization/normalization.
- Pattern lớn khó review worst-case behavior.
- Thêm feature mới dễ tạo ambiguity.
- Input có thể được decode/normalize **sau khi validation**, tạo khác biệt.
- Validator chỉ kiểm tra cú pháp chứ không kiểm soát quyền/đích.

**Ví dụ URL:**

```javascript
function parseApprovedDocsUrl(raw) {
  if (typeof raw !== "string" || raw.length > 2048) {
    throw new TypeError("Invalid URL");
  }

  let url;
  try {
    url = new URL(raw);
  } catch {
    throw new TypeError("Invalid URL");
  }

  if (
    url.protocol !== "https:" ||
    url.origin !== "https://docs.example.com" ||
    url.username !== "" ||
    url.password !== ""
  ) {
    throw new TypeError("Destination denied");
  }

  return url.href;
}
```

URL parser + origin allowlist giải quyết **ngữ nghĩa URL**, không cần một regex khổng lồ. Tuy nhiên, một URL hợp lệ cũng không tự chứng minh user có quyền xem tài nguyên hay backend được phép fetch URL ấy; những sink đó cần authorization/SSRF policy riêng.

**Ví dụ HTML:** nếu mục đích là xử lý HTML do user nhập, không viết regex “loại script tags” rồi tin nó ngăn XSS. Dùng HTML parser/sanitizer phù hợp hoặc hiển thị nội dung như text. ReDoS chỉ là một trong nhiều lý do một regex tùy tiện không phải HTML sanitizer.

## 17. Kiểm thử ReDoS mà không làm treo CI hoặc máy phát triển

Một sai lầm là chạy ngay pattern có nguy cơ với input rất dài trong **chính process test runner** rồi chờ xem bao lâu. Nếu regex chạy đồng bộ và thiếu cơ chế hủy, test có thể treo CI hoặc gây mất khả năng phục vụ của worker dùng chung.

Chiến lược an toàn:
1. Đánh giá pattern bằng static analysis và manual review.
2. Dùng những input rất ngắn, tăng dần theo ngân sách rõ.
3. Chạy trong **process/worker cô lập** có deadline và quota thật.
4. Thu thập timing, nhưng **không benchmark input dài trên production**.
5. Đặt trần input/pattern/test count.
6. Xác nhận cả semantics với các input hợp lệ và không hợp lệ.
7. Review các pattern đã tìm thấy trong framework configs, JSON Schema hoặc third-party packages.
8. Chạy regression tests sau mỗi thay đổi regex engine/library.

### 17.1. Dãy input “near miss”

Ví dụ test pattern `^(a+)+$` trên:
- `aaaa` (đầu vào có thể match).
- `aaaa!` (gần match, thất bại).
- `aaaaaa!` (một near miss dài hơn).
- `aaaaaaaa!` (thêm vài ký tự).

**Không cần tăng đến input lớn** để dạy khái niệm. Nếu muốn phân tích độ phức tạp, nên dùng một harness riêng với giới hạn chặt, không làm tăng vô hạn độ dài test case.

### 17.2. Đo elapsed time có giới hạn

Ví dụ minh họa Node.js với **regex đã được sửa**, không phải pattern nguy hiểm:

```javascript
import { performance } from "node:perf_hooks";

const pattern = /^[A-Za-z0-9_-]{1,64}$/u;
const samples = ["req-42", "abc_123", "a".repeat(64), "x!"];

for (const sample of samples) {
  const start = performance.now();
  const result = pattern.test(sample);
  const elapsedMs = performance.now() - start;

  console.log({
    length: sample.length,
    result,
    elapsedMs,
  });
}
```

Đây chỉ là **smoke/performance observation** của những input nhỏ. Nó không chứng minh worst-case linear time. Các phép đo rất nhỏ dễ nhiễu bởi warm-up/JIT/garbage collection.

### 17.3. Không viết test dựa vào timeout may rủi

Một unit test kiểu “phải chạy dưới 1ms trên mọi CI runner” có thể flake khi máy quá tải hoặc JIT thay đổi. Tốt hơn:
- Test pattern shape/grammar được phép.
- Dùng engine có bảo đảm tương ứng.
- Test budget bằng worker/process được thiết kế rõ.
- Dùng performance benchmarks theo ngưỡng có lý do, trên môi trường ổn định.
- Tách stress tests khỏi unit test hàng ngày.

**Mục tiêu là khả năng phục vụ ổn định, không phải một con số benchmark tuyệt đối không bối cảnh.**

## 18. Unit test Node.js: kiểm tra ID không nhận chuỗi ngoài schema

```javascript
import test from "node:test";
import assert from "node:assert/strict";

function parseSafeId(input) {
  if (
    typeof input !== "string" ||
    input.length === 0 ||
    input.length > 64 ||
    !/^[A-Za-z0-9_-]{1,64}$/.test(input)
  ) {
    throw new TypeError("Invalid identifier");
  }
  return input;
}

test("accepts IDs in schema", () => {
  assert.equal(parseSafeId("req_42"), "req_42");
  assert.equal(parseSafeId("A-01"), "A-01");
});

test("rejects invalid input without complex regex", () => {
  for (const value of [
    "",
    "a".repeat(65),
    "with space",
    "emoji🙂",
    "a\nb",
    null,
    123,
  ]) {
    assert.throws(() => parseSafeId(value), TypeError);
  }
});
```

Test này kiểm tra contract dữ liệu. Nó không phải unit test chứng minh bất kỳ regex tùy ý nào an toàn trước ReDoS.

## 19. Unit test Python: fullmatch và domain semantics

```python
import pytest

@pytest.mark.parametrize("value", [
    "ABC-123",
    "a_b",
    "9",
])
def test_valid_ids(value):
    assert parse_id(value) == value

@pytest.mark.parametrize("value", [
    "",
    "a" * 65,
    "has space",
    "a\nb",
    "a.b",
    None,
    42,
])
def test_invalid_ids(value):
    with pytest.raises(ValueError):
        parse_id(value)
```

Bộ test cần chạy với hàm `parse_id` từ mục 13. Nếu ứng dụng cần Unicode names hoặc email, dùng schema khác thay vì nới một regex ID thành một pattern phức tạp không review được.

### 19.1. Negative test với pattern user-supplied

Nếu sản phẩm cung cấp tính năng custom regex:
- Gửi pattern vượt length limit → từ chối trước compile.
- Gửi unsupported construct → từ chối.
- Gửi input vượt byte/codepoint limit → từ chối.
- Gửi số match attempts vượt budget → từ chối.
- Đẩy một pattern **near-miss nhỏ** qua worker để kiểm tra deadline code path.
- Giới hạn số jobs đồng thời và xác nhận backend không bị chiếm toàn bộ pool.
- Kiểm tra timeout không để orphan thread/process hoặc task còn tiêu CPU.
- Chỉ dùng dữ liệu test vô hại, không dùng hệ thống sản xuất.

Không đánh đồng `Future.result(timeout)` hoặc HTTP gateway timeout với khả năng **hủy thực thi thực sự**.

## 20. Monitoring: ReDoS là vấn đề availability có thể lan rộng

Một tác vụ regex tốn CPU có thể làm:
- Thread pool bão hòa.
- Node.js event loop delay tăng.
- p95/p99 request latency tăng nhanh.
- Requests xếp hàng và timeout.
- Worker retries tạo thêm tải.
- CPU utilization tăng nhưng throughput giảm.
- Autoscaling chạy nhiều instances mà không khắc phục pattern lỗi.
- Batch jobs import CSV/log bị đình trệ.
- Các dịch vụ upstream/downstream timeout dây chuyền.

Các chỉ số hữu ích:

| Chỉ số | Cách đọc | Lưu ý |
| --- | --- | --- |
| Regex evaluation duration | Thời gian mỗi match/compile | Tag bằng pattern ID, không log raw pattern nhạy cảm |
| Match attempts per request | Số lượt regex trên một request | Có thể khuếch đại chi phí |
| Input length/shape buckets | Mức kích thước và tỷ lệ reject | Không ghi raw PII |
| Event loop delay | Node.js có bị chặn không | Còn có nhiều nguyên nhân khác |
| Worker CPU/CPU throttling | Match hoặc task khác chiếm CPU | Không kết luận ReDoS chỉ từ CPU cao |
| Queue depth | Công việc tồn đọng | Cần xem retry/concurrency |
| Timeout/reject counts | Budget được kích hoạt | Có thể do lỗi cấu hình hoặc input thật |
| p95/p99 latency | Ảnh hưởng trải nghiệm | Cần phân tách endpoint và tenant |
| Rate per principal/IP | Mức lặp các requests bất lợi | Tránh false positives cho batch hợp lệ |
| Error rate | Ảnh hưởng availability | Theo dõi cả downstream |

### 20.1. Không log toàn bộ input rủi ro

Nếu ứng dụng phát hiện một chuỗi có thể gây ReDoS, không nên ghi nguyên input rất dài vào log. Điều đó có thể tạo **log amplification**, lộ dữ liệu và chi phí truyền tải.

Thay vào đó, ghi:
- Correlation ID do server quản lý.
- Endpoint/operation.
- Pattern ID hoặc version hash từ allowlist.
- Input length bucket.
- Thời gian match/timeout.
- Tenant/principal ID theo policy.
- Budget bị vi phạm.
- Kết quả reject.

Không ghi credential, session token hoặc nội dung riêng chỉ để debug một regex.

## 21. Quota và isolation: không chỉ timeout

Một hệ thống có custom rules có thể cần nhiều lớp:

1. **Authentication:** ai được đăng/publish pattern.
2. **Authorization:** pattern nào áp dụng lên dữ liệu nào.
3. **Syntax policy:** tập constructs được cho phép.
4. **Pattern size:** số ký tự/codepoints trong pattern.
5. **Compile limits:** CPU/memory và số lần compile.
6. **Input limits:** bytes/code units, số records.
7. **Match budget:** deadline và số attempts.
8. **Worker isolation:** thread/process/container tùy rủi ro.
9. **Concurrency:** worker pool size và queue length.
10. **Rate limits:** theo tenant/user.
11. **Caching:** compile pattern đáng tin theo version, không compile lặp cho mỗi input.
12. **Observability:** metric, rejection reason, alert.
13. **Rollback:** có thể vô hiệu hóa rule hoặc pattern gây vấn đề.
14. **Upgrade tests:** khi nâng regex engine, framework, parser.

### 21.1. Timeout có thể không bảo vệ caller như mong đợi

Nếu regex chạy đồng bộ **trong cùng thread** với timer thì timer không thể tự ngắt một vòng match đang bận.

Nếu regex chạy trong thread pool và caller timeout nhưng thread vẫn chạy, ta chỉ giới hạn thời gian **chờ của caller** chứ không giải phóng worker. Cần phương tiện hủy thực sự hoặc một **engine có bound**.

Nếu regex chạy trong process riêng, có thể dùng deadline ngoài process để terminate job, nhưng phải đảm bảo dọn worker/process và không làm mất quá nhiều tài nguyên khi số request cao.

### 21.2. Rate limit cũng không sửa pattern

Rate limiting giúp giảm số lượng request bất lợi, nhưng **một request đơn** vẫn có thể gây chậm đáng kể. Nếu pattern có catastrophic backtracking, cần **sửa pattern hoặc đổi engine** chứ không chỉ tăng rate limits.

## 22. Stored ReDoS: dữ liệu lưu trong DB, logs và workflow

Một chuỗi từ webhook có thể được lưu thành ticket description. Ngày hôm sau worker chạy regex để gắn tag ticket và phát thông báo. ReDoS có thể xảy ra **ở thời điểm worker xử lý**, không phải lúc nhận request.

```text
Webhook / user text
  -> SQL parameterized INSERT
  -> Database
  -> Background classifier
  -> Regex match trên toàn description
  -> Worker bị chiếm CPU
```

Prepared statements bảo vệ SQL sink nhưng **không biến input thành an toàn cho regex sink**.

Những đường tương tự:
- SIEM pattern do analyst nhập được áp dụng trên hàng triệu log lines.
- CSV importer có rule làm sạch bằng regex trên free text.
- Search service áp dụng custom regex lên kết quả database.
- Content moderation quét toàn bộ bài viết.
- Email gateway quét attachment metadata.
- Data export worker chạy regex cho từng dòng báo cáo.

**Second-order availability risk** đòi hỏi validate tại nơi regex được thực thi và kiểm soát tổng số lượt match.

### 22.1. Một regex nhanh x một triệu bản ghi vẫn có thể tốn

Ngay cả nếu match mỗi record là tuyến tính, tổng chi phí bằng **nhiều lần đánh giá nhân với lượng dữ liệu**. Vì thế phải giới hạn:
- Số record được quét.
- Số regex trên mỗi record.
- Số pattern do user tạo.
- Tổng CPU/timeout của job.
- Concurrency giữa các tenant.
- Kích thước data set và pagination.

Không suy rằng “không catastrophic backtracking” đồng nghĩa **job không thể DoS**.

## 23. Regex trong validation và authorization

Một lỗi bảo mật khác xảy ra khi ứng dụng nhầm kết quả regex với **quyền truy cập**.

Ví dụ:
- Request có mã sản phẩm match `^[A-Z0-9-]+$`.
- Backend dùng mã đó để truy vấn sản phẩm và trả dữ liệu.
- Nếu không kiểm tra owner/tenant, user vẫn có thể đọc sản phẩm của người khác.

Đó là **BOLA/IDOR**, không phải ReDoS. Một regex có thể chạy nhanh và chính xác nhưng vẫn không cấp được authorization.

Tương tự, một pattern dùng để phân loại log hoặc phát hiện hành vi không nên tự quyết định tài khoản có được khóa, dữ liệu có được gửi ra ngoài hoặc payout có được duyệt nếu người viết pattern có thể sửa rule đó tùy ý.

**Regex input validation và business authorization là hai ranh giới khác nhau**.

## 24. Mối liên hệ giữa ReDoS và các dạng injection khác

| Ngữ cảnh | Regex có thể làm gì? | Phòng vệ đúng sink |
| --- | --- | --- |
| SQL input validation | Kiểm tra format trước khi query | Prepared statements cho SQL, không chỉ regex |
| NoSQL JSON filter | Kiểm tra field/value | Typed query builder, chặn operator injection |
| OS command | Kiểm tra tên file/option | Không qua shell, option allowlist |
| LDAP/XPath | Kiểm tra dữ liệu cho filter | Escaping/binding theo parser riêng |
| Template/HTML | Tìm/replace text | Không dùng regex làm sanitizer tổng quát |
| URL/redirect | Kiểm tra string | Dùng URL parser, origin/scheme policy |
| Log processing | Trích trường hoặc phân loại | Structured logging và bounded matcher |
| CSV export | Làm sạch text | CSV writer + spreadsheet formula policy |
| Prompt injection | Phát hiện một số marker | Không dùng regex thay quyền tool và trust boundaries |
| Authentication/authorization | Kiểm tra ID/format | Subject/action/resource policy riêng |

Một regex “sanitize input” không giải quyết cùng lúc SQL injection, HTML injection, shell injection và ReDoS. **Mỗi sink có ngôn ngữ riêng** và độ phức tạp regex có thể trở thành một rủi ro mới trong lúc cố ngăn rủi ro cũ.

## 25. Phương pháp audit regex trong codebase

Khi review ReDoS, hãy lập **danh sách các điểm match** thay vì chỉ tìm pattern có chuỗi `)+`.

### 25.1. Những điều cần ghi nhận

- Pattern literal và nơi tạo `RegExp`/`Pattern`.
- Input từ request, logs, DB hoặc data ngoài.
- Dùng `test`, `match`, `search`, `replace`, `split` hay `findall`.
- Match toàn chuỗi hay tìm mọi match.
- Pattern được compile một lần hay mỗi request.
- Regex có được truyền qua config/plugin/custom rule không.
- Engine/phiên bản thực tế.
- Max input/pattern length và số attempts.
- Có timeout/isolation thực sự không.
- Những code paths chạy trước authentication.
- Những nơi worker/queue dùng lại cùng input.

### 25.2. Dấu hiệu đáng ưu tiên review

1. Regex dài với nhiều nested groups và repetitions.
2. Repetitions hoặc alternatives tiêu thụ cùng tập ký tự.
3. Wildcards gần nhiều optional groups.
4. Backreferences/conditional branches/complex lookaround.
5. Pattern do user/admin cấu hình.
6. Regex chạy trên email body, log lines hoặc tài liệu lớn.
7. Regex sử dụng cho mỗi record trong một loop lớn.
8. Regex trong library/validator lâu không được cập nhật.
9. Route middleware chạy trước xác thực.
10. Regex bị gọi lại sau khi một bước normalization làm input đổi nghĩa.

Đây là **heuristics cho review**, không phải một detector có thể chứng minh an toàn hoặc lỗ hổng tuyệt đối. Static analysis và fuzzing có thể giúp, nhưng vẫn cần hiểu semantics và engine.

## 26. Ma trận kiểm thử ReDoS

| Tình huống | Điều cần chứng minh | Kỳ vọng |
| --- | --- | --- |
| ID hợp lệ ngắn | Functionality | Chấp nhận nhanh và đúng |
| ID sai một ký tự | Failure path | Từ chối nhanh |
| Input dài hơn schema | Boundary | Từ chối trước match |
| Input là array/object/null | Type validation | Từ chối |
| Pattern nested quantifiers cũ | Regression review | Được refactor/loại khỏi production |
| Near-miss ngắn | Backtracking hotspot | Không xuất hiện chi phí bất thường |
| Literal search có ký tự regex | Regex injection | Không coi là syntax |
| Pattern user quá dài | Compile boundary | Từ chối |
| Pattern có unsupported syntax | Engine feature policy | Từ chối rõ ràng |
| Pattern user với backreference | Feature allowlist | Từ chối nếu engine/DSL cấm |
| Nhiều rules trên một record | CPU total budget | Hạn số lần match |
| Một rule trên nhiều records | Job budget | Hạn records/time |
| Regex worker vượt deadline | Isolation | Worker thực sự dừng và được dọn |
| Nhiều request tạo workers | Concurrency | Hạn pool/queue, không bão hòa |
| Regex trong Node event loop | Availability | Không chạy untrusted expensive pattern trực tiếp |
| Python thread chờ timeout | Cancellation | Không coi là đã kill worker |
| Java Future timeout | Cancellation | Không coi là đã ngắt match chắc chắn |
| Đổi sang RE2/J | Compatibility | Pattern được hỗ trợ, semantics đã test |
| Unicode input | Normalization/length | Giới hạn và policy nhất quán |
| Input từ DB/queue | Stored ReDoS | Áp cùng budget khi consume |
| Regex dùng trong logs | Data exposure | Không log raw input dài/secret |
| Validation pass nhưng sai tenant | Authorization | Service vẫn từ chối |
| Nâng engine/library | Regression | Chạy lại tests và benchmarks |
| CPU/latency spike | Operations | Alert và cơ chế disable rule |
| HTTP timeout nhưng backend bận | Resource cleanup | Có giới hạn/cancellation thực tế |

## 27. Tình huống thực tế: tùy chỉnh rule tìm kiếm trong log

Một nền tảng giám sát cho phép người dùng lưu regex để tìm sự kiện trong log. Mỗi lần mở dashboard, worker sẽ áp dụng các pattern lên hàng chục nghìn log lines.

Thiết kế ban đầu:

```javascript
// KHÔNG NÊN: pattern và log count không có policy.
const regex = new RegExp(request.query.pattern);
const matches = allLogLines.filter((line) => regex.test(line));
```

Những vấn đề:
1. User tự quyết định pattern source.
2. Không giới hạn compile complexity hoặc unsupported constructs.
3. Mỗi request có thể quét toàn bộ logs.
4. Text lines có độ dài không giới hạn.
5. Regex đồng bộ có thể chặn Node event loop.
6. Không có per-tenant CPU budget.
7. Logs có thể chứa thông tin riêng, cần quyền truy cập.
8. Mỗi dashboard refresh có thể lặp lại công việc tốn tài nguyên.
9. Lỗi regex có thể làm route ném exception và logging lớn.
10. Không có kill switch cho rule đã lưu.

### 27.1. Thiết kế đề xuất

**Bước 1 — xác định nhu cầu:** phần lớn tìm kiếm là literal substring, field equality hoặc bounded prefix search. Chọn API có kiểu cho những trường hợp đó:

```json
{
  "field": "message",
  "operator": "contains_literal",
  "value": "payment accepted"
}
```

**Bước 2 — hạn chế khi thật sự cần regex:** chỉ một nhóm user được cấp quyền tạo regex; dùng engine có mô hình worst-case phù hợp (chẳng hạn RE2), từ chối unsupported constructs.

**Bước 3 — giới hạn dữ liệu:** không cho scan toàn bộ logs không pagination; truy vấn trong khoảng thời gian hữu hạn, giới hạn records và bytes.

**Bước 4 — budget và isolation:** compile/match trên worker có concurrency cap; timeout/hủy thực sự, không dùng timeout giả trên event loop.

**Bước 5 — authorization:** lọc logs theo tenant/role **trước** khi đưa tới matcher, không để regex quyết định người dùng được xem những records nào.

**Bước 6 — output:** trả số lượng kết quả và các fields đã được cấp quyền; không log raw regex/input dài hoặc bí mật. Khi hiển thị log text trong HTML, vẫn dùng output encoding và DOM APIs an toàn.

**Bước 7 — audit và rollback:** lưu owner, version, pattern ID, chi phí, số lần timeout; cho phép disable rule ngay khi metric xấu.

### 27.2. Sơ đồ kiến trúc phù hợp hơn

```mermaid
flowchart TD
    A["User tìm kiếm logs"] --> B["Authentication / tenant authorization"]
    B --> C["Typed query / operator allowlist"]
    C --> D{"Literal hay regex?"}
    D -->|"Literal"| E["Bounded substring search"]
    D -->|"Regex được ủy quyền"| F["RE2-like engine / pattern policy"]
    E --> G["Dữ liệu đã scoping + row/byte limit"]
    F --> G
    G --> H["Bounded matcher job"]
    H --> I{"Có vượt budget?"}
    I -->|"Có"| J["Reject, metric, disable rule nếu cần"]
    I -->|"Không"| K["Kết quả được phân quyền"]
    K --> L["Safe HTML/JSON serialization"]
```

### 27.3. Câu hỏi thiết kế

- Khi cần tìm một từ khóa literal, vì sao dùng regex source tự do là quá nhiều quyền?
- Nếu RE2 giải quyết catastrophic backtracking, tại sao vẫn cần job limits?
- Nếu route chạy HTTP timeout, regex đang chạy trong worker có tự dừng không?
- Nếu pattern thuộc tenant A, có nên được chạy trên logs tenant B không?
- Một pattern hợp lệ nhưng chạy trên một triệu records có còn là DoS risk không?
- Cần lưu những metrics nào để phát hiện một rule có chi phí bất thường?
- Nếu user đổi một rule được lưu, làm sao bảo đảm worker dùng đúng phiên bản đã được kiểm tra?
- Khi hiển thị matches trong HTML, vì sao vẫn cần output encoding?

## 28. Những hiểu lầm thường gặp

**“Regex hợp lệ nghĩa là chạy nhanh.”** Không đúng. Regex syntax validity không nói lên worst-case cost.

**“Chỉ có regex do user viết mới bị ReDoS.”** Không đúng. Một regex cố định dễ backtracking vẫn có thể bị khai thác bằng input.

**“Giới hạn 1.000 ký tự là đủ.”** Không đủ với một pattern có độ phức tạp rất xấu; đồng thời có nhiều đơn vị length khác nhau.

**“Thêm `^` và `$` là xong.”** Anchors có thể giảm số vị trí thử và giúp đúng semantics, nhưng không tự sửa nested ambiguity.

**“Đổi greedy thành lazy là an toàn.”** Lazy vẫn có thể backtrack.

**“Thread timeout nghĩa là regex đã dừng.”** Không chắc. Phải kiểm tra phương thức hủy/cô lập thực tế.

**“HTTP timeout nghĩa là CPU được giải phóng.”** Không chắc. Backend hoặc worker có thể còn chạy.

**“RE2 không thể bị DoS.”** Một phép match tuyến tính vẫn có chi phí, đặc biệt với input lớn, nhiều patterns và lượng requests cao.

**“Regex validation thay thế SQL parameterization.”** Sai sink. Regex không bảo đảm query không bị injection nếu dữ liệu vẫn được nối thành SQL syntax.

**“Một regex lọc HTML có thể vừa chống XSS vừa chống ReDoS.”** Một regex tự chế thường không thay thế HTML sanitizer và có thể tạo thêm rủi ro availability.

**“CPU cao chắc chắn do ReDoS.”** CPU cao có nhiều nguyên nhân; cần metrics theo pattern ID, thời gian match, tỷ lệ input và callsites để kết luận.

## 29. Checklist code review: ReDoS

Khi một đoạn code dùng regex trên dữ liệu ít tin cậy:

1. **Nguồn regex pattern:** literal trong code, dependency, config hay user?
2. **Nguồn input:** HTTP, webhook, email, logs, DB, queue hay file?
3. **Engine/phiên bản:** JavaScript, Python `re`, Java `Pattern`, RE2/J, Go/Rust hay engine khác?
4. **Có nested repetitions hoặc overlapping alternatives không?**
5. **Có lookaround/backreferences hoặc wildcard mơ hồ không?**
6. **Có thể thay regex bằng validator đơn giản hoặc parser đúng domain không?**
7. **Có dùng search thay vì fullmatch khi nghiệp vụ cần toàn chuỗi không?**
8. **Input đã được giới hạn bytes/length theo đúng đơn vị chưa?**
9. **Pattern source có được giới hạn length/syntax/compile budget không?**
10. **Một request sẽ chạy regex bao nhiêu lần?**
11. **Regex có chạy trong vòng lặp nhiều records không?**
12. **Có timeout thực sự ngắt match/worker hay chỉ timeout chờ không?**
13. **Regex đồng bộ có thể chặn event loop hoặc web request thread không?**
14. **Có worker/process isolation và concurrency quota khi cần không?**
15. **Có rate limits theo principal/tenant và job scheduling không?**
16. **Có static review và negative tests với near-miss nhỏ không?**
17. **Có stress harness riêng với hard deadline, không treo CI không?**
18. **Có test semantics sau refactor và sau đổi engine không?**
19. **Có metric theo pattern ID, latency, timeouts và queue depth không?**
20. **Có cơ chế disable/rollback rule gây sự cố không?**
21. **Dữ liệu từ database/queue có được coi là untrusted tại match sink không?**
22. **Kết quả validation có bị hiểu sai thành authorization không?**
23. **Regex có bị dùng như SQL/HTML/shell/XPath sanitizer thay parser/encoding không?**
24. **Input/pattern/log có chứa secrets hoặc thông tin riêng không?**
25. **Thay đổi runtime/framework có chạy lại regression tests không?**

**Một kết luận code review tốt không chỉ nói “regex này không có `(.*)+`”.** Nó phải làm rõ **pattern, dữ liệu, engine, ngữ nghĩa, worst-case budget và cách hệ thống phục hồi nếu match tốn tài nguyên**.

## 30. Câu hỏi tự đánh giá

1. ReDoS khác regex injection như thế nào?
2. Vì sao một regex source cố định cũng có thể bị ReDoS?
3. `^(a+)+$` có điểm cấu trúc nào khiến backtracking engine có thể thử nhiều phương án?
4. Vì sao input gần match nhưng thất bại ở cuối đôi khi tốn thời gian hơn input thành công?
5. Tại sao không thể gán một độ phức tạp Big-O duy nhất cho một pattern trên mọi engine?
6. Một regex có thể không catastrophic nhưng vẫn gây DoS qua điều kiện vận hành nào?
7. Vì sao `String.includes` phù hợp hơn `new RegExp(userInput)` trong trường hợp tìm literal?
8. Vì sao `fullmatch` khác `search` trong validator toàn chuỗi?
9. Dấu `?` trong lazy quantifier có làm mọi regex an toàn không?
10. Có thể dùng `Promise.race` để ngắt regex đồng bộ đang chặn event loop không?
11. Trong Java/Python, timeout chờ một Future có bảo đảm worker bị dừng không?
12. Linear-time regex engine thường đánh đổi những tính năng nào?
13. Vì sao RE2 vẫn cần pattern/input/compile/CPU quotas?
14. Test input kiểu near-miss cần được chạy ở môi trường nào?
15. Nếu người dùng có quyền tạo regex tìm log, họ có quyền đọc mọi log không?
16. Vì sao dữ liệu đã lưu trong database vẫn có thể kích hoạt stored ReDoS?
17. Trong hệ thống xử lý CSV/log, vì sao tổng số regex invocations quan trọng?
18. Tại sao Unicode byte length và JavaScript string length không luôn giống nhau?
19. Một URL được regex cho qua có chắc là HTTPS origin được phép không?
20. Hai metric nào giúp phân biệt ReDoS với lỗi latency chung?
21. Khi refactor pattern, ngoài performance còn phải test điều gì?
22. Nếu không có regex engine có bound và cũng không có isolation, sản phẩm có nên hỗ trợ custom regex source không?

## 31. Tổng kết

**ReDoS** là rủi ro từ chối dịch vụ khi một **regular expression evaluation** tiêu thụ quá nhiều thời gian/CPU hoặc tài nguyên. Nguyên nhân điển hình trong các backtracking engines là **quá nhiều cách so khớp tương đương**, đặc biệt với nested quantifiers hoặc overlapping alternatives. Một chuỗi đầu vào nhỏ hơn nhiều so với body limit của API vẫn có thể kích hoạt sự khác biệt lớn giữa fast path và failure path trong một số engine.

Biện pháp ưu tiên là **chọn validator/parser đúng nghiệp vụ, bỏ những regex mơ hồ, giới hạn dữ liệu và tránh regex động không cần thiết**. Khi phải hỗ trợ pattern do user/tenant cung cấp, chọn **engine có mô hình worst-case phù hợp** hoặc grammar hạn chế, đặt compile/match budgets, giới hạn concurrency và dùng **isolation có khả năng hủy thực sự**. Timeout của HTTP request hoặc Future **không tự chứng minh** phép match đã dừng.

Cần bảo vệ cả runtime: quan sát CPU/event-loop delay/queue depth/p95-p99, kiểm thử input near-miss trong harness có deadline, quản lý phiên bản regex engine và có thể tắt rule lỗi. Và **không nhầm regex validation với authorization hoặc output encoding tại sink khác**.

Câu hỏi quan trọng nhất khi review: **“Nếu một người ngoài kiểm soát text hoặc pattern làm regex chạy lâu bất thường, hệ thống có thể chứng minh giới hạn chi phí và dừng công việc đó trước khi ảnh hưởng các request/tenant khác không?”**
