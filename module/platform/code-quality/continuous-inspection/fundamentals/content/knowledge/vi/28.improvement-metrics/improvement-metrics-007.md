# Không dùng số cảnh báo hoặc số dòng mã để xếp hạng cá nhân

Continuous inspection tạo ra nhiều dữ liệu: số finding, severity, số dòng mã, coverage, duplication, complexity, thời gian xử lý và trạng thái quality gate. Những dữ liệu này hữu ích để hiểu sức khỏe của codebase và tìm điểm cần cải thiện. Tuy nhiên, không thể dùng riêng số cảnh báo hoặc số dòng mã để xếp hạng developer, đo năng suất cá nhân hay kết luận ai làm việc tốt hơn.

Số cảnh báo phụ thuộc vào rule, quality profile, scanner version, source scope, baseline và lịch sử mã cũ. Một developer làm việc trên module legacy có thể nhận nhiều finding hơn người làm trên module mới, dù họ viết code cẩn thận như nhau. LOC cũng không đo giá trị đóng góp: một thay đổi tốt có thể xóa hàng nghìn dòng trùng lặp, thay một đoạn code dài bằng một abstraction nhỏ hoặc ngăn một lỗi bằng vài dòng kiểm tra.

Metric nên giúp nhóm đặt câu hỏi đúng về hệ thống: vấn đề nào đang lặp lại, quy trình nào tạo ra lỗi, test evidence có đủ không, finding có được xử lý kịp thời không và thay đổi nào giúp chất lượng bền vững hơn. Khi chuyển metric thành bảng xếp hạng cá nhân, tổ chức dễ tạo hành vi chạy theo con số, làm giảm hợp tác và khiến dữ liệu mất ý nghĩa.

## 1. Phân biệt đo lường chất lượng và đánh giá cá nhân

Đo lường chất lượng mã nhằm quan sát trạng thái kỹ thuật và hiệu quả của quy trình phát triển. Đánh giá cá nhân là một quyết định khác, cần nhiều bối cảnh và bằng chứng đa chiều. Không nên dùng một chỉ số kỹ thuật làm đại diện cho năng lực hoặc giá trị của một người.

| Mục đích | Câu hỏi phù hợp | Cách dùng dữ liệu |
| --- | --- | --- |
| Sức khỏe codebase | Module nào có nhiều issue tồn đọng hoặc complexity cao? | Tổng hợp theo module, loại vấn đề, severity và xu hướng. |
| Hiệu quả policy | Rule nào tạo nhiều false positive hoặc ít giá trị? | Phân tích theo rule, profile và kết quả triage. |
| Hiệu quả quy trình | Finding mới có được triage và xử lý đúng hạn không? | Đo flow, tuổi backlog, thời gian phản hồi ở cấp nhóm. |
| Độ tin cậy CI | Analysis, test và report có chạy đầy đủ không? | Theo dõi analysis success, test evidence và pipeline latency. |
| Cải tiến kỹ thuật | Thay đổi nào làm giảm duplication hoặc cải thiện testability? | So sánh cùng scope và baseline trước/sau. |
| Hỗ trợ developer | Một người đang gặp khó khăn ở khu vực hoặc kỹ năng nào? | Trao đổi riêng, xem code context và nhu cầu hỗ trợ; không xếp hạng bằng count. |

Một dashboard có thể cho thấy module billing có backlog code smell lớn. Điều đó gợi ý cần xem cấu trúc module, thời gian dành cho remediation và cách phân chia trách nhiệm. Nó không chứng minh developer đang sở hữu module đó làm việc kém.

### 1.1. Đơn vị phân tích phải phù hợp với câu hỏi

Trước khi chọn metric, xác định muốn hiểu điều gì và đơn vị nào có thể tác động tới kết quả:

- System hoặc product area: xu hướng chất lượng toàn hệ thống.
- Repository hoặc module: nơi phát sinh vấn đề và cần owner.
- Team hoặc workflow: cách tổ chức review, test và remediation.
- Pull request hoặc change: tác động của một thay đổi cụ thể.
- Rule hoặc scanner: chất lượng tín hiệu và độ bao phủ của công cụ.

Không chuyển một metric ở cấp module thành kết luận về cá nhân chỉ vì có thể truy ra người commit. Code được tạo ra qua review, pairing, reuse, design decision, incident response và nhiều hình thức cộng tác. Tác giả commit không nhất thiết là người duy nhất chịu trách nhiệm cho kết quả kỹ thuật.

## 2. Vì sao số cảnh báo không đo được hiệu suất cá nhân?

Số finding là kết quả của tương tác giữa source code, scanner, rule, cấu hình và lịch sử issue. Nó không phải phép đo trực tiếp số lỗi do một developer tạo ra.

### 2.1. Số lượng phụ thuộc vào phạm vi phân tích

Một module có nhiều file và nhiều dòng mã thường có nhiều cơ hội phát sinh finding hơn module nhỏ. Nếu một nhóm chỉ phân tích production source còn nhóm khác phân tích thêm generated source hoặc nhiều ngôn ngữ, tổng số finding không thể so sánh trực tiếp.

Các yếu tố ảnh hưởng gồm:

- Số file, LOC và số module được phân tích.
- Ngôn ngữ, framework và mức hỗ trợ của scanner.
- Production, test, generated và vendor code có nằm trong scope không.
- Exclusions và inclusions.
- Rule được bật, severity và parameter.
- Scanner/analyzer version.
- Baseline và định nghĩa new code.
- Khả năng nhận diện issue trùng và trạng thái issue lifecycle.

Khi một nhóm bật thêm rule security, số finding có thể tăng dù source code không đổi. Đó có thể là dấu hiệu quan sát tốt hơn, không phải chất lượng của developer giảm.

### 2.2. Legacy debt tạo ra bất bình đẳng khi so sánh

Developer được giao xử lý module cũ có thể gặp hàng trăm finding tồn tại từ nhiều năm trước. Developer làm feature trên module mới có thể chỉ gặp vài cảnh báo. So sánh tổng số finding theo người sở hữu module sẽ thưởng cho việc nhận khu vực ít nợ kỹ thuật và phạt người nhận nhiệm vụ khó.

Để đánh giá công bằng, phải phân biệt:

- Finding existing đã tồn tại trước khi người đó nhận nhiệm vụ.
- Finding mới xuất hiện trong thay đổi đang xét.
- Finding được phát hiện do rule/profile vừa thay đổi.
- Finding được kế thừa từ code dùng chung hoặc dependency.
- Finding được sửa trong quá trình refactor hoặc remediation.

Ngay cả finding mới trên một PR cũng cần xem code context, review, yêu cầu sản phẩm và điều kiện kỹ thuật. Không tự động quy toàn bộ finding cho tác giả commit.

### 2.3. Finding không có cùng mức độ và chi phí

Một code smell nhỏ, một lỗi correctness và một vulnerability không thể được tính như những đơn vị công việc tương đương. Một finding có thể mất vài phút để sửa; finding khác đòi hỏi phân tích kiến trúc, thay đổi API, migration dữ liệu hoặc phối hợp nhiều nhóm.

Tổng số cảnh báo không thể phản ánh:

- Mức độ nghiêm trọng và khả năng khai thác.
- Độ khó tái hiện.
- Phạm vi ảnh hưởng.
- Chi phí và rủi ro sửa chữa.
- Khả năng cần thay đổi nhiều module.
- Việc finding đã được xử lý bằng một thay đổi khác hay chưa.

### 2.4. Cảnh báo không đồng nghĩa lỗi đã xác nhận

Scanner có thể tạo false positive, hotspot cần review, finding trùng hoặc cảnh báo không áp dụng cho framework cụ thể. Số cảnh báo thô chưa qua triage không phải số lỗi thật.

Một nhóm có tỷ lệ triage tốt có thể báo cáo nhiều finding hơn nhóm bỏ qua report. Nếu dùng count để xếp hạng, vô tình tạo động lực không xem hoặc không ghi nhận cảnh báo.

## 3. Vì sao LOC không đo được năng suất hoặc giá trị đóng góp?

LOC chỉ đo lượng văn bản mã theo một quy tắc đếm nhất định. Nó không đo độ khó của bài toán, tính đúng đắn, khả năng bảo trì, tác động tới người dùng hay mức độ giảm rủi ro.

### 3.1. Nhiều code hơn không đồng nghĩa tạo nhiều giá trị hơn

Một thay đổi có thể tạo giá trị bằng cách:

- Xóa logic trùng lặp.
- Thay code thủ công bằng một abstraction rõ ràng.
- Dùng thư viện đã được kiểm chứng thay cho implementation riêng.
- Tự động hóa quy trình trước đây cần nhiều mã.
- Sửa một race condition bằng thay đổi nhỏ.
- Thêm test để ngăn regression.
- Đơn giản hóa cấu trúc và giảm số nhánh điều kiện.

Trong các trường hợp này, LOC có thể giảm trong khi chất lượng và khả năng bảo trì tăng.

### 3.2. LOC chịu ảnh hưởng của ngôn ngữ và công cụ

Một chức năng có thể cần số dòng khác nhau tùy ngôn ngữ, framework, code generator, formatter và coding style. Java, Kotlin, SQL, YAML và các ngôn ngữ khai báo không thể so sánh bằng cùng một số dòng đơn giản.

Generated code, vendored source, boilerplate và formatting có thể làm LOC tăng mà không phản ánh công sức thiết kế. Một refactor chỉ thay cách xuống dòng cũng có thể làm số dòng thay đổi mạnh.

### 3.3. LOC khuyến khích hành vi không mong muốn

Nếu tổ chức thưởng theo số dòng hoặc số commit:

- Developer có thể viết dài hơn thay vì đơn giản hóa.
- Refactor xóa code bị xem là giảm năng suất.
- Một thay đổi có thể bị chia thành nhiều commit không cần thiết.
- Test, documentation và review bị đánh giá thấp.
- Pairing, mentoring và hỗ trợ incident khó được ghi nhận.
- Nhóm có thể né các nhiệm vụ sửa kiến trúc hoặc giảm nợ kỹ thuật.

Một metric trở thành mục tiêu thưởng/phạt có thể bị tối ưu theo cách làm mất ý nghĩa ban đầu. Đây là lý do không nên dùng LOC như chỉ tiêu năng suất cá nhân.

## 4. Dùng metric để cải thiện hệ thống thay vì xếp hạng người

Metric hữu ích khi gắn với một quyết định cải tiến cụ thể. Mỗi dashboard nên trả lời được: vấn đề gì đang xảy ra, bằng chứng ở đâu, ai có thể cải thiện điều kiện hệ thống và làm thế nào xác nhận thay đổi có tác dụng.

### 4.1. Các nhóm metric phù hợp

| Nhóm | Ví dụ | Câu hỏi cải tiến |
| --- | --- | --- |
| Quality findings | Finding mới theo loại/severity, issue aging, confirmed ratio | Rule nào cần cải thiện? Khu vực nào cần remediation? |
| Test evidence | Line/branch coverage, test failures, flaky rate, suite availability | Test có bảo vệ hành vi quan trọng không? |
| Maintainability | Duplication, complexity, coupling hoặc debt trend | Khu vực nào khó thay đổi và cần refactor? |
| Delivery flow | PR lead time, review wait, rerun rate, queue wait | Quy trình phản hồi có đang làm chậm thay đổi không? |
| Reliability | Regression, escaped defects, incident recurrence | Kiểm soát nào đang bỏ sót vấn đề? |
| Tool reliability | Analysis success, stale result, source scope completeness | Scanner có cung cấp bằng chứng đúng và đủ không? |
| Remediation flow | Triage time, owner assignment, resolution time theo priority | Backlog có được xử lý theo rủi ro không? |

Không phải mọi nhóm đều cần đo ngay. Chọn metric gắn với mục tiêu cải tiến và khả năng thu thập đáng tin cậy. Tránh tạo dashboard nhiều số nhưng không ai dùng để ra quyết định.

### 4.2. Đo xu hướng thay vì chụp một thời điểm

Một snapshot không cho biết chất lượng đang cải thiện hay chỉ có thay đổi trong scope. Theo dõi theo kỳ:

- Finding mới và finding được giải quyết.
- Backlog mở theo priority.
- Coverage trên new code.
- Duplication/complexity theo module.
- Tỷ lệ analysis hợp lệ.
- Thời gian xử lý finding.

Đánh dấu các mốc thay đổi rule, profile, scanner version, exclusions và baseline. Nếu không, một đợt tăng finding do bật rule mới có thể bị hiểu nhầm thành codebase xuống cấp.

### 4.3. Kết hợp số liệu và bằng chứng định tính

Để hiểu nguyên nhân, cần đọc code sample, review finding, trao đổi với team và xem kiến trúc. Metric chỉ chỉ ra nơi cần điều tra; nó hiếm khi giải thích toàn bộ nguyên nhân.

Ví dụ, complexity tăng ở một module có thể do:

- Thêm một luồng nghiệp vụ mới.
- Một API legacy gom nhiều trách nhiệm.
- Thiếu abstraction được chia sẻ.
- Một nhánh xử lý exception cần thiết.
- Scanner nâng version và tính metric khác.

Chỉ xem số complexity không đủ để kết luận cần refactor hoặc ai gây ra vấn đề.

## 5. Chọn đơn vị tổng hợp phù hợp

Một số chỉ số nên được tổng hợp ở cấp module hoặc team vì đó là nơi có quyền thay đổi thiết kế và quy trình.

### 5.1. Cấp hệ thống hoặc product area

Phù hợp để xem:

- Xu hướng new findings.
- Tỷ lệ issue nghiêm trọng.
- Sức khỏe quality gate.
- Độ tin cậy analysis/test.
- Backlog theo priority.
- Tác động tới CI và release.

Mục đích là xác định xu hướng và ưu tiên đầu tư kỹ thuật.

### 5.2. Cấp repository hoặc module

Phù hợp để xem:

- Finding theo loại và severity.
- Coverage/duplication/complexity theo scope.
- Source files và analysis completeness.
- Tuổi backlog và remediation flow.
- Owner và kế hoạch cải tiến.

Đây là cấp phù hợp để lập kế hoạch kỹ thuật vì module có ranh giới và owner tương đối rõ.

### 5.3. Cấp team hoặc workflow

Phù hợp để xem:

- PR analysis latency.
- Tỷ lệ test suite bắt buộc được chạy.
- Triage coverage.
- Thời gian chờ review.
- Số lần rerun do lỗi hạ tầng.
- Tỷ lệ finding được sửa trước merge.

Mục tiêu là cải thiện cách nhóm phối hợp, cấu hình pipeline và phân bổ thời gian.

### 5.4. Cấp cá nhân

Không tạo leaderboard theo finding count, LOC, commit count hoặc số PR. Nếu cần dữ liệu cá nhân để hỗ trợ, dùng trong trao đổi riêng và có ngữ cảnh:

- Người đó đang làm việc trên khu vực nào?
- Nhiệm vụ có độ khó và mức nợ kỹ thuật ra sao?
- Có cần hỗ trợ về rule, test hoặc kiến trúc không?
- Có đóng góp qua review, mentoring, pairing hoặc incident response không?
- Các điều kiện bên ngoài nào ảnh hưởng tới công việc?

Mục đích là xác định hỗ trợ và phát triển, không biến dữ liệu scanner thành điểm số hiệu suất.

## 6. Chuẩn hóa metric trước khi so sánh

Ngay cả khi chỉ so sánh giữa module hoặc team, metric vẫn cần định nghĩa rõ. Nếu không, báo cáo có thể tạo kết luận sai.

### 6.1. Ghi rõ numerator, denominator và scope

Ví dụ:

| Metric | Cần định nghĩa |
| --- | --- |
| Finding count | Unique finding hay observation? Chỉ open hay gồm resolved? Scope nào? |
| Finding density | Finding nào được tính trên KLOC nào? Generated/test/vendor source có nằm trong mẫu số? |
| Coverage | Line hay branch? Executable lines được xác định ra sao? Report thuộc revision nào? |
| Duplication | Block tối thiểu bao nhiêu token/line? Loại file nào được tính? |
| Complexity | Cyclomatic hay cognitive? Tính theo function, file hay module? |
| Remediation time | Bắt đầu từ first seen, triage hay ticket accepted? Kết thúc khi close hay scan xác nhận resolved? |

Không nên trình bày một phần trăm hoặc tổng số mà không có định nghĩa và nguồn dữ liệu.

### 6.2. Chuẩn hóa không làm mất bối cảnh

Finding trên KLOC có thể giúp quan sát module khác quy mô, nhưng không tạo ra phép so sánh công bằng tuyệt đối. Hai module khác criticality, ngôn ngữ, tuổi đời và source mix vẫn có bối cảnh khác nhau.

Sử dụng tỷ lệ như một góc nhìn bổ sung, đồng thời hiển thị số tuyệt đối, scope, độ critical và độ tin cậy của dữ liệu. Không dùng một tỷ lệ duy nhất để xếp hạng team.

### 6.3. Theo dõi thay đổi định nghĩa

Khi scanner, analyzer, profile hoặc cách tính metric thay đổi, ghi nhận version và effective time. Có thể cần chạy lại cùng revision bằng cấu hình cũ/mới để ước lượng ảnh hưởng.

Nếu không thể làm chuỗi dữ liệu tương đương, đánh dấu discontinuity trên dashboard. Không nối hai chuỗi metric khác semantics như thể chúng cùng một phép đo.

## 7. Đo finding mà không biến thành bảng điểm

Finding nên được phân tích theo tính hữu ích, mức độ và luồng xử lý.

### 7.1. Tách finding mới và backlog hiện hữu

Theo dõi:

- New findings trên code mới.
- Existing findings trong legacy code.
- Finding được xác nhận.
- False positive và not applicable.
- Accepted risk còn hiệu lực.
- Finding đã sửa và được scan xác nhận.
- Finding mở lại.

Tách các trạng thái này để nhóm không bị áp lực làm giảm số thô bằng cách suppress hoặc đóng ticket mà chưa sửa code.

### 7.2. Phân loại theo severity và priority

Severity mô tả mức độ nghiêm trọng của vấn đề; priority phản ánh thứ tự xử lý theo bối cảnh. Một finding P1 cần owner và kế hoạch rõ. Một backlog lớn P3 có thể được xử lý theo từng phần khi nhóm thay đổi khu vực liên quan.

Không cộng mọi finding thành một điểm duy nhất. Báo cáo số lượng theo từng loại và mức ưu tiên, cùng tuổi backlog và trạng thái xử lý.

### 7.3. Đánh giá chất lượng rule

Đối với từng rule, xem:

- Số finding được tạo.
- Tỷ lệ confirmed sau triage.
- Tỷ lệ false positive/not applicable.
- Mức độ nghiêm trọng của finding được xác nhận.
- Thời gian triage.
- Runtime và phạm vi ngôn ngữ/framework.
- Positive/negative fixtures.

Đây là dữ liệu để cải thiện scanner configuration và hướng dẫn developer. Không dùng số finding theo rule để kết luận ai viết code kém.

## 8. Đo LOC với mục đích giới hạn

LOC vẫn có thể hữu ích trong một số phân tích kỹ thuật, nhưng cần nêu rõ nó chỉ là một đặc điểm về quy mô source.

### 8.1. Trường hợp LOC có thể hữu ích

- Ước lượng quy mô module hoặc source scope.
- Kiểm tra scanner có đột ngột bỏ sót một phần lớn source không.
- Theo dõi tỷ lệ finding trên quy mô code trong cùng một phạm vi đã định nghĩa.
- Nhận diện module tăng trưởng nhanh cần xem lại ranh giới.
- Ước lượng phạm vi refactor ở cấp hệ thống.

### 8.2. Trường hợp không nên dùng LOC

- Xếp hạng developer theo số dòng thêm/xóa.
- Đánh giá năng suất hoặc mức độ chăm chỉ.
- So sánh ngôn ngữ hoặc framework khác nhau.
- Đánh giá chất lượng thiết kế.
- Đánh giá giá trị của review, mentoring, test design hoặc incident response.
- Đặt quota số dòng phải viết mỗi sprint.

### 8.3. Ghi rõ cách đếm

Nếu dùng LOC trong dashboard kỹ thuật, ghi rõ:

- Physical lines hay logical statements.
- Blank/comment lines có được tính không.
- Generated/vendor/test source có nằm trong scope không.
- Công cụ và version đếm.
- Thời điểm và commit được đo.

Khi so sánh trước/sau, phải giữ cùng cách đếm và source scope. Một thay đổi formatter hoặc generator có thể làm LOC thay đổi mà không có thay đổi tương ứng về chức năng.

## 9. Tránh metric gaming và tác dụng phụ

Khi một metric gắn với thưởng, phạt hoặc xếp hạng, người thực hiện có thể tối ưu con số thay vì mục tiêu kỹ thuật. Điều này không nhất thiết xuất phát từ ý đồ xấu; nó có thể là phản ứng tự nhiên với incentive.

### 9.1. Hành vi có thể phát sinh

| Metric bị dùng sai | Hành vi có thể phát sinh | Tác hại |
| --- | --- | --- |
| Số finding | Tắt rule, thêm suppression hoặc tránh module có legacy debt. | Rủi ro bị che và dữ liệu mất độ tin cậy. |
| LOC tăng | Viết dài, tạo boilerplate hoặc chia nhỏ thay đổi. | Code khó bảo trì và review hơn. |
| LOC giảm | Né thêm test hoặc refactor cần thiết để không bị xem là giảm output. | Chất lượng và khả năng bảo vệ hành vi suy giảm. |
| Số commit/PR | Chia nhỏ thay đổi không cần thiết. | Tăng overhead review và pipeline. |
| Coverage percentage | Viết assertion yếu hoặc test chỉ chạy qua code mà không xác minh behavior. | Con số tăng nhưng defect vẫn tồn tại. |
| Số issue đóng | Đóng ticket trước khi scan xác nhận hoặc chuyển sang accepted risk. | Backlog trông tốt hơn nhưng vấn đề chưa được xử lý. |
| Thời gian remediation | Chọn finding dễ để đóng nhanh. | Vấn đề khó và quan trọng bị trì hoãn. |

### 9.2. Nguyên tắc giảm gaming

- Không gắn một metric đơn lẻ với thưởng/phạt cá nhân.
- Dùng nhiều nguồn bằng chứng và đánh giá theo bối cảnh.
- Công khai định nghĩa, mẫu số và giới hạn metric.
- Theo dõi cả chất lượng và tác động phụ.
- Review các thay đổi rule, exclusion và suppression.
- Đánh giá kết quả ở cấp nhóm/hệ thống khi trách nhiệm mang tính cộng tác.
- Cho phép nhóm giải thích các thay đổi hợp lệ.
- Không tạo quota LOC, commit hoặc finding count.

### 9.3. Không biến dashboard thành công cụ giám sát cá nhân

Dashboard continuous inspection nên phục vụ kỹ thuật: tìm module có rủi ro, rule cần tuning, test gap và pipeline bottleneck. Không nên công khai bảng thứ hạng tên developer theo số cảnh báo, LOC, complexity hoặc số issue đã đóng.

Nếu cần điều tra một thay đổi cụ thể, người có trách nhiệm có thể xem commit, review và finding liên quan. Việc truy vết đó phục vụ xử lý vấn đề kỹ thuật, không tự động trở thành kết luận hiệu suất cá nhân.

## 10. Xây dựng scorecard cải tiến ở cấp nhóm

Một scorecard hữu ích kết hợp kết quả chất lượng, độ tin cậy quy trình và năng lực xử lý.

Ví dụ:

| Mục tiêu | Metric | Cách đọc |
| --- | --- | --- |
| Không tạo thêm rủi ro mới | New P1/P0 findings trên PR | Theo dõi theo module và xu hướng, xem xét finding đã xác nhận. |
| Tăng bằng chứng test | New-code coverage và required suite availability | Xem cùng test quality và behavior assertions. |
| Giảm nợ kỹ thuật có chọn lọc | Backlog P1/P2 theo module, duplication/complexity trend | Ưu tiên khu vực critical và code đang được thay đổi. |
| Triage đúng hạn | Triage coverage và age theo priority | Đánh giá flow ở cấp nhóm, không gắn với cá nhân. |
| Giữ phản hồi nhanh | PR analysis p95 và queue wait | Tìm bottleneck của CI/scanner. |
| Tăng độ tin cậy công cụ | Analysis success, scope completeness, report freshness | Không dùng kết quả thiếu evidence làm pass. |

Scorecard cần có mục tiêu và owner cấp nhóm. Nó không phải một công thức cộng điểm để xếp hạng team; các chỉ số có thể xung đột và cần được giải thích.

### 10.1. Cân bằng leading và lagging indicators

Leading indicators là tín hiệu sớm về khả năng quy trình hoạt động, ví dụ test suite chạy đủ, finding được triage, rule mapping hợp lệ và review hoàn tất.

Lagging indicators là kết quả đã xảy ra, ví dụ escaped defects, incident, regression hoặc backlog tồn đọng.

Chỉ nhìn lagging indicators có thể khiến nhóm biết vấn đề quá muộn. Chỉ nhìn leading indicators có thể tạo cảm giác an toàn dù defect vẫn lọt ra production. Kết hợp cả hai để đánh giá hệ thống.

### 10.2. Không tối ưu một metric làm hại metric khác

Coverage tăng nhưng test flaky cũng tăng không phải cải thiện rõ ràng. Finding đóng nhanh nhưng reopen rate cao có thể chỉ ra remediation chưa bền. Queue wait giảm vì bỏ bớt rule bắt buộc không phải tối ưu hợp lệ.

Review scorecard như một tập tín hiệu có quan hệ với nhau, không phải danh sách mục tiêu độc lập.

## 11. Ví dụ: hai module có số cảnh báo khác nhau

Giả sử module A là một service legacy có 80.000 LOC, nhiều rule cũ và 240 finding đang mở. Module B là service mới có 12.000 LOC và 25 finding đang mở.

Không thể kết luận team A làm việc kém hơn team B. Trước khi đánh giá, cần hỏi:

- Hai module có dùng cùng scanner/profile/version không?
- Source scope và exclusions có giống nhau không?
- Finding của A có phần lớn là existing debt không?
- Module A có nhiều security/correctness finding hay chủ yếu maintainability?
- Team A có đang giảm backlog và ngăn new findings không?
- Module B có thực sự được phân tích đủ và có test evidence không?
- Độ critical, lịch sử và độ phức tạp nghiệp vụ có tương đương không?

Một báo cáo tốt có thể cho thấy:

- Module A có 240 finding cũ, nhưng chỉ 4 finding mới trong kỳ; 3 finding P1 đã được xử lý và scan xác nhận.
- Module B có 25 finding, nhưng analysis scope chỉ bao phủ một phần source do cấu hình chưa hoàn chỉnh.

Trong trường hợp này, số tổng của A cao hơn nhưng quy trình kiểm soát có thể đang hoạt động tốt hơn. B cần sửa scope trước khi dùng kết quả để đánh giá.

## 12. Ví dụ: LOC giảm nhưng chất lượng cải thiện

Một nhóm refactor module xử lý đơn hàng:

- Xóa 1.200 dòng logic trùng lặp.
- Tạo một abstraction dùng chung.
- Thêm test cho các nhánh lỗi quan trọng.
- Giảm complexity của một số function.
- Coverage trên new code tăng.
- Số finding maintainability trong khu vực refactor giảm.

LOC giảm không phải dấu hiệu năng suất thấp. Nó có thể là bằng chứng của việc loại bỏ lặp lại và giảm chi phí bảo trì. Cần xác minh behavior, test và review thay đổi để kết luận cải thiện có bền vững không.

## 13. Quy trình review metric trong buổi cải tiến

Một buổi review nên bắt đầu từ câu hỏi cải tiến thay vì bắt đầu bằng bảng xếp hạng.

### Bước 1: Nêu mục tiêu

Ví dụ: giảm finding security mới trong module identity hoặc giảm thời gian PR analysis p95.

### Bước 2: Kiểm tra độ tin cậy dữ liệu

Xác nhận analysis, source scope, baseline, profile, test report và metric definitions. Nếu dữ liệu không đầy đủ, ghi nhận giới hạn trước khi diễn giải.

### Bước 3: Xem xu hướng và phân nhóm

Phân tích theo module, issue type, severity, priority và thời gian. Tách new findings khỏi existing backlog.

### Bước 4: Tìm nguyên nhân

Đọc finding mẫu, code context, review feedback, pipeline logs và phản hồi của developer. Không suy đoán nguyên nhân từ một con số tổng.

### Bước 5: Chọn hành động ở cấp hệ thống/nhóm

Ví dụ: bổ sung fixture cho rule, sửa source mapping, thêm test template, dành thời gian remediation hoặc tối ưu queue.

### Bước 6: Xác định cách kiểm chứng

Đặt metric kết quả, phạm vi, kỳ đo và owner. Nêu tác dụng phụ cần theo dõi.

### Bước 7: Review sau thay đổi

So sánh trên cùng scope/baseline khi có thể. Ghi nhận thay đổi policy/tool để giải thích discontinuity.

## 14. Quyền riêng tư và quản trị dữ liệu đo lường

Metrics có thể liên kết với commit author, reviewer hoặc ticket. Tổ chức cần quy định mục đích thu thập, ai được truy cập và thời hạn lưu.

Nguyên tắc phù hợp:

- Thu thập dữ liệu cần thiết cho mục tiêu chất lượng và vận hành.
- Ưu tiên tổng hợp theo module/team thay vì hồ sơ cá nhân.
- Hạn chế quyền truy cập dữ liệu có thể nhận diện cá nhân.
- Không dùng dữ liệu scanner làm hệ thống chấm điểm nhân sự tự động.
- Giải thích mục đích và giới hạn của metric cho người tham gia.
- Cho phép xem nguồn dữ liệu và sửa lỗi mapping.
- Có quy trình phản hồi khi dashboard gán nhầm ownership.
- Tuân thủ chính sách dữ liệu nội bộ và quy định áp dụng.

Nếu một finding được gán cho sai module hoặc tác giả do rename, merge, generated code hay ownership mapping, cần sửa dữ liệu nguồn hoặc mapping. Không dùng dữ liệu đã biết là sai để đưa ra quyết định về con người.

## 15. Những câu hỏi nên hỏi thay cho “ai có nhiều cảnh báo nhất?”

| Câu hỏi nên tránh | Câu hỏi hữu ích hơn |
| --- | --- |
| Ai tạo ra nhiều finding nhất? | Module nào đang có nhiều finding mới đã xác nhận và nguyên nhân là gì? |
| Ai viết nhiều LOC nhất? | Thay đổi nào tạo giá trị, giảm rủi ro hoặc làm hệ thống dễ bảo trì hơn? |
| Ai đóng được nhiều issue nhất? | Backlog theo priority đang được xử lý bền vững tới đâu? |
| Team nào có coverage cao nhất? | Test có kiểm tra đúng behavior quan trọng và report có cùng scope không? |
| Ai có nhiều complexity nhất? | Function hoặc module nào khó thay đổi và cần cải thiện thiết kế? |
| Ai làm PR nhanh nhất? | Quy trình review, CI và phối hợp đang tạo thời gian chờ ở đâu? |
| Ai có ít cảnh báo nhất? | Analysis có đầy đủ, profile có đúng và các issue có được triage không? |

Những câu hỏi mới tập trung vào điều kiện kỹ thuật và quy trình mà nhóm có thể cải thiện. Chúng cũng tạo không gian để giải thích bối cảnh thay vì quy kết cá nhân từ số liệu.

## 16. Những sai lầm thường gặp

**Xếp hạng developer theo số finding:** bỏ qua scope, legacy debt, rule và độ khó. Tổng hợp finding theo module/loại/priority và dùng để cải thiện hệ thống.

**Xem LOC là output:** khuyến khích viết thêm code và phạt refactor. Dùng LOC chỉ như một đặc điểm quy mô có định nghĩa rõ.

**So sánh team bằng tổng số cảnh báo:** module lớn hoặc có rule coverage tốt có thể có count cao hơn. Chuẩn hóa scope và xem nhiều chiều.

**Dùng finding thô chưa triage:** false positive và duplicate làm sai lệch. Tách confirmed, false positive, accepted risk và needs investigation.

**Bỏ qua legacy debt:** người làm module cũ bị bất lợi. Tách new code, existing code và changed legacy code.

**Dùng một tỷ lệ density để xếp hạng:** denominator không loại bỏ khác biệt về criticality, ngôn ngữ và độ phức tạp. Dùng tỷ lệ như tín hiệu bổ sung.

**Thưởng theo coverage percentage:** có thể tạo test yếu chỉ để tăng số. Xem test behavior, assertion và defect escape cùng coverage.

**Đếm issue đóng như thành tích cá nhân:** issue có thể được gộp, chuyển trạng thái hoặc xử lý bởi nhiều người. Đánh giá remediation flow ở cấp nhóm.

**Không ghi nhận thay đổi scanner/profile:** trend bị hiểu nhầm. Version hóa cấu hình và đánh dấu thời điểm hiệu lực.

**Công khai leaderboard:** tạo cạnh tranh không lành mạnh và giảm hợp tác. Dùng dashboard để tìm vấn đề kỹ thuật, không để xếp hạng người.

**Bỏ qua công việc khó đo:** review, mentoring, thiết kế, incident response và hỗ trợ đồng đội không hiện đầy đủ trong LOC hoặc finding count. Dùng trao đổi và bằng chứng đa chiều.

## 17. Checklist sử dụng metric có trách nhiệm

- [ ] Mục đích đo lường được nêu rõ trước khi chọn metric.
- [ ] Metric được gắn với đơn vị phù hợp: system, module, team, workflow hoặc change.
- [ ] Không dùng số finding hoặc LOC để xếp hạng cá nhân.
- [ ] Finding mới được tách khỏi legacy backlog.
- [ ] Finding thô được phân biệt với confirmed, false positive, accepted risk và duplicate.
- [ ] Rule/profile, scanner version, source scope và baseline được ghi nhận.
- [ ] Metric có numerator, denominator, unit và source rõ ràng.
- [ ] Coverage được xem cùng test quality và behavior evidence.
- [ ] LOC chỉ dùng cho mục đích quy mô/phân tích kỹ thuật có giới hạn.
- [ ] Trend được xem theo thời gian và có marker cho thay đổi cấu hình.
- [ ] Dashboard không tạo leaderboard cá nhân hoặc quota LOC/commit.
- [ ] Scorecard kết hợp leading và lagging indicators.
- [ ] Các metric xung đột được xem xét cùng nhau.
- [ ] Kết quả định lượng được bổ sung bằng code review và bối cảnh định tính.
- [ ] Hành động cải tiến có owner, thời hạn và cách kiểm chứng.
- [ ] Dữ liệu có thể nhận diện cá nhân được quản trị theo mục đích và quyền truy cập.
- [ ] Mapping sai hoặc dữ liệu không đầy đủ có thể được phản hồi và sửa.

Số cảnh báo và số dòng mã có thể cung cấp một phần thông tin về codebase, nhưng không đo được năng lực hay giá trị đóng góp của một cá nhân. Dùng chúng để hiểu phạm vi, xu hướng và cơ hội cải tiến ở cấp hệ thống; kết hợp severity, test evidence, remediation flow, độ tin cậy scanner và phản hồi của nhóm. Khi metric không bị biến thành bảng điểm, continuous inspection có thể giúp tổ chức cải thiện chất lượng mã mà vẫn khuyến khích refactor, hợp tác và giải quyết những vấn đề khó.
