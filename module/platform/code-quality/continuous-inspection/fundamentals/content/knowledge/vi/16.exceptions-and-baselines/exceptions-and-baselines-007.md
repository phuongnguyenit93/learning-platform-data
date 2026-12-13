# Quản lý đường cơ sở cùng thay đổi mã và cấu hình

Continuous Inspection so sánh kết quả phân tích với một mốc tham chiếu để xác định chất lượng hiện tại, vấn đề mới phát sinh và mức tiến bộ theo thời gian. Mốc tham chiếu đó thường được gọi là **baseline** (đường cơ sở). Baseline chỉ có ý nghĩa khi nhóm biết nó đại diện cho phiên bản mã nào, được phân tích bằng cấu hình nào và những ngoại lệ nào đang có hiệu lực.

Nếu mã nguồn thay đổi nhưng baseline hoặc cấu hình phân tích bị thay đổi không kiểm soát, kết quả có thể trông tốt hơn hoặc xấu hơn dù chất lượng thực tế không đổi. Vì vậy, baseline cần được quản lý cùng commit, nhánh, rule, Quality Profile, Quality Gate, scanner settings và các báo cáo đầu vào có liên quan.

Bài học này giải thích cách giữ baseline có thể truy nguyên và tái lập, cách cập nhật nó khi mã hoặc cấu hình thay đổi, và cách quản lý ngoại lệ để không làm mất độ tin cậy của kết quả inspection.

## 1. Baseline là gì và dùng để làm gì?

Baseline là trạng thái tham chiếu được chọn để so sánh kết quả phân tích. Tùy công cụ và mục tiêu, baseline có thể là:

- Một commit hoặc lần phân tích cụ thể.
- Phiên bản phát hành trước.
- Một nhánh tham chiếu như main.
- Một mốc thời gian hoặc kỳ mã mới.
- Một snapshot kết quả phân tích đã được nhóm chấp nhận.

Baseline giúp trả lời những câu hỏi như:

- Vấn đề nào đã tồn tại trước thay đổi hiện tại?
- Finding nào mới xuất hiện trong pull request hoặc kỳ mã mới?
- Coverage, duplication và complexity đã thay đổi thế nào so với mốc trước?
- Một ngoại lệ đã được áp dụng từ khi nào và cho phạm vi nào?
- Kết quả hiện tại có thể so sánh công bằng với lần phân tích trước không?

Baseline không phải là lời khẳng định rằng mã tại mốc đó hoàn toàn tốt. Nó chỉ là điểm tham chiếu được chọn để theo dõi thay đổi. Một baseline có thể chứa nợ kỹ thuật cũ; mục tiêu của việc đặt baseline thường là ngăn vấn đề mới tích lũy trong khi nhóm xử lý phần tồn đọng theo kế hoạch.

### Phân biệt các loại mốc tham chiếu

| Loại mốc | Dùng để làm gì? | Ví dụ |
|---|---|---|
| Source baseline | Xác định phiên bản mã làm điểm so sánh | Commit SHA của main tại thời điểm phát hành |
| New Code baseline | Xác định thay đổi nào được xem là mã mới | Previous version, specific analysis, number of days hoặc reference branch |
| Analysis baseline | Lưu kết quả phân tích đã được chấp nhận để đối chiếu | Snapshot của lần phân tích đã xác minh |
| Policy baseline | Xác định bộ quy tắc và ngưỡng đang áp dụng | Phiên bản Quality Profile và Quality Gate |
| Exception baseline | Ghi nhận ngoại lệ đã được phê duyệt tại một thời điểm | Danh sách finding được miễn có thời hạn |

Tên gọi và cách lưu các mốc này tùy sản phẩm. Một nền tảng có thể quản lý baseline trên máy chủ; nền tảng khác dựa vào SCM, file cấu hình trong repository hoặc metadata của pipeline. Nhóm cần xác định rõ công cụ đang dùng lưu loại mốc nào ở đâu.

## 2. Baseline cần gắn với đúng phiên bản mã

Một kết quả phân tích chỉ có thể truy nguyên khi gắn với phiên bản mã đã được kiểm tra. Tối thiểu, nhóm nên lưu:

- Repository và tên dự án.
- Branch hoặc pull request.
- Commit SHA của mã được phân tích.
- Commit hoặc nhánh tham chiếu dùng làm baseline.
- Thời điểm phân tích và pipeline run ID.
- Phiên bản scanner và plugin liên quan.
- Phiên bản rule set hoặc Quality Profile.
- Cấu hình Quality Gate và phạm vi mã mới.
- Các báo cáo đầu vào như test report và coverage report.

Không nên dùng riêng tên nhánh hoặc số phiên bản hiển thị làm định danh đầy đủ. Nhánh có thể di chuyển tới commit mới; một phiên bản ứng dụng có thể được build từ nhiều commit hoặc cấu hình khác nhau. Commit SHA giúp xác định chính xác snapshot mã đã được kiểm tra.

### Ví dụ bản ghi phân tích

| Thuộc tính | Giá trị minh họa |
|---|---|
| Repository | order-service |
| Branch | main |
| Analyzed commit | `a1b2c3d` |
| Reference commit | `9f8e7d6` |
| Scanner | Phiên bản đã pin trong pipeline |
| Quality Profile | `java-backend-v3` |
| Quality Gate | `default-new-code-gate-v2` |
| Exclusions | File generated được liệt kê trong cấu hình |
| Test report | Artifact của cùng commit |
| Coverage report | Artifact của cùng lần chạy test |
| Pipeline run | ID của lần CI tương ứng |

Các giá trị trên chỉ minh họa cấu trúc thông tin. Khi điều tra finding hoặc so sánh metrics, phải mở đúng kết quả phân tích gắn với commit và cấu hình tương ứng.

## 3. Mã nguồn và cấu hình phân tích là một phần của baseline

Nếu cùng một commit được phân tích bằng hai bộ rule hoặc hai cấu hình exclusion khác nhau, kết quả có thể khác nhau. Do đó, không thể coi commit SHA là thông tin duy nhất cần lưu.

Các thành phần cấu hình ảnh hưởng trực tiếp tới kết quả gồm:

| Thành phần | Vì sao cần quản lý cùng baseline? |
|---|---|
| Scanner và plugin version | Thuật toán, parser hoặc rule có thể thay đổi giữa các phiên bản |
| Quality Profile / rules | Bật, tắt hoặc đổi tham số rule có thể làm số finding thay đổi |
| Quality Gate | Thay đổi metric, operator hoặc threshold làm trạng thái đạt/trượt thay đổi |
| Scope và New Code Definition | Baseline, reference branch hoặc kỳ thời gian quyết định tập mã được đo |
| Exclusions / inclusions | File bị loại hoặc được đưa vào làm thay đổi mẫu số và finding |
| Encoding, source level, build settings | Parser có thể hiểu mã khác nhau hoặc bỏ sót thành phần |
| Test và coverage configuration | Báo cáo coverage thay đổi nếu test suite hoặc cách đo thay đổi |
| Environment và dependency | Build hoặc phân tích có thể khác khi toolchain và dependency khác |

Nên lưu cấu hình có thể quản lý phiên bản trong repository hoặc trong hệ thống cấu hình được kiểm soát. Nếu một phần cấu hình được quản lý tập trung trên dịch vụ phân tích, cần ghi lại phiên bản, lịch sử thay đổi hoặc snapshot tương ứng theo khả năng của sản phẩm.

### Ví dụ cấu hình được quản lý trong repository

~~~text
repository/
├── src/
├── tests/
├── scripts/
│   └── run-inspection.sh
├── quality/
│   ├── scanner.properties
│   ├── exclusions.txt
│   └── quality-policy.yml
├── .tool-versions
└── dependency-lockfile
~~~

Đây là cách tổ chức minh họa, không phải cấu trúc bắt buộc. Điều quan trọng là người review có thể xác định cấu hình nào đã tạo ra kết quả phân tích và xem được thay đổi cấu hình trong cùng pull request.

## 4. Cập nhật baseline khi mã nguồn thay đổi

Baseline không nên tự dịch chuyển chỉ vì có một lần phân tích mới. Nếu mốc tham chiếu thay đổi sau mỗi lần chạy mà không có quy tắc, nhóm sẽ mất khả năng nhận biết vấn đề mới so với trạng thái đã chấp nhận.

Một quy trình cập nhật baseline có kiểm soát:

1. Xác định lý do cần cập nhật: phát hành phiên bản mới, thay đổi nhánh chuẩn, hoàn tất đợt dọn nợ kỹ thuật hoặc thay đổi chính sách đo.
2. Chọn commit hoặc lần phân tích đại diện cho mốc mới.
3. Xác minh build, test, scanner và báo cáo đầu vào đều tương ứng với cùng snapshot mã.
4. Kiểm tra finding và metrics trước khi chấp nhận mốc.
5. Ghi lại mốc cũ, mốc mới, lý do, người phê duyệt và thời điểm hiệu lực.
6. Cập nhật cấu hình hoặc baseline trong công cụ theo đúng cơ chế của sản phẩm.
7. Chạy phân tích lại và xác nhận phạm vi mã mới được tính như dự kiến.
8. Thông báo thay đổi cho những người dùng báo cáo hoặc gate liên quan.

Không nên cập nhật baseline chỉ để làm biến mất finding hoặc khiến Quality Gate chuyển sang Passed. Nếu vấn đề vẫn tồn tại, nó phải tiếp tục được theo dõi trong backlog, risk register hoặc workflow phù hợp.

### Ví dụ sau một đợt phát hành

Dự án phát hành phiên bản 2.8 từ commit `abc1234`. Nhóm chọn phiên bản 2.8 làm baseline cho kỳ phát triển tiếp theo.

- Các finding đã tồn tại tại mốc phát hành được xem là nợ cũ.
- Các finding phát sinh từ thay đổi sau mốc đó được xem xét như vấn đề mới theo định nghĩa của công cụ.
- Quality Gate cho mã mới ngăn pull request bổ sung thêm vấn đề nghiêm trọng.
- Backlog tiếp tục theo dõi nợ cũ, kể cả khi chúng không còn thuộc phạm vi new code.

Nhóm cần lưu mốc phát hành và commit tương ứng để lần phân tích sau không phải suy đoán baseline dựa trên tên version.

## 5. Cập nhật baseline khi cấu hình phân tích thay đổi

Thay đổi cấu hình có thể làm kết quả khác đi dù mã nguồn không đổi. Ví dụ:

- Bật thêm rule mới khiến scanner tìm thấy finding trước đây chưa được báo.
- Tắt một rule khiến số finding giảm.
- Nâng scanner version làm parser hoặc thuật toán phát hiện thay đổi.
- Thay đổi exclusion khiến mẫu số coverage hoặc duplication khác.
- Đổi reference branch khiến phạm vi mã mới thay đổi.
- Sửa Quality Gate threshold làm trạng thái gate thay đổi dù metric giữ nguyên.

Khi cấu hình thay đổi, nhóm cần phân biệt **thay đổi kết quả do mã** với **thay đổi kết quả do phép đo hoặc chính sách**.

Một quy trình phù hợp:

1. Ghi rõ cấu hình nào sẽ thay đổi và lý do.
2. Chạy thử cấu hình mới trên một commit đại diện.
3. So sánh findings và metrics trước/sau trên cùng commit nếu có thể.
4. Phân loại chênh lệch: finding mới do rule, finding biến mất do rule/exclusion, metric thay đổi do scope hoặc do mã.
5. Review tác động tới Quality Gate và ngoại lệ hiện có.
6. Phê duyệt và đưa cấu hình mới vào quản lý phiên bản.
7. Lưu phiên bản cấu hình cũ và thời điểm chuyển đổi để có thể giải thích báo cáo lịch sử.

Không nên gộp một thay đổi lớn về mã, scanner, profile, exclusion và baseline vào cùng một thay đổi nếu không cần thiết. Khi nhiều yếu tố đổi cùng lúc, rất khó xác định nguyên nhân khiến kết quả biến động.

## 6. Quản lý New Code Definition và reference branch

New Code Definition xác định phần mã được xem là mới. Các cách phổ biến có thể gồm:

- **Previous version:** so sánh với phiên bản phát hành trước.
- **Specific analysis:** so sánh với một lần phân tích đã chọn.
- **Number of days:** xác định mã mới trong một khoảng thời gian.
- **Reference branch:** so sánh với một nhánh tham chiếu.

Lựa chọn phải phù hợp cách phát triển và phát hành. Dự án có chu kỳ release rõ có thể dùng previous version; nhóm phát triển liên tục có thể dùng reference branch hoặc khoảng thời gian; một đợt cải thiện lớn có thể cần specific analysis làm mốc.

Cần quản lý các thông tin:

- Tên reference branch và quy tắc cập nhật nhánh đó.
- Commit hoặc analysis ID được dùng làm mốc.
- Thời điểm baseline có hiệu lực.
- Nhánh nào dùng cấu hình riêng.
- Cách xử lý khi nhánh tham chiếu bị đổi tên, xóa hoặc không cập nhật.
- Người có quyền thay đổi New Code Definition.

Nếu reference branch thay đổi, phạm vi mã mới của nhánh đang phân tích có thể thay đổi. Hãy ghi nhận điều đó và không diễn giải biến động metrics như thể nó chỉ đến từ mã nguồn.

## 7. Ngoại lệ là gì và khác baseline thế nào?

Ngoại lệ (exception) là quyết định có kiểm soát để một finding, rule hoặc phạm vi mã được xử lý khác với chính sách mặc định. Tùy công cụ, ngoại lệ có thể được thể hiện bằng trạng thái False Positive, Won't Fix, suppression, ignore annotation, rule exclusion hoặc cấu hình riêng.

Baseline là mốc tham chiếu để so sánh; ngoại lệ là quyết định xử lý một vấn đề cụ thể. Hai khái niệm có liên quan nhưng không thay thế nhau.

Ví dụ:

- Một finding đã tồn tại trước baseline vẫn có thể cần sửa; baseline không tự biến finding thành ngoại lệ.
- Một finding mới có thể được chấp nhận rủi ro theo quy trình, nhưng phải có lý do và thời hạn.
- Một rule có thể được tắt cho một phạm vi đặc biệt, nhưng việc đó cần review vì ảnh hưởng tới mọi finding thuộc phạm vi.
- Một finding được xác nhận là false positive cần bằng chứng; không nên chỉ đưa nó vào baseline để che đi.

### Các loại ngoại lệ thường gặp

| Loại | Ý nghĩa | Cách kiểm soát |
|---|---|---|
| False Positive | Finding không phản ánh vấn đề trong ngữ cảnh cụ thể | Lưu bằng chứng và vị trí kiểm soát |
| Won't Fix | Vấn đề có thể tồn tại nhưng nhóm quyết định không sửa | Ghi lý do, người phê duyệt và rủi ro còn lại |
| Accepted Risk | Rủi ro được chấp nhận có điều kiện | Ghi mitigation, phạm vi, owner và ngày xem xét |
| Suppression / Ignore | Công cụ được yêu cầu bỏ qua một finding hoặc đoạn mã | Giới hạn phạm vi, ghi lý do và thời hạn |
| Rule Exclusion | Một rule không áp dụng cho file, thư mục hoặc loại mã cụ thể | Có lý do kỹ thuật và review tác động |
| Deferred | Việc xử lý được hoãn lại | Giao owner, ưu tiên và due date |

Tên và cơ chế ngoại lệ phụ thuộc công cụ. Cần phân biệt trạng thái finding với cấu hình suppression; một số công cụ lưu chúng riêng, một số khác gộp trong workflow.

## 8. Ghi nhận ngoại lệ có trách nhiệm

Mỗi ngoại lệ nên có đủ thông tin để người khác hiểu vì sao nó tồn tại và khi nào cần xem xét lại.

Một bản ghi ngoại lệ nên có:

| Trường | Nội dung |
|---|---|
| Exception ID | Định danh duy nhất nếu hệ thống hỗ trợ |
| Finding ID / Rule ID | Finding hoặc rule được áp dụng ngoại lệ |
| Scope | File, dòng, module, branch hoặc dự án |
| Reason | Lý do cụ thể và bối cảnh kỹ thuật |
| Evidence | Test, trace, hợp đồng dữ liệu hoặc biện pháp bảo vệ liên quan |
| Risk | Rủi ro còn lại sau khi áp dụng ngoại lệ |
| Mitigation | Biện pháp giảm thiểu đang có |
| Owner | Người hoặc nhóm chịu trách nhiệm |
| Approver | Người có thẩm quyền chấp thuận |
| Created date | Ngày tạo ngoại lệ |
| Expiry / Review date | Ngày hết hạn hoặc xem xét lại |
| Related work item | Ticket hoặc kế hoạch xử lý nếu có |

Lý do như “scanner báo sai”, “không cần sửa” hoặc “mã cũ” không đủ cụ thể. Hãy giải thích điều kiện nào làm rule không áp dụng hoặc rủi ro nào được chấp nhận, kèm bằng chứng có thể kiểm tra.

### Ngoại lệ nên có phạm vi nhỏ nhất có thể

Ưu tiên ngoại lệ theo finding hoặc đoạn mã cụ thể thay vì tắt rule cho toàn dự án. Nếu cần loại trừ một thư mục, hãy xác định thư mục đó có chứa mã sinh tự động, vendor hoặc mã không thuộc quyền kiểm soát của nhóm hay không.

Một ngoại lệ rộng có thể che giấu cả những vấn đề mới phát sinh sau này. Khi phạm vi ngoại lệ lớn hơn phạm vi vấn đề đã xác minh, người review cần yêu cầu giải thích và đánh giá tác động.

## 9. Thời hạn và rà soát ngoại lệ

Ngoại lệ không nên tồn tại vô thời hạn nếu rủi ro hoặc giả định có thể thay đổi. Khi tạo ngoại lệ, hãy chọn ngày xem xét dựa trên:

- Mức độ nghiêm trọng của vấn đề.
- Tần suất thay đổi của thành phần.
- Khả năng có bản sửa hoặc biện pháp thay thế.
- Thời hạn hợp đồng, quy định hoặc cam kết bảo mật.
- Mức độ tin cậy của bằng chứng hiện có.

Khi đến hạn, owner cần:

1. Kiểm tra finding còn tồn tại không.
2. Xác minh biện pháp giảm thiểu còn hiệu lực không.
3. Kiểm tra cấu hình, dependency và luồng dữ liệu có thay đổi không.
4. Quyết định sửa, gia hạn có phê duyệt hoặc gỡ ngoại lệ.
5. Chạy lại inspection và cập nhật lịch sử.

Nếu công cụ không hỗ trợ expiry, nhóm có thể quản lý ngày xem xét trong issue tracker hoặc một sổ đăng ký ngoại lệ được kiểm soát phiên bản. Cần bảo đảm có người chịu trách nhiệm theo dõi.

## 10. Cập nhật mã, baseline và ngoại lệ cùng nhau

Khi một finding được sửa, thay đổi mã và trạng thái finding cần được liên kết. Khi một ngoại lệ được tạo hoặc gỡ bỏ, thay đổi cấu hình và lý do cũng cần có lịch sử.

Ví dụ, một finding SQL injection đã được chấp nhận tạm thời vì một lớp kiểm soát ở gateway. Sau đó, kiến trúc thay đổi và endpoint được mở cho một nhóm client mới. Ngoại lệ cũ có thể không còn hợp lệ dù mã tại vị trí finding chưa thay đổi.

Do đó, khi thay đổi mã hoặc cấu hình, hãy kiểm tra:

- Finding và ngoại lệ liên quan tới module.
- Các helper, sanitizer hoặc policy được dùng làm bằng chứng.
- Rule profile và exclusion áp dụng.
- Reference branch và New Code Definition.
- Quality Gate và cách xử lý resolution.
- Test, coverage và các báo cáo đầu vào.

### Ví dụ thay đổi đồng bộ

Một nhóm nâng scanner version và bật thêm rule kiểm tra đường dẫn file:

1. Tạo pull request chỉ cập nhật scanner và profile.
2. Chạy phân tích trên commit hiện tại với cấu hình cũ và mới.
3. Xem các finding mới, xác định false positive hay vấn đề thực tế.
4. Không tự động chuyển mọi finding mới vào baseline.
5. Nếu có ngoại lệ, ghi finding/rule, scope, lý do, evidence, owner và expiry.
6. Review gate để xác định rule mới có cần chặn merge ngay không.
7. Merge cấu hình sau khi kết quả và ngoại lệ được chấp nhận.
8. Lưu phiên bản cấu hình và báo cáo chuyển đổi để so sánh các lần chạy sau.

## 11. Ví dụ quản lý baseline trong repository

Một nhóm có thể giữ file cấu hình và ngoại lệ dưới dạng có review:

~~~yaml
# Ví dụ minh họa, không phải schema bắt buộc của scanner
analysis:
  scannerVersion: "pinned-version"
  profile: "backend-profile-v3"
  gate: "new-code-gate-v2"
  referenceBranch: "main"

scope:
  include:
    - "src/**"
  exclude:
    - "build/generated/**"

exceptions:
  - findingId: "FINDING-123"
    reason: "Đường đi dữ liệu được kiểm soát tại lớp adapter đã xác minh"
    owner: "team-platform"
    reviewDate: "2027-03-31"
~~~

Ví dụ này chỉ minh họa những loại thông tin có thể cần quản lý. Không được giả định scanner thực tế đọc đúng schema này. Khi áp dụng, dùng định dạng được công cụ hỗ trợ hoặc lưu metadata trong hệ thống quản lý riêng.

Điểm quan trọng là thay đổi cấu hình và ngoại lệ phải đi qua code review, có người chịu trách nhiệm và để lại lịch sử. Không sửa trực tiếp trên giao diện mà không ghi nhận nếu việc đó làm mất khả năng truy nguyên.

## 12. Quy trình review một thay đổi baseline hoặc exception

Một pull request thay đổi baseline hoặc ngoại lệ nên được review tương tự thay đổi mã quan trọng.

1. **Nêu mục tiêu:** vì sao cần đổi baseline, profile, gate, exclusion hoặc exception?
2. **Chỉ ra phạm vi:** dự án, branch, module, file, rule hoặc finding nào bị ảnh hưởng?
3. **Đưa bằng chứng trước/sau:** cùng commit được phân tích bằng cấu hình cũ và mới nếu có thể.
4. **Giải thích chênh lệch:** finding hoặc metric nào thay đổi và vì sao?
5. **Kiểm tra tác động:** có làm mất cảnh báo quan trọng, thay đổi mẫu số hoặc chuyển trạng thái gate không?
6. **Xác định người phê duyệt:** ai chịu trách nhiệm về chất lượng và rủi ro?
7. **Ghi lịch sử:** lưu commit, analysis ID, phiên bản cấu hình và ngày hiệu lực.
8. **Theo dõi sau merge:** chạy phân tích mới và xác nhận báo cáo nhánh phản ánh đúng chính sách.

Với thay đổi ảnh hưởng bảo mật hoặc nhiều dự án, có thể cần reviewer từ nhóm bảo mật hoặc platform. Phạm vi review nên theo mức độ ảnh hưởng của thay đổi.

## 13. Theo dõi baseline và ngoại lệ qua thời gian

Nhóm có thể theo dõi một số chỉ số để biết baseline và ngoại lệ có đang được quản lý tốt không:

| Chỉ số | Ý nghĩa |
|---|---|
| Baseline age | Thời gian kể từ lần xác lập baseline |
| Baseline changes | Số lần và lý do cập nhật baseline |
| Findings before/after policy change | Chênh lệch finding khi thay đổi profile hoặc scanner |
| Active exceptions | Số ngoại lệ đang có hiệu lực |
| Expired exceptions | Số ngoại lệ quá hạn chưa được xem xét |
| Exception aging | Thời gian ngoại lệ đã tồn tại |
| Exception scope | Phạm vi file, rule hoặc module bị miễn |
| Reopened / recurring findings | Finding tái xuất hiện sau khi đã xử lý |
| Gate pass/fail trend | Xu hướng trạng thái Quality Gate trên cùng chính sách |

Không nên dùng số lượng ngoại lệ thấp làm mục tiêu duy nhất. Một ngoại lệ rộng có thể che nhiều vấn đề hơn hàng chục ngoại lệ hẹp. Cần theo dõi cả phạm vi, rủi ro, tuổi ngoại lệ và chất lượng bằng chứng.

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Cập nhật baseline để làm biến mất finding | Mất khả năng theo dõi nợ kỹ thuật | Chỉ cập nhật khi có lý do và mốc mới được phê duyệt |
| Chỉ lưu commit, không lưu cấu hình | Không giải thích được kết quả phân tích khác nhau | Gắn phiên bản scanner, profile, gate, scope và exclusions |
| Thay đổi rule và mã cùng lúc mà không có so sánh | Khó biết finding thay đổi do đâu | Tách thay đổi hoặc chạy đối chứng trên cùng commit |
| Tắt rule toàn dự án vì một finding | Che giấu vấn đề mới ở các module khác | Dùng exception hẹp theo finding hoặc phạm vi cần thiết |
| Ngoại lệ không có owner hoặc hạn | Rủi ro tồn tại vô thời hạn | Gán owner, approver và review date |
| Dùng False Positive cho rủi ro được chấp nhận | Thống kê và quyết định mất chính xác | Phân biệt false positive với accepted risk hoặc won't fix |
| Để baseline trôi theo mỗi lần chạy | Không còn điểm so sánh ổn định | Định nghĩa trigger và quyền cập nhật rõ ràng |
| Không xem xét ngoại lệ sau thay đổi kiến trúc | Bằng chứng cũ có thể không còn đúng | Rà soát exception khi code, dependency hoặc luồng dữ liệu đổi |

## 15. Checklist quản lý baseline cùng mã và cấu hình

- [ ] Baseline có định danh rõ bằng commit, analysis ID, version hoặc mốc thời gian.
- [ ] Kết quả phân tích gắn với repository, branch, commit và pipeline run.
- [ ] Scanner/plugin version và Quality Profile được ghi nhận.
- [ ] Quality Gate, New Code Definition và reference branch được quản lý.
- [ ] Exclusions, build settings và báo cáo test/coverage có thể truy nguyên.
- [ ] Thay đổi baseline có lý do, người phê duyệt và thời điểm hiệu lực.
- [ ] Có so sánh trước/sau khi cấu hình hoặc rule thay đổi.
- [ ] Baseline không bị cập nhật chỉ để che finding hoặc làm gate đạt.
- [ ] Ngoại lệ có finding/rule, scope, reason, evidence, risk và owner.
- [ ] Ngoại lệ có expiry hoặc review date và được xem xét định kỳ.
- [ ] False Positive, Fixed, Won't Fix và Accepted Risk được phân biệt.
- [ ] Thay đổi mã hoặc kiến trúc kích hoạt review các ngoại lệ liên quan.
- [ ] Kết quả phân tích sau thay đổi được readback và liên kết với commit mới.

## Kết luận

Baseline là mốc tham chiếu để hiểu vấn đề cũ, phát hiện mới và xu hướng chất lượng. Để kết quả có thể so sánh và tái lập, baseline cần gắn với đúng commit cùng phiên bản scanner, rule profile, Quality Gate, scope, exclusions và báo cáo đầu vào. Thay đổi mã và cấu hình phải có lịch sử để nhóm phân biệt biến động do mã với biến động do cách đo.

Ngoại lệ là quyết định có kiểm soát đối với finding hoặc phạm vi cụ thể, không phải cách thay thế baseline. Mỗi ngoại lệ cần lý do, bằng chứng, phạm vi nhỏ, owner và thời hạn xem xét. Khi baseline được cập nhật có phê duyệt và ngoại lệ được rà soát cùng thay đổi mã/cấu hình, Continuous Inspection giữ được khả năng truy nguyên, kiểm soát nợ kỹ thuật và đưa ra quyết định chất lượng đáng tin cậy.

