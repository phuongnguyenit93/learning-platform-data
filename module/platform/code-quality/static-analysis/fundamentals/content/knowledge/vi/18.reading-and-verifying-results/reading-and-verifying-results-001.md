# Cấu trúc kết quả: luật, thông báo, vị trí và mức phân loại

Khi công cụ phân tích tĩnh Java hiển thị “Possible null dereference”, “Resource may not be closed” hoặc “Untrusted data reaches SQL”, điều quan trọng không chỉ là **số lượng warning**. Người đọc phải hiểu: **luật nào phát hiện, thông báo khẳng định điều gì, vị trí nào liên quan, mức phân loại có ý nghĩa ra sao, và bằng chứng nào giúp xác minh**.

Một cảnh báo chỉ hữu ích nếu có thể chuyển thành câu hỏi cụ thể: “Trên đường nào `text` có thể bằng `null` trước `text.length()`?”, “`InputStream` có còn thuộc trách nhiệm đóng của phương thức này không?”, “Đầu vào chưa tin cậy có thực sự được nối thành cú pháp SQL không?”.

Bài học thuộc chương **Đọc và xác minh kết quả** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Chúng ta sẽ tìm hiểu cách đọc một finding khi công cụ phân tích mã nguồn hoặc bytecode Java, phân biệt rule, message, location, severity/category/confidence và trạng thái quản lý, đối chiếu đường chứng minh, nhận diện **false positive**, rồi sử dụng kết quả trong IDE, build và CI.

## 1. Finding là một chẩn đoán, không phải phán quyết

Một **finding** (cũng có thể được gọi là *diagnostic*, *issue*, *warning* hoặc *alert*) là bản ghi mà công cụ tạo ra khi thấy một hiện tượng có khả năng vi phạm quy tắc.

Ví dụ:

~~~java
public final class Example {
    static int length(boolean skip) {
        String text = null;
        if (!skip) {
            text = "ok";
        }
        return text.length();
    }
}
~~~

Nếu `skip == true`, nhánh gán `"ok"` không chạy và `text` giữ `null`. Lệnh `text.length()` vì vậy ném `NullPointerException`. Nếu `skip == false`, `text` đã được gán non-null trước khi dùng.

Một thông báo **minh họa**:

~~~text
Example.java:7:12: warning [JAVA_NULL_DEREFERENCE]
Possible null dereference: 'text' may be null at length().
Path: text = null -> skip == true -> text.length()
~~~

Tên rule và format trên là **giả định để học**, không phải output nguyên văn của SpotBugs, PMD, SonarQube hay một analyzer khác. Từng công cụ có rule ID, hệ phân loại và cách xuất thông báo riêng.

Trong ví dụ, ta có thể chứng minh đường lỗi bằng `skip = true`. Trong chương trình phức tạp, finding có thể chỉ biểu thị **khả năng** theo các giả định mà bộ phân tích sử dụng. Không nên coi mọi warning chắc chắn xảy ra ở tất cả lần chạy.

## 2. Anatomy của một bản ghi phân tích tĩnh

| Thành phần | Giải thích | Ví dụ |
| --- | --- | --- |
| **Rule ID / key** | Mã định danh luật phát hiện | `JAVA_NULL_DEREFERENCE` |
| **Message** | Phát biểu về hiện tượng tại vị trí cụ thể | “`text` có thể null ở `length()`.” |
| **Primary location** | Vị trí công cụ chọn làm điểm báo chính | `Example.java:7:12` |
| **Severity / level** | Mức cảnh báo trong hệ của công cụ | `warning` |
| **Category / kind** | Nhóm về bản chất vấn đề | `Correctness` |
| **Evidence / trace** | Dữ kiện và đường đi dẫn đến kết luận | `skip == true → text == null` |
| **Related locations** | Các điểm khác liên quan đến nguyên nhân | Dòng khai báo `text`, điều kiện `if` |
| **Confidence** | Mức chắc chắn, nếu công cụ có trường riêng | Có thể không được cung cấp |
| **Rule metadata** | Tài liệu, mục đích, ví dụ và cách sửa | Mô tả về null dereference |
| **Status** | Trạng thái theo quy trình triage | New, Reviewed, Suppressed… |
| **Fingerprint** | Thông tin nhận diện finding giữa các lần chạy | Giá trị tùy analyzer/platform |

**Không phải công cụ nào cũng cung cấp đầy đủ các trường.** IDE có thể chỉ gạch chân một biểu thức; CLI có thể xuất một dòng text; kết quả JSON/SARIF có thể lưu nhiều metadata và vị trí.

~~~mermaid
flowchart LR
    A["Java source / bytecode"] --> B["Rules + CFG + data flow"]
    B --> C["Finding"]
    C --> D["Rule + message"]
    C --> E["Location + evidence"]
    C --> F["Classification"]
    D --> G["IDE / CLI / CI"]
    E --> G
    F --> G
~~~

Chính sách cho phép cảnh báo làm **fail build** thuộc quy trình CI; không có nghĩa một warning bất kỳ tự động là một lỗi nghiêm trọng trong sản phẩm.

## 3. Rule ID: công cụ đang kiểm tra thuộc tính gì?

**Rule ID** là khóa tra cứu luật. Nó thường giúp tìm tài liệu về hành vi cần phát hiện, điều kiện kích hoạt, ngoại lệ, hướng sửa và hạn chế của thuật toán.

Các tên minh họa:

~~~text
JAVA_NULL_DEREFERENCE
JAVA_RESOURCE_LEAK
JAVA_UNTRUSTED_SQL
JAVA_IGNORED_RETURN_VALUE
~~~

Hai finding có từ “null” trong message chưa chắc thuộc cùng rule:

- Dereference một receiver có thể bằng `null`.
- Trả `null` trái contract non-null.
- Truyền `null` vào tham số yêu cầu non-null.
- Kiểm tra `null` dư thừa.
- Sử dụng biến trước khi một phép gán cần thiết được thực hiện.

Khi triage, nên tra **đúng rule ID trên đúng phiên bản công cụ** và trả lời:

1. Luật kiểm tra tính đúng đắn, bảo mật, hiệu năng hay convention?
2. Phát hiện dựa vào syntax pattern, data flow, typestate hay taint?
3. Nó có hiểu ngoại lệ, alias, đa hình, callback và thư viện không?
4. Severity/confidence mặc định đến từ đâu?
5. Nó có tài liệu về trường hợp không báo hoặc báo thừa không?
6. Có thể cấu hình độ nhạy, model API hoặc suppression không?

**Không tắt toàn bộ luật chỉ vì một cảnh báo chưa rõ.** Cần điều tra trước xem đây là lỗi thật, thiếu contract hay giới hạn mô hình.

## 4. Message: hiểu chính xác mức khẳng định

Message giải thích lỗi bằng ngôn ngữ con người, nhưng cách diễn đạt có ý nghĩa khác nhau.

| Cách viết | Cách hiểu cẩn trọng |
| --- | --- |
| “May be null” | Có đường hoặc trạng thái trừu tượng cho phép `null` theo mô hình. |
| “Always null here” | Bộ phân tích khẳng định `null` tại điểm dùng trong phạm vi đã xét. |
| “Potential resource leak” | Có thể kết thúc ownership khi nghĩa vụ cleanup chưa được thực hiện. |
| “Untrusted data reaches sink” | Có đường dữ liệu source → sink theo model. |
| “Avoid API X” | Có thể là một quy tắc phong cách/chính sách, không phải lỗi runtime. |

Từ *may*, *possible*, *always* hoặc *potential* gợi ý mức chắc chắn, nhưng **không có chuẩn bắt buộc mọi analyzer hiểu chúng giống nhau**. Cần xem tài liệu của rule.

Một message tốt giúp nhận diện: **đối tượng nào**, **điều gì có thể sai**, **ở đâu**, **đường nào**, và **cách khắc phục sơ bộ**. Tuy nhiên, message thường không đủ chỗ chứa toàn bộ đường chứng minh; cần xem trace và related locations.

### Phân biệt điểm phát tác với nguyên nhân

Trong `Example.length`, vị trí NPE là `text.length()`, nhưng nguyên nhân là **nhánh `skip == true` không gán non-null cho `text`**. Một phép sửa có thể là trả kết quả sớm khi `skip` đúng, không nhất thiết chèn `if (text != null)` ngay tại marker.

Chẩn đoán chỉ ra **điểm dùng nguy hiểm**; sửa ở đâu còn tùy ý định nghiệp vụ.

## 5. Primary location: file, dòng, cột, vùng đánh dấu

Một location có thể gồm:

~~~text
file:        src/main/java/example/Example.java
startLine:   7
startColumn: 12
endLine:     7
endColumn:   24
~~~

Các tọa độ trên chỉ minh họa vị trí biểu thức; vùng kết thúc tùy cách tool chọn token và quy ước vị trí. Trong source của `Example`, `text` bắt đầu ở cột 12 nếu đếm từ 1 với khoảng trắng như ví dụ.

Cần phân biệt:

- **Artifact URI/file path:** đường dẫn tương đối, tuyệt đối hoặc URI.
- **Line/column:** tọa độ trong file, quy ước chỉ số phụ thuộc định dạng.
- **Region:** phạm vi biểu thức, token hoặc câu lệnh được đánh dấu.
- **Primary location:** marker chính, không nhất thiết là nơi nguồn dữ liệu phát sinh.
- **Related locations:** các điểm giúp giải thích hành trình tới marker.

### Khi analyzer làm việc trên bytecode

Một công cụ đọc `.class` có thể thấy JVM instruction, constant pool và metadata dòng nguồn nếu class file giữ thông tin cần thiết. Nếu thiếu line mapping hoặc code do compiler sinh, kết quả có thể chỉ trỏ đến:

- Tên class và method.
- Offset instruction hoặc bytecode location.
- Một dòng source gần đúng.
- Call site hoặc phương thức được suy ra.

**Thiếu line number không tự làm finding sai.** Nhưng nó tăng công sức định vị và tái hiện. Cần xác minh phiên bản class được phân tích có khớp source đang mở không.

## 6. Related locations và trace

Một finding liên phương thức có thể gắn với nhiều điểm:

~~~java
static String normalize(String text) {
    return text.trim();
}

static int count(String input, boolean skip) {
    String value = null;
    if (!skip) {
        value = normalize(input);
    }
    return value.length();
}
~~~

Có ít nhất hai đường NPE cần phân biệt:

1. `skip == true`: bỏ qua lời gọi `normalize`, `value` còn `null`, lỗi tại `value.length()`.
2. `skip == false` và `input == null`: `normalize(input)` đi vào `text.trim()` với `text == null` và ném NPE **trước khi trả về caller**.

Một trace cho đường đầu:

~~~text
1. value = null
2. Branch skip == true
3. Assignment value = normalize(input) is skipped
4. value.length() dereferences null
~~~

Nhìn mỗi từ “NPE” có thể nhầm hai cảnh báo. Đường điều kiện và location giúp xác định chính xác.

### Các loại trace

| Loại | Câu hỏi |
| --- | --- |
| **Control-flow trace** | Các nhánh, vòng lặp và exception nào được đi qua? |
| **Data-flow trace** | Giá trị được tạo và truyền qua biến, field, call thế nào? |
| **Taint trace** | Source, propagation, sanitizer và sink ở đâu? |
| **Typestate trace** | Resource mở, dùng, đóng, chuyển owner vào lúc nào? |
| **Call trace** | Caller/callee và target đa hình nào liên quan? |

Với nullness, cần hiểu cả `value == null` và đường đạt tới dereference. Với taint, cần kiểm tra dữ liệu tới sink và có biện pháp bảo vệ nào phù hợp. Trace có thể chỉ một đường minh họa, **không nhất thiết liệt kê mọi đường lỗi**.

## 7. Mức phân loại: severity không phải priority

Nhiều báo cáo thể hiện các trường có tên gần giống nhau nhưng trả lời câu hỏi khác nhau.

- **Severity:** mức nghiêm trọng của finding theo thang công cụ/cấu hình.
- **Category/kind:** nhóm vấn đề: correctness, security, reliability, maintainability, style…
- **Confidence/certainty:** mức chắc chắn của kết luận, nếu analyzer có đánh giá riêng.
- **Priority:** thứ tự đội ngũ nên xử lý theo bối cảnh hệ thống và chính sách.
- **Status:** finding đang new, reviewed, fixed hay suppressed theo quy trình.

| Trường | Ví dụ | Điều không được suy ra |
| --- | --- | --- |
| Severity = High | Nếu vấn đề là thật, mức ảnh hưởng có thể cao theo policy | Không có nghĩa bằng chứng chắc chắn cao. |
| Confidence = Low | Công cụ còn nhiều giả định hoặc bằng chứng hạn chế | Không có nghĩa ảnh hưởng nếu lỗi thật là thấp. |
| Category = Security | Rule liên quan vấn đề an toàn | Không chứng minh đã có khai thác thực tế. |
| Priority = P1 | Nhóm quyết định xử lý sớm | Không bắt buộc bằng severity trong analyzer. |
| Status = Suppressed | Công cụ/nền tảng đang ẩn hoặc bỏ qua issue | Không có nghĩa code đã được sửa. |

### Không quy đổi giữa các công cụ mà không có bảng ánh xạ

Một hệ dùng `error / warning / note`, hệ khác dùng `blocker / critical / major / minor / info`, hệ khác nữa dùng `high / medium / low`.

Các nhãn này **không tự tương đương**. Nếu phải tổng hợp trong CI, cần một bảng ánh xạ rõ ràng và giữ thông tin mức gốc. Một finding `warning` có thể cần ưu tiên rất cao nếu nó nằm trên đường truy cập dữ liệu nhạy cảm.

**Không được tự sinh confidence từ severity.** Hai khái niệm khác nhau, và công cụ có thể không cung cấp confidence.

## 8. Category: bug, security, code smell hay style?

| Nhóm | Ví dụ | Kiểm tra phù hợp |
| --- | --- | --- |
| **Correctness / Bug** | Null dereference, chia cho 0 | Tái dựng trạng thái và đường khả thi. |
| **Security** | Dữ liệu không tin cậy tới SQL sink | Truy source, sink, trust boundary và validation. |
| **Reliability** | Rò rỉ tài nguyên trên exception path | CFG ngoại lệ và ownership. |
| **Maintainability** | Hàm quá phức tạp, duplicate code | Đánh giá tác động bảo trì. |
| **Performance** | Cấp phát/chuỗi thao tác không hiệu quả | Xem workload và đường nóng thực tế. |
| **Style** | Quy tắc naming hoặc formatting | Xem convention dự án. |

Một “Security Hotspot” trong một số hệ sinh thái có thể là **vị trí cần rà soát**, không đồng nghĩa rule đã chứng minh một vulnerability. Tên taxonomy khác nhau theo sản phẩm; phải hiểu định nghĩa cụ thể.

Một rule được gắn **CWE** giúp liên hệ với nhóm điểm yếu bảo mật, nhưng không tự chứng minh finding tại file đang xét là lỗ hổng có thể khai thác. Vẫn cần xác minh dữ liệu và điều kiện chương trình.

## 9. Ví dụ diễn giải một finding đầy đủ

| Thành phần | Giá trị minh họa |
| --- | --- |
| Rule ID | `JAVA_NULL_DEREFERENCE` |
| Message | `text may be null at length()` |
| Location | `Example.java:7:12` |
| Category | `Correctness` |
| Level | `warning` |
| Confidence | Không được cung cấp |
| Trace | `text = null → skip = true → text.length()` |
| Counterexample | `skip = true` |
| Priority xử lý | Phải xác định từ ngữ cảnh sản phẩm |
| Fix | Xử lý nhánh `skip` trước dereference |

Nếu method được gọi trên một tuyến xử lý trọng yếu, nhóm có thể ưu tiên sửa ngay. Nếu là helper không được gọi trong build hiện tại, mức ưu tiên có thể khác. **Severity do tool gán không tự phản ánh tần suất thực thi**.

## 10. Ví dụ định dạng máy đọc được: SARIF

Một số công cụ có thể xuất **SARIF** (*Static Analysis Results Interchange Format*). Ví dụ tối giản sau dùng cấu trúc thông dụng của SARIF `2.1.0` để mô tả finding ở `Example.java`:

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "TeachingAnalyzer",
          "rules": [
            {
              "id": "JAVA_NULL_DEREFERENCE",
              "shortDescription": {
                "text": "Possible null dereference"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "JAVA_NULL_DEREFERENCE",
          "level": "warning",
          "message": {
            "text": "Variable 'text' may be null at length()."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/example/Example.java"
                },
                "region": {
                  "startLine": 7,
                  "startColumn": 12
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
~~~

Đây là **bản ghi minh họa**, không phải dữ liệu lấy từ một lần chạy công cụ thật. Các trường quan trọng:

- `runs[]` chứa thông tin một lần phân tích.
- `tool.driver` mô tả producer và danh sách rule.
- `results[]` là các finding.
- `ruleId` liên kết kết quả với metadata của rule.
- `level` là mức kết quả trong schema, **không phải priority kinh doanh**.
- `message.text` là thông báo.
- `locations[].physicalLocation` nêu artifact và vùng nguồn.

Báo cáo thực tế có thể bổ sung fingerprint, related locations, code flow hoặc properties. **Không được mặc định SARIF nào cũng có path trace, confidence hay cùng cách map severity.** Định dạng trao đổi không quyết định thuật toán phân tích.

### Ích lợi trong quy trình

Dữ liệu có cấu trúc cho phép hệ thống:

1. Đặt annotation lên file/dòng của pull request.
2. Nhóm finding theo rule ID.
3. So sánh kết quả giữa commit/baseline.
4. Tính toán tập warning mới theo chính sách.
5. Lưu metadata công cụ và truy vết quá trình xử lý.

Nhưng muốn so sánh hợp lệ vẫn phải đảm bảo **cùng phạm vi phân tích, JDK, classpath, phiên bản tool và cấu hình rule** ở mức có thể.

## 11. Source, propagation và sink có thể nằm ở nhiều vị trí

Xét mã JDBC:

~~~java
import java.sql.SQLException;
import java.sql.Statement;

static void find(Statement statement, String fromRequest)
        throws SQLException {
    String name = fromRequest.trim();
    String query =
        "SELECT id FROM users WHERE name = '" + name + "'";
    statement.executeQuery(query);
}
~~~

Nếu `fromRequest` đến từ request chưa tin cậy, một trace có thể gồm:

~~~text
SOURCE:      fromRequest
PROPAGATION: name = fromRequest.trim()
PROPAGATION: query built by string concatenation
SINK:        Statement.executeQuery(query)
~~~

`trim()` chỉ loại khoảng trắng, không phải biện pháp bảo đảm chống SQL injection. Một finding có thể được đặt tại **sink** `executeQuery` dù nguyên nhân thuộc **cách xây query** trước đó.

Sửa thích hợp với giá trị SQL là dùng `PreparedStatement` và bind parameter, thay vì ghép trực tiếp input vào cú pháp SQL.

**Primary location không nhất thiết là dòng nên sửa.** Với nullness, sửa guard; với taint, sửa cách dùng dữ liệu tại sink hoặc contract đường truyền; với resource leak, sửa ownership/cleanup.

## 12. Từ finding sang điều kiện có thể kiểm chứng

Một cách triage chặt chẽ là chuyển message thành **mệnh đề có đường đi**.

| Message | Mệnh đề cần kiểm tra |
| --- | --- |
| “Possible null dereference” | Tồn tại đường đến dereference với `receiver == null`? |
| “Possible division by zero” | Tồn tại đường đến phép chia với `divisor == 0`? |
| “Resource may leak” | Có đường owner exit khi resource vẫn cần cleanup? |
| “Unsafe SQL construction” | Có đầu vào chưa tin cậy ảnh hưởng cú pháp SQL tại sink? |
| “Use after close” | Có đường gọi thao tác không hợp lệ khi resource đang `CLOSED`? |

Mỗi mệnh đề cần **bằng chứng** từ CFG, dữ liệu, call graph, alias, contract hoặc điều kiện đường. Nếu công cụ chỉ báo syntax pattern, finding có thể là tín hiệu ban đầu chứ chưa phải chứng minh đường khả thi.

### Ví dụ xác minh NPE

Với `Example.length`:

~~~text
Đầu vào: skip = true
text ban đầu: null
Điều kiện !skip: false
Nhánh gán text = "ok": không chạy
Lệnh text.length(): receiver null
Kết quả: NullPointerException
~~~

Đây là **counterexample cụ thể** cho thuộc tính “phương thức không dereference null”. Nếu finding chỉ có message, ta vẫn có thể dựng đường này từ code.

## 13. Một nguyên nhân có thể tạo nhiều findings

~~~java
static void use(String input) {
    String value = null;
    if (input != null) {
        value = input;
    }
    System.out.println(value.length());
    System.out.println(value.substring(0, 1));
}
~~~

Nếu `input == null`, `value.length()` ném NPE trước khi `substring` được chạy trên đường này. Một analyzer xem hai điểm dereference độc lập có thể hiển thị **hai marker** từ cùng nguồn nullness.

Khi đánh giá:

- Hai findings có chung điều kiện đầu vào không?
- Sửa một guard hoặc contract có giải quyết cả hai không?
- Điểm dùng thứ hai có đường thực thi độc lập nào gây lỗi không?
- Một finding có bao gồm nhiều đường liên phương thức khác nhau không?

**Tổng số findings không bằng tổng số nguyên nhân gốc.** Một lỗi có thể sinh nhiều marker; một marker có thể tóm tắt nhiều đường lỗi.

## 14. False positive: tìm bằng chứng đường không khả thi

Một **false positive** là finding không ứng với lỗi có thật trong bối cảnh đã xác định. Nguyên nhân phổ biến:

- Gộp các nhánh mâu thuẫn.
- Không thấy contract non-null của API.
- Thêm target đa hình không thể thực thi.
- Bỏ qua helper đã cleanup hoặc chuyển ownership.
- Gộp hai object khác nhau thành may-alias.
- Không hiểu parameter binding/sanitizer đặc thù.
- Dùng classpath hoặc model thư viện không đúng môi trường.

Ví dụ:

~~~java
static void impossible(int x) {
    if (x > 10) {
        if (x < 5) {
            dangerous();
        }
    }
}
~~~

Đường đi qua `dangerous()` yêu cầu `x > 10 ∧ x < 5`, là điều kiện **UNSAT**. Nếu một rule chỉ xét CFG và cho rằng nhánh này khả thi, cảnh báo có thể là false positive.

**Phân biệt:** Không tìm thấy input gây lỗi không giống đã chứng minh **không tồn tại** input. Nếu solver timeout, công cụ thiếu model hoặc ta mới thử vài test, chưa thể kết luận false positive.

### Ghi nhận lý do triage

~~~text
Rule ID: [exact rule]
Location: [file / line / method]
Tool version and configuration: [...]
Reported path: [...]
Reason path cannot occur: [...]
Supporting evidence: guard / contract / test / model [...]
Disposition: false positive / unresolved / fix needed
~~~

Không nên suppress hàng loạt các finding chỉ vì “chưa thấy bug trong test”.

## 15. False negative: không báo không đồng nghĩa an toàn

**False negative** là lỗi thật mà công cụ không báo. Có thể do:

- Rule bị tắt hoặc chưa được hỗ trợ.
- Phân tích chỉ nội phương thức, bỏ đường qua helper.
- Thiếu callback, reflection, dependency injection hoặc dynamic loading.
- Không theo dõi alias/heap.
- Bỏ luồng ngoại lệ, vòng lặp hoặc thread.
- Tin annotation/contract sai.
- Hết ngân sách path, solver timeout hoặc thiếu classpath.
- Thiếu line mapping hoặc metadata khi phân tích bytecode, ảnh hưởng khả năng đối chiếu.

Kết quả `0 warnings` chỉ cho biết **không có finding được phát ra trong lần chạy và phạm vi đó**. Nó không chứng minh mọi thuộc tính chương trình đều an toàn.

Nếu có thống kê timeout, những phương thức chưa phân tích hoặc dữ liệu model thiếu, phải xem đó là **giới hạn độ bao phủ** khi đánh giá báo cáo.

## 16. Phân biệt severity, confidence và quyết định xử lý

Giả sử có hai cảnh báo trong một hệ có cả severity và confidence:

~~~text
A. Possible SQL injection on public endpoint
   Severity: High
   Confidence: Medium

B. Definite null dereference in a rarely used helper
   Severity: Medium
   Confidence: High
~~~

Đây là **nhãn minh họa**, không phải phân loại được bảo đảm của mọi công cụ.

Với A, hậu quả nếu lỗi thực có thể lớn nhưng cần kiểm tra source/sink, đường đi và cách sử dụng SQL. Với B, chứng cứ có thể rõ nhưng phạm vi tác động khác. **Priority** phải xét khả năng bị khai thác, tần suất, dữ liệu chịu ảnh hưởng, chi phí sửa và chính sách tổ chức.

Không nên lấy confidence để tự động giảm severity hoặc coi severity cao nghĩa là finding chắc chắn đúng.

## 17. Finding mới hay chỉ đổi vị trí?

Một cảnh báo hôm nay nằm ở `Example.java:7`, sau khi thêm comment có thể chuyển sang dòng 10. Nếu hệ thống chỉ so sánh **file + line**, nó có thể ghi issue mới dù logic lỗi không đổi.

Nền tảng có thể nhận dạng issue bằng:

- Rule ID.
- Thành phần code, tên method và cấu trúc cú pháp gần marker.
- Trace hoặc nguồn dữ liệu liên quan.
- Fingerprint/partial fingerprint.
- Lịch sử ánh xạ giữa hai lần phân tích.

Những cơ chế này không hoàn hảo khi refactor lớn, đổi tên hoặc tách method.

Nếu pull request báo “20 issues new”, cần phân biệt:

1. Lỗi thực sự được thêm.
2. Finding cũ đổi vị trí hoặc identity.
3. Rule/model mới bắt đầu phát hiện issue cũ.
4. Phạm vi phân tích mở rộng.
5. Tool không ghép được baseline và kết quả hiện tại.

**New là trạng thái so sánh của hệ thống**, không tự chứng minh commit hiện tại tạo ra 20 lỗi độc lập.

## 18. Status của finding là thông tin quy trình

| Trạng thái ví dụ | Nghĩa khái quát |
| --- | --- |
| **New/Open** | Finding đang mở hoặc mới được ghi nhận. |
| **In review/Triaged** | Đang đánh giá bằng chứng và mức tác động. |
| **Fixed/Resolved** | Đã được xử lý hoặc nền tảng xác định không còn xuất hiện. |
| **Accepted risk** | Nhóm chấp nhận rủi ro có lý do. |
| **False positive** | Có bằng chứng finding không phản ánh lỗi trong bối cảnh thực. |
| **Suppressed/Won't fix** | Cảnh báo bị bỏ qua/ẩn hoặc quyết định không sửa. |

Các tên có thể khác giữa các hệ thống. Đặc biệt, `Resolved` có thể do code đã sửa, finding không còn xuất hiện hoặc một thao tác thủ công; phải đọc lịch sử nếu cần kết luận.

**Suppressed không đồng nghĩa Fixed.** Một `@SuppressWarnings` hoặc cấu hình rule có thể làm warning biến mất trong khi code không đổi. Cần giữ lý do suppression và xem xét lại khi refactor.

## 19. Kiểm tra resource leak theo vị trí và trace

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static int readFirst(Path path) throws IOException {
    InputStream input = Files.newInputStream(path);
    int n = input.read();
    input.close();
    return n;
}
~~~

Một finding “Potential resource leak” có thể chỉ tới `newInputStream`, `read` hoặc vị trí rời phương thức, tùy rule.

Đường lỗi:

~~~text
1. newInputStream(path) opens resource successfully.
2. input.read() throws IOException.
3. input.close() is skipped.
4. Method exits while still responsible for cleanup.
~~~

Cần kiểm tra **ownership** và mọi đường exception, không chỉ đếm `close`. Cách sửa thông dụng:

~~~java
static int readFirstSafe(Path path) throws IOException {
    try (InputStream input = Files.newInputStream(path)) {
        return input.read();
    }
}
~~~

`try-with-resources` bảo đảm **cố gắng đóng** khi rời khối, kể cả đường ngoại lệ. `close` vẫn có thể ném, nên không nên hứa chắc chắn resource đã được hệ điều hành giải phóng trong mọi tình huống.

Nếu phương thức **trả tài nguyên cho caller theo contract**, một cảnh báo tại callee có thể là false positive do công cụ không hiểu chuyển ownership.

## 20. Kiểm tra taint finding theo source, sink và contract

~~~java
import java.sql.SQLException;
import java.sql.Statement;

static void search(Statement statement, String fromRequest)
        throws SQLException {
    String sql =
        "SELECT id FROM users WHERE name = '" + fromRequest + "'";
    statement.executeQuery(sql);
}
~~~

Nếu `fromRequest` đến từ request không tin cậy, trace phù hợp là:

~~~text
Source: external request parameter
Propagation: fromRequest -> string concatenation -> sql
Sink: Statement.executeQuery(sql)
Potential issue: user input contributes to SQL syntax
~~~

Câu hỏi cần xác minh:

- `fromRequest` có thực sự từ trust boundary không?
- `executeQuery` đang nhận chuỗi SQL do chương trình ghép không?
- Có biện pháp parameter binding đúng ngữ cảnh không?
- Dữ liệu có qua helper, field, callback hoặc đường khác không?
- Nếu có nhánh, đường source → sink có khả thi không?

Sửa với giá trị trong JDBC bằng `PreparedStatement` với placeholder và bind parameter; không coi `trim()` là cách khử SQL injection.

## 21. Từ báo cáo tới quyết định trong IDE, build, CI

Một quy trình tốt tách **ba lớp**:

### A. Bằng chứng phân tích

Rule ID nào? Message khẳng định điều gì? Có path trace không? Điều kiện lỗi có khả thi không? Model ngoại lệ, alias, thư viện, callback có đầy đủ không?

### B. Tác động hệ thống

Nếu lỗi xảy ra, nó ảnh hưởng dữ liệu, tính sẵn sàng, bảo mật hay bảo trì? Có nằm trên endpoint công khai, chức năng trọng yếu hoặc thư viện dùng rộng không?

### C. Hành động phát triển

Sửa ngay, thêm test, điều chỉnh contract/model, chấp nhận rủi ro hay suppress có căn cứ? Nếu finding thuộc tập chặn CI, có cần nâng cấp quy tắc hoặc baseline không?

| Môi trường | Cách sử dụng kết quả |
| --- | --- |
| **IDE** | Hiển thị marker, đọc quick description, mở trace và sửa tại code. |
| **Build/CLI** | Chạy tập rule nhất quán, xuất log/JSON/SARIF để phân tích. |
| **CI pull request** | So sánh finding mới và baseline, chú thích diff, dùng quality gate theo policy. |
| **Báo cáo tập trung** | Tổ chức theo rule, mức phân loại, module, lịch sử và người chịu trách nhiệm. |

Đừng thiết lập chất lượng chỉ bằng “số warning phải bằng 0” nếu điều đó khuyến khích suppression hàng loạt hoặc không tính coverage. Cần xem cả **rule set, mức độ quan trọng, false positive, lỗi thật, timeout và thay đổi phạm vi phân tích**.

## 22. Checklist xác minh một finding

1. **Rule:** mã luật và tài liệu đúng phiên bản?
2. **Message:** công cụ khẳng định hay chỉ nghi ngờ điều gì?
3. **Primary location:** file, dòng, cột và method chính xác?
4. **Related locations:** nguồn dữ liệu, guard, callee, sink, helper?
5. **Severity/category:** mức này thuộc hệ nào, có ánh xạ không?
6. **Confidence:** có trường thật hay chỉ đang suy đoán?
7. **Trace:** đường điều khiển và đường dữ liệu có hợp lý không?
8. **Feasibility:** có input/cấu hình nào chạy được đường lỗi?
9. **Contract:** API, annotation, ownership hoặc sanitizer có phù hợp?
10. **Scope:** tool phân tích mã nguồn hay bytecode, có đủ classpath?
11. **Coverage:** có timeout, missing models hoặc đường chưa khám phá?
12. **Action:** sửa nguyên nhân, kiểm thử lại, hay ghi false positive có căn cứ?
13. **Baseline:** issue mới thật hay chỉ đổi location/fingerprint?
14. **Status:** suppressed, accepted risk và fixed đã được phân biệt chưa?

Bảng này hữu ích hơn việc chỉ xem một nhãn `High` hoặc một màu trong IDE.

## 23. Bài tập tự kiểm tra kèm đáp án

### Bài 1. Rule ID và message

~~~text
Rule: JAVA_NULL_DEREFERENCE
Message: "text may be null at length()"
~~~

**Hỏi:** Thành phần nào phù hợp nhất để tra luật và nhóm finding giữa nhiều file?

**Đáp án:** **Rule ID**. Message mô tả tình huống, có thể thay đổi theo biến và vị trí.

### Bài 2. Primary marker và nguyên nhân

**Hỏi:** Với `Example.length`, vì sao marker tại `text.length()` không có nghĩa phải sửa đúng dòng đó?

**Đáp án:** Marker là điểm dereference; nguyên nhân là đường `skip == true` bỏ gán non-null. Nên sửa logic dựa trên ý định nghiệp vụ.

### Bài 3. Severity khác confidence?

Một issue có severity cao nhưng confidence thấp.

**Đáp án:** Không mâu thuẫn. Severity nói về mức tác động/phân loại; confidence nói về chắc chắn của phát hiện nếu công cụ có trường ấy.

### Bài 4. Dòng source thiếu

Một analyzer đọc `.class` chỉ báo `MyClass.process()`.

**Đáp án:** Chưa thể bỏ qua. Có thể class thiếu line metadata; dùng method, bytecode location, rule và trace để xác minh.

### Bài 5. Hai marker cùng nguồn null

Một biến có thể null được dereference ở hai nơi.

**Đáp án:** Chưa chắc có hai nguyên nhân gốc; cần nhóm theo trạng thái, guard và trace, xét cả đường thực thi sau exception.

### Bài 6. Source và sink

Một finding ghi `Untrusted data reaches Statement.executeQuery`.

**Đáp án:** Cần tìm **source**, đường **propagation** và **sink**, kiểm tra cơ chế parameterization hoặc contract bảo vệ.

### Bài 7. Leak dù có close

~~~java
InputStream in = Files.newInputStream(path);
int value = in.read();
in.close();
return value;
~~~

**Đáp án:** `read()` có thể ném exception và bỏ qua `close()`. Detector cần CFG ngoại lệ và ownership.

### Bài 8. Issue “new” sau thêm comment

**Hỏi:** Cảnh báo chuyển từ dòng 7 sang 10, platform gắn new. Có chắc lỗi mới không?

**Đáp án:** Không. Có thể do line shift/fingerprint. Đối chiếu rule, code và trace.

### Bài 9. Suppressed và Fixed

**Đáp án:** Suppression chỉ đổi cách báo/triage; không làm code tự an toàn hoặc chứng minh issue đã sửa.

### Bài 10. Không có warning

Một lần chạy có `0 warning` nhưng nhiều method bị timeout.

**Đáp án:** Không thể kết luận chương trình an toàn; độ bao phủ chưa đầy đủ.

### Bài 11. SARIF

**Hỏi:** `ruleId` khác `level` thế nào?

**Đáp án:** `ruleId` chỉ rule; `level` chỉ mức báo cáo theo schema, không phải priority công việc.

### Bài 12. NPE có đầu vào cụ thể

~~~java
String x = null;
if (enabled) {
    x = "ok";
}
return x.length();
~~~

**Đáp án:** `enabled = false` giữ `x == null`, gây NPE tại `length()`.

### Bài 13. Đường không khả thi

~~~java
if (x > 10) {
    if (x < 5) {
        dangerous();
    }
}
~~~

**Đáp án:** `x > 10 ∧ x < 5` mâu thuẫn; nếu chỉ có đường này thì điểm gọi không khả thi. Finding dựa hoàn toàn vào đường ấy có thể là false positive.

### Bài 14. Quy tắc style và bảo mật

Một rule báo naming convention, rule khác báo dữ liệu HTTP ghép vào SQL.

**Đáp án:** Không nên áp cùng priority chỉ vì đều hiển thị warning. Category, hậu quả, bằng chứng và chính sách bảo mật khác nhau.

### Bài 15. Kết quả hết hạn

**Hỏi:** Cùng một file nhưng analyzer, classpath và JDK đã đổi; có được so severity/issue mới mà không ghi điều kiện không?

**Đáp án:** Không. Phải ghi metadata phiên bản, phạm vi và thay đổi rule/model để tránh kết luận nhầm về chất lượng code.

## 24. Ghi nhớ

Một finding phân tích tĩnh cần được đọc như **bản ghi có cấu trúc**: **rule** xác định thuộc tính cần kiểm tra; **message** mô tả hiện tượng; **location** định vị điểm báo; **category, severity, confidence và priority** trả lời những câu hỏi khác nhau; **trace/related locations** hỗ trợ kiểm chứng đường lỗi.

Từ CFG, data flow, alias, exception, contract và path condition, ta xác định finding là lỗi thật, false positive hay chưa đủ thông tin. Đừng đồng nhất một marker với nguyên nhân, số finding với số bug độc lập, suppression với sửa lỗi, hoặc `0 warnings` với bằng chứng an toàn.

Khi đọc kết quả Java trong IDE, build hoặc CI, hãy hỏi: **“Luật nào báo, nó đang khẳng định điều gì, vị trí ở đâu, mức phân loại có ý nghĩa gì trong công cụ này, và bằng chứng nào cho thấy đường lỗi thực sự khả thi?”** Đó là nền tảng để xác minh chẩn đoán và đưa ra quyết định chất lượng có căn cứ.
