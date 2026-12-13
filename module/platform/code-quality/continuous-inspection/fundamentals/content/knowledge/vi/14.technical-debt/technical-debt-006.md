# Kết hợp dữ liệu phát hiện với kinh nghiệm của nhóm

Đánh giá chất lượng mã liên tục tạo ra nhiều dữ liệu: finding từ phân tích tĩnh, kết quả kiểm thử, coverage, duplication, complexity, lịch sử thay đổi và trạng thái quality gate. Những dữ liệu này cho biết công cụ đã quan sát được điều gì trong mã. Tuy nhiên, để quyết định vấn đề nào cần xử lý trước, nhóm còn cần hiểu biết về nghiệp vụ, kiến trúc, lịch sử hệ thống và kinh nghiệm vận hành thực tế.

**Dữ liệu phát hiện** cung cấp bằng chứng có thể đo, truy vết và so sánh. **Kinh nghiệm của nhóm** giúp diễn giải bằng chứng trong ngữ cảnh mà công cụ không biết đầy đủ. Khi kết hợp hai nguồn một cách có phương pháp, nhóm có thể nhận diện nợ kỹ thuật có tác động thật, tránh chạy theo chỉ số đơn lẻ và lựa chọn cải tiến phù hợp với rủi ro.

## 1. Hai nguồn tri thức bổ sung cho nhau

### Dữ liệu từ công cụ và quy trình

Dữ liệu định lượng và báo cáo kỹ thuật có thể đến từ:

- **Static analysis:** bug tiềm ẩn, vulnerability, security hotspot, code smell và vi phạm rule.
- **Test execution:** test pass/fail, lỗi hồi quy, thời gian chạy và các trường hợp chưa được kiểm tra.
- **Coverage:** line, statement, branch hoặc function coverage trên mã mới và toàn dự án.
- **Duplication:** duplicated blocks, duplicated lines và tỷ lệ trùng lặp.
- **Complexity:** cyclomatic complexity, cognitive complexity hoặc các chỉ số cấu trúc khác.
- **Git history:** tần suất thay đổi, số lần sửa lại, khu vực thường xuyên phát sinh conflict và các file thường được thay đổi cùng nhau.
- **CI/PR:** thời gian pipeline, số lần chạy lại, trạng thái quality gate, kích thước PR và thời gian review.
- **Vận hành:** incident, lỗi production, log, cảnh báo, thời gian phục hồi và phản ánh từ người dùng.

Những nguồn này giúp nhóm trả lời các câu hỏi như: finding xuất hiện ở đâu, có lặp lại không, metric đang tăng hay giảm, phần mã nào thường thay đổi và vấn đề có từng gây sự cố không.

### Kinh nghiệm và hiểu biết của nhóm

Nhóm phát triển, reviewer, chủ sở hữu mã và người vận hành có thể cung cấp ngữ cảnh như:

- Quy tắc nghiệp vụ thực tế và các ngoại lệ đã được thống nhất.
- Những luồng chức năng quan trọng, thời điểm cao tải và yêu cầu vận hành.
- Lịch sử của module: lý do thiết kế, các lần migration, quyết định tương thích và ràng buộc cũ.
- Các phụ thuộc không thể hiện rõ trong mã, chẳng hạn hợp đồng với hệ thống bên ngoài hoặc quy trình thủ công.
- Những tình huống lỗi đã từng xảy ra nhưng chưa có đủ dữ liệu để công cụ nhận diện.
- Khó khăn khi review, triển khai, debug hoặc thay đổi một thành phần.
- Khả năng thực hiện cải tiến trong kế hoạch hiện tại và mức độ ảnh hưởng tới các nhóm khác.

Kinh nghiệm có thể phát hiện điều mà dashboard không thể hiện. Ví dụ, một module có complexity vừa phải nhưng thường gây sự cố do phụ thuộc thời gian hoặc trạng thái bên ngoài. Ngược lại, một cảnh báo duplication có thể nằm trong các đoạn mã giống hình thức nhưng thuộc hai chính sách nghiệp vụ khác nhau.

Kinh nghiệm không nên chỉ dừng ở nhận xét như “đoạn này khó hiểu” hoặc “module này luôn lỗi”. Hãy chuyển hiểu biết đó thành thông tin có thể kiểm tra: PR liên quan, incident, log đã loại bỏ dữ liệu nhạy cảm, ví dụ đầu vào, lịch sử thay đổi, hợp đồng hoặc test tái hiện.

## 2. Vì sao không nên chỉ dựa vào metric?

Metric tóm tắt một thuộc tính cụ thể theo định nghĩa của công cụ. Nó không đại diện cho toàn bộ chất lượng phần mềm.

Ví dụ:

- **Coverage cao** cho biết nhiều dòng hoặc nhánh đã được thực thi, nhưng không chứng minh assertion kiểm tra đúng kết quả.
- **Complexity cao** gợi ý luồng điều khiển khó hiểu hoặc khó kiểm thử, nhưng không tự chứng minh có bug.
- **Duplication cao** cho biết công cụ nhận diện các block giống nhau, nhưng không chứng minh chúng cùng một quy tắc nghiệp vụ nên được hợp nhất.
- **Số finding tăng** có thể do mã mới tạo vấn đề, nhưng cũng có thể do nâng cấp analyzer, bật thêm rule hoặc mở rộng phạm vi quét.
- **Quality gate passed** chỉ xác nhận các điều kiện đã cấu hình đạt trên revision và baseline cụ thể; nó không xác nhận mọi rủi ro đã được loại bỏ.

Nếu nhóm chỉ tối ưu con số, có thể xuất hiện hành vi làm đẹp metric: thêm assertion hời hợt để tăng coverage, tắt rule gây cảnh báo, chuyển mã sang thư mục bị loại trừ hoặc trích xuất duplication thành abstraction không phù hợp. Những thay đổi này có thể cải thiện báo cáo mà không giảm chi phí bảo trì hay rủi ro thực tế.

## 3. Vì sao không nên chỉ dựa vào kinh nghiệm?

Kinh nghiệm giúp hiểu bối cảnh nhưng cũng có thể bị giới hạn bởi trí nhớ, góc nhìn cá nhân và những giả định chưa được kiểm chứng.

Một thành viên lâu năm có thể cho rằng một luồng “ít khi xảy ra”, nhưng log vận hành có thể cho thấy nó xuất hiện thường xuyên. Nhóm có thể quen với một đoạn mã phức tạp nên không còn nhận ra chi phí onboarding và review mà nó gây ra. Một cảnh báo bảo mật có thể bị xem nhẹ vì trước đây chưa từng có sự cố, dù điều kiện khai thác hiện đã thay đổi.

Để giảm thiên kiến:

- Yêu cầu nhận xét quan trọng đi kèm ví dụ, lịch sử hoặc dữ liệu có thể kiểm tra.
- Đối chiếu lời kể với log, test, Git history, incident và cấu hình thực tế.
- Mời reviewer hoặc chủ sở hữu khác đánh giá khi vấn đề ảnh hưởng nhiều thành phần.
- Ghi lại giả định chưa được xác minh và xác định cách kiểm chứng.
- Xem xét lại quyết định khi có dữ liệu mới hoặc khi bối cảnh triển khai thay đổi.

Kinh nghiệm là nguồn tri thức quan trọng, nhưng cần được biến thành bằng chứng và quyết định có thể xem lại.

## 4. Quy trình kết hợp dữ liệu và kinh nghiệm

Một vòng đánh giá có thể tổ chức thành sáu bước:

```mermaid
flowchart TD
    A[Thu thập finding và metric] --> B[Kiểm tra tính đúng và phạm vi dữ liệu]
    B --> C[Thêm ngữ cảnh nghiệp vụ, kiến trúc và vận hành]
    C --> D[Đánh giá tác động và mức rủi ro]
    D --> E[Ưu tiên và chọn hành động]
    E --> F[Sửa mã, kiểm thử hoặc lập kế hoạch cải tiến]
    F --> G[Đo lại và ghi nhận kết quả]
    G --> A
```

### Bước 1: Thu thập dữ liệu có liên quan

Chọn các finding và metric gắn với khu vực đang xem xét. Với mỗi kết quả, cần biết project, branch, commit SHA, rule ID, phiên bản analyzer, quality profile, baseline và thời điểm chạy.

Không nên ghép coverage của commit này với finding của commit khác hoặc so sánh tỷ lệ duplication trước và sau khi phạm vi loại trừ đã thay đổi mà không ghi nhận. Dữ liệu không cùng phạm vi sẽ dẫn tới kết luận sai.

### Bước 2: Xác minh chất lượng dữ liệu

Trước khi diễn giải, hãy xác nhận:

- Scanner và analyzer đã chạy thành công.
- Báo cáo test, coverage và phân tích thuộc đúng revision.
- Rule set và baseline không thay đổi ngoài dự kiến.
- Phát hiện không bị nhân đôi hoặc gán sai đường dẫn.
- Trạng thái pending, failed và analysis error được phân biệt đúng.
- Dữ liệu thiếu được nhận diện là thiếu, không được xem như giá trị bằng 0 hoặc kết quả đạt.

### Bước 3: Bổ sung ngữ cảnh

Trao đổi với người hiểu khu vực mã để biết:

- Chức năng nào sử dụng đoạn mã và ai có thể kích hoạt?
- Dữ liệu nào đi qua thành phần và dữ liệu có nhạy cảm không?
- Thành phần có hợp đồng với dịch vụ hoặc nhóm khác không?
- Khu vực này thường thay đổi vì lý do gì?
- Có incident hoặc lỗi hồi quy liên quan không?
- Thiết kế hiện tại có ràng buộc nào khiến việc sửa cần thận trọng?

Ngữ cảnh cần được ghi ngắn gọn, gắn với finding hoặc issue cụ thể để người khác có thể xem lại.

### Bước 4: Đánh giá tác động và rủi ro

Kết hợp khả năng xảy ra với hậu quả nếu vấn đề xuất hiện. Xem xét bảo mật, tính đúng đắn dữ liệu, sẵn sàng dịch vụ, trải nghiệm người dùng, chi phí vận hành và phạm vi ảnh hưởng.

Một finding có severity cao có thể cần xác minh điều kiện tiếp cận. Một code smell có severity thấp nhưng nằm trong luồng được sửa hàng tuần và thường gây hồi quy có thể cần ưu tiên cải tiến. Ngược lại, một metric bất thường ở mã sinh tự động có thể ít liên quan tới khả năng bảo trì của phần mã do nhóm quản lý.

### Bước 5: Chọn hành động

Tùy bằng chứng, nhóm có thể:

- Sửa ngay bug hoặc vulnerability.
- Bổ sung test cho nhánh hoặc trường hợp biên chưa được kiểm tra.
- Refactor một phần mã có complexity hoặc duplication gây chi phí thay đổi.
- Ghi nhận nợ kỹ thuật và lập kế hoạch xử lý theo mức ưu tiên.
- Điều chỉnh rule hoặc quality profile nếu công cụ tạo cảnh báo không phù hợp, sau khi xác minh.
- Chấp nhận rủi ro có thời hạn theo đúng thẩm quyền nếu chưa thể sửa ngay.

### Bước 6: Đo lại và học từ kết quả

Sau khi sửa, chạy lại các kiểm tra trên revision mới. Đối chiếu metric, test, finding và hành vi thực tế. Ghi nhận điều gì đã cải thiện, điều gì chưa thay đổi và giả định nào cần xem xét lại.

Nếu cùng một loại finding liên tục xuất hiện, có thể cần cải thiện tài liệu, hướng dẫn review, rule set, test template hoặc kiến trúc. Vòng phản hồi có giá trị khi bài học được áp dụng vào những thay đổi tiếp theo.

## 5. Kết hợp các nguồn bằng chứng cụ thể

Không phải mọi vấn đề đều cần cùng một tập dữ liệu. Hãy chọn nguồn có liên quan tới câu hỏi đang cần trả lời.

| Câu hỏi | Dữ liệu định lượng/kỹ thuật | Kinh nghiệm cần bổ sung |
|---|---|---|
| Phương thức phức tạp có cần tách không? | Complexity, LOC, branch coverage, số lần sửa | Quy tắc nghiệp vụ, khả năng hiểu, ranh giới trách nhiệm |
| Duplication có nên trích xuất không? | Các block trùng, vị trí, lịch sử thay đổi | Chúng có cùng ý nghĩa, owner và lý do thay đổi không? |
| Module coverage thấp có rủi ro không? | Line/branch coverage, test result, complexity | Module xử lý chức năng nào, mức độ quan trọng và cách vận hành |
| Finding bảo mật có nghiêm trọng không? | Rule, severity, source-to-sink, scanner result | Ai có thể truy cập, dữ liệu nào bị ảnh hưởng, kiểm soát thực tế |
| Module thường gây sự cố vì sao? | Incident, change frequency, failure rate, logs | Lịch sử kiến trúc, phụ thuộc, quy trình triển khai và thao tác vận hành |
| PR lớn có khó review không? | Diff size, số tệp, số module, thời gian review | Mức liên quan giữa các thay đổi và lý do cần gom chúng |

Không cần thu thập mọi metric cho mọi quyết định. Dữ liệu quá nhiều nhưng không gắn với câu hỏi sẽ tạo nhiễu và làm chậm triage.

## 6. Ví dụ 1: complexity cao trong luồng thanh toán

Analyzer báo một phương thức xử lý thanh toán có cyclomatic complexity cao. Dashboard cũng cho thấy phương thức có nhiều nhánh và ít branch coverage. Nếu chỉ nhìn metric, nhóm có thể quyết định tách hàm ngay. Tuy nhiên, cần bổ sung ngữ cảnh.

Nhóm vận hành cho biết phương thức xử lý các trạng thái giao dịch từ cổng thanh toán bên ngoài; một số trạng thái chỉ xuất hiện khi timeout hoặc callback đến trễ. Chủ sở hữu mã xác nhận các nhánh này liên quan tới việc tránh ghi nhận thanh toán hai lần. Lịch sử Git cho thấy phương thức thường xuyên được sửa sau incident tích hợp.

Kết hợp bằng chứng:

1. Complexity cao và branch coverage thấp cho thấy luồng có nhiều đường đi chưa được kiểm tra.
2. Incident và Git history cho thấy đây là khu vực có rủi ro vận hành thực tế.
3. Kiến thức nghiệp vụ xác định các trạng thái callback trễ và xử lý lặp là trường hợp quan trọng.
4. Nhóm ưu tiên bổ sung test cho trạng thái timeout, callback lặp và thứ tự sự kiện; sau đó tách phần xác minh trạng thái nếu ranh giới trách nhiệm rõ.
5. CI xác nhận test mới, coverage nhánh và các kiểm tra hồi quy đạt trên revision mới.

Quyết định cải tiến dựa trên cả chỉ số và rủi ro vận hành, thay vì chỉ giảm complexity cho đẹp báo cáo.

## 7. Ví dụ 2: duplication giữa hai module nghiệp vụ

Analyzer báo hai block giống nhau trong module quản lý đơn hàng và module quản lý bảo hành. Cả hai có cùng cấu trúc kiểm tra ngày và trạng thái.

Người review kiểm tra nội dung và phát hiện một block kiểm tra thời hạn đổi trả, block còn lại kiểm tra thời hạn bảo hành. Cú pháp giống nhau nhưng nguồn quy tắc, cách tính ngày và chủ sở hữu nghiệp vụ khác nhau. Lịch sử PR cũng cho thấy hai chính sách thường được thay đổi độc lập.

Nhóm quyết định giữ hai phần mã độc lập, đồng thời ghi nhận lý do trong review. Nếu có một primitive kỹ thuật thật sự chung, chẳng hạn hàm so sánh hai ngày không chứa chính sách nghiệp vụ, nhóm có thể chia sẻ primitive đó. Finding duplication được xử lý theo ngữ cảnh thay vì tự động hợp nhất toàn bộ block.

## 8. Ví dụ 3: coverage thấp trong module legacy

Dashboard cho thấy một module cũ có overall line coverage thấp. Module này xử lý một số tác vụ nền quan trọng nhưng ít được thay đổi. Một số thành viên cho rằng module ổn định vì lâu nay ít incident.

Nhóm đối chiếu dữ liệu:

- Coverage thấp cho thấy nhiều dòng chưa được thực thi trong test hiện có.
- Git history cho thấy module ít thay đổi, nhưng mỗi lần thay đổi thường ảnh hưởng tới nhiều thành phần.
- Incident history ghi nhận một lỗi xử lý dữ liệu khi tác vụ chạy lại sau gián đoạn.
- Người vận hành giải thích tác vụ có thể được chạy lại thủ công sau khi job thất bại.

Nhóm không nhất thiết viết test cho mọi dòng cùng lúc. Họ ưu tiên test cho đường chạy lại, xử lý dữ liệu trùng và phục hồi sau lỗi; sau đó bổ sung test cho những phần được thay đổi trong các PR tiếp theo. Quality gate yêu cầu coverage trên mã mới và giữ xu hướng tổng thể không suy giảm, trong khi backlog theo dõi phần legacy còn thiếu.

Ví dụ này cho thấy kinh nghiệm vận hành có thể làm thay đổi thứ tự ưu tiên của một metric thấp. Khu vực ít thay đổi vẫn có thể có rủi ro cao nếu tác động khi lỗi lớn.

## 9. Chuyển hiểu biết của nhóm thành hồ sơ nợ kỹ thuật

Khi một vấn đề không thể giải quyết ngay trong PR hiện tại, nên ghi nhận vào backlog hoặc technical debt register. Hồ sơ giúp giữ lại ngữ cảnh để quyết định không phụ thuộc vào trí nhớ của một cá nhân.

Một bản ghi nên có:

| Trường | Nội dung |
|---|---|
| ID và tiêu đề | Định danh ngắn, mô tả vấn đề |
| Thành phần | Module, service, file hoặc luồng nghiệp vụ liên quan |
| Bằng chứng công cụ | Finding ID, metric, commit, quality report hoặc CI run |
| Ngữ cảnh nhóm | Lịch sử, ràng buộc, incident và cách sử dụng thực tế |
| Tác động | Ảnh hưởng tới người dùng, dữ liệu, bảo mật hoặc vận hành |
| Khả năng xảy ra | Điều kiện và tần suất có thể dẫn tới vấn đề |
| Hướng xử lý | Sửa bug, refactor, bổ sung test, thay đổi rule hoặc chấp nhận rủi ro |
| Owner | Người hoặc nhóm chịu trách nhiệm |
| Ước lượng | Phạm vi công việc và phụ thuộc cần thiết |
| Ưu tiên | Mức ưu tiên cùng lý do |
| Ngày xem xét | Thời điểm đánh giá lại hoặc hạn ngoại lệ |
| Tiêu chí hoàn tất | Bằng chứng nào cho thấy vấn đề đã được xử lý |

Ví dụ bản ghi minh họa:

```yaml
technical_debt:
  id: TD-042
  title: "Bổ sung kiểm thử phục hồi cho tác vụ đồng bộ"
  component: background-sync
  evidence:
    - "coverage: branch coverage thấp tại retry handler"
    - "incident: job chạy lại tạo bản ghi trùng"
    - "git: handler thường được sửa trong các lần khắc phục lỗi"
  context: "Tác vụ có thể được vận hành viên chạy lại sau timeout."
  impact: "Có nguy cơ sai lệch dữ liệu đồng bộ."
  action: "Thêm regression test và làm rõ cơ chế idempotency."
  owner: data-platform-team
  priority: high
  done_when:
    - "Test bao phủ retry và duplicate delivery"
    - "CI xác nhận regression suite đạt"
```

Đây là ví dụ cấu trúc, không phải schema bắt buộc. Không ghi token, dữ liệu cá nhân hoặc nội dung bí mật vào technical debt register; dùng mã tham chiếu tới hệ thống lưu bằng chứng có kiểm soát khi cần.

## 10. Ưu tiên nợ kỹ thuật bằng dữ liệu và phán đoán

Không phải mọi nợ kỹ thuật đều có cùng mức ưu tiên. Có thể đánh giá theo các chiều:

- **Impact:** hậu quả nếu vấn đề xảy ra.
- **Likelihood:** khả năng vấn đề xuất hiện hoặc tái diễn.
- **Exposure:** mức độ thành phần có thể bị tác động hoặc tiếp cận.
- **Change frequency:** tần suất khu vực được thay đổi.
- **Repair cost:** công sức và rủi ro để sửa.
- **Business criticality:** mức quan trọng của chức năng đối với người dùng và tổ chức.

Một mô hình định tính đơn giản có thể dùng ma trận khả năng xảy ra và tác động:

| Khả năng / Tác động | Thấp | Trung bình | Cao |
|---|---|---|---|
| Thấp | Theo dõi | Lên kế hoạch | Ưu tiên theo chu kỳ gần |
| Trung bình | Lên kế hoạch | Ưu tiên trung bình | Ưu tiên cao |
| Cao | Ưu tiên trung bình | Ưu tiên cao | Xử lý sớm theo quy trình rủi ro |

Đây là công cụ hỗ trợ thảo luận, không phải phép tính chính xác. Các lỗ hổng bảo mật, vấn đề dữ liệu hoặc nghĩa vụ tuân thủ có thể cần quy trình ưu tiên riêng. Chi phí sửa cũng cần được cân nhắc: một refactor lớn có thể chia thành nhiều bước nhỏ để giảm rủi ro và vẫn tạo tiến triển.

Kinh nghiệm nhóm giúp giải thích vì sao một khu vực quan trọng hoặc khó sửa; dữ liệu giúp kiểm tra mức độ thường xuyên và phạm vi ảnh hưởng. Cả hai cần xuất hiện trong lý do ưu tiên.

## 11. Đưa kết hợp bằng chứng vào commit, PR và CI

### Khi commit

Lập trình viên chạy kiểm tra nhanh, đọc finding và xác định vấn đề mới. Nếu gặp một khu vực có lịch sử lỗi hoặc phụ thuộc đặc biệt, họ ghi chú ngữ cảnh trong mô tả commit/PR hoặc liên kết tới issue kỹ thuật.

### Khi mở hoặc cập nhật PR

Reviewer đối chiếu finding với diff, yêu cầu nghiệp vụ, test và lịch sử thay đổi. Chủ sở hữu mã cung cấp kiến thức về kiến trúc và rủi ro của thành phần. Nếu có tranh luận về một metric, nhóm kiểm tra định nghĩa, baseline và phiên bản công cụ trước khi kết luận.

### Trong CI

CI tạo bằng chứng lặp lại được: kết quả build/test, coverage, analyzer finding, duplication, complexity và trạng thái quality gate. Kết quả phải gắn với đúng commit SHA và cấu hình đã sử dụng.

CI không thể tự thay thế phán đoán của nhóm. Với các finding cần ngữ cảnh, PR nên cung cấp liên kết tới báo cáo và workflow review để người có trách nhiệm ghi kết luận. Những điều kiện bắt buộc có thể được thể hiện bằng quality gate; các quyết định kiến trúc hoặc chấp nhận rủi ro cần quy trình phê duyệt phù hợp.

### Sau khi hợp nhất

Theo dõi xem cải tiến có giảm incident, giảm lỗi lặp lại, giúp PR dễ review hoặc làm thay đổi metric theo hướng mong muốn không. Nếu kết quả không như dự đoán, nhóm cần xem lại giả định và cách triển khai.

## 12. Các sai lầm khi kết hợp dữ liệu và kinh nghiệm

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Tin metric mà không xem định nghĩa | So sánh sai phạm vi hoặc sai loại chỉ số | Kiểm tra tool, version, baseline và mẫu số |
| Bỏ qua finding vì “chưa từng gặp lỗi” | Bỏ sót rủi ro chưa từng kích hoạt | Xác minh điều kiện, exposure và tác động |
| Dùng kinh nghiệm cá nhân làm kết luận cuối | Quyết định khó kiểm chứng và dễ thiên lệch | Ghi ví dụ, log, incident và giả định |
| Chỉ ưu tiên finding dễ sửa | Vấn đề rủi ro cao có thể tiếp tục tồn tại | Ưu tiên theo impact, likelihood và nghĩa vụ |
| Tối ưu một metric riêng lẻ | Tạo thay đổi hình thức, không cải thiện chất lượng | Đánh giá cùng test, kiến trúc và vận hành |
| Không ghi lại ngữ cảnh | Nhóm mất tri thức khi người phụ trách rời dự án | Lưu decision record và technical debt register |
| Không đo lại sau cải tiến | Không biết hành động có hiệu quả hay không | Đặt tiêu chí hoàn tất và so sánh kết quả sau sửa |

## 13. Checklist kết hợp dữ liệu và kinh nghiệm

- [ ] Finding và metric thuộc đúng project, branch, commit và baseline.
- [ ] Phiên bản analyzer, quality profile và phạm vi quét được ghi nhận.
- [ ] Dữ liệu thiếu, lỗi phân tích và kết quả thực sự bằng 0 được phân biệt.
- [ ] Đã xem lịch sử Git, incident hoặc thay đổi liên quan khi cần.
- [ ] Đã hỏi chủ sở hữu mã hoặc người vận hành về ngữ cảnh quan trọng.
- [ ] Các giả định và nhận xét được chuyển thành bằng chứng có thể kiểm tra.
- [ ] Đã đánh giá impact, likelihood, exposure và chi phí sửa.
- [ ] Quyết định ưu tiên có lý do và owner rõ ràng.
- [ ] Nợ kỹ thuật chưa xử lý được ghi nhận với tiêu chí hoàn tất.
- [ ] Sau sửa đã chạy lại test/analyzer và xác nhận kết quả trên revision mới.
- [ ] Nhóm xem lại hiệu quả và cập nhật rule, hướng dẫn hoặc thực hành khi cần.

## Kết luận

Dữ liệu finding và metric cho biết mã đang có dấu hiệu gì, thay đổi ra sao và các kiểm tra đã quan sát được điều gì. Kinh nghiệm của nhóm bổ sung ngữ cảnh về nghiệp vụ, kiến trúc, lịch sử và vận hành để hiểu mức độ quan trọng của những dấu hiệu đó. Khi xác minh dữ liệu, bổ sung ngữ cảnh, đánh giá tác động, ưu tiên có lý do và đo lại sau cải tiến, nhóm có thể quản lý nợ kỹ thuật thực chất hơn. Vòng phản hồi này giúp quyết định trong commit, PR và CI dựa trên cả bằng chứng có thể tái hiện lẫn hiểu biết của những người chịu trách nhiệm với hệ thống.
