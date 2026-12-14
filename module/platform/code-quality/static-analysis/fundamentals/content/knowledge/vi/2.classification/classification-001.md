# Phân tích tĩnh, phân tích động và phương pháp kết hợp

Trong bảo đảm chất lượng mã nguồn, ta có thể **suy luận về chương trình mà không chạy chương trình**, **quan sát chương trình khi chạy**, hoặc **kết hợp cả hai nguồn bằng chứng**. Ba cách tiếp cận này trả lời những câu hỏi khác nhau và thường bổ sung cho nhau. Với Java, đối tượng được phân tích có thể là mã nguồn, cây cú pháp, bytecode `.class`, hoặc hành vi của ứng dụng trên JVM.

Sau bài học, bạn có thể phân biệt các phương pháp dựa trên cách chúng thu thập bằng chứng; giải thích vì sao mỗi phương pháp có thể bỏ sót lỗi hoặc báo nhầm; lựa chọn cách kết hợp chúng để phát hiện lỗi logic, lỗi luồng dữ liệu và nguy cơ bảo mật; và đưa các bước kiểm tra phù hợp vào IDE, build và CI.

## 1. Phân biệt theo cách thu thập bằng chứng

| Tiêu chí | Phân tích tĩnh (static analysis) | Phân tích động (dynamic analysis) | Phương pháp kết hợp (hybrid analysis) |
| --- | --- | --- | --- |
| Cách làm | Khảo sát mã nguồn, mô hình chương trình hoặc bytecode mà **không thực thi ứng dụng đích**. | Thực thi ứng dụng hoặc thành phần cần kiểm tra, quan sát các lần chạy cụ thể. | Sử dụng kết quả tĩnh để định hướng việc chạy thử, hoặc dùng dữ liệu chạy thực tế để bổ sung, xác nhận hay ưu tiên kết quả tĩnh. |
| Đầu vào điển hình | File `.java`, AST, bytecode `.class`, cấu hình phân tích, quy tắc kiểm tra. | Bản build chạy được, bộ test, dữ liệu đầu vào, môi trường và công cụ giám sát. | Các đầu vào tĩnh và động, cộng với cơ chế liên kết phát hiện theo vị trí mã, đường đi hoặc nguồn–đích dữ liệu. |
| Bằng chứng tạo ra | Cảnh báo dựa trên quy tắc, đường đi điều khiển khả dĩ, trạng thái dữ liệu được xấp xỉ. | Exception, kết quả test, trace, log, mức sử dụng tài nguyên hoặc phản ứng quan sát được. | Cảnh báo có thêm thông tin về tính có thể tiếp cận, đầu vào kích hoạt, đường chạy thực tế hoặc độ ưu tiên. |
| Điểm mạnh | Kiểm tra sớm; có thể xét nhiều nhánh chưa có test; phù hợp chạy liên tục trong IDE/CI. | Xác nhận hành vi trên một môi trường và đầu vào cụ thể; phát hiện vấn đề phụ thuộc thời gian, cấu hình và tương tác runtime. | Giúp mở rộng phạm vi quan sát và tăng chất lượng bằng chứng khi điều phối tốt. |
| Giới hạn chính | Phải xấp xỉ hành vi; có thể báo nhầm hoặc bỏ sót do mô hình chưa đủ. | Chỉ thấy các trường hợp thực sự được chạy; phụ thuộc dữ liệu, môi trường và độ bao phủ. | Tốn công tích hợp, đối chiếu kết quả và bảo trì; vẫn không thể bảo đảm tìm ra mọi lỗi. |

**Tiêu chí phân loại cốt lõi:** công cụ có *thực thi ứng dụng đang được kiểm tra để rút ra kết luận* hay không. Một trình phân tích đọc bytecode và xây dựng đồ thị luồng điều khiển vẫn là **tĩnh**. Ngược lại, chạy unit test trên JVM để quan sát exception là **động**, dù unit test chỉ gồm vài dòng mã. Phân tích tĩnh có thể mô phỏng nhiều trạng thái hoặc “thực thi biểu tượng” trong mô hình; điều đó không đồng nghĩa với chạy ứng dụng thật.

Trong bảo mật, các tên gọi thường gặp là **SAST** (*Static Application Security Testing*), **DAST** (*Dynamic Application Security Testing*) và **IAST** (*Interactive Application Security Testing*). Đây là các cách ứng dụng phương pháp phân tích vào bảo mật; phạm vi phân tích tĩnh/động rộng hơn riêng kiểm thử bảo mật.

## 2. Phân tích tĩnh nhìn thấy gì?

Một trình phân tích tĩnh có thể thực hiện các bước sau, tùy loại công cụ:

1. **Đọc cấu trúc chương trình:** phân tích cú pháp, tên, kiểu, AST hoặc bytecode để hiểu lệnh gọi phương thức và các biểu thức.
2. **Dựng luồng điều khiển (CFG):** biểu diễn các đường đi qua `if`, `switch`, vòng lặp, `return`, `throw` và các nhánh exception.
3. **Dựng quan hệ gọi hàm và luồng dữ liệu:** xem giá trị được gán, truyền qua tham số, trả về và biến đổi ra sao. Các bộ phân tích bảo mật còn theo dõi đường **source → propagation → sink** của dữ liệu không tin cậy (*taint analysis*).
4. **Suy luận về trạng thái:** dùng các miền trừu tượng như “null/không null”, “giá trị dương/âm”, hoặc “đã được kiểm tra/chưa được kiểm tra”. *Diễn giải trừu tượng* (*abstract interpretation*) là một cơ sở lý thuyết cho cách suy luận xấp xỉ này.
5. **Áp dụng quy tắc và xuất cảnh báo:** kết hợp vị trí dòng mã, loại nguy cơ, mức tin cậy và đôi khi cả đường đi dẫn đến lỗi.

Ví dụ Java:

```java
static int normalizedLength(String input) {
    if (input == null) {
        return input.length(); // NullPointerException nếu vào nhánh này
    }
    return input.trim().length();
}
```

Không cần chạy chương trình, một bộ kiểm tra nullness có thể nhận ra: tại nhánh `input == null`, lời gọi `input.length()` dereference một giá trị chắc chắn là `null`. Phân tích dùng **đường đi điều khiển** và **trạng thái của biến** để kết luận. Nếu chỉ chạy `normalizedLength("abc")`, kiểm thử động sẽ không đi vào nhánh lỗi; gọi `normalizedLength(null)` mới quan sát được `NullPointerException`.

Không phải mọi công cụ tĩnh đều sâu như vậy. Kiểm tra kiểu cú pháp có thể phát hiện quy tắc đơn giản (chẳng hạn một mẫu gọi API đáng ngờ), còn phân tích liên thủ tục cần theo dõi giá trị qua nhiều phương thức. Reflection, dependency injection, native code, giá trị lấy từ cấu hình và gọi hàm động làm bài toán khó hơn. **Không có cảnh báo** không phải bằng chứng chương trình an toàn tuyệt đối.

Với hệ sinh thái Java, ví dụ về công cụ tĩnh gồm **SpotBugs** (phân tích bytecode để tìm mẫu lỗi), **PMD** (kiểm tra quy tắc mã nguồn) và **Error Prone** (phát hiện mẫu lỗi ở bước biên dịch). Việc công cụ chạy *trong quá trình build* không biến nó thành phân tích động: chương trình ứng dụng không cần được chạy để tìm lỗi.

## 3. Phân tích động nhìn thấy gì?

Phân tích động thực thi một phiên bản cụ thể của ứng dụng và ghi nhận điều xảy ra. Bằng chứng có thể đến từ:

- **Unit/integration test:** đầu ra sai, assertion thất bại, exception hoặc hành vi khác mong đợi.
- **Test có đo bao phủ:** xác định những dòng, nhánh hoặc phương thức đã được chạy; với Java có thể dùng JUnit và JaCoCo.
- **Profiling và tracing:** thời gian thực thi, phân bổ bộ nhớ, deadlock, các truy vấn và lệnh gọi thực tế; JVM Flight Recorder (JFR) là một ví dụ.
- **Fuzz testing:** chạy nhiều đầu vào được tạo hoặc biến đổi tự động để tìm crash, lỗi xử lý dữ liệu và các hành vi bất thường.
- **Kiểm thử bảo mật động:** gửi yêu cầu đến một ứng dụng đang chạy để quan sát phản hồi, ví dụ DAST trên API hoặc ứng dụng web.

Ưu điểm của bằng chứng động là **cụ thể**: “với đầu vào X, phiên bản Y, cấu hình Z, ứng dụng đã ném exception E”. Nhưng một lần chạy thành công không chứng minh các đầu vào khác cũng thành công. Độ bao phủ cao làm tăng mức quan sát, song 100% line coverage cũng **không** tương đương kiểm thử hết mọi tổ hợp dữ liệu, thứ tự luồng hay trạng thái của hệ thống.

Một số lỗi chủ yếu bộc lộ khi chạy, như race condition, rò rỉ tài nguyên qua thời gian dài, độ trễ phụ thuộc tải hoặc sai lệch giữa cấu hình staging và production. Ngược lại, một test có thể bỏ qua đường đi hiếm, endpoint yêu cầu quyền đặc biệt hoặc nhánh phụ thuộc một giá trị đầu vào chưa được tạo ra.

## 4. Cùng một lỗi: góc nhìn tĩnh và động

Xét phương thức Java sau (giả sử `request` là yêu cầu HTTP, `db` là kết nối cơ sở dữ liệu):

```java
static boolean userExists(HttpServletRequest request, Connection db)
        throws SQLException {
    String username = request.getParameter("username");
    String sql = "SELECT 1 FROM users WHERE username = '" + username + "'";

    try (Statement stmt = db.createStatement();
         ResultSet rs = stmt.executeQuery(sql)) {
        return rs.next();
    }
}
```

**Phân tích tĩnh:** công cụ theo dõi dữ liệu không tin cậy từ `request.getParameter` (**source**) qua phép nối chuỗi (**propagation**) đến `Statement.executeQuery` (**sink**). Một quy tắc SAST có thể cảnh báo nguy cơ **SQL injection** ngay cả khi chưa có cơ sở dữ liệu hay request thử nghiệm. Độ chính xác còn tùy khả năng công cụ nhận diện framework, hàm trung gian và các biện pháp xử lý dữ liệu.

**Phân tích động:** người kiểm thử chạy ứng dụng với cơ sở dữ liệu thử nghiệm, gửi các giá trị `username` khác nhau và quan sát truy vấn hoặc kết quả. Một dữ liệu kiểm thử chứa dấu nháy và toán tử SQL có thể cho thấy đầu vào đã thay đổi cấu trúc truy vấn. Tuy nhiên, nếu bài test chỉ gửi tên thông thường, hoặc endpoint không được chạy trong test, lỗ hổng có thể không bộc lộ. Khi kiểm thử, chỉ sử dụng môi trường và dữ liệu được phép.

**Sửa nguyên nhân:** truyền giá trị bằng truy vấn có tham số thay vì ghép dữ liệu người dùng vào cú pháp SQL:

```java
static boolean userExists(HttpServletRequest request, Connection db)
        throws SQLException {
    String username = request.getParameter("username");
    String sql = "SELECT 1 FROM users WHERE username = ?";

    try (PreparedStatement stmt = db.prepareStatement(sql)) {
        stmt.setString(1, username);
        try (ResultSet rs = stmt.executeQuery()) {
            return rs.next();
        }
    }
}
```

`PreparedStatement` với placeholder `?` tách giá trị dữ liệu khỏi cấu trúc câu lệnh SQL tại vị trí tham số. Sau khi sửa, nên **chạy lại phân tích tĩnh** để kiểm tra đường source–sink và **chạy test động** cho cả tên hợp lệ lẫn đầu vào đặc biệt để xác nhận hành vi. Tham số này chỉ thay thế **giá trị**, không thay thế trực tiếp tên bảng hoặc tên cột.

## 5. Các kiểu kết hợp thực tế

“Hybrid” không có nghĩa chỉ cài hai công cụ cùng lúc. Sự kết hợp có giá trị khi một nguồn bằng chứng **định hướng hoặc bổ sung** cho nguồn còn lại.

| Kiểu kết hợp | Cách vận hành | Giá trị mang lại |
| --- | --- | --- |
| **Tĩnh dẫn dắt động** | SAST phát hiện đường source–sink đáng ngờ; tạo thêm integration test hoặc fuzz case tại endpoint liên quan. | Tập trung công sức kiểm chứng vào đường đi rủi ro và các nhánh thiếu test. |
| **Động bổ sung tĩnh** | Trace/coverage ghi lại phương thức và đường đi thực tế; đối chiếu với call graph và vị trí cảnh báo. | Biết cảnh báo nào đã được quan sát tại runtime, hỗ trợ ưu tiên và điều tra. |
| **Phân tích tương tác khi chạy (IAST)** | Gắn cơ chế instrument vào ứng dụng để theo dõi luồng dữ liệu và lời gọi nhạy cảm trong các request/test thực tế. | Thu thập ngữ cảnh runtime gần nguồn lỗi; khả năng phát hiện phụ thuộc những luồng đã được chạy. |
| **Concolic testing** (*concrete + symbolic*) | Chạy chương trình với đầu vào cụ thể, dùng ràng buộc đường đi biểu tượng để tìm đầu vào cho nhánh khác. | Có thể khám phá thêm nhánh so với việc chọn dữ liệu test thủ công. |

IAST thường được xếp gần các kỹ thuật kết hợp vì nó quan sát runtime và có thể sử dụng mô hình luồng dữ liệu để nhận diện lỗi; cơ chế cụ thể tùy sản phẩm. **Chạy SAST và JUnit độc lập trong cùng CI** là một quy trình có cả kiểm tra tĩnh và động; nó chỉ trở thành phân tích kết hợp theo nghĩa chặt khi kết quả được sử dụng cùng nhau để định hướng hoặc xác nhận phát hiện.

Ví dụ chu trình có phản hồi:

```mermaid
flowchart TD
    A[Ma nguon Java] --> B[SAST: quy tac va luong du lieu]
    A --> C[Build va chay test]
    B --> D[Canh bao va duong di nghi ngo]
    C --> E[Test result, trace, coverage]
    D --> F[Doi chieu va uu tien]
    E --> F
    F --> G[Bo sung test hoac sua ma]
    G --> A
```

Không nên suy ra rằng một đường đi **chưa xuất hiện trong trace** chắc chắn không thể chạy: test hiện tại có thể chưa kích hoạt nó. Ngược lại, trace cho thấy đường đi đã chạy cũng không tự động chứng minh lỗ hổng có thể khai thác; cần kiểm tra điều kiện lỗi và tác động thực tế.

## 6. False positive, false negative và giới hạn của bằng chứng

- **False positive (dương tính giả):** công cụ cảnh báo nguy cơ nhưng, dưới các giả định và điều kiện thực của hệ thống, nguy cơ được nêu không tồn tại. Ví dụ: analyzer không hiểu một hàm xác thực dữ liệu nên tiếp tục coi dữ liệu là nguy hiểm.
- **False negative (âm tính giả):** lỗi thực sự tồn tại nhưng công cụ không phát hiện. Ví dụ: bộ phân tích tĩnh không theo dõi được đường đi qua reflection, hoặc bộ test động không bao giờ gọi endpoint chứa lỗi.
- **True positive (dương tính thật):** cảnh báo xác định đúng một lỗi/nguy cơ; mức độ nghiêm trọng và khả năng khai thác vẫn cần được đánh giá theo ngữ cảnh.

Một số bộ phân tích cố gắng xét rộng các đường đi khả dĩ, nhờ đó có thể tăng số cảnh báo cần rà soát. Các bộ khác ưu tiên độ chính xác hoặc tốc độ nên có thể bỏ qua đường đi phức tạp. Độ sâu phân tích, mô hình thư viện, cấu hình quy tắc và ngân sách thời gian đều ảnh hưởng đến kết quả. Với phân tích động, số lượng test lớn nhưng thiếu đầu vào quan trọng vẫn có thể tạo **cảm giác an toàn giả**.

Khi đọc một cảnh báo, hãy lần lượt hỏi: **(1)** quy tắc đang cáo buộc hành vi gì, **(2)** đường đi nào khiến dữ liệu tới điểm lỗi, **(3)** có nhánh kiểm tra hoặc phép xử lý dữ liệu nào analyzer bỏ qua không, **(4)** đường đi đó có thể được kích hoạt trong bối cảnh ứng dụng không, và **(5)** có test hoặc quan sát runtime nào kiểm chứng được không. Với cảnh báo bảo mật, phân biệt **khả năng tới được mã** (*reachability*), **khả năng bị khai thác** (*exploitability*) và **tác động** (*impact*); ba yếu tố không đồng nhất.

Không nên im lặng tắt mọi cảnh báo vì phát hiện một false positive. Hãy lưu lý do phân loại, phạm vi áp dụng và cách kiểm chứng; khi có thể, ưu tiên sửa đúng nguyên nhân hoặc điều chỉnh rule/model. Nếu suppression là cần thiết, nên giới hạn vào vị trí cụ thể và giải thích ngắn lý do để người sau có thể rà soát lại.

## 7. Áp dụng vào quy trình phát triển Java

Một quy trình thực tế có thể chia theo thời điểm:

1. **Khi viết code trong IDE:** bật các chẩn đoán tĩnh nhanh như lỗi kiểu, nullness, quy tắc API và cảnh báo dễ sửa. Phản hồi sớm giúp tránh tích lũy lỗi đơn giản.
2. **Trong build/đợt kiểm tra pull request:** biên dịch và chạy công cụ phân tích mã nguồn hoặc bytecode (ví dụ PMD, Error Prone, SpotBugs). Kiểm tra thay đổi mới và hiển thị vị trí, rule, mức độ tin cậy của phát hiện.
3. **Trong test CI:** chạy unit/integration test, các test về biên đầu vào, và thu thập coverage/trace nơi thích hợp. Với ứng dụng web, có thể bổ sung DAST trên môi trường thử nghiệm đã cấu hình an toàn.
4. **Khi đối chiếu kết quả:** nối cảnh báo với test, thay đổi mã và bằng chứng runtime; ưu tiên vấn đề có tác động lớn, đường chạy khả thi hoặc dữ liệu không tin cậy đến API nhạy cảm.
5. **Trước khi chặn merge:** xác định rõ ngưỡng chặn (ví dụ lỗi nghiêm trọng mới được xác nhận), cách xử lý false positive và baseline các vấn đề cũ. Điều này giúp kết quả ổn định và có thể hành động.

Không phải công cụ nào cũng phù hợp với mọi bước. Phân tích sâu toàn dự án có thể tốn thời gian hơn chẩn đoán IDE; fuzzing hoặc DAST cần dịch vụ đang chạy và dữ liệu kiểm thử; profiling thường nên dùng ở môi trường tái hiện tải. Mục tiêu là dùng **tĩnh để phát hiện sớm và mở rộng những đường đi được xem xét**, **động để xác nhận hành vi có thể quan sát**, và **kết hợp để điều tra, ưu tiên và bổ sung độ bao phủ**.

### Phân biệt với các hoạt động liên quan

- **Code review thủ công** có thể dùng lý luận tĩnh, nhưng không nhất thiết là một công cụ phân tích tĩnh tự động.
- **Kiểm tra dependency/SCA** tìm thư viện và phiên bản có lỗ hổng đã biết; đây là một lớp kiểm tra bổ trợ. Việc đọc danh sách dependency không tự biến nó thành DAST hay IAST.
- **Code coverage** đo phần mã được chạy trong những lần test cụ thể; coverage tự nó không phát hiện và không chứng minh rằng mã không có lỗi.
- **Compiler warning** là một dạng phát hiện tĩnh, trong khi **test thất bại sau khi chạy chương trình** là bằng chứng động.

## 8. Tự kiểm tra hiểu biết

**Tình huống A.** SpotBugs đọc các file `.class` đã biên dịch, đánh dấu chỗ một biến có thể bị dereference khi `null`. Dùng phương pháp nào?

**Tình huống B.** Một bài test JUnit gọi hàm với `null`, ghi nhận `NullPointerException` và thất bại. Dùng phương pháp nào?

**Tình huống C.** Nhóm dùng kết quả taint analysis để chọn endpoint cần fuzz; fuzzing tìm được đầu vào gây lỗi và nhóm gắn kết quả đó vào cảnh báo ban đầu. Quy trình dùng phương pháp nào?

**Đáp án:** A là **tĩnh** (đọc bytecode, không chạy ứng dụng); B là **động** (quan sát lần thực thi cụ thể); C là **kết hợp** (phân tích tĩnh định hướng kiểm thử động, rồi dùng kết quả chạy để xác minh). Riêng thao tác fuzzing trong C vẫn là một kỹ thuật **động**.

**Ghi nhớ:** Phân loại phương pháp theo **nguồn bằng chứng**, không theo tên công cụ hay việc công cụ chạy ở bước nào của CI. Mỗi kết luận phân tích luôn gắn với giả định, phạm vi được kiểm tra và mức độ tin cậy nhất định.
