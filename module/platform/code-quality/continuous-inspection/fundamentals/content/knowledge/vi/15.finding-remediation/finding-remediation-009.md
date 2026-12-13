# Theo dõi trạng thái mở, đã xử lý và tái mở theo công cụ

Một finding trong Continuous Inspection có vòng đời riêng. Sau khi scanner phát hiện vấn đề, finding có thể được tiếp nhận, xác minh, giao người xử lý, sửa, đóng hoặc xuất hiện lại trong lần phân tích sau. Theo dõi đúng trạng thái giúp nhóm biết vấn đề đang ở bước nào, ai cần hành động và bằng chứng nào cho phép kết luận đã xử lý.

Tên trạng thái và cách chuyển đổi phụ thuộc công cụ. Một số nền tảng dùng các trạng thái như **Open**, **Confirmed**, **Resolved** và **Reopened**; một số nền tảng dùng workflow khác hoặc tách trạng thái khỏi lý do xử lý. Vì vậy, cần hiểu ý nghĩa của trạng thái trong công cụ đang dùng, phân biệt nó với resolution (lý do/kết quả đóng), severity, assignee và Quality Gate.

## 1. Finding có vòng đời, không chỉ là một cảnh báo

Khi phân tích mã, scanner tạo finding dựa trên rule và bằng chứng tại một phiên bản mã cụ thể. Finding cần được theo dõi qua nhiều lần phân tích vì mã có thể thay đổi, người phụ trách có thể cập nhật quyết định và cùng vấn đề có thể xuất hiện trở lại.

Một vòng đời khái quát:

1. **Được phát hiện:** finding mới xuất hiện trong kết quả phân tích.
2. **Được tiếp nhận và phân loại:** người review xác nhận đây là vấn đề cần xử lý hoặc cần điều tra thêm.
3. **Được giao xử lý:** finding có owner, mức ưu tiên và thời hạn phù hợp.
4. **Được khắc phục hoặc có quyết định:** mã được sửa, finding được xác minh là false positive, hoặc rủi ro được chấp nhận theo quy trình.
5. **Được xác minh và đóng:** lần phân tích mới cung cấp bằng chứng rằng finding đã được giải quyết hoặc có một resolution hợp lệ.
6. **Được tái mở nếu xuất hiện lại:** vấn đề được phát hiện lại hoặc quyết định đóng không còn đúng.

Trạng thái không thay thế bằng chứng. Một người có thể đánh dấu finding đã xử lý, nhưng nếu chưa có phân tích lại hoặc kiểm tra phù hợp thì nhóm vẫn chưa biết bản sửa có giải quyết đúng nguyên nhân hay không.

## 2. Các trạng thái thường gặp

Bảng dưới đây mô tả ý nghĩa phổ biến của một số trạng thái. Tên gọi và quy tắc chuyển đổi cụ thể phải được đối chiếu với tài liệu của công cụ.

| Trạng thái | Ý nghĩa thường gặp | Hành động phù hợp |
|---|---|---|
| Open | Finding mới được tạo hoặc đang chờ xử lý | Xem rule, vị trí, bằng chứng và phân loại |
| Confirmed | Người review đã xác nhận finding là vấn đề thực tế | Giao owner, ưu tiên và lên kế hoạch sửa |
| Resolved | Finding đã có quyết định kết thúc trong workflow | Kiểm tra resolution và bằng chứng đóng |
| Reopened | Finding đã từng được xử lý nhưng xuất hiện lại hoặc được mở lại | Điều tra nguyên nhân tái xuất hiện và xác định cách xử lý tiếp |
| Closed | Một số công cụ dùng để chỉ finding đã kết thúc vòng đời | Kiểm tra lịch sử và lý do đóng |

Không phải công cụ nào cũng có đủ các trạng thái này. Có công cụ chỉ dùng Open/Resolved; có công cụ dùng trạng thái riêng cho xác nhận, giao việc hoặc chấp nhận rủi ro. Một số hệ thống tự chuyển trạng thái sau khi phân tích, trong khi hệ thống khác yêu cầu người dùng cập nhật thủ công.

### Open — mới phát hiện hoặc đang chờ xử lý

Open thường là trạng thái ban đầu khi scanner tạo finding. Nó cho biết vấn đề cần được xem xét, nhưng chưa nói rằng finding đã được xác nhận hay đã được giao cho người cụ thể.

Khi tiếp nhận, người review nên:

- Xác nhận finding thuộc đúng repository, branch, commit và lần phân tích.
- Đọc rule, vị trí chính, vị trí liên quan và trace nếu có.
- Phân loại bug, vulnerability, security hotspot, code smell hoặc vấn đề metrics.
- Đánh giá severity, likelihood và confidence.
- Giao owner hoặc chuyển tới người có chuyên môn phù hợp.

Không nên để finding ở Open vô thời hạn. Nếu cần thêm bằng chứng, hãy ghi rõ thông tin còn thiếu và người phụ trách điều tra.

### Confirmed — đã xác nhận

Trong workflow có trạng thái Confirmed, trạng thái này thường biểu thị người review đã xác nhận cảnh báo phản ánh vấn đề thực tế. Nó không nhất thiết có nghĩa vấn đề đã được sửa.

Ví dụ, scanner báo dữ liệu request được nối trực tiếp vào câu SQL. Reviewer đọc dataflow và xác nhận đường đi khả thi. Finding được chuyển sang Confirmed để thể hiện đây là vấn đề cần khắc phục.

Sau khi xác nhận, nhóm cần giao owner và theo dõi việc sửa. Không nên hiểu Confirmed là trạng thái hoàn tất.

### Resolved — đã có quyết định kết thúc

Resolved thường có nghĩa finding đã được xử lý theo một kết quả cụ thể. Kết quả có thể là đã sửa, false positive hoặc một quyết định không sửa theo chính sách của công cụ.

Do đó, khi thấy Resolved, cần đọc thêm resolution. Hai finding cùng ở trạng thái Resolved có thể mang ý nghĩa rất khác:

- Một finding được đánh dấu Fixed vì lần phân tích mới không còn phát hiện vấn đề.
- Một finding được đánh dấu False Positive vì bằng chứng cho thấy rule không áp dụng trong ngữ cảnh đó.
- Một finding được đánh dấu Won't Fix hoặc tương đương vì nhóm quyết định không sửa theo chính sách đã phê duyệt.

Resolved chỉ cho biết workflow đã kết thúc theo một lý do; nó không tự chứng minh mã đã được sửa.

### Reopened — đã tái mở

Reopened thường cho biết finding từng được xử lý hoặc đóng nhưng nay cần xem xét lại. Điều này có thể xảy ra khi:

- Lỗi vẫn còn sau bản sửa.
- Một thay đổi sau đó tái tạo cùng vấn đề.
- Một biện pháp bảo vệ bị xóa hoặc thay đổi.
- Finding bị đóng nhầm hoặc dựa trên bằng chứng không đầy đủ.
- Công cụ phân tích lại và nhận diện vấn đề đã xuất hiện lại theo cơ chế tracking của nó.

Reopened là tín hiệu cần điều tra, không phải kết luận tự động rằng cùng một người đã sửa sai. Cần xem commit, trace, rule và lịch sử thay đổi để biết nguyên nhân.

## 3. Phân biệt Status, Resolution và các thuộc tính khác

Đây là điểm quan trọng khi đọc workflow của công cụ. Các trường có thể xuất hiện gần nhau trong giao diện nhưng trả lời các câu hỏi khác nhau.

| Thuộc tính | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Status | Finding đang ở bước nào trong vòng đời? | Open, Confirmed, Resolved, Reopened |
| Resolution | Vì sao finding được kết thúc hoặc xử lý? | Fixed, False Positive, Won't Fix |
| Severity | Hậu quả tiềm tàng nghiêm trọng đến đâu? | Critical, High, Medium, Low |
| Confidence | Bằng chứng cho thấy finding đúng chắc chắn đến mức nào? | High, Medium, Low |
| Assignee / Owner | Ai chịu trách nhiệm tiếp theo? | Một lập trình viên hoặc nhóm |
| Tags / Labels | Finding thuộc nhóm hoặc ngữ cảnh nào? | security, legacy, module-orders |
| Due date / SLA | Khi nào cần xử lý hoặc xem lại? | Ngày cam kết hoặc hạn theo chính sách |

Một finding có thể vẫn là Open nhưng đã được giao cho một owner. Một finding Confirmed có thể có severity cao nhưng chưa được sửa. Một finding Resolved có thể có resolution False Positive thay vì Fixed.

Nếu công cụ gộp status và resolution thành một trường hoặc dùng thuật ngữ khác, hãy ánh xạ theo ý nghĩa thực tế. Không nên suy luận rằng mọi trạng thái “Done”, “Closed” hoặc “Resolved” đều có nghĩa mã đã được sửa.

## 4. Phân biệt các resolution thường gặp

Một số workflow tách lý do đóng khỏi trạng thái. Các resolution phổ biến gồm:

| Resolution | Ý nghĩa | Bằng chứng nên có |
|---|---|---|
| Fixed | Nguyên nhân đã được sửa và finding không còn được xác nhận trong lần kiểm tra phù hợp | Commit sửa, test và kết quả phân tích lại |
| False Positive | Rule báo nhầm trong ngữ cảnh mã cụ thể | Bằng chứng đường đi không khả thi hoặc biện pháp bảo vệ đã được xác minh |
| Won't Fix | Nhóm quyết định không sửa theo chính sách hoặc đánh đổi đã được phê duyệt | Lý do, phạm vi, owner/phê duyệt và rủi ro còn lại |
| Accepted Risk / Risk Accepted | Rủi ro có thật nhưng được chấp nhận có điều kiện nếu công cụ hỗ trợ trạng thái này | Người phê duyệt, mitigation, phạm vi và ngày xem xét lại |
| Deferred | Việc xử lý được hoãn sang thời điểm sau | Lý do hoãn, owner và hạn xử lý |

Tên resolution không thống nhất giữa các sản phẩm. Một số công cụ có Won't Fix nhưng không có Accepted Risk riêng; nhóm có thể phải ghi nhận việc chấp nhận rủi ro trong hệ thống quản lý công việc hoặc trường bổ sung.

### Fixed không giống False Positive

- **Fixed:** vấn đề đã tồn tại, nhóm thay đổi mã hoặc cấu hình để giải quyết.
- **False Positive:** điều kiện mà rule báo không phản ánh vấn đề thực tế trong ngữ cảnh đã kiểm tra.

Không nên chọn False Positive chỉ vì việc sửa tốn thời gian hoặc finding khó tái hiện. Nếu rủi ro có thật nhưng được tạm chấp nhận, hãy dùng resolution phù hợp và ghi lại quyết định.

### Won't Fix không đồng nghĩa an toàn

Won't Fix thường biểu thị quyết định không sửa. Nó không khẳng định vấn đề không tồn tại. Nếu finding liên quan tới bảo mật, dữ liệu hoặc vận hành, cần ghi rõ rủi ro còn lại và người có thẩm quyền chấp nhận.

## 5. Các chuyển trạng thái và điều kiện cần xem xét

Một workflow khái quát có thể như sau:

~~~mermaid
stateDiagram-v2
    [*] --> Open: Scanner tạo finding
    Open --> Confirmed: Xác nhận là vấn đề
    Open --> Resolved: False Positive / quyết định hợp lệ
    Confirmed --> Resolved: Sửa và xác minh
    Resolved --> Reopened: Vấn đề xuất hiện lại
    Reopened --> Confirmed: Xác nhận lại
    Reopened --> Resolved: Khắc phục hoặc quyết định mới
~~~

Đây là sơ đồ khái niệm, không phải sơ đồ trạng thái bắt buộc của mọi sản phẩm. Công cụ có thể bỏ Confirmed, tự động đánh dấu Resolved sau phân tích hoặc dùng các trạng thái khác.

Trước khi chuyển trạng thái, nên kiểm tra:

| Chuyển trạng thái | Câu hỏi cần xác minh |
|---|---|
| Open → Confirmed | Có bằng chứng cho thấy finding đúng và có thể xảy ra không? |
| Open → Resolved / False Positive | Có bằng chứng đủ mạnh rằng rule không áp dụng trong ngữ cảnh này không? |
| Confirmed → Resolved / Fixed | Mã đã sửa đúng nguyên nhân và lần phân tích mới đã xác nhận chưa? |
| Confirmed → Deferred / Won't Fix | Ai phê duyệt, rủi ro còn lại là gì và khi nào xem xét lại? |
| Resolved → Reopened | Có bằng chứng mới cho thấy vấn đề vẫn tồn tại hoặc đã xuất hiện lại không? |
| Reopened → Confirmed | Đã xác định nguyên nhân tái xuất hiện và phạm vi ảnh hưởng chưa? |

Một số công cụ tự chuyển trạng thái khi scanner không còn tìm thấy finding; số khác yêu cầu người dùng xác nhận. Cần kiểm tra quy tắc matching issue của công cụ để hiểu nó nhận diện finding cũ qua các lần phân tích như thế nào.

## 6. Khi nào finding được xem là đã sửa?

Không nên chỉ dựa vào việc người viết cập nhật status bằng tay. Một finding được kết luận Fixed nên có bằng chứng phù hợp với loại vấn đề.

Với bug hoặc vulnerability, bằng chứng có thể gồm:

- Commit đã thay đổi logic gây vấn đề.
- Test hồi quy tái hiện điều kiện cũ và xác minh hành vi mới.
- Build và test liên quan đã đạt.
- Scanner chạy lại trên commit mới và không còn finding tương ứng.
- Reviewer xác nhận bản sửa không tạo đường đi rủi ro khác.

Với code smell hoặc duplication, bằng chứng có thể gồm:

- Cấu trúc mã sau refactor đã thay đổi theo mục tiêu.
- Test xác nhận hành vi vẫn giữ nguyên.
- Metrics được tính lại trên cùng phạm vi.
- Reviewer xác nhận khả năng đọc và bảo trì được cải thiện.

Với finding do cấu hình, bằng chứng có thể là cấu hình đã cập nhật, quyền đã thu hẹp và lần kiểm tra mới xác nhận trạng thái mong muốn.

Không phải finding nào cũng được scanner tự động đánh dấu Fixed ngay khi biến mất. Một số hệ thống yêu cầu phân tích nhánh chính, đồng bộ issue hoặc thao tác xác nhận. Hãy hiểu cơ chế của công cụ trước khi kết luận.

## 7. Vì sao finding có thể tái mở?

Tái mở có thể do lỗi chưa được sửa triệt để, do thay đổi mới hoặc do cách công cụ tracking finding. Cần phân biệt các tình huống sau:

### Bản sửa chỉ xử lý triệu chứng

Ví dụ, một nhánh được thêm kiểm tra null nhưng một caller khác vẫn có thể truyền giá trị null tới cùng sink. Lần phân tích sau, scanner có thể tìm thấy đường đi khác và báo lại.

### Thay đổi mới tái tạo vấn đề

Một pull request sau đó có thể thêm lại đoạn mã không an toàn hoặc bỏ qua lớp validation. Finding cũ có thể được tái mở hoặc công cụ tạo finding mới tùy khả năng nhận diện.

### Biện pháp bảo vệ bị thay đổi

Một helper từng được dùng để validate hoặc encode dữ liệu bị sửa, thay thế hoặc không còn được gọi ở mọi đường đi. Các finding phụ thuộc vào helper đó có thể xuất hiện lại.

### Finding bị đóng trước khi xác minh

Người dùng có thể đánh dấu Resolved dựa trên một thay đổi chưa được merge hoặc chưa chạy phân tích lại. Khi scanner chạy trên nhánh sau merge, vấn đề vẫn còn và finding được mở lại.

### Công cụ thay đổi rule hoặc cách phân tích

Phiên bản scanner, plugin, rule profile hoặc cấu hình mới có thể nhận diện vấn đề mà lần trước chưa báo. Đây có thể là finding mới, finding cũ được tái mở hoặc một kết quả được cập nhật tùy cơ chế của sản phẩm.

Không nên kết luận mọi lần Reopened đều do bản sửa trước kém chất lượng. Hãy so sánh finding ID, rule, vị trí, trace, commit và phiên bản analyzer.

## 8. Phân biệt Reopened với một finding mới

Hai trường hợp có thể trông giống nhau nhưng cần cách theo dõi khác:

| Tiêu chí | Reopened | Finding mới |
|---|---|---|
| Lịch sử | Có finding tương ứng từng được xử lý hoặc đóng | Không có lịch sử finding tương ứng trong tracking |
| Nguyên nhân có thể | Vấn đề cũ còn tồn tại hoặc tái xuất hiện | Một thay đổi mới tạo ra vấn đề khác |
| ID | Có thể giữ ID cũ nếu công cụ nhận diện cùng issue | Thường có định danh mới |
| Điều tra | Xem lại bản sửa và lịch sử trạng thái | Phân tích thay đổi tạo finding |
| Báo cáo | Có thể tính vào reopen rate | Tính vào số finding mới theo định nghĩa báo cáo |

Không phải công cụ nào cũng giữ nguyên ID khi finding xuất hiện lại. Matching có thể dựa vào rule, component, vị trí, hash hoặc dữ liệu tracking khác. Khi ID thay đổi, hãy so sánh rule, đoạn mã, trace và lịch sử để xác định có cùng nguyên nhân hay không.

## 9. Theo dõi trạng thái qua nhiều nhánh và pull request

Một finding có thể xuất hiện ở nhánh tính năng, nhánh chính và nhánh release. Trạng thái trên mỗi nhánh có thể khác nhau do mã và baseline khác nhau.

Ví dụ:

1. Finding được tạo trên feature branch và gắn với PR.
2. Tác giả sửa mã, push commit mới và PR analysis không còn phát hiện vấn đề.
3. PR được merge vào main.
4. Branch analysis trên main chạy lại và xác nhận finding không còn.
5. Một release branch cũ chưa nhận bản sửa có thể vẫn còn finding.

Vì vậy, khi đọc trạng thái, cần xác định rõ project, branch, PR và commit. “Resolved trên feature branch” không nhất thiết có nghĩa vấn đề đã được sửa trên mọi nhánh đang được triển khai.

### Phân biệt trạng thái theo nhánh và trạng thái toàn dự án

Một số nền tảng quản lý issue riêng theo nhánh; nền tảng khác đồng bộ trạng thái giữa các nhánh hoặc chỉ có một issue view chính. Trước khi dùng trạng thái để báo cáo, hãy xác nhận:

- Finding thuộc nhánh nào?
- Kết quả phân tích mới nhất của nhánh đó là commit nào?
- Bản sửa đã được merge vào nhánh đích chưa?
- Các nhánh release còn được hỗ trợ có nhận bản sửa không?
- Công cụ có đồng bộ status/resolution giữa các nhánh không?

## 10. Tích hợp vòng đời finding với pull request và Quality Gate

Quality Gate có thể kiểm soát số finding mới hoặc các điều kiện metrics. Tuy nhiên, gate và workflow trạng thái có vai trò khác nhau:

- **Quality Gate:** đánh giá kết quả phân tích có đáp ứng điều kiện chấp nhận hay không.
- **Finding workflow:** theo dõi từng vấn đề đang mở, được xác nhận, xử lý hoặc tái mở.
- **Triage:** quyết định ai xử lý, mức ưu tiên và lý do resolution.

Ví dụ, một PR có thể thất bại gate vì có vulnerability Critical mới. Tác giả sửa mã và chạy lại phân tích; finding không còn và gate đạt. Nếu sau đó một thay đổi khác tái tạo cùng lỗ hổng, finding có thể được mở lại hoặc tạo mới, và gate của thay đổi mới có thể thất bại lần nữa.

Cần kiểm tra cách công cụ xử lý False Positive, Won't Fix và Accepted Risk trong metrics và Quality Gate. Một số resolution có thể loại finding khỏi một số phép đếm; điều đó không có nghĩa rủi ro thực tế đã biến mất. Chính sách tổ chức cần xác định rõ ngoại lệ nào được phép và ai có quyền phê duyệt.

## 11. Lưu lịch sử và bằng chứng cho mỗi lần chuyển trạng thái

Mỗi quyết định quan trọng nên có thể truy nguyên. Một bản ghi hữu ích gồm:

| Trường | Nội dung |
|---|---|
| Finding ID / Rule ID | Định danh finding và rule |
| Repository / Branch / Commit | Vị trí của kết quả phân tích |
| Status trước và sau | Trạng thái chuyển đổi |
| Resolution | Lý do kết thúc nếu có |
| Người thay đổi | Người cập nhật hoặc phê duyệt |
| Thời điểm | Ngày giờ chuyển trạng thái |
| Bằng chứng | Trace, test, commit, kết quả scanner hoặc lý do triage |
| Owner | Người chịu trách nhiệm tiếp theo |
| Due date / Review date | Hạn xử lý hoặc ngày xem xét lại |

Lịch sử giúp trả lời các câu hỏi: ai đóng finding, dựa trên bằng chứng nào, bản sửa nằm ở commit nào và vì sao finding xuất hiện lại.

Nếu công cụ có audit log, issue activity hoặc history, hãy dùng nguồn đó làm căn cứ. Không nên chỉ lưu trạng thái hiện tại vì nó không cho biết các quyết định trước đây.

## 12. Theo dõi sức khỏe của quy trình xử lý finding

Ngoài số lượng finding đang mở, nhóm có thể theo dõi các chỉ số vận hành:

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Open findings | Số finding chưa được xử lý hoặc kết thúc | Xem quy mô công việc tồn đọng |
| Finding age | Thời gian finding đã tồn tại | Nhận diện vấn đề bị bỏ quên |
| Time to triage | Thời gian từ lúc phát hiện tới quyết định ban đầu | Đánh giá tốc độ tiếp nhận |
| Time to resolve | Thời gian từ lúc phát hiện/xác nhận tới khi đóng theo định nghĩa nhóm | Đánh giá khả năng xử lý |
| Reopen rate | Tỷ lệ finding đã đóng nhưng được mở lại | Tìm vấn đề sửa chưa triệt để hoặc quy trình xác minh yếu |
| False-positive rate | Tỷ lệ finding được xác minh là báo nhầm | Xem lại rule, profile và cấu hình |
| Accepted-risk aging | Thời gian rủi ro được chấp nhận còn tồn tại | Nhắc xem xét mitigation và quyết định |
| SLA breach | Số finding vượt thời hạn theo mức ưu tiên | Xác định điểm nghẽn và rủi ro tồn đọng |

Cần định nghĩa rõ mẫu số, mốc bắt đầu/kết thúc và cách tính cho mỗi chỉ số. Ví dụ, time to resolve có thể tính từ lúc finding được tạo hoặc từ lúc được xác nhận; hai cách cho kết quả khác nhau.

Không nên dùng reopen rate để quy lỗi cho cá nhân. Tỷ lệ cao có thể phản ánh test chưa đủ, rule thay đổi, trạng thái bị đóng sớm hoặc hệ thống thường xuyên tái tạo vấn đề. Mục đích là cải thiện cách xác minh và chất lượng bản sửa.

## 13. Ví dụ vòng đời từ Open tới Reopened

Giả sử scanner phát hiện dữ liệu request được nối vào câu SQL trong endpoint tra cứu đơn hàng.

| Thời điểm | Sự kiện | Trạng thái minh họa | Bằng chứng |
|---|---|---|---|
| T1 | Scanner phát hiện source-to-sink path | Open | Finding ID, rule, trace và commit |
| T2 | Reviewer xác nhận đường đi khả thi | Confirmed | Review trace và kiểm tra endpoint |
| T3 | Tác giả chuyển sang prepared statement | Đang xử lý | Commit sửa và test |
| T4 | CI chạy lại, finding không còn | Resolved / Fixed | Kết quả analysis mới và test pass |
| T5 | PR khác thêm lại truy vấn ghép chuỗi | Reopened hoặc finding mới | Trace mới, commit mới và lịch sử issue |

Ở T5, nhóm cần so sánh finding ID và trace để xác định công cụ đang tái mở issue cũ hay tạo issue mới. Dù là trường hợp nào, nguyên nhân tái xuất hiện cần được xử lý; nếu logic nguy hiểm được sao chép ở nhiều nơi, có thể cần cải thiện abstraction, rule hoặc review checklist.

## 14. Các sai lầm thường gặp khi quản lý trạng thái

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Coi Confirmed là đã sửa | Finding thực tế vẫn còn nhưng bị hiểu nhầm đã hoàn tất | Tách xác nhận khỏi resolution |
| Coi Resolved luôn là Fixed | False Positive hoặc Won't Fix bị hiểu thành mã đã sửa | Kiểm tra resolution và bằng chứng |
| Đóng finding bằng tay trước khi phân tích lại | Không biết bản sửa có giải quyết nguyên nhân không | Chạy lại scanner trên commit phù hợp |
| Dùng False Positive cho vấn đề khó sửa | Báo cáo và thống kê mất độ tin cậy | Dùng trạng thái defer hoặc accepted risk theo chính sách |
| Bỏ qua finding Reopened | Vấn đề có thể tồn tại trong nhánh phát hành | Điều tra commit, trace và bản sửa trước |
| Không phân biệt Reopened và finding mới | Thống kê và truy nguyên sai | Kiểm tra ID, rule, component, vị trí và lịch sử |
| Không theo dõi theo branch | Bản sửa ở một nhánh bị nhầm là đã áp dụng mọi nơi | Xác nhận trạng thái từng nhánh quan trọng |
| Không lưu lý do chuyển trạng thái | Người sau không hiểu quyết định cũ | Ghi evidence, owner, resolution và thời điểm |

## 15. Checklist theo dõi vòng đời finding

- [ ] Đã xác nhận finding thuộc đúng repository, branch, commit và lần phân tích.
- [ ] Đã hiểu ý nghĩa trạng thái theo đúng công cụ đang dùng.
- [ ] Đã phân biệt Status với Resolution, Severity, Confidence và Owner.
- [ ] Finding Open có người tiếp nhận hoặc kế hoạch điều tra.
- [ ] Finding Confirmed có owner, mức ưu tiên và hành động tiếp theo.
- [ ] Finding Resolved có resolution và bằng chứng tương ứng.
- [ ] Fixed được xác minh bằng test và phân tích lại khi phù hợp.
- [ ] False Positive có lý do và bằng chứng cụ thể.
- [ ] Won't Fix hoặc Accepted Risk có phê duyệt, mitigation và ngày xem xét.
- [ ] Finding Reopened được điều tra theo commit, trace và lịch sử trước đó.
- [ ] Đã phân biệt finding tái mở với finding mới.
- [ ] Trạng thái theo nhánh và PR được đọc đúng phạm vi.
- [ ] Lịch sử chuyển trạng thái có thể truy nguyên.
- [ ] Metrics về tuổi finding, thời gian xử lý và reopen rate có định nghĩa nhất quán.

## Kết luận

Theo dõi finding cần hiểu vòng đời và ý nghĩa trạng thái theo từng công cụ. Open thường biểu thị vấn đề mới được phát hiện; Confirmed cho biết vấn đề đã được xác nhận; Resolved biểu thị workflow đã kết thúc theo một resolution; Reopened cho biết vấn đề cần được xem xét lại vì xuất hiện hoặc được nhận diện trở lại.

Phân biệt Status với Resolution giúp tránh nhầm lẫn giữa đã sửa, false positive và quyết định không sửa. Khi mỗi lần chuyển trạng thái có owner, lịch sử và bằng chứng phù hợp, nhóm có thể theo dõi finding xuyên suốt commit, pull request và các nhánh, phát hiện sớm vấn đề tái diễn và cải thiện chất lượng xử lý dựa trên dữ liệu.

