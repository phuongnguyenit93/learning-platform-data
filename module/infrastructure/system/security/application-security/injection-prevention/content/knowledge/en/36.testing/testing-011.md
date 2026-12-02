# ReDoS test: kiểm thử Regular Expression Denial of Service có giới hạn và có thể tái lập

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **Regular Expression Denial of Service (ReDoS)** là gì và vì sao một biểu thức chính quy hợp lệ về cú pháp vẫn có thể làm ứng dụng bị nghẽn CPU hoặc tăng độ trễ.
2. Phân biệt **regex backtracking**, **độ phức tạp theo kích thước input**, **Regex Injection** (client chọn cú pháp pattern) và **ReDoS** (chi phí matching không được khống chế).
3. Nhận diện các mẫu rủi ro như **nested quantifiers, overlapping alternatives, ambiguous repetitions, repeated optional groups, backreferences và broad matching trên input dài**.
4. Xây dựng **test oracle**: xác nhận tính đúng đắn của match, độ lớn đầu vào, thời gian/công việc tiêu thụ, giới hạn cho phép và tác động tới hệ thống.
5. Thiết kế một **benchmark nhỏ, có giới hạn, chạy trong môi trường cô lập** để so sánh tăng trưởng khi tăng kích thước input, tránh tạo traffic gây gián đoạn.
6. Hiểu vì sao **timeout của HTTP request hoặc `Promise.race` trên cùng thread không đủ** để dừng một phép `RegExp.test` đang đồng bộ chiếm event loop.
7. Thực hiện **unit, property-based, integration, load-safety và regression tests** cho Node.js, Python, Java và các engine có đặc tính matching khác nhau.
8. Biết khi nào ưu tiên **linear-time engine**, parser/finite-state logic, prefix/length guard, whitelist grammar, bounded search, hoặc thay đổi business requirements.
9. Kiểm thử **hiệu năng và tính đúng đắn sau khi thay regex**: không làm lệch Unicode, anchors, case folding, lookaround, capture groups hoặc semantics của validator.
10. Thiết lập CI, quan sát vận hành, cảnh báo và runbook để phát hiện hồi quy mà không bao giờ thử chuỗi gây treo trên production.

## 1. ReDoS là gì?

**Regular Expression Denial of Service (ReDoS)** là tình huống người dùng có thể khiến chương trình dành **mức tài nguyên bất hợp lý** để chạy một regex, thường do cách regex engine tìm nhiều khả năng khớp và quay lui (*backtracking*) trên một số input.

Ví dụ ứng dụng kiểm tra một chuỗi bằng regex trước khi xử lý:

```javascript
function looksLikeIdentifier(value) {
  return /^(a+)+$/.test(value); // Pattern minh họa rủi ro.
}
```

Pattern này dễ gây nhầm: mỗi đoạn `a+` có thể nhận nhiều độ dài, nhóm ngoài cũng lặp, khiến engine backtracking thử lại nhiều cách phân chia khi gần khớp nhưng cuối cùng **thất bại**. Với các engine backtracking, độ lớn công việc có thể tăng cực nhanh theo chiều dài input.

**ReDoS test** không chỉ gửi một input lạ vào API. Nó là quy trình xác định:

- Regex nào có thể nhận dữ liệu không tin cậy?
- Regex engine dùng thuật toán gì, có tính năng/cấu hình nào?
- Input nào được phép theo business contract?
- Với input tăng dần, match cost tăng thế nào?
- Đường thực thi có giới hạn bộ nhớ, thời gian, concurrency và kích thước không?
- Nếu một request đắt xuất hiện, các requests khác có bị ảnh hưởng?
- Bản sửa có giữ đúng kết quả nghiệp vụ?

**Điểm cốt lõi:** một regex vẫn có thể xử lý chuỗi bình thường rất nhanh và vượt qua nhiều unit tests, nhưng một lớp input **near-miss** khiến nó tiêu thụ CPU bất thường.

## 2. ReDoS liên quan thế nào đến Injection Prevention?

Trong module Application Security — Injection Prevention, hai lỗ hổng gần nhau nhưng **không đồng nhất**:

**Regex injection:** ứng dụng cho dữ liệu bên ngoài ảnh hưởng **source pattern hoặc flags**. Ví dụ nối `req.query.pattern` vào regex; ký tự đặc biệt có thể làm đổi ngữ nghĩa matching.

**ReDoS:** dù pattern được developer viết cố định, dữ liệu bên ngoài vẫn có thể kích hoạt hành vi matching có chi phí quá cao.

```mermaid
flowchart TD
    A["Untrusted input hoặc saved data"] --> B{"Có ảnh hưởng regex source?"}
    B -- "Có" --> C["Regex injection / uncontrolled pattern grammar"]
    B -- "Không" --> D["Approved fixed pattern"]
    C --> E["Regex engine + matching"]
    D --> E
    E --> F{"Chi phí có trong ngân sách?"}
    F -- "Không" --> G["ReDoS / resource-exhaustion risk"]
    F -- "Có" --> H["Kết quả match và xử lý tiếp"]
```

Cần phân biệt **safety của cấu trúc pattern** và **safety của hành vi match trên input**. Escape user string để đưa vào regex literal giải quyết một phần regex injection, nhưng **không làm mọi pattern cố định thành linear-time**.

Một server có thể còn gặp ReDoS do regex trong **thư viện parsing, form validation, routing, Markdown renderer, template sanitizer, log processor hoặc file import**, ngay cả khi team chưa tự viết pattern trực tiếp.

## 3. Regex engine: không phải mọi engine đều giống nhau

Một số regex engines dùng **backtracking** để hỗ trợ các tính năng như backreferences, lookaround và các biến thể matching nâng cao. Với pattern mơ hồ, có thể có nhiều cách phân tách một input thành những lần lặp, làm tăng số thử nghiệm.

Những engine dựa trên **finite automata/RE2-style matching** thiết kế nhằm giới hạn độ phức tạp so với độ dài input với tập tính năng được hỗ trợ, thường từ chối một số construct như backreferences và các dạng lookaround.

| Môi trường/engine | Đặc điểm cần nhớ khi test |
| --- | --- |
| **JavaScript `RegExp`** | Behavior/performance phụ thuộc engine và runtime; không mặc định mọi pattern có matching tuyến tính |
| **Python `re`** | Backtracking có thể tạo ReDoS trên những pattern mơ hồ |
| **Java `Pattern`** | Có thể gặp backtracking nặng; timeout request thông thường không là bảo đảm dừng matching |
| **PCRE/PCRE2** | Có nhiều tính năng và tùy chọn giới hạn; cần kiểm tra đúng cấu hình/thư viện được triển khai |
| **Go `regexp`** | Dựa trên thiết kế RE2-style với bảo đảm tìm kiếm tuyến tính theo input cho tập pattern được hỗ trợ, nhưng tài nguyên vẫn phụ thuộc kích thước pattern/input và policy |
| **RE2 hoặc bindings tương thích** | Thiết kế để tránh catastrophic backtracking cho syntax được hỗ trợ; có tradeoff về features và Unicode semantics |

**Không kết luận từ tên “regex” rằng mọi engine có cùng lỗ hổng.** Cùng một pattern có thể được một engine chấp nhận, một engine từ chối, hoặc có behavior khác khi bật flags/version khác.

**Linear-time matching không đồng nghĩa miễn mọi DoS.** Một input cực lớn, nhiều pattern riêng biệt, unbounded outputs, compiling patterns liên tục, hoặc hàng triệu requests vẫn có thể gây cạn CPU/RAM.

## 4. Vì sao input “gần khớp” có thể nguy hiểm?

Đối với pattern như:

```regex
^(a+)+$
```

Chuỗi chỉ gồm `a` có thể được chấp nhận. Khi thêm một ký tự cuối **không được phép**, engine backtracking có thể phải thử lại nhiều phân chia giữa các repetitions trước khi quyết định không khớp.

```text
Match thành công:
  aaaaaa

Near-miss thất bại:
  aaaaaaX
```

Để thử nghiệm **có giới hạn**, chỉ dùng input ngắn trong môi trường phát triển/test cô lập. **Không liên tục tăng chiều dài đến khi tiến trình treo**; chính chiến lược tăng input không giới hạn có thể tạo DoS ở CI hoặc trên máy developer.

Lỗi phát sinh do **hình dạng ambiguity của pattern**; payload không cần chứa ký tự giống SQL injection, HTML markup hay shell command.

## 5. Exponential, polynomial và linear growth

Khi tăng độ dài input `n`, chi phí matching có thể tăng theo nhiều dạng:

- **Gần tuyến tính:** công việc xấp xỉ `O(n)` cho nhiều thuật toán/grammars phù hợp.
- **Đa thức:** `O(n²)`, `O(n³)` hoặc mức khác — có thể trở nên không chấp nhận được với input đủ lớn.
- **Hàm mũ:** `O(2^n)` hoặc dạng exponential, tăng rất nhanh ngay khi input còn khá ngắn.

Một số patterns có **superlinear behavior** nhưng không “catastrophic exponential” ở mọi trường hợp. Cả hai vẫn có thể là vấn đề **availability** nếu input hoặc request rate do attacker kiểm soát.

**Không chỉ đo một giá trị latency rồi gán Big-O.** Benchmark thực tế bị ảnh hưởng bởi JIT warmup, GC, caching, scheduler, input distribution, thermal throttling, các optimizations đặc biệt và database/network work bên ngoài.

Khi viết report, tách:

1. **Phân tích pattern/engine:** có cấu trúc mơ hồ gây backtracking hay không?
2. **Thực nghiệm giới hạn:** timing/work tăng ra sao ở kích thước cho phép?
3. **Rủi ro production:** có thể tới được kích thước đó, tần suất bao nhiêu, tài nguyên chia sẻ thế nào?
4. **Mitigation:** sửa pattern, giới hạn đầu vào, cô lập execution hoặc đổi engine.

## 6. Nested quantifier: mẫu cần review

Pattern minh họa:

```regex
^(a+)+$
```

Nó có hai tầng lặp trên **những ký tự có thể thuộc cùng một run**, khiến kết quả phân chia không duy nhất.

Thử theo hướng không phá hoại:

```text
A: "aaaa"
B: "aaaaX"
C: "aaaaaa"
D: "aaaaaaX"

So sánh:
  match result
  elapsed time dưới giới hạn
  regex engine/version
  CPU utilization trong test process
```

Một phép sửa theo đúng business requirement (chỉ cho `a`) có thể là:

```regex
^a+$
```

Không phải lúc nào xóa dấu ngoặc ngoài cũng đúng: trong biểu thức thực tế, grouping có thể có ý nghĩa khác. **Sau khi sửa pattern, phải test semantics** của tất cả accepted/rejected inputs, Unicode cases và anchors.

**Quy tắc review:** tìm repetitions chồng nhau trong những đoạn có thể **match cùng một ký tự theo nhiều cách**, đặc biệt khi có một điều kiện cuối làm match thất bại.

## 7. Overlapping alternation: một dạng ambiguity khác

Pattern như:

```regex
^(a|aa)+$
```

cho phép cùng một chuỗi `a` lặp dài được chia thành các nhánh `a` hoặc `aa` theo nhiều cách, khiến matching thất bại có thể dẫn đến nhiều nhánh được thử ở engine backtracking.

Dạng tương tự có thể xuất hiện ở regex nghiệp vụ:

```text
(group1|group2)+
where group1/group2 match overlapping prefixes
```

Nếu muốn nhận một tập input đơn giản, có thể thay bằng một matcher ít ambiguity hơn, hoặc dùng **state machine/parser nhỏ** nếu grammar thực sự phức tạp.

**Không phải mọi alternation đều nguy hiểm.** `(cat|dog)` có branches phân biệt rõ và có thể hoạt động hiệu quả. Điều quan trọng là **overlap, repetition, anchors, engine semantics và near-miss behavior**, không chỉ đếm ký tự `|`.

## 8. Optional groups và quantifiers trong regex thực tế

Một pattern có thể không chứa dạng `(a+)+` rõ ràng nhưng vẫn có rủi ro:

- Nhiều optional fragments lặp hoặc nối tiếp.
- Các đoạn `.*` cạnh nhau và gần như có thể nhận cùng dữ liệu.
- Repetition trên alternation có chung prefix.
- Backreferences tạo sự phụ thuộc vào nội dung đã match.
- Các anchors hoặc lookarounds khiến engine thử nhiều vị trí bắt đầu.
- Pattern dùng để parse cấu trúc lồng sâu mà regex không phù hợp.
- Repeated substring searches trên input dài với nhiều positions.

Một số patterns có thể được engine tối ưu tốt, một số thì không. **Static heuristic là tín hiệu để review**, không phải bằng chứng tuyệt đối một regex bị ReDoS.

**Không dùng việc “regex nhìn phức tạp” để kết luận lỗi**. Test với engine thật, sample dữ liệu đại diện và các near-miss inputs có giới hạn.

## 9. Những trường dữ liệu thường là điểm kích hoạt

ReDoS dễ xuất hiện tại:

- Username, email, URL hoặc slug validation.
- Header/query/path validation trong API gateway.
- User-Agent, Referer, log line, trace parsing.
- Markdown, HTML, BBCode hoặc rich text rendering.
- Template matching, route extraction và rewrite rules.
- Search/filter text và regex-powered admin reports.
- File imports, filenames, MIME/format validation.
- Tenant custom rules, spam filters và configurable regex.
- Webhooks, messages từ queue, scheduled ETL.
- Password policy validation; rủi ro khi có request volume cao.
- GraphQL/REST arguments được validate trong middleware.
- External data đã lưu lâu trong DB và xử lý lại ở background job.

Cần theo dõi **second-order ReDoS**: chuỗi được lưu từ ngày trước và chỉ gây match tốn CPU khi worker chạy report hôm sau. Vì thế coverage không thể chỉ dựa vào HTTP endpoint nhận chuỗi.

## 10. Các yếu tố làm tăng tác động

Mức nguy hiểm không chỉ phụ thuộc pattern:

| Yếu tố | Tác động |
| --- | --- |
| **Input length** | Độ dài càng lớn có thể gây chi phí cao |
| **Maximum request body/field size** | Nếu không giới hạn, attacker có thể tăng `n` |
| **Request rate/concurrency** | Nhiều matches cùng lúc có thể làm đầy worker pool |
| **Event-loop blocking** | JS synchronous regex có thể làm chậm mọi request trên cùng event loop |
| **Shared process/tenant isolation** | Một tenant có thể ảnh hưởng tenant khác |
| **Regex engine/version** | Algorithms/optimizations khác nhau |
| **Pattern features** | Backreferences/lookaround/ambiguous repetitions |
| **Match mode** | `test`/`match`/`replace`/global matching có workload khác nhau |
| **Repeated evaluation** | Một request có thể gọi regex nhiều lần trên nhiều fields |
| **Pattern compilation** | Dynamic regex có chi phí compile/cache/memory |
| **Result size** | Global replace/captures có thể tạo output lớn |
| **Timeout/cancellation design** | Deadline có thể không thực sự dừng synchronous matching |
| **Backpressure and quotas** | Quyết định khả năng cô lập và hồi phục |

Một biểu thức có vấn đề nghiêm trọng khi **input không tin cậy có thể làm một request chiếm lượng tài nguyên không tương xứng với quyền của caller**.

## 11. Phân loại mức độ rủi ro khi audit

Một cách phân nhóm để review:

| Nhóm | Mô tả | Ví dụ hướng xử lý |
| --- | --- | --- |
| **Rủi ro cao** | Untrusted input không giới hạn gặp regex backtracking mơ hồ trên request path công khai | Ưu tiên sửa pattern/engine, thêm hard input cap |
| **Rủi ro trung bình** | Regex có superlinear behavior nhưng field có giới hạn khá thấp | Phân tích budget, thêm regression test/caps |
| **Rủi ro thấp có điều kiện** | Pattern fixed đơn giản, input bounded, matching trong resource budget | Giữ test và monitoring |
| **Chưa đủ dữ liệu** | Regex phức tạp trong library, engine/version chưa rõ | Inventory dependency, isolated benchmark/patch review |
| **Điều kiện khác** | Input được dùng làm regex source từ admin/tenant | Bảo vệ regex injection và riêng biệt quản lý ReDoS |

Không dùng **một điểm CVSS tùy đoán** chỉ dựa trên pattern syntax. Cần quan sát reachability, permissions, quotas, business impact và cơ chế runtime.

## 12. Định nghĩa một ReDoS test oracle

Một bộ kiểm thử có chất lượng cần nhiều tiêu chí thay vì `assert(regex.test(value))`:

1. **Correctness oracle:** chuỗi hợp lệ được chấp nhận, chuỗi không hợp lệ bị từ chối.
2. **Syntax-control oracle:** user không điều khiển pattern/options ngoài allowlist.
3. **Input-budget oracle:** input vượt chiều dài/byte limit bị từ chối **trước** matching.
4. **Performance oracle:** dữ liệu ở biên được xử lý trong ngân sách latency/CPU trên môi trường được quy định.
5. **Termination oracle:** khi vượt ngưỡng, child/worker bị dừng thực sự, không còn process treo.
6. **Isolation oracle:** một job tốn CPU không làm hỏng SLO/tenant isolation ngoài mức cho phép.
7. **Observability oracle:** events an toàn không chứa raw sensitive input.
8. **Regression oracle:** thay pattern/engine không làm mất validation semantics cần thiết.

**Không test ReDoS trực tiếp bằng cách cố gây treo production.** Test workload phải có kích thước/độ dài xác định, chạy trong sandbox/test runner có deadline và có thể khống chế worker/process bị kẹt.

## 13. Test đầu vào trước regex: số ký tự, số byte và Unicode

Một hard cap phải được áp **trước phép regex có rủi ro**, bằng một thao tác có chi phí chấp nhận được.

Ví dụ:

```javascript
function requireBoundedText(value) {
  if (typeof value !== "string") {
    throw new TypeError("Expected string");
  }
  if (value.length > 128) {
    throw new RangeError("Too many UTF-16 code units");
  }
  if (Buffer.byteLength(value, "utf8") > 512) {
    throw new RangeError("Too many UTF-8 bytes");
  }
  return value;
}
```

**Đây chỉ là ví dụ cho Node.js** và phải có giới hạn phù hợp business schema, không copy con số 128/512 tùy ý.

Ba cách đo khác nhau:

- JavaScript `str.length` đo **UTF-16 code units**.
- `[...str].length` đếm code points theo string iterator, không phải grapheme clusters.
- `Buffer.byteLength(str, "utf8")` đo số byte UTF-8 sau encoding.
- Một chữ hiển thị có thể gồm nhiều code points (combining marks, emoji sequences), nên **số ký tự người dùng nhìn thấy** khác ba cách đo trên.

Nếu ứng dụng normalize Unicode (NFC/NFKC) hoặc decode phần dữ liệu nào, hãy định nghĩa **thứ tự**: parse → chuẩn hóa theo contract → kiểm kích thước ở representation sẽ được regex xử lý → match. Không để một bước decode/normalize **sau** validation làm input dài hơn dự kiến rồi mới chuyển tới regex.

**Length cap chỉ giảm nguy cơ, không chứng minh regex là linear-time.** Một pattern có tăng trưởng hàm mũ có thể vẫn quá đắt ngay trong giới hạn khá ngắn; cần đồng thời sửa pattern/engine nếu có ambiguity.

## 14. Tránh regex phức tạp nếu grammar có thể diễn tả đơn giản

Một validator cho mã hồ sơ gồm chữ ASCII, số, dấu gạch ngang và gạch dưới có thể dùng regex đơn giản:

```javascript
const USER_SLUG = /^[A-Za-z0-9_-]{1,64}$/;

function parseUserSlug(value) {
  if (typeof value !== "string" || value.length > 64) {
    throw new TypeError("Invalid slug");
  }
  if (!USER_SLUG.test(value)) {
    throw new TypeError("Invalid slug");
  }
  return value;
}
```

Điểm tốt:

- Pattern cố định, có anchors và **quantifier đơn** với upper bound rõ.
- Input được kiểm type/length trước matching.
- Không có nested ambiguous quantifiers.
- Không dùng arbitrary user regex source.
- Trường hợp biên có thể unit test độc lập.

Tuy vậy `USER_SLUG` dùng ASCII và chỉ là **grammar minh họa**; nếu business cho Unicode usernames, phải thiết kế allowlist/normalization khác. Không thay grammar của user data thành “ASCII only” chỉ để làm performance test vượt qua.

Một số input như email, URL, HTML, JSON hoặc biểu thức lồng nhau có grammar phức tạp. Khi đó **parser chuyên dụng + schema validation** thường dễ kiểm chứng hơn một “mega regex”.

## 15. Vì sao timeout thông thường không đủ trong Node.js?

`RegExp.test` trong JavaScript thường chạy **đồng bộ trên thread hiện tại**. Nếu nó làm event loop bận:

```javascript
// KHÔNG PHẢI cơ chế dừng regex đang chạy trên cùng event loop.
await Promise.race([
  Promise.resolve().then(() => riskyRegex.test(input)),
  new Promise((_, reject) =>
    setTimeout(() => reject(new Error("Timed out")), 100)
  ),
]);
```

Khi callback thực sự bắt đầu tính `riskyRegex.test(input)`, JavaScript main thread có thể bị chiếm, làm timer không chạy được cho tới sau khi match kết thúc.

Tương tự:

- HTTP reverse proxy timeout có thể trả lỗi tới client, **nhưng worker còn tiếp tục chạy**.
- AbortController không mặc nhiên interrupt một phép `RegExp.test` đồng bộ.
- Rate limiting giảm số requests, nhưng một request đơn vẫn có thể chiếm event loop.
- `setImmediate`/`setTimeout` chỉ hoãn lúc bắt đầu, không tạo khả năng preempt regex.

**Thiết kế runtime có isolation:** nếu không thể đảm bảo pattern luôn an toàn, chạy phép matching trong **worker thread hoặc subprocess** mà parent có thể **terminate** khi vượt deadline, kết hợp OS/resource budgets. Nhưng isolation có overhead và cũng không thay yêu cầu sửa regex.

## 16. Node.js: worker thread để cô lập một test có hạn mức

Một harness test có thể dùng **worker thread**. Đây là các ví dụ code minh họa **cho test project**: worker không nhận executable/source code tùy ý từ người dùng, chỉ dùng **pattern cố định do test sở hữu**.

```javascript
// regex-probe.worker.mjs — mã trong test fixture.
import { parentPort, workerData } from "node:worker_threads";
import { performance } from "node:perf_hooks";

const PATTERN = /^(a+)+$/; // Pattern có rủi ro để kiểm thử cục bộ.
const started = performance.now();
const matched = PATTERN.test(workerData.input);

parentPort.postMessage({
  matched,
  elapsedMs: performance.now() - started,
});
```

Parent:

```javascript
// regex-probe.mjs — test harness, không dùng trên endpoint public.
import { Worker } from "node:worker_threads";

function probeInWorker(input, timeoutMs = 500) {
  if (typeof input !== "string" || input.length > 24) {
    return Promise.reject(new TypeError("Probe input outside cap"));
  }

  const worker = new Worker(
    new URL("./regex-probe.worker.mjs", import.meta.url),
    { workerData: { input } }
  );

  return new Promise((resolve, reject) => {
    let settled = false;

    function finish(error, result) {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      void worker.terminate().catch(() => {});
      if (error) reject(error);
      else resolve(result);
    }

    const timer = setTimeout(() => {
      finish(new Error("REGEX_TEST_TIMEOUT"));
    }, timeoutMs);

    worker.once("message", result => finish(null, result));
    worker.once("error", error => finish(error));
    worker.once("exit", code => {
      finish(new Error("WORKER_EXIT_" + code));
    });
  });
}

export { probeInWorker };
```

Cấu trúc này có mục tiêu:

- Parent event loop **không thực thi regex backtracking**.
- Pattern là constant trong file test worker.
- Input có cap `24` để tránh benchmark vô hạn.
- Parent có deadline `500 ms` minh họa và gọi `worker.terminate()`.
- Nếu worker báo lỗi/exit bất ngờ, test không im lặng coi đó là match thành công.
- Đầu ra là `matched` và `elapsedMs`, không chứa raw sensitive input.

**Cảnh báo về test harness:** Timer là best-effort của event loop, không thay OS-level watchdog. Worker startup, CPU saturation và CI host có thể làm deadline dao động; luôn có **outer CI job timeout**. Nếu test được chạy rất nhiều lần hoặc song song quá mức, overhead của workers cũng có thể gây tải.

Với production, ưu tiên **loại bỏ vulnerable regex**; không đặt mọi user validation vào một worker riêng chỉ vì muốn giữ pattern xấu.

## 17. Node.js: một test bounded để quan sát xu hướng

Với `probeInWorker` ở mục 16, thử vài kích thước **rất nhỏ**:

```javascript
import test from "node:test";
import assert from "node:assert/strict";
import { probeInWorker } from "./regex-probe.mjs";

test("bounded near-miss probe", async () => {
  const sizes = [4, 6, 8, 10, 12];
  const samples = [];

  for (const n of sizes) {
    // N nhỏ và hard cap trong harness.
    const input = "a".repeat(n) + "X";
    const result = await probeInWorker(input, 500);

    assert.equal(result.matched, false);
    assert.ok(Number.isFinite(result.elapsedMs));
    samples.push({ n, elapsedMs: result.elapsedMs });
  }

  assert.equal(samples.length, sizes.length);
  // Quan sát xu hướng; KHÔNG assert hệ số tăng trưởng cứng
  // chỉ dựa trên các mốc thời gian cực nhỏ và máy CI bất định.
});
```

Đây là **diagnostic test**, không phải bằng chứng định lượng đủ để phân loại Big-O. Với `n` nhỏ, overhead/JIT có thể chi phối hơn matching; dùng phân tích code và công cụ static analysis để hỗ trợ kết luận.

Một regression test có giá trị hơn cho **pattern đã sửa** sẽ:

1. Kiểm tra semantic equivalence trên bộ dữ liệu hợp lệ và near-miss.
2. Kiểm tra input-boundary rejection.
3. Đảm bảo không timeout tại **maximum supported length** với ngân sách đã hiệu chỉnh trong môi trường test ổn định.
4. Không nâng `n` không giới hạn chỉ để ép pattern cũ treo.

## 18. Python `re`: không có timeout tham số chuẩn cho mọi phép match

Ví dụ thông thường:

```python
import re

PATTERN = re.compile(r"^(a+)+$")

def validate(input_text: str) -> bool:
    return bool(PATTERN.fullmatch(input_text))
```

Pattern trên là **minh họa nguy cơ**, không nên dùng làm validator của endpoint. Python `re` trong thư viện chuẩn không có tham số `timeout=...` trên mọi `fullmatch` theo API như một số thư viện regex bên ngoài.

**Sai lầm phổ biến:** Cho `re.fullmatch` chạy trong một thread rồi gọi `future.result(timeout=...)` để khẳng định regex đã được dừng. Timeout của `Future` có thể chỉ dừng **việc chờ kết quả**, không chắc dừng matching. Tương tự, `future.cancel()` không nhất thiết interrupt một phép regex đang chạy.

Với test isolation, dùng **subprocess** có deadline và kill semantics phù hợp. Nếu chọn một thư viện regex hỗ trợ timeout hoặc một engine khác, phải test chính xác phiên bản và runtime đó, không giả định tên option có hiệu lực ở mọi thư viện.

## 19. Python subprocess: bounded probe trong môi trường riêng

Một ví dụ hai file **của test project**, không chạy trên production:

```python
# regex_probe.py
import json
import re
import sys
from time import perf_counter

PATTERN = re.compile(r"^(a+)+$")

payload = json.load(sys.stdin)
value = payload.get("input")

if type(value) is not str or len(value) > 20:
    sys.exit(2)

started = perf_counter()
matched = PATTERN.fullmatch(value) is not None
elapsed_ms = (perf_counter() - started) * 1000

print(json.dumps({"matched": matched, "elapsedMs": elapsed_ms}))
```

Caller test:

```python
# test_regex_probe.py
import json
import subprocess
import sys
from pathlib import Path

PROBE = Path(__file__).with_name("regex_probe.py")


def run_isolated_probe(value: str):
    if len(value) > 20:
        raise ValueError("Probe input too long")

    process = subprocess.run(
        [sys.executable, "-I", str(PROBE)],
        input=json.dumps({"input": value}),
        text=True,
        capture_output=True,
        timeout=2.0,
        check=True,
    )
    return json.loads(process.stdout)


def test_small_near_miss():
    for n in (4, 6, 8, 10, 12):
        outcome = run_isolated_probe("a" * n + "X")
        assert outcome["matched"] is False
```

**Điều kiện an toàn:**

- `PROBE` là script cố định nằm trong test project, **không phải đường dẫn do client chỉ định**.
- `input` có cap ngắn.
- Test không nhận arbitrary regex source.
- `subprocess.run(timeout=2)` có thể terminate child theo API khi timeout, nhưng vẫn cần outer runner timeout, kiểm soát child descendants/OS-specific behavior nếu probe phức tạp.
- `capture_output=True` ở đây chỉ thu một JSON result nhỏ do script test kiểm soát. Với tool có output không đáng tin/không có bound, phải dùng streaming limiter.
- Không gọi `shell=True`.
- Không thay test data tổng hợp bằng PII/credentials.

**Không dùng một benchmark nhỏ để tuyên bố pattern đủ an toàn cho mọi length.** Đây là ví dụ xây dựng test harness có giới hạn, không phải kết quả performance audit cuối cùng.

## 20. Java `Pattern`: interrupt một thread không phải hard kill

Java có nhiều ứng dụng dùng `java.util.regex.Pattern` trong request validation. Một ví dụ correctness test với JUnit:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.regex.Pattern;

class SlugValidationTest {
    private static final Pattern SAFE_SLUG =
        Pattern.compile("^[A-Za-z0-9_-]{1,64}$");

    @Test
    void validAndInvalidValues() {
        assertTrue(SAFE_SLUG.matcher("team-123").matches());
        assertFalse(SAFE_SLUG.matcher("team 123").matches());
        assertFalse(SAFE_SLUG.matcher("x".repeat(65)).matches());
    }
}
```

Đây là test **correctness** cho pattern đơn giản. Với patterns backtracking đáng nghi, **`Future.get(timeout)` hoặc `Thread.interrupt()` không được coi là chắc chắn dừng thuật toán matching**. Timeout có thể chỉ trả quyền điều khiển cho caller; thread làm regex vẫn có thể đang chiếm CPU.

Nếu buộc benchmark một pattern có rủi ro, cô lập trong **JVM process riêng** có deadline/memory limits hoặc dùng thư viện/engine có cơ chế match limits đã được kiểm chứng. Test trên **Java version/flags thực tế** vì regex compiler và optimizations thay đổi theo runtime.

## 21. Go `regexp` và RE2-style engine: biết phạm vi bảo đảm

Trong Go, `regexp` sử dụng cú pháp RE2-style và được thiết kế để chạy với độ phức tạp tuyến tính theo kích thước input cho pattern được hỗ trợ.

```go
package validation

import (
    "regexp"
    "testing"
)

var slugPattern = regexp.MustCompile(
    "^[A-Za-z0-9_-]{1,64}$",
)

func TestSlugPattern(t *testing.T) {
    cases := []struct {
        value string
        want  bool
    }{
        {"team-123", true},
        {"wrong value", false},
        {"", false},
        {"x", true},
    }

    for _, c := range cases {
        got := slugPattern.MatchString(c.value)
        if got != c.want {
            t.Fatalf("value=%q got=%v want=%v",
                c.value, got, c.want)
        }
    }
}
```

Vẫn cần:

- Input byte/length caps.
- Giới hạn số lượng match/compilations và request concurrency.
- Giới hạn output nếu dùng `FindAll` hoặc replace.
- Regex source allowlist nếu client có thể chọn pattern.
- Kiểm thử semantics khi port từ PCRE/JavaScript/Python; RE2-style engines có thể không hỗ trợ backreferences/lookaround.

**“Linear-time” không đồng nghĩa “một request bao lâu cũng được”**: nếu attacker có thể gửi payload hàng gigabyte, CPU/RAM/I/O vẫn có thể bị cạn.

## 22. Kiểm thử semantics trước và sau khi sửa regex

Giả sử một pattern email/slug cũ được thay bằng parser hoặc regex đơn giản hơn. Đừng chỉ nhìn thời gian chạy.

**Semantic regression suite** cần xác định:

- Accepted values theo grammar chính thức.
- Rejected values: ký tự sai, thiếu prefix/suffix, length ngoài giới hạn.
- Unicode/case-folding/collation semantics.
- Anchors: `^`/`$`, multiline mode, trailing newline.
- Global/sticky regex state trong JavaScript nếu object được tái sử dụng.
- Capturing groups và data extraction không đổi ngoài chủ đích.
- Regex flags (case-insensitive, dot-all, multiline, Unicode).
- Normalization/decoding trước matching.
- Lookaround/backreference semantics nếu di chuyển sang engine khác.
- Error messages và business API behavior.

**Một regex mới chạy nhanh nhưng cho phép dữ liệu sai hoặc từ chối dữ liệu hợp lệ vẫn có thể gây lỗi bảo mật/nghiệp vụ**. Tests phải bảo vệ cả performance lẫn tính đúng.

## 23. `^`, `$`, `\A`, `\z` và multiline anchors

Các regex engines có **anchor semantics khác nhau**, nhất là newline cuối chuỗi và multiline flags. Ví dụ:

- `^` thường đánh dấu bắt đầu input, nhưng dưới multiline mode còn có thể match đầu dòng.
- `$` có thể match trước newline cuối cùng theo nhiều engine.
- Một số engines hỗ trợ `\A`, `\z` để neo tuyệt đối, nhưng JavaScript không dùng cùng cú pháp.
- `fullmatch` (Python), `matches` (Java) và một cặp anchors có thể có điểm khác về API/flags.

ReDoS mitigation không nên vô tình biến **toàn chuỗi phải khớp** thành **một phần chuỗi khớp là được**. Khi sửa pattern:

```text
"abc"
"abc\n"
"\nabc"
"abc\nxyz"
```

cần test đúng kết quả theo grammar và engine. Đây là **correctness issue** có thể liên quan authorization nếu regex đang bảo vệ ID/path hoặc một action selector.

## 24. Unicode, normalization và độ dài input

Regex matching trên Unicode có nhiều điểm:

- JavaScript `u`/`v` flags thay semantics của Unicode classes theo hỗ trợ runtime.
- Python `re` và Java `Pattern` có lựa chọn flags/classes/case folding khác nhau.
- Một emoji hoặc grapheme cluster có thể dài hơn một code point.
- Canonical equivalents (NFC/NFD) có thể được match khác nhau nếu code không normalize.
- Unicode character classes rộng hơn ASCII classes theo engine/flags.
- Pattern case-insensitive có thể sinh những matching equivalences không trực quan.

Test nên bao gồm:

```text
ASCII:         team_123
Vietnamese:    Nguyễn
Combining:     e + U+0301
Precomposed:   U+00E9
Emoji:         🧪
Whitespace:    tab, LF, CRLF, NBSP
Case-folding:  các trường hợp theo locale yêu cầu
```

Không **normalize rồi quên kiểm length lại** nếu representation sau normalization sẽ được dùng trong regex. Không chỉ kiểm `str.length` rồi giả định bằng bytes hoặc grapheme count.

## 25. Test correctness khi dùng `global`/`sticky` regex trong JavaScript

Trong JavaScript, regex có flags `g` hoặc `y` có thể sử dụng thuộc tính `lastIndex` và thay đổi trạng thái khi gọi nhiều lần:

```javascript
const re = /[a-z]+/g;

const first = re.test("abc");  // true
const second = re.test("abc"); // có thể false do lastIndex.
```

Đây không trực tiếp là ReDoS, nhưng **một suite performance chỉ gọi một lần có thể bỏ qua behavior trong request loop**.

Test:

- Regex có được tái sử dụng giữa requests?
- `lastIndex` có được reset theo contract?
- Match loop có dừng khi không có tiến triển (zero-length matches)?
- `matchAll`, `replace` và callback replacement có tạo số lần xử lý lớn?
- `RegExp` có được compile lại cho mỗi row thay vì reuse constant?
- Global search có workload tăng theo số matches/captures?

Một regex an toàn về asymptotic matching vẫn có thể gây DoS do **vòng lặp ứng dụng không tiến triển, output amplification hoặc millions-of-matches**. Hãy kiểm tra toàn bộ algorithm, không chỉ một lần `test`.

## 26. Regex source do người dùng chọn: bài toán kép Regex Injection và ReDoS

Một tính năng “lọc báo cáo theo regex” có thể cho người dùng cung cấp pattern:

```json
{
  "field": "displayName",
  "pattern": "a.*b",
  "flags": "i"
}
```

Khi đó có **hai quyền năng** được cấp:

1. **Điều khiển ngữ nghĩa tìm kiếm**: chọn regex grammar, classes, anchors, backreferences, lookarounds.
2. **Điều khiển chi phí thực thi**: chọn pattern có thể tốn CPU trên dữ liệu lớn.

**Escape regex metacharacters** phù hợp khi business chỉ muốn tìm một **literal string**; nếu sản phẩm thực sự cung cấp advanced regex search, escape toàn bộ metacharacters sẽ làm hỏng chức năng.

Cần thiết kế capability riêng:

- Ai được phép dùng regex search? Scope tenant, dataset, fields?
- Regex engine nào được hỗ trợ và giới hạn syntax?
- Có từ chối backreferences/lookaround hoặc chọn linear-time engine không?
- Regex source length/AST complexity có hard caps không?
- Input data/row count/total work có được giới hạn không?
- Có deadline/quota cho mỗi search job và per-tenant không?
- Có thể cancel job/worker thực sự không?
- Saved regex rules có được revalidate khi engine hoặc policy đổi version không?

**Một pattern được lưu trong DB chưa chắc trusted**. Khi background report chạy pattern của tenant, ReDoS có thể xảy ra **sau thời điểm gửi request**, ở worker có quyền và tài nguyên lớn hơn.

## 27. Escape literal input không thay việc phân tích pattern cố định

Khi muốn tìm đúng một đoạn text trong regex engine, dùng API escaping phù hợp với vị trí literal:

```javascript
// Trong runtime hỗ trợ RegExp.escape:
const literalPattern = new RegExp(RegExp.escape(userText), "u");
```

Đây là ví dụ về JavaScript runtime **có hỗ trợ `RegExp.escape`**; nếu runtime cũ không có, cần sử dụng helper được duy trì/test theo version, không giả định polyfill tự viết vài `replace` là đúng cho mọi context.

Đặc biệt:

- Escape **literal text** không chứng minh regex bao quanh là không có catastrophic backtracking.
- Regex literal escaping khác escaping khi nhúng vào **character class** hoặc source code string.
- Regex escaping không thay input length, tenant authorization hay query work budget.
- Nếu có pattern fixed có dạng `(.*)+` và nội suy một literal đã escape, cấu trúc fixed đó vẫn cần review.
- Không biến giá trị được escape thành **SQL, HTML, shell** mà tin là an toàn; mỗi sink có grammar riêng.

**ReDoS test phải xem cả final compiled pattern và thực tế engine**, không chỉ kiểm một escape utility trả chuỗi hợp lệ.

## 28. Static analysis: hữu ích để ưu tiên, không phải chứng minh tuyệt đối

Static analyzers cho regex có thể phát hiện các heuristic:

- Quantifiers lồng nhau có thể nhận cùng ký tự.
- Alternations có overlapping prefixes.
- Repeated optional constructs.
- Potential exponential/polynomial paths.
- Patterns không có anchors dùng trên chuỗi dài.
- User-controlled regex patterns.
- Deprecated hoặc known-vulnerable regex trong dependencies.

Ưu điểm:

- Không cần chạy chuỗi gây nghẽn.
- Có thể quét repository hoặc dependency manifests trong CI.
- Phát hiện sớm trước khi thay đổi code đi vào runtime.
- Gợi ý những patterns cần test engine-specific.

Giới hạn:

- Một warning có thể là false positive do pattern không reachable hoặc input bị hạn chế.
- Một pattern không bị cảnh báo vẫn có thể có behavior xấu trên engine/version khác.
- Dynamic regex xây từ runtime data có thể không được scanner tái dựng.
- Query cost đôi khi nằm ở **vòng lặp sử dụng regex**, không phải regex riêng lẻ.
- Feature flags, dataflow qua template engines và third-party wrappers có thể nằm ngoài scope scanner.

**Cách dùng đúng:** static finding → xác định trust boundary/engine → kiểm tra hard caps → test bounded trên môi trường test → sửa và thêm regression. Không dismiss warning chỉ vì pattern “chạy nhanh với hello”.

## 29. Dynamic analysis: chỉ tăng input trong một giới hạn đã duyệt

Một benchmark động cần có **hard budget trước khi bắt đầu**:

```text
Approved test environment:
  - fixture không chứa PII
  - regex pattern cố định của test
  - maximum input length
  - maximum number of probes
  - per-probe timeout
  - overall suite deadline
  - CPU/memory/process quota
  - không có network calls ngoài môi trường test
  - cleanup worker/process nếu deadline vượt
```

Thứ tự chạy có thể là `n = 4, 6, 8, 10, 12` — những con số rất nhỏ chỉ để minh họa phương pháp. Với regex production, phải đặt kích thước test theo **khả năng chịu tải và risk assessment**, không copy máy móc.

Nên thử:

- Một input **match thành công**.
- Một input **near-miss** chỉ khác một suffix/prefix.
- Input rỗng và minimum/maximum allowed length.
- Input có nhiều cách phân chia giữa branches.
- Input có Unicode và newline theo grammar.
- Many-short-input case để đo per-request overhead.

**Dừng ngay khi đạt deadline hoặc có dấu hiệu bất thường**. Không tự động nhân đôi độ dài và thử tiếp “để biết chắc” trên một worker đã bận.

## 30. Benchmark timing: đo thế nào cho có ích?

Thời gian thực thi có nhiều nguồn nhiễu:

- **Wall-clock time:** đo từ trước đến sau call; chịu scheduling, JIT và GC.
- **CPU time:** gần hơn với công việc CPU nhưng cũng có runtime/OS overhead.
- **Worker startup:** tạo process/worker có chi phí riêng; nếu gộp trong measurement, khác biệt regex nhỏ có thể bị che.
- **Garbage collection:** memory pressure và allocation có thể làm spike.
- **CI shared host:** tài nguyên bị các jobs khác tranh chấp.
- **Warmup/caches:** lần đầu khác các lần sau.
- **Input distribution:** near-miss và full-match có thể khác rất nhiều.

Ví dụ benchmark cho **một pattern đã được review** trong test environment:

```javascript
import { performance } from "node:perf_hooks";

function measureSmallBatch(regex, samples) {
  const measurements = [];
  for (const sample of samples) {
    const started = performance.now();
    const matched = regex.test(sample);
    const elapsedMs = performance.now() - started;

    measurements.push({
      length: sample.length,
      matched,
      elapsedMs,
    });
  }
  return measurements;
}

// Chỉ dùng với regex đã xác minh an toàn/inputs bounded.
// Với regex nghi ngờ ReDoS, dùng worker/subprocess giới hạn riêng.
```

**Không chạy `measureSmallBatch` trực tiếp trên main thread với một pattern được nghi ngờ catastrophic**. Nó không có cơ chế preemption. Mã chỉ minh họa cách tách `matched` và measurement; các probe nguy hiểm phải ở harness isolated.

**Không assert latency 1 ms trên mọi CI runner.** Dùng test threshold có hiệu chỉnh, baseline hiệu năng và sự kiện timeout/limit deterministic; performance assertions quá nhạy gây flaky và cuối cùng bị tắt.

## 31. Tăng trưởng theo kích thước input: đọc số liệu cẩn trọng

Giả sử hai patterns được đo trên một môi trường cô lập, có thể thấy xu hướng như:

```text
n      4     6     8     10    12
Pattern A (ms)    biến động nhỏ ở mức đo được
Pattern B (ms)    tăng nhanh ở một số near-miss cases
```

Không đưa **con số giả** vào report như thể đã đo thật. Mỗi kết quả phải có:

- Pattern ID/hash hoặc source từ fixture được phép.
- Engine và version (Node/V8/Python/Java/PCRE/RE2).
- Flags, matcher API (`test`/`fullmatch`/`replace`...).
- Input generation rule và maximum length, không cần giữ PII.
- Number of repetitions/warmups nếu có.
- Wall/CPU time và method đo.
- Timeout và event termination.
- Hardware/CI environment class, concurrency.
- Accepted/rejected result và semantic assertions.
- Analyst conclusion với confidence/limitations.

**Không suy ra một công thức `O(2^n)` từ 5 mốc timing nhỏ**. Kết hợp phân tích ambiguity, engine behavior và controlled measurements để đưa kết luận thận trọng.

## 32. False positives và false negatives trong ReDoS testing

**False positive** có thể xảy ra khi:

- CI host bị overload chứ không phải regex.
- Worker startup chiếm phần lớn thời gian đo.
- Input không nằm trong grammar mà runtime sẽ chấp nhận.
- Pattern được engine tối ưu trong production runtime nhưng lab dùng phiên bản khác.
- Một operation cần parse dữ liệu lớn hợp pháp và timeout budget quá thấp.
- Một benchmark đo thêm network/database/JSON work.

**False negative** có thể xảy ra khi:

- Chỉ test các chuỗi **match thành công**.
- Không thử near-miss suffix/prefix.
- Input hard cap test quá ngắn để thấy superlinear trend nhưng production chấp nhận dài hơn.
- Không test Unicode/flags/case folding thực tế.
- Chỉ xem một nhánh mà regex còn được dùng trong global replace.
- Không tính số lần regex được gọi trong một request/batch.
- Kiểm thử trên engine khác với production.
- Pattern được assemble động ở runtime và scanner không nhận ra.
- Có slow path nằm trong dependency/regex của thư viện khác.

**Bài học:** Tập input và môi trường phải đại diện, nhưng vẫn có **giới hạn an toàn**. Không đánh đổi tính sẵn sàng của hệ thống test để có “bằng chứng” mạnh hơn.

## 33. Property-based testing: ưu tiên invariant có giới hạn

Một generator có thể tạo chuỗi ngẫu nhiên trong phạm vi kích thước an toàn và kiểm:

- Accepted/rejected semantics theo grammar.
- Length guard hoạt động trước regex.
- Không có exceptions ngoài expected contract.
- Regex flags không làm trạng thái matcher thay đổi ngoài ý muốn.
- Output của phiên bản cũ và mới giống nhau trên tập hợp hợp lệ nếu migration yêu cầu tương đương.
- Metadata/performance class nằm trong budget đã được duyệt.

Ví dụ với `fast-check` cho **pattern đã sửa, cấu trúc đơn giản**:

```javascript
import test from "node:test";
import assert from "node:assert/strict";
import fc from "fast-check";

const SLUG = /^[A-Za-z0-9_-]{1,64}$/;

function isValidSlug(value) {
  if (typeof value !== "string" || value.length > 64) {
    return false;
  }
  return SLUG.test(value);
}

test("slug validator accepts only its grammar", () => {
  fc.assert(
    fc.property(
      fc.string({ maxLength: 100 }),
      (value) => {
        const expected =
          value.length >= 1 &&
          value.length <= 64 &&
          /^[A-Za-z0-9_-]+$/.test(value);

        assert.equal(isValidSlug(value), expected);
      }
    ),
    { numRuns: 300 }
  );
});
```

Lưu ý: `expected` trong ví dụ vẫn dùng một regex đơn giản, vì vậy đây là **smoke test** của length/grammar invariants, **không chứng minh độc lập** không có regex complexity bug. Một oracle tốt hơn có thể kiểm từng ký tự bằng code đơn giản không dùng regex:

```javascript
function expectedSlug(value) {
  if (typeof value !== "string" ||
      value.length < 1 || value.length > 64) {
    return false;
  }
  for (const char of value) {
    const valid =
      (char >= "A" && char <= "Z") ||
      (char >= "a" && char <= "z") ||
      (char >= "0" && char <= "9") ||
      char === "_" || char === "-";
    if (!valid) return false;
  }
  return true;
}
```

Kết hợp oracle thứ hai trong suite để giảm nguy cơ một lỗi logic ở regex lại được **chính regex tương tự** trong expected assertion che mất.

**Không fuzz regex nghi ngờ catastrophic trong cùng process/CI event loop**. Chạy harness cô lập với tổng số input và timeout được chặn cứng.

## 34. Differential testing giữa hai implementations

Khi thay regex cũ bằng parser hoặc linear-time engine, có thể viết **differential correctness test**:

```text
Input fixture X
  -> old validator (trong worker/process cô lập, length cap)
  -> new validator (đã review)
  -> so matched/captured values theo business contract
```

Các điểm cần hiểu:

- Nếu old validator có behavior **không đúng với business spec**, không nên buộc new validator giữ lỗi cũ. Viết **approved expected semantics** làm chuẩn.
- Different engines có thể không hỗ trợ anchors, backreferences, lookaround hoặc Unicode classes giống nhau.
- Capture group numbering và zero-width match behavior có thể khác.
- Global replacement có thể thay khác số lượng replacements.
- Pattern compilation failures phải được map thành controlled errors.
- Test results có thể không khớp vì **dialect semantics**, không phải vì ReDoS mitigation sai.

**Không gọi old vulnerable validator trên input lớn trong main thread** chỉ vì cần so kết quả. Giữ old pattern trong isolated fixture với cap rất nhỏ.

## 35. Mutation testing cho ReDoS safeguards

Mutation tests đánh giá các test có bắt được mất lớp bảo vệ không.

Các mutations dùng trong **test-only branch**:

- Bỏ kiểm `value.length <= MAX`.
- Chuyển pattern đơn về pattern lặp lồng nhau có ambiguity.
- Chạy regex ở main thread thay vì worker.
- Bỏ outer timeout/worker termination.
- Cho user chọn pattern qua raw string.
- Bỏ per-tenant concurrency limit.
- Đổi parser sang regexp có một rule quá rộng.
- Bỏ validate input type/null trước matching.
- Bỏ transaction/job deadline ở background worker.
- Tắt log/metric security budget-exceeded.

**Không tạo test mutation gây treo vô thời hạn**. Với mutation nguy hiểm, chỉ dùng small bounded probes hoặc static assertions/dedicated sandbox có outer time budget. Một test suite tốt nên FAIL khi lớp input cap/worker isolation bị bỏ, **trước khi thực hiện workload lớn**.

## 36. Load tests: không chạy “ReDoS attack simulation” lên production

Load testing khác microbenchmark:

- Microbenchmark tập trung một phép matching.
- Integration test kiểm đường API tới validator.
- Load test kiểm throughput/latency khi nhiều requests hợp lệ hoặc near-limit trong **môi trường mô phỏng có quyền**.
- Chaos/resilience test kiểm abort/cancel và recovery khi worker bị terminate.

Một kế hoạch an toàn:

1. Tạo môi trường staging cô lập, fixture tổng hợp và tài nguyên hạn chế.
2. Xác định budget: QPS, concurrency, duration, input max, CPU.
3. Chỉ dùng patterns đã được review, hoặc **risky pattern trong worker riêng** có timeout.
4. Đặt hard stop và rollback.
5. Theo dõi event loop delay, worker pool saturation, CPU, memory, error rate.
6. Không gửi requests tới tenants thật hoặc endpoints production chưa được phép.
7. Không chọn concurrency cao chỉ để “xem lúc nào chết”.
8. Kiểm tra tác động tới các request khác trong cùng service.
9. Có cleanup/observability evidence sau khi test.
10. Ghi nhận giới hạn môi trường khi so với production.

**Một thử nghiệm ReDoS không an toàn có thể là chính sự cố DoS**. Mọi kịch bản thực thi phải có chặn cứng trước khi chạy.

## 37. Integration test API: assertion ngoài status code

Một API validation endpoint có thể trả `400 Bad Request` với input không hợp lệ. Nhưng response 400 không chứng minh regex match đã hoàn thành nhanh hoặc đã được dừng.

Cần xác minh:

- Validation về type/length **chạy trước** regex.
- Một request ở đúng boundary hợp lệ không khiến event loop đứng.
- Invalid input bị từ chối với public error code không lộ internals.
- Nếu worker timeout, API không tạo thêm job/coroutine/process chưa cleanup.
- Request của tenant B không bị ảnh hưởng quá mức từ request A trong mô hình isolation mục tiêu.
- Rate limiting và queue admission hoạt động.
- Không ghi raw input nhạy cảm vào logs/traces.
- Input từ queue/cache/import cũng chịu cùng contract.
- Không rơi vào fallback regex cũ khi error path xảy ra.

Một test nên quan sát **CPU/latency, worker lifecycle và side effects** bên cạnh HTTP response.

## 38. Multi-tenant SaaS và shared worker pools

Một SaaS có các tenants cùng sử dụng chung Node.js worker hoặc Java service thread pool. Nếu tenant A upload một tên file dài khiến một regex validation tốn CPU, tenant B có thể không dùng được ứng dụng dù không gửi dữ liệu bất thường.

Một kiến trúc giảm phạm vi ảnh hưởng:

```text
API ingress
  -> authenticate tenant + validate content-size cap
  -> per-tenant rate/concurrency budget
  -> safe parser/regex policy
  -> isolated bounded worker pool for expensive parsing
  -> timeout/termination + result schema
  -> audit without raw sensitive input
```

**Regex an toàn vẫn cần tenant isolation/quota** khi mỗi request có thể xử lý hàng nghìn files hoặc reports. Ngược lại, tenant quota rất chặt vẫn không bảo đảm một pattern catastrophic không chiếm CPU quá lâu cho một input duy nhất.

Với job queues, lưu **requester identity, tenant scope, expiry, operation type và budget** trong job contract; worker không chạy arbitrary regex do client gửi với quyền cao và không giới hạn.

## 39. ReDoS monitoring: đo dấu hiệu thay vì lưu input thô

Một event có thể là:

```json
{
  "event": "regex.match.completed",
  "operationId": "profile.slug.validate",
  "patternId": "slug-v2",
  "regexEngine": "javascript-regexp",
  "inputLengthCodeUnits": 43,
  "inputBytes": 43,
  "elapsedMs": 0.4,
  "outcome": "rejected",
  "workerTimedOut": false,
  "requestId": "req-29f1"
}
```

Không cần thu:

```json
{
  "rawInput": "private customer data",
  "requestBody": "potential secrets",
  "regexSourceFromUser": "arbitrary unreviewed pattern"
}
```

**Không gắn raw input hoặc user email vào metric labels**: rủi ro PII và cardinality rất cao. Dùng pattern/operation IDs từ registry server, histogram latency, bucketed input lengths, denied/timeout counts, tenant tier anonymized/pseudonymous category.

Đừng chỉ đo average latency; ReDoS thường thể hiện qua **p99/max latency, event-loop delay, worker timeout và CPU saturation**. Một request duy nhất bị treo lâu có thể có tác động lớn dù average còn thấp.

## 40. Phân loại alert theo bằng chứng

Một số signals:

| Signal | Có thể phản ánh | Không tự chứng minh |
| --- | --- | --- |
| Match p99 tăng mạnh | Backtracking hoặc hệ thống quá tải | Chắc chắn có attacker |
| Worker timeout count tăng | Regex hoặc downstream work quá giới hạn | Cụ thể regex nào nếu telemetry thiếu |
| Input length gần maximum thường xuyên | Probe biên hoặc traffic hợp lệ | ReDoS đã xảy ra |
| Event-loop delay tăng | Synchronous CPU work | Chỉ regex là nguyên nhân |
| CPU 100% trong worker pool | Parsing/backtracking hoặc job khác | Regex source đã bị điều khiển |
| Regex compilation failures | Dynamic pattern/validation bugs | DoS qua matching |
| Retry storm | Upstream retries hoặc abuse | Một regex bất kỳ sai |
| Tenant A spike ảnh hưởng B | Shared resource contention | Data cross-tenant leak |
| New pattern ID sau deployment | Code change/hotfix | Pattern an toàn hơn |

Dùng correlation: operation/pattern ID + input size bucket + duration + retry/concurrency + deployment changes. Không tự động block user chỉ vì có Unicode hoặc ký tự `*` trong input.

**Hard limits phải enforce trong request path**. SIEM alert được gửi sau đó không phải cơ chế dừng regex backtracking đang chạy.

## 41. Hướng sửa: giảm ambiguity thay vì “đợi timeout”

Khi phát hiện regex có rủi ro, ưu tiên các lựa chọn theo thứ tự dễ kiểm soát:

1. **Định nghĩa lại grammar** cần chấp nhận, tránh cố “match mọi thứ” bằng pattern mơ hồ.
2. **Đơn giản hóa pattern**, loại bỏ nested/overlapping repetitions khi không cần.
3. **Bắt đầu/đóng khớp rõ ràng** nếu business yêu cầu full-string validation.
4. **Tách bước kiểm tra** thay vì một pattern phức tạp duy nhất.
5. **Dùng parser có cấu trúc** cho URL, email, HTML, JSON, Markdown hoặc các grammar có nesting.
6. **Dùng linear-time regex engine** nếu syntax và semantics hỗ trợ.
7. **Ràng buộc kích thước input** trước matching; giới hạn bytes, code units và resource cost.
8. **Cô lập matching** trong worker/process khi cần xử lý những patterns không kiểm soát hoàn toàn.
9. **Áp per-tenant concurrency/job budgets**, vì nhiều input hợp lệ vẫn có thể tạo tải.
10. **Viết regression tests** cho correctness, timeout, resource handling và output semantics.

Một số engines hỗ trợ **atomic groups/possessive quantifiers**, có thể giảm backtracking trong những tình huống cụ thể, nhưng syntax/support khác nhau và việc áp dụng có thể **thay đổi ngôn ngữ được chấp nhận**. Không giả định JavaScript `RegExp` có cùng cú pháp của Java/PCRE.

**Đừng chỉ tăng timeout** nếu regex có exponential paths mà client có thể tác động. Timeout không sửa complexity; nó chỉ giới hạn hậu quả khi cơ chế ngắt thực sự hoạt động.

## 42. Regex không phải công cụ xác thực mọi cấu trúc phức tạp

Nhiều ứng dụng dùng một regex lớn để kiểm tra:

- Email theo mọi trường hợp của chuẩn.
- URL và percent-encoding.
- Nested markup/HTML/XML.
- JSON hoặc source code.
- SQL fragments.
- IP addresses và CIDR.
- Các identifier đa ngôn ngữ có normalization.
- Template syntax với nested expressions.

Một pattern lớn dễ khó review, không chỉ về ReDoS mà còn về **correctness và bypass semantics**.

Ví dụ kiểm tra URL cần dùng **URL parser** và policy:

```javascript
function parseSafeDestination(raw) {
  if (typeof raw !== "string" || raw.length > 2048) {
    throw new TypeError("Invalid URL");
  }

  const url = new URL(raw, "https://app.example.test");
  if (url.protocol !== "https:") {
    throw new TypeError("Unsupported protocol");
  }

  if (url.origin !== "https://app.example.test") {
    throw new TypeError("Origin not allowed");
  }
  return url;
}
```

Đây chỉ là **same-origin URL policy ví dụ**, không thay SSRF controls nếu backend thực hiện HTTP requests. Quan trọng là **không dùng một regex khổng lồ** để vừa parse URL, vừa enforce security policy, vừa kỳ vọng complexity dễ chứng minh.

Với email, dùng validator/parser thư viện được duy trì theo business requirements, rồi xác minh thư viện đó cũng được kiểm tra ReDoS, type/length/normalization và compatibility.

## 43. Test matrix cho ReDoS

| ID | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| R01 | Input đúng grammar, ngắn | Match đúng, hoàn thành |
| R02 | Input sai grammar, ngắn | Reject đúng, hoàn thành |
| R03 | Near-miss suffix | Hoàn thành trong budget khi isolated |
| R04 | Near-miss prefix | Hoàn thành trong budget |
| R05 | Nested quantifier được scanner phát hiện | Review/fix có tracking |
| R06 | Overlapping alternatives | Review cost/engine semantics |
| R07 | Repeated optional groups | Không tạo slow path ngoài budget |
| R08 | Global replacement với nhiều matches | Bounded output/work |
| R09 | Zero-length match | Loop tiến triển/dừng đúng |
| R10 | NUL/control characters | Controlled validation behavior |
| R11 | Newline cuối chuỗi | Anchors đúng contract |
| R12 | Multiline flag | Semantics không bị bypass |
| R13 | Dot-all flag | Match results đúng grammar |
| R14 | Case-insensitive flag | Unicode/case behavior đúng |
| R15 | Unicode combining marks | Đúng schema/normalization |
| R16 | Emoji/multicodepoint sequence | Length semantics rõ |
| R17 | Max accepted length | Không vượt budget trong engine thật |
| R18 | Max length + 1 | Reject trước regex |
| R19 | Object thay string | Type reject trước matching |
| R20 | Array thay string | Không stringify thành text vô tình |
| R21 | Null/undefined | Controlled error |
| R22 | Very large body | Ingress reject trước parse/match |
| R23 | Compression/decompression | Size limits trên representation thật |
| R24 | Repeated calls per request | Aggregate work budget |
| R25 | Concurrent requests | Worker pool/tenant quota |
| R26 | Worker match timeout | Worker thực sự terminate |
| R27 | Worker error/exit | Không coi là success |
| R28 | Parent request cancelled | Job cancellation theo policy |
| R29 | Outer CI timeout | Suite không treo vô hạn |
| R30 | Engine version change | Performance/correctness regression |
| R31 | Pattern compilation unsupported | Controlled reject |
| R32 | Backreference pattern port sang RE2 | Unsupported syntax được phát hiện |
| R33 | Lookaround-dependent semantics | Migration test đúng |
| R34 | Dynamic regex string từ client | Allowlist/capability guard |
| R35 | Literal text search | Regex escaping đúng context |
| R36 | Saved tenant regex | Revalidate trước job execution |
| R37 | Saved DB text | Second-order matching bounded |
| R38 | Queue replay | Retry budget, no amplification |
| R39 | CSV/import batch | Per-row + total batch budgets |
| R40 | Markdown/log renderer | Dependency code path test |
| R41 | Static analyzer warning | Triage và regression record |
| R42 | Static analyzer false positive | Documented justification |
| R43 | Mutation bỏ length cap | Unit test FAIL |
| R44 | Mutation chuyển worker sang main thread | Isolation test FAIL |
| R45 | Old vs new validator | Semantic equivalence theo spec |
| R46 | Input length gần cap | Telemetry length buckets |
| R47 | Timeout event | Safe error, no raw input in log |
| R48 | Multiple tenants | No cross-tenant resource starvation ngoài budget |
| R49 | Public API input | Không được bỏ qua xác thực, phân quyền và giới hạn tài nguyên |
| R50 | Admin regex feature | Authorized syntax/work policy |
| R51 | Response 400 khi invalid | Không lấy status làm performance proof |
| R52 | JIT warmup/GC | Benchmark method ghi rõ |
| R53 | CPU saturation | Triage không auto-kết luận injection |
| R54 | Query result pagination | Bounded result size |
| R55 | Redis/cache patterns | Không vô tình dùng regex ở key scans quá rộng |
| R56 | Dependency upgrade | CI regression chạy trên runtime tương thích |
| R57 | Temporary worker files | Cleanup và scope phù hợp |
| R58 | Error middleware | Không lộ regex source nhạy cảm/input |
| R59 | Metrics cardinality | Labels không theo raw input |
| R60 | Incident drill | Triage, isolate và rollback được thực hành |

Các dòng “expected within budget” cần **budget được đo/duyệt** theo kiến trúc, không phải một số ms được sao chép từ tài liệu. Dùng environment isolated để kiểm tra patterns có rủi ro.

## 44. Case study: API kiểm tra tên tài liệu trong SaaS đa tenant

Một dịch vụ SaaS cho tenant A/B tải lên tài liệu. Trước khi tạo job preview, backend xác minh filename bằng regex.

### 44.1. Thiết kế cũ

```javascript
// MẪU KHÔNG NÊN DÙNG trong production.
const NAME_REGEX = /^([A-Za-z0-9 _-]+)+\.txt$/;

app.post("/api/documents", async (req, res) => {
  if (!NAME_REGEX.test(req.body.filename)) {
    return res.status(400).json({ error: "Invalid filename" });
  }
  // tiếp tục upload...
});
```

Vấn đề:

1. Nhóm có repetition và một `+` ngoài tạo nhiều cách chia chuỗi đối với input thích hợp.
2. Không kiểm type; object/null có thể gây coercion hoặc exception tùy code path.
3. Không giới hạn input length.
4. Matching đồng bộ trong HTTP event loop.
5. Input near-miss có thể tạo nhiều backtracking attempts.
6. Một request tenant A có thể làm các requests tenant B chậm trên process chung.
7. Không có benchmark ở maximum accepted length.
8. Upload body size/quota không được nêu.
9. Kết quả validation không chứng minh filename path/ownership safe.
10. Nếu có error logger raw input, còn có privacy/log injection rủi ro.

**Một dữ liệu filename không chứa lệnh shell hay SQL vẫn có thể gây DoS** khi đi vào regex này.

### 44.2. Định nghĩa grammar cần bảo vệ

Giả sử business thật sự chỉ cho:

- Tên ASCII gồm chữ/số/khoảng trắng/dấu gạch dưới/gạch ngang.
- Phần mở rộng `.txt`.
- Phần tên từ 1 đến 64 ký tự.
- Không có đường dẫn hoặc path separator.
- Tổng độ dài theo byte nằm trong contract.

Từ grammar này có thể tạo pattern ít ambiguity hơn:

```javascript
const FILE_NAME = /^[A-Za-z0-9 _-]{1,64}\.txt$/;

function validateFileName(value) {
  if (typeof value !== "string") return false;
  if (value.length < 5 || value.length > 68) return false;
  if (Buffer.byteLength(value, "utf8") > 68) return false;
  return FILE_NAME.test(value);
}
```

**Ràng buộc chính xác:** Trong pattern và caps minh họa, extension `.txt` dài 4 ký tự, nên tổng tối đa 68. Kiểm giới hạn tối thiểu `5` cho một ký tự tên + extension. Đây là grammar **ví dụ do sản phẩm giả định**, không phải quy tắc filename toàn cầu.

Đối với filenames Unicode hợp lệ của sản phẩm thật, cần thay grammar và tests theo business schema; không dùng ví dụ ASCII này làm thay thế mặc định.

### 44.3. Security properties độc lập

Kể cả validator mới an toàn hơn, server vẫn phải:

- Không nhận raw filesystem path từ client.
- Chỉ lưu upload trong namespace có quyền của tenant.
- Không cho file overwrite hoặc path traversal qua những trường khác.
- Dùng content type/file format validation riêng.
- Kiểm authentication và authorize upload action.
- Có body size/total bytes quota trước xử lý.
- Giới hạn jobs và previews theo tenant.
- Không phản chiếu filename vào HTML/CSV/log sai context.
- Sử dụng static tool/argv nếu background converter chạy OS commands.

**ReDoS mitigation không thay các phòng vệ injection/authorization khác.** Nó tập trung vào giới hạn CPU và correctness của quá trình regex matching.

### 44.4. Test sau sửa

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("filename validation semantics and boundaries", () => {
  assert.equal(validateFileName("report.txt"), true);
  assert.equal(validateFileName("A_1-2.txt"), true);
  assert.equal(validateFileName("bad/path.txt"), false);
  assert.equal(validateFileName("report.pdf"), false);
  assert.equal(validateFileName("x".repeat(64) + ".txt"), true);
  assert.equal(validateFileName("x".repeat(65) + ".txt"), false);
  assert.equal(validateFileName("x".repeat(30) + "!.txt"), false);
  assert.equal(validateFileName(null), false);
  assert.equal(validateFileName({ filename: "report.txt" }), false);
});
```

Thêm:

- Bounded property-based tests cho những ký tự nằm/không nằm trong grammar.
- Test worst-case accepted length trên engine/runtime production-compatible.
- Test near-miss với suffix bất hợp lệ trong worker test nếu cần so pattern cũ/mới.
- Test ingestion limits trước khi tới validator.
- Test request của tenant A không ảnh hưởng mức SLO định nghĩa cho B khi nằm trong quota.
- Test backend validation không được bypass qua queue/import hoặc alternative route.

### 44.5. Quan sát sau release

Theo dõi:

```text
operationId: documents.filename.validate
patternId: filename-v2
inputLength bucket: 0-16 / 17-32 / 33-64 / >64
result: accepted / rejected_by_schema / rejected_by_regex
durationMs: histogram
eventLoopDelayMs: service metric
workerTimeoutCount: near zero
```

Không log tên tệp cá nhân thô vào metrics. Đặc biệt nếu tên file chứa project secrets hoặc tài liệu riêng, **độ dài/bucket/trạng thái là đủ cho điều tra xu hướng ban đầu**.

## 45. Case study mở rộng: tenant cho phép custom regex search

Một yêu cầu khác: tenant admin muốn tạo rule `pattern` để lọc tên tài liệu.

Nếu chỉ chạy `new RegExp(req.body.pattern)` rồi áp vào mọi record của tenant trong request thread, hệ thống gặp:

- Quyền điều khiển query structure.
- Khả năng chọn pattern backtracking đắt.
- Không giới hạn số records.
- Không giới hạn regex compile cache/memory.
- Không có cancellation sau khi HTTP client disconnect.
- Worker dùng tài nguyên chung giữa tenants.
- Saved pattern có thể được scheduled job chạy lại.
- Rule update/disable và audit không rõ ràng.

Thiết kế tốt hơn có thể là:

```text
Tenant admin action
  -> authorize rule.create
  -> validate allowed regex syntax/flags and pattern bytes
  -> compile with supported bounded engine / reject unsupported constructs
  -> persist rule with owner/tenant/version/expiry
  -> execute only in scoped worker/job on authorized dataset
  -> bound row count, input bytes, CPU, execution time and concurrency
  -> safe result DTO and cancellation/cleanup
```

Nếu chuyển sang RE2-style engine, cần test những constructs bị từ chối; **không silent fallback sang JavaScript/Python backtracking engine** khi thấy unsupported feature. Fallback như vậy có thể tái tạo đúng rủi ro mà migration dự định loại bỏ.

## 46. Runbook khi nghi có ReDoS

**Bước 1 — Xác minh tín hiệu.** Xem event-loop delay, CPU, p99 latency, timeout và operation/pattern ID; phân biệt một event bất thường với sự cố thật.

**Bước 2 — Khoanh vùng.** Endpoint, middleware, import worker, parser dependency, custom regex rule hay scheduled job?

**Bước 3 — Xác định engine.** Phiên bản Node/V8, Python, Java, PCRE, RE2 hoặc wrapper; matcher mode và flags.

**Bước 4 — Kiểm tra input policy.** Những input nào được phép, cap bao nhiêu, validation trước regex hay sau regex, có decode/normalize làm tăng size không?

**Bước 5 — Xác nhận request reachability.** Caller có thể tác động data và kích hoạt regex qua API/queue/DB/third-party hay không?

**Bước 6 — Kiểm tra output/data leakage riêng.** ReDoS là availability issue, nhưng lỗi stack/log có thể làm lộ input hoặc internals.

**Bước 7 — Giảm thiểu an toàn.** Tạm disable feature/rule có rủi ro, chặn quá dài, giảm concurrency, isolate worker; không chỉ tăng timeout.

**Bước 8 — Phân tích pattern.** Dùng static analyzer và code review trước. Nếu cần dynamic evidence, chỉ chạy probes nhỏ trong test process cô lập.

**Bước 9 — Sửa root cause.** Rewrite pattern, parser thay thế, linear-time engine, hard caps và runtime budgets.

**Bước 10 — Kiểm thử hồi quy.** Positive/negative semantics, Unicode, near-miss, worker cleanup, API job state và multi-tenant budgets.

**Bước 11 — Quan sát release.** Metrics giảm, error rate bình thường, không có silent fallback sang vulnerable pattern.

**Bước 12 — Ghi nhận.** Tài liệu hóa risk, engine/version, test bounds, quyết định thiết kế và owner. Không đưa input có PII vào tickets hoặc APM.

**Không dùng production như một phòng thí nghiệm ReDoS.** Nếu suspected exploit đang tác động dịch vụ thật, việc ưu tiên là **giảm phạm vi ảnh hưởng và phục hồi** theo incident process, không tăng kích thước probe để minh họa.

## 47. Checklist release gate cho ReDoS tests

Một thay đổi liên quan regex hoặc validator nên có:

1. Pattern được versioned và owner rõ.
2. Xác định đầu vào nào chưa tin cậy và đường đi tới regex.
3. Engine, version, flags và match API được ghi rõ.
4. Đã review nested quantifiers, overlapping branches, optional repetitions và backreferences.
5. Có input type/byte/code-unit caps **trước matching**.
6. Dynamic pattern/flags bị cấm hoặc có capability policy riêng.
7. Có allowed pattern DSL/grammar thay vì raw arbitrary source khi phù hợp.
8. Đã xem có thể thay bằng parser, literal compare hoặc state machine không.
9. Unit tests positive/negative, max length và invalid types PASS.
10. Near-miss tests chạy với hard cap và isolated timeout, không gây treo.
11. Semantics không bị thay bất ngờ khi sửa anchors, Unicode hoặc global flags.
12. Không dùng `Promise.race` như cách kill synchronous JS regex.
13. Python/Java worker tests không dựa vào thread interrupt như hard kill.
14. Worker/subprocess termination và cleanup có test.
15. Outer CI timeout/resource quotas có hiệu lực.
16. No production credentials/data được dùng trong benchmark.
17. Regex của dependencies quan trọng có static analysis/regression coverage.
18. Có kiểm total workload nếu một request match nhiều rows/files.
19. Có per-tenant rate, concurrency và job budgets.
20. Không dùng `RegExp` dynamic compile lặp lại theo input không giới hạn.
21. Có test request cancellation/timeout không bỏ lại orphan worker.
22. Có test API error không tiết lộ pattern source/PII.
23. Telemetry theo safe pattern ID, size bucket, latency và outcome.
24. Logs/metrics không chứa raw input hoặc unbounded user labels.
25. Triage guide phân biệt load/GC/dependency regression với ReDoS.
26. Có acceptance budget/engine test environment ghi rõ.
27. Performance assertions được hiệu chỉnh và tránh flaky thresholds.
28. Bất kỳ fallback engine nào cũng có security review.
29. Có regression test cho saved patterns và queue/second-order inputs.
30. Có remediation owner và rollout/rollback plan.

## 48. Những ngộ nhận phổ biến

| Ngộ nhận | Thực tế |
| --- | --- |
| “Regex hợp lệ về cú pháp thì chắc chạy nhanh” | Syntactic validity khác complexity |
| “Chỉ user-provided regex mới gây ReDoS” | Pattern fixed cũng có thể catastrophic |
| “Escape input là đủ” | Literal escaping không chữa vulnerable fixed pattern |
| “Bỏ ký tự đặc biệt khỏi input sẽ chữa mọi ReDoS” | Near-miss chỉ cần ký tự bình thường |
| “Regex có `+` hoặc `*` đều nguy hiểm” | Cần xét ambiguity/engine/match mode |
| “Mọi regex backtracking đều hàm mũ” | Có linear/polynomial/exponential behaviors |
| “Tôi gửi 1 input không treo, vậy pattern an toàn” | Cần near-miss và input coverage |
| “Một alert từ static tool chứng minh bị khai thác” | Heuristic không chứng minh exploit/reachability |
| “Không có static warning nghĩa an toàn tuyệt đối” | Scanner có giới hạn và dynamic paths |
| “`Promise.race` sẽ ngắt được `RegExp.test`” | Đồng bộ match có thể block event loop và timer |
| “HTTP timeout làm child/worker chắc chắn dừng” | Cần cancellation/termination thực tế |
| “Thread timeout luôn ngắt Java/Python regex” | Timeout chờ không nhất thiết ngắt matching |
| “RE2-style engine giải quyết mọi DoS” | Còn input size, compilation, concurrency, output volume |
| “Một số ms đo trên CI suy ra Big-O” | Timing phụ thuộc warmup, GC, environment |
| “Giới hạn input sau regex cũng đủ” | Guard phải chạy trước expensive work |
| “Có rate limit nên một request chậm không sao” | Một request có thể chiếm event loop lâu |
| “Sửa regex chỉ cần test performance” | Còn semantic correctness, Unicode, anchors |
| “Regex chỉ chạy ở browser nên server không bị ảnh hưởng” | Có thể chặn UI hoặc đồng bộ ở backend paths khác |
| “Tenant admin có thể đặt mọi regex vì là admin” | Admin vẫn cần resource/capability budgets |
| “Saved pattern trong DB là trusted” | Second-order input vẫn có thể gây ReDoS |
| “Đã chuyển sang worker nên không cần sửa pattern” | Worker isolation giảm tác động, không chữa chi phí |
| “HTTP 400 chứng minh không có ReDoS” | Validator có thể chiếm CPU trước khi trả lỗi |
| “Chỉ đo average latency là đủ” | Spike/p99/event-loop delay thường quan trọng hơn |
| “Fuzz càng nhiều càng tốt bất kể môi trường” | Unbounded fuzz có thể gây DoS ngay trong CI |
| “Một regex nhanh hơn nhưng khác kết quả là okay” | Có thể vi phạm business/security grammar |

## 49. Bài thực hành tự đánh giá

Một đội phát triển có đoạn code:

```javascript
const IDENTIFIER = /^([A-Za-z0-9_-]+)+$/;

function verifyIdentifier(input) {
  return IDENTIFIER.test(input);
}
```

Đội thấy API vẫn trả 200 với các IDs bình thường nên đánh giá là an toàn.

### Yêu cầu

1. Giải thích vì sao **nested repetition** có thể gây ambiguity.
2. Phân biệt một input full-match với một near-miss input.
3. Nêu những giới hạn cần có **trước** regex.
4. Đề xuất pattern đơn giản hơn nếu business chỉ cho chữ/số/`_`/`-`.
5. Thiết kế một test harness bounded, isolated và có outer deadline.
6. Nêu vì sao `Promise.race` không đủ dừng `RegExp.test` trên main thread.
7. Nêu ba positive/negative semantics tests sau sửa.
8. Đề xuất metrics/alerts bảo vệ privacy.
9. Giải thích vì sao tenant authorization và file/path safety là chuyện độc lập.
10. Nêu cách đánh giá một dependency sử dụng regex tương tự.

### Gợi ý đáp án

- Dạng `([class]+)+` lặp nested trên cùng class nên có nhiều cách chia input.
- Near-miss có thể là run ký tự được phép rồi kết thúc bằng một ký tự không được phép; test **rất ngắn** trong worker.
- Kiểm `typeof`, input length, byte size và business schema trước matching.
- Nếu grammar là một chuỗi từ 1 đến 64 ký tự thuộc class, pattern đơn giản có thể là `^[A-Za-z0-9_-]{1,64}$`.
- Harness dùng worker/subprocess với maximum input size, per-probe deadline, outer CI timeout, no production calls.
- JS main event loop đồng bộ có thể bị block, làm timer của `Promise.race` không chạy.
- Assert accepted values, rejected values và boundary length/Unicode behavior theo contract.
- Metrics: pattern ID, latency histogram, size buckets, worker timeout, không raw input.
- Authorization kiểm **ai được truy cập object/job**; regex chỉ kiểm cú pháp/cost một chuỗi.
- Dependency audit cần xác định engine, version, reachable source và test với bounded fixtures.

## 50. Ghi nhớ

**ReDoS test** là kiểm thử cả **tính đúng đắn của regex** lẫn **giới hạn tài nguyên** khi regex gặp đầu vào không tin cậy. Cần phân biệt **Regex Injection** (client ảnh hưởng cú pháp pattern) với **ReDoS** (matching hoặc regex-based workflow có chi phí quá cao). Pattern cố định vẫn có thể vulnerable.

Một quy trình bền vững:

```text
Untrusted input / saved data
  -> authenticate + authorize action/tenant
  -> parse/normalize theo schema
  -> hard size/type/work limits trước regex
  -> approved pattern/engine/flags
  -> bounded isolated execution khi cần
  -> correct match result hoặc controlled timeout
  -> no orphan worker / no cross-tenant resource starvation
  -> safe telemetry + regression tests
```

**Không chạy chuỗi cực dài lên regex nghi ngờ catastrophic trong main thread hoặc production**. Dùng static/code analysis để xác định cấu trúc, benchmark rất nhỏ trong môi trường cô lập có kill/timeout, và ưu tiên **sửa grammar/pattern, dùng parser hoặc linear-time engine** nếu phù hợp.

Một `HTTP 400` không chứng minh matching nhanh, một `Promise.race` không chắc dừng synchronous regex, và `regex escaping` không chữa mọi pattern mơ hồ. Kiểm thử tốt phải chứng minh **input bị giới hạn trước khi match**, **kết quả đúng**, **chi phí có ngưỡng**, **worker thực sự được dọn**, và **một tenant không thể dùng regex để chiếm tài nguyên chung vượt policy**.

Mục tiêu của phòng chống injection và ReDoS không chỉ là từ chối những chuỗi “trông nguy hiểm”, mà là bảo đảm **dữ liệu không bao giờ trở thành cú pháp không được phép, và không thể bắt dịch vụ tiêu tốn tài nguyên vô hạn chỉ để giải thích dữ liệu đó**.





