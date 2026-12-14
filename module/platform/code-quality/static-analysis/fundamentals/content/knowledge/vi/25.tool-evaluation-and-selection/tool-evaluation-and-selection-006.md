# Đánh giá chất lượng thông báo, đường đi và khả năng tái hiện

Hai công cụ phân tích tĩnh cùng báo một cảnh báo tại `UserService.java:42` nhưng chưa chắc chúng cung cấp cùng một mức bằng chứng. Công cụ thứ nhất chỉ nói “giá trị có thể null”; công cụ thứ hai chỉ ra tham số đầu vào, phép gán qua hai biến, nhánh điều kiện và lệnh dereference. Một công cụ khác có thể chỉ ra đường đi nhưng dựa trên giả định sai về callback. Cả ba kết quả đều là một finding, nhưng giá trị thực tế đối với người review rất khác nhau.

Chọn công cụ phân tích tĩnh Java vì thế không nên chỉ nhìn số lượng cảnh báo, tốc độ hoặc giao diện. Cần đánh giá đồng thời **chất lượng thông báo**, **chất lượng đường đi/bằng chứng** và **khả năng tái hiện**. Một finding tốt phải giúp người đọc xác định rule đang khẳng định điều gì, kiểm tra được đường mà analyzer suy ra, hiểu các giả định và tái chạy được phép phân tích trên đúng phiên bản mã.

Bài thuộc chương **Đánh giá và chọn công cụ** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Nội dung đặt các kết quả phân tích vào bối cảnh mã nguồn và bytecode Java, luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, false positive/false negative và quy trình đưa công cụ vào IDE, build, CI.

> **Nguyên tắc:** Một cảnh báo dễ đọc chưa chắc đúng; một trace dài chưa chắc khả thi; một lần chạy tái hiện ổn định chưa chứng minh đó là bug thật. Ba câu hỏi này cần được đánh giá riêng rồi mới kết hợp thành quyết định chọn công cụ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt finding, logical defect, trace, witness, false positive, false negative và reproducibility.
2. Xây dựng bộ mẫu có nhãn để đánh giá chất lượng cảnh báo của một hoặc nhiều analyzer.
3. Tính và diễn giải precision, recall, F1 cùng số lượng finding trùng theo đúng đơn vị đánh giá.
4. Đánh giá trace theo vị trí, nguồn dữ liệu, bước lan truyền, sink, điều kiện nhánh, call chain và giả định.
5. Kiểm tra đường đi có khả thi theo ngữ nghĩa Java, bao gồm guard, alias, field mutation, exception và dynamic dispatch.
6. Tạo ca tái hiện tối thiểu mà không vô tình xóa mất điều kiện gây lỗi.
7. Ghi đủ provenance để người khác chạy lại trên cùng commit, JDK, classpath, ruleset và artifact.
8. So sánh công cụ theo loại phân tích, phạm vi, độ chính xác, khả năng giải thích, chi phí và khả năng tích hợp.
9. Đưa kết quả đánh giá vào quyết định lựa chọn, cấu hình và triển khai CI có thể kiểm toán.

## 1. Ba câu hỏi độc lập khi đánh giá một finding

Khi analyzer báo một vấn đề, hãy tách ba câu hỏi:

| Chiều đánh giá | Câu hỏi chính | Bằng chứng cần xem |
|---|---|---|
| **Chất lượng thông báo** | Finding có mô tả đúng loại vấn đề và vị trí hữu ích không? | Rule ID, message, location, severity/priority, symbol |
| **Chất lượng đường đi** | Analyzer giải thích được dữ liệu hoặc điều kiện dẫn đến vấn đề đến mức nào? | Source, propagation, sink, CFG path, call chain, alias, path condition |
| **Khả năng tái hiện** | Người khác có thể tái chạy và kiểm tra kết quả trên đúng đầu vào không? | Commit, tool/version, ruleset, classpath, JDK, command, artifact, report |

Một công cụ có thể có message rất rõ nhưng không có trace. Một công cụ có trace chi tiết nhưng giữ cả nhánh không thể xảy ra. Một công cụ có kết quả ổn định giữa nhiều lần chạy nhưng vẫn có thể ổn định báo sai.

### 1.1. Chất lượng thông báo không chỉ là câu chữ

Thông báo “Possible null dereference” hữu ích hơn thông báo chung “Potential issue” nếu nó cho biết:

- Rule nào đang chạy và phiên bản nào tạo ra cảnh báo.
- Vị trí cụ thể của dereference.
- Biến/receiver nào có thể null.
- Điều kiện hoặc trạng thái nào khiến rule nghi ngờ.
- Mức ưu tiên và ý nghĩa của mức đó theo công cụ.
- Liên kết tới tài liệu rule và hướng xử lý.

Message không nên khẳng định chắc chắn “NPE xảy ra” nếu analyzer chỉ suy ra khả năng theo một abstraction có thể tạo false positive.

### 1.2. Trace chi tiết không tự bảo đảm đúng

Một trace gồm nhiều bước có thể vẫn sai vì:

- Nó kết hợp trạng thái từ hai nhánh không thể cùng xảy ra.
- Call graph giữ một implementation không thể nhận receiver ở call site.
- Analyzer giả định một method không sửa field nhưng method thực tế có side effect.
- Sanitizer hoặc ownership transfer chưa được mô hình đúng.
- Alias abstraction quá rộng.
- Thiếu classpath khiến callee được thay bằng summary mặc định.

Reviewer cần kiểm tra tính khả thi của đường đi, không chỉ đếm số bước.

### 1.3. Tái hiện ổn định không đồng nghĩa với xác nhận bug

Nếu cùng một commit và cấu hình luôn sinh một warning, ta có tính ổn định của kết quả. Nhưng nếu warning đó là false positive do analyzer không hiểu guard, nó vẫn là false positive ở mọi lần chạy.

Ngược lại, nếu finding chỉ xuất hiện trong một lần chạy vì classpath, cache hoặc source mapping khác nhau, kết quả chưa đủ tin cậy để làm căn cứ chính sách.

## 2. Phân biệt finding, bug và đơn vị đánh giá

Một **finding** là một kết quả do analyzer báo. Một **logical defect** là vấn đề gốc trong chương trình. Một defect có thể sinh nhiều finding:

- Nhiều rule cùng phát hiện một lỗi.
- Một rule báo ở nhiều call site của cùng lỗi.
- Một đường taint tạo nhiều result tại các sink khác nhau.
- Một warning dịch dòng sau refactor nhưng vẫn cùng logical issue.

Ngược lại, hai finding cùng rule và cùng file có thể là hai lỗi hoàn toàn khác nhau.

### 2.1. Chọn đơn vị trước khi tính metric

| Đơn vị | Phù hợp khi | Rủi ro |
|---|---|---|
| Finding instance | Đánh giá khối lượng cảnh báo developer phải đọc | Đếm trùng cùng defect |
| Logical defect | Đánh giá số bug được phát hiện | Khó ghép finding tương đương giữa tool |
| (rule, symbol, location, commit) | Đánh giá ổn định theo phiên bản | Location có thể đổi khi refactor |
| (target, rule) | Đánh giá cơ hội phát hiện trong một phạm vi đã định | Phải xác định target và rule nào bắt buộc |

Không được lấy số finding của tool A ở mức call site so với số logical defect của tool B rồi kết luận tool nào chính xác hơn.

### 2.2. Ví dụ đếm trùng

Giả sử cùng một lỗi nullness được báo tại ba điểm sử dụng:

```text
CustomerService.java
  F1: formatName() -> value.trim()
  F2: auditName()  -> value.length()
  F3: exportName() -> value.toLowerCase()

Root cause: caller truyền nullable value mà không kiểm tra.
```

Ở mức finding, có thể ghi ba cảnh báo. Ở mức defect, có thể là một lỗi gốc ở hợp đồng caller. Báo cáo đánh giá nên nêu rõ số finding và số logical defect thay vì chọn một con số rồi bỏ mất ngữ cảnh.

## 3. Xây bộ mẫu có nhãn để đánh giá công cụ

Không thể đánh giá chất lượng cảnh báo chỉ bằng cách đọc những cảnh báo mà công cụ đã phát ra. Nếu không có mẫu bug thật mà analyzer bỏ sót, ta không biết recall.

Một bộ mẫu có nhãn cần có:

- Các bug thật đã được xác minh.
- Các trường hợp an toàn nhưng analyzer dễ báo nhầm.
- Các trường hợp khó: callback, alias, reflection, exception path, generated code.
- Các target không có finding để kiểm tra phạm vi và false negative.
- Bản ghi rule, commit, tool version, classpath và bằng chứng gán nhãn.

### 3.1. Nhãn nên có ít nhất ba trạng thái

| Nhãn | Ý nghĩa | Ví dụ |
|---|---|---|
| `CONFIRMED_BUG` | Có vi phạm theo định nghĩa rule và bằng chứng đủ | Input nullable có đường tới dereference |
| `CONFIRMED_NOT_BUG` | Bằng chứng cho thấy thuộc tính không bị vi phạm | Guard chi phối dereference trên cùng local không đổi |
| `UNDETERMINED` | Thiếu thông tin để kết luận | Không rõ ownership của stream hoặc implementation động |

Không ép `UNDETERMINED` vào nhóm negative chỉ để phép tính dễ hơn. Với rule bảo mật, “chưa tìm được cách khai thác” không đồng nghĩa “đã chứng minh an toàn”.

### 3.2. Nguồn tạo bộ mẫu

Có thể kết hợp:

1. Bug lịch sử đã được sửa và có commit/test tái hiện.
2. Review thủ công trên mẫu code được chọn độc lập.
3. Fixture nhỏ do nhóm tạo để kiểm tra một rule.
4. Mutation/seeded bug trong môi trường test.
5. Ca an toàn có guard, sanitizer hoặc ownership contract đã được xác nhận.
6. Finding đã adjudicate từ nhiều dự án/module.

Mỗi nguồn có thiên lệch riêng. Seeded bug đơn giản có thể dễ phát hiện hơn lỗi production đi qua nhiều framework callback. Cần báo cáo nguồn mẫu và giới hạn đại diện.

### 3.3. Tránh chọn mẫu chỉ từ finding hiện có

Nếu chỉ lấy 100 cảnh báo do analyzer A phát ra rồi gán nhãn, ta có thể ước lượng precision của A trên mẫu đó. Nhưng không biết:

- Bug nào analyzer A không tạo candidate.
- Bug nào nằm trong file bị exclude.
- Rule nào không được bật.
- Đường đi nào bị cắt bởi timeout.
- Những target không có cảnh báo có thực sự được phân tích hay không.

Để đánh giá recall end-to-end, cần một tập positive độc lập với kết quả đã lọc của analyzer.

## 4. Ma trận nhầm lẫn và metric cơ bản

Với một tập đánh giá có nhãn và một rule cụ thể:

| | Thực tế có bug | Thực tế không có bug |
|---|---:|---:|
| Analyzer báo | TP – true positive | FP – false positive |
| Analyzer không báo | FN – false negative | TN – true negative |

Công thức:

\[
\mathrm{Precision}=\frac{TP}{TP+FP}
\]

\[
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

\[
F_1=\frac{2TP}{2TP+FP+FN}
\]

Precision trả lời: trong những finding được báo, tỷ lệ nào đúng theo nhãn? Recall trả lời: trong các bug thật của corpus, tỷ lệ nào được phát hiện?

### 4.1. Ví dụ tính

Giả sử bộ mẫu có 40 bug thật và 60 trường hợp không bug. Analyzer báo 32 bug thật và 12 trường hợp không bug:

- TP = 32
- FP = 12
- FN = 8
- TN = 48

Khi đó:

\[
\mathrm{Precision}=\frac{32}{44}\approx72.73\%
\]

\[
\mathrm{Recall}=\frac{32}{40}=80\%
\]

\[
F_1=\frac{64}{64+12+8}\approx76.19\%
\]

Các tỷ lệ này chỉ có ý nghĩa trên bộ mẫu và cách lấy mẫu đã mô tả. Nếu corpus được cố tình cân bằng 40 positive/60 negative, precision không mặc nhiên là precision production.

### 4.2. Báo số đếm cùng tỷ lệ

Nên báo 32/40 (80%) thay vì chỉ 80%. Nếu một rule có 2 positive và phát hiện cả 2, recall là 100% trên 2 mẫu — nhưng bằng chứng vẫn rất hạn chế.

Nếu mẫu số bằng 0, metric tương ứng là không xác định theo quy ước báo cáo; không tự gán 100%.

### 4.3. Đừng chỉ tối ưu F1

Một công cụ có precision cao nhưng bỏ sót nhiều bug critical có thể không phù hợp cho security gate. Một công cụ có recall cao nhưng tạo nhiều FP có thể phù hợp cho nightly advisory scan hơn là chặn mọi PR.

Chọn metric phải gắn với mục tiêu:

- Giảm thời gian triage: precision và số finding trùng.
- Không bỏ sót lỗ hổng trọng yếu: recall trên rule/nhóm rủi ro.
- Tìm defect logic: tỷ lệ phát hiện trên corpus bug có witness.
- Đánh giá vận hành: completion, thời gian, bộ nhớ và khả năng tái chạy.

## 5. Đánh giá theo rule và nhóm rủi ro

Không gộp tất cả rule thành một điểm trung bình duy nhất. Một công cụ có thể rất tốt với unused variable và empty catch nhưng yếu với taint liên phương thức.

Nên phân tầng theo:

- Rule ID hoặc nhóm rule: nullness, taint, resource, concurrency, API misuse, architecture.
- Severity/impact theo policy.
- Module: gateway, billing, core library, test.
- Source-level hay bytecode-level.
- Độ sâu call chain và dạng code: lambda, callback, reflection, generated source.
- Mức phức tạp của path: guard đơn giản, nhiều nhánh, exception, alias.

### 5.1. Ví dụ so sánh hai công cụ

Cùng corpus gồm 50 bug thật và 100 trường hợp không bug:

| Metric | Tool A | Tool B |
|---|---:|---:|
| TP | 42 | 38 |
| FP | 18 | 6 |
| FN | 8 | 12 |
| TN | 82 | 94 |
| Precision | 70.00% | 86.36% |
| Recall | 84.00% | 76.00% |
| F1 | 76.36% | 80.85% |

Tool B có precision và F1 cao hơn; Tool A bắt được nhiều bug thật hơn. Nếu corpus chứa lỗi auth/SQL critical, nhóm có thể ưu tiên recall của A cho rule đó, đồng thời dùng B để giảm nhiễu ở nhóm khác.

Không có kết luận “A tốt hơn” hay “B tốt hơn” nếu chưa nêu mục tiêu, rule, mức rủi ro và chi phí review.

## 6. Chất lượng trace: từ vị trí đến bằng chứng đường đi

Một trace có thể cung cấp nhiều mức thông tin. Có thể dùng rubric nội bộ như sau:

| Mức | Nội dung | Giá trị cho reviewer |
|---|---|---|
| 0 | Chỉ có tên rule/message chung | Khó kiểm chứng |
| 1 | Primary location chính xác | Tìm được dòng cần đọc |
| 2 | Có related locations hoặc source/sink | Thấy các điểm liên quan |
| 3 | Có chuỗi propagation/call chain | Hiểu dữ liệu đi qua đâu |
| 4 | Có path conditions/assumptions và giải thích trạng thái | Đánh giá khả thi tốt hơn |
| 5 | Có witness cụ thể hoặc test tái hiện độc lập | Bằng chứng mạnh cho trường hợp đó |

Đây là thang đánh giá nội bộ gợi ý, không phải chuẩn phân cấp chính thức của SARIF hay bất kỳ analyzer nào. Không phải rule nào cũng cần mức 5; rule cấu trúc như empty catch có thể giải thích tốt bằng một location và node AST.

### 6.1. Trace tốt cần trả lời câu hỏi gì?

Với nullness:

- Giá trị bắt đầu từ đâu?
- Nó có thể null vì hợp đồng nào?
- Có guard nào loại trạng thái null?
- Guard có áp dụng cho đúng symbol/alias không?
- Có phép gán hoặc callback giữa guard và dereference không?

Với taint:

- Source nào tạo dữ liệu chưa tin cậy?
- Dữ liệu qua tham số, return, field hay collection nào?
- Sanitizer có thực sự phù hợp với sink context không?
- Sink sử dụng dữ liệu làm cú pháp hay chỉ làm giá trị?
- Có đường điều khiển và call target nào khiến path khả thi?

Với resource:

- Ai sở hữu resource?
- Resource được tạo ở đâu?
- Đường return/throw nào thoát khỏi scope?
- Có close/transfer trên mọi đường phù hợp không?
- Alias hoặc wrapper có làm thay đổi nghĩa vụ đóng không?

### 6.2. Trace dài có thể làm giảm khả năng đọc

Một trace 40 bước không nhất thiết tốt hơn trace 8 bước nếu nó chứa nhiều bước không liên quan hoặc lặp. Nên đánh giá:

- **Tính liên quan:** mỗi bước có đóng góp vào kết luận không?
- **Tính liên tục:** dữ liệu/đối tượng có được theo đúng qua các bước không?
- **Tính dễ đọc:** reviewer xác định được source, sink và nhánh quan trọng không?
- **Tính trung thực:** tool có phân biệt bước đã biết với giả định không?
- **Khả năng mở rộng:** người review có thể mở source/callee và kiểm chứng không?

Độ dài trace là số đo rất yếu nếu đứng riêng.

## 7. Kiểm tra đường đi có khả thi theo CFG và ngữ nghĩa Java

Một trace là một giả thuyết về đường đi. Để xác nhận, cần xem các điều kiện và trạng thái ở từng điểm.

### 7.1. Guard phải chi phối đúng dereference

Mã:

```java
static int safeLength(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

Nếu value là local parameter và không bị gán lại sau guard, đường tới value.length() chỉ đi qua nhánh value != null. Một finding NPE tại đây có thể là false positive nếu analyzer không giữ refinement.

Sơ đồ:

```text
             value == null?
               /       \
            true       false
             |           |
          return 0   value.length()
```

### 7.2. Field mutable khác local bất biến

```java
final class Holder {
    String value;

    int length(Runnable callback) {
        if (value == null) {
            return 0;
        }
        callback.run();
        return value.length();
    }
}
```

Callback có thể sửa value qua alias; một thread khác cũng có thể tác động nếu không có đồng bộ thích hợp. Guard đầu method chưa chắc bảo vệ lần đọc field sau callback.

Khi review, hãy kiểm tra symbol, alias, mutation, callback, concurrency thay vì chỉ thấy một guard.

### 7.3. Exception path cũng là đường đi

```java
static int readFirst(java.io.InputStream input)
        throws java.io.IOException {
    int value = input.read();
    input.close();
    return value;
}
```

Nếu read ném IOException, close không chạy. Một trace resource leak chỉ xét đường return bình thường là chưa đủ. Cần xem exceptional control-flow edges.

### 7.4. Dynamic dispatch và reflection

Nếu trace đi qua interface:

```java
interface Transformer {
    String transform(String input);
}

static String process(Transformer transformer, String input) {
    return transformer.transform(input);
}
```

Muốn xác nhận taint hoặc sanitizer behavior, cần biết implementation nào có thể được gọi. Nếu analyzer giữ mọi implementation khả dĩ, trace có thể bảo thủ. Nếu thiếu implementation trong classpath, kết quả có thể thiếu hoặc chuyển sang unknown.

## 8. Đánh giá source, propagation và sink trong cảnh báo taint

Với SQL injection, không chỉ nhìn dòng executeQuery. Cần hiểu input được dùng theo cách nào.

Mẫu nguy hiểm:

```java
static java.sql.ResultSet unsafeQuery(
        java.sql.Connection connection, String externalOwner)
        throws java.sql.SQLException {

    String sql = "SELECT id FROM accounts WHERE owner = '"
            + externalOwner + "'";

    try (java.sql.Statement statement = connection.createStatement()) {
        return statement.executeQuery(sql);
    }
}
```

Nếu externalOwner là input chưa tin cậy, nó được nối vào SQL command text. Một trace tốt chỉ ra:

1. Source nhận dữ liệu.
2. Phép gán/return truyền dữ liệu.
3. Phép nối chuỗi tạo SQL.
4. Sink thực thi query.
5. Giả định về source, sanitizer và call path.

Hướng sửa thông thường là bind giá trị:

```java
static int countByOwner(
        java.sql.Connection connection, String externalOwner)
        throws java.sql.SQLException {

    String sql = "SELECT id FROM accounts WHERE owner = ?";
    int count = 0;

    try (java.sql.PreparedStatement statement =
            connection.prepareStatement(sql)) {
        statement.setString(1, externalOwner);
        try (java.sql.ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                count++;
            }
        }
    }
    return count;
}
```

### 8.1. Đánh giá sanitizer đúng ngữ cảnh

Một method tên sanitize không mặc nhiên làm sạch dữ liệu cho mọi sink. Escape cho HTML text không đồng nghĩa escape cho SQL; URL encoding không đồng nghĩa shell escaping.

Reviewer nên kiểm tra:

- Sanitizer được áp dụng trước sink chưa?
- Nó có đúng loại context không?
- Dữ liệu có bị nối thêm sau sanitize không?
- Có nhánh bypass sanitizer không?
- Tool có model đúng API và phiên bản thư viện không?

Một trace thiếu bước sanitizer có thể là false positive; một trace coi validator không liên quan là sanitizer có thể là false negative.

## 9. Đánh giá finding resource và ownership

Resource analysis phụ thuộc hợp đồng sở hữu:

```java
static java.io.InputStream openForCaller(java.nio.file.Path path)
        throws java.io.IOException {
    return java.nio.file.Files.newInputStream(path);
}
```

Nếu method chuyển ownership stream cho caller, không đóng trước khi return có thể là đúng. Một tool thiếu ownership model có thể báo false positive.

Ngược lại:

```java
static int unsafeRead(java.nio.file.Path path)
        throws java.io.IOException {
    java.io.InputStream input = java.nio.file.Files.newInputStream(path);
    int result = input.read();
    input.close();
    return result;
}
```

Nếu read ném, resource không được đóng. Một trace tốt nên cho thấy allocation/open, đường exception và điểm thoát không release.

Khi đánh giá công cụ, hãy đưa cả hai trường hợp vào corpus: một leak thật và một ownership transfer hợp lệ. Nếu chỉ có mẫu leak đơn giản, ta không đo được khả năng phân biệt của analyzer.

## 10. Khả năng tái hiện có ba lớp

Từ “reproducible” thường được dùng cho nhiều ý khác nhau:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| **Run reproducibility** | Cùng input/config chạy lại có cho kết quả tương đương không? | Cùng commit và ruleset, finding/fingerprint ổn định |
| **Environment reproducibility** | Người khác dựng lại được môi trường phân tích không? | JDK, dependency, classpath, plugin, container |
| **Defect reproducibility** | Có thể kiểm tra độc lập hành vi hoặc đường lỗi không? | Unit test, integration test, witness input hoặc proof review |

Một finding có thể ổn định giữa các lần chạy nhưng không có witness runtime. Một bug có thể tái hiện bằng test nhưng analyzer không tái hiện được vì cấu hình sai. Cần ghi rõ đang nói đến lớp nào.

### 10.1. Run reproducibility

Chạy cùng một analyzer nhiều lần trên cùng input. So sánh:

- Số finding theo rule và logical issue.
- Rule ID, location và fingerprint.
- Code flow/related locations.
- Severity/level theo cấu hình.
- Trạng thái parse, timeout, skipped units.
- Khác biệt do concurrency hoặc cache.

Không yêu cầu report byte-for-byte giống hệt nếu có timestamp, run ID hoặc thứ tự result không ổn định. Hãy so nội dung ngữ nghĩa sau chuẩn hóa.

### 10.2. Environment reproducibility

Để một reviewer khác tái chạy, cần ghi:

- Repository URL hoặc snapshot và commit SHA.
- JDK vendor/version, compiler flags và target bytecode.
- Maven/Gradle wrapper version và plugin version.
- Dependency lock/resolution và auxiliary classpath.
- Analyzer version, ruleset, rule properties, custom rules.
- Source/sink/sanitizer models, annotations và suppressions.
- Source set, include/exclude, entry points.
- OS/container image, encoding và working directory khi có ảnh hưởng.
- Command line, environment variables không chứa secret.
- Cache state hoặc quy tắc invalidation.
- Artifact checksum và report checksum nếu cần.

### 10.3. Defect reproducibility

Có thể tái hiện bằng:

- Một test thất bại trên bản lỗi và đạt sau sửa.
- Một integration test với dependency thật hoặc test double phù hợp.
- Một input witness cho đường cụ thể.
- Một lập luận path-condition/ownership được review độc lập.
- Một fixture tối thiểu giữ lại các điều kiện gây lỗi.

Không phải finding tĩnh nào cũng dễ có test runtime. Khi không thể tái hiện động, cần bằng chứng phân tích và giả định rõ ràng, không tự gán false positive.

## 11. Tạo ca tái hiện tối thiểu mà không làm mất bug

Một reproducer tốt thu nhỏ chương trình nhưng vẫn giữ điều kiện cần thiết tạo ra finding.

Quy trình:

1. Lưu commit và report ban đầu.
2. Xác định source, sink, method và call chain liên quan.
3. Tạo nhánh/worktree hoặc fixture độc lập.
4. Loại dependency không liên quan từng bước.
5. Sau mỗi bước, chạy lại test/analyzer để xác nhận finding còn tồn tại.
6. Ghi lại dependency, annotation, config hoặc callback nào không thể bỏ.
7. Khi đã tối thiểu, tạo test hoặc tài liệu tái hiện.
8. So lại với code gốc để chắc chắn reproducer không tạo ra một vấn đề khác.

### 11.1. Over-minimization

Giả sử bug chỉ xuất hiện khi một callback cập nhật field giữa guard và use. Nếu rút gọn callback thành no-op, finding biến mất. Không thể kết luận analyzer ban đầu sai; reproducer đã loại bỏ điều kiện gây lỗi.

### 11.2. Under-minimization

Nếu giữ cả ứng dụng, database, mạng và toàn bộ framework, người review khó xác định phần nào thực sự cần. Nên tạo một reproducer nhỏ nhưng giữ đúng:

- Kiểu dữ liệu và contract.
- Thứ tự lời gọi.
- Mutation/alias.
- Exception path.
- Classpath/API có liên quan.
- Cấu hình analyzer và source/sink model.

### 11.3. Test ví dụ cho nullness

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

final class NameFormatterTest {
    @Test
    void nullInputReproducesDereference() {
        assertThrows(
                NullPointerException.class,
                () -> NameFormatter.unsafeLength(null));
    }
}
```

Test này chứng minh một input cụ thể gây NPE ở implementation tương ứng. Nó không chứng minh mọi finding nullness trong dự án đều đúng, cũng không đánh giá coverage của analyzer.

## 12. Đánh giá khả năng tái hiện của một trace

Khi nhận trace từ tool, hãy phân loại mức độ bằng chứng:

| Dạng bằng chứng | Điều nó hỗ trợ | Giới hạn |
|---|---|---|
| Primary location | Tìm được điểm cảnh báo | Không giải thích nguyên nhân |
| Related locations | Xem caller, declaration hoặc nguồn liên quan | Không nhất thiết là thứ tự thực thi |
| Data-flow trace | Theo dõi propagation theo model | Có thể chứa path trừu tượng |
| Path conditions | Kiểm tra nhánh và giả định | Cần đối chiếu semantics Java |
| Call chain | Xem callee và context | Dynamic dispatch/reflection có thể chưa đầy đủ |
| Concrete witness | Có input/sequence làm lộ lỗi | Có thể chỉ bao phủ một trường hợp |
| Regression test | Có thể chạy lại trong build | Không chứng minh mọi đường khác |
| Independent proof/review | Lập luận dựa trên CFG, contract, ownership | Phụ thuộc chất lượng giả định và reviewer |

Một trace có giá trị khi reviewer có thể đi từ kết luận về lại mã, kiểm tra từng bước và chỉ ra chính xác chỗ nào khả thi hoặc không khả thi.

## 13. Đo độ ổn định qua nhiều lần chạy

Một phép thử đơn giản:

- Cùng commit, tool version, ruleset và classpath.
- Chạy nhiều lần trong cùng môi trường.
- Chạy lại với cache lạnh và cache nóng nếu cache được sử dụng.
- Thử concurrency khác nhau trong phạm vi hỗ trợ.
- Chuẩn hóa thứ tự result và loại metadata thay đổi theo run.
- So sánh logical fingerprints, locations, traces và completion.

### 13.1. Kết quả không ổn định cần điều tra

Nếu finding xuất hiện ở 3/5 lần chạy:

- Có thể có race hoặc shared state trong custom rule.
- Có thể timeout ngẫu nhiên làm một số module không hoàn tất.
- Có thể cache hoặc incremental invalidation không ổn định.
- Có thể thứ tự xử lý ảnh hưởng heuristic.
- Có thể converter/uploader làm mất hoặc gộp result khác nhau.

Không nên lấy lần chạy sạch nhất để báo cáo. Cần phân loại nondeterminism, partial execution và semantic output variation.

### 13.2. So sánh ngữ nghĩa thay vì so JSON thô

Các trường như run ID, timestamp, thứ tự result hoặc absolute workspace path có thể thay đổi mà finding vẫn tương đương. Ngược lại, cùng số dòng và cùng message không bảo đảm logical issue giống nhau.

Một khóa so sánh nội bộ có thể dựa trên:

```text
tool identity + tool version
rule ID + ruleset/config hash
logical symbol/location
source-to-sink or resource trace identity
stable partial fingerprint
commit and artifact provenance
```

Đây là thiết kế đối chiếu, không phải công thức fingerprint bắt buộc của SARIF hay mọi analyzer.

## 14. Chọn công cụ theo loại phân tích, không theo một bảng xếp hạng chung

Các họ công cụ có điểm mạnh khác nhau:

| Họ công cụ | Đầu vào/biểu diễn nổi bật | Phù hợp để đánh giá | Câu hỏi cần xác minh |
|---|---|---|---|
| Source AST/rule | Java source, AST, symbol/type tùy rule | Cấu trúc, API usage, style, một số bug pattern | Rule có hiểu type và path cần thiết không? |
| Compiler-integrated checks | AST/type/semantic information trong compile | Bug pattern sớm, contract kiểu | Có chạy trên mọi module và đúng compiler version không? |
| Bytecode analysis | class/jar, bytecode graph | Bug pattern sau compile, một số data-flow checks | Artifact/classpath có đúng commit không? |
| Query/database analysis | Database mô hình source, call graph, data flow | Truy vấn liên phương thức, security path | Query/model có phù hợp framework và sink không? |
| Pattern + data-flow tools | Pattern source và data-flow tùy cấu hình | Tìm nhanh mẫu code, một số source-to-sink flows | Rule có taint semantics hay chỉ structural match? |
| Architecture/dependency analysis | Module/class/dependency graph | Vi phạm tầng và hướng phụ thuộc | Graph có đầy đủ generated/reflection dependencies không? |

Ví dụ công cụ thường gặp trong Java ecosystem gồm PMD, Checkstyle, Error Prone, SpotBugs, CodeQL và Semgrep. Đây là ví dụ theo họ công cụ, không phải xếp hạng hay khẳng định các sản phẩm có khả năng tương đương. Cần đánh giá phiên bản, rule, plugin, query, classpath và cấu hình thực tế.

### 14.1. Đừng yêu cầu một công cụ chứng minh mọi thuộc tính

- Rule style không được thiết kế để chứng minh SQL injection không tồn tại.
- Bytecode analyzer có thể không giữ đầy đủ ý định và annotation source.
- AST rule có thể không theo taint qua nhiều helper.
- Query liên phương thức có thể tốn tài nguyên và cần model framework.
- Compiler check có thể rất tốt ở một số API misuse nhưng không thay thế full security review.

Chọn bộ công cụ bổ sung nhau có thể phù hợp hơn một công cụ duy nhất, miễn là kiểm soát trùng lặp và nguồn gốc finding.

## 15. Ma trận đánh giá công cụ

Một scorecard có thể chia thành các nhóm:

| Nhóm tiêu chí | Câu hỏi | Bằng chứng |
|---|---|---|
| Detection quality | Precision/recall theo rule là bao nhiêu? | Corpus có nhãn, confusion matrix |
| Trace quality | Có source/sink, call chain, path conditions không? | Review mẫu trace |
| Reproducibility | Người khác chạy lại có cùng logical results không? | Manifest và repeated runs |
| Coverage | Module/rule bắt buộc có hoàn tất không? | Expected/analyzed inventory |
| Explainability | Message/rule documentation có đủ không? | Triage time và reviewer feedback |
| Integration | Có hoạt động trong IDE/build/CI không? | Pipeline thật, exit code, report |
| Performance | Wall time, peak memory, stability ra sao? | Benchmark trên runner thật |
| Maintenance | Rule/config có dễ nâng cấp và review không? | Versioning, custom rules, ownership |
| Security/privacy | Report có bảo vệ dữ liệu và quyền truy cập không? | Access policy, artifact retention |
| Cost | License, compute, triage và bảo trì tổng thể? | Chi phí vận hành thực tế |

### 15.1. Không gộp mọi tiêu chí vào một điểm duy nhất quá sớm

Có thể nhóm chấm điểm 1–5 cho từng tiêu chí để hỗ trợ thảo luận, nhưng phải giữ:

- Metric gốc và số lượng mẫu.
- Những rule quan trọng chưa được hỗ trợ.
- Tác động của false negative critical.
- Trạng thái incomplete/timeout.
- Chi phí cấu hình và bảo trì.

Một điểm tổng 4,2/5 có thể che việc tool không phân tích được một loại source-to-sink quan trọng. Nên đặt điều kiện bắt buộc trước khi xếp hạng các tiêu chí còn lại.

## 16. Quy trình benchmark công bằng giữa các công cụ

Một benchmark có thể tổ chức theo các bước:

1. Chốt mục tiêu: loại defect, rule family, module và quyết định sẽ được hỗ trợ.
2. Chốt corpus: positive/negative/unknown, đơn vị đánh giá và bằng chứng nhãn.
3. Chốt phạm vi: cùng commit/source/bytecode hoặc nêu rõ tool cần loại input khác nhau.
4. Cấu hình tương đương: rule/query/model tương ứng với thuộc tính đang đánh giá.
5. Ghi provenance: version, JDK, classpath, ruleset, command và environment.
6. Chạy từng tool: thu report gốc, lỗi, timeout, skipped units và resource metrics.
7. Chuẩn hóa kết quả: mapping rule/location/fingerprint nhưng giữ raw output.
8. Adjudicate: reviewer đánh giá finding và trace mà không bị thiên lệch bởi tên tool nếu có thể.
9. Tính metric: tổng thể và theo rule/impact/module.
10. Đánh giá tái hiện: rerun, tạo reproducer và kiểm tra path feasibility.
11. Đánh giá vận hành: triage effort, runtime, RAM, integration và maintenance.
12. Ra quyết định: ghi rõ phạm vi phù hợp, khoảng trống và điều kiện rollout.

### 16.1. So sánh công bằng không có nghĩa ép mọi tool dùng cùng rule

Một công cụ source AST và một công cụ bytecode có thể cần cấu hình khác nhau. Điều quan trọng là so cùng thuộc tính cần phát hiện và ghi rõ những khác biệt đầu vào/mô hình.

Nếu một tool không hỗ trợ rule family, ghi NOT_SUPPORTED hoặc OUT_OF_SCOPE thay vì tự tính mọi ca không được báo là false negative. Nếu tool có tuyên bố hỗ trợ nhưng task không chạy hoặc timeout, đó là INCOMPLETE, không phải NOT_SUPPORTED.

### 16.2. Giữ raw và normalized result

Nên lưu hai dạng:

- Raw report: output gốc của tool để kiểm tra và tái tạo.
- Normalized view: biểu diễn chung để dashboard, so sánh và thống kê.

Mapping có thể làm mất trace, severity hoặc rule identity. Không xóa raw report sau khi chuẩn hóa nếu cần kiểm toán hoặc điều tra finding gây tranh luận.

## 17. Tái hiện false positive có hệ thống

Khi nghi finding là false positive:

1. Đóng băng commit, tool version, ruleset và classpath.
2. Chạy lại analyzer để xác nhận finding còn tồn tại.
3. Mở primary location và toàn bộ trace liên quan.
4. Xác định chính xác mệnh đề mà rule đang khẳng định.
5. Kiểm tra CFG, guard, alias, call target, exception và contract.
6. Tạo một biến thể an toàn giữ nguyên điều kiện quan trọng.
7. Chạy lại tool và so sánh finding.
8. Ghi lý do kết luận cùng người review.
9. Chỉ suppress/baseline theo logical finding hẹp nếu vẫn cần.
10. Giữ test hoặc fixture để tránh regression của rule/config.

### 17.1. Ví dụ guard đúng nhưng tool vẫn báo

```java
static int safeLength(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

Nếu tool báo NPE ở dòng cuối, bằng chứng false positive có thể là:

- Guard kiểm tra đúng local value.
- Nhánh null kết thúc bằng return.
- Local không bị gán lại giữa guard và dereference.
- Không có alias mutation làm thay đổi local reference.
- Rule đang xét chính là nullable receiver ở lệnh đó.

Đây là một lập luận cụ thể hơn “test của tôi không fail”. Nếu cảnh báo nằm trên mutable field hoặc getter được gọi lại, lập luận phải thay đổi.

## 18. Tái hiện false negative và giới hạn phát hiện

False negative khó phát hiện vì tool không tạo finding để ta xem. Một quy trình đánh giá nên chủ động tìm:

- Bug đã được sửa trong lịch sử nhưng tool hiện tại không báo trên phiên bản lỗi.
- Seeded bug theo từng rule family.
- Source/sink path đi qua callback hoặc helper nhiều tầng.
- Nullness qua field, alias hoặc collection.
- Resource leak trên đường exception.
- Dynamic dispatch, reflection và generated code.
- File bị exclude hoặc task bị skip.
- Rule bị tắt hoặc model thiếu.

### 18.1. Phân biệt ba nguyên nhân bỏ sót

| Nguyên nhân | Ý nghĩa | Hành động |
|---|---|---|
| Detection limitation | Rule không nhận ra mẫu lỗi trong scope đã phân tích | Chọn rule/tool khác hoặc cải thiện model |
| Scope/configuration gap | File, module, entry point hoặc rule không được đưa vào | Sửa inventory/config/build |
| Execution incompleteness | Timeout, OOM, parser error hoặc cancellation | Đánh dấu incomplete và chạy lại |

Ba nguyên nhân có thể cùng tạo “không có finding”, nhưng giải pháp và cách tính metric khác nhau.

## 19. Kiểm tra độ tái hiện qua một manifest

Một manifest minh họa cho lần đánh giá:

```yaml
evaluationId: "java-static-analysis-2026-01"
repository: "example/shop"
commit: "0123456789abcdef"
java:
  vendor: "Example JDK distribution"
  version: "17"
  target: "17"
build:
  system: "Gradle"
  wrapperVersion: "recorded-project-version"
  dependencyLockHash: "sha256:example"
analyzer:
  name: "ExampleAnalyzer"
  version: "1.2.3"
  rulesetHash: "sha256:ruleset"
  customRuleRevision: "reviewed-revision"
scope:
  modules:
    - "gateway"
    - "billing"
  sourceSets:
    - "main"
  requiredRuleGroups:
    - "nullness"
    - "taint"
    - "resource"
execution:
  status: "COMPLETE"
  wallTimeSeconds: 740
  peakRssMiB: 4200
report:
  rawReportHash: "sha256:report"
  normalizedReportHash: "sha256:normalized"
```

Đây là mẫu metadata tự định nghĩa, không phải schema chuẩn của Gradle hay một analyzer. Không đưa secret, token hoặc dữ liệu khách hàng thật vào manifest.

### 19.1. Vì sao phải ghi scope?

Một report có 12 finding trên module gateway không thể được dùng làm bằng chứng rằng billing đã sạch nếu module đó chưa được quét. Manifest cần cho biết:

- Module/source set nào bắt buộc.
- Module/rule nào chạy thành công.
- File nào skipped hoặc không parse được.
- Rule nào timeout hoặc không được bật.
- Artifact nào được phân tích.
- Report thuộc commit nào.

### 19.2. Reproduction recipe

Một recipe tái chạy nên gồm lệnh, thư mục làm việc và điều kiện đầu vào. Ví dụ minh họa:

```bash
# Dự án phải có wrapper và cấu hình tương ứng.
./gradlew --no-daemon :gateway:compileJava
./gradlew --no-daemon :gateway:test
./gradlew --no-daemon :gateway:check
```

Các task trên chỉ là ví dụ. Chúng không tự chứng minh analyzer đã chạy nếu build chưa gắn plugin/task vào lifecycle. Recipe phải ghi lệnh analyzer thực tế, report path, expected scope và cách kiểm tra completion.

## 20. Chất lượng location và source mapping

Một finding đúng nhưng trỏ sai file/dòng làm tăng thời gian triage và có thể bị xem nhầm là false positive.

Với source analyzer, location thường dựa trên source range. Với bytecode analyzer, location có thể phụ thuộc debug line table và mapping ngược về source. Nếu class được compile không có line metadata hoặc source khác commit, vị trí hiển thị có thể lệch.

Kiểm tra:

- URI có resolve tới đúng repository file không?
- Dòng/cột có khớp đúng commit không?
- File được generated hay transformed không?
- Bytecode artifact có được build từ source tương ứng không?
- Source map/line table có sẵn không?
- IDE/PR consumer có hiển thị cùng vị trí với raw report không?

### 20.1. Đánh giá location bằng mẫu

Chọn một tập finding đã xác nhận và chấm:

- Exact: vị trí đúng biểu thức/lệnh gây vấn đề.
- Relevant: vị trí ở method hoặc statement liên quan, cần đọc thêm.
- Misleading: trỏ tới caller/callee hoặc dòng không giúp định vị.
- Unresolvable: path không mở được hoặc không thuộc commit.

Báo tỷ lệ từng nhóm cùng số mẫu. Đừng gộp location “đúng file nhưng sai dòng” với location chính xác.

## 21. Đánh giá khả năng giải thích của rule

Một rule tốt nên có:

- ID ổn định trong phạm vi version/tool.
- Mô tả điều kiện phát hiện.
- Ví dụ positive và negative.
- Giải thích mức ưu tiên hoặc severity.
- Các giới hạn đã biết.
- Tham số cấu hình và default.
- Thông tin về assumptions/model khi có.
- Cách xử lý false positive có kiểm soát.

Một message chỉ ghi “Bad practice” khó review hơn message chỉ rõ API, điều kiện và lý do. Nhưng không phải rule nào cũng có thể xuất path proof; cần đánh giá theo mục đích của rule.

### 21.1. Câu hỏi reviewer nên hỏi

1. Rule phát hiện cấu trúc cú pháp, API misuse, data-flow hay runtime-like property?
2. Điều kiện dương chính xác là gì?
3. Có trường hợp an toàn nào cùng hình thức không?
4. Có dạng code tương đương nào rule bỏ sót không?
5. Rule phụ thuộc classpath, annotations hoặc framework model nào?
6. Finding có thể tái hiện bằng test hoặc lập luận độc lập không?

## 22. Đo chi phí triage thay vì chỉ đếm warning

Một công cụ có thể có precision 90% nhưng mỗi finding cần 30 phút đọc trace. Một công cụ khác có precision 82% nhưng finding rõ ràng và dễ xử lý trong 3 phút.

Có thể đo:

- Thời gian từ lúc mở finding đến quyết định BUG/NOT_BUG/UNKNOWN.
- Thời gian từ finding đến bản sửa được review.
- Tỷ lệ finding được phân loại ngay lần đầu.
- Số lượt trao đổi giữa developer và security reviewer.
- Số finding trùng một logical defect.
- Tỷ lệ finding cần tạo reproducer.
- Số ngoại lệ/suppression mới phát sinh.
- Tỷ lệ reviewer đồng thuận về nhãn.

### 22.1. Ví dụ thời gian triage

| Chỉ số | Tool A | Tool B |
|---|---:|---:|
| Finding được review | 40 | 40 |
| Median triage time | 7 phút | 3 phút |
| UNKNOWN | 8 | 3 |
| Duplicate findings | 9 | 4 |
| Confirmed bugs | 24 | 25 |

Các số trên chỉ minh họa. Chúng cho thấy tool B có thể giúp nhóm quyết định nhanh hơn dù tổng số bug xác nhận tương đương. Cần kết hợp thời gian triage với precision/recall; nhanh vì không hiển thị finding không phải cải thiện.

## 23. Chuyển finding vào IDE, build và CI

Chất lượng phân tích không dừng ở thuật toán. Một finding tốt phải đến đúng người, đúng commit và đúng thời điểm.

| Nơi tích hợp | Mục tiêu | Bằng chứng cần kiểm tra |
|---|---|---|
| IDE | Phản hồi sớm tại vị trí code | Rule/profile đồng bộ, location chính xác |
| Local build | Developer tái chạy trên module | Task, report, command và classpath |
| Pull request | Review finding mới | Commit mapping, baseline và diff |
| CI full scan | Kiểm tra phạm vi bắt buộc | Manifest, completion, raw report |
| Release gate | Áp chính sách rủi ro | Severity mapping, exceptions, approvals |

Một IDE có thể chạy rule subset; CI có thể chạy thêm taint/interprocedural analysis. Hai nơi không nhất thiết cho cùng kết quả, nhưng khác biệt phải có chủ đích và được ghi lại.

### 23.1. Không đồng nhất exit code và kết quả phân tích

Một CLI có thể trả nonzero vì finding vượt gate; tool khác trả zero và chỉ ghi report. Khi tích hợp, phải tách:

- Process có chạy và kết thúc không?
- Analyzer có hoàn tất không?
- Có finding nào được phát hiện?
- Finding nào vi phạm policy?
- Report có hợp lệ và thuộc đúng commit không?

Một wrapper chỉ kiểm tra exit code có thể phân loại sai cả FAIL lẫn INCOMPLETE.

## 24. SARIF và chuẩn hóa kết quả

SARIF có thể giúp các tool trao đổi result, location, rule metadata, code flow và fingerprint theo một mô hình chung. Nhưng khi chuẩn hóa:

- Giữ tool identity và version.
- Giữ rule ID và metadata gốc.
- Không làm mất raw severity/priority.
- Không xóa code flow hoặc related locations nếu có.
- Không gộp hai logical issue chỉ vì cùng file/rule.
- Kiểm tra URI và source mapping.
- Gắn report với commit/build provenance.
- Tách finding đã suppression khỏi finding đã sửa.

SARIF hợp lệ không chứng minh analyzer đúng hay hoàn tất. Đây là định dạng báo cáo; chất lượng detection và trace vẫn phải đánh giá riêng.

## 25. Những sai lầm phổ biến khi chọn công cụ

1. Chọn tool có nhiều finding nhất rồi gọi là recall cao mà không có gold corpus.
2. Chọn tool có ít finding nhất vì dashboard sạch.
3. So precision trên các corpus có cách lấy mẫu khác nhau.
4. Gộp tất cả rule vào một F1, che mất nhóm security.
5. Coi trace dài là trace đúng.
6. Coi không tái hiện bằng test là false positive.
7. Coi output ổn định qua nhiều lần chạy là đúng.
8. Bỏ qua classpath, source set và bytecode version.
9. Không ghi timeout, skipped module hoặc rule disabled.
10. Dùng cùng một fingerprint cho nhiều logical issue.
11. Đếm duplicate finding thành nhiều bug.
12. Chọn tool theo demo nhỏ, không benchmark trên codebase thật.
13. Chỉ đo runtime, không đo RAM, triage effort và maintenance.
14. Tin report normalized mà không giữ raw output.
15. Để suppression rộng che finding mới rồi đánh giá precision giả tạo.

## 26. Ví dụ báo cáo đánh giá có thể kiểm toán

Một bản báo cáo ngắn có thể có cấu trúc:

```text
Evaluation: Java static analysis pilot
Repository/commit: shop / <commit-sha>
Scope: gateway/main + billing/main
JDK/compiler: recorded version
Analyzer: Tool A / exact version
Ruleset/config hash: recorded
Expected units: 2,400 (unit, rule)
Completed units: 2,400
Timed out/skipped/errors: 0 / 0 / 0

Labeled corpus:
  Confirmed bugs: 50
  Confirmed non-bugs: 100
  Undetermined: 7 (excluded from binary metrics)

Results:
  TP=42, FP=18, FN=8, TN=82
  Precision=70.0%
  Recall=84.0%
  F1=76.36%

Trace review:
  Exact/relevant/misleading/unresolvable: recorded counts
Reproducibility:
  Same logical results in repeated runs: yes
  Minimal reproducers: 12/15 sampled findings
Operational:
  Wall time, peak RSS, median triage: recorded

Limitations:
  Reflection-heavy plugin module not in corpus.
Decision:
  Suitable for advisory use in declared rule groups.
  Additional evidence required before critical security gate.
```

Đây là mẫu báo cáo minh họa, không phải kết quả đo của một sản phẩm thật. Nó tốt hơn câu “Tool A đạt 84%” vì có đơn vị, corpus, scope, metric, trace, reproducibility và giới hạn.

## 27. Quy trình chọn công cụ theo từng giai đoạn

### Giai đoạn A — Xác định yêu cầu

- Xác định defect/risk cần phát hiện.
- Xác định source hay bytecode, module và framework.
- Xác định mức trace cần có cho reviewer.
- Đặt điều kiện bắt buộc về coverage, thời gian, bộ nhớ và CI.

### Giai đoạn B — Chuẩn bị bằng chứng

- Tạo corpus có nhãn và rubric.
- Ghi commit, JDK, classpath, ruleset.
- Chuẩn bị positive, negative, hard cases và bug lịch sử.
- Tách UNDETERMINED; tránh leakage giữa development và holdout.

### Giai đoạn C — Benchmark

- Chạy tool trên cùng mục tiêu và phạm vi tương đương.
- Thu raw report, trace, errors, timeout và resource metrics.
- Chuẩn hóa result nhưng giữ provenance.
- Đo precision/recall theo rule, location quality và triage effort.
- Rerun để kiểm tra ổn định và khả năng tái hiện.

### Giai đoạn D — Pilot

- Chạy advisory/shadow trong IDE hoặc CI.
- Review các finding mới và các case bị bỏ sót.
- Đánh giá false positive/negative trên codebase thật.
- Kiểm tra source mapping, report upload và baseline.

### Giai đoạn E — Triển khai và theo dõi

- Chỉ gate những rule đã được thẩm định và có policy rõ.
- Lưu manifest, raw report và tool/ruleset version.
- Theo dõi drift khi nâng cấp tool, JDK, dependency hoặc framework.
- Rà soát định kỳ corpus và các finding bị suppress.
- Có rollback khi precision, recall, completion hoặc hiệu năng suy giảm.

## 28. Tình huống tổng hợp: chọn tool cho module gateway

Một module gateway Java có controller, service, callback và repository. Nhóm cần phát hiện NPE và SQL injection. Hai công cụ được thử trên cùng corpus có nhãn.

| Tiêu chí | Tool A | Tool B |
|---|---|---|
| Nullness TP/FP/FN | 18/7/2 | 16/3/4 |
| Taint TP/FP/FN | 9/5/3 | 6/2/6 |
| Trace | Có source và sink, ít path condition | Trace ngắn hơn nhưng message dễ đọc |
| Reproduction | 4/5 ca tái chạy ổn định | 5/5 ca ổn định |
| Scope | Gateway đầy đủ | Bỏ qua một source set test |
| Performance | 14 phút, 4.8 GiB | 8 phút, 3.1 GiB |

### 28.1. Diễn giải

- Tool A phát hiện nhiều positive hơn ở nullness và taint trong corpus này, nhưng có nhiều FP hơn.
- Tool B có precision tốt hơn theo số liệu ví dụ, nhưng recall thấp hơn, nhất là taint.
- Tool B chạy nhanh hơn, nhưng cần xác định source set bị bỏ qua có nằm trong policy hay không.
- Tool A có trace cần thêm path condition để reviewer xác minh một số warning.
- Cả hai có kết quả lặp lại ổn định, nhưng điều đó không tự chứng minh mọi finding là đúng.

### 28.2. Quyết định không nhất thiết chỉ chọn một tool

Một phương án có thể là:

- Dùng Tool B cho một nhóm rule advisory có precision cao.
- Dùng Tool A cho taint/nullness trọng yếu nếu trace và coverage được cải thiện.
- Bổ sung integration test và security review cho những đường Tool B bỏ sót.
- Không gate source set chưa được Tool B phân tích.
- Thực hiện pilot, đo triage và cập nhật corpus trước khi quyết định rộng.

Đây là quyết định dựa trên phạm vi năng lực và rủi ro, không phải một bảng xếp hạng tuyệt đối.

## 29. Bài tập tự kiểm tra

### Bài 1 — Ba chiều chất lượng

Một tool báo đúng rule và dòng code nhưng không có trace. Một tool khác có trace 12 bước nhưng chứa nhánh không khả thi. Hãy phân biệt chất lượng thông báo, trace và độ đúng của hai kết quả.

### Bài 2 — Tính metric

Corpus có 30 bug thật và 70 trường hợp không bug. Tool báo 24 bug thật và 14 trường hợp không bug. Tính TP, FP, FN, TN, precision, recall và F1.

### Bài 3 — Đếm finding và defect

Một lỗi gốc tạo ra 4 finding ở 4 call site. Nếu đánh giá khối lượng triage và số bug đã phát hiện, cần báo những con số nào?

### Bài 4 — Trace nullness

```java
if (input == null) return 0;
return input.length();
```

Giả sử input là local parameter không bị gán lại. Finding NPE ở dòng cuối có thể là false positive vì sao? Nêu điều kiện khiến kết luận này không còn áp dụng.

### Bài 5 — Field mutation

Một field được kiểm tra null, sau đó callback chạy, rồi field được dereference. Vì sao guard trước callback chưa đủ? Cần kiểm tra loại bằng chứng nào?

### Bài 6 — SQL taint

Một trace có source HTTP, hai helper method và SQL sink. Hãy nêu tối thiểu năm yếu tố cần xác minh để kết luận đường đi khả thi.

### Bài 7 — Resource ownership

Một factory trả InputStream cho caller. Tool báo resource leak tại return. Cần xác minh hợp đồng nào trước khi gắn nhãn false positive?

### Bài 8 — Tái hiện ổn định

Một finding xuất hiện giống hệt trong 10 lần chạy cùng cấu hình. Có thể kết luận đó là bug thật không? Vì sao?

### Bài 9 — Environment reproducibility

Một reviewer khác chạy lại không thấy finding. Liệt kê ít nhất sáu thông tin cần so sánh trước khi kết luận tool không ổn định.

### Bài 10 — Benchmark công bằng

Tool A phân tích source, Tool B phân tích bytecode. Làm sao thiết kế phép so sánh để không kết luận sai do khác đầu vào?

### Bài 11 — Scope và false negative

Một module không được quét do task bị skip, report có 0 finding. Phân loại đây là detection limitation, scope gap hay execution incompleteness? Vì sao?

### Bài 12 — Trace quality

Một trace dài 30 bước nhưng không giải thích guard và alias. Một trace 8 bước chỉ rõ source, path condition và sink. Trace nào hữu ích hơn? Cần cân nhắc gì?

### Bài 13 — Corpus có nhãn

Vì sao cần nhãn UNDETERMINED? Điều gì xảy ra nếu ép mọi trường hợp chưa rõ thành CONFIRMED_NOT_BUG?

### Bài 14 — Chọn theo F1

Tool A có F1 cao hơn nhưng bỏ sót một SQL injection critical đã xác nhận; Tool B có F1 thấp hơn nhưng phát hiện case đó. Nếu policy không cho mất critical TP, nên quyết định thế nào?

### Bài 15 — Fingerprint

Hai finding cùng rule và file nhưng nằm ở hai method, có source/sink trace khác nhau. Vì sao fingerprint chỉ dùng (ruleId, filePath) không đủ?

### Gợi ý đáp án

- **Bài 1:** Tool thứ nhất có location/message hữu ích nhưng trace hạn chế. Tool thứ hai có nhiều chi tiết nhưng path feasibility yếu. Không thể kết luận tool thứ hai đúng hơn chỉ vì trace dài.
- **Bài 2:** TP=24, FP=14, FN=6, TN=56. Precision = 24/38 ≈ 63.16%; recall = 24/30 = 80%; F1 = 48/(48+14+6) ≈ 70.59%.
- **Bài 3:** Báo 4 finding để phản ánh khối lượng triage và 1 logical defect để phản ánh bug gốc; giải thích cách ghép.
- **Bài 4:** Nhánh tới dereference chỉ xảy ra khi input khác null; local không đổi. Nếu input là mutable field, có callback hoặc mutation giữa check và use, cần phân tích lại.
- **Bài 5:** Callback có thể sửa field qua alias hoặc thread khác. Cần xem call graph, side effects, alias, synchronization và lần đọc field sau callback.
- **Bài 6:** Source thật, propagation qua helper, call targets, path conditions, sanitizer đúng context, sink semantics, classpath và khả năng thực thi.
- **Bài 7:** Ai sở hữu stream sau return, caller có nghĩa vụ đóng không, các caller có thực hiện close trên normal/exception path không, contract/annotation có rõ không.
- **Bài 8:** Không. Kết quả ổn định có thể là false positive ổn định. Cần xác minh ngữ nghĩa rule và path.
- **Bài 9:** Commit, JDK/compiler, dependency/classpath, tool/plugin version, ruleset/hash, source set/module, command, cache, generated source, environment và suppression.
- **Bài 10:** Cùng commit và hành vi mục tiêu; build bytecode đúng từ source; ghi rõ input/model khác nhau; dùng corpus có nhãn và đánh giá theo rule family, không coi khác biệt representation là cùng một phép chạy.
- **Bài 11:** Scope/configuration gap và execution incompleteness; chưa có bằng chứng detector đã xử lý module đó.
- **Bài 12:** Trace 8 bước có thể hữu ích hơn vì liên quan và kiểm chứng được. Cần xem nó có đủ bước quan trọng và có bỏ mất context không.
- **Bài 13:** Unknown giữ trung thực về thiếu bằng chứng. Ép thành negative làm precision/recall sai lệch và che rủi ro.
- **Bài 14:** Theo policy, Tool A không đạt điều kiện bắt buộc. Có thể dùng Tool B cho rule critical hoặc kết hợp công cụ, nhưng cần xử lý coverage/false positive và kiểm tra bổ sung.
- **Bài 15:** Có thể ghép nhầm finding mới thành finding cũ; cần logical location, method, trace/fingerprint và kiểm tra ambiguity.

## 30. Checklist đánh giá chất lượng thông báo, trace và tái hiện

- [ ] Đơn vị đánh giá được định nghĩa: finding, logical defect hay (target, rule).
- [ ] Corpus có positive, negative, hard cases và nguồn mẫu không phụ thuộc hoàn toàn vào tool đang đánh giá.
- [ ] Nhãn CONFIRMED_BUG, CONFIRMED_NOT_BUG, UNDETERMINED có rubric và evidence.
- [ ] Precision/recall được tính theo rule family và báo cả số đếm.
- [ ] Không dùng F1 trung bình để che FN của security-critical rules.
- [ ] Message nêu rule ID, điều kiện và location đủ chính xác.
- [ ] Trace có source/sink, propagation, path condition hoặc ownership phù hợp với rule.
- [ ] Đã kiểm tra CFG, alias, mutation, exception và dynamic dispatch khi liên quan.
- [ ] Trace không bị đánh giá chỉ bằng số bước hoặc độ dài.
- [ ] Finding được phân biệt với logical defect; duplicate được ghi nhận.
- [ ] Run reproducibility được thử trên cùng commit/config nhiều lần.
- [ ] Environment reproducibility có manifest về JDK, classpath, tool, ruleset và build.
- [ ] Defect reproducibility có test/witness hoặc lập luận độc lập khi có thể.
- [ ] Reproducer tối thiểu vẫn giữ điều kiện gây lỗi và dependency quan trọng.
- [ ] Source/bytecode artifact và source mapping thuộc đúng commit.
- [ ] Scope, skipped units, timeout, parser errors và rule enablement được kiểm tra.
- [ ] Raw report được giữ cùng normalized output và provenance.
- [ ] Benchmark so sánh cùng thuộc tính cần phát hiện, không ép mọi tool dùng cùng loại input.
- [ ] Chi phí triage, runtime, peak memory và maintenance được đo.
- [ ] Có điều kiện bắt buộc và giới hạn rõ trước khi rollout vào IDE/build/CI.

## 31. Tổng kết

**Chất lượng của một công cụ phân tích tĩnh không thể được mô tả bằng một con số cảnh báo hoặc một lần chạy thành công.** Cần biết thông báo có đúng và hữu ích không, đường đi có giải thích được và khả thi theo ngữ nghĩa Java không, và người khác có thể tái dựng kết quả trên đúng commit, toolchain, classpath và ruleset không.

Bộ mẫu có nhãn giúp đo precision/recall; review trace giúp đánh giá source, propagation, sink, guard, alias và exceptional path; manifest cùng reproducer giúp tái hiện kết quả. Các phép đo cần được phân tầng theo rule và rủi ro, đồng thời giữ UNDETERMINED, timeout và thiếu scope như những trạng thái riêng.

Khi chọn công cụ, hãy ưu tiên **phù hợp với thuộc tính cần kiểm tra, bằng chứng có thể review, khả năng tái hiện và phạm vi thực thi đầy đủ**. Một tool nhanh hoặc ít cảnh báo chưa chắc tốt hơn; một tool có trace dài chưa chắc chính xác hơn. Quyết định vững chắc là quyết định dựa trên corpus, provenance, review độc lập và kết quả vận hành thực tế trong IDE, build và CI.
