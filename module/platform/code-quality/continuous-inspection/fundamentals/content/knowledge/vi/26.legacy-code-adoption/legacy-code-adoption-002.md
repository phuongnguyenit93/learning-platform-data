# Chọn một dự án hoặc mô-đun thí điểm

Khi đưa Continuous Inspection vào một hệ thống có nhiều mã nguồn legacy, không nên bật cùng một chính sách cho toàn bộ repository ngay từ đầu. Mỗi dự án có mức độ quan trọng, tuổi mã, kiến trúc, công nghệ, năng lực kiểm thử và cách vận hành khác nhau. Chọn đúng một dự án hoặc mô-đun thí điểm giúp nhóm kiểm tra cách công cụ hoạt động trên mã thực tế, học cách xử lý findings cũ, thiết lập baseline và điều chỉnh Quality Profile/Quality Gate trước khi mở rộng.

Một pilot tốt cần đủ đại diện để bộc lộ các vấn đề sẽ gặp khi triển khai thật, nhưng có phạm vi và người sở hữu rõ ràng để nhóm có thể xử lý kết quả. Mục tiêu không phải chọn nơi “sạch nhất” để dễ đạt gate, cũng không phải chọn hệ thống rủi ro nhất rồi biến thử nghiệm thành một chương trình tái cấu trúc lớn. Hãy chọn nơi có giá trị học hỏi cao, có khả năng đo lường và có đội ngũ sẵn sàng tham gia.

## 1. Pilot cần trả lời những câu hỏi nào?

Trước khi chọn ứng viên, hãy thống nhất pilot dùng để kiểm chứng điều gì. Trong bối cảnh áp dụng Continuous Inspection cho mã cũ, các câu hỏi thường gồm:

- Công cụ có phân tích được ngôn ngữ, framework, build và cấu trúc của dự án không?
- Nhóm có thể thiết lập baseline cho findings đã tồn tại mà không che khuất vấn đề mới không?
- New Code Definition có phân biệt hợp lý phần mã mới và mã legacy không?
- Rule, Quality Profile và Quality Gate có tạo phản hồi hữu ích cho pull request không?
- Các chỉ số coverage, duplication và complexity có đủ dữ liệu và đúng phạm vi không?
- Nhóm có thể phân loại findings, xác định owner và ưu tiên xử lý nợ kỹ thuật không?
- Thời gian scan và tác động tới CI có chấp nhận được không?
- Developer và reviewer có hiểu thông báo và hành động dựa trên kết quả không?
- Quy trình exception có kiểm soát được false positive và accepted risk không?
- Mô hình vận hành có thể mở rộng sang repository khác không?

Một pilot nên có một số mục tiêu chính, không cố kiểm chứng mọi tính năng trong một lần. Ví dụ, nếu khó khăn lớn nhất là legacy findings làm Quality Gate thất bại ngay từ đầu, trọng tâm pilot nên là baseline, New Code và cách quản lý nợ cũ. Nếu khó khăn là CI quá chậm, cần đo thời gian phân tích và khả năng incremental scan.

## 2. Bắt đầu bằng danh sách ứng viên

Lập danh sách dự án hoặc mô-đun có thể thí điểm từ danh mục hệ thống hiện có. Mỗi ứng viên nên có thông tin tối thiểu:

| Thông tin | Cần ghi nhận |
|---|---|
| Tên dự án/mô-đun | Định danh rõ trong repository và hệ thống build |
| Business owner | Nhóm chịu trách nhiệm về chức năng và tác động nghiệp vụ |
| Technical owner | Nhóm chịu trách nhiệm mã, kiến trúc và vận hành |
| Ngôn ngữ/framework | Công nghệ chính, phiên bản và công nghệ phụ |
| Kích thước | LOC hoặc quy mô tương đối, số module và dependency |
| Tuổi mã | Thời gian tồn tại, lịch sử di chuyển hoặc thay đổi lớn |
| Hoạt động thay đổi | Commit/PR gần đây, churn và tần suất release |
| Tình trạng test | Unit/integration tests, coverage report và độ ổn định |
| CI hiện tại | Build/test pipeline, thời gian và cách publish kết quả |
| Rủi ro nghiệp vụ | Mức ảnh hưởng khi có lỗi hoặc gián đoạn |
| Tình trạng chất lượng | Findings đã biết, duplication, complexity và nợ kỹ thuật |
| Quyền sở hữu | Có người review và xử lý finding hay không |

Không cần thu thập số liệu hoàn hảo ở bước đầu. Có thể dùng phân loại thấp/trung bình/cao để sàng lọc, sau đó xác minh kỹ hơn với các ứng viên tiềm năng. Điều quan trọng là tránh chọn dự án chỉ vì người đề xuất đã quen với nó hoặc vì nó dễ cài scanner.

## 3. Các tiêu chí chọn dự án hoặc mô-đun thí điểm

Nên đánh giá ứng viên theo nhiều chiều. Không có một tiêu chí đơn lẻ nào đủ để quyết định.

### Tính đại diện về công nghệ và kiến trúc

Ứng viên nên phản ánh công nghệ mà tổ chức muốn áp dụng: ngôn ngữ chính, framework, build tool, cấu trúc module, cách quản lý dependency và quy trình CI. Nếu mục tiêu rollout bao gồm nhiều loại hệ thống, hãy chọn pilot có đặc điểm đại diện cho một nhóm rõ ràng, rồi thử thêm nhóm công nghệ khác ở giai đoạn tiếp theo.

### Mức độ legacy và nợ kỹ thuật

Một pilot nên có một lượng vấn đề cũ đủ để kiểm chứng baseline và workflow triage. Có thể xem:

- Findings đã tồn tại và loại vấn đề thường gặp.
- Hàm hoặc module có complexity cao.
- Duplication giữa các thành phần.
- Test coverage thiếu ở logic quan trọng.
- Dependency hoặc runtime cũ.
- Vùng mã khó thay đổi hoặc thường phát sinh lỗi.

Nếu ứng viên gần như không có legacy findings, nhóm sẽ khó học cách quản lý baseline và nợ cũ. Nếu ứng viên có nợ quá lớn, không có test và không có owner, pilot có thể bị cuốn vào việc xử lý sự cố thay vì đánh giá phương pháp.

### Tần suất thay đổi và khả năng quan sát kết quả

Mô-đun có hoạt động phát triển đều đặn sẽ tạo đủ commit và pull request để kiểm tra feedback loop. Nếu mô-đun gần như không thay đổi, sẽ khó đo tác động tới thời gian review, chất lượng mã mới và khả năng sử dụng gate.

Tuy vậy, một mô-đun thay đổi quá thường xuyên hoặc đang trong đợt release khẩn cấp có thể không phù hợp làm pilot đầu tiên vì nhóm thiếu thời gian xử lý findings mới.

### Mức độ quan trọng và rủi ro

Ứng viên nên có tác động nghiệp vụ đủ đáng kể để kết quả pilot có ý nghĩa, nhưng cần cân nhắc mức rủi ro khi thử cấu hình mới. Với hệ thống cực kỳ quan trọng, nhóm có thể bắt đầu bằng report-only, phân tích song song hoặc chọn một mô-đun ít nhạy cảm hơn trong cùng hệ thống.

### Sẵn sàng của đội ngũ

Pilot cần technical owner, developer và reviewer có thời gian tham gia. Nếu không có người phân loại finding, giải thích kiến trúc hoặc xác nhận false positive, nhóm sẽ không thể đánh giá độ chính xác của công cụ.

### Khả năng tích hợp và đo lường

Ứng viên nên có thể checkout đúng commit, chạy build/test và thu thập artifact. Nếu chưa có coverage report, có thể đưa việc thiết lập report vào phạm vi pilot, nhưng phải ghi nhận đó là một phần công việc và không diễn giải dữ liệu thiếu như coverage bằng 0.

## 4. Phân biệt ứng viên phù hợp và ứng viên cần hoãn

Một dự án có nhiều nợ kỹ thuật chưa chắc là pilot tốt. Hãy xem cả khả năng kiểm soát thử nghiệm.

| Đặc điểm ứng viên | Đánh giá ban đầu | Lý do |
|---|---|---|
| Có owner, CI ổn định, có thay đổi thường xuyên và legacy findings ở mức quản lý được | Phù hợp | Có thể kiểm chứng cả baseline lẫn phản hồi trên mã mới |
| Công nghệ đại diện, có test và có reviewer hiểu nghiệp vụ | Rất phù hợp | Kết quả dễ xác minh và có thể tái sử dụng bài học |
| Không có owner hoặc nhóm đang giải thể/chuyển giao | Nên hoãn | Không ai chịu trách nhiệm triage và duy trì cấu hình |
| Build không tái lập, dependency không rõ và CI thường xuyên lỗi | Cần chuẩn bị trước | Không thể phân biệt lỗi công cụ với lỗi môi trường |
| Hệ thống đang trong release khẩn cấp hoặc migration lớn | Có thể hoãn | Thay đổi liên tục làm kết quả khó so sánh |
| Hầu như không có test và không thể bổ sung trong thời gian pilot | Rủi ro cao | Khó xác minh refactor và đánh giá coverage |
| Rất nhỏ, không đại diện công nghệ hoặc workflow mục tiêu | Chỉ phù hợp smoke test | Không đủ bằng chứng để quyết định rollout |
| Hệ thống quan trọng nhưng có thể chạy report-only và có owner bảo mật | Có thể chọn có điều kiện | Cho phép kiểm chứng mà không chặn luồng phát hành ngay |

Nếu một ứng viên có giá trị chiến lược cao nhưng chưa sẵn sàng, hãy tạo danh sách việc chuẩn bị như xác định owner, ổn định build hoặc bổ sung test nền. Không cần loại bỏ vĩnh viễn; có thể đưa vào đợt pilot sau.

## 5. Dùng scorecard để so sánh ứng viên

Một scorecard giúp tránh quyết định theo cảm tính. Có thể chấm từng tiêu chí từ 1 đến 5:

- 1: Không đáp ứng hoặc rủi ro lớn.
- 2: Đáp ứng yếu, cần chuẩn bị đáng kể.
- 3: Đáp ứng cơ bản.
- 4: Phù hợp tốt.
- 5: Rất phù hợp và có bằng chứng.

Ví dụ trọng số:

| Tiêu chí | Trọng số |
|---|---:|
| Tính đại diện về ngôn ngữ/framework/kiến trúc | 20 |
| Có legacy findings đủ để kiểm chứng baseline | 15 |
| Hoạt động thay đổi đủ thường xuyên | 15 |
| Owner và sự tham gia của đội ngũ | 15 |
| Build, CI và test có thể chạy lặp lại | 15 |
| Khả năng đo metrics và thu thập bằng chứng | 10 |
| Rủi ro triển khai có thể kiểm soát | 10 |
| **Tổng** | **100** |

Điểm tổng có thể tính theo công thức:

`Điểm có trọng số = Σ(trọng số × điểm / 5)`

Ví dụ minh họa:

| Tiêu chí | Trọng số | Module A | Module B |
|---|---:|---:|---:|
| Tính đại diện | 20 | 5 | 3 |
| Legacy findings | 15 | 4 | 5 |
| Hoạt động thay đổi | 15 | 4 | 2 |
| Owner/team | 15 | 5 | 3 |
| Build/CI/test | 15 | 4 | 2 |
| Metrics/evidence | 10 | 4 | 2 |
| Rủi ro kiểm soát | 10 | 4 | 2 |
| **Điểm có trọng số** | **100** | **87** | **58** |

Điểm số chỉ minh họa cách so sánh. Mỗi điểm cần có lý do và nguồn bằng chứng; không nên chấm 5 chỉ vì nhóm thích công nghệ hoặc quen owner của dự án.

### Đặt điều kiện bắt buộc bên cạnh điểm số

Một ứng viên không nên được chọn chỉ vì có điểm tổng cao nếu thiếu điều kiện thiết yếu. Ví dụ:

- Không có technical owner.
- Không thể checkout hoặc xác định commit được phân tích.
- Không được phép xử lý mã nguồn theo yêu cầu bảo mật.
- Không có cách lưu hoặc truy nguyên report.
- Pipeline không thể chạy trong môi trường được phép.
- Không có thời gian để triage và xác minh findings.

Các điều kiện này có thể là hard gate: chưa đáp ứng thì cần chuẩn bị trước hoặc chọn ứng viên khác, dù điểm số tổng hấp dẫn.

## 6. Chọn dự án hay mô-đun?

Chọn toàn bộ dự án phù hợp khi:

- Dự án có ranh giới repository rõ.
- Build và CI tương đối độc lập.
- Nhóm sở hữu có thể phối hợp.
- Mục tiêu là đánh giá quy trình từ PR tới branch và release ở cấp dự án.

Chọn một mô-đun phù hợp khi:

- Repository lớn hoặc monorepo.
- Các mô-đun có ownership và dependency tương đối rõ.
- Có thể xác định scope scan và metrics theo component.
- Muốn thử nghiệm với rủi ro và chi phí nhỏ hơn.
- Có thể mở rộng sang mô-đun khác sau khi kiểm chứng.

Nếu chọn mô-đun trong monorepo, cần xác định dependency đi ra ngoài ranh giới mô-đun. Một scanner có thể cần index hoặc phân tích các thành phần liên quan dù không đưa chúng vào phạm vi báo cáo. Không nên đặt scope quá hẹp khiến dataflow, API contract hoặc dependency findings bị thiếu.

### Tránh chọn module chỉ vì có thể scan độc lập

Một mô-đun có thể build riêng nhưng vẫn phụ thuộc vào shared library, schema, configuration hoặc service khác. Pilot cần ghi rõ những dependency nằm ngoài scope và cách xác minh chúng. Nếu không thể phân tích đầy đủ, kết quả chỉ được dùng để đánh giá phạm vi đã kiểm tra, không đại diện cho toàn bộ luồng nghiệp vụ.

## 7. Xác định phạm vi pilot rõ ràng

Sau khi chọn ứng viên, hãy viết scope ngắn và có thể kiểm tra.

Phạm vi nên xác định:

- Repository và module được đưa vào.
- Branch chính và branch/PR dùng thử.
- Ngôn ngữ, framework và phiên bản.
- File hoặc thư mục được include/exclude.
- Loại analysis: bug, vulnerability, code smell, duplication, complexity.
- Coverage/test report sẽ được thu thập từ đâu.
- Baseline và New Code Definition.
- Quality Profile và Quality Gate thử nghiệm.
- Các pipeline stage được tích hợp.
- Người có quyền triage và phê duyệt exception.
- Phần nào chưa nằm trong pilot.

Không nên ghi scope kiểu “thử trên backend” hoặc “scan một service”. Hãy nêu tên repository/module, commit hoặc nhánh, loại finding và điều kiện thành công để người khác có thể tái hiện.

## 8. Chọn baseline cho mã legacy

Khi áp dụng trên mã cũ, baseline giúp phân biệt vấn đề đã tồn tại với vấn đề phát sinh từ thay đổi mới. Baseline không có nghĩa là xác nhận mã cũ an toàn hoặc chấp nhận mọi finding hiện có.

Trong pilot, nên:

1. Chọn commit đại diện và xác nhận build có thể chạy.
2. Chạy full analysis lần đầu để tạo snapshot findings và metrics.
3. Ghi scanner version, Quality Profile, exclusions và cấu hình build.
4. Phân loại finding quan trọng và xác minh một mẫu bằng reviewer.
5. Xác định New Code Definition phù hợp với cách phát triển.
6. Thiết lập gate tập trung vào mã mới trong giai đoạn đầu nếu đó là chính sách đã thống nhất.
7. Đưa finding cũ vào backlog có owner và mức ưu tiên.
8. Lưu baseline ID, commit SHA và thời điểm hiệu lực.

Không nên tạo baseline từ một lần scan thiếu file, thiếu report hoặc chạy sai commit. Nếu baseline không đáng tin cậy, các so sánh sau này cũng không đáng tin cậy.

### Baseline phải có khả năng truy nguyên

Lưu tối thiểu:

- Project/repository và branch.
- Commit SHA.
- Analysis ID và thời điểm.
- Scanner/plugin version.
- Quality Profile và Quality Gate.
- Exclusions/inclusions.
- Test và coverage artifact.
- New Code Definition/reference branch.
- Danh sách finding và trạng thái ban đầu.

Khi thay đổi scanner hoặc profile, cần đánh giá tác động và có thể phải full re-analysis. Không nên diễn giải finding tăng/giảm như thay đổi chất lượng mã nếu chính cách đo đã thay đổi.

## 9. Thiết lập mục tiêu và tiêu chí thành công

Pilot cần có tiêu chí thành công trước khi bắt đầu. Các mục tiêu nên bao gồm cả kỹ thuật lẫn khả năng áp dụng.

| Nhóm | Ví dụ tiêu chí |
|---|---|
| Compatibility | Công cụ phân tích được ngôn ngữ, build và scope đã chọn |
| Findings | Reviewer xác minh được mẫu finding; false positive ở mức nhóm chấp nhận |
| Legacy baseline | Findings cũ được ghi nhận, phân loại và có backlog/owner |
| New Code | PR analysis xác định đúng phần thay đổi và không làm gate bị nhiễu bởi nợ cũ |
| Metrics | Coverage, duplication, complexity có định nghĩa và report hợp lệ |
| CI | Kết quả gắn đúng commit; thời gian phản hồi trong giới hạn |
| Developer experience | Developer hiểu thông báo và có thể xử lý finding |
| Governance | Exception có lý do, owner và thời hạn |
| Operations | Có người vận hành, tài liệu cấu hình và cách xử lý lỗi |
| Adoption | Nhóm tham gia sử dụng workflow và cung cấp phản hồi |

Không nên đặt mục tiêu kiểu “giảm 50% findings” nếu chưa hiểu nguồn phát sinh và phạm vi đo. Số finding có thể giảm vì rule bị tắt hoặc exclusion rộng hơn, chứ không phải mã tốt hơn.

### Đặt ngưỡng theo mức rủi ro

Có thể xác định một số điều kiện không thỏa hiệp, như vulnerability nghiêm trọng mới hoặc report không hợp lệ. Các ngưỡng coverage, duplication và complexity cần dựa trên baseline, loại dự án, chất lượng test và năng lực nhóm. Trong pilot, có thể bắt đầu report-only để hiểu phân bố trước khi dùng gate chặn merge.

## 10. Phân công vai trò cho pilot

Một pilot cần người ra quyết định và người thực hiện. Ma trận đơn giản:

| Vai trò | Trách nhiệm |
|---|---|
| Sponsor | Bảo đảm mục tiêu, nguồn lực và quyết định tiếp tục/mở rộng |
| Pilot lead | Điều phối phạm vi, lịch, tiêu chí và báo cáo |
| Technical owner | Xác nhận kiến trúc, dependency, build và kết quả kỹ thuật |
| Developer | Xem finding, sửa mã mới và phản hồi về workflow |
| Reviewer/Code Owner | Xác minh finding, review refactor và exception |
| Security reviewer | Đánh giá vulnerability/hotspot và accepted risk |
| CI/platform owner | Tích hợp scanner, report, secrets và pipeline |
| Quality maintainer | Quản lý rule, profile, gate và baseline |
| Observer/analyst | Thu thập metrics, phản hồi và bài học |

Ở nhóm nhỏ, một người có thể đảm nhiệm nhiều vai trò. Tuy nhiên, quyết định rủi ro cao hoặc thay đổi chính sách nên có review độc lập theo quy định của tổ chức.

## 11. Chuẩn bị trước khi bắt đầu pilot

Checklist chuẩn bị:

- Xác nhận repository/module và owner.
- Ghi commit SHA dùng làm snapshot ban đầu.
- Xác nhận build/test có thể chạy lặp lại.
- Kiểm tra dependency và quyền truy cập.
- Chọn scanner và phiên bản thử nghiệm.
- Chốt Quality Profile, rule và exclusions.
- Chuẩn bị test report và coverage report.
- Chọn New Code Definition và baseline.
- Cấu hình PR check ở chế độ phù hợp.
- Xác định nơi lưu report và retention.
- Chỉ định người triage findings.
- Thống nhất quy trình exception.
- Thông báo mục tiêu và thời gian pilot cho đội ngũ.
- Chuẩn bị cách rollback hoặc tắt integration nếu có sự cố.

Nếu chưa có test report, hãy ghi rõ coverage chưa thể đánh giá và lập kế hoạch tạo dữ liệu. Không được tự coi metric thiếu là 0% hoặc Passed.

## 12. Thực hiện pilot theo các bước nhỏ

Một chu trình có thể triển khai như sau:

1. **Inventory:** xác nhận cấu trúc, ngôn ngữ, module, dependency và ownership.
2. **Baseline scan:** chạy full analysis trên commit cố định.
3. **Triage:** phân loại một mẫu finding, đánh giá false positive và ưu tiên.
4. **Configure New Code:** xác định baseline và phạm vi mã mới.
5. **PR integration:** chạy analysis trên một số PR đại diện.
6. **Developer feedback:** thu thập nhận xét về vị trí, evidence, thông báo và hành động.
7. **Gate evaluation:** kiểm tra threshold trong report-only trước khi blocking.
8. **Remediation trial:** chọn một số finding cũ có giá trị để xử lý và đo lại.
9. **Performance review:** đo thời gian scan, tài nguyên, độ ổn định và retry.
10. **Pilot review:** so sánh với tiêu chí thành công và quyết định bước tiếp theo.

Không cần xử lý toàn bộ backlog trong thời gian pilot. Mục tiêu là chứng minh nhóm có thể nhìn thấy, ưu tiên và xử lý findings một cách có kiểm soát.

## 13. Ví dụ chọn mô-đun thí điểm

Giả sử một hệ thống có ba ứng viên:

| Ứng viên | Đặc điểm | Điểm mạnh | Rủi ro |
|---|---|---|---|
| Module A – Order Pricing | Java, có unit test, thay đổi thường xuyên, có legacy duplication | Đại diện nghiệp vụ và đủ dữ liệu để đo | Có dependency tới shared tax library |
| Module B – Batch Import | Ít thay đổi, coverage thấp, build phụ thuộc môi trường cũ | Có rủi ro legacy rõ | Khó chạy lặp lại và ít PR để quan sát |
| Module C – Shared Platform | Được nhiều service sử dụng, thay đổi ảnh hưởng rộng | Giá trị học về dependency và architecture | Phạm vi rủi ro lớn, cần nhiều owner phối hợp |

Nếu mục tiêu đầu tiên là kiểm chứng baseline, PR feedback và gate cho mã mới, Module A có thể là ứng viên phù hợp nhất. Nhóm cần ghi nhận shared tax library là dependency ngoài scope và xác định cách kiểm tra tác động.

Module B có thể được chuẩn bị thêm bằng cách ổn định build và xác định owner. Module C có thể là giai đoạn tiếp theo sau khi nhóm đã chứng minh quy trình ở phạm vi nhỏ hơn.

Đây là ví dụ minh họa cách ra quyết định, không phải khuyến nghị cho một hệ thống cụ thể.

## 14. Đánh giá kết quả và quyết định sau pilot

Kết thúc pilot, cần xem cả kết quả định lượng và phản hồi của người tham gia.

### Kết quả kỹ thuật

- Tỷ lệ findings được reviewer xác minh.
- Precision/false-positive feedback trên mẫu tham chiếu.
- Các trường hợp quan trọng đã biết có được phát hiện không.
- Coverage, duplication và complexity có dữ liệu hợp lệ không.
- Thời gian full scan và PR analysis.
- Tỷ lệ lỗi scanner, retry và stale result.
- Khả năng cập nhật đúng trạng thái commit và Quality Gate.
- Tác động của exclusions và baseline.

### Kết quả sử dụng

- Developer có hiểu thông báo không?
- Reviewer có đủ bằng chứng để triage không?
- Thời gian từ finding tới hành động đầu tiên có hợp lý không?
- Số finding cũ được phân loại và gán owner.
- Có quá nhiều exception hoặc yêu cầu bypass không?
- Đội ngũ có muốn tiếp tục dùng workflow không?
- Cấu hình có dễ duy trì khi thêm repository không?

### Ba quyết định có thể xảy ra

| Quyết định | Khi nào phù hợp | Bước tiếp theo |
|---|---|---|
| Proceed | Điều kiện bắt buộc đạt, rủi ro được kiểm soát và tiêu chí thành công đạt | Pilot thêm nhóm/repository và rollout theo giai đoạn |
| Extend / Adjust | Có giá trị nhưng còn câu hỏi chưa được xác minh | Kéo dài pilot có mục tiêu, sửa cấu hình hoặc bổ sung mẫu |
| Stop / Reconsider | Không đáp ứng điều kiện thiết yếu hoặc chi phí/rủi ro không chấp nhận được | Ghi lý do, giữ bằng chứng và đánh giá phương án khác |

Không nên kéo dài pilot vô hạn mà không có câu hỏi mới. Mỗi lần gia hạn cần nêu rõ giả thuyết cần kiểm chứng và điều kiện kết thúc.

## 15. Từ pilot sang áp dụng rộng hơn

Sau khi pilot đạt yêu cầu:

1. Chuẩn hóa profile và gate đã được kiểm chứng.
2. Tạo template cấu hình dùng chung nhưng cho phép profile riêng theo ngôn ngữ hoặc loại dự án.
3. Xác định cách đặt baseline cho từng repository.
4. Giữ gate tập trung vào New Code trong giai đoạn đầu nếu legacy backlog còn lớn.
5. Lập kế hoạch xử lý findings cũ theo risk và change frequency.
6. Đào tạo owner và reviewer.
7. Mở rộng theo nhóm repository có đặc điểm tương tự.
8. Theo dõi runtime, false positives, exceptions và adoption.
9. Rà soát rule, threshold và exclusions định kỳ.
10. Có quy trình rollback nếu policy gây ảnh hưởng ngoài dự kiến.

Bài học từ pilot cần được chuyển thành tài liệu vận hành: cách onboard repository, cách triage, cách xin exception, cách đọc report, cách xử lý lỗi scanner và cách cập nhật baseline.

## 16. Những sai lầm thường gặp khi chọn pilot

| Sai lầm | Hệ quả | Cách tránh |
|---|---|---|
| Chọn dự án dễ nhất | Không đại diện cho legacy và rủi ro thật | Chọn mẫu có legacy findings và workflow thực tế |
| Chọn hệ thống lớn/rủi ro nhất ngay từ đầu | Phạm vi quá rộng và khó kiểm soát | Chia theo mô-đun có owner và dependency rõ |
| Không có owner | Finding không được triage hoặc xử lý | Điều kiện bắt buộc là có technical/business owner |
| Không cố định commit và baseline | Kết quả giữa các lần chạy khó so sánh | Ghi SHA, config và analysis metadata |
| Bật blocking gate ngay | PR có thể bị chặn bởi nợ cũ hoặc rule chưa hiệu chỉnh | Bắt đầu report-only và gate mã mới theo lộ trình |
| Đánh giá bằng số finding tổng | Nhầm nhiều finding với công cụ tốt | Dùng tập tham chiếu và xác minh thủ công |
| Bỏ qua developer feedback | Công cụ có thể đúng nhưng không được sử dụng | Quan sát workflow và đo tính hành động |
| Không tính chi phí vận hành | Pilot thành công nhưng rollout không bền vững | Đánh giá owner, license, hạ tầng và bảo trì |
| Không đặt điều kiện dừng | Pilot kéo dài mà không ra quyết định | Chốt tiêu chí và thời hạn từ đầu |
| Mở rộng trước khi xử lý vấn đề pilot | Lặp lại cấu hình sai trên nhiều repository | Chốt bài học và sửa workflow trước rollout |

## 17. Mẫu charter cho dự án/mô-đun thí điểm

Có thể dùng mẫu ngắn sau để ghi nhận quyết định:

~~~text
PILOT NAME:
Repository / Module:
Business Owner:
Technical Owner:
Pilot Lead:

Purpose:
Questions to validate:

Representative characteristics:
- Language/framework:
- Architecture/dependencies:
- Legacy profile:
- Change frequency:
- Tests/coverage:
- CI environment:

Scope:
- Branches / PRs:
- Included modules/files:
- Exclusions and reasons:
- Analysis types:
- Baseline / New Code Definition:

Configuration:
- Scanner/version:
- Quality Profile:
- Quality Gate:
- Report destinations:

Success criteria:
- Compatibility:
- Finding quality:
- CI duration/reliability:
- Developer feedback:
- Governance/security:
- Operational cost:

Risks and mitigations:
Timeline and review dates:
Decision owners:
Exit decision: Proceed / Extend / Stop
~~~

Mẫu này giúp người khác hiểu phạm vi và có thể tái hiện pilot. Các giá trị phải được điền bằng dữ liệu thực của ứng viên, không suy đoán từ tên mô-đun.

## 18. Checklist chọn dự án hoặc mô-đun thí điểm

- [ ] Mục tiêu và câu hỏi cần kiểm chứng của pilot đã rõ.
- [ ] Có danh sách ứng viên với thông tin kỹ thuật và ownership.
- [ ] Ứng viên đại diện cho ngôn ngữ, framework và workflow mục tiêu.
- [ ] Có đủ legacy findings để thử baseline và triage.
- [ ] Tần suất thay đổi tạo đủ commit/PR để quan sát.
- [ ] Business owner và technical owner được xác nhận.
- [ ] Build, test và CI có thể chạy lặp lại hoặc có kế hoạch chuẩn bị.
- [ ] Dependency ngoài scope đã được ghi nhận.
- [ ] Rủi ro nghiệp vụ và bảo mật có thể kiểm soát trong giai đoạn thử.
- [ ] Scorecard và hard requirements được thống nhất trước.
- [ ] Baseline, commit SHA, scanner và profile được ghi nhận.
- [ ] Scope include/exclude và loại analysis được xác định.
- [ ] Success criteria có thể đo và có thời hạn.
- [ ] Developer, reviewer, security và platform owner biết trách nhiệm.
- [ ] Có quy trình exception và xử lý finding.
- [ ] Có kế hoạch report-only, gate thử nghiệm và rollback.
- [ ] Có quyết định Proceed, Extend hoặc Stop sau pilot.

## Kết luận

Chọn một dự án hoặc mô-đun thí điểm là bước đầu quan trọng khi đưa Continuous Inspection vào mã legacy. Ứng viên cần đại diện cho công nghệ và cách phát triển thực tế, có đủ vấn đề cũ để kiểm chứng baseline, có thay đổi đủ thường xuyên để quan sát feedback và có owner chịu trách nhiệm xác minh kết quả.

Quyết định nên dựa trên tiêu chí và bằng chứng: mức độ đại diện, tình trạng mã cũ, hoạt động thay đổi, khả năng build/test, ownership, rủi ro và chi phí vận hành. Sau khi chốt scope, baseline, mục tiêu và vai trò, nhóm có thể chạy pilot theo từng bước, đo cả chất lượng findings lẫn trải nghiệm developer, rồi quyết định tiếp tục, điều chỉnh hoặc dừng. Một pilot được chọn và quản lý tốt tạo ra cách làm có thể lặp lại trước khi mở rộng sang các dự án legacy khác.

