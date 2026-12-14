# Tái sử dụng bản tóm tắt phương thức và kết quả của phần không đổi

## 1. Tại sao phân tích lại toàn bộ chương trình sau mỗi thay đổi là lãng phí?

Hãy hình dung một dự án Java có hàng nghìn phương thức. Khi lập trình viên thay đúng một câu lệnh trong `UserRepository.findById`, IDE hoặc CI cần phản hồi nhanh nhưng vẫn phải phát hiện được lỗi mới. Cách đơn giản là **xây lại tất cả đồ thị và phân tích lại mọi phương thức**; cách này có thể đúng về mặt bao phủ nhưng tốn tài nguyên khi thay đổi rất nhỏ.

Mặt khác, **chỉ phân tích lại đúng phương thức vừa sửa** cũng không đủ. Phương thức ấy có thể đổi kiểu giá trị trả về, trạng thái null, luồng taint, hiệu ứng trên heap hoặc ngoại lệ. Các caller đã được phân tích trước đó có thể dựa vào kết luận cũ:

```text
HTTP Controller
       |
       v
 UserService.load()
       |
       v
 UserRepository.findById()  <- chỉ method này thay đổi
       |
       v
 Database / cache
```

Ví dụ `findById` trước đây luôn trả một `User` khác `null` trên đường hoàn thành bình thường; bản sửa có thể trả `null` nếu không tìm thấy. Nếu công cụ tái sử dụng kết quả “non-null” cũ của `UserService.load`, nó có nguy cơ bỏ sót `NullPointerException` trong controller.

Vấn đề tối ưu không chỉ là **“cache được bao nhiêu?”**, mà là:

> Có thể tái sử dụng **kết quả nào**, trong **điều kiện nào**, và phải tính lại **những nơi phụ thuộc nào** khi điều kiện ấy thay đổi?

Bài **“Tái sử dụng bản tóm tắt phương thức và kết quả của phần không đổi”** thuộc chương **Tối ưu phân tích**, học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Học phần xây nền tảng về phân tích tĩnh mã nguồn và bytecode Java, CFG, luồng dữ liệu, diễn giải trừu tượng, quy tắc phát hiện lỗi và rủi ro bảo mật, đọc cảnh báo/false positive và tích hợp công cụ vào IDE, build, CI. Ở đây, trọng tâm là **incremental static analysis** và **summary reuse**, đặc biệt khi ứng dụng lớn hoặc phân tích liên thủ tục có chi phí cao.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **kết quả phân tích nội bộ phương thức**, **bản tóm tắt phương thức (method summary)**, **cache kết quả tại call site** và **finding/report cache**.
2. Biểu diễn summary như một quan hệ trên trạng thái trừu tượng, không chỉ “giá trị return”.
3. Giải thích việc summary của callee thay đổi ảnh hưởng caller, caller của caller và các thành phần liên quan qua **dependency graph**.
4. Thiết kế thuật toán cập nhật dựa trên **worklist**, **dirty set**, **reverse dependency edges** và **fixed point/SCC**.
5. Chọn cache key và điều kiện invalidation tính tới IR, JDK, classpath, annotation, rule set, framework model, context và phiên bản analyzer.
6. Phân biệt **thay đổi văn bản** với **thay đổi ngữ nghĩa summary**, để tránh tính lại thừa mà không bỏ sót lỗi.
7. Phân tích các nguy cơ **stale summary**, false positive/false negative và so sánh kết quả incremental với full scan.
8. Đo tốc độ và chất lượng bằng số liệu kiểm chứng, không nhầm “cache hit cao” với “phân tích đáng tin cậy”.

## 2. Bốn tầng kết quả có thể tái sử dụng

Trong một analyzer Java, “kết quả” có nhiều nghĩa:

| Tầng | Ví dụ | Phụ thuộc chính | Tái sử dụng khi nào? |
| --- | --- | --- | --- |
| **Parsing/IR** | AST, bytecode IR, CFG của method | Source/bytecode, phiên bản parser, cấu hình ngôn ngữ | Nội dung và cách diễn giải method không đổi |
| **Local abstract analysis** | Nullness tại từng basic block, reaching definitions | CFG, initial facts, abstract domain, transfer functions | Đầu vào trừu tượng và mô hình liên quan không đổi |
| **Method summary** | Quan hệ input → return/heap/exception/taint | Body, callee summaries, context, contracts, library model | Mọi dependency của summary còn hợp lệ |
| **Findings/report** | Rule ID, vị trí, trace, severity | Analysis result, rule configuration, source mapping | Finding vẫn liên quan tới code/ruleset và phạm vi hiện tại |

Đừng gộp các tầng này thành một cache duy nhất. Một method có **CFG không đổi** nhưng summary thay đổi vì **callee** đổi. Một method có summary không đổi nhưng **line number thay đổi** vì thêm comment ở phía trên, khiến report cần định vị lại.

### Thứ tự khái niệm

```text
Source / .class / dependencies
                |
                v
         Parse / resolve
                |
                v
             IR / CFG
                |
                v
    Local abstract transfer
                |
                v
  Interprocedural method summary
                |
                v
    Rule evaluation / findings
                |
                v
       Report and locations
```

Một pipeline thực tế có thể đan xen các bước hoặc dùng engine phân tích khác; sơ đồ chỉ làm rõ **những loại phụ thuộc cần xét**.

## 3. Bản tóm tắt phương thức là gì?

Giả sử ta có:

```java
static String identity(String input) {
    return input;
}

static String defaultName(String input) {
    return input == null ? "anonymous" : input;
}
```

Để kiểm tra nullness ở các caller, công cụ không nhất thiết mở lại CFG của hai method mỗi khi có lời gọi. Nó có thể giữ **summary**:

```text
identity:
  return-nullness = nullness(argument[0])

defaultName:
  return-nullness = NON_NULL
  normal completion assumed
```

Chú ý sự khác biệt:

- `identity` có **summary quan hệ**: output phụ thuộc input.
- `defaultName` có summary hằng theo thuộc tính đang xét: giá trị trả về khác null trên đường hoàn thành bình thường.

Nếu một analyzer chỉ lưu “`identity` có thể trả null” mà không lưu mối quan hệ đầu vào/đầu ra, nó có thể tạo false positive tại caller truyền chuỗi chắc chắn khác null. Một summary chính xác hơn **chuyên biệt theo tham số hoặc ngữ cảnh gọi** có thể giữ quan hệ đó.

### Summary không cần mô phỏng mọi chi tiết runtime

Một rule nullness chỉ cần thuộc tính về null và một số hiệu ứng. Một rule bảo mật có thể cần taint source-to-sink. Một rule resource ownership có thể cần trạng thái open/closed và ownership transfer.

Vì vậy, “summary của phương thức” **không phải một định dạng cố định cho mọi tool**. Nó là sự cô đọng **đúng phần ngữ nghĩa mà phép phân tích cần**.

## 4. Mô hình hình thức đơn giản của method summary

Với phương thức `m`, ta có thể biểu diễn:

```text
S_m :
    (AbstractArguments, AbstractHeap, AbstractEnvironment, Context)
       ->
    (AbstractReturn, AbstractHeapAfter,
     PossibleExceptions, OtherEffects)
```

Trong một miền phân tích khác, summary có thể là **quan hệ** giữa trạng thái trước và sau:

\[
S_m \subseteq D_{\mathrm{in}} \times D_{\mathrm{out}}
\]

Trong đó `D` là **miền trừu tượng** mô tả những thuộc tính liên quan, không nhất thiết là toàn bộ trạng thái JVM cụ thể.

Ví dụ miền sản phẩm cho một rule:

```text
AbstractValue = (Nullness, Taint, PointsTo)

Nullness:
  BOTTOM, NON_NULL, NULL, MAYBE_NULL

Taint:
  CLEAN, TAINTED, UNKNOWN

PointsTo:
  tập vị trí heap trừu tượng có thể trỏ tới
```

Đây chỉ là mô hình minh họa; một analyzer có thể dùng các miền lattice và quy tắc join khác. Không được coi `UNKNOWN` là đồng nghĩa `CLEAN` hoặc coi `MAYBE_NULL` như runtime chắc chắn null.

### Summary cần bao gồm tác dụng phụ khi phân tích đòi hỏi

```java
static void clear(java.util.List<String> names) {
    names.clear();
}
```

Nếu summary chỉ ghi “method trả `void`”, caller có thể không biết `names` đã bị sửa qua **shared object**. Summary phù hợp cho heap analysis cần nêu hiệu ứng như:

```text
clear(arg0):
  arg0.collectionContents := EMPTY
  return: void
  affected heap object(s): pointsTo(arg0)
```

Trong một phân tích chỉ theo dõi độ dài list, đây có thể là phép chuyển về 0. Trong một phân tích tổng quát, cần mô hình cả các điều kiện, alias, ngoại lệ và tính bất biến của collection. Nếu `names` là unmodifiable list, `clear()` có thể ném ngoại lệ, nên summary “luôn rỗng sau lời gọi” **không đúng cho mọi implementation**.

## 5. Tại sao summary giúp giảm chi phí liên thủ tục?

Không dùng summary:

```text
caller A -> parseId -> normalize -> validate
caller B -> parseId -> normalize -> validate
caller C -> parseId -> normalize -> validate
```

Nếu `parseId` được gọi từ 500 nơi, một analyzer ngây thơ có thể phân tích lại chuỗi callee cho từng nơi. Nếu chi phí phân tích trực tiếp một callee là `C`, có `k` caller và mọi lần phân tích thật sự độc lập, chi phí có thể tiến tới `k × C`.

Dùng summary:

```text
             [summary(parseId)]
               /    |    \
              v     v     v
          caller A  B     C
```

Thời gian có thể giảm khi chi phí lập summary một lần và **áp dụng summary** tại call site nhỏ hơn phân tích lại body. Nhưng mức giảm **không mặc nhiên tuyến tính** vì:

- Tạo summary có thể tốn kém.
- Context-sensitive analysis cần nhiều summary theo ngữ cảnh.
- Dynamic dispatch có nhiều target.
- Recursive SCC cần lặp tới fixed point.
- Heap/alias effects làm summary lớn.
- Lưu, tra và invalidation cache cũng có chi phí.

Tối ưu hiệu quả là **tái sử dụng khi an toàn và rẻ hơn tính lại**, không phải cache mọi trạng thái không giới hạn.

## 6. Summary quan hệ khác một kết quả cố định tại call site

Xét:

```java
static String passthrough(String input) {
    return input;
}

static int example() {
    String a = passthrough("ready");
    String b = passthrough(null);
    return a.length(); // Không có NPE từ a trong đoạn này.
}
```

Một summary chung hợp lý:

```text
S_passthrough(x): result = x
```

Áp dụng tại hai call sites:

```text
S_passthrough(NON_NULL) = NON_NULL
S_passthrough(NULL)     = NULL
```

Vì thế `a` khác null dù `b` có thể null. Nếu chỉ giữ cache “return = MAYBE_NULL” không gắn với input, checker có thể báo NPE sai ở `a.length()`. Điều này liên hệ đến **context sensitivity** và **summary parameterization**.

### Hai dạng cache nên phân biệt

1. **Summary theo method:** một quan hệ có thể áp dụng cho nhiều caller.
2. **Kết quả áp dụng summary theo call context:** kết quả cụ thể với receiver, arguments và heap abstraction của lần gọi.

Một summary chung vẫn đúng nhưng có thể kém chính xác; cache theo context tăng precision nhưng tăng số mục cần lưu và invalidation.

## 7. Ví dụ nullness: thay đổi một callee làm caller trở nên nguy hiểm

Phiên bản ban đầu:

```java
static String displayName(String id) {
    if (id == null) {
        return "guest";
    }
    return id;
}

static int printLength(String id) {
    return displayName(id).length();
}
```

Với hai method trên, trên đường hoàn thành bình thường `displayName` trả khác `null`. Một nullness summary có thể là:

```text
summary_v1(displayName):
    return = NON_NULL
```

Sau refactor:

```java
static String displayName(String id) {
    return id; // Từ nay null được chuyển tiếp nguyên trạng.
}
```

Summary đúng bây giờ:

```text
summary_v2(displayName):
    return-nullness = nullness(argument[0])
```

Nếu `printLength` dùng cache `NON_NULL` cũ, analyzer có thể **bỏ sót NPE** khi `id == null`. Điều quan trọng là source của `printLength` **không hề sửa**, nhưng kết quả phân tích của nó **phụ thuộc summary của `displayName`**.

### Đường invalidation

```text
displayName changed
       |
       v
recompute summary(displayName)
       |
       | summary changed
       v
invalidate callers: printLength
       |
       v
re-evaluate nullness at call site / length()
```

Không nên dùng quy tắc “chỉ quét file thay đổi” cho các rule liên thủ tục nếu nó bỏ qua caller phụ thuộc ngữ nghĩa đã đổi.

## 8. Ví dụ taint: cache cũ có thể che một nguy cơ bảo mật

Xét một helper được thiết kế trả giá trị đã chuẩn hóa. Một phiên bản có policy **giới hạn input bằng allowlist**:

```java
static String allowedMode(String mode) {
    if ("summary".equals(mode)) return "summary";
    if ("daily".equals(mode)) return "daily";
    throw new IllegalArgumentException("Unsupported mode");
}
```

Summary cho thuộc tính “giá trị thuộc tập hằng `{summary,daily}` trên đường hoàn thành bình thường” có thể mạnh:

```text
summary_v1(allowedMode):
    return ∈ {"summary", "daily"}
```

Một thay đổi không chủ ý:

```java
static String allowedMode(String mode) {
    return mode; // Không còn kiểm tra tập được phép.
}
```

Nếu caller dùng output để chọn một **thao tác nhạy cảm** với giả định đầu vào nằm trong allowlist, việc tái sử dụng summary cũ có thể làm **ẩn đường dữ liệu không tin cậy**.

Đây không có nghĩa một allowlist chung đủ cho mọi sink. Ví dụ SQL cần parameter binding cho giá trị, SSRF cần chính sách đích mạng, OS process cần kiểm soát executable/argv. **Taint/sanitizer summary luôn phụ thuộc loại thuộc tính và ngữ nghĩa sink**.

### Bài học về bảo mật

**Under-invalidation** (không làm bẩn đủ dependencies) đặc biệt nguy hiểm với security rule: một analyzer có thể bỏ sót đường source→sink mới mở ra sau khi sửa thư viện, wrapper, framework model hoặc cấu hình.

## 9. Đồ thị phụ thuộc: nền tảng của phân tích tăng dần

Một đồ thị lời gọi:

```text
Endpoint.handle()
       |
       v
Service.load() ------> Audit.record()
       |
       v
Repository.find()
       |
       v
Parser.decode()
```

Ta đặt cạnh **caller → callee**. Khi summary của `Parser.decode` đổi, cần tìm **những caller phụ thuộc vào nó**, đi **ngược chiều cạnh**:

```text
decode summary changes
          |
          v
Repository.find
          |
          v
Service.load
          |
          v
Endpoint.handle
```

Không phải mọi cạnh caller→callee đều dẫn đến **thay đổi summary của caller**. Có method gọi callee nhưng bỏ kết quả và không chịu hiệu ứng thuộc tính đang phân tích. Một engine chính xác có thể **tính lại caller**, so sánh summary cũ/mới rồi **chỉ lan truyền tiếp nếu summary thực sự khác**.

### Quan trọng: có nhiều loại dependency

| Dependency | Ví dụ | Hậu quả khi thay đổi |
| --- | --- | --- |
| Body/IR của chính method | Đổi lệnh `return` | Phải xem lại local result và summary |
| Callee summary | `load()` gọi `parse()` | Có thể đổi abstract state ở caller |
| Type hierarchy/call graph | Thêm implementation cho interface | Có thể xuất hiện target mới |
| Field/heap/alias model | Đổi một method ghi shared object | Có thể đổi thông tin ở nhiều caller |
| Annotation/contract | `@Nullable` đổi thành non-null | Có thể đổi giả định của checker |
| Library/framework model | Sanitizer summary, Spring entry points | Có thể đổi source/sink/call path |
| Rule/configuration | Bật rule NPE mới | Kết quả finding phải được đánh giá lại |
| Source position/report mapping | Chèn dòng mới trước method | Cần remap location dù summary giữ nguyên |

**Chỉ lưu call graph là chưa đủ** với một analyzer có kết quả phụ thuộc dữ liệu toàn cục hoặc object heap.

## 10. Hai chiều của một dependency graph

Nhiều thuật toán dễ nhầm chiều:

```text
Calls:
    A -> B
    A -> C
    B -> D
    C -> D

Meaning:
    A depends on summaries of B and C
    B depends on summary of D
    C depends on summary of D

Reverse dependencies:
    D -> {B, C}
    B -> {A}
    C -> {A}
```

Khi `D` đổi, danh sách cần cân nhắc theo **reverse dependencies** là `D, B, C, A`. Khi `B` đổi, không nhất thiết cần phân tích `C`; nhưng `A` có thể cần.

Một hệ thống cache nên lưu hoặc có thể xây được **reverse index**. Nếu chỉ có danh sách callee từ mỗi caller mà không có reverse index, vẫn tìm được caller bằng cách quét đồ thị, nhưng chi phí truy vấn invalidation sẽ cao hơn khi codebase lớn.

## 11. Những thành phần nào thật sự “không đổi”?

Câu trả lời không chỉ dựa vào `git diff` của file Java.

Một phương thức có thể **không đổi text** nhưng kết quả bị ảnh hưởng bởi:

- Callee đổi body hoặc summary.
- Một overload khác được compiler chọn do thay đổi type/dependency.
- Interface có thêm implementation, khiến tập target dynamic dispatch đổi.
- Superclass, generic bounds hoặc annotation contract đổi.
- Library JAR đổi version hoặc bị thay qua dependency resolution.
- Module path/classpath thay đổi.
- Analyzer rule, domain hoặc framework model nâng cấp.
- Generated source/bytecode được sinh khác dù input handwritten code không đổi.
- Entrypoint/reflection model, nguồn taint hoặc sanitizer model thay đổi.
- Những trạng thái phân tích toàn cục như points-to/call graph được tính lại khác.

**Không đổi trong source tree chưa chắc không đổi về mặt phân tích.** Phải xem **toàn bộ dependency footprint** của kết quả được cache.

### Ba mức “không đổi” khác nhau

1. **Không đổi văn bản:** file byte-for-byte giống.
2. **Không đổi IR/CFG:** có thể thay comment/format nhưng body ngữ nghĩa đã hạ xuống IR giống nhau.
3. **Không đổi summary của thuộc tính xét:** body khác nhưng tác động lên nullness/taint/heap theo mô hình giống nhau.

Mức 3 cho phép tái sử dụng caller sâu hơn mức 1, nhưng cần **thực sự tính/kiểm tra summary mới** thay vì chỉ đoán body thay đổi không quan trọng.

## 12. Tối ưu lớn: body đổi nhưng summary vẫn tương đương

Phiên bản A:

```java
static String normalize(String input) {
    return input == null ? "" : input.trim();
}
```

Phiên bản B:

```java
static String normalize(String input) {
    if (input == null) {
        return "";
    }
    return input.strip();
}
```

Về **nullness của giá trị trả về trên đường hoàn thành bình thường**, cả hai đều `NON_NULL`. Vì vậy:

```text
Summary_nullness(A) == Summary_nullness(B)
```

Nhưng:

- Về **nội dung chuỗi**, `trim()` và `strip()` có ngữ nghĩa khác nhau đối với một số khoảng trắng Unicode.
- Về **hành vi chính xác**, hai body **không hoàn toàn tương đương**.
- Về rule liên quan encoding, normalization hay input validation, summary có thể khác.

Một analyzer nullness có thể **không cần lan truyền invalidation lên mọi caller** nếu summary nullness thực sự giữ nguyên, trong khi analyzer kiểm tra tính đúng đắn chuỗi có thể cần. **Summary equality phải được xét theo property/rule**, không chỉ theo tên phương thức.

### Ý tưởng so sánh summary

```text
old = cachedSummary(method, domain, context)
new = recomputeSummary(method, domain, context)

if semanticallyEquivalent(old, new):
    avoid propagating summary change to dependent callers
else:
    mark affected callers dirty
```

Một so sánh byte-for-byte trên serialized summary có thể đủ cho một biểu diễn canonical, nhưng **không tự đảm bảo tương đương ngữ nghĩa** nếu biểu diễn chứa ID cấp phát, thứ tự không ổn định hoặc metadata không ảnh hưởng thuộc tính. Ngược lại, so sánh quá thô có thể bỏ sót khác biệt quan trọng.

## 13. Thuật toán worklist cho invalidation bảo thủ

Một cách an toàn về phạm vi (mang tính minh họa) là tính **bao đóng caller** từ tập phương thức thay đổi:

```text
Input:
    changedMethods
    reverseCallGraph: callee -> set of callers

dirty = changedMethods
queue = changedMethods

while queue not empty:
    m = queue.removeFirst()
    for caller in reverseCallGraph[m]:
        if caller not in dirty:
            dirty.add(caller)
            queue.addLast(caller)

return dirty
```

Nếu đồ thị có `V` phương thức, `E` cạnh và queue/set được tổ chức phù hợp, chi phí tìm tập bị ảnh hưởng là `O(|V_{\mathrm{affected}}| + |E_{\mathrm{visited}}|)` theo sơ đồ graph đã biết. Đây mới chỉ là **chi phí đánh dấu**, không phải chi phí phân tích lại.

Ưu điểm: không bỏ sót caller **trong đồ thị phụ thuộc đã xây**. Nhược điểm:

- Có thể làm bẩn quá rộng, kể cả caller không chịu ảnh hưởng summary.
- Không tự tính tới dependency khác ngoài call graph.
- Nếu call graph **bị thiếu target**, thuật toán vẫn bỏ sót caller cần thiết.
- Không tự xử lý đồng bộ thread, reflection hoặc global points-to nếu analyzer có phụ thuộc ấy.

Vì vậy, đây là **một thành phần của giải pháp**, không phải chứng minh toàn bộ incremental analyzer sound.

## 14. Thuật toán chỉ lan truyền khi summary thay đổi

Một chiến lược tinh hơn:

```text
1. Reparse/rebuild IR for changed methods.
2. Mark their local summaries invalid.
3. Recompute summaries in dependency-aware order.
4. For each recomputed summary:
     if relevant abstract result differs:
         enqueue dependent callers
     else:
         retain caller summaries (subject to other dependencies).
5. Repeat until no affected summary changes.
6. Re-evaluate findings/report locations that depend on changed
   local results, rules, source mapping or summaries.
```

Giả sử đồ thị:

```text
 D -> B -> A
  \-> C -/
```

Nếu source của `D` đổi nhưng **summary theo nullness không đổi**, ta có thể dừng propagation đối với **nullness của caller**. Tuy nhiên `D` vẫn phải được kiểm tra **rule cục bộ** và report location của nó, ngay cả khi summary không đổi.

### Cẩn trọng với summary “không đổi”

Một phương thức có thể giữ cùng return nullness nhưng sinh **warning mới bên trong**:

```java
static String alwaysNonNull(java.util.Map<String, String> data,
                            String key) {
    data.get(key).length();  // Có thể NPE.
    return "ok";             // Return vẫn NON_NULL nếu hoàn thành.
}
```

Summary `return = NON_NULL` không đủ để phát hiện warning trong body. Cần phân biệt **summary phục vụ caller** và **local findings**. Nếu summary theo exception effects cũng theo dõi NPE, summary liên quan có thể thay đổi; nếu không, caller không đổi nullness nhưng method vẫn phải quét cục bộ.

## 15. Call graph có chu kỳ: vì sao cần SCC và fixed point?

Java hỗ trợ đệ quy trực tiếp và gián tiếp:

```java
static boolean even(int n) {
    return n == 0 || odd(n - 1);
}

static boolean odd(int n) {
    return n != 0 && even(n - 1);
}
```

Đây là ví dụ về cấu trúc mutual recursion, không phải hàm an toàn cho mọi `int` đầu vào: với số âm hoặc trường hợp giảm không tiến về 0, lời gọi có thể tiếp diễn/stack overflow. Trên call graph, `even` và `odd` tạo **chu trình**.

Không thể luôn lập summary `even` một lần từ `odd` đã hoàn tất, rồi summary `odd` một lần từ `even` đã hoàn tất. Trong phân tích trừu tượng, ta thường tìm một **fixed point** bằng cách cập nhật cho tới khi trạng thái ổn định theo domain và transfer functions.

### Strongly connected components (SCC)

```text
    even() <------> odd()       [SCC #1]
       |
       v
    helper()                   [SCC #2]
```

Một analyzer có thể:

1. Tính SCC của call/dependency graph.
2. Xếp thứ tự các SCC trong đồ thị co rút (condensation DAG).
3. Giải fixed point bên trong SCC bị ảnh hưởng.
4. Truyền summary đã ổn định sang các SCC phụ thuộc.

Nếu một method trong SCC thay đổi, có thể phải **tính lại cả SCC** vì summary của các method phụ thuộc lẫn nhau. Tùy miền và thuật toán, có thể dùng worklist, widening/narrowing, iterative solving hoặc kỹ thuật tăng dần riêng.

**Không được** chỉ tính lại một node đệ quy một lượt rồi coi summary chắc chắn đã ổn định.

## 16. Thứ tự trên lattice và tính đơn điệu bảo vệ việc hội tụ

Phân tích dữ liệu trừu tượng thường dựa trên lattice/thứ tự thông tin. Với nullness đơn giản:

```text
         MAYBE_NULL
         /        \
       NULL      NON_NULL
         \        /
            ⊥
```

`\(\bot\)` đại diện trạng thái không khả thi/chưa có thông tin reachable tùy cách định nghĩa domain; `MAYBE_NULL` là join của `NULL` và `NON_NULL` trong miền minh họa.

Hàm chuyển hợp lý thường được thiết kế **monotonic** theo thứ tự trừu tượng:

\[
x \sqsubseteq y \Longrightarrow F(x)\sqsubseteq F(y)
\]

Khi các cập nhật theo chiều làm tăng thông tin bảo thủ (hoặc theo quy ước chiều ngược tương ứng) và miền hữu hạn chiều cao, thuật toán lặp có thể đạt fixed point. Với miền vô hạn chiều cao như intervals, analyzer có thể cần widening để bảo đảm hội tụ.

### Vì sao điều này quan trọng cho cache?

Nếu sau thay đổi ta gán thẳng summary mới vào graph mà **không giải lại fixed point** của các phụ thuộc đệ quy, kết quả có thể không còn là post-fixpoint bảo thủ. Khi đó warning có thể sai cả về false positive lẫn false negative.

Khi làm incremental analysis, **tái sử dụng phải đi kèm bất biến hội tụ và dependency correctness**, không chỉ map key.

## 17. Summary của heap, alias và field làm invalidation khó hơn

```java
final class Box {
    String value;
}

static void reset(Box box) {
    box.value = null;
}

static int read(Box box) {
    return box.value.length();
}
```

Nếu một caller làm:

```java
Box box = new Box();
box.value = "ready";
reset(box);
int n = read(box);
```

thì `reset` sửa cùng một heap object mà `read` sử dụng. Chỉ summary return value là không đủ. Một heap-aware summary có thể nói:

```text
reset(arg0):
    heap(pointsTo(arg0)).value := NULL
    return: void
```

Nếu `reset` đổi implementation để không sửa `box.value` nữa, một số cảnh báo ở caller có thể biến mất. Nếu analyzer tái sử dụng heap summary cũ, nó có thể **báo NPE thừa**; nếu ngược lại từ no-write thành write-null mà không invalidation, nó có thể **bỏ sót NPE thật**.

### Weak update và alias

Khi points-to analysis không chứng minh một field chỉ thuộc một object duy nhất, analyzer có thể dùng **weak update** (join trạng thái cũ và mới) thay vì **strong update** (ghi đè chắc chắn). Summary reuse phải bảo toàn các giả định points-to/alias. Thay đổi class hierarchy, allocation sites, escape analysis hoặc global points-to có thể khiến **summary của những method không sửa source** phải được tính lại.

## 18. Exceptional effects cũng là một phần hợp đồng

Một helper:

```java
static int parse(String input) {
    return Integer.parseInt(input);
}
```

Phương thức có thể ném `NumberFormatException` cho input không hợp lệ. Nếu đổi thành:

```java
static int parseOrZero(String input) {
    try {
        return Integer.parseInt(input);
    } catch (NumberFormatException ex) {
        return 0;
    }
}
```

thì summary về **giá trị trả về**, **exceptional exit** và **reachability của catch ở caller** có thể khác. Một tool kiểm tra swallowed exceptions, resource leaks hoặc exception-safe close cần biết những thay đổi này.

Một summary hữu ích có thể phân biệt:

```text
normal return:
    abstract value

exceptional exits:
    possible exception classes and abstract conditions

heap effects:
    modifications before throw or return
```

Đừng giả định callee không có side effect khi ném ngoại lệ: ví dụ nó có thể đã ghi một phần buffer hoặc thay field trước khi throw. Summary chỉ nói “có thể throw” mà bỏ hiệu ứng heap có thể không đủ cho rule cụ thể.

## 19. Cache key: không chỉ cần hash của source method

Một cache key chỉ gồm `hash(method text)` thường **không đủ**. Cùng body có thể được phân tích khác nhau khi:

- Cấu hình analyzer, domain, rule hoặc độ nhạy theo context khác.
- JDK/`--release`, API signatures hay classfile format khác.
- Classpath/module path và version của dependency khác.
- Generic/annotation contracts hoặc compiler-generated bytecode khác.
- Tập dynamic dispatch targets thay đổi.
- Summaries của callees hoặc framework model thay đổi.
- Phạm vi chương trình (module/source set/entry points) thay đổi.

Một thiết kế cache key gợi ý:

```text
CacheKey = hash(
    analyzerEngineVersion,
    abstractDomainAndSemanticsVersion,
    toolConfiguration,
    languageAndTargetVersion,
    methodIRFingerprint,
    typeAndCallGraphAssumptions,
    relevantDependencySummaryVersions,
    callContextDescriptor,
    externalFrameworkModelVersion
)
```

Đây là **schema khái niệm**, không phải cấu hình có sẵn của SpotBugs, PMD, Error Prone, Sonar hay một công cụ cụ thể.

### Cache key và dependency graph có thể chia trách nhiệm

Không nhất thiết nhét mọi summary phụ thuộc vào chuỗi key ngay từ đầu. Một hệ thống có thể:

1. Dùng cache key xác định local IR và configuration.
2. Lưu danh sách **dependency fingerprints** bên cạnh summary.
3. Khi load, xác minh mọi dependency còn version/effective semantics tương ứng.
4. Nếu một dependency thay đổi, đánh dấu mục cache không còn hợp lệ và đưa vào worklist.

Điều quan trọng là **tính đầy đủ của kiểm tra hợp lệ**, không phải một cấu trúc key bắt buộc.

## 20. Hash nội dung, mtime và thay đổi không ảnh hưởng ngữ nghĩa

Ba cách phát hiện thay đổi:

| Tín hiệu | Ưu điểm | Rủi ro |
| --- | --- | --- |
| File modification time | Nhanh, dễ thu | Timestamp có thể không đáng tin trên cache, checkout, copy |
| Hash nội dung source/bytecode | Phát hiện thay đổi byte-for-byte | Comment/format có thể làm miss dù semantics giữ nguyên |
| Hash IR/summary chuẩn hóa | Có thể tái sử dụng nhiều hơn | Cần chứng minh canonicalization không bỏ chi tiết quan trọng |

Một CI có thể checkout cùng commit nhưng timestamps khác; nếu key chỉ dựa vào mtime, cache miss không cần thiết. Ngược lại, nếu timestamp không đổi dù artifact bị thay thế do copy/cache, dùng mtime để xác nhận cache hit có thể không an toàn.

**Lời khuyên:** với kết quả mang ý nghĩa soundness, ưu tiên **fingerprint nội dung và dependency provenance rõ ràng**, tránh coi timestamp là bằng chứng đủ.

### Không đồng nhất “hash ổn định” với “kết quả đúng”

Một hash tuyệt đối chính xác của method body vẫn không giúp nếu analyzer bỏ qua việc **library model đổi**. Cache correctness phụ thuộc các **input có ảnh hưởng đến kết quả**, không chỉ chất lượng hàm hash.

## 21. Classpath và dependency có thể buộc invalidation diện rộng

Giả sử method:

```java
static String load(Service service) {
    return service.get();
}
```

`Service` là interface từ dependency. Nếu nâng cấp library:

- Thêm implementation mới cho `Service`.
- Đổi hợp đồng nullness của `get()`.
- Đổi side effects hoặc exception specification.
- Đổi annotation được analyzer dùng làm summary.

thì summary của `load` có thể thay đổi **dù source của `load` vẫn y nguyên**.

### Các mức thay đổi dependency

| Thay đổi | Ảnh hưởng tiềm năng |
| --- | --- |
| Chỉ đổi comment trong dependency | Có thể không đổi bytecode/analysis semantics |
| Đổi thân method nhưng giữ API signature | Phải xem lại summary của method đó và caller |
| Đổi return/parameter type | Có thể đổi overload resolution và nhiều call sites |
| Đổi generic bounds/annotations | Có thể đổi type/nullness/taint analysis |
| Thêm class implement interface | Có thể đổi call graph/points-to |
| Đổi module exports/readability | Có thể đổi symbol resolution |
| Đổi JDK hoặc compiled classfile | Có thể đổi IR/model/parser compatibility |

Không đủ an toàn nếu chỉ hỏi “ABI có đổi không?”: **body thay đổi không đổi chữ ký vẫn có thể ảnh hưởng behavioral summary**, nhất là security và resource effects.

## 22. Rule configuration và findings cache phải invalidation riêng

Giả sử một phương thức có cùng IR và cùng nullness summary nhưng team **bật một rule mới** về exception handling. Mục cache summary nullness có thể vẫn dùng được, nhưng **danh sách findings** cần đánh giá theo rule mới.

Tương tự:

- Nâng severity không đổi runtime nhưng ảnh hưởng report/quality gate.
- Sửa suppression chỉ đổi việc hiển thị/đếm finding theo tool hỗ trợ.
- Thêm comment ở đầu file có thể đổi line mapping, không đổi method summary.
- Đổi excluded files khiến scope và chỉ số coverage thay đổi.
- Đổi framework source/sink model có thể làm kết quả taint thay đổi dù source/bytecode giống.

### Tách khóa tính toán với khóa trình bày

```text
AnalysisSummaryCacheKey:
  method IR + abstract domain + model + dependencies + context

FindingEvaluationKey:
  analysis state + rule ID/version/config + scope

ReportPresentationKey:
  finding identity + source mapping + display configuration
```

Phân tầng này cho phép tái sử dụng IR/summary khi chỉ đổi line numbers hoặc severity, đồng thời **không dùng report cũ sai vị trí**.

## 23. Cache theo ngữ cảnh gọi: chính xác hơn nhưng tốn bộ nhớ

Context-sensitive analysis có thể tạo:

```text
S_parse(context = caller A, arg = NON_NULL)
S_parse(context = caller B, arg = MAYBE_NULL)
```

Kết quả khác nhau giúp loại false positive. Nhưng nếu mỗi method có hàng trăm contexts, cache có thể rất lớn.

Một số hướng cân bằng:

1. **Summary quan hệ chung:** giữ input-output relationship; ít mục cache nhưng có thể phức tạp.
2. **Context abstraction:** gom những contexts tương đương theo thuộc tính cần kiểm tra.
3. **Demand-driven analysis:** chỉ tính những lời gọi/paths phục vụ rule hiện đang hỏi.
4. **Memoization theo abstract arguments:** hai lời gọi có abstract inputs như nhau có thể dùng kết quả chung nếu các giả định liên quan bằng nhau.
5. **Giới hạn context depth:** đánh đổi precision để kiểm soát thời gian/bộ nhớ.

Với một domain đa thuộc tính, hai contexts có cùng nullness nhưng khác taint **không tương đương** cho security rule. Một key gom quá thô có thể làm mất thông tin gây false negative.

## 24. Memoization khác invalidation như thế nào?

**Memoization:** trong cùng hoặc nhiều lần phân tích, nếu gặp lại cùng **bài toán trừu tượng** với input/model/dependencies tương đương, trả kết quả đã lưu.

**Invalidation:** khi điều kiện của bài toán đó thay đổi, đánh dấu kết quả cũ không còn dùng an toàn.

```text
Same question + same assumptions
          |
          v
    Cache hit allowed

Changed method / callee / model
          |
          v
    Invalidate or revalidate
          |
          v
 Recompute affected summaries
```

Một hệ thống có **hit rate cao** nhưng invalidation sai có thể nguy hiểm hơn hệ thống chậm nhưng phân tích đầy đủ. Hit rate đo hiệu quả dùng cache, **không đo độ đúng**.

## 25. Incremental analysis và open-world assumptions

Trong Java, tập lời gọi thực tế có thể bị ảnh hưởng bởi:

- Interface dispatch.
- Reflection qua `Class.forName`, `Method.invoke`.
- ServiceLoader/provider descriptors.
- Dependency injection/proxy.
- Plugin hoặc custom class loader.
- Framework entry points và callback.

Nếu analyzer xây call graph theo giả định **closed-world** (chỉ những classes đã thấy), cache summary phải ghi cùng giả định đó. Khi thêm plugin/JAR hoặc thay classpath, tập method targets có thể đổi lớn, dù không có mã nguồn ứng dụng nào sửa.

Nếu analyzer dùng mô hình **open-world** hoặc unknown target bảo thủ, summary có thể rộng hơn. Điều này có thể tạo false positive nhưng giúp tránh một số false negative từ class chưa có trong scope. **Cách xử lý phụ thuộc tool và rule**, không mặc định một lựa chọn là luôn tốt nhất.

### Ví dụ target mới

```java
interface Provider {
    String name();
}

static int length(Provider provider) {
    return provider.name().length();
}
```

Một provider ban đầu có thể luôn trả non-null. Sau khi dependency bổ sung provider khác có khả năng trả null, summary về lời gọi `provider.name()` cần xét tập target mới. Chỉ nhìn body của `length` và kết luận “không đổi” là thiếu dữ kiện.

## 26. Java lab độc lập: mô phỏng invalidation trên reverse call graph

Tạo file `IncrementalSummaryLab.java`. Ví dụ sau **biên dịch/chạy với JDK chuẩn, không cần thư viện ngoài**. Nó chỉ mô phỏng **đồ thị phụ thuộc và quyết định cần cập nhật cache**, không tự thực hiện static analysis thật:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Deque;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class IncrementalSummaryLab {
    private IncrementalSummaryLab() {}

    // Map: method -> những caller trực tiếp phụ thuộc summary của method.
    static Map<String, List<String>> reverseDependencies() {
        Map<String, List<String>> callers = new LinkedHashMap<>();
        callers.put("decode", Arrays.asList("repository", "audit"));
        callers.put("repository", Arrays.asList("service"));
        callers.put("audit", Arrays.asList("service"));
        callers.put("service", Arrays.asList("endpoint"));
        callers.put("endpoint", List.of());
        return callers;
    }

    // Thuật toán bảo thủ: đánh dấu changed và mọi caller transitively.
    static List<String> invalidateTransitive(
            String changed,
            Map<String, List<String>> callers) {

        Set<String> dirty = new LinkedHashSet<>();
        Deque<String> queue = new ArrayDeque<>();

        dirty.add(changed);
        queue.addLast(changed);

        while (!queue.isEmpty()) {
            String current = queue.removeFirst();
            for (String caller : callers.getOrDefault(
                    current, List.of())) {
                if (dirty.add(caller)) {
                    queue.addLast(caller);
                }
            }
        }
        return new ArrayList<>(dirty);
    }

    // Minh họa: chỉ đánh dấu caller nếu summary trừu tượng đổi.
    // Cần giả định không có dependency khác bị thay đổi.
    static List<String> affectedCallersOnSummaryChange(
            String method,
            String oldSummary,
            String newSummary,
            Map<String, List<String>> callers) {

        if (oldSummary.equals(newSummary)) {
            return List.of();
        }
        List<String> affected =
            invalidateTransitive(method, callers);
        affected.remove(method);
        return affected;
    }

    public static void main(String[] args) {
        Map<String, List<String>> graph = reverseDependencies();

        System.out.println(
            invalidateTransitive("decode", graph));

        System.out.println(
            affectedCallersOnSummaryChange(
                "decode", "return NON_NULL",
                "return NON_NULL", graph));

        System.out.println(
            affectedCallersOnSummaryChange(
                "decode", "return NON_NULL",
                "return MAYBE_NULL", graph));
    }
}
```

Biên dịch và chạy với JDK 11 trở lên (vì `List.of` có từ Java 9; Java 11 là môi trường ví dụ thuận tiện):

```bash
javac IncrementalSummaryLab.java
java IncrementalSummaryLab
```

Đầu ra dự kiến, với thứ tự chèn cố định của `LinkedHashSet`:

```text
[decode, repository, audit, service, endpoint]
[]
[repository, audit, service, endpoint]
```

**Giải thích kết quả:**

1. Khi `decode` thay đổi, thuật toán bảo thủ tìm được toàn bộ caller bắc cầu.
2. Nếu summary trừu tượng của `decode` vẫn `return NON_NULL` và **không có dependency khác đổi**, ví dụ cho phép bỏ qua việc cập nhật caller theo thuộc tính ấy.
3. Nếu summary đổi thành `MAYBE_NULL`, các caller cần được **xem xét/tính lại**.
4. Code lab chỉ mô phỏng truyền **dirty flag**; không tính summary mới của `repository`/`audit`, chưa thực hiện fixed-point solving, chưa mô hình heap, exception, reflection hoặc rules.
5. Trong analyzer thật, caller có thể tính lại nhưng summary cuối cùng không đổi, lúc đó propagation có thể dừng sớm.

### Vì sao cách viết trên tránh vòng lặp vô hạn?

`dirty.add(caller)` trả `true` chỉ lần đầu thấy caller. Khi graph có chu trình, mỗi node chỉ được đưa vào queue một lần trong giai đoạn đánh dấu. **Đó chưa thay cho xử lý SCC fixed point**, nhưng đủ để phép duyệt invalidation kết thúc trên đồ thị hữu hạn.

## 27. Thực hành sửa một summary: hiểu điểm dừng propagation

Cho đồ thị:

```text
Endpoint
   |
   v
 Service
  /    \
 v      v
Repo   Audit
  \     /
   v   v
  Decode
```

Giả sử `Decode` thay đổi body, nhưng summary theo **nullness** vẫn non-null. `Repo` và `Audit` có thể tiếp tục dùng nullness summary cũ của `Decode`. Tuy nhiên nếu `Decode` bắt đầu ghi shared state hoặc mở thêm tài nguyên, **heap/resource summary có thể đổi**, buộc phân tích lại những caller liên quan.

Do đó “không đổi” cần chỉ rõ:

```text
Unchanged for which property?
  - return nullness?
  - taint propagation?
  - heap effects?
  - exceptional exits?
  - ownership/resource lifecycle?
  - diagnostics inside method?
```

Một analyzer có thể duy trì **summary riêng cho từng rule/domain** hoặc summary sản phẩm chứa nhiều thuộc tính. Nếu dùng summary tổng hợp, sự thay đổi ở một thành phần có thể buộc recompute nhiều hơn; nếu tách theo thuộc tính, dependency tracking trở nên phức tạp hơn nhưng có thể nhanh hơn.

## 28. Từ thuật toán giả lập tới engine thực tế: những thiếu sót phải bổ sung

Lab vừa rồi chỉ sử dụng graph tĩnh, trong khi một engine thực tế còn cần:

1. **Phát hiện phương thức thay đổi:** source diff, IR hash và artifact version.
2. **Cập nhật call graph:** thêm/xóa target khi class hierarchy, DI hoặc reflection model đổi.
3. **Theo dõi dependencies phi-call:** field, heap, model thư viện, annotation, global analyses.
4. **Context-specific keys:** mỗi summary theo abstract inputs/receiver/heap context nếu cần.
5. **Tính lại summary thật:** dùng transfer functions và worklist/fixed point.
6. **So sánh kết quả trừu tượng:** đủ chính xác để tránh lan truyền sai.
7. **Đánh giá local rules:** kể cả summary caller không đổi.
8. **Làm mới report:** mapping source line, rule severity, suppression và trace.
9. **Lưu provenance:** fingerprint, JDK, classpath, analyzer version và hoàn tất scan.
10. **Fallback full scan:** khi không thể chứng minh tính hợp lệ của cache.

Đặc biệt, **không được dùng một cache summary đã lưu làm bằng chứng rằng caller an toàn** khi callee chưa được revalidate sau thay đổi relevant dependency.

## 29. Phân tích tăng dần và CI: tái lập kết quả trên máy khác

Một IDE thường ưu tiên **độ trễ thấp** khi người dùng gõ vài dòng. CI thường ưu tiên **kết quả đáng tin và tái lập** cho commit. Hai môi trường có thể dùng chiến lược cache khác nhau nhưng phải thống nhất các điều kiện phân tích quan trọng.

### IDE

- Ưu tiên cache AST/CFG và summaries đã tính.
- Khi file đổi, đánh dấu phương thức liên quan rồi cập nhật reverse dependencies.
- Hiển thị trạng thái “analysis pending/incomplete” nếu kết quả chưa được refresh, không để stale warning trông như đã xác minh.
- Cho phép người dùng chạy full re-analysis khi nghi cache sai.

### Build

- Dùng đúng source set, generated code và dependency graph đã resolve.
- Phân biệt outputs của `compileJava`, `compileTestJava` và những module liên quan.
- Đảm bảo bytecode analyzer không dùng class file cũ.
- Tài liệu hóa việc cache nằm ở build tool, analyzer hay cả hai; một task được đánh dấu up-to-date **không tự chứng minh summary cache bên trong analyzer đúng**.

### CI

- Cố định hoặc ghi lại JDK/tool versions, ruleset, classpath/module path và commit.
- Dùng cache key thể hiện toàn bộ inputs có ảnh hưởng.
- Nếu analysis thiếu module, timeout hoặc cache validation fail, báo **INCOMPLETE/FAILED** thay vì “0 findings”.
- Định kỳ hoặc theo thay đổi quan trọng chạy **full analysis** làm đối chứng.
- Lưu raw report và cache provenance khi điều tra khác biệt giữa incremental và full.

Không được coi `mvn verify` hoặc `./gradlew check` mặc định chạy mọi static analyzer: chỉ những plugin/tasks đã cấu hình mới thực sự thực thi.

## 30. Performance: đo hiệu quả bằng gì?

Một hệ thống cache có thể báo “95% cache hit”, nhưng nếu mỗi cache miss kéo theo recompute cả chương trình, tổng latency vẫn cao.

| Chỉ số | Câu hỏi | Cần thận trọng |
| --- | --- | --- |
| Cold scan time | Không có cache mất bao lâu? | Phụ thuộc CPU, I/O, JDK, artifacts |
| Warm scan time | Cùng commit/scope chạy lại mất bao lâu? | Không đồng nghĩa chỉnh sửa nhỏ |
| Incremental scan time | Sau một diff cụ thể tốn bao lâu? | Tùy kích thước vùng affected |
| Cache hit rate | Bao nhiêu mục đã được tái sử dụng? | Có thể cao dù cache stale |
| Summary recomputation count | Bao nhiêu method/context phải tính lại? | Số lượng không phản ánh chi phí mỗi method |
| Invalidation fan-out | Một thay đổi ảnh hưởng bao nhiêu caller? | Graph structure và domain khác nhau |
| SCC iterations | Vòng fixed point cần bao nhiêu bước? | Widening/solver và recursion làm biến thiên |
| Peak memory | Cache và summaries chiếm bao nhiêu? | Caching quá mức có thể gây GC/áp lực bộ nhớ |
| Finding equivalence | Incremental và full có kết quả tương đương không? | Cần so theo rule/trace/semantics, không chỉ số đếm |

### Công thức hiệu quả đơn giản

Nếu `T_{\mathrm{full}}` là thời gian phân tích toàn bộ, `T_{\mathrm{inc}}` là thời gian incremental:

\[
\mathrm{Speedup} = \frac{T_{\mathrm{full}}}{T_{\mathrm{inc}}}
\]

Chẳng hạn full scan 120 giây, incremental 20 giây thì speedup là 6 lần **trên thí nghiệm ấy**. Đây là ví dụ tính toán, không phải số đo công cụ cụ thể. Một điểm benchmark không chứng minh mọi thay đổi đều được tăng tốc sáu lần.

**Đo cả tính đúng và tính đầy đủ.** Hiệu năng nhanh do bỏ mất module, tắt rule hoặc dùng kết quả stale là một tối ưu **không hợp lệ**.

## 31. Khi nào full scan cần được ưu tiên?

Những tình huống dễ cần invalidation rộng hoặc full scan:

- Nâng cấp lớn JDK, compiler front-end hoặc analyzer engine.
- Đổi abstract domain, transfer functions, rule semantics hay framework models.
- Thay classpath/module path hoặc resolve lại một tập dependencies lớn.
- Thêm/xóa implementation của interface quan trọng, đổi call graph toàn cục.
- Thay cấu hình taint sources/sinks/sanitizers.
- Mất metadata cache, thiếu fingerprint, nghi cache hỏng.
- Nâng cấp annotation processor tạo khác nhiều source/bytecode.
- Kết quả incremental khác full scan trên một testcase đã biết.
- Một quyết định phát hành/rủi ro cao yêu cầu baseline đầy đủ theo chính sách.

Không có quy tắc tuyệt đối “cứ sửa một file là chỉ quét một file” hoặc “CI bắt buộc luôn full”. Chọn chế độ theo **mức tự tin của dependency tracking**, yêu cầu latency và rủi ro. Nếu không chứng minh cache có thể tái sử dụng, **fallback full scan** thường là lựa chọn đúng hơn dùng kết quả cũ không kiểm soát.

## 32. Kiểm chứng cache: thử mutation và đối chiếu full scan

Một bộ test dành cho incremental analyzer nên bao gồm:

| Thay đổi mẫu | Kỳ vọng tối thiểu |
| --- | --- |
| Sửa comment ngoài method | Không làm thay đổi semantic summary; report line có thể đổi |
| Đổi body nhưng summary nullness giữ nguyên | Recheck local method, có thể không lan tới caller nullness |
| Đổi return non-null thành may-null | Caller dereference cần được xét lại |
| Đổi helper bỏ allowlist/security guard | Taint/security callers phải được xét lại |
| Đổi heap write effect | Alias/field-dependent callers phải được xét lại |
| Thêm implementation cho interface | Call graph target set phải được kiểm tra |
| Đổi annotation `@Nullable` | Nullness contexts/summaries phải cập nhật |
| Đổi JAR dependency | Cache liên quan phải được xác minh hoặc invalidation |
| Bật một rule mới | Findings cần được tính theo rule mới |
| Đổi JDK/bytecode level | IR/model caches cần revalidate |
| Đổi source positions | Report mapping phải cập nhật |
| Recursive SCC member đổi | Fixed point của SCC phải được giải lại nếu cần |

### Quy trình đối chiếu

```text
1. Chốt commit/tool/ruleset/classpath.
2. Chạy full scan để lấy baseline trên bản trước.
3. Áp dụng một thay đổi có chủ đích.
4. Chạy incremental scan.
5. Chạy independent full scan trên bản sau.
6. So sánh từng rule, method, path và finding.
7. Điều tra mọi khác biệt không giải thích được.
8. Ghi invalidation trace và cache provenance.
```

Với các analyzer có nondeterminism hoặc giới hạn ngân sách, “tương đương” có thể cần quy tắc so sánh chi tiết hơn byte equality của report. Không bỏ qua khác biệt chỉ vì hai report có **cùng tổng số warnings**.

## 33. False positive và false negative do cache không hợp lệ

### False negative: giữ kết luận non-null đã lỗi thời

```text
Cached summary:
    repository.find -> NON_NULL

New implementation:
    repository.find -> MAYBE_NULL

Caller:
    repository.find(id).name()

Stale result:
    no possible NPE reported
```

Lỗi là **under-invalidation**: tool đã bỏ sót dependency từ caller đến summary thay đổi.

### False positive: giữ kết luận may-null đã lỗi thời

```text
Cached summary:
    repository.find -> MAYBE_NULL

New implementation:
    repository.find -> NON_NULL (or throws)

Stale result:
    possible NPE still reported at caller
```

Đây có thể là false positive nếu đường thực thi đã không còn trả null; tuy nhiên phải xem **exceptional exits** và các trường hợp chưa được model.

### Cả hai đều có thể xảy ra

Cache không hợp lệ không chỉ làm “cảnh báo cũ còn sót”, nó có thể **xóa mất cảnh báo mới**. Với phân tích bảo mật, trường hợp bỏ sót còn nghiêm trọng hơn việc quét chậm.

## 34. Không đánh đồng build cache với analysis summary cache

Gradle/Maven hoặc CI cache có thể giữ:

- Tải dependency.
- Output `.class`, JAR và generated code.
- Task outputs.
- Test artifacts và report.

Một static analyzer có thể có **cache nội bộ** cho summary và worklist, hoặc hoàn toàn không có cache loại này. Hai cấp cache có dependency và invalidation khác nhau:

```text
Build cache:
    sources + compiler flags + dependencies -> class files

Analysis cache:
    IR + models + summaries + context -> abstract results
```

Nếu build cache trả lại class files đúng, analyzer vẫn có thể phải chạy nếu **rule set mới** được bật. Nếu analyzer cache đúng nhưng bytecode input từ build cache **sai commit hoặc dependency**, kết quả cũng không hợp lệ.

**Luôn kiểm tra chuỗi nguồn gốc từ source → classfile → analyzer input → summary → report**.

## 35. Thiết kế cache bền vững và kiểm soát lỗi

Một persistent cache dùng qua nhiều lần chạy nên cân nhắc:

1. **Schema versioning:** summary format thay đổi thì phải migrate có kiểm chứng hoặc bỏ cache.
2. **Atomic writes:** tránh lưu bản ghi nửa chừng nếu process bị dừng.
3. **Corruption detection:** có checksum/validation và fallback recompute.
4. **Dependency provenance:** ghi method/IR/classpath/model/context fingerprints.
5. **Concurrency safety:** nhiều worker quét cùng project không ghi đè kết quả không nhất quán.
6. **Garbage collection/eviction:** dọn mục lâu không dùng để giới hạn bộ nhớ/dung lượng.
7. **Isolation:** cache của branch, module, JDK hoặc analyzer khác không được trộn khi điều kiện không tương thích.
8. **Observability:** log cache hits/misses, invalidation reasons và incomplete analyses.
9. **Failure semantics:** khi không thể xác nhận cache hợp lệ, recompute hoặc báo incomplete.
10. **Security:** không đưa secrets/source nhạy cảm vào cache ngoài kiểm soát; quản lý quyền truy cập và retention.

Đây là các nguyên tắc thiết kế chung. Không nên tuyên bố một công cụ phân tích Java cụ thể hỗ trợ tất cả cơ chế này nếu chưa xem tài liệu/phiên bản.

## 36. Những ngộ nhận phổ biến

1. **“Method không sửa source thì summary luôn tái sử dụng được.”** Callee, JAR, model hoặc call graph có thể đổi.
2. **“Cache return value là đủ.”** Heap, exceptions, taint và ownership cũng có thể quan trọng.
3. **“Đánh dấu đúng file đổi là đủ cho rule liên thủ tục.”** Caller ở file khác có thể bị ảnh hưởng.
4. **“Có reverse call graph thì incremental luôn sound.”** Graph có thể thiếu target và dependency phi-call.
5. **“Bất kỳ thay đổi body nào cũng buộc quét toàn chương trình.”** Có thể dừng propagation nếu summary liên quan không đổi.
6. **“Hai body có cùng nullness summary thì ngữ nghĩa Java tương đương.”** Nội dung chuỗi, exception hoặc heap effects vẫn có thể khác.
7. **“Summary của recursive method giải một lượt là xong.”** SCC có thể cần fixed-point iteration.
8. **“Cache hit cao nghĩa là phân tích chính xác.”** Under-invalidation tạo false negatives.
9. **“Hash source đủ xác minh mọi dependency.”** Classpath, annotations, model và context còn liên quan.
10. **“Đổi severity chỉ ảnh hưởng summary.”** Có thể chỉ cần tính lại report/quality gate, không phải semantic summary.
11. **“Thêm comment không thể ảnh hưởng bất kỳ kết quả nào.”** Report locations có thể thay đổi.
12. **“Build cache và analyzer cache giống nhau.”** Inputs và invalidation conditions khác nhau.
13. **“Một interface implementation mới không ảnh hưởng method cũ.”** Dynamic dispatch target set có thể đổi.
14. **“Không thấy warning mới nghĩa là incremental cache an toàn.”** Cần full scan/test đối chiếu.
15. **“Không cần biết rule/domain để so sánh summary.”** Các property khác nhau có nghĩa summary khác nhau.
16. **“Mọi compiler/analyzer Java mặc định có incremental summary caching.”** Phụ thuộc công cụ và phiên bản.
17. **“Chỉ cần xử lý đổi source, không cần đổi dependency.”** Library code và contracts có thể đổi.
18. **“Không đổi chữ ký API nghĩa là behavior summary không đổi.”** Body có thể thay đổi hoàn toàn.
19. **“Chỉ phải tính lại caller trực tiếp.”** Caller của caller có thể chịu ảnh hưởng bắc cầu.
20. **“Một full scan chậm hơn luôn kém tốt.”** Khi cache không đáng tin, full scan là bước kiểm chứng cần thiết.

## 37. Bài tập thực hành

### Bài A — Phân biệt tầng cache

Một developer chèn ba dòng comment trước method `validate`, sau đó đổi option hiển thị severity của rule.

1. AST/IR, summary, finding evaluation và report mapping nào có khả năng giữ nguyên?
2. Vì sao các line numbers có thể phải cập nhật?
3. Nếu compiler/analyzer hash cả file, điều gì xảy ra với cache hit rate?
4. Cách tổ chức cache nào tránh recompute semantic analysis chỉ vì format?

### Bài B — Tính reverse dependency closure

Cho:

```text
A -> B
A -> C
B -> D
C -> D
C -> E
F -> E
```

Các cạnh là caller→callee. Nếu `D` thay đổi, phương thức nào có thể chịu ảnh hưởng? Nếu `E` thay đổi, phương thức nào? Vì sao `B` không nhất thiết affected khi chỉ `E` đổi?

**Gợi ý:** với `D`, caller closure gồm `D, B, C, A`; với `E` gồm `E, C, F, A`, giả sử không có dependency nào khác.

### Bài C — Dừng propagation khi summary giữ nguyên

Hai phiên bản `normalize` ở mục 12 đều trả non-null. Hãy:

1. Xác định domain nullness cho phép dừng tại callee.
2. Đưa ra một rule khác (ví dụ string normalization) không được phép dùng kết luận “summary không đổi”.
3. Giải thích tại sao local findings vẫn phải quét sau khi body đổi.
4. Nếu dependency `String.strip()` không có trong JDK mục tiêu, cần xử lý gì trước khi cache reuse?

### Bài D — Security under-invalidation

Một helper trước đây chỉ trả một trong hai operation names được phép. Sau refactor, nó trả raw HTTP input. Caller quyết định thao tác nhạy cảm theo helper.

1. Phần nào của summary cần cập nhật?
2. Những caller nào cần được đưa vào worklist?
3. Một cache key chỉ có `hash(caller source)` sẽ bỏ sót điều gì?
4. Tại sao việc scanner không báo warning mới không phải bằng chứng an toàn?

### Bài E — Heap và alias

Hai biến cùng trỏ tới `Box`. Một method `reset` thay `value` thành null; caller sau đó đọc `box.value.length()`.

1. Viết summary heap effect tối thiểu cho `reset`.
2. Nếu `reset` được sửa thành no-op, điều gì thay đổi ở caller?
3. Nếu analyzer chỉ cache return nullness của `reset`, nó bỏ sót thuộc tính nào?
4. Trường hợp shared heap bị cập nhật bởi thread khác ảnh hưởng việc lập luận như thế nào?

### Bài F — SCC và fixed point

Cho hai method `even` và `odd` gọi đệ quy lẫn nhau.

1. Vẽ SCC.
2. Tại sao không nhất thiết tính summary hai method trong một lượt?
3. Điều gì xảy ra khi đổi một method trong SCC?
4. Giải thích vai trò monotonic transfer và widening nếu abstract domain vô hạn chiều cao.

### Bài G — Cache key

Đề xuất các trường của cache key cho nullness analyzer đọc bytecode Java và annotation contracts. Trong những tình huống sau, trường nào bắt buộc phải đổi?

- JAR được nâng cấp.
- Compiler `--release` thay đổi.
- Checker version đổi mô hình `Optional`.
- Một method có body không đổi nhưng callee trả nullable.
- Rule severity đổi nhưng semantic summary không đổi.

Phân biệt **summary cache key** với **report/finding key**.

### Bài H — Chạy lab và sửa graph

Với `IncrementalSummaryLab.java`:

1. Dự đoán ba dòng output mà không chạy.
2. Thêm cạnh phụ thuộc ngược `audit -> metrics` và `metrics -> endpoint`; xác định output của trường hợp summary đổi.
3. Thêm chu trình `endpoint -> decode` vào reverse dependency graph; giải thích vì sao `dirty.add` tránh queue vô hạn.
4. Tại sao thuật toán vẫn không tự giải fixed point?

### Bài I — Kiểm thử incremental so với full

Thiết kế bảng test cho 5 thay đổi: comment, nullable return, heap write, thêm interface implementation, bật taint source. Với mỗi thay đổi, ghi:

| Thay đổi | Cache nào mất hiệu lực? | Phạm vi recompute | Kỳ vọng khi so full scan |
| --- | --- | --- | --- |
| ... | ... | ... | ... |

Không chỉ so tổng số warnings; hãy so rule ID, affected method, trace và điều kiện path.

### Bài J — Điều tra một chênh lệch CI

IDE incremental không báo NPE sau khi đổi dependency, nhưng full CI scan có finding mới.

1. Liệt kê các giả thuyết: cache stale, khác classpath, scope, rule version, generated code.
2. Thu fingerprint và provenance nào?
3. Cần làm gì để xác nhận đây là lỗi cache hay khác biệt cấu hình?
4. Nếu xác nhận under-invalidation, nên bổ sung test hồi quy cho analyzer như thế nào?

### Bài K — Đo hiệu năng có trách nhiệm

Giả sử một benchmark giả định:

```text
Full scan:         180 seconds
Incremental scan:   30 seconds
Cached summaries:  85%
```

1. Tính speedup.
2. Chỉ số 85% có nói gì về false negative không?
3. Nếu bỏ một module khỏi scope giúp incremental còn 10 giây, có phải tối ưu hợp lệ không?
4. Nêu ít nhất ba chỉ số chất lượng cần đo cùng thời gian chạy.

**Đối chiếu:** speedup trong ví dụ là `180/30 = 6`. Không thể suy ra chất lượng chỉ từ tốc độ hoặc hit rate.

## 38. Checklist thiết kế hệ thống summary reuse

| Câu hỏi cần trả lời | Dấu hiệu đạt |
| --- | --- |
| Summary mô hình thuộc tính nào? | Có abstract domain, heap/exception/taint khi cần |
| Dependency graph có đúng chiều? | Callee → callers để invalidation; cập nhật khi graph đổi |
| Những dependency phi-call có được xét? | Classpath, annotation, hierarchy, framework, global analyses |
| Cache key có đủ inputs? | IR/model/context/config/version/provenance |
| Có xử lý summary không đổi? | Không lan truyền thừa nhưng vẫn kiểm tra local rules |
| Có SCC/fixed-point solver? | Recursive components ổn định theo domain |
| Có fallback khi cache invalid? | Recompute/full scan hoặc báo incomplete |
| Có phân biệt analysis và report cache? | Rules/line mapping cập nhật riêng |
| Có kiểm thử với full scan? | Tương đương theo findings/semantics và scope |
| Có đo hiệu năng và memory? | Cold/warm/incremental, invalidation fan-out, peak memory |
| Có kiểm tra security regressions? | Taint/nullness/heap changes không bị bỏ qua |
| Có log lý do invalidation? | Debug được trường hợp stale summary |

Một bài triển khai tốt có thể lựa chọn nhiều cấu trúc dữ liệu/solver khác nhau. **Tiêu chí quyết định là điều kiện tái sử dụng được chứng minh và khả năng quan sát khi giả định thay đổi**, không phải một con số cache hit cố định.

## 39. Câu hỏi tự kiểm tra cuối bài

1. Method summary khác CFG/IR cache và finding cache ở đâu?
2. Vì sao không thể dùng một summary chỉ gồm return nullness cho mọi rule?
3. Khi nào summary quan hệ tốt hơn cache kết quả return cố định?
4. Nếu một callee có 200 caller, việc cache summary giúp tiết kiệm thời gian như thế nào và giới hạn của lập luận ấy là gì?
5. Tại sao một method không đổi source vẫn cần phân tích lại?
6. Caller→callee và reverse dependency graph khác nhau thế nào?
7. Đâu là điều kiện cho phép dừng propagation khi body callee đổi?
8. Vì sao local finding cần re-evaluate ngay cả khi outward summary không đổi?
9. Một SCC đệ quy cần xử lý fixed point ra sao sau khi member thay đổi?
10. Monotonic transfer functions và widening liên quan thế nào tới incremental solving?
11. Vì sao heap/alias effects làm invalidation phức tạp hơn chỉ return value?
12. Exceptional exit summary có thể ảnh hưởng resource leak checker ở caller ra sao?
13. Những trường nào nên nằm trong cache key hoặc dependency provenance?
14. Tại sao hash nội dung source chưa đủ để xác minh summary hợp lệ?
15. Thay đổi interface implementations ảnh hưởng dynamic call graph và cache như thế nào?
16. Vì sao cache theo context có thể tăng precision nhưng làm tăng chi phí bộ nhớ?
17. Memoization và invalidation giải quyết hai bài toán khác nhau gì?
18. Source comment đổi có thể ảnh hưởng report dù semantic summary không đổi không?
19. Khi nào build cache và analyzer summary cache cần được invalidation khác nhau?
20. Một hit rate cao có chứng minh incremental scan không có false negative không?
21. Phải xử lý như thế nào nếu cache fingerprint thiếu hoặc không tương thích phiên bản?
22. Những test nào giúp phát hiện under-invalidation do security taint summary?
23. Tại sao full và incremental scan có cùng số findings vẫn chưa đủ để kết luận tương đương?
24. Nếu một Java library được cập nhật nhưng public API không đổi, có thể tái sử dụng tất cả caller summaries không?
25. Phép đo speedup nên được báo cùng những điều kiện phần cứng, phạm vi và chất lượng nào?

**Ghi nhớ:** **Tái sử dụng bản tóm tắt phương thức và kết quả của phần không đổi** là kỹ thuật then chốt để phân tích tĩnh Java lớn phản hồi nhanh. Nhưng “không đổi” phải được hiểu theo **phụ thuộc ngữ nghĩa**, không chỉ theo file hoặc dòng mã. Hãy lưu summary mô tả đúng thuộc tính cần kiểm tra; theo dõi caller, heap, kiểu, thư viện, framework, context và cấu hình; **invalidation theo dependency graph**, giải fixed point khi có chu trình, và **chỉ ngừng lan truyền khi summary liên quan thật sự không đổi**. Tách local findings khỏi outward summaries, tách cache phân tích khỏi báo cáo, và luôn đối chiếu incremental với full scan. Tốc độ tốt chỉ có ý nghĩa khi công cụ tiếp tục phát hiện các đường lỗi mới, tránh stale summary gây **false negative**, đồng thời giữ IDE, build và CI có kết quả có thể giải thích và kiểm chứng.
