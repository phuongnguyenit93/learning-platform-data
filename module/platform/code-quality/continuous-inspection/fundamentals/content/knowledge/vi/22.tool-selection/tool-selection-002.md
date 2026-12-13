# So sánh công cụ đơn lẻ và nền tảng tổng hợp kết quả

Khi triển khai đánh giá chất lượng mã liên tục, nhóm có thể dùng từng công cụ chuyên biệt cho một loại kiểm tra hoặc dùng một nền tảng tập trung để thu thập, hiển thị và quản lý nhiều kết quả. Công cụ đơn lẻ thường tập trung sâu vào một nhiệm vụ như định dạng, lint, phân tích tĩnh, kiểm tra bảo mật hoặc coverage. Nền tảng tổng hợp thường cung cấp nơi tập trung báo cáo, quản lý rule/profile, theo dõi xu hướng, đánh giá quality gate và tích hợp với pull request (PR).

Hai cách tiếp cận giải quyết các phần khác nhau của bài toán. Công cụ chuyên biệt có thể đưa ra phản hồi nhanh và kiểm tra sâu theo ngôn ngữ; nền tảng tổng hợp giúp nhóm nhìn kết quả thống nhất qua nhiều dự án và lần chạy. Nhiều hệ thống thực tế kết hợp cả hai: công cụ chuyên biệt thực hiện phân tích hoặc tạo báo cáo, nền tảng nhận dữ liệu và hỗ trợ quản trị. Vì vậy, lựa chọn nên dựa trên năng lực cần có, chi phí vận hành, mức tích hợp và khả năng hành động từ kết quả, thay vì chỉ so sánh số lượng tính năng.

## 1. Hai mô hình lựa chọn

### Công cụ đơn lẻ (standalone tool)

Đây là công cụ được chọn để giải quyết một nhóm vấn đề cụ thể. Ví dụ:

- Formatter chuẩn hóa cách trình bày mã.
- Linter kiểm tra quy ước và một số mẫu mã đáng ngờ.
- Static analyzer tìm lỗi tiềm ẩn hoặc vấn đề bảo trì.
- Công cụ coverage đo mức độ mã được thực thi khi chạy test.
- Công cụ phát hiện secret hoặc dependency vulnerability kiểm tra một loại rủi ro riêng.

Ví dụ theo hệ sinh thái gồm Checkstyle, PMD, SpotBugs hoặc Error Prone trong Java; ESLint trong JavaScript/TypeScript; Ruff trong Python; công cụ coverage như JaCoCo hoặc coverage.py. Mỗi công cụ có phạm vi, cách cấu hình và định dạng báo cáo riêng.

Ưu điểm thường thấy là phạm vi rõ, có thể chọn đúng công cụ cho vấn đề cần giải quyết, dễ chạy tại máy phát triển hoặc trong một bước CI độc lập. Nhóm cũng có thể thay một công cụ mà không phải thay toàn bộ quy trình nếu giao diện và định dạng đầu ra được quản lý tốt.

Đổi lại, nhiều công cụ đơn lẻ có thể tạo ra nhiều cấu hình, nhiều nơi xem kết quả, nhiều cách phân loại mức độ và nhiều cơ chế suppression. Nhóm phải tự tổ chức việc hợp nhất báo cáo, theo dõi xu hướng và xác định điều kiện chặn merge nếu không có lớp quản trị chung.

### Nền tảng tổng hợp kết quả (aggregated quality platform)

Nền tảng tổng hợp cung cấp một điểm tập trung để quản lý và theo dõi chất lượng trên một hoặc nhiều dự án. Tùy sản phẩm, nền tảng có thể cung cấp:

- Dashboard theo project, branch hoặc PR.
- Rule, quality profile và quality gate.
- Phân loại finding theo loại và mức độ.
- Theo dõi coverage, duplication, complexity hoặc các metric được hỗ trợ.
- Lịch sử phân tích, xu hướng và so sánh mã mới với baseline.
- Tích hợp với Git platform, CI và quy trình review.
- Báo cáo cho nhóm phát triển, quản lý kỹ thuật hoặc bộ phận governance.

Nền tảng giúp thống nhất cách xem và quản lý kết quả, đặc biệt khi có nhiều repository hoặc nhóm. Tuy nhiên, “tổng hợp” không đồng nghĩa nền tảng tự thực hiện mọi loại kiểm tra. Coverage thường cần được tạo bởi test runner hoặc coverage tool rồi nhập vào nền tảng; một số loại finding có thể đến từ analyzer, scanner hoặc plugin riêng. Cần xác minh dữ liệu nào được tạo trực tiếp, dữ liệu nào được nhập và dữ liệu nào không được hỗ trợ.

### Mô hình kết hợp

Một mô hình phổ biến là dùng formatter, linter, compiler checks, unit test và analyzer chuyên biệt trong build; sau đó chuyển báo cáo phù hợp sang nền tảng tổng hợp để xem finding, metric và quality gate. Nền tảng trở thành nơi tổng hợp và quản trị, còn các công cụ chuyên biệt vẫn đảm nhiệm phần việc phù hợp với chúng.

```mermaid
flowchart TD
    A[Commit hoặc pull request] --> B[CI checkout và build]
    B --> C[Formatter và linter]
    B --> D[Static analyzers]
    B --> E[Test runner và coverage tool]
    C --> F[Báo cáo công cụ]
    D --> F
    E --> F
    F --> G[Nền tảng tổng hợp chất lượng]
    G --> H[Finding và metric]
    G --> I[Quality gate]
    H --> J[Review và cải tiến]
    I --> K[Trạng thái PR/CI]
```

Sơ đồ thể hiện một cách tổ chức phổ biến. Tùy sản phẩm, một số analyzer có thể được chạy bên trong nền tảng hoặc qua scanner của nền tảng; các bước độc lập có thể chạy song song. Điều cần giữ nhất quán là commit, cấu hình và nguồn gốc của từng báo cáo.

## 2. So sánh theo tiêu chí quan trọng

| Tiêu chí | Công cụ đơn lẻ | Nền tảng tổng hợp |
|---|---|---|
| Phạm vi | Thường hẹp và chuyên sâu | Bao quát nhiều loại kết quả hoặc nhiều dự án |
| Độ sâu phân tích | Có thể rất sâu trong một ngôn ngữ hoặc vấn đề | Phụ thuộc analyzer tích hợp và khả năng nhập dữ liệu |
| Phản hồi tại máy | Thường dễ chạy trực tiếp trong IDE hoặc build | Có thể cần scanner, server hoặc kết nối mạng |
| Cấu hình | Mỗi công cụ có file và quy ước riêng | Có thể quản lý tập trung bằng profile và policy |
| Báo cáo | Nhiều định dạng và nơi lưu khác nhau | Dashboard và lịch sử tập trung |
| Quality gate | Nhóm tự viết điều kiện CI hoặc dùng plugin | Thường có cơ chế gate tập trung, tùy sản phẩm |
| Theo dõi xu hướng | Phải tự lưu và tổng hợp kết quả | Thường có lịch sử metric theo project/branch |
| Tùy biến rule | Có thể linh hoạt theo từng công cụ | Phụ thuộc rule engine và mức tùy biến của nền tảng |
| Tích hợp PR | Cần cấu hình riêng cho từng công cụ hoặc CI | Có thể có PR analysis/decoration, tùy edition và ALM |
| Chi phí | Có thể thấp về license nhưng tốn công tích hợp/vận hành | Có thể có chi phí license, hạ tầng và quản trị tập trung |
| Phụ thuộc nhà cung cấp | Có thể phân tán giữa nhiều công cụ | Có thể tập trung nhiều dữ liệu và quy trình vào một nền tảng |
| Khả năng thay thế | Thường thay từng công cụ được | Có thể khó chuyển lịch sử, cấu hình và dashboard sang nền tảng khác |

Không có mô hình nào luôn tốt hơn. Công cụ đơn lẻ phù hợp khi nhóm cần một kiểm tra cụ thể, muốn phản hồi nhanh hoặc cần analyzer chuyên sâu. Nền tảng tổng hợp phù hợp khi cần quản trị thống nhất, so sánh kết quả nhiều dự án và dùng quality gate chung. Mô hình kết hợp thường đáp ứng tốt khi vừa cần độ sâu chuyên môn vừa cần góc nhìn tập trung.

## 3. Đánh giá năng lực phân tích thay vì chỉ nhìn danh sách tính năng

Tên tính năng có thể giống nhau nhưng dữ liệu và thuật toán phía sau khác nhau. Khi đánh giá công cụ, hãy kiểm tra cách nó phát hiện, cách đo và phạm vi áp dụng.

### Rule và finding

Hãy tìm hiểu:

- Rule phát hiện lỗi cú pháp, lỗi tiềm ẩn, bảo mật hay chỉ quy ước trình bày?
- Rule có hỗ trợ ngôn ngữ, framework và phiên bản đang dùng không?
- Có phân biệt lỗi mới với vấn đề đã tồn tại không?
- Mức độ nghiêm trọng được định nghĩa thế nào và có thể tùy chỉnh không?
- Có cơ chế suppression/false positive với lý do, người chịu trách nhiệm và lịch sử không?
- Có thể truy ngược finding về file, dòng, rule và commit không?

Một công cụ báo nhiều finding chưa chắc tốt hơn. Độ chính xác, khả năng giải thích và tỷ lệ cảnh báo có thể hành động quan trọng hơn số lượng rule.

### Coverage

Coverage là ví dụ điển hình của dữ liệu thường được tạo bởi công cụ chuyên biệt rồi nhập vào nền tảng. Cần xác minh:

- Hỗ trợ định dạng báo cáo nào như JaCoCo XML, Cobertura, LCOV hoặc định dạng khác.
- Đo line, statement, function hay branch coverage.
- Phạm vi file và cách loại trừ mã sinh tự động.
- Cách gắn báo cáo với commit và CI run.
- Nền tảng hiển thị coverage tổng thể, mã mới hay cả hai.

Không so sánh hai phần trăm coverage nếu công cụ, loại coverage hoặc phạm vi file khác nhau mà chưa điều chỉnh. Coverage cao cũng không chứng minh test có assertion đúng.

### Duplication

Hãy xem công cụ phát hiện trùng lặp theo dòng, token hay cấu trúc nào; ngưỡng số dòng/token tối thiểu là bao nhiêu; có chuẩn hóa tên biến, định dạng hoặc literal không; cách tính tỷ lệ và chính sách loại trừ ra sao. Hai công cụ có thể cho tỷ lệ duplication khác nhau trên cùng repository vì thuật toán và cấu hình khác nhau.

### Complexity

Kiểm tra công cụ đo cyclomatic complexity, cognitive complexity hay một metric khác. Cần hiểu đơn vị tính (phương thức, file, module), cách xử lý nhánh và biểu thức logic, cũng như ngưỡng cảnh báo. Không nên coi điểm complexity của hai analyzer là tương đương nếu định nghĩa khác nhau.

## 4. Đánh giá khả năng tích hợp vào vòng đời phát triển

Một công cụ có chất lượng phân tích tốt nhưng khó tích hợp có thể làm phản hồi chậm hoặc tạo gánh nặng vận hành. Nên thử nghiệm các điểm sau:

| Điểm tích hợp | Điều cần xác minh |
|---|---|
| IDE/editor | Có phản hồi khi viết mã và hiển thị vị trí finding không? |
| Local build | Có lệnh ổn định để lập trình viên chạy trước commit không? |
| Pre-commit/pre-push | Có thể chạy phạm vi nhỏ, nhanh và không làm workflow quá chậm không? |
| CI | Có plugin/task/CLI phù hợp với build tool và runner không? |
| PR | Có nhận diện đúng source/base commit, diff và mã mới không? |
| Artifact | Có xuất báo cáo máy đọc được và lưu được metadata không? |
| Quality gate | Có thể chặn hoặc cảnh báo theo điều kiện rõ ràng không? |
| API/webhook | Có thể lấy dữ liệu hoặc tích hợp với hệ thống quản lý công việc không? |

Hãy chạy thử trên một PR đại diện, bao gồm một trường hợp có finding và một trường hợp không có finding. Xác minh rằng kết quả gắn đúng commit, không tính nhầm mã cũ và trạng thái gate được chuyển về đúng nơi. Nếu công cụ chỉ chạy được trên nhánh chính, đừng mặc định rằng nó đã hỗ trợ phân tích PR.

## 5. Chi phí sở hữu và công sức vận hành

Chi phí công cụ không chỉ là license. Cần tính tổng chi phí sở hữu (TCO) theo vòng đời sử dụng.

### Chi phí trực tiếp

- License hoặc subscription của nền tảng.
- Máy chủ, database, storage, backup và nâng cấp nếu tự vận hành.
- Runner CI, thời gian build và concurrency.
- Dịch vụ hỗ trợ, đào tạo hoặc tư vấn khi cần.

### Chi phí gián tiếp

- Công sức tích hợp từng công cụ và duy trì pipeline.
- Thời gian phân loại false positive và điều chỉnh rule.
- Công sức đồng bộ profile, gate và cấu hình giữa nhiều repository.
- Chi phí chuyển đổi nếu thay nhà cung cấp hoặc thay định dạng báo cáo.
- Thời gian chờ pipeline và ảnh hưởng đến vòng phản hồi của lập trình viên.

Một nền tảng có license cao hơn vẫn có thể giảm tổng chi phí nếu nó thay thế nhiều dashboard, giảm công việc tổng hợp thủ công và giúp nhóm xử lý finding nhất quán. Ngược lại, một nền tảng lớn có thể không đáng đầu tư nếu nhóm chỉ có một repository nhỏ và một vài kiểm tra đơn giản.

### Ước lượng theo khối lượng sử dụng

Khi so sánh phương án, hãy thu thập dữ liệu thực tế:

- Số repository, ngôn ngữ và module.
- Số commit/PR hoặc lần phân tích mỗi ngày.
- Số dòng mã được tính license nếu sản phẩm dùng LOC.
- Thời gian chạy trung bình và mức đồng thời của scanner.
- Số nhóm cần dashboard, quyền truy cập và báo cáo.
- Thời gian kỹ sư dành cho vận hành, nâng cấp và xử lý cảnh báo.

Không dùng một ước lượng chung cho mọi sản phẩm. Mô hình tính giá, quota và giới hạn edition có thể thay đổi theo nhà cung cấp và thời điểm; hãy xác minh bằng báo giá hoặc trang quản trị hiện hành.

## 6. Quản trị rule và tránh cảnh báo trùng lặp

Khi dùng nhiều công cụ, cùng một vấn đề có thể được phát hiện bởi nhiều rule. Ví dụ, formatter, linter và analyzer có thể cùng báo một mẫu code style; hai static analyzer có thể phát hiện một nhóm lỗi tiềm ẩn gần giống nhau.

Nếu không quản lý, nhóm có thể gặp:

- Nhiều thông báo cho cùng một vấn đề.
- Mức độ nghiêm trọng không thống nhất.
- Người phát triển phải xử lý nhiều ticket hoặc suppression cho một finding.
- Báo cáo tổng hợp đếm trùng số lỗi.
- Quality gate chặn vì cùng một nguyên nhân được tính nhiều lần.

### Thiết lập chủ sở hữu cho từng nhóm rule

Nên xác định công cụ nào là nguồn chính cho từng loại kiểm tra. Ví dụ, formatter chịu trách nhiệm chuẩn hóa định dạng; một linter chính xử lý quy ước; analyzer chuyên biệt xử lý lỗi tiềm ẩn; nền tảng tổng hợp nhận kết quả và quản lý gate. Không cần bật mọi rule tương tự trong mọi công cụ.

| Nhóm kiểm tra | Nguồn chính có thể chọn | Vai trò của nền tảng tổng hợp |
|---|---|---|
| Formatting | Formatter của ngôn ngữ hoặc dự án | Có thể nhận trạng thái CI, không nhất thiết phân tích lại |
| Style/lint | Linter được nhóm chuẩn hóa | Tổng hợp finding nếu có định dạng tích hợp |
| Lỗi tiềm ẩn | Static analyzer phù hợp ngôn ngữ | Hiển thị và theo dõi finding nếu hỗ trợ import |
| Test và coverage | Test runner và coverage tool | Nhập báo cáo và áp điều kiện coverage nếu hỗ trợ |
| Duplication/complexity | Analyzer có định nghĩa metric được nhóm chấp nhận | Tổng hợp và theo dõi xu hướng |
| Bảo mật | Scanner chuyên biệt hoặc analyzer bảo mật | Tập trung finding và workflow xử lý nếu tích hợp |

Đây là cách phân vai gợi ý, không phải cấu hình bắt buộc. Một nền tảng có thể tích hợp trực tiếp một số analyzer và vẫn cần công cụ khác cho phần còn thiếu.

### Suppression cần có kiểm soát

Nếu một finding là false positive hoặc được chấp nhận có thời hạn, ghi rõ lý do, phạm vi, người xác nhận và điều kiện xem xét lại. Không nên tạo suppression riêng trong nhiều công cụ mà không có nơi theo dõi chung; điều đó làm nhóm khó biết ngoại lệ nào còn hiệu lực.

## 7. Chọn nguồn sự thật cho kết quả chất lượng

Khi dùng nhiều công cụ, cần xác định nơi lưu kết quả chính thức và cách xử lý khi số liệu không khớp. Nền tảng tổng hợp có thể là nơi xem trạng thái và xu hướng, trong khi báo cáo gốc vẫn thuộc công cụ tạo ra nó.

Nên phân biệt:

- **Nguồn tạo dữ liệu:** analyzer, test runner, coverage tool hoặc scanner đã tạo kết quả.
- **Nguồn lưu báo cáo gốc:** artifact store, CI run hoặc dịch vụ của công cụ.
- **Nguồn tổng hợp:** nền tảng tập trung hiển thị finding và metric từ nhiều nguồn.
- **Nguồn quyết định:** quality gate, branch protection hoặc merge policy xác định điều kiện chấp nhận.

Một finding được nhập vào nền tảng có thể bị thay đổi trạng thái khi chạy phân tích mới. Cần lưu source commit, CI run, phiên bản công cụ và cấu hình để truy lại kết quả. Nếu báo cáo gốc và dashboard không khớp, hãy kiểm tra thời điểm đồng bộ, định dạng import, project mapping và việc phân tích có cùng commit không.

### Gắn dữ liệu với đúng commit

Coverage, finding, duplication và complexity cần liên kết với commit SHA. Với PR, cần lưu thêm base commit hoặc baseline và PR key. Nếu test chạy trên commit A nhưng scanner phân tích commit B, không nên ghép báo cáo như thể chúng mô tả cùng một phiên bản.

## 8. Chọn công cụ theo quy mô và nhu cầu nhóm

Các kịch bản sau giúp hình dung cách chọn mô hình. Đây là gợi ý thiết kế; cần xác nhận với ngôn ngữ, nền tảng và yêu cầu thực tế của dự án.

### Nhóm nhỏ, một repository

Nếu chỉ có một codebase, ít ngôn ngữ và nhu cầu chủ yếu là formatter, lint cùng unit test, một số công cụ đơn lẻ có thể đủ. CI có thể chạy chúng và lưu báo cáo. Nền tảng tổng hợp chỉ đáng cân nhắc khi nhóm cần dashboard, lịch sử, quản trị rule hoặc quality gate tập trung.

### Nhiều repository và nhiều nhóm

Khi nhiều nhóm dùng các ngôn ngữ khác nhau, nền tảng tổng hợp có thể giúp thống nhất cách xem finding, quản lý profile và theo dõi xu hướng. Tuy vậy, mỗi ngôn ngữ vẫn có thể cần analyzer chuyên biệt. Nên quản lý cấu hình theo template hoặc convention nhưng cho phép khác biệt có lý do theo công nghệ.

### Codebase cũ với nhiều nợ kỹ thuật

Khi số lượng cảnh báo hiện có lớn, không nên bật một quality gate chặn toàn bộ mã cũ ngay lập tức. Có thể tạo baseline, áp điều kiện cho mã mới và theo dõi nợ cũ theo module. Công cụ đơn lẻ vẫn hữu ích để xử lý một nhóm vấn đề cụ thể; nền tảng giúp theo dõi xu hướng và ưu tiên.

### Hệ thống có yêu cầu bảo mật hoặc kiểm toán cao

Nhóm có thể cần scanner chuyên biệt cho secret, dependency, SAST hoặc license compliance cùng nền tảng quản trị tập trung. Cần đánh giá quyền truy cập, lưu trữ dữ liệu source/report, audit log, vị trí triển khai và quy trình xử lý finding. Không nên giả định một nền tảng chất lượng mã bao phủ toàn bộ yêu cầu bảo mật.

## 9. Ma trận ra quyết định

Trước khi chọn, nhóm nên chấm từng phương án theo tiêu chí và trọng số phản ánh nhu cầu thật. Ví dụ ma trận dưới đây dùng mức đánh giá định tính; không phải điểm chuẩn của nhà cung cấp.

| Tiêu chí | Trọng số gợi ý | Câu hỏi đánh giá |
|---|---:|---|
| Độ chính xác và độ sâu analyzer | Cao | Có phát hiện được loại vấn đề quan trọng trong ngôn ngữ dự án không? |
| Tích hợp IDE và CI | Cao | Có phản hồi nhanh và chạy ổn định trên pipeline hiện tại không? |
| PR analysis và quality gate | Cao nếu cần chặn merge | Có đánh giá đúng diff và trả trạng thái cho nền tảng Git không? |
| Coverage và metric | Trung bình đến cao | Có nhập hoặc tạo đúng metric theo định nghĩa dự án không? |
| Quản trị rule/profile | Cao khi nhiều nhóm | Có quản lý tập trung, versioning và ngoại lệ không? |
| Báo cáo và lịch sử | Trung bình đến cao | Có truy xuất theo commit, branch, PR và thời gian không? |
| Khả năng tùy biến | Trung bình | Có hỗ trợ rule riêng hoặc cấu hình theo module không? |
| TCO và khả năng mở rộng | Cao | Chi phí license, hạ tầng và vận hành có phù hợp không? |
| Tính di động dữ liệu | Trung bình | Có xuất báo cáo, cấu hình và lịch sử theo định dạng có thể sử dụng lại không? |
| Bảo mật và quyền riêng tư | Cao | Mã nguồn và báo cáo được xử lý, lưu trữ và phân quyền thế nào? |

Có thể chấm mỗi phương án theo thang 1–5, nhân với trọng số rồi thảo luận các tiêu chí có điểm thấp. Không nên cộng điểm máy móc nếu một tiêu chí là điều kiện bắt buộc. Ví dụ, nếu tổ chức yêu cầu dữ liệu source không rời khỏi mạng nội bộ, phương án cloud không đáp ứng chính sách có thể bị loại dù tổng điểm cao.

## 10. Quy trình thử nghiệm trước khi lựa chọn

Một proof of concept (PoC) có phạm vi nhỏ giúp kiểm chứng khả năng sử dụng trong dự án thật.

1. **Chọn repository đại diện:** gồm ngôn ngữ, framework, build tool và loại mã thường gặp.
2. **Chọn bộ tình huống kiểm thử:** một lỗi tiềm ẩn, một vi phạm style, một đoạn duplication, một phương thức complexity cao và một test tạo coverage.
3. **Cài đặt từng phương án:** cấu hình công cụ đơn lẻ và nền tảng tổng hợp với phiên bản được pin.
4. **Chạy cùng commit:** bảo đảm các phương án phân tích cùng source và cùng phạm vi.
5. **Đối chiếu kết quả:** xem finding đúng/sai, metric, thời gian chạy và chất lượng thông báo.
6. **Kiểm tra tích hợp PR:** xác minh metadata, trạng thái, decoration và quality gate nếu đây là yêu cầu.
7. **Đánh giá vận hành:** kiểm tra cập nhật rule, quản lý ngoại lệ, quyền truy cập, retention và khả năng xuất dữ liệu.
8. **Ước lượng TCO:** tính license, runner, hạ tầng và công sức kỹ sư.
9. **Ghi quyết định:** nêu lý do chọn, giới hạn, công cụ bổ trợ và điều kiện đánh giá lại.

PoC nên dùng một commit và một tập test cố định để so sánh công bằng. Nếu mỗi phương án dùng profile, loại coverage hoặc phạm vi file khác nhau, cần ghi rõ; kết quả không thể so sánh trực tiếp khi đầu vào hoặc định nghĩa metric khác nhau.

## 11. Lộ trình triển khai kết hợp

Nếu chọn mô hình kết hợp, triển khai từng bước để tránh đưa quá nhiều cảnh báo vào quy trình cùng lúc.

### Giai đoạn 1: chuẩn hóa kiểm tra cơ bản

- Chọn formatter và linter chính cho từng ngôn ngữ.
- Đưa lệnh kiểm tra nhanh vào hướng dẫn phát triển hoặc build.
- Chạy trong CI và lưu báo cáo cơ bản.
- Xác định quy ước về mức độ cảnh báo và ngoại lệ.

### Giai đoạn 2: thêm analyzer chuyên biệt

- Bổ sung static analyzer hoặc security scanner theo rủi ro.
- Kiểm tra độ chính xác, thời gian và false positive.
- Quản lý phiên bản, rule set và suppression.
- Ưu tiên finding mới và vấn đề nghiêm trọng.

### Giai đoạn 3: tập trung kết quả

- Kết nối scanner và báo cáo coverage với nền tảng tổng hợp.
- Chuẩn hóa project, branch, PR và metadata commit.
- Thiết lập quality profile và quality gate phù hợp.
- Xác minh quyền truy cập, lịch sử và trạng thái PR.

### Giai đoạn 4: cải tiến dựa trên dữ liệu

- Theo dõi coverage, duplication, complexity và xu hướng finding.
- Xem tỷ lệ false positive, thời gian pipeline và thời gian xử lý.
- Điều chỉnh profile/gate dựa trên bằng chứng.
- Định kỳ xem lại TCO và khả năng đáp ứng nhu cầu mới.

Không cần đợi đến khi mọi công cụ được tích hợp mới bắt đầu thu phản hồi. Có thể triển khai kiểm tra cơ bản trước, sau đó bổ sung nền tảng và analyzer theo nhu cầu đã xác minh.

## 12. Ví dụ: lựa chọn cho một dự án Java

Giả sử một dịch vụ Java dùng Gradle, có unit test và đang muốn cải thiện chất lượng mã trên PR. Nhóm đang cân nhắc hai cách:

**Phương án A — công cụ đơn lẻ:** dùng Checkstyle cho style, SpotBugs cho lỗi tiềm ẩn, JaCoCo cho coverage và Gradle `check` để tổng hợp trạng thái. CI lưu XML/HTML report; nhóm review kết quả từ artifact và tự duy trì điều kiện chặn merge.

Ưu điểm là từng công cụ có vai trò rõ, dễ chạy tại máy và có thể điều chỉnh riêng. Nhược điểm là nhóm phải quản lý nhiều file cấu hình, hợp nhất kết quả và tự xây dựng dashboard/lịch sử nếu cần so sánh dài hạn.

**Phương án B — công cụ kết hợp nền tảng:** tiếp tục chạy formatter, test, JaCoCo và analyzer phù hợp trong Gradle; gửi báo cáo coverage và kết quả scanner sang nền tảng tổng hợp. Nền tảng quản lý profile, finding, xu hướng và quality gate; trạng thái được trả về PR nếu sản phẩm, edition và tích hợp ALM hỗ trợ.

Ưu điểm là reviewer có một nơi xem kết quả và nhóm có thể theo dõi chất lượng qua nhiều PR. Nhược điểm là cần vận hành kết nối, quản lý entitlement, cấu hình import và bảo đảm mọi artifact thuộc đúng commit.

Trước khi quyết định, nhóm nên chạy PoC trên cùng PR và kiểm tra:

- Finding do Checkstyle/SpotBugs tạo có được nhập đúng và tránh đếm trùng không?
- Coverage JaCoCo có được đọc đúng định dạng và phạm vi không?
- Quality gate có áp dụng cho mã mới của PR không?
- Kết quả có gắn đúng source SHA và base SHA không?
- Khi scanner hoặc nền tảng không sẵn sàng, trạng thái required check xử lý ra sao?
- Chi phí license và thời gian vận hành có thấp hơn lợi ích quản trị tập trung không?

Nếu chỉ cần phản hồi tại một repository, phương án A có thể đủ. Nếu nhiều nhóm cần cùng một chuẩn, lịch sử và dashboard, phương án B có thể phù hợp hơn. Quyết định cần dựa trên kết quả thử nghiệm và nhu cầu vận hành thực tế.

## 13. Checklist lựa chọn công cụ

- [ ] Đã xác định vấn đề cần giải quyết và loại bằng chứng cần thu.
- [ ] Đã phân biệt công cụ tạo phân tích với nền tảng tổng hợp kết quả.
- [ ] Đã kiểm tra ngôn ngữ, framework, build tool và phiên bản runtime được hỗ trợ.
- [ ] Đã xác minh định nghĩa rule, finding, coverage, duplication và complexity.
- [ ] Đã kiểm tra khả năng chạy tại máy, trong IDE và trong CI.
- [ ] Đã xác minh phân tích PR, branch analysis, PR decoration và quality gate theo edition/plan.
- [ ] Đã xác định nguồn tạo dữ liệu, nơi lưu báo cáo gốc, nơi tổng hợp và nơi ra quyết định.
- [ ] Có cách tránh finding trùng lặp và quản lý suppression/false positive.
- [ ] Báo cáo gắn với commit SHA, CI run, cấu hình và baseline phù hợp.
- [ ] Đã đánh giá bảo mật, quyền truy cập, retention và khả năng xuất dữ liệu.
- [ ] Đã ước lượng TCO gồm license, hạ tầng, runner và công sức vận hành.
- [ ] Đã chạy PoC với cùng commit và tình huống đại diện.
- [ ] Có chủ sở hữu, lộ trình triển khai và điều kiện đánh giá lại lựa chọn.

So sánh công cụ đơn lẻ với nền tảng tổng hợp là lựa chọn giữa độ chuyên sâu, tính linh hoạt và nhu cầu quản trị tập trung. Công cụ chuyên biệt giúp kiểm tra đúng vấn đề ở nơi phát triển; nền tảng tổng hợp giúp liên kết finding, metric và quality gate qua nhiều lần thay đổi. Khi xác định rõ nguồn dữ liệu, phạm vi tích hợp và chi phí vận hành, nhóm có thể chọn một công cụ, một nền tảng hoặc mô hình kết hợp phù hợp với mục tiêu cải thiện chất lượng mã liên tục.
