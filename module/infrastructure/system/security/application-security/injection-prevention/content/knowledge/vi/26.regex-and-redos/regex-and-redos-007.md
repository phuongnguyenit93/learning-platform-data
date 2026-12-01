# Possessive quantifier: kiểm soát backtracking và giảm nguy cơ ReDoS

> **Chương:** Regex và ReDoS  
> **Bài học:** Possessive quantifier  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi. Module bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; kỹ thuật phòng vệ gồm tham số hóa, output encoding, kiểm thử và giữ đúng ranh giới theo ngữ cảnh.

## Mục tiêu học tập

Hoàn thành bài học, người đọc có thể:

1. Mô tả ba chế độ định lượng regex **greedy**, **lazy** và **possessive**, phân biệt thứ tự tìm kiếm với hành vi cho phép/không cho phép backtracking.
2. Đọc và viết cú pháp `*+`, `++`, `?+` và `{m,n}+` trên các regex engine **có hỗ trợ**, hiểu liên hệ với **atomic group** `(?>...)`.
3. Giải thích nguyên nhân một regex backtracking có thể thử rất nhiều phương án khớp, tạo **Regular Expression Denial of Service (ReDoS)**.
4. Chứng minh được khi nào possessive quantifier **bảo toàn tập chuỗi được chấp nhận** và khi nào nó **thay đổi kết quả khớp**.
5. Nhận diện những engine không hỗ trợ possessive quantifier, nhất là JavaScript RegExp, .NET Regex theo cú pháp thông thường và các engine RE2-style.
6. Áp dụng các chiến lược bổ sung: sửa cấu trúc regex, dùng ký tự phân tách không chồng lấn, chọn engine thời gian tuyến tính, giới hạn input và đo hiệu năng trong môi trường cô lập.
7. Xây unit, property-based và performance regression tests có **giới hạn nhỏ, không tạo payload phá hoại**.

## 1. Vì sao phải học possessive quantifier?

Regular expression (regex) là ngôn ngữ mô tả mẫu text. Ứng dụng dùng regex để:

- Kiểm tra email, username, mã định danh hoặc format dữ liệu.
- Trích xuất thông tin từ logs, HTTP headers, file, câu lệnh hay văn bản.
- Tách trường theo delimiter hoặc tìm kiếm chuỗi.
- Xử lý rewrite rules, URL routing và user-generated search.
- Kiểm tra dữ liệu import, webhook, queue và file upload.

Nhiều regex engine sử dụng **backtracking**: khi một lựa chọn khớp ban đầu khiến phần tiếp theo thất bại, engine có thể quay lui và thử lựa chọn khác.

Backtracking là tính năng hữu ích nhưng cũng có thể tạo **chi phí xử lý tăng rất mạnh** khi mẫu mơ hồ được áp lên input do người khác kiểm soát. Lỗi hiệu năng có thể thành **ReDoS** nếu một request chiếm CPU/thread đủ lâu để làm giảm khả năng phục vụ.

**Possessive quantifier** là công cụ khóa một quyết định tiêu thụ ký tự: nó lấy phần text theo quy tắc của quantifier, sau đó **không trả lại những ký tự đã lấy** cho phần regex phía sau. Đây là một cách hạn chế backtracking tại vị trí cụ thể.

Tuy nhiên, **possessive không phải một nút "chống ReDoS toàn bộ"** và không phải engine nào cũng có nó. Muốn dùng đúng phải hiểu cả **ngữ nghĩa khớp** lẫn **cấu trúc nguyên nhân gây backtracking**.

## 2. Nguồn và sink trong tình huống ReDoS

```text
User-controlled text
  query / form / path / filename
  API JSON / webhook / log
              |
              v
      Application handler
              |
              v
    Regex match / search / replace
              |
              v
       Regex execution engine
          /             \
         /               \
   Deterministic      Backtracking
    work               with ambiguous
                       alternatives
         \               /
          \             /
           v           v
        CPU / latency / thread occupancy
                   |
                   v
          Service availability
```

**Source** có thể là input string hoặc chính regex pattern nếu hệ thống cho người dùng tự đặt biểu thức. **Sink** là thao tác thực thi regex, ví dụ `Pattern.matcher(...).matches()` trong Java, `re.fullmatch(...)` trong Python hoặc `RegExp.prototype.test(...)` trong JavaScript.

Đừng nhầm hai tình huống:

- **Untrusted text + trusted regex có cấu trúc xấu:** ReDoS có thể xảy ra dù caller không được sửa pattern.
- **Untrusted regex pattern:** caller có thể đưa mẫu quá tốn tài nguyên hoặc có semantics ngoài dự kiến; cần allowlist/DSL/engine policy và quota riêng.

Possessive quantifier giúp xử lý **một số nguồn backtracking trong pattern**, nhưng nó không tự xác thực input, phân quyền hay giới hạn tài nguyên.

## 3. Quantifier trong regex nói chung

Một quantifier mô tả số lần một biểu thức con được lặp:

| Cú pháp | Ý nghĩa cơ bản |
|---|---|
| `A*` | 0 hoặc nhiều lần `A` |
| `A+` | 1 hoặc nhiều lần `A` |
| `A?` | 0 hoặc 1 lần `A` |
| `A{m}` | Đúng `m` lần |
| `A{m,n}` | Từ `m` đến `n` lần |
| `A{m,}` | Ít nhất `m` lần |

Trong nhiều backtracking regex engines, quantifier thông thường có tính **greedy**: nó ưu tiên tiêu thụ nhiều ký tự nhất có thể, **nhưng có thể trả bớt** nếu phần regex phía sau cần.

Nói chính xác, greediness là **thứ tự ưu tiên tìm kiếm**, không phải lời cam kết sẽ luôn giữ toàn bộ ký tự đến cuối match.

Quantifier có thể áp cho một literal, character class, group hoặc biểu thức con:

```regex
a+
[0-9]+
(?:ab)+
(?:cat|dog){1,3}
```

Khi biểu thức lặp bên trong có nhiều cách khớp cùng một đoạn text, số lựa chọn backtracking có thể tăng rất nhanh.

## 4. Greedy, lazy và possessive khác nhau ra sao?

Xét một **backtracking engine hỗ trợ cả ba**:

| Chế độ | Ví dụ | Chiến lược |
|---|---|---|
| Greedy | `a+` | Ưu tiên lấy nhiều; nếu cần, **trả lại** |
| Lazy (reluctant) | `a+?` | Ưu tiên lấy ít; nếu cần, **mở rộng** |
| Possessive | `a++` | Lấy theo kiểu greedy và **không trả lại** |

Minh họa với input `aaaaX` và pattern có một phần cần ký tự `a`:

```text
Input:      a a a a X

Greedy a+:
  thử lấy aaaa
  nếu phần sau cần a -> có thể trả bớt một a

Lazy a+?:
  thử lấy a
  nếu phần sau chưa khớp -> có thể lấy thêm a

Possessive a++:
  lấy aaaa
  quyết định được chốt; phần sau không lấy lại a
```

Quan trọng: **lazy không đồng nghĩa nhanh hơn greedy**. Lazy vẫn có thể backtrack và một mẫu lazy mơ hồ cũng có thể có độ phức tạp xấu. Possessive thay đổi **khả năng quay lại**, không chỉ thứ tự.

## 5. Cú pháp possessive quantifier

Trong engine có hỗ trợ:

```regex
a*+
a++
a?+
a{2,5}+
[a-z]++
(?:ab|cd)++
```

Đọc lần lượt:

- `a*+`: không hoặc nhiều `a`; không nhả bớt các `a` đã tiêu thụ.
- `a++`: một hoặc nhiều `a`, giữ nguyên số lần tiêu thụ khi phần sau thất bại.
- `a?+`: có hoặc không có `a`, quyết định theo hướng ưu tiên có `a` và không hoàn tác.
- `a{2,5}+`: tiêu thụ trong giới hạn 2–5 lần rồi giữ quyết định.
- `[a-z]++`: một hoặc nhiều chữ thường ASCII, không nhả lại.
- `(?:ab|cd)++`: lặp các nhánh trong group, chốt lượng text đã match.

**Cú pháp `++` không có nghĩa "lặp hai lần".** `+` đầu là quantifier "một hoặc nhiều"; `+` sau là modifier **possessive** của quantifier đó.

Ở các engine không hỗ trợ, cú pháp có thể báo lỗi biên dịch. Không được sao chép pattern từ Java sang JavaScript rồi mặc định hoạt động giống nhau.

## 6. Ví dụ ngắn: possessive có thể làm match thất bại

Xét pattern:

```regex
a+a
```

Input:

```text
aa
```

Engine backtracking có thể:

1. `a+` greedily lấy hai ký tự `aa`.
2. Literal `a` cuối không còn ký tự để match.
3. `a+` **nhả lại** một ký tự.
4. Literal `a` match ký tự cuối → toàn pattern thành công.

Giờ đổi sang:

```regex
a++a
```

`a++` lấy cả hai ký tự `aa` rồi **không nhả lại**. Literal `a` cuối thất bại. Trong phép match toàn chuỗi, pattern không match.

| Input | `a+a` | `a++a` |
|---|---|---|
| `aa` | Match | Không match |
| `aaa` | Match | Không match |
| `a` | Không match | Không match |

Đây là lý do **không được tự động biến mọi quantifier thành possessive**. Chúng có thể **đổi tập ngôn ngữ được chấp nhận**, không chỉ cải thiện hiệu năng.

## 7. Dùng full-match để tránh nhầm với tìm kiếm substring

Phần lớn ví dụ về bảo toàn semantics cần giả định **khớp toàn input**, không phải tìm một substring.

Trong Python:

```python
import re

assert re.fullmatch(r"a+a", "aa") is not None
assert re.fullmatch(r"a++a", "aa") is None  # Python 3.11+
```

Trong Java:

```java
Pattern greedy = Pattern.compile("a+a");
Pattern possessive = Pattern.compile("a++a");

boolean g = greedy.matcher("aa").matches();      // true
boolean p = possessive.matcher("aa").matches();  // false
```

Sự khác biệt giữa:

- **Full match:** toàn bộ input phải thuộc regex.
- **Search/find:** engine có thể bắt đầu ở nhiều vị trí trong input.
- **Prefix match:** chỉ cần khớp phần đầu.

Có ảnh hưởng lớn đến độ phức tạp và kết quả. Một regex tìm kiếm không neo có thể bị thử lại ở **nhiều vị trí bắt đầu** dù mỗi lần thử riêng lẻ không quá tốn.

Đối với validation, ưu tiên `fullmatch`/`matches` khi API hỗ trợ; không dựa vào `^...$` nếu chưa xét multiline và **quy tắc `$` có thể match trước newline cuối** ở một số engine.

## 8. Greedy khác possessive ở dấu hỏi và định lượng có biên

Không chỉ `+` mới có chế độ possessive.

Ví dụ:

```regex
a?a
a?+a
```

Với input `a`:

- `a?a` có thể cho optional `a?` nhả lại ký tự để `a` cuối match.
- `a?+a` giữ ký tự `a` ở optional part và không nhả, nên thất bại.

Với quantifier có biên:

```regex
a{2,4}a
a{2,4}+a
```

Với `aaa`:

- Greedy `a{2,4}` có thể nhả từ 3 xuống 2 lần, để literal `a` cuối match.
- Possessive `a{2,4}+` lấy cả 3 rồi giữ, literal cuối thất bại.

**Biên trên `{m,n}` không mặc nhiên chứng minh regex an toàn** khi quantifier đó bị lặp bên ngoài hoặc các nhánh vẫn chồng lấn. Cần xem toàn bộ cấu trúc.

## 9. Một ví dụ an toàn về mặt semantics: ký tự phân tách không chồng lấn

Giả sử cần đọc tên field cho tới dấu phẩy, và dấu phẩy **không được nằm trong tên**.

Pattern:

```regex
[^,]*,
```

Có thể viết theo possessive ở engine hỗ trợ:

```regex
[^,]*+,
```

Vì `[^,]` **không thể tiêu thụ dấu phẩy**, không có cách nào mà việc nhả một ký tự của `[^,]*` làm xuất hiện dấu phẩy mới cần cho literal `,`.

Trên những input đơn giản, hai pattern thường có cùng kết quả match:

| Input | Greedy | Possessive |
|---|---|---|
| `name,value` | Match `name,` | Match `name,` |
| `,value` | Match `,` | Match `,` |
| `name` | Không có dấu phẩy → fail | Không có dấu phẩy → fail |
| `a,b,c` | Match `a,` | Match `a,` |

Đây là một **điều kiện thiết kế tốt**: tập ký tự quantifier được phép lấy và literal/token tiếp theo **rõ ràng tách biệt**.

**Lưu ý phạm vi:** ví dụ không phải CSV parser. CSV có quoted fields, escaped quotes và dòng nhiều cột; đừng dùng `[^,]*+,` để parse CSV đầy đủ.

## 10. First-set disjointness và tại sao nó hữu ích

Một heuristic khi review:

> Nếu phần có thể bị tiêu thụ bởi quantifier **không thể** là phần tử đầu mà token kế tiếp yêu cầu, việc chuyển thành possessive có thể bảo toàn kết quả khớp.

Ví dụ:

```regex
[0-9]++X
```

Vì `[0-9]` không thể match `X`, không cần nhả chữ số để `X` có cơ hội khớp.

Tuy nhiên, đây chỉ là **heuristic theo ngữ pháp** chứ không phải chứng minh tổng quát:

- Group lồng nhau có thể có nhiều cách tiêu thụ.
- Lookarounds có thể yêu cầu xem xét ngữ cảnh.
- Backreferences có thể phụ thuộc capture trước đó.
- Alternative branches có thể chồng lấn.
- Unicode, case-insensitive mode, normalization và flags có thể làm tập ký tự thực khác cách đọc trực giác.
- Regex engine có khác biệt về syntax/semantics.

Muốn đổi một regex production, cần **review ngữ nghĩa và test** trên tập trường hợp hợp lệ, không chỉ kiểm tra nó chạy nhanh hơn với một input xấu.

## 11. Tại sao backtracking có thể nổ số lựa chọn?

Xét regex với quantifier lồng nhau:

```regex
(a+)+
```

Trong một engine backtracking điển hình, chuỗi gồm `n` ký tự `a` có thể được phân chia thành nhiều nhóm lặp:

```text
aaaa

aaaa
a | aaa
aa | aa
aaa | a
a | a | aa
a | aa | a
...
a | a | a | a
```

Mỗi ranh giới giữa hai ký tự có thể "cắt" hoặc "không cắt". Số cách phân chia `n` ký tự thành các đoạn không rỗng là:

\[
2^{n-1}
\]

Một regex engine không nhất thiết sẽ liệt kê **toàn bộ** cách phân chia trong mọi ca; nó có thể có các tối ưu hóa. Nhưng khi yêu cầu match **thất bại muộn**, nó có thể phải xét rất nhiều khả năng.

Ví dụ mẫu kinh điển kết hợp kiểm tra toàn chuỗi:

```regex
(a+)+
```

với text dạng:

```text
aaaa...aaaa!
```

Nếu dùng API full-match, phần `a` có thể khớp nhiều cách nhưng ký tự `!` cuối khiến kết quả **không khớp**. Một số backtracking engines có thể mất thời gian rất lớn.

Đây là ví dụ giáo dục về **catastrophic backtracking**, không phải yêu cầu tạo chuỗi cực dài để tấn công hệ thống. Chỉ dùng input nhỏ trong sandbox có quota khi kiểm thử.

## 12. Possessive quantifier loại bỏ một nguồn backtracking lồng nhau

Với mẫu vừa nêu:

```regex
(a+)+
```

trên engine có hỗ trợ, có thể đổi phần bên trong thành possessive:

```regex
(a++)+
```

Ý tưởng:

1. `a++` ở lần lặp đầu tiêu thụ tất cả ký tự `a` liên tiếp.
2. Phần `a++` đã tiêu thụ **không bị chia lại thành các nhóm ngắn hơn**.
3. Group ngoài `+` không có cơ hội tạo nhiều phân hoạch `a` giống trường hợp cũ.
4. Khi ký tự khác làm full-match thất bại, phần lồng nhau không phát sinh cùng cây lựa chọn cũ.

Với regex cụ thể này, giải pháp tốt hơn nữa thường là **đơn giản hóa cấu trúc**:

```regex
a+
```

Trong chế độ full-match, ba pattern trên đều chấp nhận những chuỗi gồm **một hoặc nhiều `a`**; pattern đơn giản `a+` thể hiện đúng yêu cầu hơn và ít tạo đường tối ưu hóa phức tạp.

**Kết luận thiết kế:** possessive có thể giảm backtracking, nhưng **xóa quantifier lồng nhau dư thừa** thường là chiến lược tốt hơn nếu bảo toàn ngôn ngữ được chấp nhận.

## 13. So sánh ba hướng xử lý cùng một lỗi

| Mẫu | Ý định | Đặc điểm |
|---|---|---|
| `(a+)+` | Một hoặc nhiều `a` | Lồng quantifier gây nhiều phân hoạch ở backtracking engine |
| `(a++)+` | Vẫn một hoặc nhiều `a` | Khóa lựa chọn của inner repetition |
| `a+` | Một hoặc nhiều `a` | Tối giản, dễ review và thường phù hợp nhất |

Khi sửa code thật:

- Nếu mục đích thực sự chỉ là một dãy ký tự đồng nhất, **đơn giản hóa**.
- Nếu grammar cần nhiều nhóm lặp nhưng chúng có separator phân biệt, dùng **separator rõ ràng**.
- Nếu không thể đơn giản hóa mà vẫn dùng backtracking engine, cân nhắc possessive/atomic group **đúng vị trí**.
- Nếu pattern có quá nhiều nhánh mơ hồ hoặc user-controlled, cân nhắc một engine **không backtracking**.
- Bất kể cách nào, có **input limits, timeout/isolated execution khi cần, performance test**.

Không đánh giá một fix chỉ bằng việc pattern biên dịch thành công.

## 14. Possessive không tự thay thế kiểm tra toàn chuỗi

Giả sử username phải có 1–32 ký tự ASCII trong tập `[A-Za-z0-9_]`.

Không nên chỉ viết:

```regex
[A-Za-z0-9_]++
```

rồi dùng API `search()` mà mong cả input được validate; engine có thể tìm một substring hợp lệ trong input sai.

Ở Python 3.11+:

```python
import re

USERNAME = re.compile(r"[A-Za-z0-9_]{1,32}+")

def valid_username(value: str) -> bool:
    return (
        isinstance(value, str)
        and USERNAME.fullmatch(value) is not None
    )
```

Dùng `fullmatch` đảm bảo không có suffix ngoài pattern. Nhưng với character class và bound này, possessive **không nhất thiết mang lợi ích đáng kể** vì bản thân pattern rất đơn giản và có giới hạn độ dài.

Nếu engine không hỗ trợ possessive, có thể dùng `[A-Za-z0-9_]{1,32}` với full-match API. Việc dùng possessive nên có **lý do được chứng minh**, không phải thêm dấu `+` vào mọi pattern theo thói quen.

## 15. Atomic group `(?>...)` là gì?

**Atomic group** làm một nhóm regex trở thành vùng mà engine **không quay lại thử những lựa chọn bên trong** sau khi đã rời nhóm.

Ví dụ:

```regex
(?>a+)
```

Trong nhiều backtracking engines có hỗ trợ, nó tạo hành vi tương tự `a++` đối với tình huống này.

So sánh khái niệm:

```regex
a++
(?>a+)
```

Hai mẫu trên thường cùng chốt lựa chọn match của `a+`, nhưng cần kiểm tra cú pháp và engine cụ thể.

Atomic group cũng có thể bao gồm **alternation**:

```regex
(?>ab|a)b
```

Với input `ab`, atomic group có thể chọn `ab` trước, khiến `b` cuối thất bại. Nhóm không được backtrack để thử nhánh `a`. Ngược lại, nếu bỏ atomicity:

```regex
(?:ab|a)b
```

engine backtracking có thể quay lại chọn `a` rồi match `b` cuối, dẫn tới thành công.

Đây là một ví dụ khác cho thấy **atomicity có thể thay đổi ngôn ngữ khớp**, không chỉ thời gian.

## 16. Possessive quantifier và atomic group không phải "chống backtracking mọi nơi"

Một possessive quantifier chỉ khóa phần nó kiểm soát. Một regex gồm nhiều vùng khác vẫn có thể sinh nhiều nhánh.

Ví dụ cấu trúc khái niệm:

```regex
(a++)+(b|bb)+
```

Ở đây, `a++` giúp phần `a`, nhưng `(b|bb)+` vẫn có alternation chồng lấn trên ký tự `b`. Nếu phần sau thất bại muộn, vùng `b` có thể vẫn tạo backtracking lớn trong một số engine.

Tương tự, một atomic group ở đầu pattern không bảo vệ:

- Nested quantifiers khác.
- Ambiguous alternation ở nhánh sau.
- Lookarounds có cấu trúc phức tạp.
- Backreferences.
- Nhiều điểm bắt đầu search.
- Regex được build động từ một đoạn user-supplied pattern.

**Phân tích toàn pattern, không chỉ một quantifier.**

## 17. Một ví dụ alternation mơ hồ: `(a|aa)+`

Xét mẫu:

```regex
(a|aa)+
```

Hai lựa chọn `a` và `aa` cùng bắt đầu bằng ký tự `a`. Một chuỗi dài toàn `a` có nhiều cách phân hoạch thành các đơn vị 1 hoặc 2 ký tự.

Trong full-match với ký tự cuối không phù hợp, một backtracking engine có thể thử nhiều phân hoạch trước khi kết luận thất bại.

Có thể cân nhắc:

- Viết lại nếu mục tiêu chỉ là chuỗi `a`: `a+`.
- Tạo grammar/character class/segment có **ranh giới rõ**.
- Dùng possessive/atomic syntax nếu cần khóa lựa chọn và semantics hợp lệ.
- Dùng engine tuyến tính khi workload phù hợp.
- Thêm quota và test.

**Không mặc định rằng thêm possessive vào outer `+` sẽ giải quyết mọi mơ hồ bên trong `(a|aa)`.** Cần kiểm tra chính xác vị trí mà engine vẫn có thể backtrack và những lựa chọn bị khóa.

## 18. Ví dụ dùng separator có cấu trúc

Giả sử một danh sách gồm các token chữ thường, ngăn bằng dấu phẩy:

```text
alpha,beta,gamma
```

Một pattern ở engine có possessive:

```regex
[a-z]++(?:,[a-z]++)*
```

Khi dùng **full-match**, các phần token chữ thường được giữ, và dấu phẩy không nằm trong `[a-z]`. Vì vậy một token không cần nhả ký tự để dấu `,` tiếp theo khớp.

Mẫu không cần possessive cũng rất rõ:

```regex
[a-z]+(?:,[a-z]+)*
```

Khi input lớn hơn dự kiến, parser có thể dễ bảo trì hơn regex. Nếu token cho phép quoted commas, escaped delimiter hoặc Unicode, **đừng mở rộng regex một cách mù quáng**; viết parser theo grammar thực.

Một bài kiểm tra tốt gồm:

- `alpha`: hợp lệ.
- `alpha,beta`: hợp lệ.
- `alpha,,beta`: sai.
- `,alpha`: sai.
- `alpha,`: sai.
- `alpha,beta!`: sai.

Possessive ở đây là **công cụ optimization/commit point**, không thay business validation.

## 19. Possessive quantifier có giảm ReDoS tới độ phức tạp O(n) không?

**Không thể khẳng định chung.**

Một regex như `(a++)+` loại bỏ sự chia lại dãy `a` ở pattern cụ thể, nên giúp tránh một nguồn tăng trưởng rất lớn. Nhưng độ phức tạp toàn pattern còn phụ thuộc:

- Engine implementation.
- Kích thước và cấu trúc regex.
- Alternation/lookaround/backreference còn lại.
- Chế độ search hay full-match.
- Unicode handling và case folding.
- Input length/cấu trúc.
- Preprocessing/capture-group extraction.
- Những tối ưu hóa như auto-possessification hoặc DFA fallback.

Ngay cả một regex tuyến tính về thời gian cũng cần **giới hạn input**, vì input cực lớn có thể gây CPU/memory usage đáng kể theo hệ số tuyến tính.

Thay vì viết "cứ `++` là O(n)", hãy chứng minh một trong các điều sau:

1. Regex được đơn giản hóa thành grammar dễ kiểm soát.
2. Engine có **đảm bảo thuật toán** đối với tập syntax được hỗ trợ.
3. Một phân tích cụ thể cho thấy ambiguity bị loại bỏ.
4. Test hiệu năng với giới hạn và theo dõi regression xác nhận behavior đại diện, nhưng **benchmark không thay chứng minh**.

## 20. Ngữ nghĩa của failure path quan trọng hơn success path

Nhiều regex dễ khớp nhanh trên input hợp lệ nhưng thất bại rất chậm trên input **gần hợp lệ**:

```text
aaaaaa
aaaaaa!
```

Trong mẫu mơ hồ, ký tự `!` cuối khiến engine phải thử lại nhiều phân hoạch của đoạn `a` phía trước trước khi biết không khớp.

Vì vậy performance tests nên có:

- Input hợp lệ ngắn.
- Input hợp lệ dài trong quota.
- Input không hợp lệ sai **ngay đầu**.
- Input không hợp lệ sai **ngay cuối**.
- Input lặp cùng một loại ký tự.
- Input xen kẽ các nhánh mơ hồ.
- Input Unicode/combining marks nếu pattern hỗ trợ.
- Input với newline cuối, để kiểm tra full-match semantics.

Không cần input hàng triệu ký tự hoặc "payload nổ" để phát hiện regex thiết kế sai. Một chuỗi test nhỏ có giới hạn và điểm quan sát rõ có thể đủ chỉ ra tăng trưởng bất thường.

## 21. Java Pattern: hỗ trợ possessive quantifiers

Java `java.util.regex.Pattern` hỗ trợ cú pháp possessive:

```regex
X*+
X++
X?+
X{n}+
X{n,m}+
```

Ví dụ kiểm tra nhanh:

```java
import java.util.regex.Pattern;

public final class PossessiveDemo {
    public static void main(String[] args) {
        Pattern greedy = Pattern.compile("a+a");
        Pattern possessive = Pattern.compile("a++a");

        System.out.println(greedy.matcher("aa").matches());      // true
        System.out.println(possessive.matcher("aa").matches());  // false
    }
}
```

Java `Matcher.matches()` yêu cầu **toàn bộ input** khớp, thích hợp với validation. `Matcher.find()` tìm substring và có thể thử nhiều vị trí.

Những lưu ý quan trọng:

- `Pattern` được compile một lần nếu pattern cố định, tránh compile trong vòng lặp.
- `Pattern.quote(userLiteral)` giúp coi text từ người dùng là literal khi bắt buộc xây pattern động; **đây là kiểm soát regex injection**, không tự chữa ambiguity của phần pattern tin cậy.
- Java `Pattern` có tính năng lookaround/backreference; possessive ở một chỗ không biến toàn bộ thành engine tuyến tính.
- `Matcher` không có timeout trực tiếp phổ quát cho mọi pattern; cần thiết kế execution isolation khi threat model yêu cầu.

## 22. Java: ví dụ sửa nested quantifier

Ví dụ Java dùng một input **nhỏ** minh họa hành vi:

```java
import java.util.regex.Pattern;

public final class ReDoSSmallDemo {
    private static final Pattern AMBIGUOUS =
        Pattern.compile("(a+)+");

    private static final Pattern POSSESSIVE =
        Pattern.compile("(a++)+");

    private static final Pattern SIMPLIFIED =
        Pattern.compile("a+");

    public static void main(String[] args) {
        for (String value : new String[] {"a", "aaaa", "aaaa!"}) {
            boolean oldResult =
                AMBIGUOUS.matcher(value).matches();
            boolean possessiveResult =
                POSSESSIVE.matcher(value).matches();
            boolean simpleResult =
                SIMPLIFIED.matcher(value).matches();

            if (oldResult != possessiveResult ||
                oldResult != simpleResult) {
                throw new AssertionError("Semantic mismatch");
            }
        }
    }
}
```

Chương trình không đo benchmark hay chạy một input gây quá tải. Nó giúp kiểm tra **ngữ nghĩa cơ bản**.

Để thay regex trong production, mở rộng tests cho:

- Chuỗi rỗng.
- Đầu/cuối ký tự khác `a`.
- Ký tự Unicode.
- Chuỗi có newline cuối.
- Các giá trị sát giới hạn độ dài thực tế.

Đối với pattern này, lựa chọn `a+` thường đơn giản hơn cả `(a++)+`.

## 23. Java: atomic group bên cạnh possessive

Java hỗ trợ atomic group:

```regex
(?>...)
```

Với trường hợp đơn giản:

```java
Pattern possessive = Pattern.compile("a++X");
Pattern atomic = Pattern.compile("(?>a+)X");

boolean one = possessive.matcher("aaaX").matches();
boolean two = atomic.matcher("aaaX").matches();
```

Cả hai biến thể đều khớp ví dụ này. Tuy nhiên không nên kết luận mọi biến đổi từ một regex phức tạp `A++` sang `(?>A+)` có semantics giống nhau **trong mọi cách nhóm/precedence/engine** mà không review.

Đặc biệt nếu `A` gồm captures, lookaround, nested alternation hoặc ranh giới zero-width, việc đổi cấu trúc có thể ảnh hưởng nhóm capture và vị trí matching.

Khi chỉ cần một vùng commitment rõ trong pattern Java, lựa chọn giữa possessive và atomic group nên theo **khả năng đọc hiểu và ngữ nghĩa đã kiểm chứng**.

## 24. Python 3.11+: `re` hỗ trợ possessive quantifiers

Bắt đầu từ **Python 3.11**, module `re` tiêu chuẩn hỗ trợ possessive quantifiers `*+`, `++`, `?+`, `{m,n}+` và atomic groups `(?>...)`.

Ví dụ:

```python
import re
import sys

if sys.version_info < (3, 11):
    raise RuntimeError("Examples require Python 3.11+")

greedy = re.compile(r"a+a")
possessive = re.compile(r"a++a")

assert greedy.fullmatch("aa") is not None
assert possessive.fullmatch("aa") is None

safe_token = re.compile(r"[a-z]++")
assert safe_token.fullmatch("hello") is not None
assert safe_token.fullmatch("hello!") is None
```

Với Python cũ hơn, không được dùng cú pháp này nếu engine `re` chưa hỗ trợ. Có thể:

- Đơn giản hóa regex mà không cần possessive.
- Dùng một engine/thư viện khác **có hỗ trợ rõ** nếu kiến trúc cho phép.
- Dùng parser/validation thủ công.
- Nâng runtime có kế hoạch, kèm regression tests.

**Đừng dựa vào cú pháp của package `regex` (third-party) để suy rằng `re` built-in ở mọi Python version giống nhau.**

## 25. Python: validate user input và giới hạn kích thước

Một ví dụ Python 3.11+:

```python
import re

MAX_USERNAME_LENGTH = 64
USERNAME_RE = re.compile(r"[A-Za-z0-9_]++")

def valid_username(value: object) -> bool:
    if not isinstance(value, str):
        return False

    if not (1 <= len(value) <= MAX_USERNAME_LENGTH):
        return False

    return USERNAME_RE.fullmatch(value) is not None
```

Điểm phòng vệ:

1. Kiểm tra type.
2. Giới hạn length **trước regex**.
3. `fullmatch` đảm bảo toàn chuỗi hợp lệ.
4. Character class rõ ràng.
5. Possessive đảm bảo quantifier không nhả ký tự trong ví dụ.

**Nhưng regex `[A-Za-z0-9_]+` thông thường cũng đơn giản và hợp lý ở đây.** Thêm possessive không mang đến một chứng cứ bảo mật riêng vì pattern đã không chứa nested ambiguity.

Nếu validation liên quan Unicode username, không tự thay `[A-Za-z0-9_]` bằng `\w` mà không xem Unicode semantics và chính sách confusables/normalization của hệ thống.

## 26. PCRE2/Perl: possessive là tính năng của backtracking engine

Các regex engines như **PCRE2** và **Perl** hỗ trợ possessive quantifiers và atomic groups, với một số khác biệt khác về grammar, flags và tối ưu hóa.

Ví dụ PCRE-style:

```regex
\A[a-z]++\z
```

Ý định: khớp toàn subject với một hoặc nhiều chữ thường ASCII trong những modes phù hợp.

Trong PCRE2, có thể:

- Dùng `*+`, `++`, `?+`, `{m,n}+`.
- Dùng `(?>...)` cho atomic regions.
- Thiết lập **match/depth/heap limits** theo API cung cấp.
- Giới hạn input bytes và số lần chạy.
- Kiểm tra parser mode và Unicode/UTF flags.

Một số engine/phiên bản có **auto-possessification optimizations**; vì vậy benchmark có thể cho thấy ít khác biệt giữa greedy và possessive ở một mẫu đơn giản. **Đừng dựa vào tối ưu hóa ngầm làm thay đổi behavior như một guarantee bất biến khi thay runtime**.

Với PHP dùng PCRE2, `preg_match` có thể dùng possessive, nhưng hệ thống còn chịu các giới hạn xử lý regex và behavior error reporting riêng. Khi kiểm tra thực tế, test cả **kết quả boolean và lỗi engine/limits**, không coi một lần `false` là "input không khớp" nếu bản chất là resource limit error.

## 27. .NET Regex: dùng atomic group hoặc NonBacktracking theo điều kiện

Trong **.NET Regex** theo cú pháp thông thường, không dùng `*+`/`++` như shorthand possessive tương tự Java/Python 3.11. Một lựa chọn liên quan là **atomic group**:

```regex
(?>a+)
```

Ví dụ C#:

```csharp
using System;
using System.Text.RegularExpressions;

var pattern = new Regex(
    @"(?>a+)",
    RegexOptions.CultureInvariant,
    TimeSpan.FromMilliseconds(100)
);

Console.WriteLine(pattern.IsMatch("aaaa")); // true
```

Đây là minh họa API và timeout, **không có nghĩa atomic group luôn cần thiết** cho `a+`. Với validation, nên dùng API/anchoring thích hợp và đừng nhầm `IsMatch` là full-match.

Trên những phiên bản .NET hiện đại hỗ trợ, `RegexOptions.NonBacktracking` là một hướng khác để đạt bảo đảm thời gian tuyến tính theo khả năng của engine. Nhưng nó **không hỗ trợ mọi construct** của backtracking engine (ví dụ một số lookarounds/backreferences), nên không thể bật như một flag rồi mong mọi regex cũ tự hoạt động.

Cũng cần lưu ý: **regex timeout** hạn chế một số tình huống trong engine có hỗ trợ, nhưng không là bằng chứng correctness/authorization, và không thay input-size quotas.

## 28. JavaScript RegExp: không hỗ trợ possessive quantifiers

Trong **ECMAScript RegExp thông thường**, đừng dùng:

```javascript
// Không hợp lệ theo cú pháp RegExp thông thường:
new RegExp("a++");
```

`a++` không phải cú pháp possessive được hỗ trợ trong JavaScript RegExp; cần chọn giải pháp khác. Tương tự, atomic group `(?>...)` không phải tính năng tiêu chuẩn của JavaScript RegExp thông thường ở phạm vi ví dụ này.

Những lựa chọn an toàn:

1. **Đơn giản hóa mẫu**, tránh nested ambiguity.
2. Dùng character class + full validation contract.
3. Giới hạn input length trước khi match.
4. Đưa logic phức tạp sang parser hữu hạn hoặc các API string.
5. Nếu cần regex có đảm bảo tuyến tính, chọn giải pháp/engine được hỗ trợ và kiểm tra sandbox/interface.
6. Với nguồn input đối kháng, tránh synchronous catastrophic regex trên main event loop.
7. Thiết lập latency/CPU budgets ở lớp xử lý hoặc process isolation phù hợp.

Đừng sao chép snippet `a++` từ Java vào code Node.js rồi tìm cách "sửa syntax" bằng cách thêm dấu `?`; lazy quantifier không tương đương possessive.

## 29. JavaScript: validator đơn giản không cần possessive

Một username chỉ gồm ASCII letters, digits và underscore:

```javascript
function validUsername(value) {
  if (typeof value !== "string") return false;
  if (value.length < 1 || value.length > 64) return false;

  // Kiểm tra ký tự BỊ CẤM, tránh phụ thuộc
  // dấu $ có thể khớp trước newline ở cuối.
  return !/[^A-Za-z0-9_]/u.test(value);
}
```

Mẫu này không có nested quantifiers hay alternation phức tạp; thao tác kiểm tra ký tự đơn giản và có **độ dài input tối đa**.

Các trường hợp:

```javascript
console.assert(validUsername("user_42") === true);
console.assert(validUsername("user\n") === false);
console.assert(validUsername("a-b") === false);
console.assert(validUsername("") === false);
console.assert(validUsername("a".repeat(65)) === false);
```

Nếu dùng Regex cho pattern phức tạp trong JavaScript, hãy đánh giá **worst-case behavior của engine thực tế**, vì JavaScript execution thường đồng bộ trên event loop. Một ReDoS có thể làm chậm nhiều request trong cùng process.

## 30. RE2, Go regexp và Rust regex: không có backtracking kiểu truyền thống

Một số regex engines thiết kế để **tránh catastrophic backtracking** bằng thuật toán khác, với những giới hạn về syntax:

- **RE2**: tập syntax được giới hạn để hỗ trợ matching với bảo đảm tuyến tính theo input cho pattern đã biên dịch, trong mô hình công bố của engine.
- **Go `regexp`**: dùng cú pháp/động cơ RE2-style, không hỗ trợ possessive quantifier như Java.
- **Rust `regex` crate**: ưu tiên mô hình matching có độ phức tạp được kiểm soát, không cho nhiều tính năng backtracking như backreferences/lookaround theo cú pháp đó.

Các engine này **không cần `++` để khóa backtracking** theo cách của Java/Python/PCRE2, và cú pháp possessive thường **không được chấp nhận**.

Tuy vậy:

- Thời gian/bộ nhớ vẫn phụ thuộc **kích thước pattern, input và engine configuration**.
- Một regex gồm hàng nghìn alternatives hoặc input cực lớn vẫn có thể gây chi phí đáng kể.
- Không phải mọi tính năng PCRE có thể chuyển nguyên sang RE2.
- Kiểm tra compatibility và semantics, đặc biệt capture groups, Unicode và flags.

Chọn engine là một **quyết định kiến trúc**. Một possessive quantifier chỉ là một **quyết định cục bộ trong một regex**.

## 31. Bảng hỗ trợ cú pháp theo nhóm engine

| Engine | Possessive `a++` | Atomic `(?>...)` | Điểm cần nhớ |
|---|---|---|---|
| Java `Pattern` | Có | Có | Backtracking engine; không tự giải quyết tất cả ReDoS |
| Python `re` 3.11+ | Có | Có | Cần kiểm tra runtime tối thiểu |
| Python `re` cũ hơn 3.11 | Không | Không | Đổi cách viết/nâng runtime |
| PCRE2 | Có | Có | Có match/depth/resource limits theo API |
| Perl regex | Có | Có | Cần kiểm tra flags/phiên bản |
| .NET `Regex` thông thường | Không theo cú pháp `++` | Có | Xem timeout, `NonBacktracking` khi phù hợp |
| JavaScript `RegExp` thông thường | Không | Không | Cần rewrite, quotas hoặc engine khác |
| RE2/Go `regexp` | Không | Không theo cú pháp này | Thiết kế không cần backtracking possessive |
| Rust `regex` crate | Không | Không | Hỗ trợ cú pháp có giới hạn để kiểm soát độ phức tạp |

Bảng là **định hướng chọn công cụ**, không phải một bản sao exhaustive specification cho mọi library/fork/runtime. Khi port giữa các engine, viết **compatibility tests** trong đúng deployment target.

Đừng bỏ qua sự khác biệt giữa `PCRE`, `PCRE2`, `Python re` và package `regex`: chúng không phải cùng một implementation.

## 32. ReDoS từ regex pattern do người dùng cung cấp

Một tính năng "custom search regex" có thể cho user nhập pattern:

```text
Search term: regex supplied by external caller
```

Ở đây nguồn không tin cậy là **pattern source**, không chỉ input text.

Rủi ro:

- Pattern chứa nested quantifiers/ambiguous alternatives.
- Pattern dùng backreferences/lookarounds đắt.
- Pattern được lặp trên rất nhiều bản ghi.
- Pattern compile quá lớn hoặc dùng nhiều resources.
- Pattern được đưa vào backtracking engine trên input không giới hạn.

Phòng vệ phù hợp:

1. Không cho raw regex nếu một **DSL/search filter** hữu hạn đủ dùng.
2. Nếu chỉ cần tìm literal, **escape literal** theo regex syntax hoặc dùng string search API.
3. Dùng engine có guarantees phù hợp với tập feature cần.
4. Áp limits cho pattern length, number of runs, input length, output size.
5. Có auth, rate limits, quotas theo user/tenant.
6. Giám sát compile/match latency, error rates và cancellation.
7. Không kỳ vọng app tự thêm possessive vào pattern của user mà không làm thay đổi ý nghĩa truy vấn.

**Đây là nơi possessive quantifier không phải phòng vệ chính**: nếu attacker kiểm soát toàn bộ regex, họ có thể dùng cấu trúc khác với vùng bạn tự khóa.

## 33. Regex injection và ReDoS là hai vấn đề có thể giao nhau

**Regex injection** xảy ra khi dữ liệu không tin cậy được ghép vào **regex source**, làm nó có quyền quyết định operators hoặc nhóm/capture thay vì chỉ là literal.

Ví dụ cần review:

```javascript
// Không an toàn nếu searchTerm được coi là regex source:
const pattern = new RegExp("^" + searchTerm + "$");
```

Nếu mục tiêu là tìm đúng text literal, cần dùng API string hoặc hàm escaping literal theo regex grammar, nhưng:

- Regex literal escaping **không thay** validation business rules.
- Nếu phần prefix/suffix cố định vẫn có nested ambiguity, escaping user literal không chữa ReDoS của phần đó.
- Một user-supplied pattern có thể gây ReDoS không cần "thay cấu trúc" của pattern tin cậy vì họ đã được phép tạo pattern.

Một cách tránh toàn bộ regex nếu chỉ cần equality:

```javascript
function exactMatch(value, expectedLiteral) {
  return typeof value === "string" &&
         typeof expectedLiteral === "string" &&
         value === expectedLiteral;
}
```

Khi có thể dùng so sánh string, **không cần đẩy dữ liệu qua regex parser**.

## 34. Một anti-pattern khác: "match bất cứ thứ gì" trong nhóm lặp

Các cấu trúc dạng:

```regex
(.*)+
(.+)+
(.*?)+
```

cần được xem xét đặc biệt trong backtracking engines, nhất là khi còn các literal/alternation phía sau gây late failure.

Vấn đề có thể là:

- Nested repetitions.
- Một nhóm có thể match **chuỗi rỗng**, làm engine phải ngăn vòng lặp rỗng và có các đường backtracking phức tạp.
- Nhiều cách phân phối cùng một đoạn text giữa các lần lặp.
- Dữ liệu không có delimiter rõ.
- Regex search được thử ở nhiều offset.

Giải pháp thường tốt hơn:

- Xác định rõ grammar và delimiter.
- Loại bỏ quantifier lồng dư.
- Chuyển từ `.*` sang character class không thể vượt delimiter khi phù hợp.
- Dùng parse state machine/string operations.
- Chỉ thêm possessive sau khi kiểm tra semantics.

**Lazy `.*?` không phải "phiên bản an toàn" của `.*`**. Nếu cấu trúc vẫn cho nhiều nhánh, chi phí có thể vẫn lớn.

## 35. Việc chuyển thành possessive có thể phá một parser hợp lệ

Xét pattern dựa trên ngữ nghĩa phân tách suffix:

```regex
.*X
```

Trong full-match hoặc search, `.*` có thể tiêu thụ rồi nhả ký tự để chữ `X` cuối khớp.

Nếu đổi thành:

```regex
.*+X
```

thì phần `.*+` có thể tiêu thụ cả `X` và không nhả, làm pattern thất bại trên input mà bản cũ khớp.

Cách diễn đạt tốt hơn khi muốn kết thúc bằng `X`:

- Nếu grammar cho phép bất kỳ ký tự trước `X`, cần một thiết kế engine-specific không tạo path mơ hồ không cần thiết.
- Nếu `X` không được nằm trong prefix, `[^X]*+X` có thể là lựa chọn đúng.
- Nếu prefix có thể chứa `X` và cần chọn **X cuối**, đừng dùng `[^X]*+` vì nó đổi ngôn ngữ được chấp nhận.
- Có thể dùng string API như `endsWith("X")` khi chỉ cần kiểm tra suffix.

**Semantics trước hiệu năng.** Không được hy sinh input hợp lệ một cách vô thức để làm benchmark nhanh hơn.

## 36. Một ví dụ parser delimiter tốt hơn regex

Giả sử input có dạng `name:value`, với quy tắc:

- `name` gồm 1–32 ký tự chữ thường ASCII.
- Delimiter là dấu hai chấm đầu tiên.
- `value` có thể chứa ký tự bất kỳ trong giới hạn.
- Không có `:` trong `name`.

Có thể viết bằng string operations:

```javascript
function parsePair(input) {
  if (typeof input !== "string" || input.length > 1024) {
    throw new Error("Invalid input");
  }

  const colon = input.indexOf(":");
  if (colon < 1 || colon > 32) {
    throw new Error("Invalid separator");
  }

  const name = input.slice(0, colon);
  const value = input.slice(colon + 1);

  if (/[^a-z]/.test(name)) {
    throw new Error("Invalid name");
  }

  return { name, value };
}
```

Không cần possessive để giải quyết một grammar vốn có dấu phân tách rõ. Khi logic cần rất nhiều nested groups/captures hoặc escaping phức tạp, parser với trạng thái cụ thể có thể dễ **giải thích và kiểm thử** hơn regex.

**Regex là công cụ tốt**, nhưng không phải mọi parser đều nên là một regex duy nhất.

## 37. Atomicity có thể ảnh hưởng capture groups

Một quantifier/group có captures:

```regex
((a)+)+
```

Nếu chuyển cấu trúc thành atomic/possessive, ngoài tập input được match, cần chú ý:

- Capture cuối cùng của một group lặp có thể khác theo backtracking path.
- Các nhóm có/không tham gia match có thể khác.
- Vị trí index của capture groups có thể thay khi thêm group capturing.
- Replacement string/backreferences có thể phụ thuộc groups.
- Một regex search có thể tìm substring ở offset khác khi sớm commit.
- Named groups có thể được giữ nhưng giá trị capture khác.

Khi đang sửa regex dùng để **trích xuất dữ liệu**, test cần so sánh:

1. Có match hay không.
2. Match span/index.
3. Tất cả capture groups/named groups.
4. Replacement output nếu dùng `replace`.
5. Kết quả trên Unicode/multiline.

Một fix chỉ kiểm tra boolean có thể bỏ qua **behavior regression** ở extraction.

## 38. Lookarounds, backreferences và những giới hạn của possessive

Một số constructs tăng sức biểu đạt nhưng cũng làm analysis khó hơn:

- **Lookahead/lookbehind**: assertion ở vị trí hiện tại.
- **Backreference**: phụ thuộc text đã capture.
- **Conditional subpatterns** ở những engines hỗ trợ.
- **Recursive/subroutine calls** trong một số regex flavors.
- **Backtracking verbs** và engine-specific features.

Possessive chỉ khóa điểm lặp **nơi nó xuất hiện**. Nó không tự ngăn mọi nhánh do constructs khác tạo.

Một rule thực dụng:

- Với validation đơn giản, dùng grammar gọn có **character classes và bounded lengths**.
- Với parsing phức tạp, cân nhắc parser.
- Với untrusted patterns, tránh engine cho phép rất nhiều constructs khó phân tích.
- Nếu dùng backtracking engine cho pattern phức tạp, áp **resource limits** và ownership review.

Không dùng một quy tắc lint "regex có `++` nên đạt chuẩn ReDoS" vì đó là kiểm tra ký tự, không phải kiểm tra độ phức tạp.

## 39. Input size limit là defense-in-depth

Giả sử endpoint xác minh mã có tối đa 128 ký tự. Kiểm tra:

```python
if len(code) > 128:
    raise ValueError("Input too long")
```

giúp hạn chế **không gian input đối kháng**, nhưng không nên kết luận mọi regex dưới 128 ký tự là an toàn.

Một pattern có exponential backtracking vẫn có thể tốn thời gian lớn với một số độ dài vừa phải. Ngược lại, một pattern tuyến tính trên 10 triệu ký tự vẫn có thể tiêu tốn CPU/memory vượt ngân sách nghiệp vụ.

Cần dùng nhiều lớp:

1. Limit HTTP/request body bytes trước decode.
2. Limit size của field thực trước regex.
3. Schema/type validation.
4. Regex/engine phù hợp.
5. Deadline/CPU quota hoặc isolated worker cho tác vụ đối kháng.
6. Per-user/per-tenant rate limits và concurrency limits.
7. Metrics cho latency bất thường.

Độ dài tính theo **bytes, code points hay grapheme clusters** cần nhất quán với parser và sản phẩm. JavaScript `string.length` đếm UTF-16 code units, khác Python `len()` trên Unicode code points.

## 40. Timeout: cần hiểu phạm vi của từng engine

Một số regex APIs hỗ trợ timeout hoặc match limits; một số không.

| Môi trường | Cân nhắc |
|---|---|
| .NET `Regex` | Có overload/options cho match timeout; khi timeout cần xử lý exception |
| PCRE2 | Có match/depth/heap limits theo API/config |
| Java `Pattern` | Không có một timeout match API phổ quát; không dựa vào thread interrupt đơn giản |
| Python `re` | Standard `re` không có per-match timeout parameter phổ quát |
| Node.js `RegExp` | Đồng bộ; timeout Promise không buộc nó dừng khi event loop đang bị block |
| RE2-style | Mô hình tránh exponential backtracking nhưng vẫn cần input/resource quotas |

**Quan trọng:** trong Java, `Future.cancel(true)` hoặc `Thread.interrupt()` không đảm bảo một match regex CPU-bound dừng đúng lúc. Trong Node.js, chạy regex đồng bộ trên main event loop khiến timer cũng có thể bị trễ.

Với workload đối kháng có yêu cầu chặn cứng, cân nhắc:

- Engine tuyến tính.
- Worker/process có thể **kết thúc an toàn** khi quá deadline.
- Tách API phục vụ request khỏi regex-heavy tasks.
- Queue/concurrency limits và per-job resource quotas.

Không ghi "đã dùng timeout" làm kết luận bảo mật khi cơ chế không thực sự cắt được execution.

## 41. Benchmark regex một cách có trách nhiệm

Để so sánh pattern, không dùng payload cực dài hoặc chạy một mẫu đã biết có thể treo process.

Một kế hoạch đo an toàn:

1. Chạy trong **local sandbox** được phép và có CPU/memory/time quota.
2. Chọn **tập input nhỏ, tăng chậm**, gồm positive và late-failure cases.
3. Đặt **trần input length cứng** (ví dụ 4, 8, 12, 16 ký tự cho một demo nhạy cảm) rồi chỉ mở rộng có kiểm soát nếu đã kiểm tra.
4. Có max number of repetitions và tổng benchmark runtime.
5. So sánh **thời gian khớp**, không gồm compile cost nếu đang đo match.
6. Chạy warm-up hợp lý nếu benchmark JIT engine, nhưng không tạo tải bất thường.
7. Ghi runtime, OS, engine flags và phiên bản.
8. Kiểm tra kết quả match/captures **trước khi** so thời gian.
9. Nếu một ca chạm trần, **dừng**; không tăng đầu vào để đạt "kỷ lục".

Đồ thị tăng nhanh qua vài điểm là **tín hiệu** cần điều tra, không tự là chứng minh công thức độ phức tạp. Ngược lại, benchmark đẹp trên một engine không bảo đảm kết quả khi đổi engine.

## 42. Java benchmark minh họa với giới hạn nhỏ

Đây là ví dụ mô tả cách đo **có kiểm soát**; không dùng làm stress test production:

```java
import java.util.regex.Pattern;

public final class BoundedRegexProbe {
    private static final Pattern AMBIGUOUS =
        Pattern.compile("(a+)+");
    private static final Pattern SIMPLIFIED =
        Pattern.compile("a+");

    private static long elapsedNanos(Pattern p, String input) {
        long start = System.nanoTime();
        boolean result = p.matcher(input).matches();
        long elapsed = System.nanoTime() - start;

        if (result) {
            throw new AssertionError("Expected a negative case");
        }
        return elapsed;
    }

    public static void main(String[] args) {
        for (int n : new int[] {4, 8, 12, 16}) {
            String input = "a".repeat(n) + "!";
            long oldNs = elapsedNanos(AMBIGUOUS, input);
            long newNs = elapsedNanos(SIMPLIFIED, input);

            System.out.printf(
                "n=%d oldNs=%d newNs=%d%n",
                n, oldNs, newNs
            );
        }
    }
}
```

**Cảnh báo:** thời gian có thể bị nhiễu bởi JIT, GC, scheduling và optimizations; số đo một lần không dùng làm bằng chứng production. Input tối đa trong ví dụ chỉ có 17 ký tự. Nếu muốn benchmark nghiêm túc, dùng harness chuẩn (ví dụ JMH cho Java), vẫn giới hạn dataset và isolation.

Trên một engine đã optimize tốt, chênh lệch có thể rất nhỏ; đó không làm mất giá trị của việc **loại bỏ cấu trúc mơ hồ**.

## 43. Unit test: đảm bảo ngữ nghĩa không đổi

Trước khi tối ưu regex, xác định contract input hợp lệ. Ví dụ một field chỉ cho phép `a`:

```python
import re

CASES = [
    ("", False),
    ("a", True),
    ("aaaa", True),
    ("b", False),
    ("aaa!", False),
    ("a\n", False),
    ("aaab", False),
]

old = re.compile(r"(a+)+")
new = re.compile(r"a+")

for value, expected in CASES:
    old_result = old.fullmatch(value) is not None
    new_result = new.fullmatch(value) is not None

    assert old_result == expected
    assert new_result == expected
```

Đây là bài test **behavior**, không benchmark. Với regex phức tạp, phải bổ sung:

- Input ở ranh giới length.
- Unicode/case-folding.
- Newline cuối và multiline.
- Các nhánh alternation.
- Captures/named groups.
- Substring search vs full-match.
- Replacement output.

Nếu chuyển sang possessive làm thay đổi kết quả mong muốn, đó là **regression**, dù hiệu năng tốt hơn.

## 44. Unit test: bắt đúng thay đổi semantics của possessive

Với Python 3.11+:

```python
import re

def match(pattern: str, value: str) -> bool:
    return re.fullmatch(pattern, value) is not None

assert match(r"a+a", "aa")
assert not match(r"a++a", "aa")

assert match(r"a?a", "a")
assert not match(r"a?+a", "a")

assert match(r"a{2,4}a", "aaa")
assert not match(r"a{2,4}+a", "aaa")

assert match(r"[^,]*,", "a,b") is False
assert match(r"[^,]*+,", "a,b") is False
assert match(r"[^,]*,", "a,")
assert match(r"[^,]*+,", "a,")
```

Test này minh họa **hai loại behavior**:

1. Khi quantifier và token sau chồng lấn (`a+a`), possessive có thể đổi kết quả.
2. Khi chúng tách biệt (`[^,]*+,`), có thể giữ nguyên kết quả ở grammar tương ứng.

Không dùng `findall` hay search rồi so với full-match tests mà không giải thích semantics.

## 45. Property-based test: so sánh old/new trên miền nhỏ

Nếu đang thay một regex production, có thể tạo tất cả chuỗi ngắn trên alphabet hữu hạn:

```python
import itertools
import re

old = re.compile(r"(a+)+")
new = re.compile(r"(a++)+")  # Python 3.11+

alphabet = ["a", "b", "!"]

for size in range(0, 7):
    for chars in itertools.product(alphabet, repeat=size):
        value = "".join(chars)

        assert (
            old.fullmatch(value) is not None
        ) == (
            new.fullmatch(value) is not None
        )
```

Giới hạn size nhỏ tránh tạo test đối kháng không cần thiết. Alphabet ở đây chỉ là bài học về tính tương đương; nó **không chứng minh tương đương trên mọi Unicode string**.

Có thể mở rộng:

- Randomized cases có seed.
- Grammar-specific valid/invalid generators.
- Differential tests giữa engines khi port.
- Capture group/span equality.
- Time budget và test-suite timeout.

Property-based testing hữu ích để tìm **counterexample** khi thay đổi semantics, nhưng không chứng minh hiệu năng worst-case một cách tự động.

## 46. Kiểm tra false positive và false negative khi đánh giá ReDoS

### False positive

Một static analyzer cảnh báo regex có nested quantifier, nhưng:

- Input không thể vượt một quota rất nhỏ và đã được kiểm tra trước.
- Engine dùng mô hình không backtracking.
- Character classes/disjoint branches làm số nhánh thực không bùng nổ.
- Pattern có atomic/possessive structure đúng và được test.
- Đo thời gian chậm do network/DB/IO, không phải regex match.

Tuy nhiên, **đừng bỏ cảnh báo chỉ vì một benchmark ngắn chạy nhanh**; cần xét cấu trúc và deployment.

### False negative

Một analyzer không cảnh báo vì pattern chứa `++`, nhưng:

- Một nhánh khác còn mơ hồ.
- Pattern dùng backreferences/complex lookarounds.
- Search thử rất nhiều vị trí.
- Input size không bị giới hạn.
- Regex do user tạo động.
- Wrapper/library chạy trên engine khác dự kiến.
- Pattern được gọi hàng nghìn lần trong một request.
- Timeout không thể dừng regex đồng bộ.

Kết luận phải dựa trên **pattern + engine + input contract + call frequency + resource limits**, không chỉ một ký tự hoặc điểm đo.

## 47. Regex extraction vs validation: mục tiêu khác nhau

Có hai use cases:

**Validation:**

```text
Input phải hoàn toàn đúng định dạng.
```

Chọn full-match, schema và length checks.

**Extraction:**

```text
Tìm một mẫu nằm giữa nhiều text khác.
```

Cần xác định:

- Engine có thử nhiều starting positions không.
- Có bao nhiêu matches/captures trong một input.
- Dùng `findAll`/`global` có nguy cơ tạo output cực lớn không.
- Một match zero-length có làm vòng lặp application không tiến không.
- Có chạy pattern trên logs/files nhiều MB mà không quota không.
- Có backreference/alternation khiến extraction phức tạp không.

Một possessive quantifier có thể giảm backtracking **bên trong mỗi lần thử** nhưng không giới hạn số lần pattern được gọi ở tầng ứng dụng.

Đối với untrusted logs hoặc documents, áp cả **input-size quota**, **max matches** và **cancellation**.

## 48. Flags và Unicode có thể làm assumptions sai

Regex flags và Unicode semantics thay đổi tập chuỗi được match:

- Case insensitive có thể làm literal/character class khớp thêm ký tự.
- Unicode modes ảnh hưởng `\w`, `\d`, character classes và code-point handling.
- Dot-all quyết định `.` có khớp newline không.
- Multiline thay ngữ nghĩa `^`/`$` ở các engine.
- Normalization có thể thay số code points.
- Locale/culture options khác nhau theo engine.

Ví dụ, `[A-Z]++` tưởng chỉ ASCII uppercase, nhưng trong một số case-insensitive/Unicode modes tập khớp rộng hơn ý định. Nếu token phía sau có khả năng khớp cùng ký tự dưới flags, điều kiện tách biệt có thể không còn.

Do đó khi nói "possessive bảo toàn semantics", phải nêu rõ:

1. Regex flavor/engine.
2. Flags.
3. Chế độ full-match/search.
4. Input normalization/charset.
5. Grammar contract.

Những giả định này thuộc **bằng chứng correctness**, không phải chi tiết trang trí.

## 49. Checklist chọn phương án fix ReDoS

Khi nhận được cảnh báo ReDoS, làm theo thứ tự:

1. **Xác định pattern thực** sau interpolation/building, không chỉ string literal trong source.
2. **Xác định engine/version**: Java, Python `re`, PCRE2, .NET, JavaScript, RE2...
3. **Xác định data source**: input text, untrusted pattern, log/import, hay query tự dựng.
4. **Xác định sink/call mode**: full-match, search, replace, findAll, router rewrite.
5. **Chỉ ra ambiguity**: nested quantifiers, overlapping alternatives, optional empty groups, backrefs.
6. **Định nghĩa ngôn ngữ input hợp lệ** và captures cần giữ.
7. **Thử đơn giản hóa** pattern, dùng delimiter/character class rõ hoặc string API.
8. Nếu cần **possessive/atomic group**, kiểm tra engine support và chứng minh các quyết định bị khóa không cần hoàn tác cho input hợp lệ.
9. Xem xét **linear-time engine** nếu mô hình product cho phép và pattern chưa cần features phức tạp.
10. Đặt type/size limits và quotas **trước** regex.
11. Có timeout/resource isolation đủ mạnh với workload đối kháng.
12. Thêm unit/semantic tests cho valid/invalid/captures/Unicode/newline.
13. Thêm bounded performance regression tests cho late-failure inputs.
14. Test đúng runtime/proxy/worker deployment, không chỉ môi trường developer.
15. Theo dõi latency/error/concurrency metrics sau triển khai.

**Mục tiêu là loại bỏ hoặc giới hạn đường tiêu thụ tài nguyên ngoài contract, không chỉ làm một chuỗi test chạy nhanh hơn.**

## 50. Case study: kiểm tra mã sản phẩm trong endpoint tìm kiếm

### Bối cảnh

Một API có endpoint:

```text
GET /products?code=<value>
```

Nghiệp vụ chỉ chấp nhận chuỗi từ 1–40 ký tự chữ hoa ASCII và chữ số.

Một implementation cũ dùng:

```regex
([A-Z0-9]+)+
```

và gọi full-match trên chuỗi từ query parameter.

### Vấn đề

- Quantifier lồng nhau dư thừa; có nhiều cách phân hoạch cùng đoạn text.
- Input "gần đúng" nhưng sai cuối có thể là ca tốn tài nguyên ở backtracking engine.
- Không có length limit trước regex.
- Regex được gọi nhiều lần ở tầng lọc/tìm kiếm.
- Tác vụ chạy cùng process xử lý HTTP requests.
- Metrics chỉ theo dõi trung bình latency, không theo dõi tail latency.

### Hướng sửa

Đầu tiên **sửa grammar**:

```regex
[A-Z0-9]{1,40}
```

Và kiểm tra bằng full-match. Trên engine hỗ trợ, có thể dùng:

```regex
[A-Z0-9]{1,40}+
```

nhưng possessive không bắt buộc vì pattern đã đơn giản và bounded.

Ví dụ Python:

```python
import re

CODE = re.compile(r"[A-Z0-9]{1,40}")

def valid_code(value):
    if not isinstance(value, str):
        return False

    if not (1 <= len(value) <= 40):
        return False

    return CODE.fullmatch(value) is not None
```

### Test hồi quy

| Test case | Kỳ vọng |
|---|---|
| `A` | Hợp lệ |
| `ABC123` | Hợp lệ |
| 40 ký tự đúng alphabet | Hợp lệ |
| 41 ký tự | Reject trước regex |
| `ABC-123` | Reject |
| `ABC!` | Reject |
| `ABC\n` | Reject bằng full-match |
| `a1` | Reject nếu nghiệp vụ case-sensitive |
| Empty/null/object | Reject |
| Chuỗi lặp dài nhưng vượt quota | Reject sớm |
| Engine/version update | Behavior/latency test vẫn đạt |
| Nhiều requests đồng thời | Không gây starvation ngoài ngân sách |

### Bài học

**Đơn giản hóa pattern + full-match + input limit** thường là fix dễ kiểm chứng hơn thêm possessive vào pattern vốn sai cấu trúc. Possessive hữu ích khi vẫn phải giữ grammar phức tạp và muốn khóa một điểm backtracking đã được chứng minh là không cần thiết.

## 51. Những hiểu nhầm thường gặp

### "Greedy đã lấy tối đa nên không backtrack"

Sai. Greedy ưu tiên lấy nhiều nhưng **có thể nhả** khi phần sau thất bại.

### "Lazy có nghĩa là an toàn hơn"

Sai. Lazy vẫn backtrack, chỉ thay thứ tự ưu tiên thử nghiệm.

### "Possessive luôn cải thiện tốc độ và không đổi kết quả"

Sai. `a+a` và `a++a` là phản ví dụ về semantics; ở những mẫu đơn giản engine có thể đã tối ưu nên không thấy cải thiện tốc độ.

### "Thêm dấu + thứ hai nghĩa là nhân đôi số lần lặp"

Sai. Trong engine hỗ trợ, `a++` là possessive modifier của `a+`.

### "Possessive có trong mọi regex flavor"

Sai. JavaScript RegExp và các RE2-style engines không chấp nhận cú pháp này theo cách Java/Python 3.11+/PCRE2 làm.

### "Bất kỳ regex có possessive đều không thể ReDoS"

Sai. Các nhánh/constructs khác hoặc số lần gọi có thể vẫn tiêu tốn tài nguyên.

### "Nested quantifier luôn là exponential ở mọi engine"

Không. Complexity phụ thuộc engine và optimizations; với RE2-style matching không có cùng backtracking tree. Nhưng trên một số backtracking engines, nested ambiguity có thể là vấn đề nghiêm trọng.

### "Đo benchmark nhanh là đã chứng minh an toàn"

Không. Benchmark chỉ lấy mẫu; phải xem cấu trúc, runtime, input quota, modes và counterexamples.

### "Độ dài input nhỏ luôn loại bỏ ReDoS"

Không chắc. Một regex tốn exponential work có thể gây hại với input ngắn hơn dự kiến; cần xét mức ngân sách thực và pattern.

### "Timeout Promise trong Node.js ngăn regex đồng bộ chạy quá lâu"

Sai. Nếu regex đang block event loop, timer/Promise không bắt buộc dừng matching.

### "Giới hạn input là đủ, không cần sửa regex"

Không hẳn. Input limit là defense-in-depth; mẫu mơ hồ vẫn nên được đơn giản hóa hoặc chạy trên engine được kiểm soát.

### "Dùng `^...$` giống hệt full-match mọi trường hợp"

Không luôn đúng. Multiline và quy tắc end-anchor có thể khiến `$` match trước newline cuối ở một số engine. Dùng full-match API hoặc anchor nghiêm ngặt tương ứng.

### "Khi đưa text vào regex phải HTML escape"

Sai. HTML escaping thuộc HTML sink; muốn tìm literal trong regex thì dùng regex literal quoting/escaping hoặc string APIs, không lấy HTML encoding làm regex escaping.

## 52. Ma trận test theo engine và tính năng

| Tình huống | Java | Python 3.11+ | JS RegExp | RE2/Go |
|---|---|---|---|---|
| `a++` compile | Có | Có | Không | Không |
| `(?>a+)` compile | Có | Có | Không theo cú pháp thường | Không |
| Regex đơn giản `[a-z]+` | Có | Có | Có | Có |
| Full-match API | `matches()` | `fullmatch()` | Xây logic/anchor phù hợp | API/anchor theo thư viện |
| User regex rất phức tạp | Review backtracking | Review backtracking | Review backtracking/event loop | Bị giới hạn syntax |
| Regex match timeout | Không có universal direct option | Không có universal direct option | Không có universal direct option | Không phải chính sách cần thiết duy nhất |
| Input length limit | Cần | Cần | Cần | Cần |
| Semantic regression tests | Cần | Cần | Cần | Cần |

Không dùng bảng này để suy ra một thư viện wrapper mang tên tương tự luôn dùng cùng engine. Ví dụ một package "regex" có thể chọn backend khác hoặc thay behavior qua version.

## 53. Liên hệ với các dạng injection khác

Trong module **Injection Prevention**, điểm chung là dữ liệu ngoài vượt ranh giới của một parser/interpreter hoặc gây quyền/tài nguyên vượt dự kiến:

| Nhóm | Interpreter/điểm rủi ro | Biện pháp phòng vệ điển hình |
|---|---|---|
| **Regex injection** | Text thành regex source | Literal quoting, DSL/allowlist, engine policy |
| **ReDoS** | Regex execution tiêu tốn CPU | Rewrite ambiguity, possessive/atomic đúng vị trí, engine tuyến tính, quotas |
| **SQL injection** | Text thành SQL syntax | Parameterized queries, allowlist identifiers |
| **NoSQL injection** | Object/text thành query operator | Schema, DSL builder, operator allowlist |
| **OS command injection** | Text thành shell command | Không ghép shell string, dùng argv |
| **Argument injection** | Dữ liệu thành flags/subcommands | Validate operand và option grammar |
| **LDAP injection** | Text thành LDAP filter/DN | Filter parameterization/escape đúng grammar |
| **XPath/XQuery injection** | Text thành XML query expression | Variable binding, expression templates |
| **SSTI** | Text thành server-side template source | Source cố định, bind context |
| **XSS/HTML injection** | Text thành browser markup/script | Contextual output encoding và safe DOM APIs |
| **XML entity expansion** | DTD/entity parser | Reject DTD, quotas, disable external resolution |
| **Header/CRLF injection** | Metadata field syntax | Header library, field-specific serialization |
| **CSV formula injection** | Spreadsheet formula parser | Formula-safe export policy, không chỉ CSV quoting |
| **Prompt injection** | Untrusted content thành chỉ thị cho agent/tool | Source separation, authorization, schema tools |

**ReDoS không đòi hỏi thực thi lệnh**: nguy cơ chính là **khả dụng của dịch vụ**, khi regex engine tiêu tốn tài nguyên từ input hợp lệ về mặt transport nhưng không được giới hạn hiệu quả.

Một ứng dụng có thể bind SQL đúng, encode HTML đúng, nhưng vẫn bị ReDoS khi validation regex mơ hồ chạy đồng bộ trước mọi bước đó.

## 54. Checklist review và triển khai Possessive quantifier

- [ ] Biết regex engine, version, flags và chế độ full-match/search/replace.
- [ ] Phân biệt `*`, `*?`, `*+`; `+`, `+?`, `++`.
- [ ] Biết possessive không cho quantifier nhả lại lượng text đã lấy.
- [ ] Không coi possessive là phép tối ưu hóa luôn bảo toàn semantics.
- [ ] Có test phản ví dụ `a+a` vs `a++a`.
- [ ] Đã review nested quantifiers và overlapping alternations.
- [ ] Đã thử đơn giản hóa pattern trước khi thêm atomicity.
- [ ] Khi dùng `[^,]*+,`, đã kiểm tra grammar delimiter thực tế.
- [ ] Không dùng possessive syntax trong engine không hỗ trợ.
- [ ] Có compatibility tests khi port Java/Python/PCRE2/.NET/JavaScript/RE2.
- [ ] Với Python `re`, xác minh version tối thiểu 3.11 khi dùng possessive.
- [ ] Với .NET, xem atomic groups/NonBacktracking/timeout theo khả năng runtime.
- [ ] Với JavaScript, tránh pattern nested mơ hồ trên main event loop.
- [ ] Với untrusted regex source, không chỉ thêm `++` rồi coi an toàn.
- [ ] Đã xác định toàn bộ source/sink, kể cả pattern tạo từ DB/queue/config.
- [ ] Có type/schema và input-size limits **trước** regex execution.
- [ ] Có bound cho số lần match và số bản ghi được quét.
- [ ] Có resource isolation/deadline thực sự có hiệu lực nếu input đối kháng.
- [ ] Performance tests dùng bounded inputs và local sandbox, không tạo bomb.
- [ ] Test positive/negative, nhất là late-failure suffix.
- [ ] Test Unicode, case-insensitive flags, multiline/newline cuối.
- [ ] Test capture group/span/replacement output nếu regex dùng để trích xuất.
- [ ] Test trên runtime/engine mà production dùng.
- [ ] Có unit/property-based/regression tests cho semantics trước và sau sửa.
- [ ] Không coi benchmark nhanh hay static analyzer PASS là bằng chứng tuyệt đối.
- [ ] Có metrics tail latency/CPU/concurrency để phát hiện regression.
- [ ] Code review ghi rõ vì sao commit point của possessive là hợp lệ.
- [ ] Với grammar quá phức tạp, cân nhắc parser hoặc linear-time engine.

## 55. Tổng kết

**Possessive quantifier** là biến thể của định lượng regex, ví dụ `a++`, trong đó engine **tiêu thụ theo hướng greedy rồi không trả lại** những ký tự thuộc lần match đó để thử những cách phân phối khác. Khi được áp đúng, nó có thể loại bỏ một điểm backtracking không cần thiết và giúp giảm nguy cơ **ReDoS**.

Nhưng có ba giới hạn bắt buộc nhớ:

1. **Ngữ nghĩa có thể thay đổi.** `a+a` có thể khớp `aa`, còn `a++a` không khớp, nên không được thêm `+` theo thói quen.
2. **Engine khác nhau.** Java, Python `re` 3.11+ và PCRE2 hỗ trợ possessive; JavaScript RegExp, .NET Regex theo cú pháp thông thường và RE2-style engines cần giải pháp/engine-specific syntax khác.
3. **Không có "miễn nhiễm ReDoS" toàn pattern.** Những nhánh mơ hồ khác, input dài, quá nhiều lần match hoặc regex source do người dùng điều khiển vẫn có thể tạo rủi ro.

Chiến lược bền vững là: **hiểu grammar → đơn giản hóa mẫu nếu có thể → xác nhận engine support → dùng possessive/atomic group đúng nơi cần khóa backtracking → kiểm thử ngữ nghĩa và hiệu năng trong sandbox → giữ input/resource budgets**. Một regex an toàn phải vừa **chấp nhận đúng dữ liệu nghiệp vụ**, vừa **không để dữ liệu không tin cậy buộc ứng dụng tiêu tốn tài nguyên vượt quyền**.
