# Quy trình khôi phục cấu hình khi thay đổi gây kết luận sai

Continuous Inspection đưa ra kết luận dựa trên mã nguồn, dữ liệu đầu vào và cấu hình phân tích. Một thay đổi cấu hình có thể làm Quality Gate chuyển từ Passed sang Failed hoặc ngược lại dù mã không đổi. Nếu rule bị tắt, threshold bị nới, phạm vi bị loại trừ hoặc báo cáo coverage được nhập sai, hệ thống có thể kết luận mã đạt yêu cầu trong khi bằng chứng chưa đủ. Ngược lại, một rule mới, threshold không phù hợp hoặc cấu hình build sai có thể làm một thay đổi hợp lệ bị đánh dấu thất bại.

Khi phát hiện kết luận sai do thay đổi cấu hình, nhóm cần khôi phục khả năng đánh giá đáng tin cậy trước, xác định phạm vi kết quả bị ảnh hưởng, chạy lại phân tích trên đúng commit và dữ liệu, rồi cập nhật trạng thái hiện hành. Việc khôi phục cần có kiểm soát để không xóa dấu vết của kết quả sai, không ghi đè nhầm kết quả mới và không biến một sự cố cấu hình thành lý do sửa mã không cần thiết.

Bài này trình bày một quy trình thực tế để nhận diện, khoanh vùng, rollback hoặc sửa cấu hình, xác minh kết quả và ngăn lỗi tương tự tái diễn trong Continuous Inspection.

## 1. Thế nào là kết luận sai do cấu hình?

Kết luận sai xảy ra khi kết quả hiển thị không phản ánh đúng chính sách chất lượng đã được phê duyệt hoặc không được hỗ trợ bởi dữ liệu phân tích hợp lệ.

Có hai dạng chính:

- **False pass:** hệ thống báo đạt dù một hoặc nhiều điều kiện bắt buộc thực tế không được kiểm tra hoặc không đạt.
- **False fail:** hệ thống báo không đạt dù kết quả bị tác động bởi cấu hình sai, dữ liệu thiếu hoặc điều kiện không áp dụng.

Ngoài ra, báo cáo có thể đưa ra số liệu sai scope, stale result hoặc kết quả không thể so sánh với baseline. Đây cũng là những kết luận cần xử lý, ngay cả khi trạng thái gate tình cờ vẫn là Passed.

### Ví dụ

| Thay đổi cấu hình | Kết luận sai có thể xảy ra |
|---|---|
| Tắt rule bảo mật quan trọng | False pass vì finding không còn được phát hiện |
| Tăng ngưỡng duplication tối đa | Gate Passed dù mức duplication không đáp ứng policy đã duyệt |
| Exclude nhầm thư mục source | Coverage hoặc findings trông tốt hơn vì mã bị bỏ khỏi scope |
| Import coverage report của commit cũ | Coverage được hiển thị không thuộc mã đang đánh giá |
| Đổi New Code Definition ngoài kế hoạch | Finding mới bị chuyển thành mã cũ hoặc ngược lại |
| Nâng scanner làm thay đổi parser nhưng không kiểm tra tương thích | False fail hoặc mất finding do phân tích không ổn định |
| Đổi operator từ >= sang <= | Điều kiện gate có thể bị đảo nghĩa |
| Dùng nhầm Quality Profile | Rule không phù hợp với ngôn ngữ hoặc tiêu chuẩn dự án |
| Bỏ bước chờ scanner hoàn tất | Pipeline publish trạng thái trước khi có kết quả hợp lệ |

Không phải mọi thay đổi metric đều là kết luận sai. Nếu policy được thay đổi có phê duyệt và có hiệu lực, kết quả mới có thể khác một cách hợp lệ. Vấn đề xuất hiện khi cấu hình thực tế không đúng phiên bản được phê duyệt, sai mục tiêu, sai scope hoặc thiếu bằng chứng.

## 2. Phân biệt lỗi cấu hình với vấn đề trong mã

Trước khi rollback, cần xác minh nguyên nhân. Không nên giả định mọi Quality Gate failure sau một lần thay đổi đều do cấu hình; cũng không nên yêu cầu developer sửa mã để đối phó với một policy bị cấu hình sai.

Hãy kiểm tra theo các câu hỏi:

1. Commit được phân tích có đúng với source/target branch hiện tại không?
2. Scanner và plugin có chạy hoàn tất không?
3. Quality Profile, Quality Gate và threshold có đúng phiên bản đã phê duyệt không?
4. Scope, exclusions và New Code Definition có thay đổi không?
5. Test report và coverage report có thuộc đúng commit/run không?
6. Metric có đúng định nghĩa, đơn vị, operator và mẫu số không?
7. Kết quả có bị stale hoặc bị job cũ ghi đè không?
8. Cùng commit và cùng đầu vào, cấu hình trước đó có tạo ra kết quả khác không?

### Ma trận chẩn đoán ban đầu

| Dấu hiệu | Nguyên nhân cần kiểm tra |
|---|---|
| Số finding giảm đột ngột nhưng mã không đổi | Rule bị tắt, exclusion mở rộng, profile đổi hoặc scanner lỗi |
| Coverage tăng mạnh sau khi sửa pipeline | Scope hoặc report import thay đổi; kiểm tra mẫu số và commit |
| Nhiều PR cùng thất bại sau một lần phát hành policy | Threshold/profile thay đổi hoặc dữ liệu đầu vào bị lỗi |
| Chỉ một branch có kết quả bất thường | Branch-specific configuration, baseline hoặc target SHA |
| Gate Passed nhưng không có analysis report | Job bị bỏ qua, publish sai trạng thái hoặc integration lỗi |
| Finding xuất hiện hàng loạt sau nâng scanner | Parser/rule behavior thay đổi; cần đối chứng cùng commit |
| Kết quả dao động giữa các lần chạy | Dependency, cache, test report hoặc cấu hình chưa cố định |

Nếu chưa xác định được nguyên nhân, hãy đánh dấu kết quả là cần xác minh hoặc không đủ tin cậy theo workflow của tổ chức. Không nên phát hành một kết luận mới như thể đã xác nhận chỉ dựa trên việc chạy lại pipeline.

## 3. Ghi nhận sự cố trước khi thay đổi cấu hình

Khi phát hiện kết luận sai, lưu bằng chứng hiện trạng trước khi rollback. Điều này giúp tái hiện lỗi, xác định các lần phân tích bị ảnh hưởng và giải thích quyết định sau này.

Thông tin cần ghi:

- Project/repository và branch hoặc pull request.
- Source commit SHA và target/base SHA nếu có.
- Analysis ID, pipeline run ID và thời điểm.
- Scanner/plugin version.
- Quality Profile, Quality Gate và policy version.
- Config digest hoặc snapshot cấu hình nếu có.
- Baseline và New Code Definition.
- Exclusions/inclusions và phạm vi file.
- Test report, coverage report và artifact digest.
- Kết luận hiện tại cùng điều kiện gate liên quan.
- Thay đổi cấu hình gần nhất, người thực hiện và PR/ticket liên quan.
- Ví dụ finding hoặc metric bị ảnh hưởng.

Không chỉ lưu ảnh chụp dashboard. Hãy giữ report hoặc dữ liệu có thể truy nguyên tới commit và policy. Ảnh chụp có thể giúp ghi nhận giao diện, nhưng thường không đủ để tái tạo phân tích.

### Bản ghi sự cố minh họa

~~~text
Incident: QI-CONFIG-024
Project: order-service
Affected branch: main
Analyzed commit: a1b2c3d
Previous policy version: backend-gate-v3
Current policy version: backend-gate-v4
Changed setting: exclusion pattern
Observed result: coverage increased from 78% to 91%
Suspected cause: source directory matched by the new exclusion
First affected run: run-1842
Detection time: 2026-12-13T09:20Z
Owner: quality-platform
Status: investigating
~~~

Thông tin chỉ minh họa. Bản ghi thực tế cần dùng ID, thời gian và dữ liệu từ hệ thống.

## 4. Xác định cấu hình nào đã thay đổi

Không nên rollback toàn bộ nền tảng khi lỗi chỉ nằm ở một exclusion hoặc một threshold. Trước hết, xác định thành phần thay đổi và các kết quả phụ thuộc vào nó.

Các nhóm cấu hình cần xem:

| Nhóm | Ví dụ thay đổi |
|---|---|
| Scanner/runtime | Phiên bản scanner, plugin, parser, runtime hoặc build integration |
| Quality Profile | Rule activation, severity, parameter hoặc custom rule |
| Quality Gate | Metric, operator, threshold, điều kiện bắt buộc |
| Scope | Include/exclude, source/test/generated code mapping |
| Baseline | Reference branch, previous version, specific analysis hoặc New Code period |
| Build/test | Compiler flags, test selection, test environment |
| Report ingestion | Đường dẫn, format, mapping và commit association của report |
| Pipeline | Điều kiện chạy job, thứ tự bước, timeout, retry và publish |
| Permissions/integration | Token scope, project binding, webhook hoặc required check |
| Cache | Cache key, dependency metadata và invalidation rule |

Đối chiếu cấu hình hiện tại với phiên bản gần nhất đã được phê duyệt. Nếu policy nằm trên server, cần xuất snapshot hoặc dùng audit history. Nếu policy nằm trong repository, đối chiếu commit và pull request đã thay đổi nó.

### Dùng cùng một commit để tách tác động cấu hình

Một phép đối chứng hữu ích là chạy cùng commit bằng cấu hình cũ và cấu hình mới trong môi trường kiểm soát. Khi mã và report đầu vào giữ nguyên, chênh lệch có thể được quy về thay đổi scanner/policy/scope dễ hơn.

Không chạy hai cấu hình với các commit khác nhau rồi kết luận rằng cấu hình là nguyên nhân. Khi nhiều đầu vào thay đổi cùng lúc, không thể tách tác động một cách đáng tin cậy.

## 5. Khoanh vùng phạm vi bị ảnh hưởng

Cần xác định kết luận sai bắt đầu từ khi nào và áp dụng tới đâu.

Xác định:

- Thời điểm policy/config được thay đổi.
- Repository, project và branch dùng cấu hình đó.
- Các pipeline run đã sử dụng phiên bản cấu hình sai.
- PR hoặc release đã dựa vào kết quả đó.
- Metric và rule bị ảnh hưởng.
- Finding nào có thể bị bỏ sót hoặc phân loại sai.
- Các gate status đã được publish ra SCM hoặc dashboard.
- Hệ thống nào đã tiêu thụ kết quả, ví dụ merge queue hoặc release workflow.

Một policy dùng chung có thể tác động tới nhiều repository. Một cấu hình riêng có thể chỉ ảnh hưởng một module. Không nên giới hạn điều tra ở nơi phát hiện đầu tiên nếu cấu hình được kế thừa hoặc chia sẻ.

### Lập danh sách affected runs

| Run | Commit | Policy version | Kết quả | Cách xử lý |
|---|---|---|---|---|
| run-1842 | a1b2c3d | v4 sai | Passed | Re-analysis bằng policy đúng |
| run-1843 | b2c3d4e | v4 sai | Passed | Re-analysis bằng policy đúng |
| run-1844 | c3d4e5f | v3 hợp lệ | Passed | Giữ làm bằng chứng lịch sử |
| run-1845 | d4e5f6a | v4 sai | Failed | Re-analysis và cập nhật check |

Bảng này chỉ minh họa cách theo dõi. Giữ kết quả lịch sử để audit; sau khi xác minh, công bố trạng thái hiện hành mới gắn với đúng commit.

## 6. Chọn rollback hay forward fix

Có hai hướng khôi phục:

- **Rollback:** đưa cấu hình về phiên bản đã biết là hợp lệ trước thay đổi gây lỗi.
- **Forward fix:** tạo phiên bản cấu hình mới sửa đúng nguyên nhân, trong khi giữ lại các thay đổi khác vẫn hợp lệ.

Chọn cách nào phụ thuộc mức độ lỗi, khả năng xác định nguyên nhân và mức độ an toàn của phiên bản trước.

| Tình huống | Hướng xử lý thường phù hợp |
|---|---|
| Một threshold bị sửa nhầm, phiên bản trước vẫn hợp lệ | Rollback threshold |
| Exclusion mới loại nhầm source code | Rollback hoặc thu hẹp exclusion bằng forward fix |
| Scanner mới không tương thích với build hiện tại | Tạm pin về phiên bản đã xác minh, sau đó thử nâng cấp lại |
| Policy release có nhiều thay đổi, chưa tách được nguyên nhân | Rollback toàn policy release về known-good version |
| Một rule parameter có lỗi rõ và các thay đổi khác đã được kiểm chứng | Forward fix tham số đó |
| Baseline bị trỏ nhầm branch | Khôi phục reference đúng, sau đó tính lại New Code |
| Report import sai commit | Sửa mapping và nhập lại report đúng; không cần rollback toàn profile |

Không nên mặc định rollback toàn bộ hệ thống nếu chỉ một cấu hình cục bộ gây lỗi. Ngược lại, nếu không thể xác định chính xác thành phần lỗi trong một policy release lớn, quay về phiên bản đã biết là hợp lệ có thể là cách giảm rủi ro nhanh hơn.

## 7. Quy trình rollback cấu hình có kiểm soát

Một rollback nên được thực hiện như một thay đổi có thể review và truy nguyên:

1. Xác định known-good policy version hoặc config commit.
2. Xác nhận phiên bản đó tương thích với scanner và nền tảng hiện tại.
3. Xác định repository, branch và project bị ảnh hưởng.
4. Tạo thay đổi rollback có tham chiếu incident/ticket.
5. Review bởi owner chính sách hoặc người được ủy quyền.
6. Khôi phục đúng các giá trị trước thay đổi.
7. Kiểm tra schema, syntax và policy validation.
8. Phát hành hoặc áp dụng cấu hình rollback.
9. Xác minh config digest/version thực tế đang chạy.
10. Chạy lại analysis trên commit đại diện.
11. Chỉ cập nhật trạng thái hiện hành sau khi kết quả hợp lệ.
12. Theo dõi các run tiếp theo để xác nhận lỗi đã được khắc phục.

### Không sửa lịch sử để che sự cố

Không xóa audit event, sửa report cũ hoặc thay commit metadata để làm cho dashboard trông như chưa từng có kết luận sai. Hãy lưu kết quả cũ như bằng chứng lịch sử và liên kết với incident cùng kết quả re-analysis.

Nếu nền tảng cho phép đánh dấu một result là superseded, invalidated hoặc withdrawn, hãy dùng trạng thái phù hợp và giữ liên kết tới lý do.

## 8. Khôi phục theo từng loại thay đổi

### Quality Profile hoặc rule bị thay đổi

- So sánh rule activation và parameters với profile đã phê duyệt.
- Xác định finding có thể đã bị bỏ sót hoặc báo thêm.
- Khôi phục profile hoặc sửa rule parameter.
- Chạy lại phân tích trên cùng commit.
- Xem xét các finding bị ảnh hưởng trong khoảng thời gian policy sai có hiệu lực.

### Quality Gate hoặc threshold bị thay đổi

- Kiểm tra metric, operator, threshold và scope.
- Xác minh threshold cũ có đúng với policy đã duyệt không.
- Khôi phục gate version hoặc forward fix.
- Đánh giá lại các commit/PR đã được gate bằng cấu hình sai.
- Publish trạng thái mới theo đúng commit.

### Exclusion/inclusion bị thay đổi

- So sánh danh sách file thực tế được phân tích.
- Xác định file source/test/generated/vendor bị loại nhầm.
- Thu hẹp pattern và thêm kiểm tra scope.
- Chạy lại full analysis nếu thay đổi ảnh hưởng mẫu số hoặc finding toàn dự án.
- Kiểm tra coverage và duplication vì cả hai có thể thay đổi theo scope.

### Baseline hoặc New Code Definition bị thay đổi

- Xác minh reference branch/version/analysis ID.
- Khôi phục baseline đúng theo chính sách.
- Tính lại phạm vi New Code.
- Đánh giá lại gate của các PR/branch liên quan.
- Không chuyển finding thành “legacy” chỉ để tránh gate fail.

### Scanner hoặc plugin được nâng cấp

- Kiểm tra compatibility matrix và release notes.
- So sánh kết quả trên cùng commit với phiên bản cũ và mới.
- Xác định thay đổi do parser, rule implementation hay bug.
- Tạm pin về phiên bản đã xác minh nếu có lỗi nghiêm trọng.
- Lập kế hoạch nâng cấp lại sau khi có bản sửa hoặc cấu hình tương thích.

### Test/coverage report bị nhập sai

- Xác minh report được tạo từ đúng commit và test run.
- Kiểm tra source mapping, path, format và timestamp.
- Loại bỏ hoặc đánh dấu report sai theo cơ chế của nền tảng.
- Import lại report hợp lệ.
- Tính lại coverage trong đúng scope.
- Không chuyển trạng thái gate sang Passed khi report còn thiếu hoặc không khớp.

## 9. Xác minh kết quả sau khôi phục

Rollback thành công về mặt thao tác chưa chứng minh kết luận đã đúng. Cần chạy kiểm tra sau khôi phục.

Một bộ xác minh nên bao gồm:

- Config version hoặc digest đang áp dụng khớp known-good version.
- Scanner hoàn tất và phân tích đúng commit.
- Scope file khớp cấu hình mong đợi.
- Test report và coverage report thuộc cùng commit/run.
- Quality Profile có đúng rule và parameters.
- Quality Gate có đúng metric, operator, threshold và New Code scope.
- Findings quan trọng đã biết xuất hiện đúng như mong đợi.
- Các finding không liên quan không biến mất bất thường.
- PR/branch check gắn với đúng commit.
- Không có job cũ ghi đè kết quả mới.
- Audit log ghi nhận rollback/forward fix và approver.

### Đối chứng trước và sau

| Thuộc tính | Cấu hình lỗi | Sau khôi phục |
|---|---|---|
| Commit | a1b2c3d | a1b2c3d |
| Scanner | v5 | v5 |
| Profile | backend-v4 | backend-v3 |
| Exclusion | src/** | build/generated/** |
| Coverage | 91% | 78% |
| Finding bảo mật đã biết | 0 | 1 |
| Gate | Passed | Failed |
| Kết luận | Không đáng tin cậy | Phản ánh policy hiện hành |

Ví dụ cho thấy gate Failed sau rollback có thể là kết quả đúng. Mục tiêu khôi phục là tính đúng đắn của kết luận, không phải đưa trạng thái về Passed.

## 10. Khi nào cần full re-analysis?

Không phải mọi lỗi cấu hình đều cần quét lại toàn bộ repository. Chọn phạm vi re-analysis theo thành phần bị ảnh hưởng.

| Thay đổi | Phạm vi xác minh gợi ý |
|---|---|
| Sửa một thông báo hoặc link tài liệu | Không cần re-analysis mã nếu không ảnh hưởng policy |
| Sửa threshold gate | Tính lại gate trên các analysis có dữ liệu hợp lệ; không nhất thiết chạy scanner lại |
| Sửa rule parameter ảnh hưởng một nhóm file | Re-analysis phạm vi rule bị ảnh hưởng hoặc full nếu không thể khoanh vùng |
| Sửa exclusion/include | Full analysis hoặc re-index scope để tính lại finding và metrics |
| Đổi baseline/New Code Definition | Tính lại New Code và gate theo baseline mới |
| Nâng scanner/parser | Full re-analysis theo yêu cầu tương thích và khả năng so sánh |
| Sửa report import | Import lại report và tính lại metric liên quan |
| Thay build/source configuration | Rebuild hoặc re-analysis các thành phần bị ảnh hưởng |

Nếu không chắc phạm vi tác động, hãy chọn full re-analysis trên các project bị ảnh hưởng. Chi phí chạy lại thường dễ dự đoán hơn rủi ro tiếp tục dùng một kết quả không đáng tin cậy.

## 11. Cập nhật kết quả đã công bố

Một kết luận sai có thể đã được gửi tới PR, branch dashboard, release report hoặc hệ thống downstream. Sau khi re-analysis, cần cập nhật đúng nơi tiêu thụ kết quả.

Các bước:

1. Xác định kết quả cũ đã được publish ở đâu.
2. Lưu liên kết tới run cũ và incident.
3. Tạo analysis mới gắn với commit và policy đúng.
4. Xác minh kết quả mới hoàn tất và đủ dữ liệu.
5. Cập nhật check của đúng commit/PR.
6. Đánh dấu kết quả cũ stale, superseded hoặc invalidated nếu hệ thống hỗ trợ.
7. Cập nhật dashboard/report hiện hành.
8. Thông báo cho owner của PR/release nếu quyết định trước đó bị ảnh hưởng.
9. Kiểm tra merge/release nào đã dựa trên kết luận sai.
10. Ghi lại quyết định xử lý tiếp theo.

Không cập nhật check của branch chỉ dựa vào tên branch. Job re-analysis phải xác minh source/target SHA hiện tại để tránh kết quả cũ ghi đè commit mới.

### Nếu release đã dựa trên false pass

Đánh giá ảnh hưởng theo loại finding và mức độ rủi ro. Với vấn đề bảo mật hoặc độ tin cậy nghiêm trọng, chuyển tới quy trình incident/risk của tổ chức. Không nên tự động kết luận release phải rollback chỉ vì cấu hình sai; cần xác minh mã thực tế, exposure và biện pháp giảm thiểu trước khi quyết định.

## 12. Ví dụ: exclusion sai làm coverage tăng bất thường

Giả sử nhóm thay đổi pattern exclusion để bỏ qua thư mục generated. Pattern mới vô tình khớp cả thư mục source chính. Dashboard hiển thị coverage tăng từ 76% lên 92%, Quality Gate chuyển sang Passed dù không có test mới.

Quy trình xử lý:

1. Ghi nhận run, commit, config version và coverage report.
2. So sánh file scope trước/sau thay đổi exclusion.
3. Xác định source directory bị loại nhầm.
4. Rollback pattern hoặc tạo forward fix hẹp hơn.
5. Review thay đổi exclusion với owner của module.
6. Chạy full analysis trên cùng commit và report đúng.
7. Xác minh mẫu số coverage và file được phân tích.
8. Đánh giá lại các commit/PR đã dùng kết quả sai.
9. Cập nhật check và dashboard.
10. Thêm test cấu hình để bảo đảm source path quan trọng không bị exclude lần nữa.

Kết quả sau khôi phục có thể là coverage thấp hơn và Quality Gate Failed. Đó là dấu hiệu hệ thống đã trở lại phản ánh đúng dữ liệu, không phải rollback thất bại.

## 13. Ví dụ: nâng scanner làm phát sinh false failures

Một lần nâng scanner thay đổi parser và một rule bắt đầu báo hàng loạt finding trên code pattern hợp lệ của framework nội bộ. Nhiều PR chuyển sang Failed.

Cách xử lý:

1. Xác định thời điểm nâng scanner và danh sách project bị ảnh hưởng.
2. Chọn một commit đại diện có finding mới.
3. Chạy đối chứng bằng scanner cũ và mới với cùng policy và input.
4. Xác minh một mẫu finding với framework owner.
5. Nếu lỗi thuộc scanner mới, pin tạm phiên bản cũ đã xác minh theo quy trình.
6. Nếu rule cần cấu hình framework-specific, thử điều chỉnh trên profile riêng và review tác động.
7. Không tắt rule toàn tổ chức chỉ để làm PR xanh.
8. Chạy lại analysis và cập nhật các check bị ảnh hưởng.
9. Ghi issue với nhà cung cấp hoặc đội duy trì analyzer.
10. Chỉ nâng lại sau khi có bằng chứng sửa lỗi và regression test.

Nếu scanner mới phát hiện vấn đề thực tế mà phiên bản cũ bỏ sót, đó không phải false failure. Reviewer cần phân biệt thay đổi độ nhạy phát hiện với lỗi parser.

## 14. Quản lý rollback an toàn trong policy-as-code

Nếu policy được lưu trong repository, nên dùng version control để rollback có review.

Một quy trình gợi ý:

- Mỗi thay đổi policy đi qua pull request.
- Lưu phiên bản policy được phát hành bằng tag hoặc release ID.
- Gắn commit của policy với analysis result.
- Có test kiểm tra schema, threshold và scope.
- Dùng branch protection và Code Owner review.
- Rollback bằng một commit mới khôi phục giá trị đã biết là hợp lệ.
- Không rewrite history hoặc force push để xóa thay đổi sai khỏi audit trail.
- Sau khi merge rollback, xác minh cấu hình runtime đã nhận phiên bản mới.

Ví dụ manifest minh họa:

~~~yaml
policy:
  id: backend-quality
  version: 7
  source_commit: 9f8e7d6

quality_gate:
  new_code_coverage:
    operator: ">="
    threshold: 80

scope:
  include:
    - src/**
  exclude:
    - build/generated/**
~~~

Đây là cấu trúc minh họa, không phải schema chung của scanner. Khi dùng thực tế, phải tuân theo định dạng mà hệ thống policy hỗ trợ. Điều quan trọng là có version, source commit, scope và lịch sử thay đổi.

## 15. Phòng ngừa sự cố cấu hình tái diễn

Sau khi khôi phục, cần xử lý nguyên nhân gốc thay vì chỉ quay về phiên bản cũ.

Các biện pháp phòng ngừa:

- Version hóa Quality Profile, Quality Gate và exclusion.
- Review độc lập cho thay đổi có ảnh hưởng rộng.
- Chạy policy validation trước khi phát hành.
- So sánh cùng commit bằng policy cũ và mới.
- Thêm regression tests cho threshold, operator và scope.
- Kiểm tra file source quan trọng không bị exclusion ngoài ý muốn.
- Yêu cầu report metadata có commit SHA và config digest.
- Không publish Passed nếu analysis incomplete hoặc report không khớp commit.
- Theo dõi số finding giảm/tăng bất thường.
- Có rollback procedure và known-good version.
- Giới hạn quyền thay đổi policy và bypass.
- Kiểm tra policy drift định kỳ.
- Ghi lại incident và cập nhật runbook.

### Kiểm tra cấu hình tự động

Có thể xây dựng các assertion ở mức policy:

- Rule bảo mật bắt buộc không được tắt.
- Threshold không được vượt ra ngoài khoảng đã phê duyệt.
- Exclusion không được bao phủ thư mục source quan trọng.
- Quality Gate phải có các điều kiện bắt buộc.
- New Code Definition phải tham chiếu baseline hợp lệ.
- Scanner version phải thuộc danh sách được hỗ trợ.
- Artifact report phải khớp commit đang phân tích.

Các assertion cần dựa trên policy của tổ chức. Không nên hardcode threshold hoặc đường dẫn minh họa nếu mỗi dự án có tiêu chuẩn riêng.

## 16. Theo dõi sức khỏe cấu hình và khả năng khôi phục

Có thể theo dõi các chỉ số vận hành:

| Chỉ số | Ý nghĩa |
|---|---|
| Configuration change failure rate | Tỷ lệ thay đổi cấu hình gây sự cố hoặc cần rollback |
| Mean time to detect | Thời gian từ thay đổi sai tới khi phát hiện |
| Mean time to restore | Thời gian từ phát hiện tới khi khôi phục kết quả đáng tin cậy |
| Affected analyses | Số analysis/run bị ảnh hưởng |
| Re-analysis completion | Tỷ lệ kết quả bị ảnh hưởng đã được phân tích lại |
| Policy drift count | Số cấu hình thực tế khác phiên bản được duyệt |
| Rollback frequency | Tần suất rollback theo loại thay đổi |
| False pass/false fail incidents | Số sự cố kết luận sai đã xác minh |
| Recovery verification rate | Tỷ lệ rollback có đủ bằng chứng xác minh |

Các chỉ số này nên dùng để cải thiện quy trình thay đổi và khả năng khôi phục, không dùng để đổ lỗi cho cá nhân. Một rollback kịp thời có thể là dấu hiệu kiểm soát tốt; điều đáng quan tâm là nguyên nhân, phạm vi ảnh hưởng và khả năng ngăn tái diễn.

## 17. Runbook khôi phục nhanh

Khi phát hiện Quality Gate hoặc metric có kết luận bất thường sau một thay đổi cấu hình, có thể dùng trình tự sau:

1. **Ghi nhận:** lưu run ID, commit SHA, policy version, config digest và report.
2. **Phân loại:** xác định false pass, false fail, stale result hay thiếu dữ liệu.
3. **Khoanh vùng:** tìm thời điểm thay đổi và danh sách project/branch/run bị ảnh hưởng.
4. **Containment:** tạm dừng publish kết luận không đáng tin cậy hoặc dùng trạng thái cần xác minh theo workflow.
5. **Chọn phương án:** rollback về known-good version hoặc forward fix đã được review.
6. **Áp dụng:** thay đổi cấu hình có approval và audit.
7. **Re-analysis:** chạy lại trên đúng commit và đầu vào; dùng full scan khi scope tác động không rõ.
8. **Verify:** kiểm tra policy version, scope, report, findings và gate conditions.
9. **Republish:** cập nhật đúng PR/branch commit và đánh dấu kết quả cũ.
10. **Communicate:** thông báo các owner và release stakeholder bị ảnh hưởng.
11. **Learn:** phân tích nguyên nhân gốc, thêm guardrail và regression test.

Nếu chưa có đủ dữ liệu để xác minh, không được tự chuyển trạng thái thành Passed. Giữ kết quả ở trạng thái chưa đánh giá hoặc cần xác minh theo cơ chế của nền tảng.

## 18. Checklist khôi phục cấu hình khi kết luận sai

- [ ] Đã xác định kết luận sai là false pass, false fail, stale hay incomplete.
- [ ] Đã lưu run ID, commit SHA, report và config/policy version.
- [ ] Đã xác định thay đổi cấu hình gây lỗi và người thực hiện.
- [ ] Đã khoanh vùng repository, branch, PR, release và analysis bị ảnh hưởng.
- [ ] Đã so sánh với known-good configuration.
- [ ] Đã chọn rollback hoặc forward fix theo phạm vi nguyên nhân.
- [ ] Thay đổi khôi phục có review, approval và audit.
- [ ] Đã xác minh scanner, profile, gate, threshold, scope và baseline.
- [ ] Đã xác minh test/coverage report thuộc đúng commit.
- [ ] Đã chạy lại analysis với phạm vi phù hợp.
- [ ] Full re-analysis được dùng khi không thể chứng minh incremental scope đầy đủ.
- [ ] Kết quả mới được gắn đúng source/target commit.
- [ ] Kết quả cũ được giữ lịch sử và đánh dấu phù hợp.
- [ ] PR, branch dashboard và release report bị ảnh hưởng đã được cập nhật.
- [ ] Owner và stakeholder liên quan đã được thông báo.
- [ ] Có regression test hoặc guardrail ngăn lỗi tái diễn.
- [ ] Incident được đóng sau khi recovery evidence được review.

## Kết luận

Khi thay đổi cấu hình làm Continuous Inspection đưa ra kết luận sai, mục tiêu khôi phục là đưa hệ thống trở lại trạng thái đánh giá đúng theo policy đã phê duyệt và bằng chứng của đúng commit. Nhóm cần lưu hiện trạng, xác định cấu hình gây lỗi, khoanh vùng các kết quả bị ảnh hưởng rồi rollback về known-good version hoặc phát hành forward fix có kiểm soát.

Sau khi khôi phục, phải chạy lại analysis phù hợp, xác minh scope, report, baseline, rule và Quality Gate, rồi cập nhật các kết quả đã công bố mà vẫn giữ lịch sử sự cố. Version hóa policy, regression test cấu hình, audit và runbook giúp giảm khả năng tái diễn. Một lần rollback thành công không nhất thiết làm gate chuyển sang Passed; nó phải làm cho kết luận trở nên đáng tin cậy.

