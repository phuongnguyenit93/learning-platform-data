# Ưu tiên nợ theo điểm nóng thay đổi và ảnh hưởng nghiệp vụ

Một repository có thể chứa nhiều khoản nợ kỹ thuật, nhưng nhóm không thể xử lý tất cả cùng lúc. Một hàm có complexity rất cao nhưng hầu như không thay đổi có thể ít gây tốn kém hơn một module có complexity vừa phải nhưng được sửa mỗi tuần, thường xuyên phát sinh bug và nằm trong luồng thanh toán quan trọng. Nếu chỉ sắp xếp backlog theo số lượng cảnh báo hoặc điểm complexity, nhóm có thể đầu tư nhiều công sức vào nơi ít ảnh hưởng trong khi điểm nóng thực sự vẫn tiếp tục làm chậm sản phẩm.

Để chọn đúng việc cần làm trước, hãy kết hợp hai góc nhìn: **điểm nóng thay đổi (change hotspot)** cho biết khu vực nào thường xuyên được sửa và có dấu hiệu bất ổn; **ảnh hưởng nghiệp vụ (business impact)** cho biết nếu khu vực đó có lỗi hoặc thay đổi khó khăn thì sản phẩm, khách hàng và hoạt động kinh doanh bị ảnh hưởng ra sao. Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, hướng dẫn dùng dữ liệu thay đổi, lịch sử lỗi, metric chất lượng và bối cảnh nghiệp vụ để ưu tiên nợ kỹ thuật có căn cứ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích điểm nóng thay đổi và phân biệt nó với hotspot chỉ dựa trên complexity.
- Thu thập tín hiệu từ Git history, tần suất thay đổi, churn, bug fix và analyzer.
- Đánh giá ảnh hưởng nghiệp vụ theo luồng, khách hàng, dữ liệu, doanh thu, vận hành và tuân thủ.
- Kết hợp khả năng xảy ra, tác động, chi phí trì hoãn và effort trả nợ để xếp ưu tiên.
- Tránh kết luận sai từ metric tương quan hoặc dữ liệu thiếu.
- Nhóm finding theo nguyên nhân gốc và tạo debt item có owner, bằng chứng và tiêu chí hoàn tất.
- Theo dõi hiệu quả sau khi xử lý hotspot bằng dữ liệu thay đổi và kết quả sản phẩm.

## 2. Điểm nóng thay đổi là gì?

Điểm nóng thay đổi là file, module, service hoặc khu vực hệ thống có tần suất thay đổi cao trong một khoảng thời gian, thường đi kèm một hoặc nhiều dấu hiệu như nhiều lần sửa lỗi, complexity cao, duplication, coupling hoặc test yếu.

Một vùng code thường xuyên thay đổi không tự động là code xấu. Nó có thể nằm trong chức năng sản phẩm đang phát triển mạnh và có thiết kế tốt. Điểm nóng trở thành ứng viên nợ kỹ thuật đáng chú ý khi tần suất thay đổi kết hợp với chi phí sửa cao, lỗi lặp lại, khó review hoặc rủi ro nghiệp vụ.

### Các tín hiệu thường dùng

| Tín hiệu | Nó cho biết điều gì? | Giới hạn cần nhớ |
|---|---|---|
| **Change frequency** | Số commit, PR hoặc lần thay đổi chạm vào file/module trong khoảng thời gian. | Có thể cao do feature work bình thường hoặc file cấu hình được cập nhật thường xuyên. |
| **Churn** | Tổng dòng thêm và xóa trong các thay đổi. | Churn cao có thể do generated code, format hoặc file dữ liệu lớn. |
| **Bug-fix frequency** | Số lần thay đổi được xác định là sửa lỗi hoặc xử lý incident. | Phụ thuộc cách gắn nhãn commit/issue và chất lượng dữ liệu lịch sử. |
| **Complexity** | Độ phức tạp của hàm, class hoặc module theo metric cụ thể. | Một hàm phức tạp nhưng ổn định có thể ít gây chi phí hơn hotspot đang thay đổi liên tục. |
| **Duplication** | Logic lặp có thể khiến thay đổi phải thực hiện ở nhiều nơi. | Code giống nhau không nhất thiết có cùng ý nghĩa nghiệp vụ. |
| **Coupling/dependencies** | Số lượng và mức độ liên kết với thành phần khác. | Nhiều dependency có thể hợp lý nếu module đóng vai trò điều phối. |
| **Coverage/test stability** | Mức thực thi trong test và độ ổn định của kiểm tra. | Coverage không chứng minh assertion đủ tốt hoặc mọi tình huống đều được kiểm tra. |
| **Review/lead time** | Thời gian chờ review, sửa và hoàn tất thay đổi. | Còn chịu ảnh hưởng của quy mô nhóm, ưu tiên và quy trình. |

Một hotspot đáng điều tra thường có nhiều tín hiệu cùng xuất hiện: thay đổi thường xuyên, bug fix lặp lại, complexity/duplication cao, test yếu và review kéo dài. Không cần tất cả tín hiệu đều có mặt; hãy dùng chúng để đặt câu hỏi và xác minh nguyên nhân.

## 3. Phân biệt hotspot thay đổi với hotspot complexity

Hai cách nhìn này bổ sung cho nhau:

| | Complexity thấp/vừa | Complexity cao |
|---|---|---|
| **Thay đổi ít** | Có thể là vùng ổn định; theo dõi nếu có rủi ro nghiệp vụ hoặc dependency lỗi thời. | Có thể khó hiểu nhưng ít gây chi phí hiện tại; đánh giá nếu sắp có thay đổi lớn hoặc rủi ro an toàn. |
| **Thay đổi nhiều** | Có thể là chức năng phát triển nhanh; kiểm tra bug, churn, coupling và test. | Ứng viên hotspot ưu tiên cao vì vừa khó sửa vừa thường xuyên bị tác động. |

Ví dụ:

- Một parser cũ có complexity cao nhưng không thay đổi trong hai năm và được cô lập bằng test tốt. Nó có thể được ghi nhận nhưng chưa chắc là việc cần làm trước.
- Một module tính giá có complexity trung bình, nhưng mỗi release phải sửa nhiều file, phát sinh lỗi làm tròn và thiếu test ở ngưỡng. Nó có thể có interest cao hơn vì ảnh hưởng trực tiếp đến tính đúng đắn và chi phí phát triển.

Không nên chỉ chọn top file theo complexity. Hãy kết hợp complexity với lịch sử thay đổi và tác động của chức năng.

## 4. Thu thập bằng chứng từ Git history

Git history giúp xác định vùng thay đổi thường xuyên. Có thể bắt đầu bằng các lệnh đơn giản trên repository:

```sh
# Các file được chạm nhiều nhất trong một khoảng commit gần đây
git log --since="90 days ago" --name-only --pretty=format: |
  sort | uniq -c | sort -nr | head -20

# Thống kê số dòng thêm/xóa theo file trong các commit gần đây
git log --since="90 days ago" --numstat --pretty=format: |
  awk 'NF == 3 { added[$3] += $1; deleted[$3] += $2 }
       END { for (f in added) print added[f] + deleted[f], f }' |
  sort -nr | head -20
```

Các lệnh trên minh họa cách đếm file được chạm và churn trong môi trường shell có `sort`, `uniq`, `awk` và `head`. Kết quả cần được làm sạch và diễn giải thêm; merge commit, rename, generated code và file dữ liệu có thể làm thống kê sai lệch. Nếu dùng PowerShell hoặc hệ điều hành khác, hãy chuyển lệnh sang công cụ tương ứng.

### Cần thống nhất cách đếm

Trước khi so sánh module, hãy xác định:

- Khoảng thời gian hoặc số commit được xem xét.
- Đếm commit, PR, file change hay lần deploy.
- Có tính merge commit, bot, dependency update và formatting-only commit không.
- Cách xử lý rename/move file.
- File generated, vendor, migration và dữ liệu lớn có được loại riêng không.
- Bug fix được nhận diện qua issue link, label PR hay quy ước commit message nào.

Nếu cách đếm thay đổi giữa các kỳ báo cáo, xu hướng có thể phản ánh thay đổi phương pháp chứ không phải thay đổi thực tế.

### Từ file đến module

Một file thay đổi nhiều chưa chắc đại diện cho một khoản nợ độc lập. Hãy nhóm file theo module, bounded context hoặc capability nghiệp vụ. Một module có thể chứa nhiều file cùng thay đổi vì một luồng nghiệp vụ; ngược lại, một file dùng chung có thể ảnh hưởng đến nhiều module. Cần hiểu ranh giới ownership trước khi gộp số liệu.

## 5. Đo ảnh hưởng nghiệp vụ

Ảnh hưởng nghiệp vụ trả lời câu hỏi: nếu khu vực này lỗi, khó thay đổi hoặc không được nâng cấp, ai bị ảnh hưởng và hậu quả là gì?

Các chiều đánh giá thường gồm:

| Chiều ảnh hưởng | Câu hỏi gợi ý | Ví dụ |
|---|---|---|
| **Khách hàng** | Bao nhiêu người dùng hoặc nhóm khách hàng bị ảnh hưởng? | Một lỗi đăng nhập khiến nhiều người không truy cập được dịch vụ. |
| **Doanh thu/giao dịch** | Có ảnh hưởng đến thanh toán, đơn hàng, hoàn tiền hoặc doanh thu không? | Sai quy tắc tính giá làm tổng tiền không chính xác. |
| **Tính đúng đắn dữ liệu** | Có thể mất, sai, trùng hoặc lộ dữ liệu không? | Job đồng bộ ghi đè trạng thái khách hàng không đúng. |
| **Bảo mật/quyền riêng tư** | Có thể vượt quyền, lộ thông tin hoặc vi phạm chính sách không? | Module authorization có phụ thuộc khó kiểm soát. |
| **Vận hành** | Có ảnh hưởng đến availability, latency, khôi phục hoặc trực ca không? | Pipeline phát hành không ổn định làm chậm khắc phục sự cố. |
| **Tuân thủ/an toàn** | Có nghĩa vụ pháp lý, hợp đồng hoặc yêu cầu an toàn liên quan không? | Thành phần xử lý dữ liệu cần audit và kiểm soát truy cập. |
| **Roadmap/khả năng thay đổi** | Nợ có chặn tính năng, tích hợp hoặc mở rộng sản phẩm không? | API nội bộ không ổn định khiến nhiều nhóm không thể phát triển độc lập. |
| **Phạm vi phụ thuộc** | Bao nhiêu service, nhóm hoặc consumer phụ thuộc vào khu vực này? | Thư viện dùng chung có ảnh hưởng đến nhiều sản phẩm. |

Không phải lúc nào cũng có dữ liệu định lượng chính xác. Có thể dùng mức tác động thấp/vừa/cao kèm bằng chứng như số khách hàng bị ảnh hưởng, giá trị giao dịch, incident, SLA, thời gian gián đoạn hoặc nhóm phụ thuộc.

### Xác định criticality của luồng nghiệp vụ

Lập bản đồ module với capability hoặc journey mà nó hỗ trợ. Ví dụ:

| Module | Luồng nghiệp vụ | Mức quan trọng tham khảo | Bằng chứng cần xem |
|---|---|---|---|
| Identity/Authorization | Đăng nhập và kiểm soát quyền | Rất cao | Security review, incident, access policy. |
| Order/Pricing | Tạo đơn và tính giá | Cao | Lịch sử lỗi giao dịch, ảnh hưởng doanh thu, quy tắc giá. |
| Notification | Gửi email/push thông báo | Trung bình hoặc cao tùy loại thông báo | Tác động đến hành trình khách hàng và yêu cầu thời hạn. |
| Internal reporting | Báo cáo nội bộ | Thấp đến cao tùy quyết định dựa trên dữ liệu | Độ chính xác báo cáo, người dùng và deadline. |

Đây chỉ là ví dụ. Mức quan trọng phải do chủ sở hữu sản phẩm và nghiệp vụ xác nhận; không suy ra chỉ từ tên module.

## 6. Kết hợp điểm nóng và ảnh hưởng nghiệp vụ

Một khoản nợ thường đáng ưu tiên khi khu vực vừa thường xuyên thay đổi hoặc có dấu hiệu bất ổn, vừa nằm trong luồng nghiệp vụ quan trọng. Có thể dùng ma trận để thảo luận:

| | Ảnh hưởng nghiệp vụ thấp | Ảnh hưởng nghiệp vụ cao |
|---|---|---|
| **Hotspot thấp** | Theo dõi, xử lý khi có cơ hội. | Đánh giá rủi ro tiềm ẩn; xử lý trước thay đổi lớn hoặc khi có bằng chứng mới. |
| **Hotspot cao** | Cải thiện nếu chi phí sửa lặp lại đáng kể; cân nhắc automation hoặc đơn giản hóa. | Ưu tiên điều tra và lập kế hoạch xử lý vì vừa tốn chi phí thay đổi vừa có tác động lớn. |

Ma trận này giúp định hướng nhưng không thay thế đánh giá rủi ro. Một module ít thay đổi nhưng có lỗ hổng nghiêm trọng vẫn cần xử lý ngay theo chính sách bảo mật. Tương tự, một điểm nóng có churn cao do generated code có thể không cần refactor source theo cách thông thường.

## 7. Xây dựng mô hình ưu tiên có thể giải thích

Nhóm có thể chấm điểm theo một rubric đơn giản, nhưng cần công khai định nghĩa và tránh tạo cảm giác chính xác giả.

Ví dụ, đánh giá từng chiều theo thang 1–5:

- **Hotspot (H):** tần suất thay đổi, churn và bug-fix activity.
- **Business impact (B):** hậu quả với khách hàng, giao dịch, dữ liệu, bảo mật và vận hành.
- **Change friction (F):** effort review, thời gian sửa, coupling và khó kiểm thử.
- **Remediation cost (R):** effort và rủi ro cần thiết để trả nợ.

Một công thức heuristic để sắp xếp ban đầu có thể là:

\[
Priority\ Index = H \times B \times F
\]

Sau đó dùng remediation cost để lập kế hoạch và chia nhỏ công việc. Công thức này chỉ là ví dụ, không phải chuẩn ngành. Nó không được dùng để tự động quyết định mọi khoản nợ vì các thang điểm mang tính đánh giá, có thể không độc lập và không thể bù trừ các rủi ro bắt buộc.

### Ví dụ chấm điểm

| Debt item | Hotspot H | Business impact B | Change friction F | Chỉ số minh họa H×B×F |
|---|---:|---:|---:|---:|
| Module tính giá | 5 | 5 | 4 | 100 |
| Parser báo cáo cũ | 2 | 2 | 5 | 20 |
| Thư viện authorization | 2 | 5 | 3 | 30 |

Module tính giá đứng đầu vì thay đổi thường xuyên, ảnh hưởng giao dịch và làm việc sửa đổi khó khăn. Tuy nhiên, thư viện authorization vẫn cần đánh giá riêng nếu có rủi ro bảo mật hoặc dependency không còn được hỗ trợ; điểm số thấp hơn không thể miễn trừ nghĩa vụ xử lý.

### Khi nào không nên dùng phép nhân?

- Khi một chiều có giá trị bằng 0 khiến toàn bộ điểm bằng 0 dù chiều khác là rủi ro nghiêm trọng.
- Khi thang điểm không được định nghĩa rõ hoặc người chấm không thống nhất.
- Khi dữ liệu hotspot thiếu, ví dụ repository mới chuyển đổi hoặc lịch sử Git không đầy đủ.
- Khi có điều kiện bắt buộc theo bảo mật, an toàn, tuân thủ hoặc hợp đồng.

Trong các trường hợp này, dùng phân loại định tính, điều kiện bắt buộc và quyết định của owner có trách nhiệm.

## 8. Xác định nguyên nhân gốc trước khi tạo debt item

Một hotspot có thể có nhiều findings nhưng cùng một nguyên nhân. Trước khi tạo công việc, hãy nhóm bằng chứng và xác định vấn đề gốc.

Ví dụ một module có:

- Nhiều hàm complexity cao.
- Duplication trong các nhánh xử lý đơn hàng.
- Coverage thấp ở logic hoàn tiền.
- Nhiều bug fix và PR thường xuyên sửa cùng một số file.
- Review kéo dài vì nhiều nhóm cùng thay đổi trạng thái đơn hàng.

Các tín hiệu này có thể cùng chỉ ra một vấn đề: module đang sở hữu quá nhiều trách nhiệm và không có ranh giới rõ giữa pricing, order state và refund. Nếu tạo một ticket cho từng cảnh báo, nhóm có thể sửa triệu chứng mà không xử lý cấu trúc gây ra chi phí thay đổi.

Hãy xác minh bằng:

1. Git history và các PR thường xuyên chạm vào module.
2. Issue/incident liên quan và root-cause analysis.
3. Dependency graph, architecture test và ownership.
4. Coverage/test report ở các luồng nghiệp vụ quan trọng.
5. Phản hồi từ developer, reviewer, product owner và vận hành.

Chỉ sau khi hiểu nguyên nhân, hãy quyết định debt item ở cấp hàm, file, module hay kiến trúc.

## 9. Tạo backlog nợ kỹ thuật theo hotspot

Một debt item nên kết nối được bằng chứng kỹ thuật với ảnh hưởng nghiệp vụ và kế hoạch xử lý.

| Trường | Nội dung cần ghi |
|---|---|
| **Title** | Tên vấn đề và khu vực bị ảnh hưởng. |
| **Module / hotspot** | File, module, service hoặc capability liên quan. |
| **Evidence** | Change frequency, churn, bug history, complexity, duplication, coverage, incident và report. |
| **Business impact** | Khách hàng, giao dịch, dữ liệu, bảo mật, vận hành hoặc roadmap bị ảnh hưởng. |
| **Root cause** | Nguyên nhân cấu trúc đã được xác minh. |
| **Interest** | Chi phí lặp lại nếu tiếp tục trì hoãn. |
| **Principal / estimate** | Effort, rủi ro và phụ thuộc cần để xử lý. |
| **Owner** | Nhóm chịu trách nhiệm kỹ thuật và owner nghiệp vụ liên quan. |
| **Priority rationale** | Vì sao công việc đứng ở vị trí này trong backlog. |
| **Remediation plan** | Các bước nhỏ, PR dự kiến và biện pháp giảm thiểu tạm thời. |
| **Acceptance criteria** | Điều kiện xác nhận nguyên nhân gốc đã được xử lý. |
| **Review date** | Thời điểm đánh giá lại nếu chưa thực hiện. |

Debt item nên liên kết đến các raw findings và PR làm bằng chứng, nhưng không cần sao chép toàn bộ nội dung report vào ticket. Giữ nguồn bằng chứng có thể truy vết để khi analyzer hoặc baseline thay đổi, nhóm vẫn hiểu vì sao quyết định ưu tiên được đưa ra.

## 10. Lập kế hoạch trả nợ theo mức ảnh hưởng

Sau khi xếp ưu tiên, hãy chia công việc thành các bước có thể review và xác minh độc lập.

### Xử lý ngay

Phù hợp với rủi ro nghiêm trọng hoặc điều kiện bắt buộc, chẳng hạn lỗ hổng bảo mật, nguy cơ mất dữ liệu hoặc vi phạm quyền truy cập. Nếu chưa thể refactor toàn bộ, cần biện pháp giảm thiểu tạm thời và người chịu trách nhiệm rõ ràng.

### Xử lý trong chu kỳ gần

Phù hợp với hotspot có interest cao, thường xuyên cản trở feature work hoặc gây bug lặp lại. Có thể dành một epic nhỏ để tách trách nhiệm, bổ sung test, giảm coupling hoặc nâng cấp dependency.

### Xử lý theo cơ hội

Phù hợp với nợ ít ảnh hưởng hoặc vùng hiếm thay đổi. Khi có feature work liên quan, nhóm có thể xử lý một phần nếu phạm vi vẫn nhỏ và có test bảo vệ.

### Theo dõi

Một số hotspot có thể giảm sau khi sản phẩm ổn định hoặc một đợt phát triển kết thúc. Không nhất thiết refactor ngay nếu chi phí trả nợ cao hơn lợi ích hiện tại. Hãy ghi điều kiện kích hoạt xem xét lại, ví dụ module bắt đầu được thay đổi thường xuyên hoặc phát sinh incident mới.

## 11. Kết hợp hotspot với continuous inspection

Continuous inspection tạo ra tín hiệu theo từng commit và PR; change history và business context giúp xác định nơi cần đầu tư cải tiến.

| Nguồn | Vai trò trong ưu tiên |
|---|---|
| **Rule findings** | Chỉ ra bug tiềm ẩn, code smell, vulnerability và vi phạm quy tắc. |
| **Quality profile** | Xác định tập rule phù hợp với ngôn ngữ và loại ứng dụng. |
| **Quality gate** | Ngăn vấn đề mới có tác động cao đi vào nhánh chính theo chính sách. |
| **Coverage** | Cho biết vùng nào ít được thực thi trong test, đặc biệt ở luồng quan trọng. |
| **Duplication** | Gợi ý nơi logic lặp làm thay đổi phải cập nhật nhiều vị trí. |
| **Complexity** | Gợi ý hàm/module khó hiểu hoặc khó kiểm thử. |
| **Git/change history** | Cho biết khu vực thường xuyên thay đổi và churn. |
| **Issue/incident data** | Cho biết lỗi thực tế và ảnh hưởng đã xảy ra. |
| **Business ownership/context** | Xác định hậu quả và mức quan trọng của capability. |

Quality gate thường tập trung vào mã mới và rủi ro bắt buộc. Debt backlog dùng để ưu tiên nợ đã tồn tại. Hai cơ chế bổ sung nhau: gate ngăn tình trạng xấu đi; backlog đầu tư giảm chi phí thay đổi ở hotspot.

### Luồng làm việc tham chiếu

```mermaid
flowchart TD
    A[Continuous inspection và Git history] --> B[Phát hiện hotspot]
    B --> C[Đối chiếu issue, incident và business capability]
    C --> D[Xác minh nguyên nhân gốc]
    D --> E[Ước lượng interest và principal]
    E --> F[Ưu tiên debt backlog]
    F --> G[Chia nhỏ remediation]
    G --> H[PR, test và quality gate]
    H --> I[Đo lại hotspot và kết quả nghiệp vụ]
    I --> F
```

## 12. Ví dụ thực tế: module tính giá và module báo cáo

Một sản phẩm có hai khu vực đang được xem xét.

**Module tính giá** thay đổi nhiều lần trong mỗi sprint, có nhiều PR sửa cùng các file, thường xuyên phát sinh bug ở ngưỡng giảm giá và hoàn tiền. Analyzer báo complexity cao ở một số hàm; coverage thấp ở nhánh lỗi. Module ảnh hưởng trực tiếp đến tổng tiền giao dịch và khi có lỗi phải xử lý khiếu nại khách hàng.

**Module báo cáo cũ** có một hàm rất phức tạp và coverage thấp, nhưng chỉ chạy cho một báo cáo nội bộ theo tháng. Trong một năm gần đây, module gần như không thay đổi và chưa có incident đáng kể.

Nhóm đánh giá:

| Tiêu chí | Module tính giá | Module báo cáo cũ |
|---|---|---|
| Tần suất thay đổi | Cao | Thấp |
| Bug fix gần đây | Lặp lại ở logic ngưỡng | Ít hoặc không có |
| Complexity/coverage | Complexity cao, thiếu test nhánh quan trọng | Complexity cao, coverage thấp |
| Ảnh hưởng nghiệp vụ | Trực tiếp đến giao dịch và khách hàng | Chủ yếu phục vụ nội bộ, theo chu kỳ |
| Interest | Cao do nhiều PR phải sửa và xác minh thủ công | Thấp hơn trong bối cảnh hiện tại |
| Hướng ưu tiên | Ưu tiên xử lý | Theo dõi và xem xét khi có thay đổi liên quan |

Nhóm tạo debt item cho module tính giá: tách quy tắc giảm giá, bổ sung test cho ngưỡng và hoàn tiền, sau đó xem xét ranh giới giữa tính toán và persistence. Quality gate yêu cầu coverage mã mới đạt mục tiêu đã thống nhất và không có issue bảo mật nghiêm trọng mới. Với module báo cáo, nhóm ghi nhận nợ và đặt ngày xem xét lại trước khi có yêu cầu mở rộng.

Sau hai chu kỳ, nhóm so sánh số PR chạm vào module, bug fix, thời gian review và kết quả test. Nếu các tín hiệu cải thiện, đó là bằng chứng cho thấy việc trả nợ đã giảm chi phí thay đổi; chỉ riêng việc complexity hoặc duplication giảm chưa đủ để kết luận thành công.

## 13. Đo lường kết quả sau khi xử lý hotspot

Đánh giá sau remediation cần dùng cùng phạm vi và phương pháp đo trước đó.

### Chỉ số kỹ thuật

- Change frequency và churn của module trong các kỳ tiếp theo.
- Số bug fix/incident liên quan đến cùng nguyên nhân.
- Complexity, duplication và coupling ở vùng đã xử lý.
- Coverage và độ ổn định của test cho luồng nghiệp vụ quan trọng.
- Thời gian CI, review và thời gian hoàn tất thay đổi.

### Chỉ số nghiệp vụ/vận hành

- Số lỗi khách hàng hoặc khiếu nại liên quan.
- Tỷ lệ giao dịch cần điều chỉnh thủ công.
- Thời gian xử lý incident và khôi phục.
- Khả năng phát hành tính năng mới trong capability đó.
- Số nhóm cần phối hợp hoặc phụ thuộc để hoàn tất thay đổi.

Không phải khoản nợ nào cũng có chỉ số nghiệp vụ trực tiếp. Khi không có dữ liệu phù hợp, hãy dùng bằng chứng định tính có ví dụ cụ thể và ghi rõ giới hạn.

### Tránh quy kết sai nguyên nhân

Hotspot có thể giảm vì tính năng đã ổn định, team chuyển sang roadmap khác hoặc module bị thay thế; điều đó không nhất thiết do refactor. Tương tự, bug giảm có thể do ít người dùng hơn chứ không phải chất lượng tăng. Khi đánh giá, xem cùng release, traffic, thay đổi sản phẩm và các yếu tố bên ngoài.

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Ưu tiên chỉ theo complexity cao nhất. | Bỏ qua vùng thay đổi thường xuyên và gây chi phí thực tế. | Kết hợp change frequency, churn, bug history và business impact. |
| Coi file thay đổi nhiều là code xấu. | Refactor vùng đang phát triển bình thường mà không có bằng chứng. | Kiểm tra bug, review friction, test và nguyên nhân thay đổi. |
| Dùng churn thô mà không lọc generated/formatting. | Hotspot giả do thay đổi không mang ý nghĩa nghiệp vụ. | Làm sạch dữ liệu và thống nhất cách đếm. |
| Đánh giá business impact chỉ theo tên module. | Xếp ưu tiên sai vì không hiểu capability thực tế. | Xác nhận với product owner, nghiệp vụ và vận hành. |
| Chấm điểm với trọng số tùy ý rồi coi là sự thật. | Điểm số tạo cảm giác chính xác nhưng che giả định. | Công khai rubric, dùng như công cụ thảo luận và giữ điều kiện bắt buộc riêng. |
| Tạo một ticket cho mỗi finding. | Backlog trùng lặp, thiếu nguyên nhân gốc. | Nhóm findings theo module và root cause. |
| Đóng debt khi metric giảm. | Chi phí thay đổi hoặc rủi ro nghiệp vụ có thể vẫn còn. | Dùng acceptance criteria kỹ thuật và kết quả thực tế. |
| Không đo lại sau remediation. | Không biết khoản đầu tư có giảm interest hay không. | Theo dõi cùng các tín hiệu trước-sau và ghi yếu tố bên ngoài. |

## 15. Checklist ưu tiên nợ theo hotspot và ảnh hưởng nghiệp vụ

### Thu thập bằng chứng

- [ ] Đã xác định khoảng thời gian và cách đếm change frequency/churn.
- [ ] Đã loại hoặc phân loại generated code, vendor, bot và formatting-only changes.
- [ ] Đã đối chiếu bug fix, incident, complexity, duplication, coverage và dependency.
- [ ] Đã nhóm file theo module/capability và xác định owner.
- [ ] Đã xác minh dữ liệu lịch sử đủ đầy và có thể so sánh.

### Đánh giá ảnh hưởng

- [ ] Đã xác định luồng nghiệp vụ và nhóm khách hàng bị ảnh hưởng.
- [ ] Đã xem tác động đến giao dịch, dữ liệu, bảo mật, vận hành và roadmap.
- [ ] Đã xác nhận mức criticality với owner nghiệp vụ khi cần.
- [ ] Đã đánh giá cả tần suất thay đổi và chi phí trì hoãn.
- [ ] Rủi ro bắt buộc được xử lý theo chính sách riêng, không bị điểm tổng hợp làm giảm ưu tiên.

### Lập kế hoạch và xác minh

- [ ] Debt item mô tả nguyên nhân gốc và liên kết bằng chứng.
- [ ] Có principal/effort, interest, owner và lý do ưu tiên.
- [ ] Remediation được chia thành các bước nhỏ có test bảo vệ.
- [ ] Quality gate ngăn vấn đề mới có tác động cao.
- [ ] Có tiêu chí hoàn tất và kế hoạch đo lại sau xử lý.
- [ ] Kết quả được đánh giá cùng bối cảnh sản phẩm và các yếu tố bên ngoài.

Ưu tiên nợ kỹ thuật hiệu quả đòi hỏi nhìn cả tần suất thay đổi lẫn hậu quả nghiệp vụ. Git history, bug history và các metric continuous inspection giúp tìm điểm nóng; product context và dữ liệu vận hành giúp xác định nơi có tác động lớn. Khi nhóm xác minh nguyên nhân gốc, ghi rõ interest và principal, rồi theo dõi kết quả sau remediation, backlog sẽ phản ánh công việc thực sự làm giảm chi phí thay đổi và rủi ro cho sản phẩm.
