# Hiển thị phát hiện trên phần mã đang sửa

Trong quy trình đánh giá chất lượng mã liên tục, lập trình viên cần nhìn thấy finding ngay tại phần mã đang thay đổi để hiểu vấn đề và xử lý khi ngữ cảnh còn rõ. Nếu mọi cảnh báo chỉ nằm trong một dashboard riêng, người phát triển phải tự tìm file, dòng và commit tương ứng; finding cũ có thể bị nhầm với vấn đề mới, còn reviewer mất thời gian nối báo cáo phân tích với diff của pull request (PR).

Hiển thị finding trực tiếp trên diff giúp rút ngắn vòng phản hồi: công cụ phân tích xác định vị trí, CI liên kết finding với revision và PR, rồi nền tảng review gắn annotation vào dòng mã phù hợp. Tuy nhiên, annotation chỉ hữu ích khi đúng vị trí, có giải thích và hành động rõ ràng, đồng thời không làm PR ngập trong cảnh báo trùng hoặc không liên quan. Bài học này trình bày cách đưa finding lên phần mã đang sửa, cách xử lý các vị trí không thuộc diff và cách duy trì phản hồi chính xác qua nhiều lần cập nhật commit.

## 1. Finding hiển thị trên diff là gì?

**Finding** là kết quả từ analyzer, scanner bảo mật, công cụ kiểm thử hoặc kiểm tra quy tắc mã. Finding thường có định danh, rule ID, loại vấn đề, mức độ, thông điệp, đường dẫn tệp và vị trí dòng.

**Inline annotation** là phần hiển thị gắn với một vị trí cụ thể trong diff hoặc trình xem mã của PR. Người đọc có thể xem cảnh báo ngay cạnh dòng được thêm hoặc sửa, thay vì phải rời khỏi ngữ cảnh review để tra cứu trong một báo cáo khác.

Một finding có thể được hiển thị theo nhiều dạng:

- **Inline comment/annotation:** gắn trực tiếp vào dòng mã trong diff.
- **File-level annotation:** gắn với file khi finding liên quan tới cấu trúc hoặc toàn bộ file, không có một dòng mới phù hợp.
- **PR summary/check:** tổng hợp số lượng finding, nhóm vấn đề, mức độ và trạng thái quality gate.
- **Link tới báo cáo chi tiết:** mở trang analyzer để xem rule, lịch sử, luồng dữ liệu hoặc hướng dẫn khắc phục.

Các dạng này bổ sung cho nhau. Inline annotation giúp xử lý một vấn đề tại chỗ; summary cho biết tình trạng chung của PR; báo cáo chi tiết cung cấp ngữ cảnh sâu hơn.

## 2. Vì sao nên hiển thị finding ngay trên phần mã đang sửa?

Phản hồi tại diff đem lại một số lợi ích thực tế:

1. **Giảm thời gian tìm vị trí:** tác giả biết ngay dòng nào cần xem xét.
2. **Giữ ngữ cảnh:** người đọc nhìn thấy logic xung quanh và phần thay đổi trong cùng một màn hình.
3. **Phân biệt vấn đề mới:** finding có thể được liên kết với diff và baseline của PR.
4. **Tăng chất lượng trao đổi:** reviewer có thể thảo luận về điều kiện và tác động ngay tại dòng liên quan.
5. **Hỗ trợ sửa sớm:** tác giả có thể khắc phục trước khi PR được hợp nhất.
6. **Tạo lịch sử xử lý:** annotation có thể được liên kết với commit sửa và kết quả phân tích lại.

Phản hồi nhanh đặc biệt hữu ích với các finding về lỗi tiềm ẩn, bảo mật, xử lý tài nguyên, điều kiện biên, duplication hoặc quy tắc maintainability. Tuy nhiên, một số finding cần ngữ cảnh rộng hơn và không nên ép thành comment trên một dòng nếu vị trí đó dễ gây hiểu nhầm.

## 3. Những thông tin cần có để đặt annotation chính xác

Để hiển thị finding trên đúng dòng, hệ thống cần liên kết dữ liệu phân tích với đúng repository, revision và diff.

| Thông tin | Vai trò |
|---|---|
| Project/repository | Xác định codebase được phân tích |
| Pull request ID | Xác định thay đổi cần hiển thị phản hồi |
| Source branch và target branch | Xác định hai phía của diff |
| Commit SHA được phân tích | Bảo đảm finding thuộc đúng revision |
| File path | Xác định tệp trong repository |
| Line hoặc range | Xác định vị trí finding trong file tại revision đó |
| Side của diff | Phân biệt dòng thuộc phiên bản mới (right/head) hay phiên bản cũ (left/base) |
| Rule ID và category | Giải thích loại quy tắc tạo finding |
| Severity/priority | Giúp người đọc hiểu mức độ cần chú ý |
| Fingerprint/Finding ID | Theo dõi cùng vấn đề qua các lần phân tích nếu nền tảng hỗ trợ |

Nếu thiếu commit SHA hoặc metadata PR, nền tảng có thể gắn báo cáo vào branch mặc định hoặc không thể ánh xạ finding vào diff. Nếu đường dẫn trong báo cáo không khớp đường dẫn repository, annotation có thể biến mất hoặc trỏ sai file.

## 4. Ánh xạ vị trí finding vào diff

Analyzer thường báo vị trí theo file path và số dòng của revision đã phân tích. Nền tảng review lại cần biết dòng đó tương ứng với phần nào trong diff của PR.

Quy trình ánh xạ khái quát:

1. Lấy đúng commit SHA của nhánh nguồn đang được phân tích.
2. Lấy đúng target branch và baseline/merge base theo cấu hình PR.
3. Tạo diff giữa hai revision theo chính sách của nền tảng.
4. Đọc file path và line range từ finding.
5. Xác định dòng thuộc phần được thêm, sửa, xóa hay không đổi.
6. Xác định phía diff phù hợp: dòng mới ở phía head/right hoặc dòng cũ ở phía base/left.
7. Gửi annotation tới hệ thống review bằng cơ chế mà nền tảng hỗ trợ.
8. Nếu không thể gắn chính xác, đưa finding vào file-level hoặc PR summary và giữ liên kết tới vị trí nguồn.

### Sơ đồ ánh xạ

```mermaid
flowchart TD
    A[Analyzer tạo finding] --> B[Đọc project, commit SHA, file và line]
    B --> C[Đọc metadata PR và target branch]
    C --> D[Xác định baseline và diff]
    D --> E{Vị trí nằm trên diff?}
    E -- Có --> F[Ánh xạ line và diff side]
    F --> G[Đăng inline annotation]
    E -- Không --> H[Đưa vào file-level hoặc PR summary]
    G --> I[Liên kết Finding ID và báo cáo]
    H --> I
    I --> J[Reviewer xác minh và phản hồi]
```

### Dòng mới, dòng cũ và dòng không thay đổi

Diff thường có hai phía:

- **Phía head/right:** nội dung của revision mới trong PR.
- **Phía base/left:** nội dung của nhánh đích trước khi thay đổi được hợp nhất.

Finding trên dòng mới thường phù hợp để hiển thị inline ở phía head. Finding trên dòng bị xóa có thể chỉ tồn tại ở phía base; một số nền tảng hỗ trợ comment ở phía cũ, một số chỉ cho phép comment ở dòng mới. Finding trên dòng không thay đổi có thể không có vị trí hợp lệ trong diff.

Không nên gắn finding ngoài diff vào một dòng mới gần nhất chỉ để tạo annotation. Làm vậy có thể khiến tác giả hiểu nhầm rằng dòng được chỉ tới là nguyên nhân. Trong trường hợp không có vị trí phù hợp, dùng file-level annotation, PR summary hoặc liên kết tới báo cáo với vị trí gốc.

### Vị trí theo range

Một số finding liên quan tới nhiều dòng, ví dụ block code smell hoặc một biểu thức nhiều dòng. Nếu nền tảng review hỗ trợ range annotation, hãy dùng range chính xác. Nếu không, chọn vị trí đại diện có liên quan trực tiếp và mô tả phạm vi trong thông điệp. Không kéo dài annotation qua các dòng không liên quan.

## 5. Ví dụ: finding trên dòng mới của PR

Giả sử PR thêm đoạn mã xử lý đơn hàng:

```java
public Order createOrder(Request request) {
    Customer customer = customerRepository.findById(request.customerId());
    return orderService.create(customer, request.items());
}
```

Analyzer phát hiện kết quả tìm khách hàng có thể không tồn tại, nhưng code truyền trực tiếp `customer` vào service. Nếu repository trả về giá trị rỗng, luồng tiếp theo có thể gây lỗi runtime hoặc tạo thông báo không rõ ràng.

Annotation nên gắn với dòng sử dụng `customer`, kèm thông tin có thể hành động:

> **Possible null dereference — mức độ cao**
>
> `findById` có thể không tìm thấy khách hàng. Hãy xác định hành vi khi ID không tồn tại và xử lý trường hợp rỗng trước khi gọi `orderService.create`. Bổ sung test cho ID hợp lệ và ID không tồn tại.

Tác giả có thể sửa theo hợp đồng của ứng dụng, ví dụ:

```java
public Order createOrder(Request request) {
    Customer customer = customerRepository.findById(request.customerId())
        .orElseThrow(() -> new CustomerNotFoundException(request.customerId()));
    return orderService.create(customer, request.items());
}
```

Đây là ví dụ minh họa; kiểu trả về thực tế của repository và cách phản hồi API cần theo thiết kế dự án. Điểm quan trọng là annotation chỉ ra điều kiện gây vấn đề, tác động và hướng xác minh, không chỉ ghi “fix null”.

## 6. Cấu trúc của một annotation hữu ích

Một annotation tốt cần ngắn gọn nhưng đủ thông tin để tác giả biết phải kiểm tra điều gì.

Nên có:

- **Tên vấn đề:** mô tả ngắn, tránh chỉ ghi tên rule kỹ thuật.
- **Mức độ hoặc ưu tiên:** dùng theo quy ước thống nhất của nhóm.
- **Điều kiện:** mô tả tình huống khiến vấn đề xảy ra.
- **Tác động:** giải thích hậu quả có thể có nếu không xử lý.
- **Hành động:** gợi ý bước sửa hoặc bằng chứng cần bổ sung.
- **Nguồn:** rule ID và liên kết tới báo cáo chi tiết khi cần.

Ví dụ mẫu:

```text
[High] Resource may not be closed

Đường đi này mở stream nhưng có nhánh thoát trước khi đóng tài nguyên.
Hãy dùng try-with-resources hoặc cơ chế quản lý vòng đời tương đương,
và bổ sung test cho trường hợp đọc dữ liệu thất bại.

Rule: JAVA-RESOURCE-004
Finding: FND-812
```

Nội dung annotation cần cụ thể theo finding. Không nên sao chép nguyên thông điệp máy móc nếu thông điệp đó không giải thích điều kiện hoặc tác động trong ngữ cảnh PR.

### Tránh thông điệp mơ hồ

| Thông điệp kém hữu ích | Thông điệp tốt hơn |
|---|---|
| “Fix this.” | “Giá trị này có thể null khi request không chứa customer ID; hãy xử lý trường hợp không tìm thấy và thêm test tương ứng.” |
| “Complexity too high.” | “Nhánh xử lý timeout và retry đang nằm cùng phương thức; cân nhắc tách phần quyết định retry nếu hai trách nhiệm có thể kiểm thử độc lập.” |
| “Duplicate code.” | “Block này trùng với `OrderValidator`; xác minh hai luồng dùng cùng quy tắc trước khi trích xuất validator chung.” |
| “Security issue.” | “Dữ liệu từ request đi tới câu truy vấn; xác minh tham số hóa ở điểm thực thi và không ghép dữ liệu không tin cậy vào cấu trúc câu lệnh.” |

## 7. Hiển thị finding mới và finding cũ

PR thường cần tập trung vào finding mới do thay đổi hiện tại tạo ra hoặc làm lộ rõ. Finding cũ vẫn quan trọng nhưng nếu lặp lại trên mọi PR, chúng có thể tạo nhiễu và khiến tác giả bỏ qua phản hồi.

Một cách tổ chức hợp lý:

- **Finding mới trên dòng được thêm/sửa:** ưu tiên hiển thị inline.
- **Finding mới nhưng nằm ngoài diff do ảnh hưởng gián tiếp:** hiển thị trong summary hoặc liên kết file-level, kèm lý do liên quan.
- **Finding cũ không bị ảnh hưởng:** giữ trong báo cáo tổng thể hoặc backlog; không lặp comment inline trên mọi PR.
- **Finding cũ bị thay đổi hoặc kích hoạt lại:** xem xét hiển thị nếu PR tác động trực tiếp tới điều kiện hoặc hành vi liên quan.
- **Finding đã có issue đang xử lý:** liên kết tới issue hiện có, tránh tạo nhiều comment trùng.

Để phân loại chính xác, hệ thống cần dùng baseline, merge base hoặc quy tắc new-code đã thống nhất. Không nên suy ra finding là mới chỉ vì nó vừa xuất hiện trong dashboard; thay đổi analyzer, profile hoặc phạm vi quét cũng có thể làm phát hiện cũ xuất hiện lần đầu.

## 8. Xử lý finding không nằm trên diff

Không phải mọi vấn đề đều có thể gắn vào một dòng được thêm hoặc sửa. Một số trường hợp:

- Finding ở dòng không thay đổi nhưng PR thay đổi caller hoặc hợp đồng liên quan.
- Finding ở file khác do thay đổi cấu hình hoặc schema ảnh hưởng gián tiếp.
- Finding liên quan tới toàn bộ lớp, phương thức hoặc luồng dữ liệu.
- Finding nằm trên dòng bị xóa và nền tảng không hỗ trợ comment phía base.
- Finding thuộc mã cũ, không liên quan tới PR hiện tại.

Hướng xử lý:

1. Xác minh quan hệ giữa thay đổi và finding.
2. Nếu có liên quan, đưa vào PR summary hoặc file-level comment và giải thích mối liên hệ.
3. Giữ đường dẫn, vị trí và revision gốc để reviewer có thể truy vết.
4. Nếu không liên quan tới PR, giữ finding trong dashboard/backlog và không tạo annotation gây hiểu nhầm.
5. Nếu cần xử lý ngoài PR, tạo hoặc liên kết issue theo quy trình của nhóm.

## 9. Cập nhật annotation qua các commit mới

Trong quá trình review, tác giả có thể push thêm commit, rebase hoặc sửa file. Vị trí dòng trong finding cũ có thể không còn đúng. Một annotation cần gắn với revision đã phân tích; khi PR có revision mới, pipeline phải chạy lại hoặc cập nhật trạng thái theo cơ chế nền tảng hỗ trợ.

Các tình huống cần xử lý:

- **Dòng dịch chuyển:** dùng Finding ID/fingerprint hoặc cơ chế theo dõi của nền tảng để liên kết cùng vấn đề; cập nhật vị trí nếu xác định được.
- **Code được sửa:** chạy phân tích lại và xác minh finding còn tồn tại hay đã được giải quyết.
- **Code bị xóa:** kiểm tra logic tương ứng đã được loại bỏ hay chuyển sang vị trí khác.
- **File đổi tên/di chuyển:** kiểm tra path mapping và khả năng nhận diện rename.
- **Rebase/force push:** không dùng annotation hoặc trạng thái của commit cũ như bằng chứng cho HEAD mới.
- **Rule/analyzer thay đổi:** ghi nhận phiên bản mới vì số finding có thể thay đổi dù code không đổi.

Comment trên dòng không còn trong diff có thể được nền tảng đánh dấu outdated. Outdated chỉ có nghĩa vị trí comment không còn khớp với diff hiện tại; nó không tự chứng minh finding đã được sửa. Cần kết quả phân tích mới và xác minh hành vi trước khi đóng.

## 10. Luồng tích hợp finding vào PR

Một quy trình tham khảo:

```mermaid
sequenceDiagram
    participant Dev as Lập trình viên
    participant CI as CI Pipeline
    participant Analyzer as Analyzer
    participant Review as PR Review
    participant Reviewer as Reviewer
    Dev->>CI: Push commit / mở PR
    CI->>Analyzer: Phân tích source SHA và baseline
    Analyzer-->>CI: Finding, rule, file và line
    CI->>CI: Xác thực revision và ánh xạ diff
    CI->>Review: Gửi inline annotations và PR summary
    Review-->>Reviewer: Hiển thị finding trên phần mã sửa
    Reviewer->>Dev: Phản hồi tại vị trí liên quan
    Dev->>CI: Push commit khắc phục
    CI->>Analyzer: Phân tích lại revision mới
    Analyzer-->>CI: Trạng thái finding mới
    CI->>Review: Cập nhật annotation/check
```

### Các bước triển khai

1. CI checkout đúng revision và lấy metadata PR.
2. Chạy analyzer với cấu hình và phiên bản đã thống nhất.
3. Thu finding cùng rule ID, severity, file path, line range và fingerprint nếu có.
4. Xác thực finding thuộc đúng commit SHA và project.
5. Lấy diff của PR và xác định vị trí có thể annotate.
6. Chuyển finding thành inline annotation, file-level note hoặc summary phù hợp.
7. Đăng kết quả qua integration/API mà nền tảng review hỗ trợ.
8. Cập nhật trạng thái check và liên kết tới báo cáo đầy đủ.
9. Khi có commit mới, chạy lại phân tích và đồng bộ annotation cũ/mới.

## 11. Định dạng báo cáo và cơ chế tích hợp

Các nền tảng có thể hỗ trợ nhiều cách trao đổi dữ liệu:

- **Định dạng report chuẩn hóa:** ví dụ SARIF cho một số công cụ và nền tảng hỗ trợ.
- **API của hệ thống review:** tạo review comment, file annotation hoặc check result.
- **CI-native annotations:** chuyển kết quả analyzer thành annotation theo định dạng runner hỗ trợ.
- **Ứng dụng tích hợp:** nền tảng chất lượng đồng bộ finding với PR thông qua app hoặc webhook.

Không nên giả định mọi nền tảng hỗ trợ cùng trường dữ liệu hoặc cùng giới hạn comment. Trước khi triển khai, cần xác minh:

- Có hỗ trợ comment theo dòng và range không?
- Có hỗ trợ dòng ở phía base và phía head không?
- Có giới hạn số comment hoặc kích thước payload không?
- Có thể cập nhật hoặc đóng comment cũ không?
- Có thể đính kèm finding ID, rule ID và liên kết báo cáo không?
- Cơ chế xác thực có quyền tối thiểu cần thiết không?
- PR từ fork hoặc repository bên ngoài có hạn chế quyền ghi comment không?

Nếu không có quyền ghi annotation, pipeline vẫn nên xuất report và trạng thái check để reviewer truy cập. Không nên cấp quyền rộng chỉ để đăng comment nếu nền tảng có cơ chế token hoặc ứng dụng với phạm vi quyền hẹp hơn.

### Ví dụ cấu trúc finding trung gian

Định dạng sau chỉ là mô hình trung gian để minh họa dữ liệu cần ánh xạ, không phải schema bắt buộc của SARIF hoặc một API cụ thể:

```yaml
finding:
  id: FND-812
  rule_id: JAVA-RESOURCE-004
  category: reliability
  severity: high
  message: "Resource may not be closed on all paths."
  location:
    path: src/main/java/com/example/ReportReader.java
    start_line: 42
    end_line: 47
  revision:
    commit_sha: 4a9c21e
    pull_request: 128
  diff_mapping:
    side: RIGHT
    inline_supported: true
  fingerprint: "stable-finding-key"
```

Collector dùng metadata này để tìm đúng vị trí trong diff. Nếu `inline_supported` là false hoặc vị trí không tồn tại trong diff, finding được chuyển sang summary hoặc báo cáo chi tiết.

## 12. Giảm nhiễu và tránh tạo quá nhiều comment

Nếu mọi finding đều tạo một comment, PR có thể bị ngập trong hàng chục hoặc hàng trăm thông báo. Người đọc khó xác định vấn đề quan trọng, reviewer mất thời gian và tác giả có thể bỏ qua toàn bộ annotation.

Các cách giảm nhiễu:

- Chỉ tạo inline annotation cho finding mới hoặc finding thực sự liên quan tới diff.
- Ưu tiên vulnerability, bug và finding có severity cao theo chính sách.
- Nhóm finding lặp lại theo rule hoặc file khi nhiều vị trí có cùng nguyên nhân.
- Giới hạn số annotation trực tiếp; phần còn lại hiển thị trong summary có liên kết.
- Không tạo comment mới nếu cùng finding đã có comment đang mở.
- Dùng fingerprint hoặc ID ổn định để cập nhật trạng thái thay vì đăng lại.
- Ẩn hoặc gộp thông tin ít quan trọng nhưng vẫn giữ báo cáo đầy đủ.
- Cho phép người đọc mở rộng để xem các finding mức thấp khi cần.

Ngưỡng hiển thị cần minh bạch. Nếu một rule không tạo inline comment vì nằm ngoài diff hoặc dưới ngưỡng ưu tiên, PR summary nên cho biết số lượng và cung cấp liên kết tới báo cáo. Không được âm thầm bỏ mất finding.

## 13. False positive, ngoại lệ và phản hồi của lập trình viên

Lập trình viên cần cách phản hồi finding không chính xác hoặc không áp dụng. Tuy nhiên, nút “dismiss” hoặc một comment “false positive” không nên tự động tắt rule trên toàn dự án.

Quy trình hợp lý:

1. Tác giả nêu lý do finding không áp dụng trong ngữ cảnh cụ thể.
2. Đính kèm bằng chứng như luồng dữ liệu, test, cấu hình hoặc hợp đồng.
3. Reviewer hoặc chủ sở hữu mã xác minh.
4. Nếu là lỗi rule/analyzer, chuyển cho người quản lý profile để xem xét.
5. Nếu cần ngoại lệ, ghi phạm vi, owner, lý do và ngày xem xét lại.
6. Nếu finding là vấn đề thật, giữ annotation và yêu cầu sửa.

Phản hồi từ lập trình viên cũng có thể giúp cải thiện rule: phát hiện nào thường gây nhiễu, thông điệp nào khó hiểu, gợi ý nào không phù hợp với framework và vị trí nào cần thêm ngữ cảnh. Nên tổng hợp phản hồi định kỳ để tinh chỉnh profile và tài liệu.

## 14. Bảo mật và quyền khi đăng annotation

Annotation thường chứa đường dẫn nội bộ, tên lớp, đoạn mã hoặc thông tin về luồng dữ liệu. Khi đăng lên PR, cần tuân theo quyền truy cập của repository và chính sách dữ liệu của tổ chức.

- Không đưa token, mật khẩu, private key hoặc dữ liệu cá nhân vào comment.
- Tránh sao chép toàn bộ đoạn mã nhạy cảm vào thông điệp; dùng vị trí và mô tả ngắn.
- Cấp quyền ghi comment/check tối thiểu cho integration.
- Không để secret trong log pipeline hoặc artifact report.
- Xử lý cẩn thận PR từ fork hoặc nguồn không tin cậy; không cấp quyền ghi rộng cho job chạy mã không tin cậy.
- Ghi lại nguồn tạo annotation và revision để có thể truy vết.

## 15. Đo hiệu quả của phản hồi inline

Không nên đánh giá thành công chỉ bằng số lượng comment được đăng. Các chỉ số có thể theo dõi:

- Thời gian từ lúc finding xuất hiện tới lúc tác giả xem hoặc xác minh.
- Thời gian từ lúc finding được xác nhận tới lúc có commit khắc phục.
- Tỷ lệ annotation được xác nhận là vấn đề thật.
- Tỷ lệ false positive hoặc finding không áp dụng.
- Tỷ lệ annotation bị đánh dấu outdated nhưng không có kết quả xác minh mới.
- Số comment trùng lặp trên một finding.
- Tỷ lệ finding mới được xử lý trước khi merge.
- Phản hồi của lập trình viên về độ rõ và khả năng hành động của thông điệp.

Chỉ số cần được diễn giải cùng quy mô PR, loại dự án và mức độ rủi ro. Không dùng số comment đã đóng để xếp hạng cá nhân; điều đó có thể khuyến khích đóng cảnh báo vội vàng.

## 16. Checklist hiển thị finding trên phần mã đang sửa

- [ ] Báo cáo analyzer gắn với đúng project, PR và commit SHA.
- [ ] Target branch, baseline và diff được xác định chính xác.
- [ ] File path và line range ánh xạ được tới revision đang review.
- [ ] Dòng mới được đặt ở phía head/right; dòng cũ dùng phía base/left nếu nền tảng hỗ trợ.
- [ ] Finding ngoài diff được hiển thị qua summary/file-level, không gắn vào dòng gần nhất một cách tùy tiện.
- [ ] Annotation nêu vấn đề, điều kiện, tác động và hành động có thể thực hiện.
- [ ] Rule ID, severity và link tới báo cáo chi tiết có thể truy xuất.
- [ ] Finding mới được phân biệt với finding cũ theo baseline.
- [ ] Comment trùng được gộp hoặc cập nhật bằng finding ID/fingerprint.
- [ ] Annotation cũ được đánh dấu outdated khi revision thay đổi và được xác minh lại trước khi đóng.
- [ ] Có chính sách giới hạn số comment và ưu tiên mức độ quan trọng.
- [ ] False positive/ngoại lệ cần bằng chứng, owner và thời hạn khi phù hợp.
- [ ] Integration dùng quyền tối thiểu và không làm lộ dữ liệu nhạy cảm.
- [ ] PR summary thể hiện cả finding không thể gắn inline.
- [ ] CI cập nhật trạng thái check trên đúng revision sau mỗi lần push.

## Kết luận

Hiển thị finding trên phần mã đang sửa giúp lập trình viên và reviewer xử lý vấn đề ngay trong ngữ cảnh PR. Để phản hồi đáng tin cậy, hệ thống phải gắn finding với đúng commit SHA, file path, line range, baseline và phía diff; chỉ tạo inline annotation khi vị trí thật sự phù hợp. Finding ngoài diff cần được đưa vào file-level hoặc PR summary, còn annotation cũ phải được đồng bộ và xác minh lại khi có commit mới. Thông điệp ngắn gọn, có điều kiện, tác động và hành động rõ ràng, kết hợp với cơ chế giảm nhiễu và quyền tích hợp phù hợp, sẽ biến báo cáo phân tích thành phản hồi có thể hành động trong commit, PR và CI.
