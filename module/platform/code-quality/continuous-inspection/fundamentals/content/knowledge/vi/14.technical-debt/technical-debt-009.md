# Không dùng số giờ ước lượng như cam kết tiến độ chính xác

Ước lượng nợ kỹ thuật giúp nhóm hiểu quy mô công việc, so sánh lựa chọn và lập kế hoạch cải thiện chất lượng mã. Tuy nhiên, một con số như “16 giờ” không thể tự động chuyển thành lời hứa “sẽ hoàn thành trong hai ngày”. Số giờ thường mô tả effort dự kiến trong những giả định nhất định; thời điểm hoàn thành còn phụ thuộc vào lịch làm việc, hàng đợi, review, phối hợp, kiểm thử, dependency và những phát hiện mới trong quá trình sửa.

Nợ kỹ thuật thường nằm trong phần mã đã được phát triển qua nhiều năm. Khi bắt đầu xử lý, nhóm có thể phát hiện thiếu test, hợp đồng API không rõ, dependency cũ không tương thích hoặc phạm vi ảnh hưởng lớn hơn dự kiến. Vì vậy, ước lượng luôn có bất định. Dùng nó như một cam kết chính xác dễ tạo áp lực sai, khuyến khích cắt bỏ bước xác minh hoặc khiến nhóm bị đánh giá không công bằng khi giả định ban đầu thay đổi.

Cách làm phù hợp là dùng ước lượng như một đầu vào cho quyết định: nêu rõ phạm vi, giả định, khoảng effort, mức tin cậy, rủi ro và điều kiện cần kiểm tra tiếp. Khi cần dự báo ngày hoàn thành, hãy kết hợp thông tin đó với năng lực thực tế và dữ liệu dòng công việc, rồi trình bày dưới dạng khoảng thời gian có điều kiện.

## 1. Phân biệt effort, elapsed time và delivery date

Ba khái niệm thường bị dùng thay thế nhau nhưng đo những điều khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Effort | Tổng công sức lao động cần cho công việc | Khoảng 12–20 giờ kỹ thuật |
| Elapsed time | Thời gian trôi qua từ lúc bắt đầu tới lúc hoàn tất | 5 ngày làm việc, gồm cả thời gian chờ |
| Delivery date | Ngày dự kiến công việc được hoàn thành và sẵn sàng sử dụng | Khoảng tuần thứ hai của tháng, nếu dependency được đáp ứng |

Một công việc có thể cần 16 giờ effort nhưng kéo dài nhiều ngày vì người thực hiện còn hỗ trợ vận hành, chờ reviewer, chờ môi trường test hoặc phối hợp với nhóm sở hữu dependency. Ngược lại, nhiều người có thể cùng làm nhưng không phải lúc nào elapsed time cũng giảm tương ứng, vì có phần việc tuần tự và chi phí phối hợp.

### Ví dụ

Một hạng mục refactor module tính giá được ước lượng:

- Khảo sát và xác định contract: 3–5 giờ.
- Bổ sung characterization tests: 4–8 giờ.
- Refactor và cập nhật caller: 6–10 giờ.
- Regression test, review và sửa phản hồi: 3–6 giờ.

Tổng effort sơ bộ là khoảng 16–29 giờ. Điều này không có nghĩa một người chắc chắn hoàn thành trong 2–4 ngày. Nhóm còn cần xác nhận môi trường test, lịch review, mức độ phụ thuộc vào module khác và các phát hiện có thể xuất hiện khi khảo sát sâu hơn.

Khi báo cáo, hãy nói rõ “effort ước lượng 16–29 giờ theo phạm vi hiện tại” thay vì “cam kết xong trong 29 giờ”. Nếu cần dự báo thời điểm, phải dùng thêm lịch và dữ liệu delivery của nhóm.

## 2. Vì sao ước lượng nợ kỹ thuật có độ bất định cao?

Nợ kỹ thuật thường là hệ quả tích lũy của nhiều quyết định và thay đổi. Người lập kế hoạch có thể chưa biết hết:

- Vì sao code hiện tại được viết theo cách đó.
- Thành phần nào đang phụ thuộc vào API hoặc hành vi cũ.
- Có test nào thực sự mô tả hành vi cần giữ lại.
- Có consumer ngoài repository đang dùng interface hiện tại không.
- Dependency cũ có thể nâng cấp an toàn không.
- Một thay đổi schema có ảnh hưởng tới dữ liệu đã lưu không.
- Refactor có làm thay đổi hiệu năng hoặc thứ tự xử lý không.
- Có cần migration, feature flag hoặc rollout theo giai đoạn không.
- Có phát hiện thêm vấn đề bảo mật hoặc lỗi nghiệp vụ khi điều tra không.

Khác với một task mới có yêu cầu rõ, công việc xử lý nợ kỹ thuật thường có phần discovery. Ước lượng ban đầu có thể thay đổi sau khi nhóm hiểu rõ hơn về mã và hệ thống.

### Các nguồn bất định thường gặp

| Nguồn bất định | Ví dụ | Cách giảm bất định |
|---|---|---|
| Thiếu hiểu biết về mã | Không rõ caller nào còn dùng hàm cũ | Truy vết call site và dependency |
| Thiếu test | Không biết hành vi nào phải được giữ | Viết characterization tests |
| Phạm vi phụ thuộc rộng | Thay interface ảnh hưởng nhiều service | Lập dependency map và xác minh owner |
| Dữ liệu legacy | Dữ liệu cũ không theo schema hiện tại | Kiểm tra mẫu dữ liệu và migration |
| Tooling | Build chỉ chạy trên môi trường cũ | Thử build trong môi trường mục tiêu |
| Review/approval | Cần security hoặc architecture review | Xác định reviewer và lịch từ đầu |
| Phát hiện mới | Một finding dẫn tới vấn đề liên quan | Chia discovery và implementation thành các bước |

Không nên che giấu bất định bằng cách cộng thêm một tỷ lệ dự phòng tùy ý rồi công bố một con số duy nhất. Hãy chỉ ra nguồn chưa chắc chắn và cách kiểm tra chúng.

## 3. Ước lượng là thông tin phục vụ quyết định, không phải lời hứa

Một estimate tốt giúp trả lời:

- Công việc có đủ nhỏ để đưa vào sprint không?
- Nên xử lý hạng mục nào trước?
- Có cần thêm discovery hoặc spike không?
- Có cần người sở hữu dependency tham gia không?
- Rủi ro và chi phí có xứng đáng với lợi ích không?
- Có thể chia thành các bước phát hành nhỏ hơn không?
- Khi nào cần xem lại dự báo?

Một estimate không tự đảm bảo ngày hoàn thành. Nó được lập dựa trên thông tin và giả định tại thời điểm ước lượng. Khi phạm vi hoặc giả định thay đổi, estimate và forecast cần được cập nhật.

### Dùng ngôn ngữ rõ ràng

| Cách diễn đạt gây hiểu nhầm | Cách diễn đạt tốt hơn |
|---|---|
| “Việc này mất đúng 16 giờ.” | “Effort sơ bộ khoảng 12–20 giờ với phạm vi hiện tại.” |
| “Nhóm cam kết xong trong hai ngày.” | “Nếu không phát sinh thay đổi scope và có reviewer đúng lịch, dự kiến hoàn tất trong khoảng 3–5 ngày làm việc.” |
| “Refactor này chỉ có một ngày.” | “Phần implementation có thể cần một ngày; discovery và regression testing chưa được xác minh.” |
| “Đã estimate 40 giờ nên không được vượt.” | “40 giờ là giả định ban đầu; nếu phát hiện dependency mới, nhóm sẽ đánh giá lại phạm vi và dự báo.” |
| “Task quá hạn vì developer làm chậm.” | “Thời gian thực tế gồm effort, thời gian chờ và dependency; cần xem dữ liệu từng bước trước khi kết luận.” |

Ước lượng vẫn có thể được dùng để quản lý ngân sách hoặc capacity. Điều cần tránh là coi một con số đơn lẻ như cam kết chính xác bất kể điều kiện thực tế.

## 4. Chia nhỏ hạng mục trước khi ước lượng

Một mục nợ kỹ thuật quá rộng thường có estimate kém tin cậy. Ví dụ “hiện đại hóa module thanh toán” có thể bao gồm nhiều thay đổi độc lập và nhiều loại rủi ro.

Hãy tách thành các phần có đầu ra kiểm chứng được:

1. Khảo sát kiến trúc và dependency.
2. Xác định hành vi cần giữ và bổ sung test.
3. Thay đổi API hoặc abstraction.
4. Refactor implementation.
5. Cập nhật caller và cấu hình.
6. Chạy test hồi quy và phân tích chất lượng.
7. Triển khai, theo dõi và dọn đường tương thích cũ.

Mỗi phần nên có điều kiện hoàn thành và đầu ra rõ. Discovery có thể là một hạng mục riêng; đừng giả định mọi điều chưa biết đều nằm trong effort implementation.

### Definition of Done cho remediation

Một hạng mục xử lý nợ kỹ thuật có thể cần:

- Hành vi hiện tại và hành vi mong muốn được mô tả.
- Test bảo vệ các trường hợp quan trọng.
- Thay đổi mã hoàn tất và được review.
- Không phát sinh finding nghiêm trọng mới.
- Coverage, duplication hoặc complexity được kiểm tra trong đúng scope.
- Migration hoặc tương thích ngược được xác minh nếu có.
- Tài liệu và telemetry được cập nhật khi cần.
- Kết quả được xác nhận trên commit cuối cùng.

Nếu nhóm chỉ tính thời gian sửa code mà bỏ qua test, review, migration và xác minh, estimate sẽ thấp hơn công việc thực tế.

## 5. Ước lượng theo khoảng thay vì một con số giả chính xác

Với công việc chưa chắc chắn, dùng khoảng giúp thể hiện điều nhóm biết và chưa biết.

Ví dụ:

| Hạng mục | Khoảng effort | Mức tin cậy | Điều kiện |
|---|---:|---|---|
| Loại bỏ helper không còn dùng | 2–4 giờ | Cao | Không có caller ngoài repository |
| Bổ sung test cho module cũ | 6–12 giờ | Trung bình | Test environment hoạt động |
| Tách service có nhiều dependency | 16–32 giờ | Thấp–trung bình | Cần xác minh consumer và contract |
| Nâng dependency chính | 12–40 giờ | Thấp | Phụ thuộc tương thích runtime và migration |

Khoảng không cần quá rộng nếu nhóm đã hiểu công việc; cũng không nên quá hẹp chỉ để tạo cảm giác chắc chắn. Nếu khoảng rất rộng, đó thường là tín hiệu nên làm discovery hoặc chia nhỏ thêm.

### Ba điểm ước lượng

Có thể ghi ba giá trị:

- **Optimistic (O):** trường hợp thuận lợi nhưng vẫn thực tế.
- **Most likely (M):** trường hợp có khả năng xảy ra nhất theo hiểu biết hiện tại.
- **Pessimistic (P):** trường hợp có trở ngại hợp lý, không phải kịch bản thảm họa không giới hạn.

Một công thức PERT thường dùng để tạo giá trị tham khảo:

`E = (O + 4M + P) / 6`

Ví dụ O = 8 giờ, M = 12 giờ, P = 24 giờ:

`E = (8 + 4×12 + 24) / 6 ≈ 13,3 giờ`

Giá trị 13,3 giờ là điểm tham khảo theo mô hình, không phải lời hứa rằng công việc sẽ hoàn thành trong đúng 13 giờ 18 phút. Với dữ liệu ít hoặc phân phối không phù hợp, công thức này không làm estimate trở nên chính xác hơn. Nên báo cả khoảng và giả định, không chỉ báo kết quả tính toán.

## 6. Thể hiện mức độ tin cậy và điều kiện của estimate

Mức tin cậy mô tả độ vững của thông tin dùng để ước lượng, không phải xác suất chắc chắn hoàn thành vào một ngày cụ thể trừ khi nhóm có mô hình dữ liệu phù hợp.

Có thể dùng ba mức đơn giản:

| Mức tin cậy | Khi nào dùng | Cách trình bày |
|---|---|---|
| Cao | Phạm vi rõ, đã làm việc tương tự, dependency đã biết | Khoảng tương đối hẹp, giả định ít |
| Trung bình | Một số chi tiết cần xác minh nhưng có thể phân rã | Khoảng rộng hơn và ghi rõ câu hỏi còn mở |
| Thấp | Mã chưa hiểu, thiếu test hoặc phụ thuộc chưa rõ | Chỉ đưa khoảng sơ bộ; ưu tiên discovery trước khi cam kết kế hoạch |

Mỗi estimate nên ghi:

- Ngày ước lượng và người tham gia.
- Phạm vi và điều kiện hoàn thành.
- Những việc đã bao gồm và chưa bao gồm.
- Giả định về môi trường, reviewer và dependency.
- Rủi ro hoặc câu hỏi chưa được xác minh.
- Khoảng effort và mức tin cậy.
- Sự kiện sẽ kích hoạt xem lại estimate.

Không nên gắn mức tin cậy cao chỉ vì người ước lượng có kinh nghiệm. Bằng chứng như lịch sử task tương tự, test hiện có, dependency map và phạm vi đã rõ mới giúp tăng độ tin cậy.

## 7. Phân biệt estimate của effort với thời gian chờ

Elapsed time thường dài hơn effort vì công việc đi qua nhiều trạng thái.

Ví dụ một remediation có:

- 10 giờ phân tích và sửa mã.
- 4 giờ viết test và xác minh.
- 2 giờ xử lý review feedback.
- 1 ngày chờ reviewer.
- 1 ngày chờ môi trường tích hợp.
- 0,5 ngày chờ cửa sổ release.

Tổng effort trực tiếp là 16 giờ. Thời gian từ lúc bắt đầu tới lúc sẵn sàng phát hành có thể dài hơn nhiều ngày làm việc. Nếu báo cáo chỉ có “16 giờ”, người quản lý có thể hiểu nhầm ngày hoàn thành.

Nên theo dõi riêng:

- Active work time: thời gian thực sự làm việc.
- Queue/wait time: thời gian chờ.
- Review time: thời gian review và xử lý phản hồi.
- Blocked time: thời gian bị chặn bởi dependency hoặc môi trường.
- Cycle time: thời gian từ lúc công việc bắt đầu theo định nghĩa của nhóm tới lúc hoàn thành.
- Lead time: thời gian từ lúc yêu cầu được ghi nhận tới lúc giá trị được bàn giao.

Các tổ chức có thể định nghĩa cycle time và lead time hơi khác nhau. Điều quan trọng là dùng định nghĩa nhất quán và không trộn chúng với person-hours.

## 8. Không cộng số giờ để suy ra ngày hoàn thành của cả nhóm

Tổng effort không cho biết trực tiếp elapsed time. Một backlog gồm 100 giờ công việc không có nghĩa nhóm hai người chắc chắn hoàn thành trong 6,25 ngày. Có thể có dependency tuần tự, review chung, công việc vận hành, ngày nghỉ và giới hạn WIP.

Các lý do thường làm phép chia effort cho số người không chính xác:

- Không phải mọi task có thể làm song song.
- Một số công việc cần cùng một chuyên gia hoặc reviewer.
- Người tham gia có nhiều trách nhiệm ngoài pilot.
- Chuyển ngữ cảnh tạo chi phí.
- Công việc có dependency bên ngoài.
- Một số bước cần chờ môi trường hoặc cửa sổ phát hành.
- Thêm người có thể tăng coordination overhead.

Hãy dùng effort để hiểu quy mô và capacity cần thiết; dùng flow metrics và lịch thực tế để dự báo thời gian. Nếu có thể song song hóa, hãy thể hiện dependency và đường găng thay vì chia tổng giờ cho số người.

## 9. Dùng dữ liệu lịch sử để cải thiện forecast

Khi nhóm có đủ dữ liệu, có thể dự báo dựa trên cách công việc thực sự đi qua hệ thống.

Một số dữ liệu hữu ích:

| Dữ liệu | Dùng để làm gì |
|---|---|
| Throughput | Số hạng mục hoàn thành trong một khoảng thời gian |
| Cycle time distribution | Phân bố thời gian từ bắt đầu tới hoàn tất |
| Work item size | Kích thước tương đối của các hạng mục đã hoàn thành |
| Blocked time | Tỷ lệ hoặc thời gian bị chặn |
| Review queue | Thời gian chờ review |
| Rework rate | Tỷ lệ công việc phải làm lại |
| Defect/reopen rate | Vấn đề tái xuất hiện sau khi đóng |
| Capacity availability | Thời gian nhóm thực sự dành cho remediation |

Nếu nhóm hoàn thành trung vị 5 hạng mục mỗi tuần, điều đó không có nghĩa mọi tuần sẽ hoàn thành đúng 5. Throughput biến động theo kích thước, dependency, ngày nghỉ và mức độ ưu tiên. Có thể dùng phân bố lịch sử để mô phỏng một khoảng dự báo, nhưng cần giữ các hạng mục có kích thước tương đối tương đồng hoặc phân nhóm theo loại công việc.

### Forecast theo throughput

Ví dụ, backlog có 12 hạng mục đã được chia nhỏ tương đối đồng đều. Trong các tuần gần đây, nhóm hoàn thành 3–5 hạng mục mỗi tuần. Một dự báo đơn giản có thể là khoảng 3–4 tuần, nếu:

- Capacity không thay đổi đáng kể.
- Không có dependency mới.
- Hạng mục được chọn có kích thước tương tự lịch sử.
- Không có release hoặc incident làm đổi ưu tiên.

Đây vẫn là forecast theo dữ liệu và giả định, không phải cam kết ngày chính xác. Nếu backlog có hạng mục rất khác nhau về kích thước, cần phân loại hoặc dùng effort/risk để chọn mẫu phù hợp hơn.

## 10. Ưu tiên nợ kỹ thuật theo giá trị và rủi ro

Ước lượng effort không quyết định thứ tự xử lý. Một hạng mục nhỏ nhưng có rủi ro bảo mật cao có thể ưu tiên hơn một refactor lớn cải thiện khả năng đọc. Ngược lại, một hạng mục complexity cao ở module ít thay đổi có thể chưa cần làm ngay.

Có thể đánh giá mỗi hạng mục theo:

- Impact: tác động nghiệp vụ, bảo mật, độ tin cậy và khả năng bảo trì.
- Likelihood/exposure: khả năng vấn đề được kích hoạt hoặc vùng mã thường xuyên thay đổi.
- Change frequency: mức độ module được sửa thường xuyên.
- Remediation cost: effort và rủi ro khi sửa.
- Dependency: số nhóm hoặc thành phần cần phối hợp.
- Urgency: yêu cầu release, compliance hoặc incident.
- Confidence: mức chắc chắn về nguyên nhân và cách sửa.

Một ma trận minh họa:

| Hạng mục | Tác động | Tần suất thay đổi | Effort sơ bộ | Ưu tiên gợi ý |
|---|---|---|---:|---|
| Xử lý input không an toàn ở endpoint công khai | Cao | Cao | 8–16 giờ | Rất cao |
| Duplication trong module báo cáo ít thay đổi | Thấp–trung bình | Thấp | 12–20 giờ | Thấp hơn |
| Complexity cao trong luồng tính phí thường sửa | Trung bình–cao | Cao | 16–32 giờ | Cao |
| Nâng thư viện hết hỗ trợ có lỗ hổng đã xác nhận | Cao | Trung bình | 8–24 giờ | Rất cao |

Các nhãn và effort chỉ minh họa. Ưu tiên thực tế cần dựa trên dữ liệu hệ thống và quyết định của owner.

### Không dùng “effort thấp” làm tiêu chí duy nhất

Nếu chỉ chọn việc dễ, backlog có thể giảm nhanh nhưng rủi ro quan trọng vẫn tồn tại. Nếu chỉ chọn việc có số finding cao, nhóm có thể đầu tư vào vùng mã ít tác động. Hãy cân bằng risk reduction, change frequency, chi phí và dependency.

## 11. Ước lượng chi phí của nợ kỹ thuật mà không tạo độ chính xác giả

Nợ kỹ thuật thường được mô tả bằng remediation effort hoặc technical debt ratio. Các chỉ số này là mô hình hỗ trợ quản lý, không phải số tiền hoặc thời gian chắc chắn sẽ phát sinh.

Nếu công cụ ước lượng remediation effort theo rule, cần hiểu:

- Công cụ đang dùng giả định bao nhiêu phút/giờ cho từng loại finding?
- Có tính review, test, integration và deployment không?
- Effort có dựa trên ngôn ngữ hoặc độ phức tạp không?
- Một finding có thể trùng với finding khác hoặc cùng nguyên nhân không?
- Số liệu có được hiệu chỉnh bằng lịch sử sửa thực tế không?
- Có bao gồm phần discovery và uncertainty không?

Ví dụ, dashboard báo technical debt 120 giờ không có nghĩa nhóm sẽ cần chính xác 120 giờ để xóa toàn bộ nợ. Đó có thể là tổng remediation effort theo mô hình của scanner, chưa tính dependency, test, review và các thay đổi phát sinh.

Nên dùng con số đó để so sánh tương đối giữa module hoặc theo dõi xu hướng trong cùng một định nghĩa. Không nên chuyển trực tiếp thành ngày release hay cam kết nhân sự.

## 12. Ước lượng cho các loại remediation khác nhau

Không phải mọi hạng mục nợ kỹ thuật có cùng cấu trúc công việc.

| Loại nợ | Phần việc thường cần ước lượng | Yếu tố bất định |
|---|---|---|
| Code smell cục bộ | Hiểu rule, sửa cấu trúc, test và review | Hành vi ngầm, test thiếu |
| Duplication | So sánh logic, thiết kế abstraction, refactor, regression test | Hai đoạn giống cú pháp nhưng khác nghiệp vụ |
| Complexity | Phân tích nhánh, tách trách nhiệm, test từng path | Nhiều điều kiện biên và side effect |
| Coverage gap | Xác định nhánh chưa test, tạo fixture, viết assertion | Khó tạo dữ liệu và môi trường |
| Dependency upgrade | Compatibility review, upgrade, migration, test | Breaking changes và dependency bắc cầu |
| Architecture debt | Discovery, dependency mapping, thiết kế, migration theo bước | Nhiều team và contract bên ngoài |
| Security debt | Xác minh exploitability, sửa, test và review bảo mật | Luồng dữ liệu và môi trường triển khai |
| Build/CI debt | Phân tích pipeline, chuẩn hóa toolchain, cache và test | Runner, quyền, network và hệ thống ngoài |

Một estimate chung “mỗi finding 2 giờ” thường không phản ánh sự khác nhau này. Hãy phân loại theo loại remediation và dùng lịch sử công việc tương tự khi có thể.

## 13. Khi nào cần spike hoặc discovery thay vì estimate chi tiết?

Nếu nhóm chưa hiểu đủ để tạo một khoảng có ích, đừng giả vờ biết. Hãy tạo một hạng mục discovery có giới hạn.

Nên cân nhắc spike khi:

- Không rõ ai còn sử dụng API cũ.
- Không có test để xác định hành vi cần giữ.
- Dependency graph chưa đầy đủ.
- Không biết dữ liệu legacy có thể migration theo cách nào.
- Không chắc công cụ hoặc framework hỗ trợ thay đổi.
- Ước lượng có khoảng quá rộng để ra quyết định.
- Một rủi ro kỹ thuật có thể làm thay đổi hoàn toàn phương án.

Spike cần có câu hỏi và đầu ra cụ thể, ví dụ:

- Xác định toàn bộ caller của interface cũ.
- Tạo sơ đồ dependency của module.
- Chạy thử nâng dependency trên branch tạm.
- Viết test tái hiện một lỗi đã biết.
- Đo tác động của full scan và incremental scan.
- Xác minh một mẫu finding và cách sửa.

Spike không nên trở thành công việc nghiên cứu vô thời hạn. Đặt timebox, đầu ra và quyết định cần đưa ra sau khi hoàn tất. Sau discovery, nhóm mới ước lượng implementation với thông tin tốt hơn.

## 14. Cập nhật estimate khi hiểu biết thay đổi

Estimate là ảnh chụp của hiểu biết tại một thời điểm. Khi scope, dependency hoặc giả định thay đổi, hãy cập nhật forecast và giải thích nguyên nhân.

Một quy trình đơn giản:

1. Ghi estimate ban đầu, phạm vi và giả định.
2. Bắt đầu công việc và theo dõi các phần đã hoàn tất.
3. Ghi nhận phát hiện mới làm thay đổi phạm vi hoặc cách sửa.
4. Đánh giá tác động tới effort, elapsed time và rủi ro.
5. Thống nhất điều chỉnh scope hoặc thứ tự ưu tiên.
6. Cập nhật khoảng dự báo và mức tin cậy.
7. Giữ lịch sử estimate ban đầu để học từ sai số, không sửa lại lịch sử như thể dự báo ban đầu chưa từng tồn tại.

Không nên xem việc cập nhật estimate là thất bại. Nếu discovery tìm ra dependency chưa biết, điều chỉnh là hành động quản lý tốt. Điều cần tránh là thay estimate liên tục mà không giải thích lý do hoặc dùng estimate mới để che giấu việc lập kế hoạch thiếu dữ liệu.

### Phân biệt thay đổi scope và sai số ước lượng

- **Scope change:** yêu cầu hoặc phạm vi công việc thực sự tăng/giảm.
- **New information:** hiểu biết mới cho thấy cách làm hoặc mức độ ảnh hưởng khác dự kiến.
- **Estimation error:** estimate ban đầu không phản ánh đúng công việc dù scope và điều kiện gần như giữ nguyên.
- **Execution variance:** thời gian thực tế khác do gián đoạn, chờ hoặc thay đổi capacity.

Phân loại nguyên nhân giúp nhóm cải thiện cách ước lượng và quy trình, thay vì quy mọi chênh lệch cho hiệu suất cá nhân.

## 15. Báo cáo estimate với người quản lý và stakeholder

Một báo cáo tốt nên có cả khoảng, mức tin cậy, phạm vi và điều kiện.

Ví dụ:

~~~text
Hạng mục:
Tách logic tính phí khỏi OrderService

Mục tiêu:
Giảm coupling và cho phép kiểm thử chính sách tính phí độc lập.

Effort sơ bộ:
16–28 giờ

Mức tin cậy:
Trung bình

Đã bao gồm:
- Khảo sát call sites trong repository
- Bổ sung characterization tests
- Refactor service và cập nhật caller
- Regression test và review

Chưa bao gồm:
- Thay đổi contract của service bên ngoài
- Migration dữ liệu
- Công việc phát sinh nếu tìm thấy consumer ngoài repository

Điều kiện:
- Có test environment hoạt động
- Shared tax library có owner review
- Reviewer có thể phản hồi trong chu kỳ làm việc hiện tại

Rủi ro chính:
Chưa xác minh hết consumer của API cũ.

Bước tiếp theo:
Timebox discovery để kiểm tra consumer; cập nhật forecast sau khi có kết quả.
~~~

Báo cáo này giúp stakeholder hiểu estimate đại diện cho điều gì và điều gì có thể làm thay đổi nó. Nếu họ cần ngày dự kiến, hãy thêm forecast theo lịch và dữ liệu nhóm, kèm điều kiện; không suy ra ngày chỉ bằng cách đổi giờ thành ngày.

## 16. Đo sai số ước lượng để học, không để trừng phạt

Sau khi hoàn thành remediation, nhóm có thể so sánh estimate và actual để cải thiện cách lập kế hoạch. Nhưng không nên dùng tỷ lệ sai số như một thước đo năng suất cá nhân.

Các câu hỏi hữu ích:

- Công việc nào thường bị thiếu effort discovery?
- Dependency nào hay làm tăng elapsed time?
- Hạng mục nào có khoảng estimate quá hẹp?
- Có loại test hoặc review nào thường bị bỏ sót trong estimate?
- Estimate thay đổi vì scope, new information hay interruption?
- Nhóm có chia hạng mục đủ nhỏ để dự báo không?
- Forecast dựa trên throughput có sát với kết quả thực tế hơn không?

### Theo dõi theo nhóm loại công việc

Có thể phân tích estimate accuracy theo nhóm như code smell, duplication, dependency upgrade, test remediation hoặc architecture debt. Tránh gộp tất cả vào một tỷ lệ, vì một hạng mục sửa rule cục bộ và một migration kiến trúc có mức bất định rất khác nhau.

Nếu thường xuyên ước lượng 8 giờ nhưng actual effort là 20 giờ cho cùng một loại công việc, hãy kiểm tra giả định, test, review và dependency. Mục tiêu là cải thiện mô hình và cách phân rã công việc, không phải yêu cầu người thực hiện làm nhanh hơn bằng mọi giá.

## 17. Những anti-pattern cần tránh

| Anti-pattern | Hệ quả | Cách thay thế |
|---|---|---|
| Một con số giờ duy nhất cho công việc chưa rõ | Tạo cảm giác chắc chắn giả | Dùng range, confidence và assumptions |
| Đổi effort thành ngày hoàn thành bằng phép chia | Bỏ qua queue, review và dependency | Dùng lịch và flow data để forecast |
| Coi estimate là quota bắt buộc | Khuyến khích cắt test hoặc bỏ qua rủi ro | Review kết quả và điều kiện hoàn thành |
| Cộng toàn bộ remediation hours thành ngày release | Bỏ qua song song hóa và đường găng | Phân rã dependency và capacity |
| Dùng story points như số giờ quy đổi cố định | Mất ý nghĩa tương đối của estimation | Giữ đơn vị và cách dùng nhất quán |
| Không tính discovery, test và review | Effort thực tế thường vượt estimate | Dùng Definition of Done và breakdown |
| Cộng thêm buffer tùy ý nhưng không giải thích | Che giấu nguồn bất định | Nêu rõ rủi ro và khoảng |
| Sửa estimate cũ để khớp actual | Mất dữ liệu học hỏi | Giữ estimate ban đầu và lịch sử thay đổi |
| Đánh giá cá nhân theo estimate accuracy | Tạo động cơ estimate phồng hoặc né việc khó | Dùng dữ liệu ở cấp nhóm để cải thiện quy trình |
| Ưu tiên việc dễ vì ít giờ | Rủi ro quan trọng tiếp tục tồn tại | Ưu tiên theo impact, exposure và cost |
| Dùng debt hours của scanner làm cam kết | Nhầm mô hình remediation với effort thực tế | Xem là chỉ số tương đối và xác minh bằng mẫu |

## 18. Checklist lập kế hoạch nợ kỹ thuật bằng estimate có trách nhiệm

- [ ] Mục nợ kỹ thuật có mô tả vấn đề, tác động và điều kiện hoàn thành.
- [ ] Scope đã được xác định và chia thành các bước đủ nhỏ.
- [ ] Discovery được tách riêng khi còn nhiều điều chưa biết.
- [ ] Effort được phân biệt với elapsed time và delivery date.
- [ ] Estimate dùng khoảng phù hợp thay vì độ chính xác giả.
- [ ] Mức tin cậy, giả định và dependency được ghi rõ.
- [ ] Test, review, migration, rollout và verification được tính đến.
- [ ] Estimate được dùng cùng impact, risk, change frequency và cost để ưu tiên.
- [ ] Capacity và WIP của nhóm được xem xét khi forecast.
- [ ] Ngày dự kiến dựa trên lịch và dữ liệu flow, không chỉ phép đổi giờ.
- [ ] Có điều kiện và thời điểm xem lại estimate.
- [ ] Scope change và new information được ghi nhận riêng.
- [ ] Estimate ban đầu được giữ để phục vụ retrospective.
- [ ] Actual effort, cycle time và blocked time được dùng để học ở cấp nhóm.
- [ ] Không dùng estimate accuracy để xếp hạng hoặc trừng phạt cá nhân.

## Kết luận

Số giờ ước lượng là một cách mô tả effort dự kiến, không phải cam kết chính xác về ngày hoàn thành. Với nợ kỹ thuật, bất định đến từ lịch sử mã, test thiếu, dependency, hành vi ngầm, review và các vấn đề chỉ xuất hiện khi khảo sát sâu. Một estimate có trách nhiệm cần phạm vi rõ, khoảng effort, mức tin cậy, giả định và điều kiện xem lại.

Để dự báo tiến độ, hãy kết hợp estimate với capacity, dependency, queue, cycle time và throughput của nhóm. Khi thông tin mới làm thay đổi phạm vi, cập nhật forecast và ghi rõ nguyên nhân. Cách làm này giúp stakeholder hiểu rủi ro, nhóm ưu tiên đúng hạng mục và tổ chức cải thiện khả năng dự báo mà không biến số giờ thành lời hứa thiếu cơ sở.

