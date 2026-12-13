# Chạy lại phân tích để xác nhận kết quả sau sửa

Sau khi sửa một cảnh báo chất lượng mã, nhóm cần chạy lại các kiểm tra phù hợp để xác nhận vấn đề đã được xử lý và thay đổi không tạo ra vấn đề mới. Việc chỉnh sửa mã hoặc đóng ticket chưa đủ chứng minh kết quả. Một cảnh báo chỉ nên được xem là đã khắc phục khi có bằng chứng mới gắn với đúng phiên bản mã, phân tích hoàn tất bằng cấu hình phù hợp và kết quả được kiểm tra trong ngữ cảnh của thay đổi.

Trong quy trình đánh giá liên tục tại commit, pull request (PR) và CI, bước xác minh sau sửa kết nối hoạt động remediation (khắc phục) với rule, quality profile, quality gate và các chỉ số coverage, duplication, complexity. Nhóm cần biết lần phân tích mới có thực sự chạy trên commit chứa bản sửa hay không, cảnh báo cũ đã biến mất hay được phân loại lại, và liệu thay đổi có làm phát sinh lỗi hoặc cảnh báo khác.

## 1. Vì sao phải chạy lại phân tích sau khi sửa?

Một thay đổi có thể trông hợp lý khi đọc diff nhưng vẫn chưa giải quyết đúng nguyên nhân. Ví dụ, nhóm đổi tên biến để làm cảnh báo biến mất nhưng logic gây lỗi vẫn còn; hoặc sửa một nhánh điều kiện nhưng vô tình làm sai hành vi ở nhánh khác. Phân tích lại giúp kiểm tra mã sau sửa bằng cùng bộ tiêu chí và tạo bằng chứng có thể truy xuất.

Chạy lại kiểm tra có ba mục tiêu:

- **Xác nhận vấn đề cũ:** rule đã phát hiện trước đó không còn báo trên mã sau sửa, hoặc trạng thái của finding (phát hiện) đã được cập nhật đúng.
- **Phát hiện vấn đề mới:** thay đổi không tạo thêm lỗi, cảnh báo bảo mật, duplication, complexity hoặc vi phạm quy tắc khác.
- **Xác nhận điều kiện chấp nhận:** test, coverage và quality gate đáp ứng tiêu chí áp dụng cho commit hoặc PR hiện tại.

Ba mục tiêu này bổ sung cho nhau. Một cảnh báo biến mất không chứng minh toàn bộ thay đổi an toàn. Quality gate đạt cũng không đảm bảo mọi yêu cầu nghiệp vụ đã được kiểm tra. Vì vậy, cần kết hợp kết quả phân tích tĩnh, test và review mã.

### Ví dụ ngắn

Một rule báo rằng phương thức không xử lý trường hợp đầu vào rỗng. Người phát triển thêm kiểm tra `null`, nhưng nhánh mới trả về một giá trị mặc định không đúng với hợp đồng API. Khi chạy lại scanner, cảnh báo ban đầu có thể đã hết; chỉ test hành vi và review hợp đồng mới phát hiện được kết quả sai. Xác minh sau sửa phải kiểm tra cả finding lẫn hành vi.

## 2. Chuẩn bị trước khi chạy lại

Trước khi khởi chạy phân tích, cần xác định chính xác bản sửa nào sẽ được kiểm tra và kết quả nào sẽ được dùng làm mốc so sánh.

### Chốt phiên bản mã

Ghi nhận repository, nhánh, PR và commit SHA đầy đủ chứa bản sửa. Nếu PR được cập nhật hoặc rebase sau lần phân tích trước, cần dùng commit mới nhất mà nhóm dự định review. Tên nhánh hoặc số PR không đủ để nhận diện phiên bản vì chúng có thể trỏ đến nhiều commit khác nhau theo thời gian.

Với phân tích trên PR, ghi lại cả commit nguồn và commit cơ sở (base commit) hoặc baseline dùng để xác định mã mới. Nếu commit cơ sở thay đổi, phạm vi diff có thể thay đổi và kết quả phân tích mã mới có thể khác.

### Ghi nhận finding ban đầu

Trước khi sửa hoặc trước khi chạy lại, hãy lưu các thông tin của finding cần xác minh:

- Định danh finding hoặc issue key do công cụ cung cấp.
- Rule ID, mô tả và loại vấn đề.
- Mức độ nghiêm trọng, vị trí file và dòng trong phiên bản trước sửa.
- Trạng thái trước sửa và phạm vi mã được phân tích.
- Liên kết tới PR, commit hoặc CI run tạo ra cảnh báo.

Vị trí dòng có thể thay đổi sau khi sửa. Định danh rule và mô tả vấn đề giúp đối chiếu tốt hơn, nhưng cũng cần đọc lại mã để xác nhận đó vẫn là cùng một vấn đề.

### Kiểm tra cấu hình phân tích

Để so sánh trước và sau một cách có ý nghĩa, hãy xác nhận các yếu tố sau không thay đổi ngoài dự kiến:

- Phiên bản scanner, analyzer và plugin ngôn ngữ.
- Quality profile và các rule đang bật.
- Quality gate cùng điều kiện đánh giá.
- Phạm vi file, thư mục loại trừ và cách tính mã mới.
- Phiên bản runtime, dependency và cấu hình build có ảnh hưởng đến phân tích.
- Cấu hình thu thập test và coverage.

Nếu cấu hình buộc phải thay đổi, hãy ghi lại phiên bản cũ và mới. Khi đó, kết quả trước và sau có thể không hoàn toàn tương đương; nhóm cần diễn giải khác biệt dựa trên thay đổi cấu hình.

## 3. Quy trình chạy lại phân tích sau sửa

Một quy trình có thể áp dụng cho nhiều nền tảng CI gồm các bước sau:

1. **Hoàn tất bản sửa:** kiểm tra diff, bảo đảm thay đổi đã được lưu và không còn chỉnh sửa chưa commit ngoài phạm vi dự kiến.
2. **Chạy kiểm tra nhanh:** formatter, linter, unit test hoặc các kiểm tra tại máy phát triển để phát hiện lỗi sớm.
3. **Tạo commit hoặc cập nhật PR:** xác định commit SHA chứa bản sửa và commit cơ sở cần dùng.
4. **Chạy lại phân tích:** thực thi scanner trên đúng commit với phiên bản công cụ, rule và quality profile đã xác định.
5. **Chạy test và tạo coverage:** sử dụng cùng phiên bản mã; lưu báo cáo và trạng thái test.
6. **Đánh giá quality gate:** lấy trạng thái gate cùng các điều kiện chi tiết, đặc biệt là điều kiện trên mã mới.
7. **Đối chiếu finding:** xác định cảnh báo cũ đã được sửa, vẫn còn, được xác nhận false positive hay chuyển trạng thái theo quy trình.
8. **Review thay đổi và kết quả:** kiểm tra hành vi, cảnh báo mới, chỉ số và bằng chứng liên quan trước khi đóng finding.

Sơ đồ luồng xác minh:

```mermaid
flowchart TD
    A[Nhận finding và lưu bằng chứng ban đầu] --> B[Sửa mã và xem lại diff]
    B --> C[Chạy kiểm tra nhanh và test]
    C --> D{Kiểm tra nhanh đạt?}
    D -->|Không| E[Điều tra lỗi và điều chỉnh bản sửa]
    E --> C
    D -->|Có| F[Chốt commit SHA và cấu hình]
    F --> G[Chạy lại phân tích chất lượng]
    G --> H[Đối chiếu finding cũ và finding mới]
    H --> I[Kiểm tra coverage và quality gate]
    I --> J{Bằng chứng đáp ứng tiêu chí?}
    J -->|Không| K[Phân tích nguyên nhân và tiếp tục xử lý]
    K --> B
    J -->|Có| L[Review, cập nhật trạng thái và lưu bằng chứng]
```

Nếu một job CI thất bại trước khi scanner hoàn tất, không được xem lần chạy đó là bằng chứng cho thấy finding đã hết. Hãy phân biệt trạng thái pipeline thất bại, phân tích chưa hoàn tất và phân tích hoàn tất nhưng gate không đạt.

## 4. Đối chiếu finding cũ với kết quả mới

Khi phân tích hoàn tất, cần xem từng finding đã được ghi nhận trước đó và xác định trạng thái hiện tại. Tên trạng thái có thể khác nhau theo công cụ; nhóm nên thống nhất cách hiểu trong quy trình của mình.

| Trạng thái sau phân tích | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Đã khắc phục (Fixed/Resolved) | Finding không còn được phát hiện trong phạm vi và phiên bản đã phân tích | Xác minh nguyên nhân đã được xử lý và test phù hợp đã đạt |
| Vẫn còn (Open/Unresolved) | Rule vẫn phát hiện vấn đề hoặc bản sửa chưa giải quyết hết | Đọc vị trí mới, điều tra nguyên nhân và sửa tiếp |
| Tái xuất hiện (Reopened/Regression) | Finding từng được xem là đã xử lý nhưng xuất hiện lại | Tìm commit hoặc thay đổi làm vấn đề quay lại |
| Không còn áp dụng (Removed/Out of scope) | File, rule hoặc phạm vi đã thay đổi nên finding không còn được đánh giá theo cách cũ | Kiểm tra lý do và bảo đảm không phải do loại trừ ngoài ý muốn |
| False positive được xác nhận | Cảnh báo không phản ánh vấn đề thực tế theo ngữ cảnh đã xem xét | Ghi bằng chứng, người xác nhận và ngoại lệ theo chính sách |
| Chưa xác định | Phân tích lỗi, dữ liệu thiếu hoặc chưa thể đối chiếu chắc chắn | Không đóng finding; bổ sung bằng chứng và chạy lại khi cần |

Một finding không còn xuất hiện trong báo cáo chưa chắc đã được khắc phục. Nó có thể biến mất vì file bị loại khỏi phạm vi, rule bị tắt, quality profile đổi hoặc analyzer không quét được file. Trước khi đánh dấu Fixed, hãy kiểm tra phạm vi phân tích và cấu hình có còn bao gồm mã liên quan hay không.

### Đối chiếu theo nguyên nhân, không chỉ theo số dòng

Sau refactor, finding có thể chuyển sang vị trí khác hoặc được công cụ cấp định danh khác. Reviewer nên so sánh:

- Nội dung rule và bản chất rủi ro.
- Đoạn mã trước và sau sửa.
- Điều kiện hoặc đường đi từng gây ra vấn đề.
- Test chứng minh trường hợp đó đã được xử lý.
- Các finding mới có cùng nguyên nhân ở vị trí khác hay không.

Nếu một cảnh báo cũ biến mất nhưng cùng lỗi logic vẫn còn ở một phương thức khác, việc đóng finding cũ không đồng nghĩa đã xử lý xong vấn đề ở cấp hệ thống.

## 5. Xác nhận bằng test và coverage

Phân tích tĩnh và kiểm thử trả lời các câu hỏi khác nhau. Scanner tìm mẫu mã có nguy cơ theo rule; test kiểm tra hành vi khi chương trình chạy với các đầu vào cụ thể. Cả hai cần được dùng để xác nhận bản sửa.

### Chọn test phù hợp với finding

Tùy loại vấn đề, hãy chọn kiểm tra tương ứng:

- **Điều kiện và nhánh:** test trường hợp hợp lệ, không hợp lệ, giá trị biên và các nhánh trước đây bị bỏ sót.
- **Xử lý lỗi:** test ngoại lệ, timeout, đầu vào thiếu, dependency không sẵn sàng và cách hệ thống phục hồi.
- **Null hoặc dữ liệu không hợp lệ:** test giá trị rỗng, thiếu trường, định dạng sai và giới hạn dữ liệu.
- **Duplication:** test các vị trí dùng chung quy tắc để bảo đảm refactor không làm lệch hành vi.
- **Complexity:** test các đường đi quan trọng, thứ tự ưu tiên giữa điều kiện và các tổ hợp nghiệp vụ có ý nghĩa.
- **Bảo mật hoặc phân quyền:** test quyền được phép và bị từ chối, dữ liệu thuộc người dùng khác và các đường truy cập gián tiếp.

Không phải finding nào cũng cần tạo test mới. Nếu đã có test đáng tin cậy bao phủ đúng hành vi, có thể dùng lại kết quả đó. Tuy nhiên, cần xác minh test thực sự kiểm tra điều kiện gây ra finding và có assertion đủ mạnh.

### Đọc coverage đúng cách

Coverage cho biết phần mã được thực thi khi chạy test theo cách đo của công cụ. Line coverage và branch coverage cung cấp các góc nhìn khác nhau. Sau khi sửa, hãy kiểm tra coverage của khu vực thay đổi và các nhánh liên quan.

Coverage tăng không tự chứng minh bản sửa đúng. Test có thể chạy qua dòng mới nhưng không xác minh kết quả. Ngược lại, coverage tổng thể có thể giảm nhẹ do thay đổi phạm vi hoặc file được đo dù test cho hành vi quan trọng đã tốt hơn. Hãy đọc báo cáo chi tiết, test case và assertion thay vì chỉ nhìn phần trăm.

### Chạy test trên đúng phiên bản mã

Test và phân tích cần cùng mô tả một trạng thái mã. Nếu coverage được tạo từ commit trước sửa nhưng scanner phân tích commit mới, không ghép hai kết quả để kết luận bản sửa đã được xác minh. Ghi lại commit SHA và CI run của từng artifact; nếu khác nhau, cần chạy lại phần còn thiếu trên commit đúng.

## 6. Kiểm tra các chỉ số quality sau sửa

Một bản sửa có thể làm finding ban đầu biến mất nhưng thay đổi cấu trúc theo cách ảnh hưởng các chỉ số khác. Hãy kiểm tra các chỉ số có liên quan đến nội dung đã sửa.

### Duplication

Nếu bản sửa trích xuất logic dùng chung, hãy xác nhận các bản sao của cùng quy tắc đã được xử lý và thành phần chung có ranh giới phù hợp. Duplication giảm có thể là tín hiệu tích cực, nhưng cũng cần xem xét trường hợp mã bị loại khỏi phạm vi hoặc các đoạn tương tự có ý nghĩa nghiệp vụ khác nhau.

### Complexity

Nếu bản sửa tách phương thức hoặc thay cấu trúc điều kiện, hãy xem cyclomatic complexity, cognitive complexity và trách nhiệm của các phương thức mới. Một phương thức giảm điểm nhưng đẩy toàn bộ logic vào một hàm trợ giúp rất khó hiểu chưa chắc là cải thiện.

### Coverage

Đối chiếu line/branch coverage của phần mã liên quan và xác nhận test có assertion cho hành vi mong đợi. Nếu công cụ thay cách tính hoặc phạm vi, ghi lại thay đổi trước khi so sánh số liệu.

### Rule violations và quality gate

Kiểm tra cảnh báo mới theo mức độ, loại vấn đề và vị trí. Quality gate cần được đánh giá theo điều kiện thực tế đã cấu hình. Nếu gate thất bại, hãy xác định điều kiện nào không đạt; nếu gate thành công, vẫn cần review các finding quan trọng và rủi ro nghiệp vụ ngoài phạm vi rule.

| Chỉ số hoặc kết quả | Câu hỏi sau sửa |
|---|---|
| Finding ban đầu | Đã xử lý nguyên nhân hay chỉ làm cảnh báo biến mất? |
| Finding mới | Bản sửa có tạo vấn đề mới ở khu vực khác không? |
| Coverage | Các hành vi và nhánh liên quan có được kiểm tra bằng assertion không? |
| Duplication | Quy tắc bị sao chép đã được xử lý hợp lý chưa? |
| Complexity | Luồng mới dễ hiểu hơn và trách nhiệm có rõ hơn không? |
| Quality gate | Điều kiện nào đạt hoặc không đạt trên đúng commit? |

## 7. Phân biệt kết quả khắc phục, false positive và ngoại lệ

Không nên dùng một trạng thái duy nhất để biểu diễn mọi trường hợp finding không còn được xử lý. Cần phân biệt lý do để giữ lịch sử đáng tin cậy.

### Đã khắc phục

Đánh dấu đã khắc phục khi mã sau sửa không còn có vấn đề được rule mô tả trong phạm vi đã phân tích, test liên quan đạt và reviewer đã kiểm tra bằng chứng. Nếu công cụ tự chuyển trạng thái, vẫn cần xác minh cấu hình và commit tương ứng.

### False positive

False positive là cảnh báo không phản ánh vấn đề thực tế trong ngữ cảnh cụ thể. Trước khi xác nhận, hãy kiểm tra rule, đoạn mã, hợp đồng và bằng chứng vận hành hoặc test. Ghi lại lý do, người xác nhận và phạm vi áp dụng. Nếu cùng một rule báo sai trên nhiều nơi do cấu hình chung, nhóm có thể cần xem lại quality profile hoặc rule, nhưng mọi thay đổi phải được kiểm soát và lưu dấu.

### Accepted risk hoặc Won't Fix

Có trường hợp finding là đúng nhưng nhóm quyết định chưa sửa hoặc chấp nhận rủi ro theo chính sách. Đây không phải là đã khắc phục. Cần ghi rõ lý do, tác động, chủ sở hữu, người chấp thuận và điều kiện xem xét lại. Với rủi ro nghiêm trọng, phải theo quy trình phê duyệt phù hợp; trạng thái chấp nhận không làm rủi ro biến mất.

### Ngoài phạm vi

Nếu file được loại trừ, mã được chuyển sang module khác hoặc rule không còn áp dụng, cần ghi lý do và xác nhận việc thay đổi phạm vi là có chủ đích. Không được coi một finding là Fixed chỉ vì scanner không còn nhìn thấy file.

## 8. Những nguyên nhân khiến phân tích lại không đáng tin cậy

Một số vấn đề vận hành có thể làm kết quả sau sửa không phản ánh chính xác mã vừa thay đổi:

- **Phân tích nhầm commit:** job scanner hoặc test lấy mã từ nhánh mới nhất thay vì commit đã chốt.
- **Cấu hình thay đổi âm thầm:** profile, rule, gate hoặc tham số loại trừ khác với lần chạy trước.
- **Cache cũ:** dữ liệu phân tích hoặc artifact được tái sử dụng không phù hợp với commit mới.
- **Phân tích chưa hoàn tất:** job bị hủy, timeout hoặc lỗi trước khi tạo báo cáo cuối cùng.
- **Artifact không cùng nguồn:** coverage và scanner report đến từ hai commit hoặc hai lần chạy không tương thích.
- **File bị loại khỏi phạm vi:** cảnh báo biến mất do thay đổi phạm vi quét thay vì bản sửa đúng.
- **Test không có assertion:** test chạy qua mã nhưng không kiểm tra kết quả hoặc tác dụng phụ mong đợi.
- **So sánh khác baseline:** nhánh cơ sở hoặc định nghĩa mã mới thay đổi làm kết quả trước/sau không tương đương.

Khi nghi ngờ cache hoặc artifact cũ, hãy xác minh metadata và log. Chỉ chạy phân tích sạch hoặc xóa cache theo hướng dẫn của công cụ khi có bằng chứng rằng cache gây sai lệch; tránh thay đổi môi trường tùy tiện vì có thể làm khó tái hiện kết quả.

## 9. Gắn kết quả sau sửa với commit và CI run

Mỗi lần xác minh nên có bản ghi cho biết finding nào được xử lý, bằng chứng nào xác nhận và kết quả thuộc phiên bản mã nào. Có thể lưu trong hệ thống quản lý finding, PR, ticket hoặc manifest CI.

Thông tin tối thiểu nên có:

- Repository và commit SHA chứa bản sửa.
- PR hoặc ticket liên quan.
- Finding ID, rule ID và trạng thái trước sửa.
- CI run ID và thời điểm phân tích lại.
- Phiên bản scanner, analyzer, quality profile và quality gate.
- Kết quả test, coverage và artifact liên quan.
- Trạng thái finding sau phân tích cùng lý do nếu không phải Fixed.
- Người review hoặc người chấp thuận ngoại lệ khi cần.

Ví dụ manifest minh họa:

```json
{
  "repository": "order-service",
  "pull_request": 247,
  "commit_sha": "a18c42f9d2e765b104567890abcdef0123456789",
  "ci_run_id": "quality-9182",
  "analysis": {
    "scanner_version": "5.4.0",
    "quality_profile_revision": "profile-v8",
    "quality_gate_revision": "gate-v3",
    "status": "completed"
  },
  "finding": {
    "id": "ISSUE-731",
    "rule_id": "example-null-check",
    "before": "open",
    "after": "fixed"
  },
  "tests": {
    "status": "passed",
    "coverage_report": "artifacts/coverage.xml"
  }
}
```

Các giá trị chỉ là ví dụ. Trong triển khai thực tế, hãy dùng SHA, ID, phiên bản và đường dẫn artifact do hệ thống tạo ra. Không điền trạng thái `fixed` nếu phân tích chưa hoàn tất hoặc finding chỉ biến mất do thay đổi phạm vi.

## 10. Quy trình xử lý khi finding vẫn còn sau sửa

Nếu chạy lại mà finding vẫn còn, không nên đóng ticket hoặc lặp lại cùng một thay đổi mà chưa hiểu nguyên nhân. Hãy:

1. Xác nhận scanner đã phân tích đúng commit mới và đúng file.
2. Đọc lại mô tả rule và vị trí finding hiện tại.
3. So sánh với đoạn mã trước sửa để xác định phần nào đã thay đổi.
4. Kiểm tra xem bản sửa có xử lý nguyên nhân hay chỉ xử lý một biểu hiện.
5. Xem test có bao phủ điều kiện gây cảnh báo và có assertion đúng không.
6. Kiểm tra cấu hình rule, profile và các giới hạn nhận diện của công cụ.
7. Nếu finding là hợp lệ, cập nhật cách sửa; nếu là false positive, chuẩn bị bằng chứng và đi theo quy trình ngoại lệ.
8. Chạy lại test và phân tích sau khi có bản sửa tiếp theo.

Nếu một finding xuất hiện lại sau khi đã được xác nhận Fixed, cần xác định commit nào đưa vấn đề trở lại. Có thể dùng lịch sử PR, commit và trạng thái finding để tìm nguồn hồi quy. Bản sửa nên có test hồi quy phù hợp để ngăn vấn đề tái xuất hiện.

## 11. Checklist xác nhận kết quả sau sửa

- [ ] Đã ghi nhận finding ban đầu, rule ID, mức độ và vị trí trong phiên bản trước sửa.
- [ ] Bản sửa đã được lưu trong commit SHA xác định.
- [ ] Commit cơ sở, baseline và phạm vi phân tích được xác định.
- [ ] Scanner, analyzer, quality profile và quality gate đúng phiên bản dự kiến.
- [ ] Phân tích đã hoàn tất thành công trên đúng commit.
- [ ] Finding cũ được đối chiếu theo nguyên nhân và trạng thái, không chỉ dựa vào việc biến mất khỏi báo cáo.
- [ ] Test liên quan đạt và có assertion cho hành vi mong đợi.
- [ ] Coverage được xem trong phạm vi mã và nhánh liên quan.
- [ ] Duplication, complexity và finding mới đã được kiểm tra khi phù hợp.
- [ ] Quality gate được đánh giá theo điều kiện thực tế.
- [ ] False positive, accepted risk hoặc thay đổi phạm vi có lý do và người chịu trách nhiệm.
- [ ] Kết quả, artifact và quyết định review được liên kết với CI run và commit SHA.

Chạy lại phân tích sau sửa là bước xác minh bằng chứng, giúp nhóm biết finding đã được xử lý thực sự hay chưa và thay đổi có tạo ra rủi ro mới không. Khi kết hợp đúng commit, cấu hình ổn định, test có ý nghĩa, kết quả quality gate và review của con người, nhóm có thể đóng phát hiện một cách đáng tin cậy và tiếp tục cải thiện chất lượng mã qua từng commit và pull request.
