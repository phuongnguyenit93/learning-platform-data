# Giữ khả năng truy nguyên khi đổi công cụ hoặc định danh phát hiện

Khi một nhóm thay đổi static analyzer, nâng phiên bản công cụ, chuyển sang nền tảng quản lý chất lượng khác hoặc cập nhật bộ rule, cùng một vấn đề có thể xuất hiện dưới một định danh mới. Ngược lại, một finding có thể biến mất khỏi báo cáo chỉ vì công cụ mới dùng cách tạo fingerprint khác, đổi tên rule hoặc thay đổi phạm vi phân tích. Nếu chỉ dựa vào ID do nhà cung cấp cấp, lịch sử xử lý, ngoại lệ và đường cơ sở (baseline) có thể bị đứt đoạn.

Khả năng truy nguyên nghĩa là nhóm có thể trả lời được một finding hiện tại liên hệ thế nào với finding trước đây, rule nào đã phát hiện nó, công cụ và cấu hình nào được dùng, ngoại lệ nào đang áp dụng, ai đã quyết định và kết quả xử lý ra sao. Điều này cần thiết để phân biệt vấn đề đã được sửa với vấn đề chỉ đổi định danh, tránh mở lại hàng loạt finding cũ hoặc vô tình cho qua rủi ro chưa được xử lý.

Trong continuous inspection, khả năng truy nguyên phải được duy trì xuyên suốt commit, pull request (PR), CI, lần nâng cấp analyzer và quá trình chuyển công cụ. Bài học này trình bày cách quản lý định danh nội bộ, fingerprint, mapping rule, baseline có phiên bản, ngoại lệ và lịch sử finding để dữ liệu vẫn có ý nghĩa khi công cụ thay đổi.

## 1. Vì sao cần khả năng truy nguyên?

Mỗi công cụ phân tích thường có mô hình dữ liệu riêng. Một nền tảng có thể dùng issue key, nền tảng khác dùng UUID; công cụ thứ ba tạo fingerprint từ rule, đường dẫn và đoạn mã. Cách đặt tên rule, severity, trạng thái và cách nhận diện finding cũng có thể khác.

Ví dụ, cùng một lỗi null dereference có thể được mô tả bằng:

- Rule key của analyzer A: NULL_DEREFERENCE.
- Rule key của analyzer B: java:S2259.
- Rule key của analyzer C: possible-null-access.
- Finding ID riêng do từng hệ thống tạo.
- Fingerprint khác nhau do vị trí hoặc cách chuẩn hóa mã.

Nếu nhóm chỉ lưu ID bên ngoài, việc chuyển công cụ có thể khiến finding cũ trông như đã biến mất và một finding mới xuất hiện. Dashboard có thể báo số lượng issue giảm, trong khi vấn đề thật vẫn còn nguyên.

Khả năng truy nguyên giúp:

- Giữ lịch sử của một vấn đề qua nhiều phiên bản công cụ.
- Biết finding mới là vấn đề mới hay cùng vấn đề đã được phát hiện trước.
- Giữ liên kết giữa finding, PR, commit, debt item và quyết định ngoại lệ.
- Xác định ngoại lệ nào còn phù hợp sau khi rule hoặc analyzer thay đổi.
- So sánh baseline trước và sau migration một cách có căn cứ.
- Tránh báo cáo sai về số finding đã sửa, mới phát sinh hoặc tái xuất hiện.
- Điều tra vì sao quality gate thay đổi trạng thái sau khi nâng công cụ.

Khả năng truy nguyên không có nghĩa mọi finding phải giữ nguyên một ID bên ngoài. Nó có nghĩa hệ thống của nhóm có đủ dữ liệu và quy tắc đối chiếu để giải thích mối quan hệ giữa các bản ghi.

## 2. Phân biệt các loại định danh

Một finding thường có nhiều định danh cùng lúc. Cần hiểu vai trò của từng loại và không dùng chúng thay thế cho nhau.

| Định danh | Được tạo bởi | Mục đích |
|---|---|---|
| Internal finding ID | Hệ thống quản lý nội bộ của nhóm | Định danh bản ghi vấn đề xuyên công cụ |
| Tool issue ID | Analyzer hoặc nền tảng cụ thể | Truy xuất finding trong công cụ nguồn |
| Rule key | Bộ rule của analyzer | Xác định quy tắc đã phát hiện vấn đề |
| Fingerprint | Công cụ hoặc lớp tích hợp | Ghép finding qua các lần phân tích |
| Location | Repository và vị trí mã | Chỉ ra nơi finding được quan sát |
| Commit SHA | Version control | Xác định revision chứa mã được phân tích |
| Analysis ID | Dịch vụ phân tích | Xác định một lần chạy analyzer |
| Exception ID | Quy trình quản lý ngoại lệ | Định danh quyết định chấp nhận hoặc loại trừ |
| Baseline ID | Quy trình quản lý baseline | Định danh snapshot hoặc phiên bản đường cơ sở |

### 2.1. Internal finding ID

Internal finding ID là định danh ổn định do hệ thống quản lý của nhóm tạo. Nó không phụ thuộc trực tiếp vào nhà cung cấp analyzer.

Ví dụ một bản ghi nội bộ có thể mang ID như FIND-2026-00482. ID này giữ nguyên khi finding được liên kết với tool issue ID mới sau migration, miễn là nhóm có đủ bằng chứng đó vẫn là cùng một vấn đề logic.

Internal ID không thay thế ID nguồn. Cần lưu cả hai để người dùng có thể mở finding trong analyzer tương ứng và kiểm tra dữ liệu gốc.

### 2.2. Tool issue ID

Tool issue ID chỉ có ý nghĩa trong phạm vi công cụ và project tương ứng. Một số công cụ giữ ID ổn định qua lần phân tích; công cụ khác có thể tạo lại khi đổi rule, branch, project key hoặc fingerprint.

Cần lưu thông tin namespace đi kèm:

- Tên và loại công cụ.
- Tổ chức, project hoặc repository key trong công cụ.
- Phiên bản công cụ.
- Tool issue ID.
- Analysis ID hoặc thời điểm lần đầu quan sát.
- Trạng thái cuối cùng trong nguồn.

Không nên giả định một tool issue ID là duy nhất trên toàn tổ chức nếu tài liệu công cụ chỉ bảo đảm duy nhất trong một project.

### 2.3. Rule key

Rule key cho biết loại điều kiện đã được kiểm tra. Khi chuyển công cụ, một quy tắc có thể được đổi tên, tách thành nhiều rule hoặc gộp với rule khác.

Vì vậy, rule key cần đi cùng namespace của analyzer và phiên bản rule set. Chuỗi tên giống nhau không chứng minh hai rule có cùng phạm vi phát hiện; hai key khác nhau cũng không chứng minh chúng hoàn toàn không liên quan.

### 2.4. Fingerprint

Fingerprint là dấu vân tay dùng để nhận diện finding giữa các lần phân tích. Nó có thể được tạo từ một số yếu tố:

- Rule key hoặc loại vấn đề đã chuẩn hóa.
- Đường dẫn tương đối trong repository.
- Vị trí hoặc vùng mã liên quan.
- Đoạn mã đã chuẩn hóa.
- Symbol, method hoặc tên API.
- Source/sink hoặc luồng dữ liệu.
- Một phần ngữ cảnh cú pháp.

Fingerprint giúp ghép kết quả khi tool issue ID thay đổi. Tuy nhiên, nó không phải định danh hoàn hảo. Đổi tên file, di chuyển method, format mã, thay rule hoặc sửa một phần logic có thể làm fingerprint thay đổi dù vấn đề vẫn còn.

Không nên tự xây một fingerprint đơn giản chỉ bằng file path và dòng mã rồi coi nó là duy nhất. Nhiều finding có thể nằm cùng dòng; dòng có thể dịch chuyển; một finding có thể kéo dài qua nhiều vị trí.

## 3. Thiết kế lớp định danh nội bộ

Nếu cần giữ lịch sử qua nhiều công cụ, nên có một lớp dữ liệu nội bộ tách biệt khỏi mô hình riêng của analyzer.

Một bản ghi finding có thể gồm:

~~~yaml
finding:
  internal_id: FIND-2026-00482
  repository: order-service
  component: src/orders/OrderService.ts
  normalized_type: null-dereference
  status: open

  source:
    tool: analyzer-a
    tool_version: 8.4
    project_key: order-service-main
    issue_id: ISSUE-18429
    rule_key: NULL_DEREFERENCE
    rule_set_version: 2026.04
    analysis_id: ANALYSIS-7721

  location:
    path: src/orders/OrderService.ts
    symbol: OrderService.submit
    start_line: 84
    end_line: 86

  fingerprint:
    algorithm: finding-fingerprint-v2
    value: 9a4d...example

  first_seen_commit: 8a4f2c1
  last_seen_commit: b71d992
  first_seen_at: 2026-04-10T09:30:00Z
  last_seen_at: 2026-12-12T15:20:00Z
~~~

Đây là cấu trúc khái niệm để minh họa. Hệ thống thật cần tuân theo schema và quy tắc bảo mật dữ liệu của nền tảng đang dùng.

### 3.1. Tách identity khỏi observation

Một cách thiết kế hữu ích là phân biệt:

- **Finding identity:** vấn đề logic mà nhóm đang theo dõi.
- **Observation:** lần một công cụ phát hiện vấn đề trên một revision cụ thể.

Một finding nội bộ có thể có nhiều observation:

| Internal finding | Tool | Analysis | Commit | Kết quả |
|---|---|---|---|---|
| FIND-00482 | Analyzer A | A-101 | Commit X | Open |
| FIND-00482 | Analyzer A | A-108 | Commit Y | Open |
| FIND-00482 | Analyzer B | B-021 | Commit Z | Matched |
| FIND-00482 | Analyzer B | B-025 | Commit W | Resolved |

Mô hình này giúp giữ lịch sử từng lần chạy. Nếu chỉ cập nhật một bản ghi finding với trạng thái mới nhất, nhóm có thể mất bằng chứng về thời điểm, công cụ và commit đã quan sát vấn đề.

### 3.2. Lưu liên kết nguồn theo thời gian

Khi một finding nội bộ được ghép với một issue ID mới, không nên xóa liên kết cũ. Lưu lịch sử ánh xạ:

- Tool và project namespace.
- External issue ID.
- Internal finding ID.
- Thời điểm liên kết bắt đầu và kết thúc.
- Cách ghép: exact ID, fingerprint, semantic match hay review thủ công.
- Mức độ tin cậy.
- Người hoặc quy trình phê duyệt nếu ghép thủ công.

Nhờ vậy, người điều tra có thể mở cả báo cáo cũ lẫn báo cáo mới và hiểu vì sao chúng được xem là cùng một vấn đề.

## 4. Ghép finding khi định danh thay đổi

Khi nhận báo cáo mới, lớp tích hợp cần xác định finding nào đã tồn tại và finding nào thực sự mới. Việc ghép nên dùng nhiều tín hiệu, theo thứ tự từ chắc chắn đến ít chắc chắn.

### 4.1. Ưu tiên exact identifier trong cùng namespace

Nếu cùng công cụ, cùng project namespace và tool issue ID được tài liệu bảo đảm ổn định, có thể dùng ID này làm tín hiệu ghép mạnh nhất.

Không dùng exact ID khi:
- Project key đã đổi và phạm vi namespace không còn tương đương.
- Công cụ đã reset hoặc import lại project.
- Issue ID có thể được tái sử dụng theo tài liệu nguồn.
- Finding đến từ một analyzer khác.

### 4.2. Dùng fingerprint khi ID nguồn không ổn định

Nếu external ID thay đổi, fingerprint có thể giúp tìm ứng viên. Nên so sánh nhiều thuộc tính:

- Loại vấn đề đã chuẩn hóa.
- Rule mapping.
- Repository và component.
- Symbol hoặc method.
- Vùng mã liên quan.
- Nội dung hoặc cấu trúc đã chuẩn hóa.
- Source/sink nếu là security finding.

Một fingerprint trùng khớp không phải lúc nào cũng đủ. Nếu một file có nhiều finding cùng loại, việc ghép chỉ bằng rule và path có thể liên kết nhầm.

### 4.3. Ghép theo ngữ nghĩa

Khi chuyển công cụ, rule key và fingerprint thường khác nhau. Có thể cần semantic matching dựa trên:

- Mẫu lỗi hoặc weakness được phát hiện.
- Source và sink.
- Symbol và đường dữ liệu.
- Vị trí logic trong AST hoặc call graph.
- Bằng chứng và mô tả finding.
- Mức độ và phạm vi ảnh hưởng.

Ví dụ, hai analyzer cùng phát hiện dữ liệu không tin cậy đi vào truy vấn SQL. Một tool có thể gắn rule về SQL injection, tool khác gắn rule về tainted query construction. Nếu cả hai mô tả cùng source, sink và luồng dữ liệu, chúng có thể là cùng một vấn đề logic.

Ngược lại, hai rule đều có tên chứa “SQL” nhưng một rule kiểm tra injection, rule kia kiểm tra truy vấn thiếu timeout. Chúng không phải cùng finding chỉ vì tên gần nhau.

### 4.4. Ghép thủ công khi cần

Nếu bằng chứng chưa đủ, đưa ứng viên vào hàng đợi review. Người có chuyên môn có thể so sánh code context, luồng dữ liệu và lịch sử xử lý rồi quyết định:

- Cùng một finding.
- Hai finding riêng.
- Finding cũ đã được sửa, finding mới phát sinh.
- Chưa đủ bằng chứng, cần giữ trạng thái chưa xác định.

Không nên tự động gộp các finding có độ tin cậy thấp chỉ để dashboard không tăng số lượng.

### 4.5. Quy tắc ghép gợi ý

| Mức bằng chứng | Điều kiện | Hành động |
|---|---|---|
| Rất cao | Exact ID trong cùng namespace ổn định | Ghép tự động |
| Cao | Fingerprint và rule mapping khớp, vị trí/symbol tương thích | Có thể ghép tự động theo chính sách |
| Trung bình | Semantic type và code context tương đồng | Đưa review hoặc ghép có kiểm soát |
| Thấp | Chỉ cùng tên rule hoặc cùng file | Không tự động ghép |
| Mâu thuẫn | Finding mới khác source/sink hoặc điều kiện rủi ro | Giữ bản ghi riêng |

Ngưỡng tự động cần được hiệu chỉnh bằng dữ liệu migration thực tế. Nếu hệ thống không thể đưa ra độ tin cậy có căn cứ, nên dùng phân loại định tính thay vì phần trăm giả.

## 5. Mapping rule giữa các công cụ

Mapping rule là bảng liên kết các quy tắc tương đương hoặc có quan hệ giữa bộ rule của hai công cụ. Nó rất quan trọng khi thay analyzer hoặc hợp nhất báo cáo từ nhiều nguồn.

### 5.1. Mapping không nhất thiết là một-một

Một rule cũ có thể được tách thành nhiều rule mới. Nhiều rule cũ có thể được gộp thành một rule mới. Một rule có thể không có tương đương trong công cụ mới.

Ví dụ:

| Analyzer cũ | Analyzer mới | Quan hệ | Ghi chú |
|---|---|---|---|
| LEGACY_NULL_CHECK | null-dereference | Gần tương đương | Cần kiểm tra ngữ cảnh ngôn ngữ |
| SQL_TAINT | sql-injection | Một phần tương đương | Tool mới có thêm phân tích source/sink |
| UNSAFE_REFLECTION | dynamic-invocation, unsafe-reflection | Một thành nhiều | Tách theo kiểu sink |
| STYLE_LONG_METHOD | method-size | Gần tương đương | Ngưỡng và cách đếm có thể khác |
| CUSTOM_AUTH_RULE | Không có | Không ánh xạ | Cần rule tùy chỉnh hoặc kiểm tra khác |

Không nên ghi “equivalent=true” nếu chỉ dựa trên tên hoặc mô tả ngắn. Cần xem định nghĩa, phạm vi phát hiện, tham số, ngôn ngữ và false positive.

### 5.2. Mapping có phiên bản

Bảng mapping cần có phiên bản và thời điểm hiệu lực. Khi rule mới thay đổi định nghĩa, mapping cũ có thể không còn đúng.

Một record mapping có thể chứa:

~~~yaml
rule_mapping:
  mapping_id: MAP-2026-014
  mapping_version: 3
  from:
    tool: analyzer-a
    rule_key: SQL_TAINT
    rule_set_version: 2025.11
  to:
    tool: analyzer-b
    rule_key: sql-injection
    rule_set_version: 2026.06
  relation: partial-equivalent
  confidence: reviewed
  scope:
    languages:
      - typescript
    frameworks:
      - express
  rationale: >
    Cả hai rule phát hiện dữ liệu không tin cậy đi vào truy vấn SQL,
    nhưng analyzer mới có thêm nguồn dữ liệu và mô hình sink.
  reviewed_by: security-quality-owner
  effective_from: 2026-06-01
~~~

Cấu trúc trên là ví dụ khái niệm. Các giá trị người phê duyệt và thời gian cần được ghi theo quy trình thực tế của nhóm.

### 5.3. Phân loại quan hệ mapping

Có thể dùng các loại:

- **Equivalent:** phạm vi và điều kiện phát hiện tương đương trong phạm vi đã xác minh.
- **Partial equivalent:** chỉ một phần trường hợp được bao phủ.
- **Broader:** rule mới phát hiện thêm trường hợp.
- **Narrower:** rule mới có phạm vi hẹp hơn.
- **Split:** một rule cũ được chia thành nhiều rule.
- **Merged:** nhiều rule cũ được hợp nhất.
- **No mapping:** không có quy tắc tương ứng.
- **Unknown:** chưa đủ thông tin để kết luận.

Quan hệ này giúp tránh so sánh số lượng finding giữa hai công cụ như thể chúng đo cùng một tập vấn đề.

### 5.4. Giữ lại rule key cũ như alias

Khi rule bị đổi tên hoặc thay thế, có thể lưu alias để tra cứu lịch sử. Alias không nên thay thế rule key hiện hành; nó chỉ giúp truy ngược các finding cũ và mapping migration.

Cần lưu:
- Rule key cũ và namespace.
- Rule key mới.
- Phiên bản bắt đầu/kết thúc hiệu lực.
- Quan hệ thay thế.
- Lý do đổi.
- Liên kết tài liệu hoặc release note của analyzer nếu có.

## 6. Quản lý baseline qua các lần phân tích

Baseline là mốc tham chiếu dùng để phân biệt vấn đề đã tồn tại với vấn đề mới. Khi công cụ hoặc cách định danh thay đổi, baseline cần được quản lý như dữ liệu có phiên bản.

### 6.1. Baseline snapshot

Một baseline nên ghi:

- Repository và branch.
- Commit SHA.
- Analysis ID.
- Tool và phiên bản analyzer.
- Quality profile và revision.
- Rule set version.
- Phạm vi tệp và exclusion.
- Các metric được thu thập.
- Finding identity và observation.
- Thời điểm tạo.

Nếu chỉ lưu số lượng issue hoặc tỷ lệ coverage, nhóm sẽ khó xác định finding cụ thể nào đã tồn tại.

### 6.2. Baseline theo mã mới và mã cũ

Một cách triển khai phổ biến là giữ baseline cho nợ cũ và áp dụng gate chặt hơn cho finding mới. Khi PR thay đổi mã, hệ thống so sánh kết quả hiện tại với baseline phù hợp.

Cần đảm bảo:
- Baseline thuộc cùng repository và nhánh hoặc có quy tắc chuyển nhánh rõ.
- So sánh cùng commit ancestry hoặc có cách xác định phạm vi thay đổi.
- Rule mapping đủ tin cậy nếu công cụ thay đổi.
- Finding cũ không bị coi là mới chỉ vì ID nguồn đổi.
- Finding mới không bị coi là cũ chỉ vì fingerprint quá rộng và ghép nhầm.

### 6.3. Không tự động cập nhật baseline chỉ vì analyzer chạy xong

Nếu baseline tự động được ghi đè sau mỗi lần chạy, finding mới có thể bị hấp thụ vào đường cơ sở và không còn bị gate phát hiện.

Cập nhật baseline cần:
- Xác định lý do: thay đổi nhánh chính, migration tool, thay đổi phạm vi hoặc quyết định chính sách.
- So sánh số liệu và danh sách finding trước/sau.
- Review finding mới, finding mất và finding được ghép.
- Ghi người hoặc quy trình phê duyệt.
- Lưu baseline cũ để audit và rollback.
- Ghi revision mới cùng metadata đầy đủ.

### 6.4. Baseline migration

Khi chuyển analyzer, không nên tạo baseline mới rồi bỏ baseline cũ ngay. Hãy lưu cả hai, mapping và kết quả đối chiếu trong giai đoạn chuyển tiếp.

Baseline cũ giúp trả lời:
- Finding nào đã được biết trước?
- Ngoại lệ nào đang có hiệu lực?
- Vấn đề nào đã được xác nhận hoặc sửa?
- Metric cũ được đo trên phạm vi nào?

Baseline mới cho biết công cụ mới phát hiện gì. Mapping nối hai tập dữ liệu để giữ lịch sử.

## 7. Chuyển công cụ mà không làm đứt lịch sử

Một migration analyzer nên được thực hiện như một thay đổi có kiểm soát đối với hệ thống đo lường.

### 7.1. Chuẩn bị trước migration

Trước khi chạy công cụ mới:

1. Chụp baseline hiện tại.
2. Export danh sách finding, rule key, severity, trạng thái và ngoại lệ.
3. Lưu phiên bản tool, profile và rule set.
4. Xác định phạm vi repository và branch.
5. Xác định rule cũ cần mapping.
6. Chọn một tập repository hoặc module đại diện.
7. Thống nhất cách so sánh kết quả và tiêu chí thành công.

Không nên xóa project cũ hoặc đóng hàng loạt finding trước khi đã lưu dữ liệu cần thiết.

### 7.2. Chạy song song trong giai đoạn chuyển tiếp

Có thể chạy analyzer cũ và mới trên cùng commit trong một khoảng thời gian. Điều này giúp:

- So sánh độ bao phủ rule.
- Tìm finding mới chỉ công cụ mới phát hiện.
- Phát hiện finding cũ không còn được nhận diện.
- Đánh giá false positive và hiệu năng.
- Xác minh mapping và fingerprint.
- Kiểm tra ngoại lệ có còn áp dụng đúng không.

Hai công cụ không cần tạo kết quả giống hệt nhau. Mục tiêu là hiểu phần chênh lệch và xác định các rủi ro chưa được bao phủ.

### 7.3. Phân loại chênh lệch

| Chênh lệch | Cách diễn giải | Hành động |
|---|---|---|
| Finding cũ và mới ghép được | Cùng vấn đề logic với định danh khác | Giữ internal ID và thêm observation mới |
| Finding mới không có trong tool cũ | Rule mới hoặc phạm vi phân tích rộng hơn | Xác minh là vấn đề mới hay trước đây chưa phát hiện |
| Finding cũ không xuất hiện trong tool mới | Rule bị bỏ, phạm vi hẹp hoặc vấn đề đã được sửa | Điều tra, không tự động đóng |
| Nhiều finding cũ thành một finding mới | Tool mới gộp rule hoặc thay cách báo cáo | Giữ liên kết nhiều-một và lịch sử |
| Một finding cũ thành nhiều finding mới | Tool mới tách rule hoặc vị trí | Giữ quan hệ một-nhiều |
| Severity khác nhau | Mô hình phân loại khác | Mapping severity và review rủi ro |
| Fingerprint không khớp | Cách nhận diện thay đổi | Semantic match hoặc review thủ công |

### 7.4. Chuyển gate theo giai đoạn

Trong thời gian song song, có thể giữ công cụ cũ làm nguồn gate chính, còn công cụ mới chạy ở chế độ quan sát. Sau khi mapping và phạm vi được xác minh, chuyển gate sang công cụ mới theo từng repository.

Không nên bật chế độ chặn ngay trên toàn tổ chức nếu chưa hiểu false positive, thời gian chạy và rule coverage. Cũng không nên để giai đoạn quan sát kéo dài vô thời hạn; cần owner và điều kiện kết thúc migration.

### 7.5. Kết thúc migration

Khi chuyển xong:
- Giữ dữ liệu và report cũ ở chế độ tra cứu.
- Lưu mapping version cuối.
- Ghi mốc commit và ngày chuyển gate.
- Xác nhận ngoại lệ được chuyển hoặc xem xét lại.
- Xác nhận baseline mới được phê duyệt.
- Thông báo nguồn dữ liệu chính thức cho PR/CI.
- Theo dõi finding tái xuất hiện và metric bất thường sau chuyển đổi.

## 8. Ngoại lệ phải gắn với định danh ổn định

Một ngoại lệ (exception) có thể được tạo cho finding cụ thể, rule, file, module hoặc một phạm vi được phép. Khi tool issue ID hoặc rule key đổi, ngoại lệ có nguy cơ mất liên kết hoặc áp dụng nhầm.

### 8.1. Không chỉ lưu external issue ID

Nếu exception chỉ lưu tool issue ID, khi migration tạo issue ID mới, hệ thống có thể không còn tìm thấy ngoại lệ. Nếu tool tái sử dụng ID trong namespace khác, ngoại lệ còn có thể áp dụng nhầm.

Nên lưu:
- Exception ID nội bộ.
- Internal finding ID hoặc scope ổn định.
- External issue ID và namespace tại thời điểm tạo.
- Rule key và phiên bản rule.
- Repository, path, symbol hoặc phạm vi.
- Lý do và bằng chứng.
- Người tạo và người phê duyệt.
- Ngày tạo, ngày hết hạn và điều kiện review.
- Biện pháp giảm thiểu.
- Lịch sử thay đổi và trạng thái.

### 8.2. Ngoại lệ theo finding và ngoại lệ theo rule

Hai loại ngoại lệ có phạm vi rất khác:

- **Finding-level exception:** áp dụng cho một vấn đề cụ thể.
- **Rule-level exception:** áp dụng cho mọi finding từ một rule trong phạm vi xác định.

Rule-level exception có tác động rộng hơn và cần review chặt hơn. Nếu chỉ một vị trí là false positive, không nên tắt rule cho toàn repository.

### 8.3. Ngoại lệ không tự động chuyển sang rule mới

Giả sử rule cũ phát hiện một trường hợp null dereference. Rule mới tách thành hai rule: null access trên field và null access qua method return. Ngoại lệ cũ có thể chỉ phù hợp với một trong hai rule mới.

Khi mapping một rule thành nhiều rule, cần xem xét từng ngoại lệ:
- Phạm vi ngoại lệ cũ có còn đúng không?
- Rule mới có phát hiện thêm trường hợp ngoài phạm vi cũ không?
- Bằng chứng cũ còn hiệu lực không?
- Người phê duyệt có cần xem xét lại không?

Không nên sao chép toàn bộ ngoại lệ sang mọi rule mới chỉ vì chúng có quan hệ mapping.

### 8.4. Expiration và review

Ngoại lệ nên có ngày xem xét lại hoặc điều kiện hết hiệu lực. Khi công cụ, rule, code path hoặc framework thay đổi, cần đánh giá lại. Ngoại lệ vĩnh viễn không có owner dễ trở thành cơ chế che finding.

## 9. Quản lý trạng thái finding qua thời gian

Trạng thái finding cần phản ánh cả quá trình xử lý và mối quan hệ với các observation mới.

Một mô hình có thể gồm:

| Trạng thái | Ý nghĩa |
|---|---|
| Open | Vấn đề đã được xác nhận và còn tồn tại |
| New | Lần đầu xuất hiện trong phạm vi baseline hiện hành |
| Confirmed | Finding đã được người có trách nhiệm xác minh |
| In progress | Đang xử lý |
| Fixed | Nguyên nhân đã được khắc phục và có bằng chứng |
| False positive | Finding không phản ánh vấn đề thật |
| Accepted risk | Vấn đề có thật nhưng được chấp nhận có kiểm soát |
| Reopened | Vấn đề đã đóng nhưng xuất hiện lại |
| Unmatched | Observation mới chưa ghép được với finding lịch sử |
| Not observed | Không xuất hiện trong lần phân tích hiện tại; chưa đủ căn cứ kết luận đã sửa |

Tên trạng thái trong hệ thống thực tế có thể khác. Quan trọng là không đánh đồng “không còn được quan sát” với “đã được sửa”.

### 9.1. Không tự động chuyển sang Fixed khi finding biến mất

Finding có thể không xuất hiện vì:
- Mã đã được sửa.
- File bị loại khỏi phạm vi.
- Rule bị tắt hoặc đổi key.
- Analyzer không còn hỗ trợ ngôn ngữ.
- Build hoặc test không chạy đủ.
- Fingerprint thay đổi.
- Phân tích thất bại hoặc thiếu artifact.

Chỉ nên kết luận Fixed khi có bằng chứng thích hợp, chẳng hạn diff sửa nguyên nhân và phân tích mới trên đúng commit.

### 9.2. Reopened và recurrence

Một vấn đề có thể tái xuất hiện sau khi đã được sửa:
- Code cũ được đưa trở lại.
- Một thay đổi mới tạo cùng điều kiện lỗi ở vị trí khác.
- Một bản sửa trước đó chưa xử lý đầy đủ nguyên nhân.
- Tool mới phát hiện phần còn lại của cùng vấn đề.

Cần phân biệt:
- **Reopened:** cùng finding logic đã được đóng nhưng điều kiện ban đầu xuất hiện lại.
- **New related finding:** vấn đề mới cùng loại hoặc cùng nguyên nhân rộng hơn.
- **Unmatched:** chưa đủ dữ liệu để xác định mối quan hệ.

Giữ internal ID và lịch sử trạng thái giúp tránh tính một vấn đề là mới nhiều lần hoặc che đi sự tái diễn.

## 10. Giữ liên kết với commit, PR và debt item

Khả năng truy nguyên không dừng ở tool issue ID. Finding cần liên kết với thay đổi mã và quyết định xử lý.

Một record hoặc hệ thống liên kết nên lưu:
- Commit SHA lần đầu phát hiện.
- Commit SHA gần nhất còn quan sát.
- PR tạo ra hoặc sửa finding.
- Analysis ID và report URL.
- Người review và quyết định.
- Debt item liên quan.
- Exception ID nếu có.
- Commit xác minh fixed.
- Baseline chứa observation.

Khi một PR sửa finding, nên lưu liên kết giữa internal finding ID và commit sửa. Nếu finding biến mất trong lần scan sau, nhóm có thể xác minh đúng commit đã xử lý nó.

Với finding được chuyển sang accepted risk, cần giữ liên kết đến quyết định và người phê duyệt. Nếu PR sau đó thay đổi code path hoặc mở rộng phạm vi, ngoại lệ cần được xem xét lại.

## 11. Ví dụ: giữ finding khi chuyển từ analyzer A sang analyzer B

Giả sử analyzer A đang báo một finding về SQL injection trong OrderRepository. Nhóm chuẩn bị chuyển sang analyzer B.

### 11.1. Trước chuyển đổi

Bản ghi cũ:

~~~yaml
tool: analyzer-a
project: order-service
issue_id: A-18429
rule_key: SQL_TAINT
path: src/orders/OrderRepository.ts
symbol: OrderRepository.findByEmail
commit: 8a4f2c1
status: open
~~~

Hệ thống nội bộ đã gán:

~~~yaml
internal_finding_id: FIND-2026-00482
normalized_type: sql-injection
~~~

### 11.2. Sau khi chạy analyzer B

Analyzer B tạo:

~~~yaml
tool: analyzer-b
project: order-service-main
issue_id: B-77102
rule_key: sql-injection
path: src/orders/OrderRepository.ts
symbol: OrderRepository.findByEmail
commit: 8a4f2c1
status: open
~~~

Tool issue ID và rule key đều khác, nhưng repository, symbol, source/sink và code context tương thích. Mapping rule đã được review là partial-equivalent nhưng bao phủ trường hợp này.

### 11.3. Kết quả đối chiếu

Nhóm liên kết B-77102 với FIND-2026-00482, đồng thời giữ A-18429 trong lịch sử nguồn. Không tạo một finding nội bộ mới chỉ vì analyzer B cấp ID khác.

Nếu analyzer B còn phát hiện một đường dữ liệu khác trong cùng method, nhóm tạo finding nội bộ riêng hoặc liên kết như một finding liên quan sau khi xác minh. Không gộp tất cả vấn đề trong cùng method thành một bản ghi.

### 11.4. Sau khi sửa

PR chuyển truy vấn sang parameterized query và thêm test với đầu vào đặc biệt. Analyzer B chạy lại trên commit mới, không còn phát hiện finding. Hệ thống lưu:
- Commit sửa.
- Kết quả test.
- Analysis ID mới.
- Observation cuối.
- Trạng thái internal finding chuyển Fixed.
- External issue ID cũ và mới cùng được giữ để tra cứu.

Nhờ đó, báo cáo lịch sử không nhầm việc đổi công cụ với việc sửa lỗi.

## 12. Kiểm soát chất lượng dữ liệu khi migration

Dữ liệu finding có thể bị trùng, thiếu hoặc ghép sai khi nhập từ nhiều công cụ.

### 12.1. Phát hiện duplicate

Có thể tìm ứng viên trùng theo:
- Cùng internal finding ID.
- Cùng external issue ID trong namespace.
- Fingerprint trùng.
- Cùng repository, symbol, loại vấn đề và vùng mã.
- Cùng source/sink hoặc luồng dữ liệu.

Không nên tự động xóa bản ghi trùng nếu chúng có thể là hai vấn đề độc lập. Hãy lưu quan hệ duplicate/same-as và giữ audit trail.

### 12.2. Xử lý unmatched finding

Finding không ghép được cần được giữ ở trạng thái unmatched hoặc pending review. Đừng tự động coi nó là new nếu công cụ cũ không có rule tương đương; cũng đừng coi là old chỉ vì nó nằm trong một file đã có nhiều finding.

Cần phân loại:
- Rule mới hoặc phạm vi mới.
- Finding cũ có fingerprint thay đổi.
- Finding cũ đã sửa nhưng xuất hiện lại.
- Finding do thay đổi cấu hình.
- Finding cần review thủ công.

### 12.3. Đối chiếu số liệu tổng hợp

Trong migration, có thể so sánh:
- Tổng finding nguồn và đích.
- Số finding ghép được.
- Số unmatched.
- Số finding mới chỉ ở công cụ mới.
- Số finding cũ không còn xuất hiện.
- Số ngoại lệ giữ được liên kết.
- Số rule mapping đã review.
- Phân bố severity trước và sau.

Số lượng khác nhau không nhất thiết là lỗi migration. Cần giải thích phần chênh lệch bằng mapping, rule coverage và phạm vi đo.

## 13. Quyền sở hữu và audit trail

Một hệ thống truy nguyên cần có owner cho mapping, baseline và exception.

Có thể phân vai:
- **Quality/platform owner:** quản lý schema nội bộ, baseline và migration.
- **Security owner:** review mapping và ngoại lệ cho finding bảo mật.
- **Repository maintainer:** xác nhận vị trí, symbol và hành vi trong codebase.
- **Analyzer administrator:** quản lý project key, profile và cấu hình tool.
- **Reviewer:** xác nhận finding được ghép hoặc đóng theo bằng chứng.

Audit trail nên lưu:
- Ai tạo hoặc sửa mapping.
- Giá trị trước và sau.
- Lý do và bằng chứng.
- Thời điểm và phiên bản.
- Ai phê duyệt.
- Finding hoặc exception bị ảnh hưởng.
- Baseline nào được tạo hoặc thay thế.

Không nên cho phép sửa lịch sử trực tiếp mà không có bản ghi. Nếu cần điều chỉnh sai sót, tạo sự kiện sửa đổi có thể truy vết thay vì xóa dấu vết cũ.

## 14. Những lỗi thường gặp khi đổi công cụ hoặc định danh

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ lưu tool issue ID | Lịch sử đứt khi ID thay đổi | Dùng internal finding ID và lưu ID nguồn |
| Ghép theo tên rule | Gộp nhầm các vấn đề khác nhau | Mapping theo định nghĩa, phạm vi và bằng chứng |
| Ghép chỉ theo file path | Nhiều finding trong cùng file bị nhập nhầm | Kết hợp symbol, fingerprint và semantic context |
| Tạo baseline mới rồi bỏ baseline cũ | Mất lịch sử và ngoại lệ | Giữ snapshot cũ, mapping và audit trail |
| Coi finding biến mất là Fixed | Có thể chỉ do rule hoặc scope đổi | Xác minh diff và scan đúng commit |
| Chuyển mọi exception sang rule mới | Ngoại lệ có thể mở rộng ngoài ý định | Review từng exception theo quan hệ mapping |
| So sánh severity như nhau giữa tool | Ưu tiên rủi ro sai | Xây severity mapping có tài liệu |
| Bỏ qua unmatched | Mất vấn đề hoặc tăng số liệu giả | Giữ hàng đợi review và giải quyết có kiểm soát |
| Không lưu analyzer/profile version | Không giải thích được khác biệt | Ghi metadata theo từng analysis |
| Gộp finding liên quan thành một bản ghi | Mất vị trí và vòng đời riêng | Dùng quan hệ related-to/same-as |
| Tự động đóng issue khi import | Che finding chưa xác minh | Chỉ đóng sau khi có bằng chứng |
| Không lưu lịch sử mapping | Không thể giải thích quyết định cũ | Version hóa và audit mọi thay đổi |

## 15. Checklist giữ khả năng truy nguyên

- [ ] Mỗi finding có internal ID ổn định do hệ thống quản lý tạo.
- [ ] Tool issue ID được lưu cùng tool và project namespace.
- [ ] Rule key gắn với analyzer và phiên bản rule set.
- [ ] Fingerprint có thuật toán và phiên bản rõ ràng.
- [ ] Finding identity được tách khỏi observation theo từng analysis.
- [ ] Lịch sử external ID và mapping được giữ lại.
- [ ] Rule mapping phân biệt equivalent, partial, broader, narrower, split và merged.
- [ ] Mapping có rationale, scope, version và reviewer.
- [ ] Baseline lưu commit, analyzer, profile, rule set và phạm vi.
- [ ] Baseline cũ được giữ lại khi migration.
- [ ] Finding unmatched không tự động bị đóng hoặc gộp.
- [ ] Finding biến mất không tự động được coi là Fixed.
- [ ] Exception liên kết với internal finding hoặc scope ổn định.
- [ ] Exception được review khi rule mapping hoặc công cụ thay đổi.
- [ ] False positive và accepted risk được phân biệt.
- [ ] Commit, PR, analysis, debt item và exception có liên kết truy vết.
- [ ] Migration có giai đoạn chạy song song và đối chiếu chênh lệch.
- [ ] Số liệu trước/sau được diễn giải theo phạm vi và định nghĩa metric.
- [ ] Mapping, baseline và exception có owner cùng audit trail.
- [ ] Kết quả migration được xác minh trước khi ngừng công cụ cũ.

Giữ khả năng truy nguyên khi đổi công cụ hoặc định danh phát hiện đòi hỏi một lớp identity ổn định, lịch sử observation, mapping rule có phiên bản và baseline được lưu đầy đủ. Tool issue ID và fingerprint là tín hiệu hữu ích nhưng có phạm vi và giới hạn riêng; không nên dùng chúng như bằng chứng duy nhất rằng hai finding là cùng một vấn đề. Khi nhóm đối chiếu theo ngữ nghĩa, giữ ngoại lệ gắn với phạm vi ổn định, không tự động đóng finding biến mất và lưu audit trail cho mỗi quyết định, dữ liệu chất lượng vẫn có thể giải thích và so sánh qua nhiều lần phân tích, nâng cấp analyzer và migration.

