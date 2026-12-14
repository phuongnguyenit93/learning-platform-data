# Giới hạn của kết quả không có cảnh báo

Trong phạm vi **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, chúng ta tìm hiểu cách công cụ phân tích tĩnh kiểm tra mã nguồn hoặc bytecode Java bằng quy tắc, đồ thị luồng điều khiển, luồng dữ liệu và các phép xấp xỉ hành vi chương trình. Một kết quả **“0 cảnh báo” (zero findings)** là tín hiệu hữu ích, nhưng cần được diễn giải theo đúng phạm vi và giả định của lần phân tích.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích chính xác điều gì đã được kiểm tra khi công cụ báo không có cảnh báo.
- Phân biệt **không phát hiện lỗi**, **không tồn tại lỗi** và **không hoàn tất phân tích**.
- Nhận diện những nguyên nhân tạo ra **false negative** (lỗi tồn tại nhưng công cụ không cảnh báo), đặc biệt trong mã Java có framework, reflection và luồng dữ liệu phức tạp.
- Đọc kết quả trong IDE, bản build hoặc CI cùng với bằng chứng về phạm vi, cấu hình và mức độ hoàn tất.
- Kết hợp phân tích tĩnh với review và kiểm thử để đưa ra kết luận có căn cứ.

## 1. “Không có cảnh báo” thực sự có nghĩa gì?

Phân tích tĩnh khảo sát một biểu diễn của chương trình **mà không cần chạy chương trình với toàn bộ đầu vào thực tế**. Tùy công cụ, biểu diễn đó có thể là mã nguồn Java, cú pháp trừu tượng (AST), luồng điều khiển (CFG), luồng dữ liệu, bytecode hoặc một mô hình được xây dựng từ các biểu diễn này.

Một báo cáo “0 cảnh báo” nên được hiểu là:

> Trong **những tệp và thành phần đã được phân tích**, với **phiên bản công cụ, tập quy tắc, cấu hình, ngưỡng hiển thị, mô hình và giả định** của lần chạy đó, công cụ **không đưa ra cảnh báo nào còn được hiển thị**.

Đây là một phát biểu về **kết quả quan sát của công cụ**, chưa phải chứng minh rằng hệ thống không có lỗi.

Ví dụ, một lần chạy Checkstyle không báo vi phạm quy tắc định dạng không cho phép kết luận rằng ứng dụng không có SQL injection. Một lần chạy SpotBugs không có phát hiện cũng không tự động bảo đảm yêu cầu nghiệp vụ, phân quyền hay tính đúng đắn của mọi luồng xử lý. Mỗi công cụ và từng rule chỉ đánh giá những thuộc tính mà nó hỗ trợ.

| Tình huống | Kết luận hợp lý | Kết luận không đủ cơ sở |
| --- | --- | --- |
| Phân tích thành công, 0 cảnh báo ở bộ quy tắc đã bật | Không có cảnh báo được báo cáo cho **phạm vi đã xét** | Toàn bộ ứng dụng hoàn toàn an toàn |
| 0 cảnh báo sau khi lọc chỉ lấy mức nghiêm trọng cao | Không còn cảnh báo **được hiển thị** ở mức đã chọn | Không có cảnh báo ở những mức khác |
| Chỉ quét một module và thấy 0 cảnh báo | Module đó không có phát hiện từ lần quét này | Các module, dependency và service khác đều sạch |
| Job bị bỏ qua, lỗi phân tích hoặc không tạo báo cáo | **Không có kết quả đáng tin để diễn giải** | Công cụ đã kiểm chứng mã không có lỗi |

**Quy tắc diễn giải:** Một kết quả âm tính chỉ có ý nghĩa khi biết chính xác **đã phân tích cái gì, bằng cách nào, và lần phân tích có hoàn tất hay không**.

## 2. Vì sao vẫn có thể tồn tại lỗi dù không có cảnh báo?

### 2.1. Phạm vi quét không bao phủ toàn bộ mã liên quan

Trong dự án Java đa module, CI có thể chỉ phân tích một module, nhánh hoặc tập tệp vừa thay đổi. Mã được sinh tự động, mã trong thư mục test, bytecode của thư viện bên ngoài hoặc các artifact không được build cũng có thể nằm ngoài phạm vi. Công cụ quét mã nguồn không nhất thiết có cùng phạm vi với công cụ quét bytecode.

Hãy hình dung ứng dụng có hai module `web` và `core`. Job phân tích chỉ chạy trên `core` rồi báo 0 cảnh báo. Kết quả đó **không nói gì** về endpoint trong `web`, nơi nhận dữ liệu HTTP và tạo truy vấn cơ sở dữ liệu.

**Cần kiểm tra:** danh sách module, đường dẫn include/exclude, source set, danh sách lớp đã phân tích, artifact đầu vào, classpath và số tệp hoặc lớp thực sự được xử lý.

### 2.2. Quy tắc có thể chưa được bật hoặc cảnh báo bị ẩn

Công cụ chỉ phát hiện những mẫu mà bộ quy tắc đang kích hoạt và hỗ trợ. Rule có thể bị tắt, đặt ngưỡng độ tin cậy, giới hạn severity, dùng baseline để chỉ hiển thị lỗi mới, hoặc bị suppression bằng annotation, comment hay cấu hình. Báo cáo sau lọc có thể là 0 trong khi kết quả gốc vẫn có phát hiện.

Ví dụ, nếu CI chỉ chặn lỗi mức `HIGH`, sự vắng mặt của lỗi `HIGH` không đồng nghĩa với vắng mặt lỗi `MEDIUM` hoặc cảnh báo bị loại khỏi màn hình tổng hợp.

**Cần kiểm tra:** rule profile, rule bị tắt, ngưỡng cảnh báo, baseline, tập tin suppressions, số lượng finding trước/sau lọc và thay đổi cấu hình giữa các lần chạy.

### 2.3. Mô hình luồng điều khiển và luồng dữ liệu là xấp xỉ

Để kiểm tra chương trình mà không duyệt mọi tình huống thực thi, công cụ xây dựng các mô hình như:

- **Control-flow graph (CFG):** biểu diễn các nhánh, vòng lặp và đường đi tiềm năng qua chương trình.
- **Data-flow analysis:** theo dõi các giá trị hoặc thuộc tính của chúng qua lệnh gán, lời gọi hàm và các nhánh.
- **Abstract interpretation:** sử dụng miền giá trị trừu tượng, chẳng hạn “có thể null”, “không thể null” hoặc “chưa biết”, thay cho việc tính mọi giá trị cụ thể.

Các mô hình có giới hạn về thời gian, bộ nhớ và độ chính xác. Một analyzer có thể gộp trạng thái tại điểm hợp luồng, giới hạn độ sâu lời gọi hoặc vòng lặp, không phân biệt đầy đủ các ngữ cảnh gọi hàm, hoặc thiếu thông tin về quan hệ giữa các biến. Với một số cách thiết kế và rule, các xấp xỉ này dẫn đến **false positive**; với những lựa chọn hoặc giới hạn khác, công cụ có thể **bỏ sót lỗi**.

Khả năng phát hiện vì thế phụ thuộc vào từng rule: có rule chỉ kiểm tra mẫu cú pháp tại một dòng, có rule cần theo vết giá trị qua nhiều phương thức và module.

### 2.4. Hành vi động và môi trường chạy không được mô hình hóa đầy đủ

Java sử dụng nhiều cơ chế khiến việc xác định đường thực thi và luồng dữ liệu khó hơn:

- Reflection như `Class.forName`, `Method.invoke` và đối tượng được tạo từ tên lớp cấu hình lúc chạy.
- Dependency injection, proxy, AOP, service loader hoặc cơ chế đăng ký handler của framework.
- Native code qua JNI, script, thư viện bên ngoài hoặc lời gọi đến hệ thống khác.
- Cấu hình môi trường, biến môi trường, quyền truy cập, dữ liệu cơ sở dữ liệu và tài nguyên tồn tại khi triển khai.
- Dynamic dispatch và các target của lời gọi không thể xác định chắc chắn từ artifact đầu vào.

Các cơ chế này **không tự thân là lỗi**. Chúng làm giảm khả năng khẳng định rằng đồ thị lời gọi, nguồn dữ liệu và điểm sử dụng nguy hiểm mà công cụ nhìn thấy đã đầy đủ.

### 2.5. Chạy phân tích thất bại hoặc bị bỏ qua

Job CI vẫn có thể hiển thị một dấu kiểm tổng quát khi bước scan được cấu hình `continue-on-error`, thực hiện trên tập tệp rỗng, gặp lỗi parser, không tương thích phiên bản bytecode hoặc không tạo được báo cáo. Việc không thấy warning trong log **không chứng minh** scan đã thành công.

Phải phân biệt ba trạng thái:

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| **COMPLETED, 0 findings** | Quá trình phân tích hoàn tất và không báo finding trong phạm vi xác định | Xem xét coverage, cấu hình và rủi ro còn lại |
| **COMPLETED, có findings** | Công cụ báo các khả năng cần triage | Kiểm tra cảnh báo và xử lý theo mức độ |
| **SKIPPED / FAILED / INCOMPLETE** | Không có kết quả phân tích hợp lệ hoặc đầy đủ | Sửa pipeline hoặc đầu vào, rồi chạy lại |

## 3. Hai ví dụ Java cho thấy khoảng trống của kết quả “sạch”

### Ví dụ A — Lỗi bảo mật mà bộ phân tích có thể bỏ sót

Giả sử một phương thức nhận tên từ người dùng thông qua controller và tạo SQL bằng phép nối chuỗi:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

class UserRepository {
    void findByName(Connection connection, String name) throws SQLException {
        String sql = "SELECT id FROM users WHERE name = '" + name + "'";
        try (Statement statement = connection.createStatement();
             ResultSet rows = statement.executeQuery(sql)) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

Khi `name` chứa dữ liệu không đáng tin từ yêu cầu HTTP, cách tạo truy vấn này có **nguy cơ SQL injection**. Công cụ phân tích luồng dữ liệu có thể phát hiện nếu nó nối được nguồn dữ liệu HTTP (source) tới `executeQuery` (sink) và có rule phù hợp. Tuy nhiên, nó có thể không cảnh báo nếu controller không nằm trong phạm vi phân tích, quan hệ gọi hàm bị mất, nguồn dữ liệu không được nhận diện hoặc rule bị tắt.

Vì thế, **“không thấy cảnh báo tại phương thức này” không phải bằng chứng truy vấn đã an toàn**. Biện pháp phòng ngừa là truyền giá trị qua tham số của `PreparedStatement`:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

class UserRepository {
    void findByName(Connection connection, String name) throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, name);
            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong("id"));
                }
            }
        }
    }
}
```

Hai đoạn mã là ví dụ về **cách đánh giá rủi ro theo cấu trúc chương trình**; chúng không hàm ý một công cụ cụ thể chắc chắn bắt được hay bỏ sót ví dụ A. Với tên bảng/cột được tạo động, tham số hóa giá trị cũng không thay thế việc dùng danh sách cho phép đối với định danh SQL.

### Ví dụ B — Đích thực thi phụ thuộc cấu hình lúc chạy

```java
class JobLauncher {
    void launch() throws Exception {
        String className = System.getenv("JOB_CLASS");
        Class<?> type = Class.forName(className);
        Runnable job = (Runnable) type.getDeclaredConstructor().newInstance();
        job.run();
    }
}
```

Đường thực thi sau `job.run()` phụ thuộc vào giá trị `JOB_CLASS`, classpath và mã hiện diện lúc triển khai. Khi analyzer không biết các lớp có thể được tải, nó có thể không suy ra được mọi hành vi phía sau lời gọi. Điều này không chứng minh đoạn mã có lỗ hổng; nó chỉ cho thấy **vùng chưa được xác minh từ mã tĩnh**. Có thể giảm bất định bằng cách giới hạn danh sách class được phép, kiểm soát cấu hình triển khai và bổ sung kiểm thử tích hợp.

## 4. Độ đúng của công cụ: false negative, false positive và tính sound

Khi đối chiếu kết quả quét với thực tế, ta có bốn trường hợp:

| Thực tế | Công cụ có cảnh báo | Công cụ không cảnh báo |
| --- | --- | --- |
| Có lỗi thuộc loại đang xét | **True positive** | **False negative** (bỏ sót) |
| Không có lỗi thuộc loại đang xét | **False positive** | **True negative** |

Một báo cáo “0 cảnh báo” chỉ cho biết cột **không cảnh báo** được quan sát. Nó không tự cho biết bao nhiêu trường hợp thuộc true negative và bao nhiêu thuộc false negative. Số lỗi bị bỏ sót cần một nguồn đánh giá độc lập: test, review, benchmark có đáp án hoặc bằng chứng từ vận hành.

Hai thước đo thường gặp:

- **Precision = TP / (TP + FP):** trong những cảnh báo đã phát ra, có bao nhiêu cảnh báo là lỗi thật.
- **Recall = TP / (TP + FN):** trong những lỗi thật thuộc phạm vi đánh giá, phát hiện được bao nhiêu lỗi.

Không thể suy ra recall chỉ từ một lần chạy có 0 cảnh báo, vì ta chưa biết tổng số lỗi thật. Nếu không có lỗi thật thì mẫu số của recall bằng 0 và thước đo này không xác định; nếu có lỗi nhưng không phát hiện được lỗi nào thì recall bằng 0.

Trong lý thuyết phân tích chương trình, một phép phân tích **sound đối với một thuộc tính và một mô hình ngữ nghĩa đã xác định** có thể đưa ra bảo đảm không bỏ sót vi phạm thuộc tính đó, miễn là mọi giả định đều đúng và chương trình được bao phủ đầy đủ. Điều này **không** tương đương với tuyên bố “bất kỳ công cụ SAST nào báo 0 warning thì chương trình không có lỗi”. Các công cụ thực tế thường giới hạn phạm vi, xấp xỉ thư viện và runtime, hoặc chấp nhận một số sự không đầy đủ để đạt hiệu năng và khả năng sử dụng.

Tương tự, một công cụ “ít false positive” chưa chắc “ít false negative”. Giảm số cảnh báo bằng cách tắt rule hoặc nới ngưỡng không phải là cải thiện thực chất khả năng phát hiện.

## 5. Đọc báo cáo “0 cảnh báo” trong IDE, build và CI

Khi được thông báo pipeline đã “sạch”, hãy rà soát kết quả theo thứ tự:

1. **Xác nhận job thật sự chạy và hoàn tất.** Kiểm tra exit status, lỗi parser/analyzer, log của từng bước và việc tạo artifact báo cáo. `SKIPPED` hoặc `FAILED` không được gộp với `PASSED`.
2. **Xác nhận đúng phiên bản mã.** Gắn kết quả với commit, nhánh, phiên bản JDK, công cụ, plugin và bản build được phân tích.
3. **Xác nhận phạm vi.** Có đủ module, source set, lớp, đường dẫn include/exclude và artifact cần thiết hay không? Nếu quét bytecode, bytecode có được biên dịch thành công từ commit đó không?
4. **Xác nhận rule đã bật.** Lưu phiên bản rule profile, severity threshold và các khả năng kiểm tra cần cho thay đổi vừa thực hiện.
5. **Kiểm tra suppression, baseline và bộ lọc.** Phân biệt tổng findings, findings mới, findings bị ẩn và findings đã chấp nhận rủi ro.
6. **Tìm các vùng khó phân tích.** Những lời gọi qua framework, reflection, thư viện bên ngoài và dữ liệu từ hệ thống khác có thể cần review hoặc kiểm thử riêng.
7. **Liên hệ với yêu cầu và rủi ro thực tế.** “Không có warning” không trả lời các câu hỏi như “user A có thể xem dữ liệu của user B không?” nếu rule và mô hình không thể hiện yêu cầu phân quyền đó.

Một mẫu ghi chú ngắn có thể được đặt bên cạnh artifact CI:

```text
Commit: <commit-id>
Analyzer / version: <tool-and-version>
Result: COMPLETED
Scope: web, core (Java sources and compiled classes)
Active rule profile: <profile-id>
Reported findings: 0
Filtered / suppressed / baseline findings: <counts>
Analyzer errors and skipped files: <counts>
Known blind spots: reflection-based jobs; external service behavior
Other evidence: unit tests, integration tests, security review
Conclusion: No reported findings within the stated scope and rules.
```

Đây là **mẫu thông tin cần ghi nhận**, không phải định dạng đầu ra bắt buộc của một sản phẩm. Khi có lỗi, file bị bỏ qua hoặc phạm vi chưa đầy đủ, phải ghi rõ giới hạn thay vì thay thế chúng bằng câu “đã kiểm tra an toàn”.

### Kết hợp nhiều loại bằng chứng

Phân tích tĩnh có ích khi đánh giá nhiều đường thực thi mà test chưa chạy tới, nhưng vẫn nên được bổ sung bằng:

| Hoạt động | Bổ sung loại bằng chứng nào? |
| --- | --- |
| Unit test và integration test | Xác nhận hành vi trên các đầu vào, trạng thái và tích hợp đã chọn |
| Review mã theo luồng nguồn → xử lý → điểm sử dụng | Kiểm tra thủ công những đường dữ liệu mà rule chưa mô hình hóa |
| Test bảo mật hoặc fuzzing có kiểm soát | Tìm hành vi bất thường trên đầu vào thực thi cụ thể |
| Kiểm tra dependency và cấu hình triển khai | Đánh giá rủi ro từ phiên bản thư viện, cấu hình và môi trường ngoài phạm vi phân tích mã |
| Threat modeling và review yêu cầu nghiệp vụ | Xác định lỗ hổng thiết kế, phân quyền hoặc rủi ro hệ thống không có sẵn rule tương ứng |

Mỗi hoạt động cũng có giới hạn riêng. Nhiều công cụ báo 0 kết quả không tạo thành chứng minh tuyệt đối, nhưng bằng chứng độc lập giúp nâng mức độ tin cậy và chỉ ra nơi cần kiểm tra thêm.

## 6. Thực hành: đánh giá ba báo cáo tưởng như “sạch”

**Tình huống 1.** Trong IDE, bạn thấy 0 warning tại một file Java. CI lại chưa chạy phân tích cho module chứa file đó. Có thể kết luận module an toàn chưa?

**Tình huống 2.** Pipeline báo 0 *new findings* sau khi áp dụng baseline. Báo cáo gốc còn 18 findings cũ. Nên diễn đạt kết quả thế nào?

**Tình huống 3.** Phân tích hoàn tất cho tất cả module và phát hiện 0 lỗi ở rule SQL injection. Một endpoint ghép SQL bằng chuỗi nhưng dữ liệu đi qua lớp adapter framework mà công cụ chưa mô hình hóa. Cần làm gì?

**Gợi ý trả lời:**

1. Chưa. Kết quả IDE chỉ áp dụng cho phạm vi và cấu hình IDE thực sự quét; cần chạy lại phân tích phù hợp cho module và xem coverage.
2. “Không có finding **mới** theo baseline hiện tại; vẫn còn 18 finding đã có.” Cần theo dõi và xử lý các finding cũ theo mức độ rủi ro.
3. Không dựa vào con số 0 để chấp nhận đoạn mã. Kiểm tra nguồn dữ liệu và truy vấn, chuyển sang truy vấn tham số hóa khi phù hợp, bổ sung test và xác minh liệu rule có phân tích được adapter đó không.

## 7. Những điểm cần ghi nhớ

- **0 cảnh báo ≠ 0 lỗi**; đó là kết quả của một phép kiểm tra có giới hạn.
- Cần biết **phạm vi mã, bộ rule, cấu hình lọc, phiên bản và tình trạng hoàn tất** trước khi diễn giải kết quả.
- Một cảnh báo bị bỏ sót là **false negative**; bản thân báo cáo 0 cảnh báo không đo được số false negative.
- Với Java, reflection, framework, bytecode/thư viện thiếu thông tin và cấu hình runtime là các nguồn giới hạn cần xem xét.
- Kết luận kỹ thuật đáng tin là **“chưa phát hiện vấn đề trong phạm vi đã kiểm tra”**, kèm bằng chứng kiểm thử, review và rủi ro còn mở.
