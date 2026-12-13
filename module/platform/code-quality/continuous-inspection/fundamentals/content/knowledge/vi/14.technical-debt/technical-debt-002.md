# Chi phí sửa ước lượng và giới hạn của mô hình công cụ

Trong đánh giá chất lượng mã liên tục, công cụ phân tích thường gắn finding với một ước lượng công sức khắc phục (remediation effort) hoặc tổng nợ kỹ thuật (technical debt). Các con số này giúp nhóm hình dung khối lượng vấn đề đang tồn tại, so sánh xu hướng qua các lần phân tích và lập kế hoạch cải tiến. Tuy nhiên, **ước lượng do công cụ tạo ra là kết quả của một mô hình và các giả định**, không phải dự báo chính xác thời gian hay chi phí mà nhóm chắc chắn sẽ phải bỏ ra.

Một rule có thể gán thời gian sửa mặc định cho mỗi issue; rule khác có thể tính theo số lần xuất hiện, kích thước đoạn mã hoặc độ phức tạp. Công cụ cộng các estimate đó để tạo tổng remediation effort hoặc technical debt. Cách tính này hữu ích khi cần một thước đo nhất quán, nhưng thường không biết đầy đủ kiến trúc, mức độ phụ thuộc, quy tắc nghiệp vụ, chất lượng test, quy trình review, lịch phát hành và năng lực của người thực hiện.

Vì vậy, hãy dùng estimate của công cụ như **tín hiệu định lượng để điều tra và lập kế hoạch sơ bộ**. Khi quyết định ngân sách hoặc cam kết thời hạn, nhóm cần xác minh finding, chia công việc thành các bước thực tế, tham chiếu dữ liệu đã hoàn thành trước đây và biểu diễn bất định bằng khoảng ước lượng. Không nên biến một con số tổng hợp thành lời hứa rằng toàn bộ nợ kỹ thuật sẽ được xử lý đúng trong số giờ đó.

## 1. Technical debt và remediation effort là gì?

Technical debt (nợ kỹ thuật) mô tả chi phí tương lai phát sinh do lựa chọn kỹ thuật làm cho việc phát triển, sửa đổi hoặc vận hành khó hơn. Nợ có thể đến từ code smell, duplication, complexity, kiến trúc phụ thuộc sai chiều, thiếu kiểm thử, dependency lỗi thời hoặc giải pháp tạm thời được giữ lại.

Trong phép ẩn dụ về nợ:

- **Principal (phần nợ gốc)** là công sức cần bỏ ra để cải thiện hoặc loại bỏ vấn đề hiện tại.
- **Interest (chi phí phát sinh)** là phần chi phí tăng thêm khi nhóm tiếp tục làm việc trên vùng mã có vấn đề: phải hiểu logic phức tạp, sửa nhiều nơi, xử lý regression hoặc mất thêm thời gian review.

Remediation effort là công sức ước lượng để sửa một vấn đề hoặc tập hợp vấn đề. Tùy công cụ và quy trình, nó có thể được biểu diễn bằng phút, giờ, ngày công hoặc một đơn vị tương đối. Đây thường là estimate cho phần sửa kỹ thuật theo mô hình của công cụ; nó không nhất thiết bao gồm toàn bộ chi phí kiểm tra, phối hợp, triển khai và rủi ro phát sinh.

Cần phân biệt ba khái niệm:

| Khái niệm | Ý nghĩa | Câu hỏi được trả lời |
|---|---|---|
| Remediation effort | Công sức dự kiến để xử lý finding hoặc nợ kỹ thuật | Cần bao nhiêu công sức kỹ thuật để sửa? |
| Risk / priority | Mức độ cần ưu tiên dựa trên khả năng xảy ra, tác động và phạm vi ảnh hưởng | Nên xử lý vấn đề nào trước? |
| Business cost / value | Chi phí nguồn lực và lợi ích nghiệp vụ khi thực hiện hoặc trì hoãn | Có đáng đầu tư thời gian vào việc này lúc này không? |

Một finding có remediation effort nhỏ vẫn có thể có rủi ro cao, chẳng hạn sửa một kiểm tra quyền truy cập bị thiếu. Một vùng mã có estimate lớn có thể ít được sử dụng và chưa cần ưu tiên ngay. Effort không thay thế đánh giá rủi ro hoặc quyết định nghiệp vụ.

## 2. Công cụ hình thành ước lượng bằng cách nào?

Không có một mô hình remediation effort duy nhất cho mọi scanner. Các nền tảng có thể dùng một hoặc kết hợp nhiều cách tiếp cận sau.

### Estimate cố định theo rule

Rule quy định một thời gian khắc phục mặc định cho mỗi finding. Ví dụ, xóa import không dùng có thể được gán vài phút; sửa một cách xử lý exception sai có thể được gán nhiều thời gian hơn. Khi rule xuất hiện nhiều lần, công cụ cộng estimate cho từng occurrence theo cấu hình.

Ưu điểm là dễ giải thích, nhất quán và ít tốn dữ liệu huấn luyện. Giới hạn là mọi occurrence của cùng rule có thể có độ khó khác nhau tùy vị trí và ngữ cảnh.

### Estimate theo kích thước hoặc số lượng

Một mô hình có thể dùng số dòng, số khối duplication, số hàm vượt ngưỡng hoặc số vị trí bị ảnh hưởng để tính effort. Ví dụ, xử lý duplication có thể được ước lượng theo số nhóm hoặc kích thước khối trùng.

Ưu điểm là phản ánh một phần quy mô công việc. Giới hạn là số lượng không cho biết các đoạn có cùng ý nghĩa hay cần phối hợp bao nhiêu module. Mười dòng lặp trong một hàm nhỏ có thể dễ xử lý hơn hai đoạn ngắn nằm ở hai bounded context khác nhau.

### Estimate theo loại vấn đề hoặc độ phức tạp

Một mô hình có thể phân loại finding theo nhóm như bug, maintainability, security, dependency hoặc architecture, rồi gán effort khác nhau. Một số hệ thống cho phép cấu hình remediation function hoặc tham số theo rule, ngôn ngữ và loại issue.

Ưu điểm là phân biệt được một phần mức độ công việc. Giới hạn là nhãn phân loại thường không chứa đầy đủ thông tin về hợp đồng API, test, dữ liệu, ownership và phạm vi triển khai.

### Estimate dựa trên dữ liệu lịch sử hoặc heuristic

Một số cách tiếp cận có thể dùng dữ liệu dự án, metric và mô hình heuristic để điều chỉnh estimate. Chất lượng phụ thuộc vào tính đại diện của dữ liệu lịch sử, cách gắn nhãn công việc và việc mô hình có được hiệu chỉnh theo môi trường thực tế hay không.

Nếu công cụ không công bố cách tính, nhóm nên xem estimate là chỉ số tham khảo và tránh diễn giải nó như một dự báo có độ chính xác đã được chứng minh.

## 3. Ví dụ cách tổng hợp remediation effort

Giả sử scanner phát hiện các vấn đề và gán estimate như sau:

| Nhóm finding | Số lượng | Estimate mỗi finding | Tổng estimate |
|---|---:|---:|---:|
| Import không dùng | 8 | 5 phút | 40 phút |
| Hàm xử lý exception cần sửa | 3 | 30 phút | 90 phút |
| Hàm vượt ngưỡng complexity | 2 | 90 phút | 180 phút |
| Nhóm duplication | 2 | 60 phút | 120 phút |
| **Tổng** | **15** |  | **430 phút (7 giờ 10 phút)** |

Đây chỉ là ví dụ số học để minh họa cách cộng estimate của mô hình. Nó không có nghĩa nhóm chắc chắn hoàn thành trong 7 giờ 10 phút. Công cụ có thể không tính thời gian đọc hiểu nghiệp vụ, xác định abstraction phù hợp, bổ sung test, review, xử lý xung đột, chạy pipeline hoặc triển khai.

Ngoài ra, các finding có thể phụ thuộc lẫn nhau. Một lần refactor có thể xử lý đồng thời nhiều issue; ngược lại, sửa một issue có thể làm lộ thêm vấn đề khác. Cộng từng estimate như thể các công việc độc lập có thể làm tổng effort cao hơn hoặc thấp hơn thực tế.

## 4. Từ estimate của công cụ đến kế hoạch công việc

Trước khi đưa technical debt vào backlog, hãy chuyển finding thành công việc có thể thực hiện và xác minh. Một quy trình hữu ích gồm:

1. **Xác nhận finding:** kiểm tra rule, vị trí, bằng chứng và trạng thái; loại trừ false positive có căn cứ.
2. **Xác định phạm vi:** tìm module, caller, dependency, dữ liệu và hành vi có thể bị ảnh hưởng.
3. **Nhóm finding liên quan:** nhiều issue có thể được giải quyết trong cùng một thay đổi hoặc một đợt refactor.
4. **Chia nhỏ công việc:** tách phân tích, thiết kế, sửa mã, test, migration, review và rollout nếu cần.
5. **Ước lượng lại:** dùng kinh nghiệm của người hiểu module và dữ liệu từ công việc tương tự để điều chỉnh estimate.
6. **Đánh giá rủi ro và giá trị:** xem khả năng xảy ra, tác động, tần suất thay đổi, chi phí trì hoãn và lợi ích khi sửa.
7. **Gán owner và tiêu chí hoàn tất:** nêu rõ kết quả cần đạt, test hoặc metric xác minh và người chịu trách nhiệm.

Estimate của công cụ có thể là điểm bắt đầu để so sánh các vùng mã, nhưng kế hoạch cần phản ánh công việc thực tế. Nếu một finding chỉ có thể sửa sau khi nâng cấp dependency hoặc thay đổi API của nhiều service, phải bổ sung các bước phối hợp đó vào kế hoạch.

## 5. Giới hạn của mô hình công cụ

### Thiếu ngữ cảnh nghiệp vụ

Scanner thường nhìn thấy cấu trúc mã, rule và một phần metadata. Nó có thể không biết một điều kiện đại diện cho chính sách tài chính, quy tắc tuân thủ hay cam kết với khách hàng. Hai hàm có complexity tương tự có thể có mức khó hiểu và hậu quả khác nhau rất nhiều.

### Không biết kiến trúc và dependency đầy đủ

Một finding trong module dùng chung có thể ảnh hưởng hàng chục consumer. Một issue khác nằm trong công cụ nội bộ chỉ được một nhóm sử dụng. Nếu mô hình không hiểu dependency graph, ownership và deployment topology, estimate có thể bỏ sót công sức phối hợp hoặc phóng đại phạm vi.

### Không biết chất lượng test và độ an toàn của thay đổi

Sửa một hàm đơn giản có thể chỉ mất vài phút nếu test đầy đủ. Cùng một sửa đổi có thể cần nhiều ngày nếu thiếu test, có hành vi legacy không được tài liệu hóa hoặc có nguy cơ làm sai dữ liệu. Công cụ đếm finding thường không biết mức độ bảo vệ của test và chi phí xác nhận tương đương hành vi.

### Không tính đầy đủ công việc ngoài mã nguồn

Estimate có thể không bao gồm:

- Đọc yêu cầu, hỏi domain expert và xác minh hành vi mong muốn.
- Thiết kế migration, cập nhật dữ liệu hoặc tương thích ngược.
- Sửa API, schema, cấu hình, pipeline và tài liệu.
- Review, phối hợp nhiều nhóm và xử lý lịch phát hành.
- Kiểm thử tích hợp, regression, hiệu năng và bảo mật.
- Triển khai, theo dõi sau phát hành và kế hoạch rollback.

### Giả định effort của các finding độc lập

Khi cộng estimate, công cụ có thể không nhận ra nhiều finding được giải quyết bởi cùng một thay đổi. Ví dụ, tách một hàm lớn có thể xử lý đồng thời complexity cao, duplication và một số code smell. Nếu cộng estimate riêng từng finding, nhóm có thể đếm trùng công việc.

Ngược lại, một finding có thể phụ thuộc vào finding khác. Sửa API chung có thể yêu cầu cập nhật tất cả caller và test tích hợp. Nếu estimate chỉ tính sửa một vị trí, tổng sẽ thấp hơn thực tế.

### Không mô hình hóa chi phí trì hoãn một cách đầy đủ

Estimate remediation thường nói về công sức sửa hiện tại, không trực tiếp đo phần lãi nợ kỹ thuật mà nhóm phải trả trong các lần thay đổi tương lai. Một đoạn code khó hiểu có thể chưa tốn nhiều thời gian để sửa hôm nay, nhưng mỗi PR sau đó đều mất thêm công sức đọc hiểu và có xác suất regression cao hơn.

### Nhạy với rule, phiên bản và cấu hình

Khi scanner nâng cấp, rule thay đổi hoặc profile bật thêm rule, số finding và tổng effort có thể tăng dù mã không thay đổi. Nếu cách tính remediation function được cập nhật, technical debt tổng cũng có thể thay đổi do mô hình chứ không phải do nhóm tạo thêm nợ.

Vì vậy, cần lưu scanner version, rule/profile version, gate configuration, phạm vi phân tích và baseline cùng với kết quả. Không so sánh các tổng estimate qua những lần chạy có cách tính khác nhau mà không ghi nhận mốc thay đổi.

## 6. Estimate không phải thời gian lịch hoặc chi phí tiền tệ

Một estimate 8 giờ thường được hiểu là một đơn vị effort theo mô hình, nhưng không có nghĩa công việc chắc chắn hoàn tất trong một ngày làm việc. Thời gian lịch còn phụ thuộc vào:

- Người có kỹ năng và kiến thức phù hợp có sẵn hay không.
- Công việc có thể làm song song hay phải chờ một bước trước đó.
- Thời gian chờ review, phê duyệt, môi trường test hoặc cửa sổ phát hành.
- Số vòng sửa lại do phát hiện thêm hành vi hoặc yêu cầu.
- Các công việc khác đang chiếm năng lực của nhóm.

Tương tự, effort không tự động là chi phí tiền tệ. Nếu cần ước lượng chi phí tài chính, tổ chức phải xác định cách quy đổi effort sang chi phí nhân lực, overhead, công cụ, môi trường và chi phí cơ hội. Không nên lấy estimate giờ của scanner nhân với một đơn giá bất kỳ rồi trình bày như chi phí thực tế.

Phân biệt các đơn vị:

| Đơn vị | Ý nghĩa |
|---|---|
| Person-hour | Một giờ công của một người |
| Person-day | Một ngày công theo quy ước của tổ chức |
| Elapsed time | Thời gian thực tế trôi qua từ bắt đầu đến hoàn tất |
| Monetary cost | Chi phí tiền tệ được quy đổi theo phương pháp tài chính |

Hai người làm song song trong bốn giờ có thể tạo ra tám person-hours nhưng elapsed time chỉ là bốn giờ. Tuy nhiên, không phải mọi công việc đều chia đôi được khi tăng số người; phối hợp và phụ thuộc có thể làm thời gian tăng.

## 7. Dùng khoảng ước lượng thay vì một con số tuyệt đối

Khi chuyển estimate của công cụ thành kế hoạch, nhóm nên biểu diễn bất định. Có thể dùng ba mức:

- **Optimistic:** công việc diễn ra thuận lợi, phạm vi rõ, test đủ và không phát sinh phụ thuộc.
- **Most likely:** kịch bản có khả năng xảy ra nhất theo hiểu biết hiện tại.
- **Pessimistic:** có thêm điều tra, cập nhật caller, migration hoặc xử lý regression.

Ví dụ, scanner ước lượng sửa một nhóm issue mất 4 giờ. Sau review, nhóm có thể đánh giá:

| Kịch bản | Effort ước lượng | Giả định |
|---|---:|---|
| Thuận lợi | 4 giờ | Logic được cô lập, test sẵn có và không cần thay đổi API |
| Khả dĩ nhất | 1 ngày công | Cần sửa code, bổ sung test và review |
| Bất lợi | 3 ngày công | Phát hiện caller khác, phải migration và chạy regression rộng |

Các con số trên chỉ minh họa cách thể hiện khoảng, không phải hệ số mặc định. Khi cần một con số kế hoạch, nhóm có thể chọn phương pháp ước lượng phù hợp với quy trình của mình và ghi rõ mức tin cậy. Với công việc chưa rõ, nên tách một bước investigation ngắn trước khi cam kết effort sửa.

## 8. Hiệu chỉnh mô hình bằng dữ liệu thực tế

Nhóm có thể đánh giá estimate của công cụ qua lịch sử các công việc đã hoàn thành. Mục tiêu là hiểu sai lệch có hệ thống ở đâu, không phải ép mọi estimate phải chính xác đến từng phút.

### Thu thập dữ liệu có ý nghĩa

Với mỗi công việc, lưu:

- Finding ID, rule ID, loại vấn đề và module.
- Estimate ban đầu của công cụ và phiên bản scanner/profile.
- Effort thực tế theo đơn vị nhất quán, nếu tổ chức có theo dõi.
- Phần việc được tính vào actual: phân tích, sửa mã, test, review hay triển khai.
- Các yếu tố làm phát sinh effort như dependency, thiếu test, migration hoặc phối hợp.
- Kết quả cuối cùng và metric/finding xác nhận sau sửa.

Không nên so sánh tool estimate với actual nếu actual được ghi theo cách khác. Ví dụ, estimate chỉ tính sửa mã còn actual bao gồm cả review và rollout; chênh lệch đó không nhất thiết chứng minh mô hình sai.

### Phân tích sai lệch

Có thể xem tỷ lệ:

\[
\text{Estimate Ratio} = \frac{\text{Effort thực tế}}{\text{Effort công cụ ước lượng}}
\]

Nếu tỷ lệ thường xuyên lớn hơn 1 ở một nhóm finding, mô hình có thể đang bỏ sót công việc như test hoặc phối hợp. Nếu tỷ lệ nhỏ hơn 1, estimate có thể quá bảo thủ hoặc nhóm đã xử lý nhiều issue trong một thay đổi chung. Tỷ lệ chỉ có ý nghĩa khi đơn vị, phạm vi và cách ghi nhận effort nhất quán.

Hãy phân tích theo rule, ngôn ngữ, module, loại công việc và mức độ phức tạp. Một tỷ lệ trung bình toàn dự án có thể che giấu việc mô hình ước lượng tốt cho style issue nhưng thấp hơn nhiều cho architecture issue.

### Cập nhật cấu hình có kiểm soát

Nếu công cụ cho phép tùy chỉnh remediation effort theo rule, hãy dùng dữ liệu lịch sử đủ đại diện, review bởi người hiểu quy trình và version hóa cấu hình. Thử nghiệm trên dữ liệu lịch sử trước khi áp dụng cho dashboard hoặc báo cáo quản trị. Không thay estimate chỉ để làm giảm tổng technical debt hiển thị.

## 9. Ưu tiên nợ kỹ thuật không chỉ dựa trên effort

Effort cho biết khối lượng sửa ước lượng; priority cần xét thêm rủi ro, tác động và lợi ích. Một cách đánh giá thực tế có thể kết hợp:

- **Risk:** khả năng lỗi hoặc khai thác và hậu quả.
- **Impact/blast radius:** dữ liệu, dịch vụ, module và người dùng bị ảnh hưởng.
- **Change frequency:** vùng mã có thường xuyên được sửa hay không.
- **Business criticality:** mức quan trọng của luồng nghiệp vụ.
- **Remediation effort:** công sức dự kiến và độ bất định.
- **Interest/cost of delay:** phần chi phí nhóm tiếp tục chịu nếu chưa sửa.
- **Dependencies:** công việc có thể thực hiện độc lập hay cần chờ thay đổi khác.

Ví dụ, một finding có estimate 15 phút nhưng liên quan đến kiểm tra quyền truy cập có thể cần ưu tiên cao hơn một nhóm duplication có estimate 8 giờ trong module ít thay đổi. Ngược lại, một module có complexity cao, thường xuyên gây regression và được chạm đến trong nhiều PR có thể đáng đầu tư refactor dù effort lớn.

Có thể dùng ma trận định tính hoặc backlog scoring, nhưng cần công bố cách chấm và không tạo cảm giác chính xác giả. Nếu dùng công thức tổng hợp, giữ các thuộc tính gốc và cho phép người có trách nhiệm điều chỉnh dựa trên bằng chứng.

## 10. Theo dõi technical debt qua các lần phân tích

Để so sánh xu hướng, cần giữ nhất quán:

- Commit SHA, branch, baseline và phạm vi mã.
- Scanner version, rule/profile version và remediation model.
- Định nghĩa effort và đơn vị đo.
- Exclusions và cách nhận diện issue mới/cũ.
- Trạng thái finding: mới, còn tồn tại, đã sửa, false positive hoặc được chấp nhận.

Dashboard có thể trình bày:

- Tổng remediation effort ước lượng theo loại finding và module.
- Nợ kỹ thuật mới phát sinh so với baseline.
- Nợ được xử lý trong kỳ và finding còn mở.
- Phân bố finding theo priority/risk.
- Xu hướng actual effort so với tool estimate nếu có dữ liệu đáng tin cậy.
- Các mốc thay đổi scanner, profile và remediation function.

Không nên chỉ nhìn tổng technical debt tăng hay giảm. Tổng có thể tăng do scanner bật thêm rule, do phạm vi phân tích mở rộng hoặc do cách tính remediation thay đổi. Cần xem breakdown và metadata của từng lần chạy để xác định nguyên nhân.

## 11. Ví dụ: công cụ ước lượng thấp hơn công việc thực tế

Một scanner phát hiện một hàm xử lý thanh toán quá phức tạp và gán remediation effort 90 phút. Khi điều tra, nhóm nhận thấy hàm này:

- Được gọi từ ba luồng nghiệp vụ khác nhau.
- Có nhiều nhánh legacy không có test.
- Ghi trạng thái giao dịch và phát sự kiện sang hệ thống khác.
- Có hợp đồng tương thích ngược với một consumer cũ.

Estimate 90 phút có thể chỉ phản ánh công sức tái cấu trúc hàm theo rule. Công việc thực tế cần chia thành:

1. Làm rõ các trạng thái giao dịch và hành vi được bảo đảm.
2. Viết test characterization cho các nhánh hiện tại.
3. Tách logic theo trách nhiệm nhưng giữ nguyên hợp đồng.
4. Cập nhật test tích hợp cho ba luồng gọi.
5. Review, chạy regression và theo dõi sau khi triển khai.

Nhóm có thể ước lượng công việc này thành một khoảng effort lớn hơn và gắn confidence thấp cho đến khi hoàn tất bước điều tra. Estimate của scanner vẫn hữu ích vì đã chỉ đúng một điểm nóng cần xem xét; nó không phải cam kết thời gian cho toàn bộ thay đổi.

Sau khi sửa, nhóm ghi actual effort theo cùng định nghĩa, lưu commit và inspection run, rồi so sánh finding/metric trước và sau. Dữ liệu này có thể giúp hiệu chỉnh cách ước lượng cho các finding tương tự trong tương lai.

## 12. Những cách sử dụng estimate dễ gây sai lệch

1. **Xem estimate như deadline:** công cụ không biết đầy đủ phụ thuộc, lịch phát hành và năng lực của nhóm.
2. **Cộng tất cả finding như công việc độc lập:** nhiều finding có thể được sửa trong cùng một refactor hoặc phụ thuộc nhau.
3. **Dùng tổng effort làm priority:** effort thấp không có nghĩa rủi ro thấp; effort cao không tự động có nghĩa cần sửa trước.
4. **Quy đổi giờ sang tiền tùy tiện:** monetary cost cần đơn giá, overhead và phương pháp quy đổi được tổ chức thống nhất.
5. **So sánh qua các phiên bản công cụ khác nhau:** remediation function hoặc phạm vi rule có thể đã thay đổi.
6. **Dùng estimate để đánh giá năng suất cá nhân:** estimate theo rule không phản ánh đầy đủ độ khó, chất lượng sửa và công việc phối hợp.
7. **Hạ estimate để làm đẹp dashboard:** làm sai lệch thông tin và khiến kế hoạch thiếu thực tế.
8. **Bỏ qua độ bất định:** một con số đơn lẻ che giấu giả định và rủi ro chưa được điều tra.

## 13. Nguyên tắc thực hành

- Hiểu mô hình remediation effort của công cụ và đơn vị mà nó sử dụng.
- Xem tool estimate là baseline tham khảo, không phải dự báo chắc chắn.
- Xác minh finding trước khi đưa vào backlog và nhóm các finding có thể được xử lý cùng nhau.
- Bổ sung effort cho phân tích, test, review, migration, phối hợp và rollout khi lập kế hoạch thực tế.
- Phân biệt remediation effort, risk/priority, elapsed time và monetary cost.
- Dùng khoảng ước lượng và confidence khi phạm vi chưa rõ.
- Hiệu chỉnh mô hình bằng actual effort có định nghĩa nhất quán và dữ liệu đủ đại diện.
- Lưu phiên bản scanner, rule/profile, baseline và remediation model để so sánh lịch sử.
- Ưu tiên theo rủi ro, tác động, tần suất thay đổi và chi phí trì hoãn, không chỉ theo số giờ sửa.
- Không dùng estimate làm chỉ tiêu năng suất cá nhân hoặc thay thế đánh giá chuyên môn.

Ước lượng chi phí sửa từ công cụ giúp biến finding thành thông tin có thể so sánh và hỗ trợ lập kế hoạch. Giá trị của nó phụ thuộc vào việc nhóm hiểu mô hình, nhận diện phần công việc bị bỏ sót và hiệu chỉnh bằng dữ liệu thực tế. Khi kết hợp estimate với rủi ro, ngữ cảnh kiến trúc và owner rõ ràng, nhóm có thể quản lý technical debt có căn cứ mà không nhầm một con số của scanner với cam kết nguồn lực chính xác.
