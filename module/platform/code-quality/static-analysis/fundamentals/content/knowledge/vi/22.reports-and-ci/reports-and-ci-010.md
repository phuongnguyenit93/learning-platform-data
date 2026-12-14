# So sánh kết quả giữa các lần chạy mà không đếm trùng

Một dự án Java chạy phân tích tĩnh trên laptop, pull request (PR), nhánh chính và bản build phát hành. Cùng một vấn đề có thể được báo nhiều lần: ở dòng 25 hôm nay và dòng 31 sau khi thêm import; trong cả báo cáo source và bytecode; hoặc dưới tên hai rule khác nhau của hai công cụ. Nếu cộng tất cả các dòng cảnh báo, hệ thống có thể báo “50 lỗi mới” trong khi thực tế chỉ có **một số vấn đề mới, nhiều vấn đề cũ và vài kết quả trùng nhau**.

Ngược lại, gộp quá mạnh cũng nguy hiểm. Hai lỗi null dereference ở **hai phương thức độc lập** không nên biến thành một chỉ vì cùng rule. Một kết quả không còn xuất hiện có thể do **đã sửa**, nhưng cũng có thể do rule tắt, module không được quét, classpath thay đổi hoặc phân tích bị timeout.

Bài học thuộc chương **Báo cáo và CI** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mục tiêu là học cách đối chiếu các lần chạy phân tích tĩnh Java theo **định danh finding**, **baseline**, **fingerprint**, **vị trí logic**, **bằng chứng đường đi** và **metadata lần chạy**, đồng thời kiểm soát trùng lặp khi tổng hợp nhiều công cụ. Kết quả cần hỗ trợ quyết định trong IDE, build và CI mà không tạo **false positive thống kê** hoặc che mất **lỗi thật**.

> **Nguyên tắc trọng tâm:** Phân biệt **một lần xuất hiện của chẩn đoán** với **một vấn đề cần sửa**, và chỉ gọi finding là *new*, *fixed* hoặc *duplicate* khi có bằng chứng phù hợp về **định danh lẫn độ bao phủ**.

## 1. Năm khái niệm không nên đánh đồng

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Finding/result** | Một chẩn đoán được tool phát ra trong một lần chạy | Rule nullness báo tại `UserService.java:42` |
| **Occurrence** | Một lần xuất hiện cụ thể của finding trong báo cáo | Cùng finding ở build #101 và #102 |
| **Issue theo dõi** | Bản ghi có trạng thái quản lý qua nhiều lần chạy | Issue `BUG-52` còn mở từ tuần trước |
| **Root cause** | Nguyên nhân code/design tạo ra một hoặc nhiều findings | Một helper có hợp đồng nullness sai được gọi ở ba nơi |
| **Duplicate** | Hai occurrences được xác nhận đại diện cùng vấn đề theo tiêu chí đang dùng | Cùng rule/cùng call site, chỉ đổi số dòng |

Một *finding* có thể có nhiều đường chứng minh; một root cause có thể tạo nhiều findings; và một finding được một công cụ báo lại trong hai lần chạy **không phải hai lỗi mới**.

Ví dụ, người phát triển sửa tên method nhưng không sửa câu SQL nguy hiểm. Trong lần quét tiếp theo, thông điệp chứa tên method mới hoặc số dòng khác, nhưng **lỗ hổng về cách ghép input vào SQL có thể vẫn là cùng vấn đề**.

### Đơn vị đếm phải được khai báo

Có ít nhất ba phép đếm hợp lệ nhưng trả lời câu hỏi khác nhau:

1. **Diagnostic occurrences:** số bản ghi được công cụ tạo trong một lần chạy.
2. **Unique findings:** số kết quả khác nhau sau khi loại bản sao kỹ thuật theo quy tắc đã xác định.
3. **Actionable root-cause groups:** số nhóm vấn đề mà đội ngũ dự định xử lý bằng hành động sửa có liên quan.

Đừng gọi cả ba là “số bug” nếu không định nghĩa rõ. Dashboard cần ghi **đơn vị đếm và phương pháp khử trùng**.

## 2. Vì sao so sánh số lượng đơn thuần là sai?

Giả sử:

| Lần chạy | Tổng occurrences trong raw report |
| --- | ---: |
| A — nhánh chính trước thay đổi | 12 |
| B — pull request sau thay đổi | 12 |

Có thể xảy ra:

- Cả 12 finding không đổi: **không có issue mới**.
- Hai finding cũ được sửa, hai issue mới xuất hiện: tổng số vẫn là 12.
- Tool nâng phiên bản làm gộp hoặc tách quy tắc: số 12 không phản ánh sự ổn định về chất lượng.
- Hai module không được phân tích trong B nhưng module mới được thêm vào: sự cân bằng số lượng là ngẫu nhiên.
- B có finding cũ đổi số dòng: một bộ so khớp dựa vào line có thể cho rằng có nhiều issue mới.

**Phép trừ `12 - 12 = 0` không phải số lượng lỗi mới.** Muốn biết mới, cũ, đã sửa, cần so **danh tính từng finding** sau khi đối chiếu phạm vi và luật.

Một mô hình lý tưởng với tập finding đã chuẩn hóa:

~~~text
A = tập finding của baseline
B = tập finding của candidate

New       = B \ A
Resolved  = A \ B
Unchanged = A ∩ B
~~~

Ký hiệu tập hợp trên đúng **khi** có khóa nhận dạng ổn định và hai tập được thu thập từ **phạm vi có thể so sánh**. Trên thực tế, identity không luôn hoàn hảo, nên cần lớp **matching** và trạng thái **unknown/needs review** thay vì coi mọi phép so sánh ID không khớp là lỗi mới.

## 3. Các trạng thái thay đổi cần phân biệt

| Trạng thái đối chiếu | Ý nghĩa | Cẩn trọng |
| --- | --- | --- |
| **New** | Không có finding tương ứng trong baseline có thể so sánh | Có thể là lỗi cũ vừa được rule mới phát hiện |
| **Unchanged / existing** | Cùng vấn đề có mặt ở cả hai lần chạy | Location hoặc message có thể đổi |
| **Updated / moved** | Vấn đề vẫn tồn tại nhưng thuộc tính/vị trí đã thay đổi | Không mặc định tính là new |
| **Resolved / absent** | Finding baseline không còn trong kết quả candidate đầy đủ | Có thể do mất coverage, suppression hoặc rule tắt |
| **Reintroduced** | Vấn đề trước đây được xác nhận đã xử lý rồi lại xuất hiện | Cần lịch sử và chứng cứ identity |
| **Duplicate / correlated** | Nhiều bản ghi được đối chiếu thành một vấn đề | Phải giữ nguồn và trace của từng bản |
| **Unmatched / uncertain** | Không đủ thông tin để so khớp chắc chắn | Cần triage, không tự quyết new hoặc fixed |

Trong một hệ báo cáo, *updated* có thể chỉ severity hay message thay đổi; hệ khác dùng tên khác. Bảng trên là **mô hình quản trị đề xuất**, không phải taxonomy bắt buộc của mọi analyzer.

### Không dùng cùng một trạng thái cho hai việc

**New theo baseline** không nhất thiết là **introduced by this commit**. Khi một rule mới được bật, một bug tồn tại nhiều năm có thể được báo lần đầu. Nó *new to the report* nhưng chưa chắc *new to the codebase*.

Tương tự, *not reported* không mặc nhiên là *fixed*. Việc xác minh sửa lỗi cần kiểm tra code, đường thực thi và độ bao phủ của lần chạy mới.

## 4. Một baseline đúng phải chứa những gì?

**Baseline** không chỉ là file danh sách warning để bỏ qua. Nó phải mô tả **lần chạy tham chiếu** mà ta muốn so với kết quả hiện tại.

Một hồ sơ baseline nên ghi:

- Commit hoặc phiên bản source được phân tích, nhánh tham chiếu và thời điểm tạo.
- Công cụ và **phiên bản**; plugin, rule pack, profile và severity mapping.
- JDK/compiler, classpath, build profile, các module/source sets được quét.
- Các đường include/exclude, generated sources, entry points và mô hình thư viện.
- Giới hạn thời gian, số method/class bị skip, timeout và trạng thái incomplete.
- Raw results, suppression, filter và kết quả có thể so sánh sau chuẩn hóa.
- Cách sinh fingerprint và **phiên bản thuật toán fingerprint**.
- Nếu có nhiều tool, danh sách producer và quy tắc tương quan giữa chúng.

Một bản ghi minh họa:

~~~yaml
# PSEUDOCONFIG / metadata giả lập, không phải cú pháp của công cụ cụ thể.
baseline:
  gitCommit: "abc123"
  branch: "main"
  analyzer: "SampleJavaAnalyzer"
  analyzerVersion: "1.x"
  ruleProfile: "java-default-v2"
  jdk: "selected-toolchain"
  modules: ["api", "core"]
  sourceSets: ["main"]
  analysisComplete: true
  fingerprintAlgorithm: "project-identity-v1"
  rawResultCount: 40
  suppressedResultCount: 3
~~~

Các giá trị trên chỉ để minh họa; `abc123` và tên tool không trỏ đến môi trường thực. `analysisComplete: true` chỉ nên được ghi khi lần chạy có căn cứ xác nhận hoàn tất theo tiêu chí đã định.

### Vì sao cần cùng ranh giới so sánh?

Nếu A quét `api` và `core` nhưng B chỉ quét `api`, mọi finding cũ trong `core` sẽ **không xuất hiện trong B**. Chúng không thể được gọi là đã sửa. Ta nên phân loại thành **out of scope / not evaluated** hoặc hoãn so sánh phần đó.

Nếu rule SQL injection bị tắt ở B, việc finding SQL biến mất cũng không chứng minh câu SQL đã an toàn.

## 5. Định danh bằng file và dòng là chưa đủ

Xét mã Java:

~~~java
final class UserService {
    static int parseLength(boolean skip) {
        String value = null;
        if (!skip) {
            value = "ok";
        }
        return value.length();
    }
}
~~~

Với `skip == true`, `value.length()` có thể ném `NullPointerException`. Một analyzer phát cảnh báo tại dòng `return`.

Sau khi thêm vài dòng comment hoặc import phía trên:

~~~java
// Added copyright header.
// Added documentation.
// Added imports and formatting.
~~~

Đường lỗi **không đổi**, nhưng marker chuyển từ `UserService.java:7` sang `UserService.java:10` hoặc vị trí khác.

Nếu khóa định danh là:

~~~text
key = ruleId + ":" + filePath + ":" + lineNumber
~~~

hệ thống có thể tính:

~~~text
Old: NULL_DEREFERENCE:UserService.java:7
New: NULL_DEREFERENCE:UserService.java:10

=> old resolved + new introduced  (kết luận SAI trong ví dụ này)
~~~

Số dòng hữu ích để **hiển thị và điều hướng**, không nên được coi là danh tính bền vững duy nhất của issue.

### Những thay đổi khác làm trượt location

- Format code hoặc thay tab thành space.
- Thêm license header hoặc import.
- Đổi tên class/method.
- Move file sang package/module khác.
- Extract method hoặc inline helper.
- Chuyển từ source sang bytecode location.
- Generated source thay thứ tự method sau nâng generator.

Một fingerprint tốt phải **chịu được những thay đổi vô hại có chủ đích**, nhưng không được gộp hai điểm lỗi độc lập chỉ vì code trông giống nhau.

## 6. Tạo fingerprint: từ thô đến có ngữ nghĩa

**Fingerprint** là một định danh được tính từ các thuộc tính của finding. Nó có thể do tool tạo, do nền tảng báo cáo tạo, hoặc do hệ thống tổng hợp tính thêm.

| Cách tạo identity | Ưu điểm | Nhược điểm |
| --- | --- | --- |
| `rule + file + line` | Đơn giản, dễ debug | Vỡ khi đổi số dòng |
| `rule + file + message` | Ít phụ thuộc line | Message đổi theo tên biến/version; nhiều dòng trùng message |
| `rule + file + hash(source region)` | Chịu được chèn dòng phía trên | Vỡ khi code quanh marker thay; trùng vùng code giống nhau |
| `rule + logical symbol + AST pattern` | Giữ tốt khi format code | Cần parser/symbol và xử lý move/rename |
| `rule + source/sink + trace signature` | Hữu ích với taint/data-flow | Trace thay khi call graph/summary khác |
| `tool fingerprint + metadata` | Tận dụng thuật toán producer | Không thống nhất giữa nhiều tool/version |

Đa số hệ thống thực tế cần **kết hợp nhiều tín hiệu** và chiến lược so khớp thay vì chỉ một chuỗi hash.

### Quy tắc thiết kế

1. **Nhận diện rule** nhưng không phụ thuộc message nguyên văn.
2. Ưu tiên **symbol logic** như class/method/call site khi có.
3. Lưu **context source** hoặc snippet đã chuẩn hóa để hỗ trợ trường hợp dòng chuyển.
4. Với data-flow finding, lưu **source/sink identity và trace liên quan**.
5. Giữ location hiện tại để điều hướng nhưng **không coi nó là khóa duy nhất**.
6. Đánh phiên bản thuật toán sinh fingerprint.
7. Không âm thầm đổi khóa rồi tính mọi finding thành new.
8. Có cơ chế đánh dấu **matching không chắc chắn** và review thủ công.

### Hash không tự tạo ra ngữ nghĩa

Tính `SHA-256(rule + file + line)` chỉ giúp cố định chuỗi thành mã ngắn. Nó **không giải quyết** vấn đề file/line đổi. Tính hash từ **message** cũng không giải quyết hai findings khác nhau có cùng message.

“Dùng hash” chỉ là bước kỹ thuật. Câu hỏi quan trọng hơn là: **hash được tính từ dấu hiệu nào của vấn đề?**

## 7. Logical location và vị trí vật lý

Một finding có thể được biểu diễn bằng:

~~~text
Physical:
    src/main/java/com/example/UserService.java:42:17

Logical:
    com.example.UserService.parseLength(boolean)
    expression: value.length()
    rule: NULL_DEREFERENCE
~~~

Vị trí vật lý thường cần để click vào code. Vị trí logic giúp so khớp khi dòng thay đổi. Nhưng **logical location cũng có thể đổi** khi rename/extract method.

Khi so sánh:

- Nếu cùng class/method, rule và biểu thức nhưng line đổi, có khả năng **same issue moved**.
- Nếu method đổi tên nhưng Git diff cho thấy code được di chuyển nguyên vẹn, có thể dùng **move mapping** để đối chiếu.
- Nếu cùng pattern `input.trim()` xuất hiện ở hai method độc lập, **không gộp** chỉ vì phần AST giống.
- Nếu một method bị tách thành hai, có thể cần review trường hợp issue **split/merge**, không cưỡng ép một match duy nhất.

### Ví dụ hai lỗi riêng cùng pattern

~~~java
static int countName(String name) {
    return name.length();
}

static int countAddress(String address) {
    return address.length();
}
~~~

Nếu cả `name` và `address` có thể null, hai lệnh dereference là **hai điểm rủi ro riêng**. Một khóa chỉ dựa vào `rule + shape "parameter.length()"` sẽ gộp sai.

Phải giữ **ngữ cảnh method, tham số/field liên quan và call site** để biết khi nào là hai vấn đề độc lập.

## 8. SARIF và những trường liên quan đến so sánh

**SARIF 2.1.0** (*Static Analysis Results Interchange Format*) là một định dạng trao đổi kết quả phân tích. Một số thuộc tính hữu ích khi đối chiếu:

- `runs[]`: thông tin một lần chạy và producer.
- `tool.driver.name`, `version` và `rules[]`: thông tin công cụ và rule.
- `results[].ruleId`: rule tạo finding.
- `results[].locations`: vị trí vật lý; có thể có thông tin vị trí logic tùy báo cáo.
- `results[].fingerprints` và `partialFingerprints`: các giá trị định danh do producer cung cấp.
- `results[].relatedLocations`, `codeFlows`: bối cảnh và đường đi khi producer hỗ trợ.
- `results[].baselineState`: trạng thái tương quan với baseline nếu producer hoặc hệ xử lý đã tính và điền.

Ví dụ JSON **minh họa cấu trúc**:

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "TeachingAnalyzer",
          "version": "1.0",
          "rules": [
            {
              "id": "NULL_DEREFERENCE",
              "shortDescription": {
                "text": "Possible null dereference"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "NULL_DEREFERENCE",
          "level": "warning",
          "message": {
            "text": "value may be null at length()"
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/com/example/UserService.java"
                },
                "region": {
                  "startLine": 42,
                  "startColumn": 17
                }
              }
            }
          ],
          "partialFingerprints": {
            "primaryLocationLineHash": "example-only-001"
          },
          "baselineState": "unchanged"
        }
      ]
    }
  ]
}
~~~

**Cảnh báo:** `example-only-001` chỉ là chuỗi minh họa, **không phải hash hợp lệ được tính từ source**. `primaryLocationLineHash` ở đây chỉ cho thấy một khóa partial fingerprint có thể xuất hiện; đừng suy ra mọi producer tính nó bằng cùng thuật toán. Giá trị `baselineState` trong ví dụ giả định **đã có bước so sánh baseline**; việc export một SARIF riêng lẻ không tự tính được trạng thái đó.

### Điều SARIF không bảo đảm

- Hai tool cùng xuất SARIF **không có nghĩa cùng rule ID hoặc fingerprint**.
- `baselineState` có thể không xuất hiện; hệ CI có thể tự tính sau.
- `fingerprints` và `partialFingerprints` không mặc nhiên độc lập với version.
- Các trường `relatedLocations` và `codeFlows` có thể thiếu.
- Không có một quy tắc mặc định “cùng CWE thì cùng issue”.

Một định dạng chung giúp **truyền dữ liệu**, không tự giải quyết **identity matching** giữa những thuật toán khác nhau.

## 9. Hai kiểu khử trùng phải triển khai riêng

### A. Khử trùng theo thời gian (*longitudinal matching*)

Đây là việc trả lời:

> Finding ở commit B có phải chính finding đã thấy ở commit A không?

Ví dụ, NPE ở `UserService.parseLength` xuất hiện cả trong build `#51` và `#52`, chỉ đổi dòng. Ta nên coi đây là **existing/moved**, không tạo issue mới ở lần #52.

### B. Khử trùng trong cùng lần chạy (*intra-run deduplication*)

Đây là việc trả lời:

> Trong build #52, hai bản ghi có phản ánh cùng một hành vi lỗi hoặc là hai issues khác nhau?

Ví dụ, cùng một file được phân tích hai lần bởi hai task gần như tương đương; kết quả được upload hai lần. Đây có thể là **bản sao kỹ thuật** của cùng finding và nên loại khỏi tổng số duy nhất.

Hai tình huống cần thuật toán và metadata hơi khác nhau. Không được lấy tập các finding của mọi lần chạy gộp chung rồi đếm `distinct(ruleId)`: như vậy một rule chỉ còn một issue dù trong repo có hàng trăm lỗi ở các điểm khác nhau.

## 10. Tầng khử trùng thứ ba: liên kết kết quả giữa nhiều công cụ

Giả sử pipeline có:

~~~text
javac + Error Prone
SpotBugs bytecode scan
Một bộ source/SAST analyzer khác
~~~

Cùng một lệnh Java có thể được đánh dấu bởi nhiều công cụ, nhưng mỗi tool có:

- Rule ID và severity khác nhau.
- Phạm vi AST hoặc bytecode khác nhau.
- Cách chọn primary location khác nhau.
- Trace ngắn/dài và model thư viện khác nhau.
- Mức độ chắc chắn hoặc phân loại riêng.

**Không nên khử trùng bằng `CWE` đơn lẻ**: một CWE có thể mô tả cả một họ lỗi. Cũng không nên coi mọi NPE báo ở cùng file là một issue.

Một hệ tổng hợp có thể lưu **từng finding gốc** và tạo **nhóm tương quan** (*correlation group*):

~~~text
Group: possible-nullness-UserService-parseLength
  - Error Prone-like source checker: result A
  - Bytecode checker: result B
  - Manual triage: both point to same dereference
~~~

Nhóm ở ví dụ trên là minh họa. Nếu trace hai tool thực chất chỉ đến **hai dereference khác nhau**, phải giữ **hai issues**, dù cùng method.

### Giữ dữ liệu gốc khi group

Mỗi bản ghi cần giữ được:

- Tool và rule ID riêng.
- Vị trí/trace gốc.
- Severity và confidence riêng (nếu có).
- Link đến raw report.
- Trạng thái match và lý do match.

Một group duy nhất trên dashboard không nên làm mất khả năng mở lại từng bằng chứng. Khi hai tool mâu thuẫn, cần đọc cả hai thay vì chọn tùy tiện một bên làm “truth”.

## 11. Trùng số cảnh báo không đồng nghĩa trùng nguyên nhân

Ví dụ:

~~~java
final class SearchService {
    static int lengthOfName(String name) {
        return name.length();
    }

    static int lengthOfDepartment(String department) {
        return department.length();
    }
}
~~~

Nếu hai tham số có thể null, cả hai lời gọi `length()` đều có nguy cơ NPE. Một checker có thể tạo hai findings trong cùng class. Chúng **có cùng rule và cùng kiểu biểu thức**, nhưng là **hai call site độc lập**.

Ngược lại:

~~~java
static void twoUses(String input) {
    String value = null;

    if (input != null) {
        value = input;
    }

    System.out.println(value.length());
    System.out.println(value.substring(0, 1));
}
~~~

Một lần sửa điều kiện tạo `value` có thể giải quyết cả hai marker. Tuy nhiên ở đường `input == null`, dereference đầu tiên ném NPE nên dereference thứ hai **không chạy trên chính đường ấy**. Hai marker không nhất thiết đại diện hai lần crash trong một execution.

Điều cần phân biệt:

- Hai **vị trí lỗi** độc lập.
- Hai **đường lỗi** cùng về một vị trí.
- Hai **công cụ** báo cùng call site.
- Hai **findings** cùng root cause nhưng cần hay không cần một fix.
- Hai **occurrences theo thời gian** của một issue.

Vì vậy hệ nên hỗ trợ **quan hệ parent/group**, không cưỡng ép mọi khái niệm thành một khóa duy nhất.

## 12. Taint trace: nhiều nguồn đi tới một sink

Một ví dụ Java:

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class QueryService {
    static void unsafeQuery(
            Statement statement, String name, String city)
            throws SQLException {
        String sql = "SELECT id FROM users WHERE name = '"
            + name + "' AND city = '" + city + "'";
        statement.executeQuery(sql);
    }
}
~~~

Giả sử `name` và `city` đều lấy từ nguồn request chưa tin cậy. Một bộ taint analyzer có thể tạo **hai vết**:

~~~text
Trace A: source name -> SQL concatenation -> executeQuery
Trace B: source city -> SQL concatenation -> executeQuery
~~~

Có hai cách đếm hợp lý tùy mục tiêu:

1. **Trace-level**: hai đường nguồn → sink.
2. **Remediation group-level**: một call site xây SQL không an toàn, có thể sửa bằng một lần chuyển sang `PreparedStatement`.

Không nên xóa một trace để “chỉ còn một lỗi” nếu nhóm bảo mật cần biết **cả hai nguồn đầu vào**. Tốt hơn là lưu hai trace và **group theo sink/cách sửa** khi phù hợp.

### Fix minh họa

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

static void safeQuery(
        Connection connection, String name, String city)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ? AND city = ?";
    try (PreparedStatement statement =
            connection.prepareStatement(sql)) {
        statement.setString(1, name);
        statement.setString(2, city);
        statement.executeQuery();
    }
}
~~~

Đây là một thay đổi để dữ liệu không bị nối trực tiếp thành cú pháp SQL. Việc grouping finding không thay thế kiểm tra source/sink và contract thật.

## 13. Ví dụ resource leak: nhiều điểm thoát, một tài nguyên

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static int readValue(Path path, boolean skip) throws IOException {
    InputStream input = Files.newInputStream(path);

    if (skip) {
        return -1;
    }

    int value = input.read();
    input.close();
    return value;
}
~~~

Nếu mở thành công:

- Đường `skip == true` bỏ qua `close()`.
- Đường `skip == false` nhưng `read()` ném `IOException` cũng bỏ qua `close()`.

Một checker có thể báo **hai đường leak**. Người đọc có thể group chúng thành **một vấn đề ownership của `input`**, vì sửa bằng `try-with-resources` bao phủ cả hai.

Nhưng phải giữ trace về **hai điều kiện khác nhau**, để kiểm tra sau sửa:

~~~java
static int readValueSafe(Path path, boolean skip)
        throws IOException {
    try (InputStream input = Files.newInputStream(path)) {
        if (skip) {
            return -1;
        }
        return input.read();
    }
}
~~~

Một finding không còn hiện ở lần chạy tiếp theo **chưa đủ** nếu analyzer bỏ đường exception; kiểm thử nhánh sớm và đường I/O lỗi giúp xác minh sửa đúng.

## 14. Quy tắc one-to-one matching khi so baseline

Một sai lầm là để **một finding baseline** match với **nhiều findings candidate** chỉ vì cùng rule và method. Khi đó hệ thống có thể gọi cả ba finding mới là “existing”.

Một thuật toán phù hợp cần:

1. Tìm các ứng viên match.
2. Tính bằng chứng/sức mạnh của từng match.
3. Chọn ánh xạ **một-đối-một** cho từng occurrence nếu đơn vị đếm là vị trí finding riêng.
4. Nếu có **split/merge**, ghi quan hệ nhiều-đối-một có chủ đích và đánh dấu cần review.
5. Không cho một finding baseline tự xóa hoặc hợp thức hóa vô hạn số finding candidate mới.

Ví dụ:

~~~text
Baseline A:
  A1: NULL_RULE tại foo(): callsite X

Candidate B:
  B1: NULL_RULE tại foo(): callsite X
  B2: NULL_RULE tại foo(): callsite Y

Đối chiếu:
  A1 <-> B1   (existing)
  B2          (new, nếu Y là callsite khác và nằm trong scope)
~~~

Nếu chỉ match `rule + method`, B2 bị gộp sai. Vì vậy cần **call-site identity/context** chứ không chỉ tên method.

## 15. Thuật toán so khớp nhiều mức

Một quy trình thông thường có thể chia thành các tầng từ mạnh đến yếu.

### Tầng 1 — Exact producer fingerprint

Nếu cùng tool và phiên bản nhận dạng tương thích, cùng fingerprint ổn định, cùng code scope/rule, ta có bằng chứng mạnh rằng finding không đổi. Nhưng cần biết fingerprint có bị tính từ line hay không.

### Tầng 2 — Rule + logical site + source context

Nếu fingerprint không khớp do số dòng/rename, xét:

- Rule ID hoặc luật đã map sang phiên bản mới.
- Class/method/field/call site logic.
- AST/token pattern gần marker.
- Git diff/rename/move mapping.
- Source/sink hoặc receiver/field liên quan.

### Tầng 3 — Trace equivalence

Với finding liên phương thức, so **nguồn**, **sink**, chuỗi phương thức/cạnh quan trọng và đối tượng. Những bước giữa có thể thay do inline/extract helper mà nguy cơ không đổi.

### Tầng 4 — Heuristic có kiểm soát

Nếu chỉ có message gần giống, cùng file và khu vực lân cận, đây là **candidate for manual triage**, không nên tự động gắn chắc chắn.

### Tầng 5 — Unmatched

Không đủ bằng chứng thì để **unmatched/new candidate** và xem đầy đủ scope trước khi kết luận. Không buộc hệ thống luôn tạo một match.

~~~mermaid
flowchart TD
    N["Finding ở lần chạy mới"] --> P{"Exact fingerprint hợp lệ?"}
    P -->|Có| U["Match existing"]
    P -->|Không| S{"Rule + logical site + context?"}
    S -->|Chắc chắn| U
    S -->|Không| T{"Trace/source/sink tương đương?"}
    T -->|Đủ bằng chứng| U
    T -->|Mơ hồ| R["Manual review"]
    T -->|Không| X["Candidate new"]
    U --> C["Dùng 1-1 match / ghi split-merge nếu cần"]
~~~

**Không phải mọi công cụ tự hỗ trợ thuật toán này.** Đây là khung thiết kế cho hệ tổng hợp kết quả; cần hiện thực hóa phù hợp dữ liệu có sẵn và độ rủi ro.

## 16. Pseudocode: tính delta có xử lý uncertainty

~~~text
function compare(baselineRun, candidateRun):
    check comparability:
        code scope and entry points
        enabled rules and rule versions
        source/bytecode artifacts
        analysis completion and timeouts

    old = normalize(baselineRun.results)
    now = normalize(candidateRun.results)

    dedupe exact technical duplicates within each run

    matches = matchOneToOne(old, now,
        exact fingerprint,
        logical site and context,
        trace equivalence)

    existing = matched pairs
    newCandidates = now not matched
    absentCandidates = old not matched

    for each absentCandidate:
        if same scope/rule was fully evaluated:
            mark "resolved candidate"
        else:
            mark "not evaluated / unknown"

    for each ambiguous match or split/merge:
        mark "needs review"

    return existing, newCandidates, resolvedCandidates,
           unknown, groups, runMetadata
~~~

**Không làm hai điều sau trong production:**

- Coi mọi `absentCandidate` là đã sửa mà không kiểm tra lần chạy mới đầy đủ.
- Coi mọi `newCandidate` chắc chắn do commit mới tạo ra, đặc biệt sau nâng tool/rule hoặc mở rộng scope.

Một hệ tốt giữ **confidence của matching** tách biệt với **severity/confidence của bug checker**. Match confidence đo độ tin tưởng “hai bản ghi là cùng issue”; checker confidence đo mức chắc chắn “issue là lỗi thật” (nếu tool có trường đó).

## 17. Ví dụ Java cho khóa dedupe: minh họa giới hạn của khóa đơn giản

Đoạn Java 17 sau xây một khóa cơ bản từ tool, rule, symbol và một vị trí logic do caller cung cấp:

~~~java
import java.util.Objects;

record Finding(
        String tool,
        String ruleId,
        String logicalSymbol,
        String siteSignature,
        String message,
        int line) {

    FindingKey simpleKey() {
        return new FindingKey(
            tool, ruleId, logicalSymbol, siteSignature);
    }
}

record FindingKey(
        String tool,
        String ruleId,
        String logicalSymbol,
        String siteSignature) {

    FindingKey {
        Objects.requireNonNull(tool);
        Objects.requireNonNull(ruleId);
        Objects.requireNonNull(logicalSymbol);
        Objects.requireNonNull(siteSignature);
    }
}
~~~

Điểm quan trọng:

- `line` và `message` không nằm trong khóa, nên đổi dòng/thông điệp không nhất thiết tạo identity khác.
- `logicalSymbol` có thể là tên class/method chuẩn hóa.
- `siteSignature` **phải đủ phân biệt** hai call site trong cùng method; không được chỉ điền chuỗi chung `"length()"`.
- Nếu đổi tên method, khóa vẫn đổi; cần thêm lớp rename/move matching.
- Hai finding từ các tool khác nhau cố ý **không** có cùng khóa, để tránh gộp xuyên tool mà chưa có bằng chứng.

Ví dụ này **không phải thuật toán dedupe production hoàn chỉnh**. Nó chỉ cho thấy việc chọn trường dữ liệu quan trọng hơn gọi `hashCode()` trên một chuỗi bất kỳ.

### Không dùng hash của message làm định danh

~~~java
String fingerprint = Integer.toHexString(message.hashCode());
~~~

Đây là **phản ví dụ**: `message` có thể thay do tên biến, phiên bản rule hoặc locale; `String.hashCode()` cũng không phải hash chống đụng độ cho định danh issue. Một report aggregator cần thiết kế semantic key và so khớp, không dựa vào một mã hash nhỏ từ text hiển thị.

## 18. Một ví dụ so sánh hai lần chạy có di chuyển dòng

Giả sử cùng analyzer và rule profile được dùng, scope hoàn tất và code chỉ thay đổi ở những điểm được mô tả.

| ID logic | Baseline A | Candidate B | Diễn giải |
| --- | --- | --- | --- |
| `K1` — null ở `parseLength` | `UserService.java:20` | `UserService.java:28` | **Existing/moved** do thêm dòng |
| `K2` — leak ở `loadFile` | `FileLoader.java:40` | Không còn trên cùng đường đã kiểm tra | **Resolved candidate**, cần xác minh sửa |
| `K3` — SQL tại `findUser` | Không có | `UserDao.java:66` | **New candidate** |
| `K4` — collection mismatch | `Ids.java:14` | `Ids.java:14` | **Unchanged** |
| `K5` — callback NPE | Không có | `TaskRunner.java:31` | **New candidate** |

Tổng số occurrences:

~~~text
Baseline A: 3 findings (K1, K2, K4)
Candidate B: 4 findings (K1, K3, K4, K5)

Count delta: 4 - 3 = +1

Matching:
  Existing: K1, K4          = 2
  Resolved candidate: K2    = 1
  New candidates: K3, K5   = 2
~~~

Đây là điểm khác biệt giữa **số finding tăng thêm ròng** (+1) và **số ứng viên issue mới** (2). Muốn hiểu chất lượng thay đổi, phải xem **cả số mới lẫn số đã giải quyết**, không chỉ lấy hiệu hai tổng.

## 19. Cùng một lỗi được upload hai lần trong CI

Một pipeline có thể vô tình chạy:

~~~text
Job A: compileJava + analyzer
Job B: build + analyzer (chạy lại compileJava)
Both upload the same result file
~~~

Nếu hệ tổng hợp chỉ cộng mỗi kết quả upload, một finding có thể xuất hiện hai lần trong cùng commit. Đây là **trùng bản ghi do pipeline**, không phải hai nguồn gây lỗi.

Cách ngăn:

- Ghi **run ID, tool ID, module, source set, artifact/commit, producer config**.
- Chỉ upload một bản report cho mỗi phạm vi được định nghĩa, hoặc đánh dấu rõ nhiều executions.
- Khử trùng **cùng producer và cùng logical finding** trên cùng artifact khi dữ liệu xác nhận tương đương.
- Không khử trùng giữa hai module chỉ vì chúng có cùng tên file như `UserService.java`.
- Nếu pipeline có các cấu hình JDK khác nhau, có thể cần giữ **hai observations** vì bug chỉ xuất hiện ở một cấu hình.
- Không dựa vào timestamp chính xác làm khóa identity; timestamp mô tả lần chạy, không mô tả lỗi.

### Duplicate upload vs repeated observation

Một finding được tool tìm lại trong build #102 là **quan sát lặp theo thời gian**, vẫn cần giữ lịch sử. Nó khác với **hai bản sao vô tình của cùng report trong build #102**. Hệ thống không nên xóa dữ liệu lịch sử chỉ để giảm số hiển thị.

## 20. Generated source, source analyzer và bytecode analyzer

Giả sử build sinh:

~~~text
build/generated/sources/.../GeneratedClient.java
build/classes/java/main/.../GeneratedClient.class
~~~

Một source analyzer có thể báo tại dòng Java sinh ra. Một bytecode analyzer có thể báo tại class/method và offset hoặc vị trí dòng được ánh xạ. Chúng có thể mô tả cùng một lỗi, nhưng **không có identity chung tự động**.

Khử trùng xuyên hai nguồn cần:

1. Ánh xạ class/method bytecode về symbol của source.
2. Xác nhận artifact bytecode được sinh từ **cùng source/version**.
3. Đối chiếu rule và hành vi: cùng dereference, cùng call site, cùng dữ liệu?
4. Giữ nguồn gốc tool và những thông tin khác biệt.
5. Không gộp nếu source analyzer báo một lỗi và bytecode analyzer báo **một lỗi khác trong cùng method**.

**Không nên exclude toàn bộ generated runtime code để số warning giảm**. Khi code sinh được chạy trong production, một lỗ hổng thật vẫn cần được phát hiện và sửa ở template/generator hoặc điểm kiểm soát thích hợp.

## 21. Rule ID và version thay đổi có thể làm finding “tái sinh”

Một bản cập nhật analyzer có thể:

- Đổi tên rule ID.
- Tách một rule thành hai checker cụ thể hơn.
- Gộp nhiều checker thành một rule mới.
- Sửa thuật toán và tìm thêm lỗi cũ chưa từng được báo.
- Thay đổi severity mặc định.
- Thay cách tính fingerprint.
- Thay cách chọn primary location hoặc trace.

Ví dụ:

~~~text
Version 1:
  Rule OLD_NULL_CHECK -> 5 findings

Version 2:
  Rule NULL_DEREFERENCE -> 4 findings
  Rule NULL_CONTRACT    -> 2 findings
~~~

Không thể chỉ cộng `4 + 2` rồi kết luận có một bug mới. Có thể một finding được chia thành nhiều loại, hoặc rule v2 phát hiện thêm một đường chưa từng được phân tích.

### Dùng bảng tương thích rule có kiểm soát

Nếu có tài liệu đáng tin cậy cho việc đổi tên, có thể lưu:

~~~text
Rule mapping:
  OLD_NULL_CHECK -> NULL_DEREFERENCE
  Mapping type: rename / validated semantic equivalence
  Source: analyzer migration documentation
~~~

Nếu một rule bị **split**, ánh xạ có thể một-đến-nhiều và cần match bằng vị trí/trace. Không nên dùng cùng một rule mapping làm bằng chứng hai findings là cùng issue.

**Nên báo hai số riêng:** *newly detected after analyzer upgrade* và *introduced on code changes*, nếu hệ đủ dữ liệu để phân loại.

## 22. Fingerprint thay đổi cũng là một migration

Giả sử công cụ A đổi từ khóa `rule+file+line` sang `rule+AST-site` ở phiên bản mới. Cùng một finding có thể nhận fingerprint mới dù source không đổi.

Một chiến lược chuyển đổi:

1. Lưu version thuật toán fingerprint.
2. Trong một khoảng chuyển tiếp, tính hoặc lưu **khóa cũ và khóa mới** nếu có thể.
3. So sánh các finding bằng semantic location/trace để nối lịch sử.
4. Đánh dấu những match không chắc chắn.
5. Đo số findings có identity thay đổi mà không có code change.
6. Không phát “đợt lỗi mới” giả chỉ vì vừa nâng fingerprint algorithm.

Không phải mọi producer cho phép tính lại fingerprint lịch sử. Khi dữ liệu cũ không đủ, **giữ trạng thái unknown** và mô tả hạn chế, thay vì tự khẳng định resolved/new.

## 23. Baseline của PR phải lấy đúng điểm so sánh

Trong Git, có nhiều đối tượng có thể được dùng làm baseline:

- **Commit gần nhất của main**.
- **Merge base** giữa nhánh PR và nhánh mục tiêu.
- **Một bản build release** đã được đánh giá.
- **Một baseline chấp thuận tồn đọng** cho toàn repo.

Chọn sai baseline có thể biến finding do nhánh khác đưa vào thành “new by this PR”, hoặc bỏ qua lỗi thật được đưa vào sau khi nhánh tách.

Một cách tiếp cận thường hữu ích cho PR là **so với merge base có thể so sánh** và biết rõ nhánh mục tiêu hiện tại khi quyết định merge. Nhưng pipeline thực tế có thể build merge commit giả lập hoặc dùng chính sách “new code” của nền tảng. Cần ghi **chính xác commit và phạm vi** làm tham chiếu.

### Không đồng nhất “mới được phát hiện” với “mới trên dòng thay đổi”

Một issue trong method cũ có thể bắt đầu được báo sau khi:

- Code mới gọi method cũ bằng đầu vào nguy hiểm.
- Một annotation hoặc contract thay đổi.
- Rule mới được bật.
- Classpath hoặc call graph mở rộng.
- Analyzer nâng phiên bản.

Nếu finding nằm trên dòng không thay đổi, nó vẫn có thể là **hồi quy do PR tạo đường gọi mới**. Ngược lại, một warning trên dòng mới có thể chỉ do code cũ chuyển vị trí khi refactor.

**Diff lines là tín hiệu để ưu tiên triage, không phải phép chứng minh nguồn gốc bug.**

## 24. Khi một finding biến mất: kiểm tra trước khi gọi resolved

Một kết quả không còn trong candidate có thể do:

| Nguyên nhân | Nên phân loại | Bằng chứng cần |
| --- | --- | --- |
| Code đã sửa điều kiện gây lỗi | Resolved candidate → confirmed fix | Diff, trace không còn, test/analysis có coverage |
| File/module không được quét | Not evaluated | Include/exclude, module/task logs |
| Rule bị tắt hoặc đổi profile | Not evaluated by rule | Rule list, config |
| Tool timeout, method bị skip | Unknown / incomplete | Exit status, timeout, method coverage |
| Fingerprint đổi hoặc file rename | Moved/existing candidate | Semantic match, Git move mapping |
| Finding bị suppress | Suppressed/hidden | Suppression metadata, raw report |
| UI chỉ hiện issue mới | Existing hidden by view | Baseline/filter, raw results |
| Rule đổi thuật toán/giảm coverage | Analyzer behavior change | Version/rule migration notes |

**Không có finding không đồng nghĩa không có lỗi.** Đặc biệt, một lần chạy lỗi hoặc thiếu classpath **không thể dùng để đóng hàng loạt issue**.

### Chứng minh một fix bằng nhiều lớp bằng chứng

Ví dụ sửa leak bằng `try-with-resources`:

1. Đọc diff để thấy tài nguyên được quản lý trong mọi đường `return` và exception phù hợp.
2. Chạy lại rule trên method/target đúng.
3. Kiểm tra không có timeout hoặc skip.
4. Thêm test cho nhánh return sớm và đường I/O lỗi nếu thích hợp.
5. Ghi lại issue identity đã được xác nhận resolved.

Một finding không xuất hiện chỉ là **một tín hiệu**, không phải chứng minh hoàn chỉnh nếu mức rủi ro cao.

## 25. Reintroduced: lỗi quay lại cần lịch sử, không chỉ hai snapshot

Nếu issue `K1`:

~~~text
Run 100: Present
Run 101: Resolved and verified
Run 102: Present again at same logical site
~~~

thì Run 102 có thể được đánh dấu **reintroduced**, thay vì chỉ “new”. Để làm được điều đó cần một lịch sử identity ổn định và biết Run 101 thực sự có coverage.

Nếu Run 101 không chạy checker, việc finding không xuất hiện khi đó **không chứng minh đã được sửa**. Không được ghi reintroduced chỉ dựa trên một khoảng trống do thiếu phân tích.

### Phân biệt tái xuất hiện và lỗi mới cùng loại

Nếu cùng rule báo ở **call site X** trước và ở **call site Y** sau, có thể là hai lỗi độc lập. Nếu code được copy/paste một method lỗi vào nơi mới, tổ chức có thể group chung mẫu sửa, nhưng về identity **vị trí mới có thể là issue mới**, không phải hồi sinh issue cũ.

## 26. Severity và message đổi không nhất thiết là issue mới

Một finding có thể chuyển từ `warning` sang `error` do policy hoặc phiên bản tool, trong khi code và đường lỗi không đổi.

Báo cáo nên tách:

~~~text
Issue identity: same
Severity before: WARNING
Severity after: ERROR
Reason: rule profile updated
Code change: none
Action: reassess quality gate and remediation priority
~~~

Nếu message đổi từ “may be null” sang “always null” vì checker chính xác hơn, đó là **thay đổi nội dung bằng chứng** có thể quan trọng. Nhưng việc tăng confidence/severity không tự tạo issue mới.

Một hệ chỉ băm toàn bộ JSON result sẽ coi sự thay đổi `message` hoặc `level` là identity mới, tạo duplicate không cần thiết. Nên giữ:

- **Identity fields** cho việc match.
- **Observation fields** như message, severity, trace, tool version để so sánh sự thay đổi.
- **Workflow fields** như owner, status, risk acceptance cho quản lý issue.

## 27. Severity của nhiều tool không thể cộng/so máy móc

Giả sử Error Prone báo `ERROR` còn SpotBugs báo `HIGH` cho một vấn đề. `ERROR` là mức chẩn đoán trong compile, `HIGH` của một tool khác có ngữ nghĩa riêng. Không nên suy rằng hai finding có severity khác thì **không phải duplicate**, hoặc severity bằng nhau thì **chắc chắn duplicate**.

Một nhóm correlation có thể có:

~~~text
Issue group G-01
  Producer 1: Error Prone / rule A / ERROR
  Producer 2: Bytecode analyzer / rule B / HIGH
  Group action: review actual risk
  Group priority: set by project policy
~~~

Mức ưu tiên nhóm cần cân nhắc **impact, confidence, reachability, dữ liệu bảo mật và khả năng sửa**, không chỉ lấy một phép cộng hoặc trung bình severity.

**Đừng làm mất nhãn gốc:** Khi phải map nhiều hệ severity về một thang nội bộ, giữ `originalSeverity` và bảng ánh xạ versioned để có thể audit.

## 28. Quality gate: chặn theo vấn đề mới có căn cứ

Một policy cho CI có thể là:

> Chặn merge khi có **finding mới được match chắc chắn**, thuộc rule security/correctness được chọn, nằm trong phạm vi PR phải chịu trách nhiệm và chưa có ngoại lệ hợp lệ.

Nhưng phải xác định:

- **New** được đối chiếu với baseline nào?
- Có tính `moved/existing` vào mới không?
- Nếu hai tool báo cùng root cause thì đếm một group hay hai findings?
- Nếu report incomplete thì fail/warn/mark unknown thế nào?
- Có baseline hoặc suppression đã phê duyệt không?
- Rule upgrade có gây hàng loạt kết quả mới được phát hiện không?
- Severity/priority có được map nhất quán không?
- Các finding thật nhưng từ trước có bị bỏ quên do policy “new issues only” không?

### Pseudoconfig cho policy

~~~yaml
# POLICY GIẢ LẬP, không phải cú pháp GitHub/Sonar/Gradle/Jenkins.
staticAnalysisGate:
  baseline: "merge-base-of-target-branch"
  requireComparableScope: true
  onIncompleteRun: "fail-or-escalate-per-risk"
  dedupe:
    withinRun: "exact-producer-plus-semantic-site"
    acrossRuns: "fingerprint-then-logical-site-then-trace"
    acrossTools: "correlation-with-evidence"
  blockIf:
    - category: "security"
      state: "confirmed-new"
      minPriority: "project-P1"
  unknownMatches: "manual-review"
  preserveRawFindings: true
~~~

Nội dung chỉ trình bày **ý định**, không phải file cấu hình có thể copy chạy nguyên trạng. Tên khóa, loại priority và cách fail CI phải theo công cụ và tổ chức cụ thể.

## 29. Dashboard: nên đo gì thay vì chỉ hiện tổng warnings?

Một dashboard có ý nghĩa có thể hiển thị:

| Chỉ số | Điều cần biết |
| --- | --- |
| **Raw findings** | Bao nhiêu result được các tool phát trong lần chạy? |
| **Exact technical duplicates** | Bao nhiêu bản sao upload/job/format đã được loại? |
| **Unique logical findings** | Bao nhiêu vấn đề theo khóa và thuật toán match nội bộ? |
| **Cross-tool correlated groups** | Bao nhiêu nhóm có nhiều producer? |
| **Existing/moved** | Bao nhiêu issue từ baseline vẫn còn? |
| **New candidates / confirmed new** | Bao nhiêu ứng viên mới và bao nhiêu đã xác minh? |
| **Resolved candidates / confirmed fixes** | Bao nhiêu issue biến mất và bao nhiêu đã xác nhận sửa? |
| **Unmatched/unknown** | Bao nhiêu trường hợp chưa đủ căn cứ match? |
| **Suppressed/accepted risk** | Bao nhiêu finding bị ẩn hoặc được chấp nhận có lý do? |
| **Incomplete analyses** | Có module/rule/task bị bỏ qua, timeout không? |
| **Rule/version changes** | Bao nhiêu finding thay đổi do analyzer upgrade? |
| **Trend theo nguyên nhân** | Bug nào tái diễn cùng một pattern/API? |

Không nhất thiết công cụ nào cũng có sẵn những trường này. Nếu không có dữ liệu, nên ghi **not reported** thay vì điền số `0`.

### Công thức phải có mẫu số rõ

~~~text
New rate (example) =
    confirmed new logical issues / reviewed candidate findings

Resolution rate (example) =
    confirmed fixed issues / issues confirmed present at baseline
~~~

Đó là **định nghĩa chỉ số nội bộ minh họa**, không phải metric chuẩn của mọi sản phẩm. Phải nói rõ khoảng thời gian, tập rule, scope và việc có loại những trường hợp unknown hay không.

## 30. Quy trình CI tham chiếu để tránh đếm trùng

~~~mermaid
flowchart TD
    B["Build mã Java / artifacts"] --> A1["Source analyzer"]
    B --> A2["Bytecode analyzer"]
    B --> A3["javac/Error Prone"]
    A1 --> R["Lưu raw results + metadata"]
    A2 --> R
    A3 --> R
    R --> N["Chuẩn hóa rule/location/trace"]
    N --> D["Loại exact technical duplicates"]
    D --> C["Correlate findings cùng run"]
    C --> P["So với baseline tương thích"]
    P --> Q{"Match chắc chắn?"}
    Q -->|Có| U["Existing/moved/resolved/new"]
    Q -->|Mơ hồ| V["Needs review / unknown"]
    U --> G["Quality gate + dashboard"]
    V --> G
    G --> H["Triage + sửa + kiểm thử"]
~~~

Quy trình trên nhấn mạnh **lưu raw data trước khi khử trùng**. Nếu chỉ giữ kết quả đã gộp mà không còn report gốc, khó chứng minh vì sao hai findings được coi là một hoặc vì sao issue bị đóng.

### Các bước triển khai theo thứ tự

1. Xác định bộ tool, JDK, classpath, source sets và module cần quét.
2. Tạo **baseline tương thích** với mã của nhánh tham chiếu.
3. Giữ raw reports cùng metadata commit, tool và cấu hình.
4. Chuẩn hóa URI/path, rule identity và thông tin location **nhưng không xóa provenance**.
5. Khử các bản sao kỹ thuật trong cùng producer/run.
6. Correlate findings của nhiều producer với bằng chứng và mức tin cậy.
7. Match baseline/candidate theo fingerprint, logical site và trace.
8. Đánh dấu những issue *new, existing, moved, resolved candidate, unknown*.
9. Kiểm tra độ đầy đủ của lần chạy trước khi đóng issue.
10. Áp quality gate theo **rule/risk policy**, không chỉ số dòng log.
11. Đưa trường hợp mơ hồ cho người phụ trách triage.
12. Giữ lịch sử để xác định reintroduced, rule migrations và hiệu quả sửa.

## 31. Kiểm thử chính thuật toán dedupe

Dedupe là một thành phần phần mềm, nên cũng có thể tạo **false positive matching** và **false negative matching**.

- **Over-merge:** hai vấn đề khác nhau bị coi là cùng issue, khiến lỗi mới bị che.
- **Under-merge:** cùng một vấn đề bị coi là hai issues, làm tăng giả số lỗi mới.

Cần có bộ mẫu kiểm thử:

| Mẫu | Kỳ vọng |
| --- | --- |
| Thêm 10 dòng comment phía trên finding | Vẫn cùng issue |
| Đổi vị trí dòng do format | Vẫn cùng issue khi đủ bằng chứng |
| Thêm dereference thứ hai trong cùng method | Issue mới không bị gộp với issue cũ |
| Đổi severity warning → error | Cùng issue, cập nhật thuộc tính |
| Rename file và move method mà code lỗi giữ nguyên | Candidate moved; so khớp bằng move/context |
| Hai tool báo cùng dereference | Correlation group có hai producer, giữ raw findings |
| Hai source khác nhau tới cùng SQL sink | Giữ hai trace; group remediation nếu phù hợp |
| Rule tắt ở candidate | Finding baseline thành not evaluated, không auto-resolved |
| Report timeout ở candidate | Không tuyên bố fixed |
| Finding biến mất sau sửa đúng | Resolved candidate, xác minh fix |
| Upload trùng một report | Chỉ một bản logical finding trong cùng run |
| Rule được đổi tên sau nâng version | Match có rule mapping đã kiểm chứng, không đếm all-new |

Đặc biệt, một hệ **có thể giảm over-merge bằng cách yêu cầu review** ở những trường hợp gần giống nhưng thiếu bằng chứng chắc chắn. Với lỗi bảo mật nghiêm trọng, tránh gộp quá mức thường quan trọng hơn việc làm dashboard gọn.

## 32. Một thí nghiệm thực hành so sánh kết quả

Giả sử có hai lần quét cùng module Java:

~~~text
RUN A
  N1: NULL_RULE / UserService.parseLength / line 20
  L1: LEAK_RULE / FileLoader.read / line 40
  S1: SQL_RULE  / UserDao.find / line 66

RUN B
  N2: NULL_RULE / UserService.parseLength / line 29
  S2: SQL_RULE  / UserDao.find / line 73
  C1: COLLECTION_RULE / Ids.contains / line 15
~~~

Giả định:

- N1 và N2 cùng một call site; chỉ thêm dòng.
- S1 và S2 cùng một SQL sink; chỉ format code.
- L1 biến mất **sau khi sửa bằng try-with-resources**, hai lần chạy có rule/scope tương đương và không timeout.
- C1 là mẫu collection mismatch mới trong code.
- Không có duplicate upload hoặc suppression thay đổi.

Kết quả đúng theo giả định:

| Finding | Đối chiếu | Kết luận |
| --- | --- | --- |
| N1 ↔ N2 | Cùng logical site và rule | Existing/moved |
| S1 ↔ S2 | Cùng sink và rule | Existing/moved |
| L1 ↔ không có | Đường leak đã sửa, scan hoàn tất | Resolved candidate |
| Không có ↔ C1 | Finding mới được kiểm tra | New candidate |

~~~text
A count = 3
B count = 3
Delta total = 0

Existing/moved = 2
Resolved candidate = 1
New candidate = 1
~~~

Một dashboard chỉ hiện **0 net new warnings** có thể khiến nhóm bỏ qua C1, dù có một lỗi mới. Đồng thời, nếu chỉ dùng line number, N2 và S2 có thể bị đếm sai thành **hai lỗi mới**. Đây chính là giá trị của matching theo vấn đề, không chỉ so tổng.

### Thay giả định để thấy giới hạn

Nếu RUN B **không quét FileLoader**, kết luận về L1 phải đổi thành **not evaluated**, không còn resolved candidate.

Nếu S2 xuất hiện do **rule SQL mới bật** còn S1 vốn không có, ta phải ghi **newly detected after rule update**, không vội kết luận PR đưa vào lỗi SQL.

## 33. Những nhầm lẫn thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Hai lần chạy có 20 warning nên không có lỗi mới.” | Tổng số bằng nhau không nói được số issue mới/fixed. |
| “Đổi số dòng là một issue mới.” | Line là vị trí, không phải identity bền vững. |
| “Cùng rule ID thì cùng bug.” | Một rule có thể báo hàng trăm call sites độc lập. |
| “Cùng CWE thì cùng finding.” | CWE phân nhóm điểm yếu, không phải khóa instance. |
| “Cùng message thì duplicate.” | Message trùng có thể xảy ra ở nhiều vị trí khác. |
| “Hash message hoặc line đủ để dedupe.” | Hash không bù thiếu ngữ nghĩa trong các trường đầu vào. |
| “Hai tool cùng báo NPE thì phải xóa một kết quả.” | Cần xác nhận cùng call site/đường; giữ provenance của cả hai. |
| “Hai taint trace tới một sink là một trace duy nhất.” | Có thể group remediation nhưng vẫn cần giữ thông tin các source khác nhau. |
| “Finding biến mất nghĩa là đã sửa.” | Có thể do rule tắt, module thiếu, timeout hoặc suppression. |
| “New theo baseline nghĩa là do commit mới tạo ra.” | Rule upgrade, scope mở rộng hoặc identity migration cũng tạo finding mới được báo. |
| “Severity đổi thì thành issue mới.” | Severity là thuộc tính observation/policy, không nhất thiết là danh tính. |
| “Có fingerprint thì so khớp luôn chính xác.” | Fingerprint có thể phụ thuộc version, line và thuật toán. |
| “CI xanh nghĩa tất cả lỗi cũ đã được giải quyết.” | Quality gate có thể chỉ xét findings mới hoặc mức ưu tiên chọn lọc. |
| “Gộp nhiều hơn luôn tốt hơn.” | Over-merge có thể che lỗi thật, gây false negative ở dashboard. |
| “Một issue có nhiều lần chạy phải bị xóa khỏi lịch sử.” | Giữ observations lịch sử để biết xu hướng và reintroduced. |
| “SARIF tự giải quyết trùng lặp giữa mọi công cụ.” | SARIF là định dạng trao đổi; matching cần logic riêng. |

## 34. Bài tập tự kiểm tra kèm đáp án

### Bài 1. Tổng số không thay đổi

A có 10 findings; B cũng có 10. Biết B có 2 findings mới và 2 findings cũ biến mất.

**Hỏi:** Có bao nhiêu lỗi mới?

**Đáp án:** Có **2 new candidates** theo giả định match đúng, không phải 0. Tổng không đổi vì 2 mới bù 2 cũ biến mất.

### Bài 2. Đổi số dòng

Cùng lỗi NPE ở method `parseLength` chuyển từ dòng 12 sang 27 sau thêm comment.

**Đáp án:** Nếu rule/call site/logic giống nhau và có bằng chứng đủ mạnh, phân loại **existing/moved**, không tạo issue mới chỉ do line.

### Bài 3. Hai call sites

Một method có hai lệnh `name.length()` và `address.length()` độc lập, cả hai bị báo NPE.

**Đáp án:** Không được gộp chỉ bằng `rule+method`. Cần call-site/context để giữ hai vấn đề nếu cả hai độc lập.

### Bài 4. Bản sao upload

Một build upload cùng report hai lần.

**Đáp án:** Có thể loại **technical duplicates** trong cùng producer/artifact/run, nhưng phải giữ log/provenance và không xóa lịch sử quan sát ở những build khác.

### Bài 5. Hai công cụ

Một source checker và bytecode checker cùng báo nullness ở `UserService.parseLength`.

**Đáp án:** Chưa đủ để gộp. Cần đối chiếu biểu thức/call site và trace, rồi tạo correlation group giữ cả hai findings gốc.

### Bài 6. Hai nguồn taint

`name` và `city` đều được nối vào cùng SQL query. Tool tạo hai trace.

**Đáp án:** Giữ cả hai trace nếu chúng chứng minh hai nguồn riêng. Có thể group dưới một hành động sửa `PreparedStatement`, nhưng không xóa nguồn dữ liệu thứ hai.

### Bài 7. Missing module

Candidate không quét module `legacy`, finding cũ của module ấy biến mất.

**Đáp án:** Ghi **not evaluated/out of scope**, không gọi resolved.

### Bài 8. Rule disabled

Baseline bật `SQL_RULE`, candidate tắt rule.

**Đáp án:** Không thể dùng việc không báo ở candidate làm bằng chứng SQL injection đã được sửa.

### Bài 9. Severity thay đổi

Cùng NPE chuyển từ `WARNING` sang `ERROR` vì policy mới.

**Đáp án:** Identity có thể giữ nguyên; cập nhật severity và ảnh hưởng đến quality gate, không tự tạo một issue mới.

### Bài 10. Đổi rule ID

Analyzer nâng phiên bản, `OLD_NULL` đổi thành `NEW_NULL`.

**Đáp án:** Nếu có mapping đáng tin về tương đương ngữ nghĩa, có thể match theo rule mapping cùng vị trí/trace. Không tự coi mọi finding v2 là mới.

### Bài 11. Fingerprint theo message

Một finding có message đổi vì rename biến, fingerprint được tính từ nguyên message.

**Đáp án:** Fingerprint có thể vỡ dù lỗi còn nguyên. Cần dùng logical site/source context và giữ version thuật toán.

### Bài 12. Finding mất vì timeout

Candidate có 0 finding ở một class nhưng analysis log cho biết timeout.

**Đáp án:** Đánh dấu **unknown/incomplete**, không resolved.

### Bài 13. Merge base

PR tách từ commit A; main đã có thêm commit B. Baseline được lấy ngẫu nhiên từ một bản release rất cũ.

**Đáp án:** So sánh có thể quy nhầm lỗi từ các thay đổi không thuộc PR. Phải khai báo rõ commit baseline và chính sách so với merge base hoặc target branch phù hợp.

### Bài 14. Reintroduced

Issue xuất hiện ở run 1, được xác minh sửa ở run 2 đầy đủ, rồi xuất hiện lại cùng logical site ở run 3.

**Đáp án:** Có thể phân loại **reintroduced** nếu identity và coverage nhất quán, thay vì chỉ “new”.

### Bài 15. Over-merge

Hệ dedupe match mọi finding có cùng `ruleId + class`.

**Đáp án:** Đây là thiết kế quá thô, có thể gộp các call sites độc lập, che finding mới. Cần logical site/context và matching một-đối-một.

### Bài 16. Under-merge

Hệ coi `file:line:message` là định danh; một formatter đổi line nhưng code lỗi không đổi.

**Đáp án:** Dễ tạo issue mới giả. Dùng fingerprint/semantic site và mapping vị trí thay vì chỉ line/message.

### Bài 17. SARIF

**Hỏi:** `ruleId` khác `partialFingerprints` và `baselineState` thế nào?

**Đáp án:** `ruleId` xác định checker; `partialFingerprints` có thể giúp nhận diện instance; `baselineState` là trạng thái so sánh nếu đã được tính. Chúng không thay thế nhau.

### Bài 18. Dùng một số cho dashboard

Dashboard chỉ báo “+3 warnings”.

**Hỏi:** Cần bổ sung thông tin gì?

**Đáp án:** Ít nhất cần **new, existing/moved, resolved candidates, unknown**, rule/source-set scope, suppression và completeness. Số +3 là chênh tổng, không cho biết có bao nhiêu lỗi thực sự mới.

## 35. Quy trình ghi nhớ

~~~text
A. XÁC ĐỊNH TẬP SO SÁNH
   Commit/branch, source/JAR, modules, JDK, rule profile,
   analyzer version, scope completeness.

B. GIỮ RAW RESULTS
   Tool, rule ID, message, location, trace, severity,
   fingerprints, suppression, run metadata.

C. CHUẨN HÓA CÓ THỂ KIỂM TOÁN
   Path/URI, logical symbol, rule mappings, site/context.
   Không xóa nguồn gốc từng finding.

D. KHỬ TRÙNG TRONG RUN
   Loại duplicate upload/technical copies.
   Correlate nhiều tools theo bằng chứng, không chỉ message/CWE.

E. MATCH QUA THỜI GIAN
   Exact compatible fingerprint -> logical site -> trace.
   Áp one-to-one; trường hợp split/merge thì review.

F. PHÂN LOẠI KẾT QUẢ
   Existing/moved; new candidate; resolved candidate;
   reintroduced; unknown/not evaluated.

G. XÁC MINH VÀ RA QUYẾT ĐỊNH
   Kiểm tra code/trace/coverage, triage, quality gate,
   test và giữ lịch sử.
~~~

## 36. Ghi nhớ

**So sánh kết quả phân tích tĩnh giữa các lần chạy là bài toán nhận diện cùng một vấn đề**, không phải bài toán trừ hai số warning. Một finding có thể đổi dòng, đổi message hoặc được báo bởi hai công cụ mà vẫn là cùng một rủi ro. Ngược lại, hai call sites có cùng rule không tự là duplicate.

Muốn so sánh đáng tin cậy, cần **baseline rõ ràng, metadata run có thể kiểm toán, định danh nhiều mức, fingerprint có phiên bản, vị trí logic, trace, matching một-đối-một và cơ chế giữ trường hợp không chắc chắn**. Cần tách **technical deduplication**, **cross-tool correlation** và **matching qua thời gian**, đồng thời giữ raw findings để không làm mất bằng chứng.

Khi áp dụng vào IDE, build và CI, đừng chỉ hỏi **“Lần này có thêm bao nhiêu warning?”**. Hãy hỏi: **“Bao nhiêu vấn đề thực sự mới, bao nhiêu chỉ đổi vị trí, bao nhiêu đã sửa với coverage đầy đủ, và bao nhiêu kết quả đang bị gộp hoặc ẩn?”**. Trả lời được những câu hỏi ấy sẽ giúp đội ngũ chặn hồi quy có căn cứ, giảm đếm trùng và không vô tình che đi những lỗi Java vẫn còn tồn tại.
