# Cổng thất bại hàng loạt sau khi đổi hồ sơ hoặc phiên bản analyzer

Khi nhiều Quality Gate cùng chuyển sang Failed ngay sau một lần thay Quality Profile hoặc nâng phiên bản analyzer, cần xem đây là một sự cố có khả năng ảnh hưởng diện rộng. Một thay đổi dùng chung có thể làm thay đổi rule được kích hoạt, cách phân tích mã, cách tính metric hoặc điều kiện gate trên nhiều repository cùng lúc.

Tuy nhiên, sự trùng khớp về thời điểm chưa đủ để kết luận tất cả lỗi đều là false failure. Analyzer mới có thể phát hiện những vấn đề thật mà phiên bản cũ bỏ sót; profile mới có thể chủ động siết tiêu chuẩn; hoặc pipeline có thể đang thiếu dữ liệu, dùng sai scope hay gặp lỗi tương thích. Mục tiêu chẩn đoán là phân biệt các khả năng đó bằng bằng chứng, khôi phục phản hồi đáng tin cậy và xử lý đúng các commit/PR bị ảnh hưởng.

Quy trình an toàn gồm: xác nhận sự cố và giới hạn rollout, thu thập metadata của lần phân tích, khoanh vùng repository và run bị ảnh hưởng, đối chứng trên cùng commit, phân loại nguyên nhân, chọn rollback hoặc forward fix, rồi re-analysis và cập nhật trạng thái có thể truy nguyên.

## 1. Nhận diện dấu hiệu sự cố diện rộng

Một sự cố thường được nghi ngờ khi nhiều repository, branch hoặc pull request bắt đầu thất bại trong một khoảng thời gian ngắn và có chung một thay đổi gần đây.

Các dấu hiệu đáng chú ý:

- Nhiều Quality Gate chuyển Failed ngay sau khi profile hoặc analyzer được cập nhật.
- Một nhóm rule mới xuất hiện hàng loạt ở nhiều repository.
- Số finding tăng hoặc giảm đột ngột dù commit không có thay đổi tương ứng.
- Coverage hoặc duplication thay đổi mạnh trên nhiều dự án cùng lúc.
- Scanner bắt đầu báo lỗi parser, plugin, runtime hoặc không tương thích ngôn ngữ.
- Analysis hoàn tất nhưng gate thất bại ở cùng một điều kiện mới.
- Pipeline không còn import được report hoặc không publish được analysis result.
- Các repository dùng chung profile gặp vấn đề, trong khi repository dùng profile khác vẫn bình thường.

Một repository thất bại đơn lẻ có thể là vấn đề cục bộ. Nhiều repository cùng thất bại sau một thay đổi dùng chung là tín hiệu cần kiểm tra phạm vi rộng hơn.

### Phân biệt trạng thái ban đầu

| Dấu hiệu quan sát | Khả năng cần điều tra |
|---|---|
| Analysis Completed, Quality Gate Failed | Rule/finding mới, threshold thay đổi hoặc scope khác |
| Analysis Error / Incomplete | Scanner, plugin, build, report import hoặc hạ tầng |
| Gate Passed nhưng findings giảm bất thường | Rule bị tắt, exclusion mở rộng hoặc kết quả không đầy đủ |
| Metric chuyển về 0 hoặc No Data | Report thiếu, mapping sai hoặc bước thu thập không chạy |
| Chỉ một ngôn ngữ thất bại sau nâng analyzer | Plugin/parser hoặc compatibility của ngôn ngữ đó |
| Cùng một rule xuất hiện ở nhiều project | Profile dùng chung, rule parameter hoặc thay đổi analyzer |
| Kết quả thay đổi giữa các lần chạy cùng commit | Cache, dependency, môi trường hoặc dữ liệu đầu vào không ổn định |

Không gộp mọi tình huống vào một trạng thái “CI failed”. Gate failure có nghĩa phân tích đã đưa ra kết quả không đạt; analysis error có nghĩa chưa có kết quả đáng tin để kết luận.

## 2. Hành động tức thời để giới hạn ảnh hưởng

Khi nghi ngờ một thay đổi dùng chung gây lỗi hàng loạt, cần giới hạn phạm vi trước khi tiếp tục rollout.

Các hành động ban đầu:

1. Ghi nhận thời điểm bắt đầu và thay đổi gần nhất.
2. Tạm dừng rollout profile/analyzer tới repository chưa cập nhật.
3. Giữ lại policy version và analyzer version hiện tại để điều tra.
4. Không tự động nới threshold hoặc tắt rule để làm các PR xanh trở lại.
5. Xác định các merge/release decision đang dựa trên kết quả mới.
6. Thông báo cho quality/platform owner và nhóm sở hữu repository bị ảnh hưởng.
7. Nếu kết quả chưa đáng tin, đánh dấu cần xác minh hoặc analysis incomplete theo workflow; không công bố Passed.
8. Tạo incident hoặc change record để tập trung timeline, run ID và quyết định.

Việc tạm dừng rollout không đồng nghĩa phải tắt toàn bộ inspection. Nếu một nhóm project vẫn phân tích ổn định và không dùng cấu hình bị ảnh hưởng, có thể tiếp tục theo policy đã xác minh. Cần khoanh vùng thay đổi dùng chung và giữ các kiểm soát đáng tin cậy đang hoạt động.

### Không xử lý bằng cách làm xanh toàn bộ gate

Một đợt thất bại hàng loạt tạo áp lực khôi phục nhanh, nhưng tắt rule, bỏ scanner job hoặc tăng threshold diện rộng có thể biến false failure thành false pass. Trước khi thay đổi tiêu chuẩn, phải xác định gate thất bại do finding thật, policy mới hay phân tích không hợp lệ.

## 3. Thu thập bằng chứng trước khi thay đổi

Để chẩn đoán, cần có thể tái tạo kết quả và so sánh trước/sau. Lưu thông tin cho ít nhất một project đại diện và một số project bị ảnh hưởng khác nhau.

### Metadata của analysis

- Repository/project, branch và pull request.
- Source commit SHA và target/base SHA.
- Merge-base hoặc New Code baseline.
- Analysis ID, pipeline run ID và attempt.
- Thời điểm bắt đầu/kết thúc.
- Analysis mode và trạng thái completeness.
- Scanner/analyzer version.
- Plugin, language analyzer và runtime version.
- Quality Profile ID/version và rule parameters.
- Quality Gate ID/version, metric, operator và threshold.
- Exclusions/inclusions và source/test mapping.
- Build tool, compiler, framework và dependency lockfile.
- Test report, coverage report và artifact digest.
- Cache state, runner image và môi trường thực thi.

### Bằng chứng về thay đổi

- PR/commit thay đổi Quality Profile hoặc rule.
- Release notes của analyzer/plugin.
- Danh sách rule được thêm, sửa, tắt hoặc đổi severity.
- Thay đổi parameter và ngưỡng.
- Thay đổi baseline, exclusion hoặc scope.
- Compatibility matrix và cảnh báo migration.
- Log scanner, server và pipeline.
- Kết quả analysis gần nhất trước rollout.

Không chỉ lưu ảnh chụp dashboard. Hãy lưu report và cấu hình có thể liên kết với commit, policy version và analysis ID. Nếu chỉ có số finding tổng mà không có rule, component và vị trí, việc phân loại nguyên nhân sẽ khó chính xác.

## 4. Lập timeline và xác định điểm bắt đầu

Timeline giúp kiểm tra liệu thay đổi cấu hình hoặc analyzer có liên quan tới thời điểm lỗi hay không.

Một bảng timeline có thể gồm:

| Thời điểm | Sự kiện | Phạm vi | Bằng chứng |
|---|---|---|---|
| T0 | Analysis cuối cùng với cấu hình cũ | Project A/B/C | Run ID, commit, policy version |
| T1 | Quality Profile mới được publish | Các project gắn profile | Change record, profile diff |
| T2 | Analyzer/plugin được nâng cấp | Nhóm ngôn ngữ Java | Version, deployment log |
| T3 | Các PR đầu tiên thất bại | Nhiều repository | Gate result và finding list |
| T4 | Rollout được tạm dừng | Nhóm project liên quan | Incident update |
| T5 | Đối chứng cùng commit bắt đầu | Project đại diện | Analysis IDs |

Đánh dấu chính xác thay đổi nào xảy ra ở T1 và T2. Nếu profile và analyzer được cập nhật cùng lúc, cần tách chúng trong các lần chạy đối chứng để biết yếu tố nào tạo ra chênh lệch.

## 5. Khoanh vùng blast radius

Không phải mọi repository đều chịu tác động như nhau. Lập danh sách theo thành phần dùng chung:

- Repository đang dùng Quality Profile vừa thay đổi.
- Project dùng analyzer/plugin vừa nâng cấp.
- Ngôn ngữ và framework được hỗ trợ bởi plugin đó.
- Branch và PR được phân tích trong khoảng thời gian sự cố.
- Project dùng chung baseline hoặc Quality Gate.
- Pipeline template hoặc scanner image được cập nhật đồng loạt.
- Release/merge decision đã dựa trên kết quả có khả năng sai.

### Ma trận affected scope

| Nhóm | Profile | Analyzer | Dấu hiệu | Ưu tiên điều tra |
|---|---|---|---|---|
| Project A | Profile v4 | Analyzer v7 | Gate fail, rule mới tăng mạnh | Cao |
| Project B | Profile v4 | Analyzer v7 | Parser error | Cao |
| Project C | Profile v3 | Analyzer v7 | Gate vẫn Passed | Đối chứng analyzer |
| Project D | Profile v4 | Analyzer v6 | Gate fail | Đối chứng profile |
| Project E | Profile v3 | Analyzer v6 | Không thay đổi | Control group |

Bảng trên là ví dụ. Dùng nó để tách nhóm theo profile và analyzer, thay vì chỉ gom theo thời điểm thất bại. Nếu mọi project đều cập nhật cùng lúc, hãy chọn một commit cố định và tái chạy từng cấu hình riêng biệt trong môi trường kiểm soát.

## 6. Phân biệt bốn nhóm nguyên nhân chính

Một cổng thất bại hàng loạt sau thay đổi thường thuộc một hoặc nhiều nhóm sau.

### A. Thay đổi policy hoặc Quality Profile

- Rule được bật mới.
- Rule parameter thay đổi.
- Severity hoặc activation thay đổi.
- Profile kế thừa từ profile cha mới.
- Profile được gán nhầm cho project hoặc ngôn ngữ.
- Custom rule hoặc rule template thay đổi.

Dấu hiệu: analysis hoàn tất, findings mới tập trung vào các rule/profile vừa thay đổi.

### B. Thay đổi analyzer hoặc plugin

- Parser thay đổi cách hiểu cú pháp.
- Rule implementation thay đổi.
- Framework model hoặc symbol resolution thay đổi.
- Plugin không tương thích với server/scanner/runtime.
- Bug regression trong phiên bản mới.
- Một số ngôn ngữ hoặc source level không còn được hỗ trợ như trước.

Dấu hiệu: cùng profile nhưng analyzer mới tạo kết quả khác; có thể kèm warning, parser error hoặc thay đổi rule behavior.

### C. Thay đổi dữ liệu, scope hoặc baseline

- Exclusion/inclusion thay đổi.
- Source/test mapping sai.
- New Code Definition hoặc reference branch đổi.
- Coverage report thuộc commit khác.
- Dependency graph hoặc build output không đầy đủ.
- Cache được tái sử dụng từ cấu hình cũ.

Dấu hiệu: metric hoặc finding thay đổi vì tập dữ liệu được phân tích khác, không nhất thiết vì rule logic.

### D. Thay đổi pipeline hoặc hạ tầng

- Scanner job chạy với tham số khác.
- Runtime/runner image thay đổi.
- Token hoặc quyền truy cập thiếu.
- Report upload thất bại.
- Job timeout hoặc publish trước khi analysis hoàn tất.
- Kết quả cũ ghi đè trạng thái mới.

Dấu hiệu: analysis không hoàn tất, report thiếu hoặc pipeline logs có lỗi hạ tầng.

Có thể có nhiều nguyên nhân đồng thời. Ví dụ, analyzer mới tạo finding thật nhưng pipeline đồng thời import coverage sai. Cần phân tích từng loại kết quả riêng.

## 7. Đối chứng trên cùng commit để tách nguyên nhân

Đây là bước quan trọng nhất để biết thay đổi profile hay analyzer đã tác động ra sao. Chọn một hoặc vài commit đại diện, sau đó giữ cố định:

- Source commit SHA.
- Target SHA/baseline nếu kết quả phụ thuộc PR.
- Build configuration và dependency.
- Test và coverage report.
- Scanner parameters ngoài phần đang thử.
- Exclusions và source mapping.
- Môi trường chạy càng tương đương càng tốt.

Sau đó chạy các tổ hợp cần thiết:

| Lần chạy | Profile | Analyzer | Mục đích |
|---|---|---|---|
| A | Cũ | Cũ | Baseline đã biết |
| B | Mới | Cũ | Cô lập tác động của profile |
| C | Cũ | Mới | Cô lập tác động của analyzer |
| D | Mới | Mới | Tái hiện trạng thái đang gây sự cố |

So sánh findings theo rule ID, component, location, severity và evidence; so sánh metric theo cùng scope. Nếu không thể chạy analyzer cũ với profile mới do compatibility, ghi rõ giới hạn và dùng phương án đối chứng phù hợp.

### Ví dụ kết quả đối chứng

| Kết quả | A: cũ/cũ | B: mới/cũ | C: cũ/mới | D: mới/mới |
|---|---:|---:|---:|---:|
| Tổng findings | 42 | 68 | 51 | 79 |
| Finding thuộc rule mới bật | 0 | 26 | 0 | 26 |
| Finding thay đổi do analyzer | 0 | 0 | 9 | 11 |
| Parser errors | 0 | 0 | 2 | 2 |
| Gate | Passed | Failed | Passed | Failed |

Các số liệu chỉ minh họa. Bảng cho thấy profile mới có thể giải thích phần lớn finding tăng thêm, trong khi analyzer mới tạo một nhóm chênh lệch khác và parser errors cần điều tra riêng.

Không chỉ so tổng số finding. Một finding mới có thể là phát hiện đúng; một finding biến mất có thể do rule bị tắt hoặc parser không xử lý được file. Cần review mẫu đại diện của từng nhóm thay đổi.

## 8. Đánh giá Quality Profile diff

Khi profile thay đổi, kiểm tra theo từng rule thay vì chỉ so version number.

Các câu hỏi cần trả lời:

- Rule nào mới được bật?
- Rule nào bị tắt?
- Rule nào đổi severity?
- Parameter nào đổi giá trị?
- Có rule nào được kế thừa từ profile cha?
- Có rule nào chỉ áp dụng cho một language/framework?
- Project có bị gán nhầm profile không?
- Custom rule có được publish đúng version không?
- Exclusion hoặc suppression có thay đổi cùng lúc không?

### Phân loại finding do profile mới

| Loại finding | Cách xử lý |
|---|---|
| Finding mới, đúng và có rủi ro đáng kể | Giữ lại, triage và remediation theo policy |
| Finding mới, đúng nhưng không thuộc gate hiện hành | Ghi nhận và lập kế hoạch; không tự ý nới gate |
| Finding mới nhưng false positive đã xác minh | Tạo exception/suppression hẹp, có owner và lý do |
| Finding mới do parameter quá nhạy hoặc sai framework context | Điều chỉnh profile sau review và regression test |
| Finding cũ biến mất do rule bị tắt | Khôi phục rule nếu việc tắt không được phê duyệt |
| Finding bị đổi severity | Xem lại mapping severity và chính sách gate |

Không tắt toàn bộ rule chỉ vì số lượng finding tăng. Hãy phân biệt rule mới phát hiện vấn đề thật với rule có chất lượng thấp hoặc cấu hình không phù hợp.

## 9. Đánh giá analyzer/plugin version change

Nâng analyzer có thể thay đổi parser, semantic model, rule implementation, dữ liệu vulnerability hoặc khả năng hỗ trợ framework.

Kiểm tra:

- Phiên bản scanner, server và language plugin.
- Phiên bản runtime được yêu cầu.
- Ngôn ngữ, source level và framework được hỗ trợ.
- Rule mới, rule deprecated và thay đổi behavior.
- Known issues hoặc regression được công bố.
- Thay đổi database/advisory feed nếu có SCA.
- Thay đổi cache format hoặc index schema.
- Yêu cầu re-index hoặc full analysis.
- Compatibility giữa plugin và server.
- Các cảnh báo trong log có liên quan tới parser/type resolution.

### Phân biệt phát hiện mới với regression

Một analyzer mới có thể phát hiện vấn đề mà bản cũ bỏ sót. Không nên rollback chỉ vì finding tăng. Hãy lấy mẫu:

1. Finding có tái hiện trên cùng commit không?
2. Evidence có mô tả đúng dataflow hoặc code path không?
3. Rule description có áp dụng cho framework đang dùng không?
4. Có thể viết test hoặc tái hiện điều kiện không?
5. Phiên bản mới có parser warning hoặc lỗi symbol resolution không?
6. Finding có được xác nhận độc lập bởi reviewer không?

Nếu finding được xác nhận là thật, giữ nó trong backlog hoặc gate theo policy. Nếu là regression của analyzer, lưu reproduction và áp dụng phiên bản đã biết là ổn định theo quy trình.

## 10. Phân biệt gate failure với analysis failure

Trước khi quyết định rollback, xác định pipeline có thật sự tạo được kết quả hợp lệ không.

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Analysis Completed + Gate Failed | Scanner hoàn tất nhưng một hoặc nhiều điều kiện không đạt | Điều tra metric/finding và policy |
| Analysis Completed + Gate Passed | Kết quả đầy đủ và các điều kiện gate đạt | Kiểm tra scope và policy version trước khi tin cậy |
| Analysis Error | Scanner hoặc server không hoàn tất | Điều tra runtime, plugin, kết nối, quyền và log |
| Analysis Incomplete | Thiếu file, report hoặc bước phân tích | Bổ sung dữ liệu và chạy lại |
| Pending | Chưa có kết quả cuối | Chờ pipeline hoặc xử lý timeout |
| Stale | Kết quả thuộc commit/config cũ | Chạy lại cho commit và policy hiện hành |

Không chuyển Analysis Error thành Gate Passed bằng cách bỏ qua check. Không dùng retry lặp lại để che một incompatibility có thể tái hiện ổn định.

## 11. Chọn rollback hay forward fix

Sau khi xác định nguyên nhân, chọn cách khôi phục theo mức độ chắc chắn và rủi ro.

| Tình huống | Hướng xử lý |
|---|---|
| Profile mới gán nhầm project hoặc thay đổi ngoài ý muốn | Rollback profile assignment/version |
| Một rule parameter gây false failures trên framework cụ thể | Forward fix parameter hoặc profile riêng sau khi xác minh |
| Analyzer mới có parser regression nghiêm trọng | Pin tạm về phiên bản đã biết là ổn định và mở issue |
| Analyzer mới phát hiện vulnerability thật | Giữ finding, triage theo rủi ro; không rollback chỉ để làm gate xanh |
| Threshold gate thay đổi sai | Khôi phục threshold đã phê duyệt |
| Exclusion hoặc source mapping làm metric sai | Sửa scope, import lại report và tính lại metric |
| Không xác định được thay đổi nào gây lỗi trong release lớn | Rollback về known-good combination, sau đó thử lại từng thành phần |

Rollback không xóa lịch sử thay đổi. Giữ lại version gây lỗi, incident reference và kết quả đối chứng. Forward fix phải có review, test và rollout theo giai đoạn.

### Chọn known-good combination

Một tổ hợp đã biết là hợp lệ cần ghi:

- Scanner/analyzer version.
- Plugin version.
- Quality Profile version.
- Quality Gate version.
- Runtime/build configuration.
- Baseline và exclusions.
- Compatibility constraints.

Không chỉ pin scanner version nếu nguyên nhân nằm ở plugin hoặc profile. Ngược lại, không rollback cả profile nếu chỉ một plugin có regression.

## 12. Quy trình khôi phục theo từng bước

1. **Declare incident:** ghi nhận sự cố, thời điểm và người điều phối.
2. **Freeze rollout:** dừng mở rộng profile/analyzer mới.
3. **Preserve evidence:** lưu config, version, logs, run IDs và reports.
4. **Map blast radius:** xác định project, branch, PR và release bị ảnh hưởng.
5. **Reproduce:** chọn commit đại diện và tái hiện lỗi.
6. **Isolate:** chạy ma trận profile/analyzer cũ-mới nếu khả thi.
7. **Classify:** phân loại true finding, false positive, parser error, data issue và gate policy issue.
8. **Decide:** rollback, forward fix hoặc giữ finding mới có căn cứ.
9. **Canary recovery:** áp dụng trên một nhóm repository đại diện.
10. **Re-analysis:** chạy lại đúng commit, scope và report.
11. **Republish:** cập nhật check và dashboard theo commit-bound result.
12. **Expand:** chỉ tiếp tục rollout khi canary và regression checks đạt.
13. **Close incident:** ghi nguyên nhân gốc, phạm vi và biện pháp phòng ngừa.

### Sơ đồ chẩn đoán

~~~mermaid
flowchart TD
    A["Nhiều Quality Gate cùng Failed"] --> B["Freeze rollout và lưu bằng chứng"]
    B --> C["Kiểm tra analysis status và logs"]
    C --> D{"Analysis có hoàn tất?"}
    D -->|Không| E["Điều tra scanner, plugin, report và hạ tầng"]
    D -->|Có| F["Đối chiếu profile/analyzer/config version"]
    F --> G["Chạy đối chứng trên cùng commit"]
    G --> H{"Nguyên nhân chính"}
    H -->|Policy/profile| I["Rollback hoặc forward fix profile/gate"]
    H -->|Analyzer regression| J["Pin known-good version và xử lý compatibility"]
    H -->|Finding thật| K["Giữ finding và triage remediation"]
    H -->|Scope/report| L["Sửa mapping/baseline và tính lại"]
    E --> M["Khôi phục và re-analysis"]
    I --> M
    J --> M
    K --> N["Cập nhật trạng thái theo policy"]
    L --> M
    M --> O["Canary và xác minh kết quả"]
    O --> P["Republish và mở rộng có kiểm soát"]
~~~

Nếu nhiều nguyên nhân cùng tồn tại, xử lý từng nguyên nhân và lưu kết quả đối chứng tương ứng. Không buộc sự cố phải có một root cause duy nhất.

## 13. Re-analysis các PR và branch bị ảnh hưởng

Sau khi cấu hình được khôi phục hoặc sửa, cần xác định các analysis nào phải chạy lại.

Ưu tiên:

- PR đang mở và chờ Quality Gate.
- Branch chính hoặc release branch.
- Commit đã được merge dựa trên false pass.
- Analysis có report thiếu hoặc sai commit.
- Repository có finding mới nghiêm trọng cần triage.
- Project dùng chung profile/analyzer đã bị ảnh hưởng.

Mỗi lần chạy lại phải gắn với:

- Source commit SHA.
- Target SHA và merge-base nếu là PR.
- Analyzer/plugin version.
- Quality Profile và Gate version.
- Baseline/New Code Definition.
- Report/test artifact.
- Analysis ID và run ID.

Một run cũ có thể hoàn tất sau run mới. Publisher phải ngăn kết quả cũ ghi đè trạng thái hiện hành. Nếu branch thay đổi trong lúc re-analysis, đánh dấu kết quả cũ stale và chạy lại theo commit mới.

### Giữ lịch sử kết quả

Không xóa analysis cũ hoặc sửa report lịch sử để che sự cố. Nếu nền tảng hỗ trợ, đánh dấu kết quả là superseded, invalidated hoặc withdrawn, kèm incident reference và liên kết tới analysis thay thế.

## 14. Canary rollout và kiểm tra sau khôi phục

Trước khi mở rộng cấu hình đã sửa, thử trên một nhóm project đại diện:

- Một project dùng nhiều rule trong profile.
- Một project có code legacy phức tạp.
- Một project dùng framework dễ bị ảnh hưởng bởi analyzer.
- Một project có pipeline và report coverage đầy đủ.
- Một project đối chứng không dùng profile/analyzer mới.

Tiêu chí canary:

- Analysis hoàn tất và không có parser/runtime error chưa giải thích.
- Finding mới có mẫu được reviewer xác minh.
- Không có finding cũ biến mất bất thường.
- Metric có đúng scope và report.
- Quality Gate áp dụng đúng threshold và baseline.
- PR check gắn đúng commit.
- Thời gian chạy và tài nguyên nằm trong giới hạn.
- Retry và concurrent runs không làm trạng thái sai.
- Không có policy drift hoặc exception ngoài dự kiến.

Canary đạt không chứng minh mọi repository đều tương thích. Mở rộng theo nhóm ngôn ngữ/framework và tiếp tục theo dõi.

## 15. Giao tiếp với developer và stakeholder

Trong sự cố diện rộng, thông báo cần nêu điều đã biết và điều còn đang điều tra.

Thông tin nên có:

- Thay đổi profile/analyzer liên quan và thời điểm.
- Repository/branch/PR bị ảnh hưởng.
- Gate failure hay analysis error.
- Kết quả hiện tại có đáng tin cậy không.
- Có cần tạm dừng merge/release theo chính sách không.
- Cách xử lý tạm thời được phê duyệt.
- Owner điều phối và thời điểm cập nhật tiếp theo.
- Cách phân biệt finding mới đã xác minh với finding đang điều tra.

Không nên thông báo “mọi finding đều false positive” trước khi review. Cũng không nên yêu cầu developer sửa hàng loạt finding mới khi chưa xác minh profile/analyzer behavior.

Nếu release đã dựa trên false pass, chuyển đánh giá tác động tới owner sản phẩm, bảo mật hoặc vận hành theo quy trình incident của tổ chức. Quyết định rollback release phụ thuộc vào finding thực tế và mức độ phơi nhiễm, không chỉ dựa trên việc Quality Gate từng cấu hình sai.

## 16. Ví dụ: profile mới bật rule gây thất bại hàng loạt

Một profile backend v5 bật thêm rule về xử lý exception và null handling. Sau khi publish, 40 pull request ở nhiều repository cùng thất bại.

Cách điều tra:

1. Xác định các repository dùng profile v5.
2. So sánh rule diff giữa v4 và v5.
3. Chọn commit đã phân tích bằng v4 và chạy lại bằng v5.
4. Nhóm findings theo rule, language, framework và component.
5. Reviewer xác minh mẫu finding.
6. Nếu phần lớn finding là vấn đề thật, giữ lại và lập kế hoạch xử lý theo severity.
7. Nếu một rule có false positive tập trung ở framework cụ thể, tạo profile/parameter fix hẹp và test lại.
8. Không rollback toàn bộ profile nếu phần lớn rule mới có giá trị.
9. Canary profile đã hiệu chỉnh trên một số repository.
10. Re-analysis các PR và cập nhật check.

Nếu policy mới được phê duyệt có chủ đích, gate fail có thể là kết quả đúng. Nhóm cần quyết định rollout và remediation, không tự động xem sự cố chỉ vì nhiều PR đỏ.

## 17. Ví dụ: analyzer mới gây parser regression

Một phiên bản analyzer mới được triển khai cho một ngôn ngữ. Nhiều repository xuất hiện parser errors hoặc hàng loạt finding ở cú pháp framework nội bộ.

Cách điều tra:

1. Lưu analyzer/plugin/runtime version và scanner logs.
2. Chọn commit có thể tái hiện.
3. Chạy cùng commit bằng analyzer cũ và mới.
4. Giữ nguyên Quality Profile, build settings và source scope.
5. Xác định parser error và file bị ảnh hưởng.
6. Kiểm tra release notes, compatibility và known issues.
7. Nếu regression được xác nhận, pin phiên bản đã biết ổn định theo quy trình.
8. Tạo reproduction và gửi tới nhóm duy trì analyzer/vendor.
9. Re-run các project bị ảnh hưởng bằng tổ hợp ổn định.
10. Chỉ nâng lại sau khi regression test và canary đạt.

Nếu analyzer mới chỉ tăng số finding mà không có parser error, phải xác minh finding trước khi kết luận regression.

## 18. Theo dõi chỉ số sự cố và recovery

Một số chỉ số giúp đánh giá khả năng xử lý sự cố:

| Chỉ số | Ý nghĩa |
|---|---|
| Time to detect | Thời gian từ rollout tới lúc phát hiện gate bất thường |
| Time to contain | Thời gian để dừng rollout hoặc giới hạn ảnh hưởng |
| Time to restore | Thời gian để có lại kết quả đáng tin cậy |
| Affected repositories/PRs | Phạm vi bị tác động |
| Analysis error rate | Tỷ lệ analysis không hoàn tất |
| Gate failure rate by rule | Tỷ lệ gate fail theo từng rule/condition |
| False-positive rate in reviewed sample | Tỷ lệ finding được xác minh là false positive trong mẫu |
| Re-analysis completion | Tỷ lệ run bị ảnh hưởng đã được đánh giá lại |
| Stale result rate | Tỷ lệ kết quả cũ bị publish hoặc giữ làm hiện hành |
| Rollback/forward-fix recurrence | Sự cố lặp lại sau khôi phục |

Các chỉ số cần có mẫu số và cửa sổ thời gian rõ ràng. Ví dụ, 20 false positives trong 100 findings được review khác với 20 trong 10.000 findings. Không dùng số lượng tuyệt đối để so sánh repository có quy mô rất khác nhau.

## 19. Phòng ngừa sự cố tương tự

### Quản lý version và compatibility

- Pin scanner, plugin và runtime theo phiên bản đã kiểm chứng.
- Duy trì compatibility matrix theo ngôn ngữ/framework.
- Đọc release notes và migration notes trước nâng cấp.
- Không nâng đồng loạt toàn tổ chức khi chưa có canary.
- Lưu policy version/digest cùng analysis result.

### Kiểm thử policy và analyzer

- Dùng tập mã tham chiếu có findings đã xác minh.
- Chạy regression suite trước khi publish profile.
- So sánh kết quả trên cùng commit giữa hai phiên bản.
- Kiểm tra rule mới, rule deprecated và thay đổi severity.
- Xác minh parser và framework-specific code.
- Kiểm tra Quality Gate operator, threshold, scope và missing-data behavior.

### Rollout có kiểm soát

- Thử nghiệm trên một nhóm project đại diện.
- Dùng report-only hoặc non-blocking mode khi phù hợp.
- Theo dõi false-positive feedback và analysis errors.
- Có known-good version và rollback procedure.
- Mở rộng theo ngôn ngữ/framework.
- Có owner và thời hạn review sau rollout.

### Giám sát sau phát hành

- Alert khi gate failure tăng đột ngột sau policy release.
- Alert khi finding count giảm bất thường.
- Theo dõi parser error và analysis incomplete.
- Kiểm tra policy drift và project-profile assignment.
- Theo dõi freshness, report ingestion và stale results.

## 20. Checklist chẩn đoán cổng thất bại hàng loạt

- [ ] Đã xác nhận nhiều project/PR bị ảnh hưởng trong cùng khoảng thời gian.
- [ ] Đã ghi thời điểm và thay đổi profile/analyzer gần nhất.
- [ ] Đã tạm dừng rollout tiếp theo khi có nguy cơ ảnh hưởng rộng.
- [ ] Đã lưu commit SHA, run ID, logs, reports và config versions.
- [ ] Đã xác định repository dùng profile/analyzer bị thay đổi.
- [ ] Đã phân biệt Analysis Error, Incomplete và Gate Failed.
- [ ] Đã so sánh Quality Profile rule/parameter diff.
- [ ] Đã kiểm tra analyzer/plugin/runtime compatibility và release notes.
- [ ] Đã kiểm tra scope, baseline, exclusions và report ingestion.
- [ ] Đã chạy đối chứng trên cùng commit với cấu hình cũ/mới khi khả thi.
- [ ] Findings mới được phân loại thành true positive, false positive hoặc cần review.
- [ ] Không tắt rule hoặc nới threshold diện rộng chỉ để làm gate xanh.
- [ ] Đã chọn rollback hoặc forward fix dựa trên nguyên nhân.
- [ ] Đã canary cấu hình khôi phục trên project đại diện.
- [ ] Đã re-analysis các PR/branch bị ảnh hưởng với đúng commit.
- [ ] Kết quả cũ được giữ lịch sử và đánh dấu phù hợp.
- [ ] Publisher ngăn stale run ghi đè trạng thái mới.
- [ ] Developer và stakeholder nhận được thông tin có bằng chứng.
- [ ] Có regression test, compatibility matrix và rollout guardrail sau sự cố.

## Kết luận

Khi nhiều Quality Gate thất bại ngay sau khi đổi Quality Profile hoặc analyzer, cần điều tra như một sự cố có khả năng ảnh hưởng diện rộng. Hãy giữ bằng chứng, đóng băng rollout, khoanh vùng project và run bị ảnh hưởng, rồi đối chứng trên cùng commit để tách tác động của profile, analyzer, dữ liệu và hạ tầng.

Kết quả tăng finding không tự chứng minh analyzer lỗi; một phiên bản mới có thể phát hiện vấn đề thật. Ngược lại, gate Passed sau khi findings biến mất cũng không tự chứng minh mã tốt hơn. Quyết định rollback hay forward fix phải dựa trên rule diff, compatibility, evidence và mức rủi ro. Sau khôi phục, cần canary, re-analysis, cập nhật kết quả theo đúng commit và giữ lịch sử sự cố. Cách làm này giúp khôi phục phản hồi đáng tin cậy mà không vô tình bỏ qua vấn đề chất lượng hoặc bảo mật thực sự.

