# Kết hợp tự động hóa với trách nhiệm của người đánh giá mã

Kiểm tra chất lượng mã liên tục kết hợp công cụ tự động với đánh giá của con người. Scanner, rule, quality profile, test, coverage, duplication, complexity và quality gate có thể kiểm tra nhất quán nhiều thay đổi, phát hiện mẫu rủi ro và cung cấp bằng chứng ngay trong commit hoặc pull request (PR). Tuy nhiên, chúng không tự hiểu đầy đủ mục đích nghiệp vụ, quyết định kiến trúc, bối cảnh vận hành hoặc mọi hệ quả của một thay đổi.

Người đánh giá mã (reviewer) chịu trách nhiệm xem xét ý định và tác động của thay đổi, đánh giá bằng chứng do công cụ cung cấp, đặt câu hỏi về các vùng rủi ro và quyết định liệu thay đổi có đáp ứng yêu cầu để tích hợp hay không. Tự động hóa giúp reviewer tập trung vào vấn đề cần suy xét; reviewer giúp kết quả tự động được diễn giải đúng bối cảnh. Hai phần việc bổ sung cho nhau và cần được thiết kế thành một quy trình thống nhất.

Trong module **Continuous Inspection Fundamentals**, nhóm sử dụng rule, quality profile, quality gate và các chỉ số như coverage, duplication, complexity để hỗ trợ review. Mục tiêu là tạo phản hồi sớm, rõ ràng và có thể hành động, đồng thời giữ trách nhiệm quyết định ở đúng vai trò: công cụ cung cấp phép kiểm tra và dữ liệu; người có trách nhiệm review đánh giá ý nghĩa, rủi ro và ngoại lệ.

## 1. Vai trò khác nhau của automation và reviewer

Tự động hóa phù hợp với các phép kiểm tra có thể mô tả bằng quy tắc rõ ràng và thực hiện lặp lại. Reviewer phù hợp với việc hiểu ý định, cân nhắc trade-off và đánh giá các tác động cần phán đoán.

| Hoạt động | Automation hỗ trợ | Reviewer chịu trách nhiệm |
|---|---|---|
| Coding rules | Phát hiện mẫu vi phạm rule, vị trí và mức độ theo profile | Xác định phát hiện có đúng ngữ cảnh không, cách sửa có phù hợp không |
| Build và tests | Chạy lệnh, báo lỗi, lưu test results | Đánh giá test có bao phủ hành vi quan trọng và assertion có đủ ý nghĩa không |
| Coverage | Đo dòng/nhánh được thực thi theo cấu hình | Xem phần chưa cover có rủi ro không, test có xác minh đúng hành vi không |
| Duplication | Phát hiện clone block và tính measures | Quyết định đoạn mã có cùng ý nghĩa, có nên trích xuất hay giữ độc lập |
| Complexity | Đo các metric và cảnh báo vùng phức tạp | Đánh giá khả năng hiểu, testability, dependency và nhu cầu refactor |
| Security analysis | Nhận diện mẫu nguy hiểm, dependency hoặc luồng dữ liệu đáng ngờ | Đánh giá khả năng khai thác, tác động và biện pháp xử lý phù hợp |
| Quality gate | Đối chiếu measures/issues với điều kiện đã cấu hình | Xem gate có phản ánh đúng chính sách và bằng chứng của PR không |
| Architecture | Một số công cụ có thể kiểm tra dependency hoặc quy ước cấu trúc | Đánh giá ranh giới module, coupling, khả năng mở rộng và trade-off |
| Business behavior | Chạy test theo kịch bản đã mã hóa | Xác nhận thay đổi đáp ứng yêu cầu nghiệp vụ và trường hợp chưa được mô tả |

Ranh giới này không tuyệt đối. Công cụ có thể hỗ trợ một số kiểm tra kiến trúc; reviewer có thể dùng checklist và dữ liệu định lượng. Điều quan trọng là không giao cho metric một kết luận vượt quá điều nó đo được.

### 1.1. Automation trả lời câu hỏi có thể kiểm tra lặp lại

Ví dụ, scanner có thể xác định một hàm vượt ngưỡng complexity, một clone block xuất hiện ở hai file, hoặc coverage trên mã mới thấp hơn điều kiện gate. Những kết quả này có thể tái chạy trên cùng source và cấu hình.

Nhưng scanner không tự biết liệu hai đoạn mã giống nhau có thuộc hai chính sách nghiệp vụ độc lập hay không; coverage cao có chứng minh test xác nhận đúng kết quả không; hay việc giảm complexity có làm API khó hiểu hơn không. Những câu hỏi này cần reviewer đọc mã và hiểu bối cảnh.

### 1.2. Reviewer không cần lặp lại mọi phép đo bằng mắt

Reviewer nên tin cậy có điều kiện vào kết quả của pipeline đã được cấu hình và kiểm soát. Không cần tự đếm dòng coverage hoặc tìm lại toàn bộ clone block nếu công cụ đã cung cấp dữ liệu đáng tin. Thời gian review nên tập trung vào tính đúng đắn, rủi ro, thiết kế, trường hợp biên và những điểm mà automation không thể kết luận.

Nếu kết quả công cụ có vẻ bất thường, reviewer cần yêu cầu kiểm tra cấu hình, revision, report hoặc false positive thay vì bỏ qua cảnh báo một cách tùy tiện.

## 2. Automation cung cấp bằng chứng, không tự hiểu ý định

Một phép kiểm tra tự động chỉ đánh giá những gì đã được cấu hình và dữ liệu nó nhận được. Phạm vi đó có thể bao gồm source, bytecode, test report, coverage, dependency, rule profile và baseline.

Ví dụ:

- Coverage 90% cho biết phần tử mã được tính theo công cụ đã được thực thi ở mức tương ứng. Nó không chứng minh test có assertion đúng hoặc mọi yêu cầu đã được kiểm tra.
- Duplication 2% cho biết tỷ lệ mã được nhận diện là trùng theo thuật toán và scope. Nó không chứng minh mọi clone đều nên được trích xuất thành abstraction.
- Complexity thấp cho biết metric theo quy tắc công cụ thấp. Nó không bảo đảm dependency ít, trạng thái dễ kiểm soát hoặc logic nghiệp vụ dễ hiểu.
- Quality gate pass cho biết điều kiện đã cấu hình được thỏa mãn. Nó không chứng minh phần mềm không có lỗi hoặc không còn nợ kỹ thuật.
- Không có security finding không chứng minh hệ thống không có lỗ hổng; phạm vi analyzer, rule và khả năng phát hiện đều có giới hạn.

Reviewer phải đọc kết quả trong phạm vi nó hỗ trợ, xem source và test, rồi kết hợp kiến thức về yêu cầu, kiến trúc và vận hành.

## 3. Những quyết định cần trách nhiệm của con người

Một PR có thể pass mọi check tự động nhưng vẫn cần thay đổi trước khi merge. Ví dụ, thuật toán có thể chạy đúng theo test hiện có nhưng xử lý sai quy tắc hoàn tiền; API mới có thể làm lộ dữ liệu nhạy cảm; hoặc một abstraction được tạo ra khiến hai module nghiệp vụ phụ thuộc chặt vào nhau.

Reviewer cần xem xét ít nhất các nhóm câu hỏi sau:

### 3.1. Đúng yêu cầu và hành vi nghiệp vụ

- Thay đổi có giải quyết đúng vấn đề được mô tả không?
- Quy tắc nghiệp vụ, quyền hạn và điều kiện biên có được giữ đúng không?
- Các trạng thái lỗi, dữ liệu thiếu, dữ liệu không hợp lệ và thao tác lặp có được xử lý không?
- Có trường hợp nào ngoài happy path cần được kiểm tra?
- Kết quả và side effect có đúng với kỳ vọng của người dùng/hệ thống khác không?

### 3.2. Thiết kế và kiến trúc

- Trách nhiệm của module có rõ không?
- Thay đổi có tạo coupling không cần thiết hoặc vòng phụ thuộc không?
- API và data contract có tương thích với consumer hiện tại không?
- Abstraction mới có thể hiện đúng khái niệm nghiệp vụ không?
- Cấu hình, feature flag và migration có thể vận hành và rollback không?

### 3.3. Bảo mật và dữ liệu

- Quyền truy cập được kiểm tra ở đúng ranh giới không?
- Dữ liệu đầu vào có được xác thực và chuẩn hóa phù hợp không?
- Log có vô tình ghi secret hoặc dữ liệu cá nhân không?
- Có thay đổi về mã hóa, lưu trữ, truyền dữ liệu hoặc quyền service không?
- Các phát hiện bảo mật đã được xác minh và xử lý đúng trạng thái chưa?

### 3.4. Vận hành và khả năng phục hồi

- Có timeout, retry, idempotency và xử lý lỗi phù hợp không?
- Thay đổi có làm tăng tải, độ trễ hoặc chi phí vận hành không?
- Có metric/log/trace cần thiết để điều tra sự cố không?
- Migration có an toàn khi deploy từng bước không?
- Nếu rollout thất bại, nhóm có thể rollback hoặc tắt tính năng không?

Automation có thể kiểm tra một phần các câu hỏi này nếu đã được mã hóa thành test hoặc rule. Reviewer vẫn cần đánh giá tổng thể và những trường hợp chưa được mô hình hóa.

## 4. Đọc kết quả tự động trước khi review mã

Một quy trình review hiệu quả bắt đầu bằng việc hiểu trạng thái CI và các phát hiện liên quan. Reviewer nên xác nhận kết quả thuộc đúng commit/PR, không phải một lần chạy cũ.

### 4.1. Xác minh revision và trạng thái

Trước khi diễn giải kết quả:

- Kiểm tra commit SHA của PR head hoặc merge result theo chính sách repository.
- Xác nhận build, test, scanner và quality gate thuộc đúng revision.
- Kiểm tra report coverage và task analysis được tạo từ cùng source.
- Xác định check nào pass, fail, pending, skipped hoặc unknown.
- Xem quality profile, baseline và scope có thay đổi so với lần chạy trước không.

Kết quả của commit cũ không thể thay thế check của commit mới. Nếu CI chưa hoàn tất hoặc dữ liệu không khớp, reviewer cần yêu cầu kết quả hợp lệ trước khi kết luận.

### 4.2. Phân biệt trạng thái thực thi và trạng thái chất lượng

| Trạng thái | Ý nghĩa | Hành động review |
|---|---|---|
| Build pass | Các bước build đã cấu hình hoàn tất | Tiếp tục xem test và analysis |
| Test pass | Các test đã chạy và đạt assertion | Kiểm tra test có phù hợp với yêu cầu thay đổi không |
| Scanner complete | Phân tích đã thực thi/gửi và hoàn tất theo chế độ công cụ | Xem issue, measures và gate result |
| Quality gate pass | Các điều kiện gate đã cấu hình được đáp ứng | Tiếp tục review phần con người cần đánh giá |
| Quality gate fail | Một hoặc nhiều điều kiện gate không đạt | Xem điều kiện, issue và measures cụ thể |
| Pending/unknown | Chưa có bằng chứng cuối hoặc không xác định được | Chờ hoặc điều tra, không tự coi là pass |
| Skipped | Check không chạy theo điều kiện hoặc policy | Xác minh lý do và chính sách merge có cho phép không |

Build pass, scanner complete và quality gate pass là các kết quả khác nhau. Reviewer không nên dùng một trạng thái thay thế cho trạng thái khác.

## 5. Thiết kế phản hồi tự động hữu ích cho developer

Một finding chỉ hữu ích khi người nhận hiểu vấn đề ở đâu, vì sao đáng quan tâm và nên làm gì tiếp theo. Quá nhiều cảnh báo chung chung hoặc lặp lại sẽ khiến developer bỏ qua cả những cảnh báo quan trọng.

Một phản hồi tốt nên có:

1. **Vị trí:** file, dòng, symbol hoặc clone locations chính xác.
2. **Quy tắc/metric:** rule ID, tên rule hoặc measure được đánh giá.
3. **Mô tả:** hành vi hoặc cấu trúc nào đang bị cảnh báo.
4. **Tác động:** rủi ro hoặc chi phí bảo trì có thể xảy ra.
5. **Bằng chứng:** luồng dữ liệu, nhánh, giá trị đo hoặc đoạn mã liên quan.
6. **Hướng xử lý:** gợi ý sửa hoặc tài liệu giải thích, nếu có.
7. **Mức ưu tiên:** severity hoặc điều kiện gate bị ảnh hưởng.
8. **Ngữ cảnh:** finding mới hay cũ, thuộc commit nào và baseline nào.

### 5.1. Phản hồi nên gắn với thay đổi cụ thể

PR feedback nên tập trung vào issue mới hoặc dòng mã liên quan đến diff nếu công cụ hỗ trợ. Một danh sách dài issue lịch sử không giúp reviewer hiểu tác động của PR hiện tại. Issue cũ vẫn cần có trong dashboard/backlog để nhóm quản lý nợ kỹ thuật, nhưng cần tách khỏi phản hồi cho thay đổi mới.

### 5.2. Ưu tiên ít nhưng có ý nghĩa

Không phải mọi finding đều có cùng mức độ. Nên làm nổi bật vấn đề có thể gây lỗi, lỗ hổng, vi phạm gate hoặc ảnh hưởng lớn. Code smell mức thấp có thể được tổng hợp hoặc đưa vào backlog nếu không cần chặn PR.

### 5.3. Tránh thông báo trùng lặp

Nếu một issue xuất hiện trong scanner report, PR annotation và dashboard, nên liên kết các vị trí về cùng một finding hoặc cung cấp đường dẫn rõ ràng. Nhiều thông báo giống nhau làm tăng nhiễu mà không tăng thông tin.

### 5.4. Gợi ý phải an toàn và có thể kiểm tra

Một quick fix có thể giúp developer sửa nhanh, nhưng không nên tự áp dụng thay đổi lớn mà không review. Gợi ý cần được xem là đề xuất. Người viết mã phải hiểu tác động, chạy test và chịu trách nhiệm với diff cuối cùng.

## 6. Reviewer diễn giải các metric như thế nào?

Các metric giúp tìm vùng cần chú ý, nhưng mỗi metric chỉ phản ánh một khía cạnh.

| Metric | Automation có thể cho biết | Reviewer cần đánh giá thêm |
|---|---|---|
| Line/branch coverage | Phần tử mã đã được thực thi theo report | Assertion có xác minh hành vi đúng? Nhánh quan trọng có test không? |
| Duplication | Clone block, duplicated lines và tỷ lệ theo scope | Các đoạn có cùng ý nghĩa và vòng đời thay đổi không? |
| Cyclomatic complexity | Số đường đi độc lập ước lượng theo công thức | Các nhánh có dễ hiểu, dễ kiểm thử và đúng nghiệp vụ không? |
| Cognitive complexity | Mức khó đọc theo quy tắc analyzer | Cấu trúc có thể đơn giản hóa mà không làm luồng phân tán không? |
| Code smells | Mẫu cấu trúc đáng xem xét | Có thực sự gây chi phí/rủi ro trong ngữ cảnh này không? |
| Vulnerabilities | Mẫu rủi ro được rule phát hiện | Có khả năng khai thác, mức tác động và biện pháp xử lý nào? |
| New-code measures | Chỉ số trong phạm vi mã mới theo baseline | Baseline và branch mapping có đúng với PR không? |

### 6.1. Coverage cao nhưng test yếu

Một test có thể gọi hàm, chạy qua nhánh và không kiểm tra kết quả. Coverage tăng nhưng test không bảo vệ hành vi. Reviewer cần đọc tên test, dữ liệu đầu vào, assertion và trường hợp thất bại.

Ví dụ test gọi `calculateRefund()` nhưng chỉ xác nhận hàm không ném exception. Nếu yêu cầu là số tiền hoàn phải đúng theo trạng thái đơn hàng, test cần kiểm tra giá trị và side effect tương ứng.

### 6.2. Duplication không phải lúc nào cũng cần loại bỏ

Hai đoạn mã giống nhau có thể thuộc hai chính sách nghiệp vụ độc lập. Reviewer cần xem ý nghĩa, ownership và vòng đời thay đổi trước khi yêu cầu abstraction. Một abstraction quá tổng quát có thể tạo coupling lớn hơn chi phí duplication ban đầu.

### 6.3. Complexity thấp không tự bảo đảm thiết kế tốt

Chia một hàm lớn thành nhiều helper có thể giảm metric tại từng hàm nhưng làm luồng xử lý khó theo dõi. Reviewer nên xem tổng thể module, dependency, tên hàm và khả năng kiểm thử.

## 7. Phân loại phản hồi: chặn, yêu cầu sửa hay ghi nhận

Một quy trình review cần thống nhất cách xử lý phản hồi để tránh mỗi reviewer dùng tiêu chuẩn khác nhau.

| Loại phản hồi | Khi dùng | Kỳ vọng |
|---|---|---|
| Blocker | Lỗi build/test bắt buộc, security risk nghiêm trọng, gate bắt buộc fail hoặc hành vi sai rõ ràng | Không merge cho đến khi có cách xử lý được chấp nhận |
| Required change | Vấn đề có ảnh hưởng đáng kể đến correctness, maintainability hoặc contract | Developer sửa hoặc trao đổi và đưa ra phương án thay thế được reviewer chấp thuận |
| Suggestion | Cải thiện readability, naming hoặc cấu trúc có lợi nhưng không bắt buộc | Developer cân nhắc; có thể tạo follow-up nếu phù hợp |
| Question/clarification | Reviewer chưa hiểu ý định hoặc cần bằng chứng | Tác giả giải thích, bổ sung test/tài liệu hoặc chỉnh code |
| Accepted exception | Có lý do rõ ràng để giữ finding/rủi ro trong phạm vi được phê duyệt | Ghi reason, owner, evidence và thời điểm review theo quy trình |

Tên trạng thái cụ thể có thể khác theo nền tảng SCM. Điều quan trọng là nhóm hiểu phản hồi nào ngăn merge và ai có quyền chấp nhận ngoại lệ.

### 7.1. Không biến mọi suggestion thành blocker

Nếu mọi góp ý nhỏ đều chặn merge, thời gian review tăng và developer khó phân biệt vấn đề quan trọng. Reviewer nên nêu rõ đâu là yêu cầu bắt buộc và đâu là đề xuất cải thiện.

### 7.2. Không hạ blocker thành suggestion để giữ tiến độ

Ngược lại, nếu phát hiện lỗi có thể gây mất dữ liệu hoặc bypass quyền truy cập, không nên ghi như một ý kiến tùy chọn. Mức độ phản hồi phải phản ánh rủi ro và chính sách của nhóm.

## 8. Quy trình phối hợp automation và human review

Một quy trình PR có thể được tổ chức như sau:

```mermaid
flowchart TD
    A[Developer tạo PR] --> B[CI build và test]
    B --> C[Scanner chạy rule và measures]
    C --> D[Server tính quality gate]
    D --> E[Publish findings/checks cho đúng commit]
    E --> F{Các check bắt buộc hợp lệ?}
    F -->|Không| G[Developer điều tra và xử lý]
    G --> B
    F -->|Có| H[Reviewer đọc diff và bằng chứng]
    H --> I{Đạt yêu cầu về hành vi, thiết kế và rủi ro?}
    I -->|Không| J[Feedback và yêu cầu chỉnh sửa]
    J --> B
    I -->|Có| K[Approve theo chính sách]
    K --> L[Merge]
```

Đây là luồng khái niệm. Một số nhóm cho phép review song song với CI; một số yêu cầu check hoàn tất trước khi review. Dù chọn cách nào, reviewer cần biết check nào đã hoàn tất và kết quả thuộc commit nào.

### 8.1. Developer chuẩn bị PR

Tác giả nên mô tả mục tiêu, phạm vi, rủi ro và cách kiểm thử. PR description cần giúp reviewer hiểu tại sao thay đổi được thực hiện, thay đổi hành vi nào và có điểm nào cần chú ý.

Tác giả cũng cần đọc feedback tự động trước khi yêu cầu review, xử lý finding hợp lệ và ghi rõ ngoại lệ có phê duyệt. Không nên giao cho reviewer nhiệm vụ phát hiện lại mọi lỗi mà CI đã chỉ ra.

### 8.2. Automation chạy và công bố bằng chứng

CI build, chạy test, tạo report, scanner và quality gate theo cấu hình. Các check phải gắn với đúng commit/merge result. Nếu dữ liệu thiếu, pending hoặc stale, trạng thái cần được hiển thị rõ thay vì mặc định pass.

### 8.3. Reviewer xem xét diff và bối cảnh

Reviewer đọc mục tiêu PR, diff, test, kết quả scanner và các vùng rủi ro. Bắt đầu từ thay đổi có tác động lớn, sau đó xem các finding và metric liên quan. Nếu cần, reviewer yêu cầu thêm bằng chứng như test, log, sơ đồ hoặc giải thích về quyết định thiết kế.

### 8.4. Developer phản hồi và cập nhật

Tác giả trả lời từng comment, sửa code hoặc giải thích quyết định. Khi có commit mới, các check bắt buộc phải được cập nhật cho revision mới. Reviewer cần xem lại phần diff thay đổi và xác nhận các phản hồi đã được xử lý.

### 8.5. Approve và merge

Approval là quyết định của người có trách nhiệm theo chính sách repository. Việc approve không được dùng để bỏ qua required check, trừ khi quy trình ngoại lệ được phê duyệt rõ ràng. Tương tự, quality gate pass không tự thay thế human approval nếu repository yêu cầu review.

## 9. Trách nhiệm của từng vai trò

Phân định trách nhiệm rõ giúp tránh việc mọi người nghĩ người khác đã kiểm tra.

| Vai trò | Trách nhiệm chính |
|---|---|
| Developer/author | Hiểu yêu cầu, viết mã và test, đọc feedback tự động, giải thích thay đổi và xử lý comment |
| Reviewer | Đánh giá correctness, design, security, edge cases và bằng chứng; phân loại phản hồi rõ ràng |
| Code owner/domain owner | Xem xét vùng mã chuyên môn, API hoặc quy tắc nghiệp vụ thuộc trách nhiệm của họ |
| CI/platform owner | Duy trì pipeline, task dependencies, artifact provenance, scanner integration và status checks |
| Quality/security owner | Quản lý rule/profile/gate, tiêu chí severity, ngoại lệ và chính sách rủi ro |
| Engineering lead | Giải quyết trade-off, ưu tiên nợ kỹ thuật và bảo đảm năng lực review phù hợp |

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ, nhưng trách nhiệm vẫn cần được hiểu rõ. Người cấu hình rule không nên mặc định rằng reviewer sẽ biết mọi thay đổi của profile; CI owner cần công bố khi pipeline không tạo được bằng chứng hợp lệ.

## 10. Checklist review theo mức độ rủi ro

Reviewer không cần dành thời gian bằng nhau cho mọi dòng. Nên ưu tiên khu vực có tác động cao, dependency rộng hoặc thay đổi hành vi quan trọng.

### 10.1. Correctness và business behavior

- Thay đổi có đáp ứng acceptance criteria không?
- Điều kiện biên và trạng thái lỗi có được xử lý không?
- Thứ tự thao tác, transaction và side effect có đúng không?
- Có nguy cơ race condition, duplicate processing hoặc mất dữ liệu không?
- Test có kiểm tra kết quả và side effect quan trọng không?

### 10.2. Design và maintainability

- Trách nhiệm của hàm/module có rõ không?
- Complexity hoặc nesting có tăng đáng kể không?
- Duplication mới có được giải thích hoặc xử lý không?
- Abstraction có giảm coupling hay tạo phụ thuộc mới?
- Tên, API và cấu trúc có thể hiểu được với người bảo trì sau này không?

### 10.3. Security và privacy

- Authorization được kiểm tra ở phía tin cậy không?
- Input validation và output encoding có phù hợp không?
- Secret hoặc dữ liệu nhạy cảm có xuất hiện trong log không?
- Dependency mới có rủi ro đã biết không?
- Các security finding đã được xác minh và có owner xử lý không?

### 10.4. Test và vận hành

- Test có bao phủ các nhánh rủi ro và assertion có ý nghĩa không?
- Có test tích hợp cho ranh giới hệ thống bị thay đổi không?
- Timeout, retry, logging và observability có phù hợp không?
- Migration, feature flag và rollback có được xem xét không?
- CI check và scanner report có thuộc đúng revision không?

## 11. Ví dụ: quality gate pass nhưng reviewer vẫn yêu cầu sửa

Một PR thêm chức năng áp dụng mã giảm giá. CI báo:

| Check | Kết quả |
|---|---|
| Build | Pass |
| Unit tests | Pass |
| Coverage trên mã mới | 91%, đạt gate |
| Duplication trên mã mới | 1,2%, đạt gate |
| Complexity | Không vượt ngưỡng rule |
| Quality gate | Pass |

Trong review, reviewer nhận thấy mã giảm giá được áp dụng trước khi kiểm tra giới hạn sử dụng theo khách hàng. Test hiện tại chỉ xác nhận giá cuối cùng trong trường hợp hợp lệ, không kiểm tra mã đã hết lượt hoặc khách hàng không đủ điều kiện.

Reviewer yêu cầu bổ sung kiểm tra giới hạn và test cho các trường hợp từ chối. Đây là quyết định đúng dù quality gate pass, vì các điều kiện nghiệp vụ chưa được xác minh. Sau khi tác giả sửa và push commit mới, CI phải chạy lại các check bắt buộc trên revision mới. Reviewer kiểm tra diff và test mới trước khi approve.

Ví dụ này cho thấy gate pass là bằng chứng về các điều kiện đã cấu hình; reviewer chịu trách nhiệm xác nhận hành vi theo yêu cầu.

## 12. Ví dụ: scanner báo duplication nhưng reviewer quyết định giữ mã riêng

Scanner phát hiện hai đoạn kiểm tra trạng thái trong `BillingPolicy` và `SubscriptionPolicy` gần giống nhau. Reviewer mở cả hai vị trí và nhận thấy:

- Một đoạn xử lý quy tắc thanh toán của giao dịch một lần.
- Đoạn còn lại xử lý chu kỳ gia hạn subscription.
- Hai nhóm có owner và lịch thay đổi khác nhau.
- Nếu trích xuất chung, helper cần nhiều flag để biểu diễn hai chính sách.

Reviewer có thể quyết định giữ hai đoạn mã riêng nếu duplication có chủ đích và abstraction làm thiết kế khó hiểu hơn. Quyết định nên được ghi nhận trong review hoặc issue theo quy ước nhóm. Nếu công cụ tiếp tục báo clone, có thể quản lý ngoại lệ hẹp khi có đủ lý do và phê duyệt; không tắt rule toàn project.

## 13. Ví dụ: coverage cao nhưng reviewer yêu cầu test có ý nghĩa hơn

Một PR có coverage mới 95%. Khi đọc test, reviewer thấy phần lớn test chỉ gọi method và kiểm tra không có exception. Logic chính có các nhánh về quyền, trạng thái và giá trị tiền nhưng chưa có assertion tương ứng.

Reviewer có thể yêu cầu:

1. Test trường hợp người dùng không có quyền.
2. Test trạng thái đơn hàng không cho phép thao tác.
3. Test giá trị biên và kết quả tính toán.
4. Test side effect như cập nhật trạng thái hoặc ghi giao dịch.
5. Xác nhận failure path không làm thay đổi dữ liệu.

Coverage có thể vẫn là 95% sau khi bổ sung test, nhưng giá trị của test tăng vì nó kiểm tra hành vi thực sự. Không nên tối ưu coverage như một mục tiêu tách rời khỏi chất lượng assertion.

## 14. Xử lý false positive và ngoại lệ trong review

Automation có thể phát hiện sai hoặc đưa ra cảnh báo không phù hợp với một trường hợp cụ thể. Reviewer không nên tự ý bỏ qua, cũng không cần bắt developer sửa một cảnh báo đã được chứng minh là false positive.

Quy trình nên gồm:

1. Đọc rule và điều kiện kích hoạt.
2. Xem source, data flow và ngữ cảnh thực tế.
3. Xác định đó là false positive, accepted risk, won't fix hay issue cần sửa.
4. Ghi bằng chứng và lý do.
5. Chọn suppression/exclusion hẹp nhất nếu công cụ cần cấu hình ngoại lệ.
6. Gán owner và thời điểm review lại khi phù hợp.
7. Chạy lại scanner để xác nhận ngoại lệ chỉ ảnh hưởng đúng finding/phạm vi.

Reviewer có thể đề nghị tác giả tạo issue follow-up cho nợ kỹ thuật không nằm trong phạm vi PR. Tuy nhiên, finding nghiêm trọng hoặc rủi ro bảo mật không nên bị đẩy sang backlog chỉ để giữ tiến độ nếu chính sách yêu cầu xử lý trước merge.

## 15. Quản lý chất lượng feedback và giảm nhiễu

Một hệ thống feedback tốt cần được cải thiện liên tục. Nếu rule tạo quá nhiều false positive hoặc quality gate không phản ánh rủi ro, developer sẽ mất niềm tin và có xu hướng tìm cách né check.

Nhóm có thể theo dõi:

- Tỷ lệ finding được xác nhận là true positive/false positive.
- Số finding lặp lại hoặc không có owner.
- Thời gian từ lúc phát hiện đến lúc được xử lý.
- Số lần quality gate fail do cấu hình hoặc dữ liệu pipeline sai.
- Tỷ lệ report thiếu, stale hoặc không gắn đúng commit.
- Số ngoại lệ đang mở, hết hạn hoặc chưa được review.
- Các rule thường gây tranh luận và mức độ hữu ích của chúng.

Không nên đánh giá hiệu quả chỉ bằng số issue giảm. Issue có thể giảm do sửa thật, suppression hoặc exclusion. Cần phân biệt các nguyên nhân để biết chất lượng có cải thiện thực tế hay không.

### 15.1. Điều chỉnh rule/profile có kiểm soát

Nếu một rule tạo nhiều false positive, quality owner có thể xem lại tham số, phiên bản analyzer hoặc profile. Thay đổi nên được thử nghiệm, ghi lý do và thông báo cho nhóm bị ảnh hưởng. Reviewer cần biết rule nào đã thay đổi khi kết quả phân tích khác đi dù source không đổi.

### 15.2. Feedback nhanh và đúng thời điểm

Phát hiện sớm trong IDE hoặc pre-commit có thể giúp developer sửa trước khi mở PR. CI vẫn cần kiểm tra tập trung trên revision được push. Reviewer nên nhận kết quả trước hoặc trong lúc bắt đầu review để tránh review lại nhiều vòng vì các lỗi có thể tự động phát hiện.

### 15.3. Học từ review để cải thiện automation

Nếu reviewer thường xuyên phát hiện một lỗi lặp lại mà scanner không nhận diện, nhóm có thể cân nhắc bổ sung test, lint rule, static analysis rule hoặc checklist. Nếu reviewer liên tục bác bỏ một cảnh báo, nhóm cần xem lại rule và cách cấu hình. Mỗi quyết định review có thể cung cấp dữ liệu để cải thiện hệ thống feedback.

## 16. Những sai lầm khi kết hợp automation và human review

| Sai lầm | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Cho rằng gate pass nghĩa là PR chắc chắn đúng | Bỏ sót yêu cầu nghiệp vụ và thiết kế | Reviewer vẫn đánh giá intent, edge cases và tác động |
| Reviewer bỏ qua mọi finding vì quá nhiều cảnh báo | Vấn đề thật bị che trong nhiễu | Điều chỉnh rule và phân loại severity, không bỏ qua hàng loạt |
| Bắt reviewer tự tính lại mọi metric | Lãng phí thời gian và dễ sai | Dùng báo cáo tự động, kiểm tra revision và diễn giải kết quả |
| Dùng coverage làm đại diện duy nhất cho test quality | Test chạy mã nhưng không xác minh hành vi | Review assertion và test design |
| Refactor mọi clone block | Tạo abstraction/coupling không cần thiết | Đánh giá ý nghĩa nghiệp vụ và vòng đời thay đổi |
| Chặn merge bởi mọi suggestion nhỏ | Review chậm và khó ưu tiên | Phân biệt blocker, required change và suggestion |
| Approve để bỏ qua check bắt buộc | Làm suy yếu branch protection | Dùng quy trình ngoại lệ có phê duyệt và bằng chứng |
| Dùng suppression không có lý do | Mất khả năng truy vết | Ghi reason, owner, scope và review date |
| Không kiểm tra kết quả thuộc commit hiện tại | Dựa vào stale result | Xác minh SHA, run ID và analysis task |
| Đo hiệu quả bằng số finding giảm | Có thể khuyến khích exclude/suppress | Phân biệt sửa thật với thay đổi cấu hình |

## 17. Checklist phối hợp trước khi approve PR

- [ ] PR description nêu mục tiêu, phạm vi và rủi ro chính.
- [ ] Build/test/scanner/gate checks thuộc đúng commit hoặc merge result hiện tại.
- [ ] Không còn check bắt buộc ở trạng thái pending, unknown hoặc stale.
- [ ] Các finding blocker và required change đã được xử lý hoặc có ngoại lệ hợp lệ.
- [ ] Reviewer hiểu rule/metric đang được dùng và giới hạn của chúng.
- [ ] Test assertion xác minh hành vi, không chỉ chạy qua dòng mã.
- [ ] Coverage được xem cùng test design và trường hợp rủi ro.
- [ ] Duplication được đánh giá theo ý nghĩa nghiệp vụ và module ownership.
- [ ] Complexity được xem cùng dependency, testability và khả năng hiểu.
- [ ] API, schema, security, privacy và vận hành được xem xét theo phạm vi thay đổi.
- [ ] False positive/accepted risk có bằng chứng, owner và phê duyệt phù hợp.
- [ ] Suggestion được phân biệt rõ với yêu cầu bắt buộc.
- [ ] Feedback có vị trí, lý do, tác động và hướng xử lý rõ ràng.
- [ ] Commit mới sau review đã chạy lại các check bắt buộc.
- [ ] Approval áp dụng cho revision hiện tại theo chính sách repository.

## 18. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Continuous inspection | Kiểm tra chất lượng mã lặp lại trong commit, PR và CI |
| Automation | Các phép kiểm tra được thực thi tự động theo rule/cấu hình |
| Human review | Đánh giá của con người về correctness, intent, design và risk |
| Reviewer | Người chịu trách nhiệm xem xét thay đổi mã |
| Finding | Phát hiện từ scanner hoặc quy trình kiểm tra |
| Quality profile | Tập rule và tham số áp dụng cho project/ngôn ngữ |
| Quality gate | Tập điều kiện quyết định kết quả chất lượng |
| Evidence | Dữ liệu hỗ trợ kết luận như diff, test, report và metric |
| False positive | Cảnh báo được xác minh là không đúng hoặc không áp dụng |
| Accepted risk | Rủi ro có thật được đánh giá và chấp nhận có chủ đích |
| Required change | Phản hồi cần xử lý trước khi reviewer approve |
| Suggestion | Đề xuất cải thiện không nhất thiết chặn merge |
| Stale result | Kết quả kiểm tra cũ không đại diện cho revision hiện tại |
| Code owner | Người/nhóm chịu trách nhiệm chuyên môn cho một vùng mã |
| Feedback loop | Chu trình nhận phản hồi, cải thiện mã và điều chỉnh cách kiểm tra |

Tự động hóa và review của con người tạo thành một hệ thống kiểm soát chất lượng chung. Automation chạy các phép kiểm tra lặp lại, cung cấp finding và measures có thể truy vết; reviewer xác nhận ý định, hành vi, kiến trúc, bảo mật và tác động trong bối cảnh thực tế. Khi phản hồi được trình bày rõ, check gắn với đúng commit và trách nhiệm được phân định, nhóm có thể giảm nhiễu, phát hiện vấn đề sớm và đưa ra quyết định merge có cơ sở. Quality gate pass là điều kiện quan trọng theo chính sách, còn approval của reviewer là đánh giá có trách nhiệm đối với những điều mà metric và rule không thể tự kết luận.
