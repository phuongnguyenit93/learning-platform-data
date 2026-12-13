# Thời hạn lưu, lịch sử và khả năng truy xuất bằng chứng

Báo cáo kiểm tra chất lượng mã chỉ có giá trị lâu dài khi nhóm có thể tìm lại, hiểu đúng ngữ cảnh và chứng minh báo cáo được tạo từ phiên bản mã nào. Một dashboard hiện tại cho biết trạng thái mới nhất, nhưng thường không đủ để giải thích vì sao Quality Gate của một pull request (PR) trước đây thất bại, rule nào đã tạo finding, coverage được tính trên phạm vi nào hoặc ai đã chấp nhận một ngoại lệ.

Vì vậy, hệ thống continuous inspection cần có chính sách lưu trữ và lịch sử bằng chứng. Chính sách phải xác định dữ liệu nào được lưu, lưu bao lâu, ai được truy cập, cách liên kết report với commit và cấu hình, cách tìm lại bằng chứng khi review hoặc kiểm toán, và khi nào dữ liệu phải được xóa. Lưu mọi thứ vô thời hạn làm tăng chi phí và rủi ro dữ liệu; xóa quá sớm khiến nhóm mất khả năng điều tra và giải thích quyết định. Mục tiêu là giữ đủ bằng chứng trong khoảng thời gian phù hợp với nhu cầu kỹ thuật, vận hành và chính sách của tổ chức.

## Vì sao cần thời hạn lưu và lịch sử?

Một lần phân tích có thể tạo ra nhiều loại dữ liệu: findings, metric, Quality Gate, test report, coverage report, log scanner, artifact, cấu hình rule/profile và thông tin về lần chạy CI. Các dữ liệu này phục vụ những mục đích khác nhau:

- Developer cần xem kết quả của commit hoặc PR để sửa finding.
- Reviewer cần biết điều kiện gate tại thời điểm phê duyệt.
- Module owner cần theo dõi xu hướng bug, code smell, coverage, duplication và complexity.
- Security team cần truy lại vulnerability, quyết định triage và ngoại lệ đã được chấp nhận.
- Platform team cần điều tra lỗi scanner, thay đổi toolchain hoặc report bị thiếu.
- Engineering leadership cần bằng chứng về xu hướng chất lượng theo repository, release hoặc giai đoạn.
- Auditor hoặc người điều tra sự cố có thể cần chứng minh ai đã thay đổi policy và kết quả nào đã được dùng để ra quyết định.

Nếu chỉ giữ trạng thái hiện tại, một finding đã đóng có thể biến mất khỏi dashboard mà không còn dấu vết về thời điểm phát hiện, cách xử lý và người xác nhận. Nếu chỉ lưu file report mà thiếu commit SHA, tool version hoặc Quality Profile, người đọc sau này có thể không biết report phản ánh điều kiện nào.

### Những câu hỏi chính sách cần trả lời

1. Loại báo cáo và bằng chứng nào cần lưu?
2. Thời hạn lưu được tính từ lúc tạo, lần truy cập cuối, thời điểm merge hay thời điểm phát hành?
3. Có cần giữ lâu hơn cho release, incident, vulnerability hoặc quyết định ngoại lệ không?
4. Dữ liệu nào được lưu trong hệ thống phân tích, artifact store, CI provider hoặc kho lưu trữ dài hạn?
5. Ai có quyền xem, tải xuống, sửa metadata hoặc xóa dữ liệu?
6. Làm sao chứng minh report thuộc đúng repository, commit, PR, run và cấu hình?
7. Làm sao tìm lại bằng chứng khi nhánh đã xóa, project đã chuyển hoặc scanner đã nâng cấp?
8. Khi hết hạn, dữ liệu được xóa, ẩn khỏi giao diện hay chuyển sang lưu trữ lạnh?
9. Backup, bản sao, export và legal hold được xử lý thế nào?

Chính sách tốt phải trả lời được các câu hỏi này bằng quy trình và cấu hình cụ thể, không chỉ ghi một con số số ngày chung cho mọi dữ liệu.

## Phân biệt các loại dữ liệu cần lưu

Không nên coi tất cả dữ liệu do scanner tạo ra là một loại report duy nhất. Mỗi loại có giá trị, kích thước và thời hạn cần thiết khác nhau.

| Loại dữ liệu | Nội dung | Nhu cầu lưu thường gặp |
|---|---|---|
| **Snapshot phân tích** | Findings và metrics tại một commit/branch. | Lịch sử xu hướng, so sánh trước/sau và điều tra thay đổi. |
| **Finding history** | Finding được tạo, cập nhật, xác nhận, đóng, mở lại hoặc chấp nhận. | Truy vết triage, remediation và quyết định. |
| **Quality Gate result** | Điều kiện gate, giá trị metric, pass/fail và thời điểm đánh giá. | Chứng minh điều kiện merge/release tại thời điểm đó. |
| **Test execution report** | Test đã chạy, pass/fail, skipped và thời gian. | Điều tra test regression và xác nhận phạm vi test. |
| **Coverage report** | Line/branch coverage và dữ liệu liên quan. | Phân tích coverage theo commit, module hoặc release. |
| **Scanner/build log** | Phiên bản công cụ, lỗi, warning và quá trình thực thi. | Gỡ lỗi CI và tái lập kết quả. |
| **Rule/Profile/Gate configuration** | Rule bật/tắt, tham số, severity và điều kiện gate. | Giải thích vì sao cùng mã có thể cho kết quả khác ở hai thời điểm. |
| **CI metadata** | Repository, PR, branch, commit SHA, run ID và trigger. | Liên kết report với nguồn tạo. |
| **Artifact/SBOM/provenance** | Package, image, danh sách dependency và bằng chứng build. | Truy vết release và điều tra rủi ro chuỗi cung ứng. |
| **Exception/approval record** | Lý do, người phê duyệt, phạm vi và thời hạn ngoại lệ. | Kiểm tra quyết định chấp nhận rủi ro. |

Một số nền tảng giữ snapshot và finding history trong database; CI provider giữ log; artifact store giữ report dạng file; SCM giữ trạng thái PR. Chính sách cần chỉ rõ nguồn dữ liệu chính cho từng mục và cách liên kết chúng. Không nên giả định một dashboard duy nhất đang giữ tất cả bằng chứng.

## Thiết kế thời hạn lưu theo mục đích

Thời hạn lưu nên được xác định theo mục đích sử dụng, mức độ nhạy cảm, chi phí và yêu cầu nội bộ. Có thể phân nhóm:

- **Vận hành ngắn hạn:** log chi tiết của job, file tạm và report phục vụ debug gần thời điểm chạy.
- **Lịch sử kỹ thuật:** snapshot, findings, metrics và gate result dùng để theo dõi xu hướng.
- **Bằng chứng release:** kết quả phân tích, test, coverage, SBOM và provenance gắn với phiên bản đã phát hành.
- **Bằng chứng bảo mật/ngoại lệ:** finding nghiêm trọng, quyết định chấp nhận rủi ro và hồ sơ xử lý incident.
- **Dữ liệu quản trị:** lịch sử thay đổi Quality Profile, Quality Gate, branch policy và quyền truy cập.

Ví dụ một chính sách minh họa:

| Nhóm dữ liệu | Thời hạn ví dụ | Lý do và cách xử lý |
|---|---:|---|
| Log CI chi tiết của PR thông thường | 30-90 ngày | Phục vụ điều tra lỗi gần thời điểm chạy; sau đó xóa hoặc chỉ giữ metadata tối thiểu. |
| Report test/coverage của PR | 90-180 ngày | Hỗ trợ review và so sánh trong một số chu kỳ phát triển. |
| Snapshot chất lượng nhánh chính | 1-3 năm hoặc theo nhu cầu xu hướng | Theo dõi chất lượng qua release và thay đổi cấu hình. |
| Bằng chứng của release | Theo vòng đời hỗ trợ sản phẩm | Liên kết với artifact và quyết định phát hành. |
| Finding bảo mật và exception | Theo chính sách bảo mật/incident | Giữ lịch sử xác minh, remediation và chấp nhận rủi ro. |
| Audit log thay đổi quyền/policy | Theo chính sách quản trị | Truy vết người thay đổi và thời điểm thay đổi. |

Các khoảng thời gian trên chỉ là ví dụ để thảo luận, không phải chuẩn bắt buộc hay tư vấn pháp lý. Tổ chức cần xác định thời hạn thật theo hợp đồng, chính sách dữ liệu, nghĩa vụ pháp lý áp dụng, thời gian hỗ trợ sản phẩm và khả năng lưu trữ. Nếu có yêu cầu chuyên ngành, cần được bộ phận có thẩm quyền xác nhận.

### Tính thời điểm bắt đầu của retention

Thời hạn có thể được tính từ nhiều mốc:

- Thời điểm tạo report.
- Thời điểm CI run kết thúc.
- Thời điểm PR được merge hoặc đóng.
- Thời điểm release được phát hành.
- Thời điểm finding được đóng hoặc exception hết hạn.
- Thời điểm dữ liệu không còn được truy cập trong một khoảng thời gian.

Chọn mốc phù hợp với mục đích. Ví dụ, retention của log CI thường tính từ lúc run kết thúc; bằng chứng release có thể tính từ ngày phát hành hoặc kết thúc vòng đời hỗ trợ; exception có thời hạn riêng từ ngày phê duyệt. Ghi rõ mốc tính giúp tránh cách hiểu khác nhau giữa các nhóm.

### Lưu trữ nóng, lạnh và xóa

Không phải dữ liệu nào cũng cần ở hệ thống truy vấn nhanh trong toàn bộ thời hạn. Có thể phân tầng:

1. **Hot storage:** dữ liệu gần đây, được truy cập thường xuyên và cần truy vấn nhanh.
2. **Warm storage:** lịch sử ít truy cập nhưng cần phục hồi trong thời gian hợp lý.
3. **Cold/archive storage:** bằng chứng dài hạn, ít truy cập, có thể cần thời gian phục hồi lâu hơn.
4. **Deletion:** dữ liệu đã hết mục đích lưu và không thuộc diện phải giữ đặc biệt được xóa theo quy trình.

Khi chuyển tầng, giữ metadata và chỉ dẫn truy xuất đủ để người dùng biết report đang ở đâu, cách phục hồi và thời gian dự kiến. Nếu archive cần giải nén hoặc nhập lại vào hệ thống phân tích, hãy kiểm tra khả năng đọc được trước khi coi quy trình lưu trữ đã hoàn tất.

## Lưu lịch sử thay đổi, không chỉ trạng thái mới nhất

Snapshot hiện tại cho biết hệ thống đang ở đâu. Lịch sử cho biết hệ thống đã đi tới đó như thế nào. Để giải thích thay đổi chất lượng, cần giữ sự kiện hoặc snapshot theo thời gian.

Ví dụ, một module có coverage 82% trong release trước và 76% ở release hiện tại. Chỉ hai con số chưa giải thích được nguyên nhân. Cần biết:

- Commit hoặc PR nào thay đổi phạm vi mã được đo.
- Test nào được thêm, xóa hoặc bị skip.
- Coverage tool và phiên bản scanner có thay đổi không.
- Generated code hoặc exclusion pattern có được điều chỉnh không.
- Baseline/new-code reference có thay đổi không.
- Report có thiếu module hoặc bị lỗi import không.

Lịch sử cấu hình và report giúp phân biệt regression thật với thay đổi cách đo. Nếu rule/profile được cập nhật, hệ thống nên lưu thời điểm, người thay đổi, nội dung thay đổi và phạm vi áp dụng.

### Mô hình sự kiện cho finding

Một finding có thể trải qua các trạng thái như:

```text
Detected
   |
   v
Triaged -----> Accepted / False positive
   |
   v
In progress
   |
   v
Fixed -----> Verified closed
   |
   +--------> Reopened (nếu xuất hiện lại)
```

Đây là mô hình khái quát; trạng thái thực tế phụ thuộc công cụ. Lịch sử nên ghi nhận từng lần chuyển trạng thái, người thực hiện, thời điểm, lý do và liên kết tới commit/PR liên quan. Không chỉ lưu trạng thái cuối cùng vì sẽ mất thông tin ai đã xác nhận finding hoặc vì sao nó được đóng.

### Phân biệt finding identity và finding instance

Một finding có thể được nhận diện qua rule, file, vị trí, nội dung hoặc fingerprint. Khi code được di chuyển, fingerprint có thể thay đổi hoặc công cụ có thể ghép finding mới với finding cũ. Hệ thống báo cáo cần giữ định danh ổn định nhất có thể và ghi nhận sự kiện re-identification nếu công cụ hỗ trợ.

Không nên coi hai finding cùng rule và cùng file là một finding nếu vị trí hoặc đoạn mã khác nhau. Ngược lại, một finding được sửa rồi xuất hiện lại ở cùng vị trí có thể cần liên kết với lịch sử trước. Cần hiểu cách công cụ tạo fingerprint trước khi tổng hợp số liệu backlog.

## Liên kết bằng chứng với đúng commit và lần chạy

Mỗi report cần có metadata đủ để trả lời “báo cáo này được tạo từ đâu và trong điều kiện nào?”. Một bộ metadata tối thiểu có thể gồm:

| Trường | Mục đích |
|---|---|
| Repository/project key | Xác định nguồn mã. |
| Branch/tag và PR ID | Xác định ngữ cảnh thay đổi. |
| Commit SHA | Xác định chính xác snapshot source. |
| Base/target SHA hoặc merge base | Giải thích phạm vi diff/new code của PR. |
| CI provider, workflow, run ID và job ID | Truy lại lần thực thi. |
| Trigger và thời điểm | Biết report đến từ push, PR, merge, release hay lịch. |
| Scanner/analyzer version | Xác định engine tạo findings. |
| Quality Profile/rule version | Giải thích rule nào được áp dụng. |
| Quality Gate version/config | Giải thích điều kiện pass/fail. |
| Build toolchain và dependency lock | Tái lập build hoặc hiểu môi trường phân tích. |
| Test/coverage report identity | Xác định report nào đã được nhập. |
| Artifact/report digest | Kiểm tra file bằng chứng không bị thay đổi. |
| Người hoặc workload identity | Truy vết nguồn tạo và thao tác liên quan. |

Tên nhánh không đủ để xác định report vì branch có thể được force push hoặc xóa. Timestamp cũng không đủ vì nhiều run có thể xảy ra trong cùng khoảng thời gian. Commit SHA, run ID và project key cần được lưu cùng nhau.

### Gắn Quality Gate với điều kiện tại thời điểm đánh giá

Quality Gate result cần giữ:

- Trạng thái cuối cùng: pass, fail, error, pending hoặc trạng thái tương đương.
- Các điều kiện đã đánh giá.
- Giá trị metric thực tế và ngưỡng tương ứng.
- Phạm vi new code hoặc overall code.
- Findings khiến gate thất bại.
- Phiên bản Quality Gate/profile và thời điểm đánh giá.
- Commit SHA và analysis/task ID.

Nếu ngưỡng coverage thay đổi từ 70% lên 80%, report cũ cần giữ ngưỡng 70% tại thời điểm đó. Không nên mở report cũ rồi hiển thị trạng thái theo gate mới mà không phân biệt. Có thể cung cấp chức năng đánh giá lại lịch sử theo policy hiện tại, nhưng phải đánh dấu đó là kết quả tái tính toán, không phải quyết định gốc đã được đưa ra.

## Khả năng truy xuất bằng chứng

Truy xuất tốt nghĩa là người có quyền có thể tìm được report cần thiết và hiểu được report mà không phải đoán tên file hoặc hỏi người đã tạo nó.

Hãy thiết kế cách tìm kiếm theo các chiều:

- Repository/project và module.
- Commit SHA, branch, tag, PR ID hoặc release version.
- CI run ID, workflow, job và thời gian.
- Finding key/fingerprint, rule ID, severity và trạng thái.
- Quality Gate status và điều kiện thất bại.
- Metric như coverage, duplication, complexity và code smell.
- Người xử lý, owner hoặc team.
- Phiên bản scanner, profile và policy.

### Ví dụ truy vấn bằng chứng

Một câu hỏi điều tra thường gặp: “Vì sao PR 248 được merge dù report coverage ở thời điểm đó thấp hơn ngưỡng hiện tại?” Để trả lời, cần truy được:

1. PR 248 và commit SHA đã được merge.
2. CI run đã tạo status check cho commit đó.
3. Coverage report được nhập trong run.
4. Quality Gate version và ngưỡng coverage tại thời điểm đánh giá.
5. Kết quả gate gốc và mọi ngoại lệ đã được phê duyệt.
6. Người phê duyệt và audit event liên quan.

Nếu chỉ có dashboard hiện tại, có thể không tái dựng được điều kiện lịch sử. Vì vậy, cần lưu snapshot của policy hoặc tham chiếu bất biến tới phiên bản cấu hình.

### API và export

Nếu nền tảng cung cấp API, có thể dùng API để lấy findings, metrics, gate result và metadata cho báo cáo nội bộ. Hãy:

- Dùng API version ổn định và ghi nhận phiên bản endpoint.
- Phân trang đầy đủ để không bỏ sót findings.
- Xử lý rate limit, retry và lỗi truy cập.
- Lưu thời điểm truy vấn và bộ lọc đã sử dụng.
- Không coi kết quả export là snapshot đầy đủ nếu API chỉ trả dữ liệu hiện tại.
- Bảo vệ token API và giới hạn quyền đọc theo project.

Export CSV/JSON/PDF có thể hữu ích cho báo cáo, nhưng file export cần kèm metadata nguồn, thời điểm tạo và bộ lọc. Một bảng CSV không có commit SHA hoặc định nghĩa metric có thể gây hiểu sai khi được chia sẻ ngoài ngữ cảnh.

## Giữ bằng chứng khi nhánh hoặc PR không còn tồn tại

Feature branch thường bị xóa sau khi merge. PR có thể được đóng, repository có thể được archive hoặc chuyển đổi. Nếu report chỉ gắn với tên branch hiện tại, khả năng truy xuất sẽ mất khi ref bị xóa.

Với dữ liệu cần giữ, hãy lưu:

- Commit SHA và repository identity.
- PR ID và target branch tại thời điểm review.
- Merge commit hoặc commit được đưa vào nhánh chính.
- Run ID và status check tương ứng.
- Snapshot findings/metrics và gate result.
- Profile/policy version và các exception liên quan.

Nếu nền tảng giữ report theo branch, cần biết hành vi khi branch bị xóa hoặc đổi tên. Với release quan trọng, có thể giữ tag bất biến hoặc export bằng chứng sang kho lưu trữ dài hạn theo chính sách. Không nên giữ toàn bộ feature branch chỉ để giữ report nếu có cách lưu metadata và snapshot đáng tin cậy hơn.

## Bảo vệ tính toàn vẹn của lịch sử

Bằng chứng chỉ hữu ích khi người đọc có thể tin rằng nó không bị sửa âm thầm. Đối với dữ liệu quan trọng, cần có kiểm soát:

- **Phân quyền:** developer có thể xem report; quyền sửa/xóa lịch sử cần giới hạn.
- **Audit log:** ghi nhận ai thay đổi policy, trạng thái finding, exception hoặc retention.
- **Append-only/event history:** lưu sự kiện thay đổi thay vì chỉ ghi đè trạng thái cuối khi công cụ hỗ trợ.
- **Checksum/digest:** xác định nội dung report/artifact đã export.
- **Chữ ký hoặc immutable storage:** áp dụng cho bằng chứng release/incident có mức rủi ro cao.
- **Backup/restore:** có khả năng phục hồi dữ liệu và kiểm tra định kỳ.
- **Clock/time consistency:** lưu timestamp có múi giờ rõ ràng và đồng bộ thời gian hệ thống.

Không phải mọi log CI cần chữ ký số hoặc kho bất biến. Chọn mức bảo vệ theo tác động nếu dữ liệu bị sửa hoặc mất. Với quyết định release, exception bảo mật hoặc bằng chứng incident, yêu cầu integrity thường cao hơn report debug thông thường.

### Không ghi đè bằng chứng gốc

Khi report được tạo lại, hãy tạo snapshot mới hoặc phiên bản export mới. Không ghi đè file cũ bằng nội dung mới dưới cùng một định danh nếu cần giữ lịch sử. Nếu phải sửa metadata sai, lưu audit record nêu giá trị cũ, giá trị mới, người sửa và lý do.

Nếu một finding được đánh dấu false positive rồi sau đó được xác minh là vấn đề thật, lịch sử cần thể hiện lần thay đổi quyết định. Không xóa dấu vết của trạng thái trước chỉ để dashboard hiện tại gọn hơn.

## Quyền truy cập và bảo vệ dữ liệu trong report

Báo cáo chất lượng có thể chứa source snippet, đường dẫn nội bộ, tên hệ thống, dependency, thông tin lỗ hổng và chi tiết kiến trúc. Vì vậy, quyền truy cập report cần phù hợp với mức nhạy cảm.

Một mô hình phân quyền có thể gồm:

| Vai trò | Quyền thường cần |
|---|---|
| Developer | Xem findings/report của repository được cấp quyền; cập nhật trạng thái finding theo quy trình. |
| Reviewer/Code Owner | Xem report của PR và bằng chứng gate cần cho review. |
| Module owner | Xem lịch sử module, xu hướng và backlog. |
| Security team | Xem vulnerability/hotspot, exception và lịch sử xác minh theo phạm vi. |
| Platform administrator | Quản lý tích hợp, retention, backup và cấu hình hệ thống. |
| Auditor/read-only reviewer | Đọc bằng chứng và audit log trong phạm vi được phê duyệt. |

Không cấp quyền quản trị chỉ để tải report. Dùng SSO/RBAC nếu nền tảng hỗ trợ, giới hạn token API theo project và rà soát quyền định kỳ. Với export chứa source snippet hoặc vulnerability details, giới hạn nơi lưu và người nhận.

### Giảm dữ liệu không cần thiết

Chỉ lưu trường dữ liệu phục vụ mục đích đã xác định. Tránh đưa token, secret, dữ liệu khách hàng hoặc nội dung test nhạy cảm vào log/report. Có thể cần redact thông tin trước khi export hoặc chia sẻ với bên ngoài.

Nếu report có source snippet, hãy đánh giá xem snippet có cần giữ trong toàn bộ thời hạn hay chỉ cần finding key, rule, vị trí và metadata. Cân bằng giữa khả năng điều tra và giảm lượng source code được sao chép sang hệ thống khác.

## Xóa dữ liệu và xử lý yêu cầu hết hạn

Retention policy cần xác định hành vi khi hết hạn. Các lựa chọn có thể là xóa ngay, chuyển archive, ẩn khỏi truy vấn thường hoặc giữ một bản metadata tối thiểu. Cần phân biệt “không còn hiển thị trên dashboard” với “đã xóa khỏi mọi nơi”.

Quy trình xóa cần xem xét:

- Bản ghi chính trong nền tảng phân tích.
- Log và artifact trong CI provider.
- Export ở object storage hoặc kho báo cáo.
- Cache, bản sao tạm và dữ liệu đồng bộ sang hệ thống ticketing.
- Backup và bản sao phục hồi.
- Bản sao đã tải về bởi người dùng nếu chính sách tổ chức kiểm soát được.
- Dữ liệu được giữ theo legal hold hoặc điều tra incident.

Backup có thể có chu kỳ hết hạn riêng. Khi xóa dữ liệu khỏi hệ thống chính, bản sao trong backup có thể chỉ được loại bỏ khi backup hết vòng đời; chính sách cần mô tả rõ thời điểm và cách dữ liệu được xử lý nếu backup được phục hồi.

### Legal hold và ngoại lệ retention

Nếu dữ liệu liên quan tới incident, tranh chấp hoặc yêu cầu giữ đặc biệt, có thể cần tạm dừng xóa theo quy trình được tổ chức phê duyệt. Legal hold cần có owner, phạm vi, lý do, ngày bắt đầu và điều kiện kết thúc. Khi hold được gỡ, dữ liệu quay lại chu kỳ retention thông thường nếu không còn mục đích giữ khác.

Không tự ý đặt legal hold hoặc kéo dài thời hạn vô hạn chỉ vì report có thể hữu ích trong tương lai. Việc này cần được quyết định bởi vai trò có thẩm quyền và có audit trail.

## Backup, phục hồi và kiểm tra khả năng đọc lại

Backup giúp phục hồi khi database, object storage hoặc cấu hình bị mất. Nhưng một bản backup chưa được thử restore chưa chứng minh dữ liệu có thể sử dụng.

Chính sách backup nên nêu:

- Thành phần nào được backup: database, report store, object storage, cấu hình và audit log.
- Tần suất và thời điểm backup.
- Mục tiêu thời gian phục hồi (RTO) và điểm phục hồi (RPO) nếu tổ chức xác định.
- Mã hóa và quyền truy cập backup.
- Thời hạn giữ backup.
- Cách kiểm tra tính toàn vẹn và phục hồi thử.
- Cách xử lý dữ liệu đã hết hạn khi restore backup cũ.

Sau khi restore, hệ thống cần áp dụng lại retention policy hoặc chạy quy trình đồng bộ deletion/hold để tránh dữ liệu hết hạn xuất hiện trở lại. Cần kiểm tra liên kết giữa snapshot, finding history, report file và metadata vẫn còn nguyên.

## Ví dụ: truy xuất bằng chứng của một release

Một service phát hành phiên bản `2.8.0`. Sau vài tháng, nhóm cần điều tra vì sao một code smell quan trọng đã có trong release và Quality Gate khi đó vẫn pass.

Để trả lời, nhóm truy xuất:

1. Release tag và commit SHA của `2.8.0`.
2. CI run tạo artifact và report cho commit đó.
3. Scanner version, Quality Profile và rule ID liên quan.
4. Snapshot findings tại thời điểm phân tích.
5. Quality Gate result cùng các ngưỡng và metric lúc đánh giá.
6. Lịch sử finding cho biết nó được phân loại thế nào, ai xử lý và có exception hay không.
7. Audit log thay đổi rule/profile/gate trong giai đoạn phát hành.

Nhóm phát hiện rule liên quan đã bị tắt trong profile trước release để giảm false positive, và thay đổi được phê duyệt trong một PR cấu hình riêng. Vì report và profile history được giữ cùng metadata, nhóm có thể giải thích gate pass là kết quả của policy tại thời điểm đó. Nhóm sau đó bật lại rule, tạo finding mới trên mã hiện tại và lập kế hoạch remediation.

Ví dụ cho thấy report lịch sử không chỉ phục vụ kiểm toán. Nó giúp nhóm hiểu quyết định kỹ thuật, phát hiện khoảng trống trong policy và cải thiện quy trình.

## Ví dụ cấu hình retention theo nhóm dữ liệu

Đoạn dưới đây là pseudocode minh họa cách mô tả policy. Không phải cú pháp của một sản phẩm cụ thể:

```yaml
quality_evidence_retention:
  ci_logs:
    retention_days: 60
    start_from: run_completed_at
    storage_tier: hot_then_delete

  pull_request_reports:
    retention_days: 180
    start_from: pr_closed_at
    storage_tier: hot_then_archive

  main_branch_snapshots:
    retention_days: 1095
    start_from: analysis_created_at
    storage_tier: warm

  release_evidence:
    retention: product_support_lifecycle
    required_metadata:
      - repository
      - commit_sha
      - run_id
      - scanner_version
      - quality_profile_version
      - quality_gate_result
      - artifact_digest

  exceptions:
    retention: until_expiry_plus_policy_period
    require_audit: true
```

Các con số chỉ để minh họa cách tách chính sách. Trước khi triển khai, tổ chức cần chọn thời hạn thực, xác định storage tier, retention của backup, cách áp dụng legal hold và owner chịu trách nhiệm. Hệ thống phải xử lý timezone và mốc thời gian nhất quán.

## Đo hiệu quả của chính sách lưu trữ

Retention không chỉ là chi phí lưu trữ. Cần đánh giá liệu bằng chứng có thể tìm và sử dụng được khi cần.

Một số chỉ số hữu ích:

- Tỷ lệ report quan trọng có đủ commit SHA, run ID và tool/profile metadata.
- Thời gian trung bình để tìm lại bằng chứng của một PR hoặc release.
- Tỷ lệ truy vấn/export thành công trong phạm vi quyền.
- Số report bị thiếu do retention quá ngắn hoặc job không upload.
- Số lần report không đọc được do định dạng/tool đã lỗi thời.
- Chi phí hot/warm/cold storage theo nhóm dữ liệu.
- Số dữ liệu đã hết hạn nhưng chưa được xóa theo policy.
- Số ngoại lệ retention/legal hold đang mở và owner tương ứng.
- Kết quả kiểm tra restore và tính toàn vẹn backup.
- Số lần audit phát hiện thiếu lịch sử policy hoặc finding transition.

Nếu người dùng mất nhiều giờ để tìm một report, vấn đề có thể nằm ở metadata hoặc index chứ không phải thời hạn lưu. Nếu chi phí tăng nhanh, hãy xem dữ liệu nào cần lưu file đầy đủ và dữ liệu nào chỉ cần snapshot/metadata. Không rút ngắn retention của bằng chứng release quan trọng chỉ để giảm chi phí mà chưa đánh giá tác động.

## Quy trình thiết lập và duy trì retention

1. **Kiểm kê nguồn dữ liệu:** liệt kê nền tảng scanner, CI, SCM, artifact store, ticketing và export.
2. **Phân loại bằng chứng:** tách log, snapshot, findings, metrics, gate result, config history, release evidence và exception.
3. **Xác định mục đích:** ghi ai dùng dữ liệu, dùng để quyết định gì và cần truy xuất tới mức nào.
4. **Chọn thời hạn:** xác định mốc bắt đầu, thời lượng, điều kiện archive/delete và ngoại lệ.
5. **Thiết kế metadata:** bảo đảm mỗi report có repository, commit, run, tool/profile và policy identity.
6. **Thiết lập quyền:** áp dụng RBAC, audit log, token tối thiểu và quy tắc export.
7. **Cấu hình storage lifecycle:** phân tầng hot/warm/cold, backup và deletion.
8. **Thử truy xuất:** chọn PR/release cũ và kiểm tra có thể tìm đủ report, gate, config và artifact không.
9. **Thử xóa/restore:** xác minh dữ liệu hết hạn được xử lý và backup restore không làm dữ liệu đã xóa xuất hiện sai policy.
10. **Rà soát định kỳ:** điều chỉnh theo nhu cầu sản phẩm, chi phí, rủi ro và chính sách tổ chức.

## Checklist thời hạn lưu, lịch sử và truy xuất bằng chứng

- [ ] Đã phân loại report, snapshot, finding history, gate result, log, config và artifact.
- [ ] Mỗi nhóm dữ liệu có mục đích, owner và thời hạn lưu rõ ràng.
- [ ] Mốc bắt đầu tính retention được định nghĩa.
- [ ] Thời hạn ví dụ đã được thay bằng chính sách thực tế được phê duyệt.
- [ ] Dữ liệu release, security finding và exception có quy tắc riêng khi cần.
- [ ] Lịch sử finding và thay đổi rule/profile/gate được giữ đủ để giải thích quyết định.
- [ ] Report gắn với repository, commit SHA, PR, run ID và timestamp.
- [ ] Có metadata về scanner, rule/profile, gate, build toolchain và report identity.
- [ ] Có cách tìm theo project, commit, PR, release, finding, severity và run.
- [ ] Export có metadata nguồn, thời điểm và bộ lọc.
- [ ] Quyền xem, sửa, export và xóa được phân tách.
- [ ] Report không lưu secret hoặc dữ liệu nhạy cảm không cần thiết.
- [ ] Bằng chứng quan trọng có kiểm soát integrity/audit phù hợp.
- [ ] Archive có quy trình phục hồi và kiểm tra khả năng đọc.
- [ ] Deletion bao gồm hệ thống chính, export, bản sao và backup theo policy.
- [ ] Legal hold có owner, phạm vi, thời hạn và audit trail.
- [ ] Backup được thử restore và retention được áp dụng lại sau phục hồi.
- [ ] Có chỉ số theo dõi khả năng truy xuất, chi phí và dữ liệu hết hạn.

Thời hạn lưu, lịch sử và khả năng truy xuất bằng chứng giúp báo cáo chất lượng trở thành hồ sơ có thể giải thích và kiểm chứng. Hãy phân loại dữ liệu theo mục đích, đặt retention phù hợp, giữ lịch sử finding và policy, đồng thời gắn mỗi kết quả với đúng repository, commit, run và cấu hình. Kết hợp quyền truy cập, audit, backup, archive và xóa dữ liệu có kiểm soát để người cần có thể tìm lại bằng chứng trong thời hạn được phép mà tổ chức vẫn quản lý được chi phí và rủi ro dữ liệu.
