# Test pathological input — kiểm thử đầu vào bệnh lý để phát hiện Regex DoS (ReDoS)

> **Chương:** Regex và ReDoS  
> **Bài học:** Test pathological input  
> **Phạm vi:** Application Security — Injection Prevention  
> **Mục tiêu thực hành:** Kiểm thử regex trên dữ liệu không tin cậy **có giới hạn và cách ly**, không tạo tải không kiểm soát.

## Mục tiêu học tập

Sau khi học xong, bạn có thể:

1. Giải thích vì sao regex có thể xử lý dữ liệu đúng nhanh nhưng chậm bất thường với **near-miss input**.
2. Nhận diện nhóm **nested quantifiers, overlapping alternatives, ambiguous repetitions, unanchored search** và một số cấu trúc có rủi ro **catastrophic hoặc polynomial backtracking**.
3. Thiết kế bộ **pathological inputs nhỏ, có trần rõ ràng**, cùng ca hợp lệ, không hợp lệ, boundary, Unicode và dữ liệu dài.
4. Đo thời gian bằng đồng hồ monotonic, so sánh xu hướng theo độ dài input và tránh kết luận sai từ một phép đo.
5. Dùng **process isolation/timeout thực sự**, không dựa vào việc đo thời gian sau khi regex đã chạy xong.
6. Phân biệt engine **backtracking** với engine có bảo đảm thực thi tuyến tính trong phạm vi tính năng nhất định; biết giới hạn của JavaScript, Python, Java, .NET, Go và Rust.
7. Kiểm thử ở **đúng API và điểm sử dụng thực tế**: full match, prefix/search, validation, extraction, parser chain, gateway, batch processing và log pipeline.
8. Thiết kế CI, fuzzing/property-based tests, regression corpus, resource budgets và giám sát production mà không biến bài kiểm thử thành chính nguồn DoS.

## 1. Pathological input là gì?

Trong bài toán kiểm thử regex, **pathological input** là đầu vào khiến một pattern hoặc engine thực hiện khối lượng công việc **lớn bất thường** so với độ dài và mục đích của dữ liệu. Nó có thể chỉ gồm một ký tự lặp lại và một ký tự sai ở cuối.

Ví dụ một biểu thức có nested quantifiers:

```regex
^(a+)+$
```

Các chuỗi:

```text
aaaa
aaaaa
aaaaaa
```

có thể khớp nhanh. Nhưng chuỗi gần giống, có ký tự không được phép ở cuối:

```text
aaaa!
aaaaa!
aaaaaa!
```

buộc một số engine **backtracking** thử nhiều cách phân chia các ký tự `a` vào những lần lặp khác nhau trước khi kết luận thất bại.

**Không phải cứ có ký tự lạ hay input dài là pathological.** Tính bệnh lý phụ thuộc **sự tương tác giữa pattern, input, engine, API matching và các giới hạn tài nguyên**.

### Kết quả học tập quan trọng nhất

Đừng chỉ test **các chuỗi hợp lệ**. Hãy test **chuỗi suýt hợp lệ nhưng sai tại điểm làm engine phải xét nhiều phương án**, trong một **sandbox có deadline và input cap**.

## 2. ReDoS là lỗi gì trong module Injection Prevention?

**Regular Expression Denial of Service (ReDoS)** xảy ra khi việc áp dụng regex đối với dữ liệu do đối tượng ít tin cậy kiểm soát tiêu tốn CPU/thời gian quá lớn, dẫn đến chậm xử lý, cạn worker hoặc từ chối dịch vụ.

ReDoS có liên hệ với injection ở ranh giới **dữ liệu → interpreter**: regex engine diễn giải pattern rồi xử lý input dưới các quy tắc matching của nó. Tuy nhiên, **ReDoS không đồng nghĩa regex injection**:

- **Regex injection:** User có thể ảnh hưởng **pattern source** hoặc options/flags, làm thay đổi ngữ nghĩa tìm kiếm.
- **ReDoS với pattern cố định:** User chỉ cần kiểm soát **input string**, pattern có cấu trúc mơ hồ là đủ gây chậm.
- **Regex injection dẫn tới ReDoS:** User được nối vào pattern và có thể làm sinh pattern có chi phí bất thường.
- **Đường xử lý khác:** Một thư viện parser/validator/route matching có thể dùng regex ngầm; ứng dụng không gọi `RegExp` trực tiếp nhưng vẫn có đường ReDoS.

Các vấn đề khác như SQL injection, XSS, command injection cũng cần phòng vệ theo ngữ cảnh; **output encoding không sửa được regex có độ phức tạp xấu**.

## 3. Vì sao cần test pathological input riêng?

Nhiều bài test thông thường kiểm tra tính đúng:

```text
"abc" -> valid
"abc-123" -> valid
"abc!" -> invalid
"" -> invalid
```

Nhưng chúng không kiểm tra độ phức tạp khi độ dài tăng. Một pattern có thể pass hàng trăm unit tests và chỉ bị kẹt khi:

- Người dùng nhập chuỗi lặp dài với suffix không khớp.
- Một request JSON chứa một field “gần giống” identifier/email/URL.
- Một log line dài xuất hiện cuối file, không có delimiter kỳ vọng.
- Một API gửi hàng nghìn giá trị cần validate.
- Một regex search được áp lên text dài mà không có anchor/giới hạn.
- Một hệ thống xử lý message queue liên tục gặp vài input cùng dạng.
- Một rule do quản trị viên cấu hình có overlapping alternatives.

**Kiểm thử an toàn cần đánh giá cả tính đúng lẫn độ tăng chi phí theo kích thước**, không chỉ kết quả `true/false`.

## 4. Luồng gây ReDoS và chỗ đặt kiểm thử

```mermaid
flowchart TD
    A[Query / form / JSON / log / document / message] --> B[Untrusted input]
    B --> C[Decode / normalize / build field]
    C --> D[Regex API]
    E[Pattern + flags + engine] --> D
    D --> F{Chi phí xử lý theo n}
    F -->|Trong ngân sách| G[Accept / reject / extract]
    F -->|Quá lớn| H[CPU spike / worker stall / timeout]
    I[Input caps + safer grammar] --> D
    J[Engine selection + isolated timeout] --> D
    K[CI corpus + metrics] --> F
```

Cần ghi nhận **cả nguồn input, cách xây regex, engine và API được gọi**. Đo một regex riêng lẻ có thể không phản ánh đúng behavior nếu production:

- Dùng `search` thay vì `fullmatch`.
- Thực hiện normalization/decode trước khi match.
- Chạy nhiều pattern liên tiếp.
- Dùng global scanning hoặc replace trên toàn file.
- Không giới hạn số field/record được xử lý.
- Dùng engine/version khác với môi trường benchmark.

## 5. Độ phức tạp tuyến tính, đa thức và hàm mũ

Gọi `n` là độ dài input, với pattern và engine đã cố định.

| Hành vi | Dạng thời gian mang tính minh họa | Ý nghĩa khi n tăng |
| --- | --- | --- |
| Gần tuyến tính | `O(n)` | Input gấp đôi, chi phí thường tăng tương ứng |
| Đa thức | `O(n²)`, `O(n³)` | Input gấp đôi có thể tăng nhiều lần |
| Hàm mũ | `O(2^n)` hoặc tương tự | Thêm vài ký tự có thể làm chi phí tăng mạnh |
| Chi phí có overhead cố định lớn | `setup + match` | Cần phân biệt compile/khởi tạo với match |

**Độ phức tạp của regex không chỉ là ký hiệu pattern.** Engine có thể tối ưu hóa, cắt nhánh, dùng DFA/NFA hoặc một thuật toán khác; một số construct như backreference/backtracking có thể phá kỳ vọng tuyến tính.

Vì vậy, khi nói một regex “có nguy cơ exponential” cần nêu **engine/API và họ input**. Một phép đo đơn lẻ không đủ để chứng minh một độ phức tạp tiệm cận.

## 6. Backtracking và sự bùng nổ nhánh lựa chọn

Regex engine kiểu **backtracking** thử các khả năng khác nhau khi đường khớp hiện tại thất bại. Với pattern có nhiều cách chia một đoạn input thành các nhóm lặp, số đường thử có thể tăng rất nhanh.

Ví dụ:

```regex
^(a+)+$
```

Đối với chuỗi chỉ có `a`, engine có thể hoàn thành khi tìm được một cách ghép thành công. Với `a` lặp và `!` ở cuối, engine có thể phải thử lại nhiều cách trước khi thất bại.

**Mẫu pathological không nhất thiết cần payload đặc biệt**: đôi khi chỉ là một dấu chấm than cuối chuỗi. Phần thú vị nằm ở **giao điểm giữa pattern và input**, không ở ký tự `!`.

### Thử nghiệm có trần nhỏ

Chỉ cần các giá trị nhỏ như:

```text
a x 4 + !
a x 6 + !
a x 8 + !
a x 10 + !
a x 12 + !
```

để quan sát xu hướng trong môi trường cách ly. **Không tăng n vô hạn**, không thử với production endpoint và không dùng benchmark này như công cụ gây tải. Một engine có thể tối ưu khiến các mốc nhỏ chưa thấy chậm; khi đó dùng static analysis và chọn pattern an toàn hơn, không nhất thiết tăng lên mức nguy hiểm.

## 7. Near-miss input: đúng tiền tố, sai hậu tố

Một đặc điểm của nhiều ReDoS cases là input:

1. Thỏa các phần lặp/nhánh trong pattern.
2. Có **đủ nhiều cách phân tích**.
3. **Thất bại muộn** ở suffix, anchor hoặc điều kiện bắt buộc.

Ví dụ một pattern email-like không phù hợp:

```regex
^([a-z]+)+@example[.]test$
```

Một chuỗi `abc@example.test` có thể khớp nhanh. Một họ input bệnh lý có thể có nhiều chữ cái trước `@` nhưng không có suffix cuối đúng, làm một số backtracking engines thử nhiều cách chia phần `([a-z]+)+`.

**Không dùng pattern này để validate email trong ứng dụng thật.** Regex email domain tổng quát khó đúng theo toàn bộ chuẩn; nghiệp vụ nên dùng parser phù hợp, giới hạn độ dài và xác minh email khi cần. Ví dụ chỉ nhằm giải thích cách tạo *near-miss*.

### Ba loại input nên có trong corpus

| Nhóm | Ví dụ khái niệm | Mục tiêu |
| --- | --- | --- |
| Match thành công | Tiền tố và hậu tố đều đúng | Đo fast-path và tính đúng |
| Fail sớm | Ký tự đầu đã sai | Đo đường lỗi đơn giản |
| Fail muộn / near-miss | Phần lặp đúng nhưng suffix cuối sai | Tìm backtracking bệnh lý |

Nếu chỉ dùng input ngẫu nhiên, bộ fuzz có thể hiếm khi tự tạo đúng cấu trúc “gần khớp” để lộ vấn đề.

## 8. Nested quantifiers: dấu hiệu cần review

Các mẫu có lượng từ lồng nhau đôi khi cần chú ý:

```regex
(a+)+
(.*)+
([A-Za-z]*)*
```

Nhưng không thể kết luận **mọi nested quantifier chắc chắn gây ReDoS**: anchors, alphabet, suffix, tính mơ hồ, engine optimizations và input đều ảnh hưởng.

**Câu hỏi review:**

- Một đoạn input có nhiều cách chia thành các lần lặp không?
- Các lần lặp có thể nhận cùng ký tự không?
- Pattern có đoạn suffix bắt buộc khiến engine thất bại muộn không?
- Có anchor `^`/`$` hoặc dùng `fullmatch` phù hợp để tránh nhiều điểm bắt đầu không?
- Input từ user có thể dài và chủ động điều khiển cấu trúc lặp không?
- Engine có dùng backtracking không và có timeout/budget hiệu lực không?

**Ưu tiên** rewrite grammar thành một lượng từ duy nhất hoặc một parser/tokenizer chuyên dụng, thay vì tìm cách “escape input” để chữa pattern có cấu trúc bất lợi.

## 9. Overlapping alternatives: các nhánh nhận cùng ký tự

Một ví dụ giáo khoa:

```regex
^(a|aa)+$
```

Chuỗi `aaaa!` có thể khơi gợi nhiều cách phân chia giữa nhánh `a` và `aa` rồi thất bại ở cuối.

**Không chỉ tìm dấu `+` lồng nhau.** Một phép lặp qua các alternatives có overlap cũng có thể làm số trường hợp lựa chọn tăng.

Các dấu hiệu khác:

```regex
^(x|xx)+y$
^([A-Za-z]+|[A-Za-z0-9]+)+$
```

Ở pattern thứ hai, các nhánh có tập ký tự giao nhau; độ phức tạp cụ thể còn tùy engine, anchors và input.

### Hướng cải tiến

- Làm các nhánh **mutually exclusive** nếu grammar cho phép.
- Tách validation thành nhiều bước rõ kiểu thay vì một regex nhiều lựa chọn mơ hồ.
- Dùng character class hoặc parser có state tuyến tính.
- Có thể dùng atomic groups/possessive quantifiers ở engine hỗ trợ, nhưng phải kiểm tra **semantics**, vì việc cắt backtracking có thể làm thay đổi tập chuỗi được chấp nhận.
- Dùng engine có bảo đảm tuyến tính khi pattern thuộc subset hỗ trợ.

## 10. Super-linear không có nghĩa chỉ có exponential

Một pattern có thể không bùng nổ kiểu `2^n` nhưng vẫn chậm khi input lớn.

Ví dụ cấu trúc có thể tạo nhiều điểm bắt đầu và nhiều lần quét:

```regex
a.*b
```

Nếu dùng `search` trên một chuỗi dài có nhiều `a` nhưng không có `b`, một số backtracking implementations có thể thử từ nhiều vị trí và quét phần còn lại nhiều lần. Chi phí còn phụ thuộc optimization của engine.

Một cấu trúc đáng review khác:

```regex
^.*a.*b.*$
```

Khi input có nhiều ký tự thuộc phần `.*` nhưng không có một thành phần bắt buộc, việc phân chia giữa các wildcard có thể gây thử lại nhiều phương án.

**Không suy ra runtime chỉ từ việc nhìn có `.*`**. Công cụ kiểm thử phải dùng đúng engine và tình huống matching, nhưng static analysis giúp ưu tiên pattern cần đánh giá.

## 11. Full match, prefix match và unanchored search

Một pattern có thể hành xử khác giữa:

```python
re.match(pattern, value)
re.search(pattern, value)
re.fullmatch(pattern, value)
```

Trong Python:

- `match` tìm sự khớp tại đầu chuỗi, **không nhất thiết yêu cầu hết chuỗi**.
- `search` tìm một vị trí trong chuỗi nơi có match.
- `fullmatch` yêu cầu toàn bộ chuỗi khớp.
- Anchors `^`/`$` có semantics cần kiểm tra, đặc biệt với newline và flags; `$` trong nhiều engine có thể khớp trước newline kết thúc.

Khi validate một identifier, thường dùng **fullmatch** hoặc anchors tuyệt đối phù hợp engine. Không chỉ để giảm rủi ro ReDoS: prefix acceptance có thể gây bypass validation.

Ví dụ:

```python
import re

SAFE_ID = re.compile(r"[a-z0-9_-]{1,64}", re.ASCII)

def valid_id(value: object) -> bool:
    return (
        isinstance(value, str)
        and SAFE_ID.fullmatch(value) is not None
    )
```

Hàm còn phải được dùng sau khi áp **input size limit** ở request schema; giới hạn số ký tự trong regex không tự bảo đảm mọi tầng decode/normalization hay mọi field khác đều được giới hạn.

## 12. Flags có thể thay đổi tính đúng và chi phí

Các flags thường gặp:

- Case-insensitive matching.
- Multiline mode cho `^`/`$`.
- Dot-all mode khiến `.` khớp newline.
- Unicode/casefold normalization.
- Global searching hoặc replace-all.
- Engine-specific modes/optimizations.

Ví dụ:

```javascript
const pattern = /^[a-z0-9_-]{1,64}$/i;
```

Pattern này có thể có **Unicode case folding semantics** khác `[A-Za-z0-9_-]` không flags trong các engine/modes. Nếu business chỉ cần ASCII identifier, dùng character class cụ thể, không chỉ dựa vào `i` hoặc locale-agnostic assumptions.

**Test phải ghi rõ** pattern source, flags, engine version và method. Cùng pattern text nhưng khác flags/method có thể cho kết quả hoặc chi phí khác.

## 13. Input decoding, normalization và độ dài thực tế

Input từ URL, JSON, HTML form hoặc message queue có thể được:

1. URL percent-decoded.
2. JSON string decoded.
3. Unicode-normalized.
4. Trimmed hoặc casefolded.
5. Concatenated từ nhiều fields.
6. Đưa vào regex.

Một byte cap ở HTTP layer **không thay** character/code-point cap tại regex nếu pipeline tạo ra chuỗi lớn hơn do decompression hoặc mapping. Ngược lại, `len`/`length` trong mỗi ngôn ngữ có thể đếm code points, code units hoặc bytes khác nhau.

### Một pipeline minh họa

```text
HTTP body bytes
    ↓
JSON parser
    ↓
String value
    ↓
Unicode normalization nếu hợp đồng cần
    ↓
Length + type validation
    ↓
Regex match
```

**Validate đúng representation sẽ đưa vào engine.** Đừng đo một chuỗi “nguyên bản” rồi production lại regex-match dữ liệu sau decode/normalize khác với tập test.

Với Unicode, test các nhóm:

- ASCII bình thường.
- Ký tự kết hợp (combining marks).
- Nhiều code points biểu diễn hình thức giống nhau.
- Emoji/surrogate pairs theo môi trường.
- Line separators và control chars.
- Rất nhiều ký tự không thuộc alphabet cho phép.

**Không cố dùng một regex phức tạp để giải quyết normalization, authorization và parsing cùng lúc**.

## 14. Pattern do user cung cấp khác input do user cung cấp

Đối với `new RegExp(rawPattern)` hoặc `re.compile(rawPattern)`, người dùng kiểm soát **ngữ pháp regex**, không chỉ dữ liệu. Đây là một vấn đề quyền riêng.

Anti-pattern:

```javascript
// KHÔNG NÊN cho khách hàng tự gửi arbitrary regex nếu chỉ cần search literal.
const regex = new RegExp(req.query.pattern);
return regex.test(documentText);
```

Nếu người dùng chỉ cần tìm một chuỗi literal, **đừng đưa nó vào regex**:

```javascript
const term = String(req.query.term ?? "");
if (term.length > 100) throw new Error("Từ khóa quá dài");

const found = documentText.includes(term);
```

Nếu sản phẩm thật sự cho viết regex:

- Dùng engine/restricted syntax phù hợp hoặc service riêng có sandbox.
- Đặt limits cho pattern length, input length, match count và time.
- Có policy về lookarounds, backreferences, nested repetitions hoặc các construct không được hỗ trợ.
- Không cho user chọn flags tùy ý không được review.
- Phân quyền chức năng, giới hạn số rule và độ phức tạp compile.
- Không chỉ escape HTML/SQL rồi đưa input vào regex source.

### Escaping literal không sửa mọi ReDoS

Nếu bạn buộc phải chèn literal vào một pattern do ứng dụng sở hữu, dùng regex escape helper chính thức của runtime, không tự viết thay thế vài ký tự. Nhưng **escaping input chỉ ngăn thay đổi pattern syntax**; một pattern cố định mơ hồ vẫn có thể ReDoS trên input không tin cậy.

## 15. Xây pathological corpus có kiểm soát

Một corpus ban đầu nên bao phủ:

| Nhóm input | Cách tạo | Mục đích |
| --- | --- | --- |
| Empty | Chuỗi rỗng | Kiểm tra boundary |
| Small valid | Đúng grammar, ngắn | Positive test |
| Small invalid | Sai từ ký tự đầu | Negative baseline |
| Long valid | Đúng grammar, gần cap | Performance bình thường |
| Near-miss suffix | Phần lặp hợp lệ, sai cuối | Phơi bày backtracking |
| Near-miss prefix | Sai đầu, đúng phần còn lại | Test anchors và search |
| Repeated ambiguous tokens | Nhiều chuỗi giống nhau | Test alternative overlap |
| Delimiter missing | Thiếu separator/terminator | Test quét đến cuối |
| Multiple possible start positions | Từ khóa lặp, thiếu suffix | Test search superlinearity |
| Unicode mix | Ký tự kết hợp, non-ASCII | Kiểm tra normalization/flags |
| Control/line breaks | `\r`, `\n`, tabs | Validate semantics |
| Overlong input | Vượt limit rõ ràng | Phải reject trước regex |
| Many items | Nhiều phần tử cùng ngắn | Giới hạn tổng cost |
| Stored/second-order | Value từ DB/queue | Kiểm tra lúc sử dụng |
| Regex pattern input | Pattern dài/feature lạ | Kiểm soát compile và permission |

**Corpus nên lưu cả kỳ vọng về kết quả và performance policy.** Chỉ có danh sách “chuỗi độc hại” không đủ vì một pattern thay đổi có thể khiến chuỗi đó trở thành hợp lệ hoặc không còn pathological.

## 16. Sinh họ input với n nhỏ thay vì một payload khổng lồ

Khi muốn kiểm tra xu hướng, tạo nhiều input có cùng **cấu trúc** và kích thước tăng dần.

```python
def near_miss(n: int) -> str:
    if not isinstance(n, int) or not 1 <= n <= 14:
        raise ValueError("Chỉ dùng n nhỏ trong fixture này")
    return "a" * n + "!"

samples = [near_miss(n) for n in (4, 6, 8, 10, 12, 14)]
```

Mỗi mẫu có cùng ký tự cuối không hợp lệ. Nếu chi phí tăng rất nhanh khi `n` tăng, điều đó là **tín hiệu** cần điều tra trong đúng engine. Không cần đẩy n lên hàng nghìn hoặc triệu.

### Vì sao phải đặt cap ngay trong generator?

- Tránh sơ suất thay range test thành giá trị nguy hiểm.
- Giúp test reviewable: giới hạn được nhìn thấy trong code.
- Ngăn CI worker hoặc laptop bị kẹt khi pattern đổi.
- Cho phép regression với một corpus ổn định.
- Làm rõ bài test chỉ nhằm **đánh giá hành vi**, không tạo tải tấn công.

**Dừng ngay** nếu một mẫu nhỏ đã có thời gian bất thường hoặc timeout. Đừng tăng n để “xem khi nào thật sự treo”.

## 17. Tách test kết quả và test hiệu năng

Một unit test nghiệp vụ nên trả lời:

```text
Giá trị này hợp lệ hay không?
```

Một performance/security test trả lời:

```text
Bộ kiểm tra có trả lời trong ngân sách tài nguyên
khi nhận những chuỗi có hình dạng khó xử lý hay không?
```

Nên tách:

- **Correctness suite:** nhiều ca chức năng, chạy thường xuyên, chủ yếu nhỏ.
- **Pathological regression suite:** số ca có kiểm soát, có deadline/cách ly.
- **Engine compatibility suite:** chạy khi nâng runtime/library.
- **Fuzz/property suite:** khám phá nhiều cấu trúc input, có giới hạn tổng thời gian.

Không đưa một benchmark chi phí cao vào từng test của mọi pull request nếu nó làm CI chậm hoặc tăng rủi ro DoS cho máy build. Chọn test ngắn có trần, và dành những thử nghiệm dài hơn cho môi trường kiểm thử được cách ly/giám sát.

## 18. Đo thời gian: monotonic clock và nhiều lần đo

Khi đo một phép so khớp, dùng đồng hồ **monotonic**, ví dụ:

- Python: `time.perf_counter_ns()`.
- JavaScript/Node: `performance.now()`.
- Java: `System.nanoTime()`.
- .NET: `Stopwatch`.
- Go: `time.Now()` / `time.Since()` với monotonic component khi phù hợp.

Không dùng timestamp wall-clock thuần để suy duration, vì điều chỉnh đồng hồ có thể gây sai.

### Những yếu tố gây nhiễu

- JIT warmup hoặc JIT optimization.
- Regex compile/cache.
- CPU frequency scaling và máy CI dùng chung.
- Scheduling, GC, memory pressure.
- Khởi tạo worker/process.
- Đọc file, network, log I/O.
- Sự khác nhau giữa Unicode và ASCII inputs.
- Engine/version/flags và match method.

Vì thế cần đo nhiều lần, ghi median/p95 theo mục tiêu, ghi rõ build/runtime và không rút kết luận về Big-O chỉ từ một kết quả.

**Cảnh báo:** Đo `end - start` sau khi `regex.match` kết thúc **không phải timeout**. Một pathological match có thể chặn luôn dòng code đo `end`. Phải có watchdog ở **ranh giới cách ly**.

## 19. Ngân sách thực thi: soft signal và hard deadline

Một hệ thống nên phân biệt:

| Giới hạn | Ví dụ | Nó bảo vệ gì? |
| --- | --- | --- |
| **Input cap** | Tối đa 256 ký tự cho username | Tránh input lớn/ngoài hợp đồng |
| **Pattern cap** | Rule admin không quá độ dài cho phép | Giảm chi phí compile/rule abuse |
| **Match timeout** | API regex hỗ trợ deadline thực | Chặn match kéo dài nếu engine thực thi được |
| **Process timeout** | Parent giám sát child, kill nếu quá hạn | Cô lập và giới hạn thời gian cả process |
| **Request timeout** | Gateway/app cắt request | Không luôn dừng CPU đang bị regex chiếm |
| **Memory/CPU quota** | Container/cgroup/job sandbox | Giảm blast radius |
| **Concurrency cap** | Số worker/matches đồng thời | Không để hàng loạt input làm cạn hệ thống |
| **Total work budget** | Số fields × số regex × input length | Giảm lạm dụng nhiều lần gọi |

**Không đánh đồng request timeout với hủy được một regex đang chạy.** Nếu engine đang chặn đồng bộ trong cùng thread, HTTP client rời đi hoặc server gửi 504 không bảo đảm CPU đã ngừng làm việc.

### Ví dụ về hiệu ứng cộng dồn

Một regex tuyến tính vẫn có thể tiêu tốn lớn nếu:

```text
10.000 fields × 100 rules × 1.000 characters
```

Đây là tổng chi phí lớn dù mỗi phép match đơn lẻ có thể là `O(n)`. Do đó **số item và số lần match** cũng là phần của input contract.

## 20. Python re: không có match timeout tích hợp

Thư viện chuẩn `re` của Python có API như `compile`, `search`, `match`, `fullmatch`, `findall` và `sub`. Nó không cung cấp một tham số **per-match timeout phổ quát** cho các lời gọi đó.

Ví dụ **đo có trần nhỏ**, chỉ phù hợp trong sandbox cách ly:

```python
import re
from time import perf_counter_ns

PATTERN = re.compile(r"^(a+)+$")

def probe_once(n: int) -> tuple[bool, int]:
    if not 1 <= n <= 14:
        raise ValueError("Fixture vượt giới hạn")
    value = "a" * n + "!"

    started = perf_counter_ns()
    matched = PATTERN.fullmatch(value) is not None
    elapsed_ns = perf_counter_ns() - started
    return matched, elapsed_ns
```

**Đây là phép đo, không phải cơ chế bảo vệ khỏi treo.** Khi regex đắt hơn dự kiến, code có thể không bao giờ đi tới dòng đo thời gian cuối. Không chạy trên production request thread.

**Khuyến nghị khi Python `re` xử lý untrusted input:** Ưu tiên pattern không mơ hồ, giới hạn input, và cho những thử nghiệm có nguy cơ hãy dùng **process isolation** với timeout thực. Không dựa vào `asyncio.wait_for` hoặc thread timeout để chắc chắn dừng một synchronous regex call không hợp tác.

## 21. Python: test qua tiến trình con với deadline

Một mẫu educational gồm **hai tệp**. Test harness gọi worker qua `subprocess.run`, không đưa raw pattern hoặc OS command từ user vào shell.

**Tệp giả định: `regex_probe_worker.py`**

```python
import json
import re
import sys
from time import perf_counter_ns

PATTERN = re.compile(r"^(a+)+$")

def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(2)

    try:
        n = int(sys.argv[1])
    except ValueError:
        raise SystemExit(2) from None

    if not 1 <= n <= 14:
        raise SystemExit(2)

    value = "a" * n + "!"
    start = perf_counter_ns()
    result = PATTERN.fullmatch(value) is not None
    elapsed_ns = perf_counter_ns() - start

    print(json.dumps({
        "n": n,
        "matched": result,
        "elapsed_ns": elapsed_ns
    }))

if __name__ == "__main__":
    main()
```

**Tệp giả định: `test_regex_probe.py`**

```python
import json
import subprocess
import sys

import pytest

@pytest.mark.parametrize("n", [4, 6, 8, 10, 12, 14])
def test_pathological_family_is_bounded(n):
    completed = subprocess.run(
        [sys.executable, "-m", "regex_probe_worker", str(n)],
        capture_output=True,
        text=True,
        timeout=1.0,
        check=True,
    )

    result = json.loads(completed.stdout)
    assert result["n"] == n
    assert result["matched"] is False
    assert result["elapsed_ns"] >= 0
```

Chạy từ một project/test environment nơi module `regex_probe_worker` có thể import được. `subprocess.run(..., timeout=...)` sẽ xử lý việc dừng child process khi hết thời gian chờ theo API; parent không bị chặn vô hạn bởi một phép `re.fullmatch` chạy trong child.

**Lưu ý kỹ thuật:**

- Timeout ở `subprocess` bao gồm tiến trình con và độ trễ scheduling; việc tạo process không có bảo đảm deadline tuyệt đối trong mọi OS.
- Ví dụ đặt `n ≤ 14` có chủ đích, không tự nới input cho tới khi thấy máy chậm.
- Dùng sandbox với CPU/memory limits và không cấp file/network credentials nếu test pattern ngoài tin cậy.
- Không khởi chạy subprocess cho mọi request production theo ví dụ educational; thiết kế thực có thể dùng service/worker pool với quota và lifecycle riêng.
- Không dùng `shell=True` để thực thi chuỗi từ user.
- `capture_output=True` cần output limit hoặc worker output cố định, tránh producer không tin cậy tạo dữ liệu lớn.
- Ghi rõ trên CI rằng test này là **bounded regression**, không phải bài kiểm tra khả năng chịu tấn công với payload lớn.

## 22. Python regex bên thứ ba và timeout

Thư viện Python `regex` (khác `re` của standard library) có hỗ trợ **timeout cho các thao tác matching** theo phiên bản/API. Ví dụ minh họa:

```python
import regex

PATTERN = regex.compile(r"^(a+)+$")

def guarded_check(value: str) -> bool:
    if not isinstance(value, str) or len(value) > 128:
        raise ValueError("Input quá dài")

    try:
        return PATTERN.fullmatch(value, timeout=0.02) is not None
    except TimeoutError as exc:
        raise ValueError("Regex vượt thời gian cho phép") from exc
```

**Cần kiểm tra tài liệu của phiên bản đang dùng** để xác nhận đơn vị timeout, exception type, tương tác với GIL và đường xử lý cụ thể. Ví dụ chỉ minh họa một API có timeout, không phải cam kết về mọi bản `regex`.

Dù có timeout:

- Một match có thể dừng ở ngưỡng nhưng nhiều request vẫn gây tải.
- Cần size limits và rate/concurrency controls.
- Pattern phức tạp cần review; timeout là **defense-in-depth**.
- Đừng nuốt timeout exception rồi vô hạn retry cùng input.
- Có thể cần process isolation cho rule tùy ý hoặc sandbox quan trọng.

## 23. JavaScript RegExp: test có thể chặn event loop

JavaScript `RegExp.prototype.test` thường chạy đồng bộ. Trong trình duyệt, một regex chậm trên **main thread** có thể làm UI treo; trong Node.js, nó có thể làm **event loop** mất khả năng phục vụ các request khác.

```javascript
// KHÔNG NÊN chạy pattern mơ hồ trên raw input dài ở event loop.
const ambiguous = /^(a+)+$/;
const accepted = ambiguous.test(untrustedText);
```

### Không có per-match deadline tiêu chuẩn trên RegExp thông thường

Một đoạn như:

```javascript
// Đây KHÔNG phải cách ép regex dừng sau 20 ms.
const started = performance.now();
const matched = ambiguous.test(untrustedText);
if (performance.now() - started > 20) {
  throw new Error("Too slow");
}
```

chỉ phát hiện **sau khi test đã trả về**. Nếu nó đang chặn event loop, callback timeout từ `setTimeout` cũng không được chạy cho tới khi thread rảnh.

### Phòng vệ

1. Pattern an toàn hoặc parser tuyến tính cho field đơn giản.
2. Input length cap **trước** lời gọi `test`/`exec`/`replace`.
3. Không biên dịch raw user pattern khi không cần.
4. Nếu có chức năng regex tùy ý, dùng **Worker/worker thread** cách ly, có watchdog từ parent và giới hạn tài nguyên.
5. Hạn chế concurrency và vòng lặp match.
6. Benchmark có kiểm soát trên đúng engine V8/browser version.
7. Không coi một client disconnect hay Promise timeout là bảo đảm worker CPU đã dừng.

## 24. Browser Worker: cách ly synchronous regex khỏi UI chính

Ví dụ gồm hai phần chỉ để minh họa **kiến trúc watchdog**.

**`regex-worker.js`:**

```javascript
self.onmessage = (event) => {
  const n = event.data?.n;
  if (!Number.isInteger(n) || n < 1 || n > 14) {
    self.postMessage({ ok: false, error: "INVALID_SIZE" });
    return;
  }

  const pattern = /^(a+)+$/;
  const value = "a".repeat(n) + "!";
  const started = performance.now();
  const matched = pattern.test(value);

  self.postMessage({
    ok: true,
    matched,
    elapsedMs: performance.now() - started
  });
};
```

**Main thread test controller:**

```javascript
function runBoundedRegexProbe(n, deadlineMs = 200) {
  if (!Number.isInteger(n) || n < 1 || n > 14) {
    return Promise.reject(new TypeError("Invalid fixture size"));
  }

  return new Promise((resolve, reject) => {
    const worker = new Worker(
      new URL("./regex-worker.js", import.meta.url),
      { type: "module" }
    );

    let settled = false;
    const timer = setTimeout(() => {
      if (settled) return;
      settled = true;
      worker.terminate();
      reject(new Error("PROBE_TIMEOUT"));
    }, deadlineMs);

    function finish(error, result) {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      worker.terminate();
      if (error) reject(error);
      else resolve(result);
    }

    worker.onmessage = (event) => {
      if (!event.data?.ok) {
        finish(new Error("WORKER_REJECTED"));
      } else {
        finish(null, event.data);
      }
    };
    worker.onerror = () => finish(new Error("WORKER_ERROR"));
    worker.postMessage({ n });
  });
}
```

**Quan trọng:** Parent watchdog sống ở main thread khác với worker. `worker.terminate()` có thể kết thúc worker để không giữ UI ở trạng thái bị chặn, nhưng giới hạn CPU/memory và behavior termination phụ thuộc platform. Không tạo hàng trăm workers đồng thời; dùng pool và quota khi sản phẩm thật cần đánh giá regex của người dùng.

Ví dụ sử dụng n rất nhỏ. Nó không có mục đích kiểm tra tải lớn và không dùng raw user-supplied regex ở UI thread.

## 25. Node.js worker_threads: chú ý CPU của worker vẫn cùng máy

Trong Node.js, `worker_threads` cho phép chạy JavaScript ở thread riêng, giảm nguy cơ một synchronous match chặn **event loop chính**. Parent có thể đặt watchdog và gọi `worker.terminate()`.

Tuy nhiên:

- Worker vẫn tiêu thụ CPU/memory của cùng process/máy.
- Quá nhiều workers có thể gây DoS tổng thể.
- Resource limits của worker không thay tất cả OS quotas.
- Một phần native/library behavior có thể khác dự kiến.
- Với pattern do khách hàng nhập, **process/container isolation** có thể thích hợp hơn worker thread trong cùng process.

Vì vậy production cần:

```text
Incoming request
    |
    v
Schema + input cap
    |
    v
Bounded worker queue
    |
    v
Worker isolation + deadline
    |
    v
Result / timeout / cleanup
```

Bảo vệ quyền và quota theo principal/tenant. Không cho một tenant gửi nhiều regex jobs để chiếm toàn bộ worker pool.

## 26. Java: Pattern và Matcher không có deadline phổ quát

Java `java.util.regex.Pattern` và `Matcher` có nhiều khả năng mạnh, gồm backreferences và lookarounds; cần review chi phí khi dùng input không tin cậy.

```java
import java.util.regex.Pattern;

public final class SafeIdentifier {
    private static final Pattern ID =
        Pattern.compile("[a-z0-9_-]{1,64}");

    public static boolean isValid(String value) {
        if (value == null || value.length() > 64) {
            return false;
        }
        return ID.matcher(value).matches();
    }
}
```

Hàm này sử dụng grammar đơn giản, pre-compiled pattern và input length cap. `Matcher.matches()` yêu cầu khớp toàn chuỗi.

### Cảnh báo về Future timeout

Đặt `matcher.matches()` trong `ExecutorService` rồi gọi `future.get(50, MILLISECONDS)` **không bảo đảm** tác vụ regex bên dưới thực sự dừng khi gọi `future.cancel(true)`. Java regex matching không nhất thiết kiểm tra interrupt theo cách đáp ứng kỳ vọng.

Do đó nếu test một pattern có nguy cơ nghiêm trọng:

- Chạy **separate process** với deadline từ parent và có thể kill.
- Hoặc dùng engine/thiết kế có bảo đảm phù hợp.
- Không để một thread pool dùng chung chứa nhiều match bị treo.
- Đặt caps cho input/pattern/count và giới hạn process resources.

Không quảng bá `Thread.stop` hay thread interruption như cách giải quyết ReDoS an toàn.

## 27. Java: JUnit cho chuỗi near-miss và giới hạn

Một test **chức năng an toàn** nên kiểm tra cả chuỗi chỉ sai ở cuối:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

final class SafeIdentifierTest {
    @Test
    void acceptsValidId() {
        assertTrue(SafeIdentifier.isValid("report-481"));
    }

    @Test
    void rejectsNearMissSuffix() {
        assertFalse(SafeIdentifier.isValid("report-481!"));
    }

    @Test
    void rejectsOverlongValueBeforeMatching() {
        assertFalse(SafeIdentifier.isValid("a".repeat(65)));
    }

    @Test
    void rejectsNonAsciiAndNewlines() {
        assertFalse(SafeIdentifier.isValid("đơn-hàng"));
        assertFalse(SafeIdentifier.isValid("report\n481"));
    }
}
```

Các test này chứng minh đúng grammar/boundary của `SafeIdentifier`; không tự chứng minh mọi `Pattern` trong ứng dụng không có ReDoS.

Muốn test pathological patterns trên `java.util.regex`, dùng harness **trong process con** và dữ liệu có trần, tương tự cách ly Python ở mục 21. Không dùng mỗi `assertTimeoutPreemptively` như cam kết thread/matcher chắc chắn ngừng tiêu thụ CPU trong mọi trường hợp.

## 28. .NET: Regex timeout và NonBacktracking

.NET cung cấp tham số **match timeout** khi tạo `Regex` hoặc gọi API có hỗ trợ timeout.

Ví dụ:

```csharp
using System;
using System.Text.RegularExpressions;

public static class SafeId
{
    private static readonly Regex IdPattern = new(
        @"\A[a-z0-9_-]{1,64}\z",
        RegexOptions.CultureInvariant,
        TimeSpan.FromMilliseconds(50));

    public static bool IsValid(string? value)
    {
        if (value is null || value.Length > 64)
            return false;

        try
        {
            return IdPattern.IsMatch(value);
        }
        catch (RegexMatchTimeoutException)
        {
            return false;
        }
    }
}
```

**Lưu ý:** Timeout ở đây là **defense-in-depth**, không thay input cap. Timeout nhỏ có thể gây false negatives trên máy quá tải; phải chọn theo SLA, xác minh môi trường và telemetry. Không lặng lẽ bỏ qua mọi timeout nếu nó là tín hiệu có thể cần điều tra.

### `RegexOptions.NonBacktracking`

Trong các bản .NET hiện đại có hỗ trợ (ví dụ .NET 7+), `RegexOptions.NonBacktracking` dùng engine non-backtracking cho những pattern thuộc subset khả dụng. Nó tránh nhiều kiểu catastrophic backtracking nhưng **không hỗ trợ tất cả construct** của engine mặc định, ví dụ backreferences và lookarounds thuộc nhóm không tương thích.

```csharp
var safeRegex = new Regex(
    @"\A[a-z0-9_-]{1,64}\z",
    RegexOptions.NonBacktracking | RegexOptions.CultureInvariant,
    TimeSpan.FromMilliseconds(50));
```

Đừng tự thêm `NonBacktracking` vào regex phức tạp mà không test compilation, match semantics và behavior trong version .NET mục tiêu. Tốt nhất vẫn là thiết kế pattern đơn giản cho nghiệp vụ.

## 29. Go regexp: engine có bảo đảm tuyến tính theo input

Package chuẩn `regexp` của Go dựa trên họ thuật toán RE2 và được thiết kế tránh backtracking mơ hồ dẫn tới thời gian hàm mũ kiểu PCRE, với pattern cố định và trong phạm vi ngôn ngữ regex được hỗ trợ.

Ví dụ:

```go
package validation

import (
    "regexp"
)

var idPattern = regexp.MustCompile("^[a-z0-9_-]{1,64}$")

func IsValidID(value string) bool {
    if len(value) == 0 || len(value) > 64 {
        return false
    }
    return idPattern.MatchString(value)
}
```

**Giới hạn quan trọng:**

- Tuyến tính theo input với một regex đã cố định **không có nghĩa chi phí bằng 0**.
- Nhiều pattern, rất dài, nhiều captures, lượng rule lớn hoặc rất nhiều match vẫn có thể tiêu tốn tài nguyên.
- `len(value)` trong Go đếm **bytes UTF-8**, không phải code points. Với ID ASCII như trên là hợp lý; với Unicode contract khác cần cách đếm phù hợp.
- RE2-style syntax không hỗ trợ một số construct như backreferences/lookarounds; đừng cố tự mô phỏng chúng bằng một chuỗi regex backtracking không kiểm soát.
- Khi pattern do user cung cấp, vẫn phải giới hạn độ dài, complexity, compile count và quyền.

Chính sách input size, rate limit và công việc tổng vẫn cần thiết.

## 30. Rust regex và các engine tuyến tính

Thư viện `regex` phổ biến trong Rust ưu tiên thuật toán có thời gian tìm kiếm được bảo đảm theo kích thước input trong những giới hạn kỹ thuật/feature nó hỗ trợ, tránh các tính năng đòi backtracking không giới hạn như backreferences và lookarounds.

Ví dụ minh họa:

```rust
use regex::Regex;

fn valid_id(input: &str) -> bool {
    if input.len() > 64 {
        return false;
    }

    let pattern = Regex::new(r"\A[a-z0-9_-]{1,64}\z")
        .expect("trusted constant regex");
    pattern.is_match(input)
}
```

Trong production, compile regex **một lần** rồi tái sử dụng, thay vì `Regex::new` ở mỗi request. Ví dụ trên tập trung vào ngữ pháp, không tối ưu vòng đời object.

Với các engine tuyến tính, vẫn có vấn đề về:

- Chi phí compile.
- Kích thước pattern và automata.
- Memory allocations.
- Số lần match và số regex rules.
- Input rất dài và tài nguyên của process.
- Semantics Unicode và options.

**Kết luận:** Engine tuyến tính loại một lớp ReDoS quan trọng, nhưng **không miễn trừ việc đặt resource budgets**.

## 31. PCRE/PCRE2: giới hạn nội bộ và trách nhiệm của caller

Những engine thuộc họ PCRE/PCRE2 thường có nhiều tính năng mạnh như lookarounds, backreferences và backtracking. Chúng cung cấp một số **giới hạn tài nguyên có thể cấu hình** theo phiên bản/binding, ví dụ match limit, depth limit hoặc heap limit.

Nhưng phải phân biệt:

- **Match limit** có thể giới hạn số bước hoặc đơn vị công việc mà engine đếm, **không tự là deadline theo đồng hồ thực**.
- **Depth limit** chỉ điều chỉnh một dạng độ sâu xử lý nhất định, không thay input size cap.
- Tên API/giá trị/đơn vị khác nhau giữa PCRE, PCRE2 và bindings của ngôn ngữ.
- JIT compilation và optimizations có thể thay hành vi quan sát.
- Failure codes phải được xử lý thành **rejection có kiểm soát**, không retry vô hạn.

Nếu hệ thống dùng PHP `preg_match`, một wrapper libpcre hoặc runtime dùng PCRE ngầm, cần kiểm tra **phiên bản thực, options, giới hạn và error handling**. Đừng suy rằng “PHP đã có giới hạn backtracking” đồng nghĩa mọi pattern/input không thể gây chậm.

### Thứ tự phòng vệ

1. Rewrite pattern hoặc dùng parser phù hợp.
2. Giới hạn input/pattern và tổng số match.
3. Cấu hình match/depth/heap limits theo engine.
4. Cách ly các rule có quyền hạn rộng; áp deadline ngoài.
5. Test bằng corpus bệnh lý nhỏ và monitor.
6. Dừng/deny an toàn khi vượt quota.

## 32. Fuzzing: tạo trường hợp gần khớp, không chỉ random bytes

**Fuzzing** tạo nhiều input khác nhau để tìm lỗi hoặc nhánh ít được test. Với ReDoS, fuzzer chỉ tạo random bytes có thể hầu hết **fail sớm**, bỏ lỡ near-miss.

Hãy hướng generator về **grammar của pattern**:

- Sinh phần đầu được pattern chấp nhận.
- Lặp một token hoặc một đoạn có alternatives overlap.
- Thay delimiter hoặc suffix cuối khiến full match thất bại.
- Sinh các độ dài tăng có trần.
- Thêm một ký tự sai ở đầu/giữa/cuối.
- Thử các nhóm Unicode/whitespace/normalization phù hợp.
- Đổi flags và API match nếu sản phẩm hỗ trợ nhiều chế độ.
- Với parser chain, thử input sau URL decoding/normalization.

Ví dụ định hướng generator:

```python
def generate_near_misses():
    for n in (2, 4, 6, 8, 10, 12):
        yield "a" * n + "!"   # Sai ở hậu tố.
        yield "!" + "a" * n   # Sai ở tiền tố.
        yield "a" * n         # Trường hợp khớp.
```

**Không phải mọi input này đều gây chậm**, và không nên ép chúng làm chậm. Chúng là **corpus** giúp phát hiện thay đổi thuật toán khi pattern/engine thay đổi.

Một fuzzer an toàn có max examples, max size, max wall time, process/container quotas và khả năng dừng ngay khi phát hiện timeout.

## 33. Property-based testing bằng Hypothesis

Với Python, `Hypothesis` có thể tạo các input trong một phạm vi nhỏ. Ví dụ kiểm tra **hàm validate ID đơn giản** thay vì chạy một pattern mơ hồ không cách ly:

```python
import re

from hypothesis import given, settings
from hypothesis import strategies as st

SAFE_ID = re.compile(r"[a-z0-9_-]{1,64}", re.ASCII)

def is_valid_id(value: object) -> bool:
    return (
        isinstance(value, str)
        and len(value) <= 64
        and SAFE_ID.fullmatch(value) is not None
    )

@given(st.text(min_size=0, max_size=80))
@settings(max_examples=100)
def test_validator_agrees_with_contract(value: str) -> None:
    actual = is_valid_id(value)

    expected = (
        1 <= len(value) <= 64
        and all(
            ch in "abcdefghijklmnopqrstuvwxyz0123456789_-"
            for ch in value
        )
    )
    assert actual == expected
```

Test này so sánh validator với **một oracle đơn giản không dùng regex**. Nó kiểm tra tính đúng và giúp phát hiện khác biệt Unicode/whitespace, không phải phép chứng minh thời gian tuyến tính.

### Property test cho pathological inputs

Nếu muốn fuzz một pattern nghi ngờ, hãy gọi **isolated probe** có deadline như ở mục 21. Không gọi raw backtracking regex với input kích thước không giới hạn ngay trong tiến trình test runner: framework test có deadline đo sau khi lời gọi kết thúc cũng không bảo đảm ngắt được native/synchronous matching.

Cần ghi seed/corpus của input gây timeout, nhưng không tự tăng payload hoặc tự replay payload nặng trên mọi PR.

## 34. Differential testing: so với parser hoặc engine khác

**Differential testing** có thể so sánh:

- Regex cũ và regex sau khi rewrite.
- Regex validator và một parser/type-based implementation.
- Engine backtracking và engine tuyến tính **nếu pattern thuộc subset chung**.
- Runtime version cũ và mới.
- Input normalization trước/sau thay đổi.

Ví dụ business chỉ cho lowercase ASCII ID dài 1–64 ký tự:

```python
def is_valid_id_without_regex(value: object) -> bool:
    allowed = set("abcdefghijklmnopqrstuvwxyz0123456789_-")
    return (
        isinstance(value, str)
        and 1 <= len(value) <= 64
        and all(ch in allowed for ch in value)
    )
```

So kết quả trên một corpus nhiều nhóm. Nếu khác, đừng vội chọn engine “nhanh hơn”; hãy tìm xem **hợp đồng chấp nhận input thực sự là gì**.

**Không dùng kết quả của một engine khác làm oracle tuyệt đối** khi feature như lookaround, captures, Unicode casefold hoặc anchors có semantics khác. Chỉ so khi định nghĩa cùng một grammar rõ ràng.

## 35. Benchmark an toàn: đo xu hướng, không benchmark bằng việc treo CI

Một bảng kết quả có thể trình bày:

| n | Pattern/engine | Median match time | Kết quả | Trạng thái |
| --- | --- | --- | --- | --- |
| 4 | `pattern-A` / runtime X | Theo phép đo | reject | pass |
| 6 | `pattern-A` / runtime X | Theo phép đo | reject | pass |
| 8 | `pattern-A` / runtime X | Theo phép đo | reject | pass |
| 10 | `pattern-A` / runtime X | Theo phép đo | reject | pass |
| 12 | `pattern-A` / runtime X | Theo phép đo | reject | pass |
| 14 | `pattern-A` / runtime X | Theo phép đo | reject/timeout | investigate |

**Bảng chỉ là mẫu báo cáo; không có số thời gian giả định.** Khi điền số thực, ghi engine/version, CPU, mẫu input, chính sách timeout, warmup và số lần đo.

### Nhìn slope, đừng chỉ nhìn một mốc

Nếu input tăng tuyến tính mà thời gian tăng ngày càng nhanh, đó là tín hiệu. Tuy nhiên:

- Với n rất nhỏ, overhead JIT/clock có thể chi phối.
- Với test quá ngắn, time resolution và CPU noise dễ tạo ratio giả.
- Với n quá lớn, nguy cơ tự DoS cao.
- Không đủ dữ liệu để chứng minh đúng `O(n²)` hay `O(2^n)` chỉ từ vài điểm.

Kết hợp **static reasoning, bounded measurement và behavioral tests**. Khi phát hiện pattern có dấu hiệu catastrophic, **sửa pattern trước** thay vì cố chứng minh nó có thể chạy chậm bao lâu.

## 36. Chọn ngưỡng CI: tuyệt đối, tương đối và deadline

Không có ngưỡng thời gian chung phù hợp mọi dự án.

Có thể dùng:

- **Hard deadline:** child test bị kill nếu vượt tổng thời gian.
- **Absolute budget:** với input kích thước đã định, thời gian match không vượt ngưỡng đã benchmark trên dedicated runner.
- **Relative trend:** so các độ dài tăng trong môi trường ít nhiễu.
- **Work budget:** số input × số regex × kích thước tối đa.
- **SLA:** latency của cả request/job vẫn nằm trong ngân sách.

**Nên tránh test quá giòn** như “mỗi regex luôn chạy dưới 1ms trên mọi máy CI” bởi build chung, JIT và clock jitter có thể làm fail ngẫu nhiên.

### Gợi ý policy regression

1. Giữ pathological corpus **nhỏ và cố định** trong PR CI.
2. Test trên một engine/version được pin.
3. Dùng isolation/deadline để test không treo vô hạn.
4. Ghi metric vào artifact của CI, nhưng không chỉ phán pass/fail bằng một ratio nhỏ.
5. Có profile benchmark riêng trên runner ổn định cho thay đổi regex quan trọng.
6. Nâng runtime/library phải chạy lại corpus, vì engine optimizations có thể thay.
7. Nếu timeout hoặc slope bất thường, coi là **security regression cần review**.
8. Không tự chạy thử tải nặng lên môi trường dùng chung.

## 37. Static analysis giúp ưu tiên, không phải bằng chứng cuối cùng

Các công cụ phân tích mã có thể cảnh báo:

- Nested quantifiers.
- Overlapping alternatives/repetitions.
- Regex được compile từ dữ liệu bên ngoài.
- Regex hoạt động trên chuỗi dài không giới hạn.
- Đường dùng `search` hoặc global replace với pattern phức tạp.
- Regex do người dùng cấu hình.
- Đường gọi thư viện có thể sử dụng regex ngầm.

Các công cụ SAST, CodeQL, Semgrep hoặc regex complexity analyzers có thể hữu ích tùy ngôn ngữ và ruleset.

**Giới hạn:**

- Static analysis có false positives.
- Một pattern nhìn đơn giản có thể có vấn đề với engine/input cụ thể.
- Một nested pattern có thể được engine tối ưu hoặc bị giới hạn bởi schema rất hẹp.
- Không biết chính xác user input cap, business validation hoặc request rate nếu thiếu data-flow.
- Một regex nằm trong dependency có thể không được quy tắc source-level phát hiện.

Hướng kết hợp: **inventory → static triage → bounded test → rewrite/engine choice → CI regression**.

## 38. Kiểm thử property “reject before match”

Một bất biến an toàn hữu ích là **input vượt hạn mức phải bị từ chối trước khi chạy regex**.

Ví dụ Python:

```python
import re

MAX_NAME_CHARS = 64
NAME_PATTERN = re.compile(r"[a-z0-9_-]{1,64}", re.ASCII)

def validate_name(raw: object) -> bool:
    if not isinstance(raw, str):
        return False
    if not 1 <= len(raw) <= MAX_NAME_CHARS:
        return False
    return NAME_PATTERN.fullmatch(raw) is not None
```

Unit tests:

```python
def test_long_input_rejected():
    assert not validate_name("a" * 65)

def test_near_miss_suffix_rejected():
    assert not validate_name("a" * 63 + "!")

def test_unicode_and_newline_rejected():
    assert not validate_name("à")
    assert not validate_name("a\nb")

def test_valid_boundary_accepted():
    assert validate_name("a" * 64)
```

Trong mã này, regex khá đơn giản và có giới hạn độ dài nội bộ, nhưng **type/size check ở đầu** khiến policy hiển thị rõ và tránh các xử lý đắt khác trong pipeline.

**Không coi input cap là cách hợp thức hóa pattern catastrophic**: ở một pattern rất mơ hồ, ngay cả chuỗi trong giới hạn tương đối nhỏ cũng có thể tiêu tốn bất thường. Chọn pattern/engine an toàn mới là giải pháp chính.

## 39. Kiểm thử trên API thực, không chỉ gọi regex helper

Một ứng dụng có thể có helper an toàn, nhưng endpoint lại áp pattern sau một chuỗi biến đổi:

```text
POST /import
  ↓
Decompress
  ↓
Parse JSON/XML
  ↓
Normalize fields
  ↓
Validate each field with regex
  ↓
Persist and emit audit
```

Những lỗi có thể xuất hiện:

- Size cap đặt ở compressed bytes, còn field sau giải nén rất lớn.
- Một field có giới hạn nhưng danh sách chứa hàng chục nghìn fields.
- Regex chạy nhiều lần trong nhiều middleware.
- Một service dùng `fullmatch` nhưng service khác dùng `search`.
- Một phiên bản library dùng pattern cũ.
- Payload được cache và worker xử lý lại sau khi đã thay validation policy.

**Integration test** cần đi qua cùng các bước decode, schema và validation thực tế; xác minh response time/quota và rollback/cancellation khi input bị từ chối.

Dùng fixture an toàn, isolated test server và rate limit. Không gửi test pathological nặng tới production hoặc dịch vụ của bên thứ ba.

## 40. Multi-tenant fairness và tổng chi phí matching

Một API có thể cho mỗi user tối đa 100 search rules và 1000 text items. Ngay cả khi mỗi match chạy nhanh, tổng công việc có thể lớn:

```text
rules × items × average input length
```

**Nguyên tắc:**

- Giới hạn số rule và item mỗi request.
- Giới hạn chiều dài mỗi field sau normalization.
- Hạn chế số lượng regex compiled/pattern changes.
- Có concurrency quotas theo tenant/principal.
- Rate limit API và batch jobs.
- Dùng queue/cancellation cho công việc tốn kém.
- Không để một tenant chạy hết worker pool.
- Theo dõi tổng CPU/latency theo pattern ID và endpoint, không theo raw user payload.

Quy tắc này quan trọng ngay cả khi dùng Go/Rust regex tuyến tính. **Thuật toán tuyến tính vẫn có thể thành DoS khi khối lượng đầu vào không giới hạn.**

## 41. Những đường regex ẩn trong framework và thư viện

Không phải mọi ReDoS xuất hiện từ dòng code `re.compile` hoặc `new RegExp`. Các thư viện có thể dùng regex trong:

- URL routing, slug validation, input masks.
- Markdown/HTML processing và syntax highlighting.
- Email/phone/date validation.
- Header/log parsing.
- CSV/text splitting.
- Template filters và text transforms.
- Search/highlighting.
- Data import và background processing.
- File name parsing và command output matching.
- Open-source dependencies hoặc user-defined rules.

### Cách inventory thực tế

1. Tìm regex API trong code và dependency code quan trọng.
2. Kiểm tra nơi nhận untrusted text hoặc untrusted pattern.
3. Xác định engine/flags/version của thư viện.
4. Tìm caps tại boundary và tình huống repeated match.
5. Kiểm tra security advisories khi nâng dependency.
6. Viết integration test cho public API của thư viện, không chỉ regex snippet.
7. Theo dõi latency khi xử lý những loại input dài hoặc delimiter sai.
8. Nếu không thay được regex bên trong dependency, dùng size/time/concurrency limits và ưu tiên cập nhật thư viện.

**Không cần đoán rằng mọi dependency có ReDoS.** Tìm đường dữ liệu cụ thể và kiểm thử có cơ sở.

## 42. Case study: slug và label trong nền tảng học tập

Giả sử một hệ thống cho phép tạo tài liệu với `slug`, `displayLabel` và `searchQuery` từ người dùng.

### Thiết kế ban đầu

Một validator dùng:

```regex
^([a-z0-9_-]+)+$
```

trên `slug`. Nó có nested repetition mơ hồ. API không giới hạn kích thước field trước khi kiểm tra. Một request có chuỗi chỉ sai ở ký tự cuối có thể làm engine backtracking tiêu tốn nhiều thời gian.

### Thiết kế mới

1. **Schema:** `slug` là ASCII lowercase, digits, underscores, hyphens; độ dài 1–64.
2. **Pattern:** dùng grammar đơn giản `[a-z0-9_-]{1,64}` với `fullmatch`.
3. **Input cap:** kiểm tra loại và chiều dài sau parse, trước regex.
4. **Label:** nếu chỉ dùng hiển thị, không regex phức tạp; giới hạn độ dài, dùng output encoding đúng HTML sink.
5. **Search query:** coi như literal text; không cho raw RegExp trừ chức năng có phân quyền/guard riêng.
6. **Batch import:** giới hạn số bản ghi, tổng bytes và concurrency.
7. **Worker:** validate lại stored data trước khi xử lý, không tin rằng DB tự an toàn.
8. **Telemetry:** ghi `pattern_id`, độ dài input theo bucket, duration và outcome, không log nguyên input nhạy cảm.
9. **Tests:** valid boundary, near-miss, Unicode, newline, overlong, many items và CI regression.
10. **Rollout:** so sánh grammar cũ/mới trên corpus nghiệp vụ, kiểm tra false negatives trước khi phát hành.

Ví dụ Python:

```python
import re

SLUG = re.compile(r"[a-z0-9_-]{1,64}", re.ASCII)

def validate_slug(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("Slug phải là string")
    if not 1 <= len(value) <= 64:
        raise ValueError("Độ dài slug không hợp lệ")
    if SLUG.fullmatch(value) is None:
        raise ValueError("Slug ngoài grammar")
    return value
```

**Không chỉ thay một regex khác rồi tuyên bố an toàn**: còn cần tổng chi phí, request rate, permission và kiểm thử trên runtime đang dùng.

## 43. Sơ đồ lựa chọn chiến lược cho regex đầu vào không tin cậy

```mermaid
flowchart TD
    A[Cần kiểm tra chuỗi input] --> B{Có cần regex?}
    B -->|Không| C[Parser / enum / token checker]
    B -->|Có| D{Pattern do ai quyết định?}
    D -->|Ứng dụng| E[Rewrite grammar đơn giản]
    D -->|Người dùng| F[Restricted engine / sandbox + quota]
    E --> G[Input cap + fullmatch]
    F --> G
    G --> H[Static review + pathological corpus]
    H --> I[Isolation + deadline tests]
    I --> J[CI + production metrics]
    J --> K{Vượt budget?}
    K -->|Có| L[Reject/fix pattern; không tăng input test]
    K -->|Không| M[Release có giám sát]
```

Một trình tự phù hợp: **loại bỏ regex không cần thiết → giảm ambiguity → giới hạn input/work → test đúng engine → giám sát**. Timeout và sandbox là phòng vệ bổ sung, không phải cái cớ giữ pattern có catastrophic backtracking.

## 44. Telemetry khi một regex chậm bất thường

Tại runtime, có thể thu thập:

- `pattern_id` hằng số hoặc hash/version cho rule, không log raw user pattern nếu có secret.
- Endpoint/job loại nào đang chạy.
- `input_length_bucket`, không bắt buộc raw input.
- `match_duration_ms`.
- `outcome`: matched, not_matched, timed_out, rejected_by_limit.
- Số lần match, tổng work budget của request.
- Worker queue depth, CPU utilization, timeout count.
- Tenant/principal ID từ auth context khi phục vụ fairness.
- Engine/runtime/library version dùng trong deployment.

### Không tạo điểm yếu mới từ logging

Không log toàn bộ pathological payload, vì nó có thể chứa PII, secrets, newlines hoặc dữ liệu dùng gây log injection. Dùng **structured logging** với typed fields và length buckets; log contents chỉ khi thật cần và được phân quyền/che dữ liệu.

**Không cho user tự gửi `pattern_id`/`duration_ms` để tạo tín hiệu giám sát giả.** Các fields phải được app/monitoring system xác định.

## 45. Bộ câu hỏi code review cho một regex nghi ngờ

Với mỗi regex được áp lên dữ liệu ngoài tin cậy, hãy hỏi:

1. **Pattern giải quyết nghiệp vụ gì?** Có cần regex không?
2. **Ai kiểm soát pattern và flags?** User, admin, config hay developer?
3. **Ai kiểm soát input?** Request, webhook, stored data, document, log hay AI tool?
4. **API nào?** Full match, partial search, find-all, replace, split hay global regex?
5. **Engine nào, version nào?** Backtracking hay automata có guarantees?
6. **Có nhóm lặp nested, alternatives overlap, wildcard ambiguous không?**
7. **Có prefix/near-miss khiến match thất bại muộn không?**
8. **Có nhiều điểm khởi đầu khi search unanchored không?**
9. **Input size cap nằm trước regex thật không?**
10. **Có giới hạn số field, số lần match, số rule và output size không?**
11. **Có timeout thực sự và isolation cho đường có rủi ro không?**
12. **Có test pathological corpus với n nhỏ và expected outcome không?**
13. **Có warmup/benchmark đáng tin, không đo wall-clock sai không?**
14. **Có regression khi nâng engine/library không?**
15. **Có dùng auth context/tenant quota cho chức năng tùy biến regex không?**
16. **Timeout/invalid input có được fail closed, không retry vòng lặp không?**
17. **Có log duration/outcome an toàn, không log raw payload không?**
18. **Có đường đi qua nhiều parser/normalization/regex calls không?**

Nếu không trả lời được engine, input cap và thực tế matching API, chưa đủ cơ sở kết luận regex an toàn trước ReDoS.

## 46. Ma trận kiểm thử pathological input

| Trường hợp | Loại test | Kết quả mong đợi |
| --- | --- | --- |
| Empty string | Correctness | Hợp lệ/không theo grammar |
| Chuỗi hợp lệ ngắn | Correctness | Pass đúng |
| Chuỗi sai từ ký tự đầu | Correctness | Reject |
| Chuỗi chỉ sai ký tự cuối | Near-miss | Reject trong budget |
| Lặp một token 4–14 lần | Bounded complexity | Không hang runner |
| Nested repetition nguy hiểm | Isolated regression | Timeout/review nếu quá hạn |
| Overlapping alternatives | Isolated regression | Không vượt budget hoặc rewrite |
| Unanchored search không có suffix | Bounded search | Không chi phí bất thường |
| Input đúng ở max length | Boundary | Kết quả đúng |
| Input hơn max length | Early rejection | Reject trước regex |
| Nhiều field ngắn trong array | Total work | Capped number of items |
| Unicode combining marks | Unicode semantics | Đúng hợp đồng |
| Emoji / surrogate pairs | Length handling | Kiểm soát code unit/code point |
| `\r`, `\n`, tab | Field semantics | Reject hoặc handle đúng loại dữ liệu |
| Mixed-case + casefold flag | Engine behavior | Kết quả đúng |
| Pattern source từ client | Pattern policy | Không raw compile nếu ngoài quyền |
| Runtime version thay đổi | Compatibility | Kết quả/cost không hồi quy |
| AbortSignal/Promise timeout | JS behavior | Không coi là ngắt được sync regex |
| Worker/process bị timeout | Isolation | Dừng child, cleanup tài nguyên |
| Dotnet Regex timeout | Engine-specific | Bắt exception, fail closed |
| RegexOptions.NonBacktracking unsupported construct | Compile | Fail rõ; không âm thầm fallback |
| Go/Rust regex với input dài | Resource limits | Vẫn áp size/work quota |
| Stored value từ DB | Second-order | Revalidate tại sink |
| Worker pool nhiều tenant | Fairness | Không cạn queue/concurrency |
| Error log chứa raw input | Logging | Không rò PII hoặc log forging |
| CI chạy trên máy yếu | Test robustness | Có hard deadline, không treo |
| SIEM dashboard nhận kết quả | Downstream | Không tự diễn giải data như code |

**Lưu ý:** Dòng “timeout” là **phát hiện vấn đề cần sửa**; nó không phải điều kiện “ứng dụng đã an toàn” chỉ vì test cuối cùng cũng dừng. Release gate nên yêu cầu pattern hợp lệ trong ngân sách và không có dấu hiệu catastrophic growth.

## 47. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Regex không nhận code từ user nên không thể bị tấn công.” | Input do user kiểm soát vẫn có thể gây ReDoS với pattern cố định. |
| “Test input hợp lệ và input sai ngắn là đủ.” | Cần near-miss dài có trần và benchmark. |
| “Chỉ regex nested quantifiers mới gây vấn đề.” | Overlapping alternatives, unanchored searches và cấu trúc khác cũng đáng review. |
| “Có `.*` nghĩa là chắc chắn exponential.” | Phải xét grammar, engine, API và input. |
| “Regex khác nào cũng chạy như nhau.” | Engine/flags/version khác nhau về thuật toán và semantics. |
| “Đo elapsed time sau match là đã đặt timeout.” | Nếu match kẹt, phép đo cuối không chạy. |
| “`Promise.race` hoặc HTTP timeout dừng synchronous RegExp.” | Không đảm bảo dừng CPU trên event loop. |
| “Future.cancel(true) chắc chắn dừng Java regex.” | Regex thread không nhất thiết honor interruption. |
| “Một pattern có length cap nên không thể DoS.” | Với ambiguity cao, cap vẫn có thể quá lớn; còn tổng work. |
| “Go/Rust regex tuyến tính không cần limits.” | Vẫn có input, compile, memory và nhiều lần match. |
| “Input được escaped nên không còn ReDoS.” | Escaping literal không sửa pattern cố định mơ hồ. |
| “Một lần test nhanh chứng minh Big-O tuyến tính.” | Cần static reasoning, corpus và engine-specific evidence. |
| “Tăng n tới khi timeout mới đáng tin.” | Có thể tự DoS; dùng n nhỏ, deadline, dừng sớm. |
| “Property-based testing tự tìm được near-miss.” | Fuzzer nên có grammar-aware generators. |
| “Đổi engine không cần regression chức năng.” | Các tính năng/Unicode/anchors có thể khác. |
| “Timeout là đủ, không cần sửa regex.” | Timeout chỉ giảm blast radius, không sửa gốc. |
| “Chỉ cần chống ReDoS ở HTTP endpoint.” | Stored data, job, imports và thư viện bên thứ ba cũng có thể gọi regex. |
| “Log input gây chậm để điều tra là vô hại.” | Có thể lộ dữ liệu và log injection; dùng structured telemetry. |

## 48. Checklist kiểm thử an toàn trước release

- [ ] Đã xác định mọi regex ở đường xử lý dữ liệu không tin cậy?
- [ ] Đã biết pattern source, flags, engine/version và match API thực tế?
- [ ] Đã xác nhận regex thực sự cần thiết thay vì parser/enum/token checker?
- [ ] Đã review nested repetitions, overlap, wildcard và unanchored search?
- [ ] Đã thiết kế near-miss corpus với mẫu thất bại muộn?
- [ ] Đã có valid/invalid/boundary/Unicode/control-char tests?
- [ ] Đã giới hạn input length sau parse/normalize và trước regex?
- [ ] Đã giới hạn số input fields, số regex rules và match count?
- [ ] Đã chặn raw user pattern hoặc áp restricted engine/sandbox nếu nghiệp vụ cần?
- [ ] Đã đánh giá **đúng** engine, flags và match mode trong production?
- [ ] Phép đo có dùng monotonic clock và môi trường có ghi nhận?
- [ ] Có process/worker isolation với watchdog cho test nguy cơ cao?
- [ ] Không dựa vào Promise/asyncio/Future cancellation như bảo đảm regex sync sẽ dừng?
- [ ] Có deadline, memory/CPU quota và max n cho harness?
- [ ] Test dừng ngay khi gặp timeout thay vì tăng payload?
- [ ] Có phân biệt match time với compile/startup overhead?
- [ ] Có test engine behavior khi pattern sai hoặc feature unsupported?
- [ ] Có kiểm thử total work budget, concurrency và fairness theo tenant?
- [ ] Có dự phòng khi timeout: fail closed, cleanup, không retry vô hạn?
- [ ] Có regression corpus khi update runtime/dependency?
- [ ] Có SAST/static review kết hợp behavioral test, không tin hoàn toàn một bên?
- [ ] Có integration tests trên API/job thực, sau decode và normalization?
- [ ] Có monitoring latency, timeout rate, worker occupancy và dropped jobs?
- [ ] Logs dùng structured fields và không lưu raw payload nhạy cảm?
- [ ] Release criteria được định nghĩa, không dựa vào một số millisec từ máy dev?
- [ ] Nếu sửa regex, đã kiểm thử lại tập input được chấp nhận và từ chối?

## 49. Ghi nhớ

**Test pathological input** là kiểm thử những chuỗi có hình dạng khiến regex phải cân nhắc rất nhiều cách khớp, đặc biệt **gần khớp nhưng thất bại muộn**. Những ca này giúp phát hiện **catastrophic và super-linear backtracking** mà unit tests chức năng thông thường không tìm thấy.

Quy trình đáng tin cậy:

1. **Tìm đúng ranh giới:** user input, pattern, flags, engine và điểm gọi match.
2. **Tạo corpus có kiểm soát:** valid, fail-early, near-miss, boundary và Unicode; độ dài nhỏ với trần rõ.
3. **Đo nhưng không đánh cược:** monotonic timing, nhiều lần đo, kết hợp static analysis; dùng process/worker isolation và hard deadline.
4. **Sửa gốc:** đơn giản hóa grammar, loại bỏ ambiguous repetition, dùng typed validator/parser hoặc engine tuyến tính phù hợp.
5. **Giới hạn tổng chi phí:** input length, rule count, matches, concurrency, quota/tenant fairness.
6. **Duy trì bảo vệ:** unit/integration/CI regression và structured telemetry về latency/timeouts mà không lộ dữ liệu.

**Bất biến quan trọng:** **Chuỗi dữ liệu ngoài không được phép khiến trình thông dịch regex thực hiện lượng công việc không tương xứng hoặc vượt ngân sách tài nguyên mà hệ thống đã chấp thuận.** Phát hiện điều đó phải diễn ra trong kiểm thử có cách ly, không phải bằng cách tạo tải không giới hạn trên môi trường phục vụ người dùng.





