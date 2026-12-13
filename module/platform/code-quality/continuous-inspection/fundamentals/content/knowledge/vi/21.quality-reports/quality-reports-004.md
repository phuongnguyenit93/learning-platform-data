# Phân nhóm theo mô-đun, loại vấn đề và mức ưu tiên

Báo cáo continuous inspection có thể chứa hàng trăm hoặc hàng nghìn finding cùng nhiều metric như coverage, duplication và complexity. Nếu chỉ hiển thị một danh sách dài hoặc một tổng số toàn dự án, nhóm khó biết vấn đề tập trung ở đâu, loại rủi ro nào đang tăng và việc gì cần xử lý trước. Phân nhóm theo mô-đun, loại vấn đề và mức ưu tiên giúp chuyển dữ liệu phân tích thành danh sách hành động có chủ sở hữu.

Ba chiều này trả lời ba câu hỏi khác nhau:

- **Mô-đun:** vấn đề nằm ở đâu và nhóm nào chịu trách nhiệm?
- **Loại vấn đề:** đang gặp dạng vấn đề nào và cần cách xử lý chuyên môn gì?
- **Mức ưu tiên:** nên xử lý việc nào trước dựa trên tác động, mức độ nghiêm trọng, khả năng xảy ra và thời hạn?

Không nên gộp ba chiều thành một nhãn duy nhất. Một mô-đun có thể có nhiều loại vấn đề; cùng một loại vấn đề có thể xuất hiện ở nhiều mô-đun; một loại issue cũng có thể có mức ưu tiên khác nhau tùy bối cảnh. Báo cáo tốt giữ được các chiều độc lập, cho phép lọc, tổng hợp và đi sâu tới finding gốc.

## 1. Mô hình phân nhóm ba chiều

Một báo cáo chất lượng nên tổ chức dữ liệu theo ít nhất ba chiều chính.

| Chiều | Câu hỏi | Ví dụ giá trị | Quyết định được hỗ trợ |
| --- | --- | --- | --- |
| Mô-đun (module/component) | Vấn đề nằm trong phần nào của hệ thống? | identity, billing, catalog, notification, shared-platform | Gán owner, lập kế hoạch và so sánh sức khỏe giữa các nhóm. |
| Loại vấn đề (issue type) | Đây là vấn đề gì? | bug, vulnerability, code smell, coverage gap, duplication, complexity | Chọn cách điều tra, chuyên môn và biện pháp khắc phục. |
| Mức ưu tiên (priority) | Cần hành động trước tới mức nào? | P0, P1, P2, P3 theo chính sách dự án | Sắp xếp backlog, escalation và theo dõi SLA. |

Một finding có thể được nhìn trong nhiều lát cắt:

- Tổng số finding theo mô-đun để nhận diện nơi tập trung vấn đề.
- Tổng số finding theo loại để nhận diện vấn đề phổ biến.
- Tổng số finding theo ưu tiên để biết khối lượng cần xử lý khẩn cấp.
- Bảng chéo mô-đun × loại vấn đề để xác định vấn đề nào tập trung ở thành phần nào.
- Bảng chéo mô-đun × mức ưu tiên để xác định owner cần hỗ trợ trước.
- Bảng chéo loại vấn đề × mức ưu tiên để biết loại nào đang tạo rủi ro cao.

Ví dụ, báo cáo có thể cho thấy module billing có nhiều code smell nhưng phần lớn ở mức P3, trong khi module identity có ít finding hơn nhưng có một vulnerability P1. Tổng số finding đơn thuần không phản ánh thứ tự xử lý hợp lý.

## 2. Xác định mô-đun và quyền sở hữu

Mô-đun là đơn vị tổ chức báo cáo theo cấu trúc kỹ thuật hoặc trách nhiệm sản phẩm. Tùy hệ thống, mô-đun có thể là Maven/Gradle module, package, service, component, repository hoặc bounded context.

### 2.1. Chọn cấp mô-đun phù hợp

Một cấp mô-đun hữu ích cần đáp ứng ba điều kiện:

1. Có ranh giới đủ rõ để xác định finding thuộc về nó.
2. Có nhóm hoặc người chịu trách nhiệm xử lý.
3. Có quy mô đủ nhỏ để báo cáo dẫn tới hành động, nhưng không quá nhỏ khiến dashboard bị chia vụn.

Ví dụ, một hệ thống có thể tổ chức:

~~~text
platform/
  identity/
  billing/
  catalog/
  notification/
  shared/
~~~

Nếu mọi finding trong shared đều được gán cho một nhóm platform, nhóm cần có cơ chế phối hợp với module gọi tới shared khi vấn đề phát sinh từ cách sử dụng API. Không nên mặc định mọi lỗi xuất hiện trong thư viện dùng chung đều do cùng một nhóm gây ra.

### 2.2. Ánh xạ finding vào mô-đun

Nguồn ánh xạ có thể gồm:

- Project/module metadata của build tool.
- Đường dẫn source và cấu trúc repository.
- Package namespace hoặc component manifest.
- CODEOWNERS hoặc danh sách ownership nội bộ.
- Dependency graph và service catalog.
- Metadata do scanner hoặc pipeline gửi kèm.

Không nên chỉ dùng chuỗi tên thư mục nếu repository có cấu trúc lồng nhau, mã sinh hoặc file dùng chung. Ví dụ, một finding trong generated source có thể cần được gắn với module sở hữu schema/generator thay vì module chứa output build.

### 2.3. Finding thuộc nhiều mô-đun

Một issue có thể ảnh hưởng nhiều thành phần. Chẳng hạn, lỗi trong shared authentication library tác động tới nhiều service. Để tránh đếm trùng:

- Chọn một **primary owner/module** chịu trách nhiệm chính.
- Ghi các **affected modules** như quan hệ phụ trợ nếu cần.
- Báo cáo tổng số finding theo primary owner.
- Khi hiển thị mức độ ảnh hưởng toàn hệ thống, có thể thống kê số affected modules riêng.

Không cộng cùng một finding vào tổng toàn hệ thống nhiều lần chỉ vì nó được liên kết với nhiều module.

### 2.4. Quản lý module mapping

Mapping cần có version hoặc lịch sử thay đổi. Khi file di chuyển, module tách/gộp hoặc ownership đổi, dữ liệu lịch sử cần được diễn giải theo một quy tắc nhất quán.

Nên lưu:

- Module ID ổn định.
- Tên hiển thị.
- Repository và source path patterns.
- Owner/team.
- Parent module nếu có phân cấp.
- Thời điểm mapping có hiệu lực.
- Nguồn và người phê duyệt mapping.

Nếu không ánh xạ được finding, gán vào nhóm **unassigned** hoặc **unknown** và theo dõi riêng. Không âm thầm bỏ finding khỏi báo cáo vì thiếu module mapping.

## 3. Chuẩn hóa loại vấn đề

Scanner có thể sử dụng các taxonomy khác nhau. Một công cụ phân loại theo Bug, Vulnerability và Code Smell; công cụ khác có Security Hotspot, Dependency Risk, Test Failure hoặc rule category riêng. Báo cáo tổng hợp cần một lớp phân loại chung nhưng vẫn giữ nguyên loại gốc của scanner.

### 3.1. Nhóm loại vấn đề thường gặp

| Nhóm chuẩn hóa | Nội dung | Ví dụ |
| --- | --- | --- |
| Correctness / Bug | Hành vi có thể sai hoặc gây lỗi khi chạy. | Null dereference, điều kiện sai, resource leak, lỗi xử lý exception. |
| Security / Vulnerability | Điểm yếu có thể bị khai thác hoặc làm lộ dữ liệu. | Injection, authorization bypass, insecure deserialization. |
| Security review / Hotspot | Đoạn mã cần con người xác minh cách sử dụng an toàn. | API nhạy cảm, mật mã, truy cập file hoặc dữ liệu đầu vào. |
| Maintainability / Code smell | Cấu trúc làm mã khó hiểu, sửa hoặc mở rộng. | Complexity cao, coupling, method quá dài. |
| Duplication | Đoạn mã trùng lặp vượt quy tắc công cụ. | Block lặp ở nhiều module. |
| Test / Coverage | Bằng chứng kiểm thử thiếu hoặc test không đáng tin cậy. | Coverage thấp, test flaky, assertion thiếu. |
| Dependency / Supply chain | Rủi ro từ thư viện hoặc thành phần bên ngoài. | Package có advisory, phiên bản lỗi thời hoặc license policy violation. |
| Configuration / Build | Cấu hình build, CI hoặc runtime không phù hợp. | Compiler flag thiếu, scanner không nhận source root, secret trong pipeline. |

Đây là taxonomy tham khảo. Nhóm cần ánh xạ theo công cụ và chính sách thực tế, không giả định mọi scanner đều có đủ các nhóm trên.

### 3.2. Giữ loại gốc và loại chuẩn hóa

Không nên ghi đè loại gốc của scanner khi chuẩn hóa. Một bản ghi có thể chứa:

- source_tool: công cụ tạo finding.
- source_rule_id: rule ID gốc.
- source_type: loại issue theo scanner.
- normalized_type: nhóm chuẩn hóa dùng cho báo cáo tổng hợp.
- subcategory: phân nhóm chi tiết nếu cần.

Ví dụ, hai scanner có thể dùng tên khác nhau cho cùng nhóm maintainability. Giữ loại gốc giúp truy ngược rule; loại chuẩn hóa giúp tổng hợp xuyên công cụ.

### 3.3. Phân biệt finding và metric

Không phải dữ liệu chất lượng nào cũng là finding.

- Finding là một vấn đề cụ thể gắn với rule, vị trí hoặc đối tượng.
- Metric là số đo trên một phạm vi, chẳng hạn coverage, duplication percentage, complexity hoặc số dòng mã.
- Quality gate là kết quả đánh giá các điều kiện trên finding và/hoặc metric.

Ví dụ, coverage 68% là metric của một phạm vi; nó không nhất thiết tương ứng với một finding riêng cho từng dòng chưa được bao phủ. Nếu báo cáo chuyển metric thành một issue tổng hợp, cần giữ nguồn gốc và công thức để tránh đếm nó như nhiều finding độc lập.

## 4. Severity, priority và risk không đồng nghĩa

Một trong những lỗi thường gặp là dùng severity và priority như hai từ thay thế nhau. Chúng liên quan nhưng phục vụ quyết định khác nhau.

| Khái niệm | Trả lời câu hỏi | Cơ sở |
| --- | --- | --- |
| Severity | Nếu vấn đề xảy ra, mức độ nghiêm trọng của hậu quả là gì? | Tác động kỹ thuật, dữ liệu, bảo mật, vận hành hoặc người dùng. |
| Priority | Nhóm nên xử lý vấn đề này trước tới mức nào? | Severity, exposure, khả năng xảy ra, phạm vi, thời hạn và năng lực xử lý. |
| Risk | Khả năng xảy ra kết hợp với hậu quả trong bối cảnh cụ thể là gì? | Threat/likelihood, exposure, impact, controls và uncertainty. |
| Confidence | Bằng chứng cho thấy finding đúng chắc tới đâu? | Độ tin cậy của rule, khả năng tái hiện và ngữ cảnh đã xác minh. |

Một finding severity cao nhưng không thể tiếp cận trong cấu hình hiện tại có thể có priority khác với finding severity trung bình đang nằm trên endpoint công khai. Tuy nhiên, không được tự hạ ưu tiên chỉ vì chưa tái hiện được; cần ghi rõ mức độ chắc chắn và phần chưa biết.

### 4.1. Ví dụ thang ưu tiên

Một dự án có thể định nghĩa bốn mức:

| Mức | Ý nghĩa vận hành | Ví dụ tiêu chí |
| --- | --- | --- |
| P0 – Khẩn cấp | Có rủi ro nghiêm trọng đang xảy ra hoặc cần chặn phát hành ngay. | Lỗ hổng có khả năng khai thác cao trên đường public; lỗi làm mất dữ liệu hoặc gián đoạn diện rộng. |
| P1 – Cao | Cần xử lý sớm trong chu kỳ hiện tại. | Vulnerability có exposure thực tế, lỗi correctness ảnh hưởng luồng quan trọng, gate bắt buộc bị fail. |
| P2 – Trung bình | Cần đưa vào backlog có kế hoạch. | Code smell đáng kể, duplication gây chi phí sửa đổi, coverage gap ở logic quan trọng. |
| P3 – Thấp | Có thể xử lý khi chạm tới khu vực hoặc trong cải tiến định kỳ. | Finding maintainability nhỏ, duplication hạn chế, cảnh báo ít tác động. |

Các mức trên chỉ là ví dụ. Tổ chức phải quy định thời hạn phản hồi, escalation và quyền chấp nhận ngoại lệ cho từng mức. Không nên áp dụng một SLA cố định cho mọi loại vấn đề mà không xem chính sách bảo mật và vận hành.

### 4.2. Quy tắc gán priority

Có thể dùng một quy trình đánh giá:

1. Xác minh finding và confidence.
2. Xác định impact nếu vấn đề xảy ra.
3. Xác định exposure và khả năng tiếp cận.
4. Đánh giá likelihood hoặc khả năng kích hoạt.
5. Kiểm tra controls/mitigations hiện có.
6. Xem phạm vi ảnh hưởng và thời hạn liên quan.
7. Gán priority theo ma trận đã được nhóm thống nhất.

Không nên tạo một công thức điểm số tùy tiện rồi để nó tự động quyết định mọi trường hợp. Với security finding, có thể dùng severity từ nguồn đáng tin cậy cùng thông tin exploitability, reachability và asset criticality; người có trách nhiệm vẫn cần xác nhận khi bối cảnh đặc biệt.

### 4.3. Priority có thể thay đổi

Priority là đánh giá theo bối cảnh hiện tại. Khi endpoint được mở ra internet, dependency có exploit công khai, module trở thành critical path hoặc mitigation bị gỡ, priority có thể tăng. Khi finding được xác minh không áp dụng hoặc exposure được loại bỏ có bằng chứng, priority có thể được điều chỉnh theo quy trình.

Mọi thay đổi priority nên lưu người thay đổi, thời điểm, lý do và bằng chứng. Không ghi đè lịch sử để báo cáo xu hướng vẫn giải thích được.

## 5. Mô hình dữ liệu cho báo cáo đa chiều

Để nhóm và tổng hợp nhất quán, nên chuẩn hóa dữ liệu trước khi đưa vào dashboard. Mỗi finding cần có định danh và các chiều độc lập.

Ví dụ bản ghi khái niệm:

~~~yaml
finding:
  id: FIND-2048
  project: commerce-platform
  revision: 7f3a2d1
  branch: main
  module:
    id: billing
    owner: team-billing
  issue:
    source_tool: static-analyzer
    source_rule_id: RULE-123
    source_type: code-smell
    normalized_type: maintainability
    subcategory: cognitive-complexity
  assessment:
    severity: major
    priority: P2
    confidence: high
    status: open
  location:
    file: src/main/java/BillingService.java
    symbol: BillingService.calculate
  timestamps:
    first_seen: 2026-12-01
    last_seen: 2026-12-13
~~~

Đây là ví dụ minh họa, không phải schema bắt buộc của một scanner. Không lưu secret, token hoặc dữ liệu nhạy cảm vào finding record. Các trường cần được lấy từ nguồn dữ liệu có thẩm quyền và có thể truy vết về analysis gốc.

### 5.1. Các trường nên có

- Project/repository và branch.
- Commit SHA và analysis ID.
- Finding ID hoặc fingerprint.
- Module ID và owner.
- Source tool, rule ID và source type.
- Normalized issue type và subcategory.
- Severity, priority, confidence và status.
- File, symbol hoặc dependency path.
- First seen, last seen và resolved time.
- New/existing classification và baseline.
- Link tới báo cáo scanner hoặc ticket xử lý.

Không phải mọi finding đều có file và dòng. Dependency finding có thể gắn package/version; metric tổng hợp có thể gắn module hoặc analysis scope. Schema nên hỗ trợ các loại đối tượng khác nhau mà không bịa vị trí.

### 5.2. Định danh và chống đếm trùng

Một finding có thể xuất hiện trong nhiều lần phân tích. Báo cáo backlog hiện tại nên đếm finding đang mở một lần, còn báo cáo lịch sử có thể đếm số lần xuất hiện hoặc trạng thái theo thời gian.

Hãy phân biệt:

- **Finding identity:** vấn đề logic được scanner theo dõi qua các analysis.
- **Observation:** một lần finding xuất hiện trong một analysis cụ thể.
- **Ticket:** công việc quản lý để xử lý một hoặc nhiều finding.

Một ticket có thể gộp nhiều finding cùng nguyên nhân. Một finding cũng có thể được nhắc tới trong nhiều báo cáo. Không cộng số ticket, finding và observation vào cùng một tổng.

## 6. Tổng hợp theo mô-đun

Báo cáo theo mô-đun giúp trả lời module nào đang có nhiều vấn đề, loại nào chiếm tỷ trọng lớn và owner nào cần hỗ trợ.

### 6.1. Chỉ số nên hiển thị

Với mỗi module, có thể hiển thị:

- Số finding đang mở theo priority.
- Số finding mới trong kỳ.
- Số finding đã giải quyết trong kỳ.
- Số finding quá hạn theo SLA.
- Phân bố issue type.
- Coverage và duplication trên đúng scope.
- Complexity của các function vượt ngưỡng.
- Xu hướng chất lượng so với kỳ trước.
- Owner/team và trạng thái hành động.

Không nên chỉ xếp hạng module theo tổng số finding. Module lớn có thể có nhiều finding hơn do số dòng mã và số rule được phân tích lớn hơn. Cần xem thêm tỷ lệ trên quy mô phù hợp, ví dụ finding trên KLOC, issue density hoặc tỷ lệ finding mới trên số file được phân tích. Các tỷ lệ phải ghi rõ mẫu số và không thay thế số tuyệt đối.

### 6.2. So sánh công bằng giữa mô-đun

Trước khi so sánh, xác nhận:

- Source scope và loại file được tính có tương đương không?
- Module có quy mô và vai trò tương tự không?
- Scanner/rule/profile version có giống nhau không?
- Mức độ trưởng thành và lịch sử code có khác nhau không?
- Có generated code hoặc vendor code làm tăng mẫu số không?
- Finding có được deduplicate và phân loại giống nhau không?

Module có ít finding không nhất thiết có chất lượng tốt hơn nếu module đó chưa được phân tích đầy đủ. Hãy hiển thị trạng thái dữ liệu và phạm vi bên cạnh chỉ số.

### 6.3. Phân cấp mô-đun

Với hệ thống lớn, có thể tổng hợp theo:

~~~text
Organization
  |
  +-- Product area
        |
        +-- Service/module
              |
              +-- Package/component
                    |
                    +-- File / symbol / finding
~~~

Khi roll-up từ package lên module và product area, phải dùng định danh finding để tránh đếm trùng. Nếu một module có submodule, quyết định rõ báo cáo cấp cha có bao gồm cấp con hay chỉ thể hiện finding trực tiếp.

## 7. Tổng hợp theo loại vấn đề

Báo cáo theo issue type giúp nhóm nhận diện nguyên nhân hệ thống thay vì chỉ sửa từng finding.

Ví dụ:

- Nhiều resource leak có thể cho thấy quy ước quản lý resource hoặc review chưa nhất quán.
- Nhiều complexity finding trong một module có thể phản ánh ranh giới trách nhiệm hoặc quy trình nghiệp vụ chưa rõ.
- Duplication tập trung ở adapter có thể cho thấy thiếu abstraction dùng chung hoặc nhiều integration được triển khai riêng.
- Coverage gap ở nhánh exception có thể cho thấy test chủ yếu kiểm tra happy path.
- Dependency finding tăng có thể liên quan tới lịch cập nhật thư viện hoặc quy trình theo dõi advisory.

### 7.1. Phân nhóm tới mức đủ hành động

Nếu nhóm quá rộng, ví dụ tất cả đều là “Code Quality”, báo cáo không chỉ ra cách xử lý. Nếu quá chi tiết, dashboard có hàng trăm loại hiếm gặp và khó theo dõi xu hướng.

Một cấu trúc ba cấp có thể là:

1. **Domain:** correctness, security, maintainability, test, dependency, configuration.
2. **Category:** bug, vulnerability, hotspot, code smell, coverage, duplication, complexity.
3. **Subcategory:** null handling, injection, resource lifecycle, cognitive complexity, flaky test, outdated dependency.

Không cần mọi finding có đủ ba cấp. Nếu scanner không cung cấp subcategory đáng tin cậy, để trống hoặc dùng nhóm other có kiểm soát thay vì suy đoán.

### 7.2. Theo dõi issue type qua thời gian

Một biểu đồ xu hướng có thể cho thấy:

- Finding mới theo từng loại.
- Finding đã đóng theo từng loại.
- Backlog còn mở cuối kỳ.
- Tỷ lệ xử lý đúng hạn.
- Tỷ lệ finding được mở lại.

Nên tách new findings và total open findings. Tổng backlog giảm có thể do nhiều finding được sửa; nhưng cũng có thể do rule bị tắt, scope bị thu hẹp hoặc mapping thay đổi. Đối chiếu lịch sử cấu hình trước khi kết luận chất lượng cải thiện.

## 8. Tổng hợp theo mức ưu tiên

Priority view giúp đội ngũ nhìn rõ việc cần xử lý trước và kiểm tra xem rủi ro cao có bị chìm trong số lượng finding lớn hay không.

### 8.1. Bảng ưu tiên vận hành

| Priority | Cách hiển thị | Hành động báo cáo |
| --- | --- | --- |
| P0 | Tách riêng, luôn hiển thị đầu tiên. | Escalate ngay theo quy trình; owner và trạng thái phải rõ. |
| P1 | Hiển thị nổi bật trong backlog và module owner view. | Có người nhận việc, deadline và cập nhật tiến độ. |
| P2 | Theo dõi theo sprint/iteration hoặc kế hoạch cải tiến. | Nhóm theo module và loại để xử lý theo nguyên nhân. |
| P3 | Backlog cải tiến hoặc xử lý khi chạm tới khu vực. | Theo dõi xu hướng, tránh để tích lũy vô hạn. |

Đây là cách trình bày gợi ý; thời hạn cụ thể cần được tổ chức quy định.

### 8.2. Đừng dùng priority để che severity

Nếu một vulnerability có severity cao nhưng được chấp nhận tạm thời do mitigation, báo cáo vẫn phải hiển thị severity gốc, trạng thái accepted-risk, mitigation và expiry. Priority có thể được điều chỉnh theo risk assessment nhưng không nên ghi đè dữ liệu gốc khiến người đọc tưởng finding không nghiêm trọng.

### 8.3. Backlog aging và SLA

Ngoài số lượng, nên theo dõi tuổi finding:

- Tuổi từ first seen tới hiện tại.
- Số ngày từ lúc được xác nhận tới khi có owner.
- Số ngày từ lúc tạo ticket tới khi resolved.
- Tỷ lệ quá hạn theo priority.
- Số ngoại lệ sắp hết hạn.

Một finding P2 tồn tại lâu trong module critical có thể cần nâng priority. Một finding P3 mới tạo chưa nhất thiết cần escalation. Aging là tín hiệu để review, không tự động kết luận mức rủi ro.

## 9. Bảng chéo và drill-down

Dashboard tổng hợp chỉ hữu ích khi người dùng có thể đi từ con số tới finding và hành động cụ thể.

### 9.1. Bảng chéo module × issue type

Ví dụ dữ liệu minh họa:

| Mô-đun | Bug | Security | Maintainability | Coverage gap | Tổng |
| --- | ---: | ---: | ---: | ---: | ---: |
| identity | 3 | 4 | 8 | 2 | 17 |
| billing | 5 | 1 | 14 | 6 | 26 |
| catalog | 2 | 0 | 7 | 3 | 12 |
| notification | 1 | 1 | 5 | 4 | 11 |

Từ bảng này, nhóm có thể thấy billing có backlog lớn về maintainability và coverage; identity có nhiều security finding hơn các module khác. Đây là dữ liệu minh họa, không phải kết quả của một dự án thật.

### 9.2. Bảng chéo module × priority

| Mô-đun | P0 | P1 | P2 | P3 |
| --- | ---: | ---: | ---: | ---: |
| identity | 0 | 2 | 7 | 8 |
| billing | 0 | 1 | 10 | 15 |
| catalog | 0 | 0 | 4 | 8 |
| notification | 0 | 1 | 3 | 7 |

Bảng này hỗ trợ phân bổ người xử lý và escalation. Nếu có P0, cần hiển thị riêng và không để nó bị che bởi tổng backlog P2/P3 lớn.

### 9.3. Drill-down theo tầng

Một luồng điều hướng hữu ích:

~~~text
Toàn dự án
    |
    v
Chọn mô-đun
    |
    v
Chọn loại vấn đề hoặc priority
    |
    v
Danh sách finding đang mở
    |
    v
Chi tiết rule, vị trí, revision và bằng chứng
    |
    v
Ticket / owner / hành động xử lý
~~~

Mỗi tầng cần giữ các filter trước đó để người dùng không mất ngữ cảnh. Khi mở finding, hiển thị rule description, source tool, commit, file/symbol, trạng thái, severity, priority, confidence và lịch sử xử lý nếu có.

## 10. Thiết kế dashboard cho từng nhóm người dùng

Không phải ai cũng cần cùng một dashboard. Có thể tạo các góc nhìn từ cùng bộ dữ liệu chuẩn hóa.

| Người dùng | Câu hỏi chính | Nội dung phù hợp |
| --- | --- | --- |
| Engineering manager | Module nào cần hỗ trợ và xu hướng có tốt lên không? | Backlog theo module, P0/P1, aging, trend, owner và SLA. |
| Tech lead/module owner | Finding nào cần xử lý trong module của tôi? | Danh sách theo loại/priority, file, rule, ticket và trạng thái. |
| Security owner | Rủi ro bảo mật nào cần escalation? | Vulnerability/hotspot, severity, exposure, exploitability, mitigation và exception expiry. |
| QA/test lead | Test evidence có đủ và đáng tin không? | Coverage theo module, test failures, flaky tests, branch gaps và xu hướng. |
| Developer/reviewer | Thay đổi hiện tại có finding mới nào? | PR findings, rule details, code locations, quality gate và gợi ý hành động. |
| Platform/DevEx | Pipeline và scanner có cung cấp dữ liệu đầy đủ không? | Analysis success, missing reports, scanner failures, source scope và freshness. |

Dashboard quản lý nên có tổng quan và khả năng drill-down, nhưng không cần hiển thị mọi finding cùng lúc. Dashboard cho người xử lý cần chi tiết và bộ lọc sát với công việc hằng ngày.

## 11. Quy trình triage dựa trên báo cáo

Phân nhóm chỉ tạo giá trị khi gắn với quy trình xử lý.

### Bước 1: Xác nhận chất lượng dữ liệu

Kiểm tra analysis có hoàn tất không, revision có đúng không, scanner có bỏ qua source nào không và dữ liệu có đủ mới không. Không lập kế hoạch dựa trên report thiếu hoặc stale.

### Bước 2: Lọc theo priority và trạng thái

Xem P0/P1 trước, sau đó tới finding quá hạn, finding mới và issue có thể ảnh hưởng tới release. Tách open, confirmed, accepted-risk, false-positive và resolved theo đúng quy ước.

### Bước 3: Gán module và owner

Xác định primary module, owner và nhóm phối hợp. Finding chưa ánh xạ cần có hàng đợi riêng để xử lý mapping.

### Bước 4: Xác minh loại vấn đề

Đọc rule và bằng chứng, xác định finding thuộc correctness, security, maintainability, test, dependency hay configuration. Không chỉ dựa vào nhãn scanner nếu ngữ cảnh cho thấy phân loại sai.

### Bước 5: Chọn hành động

- Sửa nguyên nhân gốc.
- Bổ sung test hoặc cải thiện test evidence.
- Nâng dependency hoặc điều chỉnh cấu hình.
- Đề nghị false positive nếu có bằng chứng.
- Chấp nhận rủi ro có điều kiện theo quyền phê duyệt.
- Điều chỉnh source mapping hoặc scanner configuration nếu report sai phạm vi.

### Bước 6: Theo dõi kết quả

Liên kết finding với ticket/commit, người xử lý, ngày dự kiến và kết quả scan lại. Khi finding được giải quyết, cập nhật báo cáo theo analysis mới; không chỉ đóng ticket mà bỏ qua trạng thái scanner.

## 12. Quy tắc đếm và tổng hợp để tránh báo cáo sai

Một báo cáo đa chiều dễ sai nếu không xác định cách đếm.

### 12.1. Đếm finding hiện tại và finding theo thời gian

Hai câu hỏi khác nhau:

- “Hiện có bao nhiêu finding đang mở?” cần đếm finding identity duy nhất với trạng thái hiện tại.
- “Trong tháng có bao nhiêu lần phát hiện?” có thể đếm observation theo từng analysis.

Không dùng observation count để thay cho backlog count vì một finding có thể xuất hiện trong nhiều lần scan.

### 12.2. Đếm theo module

Nếu finding có nhiều affected modules, dùng primary module cho tổng backlog và báo số affected modules như metric riêng. Nếu dùng quan hệ many-to-many để drill-down, dashboard cần cảnh báo rằng tổng theo module có thể lớn hơn tổng unique findings.

### 12.3. Đếm theo loại

Một finding có thể mang nhiều tag, nhưng cần một normalized primary type cho phép cộng tổng không bị trùng. Các tag phụ có thể dùng cho lọc và phân tích nguyên nhân.

### 12.4. Đếm theo priority

Mỗi finding đang mở nên có một priority hiệu lực tại một thời điểm. Nếu chưa đánh giá, dùng trạng thái **untriaged** thay vì tự gán P3. Việc thiếu priority là vấn đề chất lượng dữ liệu cần được theo dõi.

### 12.5. Metric cần mẫu số

Coverage, duplication và issue density phải đi cùng scope và denominator. Ví dụ, coverage 75% trên 100 dòng executable không tương đương 75% trên 100.000 dòng nếu quyết định dựa vào quy mô bằng chứng. Báo cáo cần hiển thị phạm vi, thời điểm và định nghĩa metric.

## 13. Freshness, baseline và khả năng truy vết

Báo cáo chỉ đáng tin khi người đọc biết dữ liệu được tạo khi nào và từ revision nào.

Mỗi snapshot nên lưu:

- Analysis ID và thời điểm hoàn tất.
- Commit SHA, branch và pull request nếu có.
- Scanner/tool version và quality profile.
- Source scope, exclusions và module mapping version.
- Baseline/new-code definition.
- Trạng thái build/test/coverage import.
- Trạng thái quality gate.

Nếu dashboard lấy dữ liệu từ nhiều công cụ, không phải mọi nguồn cập nhật cùng lúc. Hiển thị thời điểm cập nhật riêng theo nguồn hoặc snapshot; đánh dấu dữ liệu stale khi vượt ngưỡng freshness của tổ chức.

Khi scanner nâng phiên bản hoặc taxonomy thay đổi, cần ghi nhận thời điểm chuyển đổi. Nếu mapping loại issue thay đổi, báo cáo xu hướng trước/sau có thể không tương đương. Có thể chạy lại phân tích lịch sử hoặc đánh dấu điểm chuyển đổi để người đọc hiểu.

## 14. Ví dụ tổng hợp báo cáo theo ba chiều

Giả sử báo cáo cuối tuần có dữ liệu minh họa:

| Mô-đun | Loại vấn đề | Priority | Finding đang mở | Quá hạn |
| --- | --- | --- | ---: | ---: |
| identity | Security | P1 | 2 | 1 |
| identity | Correctness | P2 | 3 | 0 |
| billing | Maintainability | P2 | 10 | 2 |
| billing | Coverage | P2 | 4 | 1 |
| catalog | Duplication | P3 | 5 | 0 |
| notification | Dependency | P1 | 1 | 1 |

Từ báo cáo này:

1. Security owner cần xem finding P1 ở identity trước.
2. Billing owner có backlog maintainability lớn và coverage gap cần lập kế hoạch theo sprint.
3. Notification cần kiểm tra dependency P1 quá hạn và xác định phiên bản bị ảnh hưởng.
4. Catalog có duplication P3 có thể xử lý khi thay đổi khu vực liên quan.
5. Manager cần theo dõi số finding quá hạn và năng lực xử lý của từng owner.

Không nên kết luận billing là module kém chất lượng nhất chỉ vì có nhiều finding nhất. Cần xem quy mô mã, source scope, độ critical và chất lượng dữ liệu của từng module.

## 15. Những sai lầm thường gặp

**Chỉ báo cáo tổng số toàn dự án:** không xác định được module và owner. Thêm chiều module và khả năng drill-down.

**Dùng folder path làm module mapping duy nhất:** generated code, shared library hoặc cấu trúc lồng có thể bị gán sai. Dùng metadata và ownership mapping có quản lý.

**Gộp mọi finding thành một loại:** cách xử lý security, bug, coverage và maintainability khác nhau. Chuẩn hóa taxonomy theo cấp.

**Coi severity là priority:** hậu quả và thứ tự xử lý không phải một khái niệm. Lưu riêng và có quy tắc đánh giá.

**Tự gán finding chưa triage thành P3:** có thể làm rủi ro cao bị chìm. Dùng untriaged và theo dõi backlog chưa phân loại.

**Đếm một finding nhiều lần:** nhiều analysis, tag hoặc affected modules làm tổng bị phóng đại. Phân biệt finding, observation và ticket.

**So sánh module không cùng scope:** tỷ lệ và số tuyệt đối có thể gây hiểu nhầm. Hiển thị denominator, file count và source scope.

**Dùng metric mà không ghi công thức:** coverage hoặc duplication có thể khác giữa công cụ và phiên bản. Lưu định nghĩa và tool version.

**Không hiển thị dữ liệu stale:** người dùng ra quyết định từ report cũ. Hiển thị timestamp và trạng thái freshness.

**Chỉ xếp hạng theo số lượng:** module lớn hoặc critical có thể bị đánh giá sai. Kết hợp quy mô, impact, priority và trend.

**Dashboard không dẫn tới hành động:** người xem thấy số liệu nhưng không biết owner hoặc ticket. Liên kết finding với trách nhiệm và bước xử lý.

## 16. Checklist thiết kế báo cáo chất lượng

- [ ] Mỗi finding có module ID hoặc được đưa vào nhóm unassigned.
- [ ] Module mapping có owner và quy tắc cho shared/generated code.
- [ ] Source type gốc của scanner được giữ lại.
- [ ] Normalized issue type có taxonomy rõ và có thể truy ngược.
- [ ] Finding và metric được phân biệt.
- [ ] Severity, priority, risk và confidence là các trường riêng.
- [ ] Finding chưa triage không bị mặc định thành ưu tiên thấp.
- [ ] Mỗi finding có một primary module, primary type và priority hiệu lực.
- [ ] Affected modules và tags phụ không làm đếm trùng tổng.
- [ ] Dashboard có lát cắt module, issue type, priority và bảng chéo.
- [ ] Người dùng có thể drill-down tới rule, finding, revision và bằng chứng.
- [ ] Báo cáo hiển thị owner, status, age và SLA/expiry khi phù hợp.
- [ ] Metric có scope, denominator, timestamp và định nghĩa.
- [ ] Snapshot lưu analysis ID, commit SHA, tool/profile và baseline.
- [ ] Dữ liệu stale, missing hoặc unassigned được hiển thị rõ.
- [ ] Xu hướng ghi nhận thay đổi scanner, taxonomy và module mapping.
- [ ] Báo cáo giúp tạo hành động, owner và kết quả xác minh sau xử lý.

Phân nhóm theo mô-đun, loại vấn đề và mức ưu tiên giúp nhóm hiểu vấn đề nằm ở đâu, thuộc dạng nào và cần xử lý trước tới mức nào. Khi taxonomy, ownership, quy tắc đếm và metadata được chuẩn hóa, báo cáo có thể phục vụ cả quản lý xu hướng lẫn công việc triage hằng ngày. Giá trị của báo cáo nằm ở khả năng dẫn từ số liệu tổng hợp tới finding có bằng chứng, người chịu trách nhiệm và hành động cụ thể.
