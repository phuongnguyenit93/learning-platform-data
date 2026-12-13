# Đưa cảnh báo vào IDE mà vẫn giữ cấu hình tương thích CI

Developer thường phát hiện vấn đề nhanh nhất khi đang viết mã. Nếu một rule chỉ chạy trong CI, lập trình viên có thể phải chờ build và pull request (PR) hoàn tất mới biết một dòng code vi phạm quy tắc. Khi đó, họ phải chuyển ngữ cảnh, mở log, tìm vị trí và chạy lại pipeline sau khi sửa. Đưa cảnh báo vào IDE giúp phản hồi xuất hiện ngay cạnh đoạn mã, giảm vòng lặp sửa lỗi và giúp developer hiểu quy tắc trong lúc còn nhớ mục đích thay đổi.

Tuy nhiên, nếu IDE và CI dùng phiên bản analyzer, quality profile, tham số hoặc phạm vi source khác nhau, cùng một commit có thể cho hai kết quả khác nhau. Developer thấy IDE xanh nhưng CI đỏ, hoặc IDE liên tục báo lỗi mà CI không quan tâm. Vì vậy, mục tiêu không chỉ là cài plugin vào IDE; cần thiết kế cách chia sẻ cấu hình và giải thích rõ phần kiểm tra nào chạy cục bộ, phần nào chỉ chạy trong CI. Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, hướng dẫn đưa cảnh báo vào IDE mà vẫn giữ chính sách chất lượng nhất quán với pipeline.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích lợi ích và giới hạn của phản hồi chất lượng mã trong IDE.
- Phân biệt analyzer chạy cục bộ, chế độ đồng bộ cấu hình từ server và kiểm tra có thẩm quyền trong CI.
- Chia sẻ rule, quality profile, tham số và exclusion giữa IDE với CI.
- Quản lý phiên bản plugin, analyzer, JDK, framework và language level.
- Giữ nhất quán source scope, baseline và cách phân loại finding.
- Thiết kế phản hồi nhanh, rõ ràng và có thể hành động mà không làm IDE quá chậm.
- Quản lý suppression, false positive và ngoại lệ có audit.
- Điều tra khác biệt giữa kết quả IDE và CI.

## 2. Vì sao nên đưa cảnh báo vào IDE?

IDE là nơi developer đọc, viết, điều hướng và refactor mã. Khi analyzer tích hợp trực tiếp, kết quả có thể xuất hiện dưới dạng gạch chân, biểu tượng ở lề, cửa sổ Problems/Inspections hoặc thông báo tại dòng code.

Lợi ích chính:

- **Phản hồi sớm:** phát hiện lỗi cú pháp, code smell hoặc một số rủi ro trước khi commit.
- **Đúng ngữ cảnh:** finding xuất hiện tại dòng và biểu thức đang được sửa.
- **Giảm vòng lặp CI:** lỗi đơn giản có thể được xử lý trước khi push.
- **Học quy tắc:** developer hiểu vì sao một mẫu code không phù hợp và cách sửa.
- **Hỗ trợ refactor:** analyzer có thể cảnh báo khi thay đổi làm phát sinh vi phạm hoặc complexity.
- **Tăng khả năng tự phục vụ:** developer có thể xem rule description và tài liệu mà không cần chờ reviewer giải thích.

IDE feedback hiệu quả khi cảnh báo đủ chính xác, có giải thích và không làm gián đoạn công việc quá mức. Nếu một rule tạo quá nhiều false positive hoặc liên tục chạy lại gây chậm, developer sẽ tắt plugin hoặc bỏ qua thông báo. Vì vậy, chất lượng phản hồi và cách vận hành quan trọng không kém số lượng rule được bật.

## 3. Ba lớp kiểm tra cần phân biệt

Một quy trình có thể có ba lớp phản hồi:

| Lớp | Nơi chạy | Mục tiêu | Ví dụ |
|---|---|---|---|
| **IDE feedback** | Máy developer, trong lúc viết hoặc lưu file. | Phản hồi nhanh trên phần mã đang mở hoặc thay đổi. | Lint, naming, nullability, một số static rules. |
| **Local validation** | Máy developer, trước commit hoặc trước push. | Chạy tập kiểm tra rộng hơn với build/test cục bộ. | Formatter, unit tests, compiler checks, local scanner. |
| **CI validation** | Runner dùng cấu hình được quản lý tập trung. | Đánh giá đầy đủ và thực thi quality gate trước merge. | Build sạch, test, static analysis, coverage, quality gate. |

IDE và local validation giúp phát hiện sớm; CI cung cấp kết quả có thẩm quyền cho PR theo chính sách repository. Không phải mọi bước CI đều cần chạy trong IDE. Ví dụ, full integration tests, scanner cần toàn bộ bytecode hoặc kiểm tra phụ thuộc dịch vụ ngoài có thể quá nặng để chạy mỗi khi gõ một ký tự.

### Tương thích không có nghĩa mọi nơi phải chạy cùng số lượng rule

IDE có thể chạy một tập rule nhanh hơn, trong khi CI chạy đầy đủ profile. Điều cần nhất quán là định nghĩa rule, cấu hình, phạm vi và cách diễn giải kết quả đối với các kiểm tra được chia sẻ. Nếu một rule chỉ chạy trong CI, cần công bố rõ để developer không hiểu nhầm rằng IDE đã kiểm tra mọi điều kiện.

## 4. Các mô hình đồng bộ cấu hình

Có một số cách phổ biến để giữ IDE và CI gần nhau.

### Cấu hình được quản lý tập trung (connected mode)

IDE plugin kết nối với nền tảng phân tích hoặc server của tổ chức để nhận rule/profile, tham số và thông tin project. Tùy sản phẩm, chế độ này có thể đồng bộ quality profile, issue state, exclusions hoặc các thiết lập liên quan.

Ưu điểm:

- Giảm cấu hình thủ công trên từng máy.
- Developer nhận được rule tương ứng với project và ngôn ngữ.
- Khi profile được cập nhật, IDE có thể nhận thay đổi theo cơ chế đồng bộ của sản phẩm.
- Có thể giảm khác biệt giữa local và CI nếu server và scanner dùng cùng policy.

Điểm cần xác minh:

- Connected mode đồng bộ những cấu hình nào và không đồng bộ những gì?
- Phiên bản plugin nào tương thích với server/analyzer?
- Rule parameters và exclusions có được đồng bộ đầy đủ không?
- Local analyzer có dùng cùng engine/version với CI không?
- Khi offline hoặc mất kết nối, IDE dùng cache hay cấu hình cục bộ nào?

Không nên giả định connected mode làm hai môi trường giống hệt nhau. Hãy kiểm tra tài liệu sản phẩm và chạy thử trên một repository đại diện.

### Cấu hình dưới dạng mã (configuration as code)

Nhóm lưu rule config, formatter config, lint config và exclusion trong repository. IDE plugin và CI cùng đọc những file này hoặc các file được sinh từ một nguồn chuẩn.

Ưu điểm:

- Thay đổi cấu hình được review qua PR và có lịch sử Git.
- Developer mới có thể nhận cấu hình khi clone repository.
- CI và local có thể chạy cùng lệnh hoặc cùng tool configuration.
- Dễ kiểm tra tác động của việc bật/tắt rule.

Giới hạn:

- Không phải mọi analyzer hỗ trợ lưu toàn bộ quality profile trong file.
- Một số rule hoặc tham số vẫn được quản lý ở server.
- Plugin IDE có thể hỗ trợ subset rule khác với CLI/CI.
- Cần quy trình cập nhật version và migration cấu hình.

### Kết hợp server-managed và repository-managed

Một mô hình thực tế là quản lý policy và profile chuẩn ở server, còn repository giữ các thiết lập gắn với dự án như language level, source roots, formatter và một số tham số. IDE kết nối để nhận policy; CI gọi scanner với project key và profile đã được phê duyệt.

Trong mô hình này cần chỉ rõ nguồn có thẩm quyền cho từng trường. Ví dụ, quality profile có thể do server quản lý, nhưng Java toolchain và dependency versions lấy từ Gradle/Maven. Tránh để hai nơi cùng quản lý một tham số nhưng không có quy tắc ưu tiên.

## 5. Chọn rule phù hợp để chạy trong IDE

Không nên bật mọi rule ở chế độ chạy liên tục. Hãy phân loại theo thời gian phản hồi, độ chính xác và yêu cầu dữ liệu.

| Nhóm rule | Phù hợp trong IDE? | Lý do |
|---|---|---|
| **Syntax/compiler errors** | Rất phù hợp | Cần phản hồi tức thì và thường đã có sẵn trong language server/compiler. |
| **Formatting/style** | Rất phù hợp | Chạy nhanh, dễ sửa và có thể tự động hóa. |
| **Naming/import/simple AST rules** | Phù hợp | Thường chỉ cần source hiện tại. |
| **Nullability/type checks** | Phù hợp nếu IDE có đủ project model | Cần type resolution và cấu hình tương thích. |
| **Security/data-flow rules** | Tùy analyzer và phạm vi | Một số rule có thể chạy cục bộ; rule cần toàn bộ project hoặc interprocedural analysis có thể nặng. |
| **Architecture/dependency rules** | Thường chạy theo yêu cầu hoặc CI | Có thể cần dependency graph toàn project. |
| **Coverage/duplication toàn dự án** | Thường không chạy liên tục khi gõ | Cần test execution hoặc scan phạm vi rộng. |
| **Full quality gate** | Chủ yếu ở CI | Cần đủ report, baseline và policy cho revision. |

### Chọn theo độ tin cậy và khả năng hành động

Ưu tiên rule có:

- Tỷ lệ false positive thấp trong codebase của nhóm.
- Vị trí finding rõ ràng.
- Hướng sửa cụ thể.
- Thời gian chạy đủ nhanh.
- Điều kiện kích hoạt ổn định khi file đang được chỉnh sửa.

Rule còn mới hoặc phụ thuộc ngữ cảnh phức tạp có thể hiển thị ở chế độ advisory trước khi trở thành required check trong CI. Việc giảm mức hiển thị không được dùng để bỏ qua rủi ro bảo mật nghiêm trọng; các vấn đề đó cần quy trình xác minh và escalation phù hợp.

## 6. Đồng bộ quality profile và rule parameters

Quality profile xác định rule nào được bật và cách rule được cấu hình. Để IDE và CI tương thích, cần xác định:

- Profile nào áp dụng cho repository, ngôn ngữ và module.
- Rule ID và phiên bản analyzer tương ứng.
- Severity/category và cách tổ chức phân loại finding.
- Tham số rule như threshold, pattern, package hoặc API.
- Exclusions cho generated code, vendor, test và thư mục đặc biệt.
- Cách xử lý rule deprecated, renamed hoặc thay đổi hành vi.
- Nguồn có thẩm quyền và người phê duyệt thay đổi profile.

### Không dựa vào tên rule đơn thuần

Hai phiên bản analyzer có thể dùng cùng tên rule nhưng thay đổi điều kiện kích hoạt hoặc độ chính xác. Một số sản phẩm có thể đổi rule ID, parameter hoặc severity mặc định. Khi nâng cấp plugin hoặc server, hãy kiểm tra release notes và chạy thử trên tập mã đại diện.

### Ví dụ mapping cấu hình

| Chính sách | IDE | CI |
|---|---|---|
| Rule ID | Plugin hiển thị cùng rule hoặc rule tương đương. | Scanner bật rule theo profile được phê duyệt. |
| Parameter | Đồng bộ từ server hoặc repository config. | Đọc cùng giá trị policy. |
| Severity | Hiển thị mức tương ứng hoặc mapping đã công bố. | Dùng severity/policy để đánh giá gate. |
| Exclusion | IDE bỏ qua cùng phạm vi nếu plugin hỗ trợ. | Scanner áp dụng exclusion chuẩn của project. |
| New-code baseline | Có thể phân tích file/diff cục bộ nếu plugin hỗ trợ. | CI xác định baseline theo PR/branch/version. |

Nếu IDE không hỗ trợ một tham số hoặc rule, ghi nhận khác biệt và chỉ ra CI là nơi đánh giá chính thức cho điều kiện đó.

## 7. Đồng bộ ngôn ngữ, JDK và project model

Analyzer cần hiểu đúng ngôn ngữ và môi trường của repository. Với Java, khác biệt JDK, source/release level, classpath hoặc generated sources có thể làm kết quả local và CI khác nhau.

Hãy thống nhất hoặc công bố rõ:

- Java language level và `--release`/source-target configuration.
- JDK/toolchain dùng để build.
- Runtime và target bytecode.
- Maven/Gradle version và build profiles.
- Dependency versions và lock/constraint strategy.
- Main/test source sets và generated source roots.
- Classpath/module-path khi analyzer cần semantic resolution.
- Framework/plugin version và annotation processor configuration.

IDE thường nhập project model từ Maven/Gradle. Nếu project chưa được sync hoặc IDE dùng JDK khác, analyzer có thể báo unresolved symbol, bỏ qua rule hoặc đưa ra finding khác CI. Khi có khác biệt, hãy sync project và so sánh build toolchain trước khi sửa rule.

## 8. Giữ nhất quán source scope và exclusions

IDE có thể phân tích file đang mở, module hiện tại hoặc toàn bộ project. CI có thể phân tích source scope rộng hơn. Cần định nghĩa rõ:

| Phạm vi | Câu hỏi cần thống nhất |
|---|---|
| **Production source** | File nào thuộc mã sản phẩm và phải tuân thủ profile? |
| **Test source** | Có profile riêng cho test không? Rule nào áp dụng cho test helper? |
| **Generated source** | Phân tích source được sinh, template hay cả hai? |
| **Vendor/third-party** | Có nằm trong quyền kiểm soát của nhóm không? |
| **Configuration/infrastructure** | YAML, Dockerfile, workflow hoặc IaC được kiểm tra bằng công cụ nào? |
| **Excluded paths** | Pattern loại trừ có giống nhau giữa IDE và CI không? |

Nếu IDE không nhận diện đúng generated source hoặc source set, cảnh báo có thể khác CI. Nếu exclusion chỉ được cấu hình trên máy cá nhân, CI có thể báo thêm finding. Exclusion cần được quản lý tập trung, có lý do và phạm vi hẹp; không nên thêm exclusion chỉ để làm IDE hết gạch chân.

## 9. Giữ nhất quán baseline và định nghĩa mã mới

Một số plugin IDE có thể phân tích file hiện tại hoặc diff cục bộ, nhưng không phải plugin nào cũng hỗ trợ cùng định nghĩa new code như CI.

Các baseline thường gặp:

- Nhánh tham chiếu hoặc nhánh đích PR.
- Phiên bản phát hành trước.
- Lần phân tích cụ thể.
- Khoảng thời gian gần đây.

Trong IDE, kết quả có thể chỉ phản ánh file đang mở hoặc thay đổi chưa commit. Trong CI, scanner có thể dùng merge base và PR metadata để xác định mã mới. Hai phạm vi này có thể khác nhau một cách hợp lệ.

Để tránh hiểu nhầm:

- Hiển thị rõ IDE đang phân tích file, module, diff hay toàn project.
- Dùng cùng quy ước baseline trong CI và dashboard.
- Không khẳng định IDE đã xác minh quality gate nếu plugin không thực hiện gate.
- Khi finding xuất hiện trong CI nhưng không có ở IDE, kiểm tra scope và baseline trước.
- Khi finding chỉ xuất hiện trong IDE, kiểm tra plugin rule set, local-only inspections và trạng thái project model.

## 10. Quản lý phiên bản plugin và analyzer

Phiên bản plugin IDE, engine phân tích, server và scanner CLI có thể không giống nhau. Sự khác biệt có thể làm thay đổi rule support, parser, type resolution và kết quả.

Một chính sách version nên ghi:

- Phiên bản IDE và plugin được hỗ trợ.
- Phiên bản server/analyzer và scanner CLI.
- Ma trận tương thích giữa plugin, server và language version.
- Phiên bản rule/profile hoặc revision cấu hình.
- Thời điểm nâng cấp và cách rollback nếu phát sinh false positive.
- Tập mã mẫu dùng để xác minh sau nâng cấp.

Không nhất thiết ép mọi developer cập nhật plugin cùng một ngày nếu tổ chức có nhiều IDE hoặc hệ điều hành. Tuy nhiên, cần có phiên bản tối thiểu được hỗ trợ và kế hoạch loại bỏ phiên bản quá cũ. Nếu plugin không thể pin engine version, ghi rõ giới hạn và dựa vào CI làm kết quả có thẩm quyền.

## 11. Tổ chức phản hồi trong IDE để developer dễ hành động

Một finding nên trả lời được ba câu hỏi: vấn đề là gì, vì sao quan trọng và cần làm gì tiếp theo.

Nội dung hữu ích thường gồm:

1. **Tên và mã rule:** giúp tra cứu và trao đổi thống nhất.
2. **Vị trí:** file, dòng và biểu thức liên quan.
3. **Giải thích:** điều kiện nào khiến rule kích hoạt.
4. **Tác động:** bug, security, reliability hay maintainability.
5. **Hướng sửa:** gợi ý cụ thể hoặc liên kết đến tài liệu.
6. **Mức áp dụng:** blocking trong CI, cần review hay advisory.

Ví dụ:

> **Possible null dereference – Rule `java:S2259`**
>
> Giá trị `customer` có thể là `null` trước khi gọi `getId()`. Hãy xác minh contract của repository và xử lý trường hợp không tìm thấy khách hàng trước khi truy cập. Xem rule description để biết các điều kiện mà analyzer sử dụng.

Ví dụ trên minh họa cấu trúc phản hồi; rule ID cần được xác minh theo analyzer và phiên bản thực tế. Comment không nên khẳng định chắc chắn một lỗi runtime nếu finding còn phụ thuộc đường gọi hoặc contract chưa được phân giải.

### Phân biệt mức độ và hành động

- **Blocking:** vi phạm có thể làm CI quality gate fail theo policy.
- **Review required:** cần người đánh giá ngữ cảnh trước khi quyết định.
- **Advisory:** gợi ý cải tiến, không tự làm CI fail.
- **Informational:** thông tin về cấu hình, metric hoặc trạng thái phân tích.

Các nhãn trên là mô hình vận hành tham khảo. Tên và cách thể hiện phụ thuộc IDE/analyzer. Quan trọng là developer biết cảnh báo nào cần sửa trước merge và cảnh báo nào là cơ hội cải tiến.

## 12. Giảm nhiễu và quản lý suppression

Nếu IDE hiển thị quá nhiều cảnh báo không liên quan, developer có xu hướng tắt toàn bộ inspection. Hãy giảm nhiễu có kiểm soát.

### Xử lý false positive

- Xác minh source, caller, type resolution và cấu hình.
- Kiểm tra analyzer có hỗ trợ framework/language version đang dùng không.
- So sánh với CI report và xem scanner log.
- Nếu rule sai có hệ thống, điều chỉnh profile hoặc báo owner công cụ.
- Ghi lại ví dụ tái hiện để kiểm tra sau khi nâng cấp analyzer.

### Suppression trong source

Một số analyzer hỗ trợ annotation hoặc comment suppression. Chỉ dùng khi:

- Finding đã được review và có lý do cụ thể.
- Phạm vi suppression nhỏ nhất có thể, ưu tiên statement hoặc method thay vì cả package.
- Có giải thích ngắn về lý do và rủi ro còn lại.
- Có owner hoặc liên kết đến issue nếu ngoại lệ có thời hạn.
- CI áp dụng cùng suppression semantics hoặc có policy xử lý tương ứng.

Không dùng suppression để làm mất cảnh báo khỏi IDE nhưng vẫn để CI báo lại mà không giải thích. Cũng không nên tắt rule toàn cục để xử lý một false positive đơn lẻ.

### Ví dụ suppression minh họa

```java
@SuppressWarnings("SomeAnalyzerRule")
void adaptLegacyPayload() {
    // Suppression is limited to this compatibility adapter.
    // Rationale: legacy contract; tracked in TECH-142.
}
```

Tên warning và cú pháp annotation phụ thuộc analyzer. Đây là ví dụ minh họa về phạm vi và rationale, không phải cú pháp dùng chung cho mọi công cụ.

## 13. Hiệu năng: phản hồi nhanh nhưng không bỏ qua kiểm tra quan trọng

IDE cần ưu tiên trải nghiệm tương tác. Một analyzer chạy toàn project sau mỗi lần gõ có thể làm CPU tăng, autocomplete chậm và developer mất tập trung.

Các cách cải thiện:

- Chạy incremental analysis trên file hoặc module bị thay đổi khi công cụ hỗ trợ.
- Chạy rule nhẹ khi gõ/lưu; rule nặng theo yêu cầu hoặc khi build.
- Cache dependency và project model có kiểm soát.
- Tránh phân tích generated/vendor code nếu chính sách cho phép loại trừ.
- Dùng debounce hoặc schedule để không chạy lại sau từng ký tự.
- Cấu hình scope theo module thay vì quét toàn repository liên tục.
- Đo thời gian phân tích và số lần chạy lại để xác định điểm nghẽn.

Không tối ưu bằng cách tắt rule bảo mật quan trọng mà không có đánh giá rủi ro. Rule nặng có thể được chuyển sang local on-demand hoặc CI, nhưng phải công bố rằng IDE không cung cấp phản hồi tức thì cho rule đó.

## 14. Offline mode và khác biệt môi trường

Developer có thể làm việc khi không kết nối server hoặc VPN. Hành vi offline tùy plugin:

- Có thể tiếp tục dùng profile/cache đã đồng bộ gần nhất.
- Có thể chỉ chạy local rules được đóng gói cùng plugin.
- Có thể không truy cập được rule description, issue state hoặc server-managed parameters.
- Có thể không biết profile đã thay đổi kể từ lần sync cuối.

Nên hiển thị thời điểm đồng bộ cuối và trạng thái kết nối nếu công cụ hỗ trợ. Khi trở lại online, developer cần sync project/profile và kiểm tra các thay đổi cấu hình. Không nên coi kết quả offline là bằng chứng cuối cùng cho required CI checks.

## 15. Tích hợp với commit và pre-commit

IDE feedback có thể được bổ sung bằng hook trước commit. Hook giúp chạy các kiểm tra nhanh và có thể dùng cùng lệnh formatter/linter với CI.

Ví dụ quy trình:

1. Developer viết code và nhận cảnh báo từ IDE.
2. Khi lưu hoặc trước commit, formatter/linter chạy trên file thay đổi.
3. Nếu hook fail, developer xem lỗi và sửa trước khi commit.
4. PR CI chạy lại các kiểm tra bắt buộc trên runner sạch.

Hook cục bộ có thể bị bỏ qua hoặc không được cài trên mọi máy. Vì vậy, hook hỗ trợ developer nhưng không thay thế required checks trong CI. Lệnh hook cần nhanh, ổn định và không phụ thuộc secret cá nhân nếu không cần thiết.

## 16. Điều tra khác biệt giữa IDE và CI

Khi IDE và CI cho kết quả khác nhau, không nên lập tức tắt rule hoặc kết luận một bên sai. Hãy so sánh các yếu tố theo thứ tự:

| Yếu tố | Câu hỏi kiểm tra |
|---|---|
| **Commit/revision** | IDE và CI có đang phân tích cùng source revision không? |
| **Analyzer/plugin version** | Engine và rule implementation có tương thích không? |
| **Quality profile** | Cùng profile, rule ID và parameter không? |
| **Language/JDK** | Java version, source level, compiler và runtime có giống không? |
| **Build model** | Maven/Gradle sync, dependency và classpath có đầy đủ không? |
| **Source scope** | Main/test/generated/vendor/excluded paths có giống không? |
| **Baseline** | IDE phân tích file/diff nào; CI dùng merge base hoặc new-code definition nào? |
| **Suppression** | Có suppression cục bộ hoặc server-side khác nhau không? |
| **Analysis mode** | IDE incremental/local-only hay CI full scan/semantic analysis? |
| **Report freshness** | CI report có thuộc commit mới nhất hay là kết quả cũ? |

### Quy trình điều tra

1. Ghi lại commit SHA, IDE/plugin version và CI run/analysis ID.
2. Mở rule ID và parameter của finding khác biệt.
3. Kiểm tra source scope, exclusions và project model.
4. Đồng bộ dependencies, language level và profile.
5. Chạy lại local analysis trên cùng commit nếu có thể.
6. So sánh log và report để xác định nguyên nhân.
7. Nếu cần thay policy, tạo PR cập nhật cấu hình hoặc yêu cầu owner profile phê duyệt.

Không nên sửa code chỉ để làm IDE xanh nếu CI đang phát hiện một vấn đề hợp lệ. Cũng không nên chấp nhận một finding chỉ vì nó xuất hiện trong IDE; hãy xác minh rule và bối cảnh.

## 17. Ví dụ triển khai cho dự án Java

Một nhóm Java dùng Gradle, IDE plugin cho static analysis và CI chạy build, test, scanner cùng quality gate.

Nhóm thống nhất:

- Java toolchain và `options.release` được khai báo trong Gradle.
- Dependency versions được quản lý trong build files/version catalog.
- Quality profile được quản lý tập trung; rule parameters quan trọng được ghi version.
- IDE plugin đồng bộ profile khi có kết nối và chạy subset rule nhanh trên file đang sửa.
- Formatter và một số lint rules dùng config trong repository.
- CI build từ commit SHA, tạo class files, chạy tests và full static analysis.
- CI kiểm tra coverage mã mới và các blocking findings theo baseline PR.
- IDE hiển thị advisory/blocking labels theo mapping đã công bố; quality gate chỉ được xác nhận bởi CI.

Khi developer thêm một lời gọi có thể gây null dereference, IDE hiển thị finding cùng vị trí và gợi ý kiểm tra contract. Developer sửa và chạy unit test. Trước khi merge, CI chạy lại analyzer trên classpath đầy đủ, xác nhận report thuộc đúng SHA và đánh giá quality gate. Nếu CI phát hiện thêm issue cần semantic analysis mà IDE chưa hỗ trợ, PR summary giải thích rằng rule đó chỉ được kiểm tra trong CI.

Mô hình này giữ phản hồi nhanh ở local, đồng thời cho reviewer biết phạm vi IDE đã kiểm tra và những điều kiện chỉ CI mới xác minh.

## 18. Quản trị thay đổi cấu hình

Thay đổi quality profile hoặc IDE integration có thể ảnh hưởng hàng trăm developer. Nên có quy trình thay đổi rõ:

1. Đề xuất rule hoặc parameter mới kèm lý do và ví dụ.
2. Chạy thử trên một số repository đại diện.
3. Đo false positive, thời gian chạy và tác động CI.
4. Thử đồng bộ với IDE/plugin version được hỗ trợ.
5. Thông báo thay đổi, ngày hiệu lực và cách xử lý finding mới.
6. Theo dõi phản hồi sau rollout và điều chỉnh nếu cần.
7. Lưu owner, profile revision và lịch sử thay đổi.

Khi nâng analyzer, hãy chạy cùng tập mã mẫu trước và sau để xác định rule thay đổi hành vi. Nếu profile có breaking change, cân nhắc giai đoạn advisory trước khi đưa điều kiện mới vào required gate, trừ trường hợp chính sách bảo mật bắt buộc cần áp dụng ngay.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Cài plugin nhưng không đồng bộ profile. | IDE và CI báo finding khác nhau. | Chọn nguồn cấu hình có thẩm quyền và kiểm tra connected/config-as-code mode. |
| Cho rằng connected mode đồng bộ mọi thứ. | Version, scope hoặc rule parameter vẫn khác. | Kiểm tra chính xác phần được đồng bộ theo sản phẩm. |
| Bật mọi rule chạy liên tục. | IDE chậm và developer tắt inspection. | Chọn rule nhẹ, incremental và chuyển rule nặng sang on-demand/CI. |
| Dùng analyzer version khác xa CI. | Parser, rule behavior và finding không nhất quán. | Quản lý version tối thiểu và ma trận tương thích. |
| Chỉ cấu hình exclusion trên máy cá nhân. | IDE xanh nhưng CI báo thêm finding. | Quản lý exclusion trong nguồn cấu hình chung. |
| Suppress rộng để hết cảnh báo. | Rủi ro thật bị che và audit khó khăn. | Suppress hẹp, có rationale, owner và thời hạn khi cần. |
| Coi IDE pass là quality gate pass. | Các bước CI chưa chạy vẫn bị bỏ qua. | Nêu rõ CI là required validation có thẩm quyền. |
| Không xử lý offline cache cũ. | Developer dùng profile đã lỗi thời. | Hiển thị lần sync cuối và yêu cầu sync lại khi online. |
| Không điều tra khác biệt local/CI. | Developer mất niềm tin và tạo workaround riêng. | So sánh SHA, tool, profile, JDK, scope, baseline và report. |

## 20. Checklist đưa cảnh báo vào IDE

### Cấu hình và tính nhất quán

- [ ] Đã chọn connected mode, config-as-code hoặc mô hình kết hợp.
- [ ] Có nguồn có thẩm quyền cho quality profile và rule parameters.
- [ ] Plugin/analyzer version nằm trong ma trận tương thích được hỗ trợ.
- [ ] JDK, language level, dependency và build model được đồng bộ.
- [ ] Source roots, test/generated code và exclusions được xác định.
- [ ] Baseline và phạm vi IDE analysis được công bố rõ.

### Chất lượng phản hồi

- [ ] Rule trong IDE có độ chính xác và thời gian chạy phù hợp.
- [ ] Finding có rule ID, vị trí, giải thích, tác động và hướng sửa.
- [ ] Blocking, review-required, advisory và informational được phân biệt.
- [ ] False positive có quy trình xác minh và cập nhật profile.
- [ ] Suppression có phạm vi hẹp, rationale và owner khi cần.

### Vận hành

- [ ] IDE không thay thế required CI checks.
- [ ] CI chạy lại các điều kiện bắt buộc trên commit SHA hiện tại.
- [ ] Có quy trình sync profile và xử lý offline mode.
- [ ] Có hướng dẫn điều tra khác biệt IDE/CI.
- [ ] Thay đổi analyzer/profile được thử nghiệm và thông báo.
- [ ] Theo dõi thời gian phản hồi, false positive và phản hồi developer.

Đưa cảnh báo vào IDE giúp developer xử lý vấn đề khi đang viết mã, nhưng chỉ có giá trị lâu dài khi cấu hình được quản lý nhất quán với CI. Hãy xác định nguồn policy, đồng bộ rule và tham số, quản lý phiên bản cùng source scope, đồng thời công bố giới hạn của local analysis. IDE tạo phản hồi nhanh; CI xác minh đầy đủ trên revision cần tích hợp và thực thi quality gate. Khi hai lớp có vai trò rõ ràng, developer nhận được cảnh báo đúng lúc mà nhóm vẫn duy trì được một chuẩn chất lượng thống nhất.
