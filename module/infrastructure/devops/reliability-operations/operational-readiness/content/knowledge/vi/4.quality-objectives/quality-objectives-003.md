# Thiết lập mục tiêu mức dịch vụ (SLO) và cửa sổ đo lường

Một dịch vụ có thể trả lời yêu cầu thành công trong phần lớn thời gian nhưng vẫn khiến người dùng thất vọng nếu những lỗi còn lại tập trung vào luồng quan trọng, thời điểm cao điểm hoặc nhóm khách hàng lớn. Ngược lại, một cảnh báo CPU cao chưa chắc có nghĩa người dùng đang gặp vấn đề. Để đánh giá độ tin cậy theo cách có thể hành động, nhóm cần xác định chất lượng nào quan trọng với người dùng, đo chất lượng đó bằng dữ liệu nhất quán và đặt mục tiêu trong một khoảng thời gian rõ ràng.

**Service Level Objective (SLO)** là mục tiêu chất lượng của dịch vụ trong một cửa sổ đo lường xác định. SLO biến kỳ vọng về độ tin cậy thành tiêu chí có thể theo dõi, thảo luận và dùng để ra quyết định phát hành. Trong Operational Readiness, SLO cần được xác định trước khi bàn giao để nhóm biết thế nào là hoạt động đủ tốt, khi nào cần phản ứng và ai chịu trách nhiệm khi mục tiêu bị đe dọa.

## 1. Phân biệt SLI, SLO, SLA và Error Budget

Bốn khái niệm liên quan với nhau nhưng có vai trò khác nhau:

- **SLI (Service Level Indicator):** chỉ số đo một khía cạnh chất lượng dịch vụ mà người dùng quan tâm, ví dụ tỷ lệ yêu cầu thành công, độ trễ, độ mới dữ liệu hoặc tỷ lệ công việc hoàn tất đúng hạn.
- **SLO (Service Level Objective):** mục tiêu đặt ra cho một SLI trong một cửa sổ đo lường, ví dụ ít nhất 99,9% yêu cầu hợp lệ phải thành công trong 30 ngày gần nhất.
- **SLA (Service Level Agreement):** thỏa thuận hoặc cam kết dịch vụ với khách hàng hay bên sử dụng, có thể quy định cách đo, phạm vi, ngoại lệ và hệ quả khi không đáp ứng.
- **Error Budget:** phần lỗi hoặc suy giảm được phép theo SLO trong cửa sổ đo. Đây là cách diễn đạt phần rủi ro còn lại khi mục tiêu không yêu cầu chất lượng tuyệt đối 100%.

SLI trả lời “chất lượng đang được đo như thế nào?”, SLO trả lời “mức chất lượng nào là mục tiêu?”, SLA trả lời “đã cam kết điều gì với bên sử dụng?”, còn Error Budget trả lời “dịch vụ còn bao nhiêu khoảng dung sai trước khi vi phạm mục tiêu?”.

Không nên coi SLO và SLA là một. SLO thường là mục tiêu vận hành nội bộ để nhóm chủ động quản lý độ tin cậy. SLA là cam kết có phạm vi và điều kiện đã thỏa thuận. Một SLO có thể nghiêm ngặt hơn SLA để tạo khoảng an toàn, nhưng điều này cần được thiết kế có chủ đích và không được tự ý diễn giải thành cam kết hợp đồng.

## 2. Bắt đầu từ trải nghiệm và luồng nghiệp vụ quan trọng

SLO có ích khi nó phản ánh điều người dùng thực sự cảm nhận. Bắt đầu bằng cách xác định những hành trình quan trọng thay vì chọn sẵn một danh sách metric hạ tầng.

Ví dụ với một dịch vụ đặt hàng, người dùng quan tâm liệu họ có thể tạo đơn, nhận được xác nhận và tra cứu trạng thái đơn trong thời gian hợp lý hay không. CPU, memory và số kết nối database giúp chẩn đoán nguyên nhân, nhưng không tự mô tả việc tạo đơn có thành công hay không.

Một quy trình xác định mục tiêu có thể gồm:

1. Liệt kê nhóm người dùng, quy trình nghiệp vụ và hành trình chính mà dịch vụ hỗ trợ.
2. Xác định hành vi được xem là thành công từ góc nhìn người dùng.
3. Xác định điều gì gây tác động đáng kể: lỗi, chậm, dữ liệu cũ, công việc tồn đọng hay mất dữ liệu.
4. Xác định điểm đo phù hợp: tại client, API gateway, service, hàng đợi hay nơi người dùng nhận kết quả.
5. Chọn một số ít SLI đại diện cho chất lượng quan trọng nhất.
6. Thống nhất mức mục tiêu, cửa sổ đo, nguồn dữ liệu và người chịu trách nhiệm.

Không phải mọi endpoint hoặc thao tác đều cần một SLO riêng. Nên nhóm các thao tác có cùng kỳ vọng người dùng và cùng mức độ quan trọng. Những luồng có tác động khác biệt, chẳng hạn thanh toán so với xem nội dung ít quan trọng, có thể cần mục tiêu riêng.

## 3. Chọn SLI phù hợp với loại dịch vụ

SLI phải có định nghĩa đo lường cụ thể, bao gồm sự kiện nào được tính là tốt, sự kiện nào là xấu, tổng số sự kiện và phạm vi đo. Các loại SLI thường gặp:

| Khía cạnh | Ví dụ SLI | Cách xác định sự kiện tốt |
|---|---|---|
| Availability / Success | Tỷ lệ yêu cầu hợp lệ hoàn thành thành công | Yêu cầu được xử lý đúng theo hợp đồng API và không gặp lỗi thuộc trách nhiệm dịch vụ |
| Latency | Tỷ lệ yêu cầu hoàn thành dưới ngưỡng thời gian | Yêu cầu hợp lệ hoàn thành trong thời gian đã đặt, ví dụ 300 ms |
| Freshness | Tỷ lệ bản ghi hoặc kết quả có độ mới trong giới hạn | Dữ liệu được cập nhật trong khoảng trễ cho phép |
| Processing correctness | Tỷ lệ công việc được xử lý đúng kết quả | Công việc hoàn thành đúng logic và không bị mất hoặc nhân đôi ngoài quy tắc |
| Timeliness | Tỷ lệ công việc hoàn tất trước deadline | Công việc kết thúc trước thời điểm cam kết |
| Durability / Recovery | Kết quả kiểm tra tính toàn vẹn hoặc khả năng phục hồi | Dữ liệu đáp ứng điều kiện lưu giữ và phục hồi đã xác định |

### SLI dựa trên tỷ lệ sự kiện

Với API đồng bộ, một SLI phổ biến là tỷ lệ yêu cầu thành công:

\[
\text{SLI}_{success} =
\frac{\text{số yêu cầu tốt}}{\text{tổng yêu cầu hợp lệ}}
\times 100\%
\]

Ví dụ, trong một cửa sổ có 1.000.000 yêu cầu hợp lệ, 999.200 yêu cầu hoàn thành thành công. SLI thành công là 99,92%.

Điều quan trọng là định nghĩa “yêu cầu hợp lệ” và “yêu cầu tốt”. Nếu tính cả health check, bot, request nội bộ hoặc lưu lượng thử nghiệm vào cùng một mẫu, kết quả có thể không đại diện cho trải nghiệm người dùng. Nếu loại trừ lỗi do dependency, hãy chắc chắn cách loại trừ không che giấu tác động mà người dùng vẫn phải chịu.

### SLI về độ trễ

Không nên chỉ dùng độ trễ trung bình vì một số ít yêu cầu rất chậm có thể bị che khuất. Có thể dùng phân vị như p95/p99 để quan sát đuôi phân phối, hoặc định nghĩa SLI theo tỷ lệ yêu cầu nằm dưới một ngưỡng:

\[
\text{SLI}_{latency} =
\frac{\text{số yêu cầu hoàn thành dưới ngưỡng } T}
{\text{tổng yêu cầu hợp lệ}}
\times 100\%
\]

Ví dụ, mục tiêu có thể yêu cầu ít nhất 99% yêu cầu tạo đơn hoàn tất trong 500 ms. Cách định nghĩa theo tỷ lệ giúp đo trực tiếp phần yêu cầu đạt ngưỡng. Nếu dùng p95 hoặc p99, cần chú ý cách tính phân vị và cách tổng hợp qua nhiều instance hoặc vùng; không lấy trung bình các percentile riêng lẻ để suy ra percentile toàn hệ thống.

### SLI cho xử lý nền và dữ liệu

Đối với worker hoặc pipeline, tỷ lệ message được nhận có thể không phản ánh chất lượng nếu công việc nằm trong queue quá lâu. Hãy cân nhắc tuổi của message lâu nhất, tỷ lệ công việc hoàn tất trước deadline, tỷ lệ xử lý thành công hoặc độ trễ đồng bộ dữ liệu.

Với công việc bất đồng bộ, cần định nghĩa thời điểm bắt đầu và kết thúc đo lường. Ví dụ, một công việc được tính là đúng hạn khi hoàn tất trong vòng 10 phút từ lúc được chấp nhận vào hệ thống. Cần làm rõ retry, dead-letter, hủy công việc và các trường hợp người dùng chủ động dừng xử lý.

## 4. Viết SLO thành một định nghĩa có thể kiểm chứng

Một SLO hoàn chỉnh nên có đủ các thành phần:

- **Đối tượng đo:** dịch vụ, endpoint, hành trình, nhóm người dùng hoặc loại công việc.
- **SLI:** tên chỉ số và công thức đo.
- **Mục tiêu:** ngưỡng định lượng cần đạt.
- **Cửa sổ đo:** khoảng thời gian hoặc tập sự kiện dùng để đánh giá.
- **Nguồn dữ liệu:** telemetry, log, trace, sự kiện nghiệp vụ hoặc hệ thống đo độc lập.
- **Phạm vi và ngoại lệ:** môi trường, lưu lượng, vùng, loại request hoặc điều kiện được loại trừ.
- **Owner:** người hoặc nhóm chịu trách nhiệm theo dõi, giải thích và hành động.
- **Chính sách hành động:** điều gì xảy ra khi SLO có nguy cơ bị vi phạm hoặc Error Budget cạn.

Ví dụ về cách diễn đạt:

> Trong mỗi cửa sổ 30 ngày trượt, ít nhất 99,9% yêu cầu tạo đơn hợp lệ từ production phải được xử lý thành công và trả kết quả trong hợp đồng API. SLI lấy từ telemetry tại điểm vào dịch vụ, loại trừ health check và request thử nghiệm đã gắn nhãn. Technical Owner theo dõi dashboard và cảnh báo; Business Owner được thông báo khi mức độ suy giảm ảnh hưởng tới quy trình đặt hàng.

Ví dụ này vẫn cần được cụ thể hóa theo hệ thống thật: định nghĩa chính xác mã lỗi, timeout, request bị hủy, lưu lượng nội bộ và điểm đo. Một câu SLO ngắn nhưng mơ hồ sẽ dẫn đến cách tính khác nhau giữa dashboard, báo cáo và quyết định ORR.

## 5. Chọn mức mục tiêu dựa trên nhu cầu và dữ liệu

Mục tiêu cao hơn không phải lúc nào cũng tốt hơn. Tăng SLO từ 99,9% lên 99,99% làm phần lỗi cho phép giảm mười lần, có thể đòi hỏi dự phòng, kiến trúc, kiểm thử và chi phí vận hành lớn hơn. Mục tiêu nên phản ánh tác động của lỗi tới người dùng và mức đầu tư mà tổ chức sẵn sàng dành cho độ tin cậy.

Các căn cứ cần xem xét:

1. **Tác động nghiệp vụ:** một phút gián đoạn ảnh hưởng bao nhiêu người dùng, giao dịch hoặc quy trình?
2. **Kỳ vọng người dùng:** người dùng chấp nhận thời gian chờ, độ trễ và độ mới dữ liệu ở mức nào?
3. **Yêu cầu hợp đồng hoặc pháp lý:** có cam kết, thời gian hỗ trợ hoặc yêu cầu lưu trữ nào cần tuân thủ không?
4. **Dữ liệu hiện tại:** SLI lịch sử cho thấy mức chất lượng nào, biến động theo giờ hoặc mùa vụ ra sao?
5. **Năng lực kỹ thuật:** kiến trúc, dependency, vùng triển khai và phương án phục hồi có thể hỗ trợ mục tiêu đến đâu?
6. **Chi phí và đánh đổi:** mức độ tin cậy bổ sung cần bao nhiêu nguồn lực và lợi ích mang lại là gì?

Nếu chưa có dữ liệu production, có thể đặt SLO ban đầu dựa trên kiểm thử, staging, mô hình tải và kỳ vọng nghiệp vụ. Hãy ghi rõ mức tin cậy của giả định, thời gian thu thập dữ liệu và ngày xem xét lại. Tránh đặt một mục tiêu chính xác giả tạo khi chưa có cơ sở đo.

SLO cần đủ thách thức để thúc đẩy cải thiện, nhưng cũng phải khả thi. Nếu mục tiêu liên tục bị vi phạm, cần xem lại kiến trúc, dependency, năng lực và cách đo. Nếu mục tiêu luôn dư thừa rất lớn trong thời gian dài, có thể mục tiêu chưa phản ánh đúng kỳ vọng hoặc đang đo một luồng quá dễ.

## 6. Hiểu Error Budget và cách tính

Error Budget là phần sự kiện xấu tối đa tương ứng với mục tiêu trong cửa sổ đo. Với SLO dựa trên tỷ lệ sự kiện tốt:

\[
\text{Error Budget Rate} = 1 - \text{SLO Target}
\]

\[
\text{Allowed Bad Events} =
\text{Total Eligible Events}
\times \text{Error Budget Rate}
\]

Ví dụ, SLO thành công là 99,9% trong một cửa sổ có 1.000.000 yêu cầu hợp lệ:

- Tỷ lệ lỗi cho phép là 0,1%.
- Số yêu cầu lỗi tối đa tương ứng là 1.000.
- Nếu có 800 yêu cầu xấu, đã tiêu thụ 80% Error Budget.
- Nếu có 1.200 yêu cầu xấu, SLO đã bị vi phạm trong cửa sổ đó.

Với mục tiêu availability theo thời gian liên tục, có thể quy đổi tỷ lệ lỗi cho phép thành thời lượng gián đoạn tương đương. Trong tháng 30 ngày, mục tiêu 99,9% tương ứng khoảng 43,2 phút thời gian không sẵn sàng. Đây chỉ là phép quy đổi minh họa; nó không thay thế định nghĩa SLI theo request nếu dịch vụ đo theo tỷ lệ yêu cầu.

Error Budget không phải chỉ tiêu để nhóm “được phép gây lỗi”. Nó là công cụ quản lý rủi ro: ngân sách còn nhiều có thể cho phép tiếp tục thử nghiệm và phát hành trong giới hạn kiểm soát; ngân sách cạn nhanh là tín hiệu cần ưu tiên độ tin cậy. Chính sách sử dụng ngân sách phải được thống nhất trước, tránh quyết định tùy hứng sau mỗi sự cố.

## 7. Chọn cửa sổ đo lường

Cửa sổ đo xác định khoảng dữ liệu được dùng để đánh giá SLO. Cùng một SLI và cùng một mục tiêu có thể cho kết quả khác nhau nếu dùng cửa sổ khác nhau. Vì vậy, phải ghi rõ cửa sổ và cách nó dịch chuyển.

### Cửa sổ lịch (Calendar Window)

Cửa sổ lịch có ranh giới cố định, ví dụ tháng dương lịch hoặc tuần từ thứ Hai đến Chủ nhật. Khi kết thúc kỳ, kết quả được chốt và bắt đầu kỳ mới.

Ưu điểm:

- Dễ đối chiếu với báo cáo tháng, hợp đồng, chu kỳ tài chính hoặc vận hành.
- Dễ tổng hợp Error Budget theo từng kỳ.
- Phù hợp với báo cáo quản trị và review định kỳ.

Hạn chế:

- Sự cố sát ranh giới kỳ có thể khiến ngân sách được làm mới ngay sau khi kỳ mới bắt đầu.
- Một đợt suy giảm kéo dài qua hai kỳ có thể bị chia thành hai phần.
- Nhóm có thể bị bất ngờ khi bước sang kỳ mới dù hệ thống chưa thực sự ổn định.

### Cửa sổ trượt (Rolling Window)

Cửa sổ trượt luôn nhìn lại một khoảng thời gian cố định từ thời điểm hiện tại, ví dụ 7 ngày hoặc 30 ngày gần nhất. Dữ liệu cũ dần rời khỏi cửa sổ và dữ liệu mới liên tục được thêm vào.

Ưu điểm:

- Phản ánh trạng thái gần đây liên tục.
- Không có hiện tượng ngân sách tự làm mới chỉ vì sang tháng mới.
- Hữu ích cho cảnh báo và quyết định phát hành theo mức độ tin cậy hiện tại.

Hạn chế:

- Kết quả thay đổi liên tục khi sự kiện đi vào hoặc rời khỏi cửa sổ.
- Cần giải thích rõ thời điểm truy vấn và cách tính trong báo cáo.
- Có thể khó đối chiếu trực tiếp với chu kỳ báo cáo lịch.

| Tiêu chí | Cửa sổ lịch | Cửa sổ trượt |
|---|---|---|
| Ranh giới | Cố định theo tuần/tháng/kỳ | Luôn lùi từ thời điểm hiện tại |
| Báo cáo theo kỳ | Dễ tổng hợp | Cần chốt snapshot tại thời điểm báo cáo |
| Phát hiện suy giảm mới | Có thể bị ảnh hưởng bởi ranh giới kỳ | Phản ánh liên tục |
| Error Budget | Thường được tính lại khi bắt đầu kỳ | Chỉ thay đổi khi dữ liệu đi vào hoặc rời cửa sổ |
| Trường hợp phù hợp | Báo cáo và cam kết theo kỳ | Theo dõi vận hành và quyết định phát hành |

Nhiều tổ chức dùng cửa sổ trượt cho cảnh báo và quản lý Error Budget vận hành, đồng thời tạo báo cáo lịch để đáp ứng nhu cầu quản trị. Nếu dùng cả hai, cần nêu rõ mục đích và không so sánh trực tiếp hai con số như thể chúng có cùng mẫu dữ liệu.

## 8. Chọn độ dài cửa sổ phù hợp

Không có một độ dài phù hợp cho mọi dịch vụ. Cửa sổ ngắn phản ứng nhanh với sự cố mới nhưng biến động mạnh; cửa sổ dài ổn định hơn nhưng có thể làm mờ vấn đề vừa xảy ra.

| Cửa sổ tham khảo | Giá trị sử dụng | Điểm cần lưu ý |
|---|---|---|
| 5 phút đến 1 giờ | Phát hiện bất thường nhanh, hỗ trợ cảnh báo | Dễ nhiễu khi lưu lượng thấp hoặc có biến động ngắn |
| 1 ngày đến 7 ngày | Quan sát xu hướng ngắn hạn và thay đổi gần đây | Cần xem xét chu kỳ ngày/tuần và mùa vụ |
| 28 đến 30 ngày | Đánh giá mục tiêu độ tin cậy theo chu kỳ vận hành | Phản ứng chậm hơn với sự cố mới |
| 90 ngày hoặc dài hơn | Phân tích xu hướng dài hạn và review quản trị | Không nên dùng một mình để cảnh báo sự cố tức thời |

Với dịch vụ có lưu lượng rất thấp, tỷ lệ phần trăm trên cửa sổ ngắn có thể thay đổi mạnh chỉ vì một vài request. Có thể cần cửa sổ dài hơn, số lượng sự kiện tối thiểu, hoặc chỉ báo theo từng giao dịch quan trọng. Nếu không có đủ sự kiện để đánh giá, dashboard nên hiển thị “không đủ dữ liệu” thay vì tự động coi dịch vụ đạt SLO.

Đối với dịch vụ có chu kỳ tuần hoặc mùa vụ, cần bảo đảm cửa sổ đủ dài để bao phủ mẫu lưu lượng có ý nghĩa. Một cửa sổ 24 giờ có thể bỏ qua vấn đề chỉ xảy ra vào ngày cao điểm hoặc thời điểm đối soát.

## 9. Cửa sổ đo cho SLI theo sự kiện và theo thời gian

Có hai cách biểu diễn phổ biến:

- **Event-based SLI:** tính tỷ lệ sự kiện tốt trên tổng sự kiện hợp lệ trong cửa sổ. Phù hợp với API, job, message và giao dịch.
- **Time-based SLI:** tính tỷ lệ thời gian dịch vụ đáp ứng điều kiện sẵn sàng trong cửa sổ. Phù hợp khi trạng thái dịch vụ được đánh giá liên tục theo chu kỳ hoặc theo thời gian.

Hai cách có thể tạo ra kết quả khác nhau. Một dịch vụ có lưu lượng thấp có thể bị gián đoạn trong vài phút nhưng chỉ ảnh hưởng một số ít request; event-based SLI phản ánh tỷ lệ request bị lỗi. Time-based SLI phản ánh thời lượng gián đoạn, kể cả khi không có người dùng gửi request trong thời gian đó.

Khi chọn phương pháp, hãy hỏi:

- Người dùng cảm nhận chất lượng theo từng giao dịch hay theo khả năng truy cập liên tục?
- Có sự kiện đủ tin cậy để đo tại điểm phục vụ không?
- Hệ thống có thể xác định thời điểm bắt đầu và kết thúc trạng thái lỗi không?
- Có cần phân biệt vùng, tenant, nhóm người dùng hoặc loại giao dịch không?
- Cách đo có thể bị sai lệch khi mất telemetry hoặc mất kết nối tới hệ thống giám sát không?

Không nên trộn event-based và time-based trong cùng một công thức nếu chưa định nghĩa cách quy đổi. Có thể duy trì hai SLI riêng nếu cả hai cung cấp góc nhìn cần thiết.

## 10. Xử lý mẫu dữ liệu, ngoại lệ và thiếu telemetry

Một SLO chỉ đáng tin khi nhóm biết chính xác dữ liệu nào được tính. Các quy tắc cần được ghi rõ:

- **Health check và synthetic traffic:** thường cần phân loại riêng để không làm sai tỷ lệ trải nghiệm thật; tuy nhiên, synthetic check có thể là một SLI bổ sung để phát hiện sự cố khi không có traffic.
- **Request do người dùng hủy:** cần phân biệt hủy chủ động với timeout hoặc lỗi khiến người dùng bỏ cuộc.
- **Lỗi dependency:** nếu người dùng không hoàn thành được hành trình vì dependency, SLI của hành trình vẫn nên phản ánh tác động đó; có thể có SLI thành phần riêng để chẩn đoán.
- **Bảo trì có kế hoạch:** chỉ loại trừ nếu định nghĩa SLO hoặc SLA đã quy định rõ. Không được loại trừ sau sự kiện chỉ để làm đẹp kết quả.
- **Retry:** cần xác định đo từng lần thử hay một giao dịch logic. Với người dùng, một giao dịch cuối cùng thất bại sau nhiều lần retry vẫn là trải nghiệm thất bại.
- **Lưu lượng nội bộ và thử nghiệm:** cần gắn nhãn hoặc tách nguồn rõ ràng để không trộn với traffic production của người dùng.
- **Mất dữ liệu telemetry:** không tự động coi khoảng thời gian thiếu dữ liệu là thành công. Cần cảnh báo riêng về pipeline quan sát và quy tắc đánh dấu SLI không xác định.

Nếu mẫu số bằng không, tỷ lệ không được mặc định là 100%. Hãy hiển thị trạng thái không có sự kiện hoặc không đủ dữ liệu. Nếu số lượng request quá nhỏ, có thể yêu cầu ngưỡng mẫu tối thiểu hoặc kết hợp với synthetic monitoring.

Các quy tắc lọc phải ổn định theo thời gian. Thay đổi truy vấn SLI có thể làm thay đổi kết quả lịch sử; khi sửa định nghĩa, cần ghi version, thời điểm hiệu lực và giải thích ảnh hưởng tới so sánh trước/sau.

## 11. Theo dõi Error Budget và tốc độ tiêu thụ

Chỉ biết ngân sách còn bao nhiêu chưa đủ để phản ứng. Nhóm cần biết tốc độ tiêu thụ ngân sách (burn rate) để phân biệt sự cố nghiêm trọng đang diễn ra với mức lỗi nhỏ tích lũy trong thời gian dài.

Burn rate được tính khái quát:

\[
\text{Burn Rate} =
\frac{\text{tỷ lệ sự kiện xấu quan sát được}}
{\text{tỷ lệ sự kiện xấu cho phép theo SLO}}
\]

Nếu mục tiêu thành công là 99,9%, tỷ lệ lỗi cho phép là 0,1%. Nếu tỷ lệ lỗi quan sát được trong một cửa sổ là 1%, burn rate bằng 10. Ở tốc độ đó, ngân sách của toàn cửa sổ dài sẽ bị tiêu thụ nhanh hơn mười lần so với tốc độ cho phép.

Alert theo burn rate thường kết hợp cửa sổ ngắn và dài:

- Cửa sổ ngắn giúp nhận biết sự cố đang xảy ra ngay lúc này.
- Cửa sổ dài xác nhận mức tiêu thụ đủ đáng kể để cần đánh thức người trực.
- Điều kiện kết hợp giúp tránh cảnh báo vì một đợt nhiễu rất ngắn hoặc một lỗi đơn lẻ.

Một số mô hình SRE dùng ngưỡng burn rate như 14,4 lần trong cửa sổ 1 giờ và 5 phút, hoặc 6 lần trong cửa sổ 6 giờ và 30 phút. Đây chỉ là điểm khởi đầu tham khảo; cần điều chỉnh theo độ dài SLO, mức độ quan trọng, lưu lượng và thời gian phản ứng mà tổ chức yêu cầu.

Không nên dùng một cảnh báo burn rate duy nhất cho mọi SLO. Dịch vụ giao dịch quan trọng có thể cần phát hiện nhanh hơn một hệ thống báo cáo nội bộ chạy theo batch. Cảnh báo phải dẫn tới hành động cụ thể: điều tra, giảm tải, tắt tính năng, dừng rollout hoặc chuyển cấp.

## 12. Từ SLO đến chính sách phát hành

SLO và Error Budget tạo cơ sở để cân bằng tốc độ thay đổi với độ tin cậy. Một chính sách vận hành có thể quy định:

- Khi ngân sách còn đủ và không có tín hiệu suy giảm, tiếp tục phát hành theo quy trình bình thường.
- Khi tốc độ tiêu thụ tăng hoặc ngân sách giảm nhanh, tăng mức quan sát, kiểm tra thay đổi gần đây và ưu tiên khắc phục.
- Khi ngân sách đã cạn, tạm dừng thay đổi không thiết yếu theo chính sách đã thống nhất; chỉ tiếp tục các thay đổi cần thiết để khôi phục độ tin cậy hoặc giảm rủi ro.
- Mọi ngoại lệ cần có người có thẩm quyền chấp nhận, lý do, phạm vi, biện pháp giảm thiểu và thời hạn xem xét lại.

Đây là chính sách tham khảo. Nhóm cần thống nhất ai có quyền dừng rollout, ai phê duyệt ngoại lệ và cách xử lý khi nhiều dịch vụ dùng chung một Error Budget hoặc cùng phụ thuộc vào nền tảng chung.

Error Budget không nên biến thành cuộc thi giữa các nhóm hoặc công cụ trừng phạt cá nhân. Mục đích là tạo tín hiệu để tổ chức lựa chọn ưu tiên dựa trên rủi ro và dữ liệu.

## 13. Ví dụ thiết lập SLO cho API đặt hàng

Giả sử API đặt hàng phục vụ giao dịch production. Nhóm xác định hai hành trình quan trọng: tạo đơn và tra cứu trạng thái. Người dùng cần tạo đơn thành công và nhận phản hồi nhanh; tra cứu trạng thái có thể chấp nhận độ trễ cao hơn.

Một bộ SLO ban đầu có thể được mô tả như sau:

| Hành trình | SLI | Mục tiêu mẫu | Cửa sổ |
|---|---|---|---|
| Tạo đơn | Tỷ lệ yêu cầu hợp lệ hoàn tất thành công | 99,9% | 30 ngày trượt |
| Tạo đơn | Tỷ lệ yêu cầu hoàn tất trong 500 ms | 99% | 30 ngày trượt |
| Tra cứu trạng thái | Tỷ lệ yêu cầu hợp lệ hoàn tất thành công | 99,5% | 30 ngày trượt |
| Đồng bộ trạng thái nền | Tỷ lệ đơn được cập nhật trong vòng 2 phút | 99% | 7 ngày trượt |

Các con số trên chỉ là ví dụ để minh họa cách cấu trúc SLO. Nhóm cần xác nhận chúng với dữ liệu tải, kỳ vọng nghiệp vụ, kiến trúc và cam kết hiện hành trước khi áp dụng.

Với SLO tạo đơn 99,9%, nếu có 500.000 yêu cầu hợp lệ trong cửa sổ, Error Budget tương ứng là 500 yêu cầu xấu. Dashboard nên hiển thị tổng request hợp lệ, số request tốt, số request xấu, tỷ lệ SLI, ngân sách đã tiêu thụ và burn rate. Khi lỗi tăng đột biến sau một lần triển khai, cảnh báo cần dẫn người trực tới dashboard và runbook để kiểm tra version, dependency, database pool và trạng thái thanh toán.

Đối với đồng bộ nền, mẫu số nên là các đơn đủ điều kiện đồng bộ trong kỳ. Một đơn chưa đến thời điểm đồng bộ hoặc đã bị hủy theo nghiệp vụ không nên bị tính như một công việc trễ. Nhóm cần xác định nguồn thời gian, deadline và cách xử lý khi sự kiện đến muộn hoặc bị gửi lặp.

## 14. Đưa SLO vào Service Profile và Operational Readiness Review

SLO cần được liên kết với service profile để người nhận bàn giao biết mục tiêu nào đang áp dụng và tìm được nguồn đo. Hồ sơ nên tham chiếu:

- Tên SLI/SLO và phiên bản định nghĩa.
- Luồng nghiệp vụ hoặc nhóm người dùng được bảo vệ.
- Target và cửa sổ đo.
- Dashboard, truy vấn hoặc tài liệu mô tả cách tính.
- Owner theo dõi và người nhận escalation.
- Error Budget policy và quy tắc phát hành.
- Ngày hiệu lực, ngày review gần nhất và điều kiện xem xét lại.

Trong ORR, người review cần yêu cầu bằng chứng thay vì chỉ hỏi “đã có SLO chưa?”:

| Câu hỏi review | Bằng chứng có thể kiểm tra |
|---|---|
| SLO có phản ánh hành trình người dùng quan trọng không? | Mapping từ luồng nghiệp vụ tới SLI và định nghĩa sự kiện tốt |
| Công thức SLI có rõ và nhất quán không? | Truy vấn, metric definition, quy tắc lọc và ví dụ tính |
| Cửa sổ đo có phù hợp với lưu lượng và chu kỳ nghiệp vụ không? | Phân tích traffic, seasonality và so sánh cửa sổ |
| Dữ liệu có đủ tin cậy không? | Dashboard, kiểm tra pipeline telemetry, đối chiếu nguồn sự kiện |
| Có cảnh báo khi SLO bị đe dọa không? | Alert rule, burn-rate policy và kết quả thử thông báo |
| Ai hành động khi Error Budget cạn? | Chính sách phát hành, owner và quyền quyết định |
| Mục tiêu có được xem xét lại không? | Lịch review, lịch sử thay đổi và action items |

Nếu chưa đủ dữ liệu để đặt SLO ổn định, có thể ghi nhận mục tiêu tạm thời và kế hoạch đo baseline. ORR cần nêu rõ giới hạn này, người chịu trách nhiệm và thời điểm review lại. Không nên coi một SLO chưa có nguồn dữ liệu hoạt động là bằng chứng readiness hoàn chỉnh.

## 15. Rà soát và thay đổi SLO có kiểm soát

SLO không phải con số cố định mãi mãi. Mục tiêu có thể cần thay đổi khi hành vi người dùng, tải, kiến trúc, dependency, mức độ quan trọng hoặc cam kết dịch vụ thay đổi.

Nên xem xét SLO khi:

- Có thay đổi lớn trong hành trình người dùng hoặc chức năng dịch vụ.
- Traffic tăng, giảm hoặc thay đổi phân bố đáng kể.
- Thêm hoặc thay thế dependency quan trọng.
- SLI liên tục không đạt hoặc luôn dư thừa trong nhiều cửa sổ.
- Phát hiện lỗi trong công thức, mẫu số, bộ lọc hoặc pipeline telemetry.
- Thay đổi cam kết với khách hàng hoặc yêu cầu nghiệp vụ.
- Sự cố cho thấy mục tiêu hiện tại không phản ánh đúng tác động.

Mọi thay đổi cần lưu lý do, người phê duyệt, thời điểm hiệu lực và ảnh hưởng tới dữ liệu lịch sử. Không nên âm thầm thay đổi truy vấn để làm tỷ lệ đạt SLO tốt hơn. Khi cần sửa lỗi đo lường, hãy giữ khả năng truy vết và giải thích phần dữ liệu nào được tính lại.

Một chu kỳ review có thể gồm đánh giá SLI/SLO hàng tháng, xem xét Error Budget sau sự cố lớn và rà soát toàn diện theo quý. Tần suất thực tế nên phù hợp với mức độ quan trọng và tốc độ thay đổi của dịch vụ.

## 16. Những sai lầm thường gặp

- **Đặt mục tiêu 100% cho mọi chỉ số:** mục tiêu tuyệt đối thường không thực tế và có thể dẫn tới chi phí không tương xứng. Cần xác định mức độ lỗi có thể chấp nhận theo nhu cầu.
- **Chọn metric hạ tầng làm SLI duy nhất:** CPU thấp không chứng minh hành trình người dùng thành công. Hãy đo kết quả người dùng và dùng metric hạ tầng để chẩn đoán.
- **Không định nghĩa mẫu số:** nếu không rõ request nào được tính, các nhóm sẽ đưa ra kết quả khác nhau.
- **Chỉ dùng latency trung bình:** trung bình có thể che khuất nhóm request rất chậm; hãy xem phân phối và tỷ lệ đạt ngưỡng.
- **Chọn cửa sổ quá ngắn:** ít sự kiện làm tỷ lệ dao động mạnh và tạo cảnh báo nhiễu.
- **Chọn cửa sổ quá dài để cảnh báo:** lỗi mới có thể bị che bởi dữ liệu tốt trong quá khứ.
- **Mặc định thiếu telemetry là thành công:** mất dữ liệu quan sát phải được nhận diện là vấn đề đo lường.
- **Loại trừ lỗi sau khi xảy ra:** ngoại lệ cần được định nghĩa trước, có lý do và được áp dụng nhất quán.
- **Không gắn SLO với hành động:** mục tiêu không có owner, alert và chính sách Error Budget chỉ tạo thêm dashboard.
- **Thay đổi mục tiêu để làm đẹp báo cáo:** thay đổi định nghĩa phải có version, lý do và khả năng truy vết.

## 17. Checklist thiết lập SLO trước khi đưa dịch vụ vào production

1. Đã xác định hành trình người dùng và luồng nghiệp vụ quan trọng.
2. Mỗi SLI có định nghĩa sự kiện tốt, sự kiện xấu, mẫu số và điểm đo rõ ràng.
3. Mục tiêu có căn cứ từ tác động nghiệp vụ, dữ liệu, năng lực và kỳ vọng người dùng.
4. Cửa sổ đo được ghi rõ là lịch hay trượt, có độ dài và múi giờ hoặc ranh giới thời gian xác định.
5. Quy tắc lọc traffic, retry, hủy request, bảo trì và thiếu telemetry đã được thống nhất.
6. Dashboard hiển thị SLI, target, Error Budget và xu hướng tiêu thụ.
7. Cảnh báo có ngưỡng, cửa sổ phù hợp, owner và hướng dẫn phản ứng.
8. Chính sách khi ngân sách giảm hoặc cạn đã được phê duyệt.
9. Business Owner và Technical Owner hiểu mục tiêu, phạm vi và trách nhiệm của mình.
10. Có lịch rà soát, version của định nghĩa và quy trình thay đổi SLO.

SLO tốt tạo ra một thỏa thuận vận hành rõ ràng giữa kỳ vọng người dùng và khả năng của dịch vụ. Khi SLI đo đúng chất lượng, cửa sổ đo phù hợp và Error Budget gắn với hành động cụ thể, nhóm có thể đánh giá độ tin cậy bằng dữ liệu, ưu tiên công việc hợp lý và đưa ra quyết định triển khai có căn cứ trong Operational Readiness Review.
