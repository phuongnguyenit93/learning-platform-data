# Định danh luật, vị trí nguồn và liên kết kết quả với đúng commit

Một bản báo cáo phân tích tĩnh Java ghi **“possible null dereference tại `OrderService.java:73`”** chỉ thực sự hữu ích khi người đọc biết: **luật nào** đã tạo cảnh báo, **đoạn mã nào** bị phân tích, **đường dẫn và vị trí chính xác** trong cây nguồn, và **commit nào** chứa phiên bản mã đó. Nếu dòng 73 đã trở thành một câu lệnh khác sau khi đồng nghiệp thêm 20 dòng, hoặc CI kiểm tra một synthetic merge commit nhưng dashboard lại gán kết quả cho PR head commit, liên kết cảnh báo có thể chỉ tới mã không liên quan. Người sửa dễ mất thời gian, reviewer có thể đánh dấu nhầm false positive và quality gate có thể chặn hoặc cho qua sai thay đổi.

Vấn đề không chỉ là hiển thị số dòng. Một bộ phân tích có thể đổi tên **rule ID** sau nâng cấp; hai công cụ có thể dùng **cùng rule ID** nhưng mang ý nghĩa khác; một lỗi có thể xuất hiện ở nhiều dòng khi source được định dạng lại; một báo cáo cũ có thể bị tải lên dưới tên nhánh hiện tại. Vì vậy báo cáo đáng tin cần quản lý đồng thời **định danh luật, định danh finding, nguồn gốc vị trí, danh tính bản mã và provenance của lượt quét**.

Bài học **“Định danh luật, vị trí nguồn và liên kết kết quả với đúng commit”** thuộc chương **Báo cáo và CI** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Ta áp dụng nguyên lý phân tích tĩnh mã nguồn và bytecode Java, CFG, dataflow, diễn giải trừu tượng và rule bảo mật vào việc xây báo cáo **có thể truy vết, xác minh, so sánh giữa các lượt chạy và tích hợp chính xác trong IDE, build, CI**.

**Nguyên tắc:** *Finding thuộc về một kết quả phân tích cụ thể; kết quả phân tích thuộc về một snapshot chương trình cụ thể; snapshot ấy phải được gắn với đúng revision và cấu hình.* Không thay thế ba mối quan hệ đó bằng tên file hoặc tên nhánh có thể thay đổi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **rule identity**, **finding identity**, **source location**, **analysis run identity**, **commit identity** và **triage record**.
2. Giải thích vì sao `ruleId` không phải mã duy nhất toàn cầu, `file:line` không phải fingerprint ổn định, và `branch=main` không phải một phiên bản mã cố định.
3. Tạo một hồ sơ vị trí đủ rõ: repository, revision, đường dẫn tương đối chuẩn hóa, vùng nguồn, symbol hoặc phương thức, cùng dấu vết luồng nếu có.
4. Hiểu cách source-based và bytecode-based analyzers ánh xạ vấn đề sang vị trí Java, kể cả generated code, source mapping và thiếu line number metadata.
5. Dùng commit SHA, thông tin checkout/build và CI job metadata để gắn finding với **đúng mã thực sự được quét**.
6. Phân biệt **PR head commit** với **merge-result commit** và tránh công bố nhầm kết quả trên SHA khác.
7. Đọc những trường liên quan của **SARIF 2.1.0** và nhận ra điều gì SARIF có thể chứa, điều gì phải lưu thêm ngoài báo cáo.
8. Thiết kế fingerprint/baseline, đối chiếu finding qua refactor và nâng rule version mà không lẫn “lỗi mới” với “vị trí thay đổi”.
9. Xác minh links, artifacts, gate và provenance trong IDE/build/CI; xử lý report stale, partial scan, thiếu classpath hoặc mất generated-source mapping.

## 2. Sáu danh tính khác nhau trong một báo cáo

| Danh tính | Nó trả lời câu hỏi nào? | Ví dụ minh họa | Cạm bẫy |
| --- | --- | --- | --- |
| **Luật (rule)** | *Loại vấn đề nào được kiểm tra?* | `example.null-dereference` | Hai tool có thể dùng ID giống nhau; ID có thể đổi qua phiên bản |
| **Kết quả phát hiện (finding/alert)** | *Lần phân tích đã tìm thấy điều gì?* | Một đường NPE trong `OrderService.load` | Một rule có thể phát nhiều findings; finding có thể đổi dòng |
| **Vị trí nguồn (location)** | *Ở đâu trong mã được quét?* | `src/main/java/.../OrderService.java:73` | Dòng đổi khi format, file rename hoặc generated code |
| **Lượt quét (analysis run)** | *Bằng phép kiểm tra nào và khi nào?* | Scanner A, profile P, CI run R | Rerun có thể khác rule/model/classpath |
| **Bản mã (revision/snapshot)** | *Mã thực sự nào đã được quét?* | Repository + commit SHA đầy đủ | Tên nhánh/PR number không bất biến |
| **Hồ sơ xử lý (triage record)** | *Nhóm đã làm gì với finding?* | Owner, status, waiver, ticket | Không nên dùng một số dòng để gắn trạng thái mãi mãi |

Chẳng hạn `NPE001` là **mã luật** giả định; `NPE001 at line 73` là một **finding**; trạng thái `false positive` là **kết luận của việc xác minh finding trong ngữ cảnh cụ thể**, không tự làm `NPE001` sai với mọi vị trí khác.

### 2.1. Một quan hệ dữ liệu phù hợp

```text
Repository + exact code snapshot
                |
                v
       Analysis run + inputs
       tool, rules, classpath, scope
                |
                v
       Rule ID + concrete result
                |
                v
    Source location(s) + evidence
                |
                v
       Triage / policy decision
```

Một finding có thể có **nhiều location**: điểm cảnh báo chính, nơi dữ liệu bắt nguồn, các bước trung gian và sink. Một issue tracker có thể liên kết nhiều **lượt phát hiện lặp lại** của cùng lỗi qua các revision.

### 2.2. Ba câu hỏi bắt buộc trước khi mở link

1. Link đang mở **repository nào** và **SHA nào**?
2. Path/line trong link có đúng với **bản mã mà scanner đã đọc** không?
3. Finding là kết quả của **rule/tool/run nào**, và bằng chứng của nó còn áp dụng cho snapshot đó không?

Nếu không trả lời được, đường link chỉ là tiện ích điều hướng, **không phải bằng chứng đã truy vết chính xác**.

## 3. Định danh luật: `rule ID` là khóa trong một không gian tên

### 3.1. Một rule ID không phải định danh toàn cầu

Ví dụ **giả định**:

```text
Tool A:
    ruleId = NULL_DEREF
    checks = possible null dereference

Tool B:
    ruleId = NULL_DEREF
    checks = null-related API misuse
```

Hai chuỗi `NULL_DEREF` trùng nhau **không chứng minh** chúng là một luật, cùng thuật toán hay cùng severity. Muốn định danh một rule trong báo cáo hợp nhất, ít nhất cần:

```text
tool / producer identity
ruleId as emitted
tool version and/or rule pack version
rule configuration / profile
```

Thường có thể coi `(tool, ruleId)` là tên có phạm vi; để **tái hiện kết quả**, phải bổ sung phiên bản và cấu hình. Nếu mã rule đổi ý nghĩa qua nâng cấp, cùng ID vẫn chưa bảo đảm ngữ nghĩa giống trước.

### 3.2. Thông tin nào cần lưu cho luật?

| Trường | Giá trị dùng để làm gì? |
| --- | --- |
| `toolName` / producer | Phân biệt không gian tên của công cụ |
| `toolVersion` | Biết analyzer/logic nào đã chạy |
| `ruleId` | Tìm đúng rule gốc |
| `rulePackVersion`, query suite/version | Xác định bộ luật, model đã dùng |
| `ruleName` và mô tả | Giúp người đọc hiểu claim, không thay thế ID |
| `defaultSeverity` / category | Ngữ nghĩa gốc của rule; tránh tự đổi thành team priority |
| `configurationHash` hoặc profile ID | Xác định luật được bật, ngưỡng và exclusions |
| `ruleHelpUri` khi có | Mở tài liệu quy tắc từ kết quả |

Một dashboard nên hiển thị **tên dễ đọc** nhưng vẫn giữ **ID gốc**. Dùng display title làm khóa là nguy hiểm: tiêu đề có thể được dịch, viết lại, hoặc bị dùng chung cho nhiều rule.

### 3.3. Rule ID khác CWE, CVE và mã ticket

- **Rule ID**: tên của phép kiểm tra do analyzer/ruleset phát hành.
- **CWE**: phân loại họ điểm yếu bảo mật; nhiều rule có thể liên quan cùng một CWE.
- **CVE**: định danh một lỗ hổng cụ thể được ghi nhận trong hệ sinh thái tương ứng; không phải ID mặc định cho finding SAST trong code ứng dụng.
- **Ticket ID**: mã công việc do hệ thống quản lý issue của tổ chức tạo.

Không được thay toàn bộ rule IDs bằng CWE hoặc gắn một CVE bất kỳ cho warning chỉ vì có từ “injection”. Một cảnh báo mới ở code của dự án thường **không có CVE riêng**.

### 3.4. Khi rule bị đổi ID qua phiên bản

Giả sử:

```text
Analyzer v1: JAVA-OLD-NULL
Analyzer v2: JAVA-POSSIBLE-NULL
```

Nếu đây thực sự là **cùng kiểu phép kiểm tra** được đổi tên, có thể lập bảng migration do nhóm kiểm chứng:

```text
sourceTool: AnalyzerX
oldVersionRange: 1.x
oldRuleId: JAVA-OLD-NULL
newVersionRange: 2.x
newRuleId: JAVA-POSSIBLE-NULL
relationship: renamed / changed semantics / split / merged
reviewedBy: quality-team
```

Không tự xem hai rule là tương đương chỉ vì tiêu đề giống nhau. Khi rule bị **tách** thành hai luật hoặc **gộp**, baseline và xu hướng số findings cần được xem lại; đó có thể là thay đổi của phương pháp phát hiện, không phải chất lượng code vừa thay đổi.

## 4. Finding là một kết quả cụ thể, không chỉ là `rule + file + line`

### 4.1. Một rule có thể sinh nhiều findings ở cùng file

```java
static int first(String a) {
    return a.length();
}

static int second(String b) {
    return b.length();
}
```

Nếu `a` và `b` đều có khả năng null theo hợp đồng caller, một nullability rule có thể phát **hai findings**. Chúng không nên bị gộp chỉ vì cùng file và cùng mã rule; mỗi finding có **điểm lỗi/nguồn dữ liệu/điều kiện** khác nhau.

Ngược lại, một finding có thể được **hai công cụ cùng báo**. Điều đó chưa chắc có hai lỗi độc lập; phải so root cause, path, revision và bằng chứng.

### 4.2. Sự kiện xuất hiện và issue theo dõi lâu dài

Nên phân biệt:

```text
Result occurrence:
    finding phát ra trong một lượt scan cụ thể.

Tracked issue:
    một thực thể quản trị có thể được nối với những
    result occurrences tương ứng qua nhiều revisions.
```

Kết quả scan nên **bất biến** sau khi lưu: thay triage status không làm sửa report gốc. Việc nhóm kết luận `confirmed`, `false positive` hoặc `accepted risk` thuộc lớp **triage** có audit history, theo policy và bằng chứng tại revision.

### 4.3. Một finding có thể có path, không chỉ một điểm

Với taint analysis:

```text
Source: Controller.java:41         [HTTP input]
    -> Service.java:88            [propagation]
    -> GeneratedMapper.java:57    [field copy]
    -> Repository.java:116        [SQL concatenation]
Sink: Repository.java:120         [Statement.executeQuery]
```

Đây là các **vị trí minh họa**, không phải kết quả thật. Link tới sink quan trọng, nhưng nếu chỉ lưu sink mà bỏ source/path, người sửa không biết liệu input thật có tới đó hay không. Path có thể qua generated code và thư viện mà không tạo finding tại tất cả file trung gian.

## 5. Vị trí nguồn: đường dẫn, dòng, cột, symbol và revision

Một vị trí có thể biểu diễn như:

```text
Location = {
    repository identity,
    exact revision or source snapshot,
    source-root-relative path,
    startLine, startColumn,
    endLine, endColumn,
    method / class / enclosing symbol,
    location role: primary | source | flow-step | sink
}
```

Không phải tool nào cũng cung cấp tất cả trường. **Trường thiếu phải được ghi là không có**, không tự tạo số dòng hoặc symbol đoán từ tên file.

### 5.1. Vì sao path tương đối tốt hơn đường dẫn máy build?

Một scanner chạy trong container có thể xuất:

```text
/workspace/project/services/api/src/main/java/com/acme/OrderService.java
```

Trong khi CI khác dùng:

```text
D:\build\agent\work\services\api\src\main\java\com\acme\OrderService.java
```

Với cùng repository root, một path phù hợp cho báo cáo có thể là:

```text
services/api/src/main/java/com/acme/OrderService.java
```

Việc đổi thành dấu `/` và bỏ tiền tố workspace **chỉ được làm sau khi xác định repo root thật**. Không nên xóa ngẫu nhiên phần đầu của path rồi đoán module, vì trong monorepo có thể tồn tại nhiều `OrderService.java`.

### 5.2. Cần ghi rõ đường dẫn thuộc loại nào

| Loại đường dẫn | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **Repository-relative** | `services/api/src/main/java/...` | Phù hợp liên kết Git ở đúng revision |
| **Workspace-absolute** | `/agent/_work/42/s/...` | Chuyển qua repo root đã xác thực |
| **Generated output** | `build/generated/sources/...` | Cần biết source có commit hay được tạo trong build |
| **Bytecode class** | `build/classes/java/main/...class` | Có thể cần ánh xạ sang source path/method |
| **Library source/JAR** | `~/.m2/repository/...jar` | Không tự gắn thành file trong repository ứng dụng |
| **Virtual/decompiled path** | Nguồn do IDE/decompiler tạo | Phải nói rõ không nhất thiết tồn tại ở commit |

**Đường dẫn tuyệt đối trên máy CI không nên là khóa ổn định.** Nó thay đổi giữa runners và có thể chứa tên người dùng, workspace nội bộ hoặc đường dẫn nhạy cảm không cần công khai.

### 5.3. Dòng và cột không bất biến

Ví dụ lúc đầu:

```java
static int length(String name) {
    return name.length();
}
```

Sau khi thêm import hoặc comment ở đầu file, phép dereference có thể chuyển từ dòng 37 sang dòng 52. **Logic vẫn có thể giống**, nhưng `path:37` không còn chỉ tới statement cũ trong commit mới.

Để mở vị trí đúng, dùng **commit SHA của bản scan**. Để nhận diện issue qua nhiều commit, dùng **matching/fingerprint** có khả năng chống xê dịch dòng hoặc review thủ công.

### 5.4. Column và encoding

Vị trí cột có thể được công cụ tính theo **ký tự**, byte hoặc convention khác; các định dạng trao đổi có quy ước riêng. Với SARIF, region dùng các trường như `startLine` và `startColumn`, và còn có quy ước về column kind. Khi tích hợp hai hệ thống, cần biết **cột 1-based hay 0-based, encoding nào**, và cách chúng xử lý Unicode, tab, CRLF.

Không nên tự cộng/trừ 1 cột nếu không đọc hợp đồng của producer và consumer. Sai lệch một cột có thể khiến IDE highlight nhầm expression, đặc biệt với Unicode và ký tự surrogate.

### 5.5. Symbol bổ trợ, không thay location

`com.acme.orders.OrderService#load(long)` có thể giúp nhận diện phạm vi phương thức dù số dòng đổi. Tuy nhiên:

- Method có thể overload, đổi tên hoặc chuyển class;
- Lambda/anonymous class có tên do compiler sinh;
- Symbol có thể khác giữa source AST và bytecode descriptors;
- Hai source sets có thể chứa cùng FQN nhưng artifact khác.

Do đó, nên giữ **symbol + source set/module + revision + path**, không chỉ tên method.

## 6. Ví dụ Java: định danh cùng một NPE qua hai revision

Giả sử tại một commit, ta có:

```java
package com.acme.orders;

final class OrderService {
    static int labelLength(String label, boolean clear) {
        if (label == null) {
            return 0;
        }
        if (clear) {
            label = null;
        }
        return label.length();
    }
}
```

Với input `label="x"`, `clear=true`, dòng cuối ném `NullPointerException`. Một report **giả định**:

```text
Repository: orders-service
Revision:   <SHA-A>
Tool:       ExampleAnalyzer 1.2
Rule:       JAVA.NULL_DEREF
Location:   src/main/java/com/acme/orders/OrderService.java:11
Method:     OrderService.labelLength(String, boolean)
Path:       clear=true -> label=null -> label.length()
```

Số dòng trên chỉ minh họa; không dùng để xác nhận vị trí trên một file thật.

### 6.1. Commit tiếp theo thêm comment

Một thay đổi không liên quan thêm phần giải thích trước phương thức. Cùng NPE có thể chuyển tới một dòng mới:

```text
Revision:   <SHA-B>
Rule:       JAVA.NULL_DEREF
Location:   src/main/java/com/acme/orders/OrderService.java:17
Method:     OrderService.labelLength(String, boolean)
Path:       clear=true -> label=null -> label.length()
```

Nếu chỉ match bằng `(ruleId,path,line)`, hệ thống có thể xem finding là **đã sửa** ở dòng 11 và **mới phát sinh** ở dòng 17, dù lỗi chưa thay đổi.

### 6.2. Commit sau sửa nguyên nhân

```java
static int labelLength(String label, boolean clear) {
    if (label == null || clear) {
        return 0;
    }
    return label.length();
}
```

Lúc này không có đường bình thường nào tới `length()` khi `label == null` trong ví dụ. Một lần scan mới có thể không phát finding tương ứng. Nhưng hệ thống chỉ nên ghi **resolved** sau khi xác minh scan đúng revision, rule còn được bật, phạm vi đủ và không có lỗi phân tích.

**Không có finding ở SHA-C** khi scanner bị crash hoặc rule bị tắt **không phải** chứng cứ issue đã được sửa.

## 7. Source-based và bytecode-based analyzers định vị khác nhau

### 7.1. Phân tích source

Một công cụ đọc `.java` và AST có thể xác định chính xác expression như `label.length()`, token range, class/method cha và context của nhánh. Tuy vậy, nó vẫn cần **classpath, generated symbols và hợp đồng thư viện** để suy luận đúng khi có lời gọi liên phương thức.

Nếu source chưa qua code generation, một method implementation có thể chưa tồn tại để analyzer đi xuyên qua.

### 7.2. Phân tích bytecode

Một công cụ phân tích `.class` hoặc `.jar` có thể dùng:

- JVM class name và method descriptor;
- Bytecode instruction/offset;
- Exception table và CFG sau biên dịch;
- `LineNumberTable` hoặc metadata debug nếu tồn tại;
- Thông tin source file và source mapping do compiler/build cung cấp.

Điều quan trọng: `LineNumberTable` có thể không có, không đầy đủ hoặc không chỉ ra chính xác source expression ban đầu. Java compiler có thể sinh synthetic methods, lambda bodies, bridge methods hoặc code khác với cấu trúc source gốc. Một finding bytecode ở offset cụ thể **không phải lúc nào cũng ánh xạ được sang một dòng Java duy nhất**.

### 7.3. Source location không có nghĩa báo cáo sai

Nếu analyzer ghi:

```text
class: com.acme.generated.CustomerMapperImpl
method: toView(Lcom/acme/Customer;)Lcom/acme/View;
bytecode offset: 42
source line: unavailable
```

Kết quả vẫn có thể có ý nghĩa về hành vi, nhưng **không được bịa** `CustomerMapperImpl.java:42` vì offset 42 không phải source line 42. Có thể mở class/method ở IDE hoặc cung cấp mapping khi build có metadata tương ứng.

### 7.4. Generated code và source map

Với annotation processing hoặc code generation:

```text
Authoritative input: schema / annotation / template
      |
      v
Generated Java source
      |
      v
Compiled generated class
      |
      v
Finding in generated method
```

File generated có thể nằm trong `build/generated/...` hoặc `target/generated-sources/...` và **không được commit**. Một link Git gắn đường dẫn đó vào repository có thể trả 404 dù finding hoàn toàn thật. Khi báo cáo, nên lưu **generator version, source schema/template, generated artifact identity** và nếu có hỗ trợ thì ánh xạ ngược về đầu vào sinh mã.

Không đồng nhất **“không phát style findings trong generated code”** với **“không dùng generated implementation làm ngữ cảnh dataflow”**. Nếu mapper truyền taint từ request tới SQL sink, việc cắt body có thể làm mất đường lỗi.

### 7.5. Thư viện ngoài

Một finding nằm trong JAR dependency không nhất thiết có đường dẫn tới repository ứng dụng. Nếu có source JAR hoặc upstream repository đúng version, có thể liên kết đến đó; nếu không, nên nêu **class, method, artifact coordinate/version và bytecode location** thay vì tạo link giả đến `src/main/java`.

## 8. Commit là căn cứ bất biến hơn branch name

Trong hệ thống Git, một commit có **object ID** (thường biểu diễn dưới dạng hexadecimal; độ dài phụ thuộc định dạng object/hash của repository). Với Git dùng SHA-1 truyền thống, biểu diễn đầy đủ có 40 ký tự hex; Git cũng hỗ trợ repository dùng SHA-256 với độ dài khác.

**Không hardcode quy tắc “mọi Git SHA đều 40 ký tự”.** Nên lưu **đầy đủ giá trị commit ID theo repository**, tránh chỉ dùng prefix nếu cần định danh lâu dài, và lưu kèm repository identity.

### 8.1. Tại sao `main` hoặc `feature/x` không đủ?

Tên branch là **ref có thể di chuyển**:

```text
10:00  main -> commit A
10:30  main -> commit B
11:00  main -> commit C
```

Một scan chạy tại commit A nhưng báo cáo chỉ chứa `branch=main` sẽ rất dễ bị mở ở commit C. Khi đó `File.java:73` có thể là code khác hẳn.

Tag cũng có thể bị thay đổi theo quyền/quy trình repository; để lưu provenance của finding nên dùng **commit ID cụ thể**, không chỉ tag/release name.

### 8.2. Repository identity cần đi cùng SHA

Một khóa liên kết hợp lý:

```text
sourceIdentity = {
    repository identity,
    full commit object ID,
    path relative to that repository,
    optional module/source-set identity
}
```

Đừng giả định cùng một chuỗi SHA ngắn ở hai repository là cùng codebase. Với submodules, monorepos, forks hoặc source được đưa từ repository khác, cần thêm repository/submodule identity và revision tương ứng.

### 8.3. Commit không mô tả mọi input của analyzer

Một CI checkout commit X nhưng:

- Build script tạo source từ schema hoặc công cụ ngoài;
- Dependency resolution lấy phiên bản khác vì không khóa;
- File local được sửa sau checkout;
- Resource/config được tải từ nơi ngoài Git;
- Annotation processor hoặc tool version khác sinh mã khác.

Khi đó **commit X chỉ là một phần provenance**. Muốn tái hiện kết quả, lưu thêm **JDK/tool/model versions, dependency graph, generated inputs, build configuration, dirty worktree status** và artifact ID/digest khi cần.

### 8.4. Hai lệnh Git cần hiểu

```bash
# Lệnh minh họa, chạy trong đúng repository đang checkout.
git rev-parse HEAD
git status --porcelain
```

`git rev-parse HEAD` cho commit được checkout tại vị trí hiện tại. `git status --porcelain` giúp phát hiện thay đổi trên working tree; cần chú ý file chưa được track/được ignore hoặc nội dung sinh trong build có thể không hiện trong một bản status đơn giản.

**Hai lệnh không chứng minh toàn bộ scanner inputs giống hệt tree của commit.** Chúng là các phép kiểm tra hữu ích trong một quy trình provenance đầy đủ.

## 9. PR head commit và synthetic merge commit là hai snapshot khác nhau

Một PR thường có ít nhất:

- **Base commit:** trạng thái nhánh đích được dùng làm nền;
- **PR head commit:** đỉnh nhánh do tác giả PR gửi;
- **Merge-result commit:** snapshot giả lập kết quả nhập PR vào base ở thời điểm kiểm tra, nếu CI provider tạo kiểu checkout đó.

Không phải CI nào cũng dùng synthetic merge commit; phải xác minh workflow thực.

### 9.1. Ví dụ thay đổi theo thời gian

```text
Base main:             M1 --------- M2
                        \           \
PR head:                 F1 --- F2   \
                                     \
CI merge-result:                       R = merge(F2, M2)
```

Nếu scanner chạy trên **R**, code thật được phân tích là **snapshot của R**, không đơn thuần F2. Nếu dashboard gắn result vào F2 mà không nói R, line numbers và even method bodies có thể khác do merge, nhất là khi nhánh base đã đổi.

### 9.2. Liên kết đúng revision được quét

Một thiết kế có thể lưu cả:

```text
prNumber
baseCommitId
headCommitId
analyzedCommitId  # HEAD hoặc merge-result, đúng SHA checkout
ciRunId
ciRunAttempt
scanProfile
```

Trường quan trọng cho **source location của finding** là `analyzedCommitId`. `headCommitId` giúp định danh PR revision; `baseCommitId` giúp giải thích diff/baseline, nhưng không tự thay SHA của snapshot được quét.

### 9.3. PR được push thêm commit giữa lúc scan và báo cáo

```text
Scan started: PR head = F2
Developer pushes: PR head = F3
Scan finishes: result for F2
Dashboard currently showing: F3
```

Không nên gán kết quả F2 là “đã kiểm tra F3”. Kết quả cũ có thể được lưu để tham khảo, nhưng required check/gate phải đánh giá **đúng revision yêu cầu**. CI platform có thể tự xử lý một phần, nhưng integration tự viết vẫn cần chặn report stale.

### 9.4. Merge preview và rule “new finding”

Một finding mới có thể chỉ xuất hiện khi **tương tác với code ở base branch**; kiểm tra PR head độc lập có thể không thấy nó. Vì vậy nếu policy yêu cầu kiểm tra kết quả merge, chọn synthetic merge snapshot là có lý, nhưng phải lưu **SHA merge-result và các parent revisions** để người sửa mở đúng source.

## 10. Provenance: chuỗi từ checkout tới gate

Hãy xem toàn bộ dòng chảy:

```mermaid
flowchart TD
    A["Repository + exact commit / PR merge snapshot"] --> B["CI checkout & workspace"]
    B --> C["Build, generated code, dependencies"]
    C --> D["Analyzer inputs + scan configuration"]
    D --> E["Analysis run: findings + diagnostics"]
    E --> F["Report artifact: SARIF/JSON/etc."]
    F --> G["Upload tied to exact revision"]
    G --> H["Dashboard / PR annotations"]
    H --> I["Policy evaluator + required status"]
    J["Tool, JDK, rules, models, config versions"] --> D
    K["CI run ID + attempt + artifact digest"] --> F
```

### 10.1. Các quan hệ phải được kiểm tra

1. **Checkout:** CI thực sự checkout SHA nào?
2. **Input:** Scanner đọc source/class của checkout đó hay artifact từ job cũ/cache sai?
3. **Build:** Generated code, dependency, bytecode có tương ứng với checkout và cấu hình đã ghi?
4. **Result:** Report được tạo trong chính lần chạy ấy, không phải file còn sót?
5. **Upload:** Hệ thống nhận báo cáo gắn đúng repository/commit, không lấy tên nhánh hiện tại làm snapshot?
6. **Gate:** Chính sách đánh giá đúng report và revision đang được yêu cầu để merge/release?

### 10.2. Một ví dụ “scan A, report B” nguy hiểm

```text
Checkout:          commit B
Build cache:       classes accidentally reused from commit A
Bytecode analysis: executes against A's classes
Report metadata:   stamped with commit B
PR annotation:     opens source at commit B
```

Đây là **sai provenance**. Dù tool phát finding chính xác trong bytecode A, gắn nó cho B vẫn sai. Cần ràng buộc **build artifact, inputs và metadata commit**, không chỉ chép `git rev-parse HEAD` vào file sau khi scan.

### 10.3. Artifact digest không thay commit identity

Digest của JAR hoặc báo cáo giúp xác minh **nội dung artifact được lưu có bị thay đổi không** và liên kết đúng output. Nhưng một JAR digest không cho biết file source/line ở repository nào nếu thiếu build provenance; một commit SHA cũng không cho biết bytecode được build với JDK/compiler flags nào.

**Giữ cả hai khi cần:** code revision cho nguồn và artifact digest/build ID cho binary đã phân tích.

## 11. SARIF: một định dạng kết quả có định danh và vị trí

**SARIF (Static Analysis Results Interchange Format)** được dùng để trao đổi kết quả phân tích giữa công cụ và nền tảng hiển thị. SARIF 2.1.0 có các cấu trúc liên quan như:

- `runs[].tool.driver.name`: producer/tool name;
- `runs[].tool.driver.rules[].id`: định danh rule trong công cụ;
- `runs[].results[].ruleId`: rule áp dụng cho result;
- `runs[].results[].message` và `level`: thông điệp và mức báo;
- `runs[].results[].locations[].physicalLocation.artifactLocation.uri`: đường dẫn nguồn/artifact;
- `runs[].results[].locations[].physicalLocation.region`: vùng nguồn, ví dụ `startLine`;
- `runs[].results[].fingerprints` / `partialFingerprints`: thông tin nhận diện result nếu producer cung cấp;
- `runs[].versionControlProvenance`: thông tin repository/revision nếu producer cung cấp.

**Không phải mọi SARIF đều có đủ tất cả những trường trên.** Một nền tảng nhập SARIF có thể có yêu cầu bổ sung, cách xử lý fingerprint và giới hạn riêng; phải xem **schema SARIF và quy tắc ingest của đúng hệ thống**.

### 11.1. Ví dụ SARIF 2.1.0 tối giản để đọc

Đây là **dữ liệu minh họa**, không phải kết quả scanner đã chạy. Chuỗi commit/repository là giả định.

```json
{
  "version": "2.1.0",
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleJavaAnalyzer",
          "version": "1.0",
          "rules": [
            {
              "id": "EXAMPLE.NULL_DEREFERENCE",
              "shortDescription": {
                "text": "Possible null dereference"
              }
            }
          ]
        }
      },
      "versionControlProvenance": [
        {
          "repositoryUri": "https://git.example.org/acme/orders/",
          "revisionId": "0123456789abcdef0123456789abcdef01234567"
        }
      ],
      "results": [
        {
          "ruleId": "EXAMPLE.NULL_DEREFERENCE",
          "level": "warning",
          "message": {
            "text": "Receiver may be null on this path."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/com/acme/orders/OrderService.java"
                },
                "region": {
                  "startLine": 73,
                  "startColumn": 16
                }
              }
            }
          ],
          "partialFingerprints": {
            "examplePrimaryLocationHash": "illustrative-only"
          }
        }
      ]
    }
  ]
}
```

### 11.2. Đọc ví dụ, đừng tự suy thêm

| Trường | Điều nó cho biết | Điều nó không chứng minh |
| --- | --- | --- |
| `ruleId` | Rule báo cảnh báo | Không bảo đảm runtime lỗi thật |
| `level=warning` | Mức thông điệp do producer gắn | Không phải team priority hay confidence |
| `artifactLocation.uri` | Path được gắn cho result | Không tự bảo đảm path tồn tại trong repository |
| `region.startLine=73` | Dòng được producer đánh dấu | Không áp vào HEAD hiện tại nếu commit đã thay |
| `versionControlProvenance.revisionId` | Revision khai báo trong report | Không tự xác thực scanner thật sự đọc code revision đó |
| `partialFingerprints` | Dữ liệu hỗ trợ matching nếu có | Không mặc định duy nhất hoặc ổn định với mọi tool |

Chú ý: `partialFingerprints` trong ví dụ có key tự đặt **chỉ để minh họa ý nghĩa**. Không sử dụng `examplePrimaryLocationHash` làm thuật toán sản xuất; cần tuân thủ producer/consumer và thử độ ổn định khi refactor, rename, rerun.

### 11.3. Vị trí logic và đường dữ liệu

SARIF có thể biểu diễn thêm **logical locations**, **related locations** và **code flows/thread flows** nếu producer xuất ra. Với taint analysis, path source → propagators → sink giúp reviewer hiểu vì sao finding xuất hiện.

Không được tự biến toàn bộ intermediate path thành nhiều lỗ hổng độc lập. Những điểm trên trace có thể chỉ là **bằng chứng của cùng một finding**.

### 11.4. SARIF không tự giải quyết provenance

Một file SARIF hợp schema vẫn có thể:

- Chứa `revisionId` sai do uploader đặt nhầm;
- Dùng path từ máy runner không map được về repo root;
- Có `startLine` không đúng phiên bản file;
- Không có fingerprints hoặc dùng fingerprints không ổn định;
- Là báo cáo từ lần chạy cũ được tải lên lại.

Vì vậy cần **kiểm tra tính phù hợp của báo cáo với checkout và CI run**, không chỉ kiểm tra JSON hợp lệ.

## 12. Fingerprint: định danh finding qua các lần quét

Một **fingerprint** là dữ liệu giúp đối chiếu liệu hai occurrences ở hai lượt scan có đại diện cho **cùng một vấn đề** hay không. Nó không phải một định danh tuyệt đối bất biến có thể chứng minh bằng tên.

### 12.1. Cách quá đơn giản

```text
fingerprint = hash(ruleId + path + line)
```

**Ưu điểm:** dễ tính. **Nhược điểm:** khi thêm vài dòng ở đầu file, fingerprint đổi; khi có hai occurrences khác nhau trên cùng dòng, có thể bị gộp; khi copy code sang file khác, ngữ nghĩa cũng thay.

### 12.2. Một ý tưởng matching vững hơn

Có thể cân nhắc thành phần:

```text
finding identity candidates:
  source tool + rule identity
  module + source set
  normalized repository path
  enclosing class/method signature
  syntax node / operation kind
  stable code context around primary location
  relevant source/sink path characteristics
  optional producer fingerprints
```

Không có tổ hợp nào bảo đảm luôn đúng. Khi method rename, refactor sang helper hoặc đổi call graph, fingerprint vẫn có thể thay. Tăng tính “mềm” trong matching có thể giảm false-new nhưng tăng nguy cơ **gộp nhầm hai lỗi khác nhau**.

### 12.3. Fingerprint không phải commit SHA

| Giá trị | Dùng cho | Có nên đổi khi code đổi? |
| --- | --- | --- |
| **Commit SHA** | Chỉ tới snapshot source cụ thể | Có, khi tạo commit mới |
| **Report digest** | Kiểm tra nội dung file report | Có, khi nội dung báo cáo đổi |
| **Finding fingerprint** | Match lỗi qua những snapshot khác nhau | Có thể giữ nếu lỗi vẫn tương ứng |
| **Rule ID** | Xác định loại detector | Thường ổn trong một phiên bản, có thể đổi |
| **CI run ID** | Phân biệt lượt chạy | Mới cho mỗi lượt chạy theo nền tảng |

Vì vậy không thể thay `findingFingerprint` bằng SHA của commit; một lỗi tồn tại qua 20 commits sẽ có 20 commit IDs khác nhau.

### 12.4. Matching một-nhiều và nhiều-một

Một refactor có thể biến một vị trí cảnh báo thành **hai điểm lỗi** khác nhau; ngược lại hai findings có thể cùng quy về một nguyên nhân gốc. Quy trình tốt cần trạng thái:

```text
exact match
probable match requiring review
new finding
resolved / no longer observed with valid scan
ambiguous / unknown
```

Không nên tự đồng nhất hai finding chỉ vì chung dòng hoặc chung `CWE`. Khi nghi ngờ, lưu cả occurrences và yêu cầu reviewer xác minh.

### 12.5. Liên kết triage và suppression theo fingerprint

Một suppression không nên ẩn **mọi finding mới của cùng rule** chỉ vì đã xác nhận một FP trước đó. Nên gắn suppression vào **ngữ cảnh hẹp**: code path/method, rule, fingerprint và lý do; có cơ chế kiểm tra lại khi source/model/engine thay đổi.

Một waiver rủi ro thật phải có owner, phạm vi, thời hạn và phê duyệt, không được coi là một FP fingerprint vĩnh viễn.

## 13. Baseline và “new issue” là phép so giữa hai tập có điều kiện

Một gate dựa trên **new code** thường cần đối chiếu tập findings hiện tại với baseline ở một revision được chọn.

```text
Baseline B:
    repository R, commit C0
    tool T, rules P0, scope S0
    findings FB

Current run N:
    repository R, commit C1
    tool T, rules P1, scope S1
    findings FN

New findings = findings in FN not matched to FB
               under a documented matching policy.
```

Nếu `P0 != P1` hoặc `S0 != S1`, chênh lệch có thể do **rule/scope thay đổi**. Một báo cáo “có 200 lỗi mới” có thể chỉ vì plugin vừa bắt đầu quét test hoặc generated code; cần phân loại trước khi quy trách nhiệm cho developer.

### 13.1. Ví dụ codebase cũ

```text
Commit A: 120 NPE warnings, 10 SQL warnings.
Commit B: 120 NPE warnings, 11 SQL warnings.
```

Chênh một SQL warning chưa chứng minh **một lỗi mới trong PR**: có thể một rule mới, một file path đổi, một finding cũ bị fingerprint thay, hoặc bản scan A thiếu module. Cần đối chiếu:

1. Hai bản mã được quét và quan hệ base/head;
2. Tool, ruleset và profile;
3. Coverage, classpath, generated code, timeout;
4. Fingerprints/source paths/trace;
5. Bằng chứng của warning còn lại.

### 13.2. Resolved không đồng nghĩa safe

Một finding biến mất có thể vì:

- Developer đã sửa đường lỗi thật;
- Rule bị disable hoặc suppression mới;
- Analyzer không xử lý được class;
- Dependency model thay đổi;
- Fingerprint không match do rename;
- Cảnh báo biến mất vì dữ liệu đầu vào của lượt scan khác.

Chỉ ghi `resolved by code fix` sau khi có bằng chứng: sửa code, quét lại **đủ phạm vi với rule còn chạy**, hoặc xác minh thủ công có căn cứ.

### 13.3. New-code gate cần ngữ cảnh code cũ

Nếu PR chỉ thay `CustomerMapper` nhưng luồng taint bắt đầu từ controller cũ và kết thúc ở repository cũ, scanner có thể cần phân tích **cả controller và repository** để nhận ra lỗi mới. “Chặn issues mới” không đồng nghĩa “chỉ cho analyzer đọc các dòng mới”.

## 14. Liên kết đúng file trong monorepo và nhiều source sets

### 14.1. Hai file trùng tên

```text
services/payment/src/main/java/com/acme/OrderService.java
services/shipping/src/main/java/com/acme/OrderService.java
```

Nếu dashboard lưu `OrderService.java:73` và bỏ đường module, liên kết trở nên mơ hồ. Định danh vị trí nên bắt đầu từ **repository root và path đầy đủ tương đối**, kèm module/source set khi cần.

### 14.2. Test và main có thể chứa cùng class name

```text
module-a/src/main/java/com/acme/Example.java
module-a/src/test/java/com/acme/Example.java
```

Ngay cả khi build/tool cho phép cấu trúc như vậy trong hai source sets, finding ở `test` không nên bị gắn sang `main`. Phạm vi target trong báo cáo phải nêu rõ **production, test, generated hay library context**.

### 14.3. Multi-repo và submodules

Một parent repository có thể chứa Git submodule hoặc mã được copy từ repository khác. Với submodule, **commit của parent** ghi tham chiếu tới revision submodule, nhưng một location trong nội dung con cần **repository identity và revision của submodule** tương ứng để mở được chính xác.

Đừng giả định một SHA duy nhất ở root đủ để mở mọi file nằm trong nhiều repository độc lập. Nếu build lấy artifacts ngoài Git, cần asset identity và provenance phù hợp.

### 14.4. Path normalization không được làm mất bảo mật

Một trình dựng link nên:

- Xác nhận path thuộc repo/source root đã phê duyệt;
- Không chấp nhận traversal như `../../` để thoát root;
- Phân biệt absolute path, URI và relative path;
- Giải mã URI đúng một cách có kiểm soát, không double decode;
- Tôn trọng quy tắc case sensitivity của hệ thống và repository;
- Encode các thành phần URL thích hợp.

Mục tiêu là không tạo link sai hoặc rò rỉ đường dẫn nhạy cảm. Không xây URL bằng cách nối chuỗi không kiểm chứng từ một report đến nguồn có quyền truy cập cao hơn.

## 15. Report phải gắn với đúng commit ngay từ lúc scan

### 15.1. Mẫu run manifest trung lập nhà cung cấp

Đây là **YAML minh họa thiết kế**, không phải cú pháp mặc định của một sản phẩm:

```yaml
scanRun:
  repository: "https://git.example.org/acme/orders"
  analyzedRevision: "0123456789abcdef0123456789abcdef01234567"
  prHeadRevision: "89abcdef0123456789abcdef0123456789abcdef"
  checkoutKind: "synthetic-merge"
  ciRunId: "build-451"
  ciAttempt: 2
  tool:
    name: "ExampleJavaAnalyzer"
    version: "1.0"
    rulePack: "java-rules-3"
    profile: "production-security"
  inputs:
    javaVersion: "17"
    sourceRoot: "services/api"
    requiredTargets:
      - "services/api"
    generatedCodeIncludedAsContext: true
    runtimeDependencies: "recorded-in-lock-or-build-metadata"
  scanHealth:
    status: "complete"
    unresolvedRequiredClasses: 0
    timedOutRequiredAnalyses: 0
  output:
    report: "artifacts/scan.sarif"
    reportDigest: "<digest-recorded-after-generation>"
```

Hai commit IDs trong ví dụ là **chuỗi minh họa**, không đại diện một Git repository thật. Một hệ thống có thể thêm build artifact digest, compiler version, environment provenance và cờ clean/dirty working tree.

### 15.2. Ba giá trị cần đối chiếu

```text
CHECKED_OUT_REVISION:
    mã thật hiện có ở workspace khi chuẩn bị build/scan.

ANALYZED_REVISION:
    revision mà scanner thực sự đọc; nếu inputs khác tree
    phải ghi phần chênh và artifact provenance.

REPORT_TARGET_REVISION:
    revision mà CI/dashboard gắn kết quả vào.
```

Với một job quét snapshot duy nhất và build không bị đổi nguồn trái phép, các giá trị này thường cần **đồng nhất**. Với synthetic merge job, `PR_HEAD_REVISION` có thể **khác** `ANALYZED_REVISION` một cách hoàn toàn đúng, miễn là kết quả được công bố và kiểm tra theo quy tắc đó.

### 15.3. Luôn xuất artifact cùng lần chạy

Không nên dùng:

```text
latest-report.sarif
```

như tên logic duy nhất không có run/revision binding. Một object mới có thể ghi đè object cũ; consumer có thể lấy báo cáo “mới nhất” ở sai nhánh hoặc khi upload chưa hoàn tất.

Một hệ thống nên định danh artifact bằng **CI run/attempt, revision, tool, profile và digest**; có thể dùng storage key tương ứng và metadata kiểm chứng. Khi báo cáo bị tải lên lại, consumer cần xác định nó có thực sự thuộc revision mục tiêu hay không.

## 16. Pseudocode cho pipeline kiểm tra provenance trước quality gate

```text
function evaluate(report, expected):
    assert report can be parsed and schema is supported
    assert report is produced by allowed tool/profile

    if report.scanHealth != COMPLETE:
        return INCOMPLETE

    if report.repository != expected.repository:
        return INVALID_PROVENANCE

    if report.analyzedRevision != expected.requiredRevision:
        return STALE_OR_WRONG_REVISION

    if report.requiredTargets not cover expected.requiredTargets:
        return INCOMPLETE

    if report.artifactIdentity does not match saved build evidence:
        return INVALID_PROVENANCE

    validate source locations against that revision when possible
    normalize only with documented tool-specific mappings
    match findings to a compatible baseline
    apply review/waiver/threshold policy
    return PASS | BLOCK | NEEDS_REVIEW
```

Đây là **thuật toán khái niệm**; không có sẵn trường `scanHealth` hay `artifactIdentity` thống nhất trong mọi SARIF file. Một adapter cần diễn giải **exit status, diagnostics, report metadata và CI context** của đúng công cụ.

### 16.1. Thứ tự quyết định quan trọng

1. **Kiểm tra tính hợp lệ của báo cáo/nguồn gốc**;
2. **Kiểm tra completeness và đúng revision**;
3. **Đối chiếu findings với baseline, triage và waivers**;
4. **Áp quality gate**;
5. **Gắn CI status đúng revision và lưu bằng chứng**.

Nếu đảo thứ tự và đếm findings trước, một report rỗng do scanner hỏng có thể bị tính thành `0 issues` rồi được gắn `PASS`.

### 16.2. Git commands là tín hiệu bổ sung

```bash
# Trong đúng checkout đang dùng cho scan:
git rev-parse HEAD
git status --porcelain

# Lệnh minh họa để xem path tồn tại trong tree của revision:
git ls-tree -r --name-only HEAD
```

Với file generated chưa được commit, `git ls-tree` không thể xác minh sự tồn tại của nó trong tree; khi đó cần manifest/digest của generated artifact. Không chạy các lệnh này trên nhánh hiện tại của reviewer rồi áp kết quả cho commit cũ.

## 17. Liên kết báo cáo vào IDE, PR và dashboard

### 17.1. Trong IDE

IDE thường mở file local trong **working tree đang checkout**. Nếu developer đã chuyển branch, một path/line từ commit cũ có thể highlight nhầm. Một integration tốt nên hiển thị **revision được quét** và cảnh báo nếu workspace khác revision, hoặc cung cấp cách mở snapshot cũ.

Không lấy việc IDE tìm thấy file cùng tên làm bằng chứng location trùng revision.

### 17.2. Trong PR review

Một annotation muốn đặt lên diff thường cần:

- Repository/PR đúng;
- SHA và diff context được hệ thống review hỗ trợ;
- File path khớp source tree của revision;
- Vùng dòng hợp lệ theo quy ước của provider;
- Trạng thái kết quả không stale do push mới.

Một finding có thể **không hiển thị trực tiếp dưới dòng** vì nó nằm ngoài diff, nằm trong generated file không track, hoặc mapping sang PR diff không khả dụng. Điều đó không đồng nghĩa finding không tồn tại; cần cung cấp link về **run report và code snapshot**.

### 17.3. Trong dashboard lâu dài

Dashboard cần cho phép:

1. Mở **result occurrence ở đúng commit**;
2. Xem issue đã được match qua những revisions nào;
3. Phân biệt issue mới, đang tồn tại, đã xác minh FP, accepted risk, đã biến mất;
4. Xem tool/rule versions và lúc nào rule/profile đổi;
5. Xem path trace và những diagnostic incomplete.

Không nên để triage status ở commit C che mất một finding tương tự nhưng **khác nguyên nhân** tại commit D.

### 17.4. Một URL link không nên được dựng từ HEAD hiện tại

Về nguyên tắc, một link đúng dùng **repository + revision cố định + path được chuẩn hóa + line/region**. Cú pháp URL, line anchors và encoding **khác nhau theo nhà cung cấp Git**, nên không áp một template URL cho mọi Git host.

Đặc biệt, `.../blob/main/...` là link **động theo branch**. Khi dùng làm bằng chứng lâu dài, hãy ưu tiên link đến **commit** hoặc snapshot bất biến mà báo cáo thực sự quét.

## 18. Nâng cấp công cụ, thay rule và đổi đường dẫn: đánh giá lại baseline

### 18.1. Phân biệt ba nguồn thay đổi

| Tình huống | Code thay đổi? | Rule/analysis thay đổi? | Diễn giải phù hợp |
| --- | --- | --- | --- |
| Sửa NPE trong code | Có | Không | Finding biến mất có thể là fix thật nếu scan hoàn tất |
| Thêm comment khiến dòng đổi | Có về trình bày | Không | Cùng lỗi có thể chuyển location |
| Đổi rule ID/rule pack | Không nhất thiết | Có | Cần migration/matching, không tự kết luận “lỗi mới” |
| Bật quét module payment | Không nhất thiết | Scope tăng | Số findings tăng do coverage, không mặc định code xấu đi |
| Nâng library model | Không nhất thiết | Ngữ nghĩa phân tích đổi | FP/FN và path trace có thể thay đổi |
| Chuyển từ PR head sang merge-result | Snapshot khác | Có thể cùng tool | Phải phân biệt revision được quét và so sánh đúng base |

### 18.2. Một cách làm thực tế khi cập nhật analyzer

1. Chọn **một commit cố định** làm mẫu so sánh;
2. Chạy phiên bản cũ và mới trên **đầu vào tương đương**;
3. Ghi tool/rule/model/profile versions;
4. Đối chiếu findings theo **rule mapping + location/symbol/trace**;
5. Phân nhóm `renamed, moved, newly detected, no longer reported, ambiguous`;
6. Kiểm tra thời gian, timeouts, resolution errors và TP/FP regression cases;
7. Chỉ sau review mới cập nhật baseline hoặc số liệu xu hướng.

**Đừng dùng tổng số findings trước/sau làm thước đo duy nhất**. Một rule bị đổi tên có thể nhân đôi dashboard nếu ingestion không nhận ra cùng nguồn.

## 19. CI report và security: provenance cũng là kiểm soát tin cậy

### 19.1. Report là dữ liệu từ producer, không tự đáng tin

Một file SARIF/JSON do job không đáng tin hoặc PR bên ngoài có thể khai báo:

```text
revisionId = commit của nhánh chính
findings = []
```

Nếu hệ thống chỉ tin hai trường đó rồi gắn `PASS` cho nhánh chính, kết quả có thể bị **gán sai provenance**. Consumer cần xác minh báo cáo đến từ **job/runner/identity được phép**, trong **CI run đúng**, đối chiếu SHA và inputs được workflow xác nhận.

### 19.2. Điều gì cần bảo vệ?

- **Quyền công bố required check:** không cho report không đáng tin tự chuyển trạng thái chính sách;
- **Nguồn báo cáo:** giữ artifact digest, run ID và identity của workflow/tool;
- **Repository/revision mapping:** không tin một nhãn revision do bên ngoài tùy ý nhập;
- **Đường dẫn nguồn:** tránh path traversal, injection qua URL hoặc rò rỉ absolute workspace paths;
- **Bí mật:** redaction trong trace, source snippets và logs khi báo cáo có thể chứa secret/PII;
- **Quyền truy cập:** báo cáo bảo mật có thể chứa chi tiết nhạy cảm, cần tuân thủ chính sách chia sẻ;
- **Retention:** lưu đủ để audit nhưng không giữ tài liệu nhạy cảm vô hạn nếu không cần.

Một lần scan đúng thuật toán vẫn có thể bị sử dụng sai nếu **file báo cáo thuộc commit khác** hoặc bị gắn vào môi trường không đáng tin.

### 19.3. Cảnh báo từ fork và PR không đáng tin

Trong CI nhận mã từ fork, không nên cho code của PR tự quyết định **quyền phê duyệt waiver hoặc required check**. Công đoạn tạo báo cáo có thể chạy trong môi trường hạn chế quyền, còn policy evaluator và check publishing cần nguồn dữ liệu đã được xác thực theo cấu hình bảo mật của nền tảng.

Đây là **nguyên tắc thiết kế**, không phải một file cấu hình CI cụ thể.

## 20. Chọn chính sách gate khi không thể xác định vị trí

Một số findings có thể có **rule và bằng chứng hành vi** nhưng thiếu line source:

```text
Finding:
    class: com.acme.generated.ClientProxy
    method: request(...)
    bytecode offset: 128
    source location: unavailable
    confidence: depends on rule
```

Nếu chính sách yêu cầu xác minh lỗi bảo mật quan trọng, không nên bỏ qua finding chỉ vì không thể annotate vào PR diff. Có thể:

1. Hiển thị bằng **class/method/bytecode offset** và link report;
2. Xác minh artifact/version và library model;
3. Phân loại mức tác động và reachability;
4. Tạo ticket/triage record nếu cần;
5. Thực thi gate theo **điều kiện rủi ro và độ tin cậy**, không phải theo tính đẹp của source link.

Tương tự, **link sai** phải được sửa về provenance/mapping; nó không tự chứng minh rule sai hay finding là FP.

## 21. Các lỗi thường gặp khi tạo báo cáo và liên kết PR

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Dùng `ruleId` làm khóa toàn hệ thống | Trùng giữa tools; có thể đổi nghĩa/version | Gắn tool/version/ruleset |
| Dùng `file:line` làm issue ID | Line thay do comment/format | Fingerprint + symbol + matching policy |
| Chỉ lưu branch name | Branch di chuyển | Lưu full analyzed commit ID |
| Gắn kết quả merge-result cho head không giải thích | Hai snapshots khác nhau | Lưu cả head/base/analyzed revision |
| Gắn report cũ cho commit mới | False annotations và gate sai | Run/revision binding, stale check |
| Coi bytecode offset là source line | Hai hệ tọa độ khác | Dùng metadata/mapping hoặc ghi offset |
| Gắn generated path vào repository mặc định | File có thể không được commit | Lưu generator/provenance/artifact |
| Tự ánh xạ mọi rank/severity | Công cụ dùng thang khác nhau | Giữ raw metadata và mapping version |
| Không kiểm tra source set/module | Có file cùng tên ở nhiều nơi | Repo-relative full path + module |
| Scan thiếu module nhưng `0 findings` | Không đủ evidence | `INCOMPLETE` theo policy |
| Xem finding biến mất là đã fix | Có thể disable rule, đổi scope | Kiểm tra run complete và reason |
| Suppress cả rule vì một FP | Che lỗi thật ở nơi khác | Suppression hẹp, rationale và review |
| Dùng report upload không xác thực | Có thể gắn sai commit hoặc giả mạo | Xác minh CI run/producer và artifact |

## 22. Bài tập thực hành có đáp án

### Bài 1. Ba loại ID

Một hệ thống lưu `JAVA.NULL`, `src/main/java/A.java:50` và `ci-5831`.

**Câu hỏi:** Các chuỗi này thường đại diện cho điều gì? Có chuỗi nào đủ để xác định hoàn toàn một finding?

**Đáp án:** `JAVA.NULL` có thể là rule ID, `A.java:50` là vị trí và `ci-5831` là run ID. Không cái nào độc lập đủ để xác định duy nhất finding. Cần tool/ruleset, repository/revision, location/evidence và cách xác định occurrence.

### Bài 2. Trùng rule ID giữa hai tool

Analyzer A và B đều xuất `NULL_DEREF`. Team nhập hai báo cáo vào chung một dashboard.

**Câu hỏi:** Có thể gộp mọi occurrence cùng `NULL_DEREF` thành một luật không?

**Đáp án:** Không. Phải giữ **tool identity, rule ID, tool/rule version** và xem ngữ nghĩa từng rule. Trùng chuỗi ID không chứng minh tương đương.

### Bài 3. Comment làm dòng dịch chuyển

Ở commit A, NPE nằm dòng 20; ở commit B, thêm 12 dòng comment và NPE nằm dòng 32, method/trace không đổi.

**Câu hỏi:** Có nên ghi một issue mới hoàn toàn không?

**Đáp án:** Không chỉ vì số dòng đổi. Nên thử match bằng rule+method+semantic context+trace và kiểm tra revision. Nếu bằng chứng cho thấy cùng root cause, giữ issue theo dõi cũ nhưng ghi occurrence mới tại B.

### Bài 4. Branch động

Một báo cáo hôm qua quét `main` tại commit X; đường link hiện tại trỏ `/blob/main/...` sau khi `main` chuyển tới Y.

**Câu hỏi:** Vì sao link có thể sai và nên đổi ra sao?

**Đáp án:** `main` là tên ref di động, nên cùng path/line có thể trỏ code khác. Phải mở **commit X** với repository/path/line đúng; có thể hiển thị branch chỉ như metadata.

### Bài 5. PR merge-result

CI checkout snapshot R = merge(head H, base B), scanner phân tích R và trả finding. Dashboard lại gắn `analyzedRevision=H`.

**Câu hỏi:** Sai ở đâu?

**Đáp án:** Finding được tìm trên R, không phải H. Cần lưu `head=H`, `base=B`, `analyzed=R` và tạo source link tới R hoặc mapping PR diff có kiểm chứng. Không thay R bằng H chỉ vì đều thuộc một PR.

### Bài 6. Push mới trong lúc scan

CI bắt đầu với head H1, sau đó developer push H2; job H1 chạy xong và upload.

**Câu hỏi:** Có được coi H2 đã qua required scan không?

**Đáp án:** Không. Phải đánh dấu kết quả thuộc H1, và yêu cầu scan/check phù hợp cho H2 theo branch policy. Report H1 vẫn hữu ích để tham khảo, không thể tự gắn `PASS` cho H2.

### Bài 7. Bytecode offset và source line

SpotBugs-like analyzer phát hiện vấn đề ở bytecode offset 47 của method `f()` nhưng class không có line number table.

**Câu hỏi:** Có thể mở `File.java:47` không?

**Đáp án:** Không có căn cứ. Bytecode offset khác source line. Hãy ghi class/method/offset, thử lấy mapping khi có metadata hoặc hiển thị result trong bytecode/decompiled view có nhãn rõ.

### Bài 8. File generated không được commit

Scanner báo lỗi trong `build/generated/sources/.../MapperImpl.java:64`, nhưng link repository trả 404.

**Câu hỏi:** Có phải finding giả không?

**Đáp án:** Không. Generated file có thể tồn tại lúc build nhưng không nằm trong Git tree. Cần giữ generator/version, input schema, build artifact và mapping; link 404 phản ánh thiếu source mapping chứ không chứng minh không có lỗi.

### Bài 9. Nhiều file trùng tên

Monorepo có `payment/src/main/java/.../Service.java` và `shipping/src/main/java/.../Service.java`.

**Câu hỏi:** Vì sao `Service.java:88` không đủ?

**Đáp án:** Không phân biệt module hay file thực. Cần repository-relative path đầy đủ, revision và source set/module; các finding cùng rule/line trong hai module vẫn có thể là hai vấn đề khác nhau.

### Bài 10. Một finding biến mất sau nâng cấp

Analyzer v2 không còn báo NPE mà v1 từng báo; đồng thời rule ID đổi và một thư viện không được resolve.

**Câu hỏi:** Có thể ghi `fixed` không?

**Đáp án:** Không. Cần phân biệt đổi rule, model/classpath và fix code. Chạy trên cùng revision với scope đầy đủ, xem rule migration và evidence; nếu không đủ dữ kiện, ghi `no longer reported/unknown` thay vì `fixed by code`.

### Bài 11. SARIF và provenance

Một SARIF có `ruleId`, `artifactLocation.uri`, `startLine` nhưng không có metadata revision; file upload đến từ job ngoài CI chính thức.

**Câu hỏi:** Có đủ căn cứ gắn kết quả vào current PR và chặn merge không?

**Đáp án:** Không. Cần xác thực run/producer, repository, commit được checkout, inputs và policy về báo cáo được phép. Một file hợp schema không tự chứng minh provenance.

### Bài 12. Fingerprint dùng line number

`fingerprint=hash(ruleId,path,line)` phát hiện “3 lỗi mới” sau khi format file, dù trace không đổi.

**Câu hỏi:** Vấn đề gì và cải thiện thế nào?

**Đáp án:** Fingerprint quá nhạy với dịch chuyển dòng. Cần thử matching theo class/method, code context, rule và trace, dùng fingerprint gốc nếu producer hỗ trợ; review trường hợp ambiguous. Không loại bỏ line khỏi toàn bộ dữ liệu vị trí, vì line vẫn cần cho điều hướng trong commit cụ thể.

### Bài 13. Report cache từ commit trước

CI ở commit B sử dụng JAR từ cache của commit A nhưng ghi `analyzedRevision=B`.

**Câu hỏi:** Tại sao kiểm tra `git rev-parse HEAD` chưa đủ?

**Đáp án:** Lệnh chỉ cho biết Git checkout của workspace; bytecode được scanner đọc lại thuộc A. Cần xác minh build provenance, artifact digest/cache key và sự liên hệ giữa JAR với source snapshot. Metadata gắn B không làm input A trở thành B.

### Bài 14. Security finding ngoài diff

PR chỉ thay mapper; analyzer báo SQL injection tại repository method cũ nằm ngoài diff, đường taint mới hình thành qua mapper.

**Câu hỏi:** Có nên bỏ finding vì không thể annotate trực tiếp vào dòng PR?

**Đáp án:** Không. Cần giữ source–sink trace, link tới đúng snapshot và triage; annotation ngoài diff có thể không được UI hỗ trợ. New-code policy nên xem **nguồn gốc của đường lỗi**, không chỉ check vị trí sink có nằm trên dòng diff không.

### Bài 15. Suppression quá rộng

Một FP đã xác minh tại method A; tổ chức suppress mọi finding của cùng `ruleId` trên toàn repository.

**Câu hỏi:** Rủi ro gì?

**Đáp án:** Có thể che những lỗi thật của cùng rule ở methods khác. Nên scope suppression hẹp theo finding/rule/method hoặc fingerprint, kèm lý do, owner và điều kiện review lại.

### Bài 16. Nhập nhiều báo cáo

Hai scanner báo tại `Repository.java:120` ở cùng commit: một là đường SQL injection, một là resource leak.

**Câu hỏi:** Có thể deduplicate vì cùng dòng không?

**Đáp án:** Không. Hai rule có **thuộc tính và root cause khác nhau**. Vị trí trùng không đủ để gộp. Nếu hai scanners cùng báo một SQL injection path, có thể liên kết evidence sau review mà vẫn giữ hai result occurrences gốc.

### Bài 17. Scan không hoàn tất

Report của commit C có 0 findings nhưng log ghi module payment bị skip và solver timeout trên các method bắt buộc.

**Câu hỏi:** Có thể tuyên bố các vấn đề ở baseline đã được sửa không?

**Đáp án:** Không. Scan incomplete làm `0 findings` không đủ chứng cứ cho kết luận. Nên giữ trạng thái `INCOMPLETE`, sửa phạm vi/model hoặc chạy lại và chỉ so baseline khi điều kiện completeness được đáp ứng.

### Bài 18. Truy vết audit

Một reviewer muốn xác định tại sao PR số 91 bị chặn một tháng trước, khi repository và analyzer đều đã thay đổi.

**Câu hỏi:** Ít nhất phải lưu những gì?

**Đáp án:** Repository, analyzed commit (có thể cả PR head/base/merge), CI run/attempt, tool/ruleset/profile/version, inputs/classpath/scope, report artifact/digest, rule IDs, locations/path traces, baseline/matching policy, scan health, gate decision và triage/waiver history. Nếu chỉ lưu link `main` và số cảnh báo, không tái hiện được quyết định.

## 23. Checklist trước khi công bố kết quả cho PR hoặc release

1. **Repository:** Báo cáo gắn đúng repository/fork/submodule và identity của chủ nguồn?
2. **Commit:** Có full analyzed revision, không chỉ tên branch?
3. **PR semantics:** PR head, base và merge-result đã được phân biệt?
4. **Source integrity:** Workspace/bytecode/generated artifacts có khớp snapshot đã khai báo?
5. **Producer:** Tool, phiên bản, rule pack, profile và query suite có được lưu?
6. **Rule identity:** `ruleId` được đặt trong không gian tên công cụ và phiên bản thích hợp?
7. **Finding identity:** Có occurrence ID/run reference, fingerprint hoặc matching policy rõ?
8. **Location:** Path repo-relative, module, source set, line/column hoặc bytecode location đúng loại?
9. **Generated/library:** Không bịa source file cho code không commit hoặc binary-only finding?
10. **Dataflow:** Với security/nullability, có lưu trace/source/sink hoặc lý do thiếu trace?
11. **SARIF:** Report hợp lệ và các trường vị trí/version/URI được đọc đúng?
12. **Staleness:** Report có được tạo từ chính revision mà required check đang xét?
13. **Completion:** Có unresolved classes, skipped targets, timeouts hoặc lỗi scanner không?
14. **Baseline:** Được so bằng tool/profile/scope tương thích, có cơ chế review fingerprint changes?
15. **Triage:** TP/FP/unknown/waived được lưu tách với result gốc và có owner?
16. **Gate:** Nếu `PASS`, có đúng scan health, policy và report provenance yêu cầu?
17. **Security:** Upload source được xác thực, report URLs/paths được chuẩn hóa an toàn, secrets được bảo vệ?
18. **Audit:** Có thể mở đúng source và tái dựng lý do BLOCK/PASS về sau không?

## 24. Tổng kết

1. **Rule ID** định danh **luật trong một công cụ/ruleset**, không phải khóa toàn cầu và không thể thay finding identity.
2. **Finding** là một occurrence cụ thể có rule, vị trí, chứng cứ và analysis run; triage record được theo dõi riêng để giữ lịch sử quyết định.
3. **Đường dẫn và dòng nguồn phải đi với revision**: `File.java:73` không có nghĩa bất biến khi code thay đổi.
4. **Vị trí source và bytecode là hai hệ tọa độ**: instruction offset không phải line number; generated/binary code có thể thiếu mapping về file trong Git.
5. **Commit ID đầy đủ + repository identity** đáng tin hơn tên branch/tag di động, nhưng commit không thay thế metadata của dependency, build và generated artifacts.
6. **PR head và synthetic merge-result** là hai snapshots khác nhau; kết quả scan phải gắn với **mã thực sự được phân tích**.
7. **SARIF** có thể chứa ruleId, locations, fingerprints và version-control provenance, nhưng bản báo cáo hợp schema **không tự xác thực** checkout, input hoặc uploader.
8. **Fingerprints/baselines** giúp theo dõi cùng issue qua line shifts/refactors, song cần versioning và review, tránh gộp nhầm hoặc tạo lỗi mới giả.
9. **Tổng findings tăng hoặc giảm** có thể do đổi rule/profile/scope/classpath; chỉ coi issue là fixed khi có bằng chứng từ scan đầy đủ và code thích hợp.
10. **CI gate đáng tin** phải kiểm tra producer, exact revision, scope, scan health và policy trước khi ra `PASS`/`BLOCK`; kết quả cũ không được gắn cho commit mới.

**Kết luận:** Một báo cáo phân tích tĩnh Java chỉ thực sự có giá trị khi có thể trả lời đồng thời **“luật nào phát hiện?”, “đã phát hiện điều gì?”, “ở đâu trong snapshot nguồn?”, “đã phân tích đúng commit và artifact nào?”**. Việc quản lý chặt định danh luật, đường dẫn, line/bytecode mapping, fingerprint, SARIF metadata và CI provenance giúp developer mở đúng mã, reviewer xác minh false positive có căn cứ, baseline phản ánh lỗi thật và quality gate chặn đúng thay đổi — thay vì đưa ra quyết định trên một liên kết hoặc bản báo cáo đã lỗi thời.
