# Phân biệt lỗi mới, lỗi tồn đọng và lỗi tái xuất hiện

Khi phân tích một repository đã phát triển qua nhiều tháng hoặc nhiều năm, báo cáo chất lượng thường trộn lẫn những vấn đề vừa được tạo ra với những vấn đề đã tồn tại từ trước. Một pull request (PR) có thể thêm một lỗi mới, chạm vào một file vốn đã có nhiều cảnh báo, hoặc vô tình đưa trở lại một vấn đề từng được sửa. Nếu nhóm chỉ nhìn tổng số issue của toàn dự án, rất khó xác định thay đổi hiện tại đã làm chất lượng tốt lên hay xấu đi.

Để quản lý chất lượng mã liên tục, cần phân biệt lỗi mới (new issue), lỗi tồn đọng (existing/legacy issue) và lỗi tái xuất hiện (reintroduced hoặc reopened issue). Đây là cách phân loại theo lịch sử và mối quan hệ của phát hiện với các lần phân tích, khác với phân loại theo bản chất như bug, code smell và vulnerability. Một bug có thể là lỗi mới hoặc lỗi tồn đọng; một vulnerability có thể tái xuất hiện sau khi bản sửa bị hoàn tác. Hai chiều phân loại này bổ sung cho nhau và giúp nhóm vừa hiểu loại rủi ro, vừa biết nó phát sinh vào thời điểm nào.

## Ba trạng thái theo lịch sử của phát hiện

### Lỗi mới: phát sinh trong thay đổi đang được đánh giá

Lỗi mới là phát hiện được công cụ xác định thuộc phần mã mới hoặc phần thay đổi so với một mốc so sánh (baseline) đã chọn. Trong quy trình PR, nhóm thường quan tâm đến issue do commit hiện tại tạo ra hoặc làm lộ ra trong phần mã mới. Mục tiêu là ngăn chất lượng suy giảm thêm khi dự án tiếp tục phát triển.

Ví dụ, một PR thêm phương thức `calculateDiscount()` và công cụ phát hiện phương thức có nhánh điều kiện xử lý giá trị null không an toàn. Nếu issue này nằm trong phạm vi mã mới theo cách xác định của công cụ, nó được xem là lỗi mới. Nhóm có thể yêu cầu sửa trước khi hợp nhất theo chính sách quality gate.

Khái niệm “mới” phụ thuộc vào mốc và phương pháp so sánh. Công cụ có thể dùng nhánh đích, nhánh chính, ngày tạo baseline, commit tham chiếu hoặc dữ liệu SCM để xác định mã mới. Một issue được phát hiện lần đầu hôm nay không nhất thiết là issue mới: nó có thể nằm trong mã cũ nhưng trước đây bị bỏ qua do rule chưa bật hoặc phạm vi phân tích chưa bao phủ.

### Lỗi tồn đọng: đã có trong mã trước thay đổi hiện tại

Lỗi tồn đọng là issue đã tồn tại trong phần mã cũ trước khi PR hoặc commit đang xem xét được tạo ra. Chúng thường được gọi là legacy issues hoặc technical debt findings. Chúng có thể vẫn gây rủi ro, nhưng không nhất thiết do thay đổi hiện tại tạo ra.

Ví dụ, một module thanh toán có nhiều cảnh báo complexity từ trước. Một PR chỉ sửa nội dung hiển thị hóa đơn, không thay đổi các hàm bị cảnh báo. Những issue complexity đó là lỗi tồn đọng của module, dù báo cáo phân tích sau PR vẫn liệt kê chúng.

“Tồn đọng” không có nghĩa là vô hại hoặc được miễn sửa. Nhóm cần ghi nhận, phân loại, ưu tiên theo rủi ro và lập kế hoạch xử lý. Với vấn đề bảo mật nghiêm trọng, nhóm có thể phải xử lý ngay cả khi nó đã tồn tại lâu. Với code smell ít ảnh hưởng trong khu vực ổn định, có thể đưa vào backlog và xử lý khi có thay đổi phù hợp.

### Lỗi tái xuất hiện: vấn đề đã được xử lý nhưng quay lại

Lỗi tái xuất hiện là vấn đề từng được xác nhận xử lý hoặc đóng, nhưng sau đó được phát hiện lại. Nguyên nhân có thể là một commit hoàn tác bản sửa, một thay đổi khác làm mất biện pháp bảo vệ, hoặc cùng mẫu lỗi được sao chép sang một vị trí mới.

Ví dụ, nhóm đã thêm kiểm tra quyền truy cập vào endpoint `GET /orders/{id}` và đóng cảnh báo. Vài sprint sau, một refactor thay thế hàm kiểm tra bằng logic cũ và bỏ mất điều kiện xác minh chủ sở hữu đơn hàng. Nếu vấn đề xuất hiện lại ở cùng vị trí logic, đó có thể là cảnh báo tái mở hoặc tái xuất hiện. Nếu một endpoint khác sao chép logic thiếu kiểm tra, đó có thể là vấn đề mới cùng nguyên nhân, chứ không nhất thiết là cùng một issue.

Lỗi tái xuất hiện cần được liên kết với lịch sử xử lý trước đó để nhóm tìm ra vì sao biện pháp sửa không được giữ. Ngoài sửa vị trí hiện tại, nhóm nên xem xét test hồi quy, review checklist, helper dùng chung hoặc rule có thể ngăn mẫu lỗi quay lại.

## Bảng so sánh nhanh

| Nhóm theo lịch sử | Mối quan hệ với thay đổi hiện tại | Câu hỏi chính | Hướng quản lý |
|---|---|---|---|
| Lỗi mới | Phát sinh trong phần mã mới hoặc thay đổi theo baseline | PR này có thêm vấn đề không? | Kiểm tra qua PR và quality gate; sửa trước khi hợp nhất theo chính sách |
| Lỗi tồn đọng | Đã tồn tại trước thay đổi hiện tại | Nợ chất lượng nào đang còn trong hệ thống? | Lưu backlog, đánh giá rủi ro và lập kế hoạch xử lý |
| Lỗi tái xuất hiện | Vấn đề đã được xử lý trước đây nhưng được phát hiện lại | Vì sao biện pháp sửa trước không còn hiệu lực? | Liên kết lịch sử, tìm commit gây tái xuất hiện và bổ sung phòng ngừa |

Một issue cũng có thể chuyển nhóm theo thời gian. Issue mới sau khi được phát hiện sẽ trở thành issue tồn tại trong các lần phân tích tiếp theo. Nếu được sửa và xác nhận, nó chuyển sang trạng thái đã xử lý. Nếu xuất hiện lại sau khi đóng, nó trở thành issue tái mở hoặc tái xuất hiện theo workflow của công cụ.

## Hai chiều phân loại: bản chất và lịch sử

Đừng nhầm nhóm theo lịch sử với loại phát hiện. “Bug”, “code smell” và “vulnerability” mô tả bản chất vấn đề. “Mới”, “tồn đọng” và “tái xuất hiện” mô tả quan hệ của vấn đề với lịch sử mã và các lần phân tích.

| Bản chất phát hiện | Có thể là lỗi mới? | Có thể là lỗi tồn đọng? | Có thể tái xuất hiện? |
|---|---:|---:|---:|
| Bug | Có | Có | Có |
| Code smell | Có | Có | Có |
| Vulnerability | Có | Có | Có |
| Security hotspot cần review | Có | Có | Có thể được phát hiện lại hoặc mở lại khi bối cảnh thay đổi |

Ví dụ, một SQL injection có thể là vulnerability mới trong PR; một hàm quá dài có thể là code smell tồn đọng từ nhiều năm; một lỗi kiểm tra quyền từng được sửa rồi bị hoàn tác có thể là vulnerability tái xuất hiện. Việc xác định cả hai chiều giúp nhóm chọn đúng người xử lý và đúng thời hạn.

## Baseline quyết định cách nhận diện lỗi mới

Baseline là mốc tham chiếu mà công cụ dùng để xác định phần mã cũ và phần mã mới. Mốc này có thể dựa trên nhánh chính, nhánh đích của PR, một commit cụ thể hoặc một thời điểm. Cách thiết lập phụ thuộc công cụ và mô hình làm việc của repository.

### Baseline theo nhánh hoặc commit tham chiếu

Khi phân tích PR, hệ thống có thể so sánh nhánh làm việc với nhánh đích. Các dòng mới hoặc thay đổi trong diff là cơ sở để xác định issue mới. Cách này phù hợp với phản hồi theo PR, nhưng cần bảo đảm nhánh đích được cập nhật và phân tích có đủ lịch sử SCM.

Nếu nhánh đích thay đổi trong lúc PR đang mở, phạm vi diff và kết quả phân tích có thể thay đổi. Vì vậy, cần gắn báo cáo với commit cụ thể và chạy lại khi PR được cập nhật hoặc rebase.

### Baseline theo ngày hoặc giai đoạn

Một số công cụ cho phép chọn ngày làm mốc để phân biệt mã mới với mã cũ. Mọi thay đổi sau mốc đó có thể được tính là mã mới theo quy tắc công cụ. Cách này dễ áp dụng khi bắt đầu kiểm soát một dự án lâu năm, nhưng mốc ngày không phải lúc nào cũng phản ánh chính xác từng PR.

Nếu ngày baseline bị thay đổi tùy tiện, issue cũ có thể bị chuyển thành issue mới hoặc ngược lại. Nhóm cần ghi lại thời điểm, lý do và người thay đổi baseline.

### Baseline theo commit cụ thể

Một commit ổn định có thể được dùng làm mốc để theo dõi chất lượng mã mới từ thời điểm đó. Cách này giúp tái lập kết quả và liên kết dữ liệu với lịch sử Git. Tuy nhiên, nếu commit bị thay thế, nhánh bị viết lại hoặc lịch sử không đầy đủ, việc xác định phần mã mới có thể gặp sai lệch.

### Baseline phải được quản lý như cấu hình chất lượng

Baseline ảnh hưởng trực tiếp đến số lượng issue mới, kết quả quality gate và xu hướng dashboard. Vì vậy, thay đổi baseline cần có lý do và ghi nhận trong lịch sử cấu hình. Không nên đổi baseline chỉ để làm số issue mới giảm hoặc giúp gate đạt.

Khi baseline thay đổi, nhóm nên xem lại:

- Mốc tham chiếu mới là nhánh, commit hay thời điểm nào?
- Issue nào chuyển từ cũ sang mới hoặc từ mới sang cũ?
- Phạm vi file và module có thay đổi không?
- Báo cáo trước và sau có còn so sánh trực tiếp được không?
- Các PR đang mở có cần phân tích lại không?

## Xác định lỗi mới qua PR và CI

Trong quy trình liên tục, phân tích PR là điểm kiểm soát quan trọng vì nó đánh giá thay đổi trước khi hợp nhất. Một luồng phổ biến gồm:

1. Developer tạo commit và mở PR.
2. CI checkout đúng commit và lấy thông tin nhánh đích hoặc baseline.
3. Build tạo bytecode, classpath và các báo cáo cần thiết.
4. Analyzer quét phần mã theo phạm vi đã cấu hình và nhận diện issue.
5. Công cụ đối chiếu issue với baseline để xác định issue mới và issue đã tồn tại.
6. Quality gate kiểm tra điều kiện trên mã mới, chẳng hạn không có blocker mới hoặc coverage đạt ngưỡng.
7. Developer xử lý issue mới, đẩy commit tiếp theo và CI phân tích lại.
8. Sau hợp nhất, nhánh chính tiếp tục được quét để cập nhật trạng thái chất lượng tổng thể.

```mermaid
flowchart TD
    A[Commit và mở PR] --> B[Checkout commit cùng baseline]
    B --> C[Build và thu thập bằng chứng]
    C --> D[Phân tích mã]
    D --> E[Đối chiếu issue với baseline]
    E --> F[Phân nhóm: mới và tồn đọng]
    F --> G[Quality gate trên mã mới]
    G --> H{Gate đạt?}
    H -->|Không| I[Sửa issue mới và cập nhật PR]
    I --> B
    H -->|Có| J[Review và hợp nhất theo chính sách]
    J --> K[Phân tích nhánh tích hợp]
    K --> L[Theo dõi issue tồn đọng và tái xuất hiện]
```

Không phải công cụ nào cũng nhận diện issue mới theo cùng cách. Có hệ thống so sánh vị trí và fingerprint; có hệ thống dựa vào SCM hoặc new code definition. Người đọc cần hiểu cách công cụ xác định new code trước khi dùng số liệu để đánh giá PR.

## Lỗi tồn đọng cần được quản lý có chủ đích

Một dự án lâu năm có thể chứa nhiều issue hơn khả năng xử lý trong một sprint. Nếu mọi issue cũ đều được đưa vào gate của từng PR, nhóm có thể bị chặn liên tục bởi nợ chất lượng không liên quan đến thay đổi hiện tại. Nếu bỏ qua hoàn toàn issue cũ, rủi ro nghiêm trọng có thể tiếp tục tồn tại.

Giải pháp là quản lý issue tồn đọng trong backlog có ưu tiên, đồng thời bảo đảm thay đổi mới không làm tình hình xấu thêm. Nhóm có thể phân loại backlog theo:

- **Mức độ ảnh hưởng:** tác động đến chức năng, dữ liệu, bảo mật hoặc khả năng vận hành.
- **Mức phơi nhiễm:** đường gọi có thể truy cập từ bên ngoài, quyền cần có và ranh giới tin cậy.
- **Phạm vi:** số module, dịch vụ, người dùng hoặc luồng nghiệp vụ bị ảnh hưởng.
- **Tần suất thay đổi:** khu vực thường xuyên được sửa có thể là cơ hội tốt để xử lý smell và duplication.
- **Chi phí khắc phục:** độ khó, nguy cơ hồi quy và phụ thuộc cần phối hợp.
- **Khả năng phát hiện:** có test, log hoặc dữ liệu giúp xác minh vấn đề không?

Một issue tồn đọng nghiêm trọng vẫn có thể cần được xử lý ngay. Quy tắc “chỉ chặn mã mới” là cách quản lý nợ chất lượng, không phải lý do miễn trừ các rủi ro bảo mật hoặc lỗi đang ảnh hưởng người dùng.

### Đường cơ sở và nguyên tắc không làm nợ tăng thêm

Nhóm có thể ghi nhận hiện trạng mã cũ làm baseline, sau đó áp quality gate cho mã mới. Ví dụ, nếu repository đã có 300 issue code smell, nhóm có thể đặt mục tiêu không thêm code smell mới có severity cao trong PR, đồng thời dành một phần năng lực mỗi sprint để xử lý các issue cũ theo ưu tiên.

Khi issue cũ được sửa trong một PR, kết quả có thể được ghi nhận là giảm nợ tồn đọng. Cần bảo đảm báo cáo phân biệt việc sửa issue cũ với việc không phát sinh issue mới. Hai kết quả này đều có giá trị nhưng phản ánh hai loại cải thiện khác nhau.

## Nhận diện lỗi tái xuất hiện và phân biệt với lỗi tương tự

Không phải mọi cảnh báo có cùng mô tả đều là cùng một issue. Để xác định tái xuất hiện, nhóm cần đối chiếu nhiều dấu hiệu.

### Fingerprint và định danh issue

Fingerprint là dấu hiệu nhận diện do công cụ tạo từ rule, vị trí logic, đoạn mã hoặc ngữ cảnh liên quan. Nó giúp theo dõi một issue qua các lần phân tích dù dòng mã có thể dịch chuyển. Tuy nhiên, fingerprint không phải định danh tuyệt đối: refactor lớn, thay đổi rule hoặc nâng phiên bản analyzer có thể làm fingerprint thay đổi.

Khi cảnh báo quay lại, hãy kiểm tra ID/fingerprint, rule, nội dung, vị trí logic và lịch sử trạng thái. Không chỉ dựa vào việc cùng một file hoặc cùng dòng mã.

### Cùng vấn đề quay lại ở cùng vị trí

Nếu một issue đã được xác nhận sửa, sau đó cùng logic lỗi xuất hiện trở lại ở vị trí cũ, nhóm có thể mở lại issue hoặc ghi nhận tái xuất hiện theo workflow. Cần tìm commit đã hoàn tác hoặc làm mất bản sửa.

### Cùng mẫu lỗi ở vị trí khác

Nếu một module khác xuất hiện cùng loại bug hoặc vulnerability, đó thường là một issue mới có cùng nguyên nhân hoặc cùng pattern. Nhóm nên liên kết chúng như các vấn đề liên quan để tìm biện pháp phòng ngừa chung, nhưng không nên gộp lịch sử của hai vị trí thành một issue nếu công cụ quản lý chúng riêng biệt.

### Cảnh báo xuất hiện do thay đổi rule hoặc phạm vi

Một rule mới được bật, một profile thay đổi hoặc một thư mục được đưa trở lại phạm vi có thể làm cảnh báo cũ xuất hiện lần đầu trong báo cáo. Đây không nhất thiết là lỗi vừa được đưa vào mã hoặc lỗi đã tái xuất hiện. Nhóm cần xem lịch sử cấu hình và thời điểm mã được tạo để phân loại chính xác.

## Quy trình điều tra khi issue tái xuất hiện

Khi một issue đã đóng được phát hiện lại, hãy xử lý theo trình tự sau:

1. **Xác nhận danh tính:** đối chiếu fingerprint, rule, vị trí logic và nội dung để xác định đây là cùng issue hay một issue tương tự.
2. **Kiểm tra lịch sử trạng thái:** tìm thời điểm issue được phát hiện, nhận xử lý, sửa, xác minh và đóng.
3. **Tìm bản sửa trước:** xác định PR, commit và test đã dùng để xác nhận lần trước.
4. **Tìm thay đổi gây tái xuất hiện:** xem commit nào hoàn tác hoặc bỏ qua biện pháp bảo vệ, kể cả khi dòng mã cảnh báo không thay đổi trực tiếp.
5. **Đánh giá nguyên nhân sâu:** bản sửa trước có chỉ xử lý một vị trí? Test có bảo vệ hành vi hay chỉ kiểm tra chi tiết triển khai? Review có bỏ qua một đường gọi?
6. **Khôi phục và cải thiện biện pháp:** sửa mã, bổ sung test hồi quy, cập nhật helper hoặc rule phù hợp và điều chỉnh quy trình review nếu cần.
7. **Xác minh trên commit mới:** chạy phân tích, test và review; lưu liên kết đến lịch sử trước để có thể theo dõi.

Ví dụ, nhóm từng khắc phục lỗi thiếu kiểm tra quyền bằng cách thêm một điều kiện vào controller. Sau refactor, một developer chuyển logic sang service nhưng quên chuyển điều kiện phân quyền. Test cũ chỉ kiểm tra controller nên không phát hiện đường gọi service trực tiếp. Khi issue quay lại, nhóm cần sửa tại ranh giới kiểm soát phù hợp và bổ sung test cho mọi đường gọi, thay vì chỉ thêm lại điều kiện ở controller.

## Trạng thái vòng đời của issue

Nhóm nên định nghĩa rõ trạng thái quản lý để không nhầm “đã sửa” với “đã xác minh”. Tên gọi thực tế phụ thuộc công cụ.

| Trạng thái nghiệp vụ | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| New / Open | Phát hiện mới được ghi nhận | Triage, phân loại và giao người xử lý |
| Confirmed | Đã xác nhận phát hiện phản ánh vấn đề thực | Ưu tiên và tạo công việc sửa |
| In progress | Đang điều tra hoặc sửa | Liên kết PR/commit và cập nhật tiến độ |
| Resolved / Fixed | Đã có bản sửa được ghi nhận | Chờ phân tích và test xác minh trên commit mới |
| Verified / Closed | Có bằng chứng xác nhận đã xử lý | Theo dõi các lần phân tích sau |
| Reopened / Reintroduced | Issue đã đóng nhưng được phát hiện lại | Điều tra nguyên nhân và liên kết lịch sử cũ |
| False positive | Cảnh báo không đúng trong ngữ cảnh đã xác minh | Lưu bằng chứng và lý do miễn trừ |
| Won't fix / Accepted risk | Vấn đề có thật nhưng được quyết định chưa sửa | Ghi người phê duyệt, phạm vi và thời điểm xem xét lại |

Một số công cụ tự động đóng issue khi không còn phát hiện, trong khi công cụ khác yêu cầu thao tác thủ công. Nhóm cần hiểu quy tắc chuyển trạng thái của nền tảng đang dùng và tránh đồng nhất trạng thái của scanner với trạng thái ticket trong hệ thống quản lý công việc.

## Theo dõi xu hướng thay vì chỉ đếm tổng số issue

Để biết quy trình có cải thiện chất lượng hay không, cần theo dõi riêng issue mới, issue tồn đọng được xử lý và issue tái xuất hiện. Tổng số issue có thể giảm vì nhóm sửa nhiều lỗi cũ, nhưng vẫn có thể phát sinh nhiều lỗi mới. Ngược lại, tổng số issue có thể tăng khi nhóm bật thêm rule hoặc mở rộng phạm vi phân tích, dù chất lượng mã không đột ngột xấu đi.

Các chỉ số vận hành hữu ích gồm:

| Chỉ số | Cách hiểu | Lưu ý khi diễn giải |
|---|---|---|
| Số issue mới theo kỳ | Số phát hiện mới trong commit/PR hoặc giai đoạn | Cần giữ ổn định baseline và phạm vi |
| Tỷ lệ PR có issue mới | PR có ít nhất một issue mới chia cho tổng PR được phân tích | Phụ thuộc kích thước PR, loại thay đổi và rule bật |
| Số issue tồn đọng | Các issue cũ chưa được xác nhận xử lý | Nên phân nhóm theo type, severity, module và tuổi issue |
| Số issue tồn đọng đã xử lý | Issue cũ được sửa và xác minh trong kỳ | Chỉ tính sau khi có bằng chứng xác nhận |
| Tỷ lệ tái mở | Issue đã đóng nhưng sau đó được xác định là quay lại | Cần phân biệt cùng issue với issue tương tự ở nơi khác |
| Tuổi issue | Thời gian từ lần đầu phát hiện đến hiện tại hoặc đến khi đóng | Nên xem cùng mức độ nghiêm trọng và trạng thái |
| Thời gian xử lý | Thời gian từ khi tiếp nhận đến khi xác nhận sửa | Tách thời gian chờ, sửa và xác minh để tìm điểm nghẽn |

Không nên dùng các chỉ số này làm bảng xếp hạng cá nhân. Số issue mới phụ thuộc độ lớn và độ khó của thay đổi; số issue tồn đọng phụ thuộc lịch sử dự án; tỷ lệ tái mở phụ thuộc cách công cụ nhận diện và cách nhóm quản lý trạng thái. Hãy dùng dữ liệu để tìm khu vực cần hỗ trợ và cải thiện quy trình.

## Ví dụ tổng hợp qua nhiều lần phân tích

Giả sử nhánh chính có 120 issue tồn đọng trước khi bắt đầu sprint. Một PR mới thêm chức năng tra cứu:

- CI phát hiện 2 bug mới và 1 code smell mới trong phần mã thay đổi.
- Báo cáo vẫn hiển thị 120 issue cũ ở các module khác.
- Developer sửa 2 bug và refactor code smell; lần phân tích sau xác nhận cả 3 issue đã được xử lý.
- Trong PR tiếp theo, một thay đổi làm mất kiểm tra quyền đã được sửa ở sprint trước. Scanner phát hiện lại issue cùng vị trí logic.

Sau hai PR, số issue tồn đọng không còn là 120 vì ba issue mới đã được xử lý, nhưng một issue cũ tái xuất hiện. Cần ghi nhận riêng: ba issue được xác nhận xử lý, một issue tái mở và số issue mới phát sinh ở PR tiếp theo. Chỉ nhìn tổng số issue có thể không cho thấy sự kiện quan trọng nhất là biện pháp kiểm tra quyền đã bị mất.

Nhóm cần tìm commit gây tái xuất hiện, bổ sung test cho đường gọi bị bỏ sót và xem lại quy trình review. Đồng thời, quality gate tiếp tục bảo vệ mã mới để các PR sau không thêm vấn đề mới.

## Những lỗi quản lý thường gặp

- **Coi mọi issue được phát hiện lần đầu là lỗi mới:** issue cũ có thể chỉ mới được phát hiện do rule hoặc phạm vi thay đổi.
- **Không xác định baseline:** số liệu new code thay đổi theo từng lần chạy và không thể giải thích.
- **Đổi baseline để giảm issue mới:** làm mất tính nhất quán và che xu hướng suy giảm.
- **Bỏ qua toàn bộ issue tồn đọng:** một vulnerability nghiêm trọng có thể tiếp tục ảnh hưởng người dùng.
- **Chỉ chặn issue mới nhưng không có kế hoạch nợ cũ:** chất lượng lịch sử không được cải thiện.
- **Đánh đồng issue tương tự với cùng issue:** mất khả năng truy vết vị trí và lịch sử sửa riêng.
- **Đóng issue ngay sau commit:** chưa có bằng chứng rằng bản sửa đã được phân tích và kiểm thử thành công.
- **Không liên kết issue tái mở với bản sửa trước:** nhóm không tìm được nguyên nhân vì sao lỗi quay lại.
- **So sánh số liệu qua các cấu hình khác nhau:** thay đổi profile, scanner hoặc phạm vi có thể giải thích biến động thay vì chất lượng mã.
- **Dùng số issue để đánh giá developer:** khuyến khích né tránh thay đổi khó hoặc đóng cảnh báo thiếu bằng chứng.

## Quy ước vận hành đề xuất

Để phân loại nhất quán, nhóm nên thống nhất các quy ước sau:

1. Mỗi báo cáo phải gắn với commit, nhánh, profile, phạm vi và baseline đã dùng.
2. Issue mới được xác định theo định nghĩa new code của công cụ; ghi rõ mốc so sánh trong tài liệu dự án.
3. Issue tồn đọng được lưu trong backlog có owner, loại vấn đề, mức độ và kế hoạch xử lý.
4. Issue nghiêm trọng được đánh giá theo rủi ro thực tế dù đã tồn tại từ trước.
5. Issue đã sửa chỉ được đóng sau khi phân tích lại và test/review phù hợp cung cấp bằng chứng.
6. Issue tái xuất hiện phải được đối chiếu lịch sử, liên kết với bản sửa trước và điều tra commit gây ra.
7. Issue tương tự ở vị trí khác được liên kết như vấn đề cùng nguyên nhân, nhưng vẫn giữ định danh riêng nếu là phát hiện khác.
8. Thay đổi baseline, rule hoặc phạm vi cần có lý do, người chịu trách nhiệm và ghi nhận tác động đến metric.
9. Dashboard theo dõi riêng issue mới, issue tồn đọng, issue đã xử lý và issue tái mở.

## Checklist phân loại theo lịch sử

- [ ] Báo cáo gắn với đúng commit và nhánh.
- [ ] Đã xác định baseline và định nghĩa new code của công cụ.
- [ ] Đã kiểm tra issue có nằm trong phần mã thay đổi hay chỉ mới được phát hiện ở mã cũ.
- [ ] Đã xem lịch sử issue, fingerprint và trạng thái trước đó.
- [ ] Đã phân biệt cùng issue tái xuất hiện với issue tương tự ở vị trí khác.
- [ ] Issue tồn đọng được ưu tiên theo rủi ro, không bị bỏ qua chỉ vì cũ.
- [ ] Bản sửa có PR/commit liên kết và được xác minh bằng phân tích/test.
- [ ] Thay đổi baseline, rule và phạm vi được ghi nhận.
- [ ] Dashboard và backlog tách được issue mới, tồn đọng, đã xử lý và tái mở.

## Kết luận

Lỗi mới phản ánh vấn đề phát sinh trong phần mã thay đổi theo baseline; lỗi tồn đọng là vấn đề đã có từ trước và cần được quản lý theo rủi ro; lỗi tái xuất hiện là vấn đề đã được xử lý nhưng quay lại hoặc xuất hiện lại sau một thay đổi. Việc phân loại này khác với bug, code smell và vulnerability, vốn mô tả bản chất của phát hiện. Khi nhóm quản lý baseline rõ ràng, dùng phân tích PR để ngăn issue mới, duy trì backlog cho nợ chất lượng và liên kết issue tái mở với lịch sử sửa, báo cáo CI sẽ cho thấy chính xác hơn tác động của từng thay đổi và hỗ trợ cải tiến chất lượng qua thời gian.
