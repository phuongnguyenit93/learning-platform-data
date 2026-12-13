# Chuyển công cụ mà vẫn giữ lịch sử quyết định quan trọng

Một nhóm có thể cần thay công cụ continuous inspection vì analyzer cũ không còn hỗ trợ ngôn ngữ đang dùng, chi phí vận hành tăng, kết quả thiếu chính xác, nền tảng không còn được bảo trì hoặc quy trình phát triển đã thay đổi. Chuyển sang công cụ mới có thể cải thiện khả năng phát hiện lỗi và trải nghiệm developer, nhưng cũng tạo ra một rủi ro quản trị: lịch sử finding, quyết định triage, ngoại lệ, baseline, quality profile và lý do thiết kế có thể bị đứt đoạn.

Nếu chỉ cài công cụ mới rồi bắt đầu đếm lại từ đầu, nhóm có thể mất dấu vì sao một rule từng bị tắt, finding nào đã được xác minh là false positive, rủi ro nào được chấp nhận, ngưỡng gate nào đã được thống nhất và nợ kỹ thuật nào đang được theo dõi. Báo cáo sau migration khi đó khó so sánh với lịch sử trước, còn các quyết định cũ có thể bị lặp lại hoặc vô tình đảo ngược.

Chuyển công cụ có trách nhiệm cần bảo toàn cả dữ liệu lẫn ngữ cảnh của quyết định. Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, hướng dẫn lập kế hoạch migration, ánh xạ rule và finding, lưu quyết định cấu hình, chạy song song để so sánh, chuyển đổi có kiểm soát và duy trì khả năng truy vết sau cutover.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao thay công cụ cần bảo toàn lịch sử quyết định, không chỉ chuyển file cấu hình.
- Kiểm kê tài sản cần chuyển: rule, profile, findings, suppressions, accepted risks, baselines, gates và reports.
- Phân biệt dữ liệu có thể migrate trực tiếp với dữ liệu cần mapping hoặc lưu trữ tham chiếu.
- Duy trì identity và trạng thái của finding qua hai hệ thống.
- So sánh metric và kết quả analyzer cũ/mới mà không tạo xu hướng giả.
- Lập decision record cho các lựa chọn migration và policy changes.
- Thiết kế giai đoạn dual-run, cutover và rollback.
- Giữ lịch sử report, commit SHA, tool version và approval.
- Quản lý các ngoại lệ và quyết định hết hạn sau khi chuyển đổi.

## 2. Migration là thay đổi hệ thống quyết định

Một công cụ continuous inspection không chỉ tạo finding. Nó còn tham gia vào cách nhóm định nghĩa chất lượng, phân loại rủi ro, đặt ngưỡng, chặn merge và theo dõi remediation. Vì vậy, thay công cụ có thể ảnh hưởng đến:

- **Detection model:** source/AST, bytecode, compiler integration, data-flow hoặc architecture analysis.
- **Rule semantics:** điều kiện kích hoạt, severity, confidence, rule ID và parameter.
- **Finding identity:** cách công cụ xác định một issue qua nhiều lần scan.
- **Workflow:** thời điểm chạy, source scope, branch/PR metadata và report publication.
- **Quality gate:** điều kiện pass/fail, new-code baseline và cách xử lý missing reports.
- **Governance:** ai sở hữu profile, ai phê duyệt suppression và ai chấp nhận risk.
- **Measurement:** coverage, duplication, complexity, issue count và technical debt.
- **Audit:** bằng chứng nào giải thích một quyết định đã được đưa ra trong quá khứ.

Nếu chỉ chuyển ruleset mà bỏ qua các phần này, nhóm có thể có một scanner mới nhưng không có lịch sử quản trị đáng tin cậy.

### Những câu hỏi cần trả lời trước migration

1. Vì sao cần thay công cụ và kết quả mong muốn là gì?
2. Công cụ cũ đang kiểm tra những loại vấn đề nào?
3. Những rule nào có rule tương đương trong công cụ mới?
4. Finding nào đang mở, đã sửa, false positive hoặc accepted risk?
5. Quyết định nào giải thích việc bật/tắt rule, threshold và exclusion?
6. Những metric nào cần tiếp tục so sánh qua thời gian?
7. Công cụ mới có thể import/export dữ liệu lịch sử ở mức nào?
8. Khi nào công cụ mới trở thành nguồn có thẩm quyền và cách rollback ra sao?

## 3. Kiểm kê tài sản trước khi chuyển

Trước khi cấu hình công cụ mới, hãy lập inventory từ hệ thống hiện tại. Inventory nên có owner, nguồn dữ liệu, phạm vi và trạng thái xác minh.

| Tài sản | Nội dung cần kiểm kê | Vì sao cần giữ |
|---|---|---|
| **Rule/profile** | Rule ID, tên, mô tả, parameter, severity, trạng thái enabled/disabled. | Giữ lại ý định policy và tránh vô tình thay đổi chuẩn chất lượng. |
| **Finding/issue** | Stable ID nếu có, rule, path, location, status, first/last seen, owner. | Theo dõi remediation và tránh mở lại công việc đã giải quyết. |
| **Suppression/exception** | Phạm vi, rationale, người phê duyệt, ngày review/expiry. | Không làm mất các quyết định ngoại lệ đã được chấp thuận. |
| **Accepted risk** | Risk description, impact, mitigation, approver và thời hạn. | Rủi ro vẫn tồn tại sau khi thay công cụ. |
| **Quality gate** | Conditions, thresholds, new-code definition và override history. | Giữ ý nghĩa của điều kiện merge/release. |
| **Baseline** | Branch/version/analysis ID và cách xác định new code. | Bảo đảm xu hướng và PR comparison có ngữ cảnh. |
| **Historical reports** | Raw reports, summary, analysis ID, commit SHA và tool version. | Cung cấp bằng chứng cho quyết định trong quá khứ. |
| **Decision records** | ADR, issue, PR, meeting decision hoặc policy change. | Giải thích vì sao cấu hình hiện tại có hình dạng như vậy. |
| **Integrations** | IDE, build plugin, CI action, status checks, dashboards và issue tracker. | Tránh đứt luồng feedback hoặc mất liên kết. |

### Đánh giá chất lượng dữ liệu cũ

Không nên migrate mọi bản ghi mà không kiểm tra. Một số finding có thể trùng, thiếu location, không còn thuộc source hiện tại hoặc được tạo từ analyzer version quá cũ. Hãy phân loại:

- Dữ liệu đã xác minh và có thể chuyển trực tiếp.
- Dữ liệu cần mapping hoặc chuẩn hóa.
- Dữ liệu cần lưu archive để tra cứu nhưng không import vào active issue list.
- Dữ liệu lỗi hoặc không đủ ngữ cảnh, cần đánh dấu limitation.

Việc loại bỏ bản ghi lỗi cần có log và lý do. Không âm thầm bỏ các issue khó chuyển để dashboard của công cụ mới trông gọn hơn.

## 4. Lưu quyết định, không chỉ lưu cấu hình cuối cùng

Một file cấu hình cho biết rule đang bật hay tắt, nhưng thường không giải thích tại sao. Lịch sử quyết định cần giữ cả bối cảnh, lựa chọn đã cân nhắc, người phê duyệt và điều kiện xem xét lại.

Các quyết định quan trọng thường gồm:

- Vì sao chọn một analyzer hoặc thay analyzer cũ.
- Vì sao một rule được bật, tắt hoặc cấu hình threshold cụ thể.
- Vì sao một package được exclude.
- Vì sao finding được xác nhận false positive hoặc accepted risk.
- Vì sao quality gate dùng ngưỡng và baseline hiện tại.
- Vì sao một finding được defer thay vì remediation ngay.
- Vì sao chọn mapping giữa rule cũ và rule mới.
- Vì sao chấp nhận khác biệt kết quả giữa hai công cụ trong giai đoạn chuyển tiếp.

### Nội dung tối thiểu của decision record

| Trường | Ý nghĩa |
|---|---|
| **Decision ID** | Mã tham chiếu ổn định. |
| **Date/status** | Ngày quyết định và trạng thái proposed/accepted/superseded. |
| **Context** | Vấn đề, ràng buộc và dữ liệu dẫn đến quyết định. |
| **Options** | Các phương án đã cân nhắc. |
| **Decision** | Lựa chọn được thông qua. |
| **Consequences** | Tác động, trade-off và giới hạn. |
| **Owner/approver** | Người chịu trách nhiệm và người phê duyệt. |
| **Evidence links** | Report, PR, issue, benchmark hoặc tài liệu liên quan. |
| **Review date/trigger** | Khi nào cần xem xét lại. |

Decision record không cần dài cho mọi thay đổi nhỏ. Nhưng quyết định ảnh hưởng đến policy, rủi ro, comparability hoặc lịch sử issue cần đủ ngữ cảnh để người khác hiểu sau nhiều tháng.

## 5. Ánh xạ rule giữa công cụ cũ và công cụ mới

Hai công cụ hiếm khi có tập rule tương đương hoàn toàn. Cùng tên hoặc mô tả gần giống không bảo đảm chúng kiểm tra cùng điều kiện.

### Các trạng thái mapping

| Trạng thái mapping | Ý nghĩa | Cách xử lý |
|---|---|---|
| **Equivalent** | Rule mới có mục tiêu và semantics gần tương đương sau khi xác minh. | Có thể dùng để duy trì policy, nhưng vẫn cần test mẫu. |
| **Partial** | Rule mới chỉ bao phủ một phần điều kiện cũ hoặc có scope khác. | Ghi rõ phần được và chưa được bao phủ. |
| **Split** | Một rule cũ được thay bằng nhiều rule mới. | Mapping một-nhiều và theo dõi từng nhánh. |
| **Merged** | Nhiều rule cũ được gom vào một rule mới. | Giữ danh sách nguồn và cách diễn giải trạng thái cũ. |
| **No equivalent** | Không có rule tương đương. | Giữ archive/compensating control hoặc chấp nhận gap có owner. |
| **New capability** | Công cụ mới phát hiện thêm loại vấn đề. | Triage riêng; không tự coi là regression do code vừa đổi. |

### Bảng mapping rule minh họa

| Rule cũ | Rule mới | Mapping | Ghi chú |
|---|---|---|---|
| `OLD-JAVA-014` | `NEW-STYLE-021` | Equivalent sau xác minh | Cùng mục tiêu naming; parameter pattern khác cần điều chỉnh. |
| `OLD-SEC-008` | `NEW-SEC-101`, `NEW-SEC-102` | Split | Rule cũ được tách thành source validation và data-flow sink. |
| `OLD-DESIGN-003` | — | No equivalent | Giữ architecture test riêng trong giai đoạn chuyển tiếp. |
| — | `NEW-BUG-220` | New capability | Detector mới; tạo baseline/triage riêng. |

Các ID trên chỉ là ví dụ. Bảng mapping thật phải lấy từ tài liệu và kết quả thử nghiệm của hai công cụ, không suy đoán tương đương từ tên rule.

### Kiểm tra semantics bằng mẫu code

Chọn các ví dụ đã biết:

- Code chắc chắn vi phạm rule.
- Code gần giống nhưng không nên bị báo.
- Trường hợp edge case, framework hoặc API nội bộ.
- Trường hợp suppression/accepted exception.
- Trường hợp rule cũ từng tạo false positive.

Chạy cả hai analyzer trên cùng source revision, so sánh finding và xác minh bằng review. Một mapping chỉ nên được đánh dấu equivalent sau khi nhóm xác nhận cả mục tiêu lẫn điều kiện kích hoạt đủ gần nhau.

## 6. Bảo toàn identity và trạng thái finding

Một finding có thể được nhận diện bằng rule ID, file path, line, fingerprint hoặc internal issue ID. Công cụ mới có thể tạo ID hoàn toàn khác. Nếu chỉ dựa vào ID của tool, lịch sử issue sẽ bị chia thành hai chuỗi.

### Tạo migration identity

Có thể duy trì một ID nội bộ cho finding hoặc issue được theo dõi qua migration. Bản ghi mapping nên giữ:

- Legacy tool và legacy issue ID.
- New tool và new issue ID nếu có.
- Rule mapping và trạng thái tương đương.
- Repository, module, file path và commit SHA.
- Finding fingerprint hoặc mô tả chuẩn hóa.
- Trạng thái trước/sau migration.
- Link đến report gốc và decision record.

Không nên dùng file path và line number làm identity duy nhất vì refactor có thể di chuyển dòng. Nếu tool hỗ trợ fingerprint hoặc stable issue key, lưu cả giá trị đó cùng metadata.

### Ánh xạ trạng thái

| Trạng thái cũ | Trạng thái sau migration có thể dùng | Điều kiện |
|---|---|---|
| Open | Open / needs triage | Finding vẫn tồn tại hoặc chưa được xác minh trên tool mới. |
| Confirmed / true positive | Confirmed / mapped | Có bằng chứng rằng finding tương ứng cùng vấn đề. |
| Resolved | Resolved (historical) | Có remediation evidence và scan xác nhận ở revision tương ứng. |
| False positive | False positive / reviewed exception | Giữ rationale và bằng chứng cũ; xác minh rule mới có cùng semantics. |
| Accepted risk | Accepted risk | Giữ approver, mitigation, scope và expiry. |
| Won't fix/deferred | Deferred / accepted decision | Giữ lý do, owner và review trigger. |
| Suppressed | Suppressed / exception pending review | Không tự chuyển suppression sang rule mới nếu semantics khác. |

### Không tự động đóng issue khi tool mới không phát hiện

Finding có thể biến mất vì:

- Code đã được sửa.
- Rule mới không có detector tương đương.
- Source scope hoặc exclusion khác.
- Parser/semantic resolution không hoàn tất.
- Finding fingerprint thay đổi.
- Rule bị tắt hoặc severity filter loại bỏ.

Vì vậy, “không thấy finding” không tự động có nghĩa “đã remediation”. Cần kiểm tra mapping, report completeness, scope và source diff trước khi cập nhật trạng thái.

## 7. Chuyển suppression và accepted risk

Suppression là một trong những phần dễ mất ngữ cảnh nhất khi migration. Cú pháp suppression giữa các công cụ có thể khác, và một exception hợp lệ ở analyzer cũ không nhất thiết áp dụng đúng cho analyzer mới.

### Trước khi chuyển

- Export danh sách suppression/exception hiện tại.
- Ghi rule ID, file/class/method scope và rationale.
- Lưu approver, owner, ngày tạo và ngày review/expiry.
- Xác định suppression nào là tạm thời, suppression nào là policy exception.
- Phân loại false positive với accepted risk.

### Khi chuyển sang công cụ mới

- Mapping từng suppression với rule mới đã xác minh.
- Không copy hàng loạt annotation nếu semantics hoặc phạm vi khác.
- Tạo exception record trung lập với tool khi không thể biểu diễn trực tiếp.
- Giữ link đến decision record và finding gốc.
- Chạy scan để xác nhận suppression có tác dụng đúng phạm vi.
- Đưa các exception chưa được xác minh vào hàng đợi review.

Accepted risk cần tiếp tục được theo dõi dù tool mới không còn hiển thị finding. Rủi ro là quyết định của tổ chức, không phải thuộc tính chỉ tồn tại trong một scanner.

## 8. Giữ quality gate và baseline có ý nghĩa

Quality gate là chính sách quyết định có cho phép merge/release hay không. Khi thay công cụ, cách tính finding count, severity, coverage hoặc duplication có thể thay đổi. Không nên chuyển nguyên các con số threshold mà chưa xác minh metric mới tương đương.

### Phân loại điều kiện gate

- **Policy invariant:** yêu cầu cần giữ, ví dụ không có vulnerability blocking mới.
- **Tool-specific condition:** phụ thuộc cách công cụ định nghĩa metric hoặc severity.
- **Operational condition:** scanner phải hoàn tất, report phải đầy đủ và gắn đúng commit.
- **Legacy debt condition:** theo dõi nợ cũ nhưng không nhất thiết chặn mọi PR.

### Baseline migration

Hãy lưu baseline cũ cùng commit, branch, analysis ID và định nghĩa new code. Sau đó xác định baseline tương ứng trên công cụ mới. Có thể cần tạo một mốc migration riêng, nhưng phải:

- Ghi ngày và lý do.
- Lưu kết quả cũ và mới trên cùng commit nếu có thể.
- Giải thích metric nào không so sánh trực tiếp.
- Không reset lịch sử để làm dashboard trông tốt hơn.
- Duy trì một chuỗi tham chiếu hoặc bảng đối chiếu cho báo cáo dài hạn.

Nếu metric của hai công cụ khác định nghĩa, hãy bắt đầu chuỗi mới cho metric mới và ghi rõ thời điểm chuyển. Không nối hai chuỗi thành một trend liền mạch khi mẫu số hoặc cách tính không tương đương.

## 9. Lưu lịch sử metric và report

Historical report là bằng chứng về những gì công cụ đã phát hiện tại một thời điểm. Không nên chỉ lưu summary cuối cùng nếu raw report có thể cần để điều tra hoặc audit.

Với mỗi analysis, lưu hoặc tham chiếu:

- Repository và commit SHA.
- Tool name, version và plugin/language analyzer version.
- Quality profile/ruleset revision và gate policy revision.
- Baseline, source scope và exclusions.
- Raw report, summary và analysis ID.
- Timestamp, CI run ID và build environment.
- Finding counts theo trạng thái/severity.
- Các quyết định triage, suppression và accepted risk liên quan.

### Archive cũ và active data mới

Không nhất thiết import mọi report cũ vào issue tracker mới. Có thể lưu raw reports trong archive có quyền truy cập, còn công cụ mới chỉ nhận các issue đang mở hoặc cần theo dõi. Tuy nhiên, active issue mới cần có link ngược đến legacy record để người xử lý hiểu lịch sử.

Archive nên có chỉ mục theo repository, commit, analysis ID, tool version và ngày. Đặt retention theo yêu cầu audit/security và xác định owner cho dữ liệu.

## 10. Chạy dual-run trước khi cutover

Dual-run là giai đoạn hai công cụ chạy trên cùng source revision. Đây là cách thực tế để hiểu khác biệt trước khi ngừng công cụ cũ.

### Mục tiêu dual-run

- Đánh giá rule coverage và mapping.
- So sánh finding count, severity và source locations.
- Xác định false positive/false negative có thể có.
- So sánh thời gian chạy, memory và độ ổn định.
- Kiểm tra report, status checks và quality gate integration.
- Xác minh việc lưu lịch sử và mapping issue.

### Cách tổ chức

1. Chọn repository/module đại diện.
2. Chốt commit SHA và build environment.
3. Chạy tool cũ và tool mới trên cùng source scope.
4. Lưu raw reports và provenance của cả hai.
5. Chuẩn hóa findings theo rule mapping và finding identity.
6. Triage chênh lệch theo nhóm: confirmed, false positive, unmatched, scope mismatch.
7. Đo hiệu năng và kiểm tra CI integration.
8. Ghi kết luận và điều kiện cutover.

Trong dual-run, nên tránh để cả hai công cụ cùng tạo blocking status hoặc comment trùng lặp trên PR. Có thể cho công cụ mới chạy ở chế độ advisory/shadow, trong khi công cụ cũ vẫn là gate có thẩm quyền đến khi migration được phê duyệt.

### Bảng so sánh dual-run

| Hạng mục | Công cụ cũ | Công cụ mới | Kết luận cần ghi |
|---|---|---|---|
| Rule coverage | Rule/profile đang dùng | Rule/profile mapping | Gap, equivalent và new capability. |
| Findings | Open/confirmed counts | New findings và mapped findings | Chênh lệch đã triage. |
| Severity | Severity model cũ | Severity model mới | Mapping và ngoại lệ. |
| Metrics | Coverage/duplication/complexity | Metric mới | Tương đương hay phải mở chuỗi mới. |
| Performance | Runtime/resource | Runtime/resource | Đáp ứng vận hành hay không. |
| Gate | Điều kiện cũ | Mô phỏng điều kiện mới | Rủi ro thay đổi merge decision. |
| Reports | Format/archive | Format/archive | Tính đầy đủ và khả năng truy xuất. |

## 11. Kế hoạch cutover

Cutover là thời điểm công cụ mới trở thành nguồn có thẩm quyền cho một hoặc nhiều chức năng. Không nên chuyển mọi thứ cùng lúc nếu hệ thống lớn hoặc có nhiều repository.

### Điều kiện sẵn sàng

- Rule mapping đã được review và các gap quan trọng có owner.
- Finding migration có identity và trạng thái kiểm tra được.
- Suppression/accepted risks đã được bảo toàn hoặc có archive tham chiếu.
- Quality gate và baseline mới đã được xác minh trên commit đại diện.
- CI/IDE/report integrations hoạt động.
- Người vận hành biết cách đọc report và xử lý lỗi.
- Rollback plan đã được thử hoặc có thể thực hiện.
- Stakeholders được thông báo về thay đổi và tác động.

### Chuyển theo giai đoạn

Có thể cutover theo repository, module hoặc loại kiểm tra:

1. Bắt đầu với một repository thử nghiệm.
2. Chuyển source/style checks trước nếu mapping đơn giản.
3. Chuyển bug/security analyzers sau khi dual-run và triage.
4. Chuyển quality gate khi metric và policy đã được xác minh.
5. Mở rộng sang nhóm repository tiếp theo.
6. Ngừng tool cũ sau thời gian ổn định và khi archive/decision records đã được xác nhận.

Không để hai công cụ cùng có quyền ghi trạng thái cuối cho một check name hoặc issue identity mà không có cơ chế phân biệt. Trạng thái authoritative phải rõ trong từng giai đoạn.

## 12. Rollback và xử lý khi migration có vấn đề

Rollback có thể cần thiết nếu tool mới không tương thích, làm pipeline quá chậm, report sai hoặc mapping khiến gate chặn sai.

Kế hoạch rollback nên xác định:

- Version và cấu hình cuối cùng của công cụ cũ.
- Rule/profile/gate revision trước migration.
- Cách khôi phục status check và CI integration.
- Cách giữ report và finding được tạo trong dual-run.
- Cách tránh duplicate issues khi quay lại.
- Người có thẩm quyền quyết định rollback.
- Điều kiện và thời hạn để thử cutover lại.

Rollback không có nghĩa xóa kết quả của tool mới. Giữ report và triage records để hiểu nguyên nhân, đồng thời đánh dấu rõ tool nào là authoritative sau rollback. Nếu công cụ cũ đã hết hỗ trợ hoặc có rủi ro bảo mật, rollback cần là biện pháp tạm thời có approval và kế hoạch thay thế.

## 13. Quản trị cấu hình sau migration

Sau cutover, cần một nguồn có thẩm quyền cho cấu hình để tránh drift giữa IDE, local build, CI và server.

Nên quản lý:

- Tool/plugin versions và compatibility matrix.
- Quality profile/ruleset cùng revision.
- Rule parameters, severity và exclusions.
- New-code baseline và quality gate policy.
- Suppressions/accepted risks và expiry.
- Mapping từ legacy rule/finding IDs.
- Decision records và change log.
- CI integration, required checks và report retention.

### Quy trình thay đổi cấu hình

1. Đề xuất thay đổi kèm mục đích và phạm vi.
2. Xác định tác động đến rule mapping, findings và gate.
3. Thử nghiệm trên repository hoặc golden corpus đại diện.
4. Review bởi owner công cụ và owner codebase liên quan.
5. Ghi decision record và version cấu hình.
6. Rollout có thông báo và theo dõi.
7. Lưu bằng chứng và rollback option.

Không nên sửa profile trực tiếp trên server mà không có bản lưu hoặc change record. Nếu công cụ yêu cầu cấu hình server-side, cần export/snapshot định kỳ và lưu revision theo quy trình quản trị.

## 14. Mẫu decision record cho tool migration

Mẫu dưới đây có thể lưu trong hệ thống ADR hoặc repository governance:

```markdown
# Decision: Migrate Java quality analysis platform

## Status
Accepted / <date>

## Context
- Current tool and limitations:
- Repositories/modules affected:
- Important existing policies and integrations:
- Historical records that must remain traceable:

## Options considered
- Keep current tool:
- Replace with candidate tool:
- Run both tools:

## Decision
- Selected tool and versions:
- Scope of first rollout:
- Authoritative tool during each phase:

## Migration mapping
- Rule mapping location:
- Finding identity mapping:
- Suppression/accepted-risk handling:
- Baseline and quality-gate strategy:

## Evidence
- Dual-run commits and reports:
- Performance comparison:
- Known gaps and false positives:

## Consequences and risks
- Behavior changes:
- Non-comparable metrics:
- Remaining risks:

## Ownership
- Tool owner:
- Repository owners:
- Approver:
- Review date / rollback trigger:
```

Mẫu này giúp lưu cả quyết định và lý do. Các giá trị cần được điền bằng dữ liệu thực của migration; không nên để các phần “known gaps” hoặc “remaining risks” trống chỉ để làm quyết định trông hoàn chỉnh.

## 15. Mẫu mapping finding

Một bảng mapping trung lập với công cụ có thể giúp duy trì lịch sử:

```yaml
migration_record:
  migration_id: quality-tool-migration-2026
  repository: orders-service
  legacy:
    tool: legacy-analyzer
    issue_id: OLD-ISSUE-1842
    rule_id: OLD-JAVA-014
    status: accepted-risk
    commit_sha: 7a91c2d
  current:
    tool: new-analyzer
    issue_id: NEW-ISSUE-992
    rule_id: NEW-STYLE-021
    mapping: equivalent-validated
  decision:
    record_id: ADR-042
    owner: orders-team
    approver: quality-governance
    review_date: 2027-03-31
```

Đây là schema minh họa, không phải format bắt buộc của một sản phẩm. Có thể dùng issue tracker, database hoặc file migration manifest; điều quan trọng là giữ liên kết hai chiều và không làm mất legacy ID.

## 16. Audit và khả năng truy vết

Sau migration, người đọc cần lần theo được chuỗi:

**Finding cũ → quyết định triage → mapping rule → finding mới → remediation/accepted risk → report xác minh.**

Audit record nên lưu:

- Ai export/import hoặc mapping dữ liệu.
- Khi nào mapping được tạo và phiên bản tool nào được dùng.
- Ai xác nhận equivalent, false positive hoặc accepted risk.
- Ai thay profile, threshold, baseline hoặc exclusion.
- Gate override và lý do.
- Report/commit dùng để xác minh.
- Thời điểm cutover và tool authoritative.

Audit log cần bảo vệ khỏi sửa/xóa trái phép và có retention phù hợp. Không nên chỉ giữ bảng mapping cuối cùng nếu không thể biết ai đã đưa ra quyết định và dựa trên bằng chứng nào.

## 17. Bảo mật dữ liệu trong quá trình migration

Export/import report có thể tạo thêm bản sao source snippets, vulnerability details và metadata nội bộ. Hãy:

- Chỉ export các trường cần thiết.
- Dùng kênh truyền và storage được phê duyệt.
- Kiểm soát quyền truy cập archive và mapping files.
- Không đưa token, credential hoặc dữ liệu khách hàng vào migration manifest.
- Xác minh report mới không công khai raw details ngoài ý muốn.
- Đặt retention cho export tạm và xóa bản sao khi hết mục đích.
- Ghi audit cho người tải xuống hoặc import dữ liệu nhạy cảm.

Nếu công cụ mới là dịch vụ bên ngoài, cần đánh giá chính sách xử lý dữ liệu, vùng lưu trữ và quyền truy cập trước khi upload source hoặc raw report.

## 18. Đánh giá migration thành công

Migration không thành công chỉ vì scanner mới chạy được hoặc dashboard mới có ít finding hơn. Hãy đánh giá trên nhiều chiều:

| Chiều đánh giá | Câu hỏi |
|---|---|
| **Coverage of controls** | Các loại rủi ro và policy quan trọng có tiếp tục được kiểm tra không? |
| **Finding continuity** | Issue quan trọng có giữ được identity, trạng thái và lịch sử không? |
| **Decision continuity** | Lý do rule, gate, exclusion và accepted risk có truy xuất được không? |
| **Metric comparability** | Metric nào so sánh được; metric nào cần bắt đầu chuỗi mới? |
| **Operational reliability** | CI, IDE, report upload và quality gate có ổn định không? |
| **Performance/cost** | Thời gian chạy, memory, runner usage và chi phí thay đổi ra sao? |
| **Developer experience** | Finding có rõ, ít trùng và dễ xử lý không? |
| **Auditability** | Có thể tái dựng quyết định và report của thời điểm trước không? |

### Tiêu chí kết thúc migration

- Các repository trong scope đã chuyển hoặc có trạng thái ngoại lệ rõ.
- Rule gaps và new capabilities đã được triage.
- Finding và accepted-risk records quan trọng có liên kết lịch sử.
- Quality gate mới đã được phê duyệt và vận hành ổn định.
- Historical reports và decision records có thể truy xuất.
- Tool cũ đã được retire theo kế hoạch, hoặc vẫn còn trong giai đoạn archive với owner rõ.
- Stakeholders biết nơi tìm report và cách xử lý finding sau migration.

## 19. Ví dụ xuyên suốt: thay static analyzer trong hệ thống nhiều module

Một tổ chức dùng analyzer A cho nhiều repository Java. Analyzer A sắp hết hỗ trợ JDK mới và không còn đáp ứng nhu cầu data-flow analysis. Nhóm chọn analyzer B.

### Trước migration

- Export profile, rules, parameters và exclusions.
- Lưu report gần nhất cho từng repository cùng commit SHA và version.
- Export open findings, accepted risks, suppressions và owner.
- Tập hợp ADR/PR giải thích các threshold và ngoại lệ quan trọng.
- Chốt baseline và danh sách required checks.

### Dual-run

- Chạy A và B trên cùng commit và source scope.
- Đánh dấu B là shadow/advisory; A vẫn là gate authoritative.
- Mapping rule theo equivalent/partial/split/no-equivalent.
- Triage findings mới/mất đi và so sánh report completeness.
- Đo thời gian chạy, memory và false-positive rate.
- Tạo mapping identity cho issue quan trọng.

### Cutover

- Phê duyệt profile/gate mới và các gap còn lại.
- Chuyển từng repository theo lịch.
- Cập nhật required check names và dashboard links.
- Giữ archive report A và liên kết sang issue B.
- Theo dõi failure rate và feedback trong thời gian ổn định.

### Sau cutover

- Analyzer B là nguồn authoritative.
- Analyzer A chỉ còn trong archive/read-only theo retention.
- Accepted risks vẫn giữ owner và expiry.
- Các metric không tương đương bắt đầu trend mới, có migration annotation.
- Quyết định và mapping được lưu để lần thay công cụ sau không phải làm lại từ đầu.

## 20. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ migrate file cấu hình. | Mất finding history, suppression và lý do policy. | Kiểm kê cả dữ liệu, quyết định và integration. |
| Coi rule cùng tên là tương đương. | Thay đổi detection semantics mà không nhận ra. | Mapping và xác minh bằng mẫu code. |
| Tự động đóng finding không xuất hiện trên tool mới. | Rủi ro có thể bị bỏ qua do scope/rule khác. | Xác minh source scope, mapping và report completeness. |
| Copy toàn bộ suppression sang tool mới. | Ngoại lệ có thể rộng hoặc sai semantics. | Review từng suppression và giữ decision record. |
| Reset baseline mà không lưu lịch sử. | Mất khả năng giải thích xu hướng trước/sau. | Lưu baseline cũ và ghi migration baseline riêng. |
| So sánh metric không cùng định nghĩa. | Tạo kết luận cải thiện hoặc suy giảm sai. | Đánh dấu metric non-comparable và bắt đầu chuỗi mới. |
| Cho hai tool cùng làm gate authoritative. | Status/comment trùng hoặc kết quả ghi đè nhau. | Quy định tool authoritative theo từng giai đoạn. |
| Ngừng tool cũ trước khi dual-run đủ. | Gap phát hiện chỉ lộ ra sau cutover. | Chạy shadow mode và có tiêu chí sẵn sàng. |
| Không lưu report gốc. | Không thể audit quyết định hoặc giải thích finding cũ. | Archive report cùng provenance và access controls. |
| Không có rollback plan. | Khó phục hồi khi tool mới lỗi hoặc gate chặn sai. | Chuẩn bị version/config cũ và cách giữ dữ liệu dual-run. |

## 21. Checklist chuyển công cụ mà vẫn giữ lịch sử quyết định

### Inventory và decision history

- [ ] Đã kiểm kê rule/profile, findings, suppressions, accepted risks và gates.
- [ ] Có historical reports cùng commit SHA, analysis ID và tool version.
- [ ] Có decision records giải thích các policy/exclusion quan trọng.
- [ ] Dữ liệu lỗi, trùng hoặc thiếu ngữ cảnh được phân loại và ghi nhận.
- [ ] Có owner cho inventory và migration mapping.

### Mapping và so sánh

- [ ] Rule mapping dùng trạng thái equivalent/partial/split/merged/no-equivalent.
- [ ] Mapping đã được xác minh trên mẫu code đại diện.
- [ ] Finding identity giữ legacy ID và liên kết sang ID mới.
- [ ] False positive, accepted risk, suppression và remediation được phân biệt.
- [ ] Metric/baseline không tương đương được ghi rõ.
- [ ] Dual-run dùng cùng commit và provenance có thể so sánh.

### Cutover và vận hành

- [ ] Có tiêu chí sẵn sàng và tool authoritative theo từng giai đoạn.
- [ ] Quality gate, required checks và report integration đã được kiểm tra.
- [ ] Có rollback plan và owner phê duyệt.
- [ ] Historical reports và decision records vẫn truy xuất được.
- [ ] Người dùng biết nơi xem finding và cách xử lý sau migration.
- [ ] Tool cũ được retire/archive theo chính sách, không xóa bằng chứng cần thiết.

### Governance lâu dài

- [ ] Tool/plugin versions và profile có nguồn quản lý rõ.
- [ ] Thay đổi rule, threshold, baseline và suppression có audit.
- [ ] Accepted risks có owner, mitigation và review date.
- [ ] Migration mapping được duy trì khi finding được sửa hoặc chuyển trạng thái.
- [ ] Báo cáo phân biệt dữ liệu lịch sử, dữ liệu mới và metric không thể so sánh.

Chuyển công cụ mà vẫn giữ lịch sử quyết định quan trọng đòi hỏi nhóm bảo toàn cả finding lẫn lý do phía sau cấu hình. Khi inventory được lập trước, rule/finding được mapping có xác minh, suppression và accepted risk giữ nguyên ngữ cảnh, hai công cụ được chạy song song trên cùng commit và cutover có rollback, nhóm có thể tận dụng công cụ mới mà không đánh mất trí nhớ kỹ thuật của tổ chức. Lịch sử đó giúp các quyết định chất lượng tiếp theo dựa trên bằng chứng thay vì lặp lại những tranh luận đã được giải quyết.
