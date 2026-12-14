# Nguyên nhân bỏ sót từ phạm vi, giới hạn độ sâu và luật không được bật

Trong phân tích tĩnh Java, một báo cáo không có cảnh báo **không đồng nghĩa** chương trình không có lỗi. Công cụ chỉ có thể phát hiện những vấn đề nằm trong **phạm vi nó thực sự phân tích**, thuộc **loại luật đã kích hoạt**, và có **đường suy luận đủ thông tin để theo dõi**. Một lỗi thật có thể bị bỏ sót vì phương thức chưa được quét, đường gọi quá sâu so với ngân sách, hoặc luật cần thiết chưa được bật.

Đó là các nguồn quan trọng của **false negative** (*âm tính giả*): có vấn đề thật thuộc mục tiêu cần phát hiện nhưng kết quả phân tích không báo nó. Bài học này thuộc chương **Cảnh báo sai và bỏ sót**, mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mục tiêu là hiểu cơ chế bỏ sót khi phân tích mã nguồn và bytecode Java, biết kiểm tra phạm vi quét, giới hạn call graph/path/heap và cấu hình rules; sau đó dùng kết quả để đánh giá độ tin cậy của cảnh báo trong IDE, build và CI.

Để đọc đúng kết quả, cần giữ một câu hỏi nhất quán: **“Lỗi này có thuộc bài toán mà lần chạy hiện tại được thiết kế và thực sự có khả năng kiểm tra hay không?”**

## 1. False negative là gì?

Giả sử trong một ứng dụng có đường truyền dữ liệu HTTP chưa tin cậy vào chuỗi SQL được ghép trực tiếp. Nếu mục tiêu của bộ quét là phát hiện SQL injection nhưng nó không đưa ra finding cho đường ấy, đó là **một trường hợp bỏ sót cần điều tra**.

Tuy nhiên, cách gọi *false negative* phải có **phạm vi đánh giá** rõ:

- Nếu luật SQL injection được hứa hẹn trong phạm vi một module nhưng không chạy, kết quả không cảnh báo không phải bằng chứng module an toàn.
- Nếu công cụ chỉ được cấu hình kiểm tra style, việc nó không báo SQL injection là **ngoài phạm vi chức năng đã chọn**, không nhất thiết chứng minh thuật toán taint bị lỗi.
- Nếu lỗi được phát hiện nội bộ nhưng bị lọc khỏi giao diện, đây là **bỏ sót ở tầng hiển thị/quy trình**, cần phân biệt với bộ phân tích không tìm thấy lỗi.
- Nếu finding được phát ra nhưng người dùng không xử lý, đó là vấn đề triage, không phải false negative của lần chạy.

### Ma trận kết quả

| Thực tế với thuộc tính cần kiểm tra | Công cụ báo vấn đề | Công cụ không báo |
| --- | --- | --- |
| **Có lỗi thật** | True positive (TP) | **False negative (FN)** |
| **Không có lỗi thuộc loại đó** | False positive (FP) | True negative (TN) |

Bảng này chỉ có ý nghĩa khi xác định **đơn vị đánh giá** (một điểm lỗi, một đường thực thi, một file, một module…) và **thuộc tính lỗi**. Trong dự án thực tế không thể mặc nhiên đếm mọi đoạn mã “không có cảnh báo” thành TN vì thường chưa biết tổng số trường hợp âm tính.

**Precision** và **recall** là hai khái niệm khác nhau:

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
~~~

Precision trả lời “Trong những finding đã báo, bao nhiêu là đúng?”, còn recall trả lời “Trong những lỗi thật thuộc tập đánh giá, bao nhiêu được tìm ra?”. Không thể tính recall toàn dự án chỉ từ số findings vì chưa biết có bao nhiêu lỗi thật bị bỏ sót.

## 2. Ba nguồn bỏ sót trọng tâm

Bài này tập trung vào ba nhóm nguyên nhân:

| Nhóm | Câu hỏi then chốt | Triệu chứng |
| --- | --- | --- |
| **Phạm vi phân tích (scope/coverage)** | Mã, dependency, phương thức hoặc entry point có được đưa vào phân tích không? | File có lỗi không xuất hiện trong artifact/kết quả quét. |
| **Giới hạn độ sâu và ngân sách (depth/budget)** | Công cụ đã đi đủ xa qua lời gọi, nhánh, callback, heap và vòng lặp chưa? | Bắt lỗi trong method đơn nhưng không bắt cùng lỗi qua nhiều lớp helper. |
| **Luật chưa bật hoặc bị lọc (rule enablement/reporting)** | Luật phù hợp có chạy và finding có được xuất không? | Một loại lỗi luôn vắng mặt dù những luật khác hoạt động. |

Ngoài ra còn có nguyên nhân **mô hình hóa chưa đúng**: thiếu thông tin về nullness, reflection, framework, đa hình, sanitization, ownership, concurrency hoặc ngữ nghĩa Java. Chúng có thể tương tác với cả ba nhóm trên, nhưng không nên gộp tất cả thành lời giải thích mơ hồ “tool không đủ mạnh”.

~~~mermaid
flowchart TD
    A["Có lỗi thật trong chương trình"] --> S{"Mã/đường lỗi nằm trong scope?"}
    S -->|Không| N1["Bỏ sót do phạm vi"]
    S -->|Có| R{"Rule cần thiết có chạy?"}
    R -->|Không| N2["Bỏ sót do rule/cấu hình"]
    R -->|Có| D{"Đủ sâu, đủ ngân sách, đủ model?"}
    D -->|Không| N3["Bỏ sót do giới hạn phân tích"]
    D -->|Có| E{"Finding được phát và hiển thị?"}
    E -->|Không| N4["Bỏ sót ở báo cáo/bộ lọc"]
    E -->|Có| F["Có bằng chứng để triage"]
~~~

Sơ đồ là **khung chẩn đoán**, không phải đảm bảo một analyzer đủ scope và đủ depth sẽ tìm mọi lỗi. Thuật toán, miền trừu tượng và các giả định soundness cũng có thể tạo false negative.

## 3. Phạm vi phân tích: “đã chạy tool” chưa nói được đã quét gì

Phạm vi phân tích (*analysis scope*) là tập mã và ngữ cảnh công cụ được phép hoặc có khả năng xem. Trong Java có nhiều tầng:

- **Tệp nguồn**: những thư mục `src/main/java`, `src/test/java`, generated sources hoặc thư mục tùy chỉnh nào được đưa vào.
- **Module**: ứng dụng có nhiều Gradle/Maven modules; lệnh chạy ở root hoặc một submodule có khác nhau không?
- **Artifact**: bytecode `.class`, JAR, thư viện phụ thuộc hoặc mã được sinh có thực sự hiện diện không?
- **Class/method**: từ những class được thấy, phương thức nào được xem là có thể đến được?
- **Entry points**: từ những điểm vào nào công cụ xây call graph?
- **Environment**: JDK, classpath, profile build, feature flags và mô hình thư viện nào được chọn?
- **Incremental scope**: IDE hoặc CI có thể chỉ kiểm tra tệp đã thay đổi thay vì toàn bộ chương trình.

### Ví dụ: một module không được quét

Giả sử dự án có cấu trúc:

~~~text
platform/
  api/
    src/main/java/...
  core/
    src/main/java/...
  legacy-import/
    src/main/java/...
~~~

Một tác vụ analyzer được cấu hình chạy **chỉ cho `api` và `core`**. Nếu `legacy-import` có SQL injection nhưng không được đưa vào target analysis, lần chạy có thể không báo lỗi ấy **dù công cụ có rule SQL injection rất tốt**.

Tăng số lượt solver, path sensitivity hoặc độ sâu call graph **không khắc phục** việc toàn bộ module không tồn tại trong đầu vào.

### Đọc log quét theo bằng chứng

Khi kiểm tra một lần chạy, cần xác minh (nếu công cụ hỗ trợ):

| Thông tin | Vì sao cần |
| --- | --- |
| Số file/class/method được phân tích | Có bằng chứng scope thực tế hay chỉ biết tool chạy? |
| Roots hoặc paths được include | Module chứa lỗi đã nằm trong vùng quét chưa? |
| Exclude patterns | Có bỏ nhầm module, generated code hoặc phần source quan trọng không? |
| Classpath và dependency resolution | Analyzer có thấy đúng API/callee không? |
| Phạm vi source/bytecode | Mã runtime và phiên bản build có khớp không? |
| Entry points hoặc reachable methods | Có đường hợp lệ từ điểm vào tới code cần kiểm tra không? |
| Warnings về missing classes | Có phần code thiếu khiến phân tích phải xấp xỉ hoặc dừng không? |

**Không tự đoán cú pháp cấu hình** từ ví dụ chung. Mỗi công cụ có cách khai báo include/exclude, ruleset và analysis scope riêng; phải đối chiếu tài liệu đúng phiên bản.

## 4. Phân tích source và bytecode có thể nhìn thấy những thứ khác nhau

Một analyzer đọc `.java` có thể truy cập AST, annotation trong source và cấu trúc cú pháp. Analyzer đọc `.class` có thể phân tích lệnh JVM, thông tin constant pool và annotation được giữ lại ở mức bytecode.

Nhưng phạm vi hai đầu vào có thể lệch nhau:

~~~text
Source hiện tại:  Feature.java (đã sửa, chưa build)
Bytecode được quét: build/classes/.../Feature.class (build cũ)
~~~

Nếu bytecode chưa được cập nhật, công cụ có thể **không kiểm tra phiên bản mã vừa sửa**. Ở chiều ngược lại, một công cụ chỉ đọc source hiện tại có thể không thấy một lớp được sinh khi build hoặc một implementation chỉ tồn tại trong dependency JAR.

Một số trường hợp thường gặp:

- `.class` thiếu metadata dòng nguồn, làm khó định vị issue nhưng không nhất thiết ngăn phân tích hành vi.
- Thư viện đã biên dịch có annotation với retention thích hợp; source analyzer và bytecode analyzer có thể đọc khác nhau.
- Build profile thay đổi tập generated classes.
- Dependency bị thay phiên bản; call graph hoặc contract của thư viện có thể khác.
- Code được nạp động hoặc sinh ở runtime nằm ngoài artifact hiện có.

Khi triage một lỗ hổng bị bỏ sót, hãy xác minh **artifact được quét chính là artifact tương ứng với mã sẽ triển khai** trong phạm vi cần bảo đảm.

## 5. Entry point: mã có tồn tại nhưng không được coi là reachable

Phân tích call graph thường phải quyết định **bắt đầu từ đâu**. Một ứng dụng console có `main` rõ ràng, nhưng server Java có thể nhận request qua controller, servlet, event listener, scheduler, dependency injection hoặc framework callback.

Ví dụ:

~~~java
interface Handler {
    void onEvent(String input);
}

final class UserEventHandler implements Handler {
    @Override
    public void onEvent(String input) {
        // Có thể được gọi bởi framework khi nhận sự kiện.
        process(input);
    }

    private void process(String input) {
        System.out.println(input.length());
    }
}
~~~

Nếu `UserEventHandler.onEvent` được một framework đăng ký và gọi bằng `null`, `process` có đường NPE. Nhưng nếu analyzer chỉ xây graph từ `main` của một chương trình không gọi `onEvent` trực tiếp, nó có thể xem handler là **không reachable**.

Điều cần kiểm tra không chỉ là `UserEventHandler.class` có trên classpath; quan trọng là **entry point và cạnh callback** được mô hình hóa.

~~~mermaid
flowchart LR
    E["Framework event"] --> H["UserEventHandler.onEvent"]
    H --> P["process(input)"]
    P --> N["input.length()"]
    M["Chỉ xem main"] -.-> X["Có thể thiếu cạnh vào handler"]
~~~

Nếu lỗi ở method không reachable trong mô hình nhưng runtime thực sự kích hoạt nó, đây là một cơ chế bỏ sót do **giới hạn entry-point/call-graph scope**.

## 6. Không có mã thư viện không đồng nghĩa không có tác dụng phụ

Phân tích liên phương thức cần hiểu các API ngoài source hiện tại:

~~~java
static void update(Config config, ExternalLibrary library) {
    config.value = "ready";
    library.mutate(config);
    System.out.println(config.value.length());
}
~~~

`Config` và `ExternalLibrary` là các kiểu minh họa. Nếu `library.mutate` có thể đặt `config.value = null` nhưng analyzer không có thân hàm hoặc summary phù hợp, nó có thể **bỏ sót NPE sau lời gọi** khi giả định thư viện không sửa field.

Một mô hình bảo thủ hơn có thể coi `config.value` là `MAYBE_NULL` sau lời gọi và phát cảnh báo; nhưng nếu xấp xỉ quá rộng cũng tăng false positive. Do vậy đây là **đánh đổi soundness/precision**, không thể sửa chỉ bằng cách tăng giới hạn độ sâu nếu thân/mô hình của callee không có.

Những vùng cần xem xét:

- Phương thức native.
- Dynamic proxy.
- Reflection như `Method.invoke`.
- Dependency injection và factory tạo implementation runtime.
- Callback được thư viện giữ rồi gọi.
- ServiceLoader và plugin runtime.
- External API không có contract về nullness, taint hoặc ownership.

**Giải pháp có mục tiêu:** bổ sung dependency/model đúng, khai báo entry points hoặc contract cho API, rồi kiểm tra lại đường lỗi. Không nên hứa rằng mọi framework có thể được mô hình hóa hoàn chỉnh bằng một cấu hình duy nhất.

## 7. Exclusion và phạm vi incremental thường bị bỏ qua khi đọc kết quả

Hai kiểu giới hạn scope rất dễ bị nhầm:

### Exclusion tĩnh

Một file hoặc thư mục bị loại khỏi phân tích vì pattern hoặc chính sách dự án. Ví dụ, giả sử cấu hình đã loại `**/generated/**`; nếu một đoạn mã do framework sinh chứa thao tác nhạy cảm, rule sẽ không kiểm tra đoạn đó trong lần quét.

Việc loại generated code có thể hợp lý để giảm nhiễu, nhưng **phải ghi rõ ranh giới**: kết quả chỉ đại diện cho những tệp được include.

### Phân tích tăng dần

IDE có thể chỉ quét method/file đang chỉnh sửa. CI pull request có thể chỉ hiển thị **finding mới trên diff** hoặc chỉ chạy analysis trên phần mã bị thay đổi.

Điều này khác với **full scan**. Một vấn đề tồn tại từ trước có thể không hiện trong tab “new findings” mặc dù:

- Nó vẫn tồn tại trong toàn repo.
- Full scan từng phát hiện.
- Nền tảng đang chỉ hiển thị “new code”.
- Một baseline đang ẩn các issue cũ.

Không nên kết luận “không có lỗi trong repo” từ một giao diện chỉ nói “không có finding mới trong PR”.

## 8. Giới hạn độ sâu là gì?

Nhiều bộ phân tích phải đặt **ngân sách** để tránh duyệt vô hạn hoặc bùng nổ trạng thái. Một số giới hạn thường có:

| Giới hạn | Đo lường điều gì? | Hệ quả có thể có |
| --- | --- | --- |
| **Call depth** | Số tầng lời gọi được theo qua đường đi | Mất đường source → sink qua nhiều helper. |
| **Context depth** | Số điểm gọi/receiver được dùng để phân biệt ngữ cảnh | Trộn các caller, giảm độ chính xác; đôi khi mất đường khi có cắt bỏ. |
| **Path depth/steps** | Số bước hoặc độ dài trace được khám phá | Chưa tới sink nằm xa điểm đầu. |
| **Branch/path budget** | Số trạng thái/nhánh có thể giữ | Bỏ hoặc gộp đường khi quá nhiều nhánh. |
| **Loop/recursion bounds** | Số lượt mở rộng vòng lặp hoặc đệ quy cụ thể | Bỏ hành vi chỉ xuất hiện sau nhiều lượt, nếu không có summary/fixed point thích hợp. |
| **Heap/alias depth** | Mức truy cập qua các lớp field/object | Không thấy đường dữ liệu sâu qua heap. |
| **Timeout/memory budget** | Tổng tài nguyên dành cho phân tích | Kết thúc chưa hoàn thành hoặc trả UNKNOWN. |
| **Solver budget** | Số lượng/thời gian truy vấn SAT/SMT | Không chứng minh được tính khả thi của một đường. |

Các tên này **không phải bộ option chuẩn của Java hoặc mọi analyzer**. Một công cụ có thể dùng summary, điểm cố định và diễn giải trừu tượng nên không cần “mở 100 lượt vòng” để phát hiện một lỗi lặp; công cụ khác lại dùng exploration hữu hạn.

Quan trọng hơn giá trị con số là **ngữ nghĩa khi chạm giới hạn**:

- Công cụ gộp trạng thái bảo thủ?
- Nó ngừng một nhánh?
- Nó bỏ finding chưa được chứng minh?
- Nó báo `UNKNOWN`?
- Nó đánh dấu lần chạy **incomplete**?

Nếu không hiểu hành vi khi hết ngân sách, không thể diễn giải đúng “0 findings”.

## 9. Ví dụ Java: đường dữ liệu qua nhiều tầng gọi

Xét một đường SQL injection minh họa, với giả định `fromRequest` thực sự đến từ HTTP request chưa tin cậy:

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class SearchFlow {
    static void entry(Statement statement, String fromRequest)
            throws SQLException {
        validateAndForward(statement, fromRequest);
    }

    private static void validateAndForward(Statement statement, String name)
            throws SQLException {
        // Đây không phải kiểm tra bảo vệ SQL.
        String trimmed = name.trim();
        route(statement, trimmed);
    }

    private static void route(Statement statement, String value)
            throws SQLException {
        execute(statement, value);
    }

    private static void execute(Statement statement, String value)
            throws SQLException {
        String sql = "SELECT id FROM users WHERE name = '" + value + "'";
        statement.executeQuery(sql);
    }
}
~~~

Đường đi:

~~~text
entry(fromRequest)
    -> validateAndForward(name)
        -> route(value)
            -> execute(value)
                -> Statement.executeQuery(sql)
~~~

Từ `entry` đến `execute` có **ba cạnh gọi giữa các helper**. Nếu một taint analyzer chỉ mở rộng tối đa hai cạnh từ entry và không có summary tương đương, nó có thể không thấy `executeQuery` và **bỏ sót đường source → sink**.

Nhưng không được khẳng định rằng mọi analyzer đặt call depth bằng hai đều bỏ sót: nó có thể dùng summary ngược, toàn đồ thị, hoặc phân tích sink-to-source để khám phá cùng đường.

### Cách khôi phục bằng chứng

1. Xác nhận `entry` nằm trong phạm vi quét.
2. Xác nhận `fromRequest` được đánh dấu source chưa tin cậy trong model.
3. Kiểm tra call graph có các cạnh `entry → validateAndForward → route → execute`.
4. Kiểm tra trace đi tới `Statement.executeQuery`.
5. Nếu bị dừng tại một helper, xem chính sách về depth/summary/timeout.
6. Điều chỉnh có mục tiêu và chạy lại mẫu lỗi để biết liệu finding xuất hiện.

`trim()` chỉ loại khoảng trắng ở hai đầu, **không phải sanitizer chống SQL injection**. Cách xử lý an toàn hơn là `PreparedStatement` và bind parameter.

## 10. Tăng call depth chưa đủ khi thiếu source model

Cùng đoạn `SearchFlow` có thể **không phát cảnh báo** dù công cụ đã theo đủ bốn phương thức nếu:

- `fromRequest` bị coi là dữ liệu đáng tin theo cấu hình.
- Analyzer chỉ đánh dấu source từ API như `request.getParameter` nhưng không có lời gọi API ấy trong phạm vi quét.
- Công cụ thiếu sink model cho cách gọi `Statement.executeQuery(String)`.
- Luật taint/SQL injection bị tắt.
- Finding được phát ra nhưng bị suppression hoặc bộ lọc UI ẩn.

Vì vậy, khi thay đổi depth, phải giữ những điều kiện còn lại cố định để biết **nguyên nhân thật sự**.

Một thử nghiệm đơn giản là tạo mẫu source và sink trong **cùng phương thức** (trong nhánh/đường kiểm soát), xác nhận rule được bật và báo được trường hợp cơ bản, rồi thêm từng tầng helper để quan sát điểm bắt đầu mất kết quả.

## 11. Path explosion: nhiều nhánh không phải lúc nào cũng cùng một đường

Giả sử có nhiều điều kiện độc lập:

~~~java
static int transform(int x, boolean a, boolean b, boolean c) {
    if (a) x += 1;
    if (b) x *= 2;
    if (c) x -= 3;
    return x;
}
~~~

Ba điều kiện nhị phân có thể tạo tối đa `2` lũy thừa `3` tổ hợp nhánh, tức tám đường trong mô hình tách từng nhánh. Với `n` điều kiện độc lập, số tổ hợp có thể tăng theo `2` lũy thừa `n`.

Một analyzer **path-sensitive** có thể gặp bùng nổ khi theo nhiều đường riêng biệt. Để kiểm soát, nó có thể:

- Gộp trạng thái tại điểm nhập nhánh.
- Dùng miền trừu tượng thay cho từng giá trị cụ thể.
- Chỉ khám phá đường dẫn tới sink được quan tâm.
- Cắt bớt đường theo heuristic hoặc ngân sách.
- Giới hạn solver time, depth hoặc số states.

**Không phải mọi cách gộp đều gây false negative.** Gộp bảo thủ có thể giữ thêm khả năng lỗi và gây false positive. False negative xuất hiện khi **đường lỗi bị loại, tóm tắt quá lạc quan, model thiếu hoặc chính sách báo cáo bỏ trường hợp UNKNOWN**, tùy thuật toán.

### Điều kiện đường đi có thể không khả thi

~~~java
static void impossible(int x) {
    if (x > 10) {
        if (x < 5) {
            dangerous();
        }
    }
}
~~~

Đường đến `dangerous()` đòi hỏi `x > 10 ∧ x < 5`, không thể xảy ra. Một công cụ báo theo CFG mà không xét ràng buộc có thể tạo **false positive**.

Đây là ví dụ đối lập: **thêm suy luận đường đi** có thể giúp loại cảnh báo sai, nhưng nếu ngân sách quá thấp làm công cụ bỏ qua đường lỗi thật, nó lại có nguy cơ bỏ sót. Cần biết công cụ xử lý giới hạn như thế nào.

## 12. Vòng lặp và đệ quy: lỗi có thể nằm ở lượt sau

Ví dụ sử dụng stream sai trạng thái:

~~~java
import java.io.IOException;
import java.io.InputStream;

static void readTwice(InputStream input) throws IOException {
    for (int i = 0; i < 2; i++) {
        input.read();
        if (i == 0) {
            input.close();
        }
    }
}
~~~

Nếu `input` là một stream đang mở và không cho phép đọc sau khi đóng, lượt đầu `read()` rồi `close()`. Lượt thứ hai cố đọc ở trạng thái `CLOSED`.

Một bộ phân tích chỉ **mở thân vòng một lần** và không truyền trạng thái qua back edge có thể bỏ sót use-after-close. Nhưng nhiều bộ phân tích dữ liệu tĩnh dùng **fixed-point/worklist** có khả năng suy ra trạng thái `CLOSED` ở đầu vòng sau mà không cần mô phỏng mọi lượt chạy Java.

Tương tự với **đệ quy**, công cụ có thể dùng summary hoặc điểm cố định thay cho việc mở liên tục một chuỗi gọi. Vì vậy, khi thấy cấu hình “recursion depth”, phải tìm hiểu nó tác động tới thuật toán nào: chỉ độ dài trace? số context? hay số lần mở callee thật sự?

Không nên đặt “độ sâu quá nhỏ” là nguyên nhân nếu công cụ đã có một summary sound bao phủ trường hợp đó.

## 13. Heap và alias: một đường dài không chỉ có nhiều lời gọi

Xét object graph:

~~~java
final class Node {
    Node next;
    String value;
}

static String findValue(Node head) {
    return head.next.next.value;
}
~~~

Nếu `head.next.next.value` có thể là `null`, một đoạn code gọi `findValue(head).length()` có nguy cơ NPE ở caller sau khi `findValue` trả `null`. Ngoài ra, ngay trong `findValue`, `head` hoặc một `next` có thể null và gây NPE sớm hơn.

Một analyzer có thể theo dõi đường qua nhiều field bằng **heap/points-to analysis**. Nếu nó giới hạn **access-path depth** và cắt sau `head.next`, nó có thể không ghi lại được quan hệ của `head.next.next.value`.

Tuy nhiên, cắt đường access path có thể khiến công cụ:

- Gộp trạng thái thành `UNKNOWN` rồi cảnh báo bảo thủ.
- Không báo nếu chỉ chấp nhận đường đã chứng minh.
- Dùng summary thay thế.
- Phân tích lại bằng chiến lược khác.

Không thể kết luận một giới hạn heap depth luôn tạo false negative; phải xem **chính sách xử lý thông tin bị mất**.

### May-alias và must-alias

~~~java
Node a = new Node();
Node b = a;
b.value = null;
String text = a.value;
~~~

`a` và `b` must-alias trong ví dụ, nên `text == null`. Nếu alias analysis bỏ quan hệ này, một checker có thể không nối phép ghi `b.value` với lần đọc `a.value`.

Đây là **bỏ sót do model/heap resolution**, không nhất thiết do số tầng call graph. Cần phân loại đúng nguyên nhân để sửa đúng chỗ.

## 14. Timeout, memory limit và trạng thái UNKNOWN

Một lần chạy phân tích có thể kết thúc theo các cách khác nhau:

| Trạng thái thực tế | Ý nghĩa | Có được xem “an toàn” không? |
| --- | --- | --- |
| Phân tích hoàn tất, không tìm finding trong scope/rules đã chạy | Không phát hiện trường hợp vi phạm theo model | Không chứng minh toàn bộ hệ thống an toàn. |
| Phân tích timeout ở một số method | Chưa khám phá hết phần được giao | **Không**. |
| Solver trả `UNKNOWN` | Không kết luận SAT/UNSAT trong giới hạn hiện tại | **Không**. |
| Phân tích thiếu dependency, method hoặc entry point | Một phần chương trình không được mô hình hóa đầy đủ | **Không**. |
| Rule bị tắt nên không chạy | Không có kiểm tra tương ứng | **Không**. |
| Finding được suppress/filtered | Có thể có kết quả nhưng không hiển thị | **Không**. |

Một số tool chỉ in warning ngắn trong log khi timeout hoặc bỏ qua class. Do đó, **exit code 0** hoặc **pipeline status success** không đủ để kết luận mọi rule chạy đầy đủ.

Quy trình đáng tin cậy cần giữ lại:

- Số file/class/method đã xử lý.
- Danh sách phần bị bỏ qua hoặc chưa phân tích.
- Timeout, memory failures, solver UNKNOWN nếu có.
- Version, cấu hình, rule set và classpath.
- Số finding trước và sau khi áp bộ lọc/suppression.

Những trường cụ thể phụ thuộc tool; nếu báo cáo không có, hãy ghi rõ **không có thông tin** thay vì tự điền bằng không.

## 15. Luật không được bật: một lỗi có thể hoàn toàn nằm ngoài bộ kiểm tra

Một dự án có thể bật các luật style, naming, complexity nhưng **không bật** bug pattern hoặc bảo mật.

Ví dụ:

~~~java
import java.sql.SQLException;
import java.sql.Statement;

static void runUnsafe(Statement statement, String input)
        throws SQLException {
    String sql = "SELECT id FROM account WHERE name = '" + input + "'";
    statement.executeQuery(sql);
}
~~~

Nếu chỉ chạy rule về tên class và dấu cách, analyzer không báo SQL injection là kết quả **phù hợp với rule set đã chọn**. Để kiểm tra SQL injection cần có **luật taint**, source/sink model và phạm vi đủ rộng, không chỉ dựa vào khả năng parse Java.

Các tình huống khiến rule không hoạt động:

1. Rule chưa được cài hoặc bundle không chứa rule đó.
2. Rule có nhưng **disabled** trong profile.
3. Rule chỉ chạy cho ngôn ngữ/phiên bản Java nhất định.
4. Rule yêu cầu chế độ phân tích sâu hoặc thư viện bổ sung chưa cấu hình.
5. Rule bị loại theo path, module, package hoặc annotation suppression.
6. Rule chạy nhưng kết quả bị lọc bởi mức severity hoặc trạng thái baseline.
7. Một cổng chất lượng chỉ hiển thị issue “new”, khiến các finding cũ không xuất hiện ở màn hình hiện tại.

**Disabled khác unsupported.** Một rule bị tắt có thể bật lên nếu môi trường hỗ trợ; một loại phân tích chưa được công cụ hỗ trợ cần giải pháp khác hoặc công cụ bổ sung.

## 16. Rule profile, severity filter và suppression là ba lớp riêng

Một báo cáo “không có security warning” có thể do ba nguyên nhân:

| Lớp | Điều đã xảy ra | Cách kiểm tra |
| --- | --- | --- |
| **Rule enablement** | Luật không chạy | Xem danh sách luật đã kích hoạt trong lần chạy. |
| **Detection/report generation** | Luật chạy nhưng không tạo finding | Xem scope, model, depth, logs. |
| **Presentation/filtering** | Finding được tạo nhưng bị ẩn | Xem raw report, suppression, baseline, UI filters. |

Ví dụ, một CI gate chỉ thất bại khi có lỗi `high` không có nghĩa mức `medium` không được phát hiện. Nó có thể được phát hiện nhưng không làm fail pipeline.

Ngược lại, một bộ lọc `show only high severity` có thể khiến người xem tưởng repo không có finding mức khác. Vậy phải phân biệt:

- **Số findings do analyzer tạo**.
- **Số findings còn lại sau suppression**.
- **Số findings hiển thị**.
- **Số findings vi phạm quality gate**.

Đây là bốn con số có thể khác nhau.

### Suppression cần được đối chiếu với luật và phạm vi

Các cơ chế suppression có thể xuất hiện qua `@SuppressWarnings`, file cấu hình, quy tắc đường dẫn hoặc trạng thái issue trên nền tảng. Mã suppression cụ thể và phạm vi hiệu lực khác nhau tùy analyzer.

~~~java
@SuppressWarnings("unchecked")
static <T> T castUnchecked(Object value) {
    return (T) value;
}
~~~

Ví dụ này dùng warning `unchecked` quen thuộc của Java; nó **không phải ví dụ suppress một SQL injection rule**, và không chứng minh `@SuppressWarnings` luôn được một tool bảo mật cụ thể hỗ trợ.

Nếu muốn kiểm tra một lỗ hổng bị ẩn, hãy xem **cơ chế suppression thật của công cụ đang dùng**, không tự đoán một chuỗi rule ID rồi gắn vào annotation.

## 17. Ví dụ cấu hình chỉ để minh họa tư duy

Một hồ sơ kiểm tra có thể được mô tả khái niệm:

~~~yaml
# PSEUDOCONFIG — không phải cú pháp của bất kỳ analyzer cụ thể nào
analysis:
  scope:
    includeModules: [api, core]
    excludePaths: [generated]
  entryPoints: [httpHandlers]
  budgets:
    callDepth: 3
    maxPathStates: 2000
  rules:
    nullDereference: enabled
    resourceLeak: enabled
    sqlInjection: disabled
  report:
    showSeverities: [high, medium]
~~~

Không được sao chép YAML này vào cấu hình thực và mong nó có tác dụng. Mục tiêu là **nhìn thấy từng quyết định có thể gây bỏ sót**:

- Nếu code ở module `legacy-import`, nó bị loại khỏi `includeModules`.
- Nếu đường SQL injection đi qua nhiều helper hơn độ sâu được mô hình mà không có summary, có thể bị cắt.
- Nếu `sqlInjection` tắt, không có kiểm tra tương ứng.
- Nếu finding ở mức khác với bộ lọc hiển thị, giao diện có thể không cho thấy nó.

**Thứ tự kiểm tra hợp lý:** xác minh rule được bật và mã nằm trong scope **trước khi** tăng ngân sách path/call depth. Nếu cả module bị exclude, không có lý do chạy solver sâu hơn.

## 18. Phân biệt loại bỏ finding với không khám phá đường lỗi

Khi một issue không hiển thị, cần hỏi **nó biến mất ở giai đoạn nào**.

~~~mermaid
flowchart TD
    A["Source/JAR đầu vào"] --> B{"Được include?"}
    B -->|Không| S["Không có code trong scope"]
    B -->|Có| C{"Rule được chạy?"}
    C -->|Không| R["Không có phân tích tương ứng"]
    C -->|Có| D["CFG, dataflow, solver, summaries"]
    D --> E{"Có finding nội bộ?"}
    E -->|Không| N["Có thể chưa tìm được lỗi"]
    E -->|Có| F{"Có bị suppress/filter?"}
    F -->|Có| H["Finding bị ẩn"]
    F -->|Không| V["Finding hiển thị trong báo cáo"]
~~~

Một **false negative của bộ phát hiện** và một **finding bị ẩn ở UI** dẫn tới cùng hiện tượng “người dùng không thấy cảnh báo”, nhưng cần giải pháp khác nhau:

- Bộ phát hiện chưa thấy lỗi: chỉnh scope, model, algorithm, depth hoặc dùng kiểm thử bổ trợ.
- Finding bị ẩn: chỉnh presentation, suppression, baseline hoặc quality gate.
- Rule không chạy: bật rule hoặc chọn checker hỗ trợ.

Không nên gọi chung mọi trường hợp là “AI hoặc tool đã bỏ qua lỗi” khi chưa định vị bước mất tín hiệu.

## 19. Điều tra có hệ thống khi nghi có false negative

Giả sử kiểm thử thủ công hoặc code review đã xác nhận lỗi, nhưng analyzer không báo. Một quy trình hữu ích:

### Bước 1: xác định lỗi thật và đường tái hiện

Ghi rõ thuộc tính vi phạm, input/cấu hình gây lỗi, class/method và những giả định về runtime. Ví dụ: một request string chứa ký tự đặc biệt được ghép thành SQL, hoặc `enabled == false` làm một reference giữ `null` rồi bị dereference.

### Bước 2: xác định công cụ được kỳ vọng kiểm tra lỗi nào

Tra rule ID hoặc bộ rule. Nếu không có rule tương ứng, không tiếp tục “debug depth” như thể công cụ đã chạy phép kiểm tra đó.

### Bước 3: chứng minh code nằm trong scope

Kiểm tra file/module, artifact đã build, include/exclude, test/generated source, entry points và danh sách method đã quét.

### Bước 4: theo trace ngược từ điểm lỗi

Lấy sink/dereference hoặc thao tác sai trạng thái làm điểm bắt đầu. Đi ngược qua caller, return, field/alias và điều kiện để xác định **đoạn liên kết nào đang thiếu** trong mô hình.

### Bước 5: xem giới hạn và kết quả chưa hoàn tất

Xem call/path/heap/recursion depth, timeout, status UNKNOWN, missing class và những phần bị skip. Phân biệt “bị cắt” với “được gộp bảo thủ”.

### Bước 6: kiểm tra tầng báo cáo

Xem raw output, suppression, baseline, severity filter, quality gate và UI selection. Có thể detector đã tìm thấy issue nhưng người dùng không nhìn thấy.

### Bước 7: thay một giả định mỗi lần

Bật rule riêng, mở module, thêm source model hoặc nâng depth **từng bước**. Không đổi mọi thứ cùng lúc vì sẽ khó biết thay đổi nào khôi phục được cảnh báo.

### Bước 8: lưu kết quả và giới hạn

Ghi căn nguyên đã xác định, cách tái hiện, bộ cấu hình trước/sau, finding xuất hiện hay chưa và phần còn chưa kiểm chứng.

## 20. Thí nghiệm tối thiểu để kiểm tra rule có thật sự hoạt động

Một cách hữu ích để tách vấn đề **rule**, **scope** và **depth** là dùng ba phiên bản của cùng một mẫu lỗi trong phạm vi thử nghiệm.

### Mẫu A — lỗi nội phương thức

~~~java
static int directNpe(boolean skip) {
    String value = skip ? null : "ready";
    return value.length();
}
~~~

Nếu rule null dereference có hoạt động và code nằm trong scope, đây là ví dụ đơn giản có đường phản ví dụ `skip == true`. Nhưng việc rule có báo hay không vẫn phụ thuộc semantics/cấu hình của analyzer.

### Mẫu B — lỗi qua helper

~~~java
static String maybeNull(boolean skip) {
    return skip ? null : "ready";
}

static int helperNpe(boolean skip) {
    return maybeNull(skip).length();
}
~~~

Nếu mẫu A có finding còn mẫu B không có, cần điều tra **interprocedural model, method summary, entry point và call depth** thay vì kết luận ngay công cụ thiếu mọi khả năng nullness.

### Mẫu C — lỗi qua callback

~~~java
interface Provider {
    String get();
}

static int callbackNpe(Provider provider) {
    return provider.get().length();
}
~~~

Khi một implementation của `Provider.get()` có thể trả `null`, việc phát hiện NPE cần thông tin về **target đa hình và contract**. Nếu analyzer không thấy implementation tại runtime, lỗi có thể bị bỏ sót dù method đang được quét.

**Không phải ba mẫu đều sẽ báo trên mọi công cụ**. Chúng là cách **phân loại giả thuyết**, không phải bài test tương thích chung được bảo đảm cho mọi analyzer.

## 21. Thí nghiệm xác định giới hạn độ sâu

Với mẫu taint `SearchFlow`, có thể chuẩn bị các phiên bản rút gọn:

| Phiên bản | Đường đi | Câu hỏi |
| --- | --- | --- |
| V0 | Source và sink trong cùng method | Rule và source/sink model có hoạt động không? |
| V1 | Source → helper → sink | Có phân tích qua một cạnh gọi không? |
| V2 | Source → helper1 → helper2 → sink | Có giới hạn độ sâu hoặc thiếu summary không? |
| V3 | Source → interface/callback → helper → sink | Call graph đa hình/callback có đầy đủ không? |

Chạy các phiên bản dưới **cùng JDK, classpath, rule profile và dữ liệu đầu vào**, chỉ thay cấu trúc đường gọi. Nếu finding biến mất ở V2, đó là **bằng chứng để điều tra depth/summary**, chưa phải chứng minh chắc chắn có một option `depth = 2` gây lỗi.

Nếu V0 đã không báo, trước hết phải kiểm tra source/sink model và rule enablement. Nếu V1 đã không báo dù V0 có, xem cấu hình phân tích liên phương thức. Nếu V3 mới mất, ưu tiên kiểm tra target resolution, callback model và khả năng nạp implementation động.

## 22. Đo recall trên tập lỗi có đáp án

Muốn biết một thay đổi cấu hình có giảm false negative hay không, có thể xây tập **mẫu kiểm thử đã biết kết quả**:

~~~text
Bộ mẫu có 12 trường hợp lỗi được xác nhận.
Analyzer phát hiện đúng 9 trường hợp.
Bỏ sót 3 trường hợp.

Recall trên tập mẫu = 9 / (9 + 3) = 75%.
~~~

**Con số 75% chỉ đúng cho tập mẫu đó**, không phải xác suất tool bắt lỗi trên mọi ứng dụng Java. Bộ mẫu cần đại diện những loại đường quan trọng: nội phương thức, qua nhiều helper, đa hình, callback, exception, heap alias và những trường hợp kiểm tra bảo mật.

Để tránh kết quả gây hiểu nhầm:

- Ghi rõ mỗi trường hợp lỗi đã được xác nhận bằng lý luận hoặc test nào.
- Giữ tập mẫu dương tính và âm tính để đo cả false positive.
- So sánh với cùng rule/profile và ngân sách thời gian.
- Ghi trường hợp timeout/UNKNOWN riêng, không tự coi là TN.
- Đánh giá **mức hữu ích của trace** chứ không chỉ sự có mặt của warning.
- Không đưa các lỗi ngoài nhiệm vụ của analyzer vào mẫu số khi tính recall **trong phạm vi đã cam kết**.

Đây là công việc đánh giá detector, không phải một phương pháp chứng minh toàn bộ dự án không có lỗi.

## 23. Khi nào nên tăng ngân sách, khi nào nên đổi chiến lược?

| Tình huống đã xác minh | Hướng xử lý có mục tiêu | Điều không nên làm |
| --- | --- | --- |
| Module/tệp không được include | Mở rộng scope hoặc điều chỉnh tác vụ quét | Tăng SMT timeout mà không thêm module |
| Entry point framework không có | Bổ sung entry point/callback model | Chỉ đổi severity |
| Lỗi qua helper bị cắt | Xem call depth, summary, context và budget | Tắt rule vì không có finding |
| Heap path bị cắt | Bổ sung points-to/field model phù hợp | Coi mọi object độc lập |
| Rule hoàn toàn disabled | Bật đúng rule hoặc dùng analyzer hỗ trợ | Chờ tăng call depth khắc phục |
| Rule chạy, finding bị suppress | Sửa suppression/filter nếu cần nhìn kết quả | Nhầm trạng thái hidden với không có lỗi |
| Solver trả UNKNOWN | Điều tra budget/model và dùng test bổ trợ | Ghi UNKNOWN thành an toàn |
| Reflection/plugin không mô hình hóa | Bổ sung model, cấu hình runtime, test tích hợp | Khẳng định closed-world khi runtime mở |
| Full scan chậm quá mức | Phân tầng quét nhanh ở PR và quét sâu định kỳ | Âm thầm bỏ coverage mà không ghi lại |

Một chiến lược thực tế thường kết hợp:

- Kiểm tra nhanh trên code thay đổi.
- Bộ rule quan trọng với scope có thể kiểm toán trong CI.
- Quét chuyên sâu hoặc định kỳ cho những đường dữ liệu có rủi ro.
- Test đơn vị/tích hợp và review ở các vùng framework, reflection hoặc concurrency.
- Ghi rõ những phần **ngoài phạm vi bảo đảm**.

## 24. Phân biệt thiếu phát hiện với thiếu hiển thị trong CI

Một hệ CI thường có nhiều tầng:

~~~text
Build artifact
  -> Analyzer core
  -> Raw report
  -> Suppression/baseline processing
  -> Dashboard / PR annotations
  -> Quality gate
~~~

Nếu dashboard không hiển thị issue:

1. Có `raw report` từ analyzer không?
2. Issue có nằm trong raw report không?
3. Nếu có, nó bị suppress, lọc theo severity, hoặc xem là issue cũ?
4. Nếu không, rule có enabled và code có được phân tích không?
5. Nếu có phân tích, có timeout/missing models/path budget không?

**Quality gate pass** chỉ nói kết quả thỏa **chính sách hiện tại**. Nó không chứng minh không có finding ở mức khác, không có lỗi bị suppress, hay mọi code đã được quét.

### Một bản ghi kỹ thuật hữu ích

~~~text
Analyzer: [name + version]
JDK/build profile: [...]
Modules and artifacts included: [...]
Excluded paths: [...]
Entry points/model packages: [...]
Enabled rule IDs/profiles: [...]
Depth/timeout limits: [...]
Files/classes/methods processed: [...]
Skipped/incomplete analysis: [...]
Raw findings: [...]
Suppressed/filtered findings: [...]
Visible findings: [...]
Gate outcome: [...]
~~~

Không cần công cụ nào cũng có sẵn tất cả trường. Nếu không lấy được một giá trị, hãy ghi **“not reported”**, không điền `0`.

## 25. Những nhầm lẫn thường gặp

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “Tool chạy thành công nghĩa là đã quét toàn repo.” | Cần xem scope thực tế, excludes và artifact được phân tích. |
| “Không có warning bảo mật tức là không có SQL injection.” | Có thể rule không bật, source/sink model thiếu hoặc đường bị cắt. |
| “Tăng depth luôn giảm false negative.” | Nếu thiếu code, rule, entry point hoặc model, tăng depth không giải quyết được. |
| “Giới hạn recursion thấp nghĩa là không bao giờ hiểu vòng lặp.” | Phân tích điểm cố định/summary có thể suy luận mà không mở mọi lượt. |
| “Dừng phân tích vì timeout nhưng exit code 0 nghĩa là an toàn.” | Kết quả incomplete không phải chứng minh thuộc tính. |
| “Không hiện issue trong PR tức là issue không còn trong project.” | Có thể do lọc new code, baseline hoặc suppression. |
| “Rule disabled và rule không hỗ trợ là như nhau.” | Disabled có thể bật nếu được hỗ trợ; unsupported cần giải pháp khác. |
| “Gộp đường luôn gây false negative.” | Gộp bảo thủ thường tăng false positive; bỏ đường hoặc model quá lạc quan mới có thể gây FN. |
| “Missing class luôn làm kết quả nguy hiểm bị báo.” | Tùy chính sách unknown-effect, có thể báo thừa hoặc bỏ sót. |
| “0 warning = recall 100%.” | Không có số lỗi thật, không thể tính recall từ report đơn lẻ. |
| “Severity filter thấp sẽ làm analyzer không chạy rule.” | Bộ lọc hiển thị và rule enablement là hai tầng khác nhau. |
| “Chỉ cần thêm @SuppressWarnings là lỗi được giải quyết.” | Suppression chỉ ẩn finding theo cơ chế hỗ trợ, không sửa hành vi. |

## 26. Bài tập tự kiểm tra kèm đáp án

### Bài 1. Module bị loại khỏi phân tích

CI quét `api` và `core` nhưng không quét `legacy-import`. Code SQL injection nằm ở `legacy-import`.

**Hỏi:** Nguyên nhân đầu tiên cần kiểm tra là gì?

**Đáp án:** **Scope**. Module không nằm trong đầu vào quét; phải điều chỉnh phạm vi/target rồi phân tích lại trước khi nói đến path depth.

### Bài 2. Rule chưa bật

Analyzer chạy các rule naming và formatting, không chạy SQL injection rule. Báo cáo không có finding bảo mật.

**Đáp án:** Đây là vấn đề **rule enablement**. Không thể dùng kết quả style-only để kết luận SQL an toàn.

### Bài 3. Ba helper

~~~java
entry(input) -> helper1(input) -> helper2(input) -> sink(input)
~~~

**Hỏi:** Nếu V0 source/sink trong cùng method báo, nhưng biến thể qua helper không báo, nên kiểm tra gì?

**Đáp án:** Call graph, interprocedural summary, call depth, ngân sách và model của từng callee. Không được kết luận chắc chắn thiếu depth nếu chưa kiểm tra những yếu tố còn lại.

### Bài 4. Framework callback

Method `onMessage` được framework gọi khi nhận sự kiện nhưng không có trong graph xây từ `main`.

**Đáp án:** Kiểm tra **entry points/callback model**. Có class trên classpath chưa đủ nếu công cụ không nối được đường gọi runtime.

### Bài 5. Dùng stream sau khi đóng ở lượt sau

~~~java
for (int i = 0; i < 2; i++) {
    in.read();
    if (i == 0) in.close();
}
~~~

**Hỏi:** Vì sao một số mô hình một lượt có thể bỏ sót?

**Đáp án:** Fact `CLOSED` từ lượt đầu cần được truyền qua back edge để thấy lần đọc ở lượt thứ hai. Fixed-point/typestate model có thể phát hiện mà không cần unroll vô hạn.

### Bài 6. Timeout solver

Solver trả `UNKNOWN` cho đường dẫn tới sink.

**Đáp án:** `UNKNOWN` không chứng minh đường an toàn hay không khả thi. Cần điều tra giới hạn, dữ liệu model hoặc kiểm thử bổ sung.

### Bài 7. Finding đã được tạo nhưng không hiển thị

Raw report có cảnh báo, dashboard không có do rule bị suppress.

**Đáp án:** Đây là **bỏ tín hiệu ở tầng báo cáo/suppression**, không phải detector chưa tìm ra đường lỗi.

### Bài 8. New-code view

PR hiển thị `0 new issues`, full scan có 15 vấn đề cũ.

**Đáp án:** PR view chỉ nói không có finding mới theo baseline/policy. Không thể kết luận toàn repo không có issues.

### Bài 9. Source nhưng không có sink model

Call graph đã đi tới `Statement.executeQuery`, nhưng analyzer không biết đây là SQL sink.

**Đáp án:** Bổ sung hoặc kiểm tra **sink model và rule**; tăng call depth không khắc phục được việc không nhận diện điểm đích.

### Bài 10. Mã nguồn khác bytecode

Source đã sửa nhưng analyzer đọc `.class` từ build trước.

**Đáp án:** Cần đồng bộ artifact và build profile. Kết quả hiện tại không phản ánh đầy đủ code mới.

### Bài 11. Heap-depth

Một đường null đi qua `head.next.next.value`; tool chỉ giữ access path một cấp.

**Đáp án:** Cần kiểm tra **heap/access-path abstraction** và chính sách xử lý UNKNOWN, không quy toàn bộ cho call depth.

### Bài 12. Đo recall

Một tập benchmark có 20 lỗi thật đã xác minh; công cụ phát hiện đúng 15 và bỏ sót 5.

**Đáp án:** Recall trên tập ấy là `15 / (15 + 5) = 75%`. Không được suy đó là recall toàn bộ dự án Java ngoài mẫu kiểm thử.

### Bài 13. Fail build và cảnh báo

CI success dù raw report có warning mức thấp.

**Đáp án:** Quality gate có thể chỉ chặn severity hoặc rule được chọn. Success không đồng nghĩa tất cả warning đã biến mất hoặc mọi lỗi đều được xử lý.

### Bài 14. Gộp trạng thái

Một analyzer gộp `OPEN` và `CLOSED` thành `MAYBE_CLOSED` rồi báo possible use-after-close.

**Đáp án:** Đây có thể là **false positive do xấp xỉ bảo thủ**, không phải ví dụ tự động của false negative. Cần phân biệt gộp giữ khả năng lỗi với bỏ hẳn đường lỗi.

### Bài 15. Thứ tự điều tra

**Hỏi:** Vì sao nên kiểm tra rule enabled và scope trước khi tăng solver budget?

**Đáp án:** Nếu không có rule hoặc mã không được quét, solver không có bài toán tương ứng để giải. Xác nhận những điều kiện cơ bản trước giúp tránh tăng chi phí vô ích.

### Bài 16. Kết luận từ 0 findings

**Hỏi:** Một lần chạy không có finding nhưng ghi 200 method skipped, 12 missing classes và 3 timeouts. Có thể tuyên bố toàn module an toàn không?

**Đáp án:** Không. Phải báo **coverage incomplete** và những phần chưa được kiểm tra. Không có finding chỉ phản ánh những gì lần chạy hiện tại đã thực sự làm được.

## 27. Quy trình nhớ nhanh

Khi nghi một lỗi Java bị bỏ sót, kiểm tra theo đúng thứ tự:

~~~text
1. Lỗi và đường tái hiện có thật trong phạm vi cần phát hiện?
2. Rule tương ứng có được hỗ trợ và BẬT?
3. Mã / module / JAR có nằm trong SCOPE?
4. Entry point, callee, framework callback có được thấy?
5. Source/sink/contract/heap model có đúng?
6. Call/path/context/heap depth và timeout có đủ?
7. Có UNKNOWN, incomplete hoặc skipped code không?
8. Finding có bị lọc, suppress hoặc ẩn trong baseline?
9. Sau khi thay một điều kiện, mẫu lỗi có được báo?
10. Quyết định nào cần ghi vào CI policy và tài liệu giới hạn?
~~~

Mỗi câu trả lời cần có **bằng chứng từ log, cấu hình, trace, raw report hoặc test**, chứ không nên dựa vào giả định rằng một công cụ có khả năng nào đó chỉ vì tên sản phẩm.

## 28. Ghi nhớ

**False negative** có thể phát sinh từ mã không được phân tích, lời gọi/đường đi bị giới hạn, model chưa đầy đủ hoặc luật cần thiết chưa được bật. Ba nguyên nhân trọng tâm của bài là **scope**, **depth/budget** và **rule enablement**; kết quả còn có thể bị che ở tầng suppression, baseline hoặc giao diện.

Để hiểu báo cáo Java, đừng chỉ hỏi **“Có bao nhiêu warning?”** mà hãy hỏi **“Công cụ đã được giao kiểm tra điều gì, thực sự đã xem phần nào của chương trình, dừng ở đâu và đang hiển thị tập finding nào?”** Sự phân biệt này giúp tránh kết luận sai rằng `0 warnings` là chứng minh an toàn, đồng thời cho phép sửa đúng cấu hình, model và quy trình trong IDE, build, CI mà không tăng chi phí phân tích vô ích.
