# Tránh lặp cảnh báo ở nhiều công cụ và nhiều kênh

Trong một dự án, cùng một vấn đề có thể được phát hiện bởi nhiều công cụ hoặc xuất hiện ở nhiều nơi: scanner phân tích tĩnh tạo issue, công cụ bảo mật báo vulnerability, CI hiển thị trạng thái quality gate, bot thêm comment vào pull request (PR), IDE hiện cảnh báo và hệ thống chat gửi thông báo. Nếu mỗi nguồn đều gửi một cảnh báo độc lập mà không có cơ chế đối chiếu, lập trình viên có thể nhận nhiều thông báo cho cùng một vấn đề. Họ phải mở nhiều công cụ, so sánh vị trí và trạng thái, rồi tự đoán cảnh báo nào là bản chính.

Lặp cảnh báo làm tăng nhiễu, kéo dài thời gian triage và khiến người nhận dần bỏ qua thông báo. Tuy nhiên, gộp quá mạnh cũng nguy hiểm: hai cảnh báo gần nhau có thể phản ánh hai nguyên nhân khác nhau, hoặc hai công cụ có bằng chứng và cách khắc phục khác nhau. Vì vậy, mục tiêu là nhận diện đúng các phát hiện cùng một vấn đề, giữ lại nguồn bằng chứng, chọn nơi quản lý trạng thái chính và phân phối thông tin theo vai trò. Một vấn đề nên có một hồ sơ xử lý nhất quán; các công cụ và kênh khác có thể tham chiếu hồ sơ đó thay vì tạo thêm nhiều luồng công việc độc lập.

## Vì sao cùng một vấn đề xuất hiện nhiều lần?

Một thay đổi mã có thể được kiểm tra bởi nhiều lớp công cụ. Ví dụ, một đoạn xử lý đầu vào có thể được phát hiện bởi static application security testing (SAST), rule phân tích mã tổng quát, kiểm tra bảo mật trong IDE và một bot PR. Mỗi công cụ có cách đặt tên, mức độ nghiêm trọng, vị trí và ID riêng.

Ngoài việc nhiều công cụ phát hiện cùng vấn đề, cùng một kết quả còn có thể được gửi qua nhiều kênh:

- Scanner hiển thị finding trong dashboard.
- CI in lại finding trong log và summary.
- Bot tạo comment trên dòng mã trong PR.
- IDE hiển thị cảnh báo ở editor.
- Chat bot gửi thông báo đến kênh nhóm.
- Hệ thống quản lý công việc tạo ticket từ kết quả scanner.

Nếu mỗi kênh tự tạo một bản ghi và tự quản lý trạng thái, một finding có thể trở thành nhiều ticket. Khi developer sửa ở một nơi, các bản sao còn lại vẫn mở; khi reviewer đóng một comment, dashboard có thể vẫn báo tồn đọng. Nhóm mất thời gian đồng bộ thay vì giải quyết vấn đề.

### Ba loại lặp cần phân biệt

| Loại lặp | Mô tả | Ví dụ |
|---|---|---|
| Lặp cùng phát hiện | Một công cụ gửi lại cùng finding qua nhiều lần chạy hoặc retry | Một issue giữ nguyên fingerprint xuất hiện ở mỗi lần push |
| Lặp chéo công cụ | Nhiều công cụ nhận diện cùng một nguyên nhân hoặc cùng vị trí mã | SAST và scanner chất lượng cùng báo một luồng dữ liệu không an toàn |
| Lặp chéo kênh | Một finding được chuyển thành nhiều thông báo hoặc ticket | Cùng issue xuất hiện trong CI, PR comment, IDE và chat |

Ba loại này cần cách xử lý khác nhau. Lặp cùng phát hiện thường cần nhận diện định danh ổn định và cập nhật trạng thái thay vì tạo issue mới. Lặp chéo công cụ cần chuẩn hóa và đối chiếu bằng chứng. Lặp chéo kênh cần quy định nguồn dữ liệu chính, kênh thông báo chính và cách đồng bộ trạng thái.

## Phân biệt deduplication, correlation và grouping

Không phải mọi cảnh báo có nội dung gần giống đều là một issue. Cần phân biệt ba thao tác:

- **Deduplication (loại trùng):** xác định nhiều bản ghi là cùng một phát hiện hoặc cùng một vấn đề đã có, sau đó giữ một hồ sơ chính và liên kết các bản ghi nguồn.
- **Correlation (liên kết):** nối các phát hiện có liên quan về nguyên nhân, thành phần hoặc đường tấn công nhưng vẫn giữ chúng là các vấn đề riêng nếu bằng chứng chưa đủ để gộp.
- **Grouping (gom nhóm):** hiển thị nhiều finding trong cùng một nhóm để người xử lý xem cùng lúc, chẳng hạn theo PR, module, rule, package hoặc đợt phát hành.

Ví dụ, hai scanner báo cùng một dependency có cùng phiên bản dễ bị ảnh hưởng bởi cùng một advisory, trong cùng một project và cùng một dependency path. Đây có thể là ứng viên deduplication nếu đã xác minh danh tính package và điều kiện ảnh hưởng giống nhau.

Ngược lại, một scanner báo nguy cơ SQL injection tại một truy vấn, còn một rule maintainability báo hàm đó quá phức tạp. Hai finding ở cùng phương thức và cùng dòng có liên quan đến một vùng mã, nhưng chúng mô tả hai vấn đề khác nhau và cần cách sửa khác nhau. Nên correlation hoặc grouping, không gộp thành một issue duy nhất.

### Khi nào được gộp?

Chỉ deduplicate khi có bằng chứng đủ mạnh rằng các bản ghi đại diện cho cùng một vấn đề, ví dụ:

- Cùng repository hoặc component và cùng vị trí logic.
- Cùng rule hoặc cùng loại nguyên nhân đã được ánh xạ đáng tin cậy.
- Cùng đối tượng dễ bị ảnh hưởng, như package, phiên bản và advisory.
- Cùng fingerprint ổn định hoặc cùng định danh do hệ thống nguồn cung cấp.
- Không có khác biệt quan trọng về điều kiện khai thác, luồng dữ liệu hoặc biện pháp khắc phục.

Nếu chỉ giống tên file, số dòng hoặc message, chưa đủ căn cứ để gộp. Khi còn nghi ngờ, giữ riêng và liên kết chúng để review. Chi phí của một cảnh báo trùng có thể xử lý; việc gộp nhầm hai rủi ro khác nhau có thể làm mất một vấn đề thật.

## Chuẩn hóa finding trước khi đối chiếu

Các công cụ thường trả kết quả theo schema riêng. Một công cụ có thể gọi là `issue`, công cụ khác dùng `alert`, `finding`, `violation` hoặc `vulnerability`. Trước khi so sánh, nhóm cần chuyển dữ liệu về một mô hình chung nhưng vẫn giữ nguyên thông tin gốc.

Một finding chuẩn hóa nên có các nhóm trường:

| Nhóm | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | `finding_id`, `fingerprint`, `source_finding_id` | Nhận diện bản ghi và duy trì liên kết nguồn |
| Nguồn | `tool`, `tool_version`, `rule_id`, `rule_name` | Biết công cụ và quy tắc tạo cảnh báo |
| Vị trí | `repository`, `component`, `file_path`, `start_line`, `end_line`, `symbol` | Xác định vùng mã liên quan |
| Bằng chứng | `message`, `code_context`, `dataflow`, `package`, `advisory` | Đánh giá hai finding có cùng vấn đề không |
| Phân loại | `category`, `severity`, `confidence` | So sánh theo taxonomy chung nhưng vẫn giữ giá trị gốc |
| Phiên bản mã | `commit_sha`, `branch`, `pull_request` | Gắn finding với đúng lần phân tích |
| Trạng thái | `status`, `first_seen`, `last_seen`, `resolved_at` | Theo dõi vòng đời issue |
| Quyền sở hữu | `owner`, `team`, `project` | Định tuyến người xử lý |
| Liên kết | `source_url`, `canonical_issue_url`, `related_findings` | Mở nguồn bằng chứng và hồ sơ chính |

Không phải công cụ nào cũng cung cấp đủ trường. Khi thiếu dữ liệu, ghi rõ giá trị không có thay vì tự suy diễn. Ví dụ, nếu scanner không cung cấp symbol hoặc dataflow, hệ thống chuẩn hóa không nên tự điền một giá trị giả chỉ để tạo fingerprint.

### Giữ cả ID nguồn và ID chuẩn

Không nên thay thế ID của công cụ bằng ID của hệ thống tổng hợp. Một finding chuẩn có thể liên kết đến nhiều ID nguồn:

- `canonical_issue_id`: định danh hồ sơ chính trong hệ thống quản lý issue.
- `source_finding_ids`: danh sách ID do từng scanner tạo.
- `fingerprint`: dấu vân tay dùng để nhận diện cùng finding qua các lần chạy.
- `occurrence_id`: một lần xuất hiện của finding ở commit hoặc nhánh cụ thể.

Cách tách này cho phép hệ thống tổng hợp duy trì một hồ sơ xử lý mà vẫn truy ngược được report gốc, rule, phiên bản scanner và bằng chứng của từng công cụ.

## Tạo fingerprint ổn định cho finding

Fingerprint (dấu vân tay) là giá trị được tạo từ các thuộc tính có khả năng nhận diện finding qua nhiều lần chạy. Fingerprint tốt giúp hệ thống biết cảnh báo vừa xuất hiện là finding cũ được nhìn thấy lại hay một vấn đề mới.

Một fingerprint có thể dựa trên:

- Repository hoặc component định danh ổn định.
- Rule key hoặc loại vấn đề đã chuẩn hóa.
- Đường dẫn file đã chuẩn hóa.
- Symbol, method hoặc cấu trúc AST nếu công cụ cung cấp.
- Đoạn code context đã chuẩn hóa hoặc vị trí logic trong dataflow.
- Package URL (PURL), phiên bản và advisory đối với dependency issue.
- Secret detector type và một fingerprint an toàn của secret, không lưu giá trị secret thô.

Không nên dùng riêng số dòng làm fingerprint. Khi developer thêm một dòng ở đầu file, vị trí của finding có thể dịch chuyển dù vấn đề không thay đổi. Tương tự, message có thể thay đổi giữa phiên bản scanner dù cùng một issue.

### Fingerprint cần ổn định nhưng không quá rộng

Nếu fingerprint chỉ gồm `repository + rule_id`, mọi finding cùng rule trong repository có thể bị gộp nhầm. Nếu fingerprint chứa toàn bộ message hoặc số dòng chính xác, một thay đổi nhỏ có thể làm issue cũ trở thành issue mới. Cần chọn thuộc tính đủ đặc trưng cho loại finding.

Ví dụ, với finding theo method, có thể ưu tiên repository, rule key, file path và symbol. Với vulnerability dependency, package URL, phiên bản, advisory và phạm vi dependency có thể quan trọng hơn file dòng. Với secret, cần dùng hash hoặc fingerprint do scanner cung cấp; không đưa secret gốc vào ID, log hay hệ thống thông báo.

### Ví dụ fingerprint khái niệm

```text
fingerprint = HASH(
  repository_id +
  component_id +
  normalized_rule_key +
  normalized_file_path +
  stable_symbol_or_context
)
```

Đây là mô hình khái niệm, không phải công thức bắt buộc. Cách tạo fingerprint cần được hiệu chỉnh theo từng loại finding và công cụ. Nếu hệ thống nguồn đã cung cấp fingerprint ổn định, nên ưu tiên dùng nó và lưu phiên bản thuật toán để tránh thay đổi định danh ngoài ý muốn.

## Đối chiếu cảnh báo giữa nhiều công cụ

Dedup chéo công cụ khó hơn dedup trong cùng một scanner vì mỗi công cụ có thể dùng rule, taxonomy và mô hình phân tích khác nhau. Cần kết hợp các tín hiệu thay vì dựa vào một trường.

### Đối chiếu theo vị trí và ngữ cảnh mã

Với finding trong source code, có thể so sánh repository, file path đã chuẩn hóa, symbol, đoạn code context và loại vấn đề. Dòng mã là một tín hiệu hữu ích nhưng cần tính đến dịch chuyển vị trí do chỉnh sửa.

Hai finding cùng file và gần nhau chưa chắc là một. Một method có thể chứa nhiều vulnerability khác nhau; một rule có thể phát hiện nhiều vị trí trong cùng block. Cần kiểm tra message, evidence và remediation để xác định chúng có cùng nguyên nhân hay không.

### Đối chiếu theo loại vấn đề và taxonomy

Các công cụ có thể dùng tên rule khác nhau cho cùng một loại vấn đề. Nhóm có thể xây dựng mapping giữa rule key và taxonomy chung, chẳng hạn CWE, OWASP category hoặc loại code smell. Mapping chỉ tạo ứng viên tương đồng; cùng CWE không chứng minh hai finding là một issue.

Ví dụ, hai finding đều ánh xạ tới CWE liên quan đến kiểm soát truy cập nhưng ở hai endpoint khác nhau. Chúng có thể cùng loại rủi ro nhưng phải được quản lý riêng vì khác vị trí, owner và biện pháp sửa.

### Đối chiếu dependency vulnerability

Với dependency, các trường có ích gồm:

- Package URL hoặc định danh package chuẩn.
- Ecosystem và namespace.
- Phiên bản đang dùng và phạm vi phiên bản bị ảnh hưởng.
- CVE/advisory hoặc ID của nhà cung cấp.
- Dependency path và module sử dụng.
- Reachability hoặc điều kiện khai thác nếu công cụ cung cấp.

Hai scanner báo cùng advisory trên cùng package/version có thể là cùng vulnerability, nhưng một scanner có thể đánh giá package trực tiếp còn scanner khác đánh giá package bắc cầu hoặc một phiên bản khác. Cần giữ dependency path và phạm vi ảnh hưởng để không gộp mất ngữ cảnh.

### Đối chiếu secret finding

Hai scanner có thể phát hiện cùng một credential trong cùng repository. Nếu công cụ cung cấp fingerprint an toàn, dùng fingerprint đó để đối chiếu. Không lưu giá trị secret thô vào hệ thống tổng hợp hoặc comment PR. Hai secret khác nhau ở cùng một dòng phải được giữ thành hai phát hiện riêng; cùng loại secret không có nghĩa cùng credential.

### Correlate thay vì deduplicate khi chỉ có quan hệ

Ví dụ, SAST phát hiện dữ liệu đầu vào đi đến một lời gọi SQL; DAST báo endpoint có hành vi nghi vấn khi gửi payload; log runtime cho thấy cùng endpoint đã nhận request bất thường. Ba bằng chứng có thể cùng liên quan đến một luồng rủi ro, nhưng chúng đến từ các lớp kiểm tra khác nhau và có thể cần giữ độc lập. Hệ thống nên liên kết chúng trong một incident hoặc investigation group, để người xử lý xem tổng thể mà không xóa mất bằng chứng từng nguồn.

## Chọn một nguồn sự thật cho vòng đời issue

Nếu nhiều công cụ và nhiều kênh đều cho phép đóng/mở issue độc lập, trạng thái sẽ nhanh chóng lệch nhau. Nhóm cần xác định hệ thống nào là nơi quản lý vòng đời chính (source of truth) cho từng loại finding.

Một mô hình thường dùng:

- Scanner là nguồn phát hiện và cung cấp bằng chứng kỹ thuật gốc.
- Nền tảng quản lý chất lượng hoặc issue tracker là nơi lưu trạng thái xử lý, owner, ưu tiên, quyết định và lịch sử.
- CI là nơi thực thi kiểm tra và phản ánh kết quả gate trên commit/PR.
- IDE, PR comment, dashboard và chat là các kênh hiển thị hoặc thông báo, không tạo thêm bản ghi xử lý độc lập nếu không cần thiết.

Không có một công cụ duy nhất phải làm source of truth cho mọi loại dữ liệu. Ví dụ, vulnerability có thể được quản lý trong hệ thống bảo mật, còn code smell được quản lý trong nền tảng chất lượng. Điều quan trọng là mỗi loại issue có nơi quản lý chính rõ ràng và các kênh khác liên kết về đó.

### Không đồng nhất trạng thái của các hệ thống một cách máy móc

Một scanner có thể dùng `OPEN`, `CONFIRMED`, `RESOLVED`, `FALSE_POSITIVE`; issue tracker có thể dùng `New`, `In Progress`, `Done`, `Won't Fix`; PR comment có thể dùng `active` hoặc `outdated`. Cần mapping trạng thái có ý nghĩa thay vì sao chép tên trạng thái.

Ví dụ, comment trên PR trở thành `outdated` vì dòng mã đã dịch chuyển không có nghĩa finding đã được sửa. Tương tự, scanner không còn phát hiện issue trong một lần chạy có thể do file bị loại khỏi phạm vi; cần xác minh trước khi chuyển issue sang resolved.

### Lưu lịch sử và bằng chứng gốc

Khi deduplicate, không xóa bản ghi nguồn. Hồ sơ chính nên giữ danh sách tool, rule, source ID, thời điểm phát hiện và liên kết report. Nếu một công cụ cập nhật severity hoặc phát hiện thêm evidence, hệ thống có thể cập nhật hồ sơ chính mà vẫn biết thông tin đến từ đâu.

## Thiết kế luồng xử lý từ scanner đến các kênh phản hồi

Một kiến trúc phản hồi có thể gồm các bước:

1. Nhận finding từ scanner, CI, IDE hoặc dịch vụ bảo mật.
2. Chuẩn hóa schema, đường dẫn, taxonomy, severity và metadata.
3. Tạo fingerprint hoặc dùng định danh ổn định từ nguồn.
4. Tìm hồ sơ chính đã tồn tại trong phạm vi repository/component.
5. Đánh giá exact match, duplicate candidate hoặc related finding.
6. Gộp bản ghi chỉ khi bằng chứng đủ mạnh; nếu chưa đủ, liên kết thay vì gộp.
7. Cập nhật hồ sơ chính, giữ các ID và evidence nguồn.
8. Xác định owner, mức ưu tiên và trạng thái theo source of truth.
9. Định tuyến thông báo theo vai trò và mức độ cần hành động.
10. Đồng bộ liên kết/trạng thái tới PR, CI, IDE, dashboard hoặc chat.

```mermaid
flowchart TD
    A[Scanner, CI, IDE và security tools] --> B[Nhận finding]
    B --> C[Chuẩn hóa schema và metadata]
    C --> D[Tạo hoặc đọc fingerprint]
    D --> E{Có hồ sơ chính phù hợp?}
    E -->|Exact match| F[Liên kết finding nguồn vào hồ sơ chính]
    E -->|Chỉ liên quan| G[Tạo liên kết correlation/group]
    E -->|Không có| H[Tạo hồ sơ issue chính]
    F --> I[Cập nhật evidence và trạng thái]
    G --> I
    H --> I
    I --> J[Chọn owner và mức ưu tiên]
    J --> K[Định tuyến thông báo]
    K --> L[IDE / PR / CI / Dashboard / Chat]
    L --> M[Đồng bộ trạng thái về source of truth]
```

Bước đối chiếu nên có ngưỡng tin cậy và khả năng review thủ công. Một hệ thống tự động có thể đánh dấu ứng viên trùng, nhưng việc gộp các finding bảo mật có tác động cao nên dựa trên bằng chứng rõ và quy tắc đã được kiểm thử.

## Phân phối cảnh báo theo kênh và vai trò

Một finding không cần được gửi đầy đủ đến mọi nơi. Mỗi kênh nên phục vụ một nhu cầu cụ thể.

| Kênh | Vai trò phù hợp | Cách tránh lặp |
|---|---|---|
| IDE/editor | Phản hồi nhanh khi developer đang viết hoặc sửa mã | Hiển thị finding tại vị trí mã, dùng cùng fingerprint và liên kết issue chính |
| PR review | Đánh giá thay đổi trước khi merge | Một comment hoặc annotation cho mỗi finding trên diff; cập nhật comment cũ thay vì tạo lại ở mỗi push |
| CI summary | Tổng hợp trạng thái build, test, scanner và gate | Hiển thị số lượng theo loại và link tới finding chi tiết, không in toàn bộ nội dung lặp lại trong nhiều job |
| Quality dashboard | Theo dõi backlog, xu hướng và ownership | Hiển thị hồ sơ chính, số nguồn phát hiện và lịch sử trạng thái |
| Issue tracker | Quản lý công việc và vòng đời xử lý | Chỉ tạo một ticket chính cho cùng một vấn đề đã xác minh |
| Chat/team notification | Thông báo điều cần chú ý hoặc cần phối hợp | Gửi digest, escalation hoặc thông báo chuyển trạng thái quan trọng; liên kết tới hồ sơ chính |
| Email | Thông báo cho nhóm cần theo dõi không thường trực | Gộp theo dự án hoặc kỳ, tránh gửi một email cho mỗi lần scanner chạy |

### PR là nơi phản hồi gắn với thay đổi

PR comment nên giúp author sửa đúng dòng hoặc hiểu điều kiện gate. Khi commit mới được push, integration nên cập nhật annotation hiện có nếu finding vẫn còn, đánh dấu comment cũ outdated nếu vị trí thay đổi và giữ liên kết đến issue chính. Không nên đăng lại toàn bộ danh sách finding trong một comment mới sau mỗi lần chạy.

### CI là nơi hiển thị kết quả kiểm tra tổng hợp

CI cần cho biết các bước bắt buộc đã hoàn tất chưa và quality gate có đạt không. Log có thể giữ chi tiết kỹ thuật; summary nên tổng hợp số finding mới, issue đã biết, lỗi scanner và report thiếu. Người dùng có thể mở link tới hồ sơ chính để xem chi tiết.

### Chat chỉ nên nhận thông tin cần hành động

Chat phù hợp với cảnh báo cần phối hợp, issue nghiêm trọng mới, ngoại lệ sắp hết hạn hoặc digest định kỳ. Gửi từng finding ở mỗi lần retry sẽ tạo nhiễu. Nếu thông báo chỉ là bản sao của PR comment, hãy gửi link hoặc summary thay vì toàn bộ nội dung.

## Quy tắc chọn kênh chính và kênh phụ

Một chính sách đơn giản có thể xác định:

- Kênh tạo công việc chính cho từng loại issue.
- Kênh hiển thị ngay tại nơi developer làm việc.
- Kênh tổng hợp trạng thái và xu hướng.
- Kênh escalation khi issue nghiêm trọng hoặc quá hạn.
- Kênh nào chỉ được phép gửi liên kết thay vì tạo bản ghi mới.

Ví dụ:

| Loại finding | Nơi quản lý chính | Kênh phản hồi chính | Kênh bổ sung |
|---|---|---|---|
| Code smell mới | Nền tảng chất lượng mã | PR annotation | IDE và dashboard |
| Vulnerability dependency | Nền tảng bảo mật hoặc issue tracker bảo mật | Security ticket/PR check | Dashboard và chat cho mức nghiêm trọng cao |
| Test failure | CI test report hoặc hệ thống test management | CI summary và PR check | Chat chỉ khi lỗi ảnh hưởng nhánh chính hoặc release |
| Secret exposure | Quy trình incident/secret management | Cảnh báo bảo mật có kiểm soát | PR check và ticket xử lý, không phát tán secret value |
| Quality gate failed | Nền tảng phân tích/CI | Required check trên PR | Dashboard theo dõi xu hướng |

Đây là ví dụ tổ chức trách nhiệm, không phải cấu hình bắt buộc. Dự án cần chọn hệ thống phù hợp với công cụ đang dùng và chính sách nội bộ.

## Tránh gửi lại cảnh báo không thay đổi

Một PR có thể được push nhiều lần, pipeline retry hoặc scanner chạy lại theo lịch. Nếu mỗi lần chạy đều tạo thông báo mới, người nhận sẽ thấy cùng một finding lặp lại dù trạng thái không thay đổi.

Nên chỉ gửi thông báo khi có sự kiện có ý nghĩa:

- Finding mới được xác nhận.
- Finding thay đổi severity hoặc confidence theo cách cần hành động.
- Finding chuyển owner hoặc được giao cho nhóm khác.
- Finding được đánh dấu resolved, reopened hoặc reintroduced.
- Quality gate chuyển từ pending sang failed/passed.
- Ngoại lệ được phê duyệt, sắp hết hạn hoặc hết hạn.
- Issue nghiêm trọng vượt ngưỡng thời gian phản hồi.

Nếu cùng finding được phát hiện lại ở lần chạy mới mà không thay đổi, hãy cập nhật `last_seen` hoặc số lần quan sát trong hồ sơ chính. Không nhất thiết gửi thêm thông báo. Nếu muốn nhắc định kỳ, dùng digest theo lịch và giới hạn tần suất.

### Idempotency cho thông báo và ticket

Idempotency nghĩa là cùng một sự kiện được xử lý lặp lại vẫn không tạo thêm tác dụng phụ ngoài ý muốn. Khi CI retry hoặc webhook được gửi nhiều lần, hệ thống nên dùng khóa idempotency dựa trên finding ID, event type, commit hoặc trạng thái chuyển tiếp để tránh tạo nhiều ticket/comment.

Ví dụ, sự kiện `finding_opened` với cùng `canonical_issue_id` và cùng trạng thái đã được xử lý không nên tạo ticket thứ hai. Nếu issue chuyển từ `resolved` sang `reopened`, đây là một chuyển trạng thái mới có thể cần thông báo.

Không nên dùng riêng pipeline run ID làm khóa dedup cho issue lâu dài, vì mỗi lần chạy sẽ có ID mới. Run ID phù hợp để nhận diện lần thực thi; fingerprint/canonical issue ID phù hợp để nhận diện vấn đề qua nhiều lần chạy.

## Đồng bộ vòng đời giữa các công cụ và kênh

Dedup không hoàn chỉnh nếu chỉ gộp lúc tạo. Trạng thái cần được đồng bộ khi issue được sửa, xác minh, chấp nhận rủi ro hoặc tái xuất hiện.

Một vòng đời phổ biến:

1. **Detected:** công cụ phát hiện finding và gửi bằng chứng.
2. **Triaged:** finding được xác minh, phân loại và xác định owner.
3. **In progress:** có người xử lý hoặc kế hoạch khắc phục.
4. **Resolved pending verification:** đã có thay đổi nhưng chưa có kết quả xác minh.
5. **Resolved:** phân tích/test phù hợp xác nhận vấn đề đã được xử lý.
6. **Accepted risk / false positive:** quyết định theo quy trình và có bằng chứng tương ứng.
7. **Reopened / reintroduced:** vấn đề quay lại hoặc bằng chứng mới cho thấy quyết định trước không còn đúng.

Các công cụ có thể dùng tên trạng thái khác nhau. Hệ thống tích hợp cần mapping trạng thái và xác định sự kiện nào là nguồn có thẩm quyền. Ví dụ, PR comment bị outdated không được tự động đóng issue; issue chỉ chuyển resolved khi scanner hoặc quy trình xác minh có bằng chứng phù hợp.

### Khi một công cụ không còn phát hiện finding

Không nên lập tức kết luận issue đã được sửa. Có thể xảy ra:

- File đã bị xóa hoặc đổi tên.
- Rule bị tắt hoặc profile thay đổi.
- Module không được phân tích trong lần chạy này.
- Report bị thiếu hoặc scanner lỗi.
- Baseline thay đổi khiến finding không còn nằm trong phạm vi new code.
- Fingerprint thay đổi do refactor và cần map sang finding mới.

Trước khi đóng issue, cần xác minh lần phân tích hoàn tất trên đúng phạm vi và commit. Nếu không đủ dữ liệu, giữ trạng thái unknown hoặc pending theo workflow thay vì đóng tự động.

## Quản lý severity và confidence khi gộp finding

Các công cụ có thể dùng thang severity khác nhau. Một công cụ có mức `High`, công cụ khác dùng `Major`, còn nền tảng thứ ba dùng điểm số. Hệ thống tổng hợp cần mapping rõ ràng và giữ cả giá trị gốc.

Không nên chỉ lấy mức cao nhất một cách máy móc nếu các finding không cùng loại hoặc độ tin cậy khác nhau. Có thể lưu:

- `source_severity`: mức do từng công cụ báo.
- `normalized_severity`: mức đã ánh xạ theo taxonomy chung.
- `confidence`: độ tin cậy của phát hiện nếu nguồn cung cấp.
- `risk_priority`: ưu tiên xử lý theo bối cảnh dự án.

Severity mô tả mức độ của vấn đề theo quy tắc công cụ; priority mô tả thứ tự nhóm sẽ xử lý. Một finding có severity cao nhưng không thể khai thác trong môi trường hiện tại có thể cần đánh giá khác với finding có mức thấp hơn nhưng phơi nhiễm rộng. Quyết định này cần lưu lý do và người chịu trách nhiệm.

Khi nhiều công cụ báo cùng vấn đề nhưng mức độ khác nhau, hãy giữ tất cả bằng chứng và áp dụng quy tắc tổng hợp đã công bố. Ví dụ, có thể ưu tiên nguồn chuyên biệt cho vulnerability dependency, trong khi dùng kết quả phân tích source để đánh giá luồng dữ liệu. Không nên âm thầm ghi đè severity gốc.

## Ví dụ: cùng một finding xuất hiện trong scanner, CI và PR

Một PR thêm chức năng tìm kiếm. Scanner phân tích tĩnh tạo finding `SAST-771` về dữ liệu request đi đến truy vấn SQL. CI hiển thị cùng finding trong log và quality gate; bot PR tạo comment tại dòng gọi truy vấn. IDE cũng đánh dấu đoạn mã đó.

Nếu không có cơ chế hợp nhất, developer có thể tạo ba ticket từ scanner, CI và comment, rồi đánh dấu từng ticket riêng. Khi sửa code và push commit mới, một số bản sao có thể còn mở dù finding gốc đã được xử lý.

Một thiết kế tốt hơn:

1. Scanner phát hành finding cùng rule key, file, symbol, evidence và fingerprint.
2. Bộ tích hợp tạo hoặc tìm hồ sơ chính `ISSUE-2041`, liên kết `SAST-771` làm source ID.
3. CI hiển thị trạng thái gate và link tới `ISSUE-2041`; không tạo ticket mới.
4. PR hiển thị một annotation gắn với finding và link tới hồ sơ chính.
5. IDE dùng cùng fingerprint để hiển thị cảnh báo tại editor, đồng thời tham chiếu issue chính.
6. Khi author sửa, scanner chạy lại trên commit mới. Nếu phân tích đầy đủ và finding không còn, hồ sơ chính chuyển sang resolved theo quy trình.
7. Các kênh cập nhật trạng thái hoặc đánh dấu annotation cũ outdated, không mở thêm bản ghi.

Nếu một scanner khác phát hiện thêm một vấn đề khác trong cùng method, hệ thống giữ finding riêng và có thể liên kết chúng trong cùng PR hoặc component. Không gộp chỉ vì chúng xuất hiện gần nhau.

## Ví dụ dữ liệu finding chuẩn hóa

Một bản ghi tổng hợp có thể được biểu diễn như sau:

```json
{
  "canonical_issue_id": "ISSUE-2041",
  "fingerprint": "fp:7f2c...",
  "repository": "commerce-platform",
  "component": "search-service",
  "category": "security",
  "normalized_type": "sql-injection",
  "normalized_severity": "high",
  "status": "open",
  "location": {
    "file": "src/main/java/SearchRepository.java",
    "symbol": "SearchRepository.findByQuery"
  },
  "sources": [
    {
      "tool": "sast-scanner",
      "source_finding_id": "SAST-771",
      "rule_id": "java-sql-concatenation",
      "severity": "High"
    }
  ],
  "channels": {
    "pull_request": "annotation-linked",
    "ci": "summary-linked",
    "ide": "editor-linked"
  },
  "owner": "search-platform-team",
  "commit_sha": "4f82a1c"
}
```

Đây là schema minh họa, không phải chuẩn chung. Không nên đặt dữ liệu nhạy cảm như secret value, token hoặc payload người dùng vào finding chuẩn hóa. `channels` mô tả cách hiển thị; vòng đời issue vẫn được quản lý bởi source of truth.

## Theo dõi hiệu quả giảm lặp cảnh báo

Không nên đánh giá thành công chỉ bằng việc giảm số comment hoặc ticket. Nếu hệ thống bỏ qua cảnh báo thật, số lượng sẽ giảm nhưng chất lượng phản hồi cũng giảm. Cần đo cả mức nhiễu lẫn khả năng giữ lại vấn đề có giá trị.

| Chỉ số | Ý nghĩa | Cách diễn giải |
|---|---|---|
| Duplicate rate | Tỷ lệ bản ghi nguồn được nhận diện là trùng với hồ sơ đã có | Cao có thể cho thấy nhiều nguồn cùng phát hiện một vấn đề; cần xem chất lượng matching |
| Duplicate merge precision | Tỷ lệ các trường hợp đã gộp thực sự là cùng vấn đề sau review | Thấp cho thấy quy tắc gộp quá rộng |
| Missed duplicate rate | Tỷ lệ finding trùng bị tạo thành nhiều hồ sơ | Cao cho thấy fingerprint hoặc mapping chưa đủ tốt |
| Notifications per finding | Số thông báo gửi cho một issue trong vòng đời | Quá cao tạo nhiễu và làm giảm chú ý |
| Reopened/reintroduced rate | Tỷ lệ issue đã đóng nhưng quay lại | Có thể phản ánh sửa chưa triệt để hoặc trạng thái đồng bộ sai |
| Time to triage | Thời gian từ phát hiện đến khi có phân loại/owner | Có thể giảm khi finding có nguồn chính và ngữ cảnh rõ |
| Stale channel count | Số comment/ticket/kênh còn trạng thái cũ sau khi issue đổi trạng thái | Cao cho thấy đồng bộ lifecycle chưa tốt |
| Actionable notification ratio | Tỷ lệ thông báo dẫn đến hành động hoặc quyết định cần thiết | Thấp có thể cho thấy routing hoặc tần suất không phù hợp |

Các chỉ số cần định nghĩa mẫu số, kỳ đo và cách lấy mẫu review. Ví dụ, duplicate rate cao không tự động là xấu nếu dự án có nhiều công cụ kiểm tra bổ sung; điều cần theo dõi là số hồ sơ trùng được tạo và mức độ chính xác khi hợp nhất.

## Triển khai dedup an toàn theo từng giai đoạn

Không nên bật tự động gộp cho mọi loại finding ngay từ đầu. Có thể triển khai theo lộ trình:

1. **Kiểm kê nguồn:** liệt kê scanner, CI, IDE, bot PR, dashboard và hệ thống ticket đang gửi cảnh báo.
2. **Xác định loại finding:** phân biệt code issue, vulnerability, dependency, secret, test failure và gate status.
3. **Chọn source of truth:** quyết định nơi quản lý trạng thái chính cho từng loại.
4. **Chuẩn hóa schema:** map tool ID, rule, vị trí, severity, commit và evidence.
5. **Tạo fingerprint:** bắt đầu với các loại finding có định danh ổn định và dữ liệu đủ.
6. **Chạy ở chế độ quan sát:** đề xuất nhóm trùng nhưng chưa tự động gộp; review false match và missed match.
7. **Bật dedup cho trường hợp chắc chắn:** exact fingerprint hoặc định danh chuẩn đáng tin cậy.
8. **Dùng correlation cho trường hợp chưa chắc:** liên kết findings thay vì xóa hoặc hợp nhất hồ sơ.
9. **Chuẩn hóa routing:** chọn kênh chính, các kênh phụ chỉ hiển thị trạng thái hoặc link.
10. **Đồng bộ lifecycle:** cập nhật trạng thái, owner, resolved/reopened và xóa thông báo lỗi thời.
11. **Theo dõi metric:** kiểm tra duplicate precision, missed duplicates và notification volume.
12. **Mở rộng dần:** chỉ mở rộng loại finding và công cụ sau khi quy tắc matching đã được kiểm chứng.

## Những sai lầm cần tránh

- **Gộp chỉ vì cùng file hoặc gần dòng:** một file có thể chứa nhiều vấn đề độc lập.
- **Dùng riêng rule ID làm khóa:** cùng rule có thể phát hiện nhiều vị trí và nguyên nhân khác nhau.
- **Dùng riêng line number:** vị trí thay đổi khi code được chỉnh sửa.
- **Xóa source finding sau khi gộp:** mất bằng chứng và khả năng truy vết.
- **Đồng nhất correlation với dedup:** các finding liên quan có thể vẫn cần được xử lý riêng.
- **Tạo ticket ở mọi kênh:** cùng một vấn đề trở thành nhiều luồng công việc.
- **Đóng issue khi comment PR outdated:** vị trí comment thay đổi không chứng minh mã đã sửa.
- **Đóng issue khi scanner không còn report:** có thể do module bị bỏ qua hoặc rule bị tắt.
- **Lấy severity cao nhất mà không xem confidence:** có thể làm sai mức ưu tiên và che khác biệt nguồn.
- **Gửi thông báo ở mỗi lần retry:** cùng trạng thái không cần tạo thông báo mới.
- **Không dùng idempotency:** webhook lặp tạo nhiều ticket/comment.
- **Không đồng bộ trạng thái về source of truth:** dashboard, PR và ticket hiển thị kết quả khác nhau.
- **Gửi toàn bộ finding vào chat:** tạo nhiễu và khiến cảnh báo quan trọng bị bỏ qua.
- **Tự động gộp mọi loại finding ngay từ đầu:** quy tắc chưa được kiểm chứng có thể làm mất issue thật.

## Quy ước vận hành đề xuất

Nhóm có thể thống nhất các quy ước sau:

1. Mỗi loại finding có một nơi quản lý vòng đời chính.
2. Finding từ công cụ khác nhau được chuẩn hóa nhưng vẫn giữ ID và bằng chứng nguồn.
3. Fingerprint được thiết kế theo loại finding; không dùng riêng số dòng hoặc rule key.
4. Chỉ gộp khi có bằng chứng đủ mạnh; trường hợp liên quan nhưng chưa chắc được correlation/grouping.
5. Một issue chính có thể được hiển thị ở nhiều kênh nhưng không tạo nhiều ticket độc lập.
6. PR và CI ưu tiên link đến hồ sơ chính, cập nhật comment cũ khi finding còn tồn tại.
7. Chat/email dùng digest và escalation theo mức độ cần hành động.
8. Webhook và retry phải có idempotency để không tạo thông báo hoặc ticket trùng.
9. Trạng thái resolved cần bằng chứng; missing report, skipped scan hoặc outdated comment không tự động đóng issue.
10. Mọi quyết định gộp, liên kết, chấp nhận rủi ro và đóng issue phải truy vết được.
11. Theo dõi cả duplicate merge precision và missed duplicate rate để tránh tối ưu số lượng bằng cách bỏ sót vấn đề.

## Checklist tránh lặp cảnh báo

- [ ] Đã kiểm kê tất cả công cụ và kênh đang phát cảnh báo.
- [ ] Đã phân biệt lặp cùng finding, lặp chéo công cụ và lặp chéo kênh.
- [ ] Có schema chuẩn hóa với ID nguồn, rule, vị trí, evidence, commit và trạng thái.
- [ ] Fingerprint ổn định và phù hợp với từng loại finding.
- [ ] Không dùng riêng line number, message hoặc rule ID để gộp.
- [ ] Có quy tắc rõ ràng để phân biệt dedup, correlation và grouping.
- [ ] Source of truth cho từng loại issue đã được xác định.
- [ ] Hồ sơ chính giữ liên kết đến tất cả finding nguồn.
- [ ] PR, CI, IDE và chat có vai trò/kênh ưu tiên rõ ràng.
- [ ] Retry và webhook được xử lý idempotent.
- [ ] Trạng thái được đồng bộ; issue chỉ đóng sau khi xác minh đủ bằng chứng.
- [ ] Thông báo không thay đổi được gộp hoặc giới hạn tần suất.
- [ ] Secret và dữ liệu nhạy cảm không xuất hiện trong fingerprint, log hoặc thông báo.
- [ ] Có metric đo duplicate precision, missed duplicates và số thông báo trên mỗi finding.

## Kết luận

Tránh lặp cảnh báo cần xử lý cả định danh finding, quan hệ giữa các công cụ, nguồn quản lý trạng thái và cách phân phối thông báo. Chuẩn hóa dữ liệu và fingerprint giúp nhận diện cùng một vấn đề qua nhiều lần chạy; dedup chỉ nên áp dụng khi bằng chứng đủ mạnh, còn các finding có liên quan nhưng khác nguyên nhân nên được liên kết hoặc gom nhóm. Mỗi loại issue cần một source of truth, trong khi IDE, PR, CI, dashboard và chat đóng vai trò hiển thị phù hợp với người nhận. Khi giữ lại ID và bằng chứng gốc, đồng bộ lifecycle, dùng idempotency và đo cả cảnh báo trùng lẫn cảnh báo bị gộp nhầm, nhóm có thể giảm nhiễu mà vẫn bảo toàn những vấn đề cần được xử lý.
