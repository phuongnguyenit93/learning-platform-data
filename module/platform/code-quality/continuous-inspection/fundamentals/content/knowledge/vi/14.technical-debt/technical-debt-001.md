# Nợ kỹ thuật là gì và khác gì với danh sách cảnh báo

Nợ kỹ thuật (technical debt) là chi phí tương lai mà nhóm phải gánh do lựa chọn hoặc tình trạng kỹ thuật khiến việc thay đổi, vận hành hay mở rộng hệ thống tốn kém hơn mức cần thiết. Nợ có thể được tạo ra khi nhóm chủ động chọn giải pháp ngắn hạn để đáp ứng thời hạn, hoặc vô tình tích tụ qua nhiều lần sửa đổi, thiếu kiểm thử, phụ thuộc lỗi thời và kiến trúc khó thay đổi.

Nợ kỹ thuật thường được ví như khoản vay. Phần công việc cần làm để cải thiện thiết kế hoặc loại bỏ nguyên nhân là “principal” (phần nợ gốc). Chi phí phát sinh mỗi lần nhóm phải làm việc quanh giới hạn đó là “interest” (lãi). Ví dụ, một module có API nội bộ không rõ ràng có thể chưa gây lỗi ngay, nhưng mỗi lần thêm tính năng, lập trình viên phải hiểu nhiều nhánh đặc biệt, viết thêm workaround và kiểm thử nhiều hơn. Chi phí lặp lại đó là lãi của nợ kỹ thuật.

Danh sách cảnh báo (warning/finding list) là tập kết quả do scanner, linter, compiler, test hoặc công cụ khác phát hiện trong một lần chạy hoặc một khoảng thời gian. Một cảnh báo có thể là tín hiệu của nợ kỹ thuật, nhưng không tự động trở thành một khoản nợ. Có cảnh báo là false positive, có cảnh báo chỉ phản ánh quy ước style, có finding là lỗi cần sửa ngay, và cũng có nợ kỹ thuật quan trọng mà scanner không thể phát hiện.

Vì vậy, nhóm cần phân biệt hai việc: công cụ phát hiện điều gì trong mã và nhóm quyết định khoản nợ kỹ thuật nào cần quản lý, ưu tiên, trả dần hoặc chấp nhận có chủ đích. Continuous inspection cung cấp bằng chứng cho quyết định đó thông qua rule, quality profile, quality gate và các metric như coverage, duplication, complexity; nó không tự thay thế việc đánh giá bối cảnh kỹ thuật và nghiệp vụ.

## 1. Hiểu nợ kỹ thuật qua principal và interest

Phép ẩn dụ nợ kỹ thuật giúp mô tả hai thành phần:

- **Principal — nợ gốc:** công việc cần thực hiện để loại bỏ hoặc giảm nguyên nhân kỹ thuật. Ví dụ: tách module phụ thuộc vòng, thay API nội bộ khó dùng, bổ sung abstraction phù hợp hoặc nâng cấp dependency đã lỗi thời.
- **Interest — lãi:** chi phí phát sinh lặp lại vì nguyên nhân đó vẫn còn. Ví dụ: mỗi thay đổi phải sửa nhiều nơi, thời gian review dài hơn, test khó viết, sự cố khó điều tra hoặc phải duy trì workaround.

Một khoản nợ có principal nhỏ nhưng interest cao có thể đáng ưu tiên. Chẳng hạn, sửa một hàm tiện ích dùng chung chỉ mất vài giờ nhưng có thể giảm lỗi và công việc lặp lại ở nhiều module. Ngược lại, một đợt thay kiến trúc lớn có principal rất cao nhưng interest hiện tại thấp có thể chưa cần thực hiện ngay nếu hệ thống ít thay đổi và rủi ro được kiểm soát.

### Ví dụ về lãi của nợ kỹ thuật

Một service thanh toán đang dùng một lớp `PaymentManager` làm mọi việc: kiểm tra đầu vào, gọi provider, ghi ledger, gửi event và xử lý retry. Ban đầu lớp này giúp ra mắt tính năng nhanh. Sau một thời gian:

- Thêm provider mới phải sửa nhiều nhánh điều kiện.
- Unit test cần mock nhiều dependency không liên quan.
- Một thay đổi nhỏ có thể ảnh hưởng luồng thanh toán, hoàn tiền và đối soát.
- Reviewer mất thời gian lần theo side effect.
- Khi có sự cố, log không chỉ ra bước nào làm trạng thái giao dịch sai.

Chi phí phát sinh ở mỗi lần thay đổi là interest. Principal có thể là tách trách nhiệm, xác định hợp đồng giữa các thành phần, bổ sung test và cải thiện quan sát. Nhóm có thể trả nợ từng phần bằng cách tách một luồng provider hoặc ledger trước, thay vì viết lại toàn bộ service trong một lần.

## 2. Nợ kỹ thuật khác gì với danh sách cảnh báo?

Hai tập dữ liệu có thể giao nhau nhưng không đồng nhất.

| Khía cạnh | Nợ kỹ thuật | Danh sách cảnh báo/finding |
|---|---|---|
| Bản chất | Chi phí hoặc rủi ro tương lai do tình trạng kỹ thuật | Kết quả phát hiện từ một công cụ hoặc lần kiểm tra |
| Nguồn | Phân tích kỹ thuật, kinh nghiệm nhóm, sự cố, thay đổi khó khăn, scanner và review | Static analyzer, linter, compiler, test, dependency scanner hoặc công cụ khác |
| Ngữ cảnh | Cần liên hệ tới hệ thống, người dùng, tần suất thay đổi và chi phí | Thường gắn với rule, vị trí, severity và bằng chứng detector |
| Thời gian | Có thể tồn tại lâu và phát sinh chi phí qua nhiều chu kỳ | Có thể xuất hiện hoặc biến mất giữa hai lần chạy |
| Quyết định | Cần đánh giá, ước lượng, owner, ưu tiên và kế hoạch trả nợ | Cần xác minh, phân loại, sửa, suppress hoặc xử lý theo policy |
| Đơn vị quản lý | Debt item hoặc debt theme có mục tiêu và chi phí | Finding cụ thể trong một report hoặc issue tracker |
| Có thể không được scanner phát hiện? | Có | Không, nếu không có kết quả từ nguồn tương ứng |

Ví dụ:

- Scanner báo một import không dùng. Đây có thể là finding style nhỏ, nhưng thường chưa phải khoản nợ kỹ thuật đáng quản lý riêng.
- Scanner báo complexity cao trong hàm tính lãi. Đây có thể là tín hiệu nợ kỹ thuật, nhưng cần đánh giá tần suất thay đổi, mức độ khó kiểm thử và rủi ro nghiệp vụ.
- Một service không có owner rõ, build chỉ chạy trên máy cũ và không có cách tái tạo release. Đây là nợ về quy trình, build và vận hành dù không nhất thiết xuất hiện thành một warning trong source scanner.
- Một vulnerability đang bị khai thác hoặc một bug làm sai dữ liệu có thể cần xử lý ngay như rủi ro/sự cố; không nên hạ thấp tính cấp bách bằng cách chỉ ghi nó vào backlog nợ kỹ thuật dài hạn.

### Finding không tự động là debt item

Một finding chỉ nên được đưa vào debt backlog khi có lý do cho thấy nó tạo ra chi phí hoặc rủi ro kỹ thuật cần quản lý. Nhóm có thể liên kết nhiều finding vào một debt item, hoặc một debt item được hỗ trợ bởi nhiều nguồn bằng chứng.

Ví dụ, mười finding duplication trong cùng một module có thể cùng phản ánh một debt item: quy tắc tính phí bị sao chép ở nhiều nơi. Sửa từng finding riêng lẻ mà không giải quyết cách chia sẻ quy tắc có thể làm backlog giảm nhưng principal của nợ vẫn còn.

Ngược lại, một debt item như “phục hồi khả năng build tái lập cho module báo cáo” có thể không có finding source cụ thể. Bằng chứng của nó là build log, môi trường phụ thuộc, artifact không truy nguyên được và thời gian khôi phục build.

## 3. Phân biệt nợ kỹ thuật với bug, vulnerability và rủi ro vận hành

Các khái niệm này có thể liên quan nhưng không nên dùng thay thế nhau.

| Khái niệm | Ý nghĩa | Cách xử lý thường gặp |
|---|---|---|
| Technical debt | Tình trạng kỹ thuật làm tăng chi phí hoặc rủi ro thay đổi trong tương lai | Ghi nhận, ưu tiên và trả nợ theo kế hoạch |
| Bug/defect | Hành vi thực tế sai so với yêu cầu hoặc hợp đồng | Sửa theo mức ảnh hưởng và quy trình defect |
| Vulnerability | Điểm yếu có thể bị khai thác hoặc gây mất an toàn | Đánh giá security risk và khắc phục theo chính sách bảo mật |
| Operational risk | Rủi ro về khả năng vận hành, phục hồi, giám sát hoặc triển khai | Giảm thiểu qua thiết kế, cấu hình, runbook và kiểm soát vận hành |
| Compliance gap | Không đáp ứng yêu cầu pháp lý, tiêu chuẩn hoặc chính sách | Xử lý theo nghĩa vụ và thời hạn tuân thủ |

Một bug có thể phát sinh từ nợ kỹ thuật; một vulnerability có thể trở thành khoản nợ nếu đã biết nhưng trì hoãn xử lý. Tuy nhiên, nếu vấn đề đang gây hại hoặc có khả năng bị khai thác, cần áp dụng quy trình xử lý khẩn cấp phù hợp. Không nên dùng nhãn “technical debt” để trì hoãn trách nhiệm xử lý sự cố, lỗ hổng nghiêm trọng hoặc lỗi dữ liệu.

## 4. Các loại nợ kỹ thuật thường gặp

Nợ kỹ thuật không chỉ nằm trong code. Có thể phân loại theo nơi phát sinh để chọn đúng biện pháp.

### Nợ ở mã nguồn (code debt)

- Hàm hoặc lớp có quá nhiều trách nhiệm.
- Logic điều kiện lồng nhau khó hiểu và khó kiểm thử.
- Code duplication khiến cùng một quy tắc phải sửa ở nhiều nơi.
- Tên gọi, API hoặc cấu trúc không thể hiện đúng domain.
- Error handling không nhất quán.
- Test khó viết do coupling hoặc side effect không kiểm soát.

### Nợ kiến trúc (architecture debt)

- Phụ thuộc vòng giữa module.
- Module boundary không rõ hoặc nhiều lớp truy cập trực tiếp vào dữ liệu nội bộ của nhau.
- Service có trách nhiệm quá rộng.
- Thay đổi nhỏ cần triển khai nhiều thành phần cùng lúc.
- Giao tiếp giữa service thiếu hợp đồng hoặc versioning rõ ràng.

### Nợ kiểm thử (test debt)

- Thiếu unit, integration, contract hoặc regression test ở luồng quan trọng.
- Test flaky hoặc phụ thuộc thứ tự chạy.
- Test chỉ kiểm tra implementation, không bảo vệ hành vi.
- Coverage report không đúng commit hoặc không thể tái tạo.
- Test suite chạy quá lâu khiến nhóm thường bỏ qua.

### Nợ dependency và nền tảng (dependency/platform debt)

- Thư viện hoặc runtime đã hết hỗ trợ.
- Build tool/plugin cũ không tương thích với môi trường hiện tại.
- Dependency không được khóa hoặc không có inventory.
- Container base image không được cập nhật.
- Toolchain chỉ hoạt động trên một máy hoặc một runner đặc biệt.

### Nợ dữ liệu và tích hợp (data/integration debt)

- Schema thay đổi không có migration strategy.
- Dữ liệu có quy tắc chất lượng không được kiểm tra.
- Retry/idempotency không rõ ở ranh giới tích hợp.
- Contract giữa producer và consumer không được kiểm thử.
- Có nhiều nguồn dữ liệu cho cùng một sự thật nhưng không có quy tắc đồng bộ.

### Nợ tài liệu và vận hành (documentation/operational debt)

- Không có hướng dẫn build, deploy hoặc rollback còn hiệu lực.
- Không biết ai sở hữu service hoặc module.
- Log/metric/trace thiếu context để điều tra.
- Runbook không phản ánh cách vận hành hiện tại.
- Release phụ thuộc bước thủ công không được ghi nhận.

Một debt item có thể liên quan nhiều nhóm. Ví dụ, một module khó triển khai có thể đồng thời có nợ kiến trúc, test, build và vận hành. Ghi rõ nguyên nhân chính và các tác động liên quan để tránh tạo nhiều backlog item trùng lặp.

## 5. Nợ kỹ thuật có thể là lựa chọn có chủ đích hoặc vô tình

Không phải mọi khoản nợ đều bắt nguồn từ sự cẩu thả. Có lúc nhóm chọn giải pháp đơn giản hơn để kiểm chứng nhu cầu, đáp ứng deadline hoặc giảm rủi ro trước mắt. Vấn đề xuất hiện khi nhóm không hiểu chi phí tương lai hoặc không xem lại quyết định khi bối cảnh thay đổi.

Có thể phân biệt theo hai trục:

- Nhóm có ý thức rằng mình đang tạo ra nợ hay không?
- Nhóm có hiểu trade-off và hậu quả tương lai hay không?

| Trường hợp | Nhận thức | Cách nhìn |
|---|---|---|
| Quyết định có chủ đích và hiểu rõ trade-off | Có | Có thể là khoản vay có kế hoạch, cần owner và điều kiện xem lại |
| Quyết định có chủ đích nhưng đánh giá sai hậu quả | Có một phần | Rủi ro được nhận diện nhưng chi phí/lãi bị đánh giá thấp |
| Nợ phát sinh vô tình do thiếu hiểu biết | Thấp | Cần cải thiện kiến thức, review và feedback sớm |
| Nợ tích tụ do thay đổi bối cảnh | Ban đầu có thể không | Giải pháp từng phù hợp nay trở thành cản trở |

### Ví dụ về khoản nợ có chủ đích

Một nhóm cần thử nghiệm tính năng mới trong hai tuần. Họ dùng một adapter đơn giản thay vì xây abstraction tổng quát cho nhiều provider. Quyết định có thể hợp lý nếu:

- Phạm vi thử nghiệm được giới hạn.
- Nhóm ghi rõ phần nào là tạm thời.
- Có owner chịu trách nhiệm xem lại.
- Có điều kiện kết thúc, ví dụ khi provider thứ hai được tích hợp.
- Không tạo rủi ro bảo mật, dữ liệu hoặc độ tin cậy không chấp nhận được.

Nếu adapter tạm thời tiếp tục tồn tại sau nhiều năm, được dùng cho nhiều luồng và khiến mỗi thay đổi khó hơn, khoản nợ đã phát sinh lãi đáng kể. Khi đó cần đánh giá lại thay vì mặc định quyết định ban đầu vẫn hợp lý.

## 6. Nhận diện nợ kỹ thuật từ continuous inspection

Continuous inspection cung cấp các tín hiệu có thể giúp phát hiện nợ kỹ thuật:

- Rule về maintainability, bug hoặc security.
- Coverage thấp hoặc nhánh quan trọng chưa được kiểm thử.
- Duplication ở các quy tắc nghiệp vụ.
- Complexity cao trong hotspot thường xuyên thay đổi.
- Dependency cũ hoặc có lỗ hổng.
- Vi phạm kiến trúc hoặc dependency direction.
- Finding lặp lại qua nhiều lần phân tích.

Những tín hiệu này cần được đặt trong bối cảnh. Ví dụ, complexity cao ở một hàm ổn định, ít thay đổi và có test tốt có thể có mức ưu tiên thấp hơn một hàm complexity vừa phải nhưng thường xuyên gây regression.

### Kết hợp metric với ngữ cảnh

| Tín hiệu | Có thể gợi ý | Cần kiểm tra thêm |
|---|---|---|
| Complexity cao | Khó hiểu, khó kiểm thử hoặc nhiều nhánh | Tần suất thay đổi, test, trách nhiệm nghiệp vụ và incident |
| Duplication cao | Quy tắc bị sao chép, nhiều nơi cần sửa | Các đoạn có cùng semantics không; có abstraction phù hợp không |
| Coverage thấp | Thiếu bằng chứng thực thi | Nhánh nào quan trọng, assertion có ý nghĩa không, report có đúng không |
| Finding maintainability lặp lại | Vấn đề thiết kế chưa được giải quyết | Finding có cùng nguyên nhân gốc hay chỉ cùng rule |
| Dependency lỗi thời | Khó cập nhật hoặc có rủi ro bảo mật/tương thích | Mức hỗ trợ, advisory, khả năng nâng cấp và phạm vi sử dụng |
| Build/test khó chạy | Nợ về toolchain hoặc quy trình | Phụ thuộc môi trường, tài liệu, secret và artifact |

Không nên chuyển thẳng metric thành khoản nợ mà không có xác minh. Một finding cần được review để xác định nó có tạo ra chi phí/rủi ro đáng quản lý hay không.

## 7. Nợ kỹ thuật có thể tồn tại ngoài danh sách cảnh báo

Scanner chỉ quan sát những gì rule và dữ liệu đầu vào cho phép. Một số khoản nợ quan trọng khó được tự động phát hiện:

- Không có người hiểu domain hoặc owner của module.
- Kiến trúc khiến một thay đổi phải phối hợp nhiều nhóm.
- Quy trình release phụ thuộc kiến thức cá nhân.
- Thiếu runbook hoặc khả năng phục hồi sau sự cố.
- Dữ liệu cũ không có migration path.
- Hợp đồng API không được ghi lại hoặc không có owner.
- Test không thể chạy do phụ thuộc dịch vụ đã ngừng hoạt động.
- Không có cách xác định artifact production được tạo từ commit nào.

Những khoản này cần được phát hiện qua architecture review, phỏng vấn nhóm, phân tích incident, khảo sát build/release và quan sát công việc thực tế. Không có scanner warning không đồng nghĩa không có nợ.

## 8. Một warning khi nào nên trở thành debt item?

Hãy xem xét một finding theo các câu hỏi:

1. Nó có phản ánh vấn đề thật trong ngữ cảnh hiện tại không?
2. Vấn đề có làm tăng chi phí thay đổi, vận hành hoặc kiểm thử không?
3. Tác động có lặp lại hoặc có khả năng tăng theo thời gian không?
4. Có nguyên nhân gốc chung với finding khác không?
5. Có giải pháp giảm principal hoặc interest rõ ràng không?
6. Ai sở hữu vùng mã và có thể quyết định trade-off?
7. Có cần xử lý ngay như bug, vulnerability hoặc incident thay vì backlog nợ không?

### Ví dụ phân loại

| Finding | Có thể là debt? | Lý do và quyết định |
|---|---|---|
| Import không dùng | Thường không cần debt item riêng | Sửa trực tiếp trong PR hoặc auto-fix nếu an toàn |
| Method có complexity cao trong hotspot | Có thể | Đánh giá churn, testability và rủi ro regression; tạo debt item nếu chi phí lặp lại đáng kể |
| Duplication của cùng quy tắc tính phí ở nhiều service | Có thể | Ghi debt item theo nguyên nhân chung và xác định ranh giới abstraction phù hợp |
| Thiếu test cho luồng hoàn tiền | Có thể | Bằng chứng thiếu làm tăng chi phí thay đổi và rủi ro; cần xác định test bảo vệ hành vi nào |
| False positive do generated code | Không phải debt của source logic | Sửa scope/exclusion hoặc ghi nhận lý do; không đưa vào debt backlog như lỗi code |
| Dependency có lỗ hổng đang bị khai thác | Không chỉ là debt | Xử lý theo security incident/vulnerability policy; có thể liên kết debt nếu còn nguyên nhân hệ thống |
| Build chỉ chạy trên máy của một người | Có thể | Là nợ build/operational vì cản trở onboarding, CI và phục hồi |

Không cần tạo debt item cho mọi warning. Nếu việc sửa rất nhỏ, rõ ràng và nằm trong phạm vi thay đổi hiện tại, nhóm có thể xử lý ngay. Debt register nên tập trung vào những vấn đề cần quyết định, theo dõi hoặc lập kế hoạch.

## 9. Cấu trúc của một debt item tốt

Một khoản nợ cần mô tả đủ để người khác hiểu vì sao nó tồn tại và vì sao cần trả.

Các trường nên có:

- **Title:** tên ngắn, mô tả vấn đề hoặc kết quả cần đạt.
- **Context:** module, service, luồng nghiệp vụ và phạm vi bị ảnh hưởng.
- **Root cause:** nguyên nhân kỹ thuật, không chỉ triệu chứng.
- **Evidence:** finding, metric, test/build report, incident, PR hoặc ví dụ thay đổi bị ảnh hưởng.
- **Impact:** ảnh hưởng tới reliability, security, delivery speed, maintainability hoặc vận hành.
- **Interest:** chi phí lặp lại hoặc rủi ro tiếp tục phát sinh.
- **Principal/effort:** ước lượng công việc và phụ thuộc để xử lý.
- **Owner:** nhóm hoặc người chịu trách nhiệm.
- **Priority:** mức ưu tiên và lý do.
- **Plan:** bước xử lý, milestone hoặc điều kiện xem lại.
- **Acceptance criteria:** bằng chứng cho thấy nợ đã được giảm hoặc loại bỏ.
- **Status:** open, planned, in progress, accepted, resolved hoặc trạng thái nội bộ tương đương.

### Ví dụ debt item

```yaml
debt_item:
  id: TD-042
  title: "Tách trách nhiệm xử lý retry trong PaymentManager"
  area: payment-api
  root_cause: "Retry policy, provider call và cập nhật ledger cùng nằm trong một lớp."
  evidence:
    - "Finding complexity tại PaymentManager.process()"
    - "Ba PR gần đây phải sửa cùng nhánh retry"
    - "Thiếu test cho timeout sau khi provider đã nhận request"
  impact:
    - reliability
    - change_cost
    - testability
  interest: "Mỗi lần thêm provider phải sửa và review nhiều nhánh liên quan."
  estimated_effort: "3-5 engineer-days"
  owner: payments-team
  priority: high
  acceptance_criteria:
    - "Retry policy có module sở hữu và hợp đồng rõ ràng"
    - "Có regression test cho timeout và duplicate request"
    - "Quality scan xác nhận complexity của method mục tiêu giảm"
  status: planned
```

Đây là ví dụ minh họa, không phải schema bắt buộc. Ước lượng effort cần được nhóm xác nhận. Không nên đưa thông tin nhạy cảm, secret hoặc dữ liệu khách hàng vào debt register.

## 10. Đo nợ kỹ thuật: tránh biến ước lượng thành sự thật tuyệt đối

Nợ kỹ thuật khó đo bằng một con số duy nhất vì principal, interest và rủi ro phụ thuộc bối cảnh. Một số công cụ cung cấp technical debt estimate hoặc remediation effort dựa trên rule. Đây là ước lượng theo mô hình của tool, không phải thời gian thực tế chắc chắn để nhóm hoàn thành.

### Các thước đo có thể tham khảo

- Remediation effort ước tính theo finding/rule.
- Debt ratio hoặc tỷ lệ effort khắc phục so với effort phát triển/duy trì theo định nghĩa công cụ.
- Số debt item theo mức ưu tiên và trạng thái.
- Age của finding hoặc debt item.
- Số lần finding tái xuất hiện.
- Thời gian thay đổi ở hotspot.
- Số incident/regression liên quan.
- Tỷ lệ module có build/test/report tái lập.

### Ví dụ về debt ratio

Một số nền tảng dùng khái niệm:

\[
Debt\ Ratio = \frac{Estimated\ Remediation\ Cost}{Estimated\ Development\ Cost} \times 100\%
\]

Định nghĩa và mẫu số có thể khác nhau giữa công cụ. Trước khi so sánh, cần đọc cách tool tính remediation cost, development cost, scope và exclusions. Không so sánh debt ratio giữa hai dự án nếu profile, ngôn ngữ, rule set hoặc cách tính khác nhau.

### Hạn chế của metric

- Remediation effort có thể chỉ là heuristic.
- Debt ratio thấp không chứng minh kiến trúc tốt.
- Finding count có thể tăng do scanner mới hoặc profile mở rộng.
- Coverage cao không chứng minh assertion đủ mạnh.
- Duplication thấp không chứng minh abstraction hợp lý.
- Complexity thấp không chứng minh hành vi dễ hiểu hoặc ít rủi ro.

Hãy dùng metric để đặt câu hỏi và theo dõi xu hướng trong cùng điều kiện đo. Kết hợp bằng chứng định lượng với review kỹ thuật và trải nghiệm của nhóm.

## 11. Ưu tiên trả nợ theo interest, rủi ro và chi phí

Không phải khoản nợ nào cũng cần trả ngay. Có thể ưu tiên dựa trên:

- Mức ảnh hưởng nếu vấn đề gây lỗi.
- Khả năng vấn đề xuất hiện hoặc tái diễn.
- Tần suất vùng mã được thay đổi.
- Số module/team bị ảnh hưởng.
- Chi phí workaround hoặc review lặp lại.
- Khả năng làm chậm roadmap hoặc release.
- Effort và phụ thuộc để sửa.
- Cơ hội kết hợp với công việc đã được lên kế hoạch.

Một cách đánh giá định tính:

| Ưu tiên | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Critical | Rủi ro nghiêm trọng, có thể gây mất dữ liệu, bảo mật hoặc ngừng dịch vụ | Xử lý ngay theo incident/security policy |
| High | Interest cao, hotspot thường thay đổi hoặc gây regression lặp lại | Đưa vào kế hoạch gần và gắn owner |
| Medium | Làm tăng chi phí thay đổi nhưng có workaround ổn định | Lên kế hoạch theo chu kỳ hoặc khi chạm vùng mã |
| Low | Tác động nhỏ, ít thay đổi, chưa có bằng chứng chi phí đáng kể | Theo dõi, xử lý opportunistically nếu phù hợp |

Không dùng một ma trận điểm số để thay thế quyết định chuyên môn. Nếu dùng scoring, ghi rõ tiêu chí, trọng số và lý do. Những rủi ro bảo mật, dữ liệu hoặc compliance có thể có quy tắc ưu tiên riêng.

## 12. Liên kết debt item với finding và continuous inspection

Continuous inspection cung cấp dữ liệu cập nhật về tình trạng mã. Debt register quản lý quyết định và công việc dài hạn. Hai hệ thống nên liên kết nhưng không đồng nhất.

Một debt item có thể tham chiếu:

- Nhiều finding từ cùng rule hoặc nhiều scanner.
- Metric snapshot ở một commit.
- Pull request hoặc issue đã tạo ra nợ.
- Incident hoặc postmortem liên quan.
- Test đang thiếu hoặc report chưa đáng tin.
- Module owner và kế hoạch trả nợ.

Một finding cũng có thể không gắn debt item nếu được sửa ngay hoặc không đại diện cho chi phí dài hạn. Khi finding biến mất sau sửa, debt item chỉ nên chuyển resolved nếu acceptance criteria của khoản nợ đã đạt; việc một scanner không còn báo chưa đủ để chứng minh toàn bộ nguyên nhân đã được giải quyết.

### Ví dụ liên kết

```text
Debt item TD-042: Tách trách nhiệm xử lý retry
  ├── Finding JAVA-COMPLEXITY-12 tại PaymentManager.process()
  ├── Finding JAVA-DUP-03 tại RetryPolicy và ProviderAdapter
  ├── PR #184: thêm provider thứ hai, phải sửa ba nhánh retry
  ├── Incident INC-91: timeout dẫn đến trạng thái payment không rõ
  └── Acceptance evidence:
       ├── Regression tests pass
       ├── Complexity metric sau sửa
       └── Review xác nhận retry contract rõ ràng
```

Các ID là ví dụ. Liên kết thực tế nên dùng URL hoặc key ổn định từ issue tracker, scanner và hệ thống incident.

## 13. Dùng Quality Profile và Quality Gate để ngăn nợ mới

Một mục tiêu quan trọng của continuous inspection là không để nợ mới tích tụ trong khi nhóm đang xử lý nợ cũ.

### Quality Profile

Quality Profile xác định tập rule và cách cấu hình analyzer áp dụng cho ngôn ngữ hoặc project. Khi chọn profile cho legacy code:

- Chọn rule có ý nghĩa với công nghệ và rủi ro của dự án.
- Xem xét false positive và khả năng cấu hình scope.
- Ghi version profile để giải thích thay đổi finding.
- Không bật rule rộng mà chưa hiểu tác động lên generated/vendor code.
- Giữ quy trình review khi thay đổi profile.

### Quality Gate

Quality Gate có thể tập trung vào mã mới để nhóm cải thiện dần mà không cần giải quyết toàn bộ backlog cũ ngay lập tức. Ví dụ, gate có thể yêu cầu:

- Không thêm finding mới nghiêm trọng thuộc nhóm rule bắt buộc.
- Coverage trên mã mới đạt ngưỡng đã thống nhất.
- Duplication trên mã mới không vượt giới hạn.
- Các điều kiện phân tích bắt buộc đã chạy và report đầy đủ.

Gate phải phân biệt `Failed` với `Not evaluated` hoặc `Error`. Nếu scanner không chạy hoặc report thiếu, không được xem đó là không có finding. Baseline cũng phải được quản lý có kiểm soát; không tự tạo lại baseline từ commit hiện tại để biến vấn đề mới thành legacy.

### Không biến mọi metric thành điều kiện chặn

Một metric có thể phù hợp để theo dõi trước khi đủ tin cậy để chặn PR. Ví dụ, complexity metric có thể được dashboard theo dõi trong giai đoạn đầu, sau đó mới áp dụng ngưỡng cho mã mới khi nhóm hiểu phân bố và false positive. Chính sách nên dựa trên bằng chứng và được review định kỳ.

## 14. Trả nợ kỹ thuật theo từng phần

Nợ kỹ thuật thường tồn tại trong hệ thống lớn, vì vậy trả toàn bộ một lần có thể tạo thay đổi rộng và rủi ro cao. Chia thành các lát cắt nhỏ giúp nhóm vừa giảm principal vừa thu được bằng chứng.

Một cách tiếp cận:

1. Chọn một hotspot có impact và interest cao.
2. Ghi nhận hành vi hiện tại bằng characterization test nếu chưa có test.
3. Xác định ranh giới nhỏ có thể thay đổi độc lập.
4. Refactor hoặc thay thế một phần, giữ hợp đồng bên ngoài.
5. Chạy test và continuous inspection sau mỗi bước.
6. Đo lại metric phù hợp và kiểm tra finding gốc.
7. Cập nhật debt item, acceptance criteria và phần còn lại.

### Ví dụ chia lát cắt

Với `PaymentManager`:

- Lát 1: bổ sung test cho timeout và duplicate request.
- Lát 2: tách policy retry khỏi logic gọi provider.
- Lát 3: chuyển một provider sang adapter mới.
- Lát 4: chuyển các provider còn lại theo từng PR.
- Lát 5: loại bỏ nhánh cũ và cập nhật tài liệu vận hành.

Mỗi lát cắt cần có tiêu chí hoàn tất riêng. Không đánh dấu toàn bộ debt item resolved khi mới tách một phần trách nhiệm.

## 15. Ghi nhận nợ mới một cách minh bạch

Đôi khi nhóm phải chọn giải pháp tạm thời. Có thể chấp nhận khoản nợ nếu quyết định có thông tin và giới hạn rõ:

- Lý do cần giải pháp tạm thời.
- Phạm vi và phần nào đang được đơn giản hóa.
- Rủi ro và interest dự kiến.
- Người chịu trách nhiệm.
- Điều kiện hoặc thời điểm xem lại.
- Cách phát hiện nếu rủi ro xảy ra.

Không cần tạo debt item cho mọi workaround nhỏ. Nhưng nếu lựa chọn ảnh hưởng đến kiến trúc, testability, bảo mật, dữ liệu hoặc chi phí thay đổi dài hạn, hãy ghi lại trong PR/ADR hoặc debt register theo quy trình của nhóm.

### Ví dụ ghi nhận trong PR

```text
Technical debt introduced: TD-057
Reason: Tạm dùng adapter đơn cho đợt thử nghiệm provider đầu tiên.
Scope: Chỉ áp dụng cho payment sandbox; không dùng cho production settlement.
Risk: Khi thêm provider thứ hai cần tách retry contract.
Owner: Payments team
Review trigger: Khi bắt đầu tích hợp provider thứ hai hoặc trước release chính thức.
```

Đây là mẫu minh họa. Không ghi nợ tạm thời như một lời hứa chung chung “sẽ refactor sau”; cần trigger có thể kiểm tra và owner cụ thể.

## 16. Khi nào không nên trả nợ?

Không phải mọi vấn đề kỹ thuật đều đáng đầu tư ngay. Có thể trì hoãn hoặc không thực hiện nếu:

- Thành phần sắp được thay thế hoặc ngừng sử dụng.
- Interest hiện tại rất thấp và không có kế hoạch thay đổi.
- Chi phí refactor lớn hơn lợi ích/rủi ro được giảm.
- Giải pháp được đề xuất làm tăng coupling hoặc thêm abstraction không cần thiết.
- Chưa có bằng chứng đủ để hiểu hành vi; cần khảo sát/test trước.
- Có công việc bắt buộc ưu tiên cao hơn theo security, reliability hoặc compliance.

Quyết định không trả nợ cần được giải thích và xem lại khi bối cảnh thay đổi. “Won't fix” không đồng nghĩa vấn đề không tồn tại; nó là quyết định dựa trên trade-off và phạm vi cụ thể.

## 17. Ví dụ: phân loại một danh sách cảnh báo thành debt backlog

Giả sử scanner trên module billing tạo ra các kết quả:

| Finding | Bằng chứng ban đầu | Quyết định sau review |
|---|---|---|
| 14 import không dùng | Rule style, không ảnh hưởng hành vi | Sửa trực tiếp theo batch; không tạo debt item riêng |
| Complexity cao trong `calculateInvoice` | Hàm thay đổi thường xuyên, nhiều regression | Tạo debt item về tách quy tắc tính invoice và bổ sung test |
| Duplication ở ba nơi tính thuế | Cùng quy tắc nghiệp vụ được sao chép | Một debt item chung về tax calculation; liên kết ba finding |
| Coverage thấp ở nhánh refund | Không có test cho lỗi provider và hoàn tiền một phần | Debt item về regression evidence cho luồng refund |
| Cảnh báo trên generated source | Code generator tạo file, source template không bị cảnh báo | Điều chỉnh analysis scope; không ghi như debt code viết tay |
| Dependency có CVE nghiêm trọng | Scanner xác nhận version bị ảnh hưởng | Xử lý theo security policy ngay; liên kết debt nếu có nguyên nhân nâng cấp kéo dài |
| Build script chỉ chạy trên máy cũ | Thiếu JDK và plugin được hỗ trợ | Debt item về phục hồi build tái lập và CI evidence |

Sau review, danh sách cảnh báo được chuyển thành một số debt item có nguyên nhân và mục tiêu rõ, một số finding được sửa ngay, một số được xử lý theo security policy và một số được loại khỏi scope phân tích có bằng chứng. Đây là cách biến raw findings thành quyết định có thể quản lý.

## 18. Những lỗi thường gặp khi quản lý nợ kỹ thuật

1. **Coi mọi warning là debt:** backlog phình to và mất trọng tâm.
2. **Coi debt là danh sách bug:** bỏ qua chi phí thay đổi, test, kiến trúc và vận hành.
3. **Không mô tả interest:** không giải thích vì sao khoản nợ cần được ưu tiên.
4. **Chỉ ghi số finding:** không liên kết nguyên nhân gốc hoặc tác động nghiệp vụ.
5. **Dùng remediation estimate như thời gian thực tế:** lập kế hoạch sai vì heuristic không phản ánh ngữ cảnh.
6. **Tạo debt item trùng nhau:** nhiều finding cùng nguyên nhân bị quản lý như nhiều khoản nợ độc lập.
7. **Gộp các rủi ro khác nhau:** một debt item quá rộng không có owner hoặc acceptance criteria rõ.
8. **Không có owner và ngày xem lại:** khoản nợ tồn tại vô thời hạn.
9. **Chỉ trả nợ cũ mà không ngăn nợ mới:** backlog liên tục tăng lại.
10. **Đặt gate quá rộng ngay từ đầu:** PR bị chặn bởi legacy findings chưa được phân loại.
11. **Reset baseline để làm sạch dashboard:** che finding mới và phá lịch sử.
12. **Đo thành công bằng số finding giảm:** có thể chỉ là đổi profile, exclusions hoặc mất report.
13. **Refactor lớn không có characterization test:** tăng nguy cơ thay đổi hành vi ngoài dự kiến.

## 19. Checklist phân biệt debt với warning

Khi review một finding, hãy kiểm tra:

- [ ] Finding có tái hiện hoặc được xác nhận trong đúng source revision không?
- [ ] Rule và detector có áp dụng đúng ngữ cảnh không?
- [ ] Đây là bug/vulnerability cần xử lý theo quy trình riêng hay vấn đề maintainability dài hạn?
- [ ] Vấn đề có làm tăng chi phí thay đổi, vận hành hoặc kiểm thử không?
- [ ] Có interest lặp lại hoặc rủi ro tích lũy không?
- [ ] Có finding khác cùng nguyên nhân gốc không?
- [ ] Có thể sửa ngay trong PR hiện tại với phạm vi an toàn không?
- [ ] Nếu cần theo dõi, debt item có owner, impact, effort và acceptance criteria không?
- [ ] Có liên kết tới finding, metric, incident hoặc PR làm bằng chứng không?
- [ ] Có quyết định false positive, exception hoặc won't fix nào cần audit không?

## 20. Checklist quản lý debt backlog

- [ ] Mỗi debt item mô tả nguyên nhân gốc và phạm vi rõ.
- [ ] Principal và interest được giải thích, không chỉ có một con số effort.
- [ ] Tác động được liên hệ với module, luồng nghiệp vụ hoặc rủi ro.
- [ ] Evidence có commit, report, metric hoặc incident reference.
- [ ] Các finding cùng nguyên nhân được liên kết thay vì tạo item trùng.
- [ ] Owner và người quyết định trade-off được xác định.
- [ ] Priority dựa trên impact, recurrence, change frequency và cost of delay.
- [ ] Có kế hoạch trả từng phần và acceptance criteria.
- [ ] Nợ được chấp nhận có lý do, scope và trigger xem lại.
- [ ] Quality Profile và Quality Gate kiểm soát nợ mới theo phạm vi đáng tin cậy.
- [ ] Baseline không bị reset tự động để che finding mới.
- [ ] Debt item chỉ được đóng khi có bằng chứng mục tiêu đã đạt.

## 21. Nguyên tắc thực hành

- Xem nợ kỹ thuật là chi phí hoặc rủi ro tương lai, không phải tên khác của mọi cảnh báo.
- Dùng principal để mô tả công việc loại bỏ nguyên nhân và interest để mô tả chi phí lặp lại.
- Phân biệt nợ kỹ thuật với bug, vulnerability, incident và compliance gap.
- Dùng finding, metric và report làm bằng chứng; review bối cảnh trước khi tạo debt item.
- Tìm nguyên nhân gốc và nhóm các finding liên quan một cách có kiểm soát.
- Ghi owner, impact, effort, priority, plan và acceptance criteria cho khoản nợ cần theo dõi.
- Dùng Quality Profile/Gate để ngăn nợ mới trong phạm vi mã mới, đồng thời quản lý legacy backlog riêng.
- Không dùng một metric hoặc remediation estimate làm kết luận tuyệt đối.
- Trả nợ theo lát cắt nhỏ có test và bằng chứng sau mỗi bước.
- Ghi nhận khoản nợ có chủ đích và điều kiện xem lại; không để workaround trở thành cam kết mơ hồ.

Nợ kỹ thuật mô tả chi phí và rủi ro mà tình trạng kỹ thuật tạo ra theo thời gian; danh sách cảnh báo chỉ ghi lại những gì công cụ phát hiện trong phạm vi phân tích. Khi nhóm xác minh finding, tìm nguyên nhân gốc, đánh giá principal và interest rồi quản lý thành debt item có owner và tiêu chí hoàn tất, dữ liệu continuous inspection mới trở thành cơ sở hữu ích cho quyết định đầu tư kỹ thuật. Mục tiêu không phải làm cho dashboard hết cảnh báo, mà là giảm chi phí thay đổi và rủi ro thực tế trong khi ngăn nợ mới tích tụ.
