# Regex timeout (bổ sung 2): Giới hạn thời gian so khớp, cô lập tác vụ và phòng chống ReDoS

## 1. Regex timeout là gì và vì sao cần bổ sung kiến thức?

**Regex timeout** là cơ chế giới hạn thời gian hoặc chi phí của một lần so khớp biểu thức chính quy (*regular expression*, regex) nhằm giảm nguy cơ ứng dụng bị chặn CPU, giữ worker quá lâu hoặc mất khả năng phục vụ khi gặp đầu vào gây **Regular Expression Denial of Service (ReDoS)**. Một số thư viện có **timeout bên trong regex engine**; số khác chỉ cho phép ứng dụng **ngừng đợi** kết quả, không bảo đảm phép so khớp đang chạy đã dừng.

Đây là bài **“Regex timeout (bổ sung 2)”** trong chương **Performance và DoS** thuộc module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu các dạng injection khi dữ liệu chưa tin cậy được diễn giải như lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng parameterization, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Regex có quan hệ với phạm vi này theo hai hướng:

- Một **regex pattern do người dùng kiểm soát** trở thành chương trình được regex engine thực thi trên dữ liệu.
- Một **regex pattern do ứng dụng sở hữu nhưng thiết kế tồi** có thể phản ứng rất chậm với chuỗi do người dùng kiểm soát, gây ReDoS ngay cả khi không có code injection hay SQL injection.

> **Thông điệp quan trọng:** Regex timeout là **hàng rào tài nguyên**, không phải chứng nhận rằng regex an toàn, không phải cách “sanitize” đầu vào và không thay việc chọn thuật toán/engine có độ phức tạp phù hợp. Đặc biệt, **deadline của HTTP request không tự đồng nghĩa với việc hủy được regex đang chặn CPU**.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **catastrophic backtracking**, regex có thời gian tuyến tính và những nguồn tiêu thụ CPU khác.
2. Tìm regex pattern và nguồn input không tin cậy trong HTTP, queues, file imports, search, log processing và công cụ LLM.
3. Phân biệt **engine-native timeout, resource limit, cooperative cancellation, async deadline và process termination**.
4. Hiểu giới hạn của regex API trên **.NET, Java, Python, JavaScript/Node.js, PHP/PCRE2, Go và các engine kiểu RE2**.
5. Chọn input/pattern limits, max attempts, concurrency quotas và timeout budget theo workload.
6. Thiết kế xử lý timeout **fail-closed khi regex là bước xác minh bảo mật** mà không gây side effects không mong muốn.
7. Tạo kiểm thử an toàn với chuỗi tổng hợp, time budget nhỏ, deadline oracle và kiểm tra không bị treo worker.
8. Đọc metrics về duration, timeout rate, worker saturation và false positives mà không log payload nhạy cảm.
9. Đánh giá cách xử lý regex động do khách hàng cung cấp, gồm chính sách tính năng và regex sandbox.
10. Review sự khác biệt giữa **“HTTP đã trả 408/504”** với **“CPU-consuming regex thật sự đã bị hủy”**.

### 1.2. Phạm vi chính xác của bài

Bài tập trung vào **cơ chế timeout và tính khả thi khi hủy regex**, ràng buộc input/pattern, kiểm thử và vận hành. Những phần giải thích nền tảng ReDoS được nhắc vừa đủ để người đọc tự hiểu nội dung; các ví dụ tuyệt đối **không yêu cầu chạy chuỗi tấn công kích thước lớn**.

## 2. Mối đe dọa: từ dữ liệu người dùng đến CPU exhaustion

### 2.1. Một regex có thể là điểm nghẽn của request

~~~mermaid
flowchart TD
    A["Client hoặc file/queue data"] --> B["Server nhận input"]
    B --> C["Input size + schema checks"]
    C --> D["Regex engine"]
    D --> E{"Match / no match / timeout?"}
    E -->|"Match"| F["Quy trình nghiệp vụ có kiểm quyền"]
    E -->|"No match"| G["Validation failure"]
    E -->|"Timeout"| H["Reject hoặc quarantine; không tự pass"]
    D -. "Backtracking quá lớn" .-> I["CPU busy / queue contention"]
    I --> J["Latency, worker saturation, DoS"]
~~~

### 2.2. Ba điều kiện tạo rủi ro ReDoS

1. Ứng dụng dùng **một pattern có nhiều nhánh so khớp mơ hồ** hoặc một engine có thể thực hiện lượng công việc lớn trên pattern đó.
2. Kẻ tấn công kiểm soát **chuỗi đầu vào, pattern, hoặc cả hai**, và có thể đưa dữ liệu tới regex.
3. Việc so khớp dùng tài nguyên hữu hạn chung với các request khác và **không có giới hạn phù hợp**.

Không cần có khả năng chạy mã hệ điều hành. Chỉ cần một regex chậm được gọi đủ nhiều lần đã có thể gây **CPU saturation, tăng p99 latency, cạn thread/worker pool hoặc queue backlog**.

### 2.3. Ai có thể kiểm soát pattern?

- Ứng dụng hard-code pattern nhưng user kiểm soát input.
- User tạo search rule, filter, alert rule hoặc webhook event matcher.
- Admin/partner tải lên một “validation regex” để ứng dụng chạy.
- Tool/LLM sinh pattern được lưu thành rule hoặc chạy ngay.
- Configuration hoặc dependency trả về pattern được app tin dùng.
- Hệ thống đọc nội dung logs/email/files vào pattern có sẵn.

Điểm cần review là **pattern nào được biên dịch, engine nào thực thi, input đến từ đâu, số lần gọi và mức quyền của worker**, không chỉ string chứa metacharacters.

### 2.4. Tác động không chỉ là timeout của một request

Một lần match chậm có thể giữ CPU lõi/worker; nếu request timeout ở gateway nhưng regex vẫn tiếp tục chạy, nhiều request có thể tồn tại như **các tác vụ mồ côi**. Với service nhiều tenants, một tenant có thể làm chậm tenant khác. Trong queue processing, retries tự động có thể tái kích hoạt cùng payload và gây **retry storm**.

## 3. Regex engine thực hiện so khớp như thế nào?

### 3.1. Backtracking engine

Nhiều engine hỗ trợ các khả năng như backreferences/lookaround và chọn đường backtracking để thử các nhánh. Với những cấu trúc mơ hồ, nó có thể thử lại cùng vùng input dưới nhiều cách chia nhóm khác nhau. Điều này **không làm mọi regex backtracking đều chậm**, nhưng có thể tạo worst-case tăng nhanh.

### 3.2. Ví dụ minh họa về mơ hồ

~~~regex
^(a+)+$
~~~

Trên các backtracking engines, phần `(a+)+` có nhiều cách chia chuỗi các ký tự `a` thành các nhóm. Một đầu vào là một dãy `a` nối với ký tự cuối **không phù hợp** có thể buộc engine xét nhiều cách phân chia trước khi kết luận không match. Đây là **pattern học thuật để hiểu rủi ro**, không phải hướng dẫn tạo workload lớn.

### 3.3. Những yếu tố hay làm độ phức tạp xấu

| Đặc điểm | Ví dụ minh họa | Rủi ro cần kiểm |
| --- | --- | --- |
| Nested ambiguous quantifiers | `(a+)+` | Nhiều cách chia cùng đoạn. |
| Overlapping alternatives | `(a|aa)+` | Các nhánh mô tả chuỗi trùng lặp. |
| Repeated optional groups | `(a?)+` | Nhiều đường lựa chọn, tùy engine tối ưu. |
| Wildcard kèm ràng buộc cuối | `(.*a)*b` | Mất thời gian thử lại khi cuối không khớp. |
| Backreferences | `(group)\1` | Khó dùng các thuật toán tuyến tính đơn giản. |
| Lookaround phức tạp | Nhiều assertions lồng nhau | Phụ thuộc engine và cấu trúc cụ thể. |
| Pattern do user nhập | Regex động bất kỳ | Không có bảo đảm complexity nếu không giới hạn grammar/engine. |

Các ví dụ là **red flags để review**, không phải quy tắc “có nested quantifier là chắc chắn vulnerable”. Engine tối ưu, anchoring, alphabet, input và cách biên dịch đều ảnh hưởng chi phí thật.

### 3.4. Regex có thể tuyến tính nhưng vẫn tốn tài nguyên

Một engine dùng thuật toán tuyến tính theo chiều dài input có thể tránh **catastrophic exponential backtracking**, nhưng không tránh **input quá lớn, pattern compilation quá tốn, số pattern quá nhiều, memory pressure hoặc hàng nghìn matches mỗi request**. Phải giới hạn cả **bytes, pattern count, matches, requests và concurrency**.

### 3.5. Không suy độ phức tạp chỉ từ một benchmark nhỏ

Một lần match nhanh trên 20 ký tự không chứng minh an toàn với 20.000 ký tự; ngược lại, một chuỗi chưa tối ưu chạy chậm trên máy CI không tự chứng minh catastrophic behavior. Cần **static analysis, engine understanding, bounded scaling tests và profiling**.

## 4. Regex timeout không chỉ có một nghĩa

### 4.1. Engine-native match timeout

Regex engine tự kiểm ngân sách thời gian trong khi match và phát tín hiệu timeout khi vượt ngưỡng. Ví dụ **.NET regex timeout**. Đây thường là cơ chế phù hợp hơn một thread-wait timeout, nhưng vẫn cần kiểm **độ chính xác, overhead, exception và actual library version**.

### 4.2. Match-step hoặc backtracking limit

Một số engines cho cấu hình số bước, độ sâu hoặc heap dùng trong matching. Ví dụ PCRE2 có **match limit, depth limit và heap limit**. Đây là **resource ceilings theo phép tính nội bộ**, **không phải wall-clock timeout**. Số bước không chuyển trực tiếp thành một thời gian chính xác trên mọi CPU.

### 4.3. Future/task deadline

~~~text
Thread A: wait for result with deadline 50ms
Thread B: synchronous regex is still executing
Thread A: timeout returned
Thread B: may remain busy indefinitely
~~~

Một `Future.get(timeout)`, `Promise.race` hoặc HTTP timeout có thể chỉ làm **caller ngừng chờ**, không chấm dứt execution. Nếu regex chạy trong một thread không ngắt được, CPU vẫn bị giữ.

### 4.4. Cooperative cancellation

Một job có thể kiểm `CancellationToken`/context flag giữa các bước. Nhưng một regex synchronous engine **không nhận hoặc không kiểm tín hiệu hủy** trong lúc so khớp thì cancel ở lớp ngoài không đảm bảo dừng kịp.

### 4.5. Worker/thread termination

Một số runtime cho phép kết thúc dedicated worker; cần xác minh **lệnh terminate có thật sự dừng tác vụ CPU**, giải phóng resources và không kéo theo shared state hỏng. Trong một số ngôn ngữ, việc giết thread cưỡng bức không được hỗ trợ hoặc không an toàn.

### 4.6. Process isolation

Chạy regex trong **process tách biệt** với CPU/memory/time budgets, rồi **kill process** khi quá ngưỡng thường tạo ranh giới mạnh hơn cho workload không tin cậy. Cần giới hạn số child processes, output bytes, IO, egress, quyền filesystem và cleanup để không tạo DoS mới.

## 5. Phân biệt bốn loại thời gian

| Loại | Đo gì? | Vì sao quan trọng? |
| --- | --- | --- |
| **Wall-clock elapsed** | Từ khi bắt đầu tới khi trả kết quả. | Trải nghiệm người dùng; bao gồm thời gian chờ. |
| **CPU time** | Thời gian CPU thực tiêu thụ. | Nhận diện CPU-burning matches. |
| **Queue wait time** | Chờ lấy worker/permit trước khi match. | Chặn queue backlog và latency amplification. |
| **End-to-end deadline** | Toàn bộ request/job từ lúc nhận tới khi kết thúc. | Không cho regex chiếm hết deadline rồi bỏ qua DB/response budget. |

### 5.1. Tại sao chỉ đo wall-clock là chưa đủ?

Một regex bị suspend vì CPU scheduling có elapsed time lớn nhưng CPU nhỏ; một match ngắn lặp hàng nghìn lần có thể gây tổng CPU lớn dù mỗi lần dưới timeout. Cần **per-match limit + total regex work budget + concurrency/request quotas**.

### 5.2. Timeout gắn với đơn vị công việc

Hãy định nghĩa rõ một “match”:

- Một lần gọi `isMatch`/`search`/`fullmatch`.
- Một lần compile pattern.
- Một lần global scan/find-all với nhiều matches.
- Một batch gồm N input records.
- Một request có M patterns.
- Một background job/retry.

Nếu chỉ timeout từng match 50 ms nhưng cho gọi 2.000 lần, upper bound của tổng thời gian theo lý thuyết có thể tới **100 giây** chưa tính overhead. Ngân sách **số lần gọi** quan trọng tương đương.

### 5.3. Deadline không thay hiệu năng tốt

Một regex được thiết kế tuyến tính, anchored, dùng character classes rõ và có input cap thường tốt hơn việc **chấp nhận một pattern xấu rồi cho phép đốt CPU tới timeout trên mọi request**.

## 6. Threat model theo vị trí regex trong ứng dụng

| Regex sử dụng ở đâu? | Dữ liệu điều khiển | Khi timeout phải xử lý |
| --- | --- | --- |
| **Validation đầu vào** | User controls input. | Reject/return error, không mặc định allow. |
| **Authentication token format** | Token string. | Deny authentication attempt; không bypass. |
| **Authorization matcher** | Resource/path/actor fields. | Deny hoặc defer, không cho truy cập. |
| **WAF/security rule** | HTTP fields/payload. | Áp chính sách fail-closed/fail-safe phù hợp threat/availability. |
| **Search/filter tính năng** | Query và có thể pattern. | Fail query/tách worker, không trả kết quả sai như “no hits” nếu khác nghĩa. |
| **Log parsing** | Log lines. | Quarantine/bounded skip, không làm nghẽn pipeline chính. |
| **Email extraction** | Body untrusted. | Thông báo incomplete/timeout, không tự đánh data hợp lệ. |
| **Bulk import** | File records và regex rules. | Stop/quarantine batch, không ghi partial không kiểm soát. |
| **LLM-generated tool input** | Model output + retrieved data. | Validate pattern, enforce tool permissions, bound execution. |

### 6.1. Sự thật quan trọng: no-match khác timeout

`false` từ regex có thể nghĩa **input không phù hợp pattern**. Timeout nghĩa **không thể kết luận trong ngân sách**. Không gom chúng thành cùng kết quả khi quyết định authz, anti-fraud, WAF hoặc data deletion.

### 6.2. Khác biệt giữa fail-closed và gây DoS

Một WAF fail-closed trên mọi timeout có thể để attacker cố tạo timeout làm toàn bộ lưu lượng bị chặn. Cần **chỉnh regex/engine, rate limit, bounded isolation và detection**; chính sách failure được thiết kế theo hệ thống nhưng tuyệt đối không biến lỗi matcher thành “allow all” đối với authorization.

## 7. Thiết kế regex có thể dự đoán trước khi dùng timeout

### 7.1. Chọn pattern đơn giản nhất

Nếu kiểm một UUID, email-like identifier nội bộ, slug hoặc code ngắn, thường có thể dùng **typed parser/allowlist và length cap**. Đừng dùng một regex phổ quát để parse cú pháp phức tạp như HTML, JSON, SQL hoặc toàn bộ URI.

### 7.2. Anchoring và phạm vi hợp lý

~~~regex
^[A-Za-z0-9_-]{1,64}$
~~~

Regex minh họa cho một slug ASCII dài 1–64 ký tự. Nó có **phạm vi input rõ, không nested ambiguous repeat**; vẫn phải kiểm actual regex engine/Unicode và business requirements. Nếu dùng search thay full-match, `^`/`$` hoặc API `fullmatch` làm nghĩa khác; chọn đúng method.

### 7.3. Unambiguous alternatives

Tránh những nhánh mô tả cùng input theo nhiều cách nếu không cần. Có thể refactor thành **character classes, fixed structure hoặc deterministic parser**. Atomic groups/possessive quantifiers có thể giúp backtracking engines hỗ trợ chúng, nhưng **khác engine và có thể đổi semantics**; không dùng như phương án thay timeout/limit mà chưa test.

### 7.4. Chọn engine không backtracking khi phù hợp

Nếu sản phẩm không cần backreferences/lookaround hoặc tính năng backtracking đặc biệt, engine họ **RE2** hoặc chế độ non-backtracking có thể giảm rủi ro catastrophic backtracking. Cần so **supported syntax, Unicode behavior, captures, semantics và worst-case memory** trước migration.

### 7.5. Không cắt input rồi im lặng accept

~~~python
# KHÔNG NÊN: validator chỉ kiểm prefix hợp lệ và bỏ suffix.
if regex.fullmatch(text[:64]):
    accept(text)
~~~

Nếu input dài hơn policy, nên **reject có thông báo rõ**. Truncating input để “chống ReDoS” có thể làm business logic/authorization chấp nhận một chuỗi ban đầu không hợp lệ.

## 8. Các giới hạn cần có ngoài timeout

| Control | Mục tiêu | Failure nếu thiếu |
| --- | --- | --- |
| **Max input bytes/chars** | Bound lượng input phải duyệt. | Chuỗi dài làm tăng CPU/memory dù engine tuyến tính. |
| **Max pattern length** | Bound compilation/storage. | User tạo regex quá dài/phức tạp. |
| **Allowed regex features** | Hạn chế backreferences/lookaround nếu không cần. | Dynamic patterns quá khó kiểm. |
| **Max patterns/request** | Bound số match attempts. | Một request chạy hàng nghìn regex ngắn. |
| **Max matches/scan** | Bound global find-all và output. | Response/result amplification. |
| **Per-match time/step cap** | Dừng so khớp bất thường. | Một match giữ worker. |
| **Total request work budget** | Bound tổng regex work. | Nhiều match dưới threshold cộng dồn. |
| **Concurrent worker quota** | Giữ khả dụng cho tenants khác. | Resource exhaustion do requests đồng thời. |
| **Queue size & wait deadline** | Bound tác vụ đang chờ. | OOM/backlog vô hạn. |
| **Rate limit/actor quota** | Bound repetition. | Timeout chậm bị spam. |
| **Memory/CPU sandbox** | Phòng worker không đáng tin. | Process bị OOM/CPU starvation. |
| **Telemetry & response cap** | Không log/emit dữ liệu lớn. | Log/output amplification khi lỗi. |

### 8.1. Chọn giới hạn theo dữ liệu hợp lệ

Không tồn tại `maxRegexInput=1024` phù hợp mọi API. Tính từ **contract, percentiles của input hợp lệ, SLO, engine performance, concurrency và CPU budget**, sau đó test positive cases ở sát ngưỡng. Ví dụ dành cho một input slug 64 ký tự **không dùng** làm giới hạn cho một email body hàng MB.

### 8.2. Regex được gọi nhiều lần qua cùng input

Một log parser có thể chạy 30 patterns trên một dòng; một router thử nhiều rules theo thứ tự. Tổng CPU là **tổng chi phí**, không phải max chi phí từng regex. Giới hạn **number of rules, matches, outputs** theo batch/request.

## 9. Định nghĩa timeout budget và failure contract

### 9.1. Budget theo workflow

Ví dụ **minh họa**, không phải giá trị mặc định có tính phổ quát:

| Workflow | Input cap | Match budget | Max attempts | Failure contract |
| --- | --- | --- | --- | --- |
| Form validation nhỏ | 128 bytes | 20 ms | 1 | 422/400 với error code; không accept. |
| Search filter | 2 KiB | 50 ms | 3 | Request failed/timeout; không trả kết quả sai. |
| Log enrichment | 4 KiB/line | 10 ms | 5 rules | Quarantine/mark incomplete. |
| Bulk import | 1 KiB/field | 25 ms | Bounded per job | Stop/quarantine và rollback theo policy. |
| User-defined regex rule | Theo contract | Worker CPU/wall budget | Rate-limited | Kill isolated worker; rule disabled/reviewed. |

Con số chỉ giúp hình dung **cách chia ngân sách**. Ở JavaScript, nếu chạy regex ngay main event loop, một `Promise.race` 20 ms **không hề bảo đảm** dừng CPU như bảng yêu cầu; phải thay **engine hoặc execution architecture**.

### 9.2. Error categories nên tách bạch

~~~text
MATCH
NO_MATCH
INVALID_PATTERN
INPUT_TOO_LARGE
PATTERN_TOO_COMPLEX
REGEX_TIMEOUT
REGEX_RESOURCE_LIMIT
WORKER_TERMINATED
INFRA_ERROR
~~~

Đây là internal outcome model. API public có thể map một số trạng thái sang `400`, `422`, `429` hoặc `503` theo contract; **không trả stack, raw pattern hoặc payload nhạy cảm**. Với validation/authorization, timeout không được ánh xạ thành `MATCH`.

### 9.3. Tính tổng budget

Giả sử request deadline là 500 ms: đọc body, authentication, parsing, DB và render đều cần ngân sách. Regex không được chiếm **gần hết 500 ms** rồi để các bước sau treo. Có thể dành **50 ms tổng cho regex operations** với max attempts và max concurrency; cần profiling và SLO để chọn.

### 9.4. Không áp cùng một ngưỡng toàn hệ

Regex chạy trên short slug và regex analytics trên file lớn có quy mô khác nhau. Nên có **policy profile theo endpoint/job**, owner và exception được review thay vì tắt timeout toàn cục cho một use case đặc biệt.

### 9.5. Retry không phải cách chữa timeout

Nếu một pattern/input gây timeout theo cấu trúc, retry ngay cùng payload thường lặp lại CPU cost. Dùng **quarantine, circuit breaker, backoff hữu hạn và remediation**, không tự thử lại vô hạn với ngưỡng lớn dần.

## 10. .NET: timeout tích hợp trong Regex engine

### 10.1. Cấu hình `matchTimeout` tường minh

`System.Text.RegularExpressions.Regex` trong .NET có overload nhận `TimeSpan matchTimeout`. Đây là cơ chế **engine-native** để báo lỗi khi việc match vượt giới hạn nội bộ, hữu ích với các pattern có thể backtrack.

~~~csharp
using System;
using System.Text.RegularExpressions;

public static class UsernameValidator
{
    private static readonly Regex Pattern = new Regex(
        @"^[a-zA-Z0-9_-]{1,64}$",
        RegexOptions.CultureInvariant,
        TimeSpan.FromMilliseconds(50)
    );

    public static bool IsValid(string? input)
    {
        if (input is null || input.Length > 64)
        {
            return false;
        }

        try
        {
            return Pattern.IsMatch(input);
        }
        catch (RegexMatchTimeoutException)
        {
            // Không biến timeout thành validation success.
            RecordTimeoutMetric("username_validation");
            return false;
        }
    }

    private static void RecordTimeoutMetric(string operation)
    {
        // Metric phải chỉ gồm label từ allowlist, không raw input.
    }
}
~~~

**Lưu ý:** Ví dụ kết hợp **regex đơn giản, input cap và timeout**; nó không chứng minh pattern này cần timeout trong điều kiện bình thường. `RegexMatchTimeoutException` biểu thị **không kết luận được trong ngân sách**, không phải chắc chắn string không hợp pattern.

### 10.2. Timeout không phải SLA thời gian thực cứng

Match timeout được engine kiểm trong quá trình hoạt động theo cách triển khai; không hứa mọi lần sẽ ném exception **chính xác tại 50,000 ms**. Scheduling, GC, JIT, regex options và môi trường có thể làm wall-clock khác ngưỡng. Vì vậy cần **đo thực tế và có request deadline bên ngoài**.

### 10.3. Không bắt exception rồi trả true

~~~csharp
// KHÔNG NÊN:
try
{
    return regex.IsMatch(input);
}
catch (RegexMatchTimeoutException)
{
    return true; // fail open: validation bypass
}
~~~

Nếu regex kiểm path/tenant/resource permission, timeout phải dẫn tới **deny/quarantine/incomplete**, không cấp quyền. Nếu regex chỉ tăng chất lượng search, có thể trả **timeout/incomplete** cho tính năng thay vì báo no-match một cách đánh lừa.

### 10.4. Các overload và default timeout

Các API Regex có nhiều overload và cách cấu hình timeout; khi dùng method/instance khác, phải xác minh **đúng object/call path** nhận timeout. Tránh suy rằng một instance có timeout làm mọi method khác trong process được bảo vệ. `Regex.InfiniteMatchTimeout` không thích hợp làm chính sách an toàn cho user-influenced matches.

### 10.5. Test .NET timeout theo hai mức

- **Unit:** Valid/unmatched inputs nhỏ chạy nhanh, output đúng. Test exception handling bằng seam/adapter có thể giả lập `RegexMatchTimeoutException` hoặc wrapper returns `TIMEOUT` để kiểm fail-closed; không cần tạo match chạy vô hạn.
- **Integration trong isolated runner:** Test một pattern đã được đánh giá với synthetic bounded input và runtime/CI timeout bao ngoài; ghi latency, cap, số cores, runtime version, không hard-code kỳ vọng 50 ms luôn đúng tuyệt đối.

## 11. .NET NonBacktracking: ưu tiên tránh vấn đề nếu syntax cho phép

### 11.1. Chế độ NonBacktracking

Các phiên bản .NET hỗ trợ **`RegexOptions.NonBacktracking`** (được bổ sung từ .NET 7) cho một tập cú pháp thích hợp. Nó tránh kiểu backtracking bùng nổ, có thể đạt hành vi tăng tuyến tính theo input cho regex thuộc tập hỗ trợ.

~~~csharp
using System;
using System.Text.RegularExpressions;

var pattern = new Regex(
    @"^[A-Za-z0-9_-]{1,64}$",
    RegexOptions.NonBacktracking | RegexOptions.CultureInvariant,
    TimeSpan.FromMilliseconds(50)
);

bool valid = pattern.IsMatch("sample_user");
~~~

### 11.2. Những tính năng có thể không tương thích

`NonBacktracking` không hỗ trợ mọi tính năng của backtracking engine; **backreferences, lookarounds và một số constructions/semantics phức tạp** có thể không hoạt động. Cần **compile tests, positive/negative semantic corpus và documented feature comparison** trên đúng .NET version.

### 11.3. Đổi engine có thể thay capture behavior

Dù cả hai engines nhận cùng chuỗi, cách báo một số captures hoặc các corner cases có thể khác. Đừng đổi execution mode cho security-critical validation mà không regression test **full match, groups, Unicode, case folding và invalid inputs**.

### 11.4. NonBacktracking vẫn cần budget

Tính tuyến tính của matching **không** cho phép input/pattern vô hạn, compile hàng nghìn pattern hoặc gọi hàng triệu lần. Giữ **max input bytes, pattern count, per-request work cap và rate limits**.

## 12. Java `java.util.regex`: không nhầm Future timeout với dừng engine

### 12.1. Standard matcher

~~~java
import java.util.regex.Pattern;

public final class IdentifierValidation {
    private static final Pattern SAFE = Pattern.compile(
        "^[A-Za-z0-9_-]{1,64}$"
    );

    public static boolean isValid(String input) {
        return input != null
            && input.length() <= 64
            && SAFE.matcher(input).matches();
    }
}
~~~

`java.util.regex.Pattern`/`Matcher` của Java standard library không cung cấp một **per-match wall-clock timeout option** tương đương .NET Regex timeout.

### 12.2. Sai lầm phổ biến với `ExecutorService`

~~~java
// PSEUDOCODE: thời hạn caller đợi, KHÔNG phải hard stop.
Future<Boolean> f = pool.submit(
    () -> riskyPattern.matcher(userInput).matches()
);
try {
    return f.get(50, TimeUnit.MILLISECONDS);
} catch (TimeoutException ex) {
    f.cancel(true); // KHÔNG bảo đảm regex dừng
    return false;
}
~~~

`cancel(true)` gửi interrupt nếu thread đang chạy, nhưng synchronous regex code không nhất thiết kiểm interruption thường xuyên hoặc dừng theo yêu cầu. Một thread pool có thể tích luỹ **stuck tasks**, cạn workers dù caller đã trả false.

### 12.3. Không dùng `Thread.stop` để “chắc chắn dừng”

Cưỡng bức dừng thread ở ngữ cảnh shared state có thể để object/locks/resources trong trạng thái không nhất quán và không phải phương án an toàn. Thay bằng **regex đơn giản/linear engine** hoặc **tác vụ trong process riêng** nếu phải nhận pattern không tin cậy.

### 12.4. Cô lập bằng process

~~~java
// MẪU QUẢN LÝ TIẾN TRÌNH, KHÔNG phải full worker protocol.
Process worker = new ProcessBuilder(
    "/opt/app/bin/regex-sandbox-worker"
).start();

boolean exited = worker.waitFor(
    100, java.util.concurrent.TimeUnit.MILLISECONDS
);
if (!exited) {
    worker.destroyForcibly();
    worker.waitFor(); // cleanup/reap; cần deadline độc lập khi triển khai thật
    throw new IllegalStateException("REGEX_TIMEOUT");
}
~~~

**Chú ý về snippet:** Dữ liệu pattern/input cần được truyền qua **bounded stdin/IPC protocol**, không nối vào shell command. Một worker thật cần timeout cho startup/IO/cleanup, drain bounded stdout/stderr (tránh deadlock), sandbox permissions, CPU/memory quota và **exit status/result validation**. Đoạn code trên chỉ minh họa **cơ chế kill process**; không nên copy nguyên thành một dịch vụ production.

### 12.5. Alternative engine kiểu RE2/J

Khi sản phẩm không cần các features phụ thuộc backtracking, có thể cân nhắc thư viện kiểu **RE2/J** (tùy dependencies và phiên bản được hỗ trợ) để hạn chế catastrophic backtracking. Cần kiểm **feature compatibility, Unicode, capture semantics và input constraints**. Không chuyển trực tiếp pattern Java có backreference sang RE2/J rồi giả định cú pháp tương đương.

## 13. Python `re`: không có per-match timeout tích hợp theo API phổ biến

### 13.1. Standard library

~~~python
import re

VALID_SLUG = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

def valid_slug(text: str) -> bool:
    if type(text) is not str or len(text) > 64:
        return False
    return VALID_SLUG.fullmatch(text) is not None
~~~

Trong Python standard `re` API thông dụng không có đối số `timeout` cho `re.search`/`Pattern.fullmatch`. Dùng `signal.alarm` hoặc `asyncio.wait_for` không tự là giải pháp phổ quát, nhất là khi code regex giữ GIL hoặc không thể bị preempt ở vị trí cần thiết.

### 13.2. Sai lầm với async deadline

~~~python
# KHÔNG NÊN coi như cancellation of synchronous regex:
async def perform_match(pattern, text):
    return re.fullmatch(pattern, text) is not None
~~~

Chỉ vì function có `async def` không khiến `re.fullmatch` chạy ngoài event loop. Nó vẫn synchronous; một match quá chậm có thể **chặn event loop** và khiến timer/cancellation không được xử lý kịp.

### 13.3. Input/pattern caps là hàng rào đầu tiên

Ngay cả khi mẫu regex do code sở hữu, kiểm input length **trước** `re.fullmatch`. Với pattern do user cung cấp, cần **feature allowlist hoặc sandbox**; không dùng raw regex bất kỳ trên dữ liệu lớn chỉ dựa vào `len(text)`.

## 14. Python thư viện bên thứ ba có timeout: kiểm version và exception

### 14.1. Ví dụ với thư viện `regex`

Thư viện Python bên thứ ba tên **`regex`** (không phải standard `re`) hỗ trợ đối số `timeout` trong các API matching và dùng **đơn vị giây** theo tài liệu thư viện. Ví dụ ở những versions hỗ trợ:

~~~python
import regex

class RegexBudgetExceeded(Exception):
    pass

def bounded_match(pattern: str, text: str) -> bool:
    if len(pattern) > 128 or len(text) > 1024:
        raise ValueError("Input/pattern length exceeded")

    try:
        return regex.fullmatch(
            pattern,
            text,
            timeout=0.05  # 50ms, unit: seconds
        ) is not None
    except TimeoutError as exc:
        raise RegexBudgetExceeded("REGEX_TIMEOUT") from exc
~~~

### 14.2. Khác biệt cực quan trọng về đơn vị

`timeout=50` theo API đo **giây** sẽ không có nghĩa 50 mili giây. Đừng tái sử dụng cùng numeric literal giữa .NET `TimeSpan.FromMilliseconds(50)` và Python third-party `timeout=0.05` mà không ghi rõ đơn vị.

### 14.3. Đây không phải drop-in replacement hoàn toàn

`regex` có thêm syntax/behavior khác `re`. Cần test case folding/Unicode, group captures, lookaround/backreference behavior, version dependency, cancellation responsiveness và exception type đúng phiên bản. Dù có built-in timeout, nó **không thay input caps và memory/CPU quotas**.

### 14.4. Không biến timeout thành “regex matched”

Một validator trả `True` khi catch `TimeoutError` là **fail-open**. Nên dùng enum outcome/exception phân biệt timeout vs no-match; phía gọi có thể chọn reject/quarantine và metric.

### 14.5. Test trong môi trường giới hạn

Dùng synthetic patterns đã review và input ngắn, có **CI job timeout và CPU cap bao ngoài**. Đừng dựa duy nhất vào một bài test thời gian đo bằng wall-clock (dễ flaky do máy CI). Test deterministic handler/exception mapping bằng mocking khi có thể.

## 15. Python cần hard stop: worker process riêng

### 15.1. Vì sao process tách biệt giúp hơn thread?

Một Python thread chạy synchronous regex có thể vẫn chiếm CPU/GIL dù caller không chờ. Với process riêng, parent có thể **terminate/kill process** và thu hồi tài nguyên process sau một deadline, miễn là hệ điều hành và sandbox cho phép.

### 15.2. Ví dụ educational với multiprocessing

~~~python
import multiprocessing as mp
import re

def regex_worker(send_conn, pattern: str, value: str):
    try:
        result = re.fullmatch(pattern, value) is not None
        send_conn.send(("MATCH" if result else "NO_MATCH", None))
    except Exception:
        send_conn.send(("INVALID_PATTERN", None))
    finally:
        send_conn.close()

def bounded_regex_process(pattern: str, value: str) -> str:
    if len(pattern) > 128 or len(value) > 1024:
        return "INPUT_TOO_LARGE"

    # Spawn tạo process riêng và hoạt động cross-platform
    # khi code nằm trong importable module.
    context = mp.get_context("spawn")
    recv_conn, send_conn = context.Pipe(duplex=False)

    job = context.Process(
        target=regex_worker,
        args=(send_conn, pattern, value)
    )
    job.daemon = True
    job.start()
    send_conn.close()

    try:
        job.join(timeout=0.1)  # Wall-clock deadline ~100 ms.
        if job.is_alive():
            job.terminate()
            job.join(timeout=0.05)
            if job.is_alive():
                job.kill()
                job.join(timeout=0.05)
            return "REGEX_TIMEOUT"

        if recv_conn.poll(0.01):
            status, _ = recv_conn.recv()
            return status
        return "WORKER_FAILED"
    finally:
        recv_conn.close()
        if job.is_alive():
            job.terminate()
            job.join(timeout=0.05)
~~~

### 15.3. Các giới hạn cần nêu rõ

- Mã minh họa chạy từ **file module importable** với `if __name__ == "__main__":` khi gọi, không đặt trong môi trường notebook/REPL mà giả định `spawn` luôn hoạt động.
- Process spawn mỗi match có **startup cost lớn**, không phù hợp high-throughput route; thực tế dùng bounded worker pool với lifecycle/recycle, isolation và quotas.
- `multiprocessing.Pipe`/`send` có serialization cost; chỉ gửi **status tối giản** như ví dụ, không gửi raw data lớn.
- `job.terminate()`/`kill()` không nên coi là đồng bộ cứng theo mili giây; cần giám sát **zombie/leaked processes, child descendants, cancellation và OS limits**.
- Việc trả `"WORKER_FAILED"` cũng không được coi `NO_MATCH` hoặc `MATCH` trong authz.
- Không chạy worker với privileges/secrets mà regex từ nguồn ngoài không cần.

### 15.4. Process isolation không thay quy tắc sử dụng regex

Nếu workflow có thể dùng RE2-like engine hoặc parser phi-regex an toàn hơn, đó thường là lựa chọn tốt. Process sandbox là biện pháp **cho trường hợp thực sự cần syntax phức tạp hoặc user-defined patterns**, không phải giấy phép cho mọi pattern có thể gây DoS.

## 16. JavaScript và Node.js: `RegExp` không có timeout chuẩn cho sync match

### 16.1. Vấn đề event loop

~~~javascript
// KHÔNG NÊN giả định setTimeout sẽ ngắt regex đang chạy.
const result = riskyRegex.test(userInput);
setTimeout(() => console.log("deadline"), 50);
~~~

Khi `RegExp.test` đang chặn **main JavaScript event loop**, timer callback phải chờ cho tới khi call synchronous trả về. `Promise.race` cũng **không preempt** một phép match sync được gọi trong cùng thread.

### 16.2. Không được nhầm request timeout với CPU stop

Một reverse proxy trả 504 hoặc client disconnect không nhất thiết khiến Node event loop được giải phóng; request handler có thể tiếp tục block server. Đây là tình huống đặc biệt nguy hiểm với ứng dụng Node xử lý nhiều connections trên ít event-loop threads.

### 16.3. Chọn thiết kế

1. **Tránh regex backtracking mơ hồ**; dùng length cap + validator/parser.
2. Cân nhắc engine/library kiểu **RE2** nếu syntax/semantics cho phép.
3. Nếu phải chạy pattern không tin cậy, cân nhắc **dedicated worker thread** để main event loop còn xử lý timer/terminate.
4. Với rủi ro mạnh, dùng **child process/container** có CPU/memory quotas và network/filesystem least privilege.
5. Mọi cách cần **per-actor rate, max concurrent jobs và queue budget**.

## 17. Node.js Worker Threads: giới hạn chờ và kết thúc worker

### 17.1. Worker tách khỏi main event loop

Ví dụ minh họa gồm hai tệp logic, chỉ là tài liệu; không tạo file thêm trong repository. `regex-worker.mjs` là một module ứng dụng giả định nằm trong môi trường test/runtime.

~~~javascript
// regex-worker.mjs: chỉ xử lý input đã được host bound.
import { parentPort, workerData } from "node:worker_threads";

const { source, flags, candidate } = workerData;

try {
  const regex = new RegExp(source, flags);
  const matched = regex.test(candidate);
  parentPort.postMessage({
    status: matched ? "MATCH" : "NO_MATCH"
  });
} catch {
  parentPort.postMessage({ status: "INVALID_PATTERN" });
}
~~~

~~~javascript
// main.mjs: timeout ở parent event loop.
import { Worker } from "node:worker_threads";

export function matchInWorker(source, candidate, limitMs = 50) {
  if (
    typeof source !== "string" || source.length > 128 ||
    typeof candidate !== "string" || candidate.length > 1024
  ) {
    return Promise.resolve({ status: "INPUT_TOO_LARGE" });
  }

  return new Promise((resolve) => {
    let settled = false;
    const worker = new Worker(
      new URL("./regex-worker.mjs", import.meta.url),
      {
        workerData: {
          source,
          candidate,
          flags: ""
        }
      }
    );

    const finish = (status) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      resolve({ status });
    };

    const timer = setTimeout(() => {
      worker.terminate().catch(() => {});
      finish("REGEX_TIMEOUT");
    }, limitMs);

    worker.on("message", (message) => {
      worker.terminate().catch(() => {});
      finish(message?.status ?? "WORKER_FAILED");
    });
    worker.on("error", () => finish("WORKER_FAILED"));
    worker.on("exit", () => finish("WORKER_FAILED"));
  });
}
~~~

### 17.2. Vì sao timer ở parent vẫn có cơ hội chạy?

Regex chạy trong **worker thread riêng**, parent event loop vẫn có thể thực thi timeout callback và yêu cầu `worker.terminate()`. Điều này mạnh hơn `Promise.race` với regex sync trên main thread. Tuy nhiên **không coi đây là hard real-time deadline**, vì worker termination, scheduling và process-level resources vẫn có giới hạn.

### 17.3. Giới hạn của demo

- Ví dụ **không phải sandbox an toàn để chạy arbitrary JavaScript code**; nó chỉ truyền regex string/candidate vào worker code cố định.
- `limitMs` phải do host policy chọn với range rõ, không nhận một số âm/NaN/tùy ý từ client.
- Worker creation mỗi match khá tốn kém, có thể tạo DoS nếu concurrency không giới hạn. Production cần **bounded pool, queue và resource caps**.
- Vì worker threads chia sẻ cùng process, một tình huống process-level OOM hay bug native có thể ảnh hưởng cả dịch vụ. Với inputs hoàn toàn không tin cậy, **isolated process** tạo boundary mạnh hơn.
- `worker.terminate()` không nhất thiết giải phóng ngay mọi tài nguyên trước khi `finish` trả; muốn bảo đảm cleanup, cần **await termination, monitor leaks và timeout cho shutdown** ở orchestrator ngoài request.
- Nếu message từ worker không được kiểm enum/schema, một worker lỗi có thể trả status ngoài contract. Khi production, xác minh `status` nằm trong allowlist và mapping đúng.

### 17.4. Browser Web Worker

Trên trình duyệt, một Web Worker có thể chạy regex riêng và parent gọi `terminate()` khi timeout. Nó giúp tránh UI freeze, nhưng **không bảo vệ server** nếu cùng payload cũng được xử lý phía backend; user có thể tắt/đổi client code. Server phải tự enforce limits.

## 18. PCRE2: match/depth/heap limits khác wall-clock timeout

### 18.1. Các hạn mức của PCRE2

PCRE2 (Perl Compatible Regular Expressions 2) có cơ chế giới hạn resource phục vụ matching như `pcre2_set_match_limit`, `pcre2_set_depth_limit` và `pcre2_set_heap_limit` trên match context ở các phiên bản/API hỗ trợ. Chúng kiểm **work/depth/heap** theo semantics nội bộ, **không là một tùy chọn milliseconds trực tiếp giống .NET**.

### 18.2. Pseudocode C-style

~~~c
// PSEUDOCODE: cần đầy đủ compile/JIT/context/cleanup
// và kiểm version/return codes theo PCRE2 đang sử dụng.
pcre2_match_context *ctx = pcre2_match_context_create(NULL);
pcre2_set_match_limit(ctx, 100000);
pcre2_set_depth_limit(ctx, 1000);
pcre2_set_heap_limit(ctx, 1024);

// rc = pcre2_match(code, subject, length, start, options, md, ctx);
// if rc == PCRE2_ERROR_MATCHLIMIT or other resource errors:
//     treat result as REGEX_RESOURCE_LIMIT, not NO_MATCH.
~~~

### 18.3. Không tính `match_limit` thành 50 ms

Cùng một limit có thể tiêu thời gian khác nhau tùy CPU, JIT mode, pattern và input. JIT có hành vi resource management riêng, cần **đọc đúng API/version và benchmark**. Áp **external worker/request deadlines** để bound wall-clock ở tầng hệ thống.

### 18.4. Error codes là kết quả quan trọng

Một matcher trả mã resource-limit phải được ghi `RESOURCE_LIMIT`. Không coi nó giống `NO_MATCH` trong authz hoặc input validation. Không swallow error rồi thử lại một pattern cùng input với limit cao hơn nếu không có chính sách.

## 19. PHP/PREG: giới hạn backtracking không phải timeout thời gian

### 19.1. Ví dụ kiểm kết quả và lỗi

~~~php
<?php
// Chỉ minh họa: ini_set phụ thuộc chính sách runtime/deployment.
ini_set('pcre.backtrack_limit', '100000');
ini_set('pcre.recursion_limit', '1000');

function validate_slug(string $text): bool {
    if (strlen($text) > 64) {
        return false;
    }

    $result = preg_match('/\A[A-Za-z0-9_-]{1,64}\z/D', $text);

    if ($result === false) {
        // Không coi parser/resource failure là no-match hoặc match.
        error_log('REGEX_ENGINE_ERROR');
        return false;
    }

    return $result === 1;
}
~~~

### 19.2. Các điểm quan trọng

- `pcre.backtrack_limit` và `pcre.recursion_limit` là cấu hình chi phí liên quan PCRE, **không phải timeout mili giây**. Tác dụng thực phụ thuộc PHP/PCRE version và JIT mode.
- Các API `preg_*` có giá trị trả về khác nhau; kiểm **strict type** và `preg_last_error()`/`preg_last_error_msg()` để phân biệt lỗi engine.
- Không chỉ dùng `@preg_match` để ẩn warnings; chuẩn hóa errors và quyết định policy.
- `strlen` đo bytes trong PHP strings, hữu ích nếu contract định nghĩa byte limit; nếu cần Unicode code point count thì phải kiểm riêng.

### 19.3. Ví dụ phân loại lỗi

~~~php
<?php
$result = preg_match('/\A[A-Za-z0-9_-]{1,64}\z/D', $input);

if ($result === false) {
    $code = preg_last_error();
    // Các lỗi như backtrack/recursion/JIT stack limit
    // cần được phân loại theo runtime/version.
    http_response_code(422);
    exit;
}
if ($result !== 1) {
    http_response_code(422);
    exit;
}
~~~

Ví dụ không in raw `$input` vào log/error. Đối với regex phức tạp chạy trong PHP worker, muốn hard wall-clock stop cần **service/process isolation hoặc runtime watchdog** được kiểm chứ không chỉ `set_time_limit`.

## 20. Go và RE2-like engines: tránh catastrophic backtracking nhưng vẫn giới hạn

### 20.1. Go `regexp`

`regexp` của Go triển khai regular expressions theo hướng **RE2-compatible**, tránh kiểu backtracking bùng nổ ở các tính năng được hỗ trợ. Không có một `regexp.Regexp.MatchString` per-match timeout option thông dụng như .NET, nhưng engine lựa chọn chiến lược matching có bound tốt hơn cho regex thông thường.

~~~go
package validation

import "regexp"

var slugPattern = regexp.MustCompile(
    `^[A-Za-z0-9_-]{1,64}$`
)

func ValidSlug(text string) bool {
    if len(text) > 64 { // len(string) đo bytes trong Go.
        return false
    }
    return slugPattern.MatchString(text)
}
~~~

### 20.2. Những gì Go regex không hỗ trợ

RE2-compatible syntax không hỗ trợ những tính năng backtracking khó bảo đảm như **backreferences và look-around assertions** theo cách PCRE/Java/.NET có thể hỗ trợ. Nếu migrate từ pattern PCRE, cần **compile validation và semantic regression tests**.

### 20.3. Không lấy `context.WithTimeout` làm preemption sync

~~~go
// PSEUDOCODE: context cancellation không tự ngắt
// một lời gọi MatchString đang chạy đồng bộ.
ctx, cancel := context.WithTimeout(
    parentCtx, 50*time.Millisecond,
)
defer cancel()
matched := compiled.MatchString(input)
_ = matched
~~~

`ctx` ở đây **không được truyền vào `MatchString`**. Context deadline hữu ích cho lifecycle của request, nhưng không tự hủy công việc regex synchronous. Dù engine tránh catastrophic backtracking, phải giữ **input/pattern length và total work quotas**.

### 20.4. Rust regex và các lựa chọn khác

Các thư viện regex an toàn theo triết lý finite automata (ví dụ họ `regex` trong Rust ở cấu hình mặc định tương ứng) thường không hỗ trợ các features như backreferences, đổi lại cho khả năng kiểm soát worst-case tốt hơn. Khi thay engine, cần xác minh **cú pháp, Unicode, anchored matching, captures và performance** trên phiên bản cụ thể.

### 20.5. Tính tuyến tính vẫn phụ thuộc pattern size

“Linear-time matching” thường cần hiểu theo input length **với pattern/engine đã cho**, không phải mọi trường hợp biên dịch pattern lớn đều O(1). Một service cho phép user upload hàng nghìn regex vẫn cần **compile cache bounded, max pattern bytes và per-actor quota**.

## 21. Chọn engine hoặc cơ chế cô lập theo trust level

### 21.1. Decision matrix

| Tình huống | Ưu tiên thiết kế | Tại sao |
| --- | --- | --- |
| Pattern cố định, input ngắn, cú pháp đơn giản | Typed validation hoặc regex tuyến tính + input cap. | Ít overhead và dễ review. |
| Pattern cố định nhưng nhiều backtracking features | Refactor pattern; timeout native nếu có; tests. | Giảm worst-case trước khi dựa vào timeout. |
| Java/Node/Python standard sync regex trong service API | Tránh pattern phức tạp; RE2-like engine nếu phù hợp. | Caller deadline không luôn dừng CPU. |
| User-defined patterns cần subset đơn giản | Restrict syntax/compile với RE2-like engine + quotas. | Loại nhiều nguồn catastrophic backtracking. |
| User-defined PCRE/backrefs bắt buộc | Separate worker process + CPU/memory/time quotas. | Không trao toàn quyền CPU của web workers. |
| Bulk file scanning | Bounded streaming/chunking + max matches + worker quotas. | Mỗi file có thể rất lớn và có nhiều patterns. |
| Authorization/WAF matcher | Semantic validation, deterministic path nếu có thể. | Timeout không được tự tạo allow. |

### 21.2. Không có “công tắc timeout” chung

Không nên thiết kế config `regexTimeoutMs=50` rồi kỳ vọng mọi ngôn ngữ đều được enforce. Tạo **adapter theo engine** khai báo rõ:

~~~text
RegexEnginePolicy
  engine_name
  version
  supports_native_timeout
  supports_match_step_limit
  supports_hard_termination
  supported_syntax
  input_length_unit
  max_input
  max_pattern_length
  total_attempt_budget
  failure_mapping
~~~

### 21.3. Kiểm actual execution path

Một ứng dụng có thể dùng RE2 trong validator chính nhưng sử dụng JavaScript `RegExp` trong một thư viện khác, hoặc dùng PCRE ở web server/WAF. Cần inventory **mọi callsite**, không tuyên bố “toàn hệ thống đã migrate” chỉ vì một helper được sửa.

## 22. User-supplied regex: pattern là đầu vào có khả năng điều khiển thuật toán

### 22.1. Không chỉ giới hạn input value

Với tính năng “tạo search rule bằng regex”, user điều khiển cả `pattern`. Một pattern dài 20 ký tự vẫn có thể có worst-case khó chịu trên một số backtracking engines, trong khi pattern 200 ký tự có thể hoàn toàn đơn giản. **Pattern length cap cần thiết nhưng không đủ**.

### 22.2. Chính sách an toàn hơn cho regex động

- Chỉ cho phép một **subset syntax** với engine có worst-case dễ dự đoán.
- Giới hạn độ dài pattern theo **bytes/code units** được định nghĩa rõ.
- Giới hạn số patterns/user/tenant và số lần biên dịch/cập nhật.
- Giới hạn input bytes/records và số matches.
- Sử dụng **bounded compile/match workers**; không compile/match trên event loop xử lý request.
- Có rule version, owner, status `active/quarantined/disabled`, frequency metrics và cơ chế vô hiệu hoá khi vượt ngân sách.
- Không để user kiểm timeout, CPU quota hoặc số concurrent worker của họ.

### 22.3. “Regex linter” không phải oracle hoàn hảo

Static analyzers có thể cảnh báo nested quantifiers/overlapping alternatives, nhưng có **false negatives và false positives**, đặc biệt với engine-specific optimizations. Một pattern được lint PASS vẫn phải qua **engine selection + runtime resource quotas**.

### 22.4. Quyền truy cập data không liên quan độ phức tạp

User có thể được phép tìm logs tenant A nhưng không tenant B. Regex worker phải nhận **data đã được ACL filter**; không dùng lời dặn “không trả kết quả tenant khác” trong pattern metadata. Bound output và prevent backchannel qua logs/error messages.

### 22.5. Cẩn thận regex được sinh bởi LLM

Nếu một LLM tạo pattern cho user-defined alert, host cần **validate syntax, max length, approval khi cần, cho chạy sandbox**, và không lấy model output như mã được phép thực thi không giới hạn. Đây là trust boundary liên quan **prompt injection và tool misuse** trong module.

## 23. Input validation: chuẩn hóa, encoding và length budget

### 23.1. Byte length khác character length

Một string chứa emoji có thể có:

- UTF-8 byte length lớn hơn số Unicode code points.
- JavaScript `string.length` đo UTF-16 code units.
- Python `len(string)` đo số code points.
- Go `len(string)` đo bytes; `utf8.RuneCountInString` đo runes.

Policy cần nói rõ **đơn vị**. Nếu HTTP ingress giới hạn 4 KiB mà regex validator giới hạn 1.000 characters, có thể cần cả hai: byte cap trước decode và character cap trước match.

### 23.2. Khi nào canonicalization liên quan?

Nếu application dùng URL decode/Unicode normalization, cần xác định **representation nào được regex kiểm** và **representation nào được dùng sau đó**. Ví dụ validator kiểm raw string nhưng downstream decode sau có thể làm ký tự có ý nghĩa mới xuất hiện.

### 23.3. Không decode vòng lặp

Không tự decode URL/HTML entities nhiều lần “đến khi hết escape”; có thể sinh dữ liệu khác nghĩa và tiêu nhiều tài nguyên. Decode đúng tầng giao thức **một lần theo contract**, validate canonical representation và pass typed value downstream.

### 23.4. Regex timeout không thay parser

Nếu user input là JSON, XML, SQL fragment, URI hoặc email address thực, nhiều ngôn ngữ có parser/typed API phù hợp. Không cố dùng regex rất phức tạp để phân tích **ngôn ngữ lồng nhau/đệ quy** rồi chữa bằng timeout. Parser riêng còn có **depth/node/size limits**.

### 23.5. Không tự tăng cap khi gặp lỗi

Nếu input vượt cap, reject hoặc dùng job ingestion riêng có owner/quota, không tự chạy `regex` với length gấp đôi mà không kiểm tổng resource. Việc tự nới giới hạn dựa trên input từ client là một kiểu **resource budget bypass**.

## 24. Search và global matching: thời gian có thể nhân lên nhiều lần

### 24.1. `test` và `findAll` khác nhau

Một lần `isMatch` có thể cần ít work, còn global search phải duyệt nhiều điểm bắt đầu hoặc nhiều matches. Nếu pattern có thể match **empty string**, loop tự viết thiếu tăng vị trí có thể tạo vòng lặp vô hạn.

### 24.2. Vòng lặp không tiến triển

~~~python
# PSEUDOCODE: cần bảo đảm offset luôn tăng.
while offset < len(text):
    m = search_pattern(text, offset)
    if m is None:
        break

    handle_match(m)
    next_offset = m.end()

    if next_offset <= offset:
        # Empty match hoặc không tiến triển:
        next_offset = offset + 1

    offset = next_offset
~~~

Đây là mẫu lý luận; API thực tế có thể tự xử lý zero-length matches. Khi tự tạo loop, cần thêm **max iterations, output limit và per-request total budget**.

### 24.3. Tính chi phí theo tổng phép thử

Nếu ứng dụng thử 50 patterns trên mỗi log line, với 100.000 lines, tổng match calls có thể là 5 triệu dù mỗi match dưới 1 ms. Giới hạn **patterns per tenant, lines per batch, matches emitted, CPU quota và queue backlog**.

### 24.4. Regex as routing/filtering

Một router thử từng regex theo thứ tự có thể tạo chi phí phụ thuộc số rules. Đặt **maximum rules per request**, cache compiled patterns có kích thước giới hạn và phân chia tuyến xử lý cho tenants khác nhau. Đừng cho user tự ưu tiên pattern xấu trước tất cả rules.

## 25. Concurrency, queues và backpressure

### 25.1. Một timeout dễ thành nhiều timeout

Nếu mỗi request gây match tốn 50 ms CPU, một actor gửi 100 requests/s có thể tạo nhu cầu **5 CPU-seconds/s**. Đây là ví dụ số học về budget, không phải dự đoán cụ thể cho mọi engine; CPU thực phụ thuộc scheduling/overhead.

### 25.2. Dùng semaphore/worker pool

~~~text
maxConcurrentRegexJobs = 4
maxQueueLength = 32
maxQueueWait = 20ms
maxMatchWork = 50ms or equivalent steps
maxTotalRequestRegexWork = 100ms
perActorQuota = configured limit
~~~

Các giá trị chỉ minh họa. Nếu queue đầy, **reject/backpressure** thay vì tạo vô hạn threads/processes. Nếu job đã cancel, release permit và cleanup worker theo contract.

### 25.3. Multi-tenant fairness

Một tenant có nhiều rules/input không được chiếm toàn bộ worker pool. Dùng **per-tenant concurrency, weighted fair queues hoặc dedicated quotas**. Cần test starvation khi một tenant liên tục gửi inputs tới timeout.

### 25.4. Timeout có thể không giải phóng slot ngay

Nếu caller deadline trả lỗi nhưng engine vẫn chạy trong background thread, permit bị release sai thời điểm làm system nhận thêm work trong khi CPU cũ còn bận. **Chỉ release worker capacity theo trạng thái thực sự của task**, hoặc kill/quarantine worker trước khi đưa slot về pool.

### 25.5. Retry storm và dead-letter queue

Nếu một job chứa regex/input gây timeout và hệ queue auto retry cùng payload không giới hạn, service có thể tự DoS. Dùng **bounded retry, backoff, dead-letter/quarantine, idempotency và manual review** cho pattern hoặc record lỗi.

## 26. Cancellation semantics và lifecycle

### 26.1. Các trạng thái cần phân biệt

~~~text
CREATED -> QUEUED -> RUNNING -> SUCCEEDED
                    |         -> NO_MATCH
                    |         -> TIMED_OUT
                    |         -> CANCEL_REQUESTED
                    |         -> TERMINATED
                    |         -> FAILED
~~~

`CANCEL_REQUESTED` không đồng nghĩa `TERMINATED`. Việc đo thời điểm caller trả response chưa chứng minh execution thật đã dừng.

### 26.2. Cancellation propagation

HTTP client disconnect, API deadline, worker queue cancel và process supervisor cần đi qua một **lifecycle** có thể quan sát. Với engine không hỗ trợ interruption, **process isolation** có thể cung cấp ranh giới dừng mạnh hơn.

### 26.3. Cleanup và tài nguyên bên ngoài

Một worker regex đơn thuần lý tưởng không có side effects. Nếu nó còn mở file, DB connection hoặc network requests, terminate cưỡng bức có thể để lại state không nhất quán. Thiết kế tool **pure/stateless**, tách matched result khỏi side-effect service, chỉ cập nhật nghiệp vụ sau kết quả `MATCH` được xác minh.

### 26.4. Không retry sau khi action đã phát sinh

Một regex dùng để quyết định gửi email/ghi DB mà timeout sau khi đã thực hiện side effect là sai thứ tự. Nên **validate/match trước**, rồi authorize/action; nếu có transaction, đảm bảo rollback hoặc idempotency. Test phải kiểm **no side effects khi timeout**.

### 26.5. Deadline đối với cleanup

Process cleanup, job reaping và log flush cũng cần ngân sách riêng. Không gọi `waitFor()` vô hạn ở error path khiến worker request bị treo sau khi báo timeout. Supervisor có thể tiếp tục cleanup bất đồng bộ **theo cơ chế runtime thực**, nhưng service phải quản lý slot/quota và không hứa đã dừng nếu chưa xác nhận.

## 27. Regex timeout và security decisions: fail closed đúng nghĩa

### 27.1. Validation

~~~text
Input passes regex -> continue schema/business authorization.
Input fails regex -> reject.
Regex errors/timeouts -> reject or return dedicated error.
~~~

Không có nhánh “timeout => accept” cho security-critical validation.

### 27.2. Authorization matcher

Giả sử app dùng regex để khớp resource path với policy. Một timeout phải được coi là **không thể chứng minh user được phép**, nên deny hoặc trả lỗi tạm thời theo policy. Cần tránh pattern do user kiểm soát trong engine ra quyết định quyền; ưu tiên **typed resource scopes/prefix/path segment matching** thay vì regex tùy ý.

### 27.3. WAF/abuse screening

WAF có thể có rủi ro availability nếu mọi timeout tự tạo block rộng. Thiết kế defense in depth: **per-rule resource caps, pattern review, rate limiting, circuit breaker theo rule, emergency disable có audit, hệ bảo vệ tầng khác**. Chính sách fail-safe cho traffic cần được quyết định dựa trên threat model, không suy từ một câu chung.

### 27.4. Search và analytics

Nếu regex timeout khi tìm log, không nên trả `"matches":[]` và khẳng định không có kết quả. Dùng `"status":"incomplete"` hoặc `"REGEX_TIMEOUT"` rõ ràng; user có thể thu hẹp truy vấn hoặc chuyển sang job async.

### 27.5. Authentication

Không để regex timeout làm skip một điều kiện xác thực hoặc chuyển sang fallback rộng hơn. Tuy vậy, **regex không nên là cơ chế xác thực chính**; dùng library parsing và cryptographic validation đúng chuẩn.

## 28. Test oracle: một regex timeout thật sự có tác dụng khi nào?

### 28.1. Không chỉ nhìn HTTP status

| Oracle | Điều cần xác minh |
| --- | --- |
| **Correctness** | Valid input được nhận, invalid input bị từ chối. |
| **Timeout classification** | Timeout khác no-match, invalid pattern, infra error. |
| **CPU release** | Worker không tiếp tục đốt CPU lâu sau khi caller trả lỗi. |
| **Memory release** | Không leak buffers/processes/cache entries. |
| **Concurrency** | Worker slots thực sự được giải phóng khi terminated. |
| **No side effects** | Không ghi DB/send email khi match chưa kết luận. |
| **Input bounds** | Pattern/input quá cap bị reject trước match. |
| **Operation budget** | Nhiều matches nhỏ cộng lại không vượt request quota. |
| **Tenant fairness** | Tenant khác vẫn có worker capacity. |
| **Privacy** | Không log raw payload/secrets khi timeout. |

### 28.2. Đừng test bằng payload gây tải lớn trên máy chung

Dùng **synthetic bounded input**, time budget nhỏ, dedicated runner, OS resource quotas và hard CI timeout. Tối đa chỉ cần đủ để **trigger behavior trong sandbox**; không cần tạo payload dài hàng triệu ký tự hoặc chạy trên shared production workers.

### 28.3. Test hai lớp độc lập

1. **Unit determinism:** mock regex adapter để trả `MATCH`, `NO_MATCH`, `TIMEOUT`, `RESOURCE_LIMIT`; kiểm mapping, no side effects và metrics.
2. **Integration reality:** chạy engine/worker thật trong môi trường bounded; kiểm actual timeout/termination behavior và positive cases.

### 28.4. Time measurements dễ flaky

Wall-clock latency phụ thuộc CPU scheduling, GC, JIT, container quotas, noise của CI. Không assert “50 ms ±1 ms” như oracle cứng trừ khi runtime và công cụ đo cho phép. Assert **eventual termination within a bounded outer watchdog**, event classification và không kéo dài liên tục.

### 28.5. Dừng test nếu worker không tuân hạn mức

Harness phải có **outer timeout cao hơn budget nội bộ**, quota process/threads và cleanup. Nếu test engine timeout không hoạt động, parent phải có đường **kill cô lập** thay vì CI job treo.

## 29. Unit tests minh họa: tách timeout khỏi kết quả xác minh

### 29.1. Mô hình kết quả typed

~~~python
from enum import Enum

class MatchOutcome(Enum):
    MATCH = "MATCH"
    NO_MATCH = "NO_MATCH"
    TIMEOUT = "TIMEOUT"
    ERROR = "ERROR"

def security_validation(outcome: MatchOutcome) -> bool:
    # Only an actual match can pass the regex step.
    if outcome is MatchOutcome.MATCH:
        return True
    if outcome in (
        MatchOutcome.NO_MATCH,
        MatchOutcome.TIMEOUT,
        MatchOutcome.ERROR,
    ):
        return False
    raise ValueError("Unknown regex outcome")
~~~

Hàm này kiểm **bước regex**, không thay các bước authorization/typed validation khác.

### 29.2. Unit tests bằng outcome giả

~~~python
def test_timeout_does_not_allow_access():
    assert security_validation(MatchOutcome.TIMEOUT) is False

def test_engine_error_does_not_allow_access():
    assert security_validation(MatchOutcome.ERROR) is False

def test_nonmatch_is_rejected():
    assert security_validation(MatchOutcome.NO_MATCH) is False

def test_only_match_passes_regex_step():
    assert security_validation(MatchOutcome.MATCH) is True
~~~

Không cần tạo ReDoS thật trong unit tests này. Integration tests đảm bảo adapter map engine timeout sang đúng `MatchOutcome.TIMEOUT`.

### 29.3. Test không side effects

~~~python
class RecordingWriter:
    def __init__(self):
        self.writes = 0

    def save(self, record):
        self.writes += 1

def handle_request(regex_result, writer):
    if not security_validation(regex_result):
        return {"status": "rejected"}
    writer.save({"approved": True})
    return {"status": "accepted"}

def test_timeout_prevents_side_effect():
    writer = RecordingWriter()
    response = handle_request(MatchOutcome.TIMEOUT, writer)
    assert response["status"] == "rejected"
    assert writer.writes == 0
~~~

Đây là stub để kiểm thứ tự, không là transaction/authorization test toàn diện. Thực tế cần DB integration tests và audit nếu outcome quyết định ghi dữ liệu nhạy cảm.

### 29.4. Bắt exception đúng loại

Không bắt mọi exception, trả `True` hoặc `None` rồi để caller tự coi là allow. Những lỗi hệ thống **ngoài regex timeout** phải được phân loại `INFRA_ERROR`; logging redacted và error mapping cho client có contract rõ.

### 29.5. Test adapter với injected clock

Với một engine tự đếm bước hoặc custom matcher, có thể inject **clock/step counter** vào implementation rồi assert stop sau budget. Không nên giả định standard Java/Python regex hỗ trợ callback clock nếu API không có.

## 30. Kiểm thử pattern scaling một cách an toàn

### 30.1. Vì sao đo tăng theo input length?

Một regex có thể chạy nhanh trên 16 characters nhưng thời gian tăng rất mạnh khi tăng từ 16 lên 32; một pattern tuyến tính có thể tăng đều hơn. Đo **scaling trend** giúp xác định ứng viên cần review, nhưng **không tự chứng minh complexity bound**.

### 30.2. Quy trình có giới hạn

1. Chọn pattern được phép kiểm, không lấy từ production secrets.
2. Dùng isolated test worker và outer watchdog.
3. Đặt tổng CPU time, memory, max input bytes và max iterations.
4. Bắt đầu từ những chuỗi rất nhỏ, tăng theo bounded steps.
5. Dừng ngay khi vượt một fraction của resource budget; không cố tìm input “dài nhất”.
6. Ghi engine/version/JIT mode, CPU class, pattern ID và input length, không log raw input.
7. So sánh với safe baseline và kiểm semantics trên valid/invalid inputs.
8. Nếu có dấu hiệu superlinear growth, ưu tiên **refactor/RE2-like engine**, không chỉ tăng timeout.

### 30.3. Không suy extrapolation là định luật

Timing gấp đôi khi tăng 16→32 characters có thể vì overhead/JIT; một lần tăng 10x không luôn chứng minh exponential regex. Dùng code review, tooling và nhiều phép đo bounded, tránh false confidence.

### 30.4. Test compilation riêng

Với dynamic patterns, đo `compile` và `match` độc lập. Một service có thể an toàn khi match nhưng bị DoS do compile hàng nghìn patterns; cần **max length/complexity, number of compiled patterns, LRU cache bounded, rate limit**.

### 30.5. Positive cases và correctness

Nếu đổi engine hoặc pattern để sửa ReDoS, tests phải bao gồm chuỗi hợp lệ, Unicode, newline, multi-line mode, global matches, capture groups và các edge cases nghiệp vụ. Một pattern mới luôn trả false có thể không bị DoS nhưng gây **availability và correctness regression**.

## 31. Ma trận kiểm thử regex timeout và ReDoS

| Nhóm | Fixture/điều kiện | Oracle mong đợi |
| --- | --- | --- |
| Valid input | Slug/identifier đúng contract | MATCH, không timeout. |
| Invalid input | Ký tự ngoài allowlist | NO_MATCH, không crash. |
| Empty input | Theo schema | Xử lý đúng ngữ nghĩa. |
| Length boundary | N-1, N, N+1 | Reject quá cap trước match. |
| UTF-8 đa byte | Characters khác byte count | Đo đơn vị chính xác. |
| Unicode normalization | Canonical equivalence | Validation đúng representation. |
| Pattern nested repetition | Synthetic input nhỏ | Bounded behavior/đánh giá complexity. |
| Overlapping alternatives | Synthetic input nhỏ | Không treo test runner. |
| Unsupported lookaround | RE2-like engine | Compile reject có kiểm soát. |
| Backreference migration | Engine switch | Semantic differences được test. |
| Invalid pattern syntax | Unbalanced group | INVALID_PATTERN, không retry vô hạn. |
| Large pattern | Vượt compile cap | Reject trước compile. |
| Many patterns/request | Pattern list lớn | Reject/quota. |
| Many records | Batch import | Total work bounded. |
| Empty-string global match | Zero-length captures | Loop tiến triển, có max iterations. |
| Huge result count | Find-all match | Output/result cap. |
| Native timeout | .NET hoặc thư viện hỗ trợ | Catch timeout, không accept. |
| PCRE match limit | Đụng step/depth/heap limit | RESOURCE_LIMIT, không NO_MATCH. |
| Java Future cancel | Sync regex không chắc dừng | Không claim hard termination. |
| Python `re` + async timeout | Sync regex ở event loop | Không chặn event loop. |
| Node `Promise.race` cùng thread | Sync regex | Timer không được xem là preemption. |
| Dedicated Node worker | Controlled synthetic matcher | Timeout + termination observed. |
| Worker thread leak | Termination path | Không rò worker/capacity. |
| Python isolated process | Bounded match | Terminate/reap trong outer watchdog. |
| Python `regex` timeout | Version hỗ trợ | Đúng đơn vị giây và exception type. |
| PHP preg resource error | Backtrack/recursion limit | Kiểm `preg_last_error`. |
| Go RE2-like | Pattern supported | Semantics đúng, input bound. |
| Engine upgrade | Version đổi/JIT config | Regression corpus PASS. |
| Caller deadline only | Future/Promise/http timeout | Không nhầm caller response với CPU stop. |
| Worker crash/OOM | Isolated worker | ERROR, no permission bypass. |
| Request aborted | Client cancel | Không còn orphan job. |
| Queue full | Many concurrent requests | Backpressure và quota. |
| Tenant fairness | Tenant A gây timeout | Tenant B vẫn có capacity. |
| Retry storm | Timeout job bị retry | Max retries + quarantine. |
| Compile storm | Unique dynamic patterns | Compile rate/cache cap. |
| Pattern cache growth | Nhiều patterns khác nhau | Eviction và memory cap. |
| Security-validation timeout | Authz/validation | Deny/incomplete, không allow. |
| Search timeout | Query chưa kết thúc | Không báo “không có kết quả” như kết luận đầy đủ. |
| WAF rule timeout | Synthetic traffic | Phòng vệ và availability theo policy. |
| No side effects | Timeout trước DB write | DB spy count = 0. |
| Logs privacy | Input có PII giả | No raw payload trong logs. |
| Legitimate near-limit input | Sản phẩm có data dài | Không overreject ngoài contract. |

### 31.1. Cùng pattern có thể khác kết quả giữa engines

Ghi **engine name/version/options/JIT/culture/Unicode mode, timeout unit và representation length unit**. Một kết quả PASS trên RE2-like engine không thay test của PCRE hoặc Java.

### 31.2. Không yêu cầu stress test nguy hiểm ở PR

Dùng **mock adapter cho timeout/cancellation**, fixtures bounded cho parser/engine và **dedicated CI runner có outer watchdog/CPU quota** khi cần đo thực. Không tạo payload rất lớn trên shared runner hoặc live systems.

### 31.3. Positive tests bảo vệ tính đúng đắn

Khi đổi regex để cải thiện performance, kiểm positive/negative inputs, captures, Unicode, multiline/global behavior, không chỉ “không bị timeout”. Một validator luôn trả false có thể thoát ReDoS nhưng gây lỗi nghiệp vụ nghiêm trọng.

## 32. Observability: quan sát thời gian và trạng thái, không lưu payload

### 32.1. Event có cấu trúc

~~~json
{
  "event": "regex_match_budget_exceeded",
  "operation": "profile.validation",
  "patternId": "profile-slug-v2",
  "engine": "example-engine",
  "engineVersion": "example-version",
  "policyVersion": "regex-budget-v3",
  "outcome": "REGEX_TIMEOUT",
  "inputLength": 128,
  "lengthUnit": "bytes",
  "budgetMs": 50,
  "contentIncluded": false
}
~~~

Đây là **dữ liệu minh hoạ**; `budgetMs` chỉ phù hợp khi thật sự có time budget. PCRE step limit không được ghi là wall-clock timeout nếu không đo wall-clock riêng.

### 32.2. Metrics

- Regex match attempts/second, compile attempts và calls/request.
- Match latency p50/p95/p99 theo operation/pattern version.
- MATCH, NO_MATCH, TIMEOUT, RESOURCE_LIMIT, INVALID_PATTERN rates.
- CPU/heap/GC của workers, số child processes, terminate/kill/reap counts.
- Queue length, active permits, wait latency, rejected/quarantined jobs.
- Per-actor quota usage và tenant fairness, tránh high-cardinality labels.
- Pattern migration failure, false positive/legitimate rejection.
- API latency/error rate và worker saturation.

### 32.3. Không dùng raw regex làm metric label

User-defined patterns có thể chứa PII và tạo vô hạn cardinality. Dùng **server-generated stable pattern ID**, operation enum, policy version và bounded input-length ranges. Không đưa raw payload vào public errors.

### 32.4. Timeout rate tăng có nhiều nguyên nhân

Có thể do workload mới, CPU throttling, GC, version/JIT upgrade, pattern bug hoặc abuse. Correlate **deployment, CPU/memory, queue, actor quotas, input length histogram và patterns version** trước khi phân loại sự cố.

### 32.5. Zero timeout không có nghĩa zero risk

Metric có thể hỏng, regex callsites không được instrument hoặc các request bị timeout ở gateway trước khi regex metric kịp ghi. Kiểm coverage, collector health và synthetic instrumentation tests.

## 33. Alert, quarantine và xử lý vận hành

### 33.1. Alert theo nhiều tín hiệu

Một timeout đơn lẻ chưa nhất thiết là abuse; hàng trăm timeout kèm CPU saturation/worker backlog là tín hiệu mạnh hơn. Alert kết hợp **timeout rate, active jobs, CPU, queue depth và ảnh hưởng legitimate requests**.

### 33.2. Quy tắc ứng phó mẫu

| Hiện tượng | Hành động |
| --- | --- |
| Rule mới timeout liên tục | Quarantine rule, owner triage, rollback. |
| P99 tăng sau nâng engine | Compare version/JIT/options, profiling bounded. |
| Client gửi nhiều input gây timeout | Rate limit và per-actor quota. |
| Caller trả timeout nhưng CPU còn tăng | Kiểm cancellation/worker cleanup. |
| Queue không giảm | Shed load, bounded pool, dead-letter. |
| False positives ở input hợp lệ | Cập nhật contract/pattern có review, không silent truncation. |
| Worker crash nhiều | Isolation resource/cancellation audit. |

### 33.3. Không “sửa nhanh” bằng timeout cực lớn

Tăng limit hàng chục lần có thể cho một request hợp lệ qua nhưng cũng tăng CPU có thể tiêu trên mỗi request xấu. Ưu tiên **đơn giản hóa pattern, engine phù hợp, input cap, concurrency quota và xử lý riêng các workload lớn**.

### 33.4. Có kill switch theo rule

Với pattern do user/tenant tạo, hỗ trợ `active/quarantined/disabled`, version, owner và audit. Không tắt toàn bộ tính năng security scanning chỉ vì một pattern gây chậm mà không có policy/approval.

## 34. Quy trình triage một nghi vấn ReDoS

### Bước 1 — Xác định callsite

Regex compile/match ở controller, worker, WAF, log parser hay tool? Ghi source input, pattern owner, engine/version/options và sink business.

### Bước 2 — Xác định quyền điều khiển

Attacker kiểm input, pattern, số attempts, độ dài log/file hay worker concurrency? Một code-owned pattern vẫn có thể bị tấn công nếu input user-controlled.

### Bước 3 — Kiểm limits trước regex

Bytes/characters, decoding, pattern size, max rules, concurrency/rate và total work. Có silent truncation làm validation bypass không?

### Bước 4 — Phân loại timeout

Native engine timeout, step limit, caller wait hay worker termination? Kiểm bằng chứng CPU thực sự dừng; không suy từ HTTP 504 hoặc `Promise.race`.

### Bước 5 — Kiểm failure behavior

Timeout có bị coi MATCH/NO_MATCH sai ngữ nghĩa? Có DB/notification side effects trước khi match hoàn tất? Có retry storm không?

### Bước 6 — Đo resources

CPU time, thread/process count, queue backlog, memory và p99. Kết hợp request rate để biết DoS amplification.

### Bước 7 — Reproduce trong sandbox

Synthetic bounded input, outer watchdog, OS quotas và disposable tenant; không chạy stress payload trên production/shared runners.

### Bước 8 — Sửa root cause

Refactor pattern, dùng linear engine/parser nếu được; thêm native timeout/isolation, input/attempt budgets, deterministic fail-closed và backpressure.

### Bước 9 — Regression

Giữ positive/negative corpus, tests timeout/worker cleanup, tenant fairness, no side effects và compatibility khi đổi library.

### Bước 10 — Kết luận theo evidence

Tách `POTENTIAL_REDOS` (red flag tĩnh), `SLOW_MATCH_OBSERVED`, `RESOURCE_EXHAUSTION_CONFIRMED` và `INCIDENT_CONFIRMED`. Không gọi exploit nếu chưa có impact/observation phù hợp.

## 35. Case study: email validator timeout rồi “cho qua”

### 35.1. Bối cảnh

Ứng dụng dùng regex email phức tạp, backtracking có thể tăng mạnh khi input sai. Developer xử lý timeout:

~~~csharp
// KHÔNG NÊN:
try
{
    return complexEmailRegex.IsMatch(input);
}
catch (RegexMatchTimeoutException)
{
    return true; // fail open
}
~~~

### 35.2. Hai lỗi độc lập

Pattern/engine làm CPU tốn tài nguyên; exception handler lại biến **unknown** thành **validation success**. Regex email syntax cũng không xác nhận mailbox ownership.

### 35.3. Sửa

Chọn typed parser/validation theo contract với input cap, không dùng “email regex toàn năng”; nếu cần engine timeout, catch thành reject hoặc validation-unavailable. Xác minh ownership bằng workflow độc lập, không dựa vào regex.

### 35.4. Test

Inject/mock timeout, assert **không accept** và không phát side effects. Positive test cho valid input phải PASS. Integration test riêng với engine thật trong sandbox để đo CPU.

## 36. Case study: Node.js `Promise.race` không dừng synchronous regex

### 36.1. Bối cảnh

~~~javascript
// KHÔNG NÊN: regex.test chạy sync trước khi timer có cơ hội chạy.
function fakeTimeout(regex, input) {
  return Promise.race([
    Promise.resolve(regex.test(input)),
    new Promise((resolve) => {
      setTimeout(() => resolve("TIMEOUT"), 50);
    })
  ]);
}
~~~

### 36.2. Vấn đề

`regex.test(input)` đang chạy trên **main event loop**. Nếu regex chậm, timer không chạy cho tới khi synchronous call kết thúc. Promise wrapper không tạo preemption.

### 36.3. Sửa

Refactor pattern và length cap; cân nhắc RE2-like engine, hoặc worker thread/child process với bounded concurrency, outer deadline và cleanup. Không đưa secrets vào regex worker.

### 36.4. Oracle

Parent event loop còn đáp ứng health checks; worker chạy ngoài thread chính và được terminate/reap sau timeout. Không chỉ assert Promise trả một string `"TIMEOUT"`.

### 36.5. Không tạo vô hạn workers

Dù một worker có thể bị terminate, tạo hàng trăm workers đồng thời vẫn gây DoS. Gate cần kiểm **pool size, queue cap, process/thread lifetime và tenant fairness**.

## 37. Case study: dynamic regex search trên log nhiều tenants

### 37.1. Bối cảnh

Tenant upload pattern để tìm trong logs. Một regex phức tạp chạy trên hàng nghìn lines, nhiều rules và file imports có data do bên ngoài kiểm soát.

### 37.2. Rủi ro kép

Một match chậm làm CPU cao, đồng thời **số lần match = rules × records × search attempts** làm total work tăng mạnh. Nếu worker chung, tenant khác có thể bị starve.

### 37.3. Sửa

Chỉ nhận allowed regex subset với RE2-like engine khi phù hợp, giới hạn pattern bytes/count/compile rate, per-line bytes, max results, per-tenant worker quota, request deadlines. Timeout → `QUERY_INCOMPLETE` hoặc quarantine rule, **không trả zero matches như kết luận đầy đủ**.

### 37.4. Test

Hai test tenants giả, A có nhiều synthetic rules trong quota test, B có normal query. Assert B vẫn có capacity, A bị bounded/quarantined và logs không leak across tenants.

## 38. Case study: screening timeout bị hiểu là “clean”

### 38.1. Bối cảnh

Ứng dụng sàng lọc một field nhạy cảm bằng regex; catch timeout và trả `False`. Layer ngoài diễn giải `False` là “không có điều kiện cần chặn”, rồi cho phép action.

~~~python
# PSEUDOCODE KHÔNG AN TOÀN:
try:
    flagged = regex_engine_match(policy, content)
except RegexTimeout:
    flagged = False
~~~

`RegexTimeout` ở đây chỉ là tên exception minh họa, **không phải exception chuẩn chung**.

### 38.2. Sửa mô hình kết quả

~~~text
MATCH           -> policy action
NO_MATCH        -> continue remaining checks
TIMEOUT         -> deny / quarantine / manual review
ENGINE_ERROR    -> configured safe failure
~~~

### 38.3. Test

Unit tests mock timeout, assert **no allow/no write**. Integration tests xác minh worker CPU release. Positive tests với input bình thường đảm bảo hệ không overblock do ngưỡng quá nhỏ.

### 38.4. Lưu ý về availability

Nếu mọi timeout làm fail-closed, attacker có thể dùng timeout để khiến request bị chặn; giải pháp bền vững là **sửa pattern, rate limit và isolate workers**, không fail-open.

## 39. Lộ trình đưa regex timeout vào sản phẩm

### Bước 1 — Inventory các regex callsites

Tìm **regex compilation/match/search/find-all/replace** trong controllers, middleware, validators, routers, logging agents, import jobs, WAF, feature flags, user-defined rules và LLM tool runtimes. Không chỉ grep `Regex` hoặc `re.`: dependencies có thể gọi regex gián tiếp.

### Bước 2 — Phân loại pattern và input source

Với mỗi callsite, ghi: **code-owned vs user-controlled pattern, input source, matching API, engine version, flags, input length, số lần gọi, tenant scope và quyết định nghiệp vụ**. Đánh dấu nếu matcher ảnh hưởng authz, validation, anti-abuse hoặc side effects.

### Bước 3 — Xác định hành vi đúng

Định nghĩa kết quả `MATCH/NO_MATCH/TIMEOUT/ENGINE_ERROR` và failure contract. Nếu regex dùng cho authorization, timeout **không** được chuyển thành allow. Nếu dùng search, timeout trả incomplete/error, không báo 0 hits như dữ liệu chắc chắn.

### Bước 4 — Đặt input/pattern caps trước regex

Giới hạn body/file bytes, decode đúng một lần, typed schema, max input length theo đơn vị xác định và max pattern length. Không cắt input rồi tiếp tục accept khi contract yêu cầu full match.

### Bước 5 — Refactor patterns trước khi dựa vào timeout

Review nested ambiguous quantifiers, overlapping alternatives, repeated optional groups và các tính năng không cần thiết. Ưu tiên fixed grammar/typed parser hoặc engine kiểu RE2 với semantics tương đương khi có thể.

### Bước 6 — Chọn cơ chế timeout thật

- .NET: native match timeout, cân nhắc NonBacktracking theo version/syntax.
- Java/Python standard/JS sync: không coi Future, async hoặc Promise là hard stop.
- Python third-party `regex`: kiểm timeout unit/exception/version.
- PCRE2/PHP: resource limits không tự là wall-clock deadline.
- User-defined PCRE/legacy matcher: isolated worker process có quotas và termination.

### Bước 7 — Giới hạn total work và concurrency

Max matches/request, max patterns, max batch records, global/per-tenant workers, queue length, wait deadline và retry count. Đừng dựa vào per-match timeout làm ngân sách tổng.

### Bước 8 — Thiết kế cancellation/cleanup

Khi request abort, worker timeout hoặc process lỗi, phải có đường **kill/reap, release capacity đúng lúc, không rò child process**, cùng metrics. Nếu không thể hủy synchronous call, cô lập nó khỏi critical request threads.

### Bước 9 — Test behavior và security oracles

Unit test outcome mapping, fail-closed, no side effects. Integration tests với engine thật trong bounded sandbox: confirm CPU stop, worker cleanup và positive/negative semantics. Test tenant fairness, queue saturation và timeouts trong tool jobs.

### Bước 10 — Canary và quan sát

Triển khai policy theo route/pattern, ghi version, p99, timeout rate, worker count, legitimate error changes và resource use. Có rollback và pattern kill switch với owner/audit.

### Bước 11 — Quản lý ngoại lệ

Một workflow legitimate phải xử lý input lớn nên dùng **batch/async profile riêng**, quotas và approval, không tăng global limit tùy tiện. Exception có scope, owner, expiration và kiểm thêm input/CPU quotas.

### Bước 12 — Chạy lại khi thay thư viện/engine

Engine version/JIT/Unicode behavior có thể đổi performance và semantics. Đưa **regex policy tests** vào CI security gate, bao gồm positive corpus, bounded complexity tests và cleanup assertions trên runtime thực.

### 39.1. Mẫu hồ sơ regex operation

~~~yaml
# PSEUDOCODE POLICY, not config for a specific regex engine.
id: user-search-v2
owner: search-team
engine: re2-compatible
patternSource: approved-user-rule
inputSource: authorized-tenant-logs
maxInputBytesPerRecord: 4096
maxPatternBytes: 256
maxPatternsPerRequest: 5
maxMatchesPerRequest: 100
maxConcurrentJobsPerTenant: 2
queueWaitBudgetMs: 20
execution:
  mode: bounded-worker-pool
  timeoutBehavior: incomplete-query
onEngineError: reject
metrics:
  includeRawPattern: false
  includeRawInput: false
~~~

Đây là **policy example**: các fields không phải API native của Go/RE2/.NET hoặc một CI vendor. Phải xác minh code thật enforce từng field và ghi policy version.

## 40. Những ngộ nhận thường gặp

**“HTTP timeout ngắt được regex đang chạy.”** Không chắc. Gateway có thể trả 504 nhưng backend matcher vẫn giữ CPU.

**“Promise.race làm JavaScript synchronous regex có timeout.”** Sai. Timer cùng event loop không chạy khi `RegExp.test` đang block.

**“Java `Future.get(timeout)` luôn giết matcher.”** Không. Nó có thể chỉ dừng đợi; cancel/interrupt không bảo đảm regex engine dừng.

**“Python `asyncio.wait_for` biến `re.search` thành asynchronous.”** Không. Synchronous regex trong event loop vẫn có thể chặn loop.

**“Đặt timeout ở caller là đủ.”** Không. Cần biết worker thật sự bị dừng hay còn tiêu CPU.

**“`RegexMatchTimeoutException` nghĩa là không match.”** Không. Nó nghĩa là matching chưa kết luận trong budget.

**“Timeout có thể coi input hợp lệ để bảo đảm availability.”** Không với validation/authz; fail-open có thể tạo bypass.

**“PCRE `match_limit` bằng 50 ms.”** Không. Match limit đo work steps theo engine, không phải thời gian tuyệt đối.

**“`pcre.backtrack_limit` giải quyết mọi ReDoS trong PHP.”** Không. Nó không là wall-clock timer, và còn các dạng resource exhaustion khác.

**“Go RE2 không bao giờ bị DoS.”** Không. Nó tránh catastrophic backtracking dạng phổ biến nhưng input lớn, nhiều rules, compile storm và concurrency vẫn có thể gây quá tải.

**“RE2 hỗ trợ mọi pattern PCRE.”** Không. Backreferences và lookarounds là ví dụ các features không hỗ trợ tương đương.

**“.NET NonBacktracking luôn tương đương backtracking mode.”** Không. Syntax/capture/semantics cần compatibility tests.

**“Nested quantifier nghĩa là lỗ hổng chắc chắn tồn tại.”** Không. Nó là red flag; engine optimizations và actual input/path quyết định tác động.

**“Regex ngắn thì luôn an toàn.”** Không. Pattern ngắn cũng có thể có nhiều cách backtrack hoặc được gọi quá thường xuyên.

**“Input ngắn thì không có ReDoS.”** Không tuyệt đối. Còn pattern compile, số attempts và concurrency; ngưỡng phù hợp phải được đo.

**“Chỉ cần hạn chế pattern length.”** Không. Cần engine, allowed syntax, input length và total work limits.

**“Chỉ cần hạn chế input length.”** Không. Pattern do user tạo, batch count hoặc compile cost vẫn có thể rất lớn.

**“Một timeout 50 ms nghĩa CPU dùng chính xác 50 ms.”** Không. Scheduling, GC, native timing, cleanup và clock choice làm số khác nhau.

**“Tăng timeout lên 5 giây sẽ chữa ReDoS.”** Không. Nó thường cho một request xấu thêm CPU, làm DoS nặng hơn.

**“Một regex chạy nhanh trên máy developer thì an toàn.”** Không. Data distribution, platform, load, engine version và input scaling khác.

**“Chỉ test invalid inputs.”** Không. Sau khi refactor/migrate engine, phải test legitimate matches và captures.

**“Truncate input là cách phòng vệ không ảnh hưởng business.”** Không. Có thể chấp nhận prefix nhưng bỏ suffix nguy hiểm hoặc làm sai validation.

**“Fullmatch giống search.”** Không. `search` có thể tìm substring; `fullmatch` yêu cầu toàn chuỗi. Thay API có thể đổi policy.

**“Pattern từ config nội bộ là trusted tuyệt đối.”** Không. Config có thể chứa value từ admin UI, partner hoặc dependency; cần owner, review và limits.

**“Regex từ LLM được dùng như code tin cậy.”** Không. Model output là proposal/data, cần syntax/feature validation và sandbox.

**“Nếu worker đã timeout thì có thể cấp lại slot ngay.”** Không nếu worker chưa thật sự dừng; sẽ overcommit CPU.

**“Giết process không có chi phí.”** Không. Spawn, IPC, cleanup, zombie/descendant processes và memory quotas đều cần quản lý.

**“Không cần rate limit vì mỗi match có timeout.”** Sai. Nhiều attempts dưới timeout vẫn có thể bão hoà CPU.

**“Một lần timeout là bằng chứng attacker đang cố tấn công.”** Không. Có thể legitimate input mới, CPU contention hoặc regression.

**“Zero timeout metrics chứng minh không có ReDoS.”** Không. Có thể telemetry không bao phủ callsite hoặc không chạy test thích hợp.

**“Cứ log raw string để debug.”** Không. Có thể làm lộ PII/secrets, log amplification và stored XSS trong viewer.

**“Catch tất cả exceptions rồi trả false luôn an toàn.”** Không nếu caller hiểu false là “clean” trong screening/authorization; phải giữ `TIMEOUT` riêng.

**“Timeout không ảnh hưởng tính đúng đắn.”** Không. Caller cần hiểu kết quả incomplete, test không false positive/negative ngoài contract.

**“Một pattern đã được lint là đủ.”** Không. Static regex analysis có false negatives; vẫn cần runtime budgets.

**“Một lần find-all có thể không có giới hạn vì regex tuyến tính.”** Không. Số matches và output bytes có thể quá lớn.

**“Chỉ kiểm regex trong HTTP controllers.”** Không. Webhook/queue/log/parser/tool libraries cũng có các matchers gián tiếp.

**“Thread cancel an toàn như kill process.”** Không. Thread chung state khó dừng cưỡng bức; process boundary thường mạnh hơn khi cần.

**“Regex timeout thay SQLi/XSS prevention.”** Không. Regex là data/algorithm resource control; SQL vẫn cần binding, HTML vẫn cần output encoding, tool actions vẫn cần authorization.

## 41. Checklist trước khi merge/triển khai

1. **Use case:** Regex dùng làm validation, search, routing, WAF, logging hay authz?
2. **Callsite:** Có inventory tất cả compile/search/match/replace/find-all paths?
3. **Pattern owner:** Pattern đến từ code, user, partner, file hay LLM?
4. **Input source:** Data nào do actor ít tin cậy kiểm soát?
5. **Reachability:** Untrusted input có thực sự đi vào matcher này?
6. **Engine:** Đã xác nhận engine, version và syntax flags?
7. **Regex mode:** Search vs fullmatch vs find-all semantics đúng?
8. **Anchoring:** Pattern không vô tình chỉ kiểm prefix?
9. **Complexity:** Nested repetition/overlapping alternatives đã review?
10. **Feature need:** Backreferences/lookarounds có thật sự cần?
11. **Simple parser:** Có thể thay regex bằng typed parser/allowlist?
12. **NonBacktracking:** Có dùng engine/mode tuyến tính khi phù hợp?
13. **Compatibility:** Engine migration có positive/negative/capture tests?
14. **Input size:** Max input bytes/chars được giới hạn trước match?
15. **Length unit:** Bytes/UTF-16/code points được định nghĩa?
16. **Encoding:** Unicode/canonicalization/decode stage chính xác?
17. **No truncation:** Không im lặng cắt input rồi accept?
18. **Pattern length:** User-defined pattern có cap trước compile?
19. **Pattern features:** Regex syntax subset/allowed features được kiểm?
20. **Pattern count:** Max patterns/request/tenant đã có?
21. **Compile rate:** Unique pattern compilation có quota?
22. **Compiled cache:** Cache size/eviction bounded?
23. **Match attempts:** Max calls/request/job định nghĩa?
24. **Find-all:** Max matches/output bytes để tránh amplification?
25. **Zero-length matches:** Custom loop luôn tiến triển?
26. **Native timeout:** Engine hỗ trợ timeout thật không?
27. **Timeout units:** Milliseconds/seconds/steps được ghi rõ?
28. **Timeout semantics:** Matcher bị dừng hay chỉ caller không đợi?
29. **Cancellation:** Đã kiểm engine có thực sự honor cancel/interrupt?
30. **Worker isolation:** Regex nguy hiểm không chạy trong critical event loop?
31. **Process sandbox:** Worker có memory/CPU/time/network/filesystem limits?
32. **Worker secrets:** Không đưa credentials không cần thiết vào regex process?
33. **Startup/IPC:** Bounded input/output/startup/cleanup?
34. **Child cleanup:** Terminate/kill/reap được bảo đảm theo policy?
35. **Orphan detection:** Có metrics về worker còn chạy sau caller timeout?
36. **Concurrency:** Max active regex workers toàn service?
37. **Tenant quotas:** Mỗi tenant có giới hạn để tránh starvation?
38. **Queue cap:** Pending jobs/queue wait bounded?
39. **Backpressure:** Queue đầy trả error/throttle thay vì spawn vô hạn?
40. **Retry:** Timeout jobs không auto retry vô hạn?
41. **Dead-letter:** Có quarantine/owner để xử lý bad pattern?
42. **Total budget:** Nhiều matches cộng dồn bị giới hạn?
43. **HTTP deadline:** Không nhầm HTTP 504 với CPU stopped?
44. **Timeout outcome:** `TIMEOUT` khác `NO_MATCH` và `MATCH`?
45. **Engine errors:** Resource limit/invalid pattern/infra được phân loại?
46. **Security decisions:** Timeout không fail-open authz/validation?
47. **Search correctness:** Timeout không báo “0 kết quả” như hoàn tất?
48. **WAF policy:** Timeout xử lý theo threat model và availability?
49. **Side effects:** Không DB writes/network actions khi result chưa hợp lệ?
50. **Exception mapping:** Errors public không lộ raw pattern/input/stack?
51. **Metrics:** Duration, timeout rate, CPU và worker state được ghi?
52. **Pattern ID:** Không dùng raw pattern làm metrics label?
53. **Privacy:** Không log PII/secrets/raw request body khi timeout?
54. **Alerting:** Có alert theo timeout rate + CPU/backlog?
55. **Kill switch:** Có cách disable một dynamic rule đang gây tải?
56. **Positive tests:** Input hợp lệ sát ngưỡng vẫn được nhận?
57. **Negative tests:** Malformed/long/ambiguous inputs được kiểm an toàn?
58. **Unit tests:** Mock timeout/error, assert fail-closed?
59. **Integration tests:** Actual engine/worker termination được xác minh?
60. **Outer watchdog:** CI performance tests có kill mechanism?
61. **No production fuzz:** Chỉ test authorized sandbox và synthetic data?
62. **CI gate:** Timeout/worker leak regressions chặn merge theo policy?
63. **Versioning:** Engine/policy/regex version có audit?
64. **Release:** Deploy new pattern có canary, rollback và owner?
65. **Exception expiry:** Nới limit có scope/owner/review date?
66. **Conformance:** Input max, regex behavior và public errors trong docs?
67. **Resource telemetry:** GC/memory/CPU measures không bị bỏ qua?
68. **Incident process:** Có playbook khi worker saturation tăng?
69. **Defense in depth:** Authz, schema, parameterization và encoding vẫn hoạt động?
70. **Review evidence:** Mỗi item PASS có test/config/metrics hỗ trợ?

### 41.1. PASS cần bằng chứng thực

“Đã có `Promise.race` timeout” **không đủ để tick matcher termination PASS**. Cần test actual process/thread lifecycle, CPU drop và release worker capacity. Tương tự, “dùng RE2” không cho phép bỏ qua input size/total work quota.

### 41.2. Mẫu code review comment

~~~text
Finding: REGEX_TIMEOUT_NOT_PREEMPTIVE
Context: synchronous RegExp.test runs on Node main event loop
Risk: Promise.race/setTimeout cannot preempt a blocking match
Impact: event-loop starvation and request timeout amplification

Action:
  bound input and pattern sizes;
  refactor to deterministic validation/RE2-like engine;
  otherwise isolate regex in bounded worker/process;
  enforce hard quotas and fail-closed outcome mapping.

Evidence requested:
  actual engine/callsite, small synthetic fixture,
  worker cleanup observation, no-side-effect test.

Status: NEEDS_FIX_AND_VERIFICATION
~~~

Đây là nhận xét thiết kế, không phải tuyên bố hệ thống cụ thể đã bị tấn công.

## 42. Câu hỏi tự đánh giá

**Câu 1.** Regex timeout khác ReDoS như thế nào?

**Trả lời:** ReDoS là lớp rủi ro cạn tài nguyên do regex/input/workload. Timeout là một control để giới hạn chi phí; bản thân timeout không chứng minh pattern an toàn.

**Câu 2.** Vì sao `(a+)+` có thể đáng nghi?

**Trả lời:** Trên một số backtracking engines, có nhiều cách chia dãy ký tự vào nested repetitions; trường hợp không match ở cuối có thể làm engine thử nhiều nhánh. Cần đánh giá engine/input thật.

**Câu 3.** Mọi nested quantifier đều vulnerable không?

**Trả lời:** Không. Độ mơ hồ, input, engine optimizations và matching semantics quyết định worst-case; static pattern chỉ là tín hiệu review.

**Câu 4.** .NET có cơ chế timeout gì?

**Trả lời:** `Regex` hỗ trợ `matchTimeout`/`RegexMatchTimeoutException`. Phải cấu hình đúng instance/API, catch timeout riêng và không biến timeout thành allow.

**Câu 5.** .NET NonBacktracking giải quyết gì?

**Trả lời:** Với syntax được hỗ trợ, nó tránh một số dạng catastrophic backtracking; cần verify compatibility với backrefs/lookarounds/captures và vẫn giới hạn input/work.

**Câu 6.** Java `Future.get(timeout)` có ngắt chắc chắn `Matcher.matches()` không?

**Trả lời:** Không. Caller có thể ngừng đợi nhưng thread vẫn chạy; cancel/interrupt không bảo đảm regex stop. Với patterns không tin cậy cần safe engine hoặc process isolation.

**Câu 7.** Python `re.search` có đối số timeout phổ quát không?

**Trả lời:** Standard `re` API không cung cấp per-match timeout theo cách này; có thư viện khác như `regex` cung cấp tính năng riêng, cần kiểm version và đơn vị.

**Câu 8.** Trong Python third-party `regex`, `timeout=0.05` có thể đại diện cho gì?

**Trả lời:** Với API hỗ trợ timeout tính bằng giây, đó là khoảng 50 ms. Không dùng literal 50 rồi tưởng là 50 ms.

**Câu 9.** Vì sao `asyncio.wait_for` không tự hủy regex sync?

**Trả lời:** Nếu regex chạy synchronous trong event loop và không cooperative, event loop không xử lý timer/cancel kịp. Phải tránh blocking call hoặc cô lập execution.

**Câu 10.** Node `Promise.race` có làm matcher synchronous chạy song song không?

**Trả lời:** Không. Sync `RegExp.test` vẫn block main event loop; cần worker/process hoặc engine/regex an toàn.

**Câu 11.** PCRE2 `match_limit` và match timeout khác nhau gì?

**Trả lời:** `match_limit` là budget về công việc nội bộ, không phải wall-clock time. Muốn bound elapsed time ở tầng hệ thống cần deadline/isolation được kiểm.

**Câu 12.** Go `regexp` tránh được những rủi ro nào?

**Trả lời:** Họ engine RE2 tránh catastrophic backtracking dạng phổ biến, nhưng không tránh large input, pattern compilation, nhiều rules/requests và output amplification.

**Câu 13.** Vì sao timeout cần trạng thái riêng với no-match?

**Trả lời:** No-match là kết luận của phép so khớp hoàn tất; timeout nghĩa là chưa kết luận trong budget. Gộp chúng có thể bypass screening/authz hoặc làm sai kết quả search.

**Câu 14.** Một request có 100 matches mỗi lần 10 ms có nguy cơ gì?

**Trả lời:** Tổng work khoảng 1 giây CPU nếu công việc chạy CPU-bound nối tiếp theo giả định, dù từng match dưới timeout. Cần total budget và max attempts.

**Câu 15.** Khi nào nên chọn process isolation?

**Trả lời:** Khi nhận pattern không tin cậy với syntax backtracking bắt buộc và engine không bảo đảm preemption; process giúp kill/quota mạnh hơn thread chung.

**Câu 16.** Process isolation đã đủ bảo vệ không?

**Trả lời:** Chưa. Cần startup/IPC/cleanup limits, concurrency/queue quotas, network/filesystem least privilege và no secrets.

**Câu 17.** Vì sao input truncation không luôn an toàn?

**Trả lời:** Regex có thể accept một prefix hợp lệ trong khi chuỗi gốc sai; cần reject over-limit nếu contract yêu cầu toàn bộ string.

**Câu 18.** Điều gì phải kiểm khi đổi từ PCRE sang RE2-like engine?

**Trả lời:** Syntax support (backrefs/lookarounds), Unicode/case, captures, full/search semantics, compile behavior và positive/negative corpus.

**Câu 19.** Metrics nào giúp biết timeout không giải phóng CPU?

**Trả lời:** CPU time, active threads/processes, terminate/reap events, worker capacity, queue backlog và request timeouts; không chỉ HTTP status.

**Câu 20.** Vì sao regex dynamic trên log có thể DoS dù engine tuyến tính?

**Trả lời:** Quá nhiều patterns × records × calls, compile storm và output/memory cost vẫn lớn. Cần total work quotas, input bounds và tenant fairness.

**Câu 21.** Một screening timeout có nên trả “clean” để không mất availability?

**Trả lời:** Không nếu “clean” có nghĩa vượt qua kiểm tra bảo mật. Cần outcome unknown và xử lý deny/quarantine/review theo policy, đồng thời sửa root cause.

**Câu 22.** Tại sao phải kiểm worker cleanup thay vì chỉ response timeout?

**Trả lời:** CPU có thể tiếp tục bị đốt trong background sau khi caller trả lỗi, khiến request flood dẫn tới resource exhaustion.

**Câu 23.** Fuzzing regex nên có giới hạn gì?

**Trả lời:** Authorized sandbox, synthetic small fixtures, max input/pattern lengths, outer watchdog, CPU/memory/concurrency quotas và stop condition.

**Câu 24.** Có thể đặt một regex timeout duy nhất cho mọi endpoint không?

**Trả lời:** Không nên mặc định; workloads khác nhau về input size, latency budget và semantics. Cần route/pattern profile, owner và exception có review.

**Câu 25.** Điều quan trọng nhất của bài là gì?

**Trả lời:** **Chọn pattern/engine có độ phức tạp phù hợp, giới hạn input và tổng workload, xác minh timeout thực sự dừng matcher, và không bao giờ biến timeout thành quyền/validation success.**

## 43. Bảng tra cứu nhanh theo runtime

| Runtime/engine | Cơ chế đáng chú ý | Không được nhầm với | Hướng phòng vệ chính |
| --- | --- | --- | --- |
| .NET Regex | Engine-native `matchTimeout` và exception. | Hard real-time deadline chính xác tuyệt đối. | Bounded input + timeout + optional NonBacktracking. |
| .NET NonBacktracking | Engine mode giới hạn backtracking. | Hỗ trợ mọi PCRE-like feature. | Compatibility tests + quotas. |
| Java `java.util.regex` | No standard per-match wall-clock timeout option. | `Future.get`/interrupt bảo đảm dừng. | Simplify/RE2-J/process isolation. |
| Python stdlib `re` | Synchronous matching phổ biến. | `asyncio.wait_for` tự preempt regex. | Input caps, safe patterns, isolated process. |
| Python third-party `regex` | Timeout parameter ở supported versions. | Unit milliseconds khi truyền 50. | Kiểm seconds/version/exception + quotas. |
| JavaScript `RegExp` | Sync match có thể block event loop. | `Promise.race` ngắt CPU sync. | RE2-like or Worker/child process. |
| Node Worker Threads | Off-main-thread execution + `terminate()`. | Hard isolated process security boundary. | Bounded worker pool + cleanup. |
| PCRE2 | Match/depth/heap limits. | Per-match milliseconds option. | Step quotas + process deadlines. |
| PHP `preg_*` | PCRE backtrack/recursion controls. | `set_time_limit` chắc chắn preempt mọi match. | Input limits, error classification, worker isolation. |
| Go `regexp` | RE2-style matcher. | Không bao giờ tốn CPU/compile/memory. | Cap inputs/patterns/attempts. |
| RE2-like | Tránh nhiều dạng exponential backtracking. | Hỗ trợ backrefs/lookarounds và unlimited work. | Feature tests, resource quotas, rate controls. |

### 43.1. Gắn thông tin với phiên bản thật

Bảng là định hướng kiến trúc, **không thay việc kiểm API/version/flags và benchmark trên deployment đang dùng**. Nếu thư viện đổi engine hoặc thêm timeout API, cập nhật policy và regression tests theo thực tế.

## 44. Kết luận

**Regex timeout (bổ sung 2)** không chỉ là thêm một tham số “50 ms”. Trong bối cảnh **Performance và DoS**, vấn đề quyết định là **đơn vị ngân sách đang đo gì, regex engine có thực sự ngừng so khớp khi hết budget không, và worker/resources có được thu hồi trước khi nhận thêm tác vụ hay không**. Một `Future` hoặc `Promise` ngừng đợi không đủ nếu phép match đồng bộ vẫn đốt CPU.

Một giải pháp bền vững theo module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** gồm: **đánh giá source–pattern–engine–sink → ưu tiên regex đơn giản/engine không backtracking khi phù hợp → giới hạn input, pattern, compilation, số lần match và concurrency → áp native timeout hoặc process isolation khi cần → phân biệt MATCH/NO_MATCH/TIMEOUT/ERROR → fail closed cho security decisions → kiểm no side effects và termination thật bằng synthetic tests → đo CPU/queue/timeout rate và duy trì policy theo phiên bản**.

Regex là một interpreter cho pattern; dữ liệu ít tin cậy có thể làm engine tiêu tài nguyên bất thường hoặc đổi nghĩa của quyết định nếu ứng dụng xử lý lỗi sai. **Giới hạn thời gian, kiểm soát chi phí và xử lý trạng thái không chắc chắn đúng cách** là phần không thể thiếu của phòng vệ nhiều lớp, nhưng không thay **typed validation, safe APIs, authorization, parameterization và output encoding theo ngữ cảnh**.
