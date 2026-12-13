# Áp dụng đường cơ sở cho mã cũ rồi chặn vi phạm mới

Khi đưa đánh giá chất lượng mã liên tục vào một codebase đã tồn tại lâu năm, nhóm thường gặp một trở ngại: analyzer có thể phát hiện hàng trăm hoặc hàng nghìn vấn đề đã tích lũy qua nhiều năm. Nếu bật quality gate chặn toàn bộ finding ngay lập tức, hầu hết thay đổi mới có thể bị từ chối vì nợ kỹ thuật cũ. Nếu tắt gate để giữ pipeline hoạt động, vấn đề mới lại tiếp tục đi vào nhánh chính.

Một cách triển khai thực tế là thiết lập đường cơ sở (baseline) cho các vấn đề đã tồn tại, sau đó áp dụng quality gate lên phần mã mới hoặc các vi phạm mới phát sinh. Cách tiếp cận này giúp nhóm bắt đầu kiểm soát chất lượng ngay mà không cần giải quyết toàn bộ backlog trước. Tuy nhiên, baseline phải có phạm vi, thời điểm, dữ liệu và quy trình quản trị rõ ràng. Nếu tạo baseline tùy tiện hoặc cập nhật nó để làm biến mất finding, nhóm sẽ mất khả năng phân biệt cải thiện thật với thay đổi cách đo.

Bài thực hành này hướng dẫn cách kiểm kê mã cũ, tạo baseline có thể truy vết, xác định chính xác “mới”, cấu hình gate để chặn vi phạm mới, xử lý PR và ngoại lệ, rồi theo dõi backlog cũ theo kế hoạch. Mục tiêu là bảo vệ chất lượng của từng thay đổi mới trong khi giảm nợ kỹ thuật cũ một cách có kiểm soát.

## 1. Mục tiêu và nguyên tắc triển khai

Giả sử một hệ thống đã có nhiều module và nhiều năm lịch sử. Lần phân tích đầu tiên phát hiện:

- Một số lỗi tiềm ẩn trong luồng xử lý dữ liệu.
- Nhiều cảnh báo về null handling và quản lý tài nguyên.
- Một số phương thức có complexity cao.
- Các đoạn code trùng lặp giữa module.
- Coverage thấp ở những khu vực cũ.
- Một số finding bảo mật cần xác minh.

Nhóm muốn ngăn các PR tiếp theo làm tình hình xấu hơn, nhưng không thể xử lý tất cả vấn đề cũ trong một lần.

Mục tiêu triển khai:

1. Chụp lại trạng thái chất lượng ban đầu của codebase.
2. Phân biệt finding đã tồn tại với finding được đưa vào sau baseline.
3. Chặn merge khi thay đổi mới vi phạm chính sách đã thống nhất.
4. Không dùng baseline để miễn trừ lỗi mới chỉ vì chúng nằm trong file cũ.
5. Quản lý backlog cũ theo mức độ, tuổi, module và chủ sở hữu.
6. Giữ được lịch sử để chứng minh finding đã được sửa hoặc tái xuất hiện.
7. Bảo đảm lỗi hạ tầng, cấu hình hoặc phân tích chưa hoàn tất không bị hiểu nhầm thành gate pass.

Ba nguyên tắc cần giữ:

- **Baseline là mốc so sánh có kiểm soát**, không phải danh sách cho phép bỏ qua mọi lỗi trong tương lai.
- **Gate trên mã mới là hàng rào ngăn nợ tăng thêm**, không thay thế kế hoạch xử lý backlog.
- **Mọi kết luận cần gắn với commit, phạm vi phân tích, phiên bản analyzer và cấu hình**, để có thể giải thích vì sao một finding được coi là mới hay cũ.

## 2. Hiểu baseline và các khái niệm liên quan

Baseline trong đánh giá chất lượng mã có thể được biểu diễn theo nhiều cách tùy công cụ. Trước khi cấu hình, hãy xác định chính xác sản phẩm đang dùng khái niệm nào.

### Baseline mã nguồn

Baseline mã nguồn là revision được chọn làm mốc so sánh, thường là commit SHA, tag phát hành hoặc nhánh tham chiếu. Các thay đổi sau mốc này được dùng để xác định phạm vi mã mới.

Ví dụ: nhóm chọn commit 9f2a... trên nhánh main làm mốc ban đầu. Một PR được so sánh với merge base của nhánh đích và commit hiện tại của PR.

### Baseline finding

Baseline finding là tập vấn đề đã được ghi nhận tại thời điểm bắt đầu áp dụng chính sách. Các finding trong tập này được phân loại là vấn đề tồn tại trước khi quy tắc “chặn vi phạm mới” có hiệu lực.

Tập finding nên có issue key hoặc fingerprint, rule ID, vị trí, severity, project/module, thời điểm phát hiện và trạng thái. Không chỉ lưu một con số tổng như “có 640 issue”, vì con số đó không đủ để đối chiếu khi issue di chuyển, đóng hoặc được phát hiện lại.

### New Code Definition

Định nghĩa mã mới (New Code Definition) xác định phạm vi được coi là mới trong một lần phân tích. Tùy công cụ, phạm vi có thể dựa trên:

- Diff của pull request so với target branch.
- Một nhánh tham chiếu.
- Một mốc phiên bản hoặc ngày bắt đầu.
- Một số ngày gần nhất.
- Một commit hoặc revision đã chọn.

Không có một định nghĩa phù hợp cho mọi hệ thống. Nhóm cần kiểm tra công cụ dùng cách nào cho PR, branch analysis và main branch, đồng thời bảo đảm baseline không thay đổi bất ngờ.

### Quality gate

Quality gate là tập điều kiện quyết định kết quả phân tích có đạt chính sách chất lượng hay không. Trong mô hình này, gate tập trung vào finding và metric mới, ví dụ:

- Không có finding mới ở mức nghiêm trọng theo chính sách.
- Không thêm lỗ hổng bảo mật mới đã được xác nhận.
- Coverage trên mã mới đạt ngưỡng.
- Duplication mới không vượt giới hạn.
- Phân tích hoàn tất và có đủ dữ liệu bắt buộc.

Gate cần phân biệt rõ kết quả phân tích hoàn tất nhưng không đạt với trạng thái phân tích chưa có kết luận.

### Baseline không phải suppression

Suppression là cách loại trừ hoặc đánh dấu một finding cụ thể theo cơ chế của công cụ. Baseline là mốc phân loại và so sánh. Nếu nhóm dùng suppression hàng loạt để làm dashboard sạch, lịch sử vấn đề có thể bị mất và lỗi mới trong cùng khu vực có thể không được phát hiện.

| Khái niệm | Trả lời câu hỏi | Vai trò |
|---|---|---|
| Baseline revision | So sánh với phiên bản nào? | Mốc source |
| Baseline finding set | Những issue nào đã tồn tại? | Mốc nợ cũ |
| New Code Definition | Phần nào được coi là mới? | Phạm vi thay đổi |
| Quality profile | Rule nào được chạy? | Tiêu chuẩn phân tích |
| Quality gate | Điều kiện nào phải đạt? | Quyết định merge |
| Suppression/exclusion | Finding hoặc file nào được loại khỏi phân tích? | Ngoại lệ có kiểm soát |

## 3. Kiểm kê codebase trước khi tạo baseline

Không nên tạo baseline ngay sau khi cài scanner mà chưa xác minh project và phạm vi. Nếu lần phân tích đầu tiên thiếu module, thiếu binary hoặc không nhập coverage, baseline sẽ ghi nhận một bức tranh không đầy đủ.

### Chuẩn bị lần phân tích đầu tiên

- Chọn commit ổn định trên nhánh chính.
- Xác nhận checkout đủ Git history cần thiết.
- Build đúng module và tạo binary/generated source nếu analyzer cần.
- Chạy test và tạo coverage report mới.
- Xác minh source/test paths và exclusions.
- Pin phiên bản scanner, analyzer, runtime và plugin.
- Chọn quality profile phù hợp với ngôn ngữ và dự án.
- Kiểm tra quyền upload, project mapping và server URL.
- Lưu source SHA, scanner version, profile revision và thời điểm phân tích.

### Xác minh độ bao phủ phân tích

Đọc summary của scanner và đối chiếu với repository:

- Số module được nhận diện.
- Số file source được phân tích.
- Số file bị bỏ qua và lý do.
- Số test file được nhận diện.
- Coverage report có được nhập không.
- Analyzer có hoàn tất không.
- Có cảnh báo thiếu SCM metadata, binary hoặc dependency graph không?

Nếu scanner chỉ phân tích một phần source, hãy sửa cấu hình trước khi chụp baseline. Một lần phân tích kỹ thuật thành công nhưng bỏ sót module vẫn không phải baseline đáng tin cậy.

## 4. Chụp và lưu baseline có thể truy vết

Sau khi phạm vi phân tích đã được xác minh, chạy một lần phân tích đầy đủ trên revision được chọn. Lưu snapshot hoặc export finding theo khả năng của nền tảng.

Thông tin baseline tối thiểu nên gồm:

| Trường | Nội dung |
|---|---|
| Baseline ID | Mã nhận diện snapshot |
| Project/repository | Dự án áp dụng |
| Source revision | Commit SHA hoặc tag được chọn |
| Branch | Nhánh được phân tích |
| Created at | Thời điểm chụp |
| Analyzer version | Phiên bản scanner/engine |
| Quality profile | Tên và revision profile |
| Scope | Module, source path, exclusions |
| Finding identity | Issue key/fingerprint |
| Rule and severity | Rule ID, mức độ |
| Location | File/module và vị trí |
| Status | Open, confirmed, accepted risk hoặc trạng thái tương ứng |
| Evidence reference | Analysis ID, report artifact hoặc link nội bộ |

Nếu nền tảng không hỗ trợ export đầy đủ, lưu các metadata có thể truy xuất và ghi rõ giới hạn. Không tạo file snapshot tự chế rồi coi đó là dữ liệu chính thức nếu công cụ không có cơ chế đối chiếu.

### Đóng băng mốc ban đầu

Sau khi được phê duyệt, baseline ban đầu nên được xem là một mốc lịch sử bất biến. Nếu cần thay đổi vì phát hiện phạm vi thiếu hoặc mapping sai, hãy tạo revision baseline mới với lý do, người phê duyệt và so sánh với mốc cũ. Không âm thầm ghi đè snapshot.

Có thể lưu một manifest minh họa trong repository:

~~~yaml
baseline:
  id: legacy-quality-baseline-2026-12
  project: order-service
  source_revision: 9f2a1c7
  branch: main
  analyzer_version: pinned-version
  quality_profile_revision: profile-r12
  scope:
    source: src/main
    tests: src/test
  created_at: 2026-12-13
  approved_by: quality-owners
~~~

Đây là cấu trúc minh họa do nhóm tự quản lý, không phải schema chuẩn của mọi nền tảng. Chỉ ghi metadata đã xác minh. Nếu công cụ có baseline ID hoặc export format chính thức, ưu tiên sử dụng cơ chế đó.

## 5. Chọn cách xác định mã mới

Đây là quyết định quan trọng nhất vì nó ảnh hưởng trực tiếp đến finding nào bị gate chặn.

### PR diff

Với PR, phạm vi mã mới thường dựa trên phần thay đổi so với target branch. Cách này phù hợp để phản hồi nhanh trước merge.

Cần bảo đảm:

- Target branch đúng.
- Có merge base hợp lệ.
- Source SHA là commit PR đang được kiểm tra.
- Scanner nhận PR key và metadata cần thiết.
- Git history đủ sâu.
- Rebase hoặc force push kích hoạt phân tích lại.

Một PR có thể sửa file cũ. Finding mới phát sinh trong phần code thay đổi vẫn phải được phát hiện theo semantics của công cụ. Không nên mặc định rằng mọi finding nằm trong file đã tồn tại đều là finding cũ.

### So sánh với nhánh tham chiếu

Một số công cụ so sánh feature branch với main hoặc một branch được chọn. Cần xác định khi nào branch được đồng bộ và cách công cụ xử lý commit đã merge. Nếu branch tham chiếu thay đổi, kết quả phân loại có thể thay đổi dù source branch không đổi.

### Mốc phiên bản hoặc thời gian

Một số nền tảng cho phép xác định mã mới từ phiên bản phát hành hoặc khoảng thời gian. Cách này hữu ích khi theo dõi tiến bộ trên main branch, nhưng cần ghi rõ kỳ đo và cách cập nhật mốc.

### Bảng chọn phạm vi

| Nhu cầu | Cách xác định thường phù hợp | Điểm cần kiểm tra |
|---|---|---|
| Chặn vi phạm trước khi merge | PR diff | Merge base, PR metadata, changed lines |
| Theo dõi feature branch dài hạn | Reference branch | Đồng bộ branch và baseline |
| Theo dõi cải tiến sau release | Version/tag baseline | Tag và quy tắc phát hành |
| Theo dõi thay đổi trong một kỳ | Date-based period | Mốc thời gian và múi giờ |
| Kiểm soát toàn bộ main branch | Baseline hoặc New Code Definition của project | Revision có được quản lý không |

Chọn một định nghĩa cho từng mục tiêu và ghi lại. Không so sánh số liệu giữa PR diff và date-based period như thể chúng có cùng mẫu số.

## 6. Xác định chính sách: chặn vi phạm mới, quản lý nợ cũ riêng

Sau khi baseline và phạm vi mã mới đã rõ, nhóm định nghĩa gate.

Một chính sách khởi đầu có thể gồm:

- Không cho phép finding mới thuộc nhóm blocker/critical theo taxonomy đã thống nhất.
- Không thêm finding bảo mật mới đã được xác nhận ở mức nghiêm trọng.
- Coverage của mã mới phải đạt mục tiêu của dự án nếu có report hợp lệ.
- Duplication mới không vượt ngưỡng đã thống nhất.
- Không cho phép phân tích incomplete được coi là passed.
- Backlog cũ được theo dõi bằng dashboard và kế hoạch riêng.

Các điều kiện cụ thể phải phù hợp với khả năng của analyzer và nền tảng. Không phải mọi công cụ đều phân loại severity giống nhau hoặc hỗ trợ gate trên từng metric mới.

### Tránh gate quá rộng

Nếu gate chặn mọi finding trong toàn project, baseline không giải quyết được vấn đề. Hãy kiểm tra gate thực sự áp dụng trên New Code hay Overall Code. Một số nền tảng hiển thị cả hai nhóm nhưng điều kiện gate có thể chỉ kiểm tra một nhóm.

### Tránh gate quá yếu

Nếu gate chỉ kiểm tra số lượng issue tổng, finding nghiêm trọng mới có thể bị che bởi số lượng finding cũ lớn. Gate nên có điều kiện riêng cho rủi ro mới, đồng thời giữ các kiểm tra build/test bắt buộc.

## 7. Thiết kế quality gate cho mã mới

Quality gate cần dễ giải thích và có thể kiểm chứng. Nên bắt đầu bằng một tập điều kiện nhỏ, có dữ liệu đáng tin cậy.

Ví dụ chính sách minh họa:

| Điều kiện | Mục tiêu ví dụ | Lý do |
|---|---:|---|
| Finding mới ở nhóm nghiêm trọng | 0 | Ngăn rủi ro lớn đi vào main |
| Vulnerability mới đã xác nhận ở mức cao | 0 | Bảo vệ luồng và dữ liệu |
| Coverage trên mã mới | Tối thiểu 80% | Khuyến khích test cho logic mới |
| Duplication trên mã mới | Tối đa 3% | Hạn chế sao chép logic |
| Analysis completeness | Completed | Không chấp nhận kết luận thiếu dữ liệu |

Các ngưỡng 80% và 3% chỉ là ví dụ để minh họa cách viết policy. Dự án cần chọn ngưỡng dựa trên ngôn ngữ, loại sản phẩm, cách đo, mức rủi ro và khả năng hiện tại. Một gate không nên đưa vào metric mà pipeline chưa thể tạo dữ liệu ổn định.

### Tách lỗi phân tích khỏi gate fail

Có ba kết quả:

- **Passed:** scanner và server hoàn tất, dữ liệu hợp lệ, mọi điều kiện gate đạt.
- **Failed:** phân tích hoàn tất nhưng một hoặc nhiều điều kiện chất lượng không đạt.
- **Incomplete/Unknown:** scanner, upload hoặc server processing chưa hoàn tất; dữ liệu thiếu hoặc không xác định.

Incomplete không được coi là passed. Tùy chính sách bảo vệ nhánh, required check có thể chặn merge cho đến khi có kết quả hợp lệ.

## 8. Áp dụng baseline trên nhánh chính và PR

Một quy trình triển khai thường có hai luồng.

### Lần đầu trên main

1. Checkout commit được chọn làm baseline.
2. Build và test đầy đủ.
3. Chạy analyzer với profile đã thống nhất.
4. Xác minh phạm vi và báo cáo.
5. Lưu snapshot finding và metadata.
6. Phê duyệt baseline.
7. Cấu hình New Code Definition hoặc baseline reference.
8. Bật quality gate ở chế độ quan sát nếu nền tảng hỗ trợ.
9. Xác nhận dashboard phân loại đúng finding cũ.

### Mỗi PR tiếp theo

1. Checkout đúng source commit và target branch.
2. Xác minh merge base và PR metadata.
3. Chạy build/test và tạo report mới.
4. Chạy analyzer với cùng profile/version đã pin.
5. So sánh finding với baseline theo semantics của công cụ.
6. Hiển thị finding mới trên diff.
7. Đánh giá gate cho mã mới.
8. Nếu fail, developer sửa hoặc gửi yêu cầu ngoại lệ có căn cứ.
9. Sau khi merge, cập nhật trạng thái phân tích của main branch.

### Rebase và cập nhật target

Khi PR được rebase hoặc target branch nhận commit mới, cần chạy phân tích lại. Kết quả cũ có thể không còn phản ánh diff mới. Không giữ trạng thái gate pass của commit trước nếu source SHA đã thay đổi.

## 9. Không miễn trừ lỗi mới chỉ vì file đã cũ

Đây là một lỗi triển khai phổ biến. Nhóm tạo baseline cho codebase cũ rồi loại trừ toàn bộ file cũ khỏi phân tích. Cách này có thể che finding mới được đưa vào chính file đó.

Cần phân biệt:

- File tồn tại trước baseline.
- Dòng code không thay đổi.
- Dòng code được sửa trong PR.
- Finding đã tồn tại trước baseline.
- Finding mới phát sinh từ thay đổi.

Một file cũ có thể chứa code mới được thêm. Một phương thức cũ có thể được sửa và tạo ra lỗi mới. Ngược lại, một finding cũ có thể vẫn còn trong file đã chỉnh sửa nhưng không phát sinh từ phần thay đổi. Cách công cụ phân loại những trường hợp này khác nhau; hãy kiểm tra tài liệu và thử nghiệm trên PR đại diện.

### Chính sách khi sửa file cũ

Có thể áp dụng nguyên tắc:

- Finding mới trên diff: phải xử lý trước merge theo gate.
- Finding cũ ngoài diff: tiếp tục theo backlog.
- Finding cũ nằm gần hoặc trong vùng thay đổi: review để xác định có bị làm xấu hơn hoặc mở rộng phạm vi ảnh hưởng không.
- Finding đã được sửa nhưng xuất hiện lại: coi là regression/reopened hoặc liên kết với issue cũ.
- File bị loại khỏi scope: yêu cầu lý do và phê duyệt riêng.

Không chỉ dựa vào file timestamp hoặc file path để quyết định issue cũ/mới.

## 10. Quản lý backlog cũ sau khi bật gate

Baseline không làm backlog biến mất. Nó chỉ cho phép nhóm quản lý nợ cũ riêng trong khi chặn nợ mới.

Backlog nên được phân loại theo:

- Severity và loại rủi ro.
- Tuổi finding.
- Module/component.
- Owner/team.
- Exposure trong production.
- Chi phí và rủi ro sửa.
- Finding có liên quan đến code path đang thay đổi.
- Tình trạng false positive hoặc accepted risk.

Có thể dùng các nhóm ưu tiên:

1. Sửa ngay: vấn đề nghiêm trọng hoặc có khả năng ảnh hưởng release.
2. Sửa trong PR hiện tại: finding cũ nằm trong vùng code đang chỉnh và có thể khắc phục an toàn.
3. Đưa vào sprint: vấn đề có tác động đáng kể nhưng cần kế hoạch.
4. Theo dõi có thời hạn: rủi ro được chấp nhận có chủ đích.
5. Đóng có bằng chứng: false positive hoặc không còn áp dụng.

### Mục tiêu giảm backlog

Ví dụ, nhóm đặt mục tiêu giảm finding mức cao quá hạn của module thanh toán từ 24 xuống 12 trong bốn sprint, trong khi không thêm finding nghiêm trọng mới. Mục tiêu cần có owner, deadline và nguồn dữ liệu. Không đặt mục tiêu chỉ dựa trên số issue tổng vì có thể bị làm đẹp bằng exclusions hoặc đổi trạng thái.

## 11. Xử lý false positive, accepted risk và ngoại lệ gate

Một baseline lớn thường chứa finding cần xác minh. Tuy nhiên, không nên dùng baseline để ngầm chấp nhận mọi issue.

### False positive

Chỉ đánh dấu false positive khi có bằng chứng rule không áp dụng hoặc analyzer hiểu sai code path. Ghi lý do, người xác nhận và issue identity. Nếu công cụ hỗ trợ suppression có phạm vi, dùng phạm vi nhỏ nhất và kiểm tra việc suppression có ảnh hưởng finding mới hay không.

### Accepted risk

Một finding có thể được chấp nhận tạm thời vì chi phí sửa cao hoặc cần thay đổi kiến trúc. Việc chấp nhận cần:

- Mô tả rủi ro và tác động.
- Phạm vi code/project.
- Người có thẩm quyền phê duyệt.
- Biện pháp giảm thiểu nếu có.
- Ngày hết hạn hoặc ngày xem xét lại.
- Điều kiện khiến ngoại lệ bị thu hồi.

### Ngoại lệ gate

Nếu cần cho một PR đi qua gate trong trường hợp đặc biệt, hãy yêu cầu quy trình phê duyệt có audit. Không chỉnh ngưỡng toàn cục để giải quyết một PR đơn lẻ. Ngoại lệ phải gắn với finding hoặc PR cụ thể, có thời hạn và được ghi nhận.

Không chấp nhận ngoại lệ cho finding nghiêm trọng chỉ vì baseline ban đầu có nhiều issue. Baseline không làm giảm rủi ro của một lỗ hổng mới.

## 12. Theo dõi thay đổi baseline và tránh baseline drift

Baseline có thể bị thay đổi do project migration, đổi scanner, đổi profile hoặc thay phạm vi source. Nếu không kiểm soát, nhóm có thể mất khả năng so sánh theo thời gian.

### Khi nào cần tạo baseline revision mới?

- Project được chia/tách hoặc module được di chuyển.
- Analyzer thay đổi cách tạo issue identity.
- Profile được thay đổi lớn và cần tái đánh giá backlog.
- Baseline cũ bị phát hiện thiếu module hoặc sai phạm vi.
- Main branch hoặc release strategy thay đổi làm mốc hiện tại không còn phù hợp.
- Nền tảng được migration và cần ánh xạ lại issue.

### Quy trình thay baseline

1. Ghi lý do và phạm vi thay đổi.
2. Chụp baseline cũ hoặc export dữ liệu trước thay đổi.
3. Chạy phân tích mới trên commit cố định.
4. So sánh finding cũ/mới, issue identity và metric.
5. Phân loại issue được giữ, đóng, hợp nhất hoặc phát hiện mới.
6. Review bởi owner chất lượng và nhóm dự án.
7. Phê duyệt revision mới.
8. Lưu ngày hiệu lực và mapping từ baseline cũ.
9. Theo dõi gate sau khi chuyển đổi.

Không cập nhật baseline chỉ để giảm số finding mới hoặc làm gate pass. Nếu công cụ tự cập nhật mốc theo thời gian, hãy ghi nhận quy tắc và kiểm tra dashboard thể hiện kỳ đo chính xác.

## 13. Đảm bảo analyzer và cấu hình ổn định

Kết quả baseline và gate phụ thuộc vào rule, analyzer và phạm vi. Nếu những yếu tố này thay đổi, finding có thể tăng/giảm dù source không đổi.

Cần quản lý:

- Scanner/analyzer version.
- Quality profile revision.
- Rule activation và severity mapping.
- Source/test scope và exclusions.
- Compiler/JDK và build metadata.
- Coverage report format và path.
- PR/base branch metadata.
- Baseline ID và New Code Definition.
- Server edition hoặc tính năng có ảnh hưởng đến phân tích nếu liên quan.

Khi nâng cấp analyzer hoặc bật rule mới, hãy chạy thử trên cùng commit trước/sau. Ghi nhận finding mới do khả năng phát hiện được cải thiện, thay vì kết luận developer vừa đưa thêm lỗi vào codebase.

Nếu công cụ không thể giữ profile/version bất biến, hãy lưu snapshot hoặc metadata theo khả năng hỗ trợ và ghi rõ giới hạn. Không giả định một dashboard có cùng tên profile nghĩa là nội dung profile chưa thay đổi.

## 14. Ví dụ thực hành: áp baseline cho dịch vụ Java cũ

Giả sử dịch vụ order-service dùng Java và Gradle. Lần phân tích đầu tiên trên main phát hiện:

- 42 finding mức cao/trung bình.
- 130 finding mức thấp.
- Coverage tổng thể 54%.
- Duplication 7%.
- 18 phương thức vượt ngưỡng complexity nội bộ.

Đây là số liệu giả định để minh họa. Nhóm quyết định tạo baseline tại commit 9f2a1c7 và chặn vi phạm mới trên PR.

### Bước A: chuẩn bị baseline

1. Pin Gradle wrapper, JDK và analyzer plugin.
2. Chạy test trên commit 9f2a1c7.
3. Tạo JaCoCo XML report mới.
4. Chạy scanner trên toàn bộ module được chọn.
5. Xác nhận source/test scope và exclusions.
6. Lưu analysis ID, commit SHA, profile revision và danh sách finding.
7. Review snapshot cùng quality owner.
8. Cấu hình baseline/New Code Definition theo khả năng của nền tảng.

### Bước B: định nghĩa gate

Policy thử nghiệm:

- Không có finding mới ở nhóm blocker/critical.
- Không có vulnerability mới đã xác nhận ở mức cao.
- Coverage trên mã mới tối thiểu 80%.
- Duplication mã mới không vượt 3%.
- Phân tích phải hoàn tất và report cần thiết phải được nhập.

Ngưỡng 80% và 3% là ví dụ. Nhóm phải kiểm tra cách nền tảng tính coverage/duplication và hiệu chỉnh theo đặc điểm dự án.

### Bước C: kiểm tra một PR

PR 245 thêm 120 dòng logic xử lý trạng thái đơn hàng. Analyzer trả kết quả:

| Kết quả | Giá trị | Diễn giải |
|---|---:|---|
| Finding cũ còn mở | 172 | Thuộc baseline/backlog |
| Finding mới nghiêm trọng | 0 | Đạt điều kiện này |
| Finding mới mức thấp | 1 | Cần xem policy có chặn hay cảnh báo |
| Coverage mã mới | 84% | Đạt mục tiêu minh họa |
| Duplication mã mới | 1,2% | Đạt mục tiêu minh họa |
| Analysis completeness | Completed | Có thể đánh giá gate |

Nếu policy chỉ chặn finding nghiêm trọng và các metric đạt, PR có thể qua gate dù backlog cũ còn 172 finding. Finding mức thấp vẫn cần được ghi nhận và xử lý theo quy tắc review của nhóm.

### Bước D: kiểm tra PR có vi phạm mới

PR 246 sửa một file cũ và thêm nhánh xử lý null. Analyzer phát hiện một null dereference mới trên phần code thay đổi. Dù file nằm trong repository trước baseline, finding này phải được xem là mới theo định nghĩa PR diff của công cụ. Gate thất bại và yêu cầu sửa hoặc ngoại lệ có phê duyệt.

Điểm cần kiểm tra là công cụ có thực sự phân loại theo changed code hay chỉ phân loại theo file. Nếu nó không hỗ trợ semantics cần thiết, nhóm phải điều chỉnh tích hợp hoặc dùng một kiểm tra bổ sung. Không tự suy luận trạng thái chỉ từ tên file.

### Bước E: xử lý backlog

Nhóm giao 42 finding mức cao/trung bình cho các module owner, ưu tiên theo exposure và severity. Các finding mức thấp được phân loại theo tuổi và chi phí. Hàng sprint, dashboard báo cáo số đã sửa, số accepted risk, false positive và issue reopened.

Sau một tháng, nhóm đánh giá baseline vẫn giữ vai trò mốc lịch sử; backlog giảm do finding được sửa có xác nhận. Không thay baseline để tạo ra con số giảm giả.

## 15. Ví dụ pipeline khái niệm

Một pipeline có thể chia thành các bước như sau:

~~~yaml
jobs:
  quality:
    steps:
      - name: Checkout source and target history
        uses: checkout-action

      - name: Build and test
        run: ./gradlew test jacocoTestReport

      - name: Run analysis
        env:
          ANALYSIS_TOKEN: injected-from-ci-secret-store
        run: ./gradlew qualityScan

      - name: Verify analysis result
        run: ./scripts/verify-analysis-result

      - name: Publish reports
        uses: artifact-upload-action
        with:
          path: |
            build/reports/tests/
            build/reports/jacoco/
            build/reports/analysis/
~~~

Đây là ví dụ cấu trúc, không phải pipeline chạy nguyên trạng cho mọi CI provider. Cần thay action, task, secret reference và lệnh kiểm tra bằng cơ chế thực tế. Scanner cần nhận đúng PR metadata, source/base commit và baseline theo sản phẩm. Token phải được lưu trong secret store; không commit giá trị bí mật.

Bước verify nên kiểm tra:

- Scanner có hoàn tất không?
- Báo cáo có được server nhận không?
- Commit SHA và PR key có khớp không?
- Baseline/New Code Definition có đúng không?
- Các report bắt buộc có tồn tại và thuộc run hiện tại không?
- Quality gate đã có kết quả cuối chưa?

Không coi exit code của lệnh upload là bằng chứng duy nhất rằng gate đã được đánh giá. Một số scanner upload thành công rồi server mới xử lý bất đồng bộ.

## 16. Kiểm thử tính đúng đắn của baseline và gate

Trước khi bật gate bắt buộc cho toàn tổ chức, tạo các trường hợp thử nghiệm có kết quả dự kiến.

| Trường hợp thử | Kết quả mong đợi |
|---|---|
| Commit không thay đổi code và không có finding mới | Không phát sinh finding mới |
| PR thêm một lỗi nghiêm trọng có thể tái hiện | Gate fail |
| PR thêm finding thấp không thuộc điều kiện chặn | Gate theo policy; finding vẫn được báo |
| PR sửa finding cũ và analyzer xác nhận đã hết | Backlog giảm sau khi trạng thái được cập nhật |
| PR thêm lỗi mới trong file cũ | Gate nhận diện là finding mới nếu nằm trong phạm vi new code |
| PR thay đổi file bị exclude | Phạm vi bị cảnh báo/được review; không âm thầm coi là đã phân tích |
| Scanner thiếu coverage report | Analysis incomplete hoặc điều kiện dữ liệu fail; không dùng coverage bằng 0 như số liệu thật |
| Token thiếu quyền upload | Analysis incomplete/failed; không gate pass |
| Analyzer/profile version thay đổi | Có kiểm tra tác động và metadata revision |
| Finding cũ xuất hiện lại sau khi sửa | Reopened/regression hoặc finding mới được liên kết |

### Kiểm tra false pass

Tạo một thay đổi thử nghiệm chứa vi phạm chắc chắn được rule bắt. Xác nhận scanner phát hiện và gate chặn. Sau đó thử tình huống cố ý làm report thiếu hoặc scanner không upload được; xác nhận trạng thái không chuyển thành pass.

### Kiểm tra false fail

Tạo PR chỉ sửa code không liên quan và không thêm finding. Xác nhận baseline không khiến toàn bộ backlog cũ chặn PR. Nếu gate fail vì finding cũ, kiểm tra điều kiện gate có đang áp dụng nhầm lên Overall Code hay không.

Chỉ bật branch protection bắt buộc sau khi đã xác nhận cả hai hướng: lỗi mới bị chặn và nợ cũ không làm mọi PR thất bại ngoài chính sách.

## 17. Lộ trình triển khai theo giai đoạn

### Giai đoạn 1: quan sát và chuẩn hóa dữ liệu

- Chọn project đại diện.
- Pin analyzer/profile và xác minh phạm vi.
- Chạy baseline ban đầu.
- Phân loại finding và xác định backlog owner.
- Theo dõi kết quả mà chưa chặn merge nếu dữ liệu còn cần hiệu chỉnh.

### Giai đoạn 2: áp dụng gate trên mã mới

- Xác định New Code Definition cho PR/main.
- Bật điều kiện chặn finding nghiêm trọng mới.
- Bổ sung coverage/duplication khi report ổn định.
- Thử nghiệm với một vài repository hoặc nhóm.
- Đo false positive, false fail và thời gian pipeline.

### Giai đoạn 3: mở rộng và quản trị ngoại lệ

- Chuẩn hóa profile/gate theo ngôn ngữ.
- Dùng CODEOWNERS hoặc quy trình phê duyệt cho thay đổi policy.
- Thiết lập exception expiry và audit.
- Bảo đảm runner, scanner và server có khả năng đáp ứng.
- Mở rộng dần branch protection.

### Giai đoạn 4: giảm backlog cũ

- Ưu tiên theo rủi ro, tuổi và exposure.
- Đưa mục tiêu backlog vào sprint.
- Theo dõi fix lead time và recurrence.
- Đánh giá lại false positive và exclusions.
- Chỉ tạo baseline revision mới khi có lý do kỹ thuật rõ ràng.

Không cần đợi backlog về 0 mới chặn vi phạm mới. Hai luồng có thể diễn ra song song: gate bảo vệ thay đổi hiện tại, kế hoạch kỹ thuật xử lý vấn đề đã tích lũy.

## 18. Các lỗi triển khai thường gặp

### Chụp baseline khi scanner chưa phân tích đủ

Hậu quả: finding bị bỏ sót được xem là vấn đề mới ở những lần chạy sau, hoặc metric ban đầu không đại diện project. Khắc phục bằng cách xác minh source scope, report và analyzer completeness trước khi phê duyệt.

### Gate vẫn áp dụng cho toàn bộ code

Hậu quả: PR mới bị chặn bởi hàng trăm issue cũ. Kiểm tra gate condition, New Code Definition và dashboard New Code/Overall Code.

### Loại trừ toàn bộ file cũ

Hậu quả: lỗi mới trong file đã tồn tại không bị phát hiện. Dùng semantics theo changed code hoặc cơ chế tương đương, kiểm thử bằng PR thêm lỗi vào file cũ.

### Baseline bị cập nhật để làm giảm số issue

Hậu quả: mất lịch sử và không thể chứng minh backlog đã được xử lý. Bảo vệ baseline revision, yêu cầu phê duyệt và lưu snapshot cũ.

### Thay profile cùng lúc với baseline

Hậu quả: không biết finding thay đổi do source, rule hay baseline. Tách thay đổi hoặc chạy so sánh trên cùng commit.

### Coi dữ liệu thiếu là zero

Hậu quả: coverage hoặc finding trông tốt giả tạo. Phân biệt report missing, analysis incomplete và kết quả hợp lệ bằng 0.

### Dùng suppression hàng loạt thay cho quản lý nợ

Hậu quả: finding mới có thể bị che và không còn truy vết. Chỉ dùng suppression có lý do, phạm vi hẹp và thời hạn.

### Không kiểm tra rebase và branch metadata

Hậu quả: PR gate đánh giá diff cũ hoặc phân loại nhầm finding. Fetch đủ history và chạy lại khi source/target SHA thay đổi.

## 19. Theo dõi hiệu quả sau khi bật gate

Sau khi triển khai, nhóm cần xem cả hiệu quả ngăn nợ mới và tốc độ xử lý nợ cũ.

Các chỉ số nên theo dõi:

| Chỉ số | Câu hỏi cần trả lời |
|---|---|
| New issues per PR | Mỗi thay đổi đưa thêm bao nhiêu vấn đề? |
| New critical issues | Có vi phạm nghiêm trọng mới lọt qua không? |
| Gate pass/fail rate | Policy có phù hợp hay đang tạo quá nhiều false fail? |
| Analysis incomplete rate | Pipeline có ổn định và đủ dữ liệu không? |
| Backlog count by severity | Nợ cũ đang giảm ở nhóm rủi ro nào? |
| Backlog age | Finding cũ có bị bỏ quên không? |
| Resolved issues | Bao nhiêu finding được sửa và xác nhận? |
| Reopened issues | Bản sửa có bền vững không? |
| New-code coverage | Logic mới có được test bảo vệ không? |
| New-code duplication | Thay đổi có thêm đoạn trùng lặp không? |
| Exception count/age | Ngoại lệ có tăng hoặc quá hạn không? |

Nên xem xu hướng theo nhiều kỳ và giữ nguyên định nghĩa metric. Khi profile, baseline hoặc analyzer thay đổi, đánh dấu mốc trên dashboard để không diễn giải sai xu hướng.

Không dùng tỷ lệ gate pass làm KPI duy nhất. Gate pass cao có thể do nhóm viết code tốt, nhưng cũng có thể do rule yếu, scope thiếu hoặc baseline bị thay đổi không đúng cách. Cần kiểm tra chất lượng dữ liệu và các trường hợp test gate.

## 20. Checklist áp baseline rồi chặn vi phạm mới

- [ ] Đã xác định mục tiêu: bảo vệ mã mới trong khi quản lý backlog cũ.
- [ ] Đã pin scanner/analyzer version và quality profile.
- [ ] Đã xác minh toàn bộ source/test scope, exclusions và report.
- [ ] Baseline được chụp trên commit SHA cụ thể và analysis hoàn tất.
- [ ] Snapshot finding có issue identity, rule, severity, location và trạng thái.
- [ ] Baseline có owner, ngày tạo, phê duyệt và metadata cấu hình.
- [ ] New Code Definition được chọn và ghi rõ cho PR/main branch.
- [ ] Đã kiểm tra cách công cụ phân loại finding trên file cũ được sửa.
- [ ] Quality gate áp dụng đúng phạm vi mã mới.
- [ ] Gate có điều kiện rõ cho finding nghiêm trọng và metric mới.
- [ ] Analysis incomplete không thể bị coi là passed.
- [ ] Backlog cũ có owner, ưu tiên và mục tiêu xử lý riêng.
- [ ] False positive, accepted risk và exception có lý do, người duyệt và expiry.
- [ ] Baseline revision được bảo vệ và chỉ thay đổi theo quy trình.
- [ ] Đã thử false pass, false fail, missing report và PR rebase.
- [ ] Đã kiểm tra finding mới trong file cũ vẫn bị phát hiện.
- [ ] Có dashboard theo dõi new issues, backlog, resolved và reopened.
- [ ] Có lộ trình rollout, rollback và theo dõi sau khi bật branch protection.

Áp dụng đường cơ sở cho mã cũ rồi chặn vi phạm mới giúp nhóm kiểm soát chất lượng theo từng thay đổi mà không phải giải quyết toàn bộ nợ kỹ thuật trước. Thành công phụ thuộc vào baseline có thể truy vết, định nghĩa mã mới chính xác, gate chỉ áp dụng đúng phạm vi và dữ liệu phân tích đầy đủ. Khi backlog cũ được quản lý bằng kế hoạch riêng, ngoại lệ có thời hạn và baseline chỉ thay đổi qua quy trình phê duyệt, nhóm vừa ngăn chất lượng suy giảm vừa cải thiện codebase dựa trên bằng chứng.
