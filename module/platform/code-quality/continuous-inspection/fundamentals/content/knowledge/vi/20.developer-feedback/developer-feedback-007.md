# Liên kết tới quy tắc, ví dụ và hướng dẫn khắc phục

Continuous inspection chỉ giúp cải thiện chất lượng mã khi lập trình viên hiểu được finding có nghĩa gì và biết bước tiếp theo nên làm. Một cảnh báo chỉ có tên rule, severity và số dòng thường chưa đủ để hành động. Người nhận còn cần hiểu vì sao quy tắc tồn tại, rủi ro nào đang được kiểm soát, ví dụ nào minh họa đúng/sai và cách sửa phù hợp với ngữ cảnh của codebase.

Phản hồi lập trình viên (developer feedback) nên kết nối trực tiếp finding với **quy tắc, lý do, ví dụ và hướng dẫn khắc phục có thể thực hiện**. Liên kết cần mở đúng nội dung liên quan, giữ được phiên bản rule đã tạo finding và đưa người đọc đến phần giải thích phù hợp với ngôn ngữ hoặc framework đang dùng. Feedback tốt giúp lập trình viên xử lý vấn đề ngay trong IDE hoặc PR, đồng thời giúp reviewer hiểu vì sao một thay đổi được yêu cầu.

## 1. Một finding hữu ích cần trả lời những câu hỏi nào?

Khi nhận cảnh báo, lập trình viên thường cần câu trả lời cho các câu hỏi sau:

1. **Điều gì được phát hiện?** Tên finding, rule ID, vị trí file/dòng và đoạn mã liên quan.
2. **Vì sao đây là vấn đề?** Hành vi sai, rủi ro, chi phí bảo trì hoặc nguyên tắc thiết kế mà rule muốn bảo vệ.
3. **Khi nào quy tắc áp dụng?** Phạm vi, điều kiện, ngoại lệ hợp lệ và giới hạn của detector.
4. **Mã đúng trông như thế nào?** Ví dụ trước/sau hoặc mẫu triển khai được khuyến nghị.
5. **Sửa trong code hiện tại ra sao?** Các bước cụ thể, lưu ý về side effect, test và tương thích.
6. **Đọc thêm ở đâu?** Liên kết tới tài liệu rule, ví dụ đầy đủ, hướng dẫn framework và quy trình xử lý false positive/exception.

Một thông báo tốt không nhất thiết phải chứa toàn bộ tài liệu. Nó cần tóm tắt đủ để người đọc hiểu vấn đề và cung cấp liên kết trực tiếp đến nội dung chi tiết. Tránh buộc lập trình viên tự tìm kiếm bằng một tên rule chung chung hoặc một trang tài liệu dài không có anchor.

## 2. Phân biệt rule, finding, ví dụ và hướng dẫn khắc phục

Các thành phần này liên quan nhưng có mục đích khác nhau:

| Thành phần | Trả lời câu hỏi | Nội dung cần có |
|---|---|---|
| Rule | Tiêu chuẩn nào đang được kiểm tra? | Rule ID ổn định, tên, phạm vi, điều kiện phát hiện, rationale và severity mặc định |
| Finding | Vấn đề xuất hiện ở đâu trong lần phân tích này? | Rule ID, file, dòng, đoạn mã, trạng thái, commit và bằng chứng detector |
| Example | Mẫu mã vi phạm và mẫu mã phù hợp trông ra sao? | Ví dụ tối thiểu, kết quả/giải thích và ngữ cảnh áp dụng |
| Remediation guidance | Lập trình viên nên sửa thế nào? | Các bước, lựa chọn, cảnh báo side effect, test cần chạy và tiêu chí xác minh |
| Reference | Cần hiểu sâu hơn ở đâu? | Tài liệu chính thức, API/framework docs, ADR hoặc hướng dẫn nội bộ phù hợp |

Rule mô tả tiêu chuẩn có thể áp dụng ở nhiều nơi. Finding là một lần áp dụng rule vào một vị trí cụ thể. Ví dụ minh họa cách tuân thủ hoặc vi phạm. Hướng dẫn khắc phục đưa ra cách xử lý trong thực tế. Không nên dùng một đoạn mô tả duy nhất để thay thế tất cả các phần này.

## 3. Những trường thông tin nên có trong developer feedback

Một finding có thể được trình bày theo cấu trúc sau:

| Trường | Mục đích | Ví dụ |
|---|---|---|
| Rule ID | Định danh ổn định để tra cứu | `JAVA-ERR-004` |
| Title | Tóm tắt vấn đề bằng ngôn ngữ hành động | Không bỏ qua lỗi khi đọc dữ liệu thanh toán |
| Severity / type | Cho biết mức độ và loại vấn đề | Major / Reliability |
| Location | Đưa người đọc đến đúng vị trí | `PaymentReader.java:84` |
| Evidence | Cho thấy detector đã nhận diện điều gì | Kết quả lỗi bị bắt nhưng không được xử lý |
| Rationale | Giải thích rủi ro | Giao dịch có thể tiếp tục với dữ liệu chưa hợp lệ |
| Expected behavior | Mô tả hành vi cần bảo đảm | Lỗi phải được truyền lên hoặc chuyển thành kết quả nghiệp vụ rõ ràng |
| Fix guidance | Các bước sửa | Xử lý lỗi, giữ ngữ cảnh và thêm test cho nhánh thất bại |
| Rule link | Mở tài liệu rule cụ thể | Trang rule với đúng version và anchor |
| Example link | Mở ví dụ tương ứng | Ví dụ Java về xử lý exception |
| Test guidance | Gợi ý xác minh | Test thành công, timeout và provider error |
| Status / owner | Theo dõi tiến độ | Open, confirmed, fixed, accepted; owner của finding nếu có |

Không phải công cụ nào cũng hỗ trợ mọi trường. Nếu detector không cung cấp bằng chứng hoặc vị trí đủ chính xác, giao diện cần nói rõ giới hạn thay vì tự tạo nội dung như thể đó là kết luận chắc chắn.

### Ví dụ cấu trúc dữ liệu finding

```yaml
finding:
  key: "PAYMENT-PR-184:JAVA-ERR-004:PaymentReader.java:84"
  rule:
    id: "JAVA-ERR-004"
    version: 3
    title: "Không bỏ qua lỗi khi đọc dữ liệu thanh toán"
    severity: major
  location:
    file: "src/main/java/com/example/PaymentReader.java"
    start_line: 84
    end_line: 87
  message: "Kết quả lỗi từ provider không được xử lý."
  rationale: "Luồng gọi có thể tiếp tục với trạng thái thanh toán chưa xác định."
  links:
    rule: "rules/java/JAVA-ERR-004#rationale"
    example: "rules/java/JAVA-ERR-004#examples"
    remediation: "rules/java/JAVA-ERR-004#remediation"
  evidence:
    commit: "<commit-sha>"
    analyzer: "<analyzer-version>"
```

Đây là schema minh họa, không phải format chuẩn của scanner. Các liên kết trong ví dụ là đường dẫn tài liệu tương đối giả định. Trong hệ thống thực tế, thay bằng URL hoặc deep link do cổng tài liệu của dự án quản lý.

## 4. Viết mô tả rule bằng ngôn ngữ của người thực hiện

Mô tả rule cần rõ ràng, ngắn gọn và gắn với hành vi có thể quan sát. Một mô tả hữu ích thường có bốn phần:

- **Yêu cầu:** điều gì nên hoặc không nên làm.
- **Lý do:** rủi ro hoặc chi phí nào được giảm.
- **Điều kiện áp dụng:** trường hợp nào rule phát hiện và giới hạn nào cần biết.
- **Hành động tiếp theo:** sửa, kiểm tra hoặc tham khảo ví dụ nào.

Tránh mô tả chỉ lặp lại tên rule, ví dụ “Code smell detected” hoặc “Complexity too high”. Người nhận cần biết complexity nằm ở đâu, vì sao khó bảo trì và nên xem xét tách trách nhiệm hoặc giảm nhánh nào.

### Ví dụ mô tả kém và tốt hơn

**Mô tả kém:**

> Avoid empty catch blocks.

Mô tả này nói điều cấm nhưng không giải thích hậu quả hoặc cách xử lý.

**Mô tả tốt hơn:**

> Không để khối `catch` bỏ qua exception. Nếu lỗi được bỏ qua, luồng gọi có thể tiếp tục như thể thao tác đã thành công, làm mất thông tin để retry hoặc điều tra. Hãy xử lý lỗi tại nơi có thể đưa ra quyết định, bổ sung ngữ cảnh và truyền lỗi lên nếu caller cần chịu trách nhiệm. Xem ví dụ xử lý lỗi có kiểm soát và test cho nhánh thất bại.

Mô tả tốt hơn giúp lập trình viên hiểu vì sao phải sửa và tránh một cách sửa hình thức như thêm log rồi tiếp tục với trạng thái không hợp lệ.

## 5. Liên kết trực tiếp tới rule và đúng phiên bản

Một liên kết hữu ích phải mở đúng rule được áp dụng trong lần phân tích. Điều này quan trọng vì rule có thể thay đổi theo phiên bản analyzer, quality profile hoặc cấu hình dự án.

### Các nguyên tắc cho rule links

- Dùng rule ID ổn định làm định danh chính; tên hiển thị có thể được biên tập lại.
- Liên kết đến trang chi tiết của đúng rule, không chỉ trang chủ công cụ.
- Nếu rule có nhiều phần, dùng anchor đến rationale, examples, remediation hoặc parameters.
- Lưu version của rule/analyzer hoặc release tài liệu tương ứng với finding.
- Nếu URL thay đổi, dùng redirect hoặc canonical mapping để link cũ tiếp tục hoạt động.
- Nếu tài liệu chỉ có ở nội bộ, kiểm tra quyền truy cập và hiển thị cách yêu cầu quyền khi người đọc không mở được.
- Tránh link tới kết quả tìm kiếm chung, vì kết quả có thể thay đổi và đưa người đọc đến tài liệu không liên quan.

Ví dụ cấu trúc URL có thể dùng:

```text
https://quality-docs.example/rules/JAVA-ERR-004
https://quality-docs.example/rules/JAVA-ERR-004#examples
https://quality-docs.example/rules/JAVA-ERR-004#remediation
```

Domain `example` chỉ minh họa cấu trúc. Hãy dùng domain tài liệu thật của tổ chức hoặc URL do analyzer cung cấp; không tạo URL giả trong finding thực tế.

### Khi rule thay đổi

Nếu một rule được sửa về logic, severity hoặc điều kiện phát hiện, tài liệu nên cho biết version và ngày hiệu lực. Finding lịch sử cần có thể mở tài liệu tương ứng với rule đã chạy, hoặc ít nhất cho biết rule đã thay đổi và liên kết tới phiên bản hiện hành. Không nên để một finding cũ tự động trỏ đến hướng dẫn mới có nội dung khác mà không thông báo.

## 6. Cung cấp ví dụ trước/sau có thể áp dụng

Ví dụ là phần giúp lập trình viên chuyển mô tả thành hành động. Ví dụ nên ngắn, đúng ngữ cảnh, có giải thích và không chứa quá nhiều chi tiết không liên quan.

Một bộ ví dụ hữu ích có thể gồm:

1. **Non-compliant example:** mã vi phạm rule và chú thích đúng điểm gây vấn đề.
2. **Compliant example:** cách sửa được khuyến nghị.
3. **Why it matters:** giải thích hành vi hoặc rủi ro được thay đổi.
4. **When not to apply:** ngoại lệ hợp lệ hoặc giới hạn của rule.
5. **Test:** cách xác minh hành vi sau sửa.

### Ví dụ: xử lý exception trong Java

Mã có vấn đề:

```java
public Payment loadPayment(String id) {
    try {
        return repository.findById(id);
    } catch (RepositoryException ignored) {
        return null;
    }
}
```

Vấn đề là lỗi truy cập dữ liệu bị chuyển thành `null`, khiến caller khó phân biệt không tìm thấy payment với lỗi repository. Caller có thể tiếp tục xử lý một trạng thái chưa xác định.

Một hướng sửa có thể là:

```java
public Payment loadPayment(String id) {
    try {
        return repository.findById(id);
    } catch (RepositoryException ex) {
        throw new PaymentLookupException(
            "Unable to load payment " + id,
            ex
        );
    }
}
```

Ví dụ này giữ nguyên nguyên nhân gốc và cung cấp exception có ngữ cảnh. Trong một ứng dụng cụ thể, lựa chọn có thể là trả về kiểu kết quả (result type), retry với giới hạn hoặc chuyển lỗi thành response phù hợp. Điều quan trọng là phân biệt rõ “không tìm thấy” với “không thể đọc do lỗi”. Không phải mọi exception đều nên được ném lên cùng một tầng; xử lý ở nơi có đủ ngữ cảnh và trách nhiệm.

### Gắn ví dụ với test

Sau sửa, test nên xác nhận:

- Khi repository trả payment hợp lệ, phương thức trả đúng payment.
- Khi không tìm thấy payment, hành vi theo hợp đồng được giữ rõ ràng.
- Khi repository gặp lỗi, lỗi không bị biến thành kết quả “không có dữ liệu” một cách âm thầm.
- Nguyên nhân gốc vẫn có thể được truy nguyên nếu exception được bọc.

Liên kết ví dụ nên mở ngay phần code và test tương ứng, không bắt người đọc kéo qua một bài hướng dẫn dài để tìm.

## 7. Hướng dẫn khắc phục cần đưa ra các bước cụ thể

Một remediation guide không nên chỉ nói “refactor this method” hoặc “increase coverage”. Nó cần chỉ ra cách bắt đầu, cách chọn giải pháp và cách xác minh kết quả.

Một cấu trúc tốt:

1. **Xác nhận finding:** kiểm tra vị trí, rule, đoạn mã và điều kiện phát hiện.
2. **Hiểu ngữ cảnh:** xem caller, hợp đồng, side effect và các test liên quan.
3. **Chọn hướng sửa:** đưa ra một hoặc vài lựa chọn hợp lệ, giải thích trade-off.
4. **Thực hiện thay đổi:** mô tả bước nhỏ, tránh sửa rộng ngoài phạm vi.
5. **Bổ sung kiểm thử:** nêu các nhánh, trường hợp biên hoặc hành vi cần bảo vệ.
6. **Xác minh:** chạy test, lint/scanner và xem finding có được xác nhận fixed không.
7. **Đọc thêm:** liên kết tới tài liệu framework, API hoặc quyết định kiến trúc liên quan.

### Hướng dẫn phải phù hợp với loại finding

| Loại finding | Nội dung hướng dẫn nên có | Bằng chứng sau sửa |
|---|---|---|
| Bug / reliability | Điều kiện tái hiện, nguyên nhân, hành vi đúng, regression test | Test thất bại trước sửa và đạt sau sửa; finding được xác nhận fixed |
| Security | Luồng dữ liệu, ranh giới tin cậy, cách xác thực/encode/authorize phù hợp | Test âm/dương, security scan hoặc review chuyên trách |
| Coverage | Nhánh chưa được test, hành vi cần assert và test phù hợp | Coverage report đúng commit cùng assertion có ý nghĩa |
| Duplication | Các khối trùng, kiểm tra cùng ý nghĩa hay chỉ giống cú pháp, lựa chọn abstraction | Duplication có ý nghĩa giảm và không tăng coupling không cần thiết |
| Complexity | Nhánh/trách nhiệm gây khó hiểu, cách tách theo ý nghĩa, giữ hợp đồng | Test hành vi, complexity theo hàm và review khả năng đọc |
| Architecture | Quy tắc phụ thuộc, module boundary và hướng phụ thuộc được phép | Architecture test hoặc dependency graph sau sửa |
| Dependency | Phiên bản bị ảnh hưởng, compatibility, migration và release notes | Scan mới, test tương thích và artifact đúng phiên bản |

Không nên đưa cùng một câu “fix the issue and rerun scan” cho mọi loại finding. Người đọc cần hiểu bước sửa cụ thể và bằng chứng nào xác nhận công việc hoàn tất.

## 8. Ví dụ hướng dẫn theo metric

### Coverage thấp

Feedback nên chỉ ra file/hàm và nhánh chưa được thực thi, phân biệt line coverage với branch coverage, rồi gợi ý test theo hành vi. Không nên khuyến khích thêm assertion vô nghĩa chỉ để chạy qua dòng mã.

Ví dụ thông báo:

> Nhánh xử lý `providerTimeout` chưa được kiểm thử. Bổ sung test khi provider timeout để xác nhận trạng thái giao dịch không bị đánh dấu thành công. Xem [ví dụ test timeout] và [hướng dẫn kiểm thử lỗi provider]. Sau khi sửa, kiểm tra JaCoCo report được tạo từ đúng commit.

### Duplication

Feedback cần liên kết tới các vị trí trùng và hướng dẫn đánh giá ngữ nghĩa trước khi tạo abstraction. Hai đoạn giống nhau về cú pháp có thể thuộc hai chính sách khác nhau. Hướng dẫn nên nhắc người đọc kiểm tra owner, lý do thay đổi và hợp đồng.

Ví dụ thông báo:

> Hai đoạn kiểm tra giới hạn giao dịch có cấu trúc tương tự. Xác minh chúng có cùng chính sách và cùng owner trước khi gom. Nếu khác quy tắc nghiệp vụ, giữ riêng và ghi lý do. Xem [rule về duplication] và [ví dụ chọn abstraction].

### Complexity cao

Feedback nên trỏ đến hàm và các nhánh làm tăng độ phức tạp, giải thích vì sao khó test hoặc review. Gợi ý chia hàm theo trách nhiệm nghiệp vụ, tránh chỉ chuyển các nhánh sang helper mà không giảm độ phức tạp tổng thể.

Ví dụ thông báo:

> `calculateSettlement` đang xử lý validation, chọn phương thức thanh toán và cập nhật trạng thái trong cùng một hàm. Xem xét tách theo trách nhiệm và giữ nguyên thứ tự side effect. Bổ sung test cho các trạng thái trước/sau khi settlement. Xem [ví dụ refactor theo trách nhiệm].

## 9. Hiển thị feedback đúng nơi lập trình viên làm việc

Nội dung có ích cần xuất hiện trong ngữ cảnh mà người nhận có thể hành động. Các bề mặt phổ biến gồm IDE, pull request, CI report, dashboard và hệ thống quản lý công việc.

### Trong IDE hoặc local analysis

- Hiển thị rule ID, thông điệp ngắn và severity ngay tại vị trí mã.
- Cho phép mở rule details, rationale và example bằng một thao tác.
- Hiển thị quick fix nếu analyzer có thể tạo sửa đổi an toàn.
- Cho biết quick fix sẽ thay đổi gì và khi nào cần review thủ công.
- Cung cấp đường dẫn tới hướng dẫn riêng của dự án khi rule cần quyết định theo kiến trúc nội bộ.

IDE feedback nên nhanh và đủ ngắn để không cản trở luồng viết mã. Nội dung chi tiết có thể mở trong panel hoặc trình duyệt.

### Trong Pull Request

- Đặt comment tại dòng hoặc đoạn liên quan nếu vị trí mapping đủ chính xác.
- Tóm tắt rule, rationale và hành động đề xuất.
- Liên kết trực tiếp tới rule, ví dụ và remediation section.
- Cho biết finding thuộc mã mới hay legacy.
- Hiển thị trạng thái check và kết quả scan gắn với commit hiện tại.
- Tránh đăng lại comment giống nhau ở mọi lần chạy nếu finding chưa thay đổi.

PR comment nên giải thích vì sao reviewer cần chú ý, không chỉ lặp lại tên scanner. Nếu finding đã được xác nhận fixed hoặc vị trí thay đổi, cập nhật thread hoặc liên kết trạng thái thay vì tạo nhiều comment trùng.

### Trong CI report và dashboard

- Cho phép lọc theo rule, severity, module, owner và trạng thái.
- Mở từ số liệu tổng hợp đến finding cụ thể.
- Giữ liên kết đến commit, baseline, inspection run và version rule.
- Phân biệt finding mới, finding legacy, false positive và exception.
- Có hướng dẫn xử lý khi report thiếu hoặc scanner lỗi.

Dashboard nên giúp nhóm phát hiện xu hướng; không nên buộc lập trình viên phải mở nhiều trang để tìm đúng một hướng dẫn sửa.

## 10. Deep link và liên kết ngữ cảnh

Liên kết có giá trị khi giữ được ngữ cảnh từ finding đến tài liệu. Một deep link nên mở đúng rule/version/section và, nếu cần, mang theo thông tin ngôn ngữ hoặc framework.

Ví dụ cấu trúc:

```text
/rules/JAVA-ERR-004?version=3#remediation
/rules/JAVA-ERR-004?version=3#examples
/guides/java/exception-handling#preserve-cause
/projects/payments/quality/findings/<finding-key>
```

Các đường dẫn trên chỉ là mẫu, không phải endpoint thật. Khi thiết kế hệ thống:

- Dùng canonical rule ID và version thay vì tên tiêu đề dễ đổi.
- Dùng anchor ổn định cho từng section.
- Tránh URL chứa token hoặc dữ liệu nhạy cảm.
- Không đưa source code riêng tư vào query string.
- Kiểm tra quyền truy cập trước khi mở tài liệu nội bộ.
- Có redirect khi chuyển nơi lưu tài liệu.
- Đo tỷ lệ link hỏng hoặc trang không tồn tại.
- Nếu không có tài liệu chi tiết, hiển thị fallback giải thích và contact/owner phù hợp.

### Link ngoài và link nội bộ

Link ngoài nên trỏ đến tài liệu chính thức, version tương thích với dependency đang dùng. Link nội bộ nên trỏ đến coding standard, ADR, ví dụ đã được review hoặc hướng dẫn vận hành của tổ chức. Không dùng blog ngẫu nhiên làm nguồn chính cho quy tắc bắt buộc nếu có tài liệu chuẩn của ngôn ngữ hoặc framework.

## 11. Quick fix và hướng dẫn không tự động hóa được

Một số rule có thể cung cấp quick fix an toàn, ví dụ xóa import không dùng hoặc thay cú pháp deprecated bằng API tương đương trong ngữ cảnh rõ. Những rule khác đòi hỏi hiểu nghiệp vụ, quyền truy cập, transaction hoặc ranh giới module; không nên tự động sửa chỉ để làm finding biến mất.

Trước khi cung cấp quick fix, cần xác định:

- Sửa đổi có bảo toàn semantics trong mọi ngữ cảnh hỗ trợ không?
- Có thể làm thay đổi thứ tự đánh giá, exception hoặc side effect không?
- Có yêu cầu cập nhật import, dependency hoặc cấu hình không?
- Có test đủ để xác nhận không?
- Có thể preview diff và hoàn tác không?

Nếu không chắc chắn, cung cấp hướng dẫn và ví dụ để lập trình viên tự quyết định. Quick fix cần được review như mọi thay đổi mã khác; trạng thái finding chỉ chuyển sang fixed sau khi phân tích lại xác nhận.

## 12. Xử lý khi ví dụ hoặc hướng dẫn không khớp codebase

Tài liệu chung không thể bao phủ mọi kiến trúc và phiên bản framework. Một hướng dẫn có thể đúng về nguyên tắc nhưng không phù hợp với API version, coding convention hoặc wrapper nội bộ của dự án.

Khi gặp trường hợp đó:

1. Xác nhận rule có thực sự áp dụng trong ngữ cảnh hiện tại không.
2. Kiểm tra version của language, framework, analyzer và rule.
3. Đọc coding standard hoặc ADR liên quan.
4. Trao đổi với code owner nếu hướng sửa có thể ảnh hưởng hợp đồng hoặc kiến trúc.
5. Nếu tài liệu sai hoặc lỗi thời, đề xuất cập nhật kèm ví dụ tái hiện.
6. Nếu finding không áp dụng, dùng quy trình false positive/exception đúng phạm vi và lưu bằng chứng.

Không nên tự bỏ qua rule vì ví dụ không giống codebase. Cũng không nên ép áp dụng một mẫu code chung nếu nó vi phạm ranh giới kiến trúc hoặc chính sách nghiệp vụ của dự án.

## 13. Feedback cho false positive và exception

Developer feedback cần cho phép người nhận phản hồi về độ chính xác của finding. Các trạng thái nên phân biệt:

- **Confirmed:** finding phản ánh vấn đề thực tế.
- **Fixed:** đã sửa và lần phân tích mới xác nhận không còn vi phạm.
- **False positive:** detector báo nhưng điều kiện rule không áp dụng; cần ghi lý do và bằng chứng.
- **Accepted risk / exception:** vấn đề có thật nhưng được chấp nhận có thẩm quyền trong phạm vi/thời hạn cụ thể.
- **Won't fix:** quyết định không sửa theo chính sách hoặc trade-off đã review; cần owner và lý do.

Không dùng `False positive` để biểu thị “khó sửa”, “không có thời gian” hoặc “không đồng ý với severity”. Nếu vấn đề có thật nhưng cần trì hoãn, dùng trạng thái backlog/accepted risk theo quy trình. Nếu severity không phù hợp, đề xuất review phân loại với bằng chứng.

Khi một finding được đánh dấu false positive, lưu rule ID, vị trí, ngữ cảnh, lý do và người xác nhận. Nếu cần suppression, giới hạn ở finding hoặc phạm vi nhỏ nhất có thể, có thời hạn xem lại khi phù hợp. Không tắt rule toàn cục để xử lý một trường hợp.

## 14. Quản lý chất lượng của chính tài liệu feedback

Tài liệu rule và remediation cũng cần được duy trì như một sản phẩm. Nếu ví dụ lỗi thời, liên kết hỏng hoặc hướng dẫn không tương thích, developer sẽ mất niềm tin và tìm cách bỏ qua feedback.

Các kiểm tra nên có:

- Mỗi rule đang bật có rule ID và trang giải thích.
- Trang rule có rationale, điều kiện áp dụng, ví dụ và hướng dẫn sửa.
- Code examples được biên dịch hoặc kiểm tra theo version đã nêu nếu có thể.
- Link ngoài trỏ đúng phiên bản tài liệu chính thức.
- Deep link/anchor không bị hỏng khi đổi cấu trúc trang.
- Hướng dẫn nêu rõ giới hạn và ngoại lệ hợp lệ.
- Nội dung nhạy cảm được review bởi owner phù hợp, ví dụ security owner cho rule bảo mật.
- Tài liệu được cập nhật khi rule/analyzer thay đổi.

### Chỉ số đánh giá feedback

Không nên chỉ đo số lần click. Có thể theo dõi kết hợp:

| Tín hiệu | Ý nghĩa | Cách diễn giải thận trọng |
|---|---|---|
| Link open rate | Người dùng có mở tài liệu không | Click thấp có thể do nội dung inline đã đủ hoặc link khó thấy |
| Time to resolution | Thời gian từ finding đến xử lý | Cần phân biệt thời gian chờ, độ phức tạp và mức ưu tiên |
| Reopen/recurrence rate | Finding tương tự quay lại hay bị mở lại | Có thể do test thiếu, rule thay đổi hoặc fingerprint khác |
| False-positive feedback | Mức độ detector không phù hợp với ngữ cảnh | Cần review mẫu và bằng chứng, không chỉ đếm số báo cáo |
| Fix acceptance | Hướng dẫn có được áp dụng và review chấp nhận không | Không nên biến thành KPI cá nhân |
| Documentation freshness | Rule/version/link có còn tương thích không | Có thể kiểm tra tự động link và metadata version |

Sử dụng dữ liệu ở mức nhóm hoặc rule để cải thiện detector và tài liệu. Tránh xếp hạng lập trình viên theo số lần click, số finding đóng hoặc tốc độ xử lý vì các chỉ số đó không phản ánh đầy đủ độ khó và chất lượng thay đổi.

## 15. Mẫu trình bày developer feedback

Một comment PR ngắn có thể theo mẫu:

```text
[JAVA-ERR-004] Không bỏ qua lỗi khi đọc dữ liệu thanh toán

Vấn đề:
Exception từ repository bị chuyển thành null. Caller không thể phân biệt
không tìm thấy dữ liệu với lỗi truy cập dữ liệu.

Vì sao cần sửa:
Luồng thanh toán có thể tiếp tục với trạng thái chưa xác định và làm mất
nguyên nhân gốc để điều tra.

Hướng xử lý:
Giữ nguyên cause, chuyển lỗi thành kết quả/exception có ngữ nghĩa rõ và
kiểm tra cách caller xử lý nhánh thất bại.

Kiểm thử:
Thêm test cho kết quả hợp lệ, không tìm thấy và repository failure.

Tài liệu:
- Rule: <rule-link>#rationale
- Ví dụ: <rule-link>#examples
- Khắc phục: <rule-link>#remediation
```

Placeholder `<rule-link>` cần được thay bằng deep link thật do hệ thống cung cấp. Comment nên gắn đúng finding key và vị trí dòng; nếu vị trí không còn hợp lệ sau diff update, giao diện cần cập nhật hoặc chuyển thành summary thay vì gắn vào dòng sai.

### Mẫu thông báo ngắn trong IDE

```text
JAVA-ERR-004 · Major
Không bỏ qua exception từ repository.
Lỗi đang bị chuyển thành null, khiến caller không phân biệt được lỗi
truy cập với trường hợp không có dữ liệu.

[Rule details] [Examples] [How to fix]
```

IDE có thể dùng các nút hoặc menu mở từng liên kết; nội dung quan trọng vẫn phải hiện trực tiếp để người dùng không cần rời editor mới hiểu finding.

## 16. Những lỗi thường gặp khi thiết kế developer feedback

1. **Chỉ hiển thị rule ID:** người nhận phải tự tìm kiếm và có thể mở nhầm tài liệu.
2. **Thông điệp lặp lại tên rule:** không giải thích rủi ro hoặc hành động.
3. **Không có ví dụ đúng/sai:** lập trình viên khó chuyển nguyên tắc thành code.
4. **Hướng dẫn quá chung:** “refactor”, “fix issue” hoặc “increase tests” không chỉ ra bước cụ thể.
5. **Link đến trang chủ hoặc kết quả tìm kiếm:** không mở đúng rule và section.
6. **Không version hóa tài liệu:** finding cũ có thể trỏ đến hướng dẫn khác với rule đã chạy.
7. **Ví dụ không tương thích framework:** người đọc sao chép code nhưng gặp API lỗi thời hoặc sai semantics.
8. **Quick fix không an toàn:** thay đổi code nhưng không bảo toàn hành vi.
9. **Comment PR trùng lặp:** mỗi lần CI chạy lại tạo nhiều comment cho cùng finding.
10. **Không giải thích false positive/exception:** người dùng tắt rule hoặc bỏ qua cảnh báo không có kiểm soát.
11. **Đo hiệu quả bằng click hoặc tốc độ cá nhân:** tạo động lực sai và không cải thiện chất lượng tài liệu.

## 17. Checklist cho rule documentation và developer feedback

- [ ] Mỗi finding có rule ID ổn định, title và vị trí chính xác.
- [ ] Thông điệp mô tả điều được phát hiện bằng ngôn ngữ dễ hiểu.
- [ ] Rationale giải thích rủi ro hoặc chi phí mà rule kiểm soát.
- [ ] Điều kiện áp dụng và giới hạn detector được nêu rõ.
- [ ] Có ví dụ vi phạm và ví dụ phù hợp với ngôn ngữ/framework.
- [ ] Có remediation steps cụ thể và test/validation cần thực hiện.
- [ ] Link mở đúng rule, version và section; không phải trang tìm kiếm chung.
- [ ] Link nội bộ/ngoài có quyền truy cập và được kiểm tra định kỳ.
- [ ] Quick fix chỉ xuất hiện khi có thể bảo toàn semantics và preview diff.
- [ ] Feedback phân biệt finding mới, legacy, fixed, false positive và exception.
- [ ] Comment IDE/PR không trùng lặp và gắn đúng commit/finding.
- [ ] Tài liệu được review khi rule, analyzer hoặc framework version thay đổi.
- [ ] Có cách phản hồi khi hướng dẫn lỗi thời hoặc không phù hợp codebase.

## 18. Nguyên tắc thực hành

- Gắn mỗi finding với rule ID, rationale, vị trí, bằng chứng và hướng dẫn phù hợp.
- Tách nội dung quy tắc, ví dụ và remediation để người đọc mở đúng phần cần thiết.
- Viết thông điệp tập trung vào hành vi và rủi ro, không chỉ lặp tên rule.
- Cung cấp ví dụ trước/sau có giải thích, giới hạn và test tương ứng.
- Dùng deep link ổn định, có version và anchor; kiểm tra redirect và quyền truy cập.
- Đặt feedback trong IDE, PR và CI ở nơi lập trình viên có thể hành động.
- Chỉ cung cấp quick fix khi có thể bảo toàn hành vi; luôn cho phép review diff.
- Phân biệt false positive với accepted risk và quyết định won't fix.
- Duy trì tài liệu cùng vòng đời của rule/analyzer và kiểm tra link định kỳ.
- Đánh giá feedback bằng khả năng hiểu, sửa đúng và giảm tái diễn; không dùng click hoặc số finding đóng làm KPI cá nhân.

Developer feedback là cầu nối giữa kết quả phân tích và hành động cải thiện mã. Khi finding liên kết đến đúng quy tắc, giải thích được lý do, minh họa bằng ví dụ phù hợp và đưa ra các bước khắc phục có thể kiểm chứng, lập trình viên có thể xử lý vấn đề ngay trong luồng làm việc. Duy trì link ổn định, version tài liệu và cơ chế phản hồi giúp hệ thống continuous inspection trở thành công cụ hướng dẫn có ích thay vì chỉ là nơi phát cảnh báo.
