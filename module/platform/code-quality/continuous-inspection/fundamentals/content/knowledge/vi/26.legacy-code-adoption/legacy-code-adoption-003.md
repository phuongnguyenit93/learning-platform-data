# Chạy chế độ quan sát để đánh giá độ hữu ích và báo sai

Khi đưa đánh giá chất lượng mã liên tục vào một codebase legacy, nhóm thường nhận được nhiều finding ngay từ lần phân tích đầu tiên. Một phần là vấn đề có thật đã tồn tại lâu; một phần có thể không áp dụng với ngữ cảnh của dự án, bị nhận diện sai hoặc trùng lặp. Nếu bật ngay cơ chế chặn merge trên toàn bộ kết quả, nhóm có thể làm gián đoạn công việc trước khi hiểu chất lượng tín hiệu của bộ rule và chi phí xử lý.

Một cách tiếp cận an toàn hơn là bắt đầu bằng **chế độ quan sát (observe-only/report-only)**: vẫn chạy analyzer, thu thập và công bố findings, nhưng chưa dùng kết quả quality gate để chặn build hoặc merge. Nhóm dùng giai đoạn này để đánh giá finding nào hữu ích, finding nào báo sai, rule nào cần điều chỉnh và khu vực nào nên ưu tiên. Sau khi có đủ bằng chứng, nhóm mới quyết định áp dụng điều kiện bắt buộc cho phạm vi phù hợp.

Chế độ quan sát không có nghĩa là bỏ qua rủi ro. Những phát hiện nghiêm trọng về bảo mật hoặc correctness vẫn cần được xử lý theo quy trình sự cố và chính sách hiện hành. Mục tiêu là đánh giá độ tin cậy của cơ chế kiểm tra trong khi vẫn duy trì khả năng quan sát và phản hồi.

## 1. Chế độ quan sát là gì?

Trong chế độ quan sát, pipeline tiếp tục thực hiện các bước kiểm tra cần thiết:

- Checkout đúng revision và metadata Git.
- Build và chạy test theo cấu hình dự án.
- Chạy analyzer/scanner với Quality Profile hoặc rule set đã chọn.
- Thu thập finding và measures như coverage, duplication, complexity.
- Gửi báo cáo lên nền tảng chất lượng.
- Hiển thị dashboard, PR summary hoặc trạng thái check mang tính thông tin.
- Lưu kết quả để nhóm triage, đánh giá và theo dõi xu hướng.

Khác biệt nằm ở **chính sách thực thi kết quả**. Quality Gate có thể được tính và hiển thị, nhưng trạng thái failed chưa được dùng làm điều kiện bắt buộc chặn merge trong giai đoạn quan sát. Việc scanner không chạy được, upload report thất bại hoặc dữ liệu sai revision vẫn cần được thể hiện như lỗi kỹ thuật riêng; không nên che giấu chúng dưới nhãn report-only.

### Phân biệt ba trạng thái

| Trạng thái | Analyzer có chạy? | Kết quả có được lưu? | Có chặn merge? | Mục đích |
|---|---|---|---|---|
| Observe-only | Có | Có | Không dựa trên finding/gate | Đo chất lượng tín hiệu và tác động |
| Advisory/warn | Có | Có | Thường không; cảnh báo rõ trong PR | Nhắc nhóm xử lý và tạo thói quen |
| Enforced/blocking | Có | Có | Có theo điều kiện đã phê duyệt | Bảo vệ tiêu chuẩn chất lượng bắt buộc |

Tên gọi và cách cấu hình khác nhau giữa các công cụ. Cần xác định rõ hành vi của CI, scanner và branch protection thay vì chỉ đổi tên job thành `observe`.

## 2. Vì sao nên bắt đầu bằng quan sát với mã legacy?

Codebase lâu năm thường tích lũy nhiều phong cách lập trình, framework, phiên bản runtime và quyết định kiến trúc khác nhau. Một Quality Profile mới có thể phát hiện hàng trăm hoặc hàng nghìn vấn đề mà nhóm chưa có khả năng xử lý ngay.

Chế độ quan sát giúp nhóm:

1. **Đo quy mô vấn đề:** biết finding tập trung ở module, ngôn ngữ hoặc rule nào.
2. **Kiểm chứng độ chính xác:** xem finding có tái hiện được và có đúng ngữ cảnh không.
3. **Đánh giá độ hữu ích:** xác định finding có giúp người phát triển đưa ra hành động cụ thể không.
4. **Đo nhiễu:** tìm rule tạo nhiều false positive, finding trùng hoặc cảnh báo không áp dụng.
5. **Ước lượng công sức:** xác định số lượng, độ khó và chủ sở hữu của các vấn đề cần xử lý.
6. **Thiết lập baseline:** ghi nhận tình trạng ban đầu để theo dõi cải thiện.
7. **Điều chỉnh chính sách:** chọn rule và ngưỡng phù hợp trước khi đưa vào required check.

Nếu bật blocking trước khi làm các bước này, nhóm có thể bị buộc xử lý nợ kỹ thuật lịch sử trong các PR nhỏ, tạo nhiều ngoại lệ vội vàng hoặc tắt rule trên diện rộng. Những phản ứng đó làm giảm niềm tin vào công cụ.

## 3. Xác định mục tiêu và phạm vi thử nghiệm

Trước khi chạy quan sát, hãy viết rõ nhóm muốn kiểm chứng điều gì. Ví dụ:

- Các rule Java có phát hiện được lỗi thực tế trong module thanh toán không?
- Finding mức nghiêm trọng cao có đủ ngữ cảnh để nhóm xử lý không?
- Tỷ lệ cảnh báo không áp dụng của rule về naming hoặc duplication là bao nhiêu?
- Report có gắn đúng commit, file và dòng trong PR không?
- Nhóm có thể xử lý số finding mới phát sinh trong một sprint không?

Không nên bắt đầu bằng một mục tiêu mơ hồ như “xem analyzer có tốt không”. Mỗi mục tiêu cần có dữ liệu để kiểm chứng và người chịu trách nhiệm đánh giá.

### Chọn phạm vi đại diện

Có thể bắt đầu với:

- Một hoặc vài module có mức độ quan trọng và lịch sử thay đổi khác nhau.
- Một ngôn ngữ hoặc framework trước khi mở rộng toàn repository.
- Một số PR thực tế, gồm PR nhỏ, PR lớn và PR sửa lỗi.
- Các rule thuộc nhóm reliability, security và maintainability.

Nếu chỉ chọn một module sạch và ít thay đổi, kết quả có thể không đại diện cho toàn bộ codebase. Ngược lại, bật tất cả rule trên mọi nhánh ngay từ đầu có thể tạo khối lượng triage quá lớn. Hãy chọn phạm vi đủ đa dạng để quan sát được các kiểu sử dụng thực tế.

### Đặt thời gian quan sát theo bằng chứng

Không có số ngày cố định phù hợp với mọi dự án. Giai đoạn quan sát cần đủ dài để có nhiều lần phân tích, nhiều loại thay đổi và đủ người review. Với module ít thay đổi, vài ngày có thể không tạo đủ mẫu; với dự án có nhiều PR mỗi ngày, một khoảng ngắn hơn có thể cung cấp nhiều bằng chứng.

Nên xác định tiêu chí kết thúc thay vì chỉ đặt ngày kết thúc:

- Đã có đủ mẫu finding theo severity và rule quan trọng.
- Các nhóm sở hữu mã đã triage mẫu đại diện.
- Những rule có tỷ lệ báo sai cao đã được điều tra.
- Đã ước lượng được khối lượng finding mới và năng lực xử lý.
- Đã thống nhất điều kiện nào có thể chuyển sang advisory hoặc blocking.

## 4. Thiết kế pipeline observe-only

Pipeline vẫn cần chạy phân tích và gửi kết quả đầy đủ. Chỉ thay đổi việc sử dụng trạng thái Quality Gate trong quyết định merge.

Luồng tham khảo:

```mermaid
flowchart TD
    A[Commit hoặc PR] --> B[Checkout đúng revision và Git metadata]
    B --> C[Build và test]
    C --> D[Chạy analyzer theo profile thử nghiệm]
    D --> E[Thu finding và measures]
    E --> F[Upload và lưu report]
    F --> G[Hiển thị kết quả dạng thông tin]
    G --> H[Reviewer/owner triage mẫu finding]
    H --> I[Ghi nhận true positive, false positive và quyết định]
    I --> J[Điều chỉnh rule/profile và đo lại]
    J --> K{Đủ bằng chứng để enforce?}
    K -- Chưa --> D
    K -- Đủ --> L[Áp dụng gate theo phạm vi đã duyệt]
```

### Tách lỗi thực thi khỏi kết quả chất lượng

Đây là yêu cầu quan trọng khi cấu hình report-only:

- Analyzer chạy thành công, finding được báo và gate failed: đây là kết quả chất lượng để quan sát.
- Analyzer không khởi chạy, thiếu runtime hoặc crash: đây là lỗi thực thi.
- Upload report thất bại hoặc sai revision: đây là lỗi thu thập/tích hợp.
- Server chưa xử lý xong: đây là trạng thái pending, chưa có kết luận.

Không nên đặt toàn bộ job scanner thành `continue-on-error` nếu điều đó khiến cả lỗi tải scanner, lỗi xác thực hoặc mất report cũng bị bỏ qua. Tốt hơn là cấu hình gate không bắt buộc/không tham gia branch protection trong giai đoạn quan sát, trong khi lỗi kỹ thuật của bước phân tích và upload vẫn được ghi nhận rõ.

### Ví dụ cấu trúc pipeline

```yaml
stages:
  - verify
  - observe

verify:
  stage: verify
  script:
    - ./mvnw -B verify

quality_observe:
  stage: observe
  script:
    - ./mvnw -B sonar:sonar
  allow_failure: false
```

Đây là ví dụ cấu trúc tổng quát, không phải cấu hình đầy đủ cho mọi CI hoặc phiên bản scanner. Trong ví dụ, job phân tích vẫn thất bại nếu lệnh scanner hoặc upload gặp lỗi kỹ thuật. Để observe-only, Quality Gate cần được hiển thị như kết quả thông tin và không được cấu hình thành required status check/điều kiện chặn merge. Cách tách trạng thái gate khỏi trạng thái job tùy thuộc scanner, CI và SCM platform.

Nếu công cụ có tùy chọn chờ Quality Gate và trả mã lỗi khi gate failed, hãy cấu hình chế độ phù hợp theo tài liệu phiên bản đang dùng hoặc tách bước lấy gate status thành thông tin không bắt buộc. Không nuốt mọi mã lỗi của scanner bằng một lệnh `|| true`; cách đó có thể che giấu việc không có report.

## 5. Thiết lập baseline trước khi đánh giá độ hữu ích

Baseline là ảnh chụp ban đầu về tình trạng mã và kết quả phân tích tại một revision/phạm vi xác định. Với legacy code, baseline giúp nhóm phân biệt nợ kỹ thuật đã tồn tại với vấn đề mới phát sinh trong thời gian quan sát.

Một baseline tốt cần ghi:

- Project/repository, branch và commit SHA.
- Phạm vi module, source directory và loại file được phân tích.
- Analyzer/scanner version.
- Quality Profile, rule ID và tham số.
- Exclusions hoặc generated-code policy.
- New Code definition và reference branch nếu có.
- Finding ID/fingerprint, file path, line và severity.
- Measures như coverage, duplication và complexity.
- Thời điểm phân tích và trạng thái report.

Nếu thay đổi rule set hoặc phạm vi quét giữa các lần đo, phải ghi lại thay đổi đó. Không nên so sánh số lượng finding trước/sau như thể chúng được tạo bởi cùng một cấu hình nếu analyzer hoặc profile đã đổi.

### Phân biệt finding lịch sử và finding mới

- **Legacy finding:** đã có trong baseline hoặc nằm ngoài phạm vi thay đổi hiện tại.
- **New finding:** được xác định là phát sinh trong phần mã mới theo baseline/diff.
- **Reopened/regressed:** finding từng được xử lý nhưng xuất hiện lại.
- **Newly detected:** công cụ mới phát hiện trong lần chạy hiện tại, nhưng chưa chắc mã vừa được tạo; có thể do rule hoặc analyzer mới.

Không nên gán tất cả finding mới xuất hiện trên dashboard cho PR hiện tại. Cần kiểm tra commit, merge base, Git metadata và thay đổi cấu hình.

## 6. Đánh giá finding: đúng, sai hay chưa đủ thông tin

Mục tiêu của giai đoạn quan sát là kiểm tra từng finding có phản ánh một vấn đề thực tế và có ích cho người phát triển hay không. Không nên chỉ nhìn severity hoặc thông điệp do máy tạo.

Một quy trình triage có thể dùng các kết luận:

| Kết luận | Ý nghĩa | Cách xử lý |
|---|---|---|
| True positive | Finding phản ánh vấn đề có thật trong ngữ cảnh mã | Ghi nhận tác động, owner và hành động |
| False positive | Rule báo vấn đề nhưng điều kiện thực tế không tồn tại hoặc suy luận không đúng | Ghi bằng chứng, kiểm tra rule và đề xuất điều chỉnh |
| Not applicable | Rule đúng trong trường hợp chung nhưng không áp dụng cho đoạn mã/phạm vi này | Ghi lý do cụ thể và xem xét ngoại lệ hẹp |
| Duplicate | Cùng một nguyên nhân đã được ghi nhận ở finding/issue khác | Liên kết bản ghi chính và tránh tạo việc trùng |
| Needs investigation | Chưa đủ dữ liệu để kết luận | Yêu cầu test, log, owner hoặc chuyên gia xem xét |
| Accepted risk / Won't fix | Vấn đề có thật nhưng được quyết định không sửa hoặc hoãn theo thẩm quyền | Ghi người phê duyệt, lý do, biện pháp giảm thiểu và ngày xem lại |

**False positive khác với accepted risk.** False positive là kết quả phát hiện sai; accepted risk là vấn đề có thật nhưng tổ chức chấp nhận rủi ro theo một quyết định có trách nhiệm. Không dùng trạng thái false positive để đóng finding khó sửa.

### Câu hỏi khi xác minh finding

1. Finding xuất hiện ở file, dòng và revision nào?
2. Rule đang kiểm tra điều kiện gì?
3. Điều kiện đó có thể xảy ra trong luồng thực tế không?
4. Có test, log, call path hoặc hợp đồng nào chứng minh không?
5. Nếu vấn đề xảy ra, tác động tới người dùng, dữ liệu hoặc vận hành là gì?
6. Finding có trùng với finding khác hoặc issue đã theo dõi không?
7. Người phát triển có biết phải làm gì sau khi đọc thông báo không?

## 7. Đo độ chính xác và độ hữu ích của rule

Không nên đánh giá một rule chỉ bằng số lượng finding. Một rule tạo ít cảnh báo nhưng bắt được vấn đề nghiêm trọng có thể rất hữu ích; một rule tạo nhiều cảnh báo nhưng phần lớn không áp dụng có thể làm giảm niềm tin.

### Precision (độ chính xác của cảnh báo)

Precision cho biết trong số finding được đánh giá, tỷ lệ finding là vấn đề thật:

\[
\text{Precision} = \frac{TP}{TP + FP} \times 100\%
\]

Trong đó:

- `TP` (True Positive): finding được xác nhận là vấn đề thật.
- `FP` (False Positive): finding được xác nhận là báo sai.

Ví dụ: nhóm triage 40 finding, xác nhận 30 true positive và 10 false positive. Precision của mẫu này là 75%. Con số chỉ có ý nghĩa với tập finding đã được đánh giá và cách lấy mẫu cần được ghi rõ.

### Recall (khả năng phát hiện) khó đo hơn

Recall là tỷ lệ vấn đề thật đã biết mà công cụ phát hiện được:

\[
\text{Recall} = \frac{TP}{TP + FN} \times 100\%
\]

`FN` (False Negative) là vấn đề thật nhưng công cụ không phát hiện. Chỉ nhìn danh sách finding không thể biết đầy đủ false negative. Muốn ước lượng recall cần một tập ground truth độc lập, chẳng hạn lỗi đã được xác nhận qua incident, review chuyên gia, test bảo mật hoặc kiểm tra thủ công có phương pháp.

Vì vậy, không nên tuyên bố scanner có recall cao chỉ vì precision tốt. Một bộ rule có thể ít báo sai nhưng cũng bỏ sót nhiều loại vấn đề.

### Các chỉ số bổ sung về độ hữu ích

- **Actionability rate:** tỷ lệ finding được reviewer xác định có hành động cụ thể.
- **Triage time:** thời gian trung bình để xác minh một finding.
- **Time to remediation:** thời gian từ lúc xác nhận tới khi có sửa chữa.
- **Reopen/regression rate:** tỷ lệ finding xuất hiện lại sau khi đóng.
- **Duplicate rate:** tỷ lệ finding trùng hoặc cùng nguyên nhân.
- **Developer feedback:** mức độ rõ ràng, liên quan và hữu ích theo phản hồi người dùng.
- **Coverage of critical scenarios:** mức độ các tình huống rủi ro quan trọng được kiểm tra độc lập.

Các chỉ số này bổ sung cho precision; chúng không thay thế đánh giá chuyên môn.

## 8. Lấy mẫu finding để triage có kiểm soát

Nếu codebase có hàng nghìn finding, việc review thủ công tất cả trong một lần có thể không khả thi. Có thể lấy mẫu có phân tầng để đánh giá đại diện.

Nên chia theo:

- Severity hoặc risk category.
- Rule ID hoặc nhóm rule.
- Ngôn ngữ/framework.
- Module hoặc domain nghiệp vụ.
- Loại finding (bug, vulnerability, code smell, hotspot).
- Finding trên mã mới và mã legacy.

### Nguyên tắc lấy mẫu

- Xem xét toàn bộ finding mức rủi ro cao theo chính sách, không chỉ lấy mẫu ngẫu nhiên.
- Lấy mẫu đủ lớn từ các nhóm rule có nhiều finding.
- Bao gồm cả module ít thay đổi và module thường xuyên được sửa.
- Không chỉ lấy những finding dễ xác minh.
- Ghi cách chọn mẫu, tổng số finding và số finding đã đánh giá.
- Nếu kết quả mẫu không ổn định, mở rộng mẫu trước khi kết luận về rule.

Một mẫu thuận tiện từ một module không đại diện cho toàn bộ codebase. Khi báo precision, cần nêu rõ phạm vi, thời gian, rule và phương pháp chọn mẫu.

## 9. Đánh giá độ hữu ích theo ngữ cảnh người phát triển

Một finding có thể đúng về mặt kỹ thuật nhưng chưa hữu ích nếu thông điệp quá chung, không chỉ ra điều kiện hoặc không gợi ý hành động.

Đánh giá từng finding theo các câu hỏi:

- **Relevant:** có liên quan tới mã và quy tắc của module không?
- **Understandable:** lập trình viên có hiểu vì sao bị cảnh báo không?
- **Actionable:** có thể xác định bước sửa hoặc kiểm tra tiếp theo không?
- **Timely:** finding xuất hiện đủ sớm trong commit/PR không?
- **Proportionate:** severity có tương xứng với tác động không?
- **Non-duplicative:** có trùng với finding hoặc check khác không?
- **Stable:** cùng mã và cùng cấu hình có cho kết quả nhất quán không?

Ví dụ, finding “method too complex” có thể đúng nhưng chưa đủ hành động. Thông báo hữu ích hơn khi nêu số nhánh, vị trí phức tạp, phần logic có thể tách và lý do việc tách giúp test hoặc review dễ hơn. Không nên yêu cầu refactor chỉ để giảm số metric nếu cấu trúc hiện tại vẫn rõ và rủi ro thấp.

## 10. Ghi nhận quyết định triage và bằng chứng

Mỗi finding trong mẫu nên có quyết định và bằng chứng ngắn gọn để người khác có thể xem lại.

Thông tin nên ghi:

- Finding ID/fingerprint và rule ID.
- Project, module, commit SHA, file path và vị trí.
- Analyzer version và Quality Profile.
- Kết luận triage.
- Bằng chứng hoặc điều kiện tái hiện.
- Tác động và owner.
- Hành động đề xuất.
- Reviewer/người xác minh và ngày đánh giá.
- Ngoại lệ hoặc ngày xem xét lại nếu có.

Ví dụ cấu trúc:

```yaml
finding_review:
  finding_id: FND-2048
  rule_id: JAVA-NULL-017
  project: legacy-order-service
  commit_sha: 4a9c21e
  location: src/main/java/OrderMapper.java:84
  classification: true_positive
  evidence:
    - "Đầu vào có thể thiếu optional customer trong luồng import cũ."
    - "Test tái hiện NullPointerException với bản ghi không có customer."
  impact: "Một batch import có thể dừng giữa chừng."
  action: "Xử lý trường hợp thiếu customer và thêm regression test."
  owner: order-platform-team
  reviewed_by: code-owner
```

Đây là ví dụ minh họa, không phải schema bắt buộc. Không đưa dữ liệu cá nhân, token hoặc payload production nhạy cảm vào ghi chú triage. Có thể liên kết tới log/test đã được che dữ liệu hoặc hệ thống lưu bằng chứng có quyền truy cập phù hợp.

## 11. Phân biệt false positive, ngoại lệ và finding cũ

Các khái niệm này thường bị trộn lẫn khi nhóm muốn giảm số cảnh báo.

### False positive

Rule đánh dấu một vấn đề nhưng bằng chứng cho thấy điều kiện gây lỗi không thể xảy ra hoặc analyzer hiểu sai cấu trúc. Cần mô tả vì sao finding sai, kiểm tra liệu lỗi có đến từ cấu hình analyzer hay không và xem có thể cải thiện rule mà không làm bỏ sót trường hợp thật.

### Not applicable

Rule đúng trong trường hợp chung nhưng không áp dụng cho một file hoặc đoạn mã cụ thể theo thiết kế. Ví dụ, một file được sinh tự động hoặc một adapter có hợp đồng đặc biệt. Nếu cần suppression, hãy giới hạn vào đúng rule và đúng phạm vi, ghi lý do và owner.

### Accepted risk / Won't fix

Finding là vấn đề thật nhưng nhóm có quyết định chưa sửa. Cần người có thẩm quyền chấp nhận, lý do, tác động, biện pháp giảm thiểu, owner và thời hạn xem lại. Với rủi ro bảo mật, tuân theo quy trình security exception.

### Legacy finding

Finding tồn tại trước khi bắt đầu quan sát hoặc trước baseline hiện tại. Nó không tự động là false positive và cũng không tự động được miễn xử lý. Nhóm cần ưu tiên theo mức rủi ro, tần suất thay đổi và chi phí bảo trì; không nên quy tất cả finding lịch sử cho PR mới.

## 12. Tinh chỉnh Quality Profile dựa trên bằng chứng

Sau khi triage, nhóm có thể cần điều chỉnh rule hoặc profile. Thay đổi cần có lý do cụ thể:

- Rule có false positive cao trong framework hoặc pattern được dùng phổ biến.
- Rule trùng lặp với một kiểm tra khác và không bổ sung giá trị.
- Message hoặc severity không phản ánh đúng tác động.
- Một rule cần cấu hình tham số để phù hợp coding convention.
- Generated code hoặc vendor code cần được xử lý theo chính sách phạm vi.

### Thứ tự xử lý nên cân nhắc

1. Xác minh cấu hình scanner và source scope có đúng không.
2. Kiểm tra phiên bản analyzer và rule set.
3. Xem liệu có cách viết lại mã hoặc bổ sung ngữ cảnh để analyzer hiểu đúng không.
4. Điều chỉnh tham số rule nếu có hỗ trợ và có bằng chứng.
5. Dùng suppression hẹp cho trường hợp thật sự không áp dụng.
6. Chỉ tắt rule khi đã đánh giá ảnh hưởng tới khả năng phát hiện và có owner phê duyệt.

Không nên tắt cả nhóm rule vì một vài false positive. Không nên loại toàn bộ thư mục legacy chỉ để giảm số finding. Nếu loại generated code, hãy xác minh code đó thực sự được sinh và có nguồn tạo được kiểm soát.

### Mọi thay đổi profile phải có thể truy vết

Ghi rule nào được bật/tắt, tham số cũ/mới, lý do, người phê duyệt, thời điểm hiệu lực và ảnh hưởng dự kiến. Sau khi thay đổi, chạy lại trên cùng revision hoặc một tập mã đại diện để so sánh. Nếu số finding giảm, cần biết chúng giảm do sửa mã hay do rule không còn chạy.

## 13. Từ observe-only tới advisory và blocking

Chuyển chế độ nên diễn ra theo mức độ sẵn sàng, không chỉ theo lịch.

### Giai đoạn 1: Observe-only

- Chạy phân tích và lưu kết quả.
- Không chặn merge vì gate trong phạm vi thử nghiệm.
- Triage mẫu finding và đo độ hữu ích.
- Xác minh report, baseline và metadata.

### Giai đoạn 2: Advisory

- Hiển thị cảnh báo rõ trên PR.
- Yêu cầu reviewer xem finding quan trọng.
- Khuyến nghị sửa finding mới.
- Ghi nhận lý do nếu chưa xử lý.
- Theo dõi thời gian xử lý và số finding tái xuất hiện.

### Giai đoạn 3: Enforce có chọn lọc

- Bắt đầu với rule/điều kiện có độ tin cậy cao.
- Áp dụng cho New Code hoặc module đã sẵn sàng.
- Thiết lập ngưỡng dựa trên dữ liệu và rủi ro.
- Xác định owner và quy trình ngoại lệ.
- Theo dõi tác động lên lead time, PR throughput và chất lượng.

### Giai đoạn 4: Mở rộng và duy trì

- Mở rộng sang module hoặc nhóm khác sau khi có bằng chứng.
- Định kỳ kiểm tra false positive và rule drift.
- Theo dõi analyzer/profile upgrades.
- Xem lại ngoại lệ hết hạn và nợ kỹ thuật legacy.

### Tiêu chí sẵn sàng để enforce

- Rule quan trọng đã được xác minh trên các tình huống đại diện.
- Precision hoặc tỷ lệ actionable đạt mục tiêu do nhóm thống nhất.
- Pipeline tạo report ổn định và đúng revision.
- Owner xử lý finding và reviewer hiểu thông điệp.
- Ngưỡng gate không tạo khối lượng công việc vượt khả năng xử lý.
- Có quy trình false positive, accepted risk và exception.
- Có cách rollback hoặc điều chỉnh nếu gate gây tác động ngoài dự kiến.

Không có một ngưỡng precision chung cho mọi rule. Một rule bảo mật mức cao có thể chấp nhận chi phí triage lớn hơn rule style. Tiêu chí cần dựa trên tác động nếu bỏ sót và khả năng xử lý của nhóm.

## 14. Ví dụ: đánh giá một rule trong module legacy

Giả sử analyzer báo nhiều finding về việc bắt exception quá rộng trong một service cũ.

### Quan sát ban đầu

Nhóm bật rule ở chế độ report-only trên module đó. Sau một số PR, có 50 finding được tạo. Nhóm lấy mẫu theo module và luồng xử lý, xác minh 35 finding là true positive, 10 false positive do framework cũ dùng exception wrapper đặc thù, 3 duplicate và 2 cần điều tra thêm.

Precision trên các finding đã phân loại là:

\[
\frac{35}{35+10}\times 100\% \approx 77.8\%
\]

Ba finding duplicate và hai finding chưa kết luận không được đưa vào mẫu số TP/FP trong ví dụ này; báo cáo cần nêu rõ cách loại trừ. Nếu nhóm muốn tính precision trên toàn bộ finding, cần hoàn tất phân loại hoặc công bố số chưa xác định riêng.

### Hành động sau triage

1. Xem lại rule configuration để xác định framework pattern gây báo sai.
2. Tạo test hoặc ví dụ tái hiện cho pattern hợp lệ.
3. Trao đổi với owner rule/analyzer để kiểm tra khả năng điều chỉnh tham số.
4. Nếu không thể cấu hình rule phù hợp, áp dụng suppression hẹp cho đúng pattern và ghi lý do.
5. Giữ rule chạy ở observe-only trong khi kiểm tra lại trên các PR tiếp theo.
6. Sau khi kết quả ổn định, cân nhắc đưa rule vào advisory hoặc enforce cho mã mới.

Nhóm không tắt toàn bộ rule vì 10 false positive. 35 finding thật vẫn cung cấp giá trị nếu được sửa đúng cách.

## 15. Ví dụ: phát hiện quan trọng cần xử lý ngay trong giai đoạn quan sát

Chế độ observe-only không có nghĩa mọi finding đều phải chờ hết thử nghiệm. Nếu scanner báo một vulnerability nghiêm trọng có đường khai thác khả thi, nhóm cần xác minh và chuyển sang quy trình xử lý bảo mật ngay.

Quy trình:

1. Xác minh finding và điều kiện khai thác.
2. Đánh giá exposure, dữ liệu và tác động.
3. Thông báo đúng owner/security team theo quy trình nội bộ.
4. Áp dụng biện pháp giảm thiểu hoặc sửa mã.
5. Chạy test và phân tích lại.
6. Lưu quyết định, bằng chứng và trạng thái khắc phục.

Observe-only chỉ thay đổi cách dùng gate tự động trong pipeline; nó không thay thế nghĩa vụ xử lý rủi ro đã được xác nhận.

## 16. Quản trị phản hồi và trách nhiệm

Giai đoạn quan sát cần vai trò rõ ràng để finding không nằm trong dashboard mà không ai xử lý.

| Vai trò | Trách nhiệm |
|---|---|
| Developer | Xác minh finding trên mã mình thay đổi, cung cấp test/ngữ cảnh và phản hồi về thông điệp |
| Reviewer | Kiểm tra kết luận triage, xác nhận finding có liên quan và hành động hợp lý |
| Code owner | Cung cấp kiến thức về module, lịch sử và ngoại lệ nghiệp vụ |
| Quality owner | Quản lý mục tiêu quan sát, tổng hợp precision/actionability và đề xuất profile/gate |
| Security owner | Đánh giá finding bảo mật, hotspot và ngoại lệ rủi ro |
| Platform/CI owner | Bảo đảm scanner, report upload, revision metadata và trạng thái pipeline đáng tin cậy |

Nhóm nên có lịch triage định kỳ và một nơi ghi nhận quyết định. Finding mức rủi ro cao cần được xử lý theo SLA/chính sách riêng, không chờ buổi triage định kỳ nếu có nguy cơ đang diễn ra.

## 17. Các sai lầm thường gặp khi chạy observe-only

| Sai lầm | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Chạy analyzer nhưng không lưu report | Không thể đánh giá xu hướng hoặc truy vết finding | Lưu report và metadata theo revision |
| Tắt toàn bộ quality gate và không hiển thị trạng thái | Nhóm không biết kết quả quan sát | Hiển thị gate như thông tin, không dùng làm required check |
| Dùng `continue-on-error` cho toàn bộ scanner job | Che giấu lỗi scanner, upload hoặc authentication | Tách gate result khỏi lỗi thực thi/tích hợp |
| Coi mọi finding lịch sử là false positive | Bỏ sót nợ kỹ thuật có thật | Phân biệt legacy finding với false positive |
| Chỉ xem severity mà không xác minh | Ưu tiên sai và tạo nhiễu | Kiểm tra điều kiện, tác động và bằng chứng |
| Lấy mẫu chỉ từ một module sạch | Kết luận không đại diện cho codebase | Lấy mẫu phân tầng theo rule, module và rủi ro |
| Tính precision khi còn nhiều finding chưa phân loại | Chỉ số bị diễn giải sai | Báo rõ TP/FP/unknown và phương pháp lấy mẫu |
| Gọi accepted risk là false positive | Mất dấu rủi ro thật | Ghi riêng kết luận và phê duyệt ngoại lệ |
| Tắt rule rộng để giảm finding | Mất khả năng phát hiện trên nhiều module | Điều chỉnh tham số hoặc suppression hẹp |
| Chuyển sang blocking chỉ vì hết thời gian pilot | Gate chưa được chứng minh hữu ích | Dùng tiêu chí sẵn sàng và bằng chứng thực tế |

## 18. Checklist triển khai chế độ quan sát

- [ ] Mục tiêu quan sát và câu hỏi cần kiểm chứng đã được ghi rõ.
- [ ] Phạm vi module, branch, PR và rule set được xác định.
- [ ] Analyzer/scanner chạy trên đúng revision và tạo report có thể truy xuất.
- [ ] Quality Gate được hiển thị nhưng chưa là điều kiện chặn merge trong phạm vi pilot.
- [ ] Lỗi scanner, upload, metadata và server processing vẫn được phát hiện riêng.
- [ ] Baseline ghi commit SHA, tool version, profile, scope và exclusions.
- [ ] Finding mới được phân biệt với finding legacy và finding newly detected.
- [ ] Có phương pháp lấy mẫu đại diện theo severity, rule và module.
- [ ] Finding được phân loại true positive, false positive, not applicable, duplicate, needs investigation hoặc accepted risk.
- [ ] Bằng chứng và lý do triage được lưu cùng finding ID.
- [ ] Precision/actionability được tính trên tập đã phân loại và nêu rõ phương pháp.
- [ ] Recall không bị suy diễn từ danh sách finding nếu không có ground truth độc lập.
- [ ] Rule/profile thay đổi có owner, lý do và lịch sử.
- [ ] Suppression/exclusion được giới hạn hẹp và có thời hạn xem lại khi phù hợp.
- [ ] Finding nghiêm trọng được chuyển sang quy trình xử lý ngay khi xác nhận.
- [ ] Có tiêu chí rõ để chuyển sang advisory hoặc blocking.
- [ ] Sau khi chuyển chế độ, tiếp tục theo dõi false positive, reopen và tác động tới PR throughput.

## Kết luận

Chạy chế độ quan sát giúp nhóm đưa analyzer vào codebase legacy mà vẫn thu thập được bằng chứng trước khi áp dụng gate bắt buộc. Nhóm cần chạy scanner thật, lưu report theo revision, thiết lập baseline, lấy mẫu finding đại diện, xác minh true/false positive và đo độ hữu ích bằng precision, actionability cùng thời gian triage. Lỗi thực thi và lỗi upload vẫn phải được phát hiện; finding nghiêm trọng vẫn cần xử lý theo chính sách rủi ro. Khi rule/profile được điều chỉnh dựa trên bằng chứng và nhóm đáp ứng tiêu chí sẵn sàng, có thể chuyển dần từ observe-only sang advisory rồi enforce có chọn lọc, tập trung trước vào mã mới và khu vực đã được xác minh.
