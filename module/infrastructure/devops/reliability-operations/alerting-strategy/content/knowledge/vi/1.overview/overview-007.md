# Mối quan hệ giữa cảnh báo, SLI, SLO và ngân sách lỗi

Một hệ thống cảnh báo vận hành tốt phải trả lời được ba câu hỏi: người dùng đang gặp vấn đề gì, vấn đề đó đe dọa mục tiêu độ tin cậy đến mức nào, và đội nào cần làm gì ngay bây giờ? SLI, SLO và ngân sách lỗi cung cấp cơ sở đo lường cho các câu hỏi ấy; cảnh báo biến kết quả đo lường thành tín hiệu để con người hành động.

Trong chiến lược cảnh báo vận hành, mục tiêu không phải là phát thông báo cho mọi biến động của hạ tầng. Mục tiêu là phát hiện sớm sự suy giảm có ý nghĩa đối với người dùng, định tuyến tín hiệu đến đúng đội trực, cung cấp runbook đủ rõ để xử lý và kiểm thử toàn bộ đường truyền cảnh báo.

Bài học thuộc phạm vi `DEVOPS_ALERTING_STRATEGY`: thiết kế cảnh báo vận hành có thể hành động dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng.

Sau bài học này, bạn có thể:

- Phân biệt SLI, SLO, ngân sách lỗi và cảnh báo.
- Tính ngân sách lỗi và tốc độ tiêu thụ ngân sách từ dữ liệu SLI.
- Giải thích vì sao cảnh báo theo tốc độ tiêu thụ ngân sách thường hữu ích hơn một ngưỡng CPU hoặc tỷ lệ lỗi cố định.
- Chọn mức độ khẩn cấp, định tuyến và nội dung hành động cho cảnh báo.
- Kiểm thử việc đo lường, phát cảnh báo, grouping, inhibition và chuyển cảnh báo đến đội trực.

## 1. Bức tranh tổng thể

Hãy bắt đầu từ hành trình của người dùng. Một yêu cầu thanh toán thành công hay thất bại, một trang có tải đủ nhanh hay không, đều có thể được chuyển thành chỉ số đo lường. Chỉ số đó được đối chiếu với mục tiêu đã thống nhất. Phần sai lệch mà mục tiêu cho phép chính là ngân sách lỗi. Chính sách cảnh báo quan sát mức độ và tốc độ sử dụng ngân sách để quyết định khi nào cần gọi người trực.

```mermaid
flowchart LR
    U[Hành trình người dùng] --> I[SLI: đo chất lượng dịch vụ]
    I --> O[SLO: mục tiêu trong một cửa sổ thời gian]
    O --> B[Ngân sách lỗi: mức sai lệch được phép]
    I --> A[Chính sách cảnh báo]
    B --> A
    A --> R[Định tuyến đến đội sở hữu dịch vụ]
    R --> P[Runbook và hành động xử lý]
    P --> V[Kiểm tra lại trải nghiệm người dùng]
    V --> I
```

Các khái niệm này có vai trò khác nhau:

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| SLI (Service Level Indicator) | Ta đo chất lượng nào và đo bằng cách nào? | Tỷ lệ yêu cầu API thành công |
| SLO (Service Level Objective) | Chất lượng cần đạt ở mức nào trong khoảng thời gian nào? | Ít nhất 99,9% yêu cầu hợp lệ thành công trong 30 ngày |
| Ngân sách lỗi (Error Budget) | Mức không đạt mục tiêu được phép là bao nhiêu? | Tối đa 0,1% yêu cầu hợp lệ có thể thất bại |
| Cảnh báo (Alert) | Khi nào cần một người hoặc một đội hành động? | Tốc độ tiêu thụ ngân sách lỗi tăng cao và kéo dài |

Một metric riêng lẻ chưa phải là SLI. Một SLI chưa có mục tiêu chưa tạo thành SLO. Ngân sách lỗi không phải một loại cảnh báo. Cảnh báo là quyết định vận hành được xây dựng dựa trên SLI, SLO, ngân sách lỗi và mức độ ảnh hưởng.

## 2. SLI: đo điều người dùng thực sự cảm nhận

SLI là một phép đo định lượng cho một thuộc tính của dịch vụ mà người dùng quan tâm. SLI nên phản ánh hành vi quan sát được ở ranh giới phù hợp với trải nghiệm người dùng, chẳng hạn yêu cầu API từ gateway, giao dịch thanh toán hoàn tất hoặc trang được tải trong thời gian chấp nhận được.

Một SLI tốt có phạm vi đo rõ ràng:

1. **Đối tượng đo:** dịch vụ, endpoint, giao dịch hoặc hành trình nào?
2. **Tập sự kiện hợp lệ:** yêu cầu nào được tính vào mẫu số?
3. **Sự kiện tốt:** điều kiện nào được xem là thành công?
4. **Nguồn dữ liệu:** metric, log, trace, sự kiện nghiệp vụ hay phép đo tổng hợp nào cung cấp dữ liệu?
5. **Độ phân giải:** dữ liệu được tổng hợp theo phút, giờ hay cửa sổ dài hơn?

Ví dụ, với SLI về tính sẵn sàng của API, có thể dùng:

\[
SLI_{availability}=\frac{\text{số yêu cầu hợp lệ thành công}}{\text{tổng số yêu cầu hợp lệ}}\times 100\%
\]

Với SLI về độ trễ, một cách định nghĩa là tỷ lệ yêu cầu hợp lệ hoàn tất dưới ngưỡng đã chọn:

\[
SLI_{latency}=\frac{\text{số yêu cầu hoàn tất dưới 300 ms}}{\text{tổng số yêu cầu hợp lệ}}\times 100\%
\]

Định nghĩa mẫu số quan trọng không kém tử số. Nếu bỏ qua các lỗi thực sự ảnh hưởng người dùng, SLI sẽ đẹp giả tạo. Nếu tính một yêu cầu nhiều lần do retry ở nhiều tầng, SLI có thể phản ánh sai trải nghiệm. Cần quyết định rõ cách xử lý timeout, yêu cầu bị hủy, retry, health check nội bộ và lưu lượng bot. Mỗi ngoại lệ phải có lý do gắn với phạm vi SLI.

Không phải mọi SLI đều là tỷ lệ. Độ trễ thường được phân tích bằng phân vị hoặc tỷ lệ yêu cầu nằm dưới một ngưỡng; tính đúng đắn có thể đo bằng tỷ lệ kết quả hợp lệ; độ bền của hàng đợi có thể đo bằng thời gian chờ hoặc tuổi của thông điệp lâu nhất. Chọn chỉ số phù hợp với điều người dùng cần, thay vì chọn metric dễ lấy nhất.

Nếu dịch vụ không có lưu lượng trong một cửa sổ, SLI dựa trên tỷ lệ yêu cầu có thể không xác định vì mẫu số bằng không. Không nên tự động xem trường hợp này là 100% thành công. Với dịch vụ cần luôn sẵn sàng, hãy bổ sung synthetic check hoặc tín hiệu không có lưu lượng để phát hiện tình huống đó.

## 3. SLO: đặt mục tiêu có phạm vi và thời hạn

SLO là mục tiêu cho một SLI trong một cửa sổ thời gian cụ thể. Ví dụ: “Trong 30 ngày gần nhất, ít nhất 99,9% yêu cầu hợp lệ của API thanh toán phải thành công”. Câu này xác định cả phép đo, ngưỡng và thời gian đánh giá.

Một SLO có thể được viết thành ba phần:

- **SLI:** tỷ lệ yêu cầu hợp lệ thành công.
- **Mục tiêu:** ít nhất 99,9%.
- **Cửa sổ đánh giá:** 30 ngày trượt.

SLO cần phản ánh kỳ vọng người dùng và mức độ quan trọng của hành trình. Mục tiêu quá thấp có thể cho phép sự cố lặp lại; mục tiêu quá cao nhưng không có cơ sở có thể khiến đội ngũ phải chạy theo độ tin cậy tốn kém mà người dùng không cảm nhận được. SLO nên được thống nhất giữa đội sở hữu dịch vụ và các bên phụ thuộc vào dịch vụ.

SLO cũng cần phân biệt với SLA (Service Level Agreement). SLO thường là mục tiêu vận hành nội bộ để điều hành độ tin cậy. SLA là cam kết với khách hàng hoặc đối tác, có thể kèm điều khoản và biện pháp khắc phục khi không đạt. Không nên mặc định mọi SLO đều là SLA.

## 4. Ngân sách lỗi: lượng sai lệch được phép

Ngân sách lỗi là mức không đạt mục tiêu mà dịch vụ được phép tích lũy trong cửa sổ đánh giá; sau khi trừ các lỗi đã xảy ra, phần chưa dùng là ngân sách còn lại. Với SLO dạng tỷ lệ sự kiện tốt, tỷ lệ sự kiện lỗi được phép bằng:

\[
\text{Tỷ lệ lỗi cho phép}=1-\text{SLO}
\]

Nếu SLO là 99,9%, tỷ lệ lỗi cho phép là 0,1%. Với 10.000.000 yêu cầu hợp lệ trong cửa sổ đánh giá, ngân sách là:

\[
10.000.000\times(1-0,999)=10.000\text{ yêu cầu lỗi}
\]

Các phép tính thường dùng:

\[
\text{Ngân sách lỗi cho phép}=N\times(1-SLO)
\]

\[
\text{Tỷ lệ ngân sách đã dùng}=\frac{\text{số sự kiện lỗi thực tế}}{\text{số sự kiện lỗi cho phép}}
\]

\[
\text{Ngân sách còn lại}=\max(0,1-\text{tỷ lệ ngân sách đã dùng})
\]

Trong đó, \(N\) là tổng số sự kiện hợp lệ trong cửa sổ và SLO được biểu diễn dưới dạng số thập phân. Nếu số lỗi thực tế vượt ngân sách, hãy báo cáo rõ mức vượt; giá trị ngân sách còn lại có thể được hiển thị là 0% để tránh diễn giải một số âm như ngân sách có thể sử dụng.

Trong ví dụ trên, nếu đã có 4.000 yêu cầu lỗi thì đội ngũ đã dùng 40% ngân sách và còn 60%. Đây là thông tin hữu ích để đánh giá xu hướng độ tin cậy, ưu tiên sửa lỗi và quyết định mức độ rủi ro có thể chấp nhận cho các thay đổi tiếp theo.

Ngân sách lỗi không phải lúc nào cũng quy đổi thành phút ngừng hoạt động. Với SLO dựa trên tỷ lệ yêu cầu, ngân sách được tính theo số yêu cầu hợp lệ. Chỉ với SLO dựa trên thời gian, chẳng hạn tỷ lệ phút dịch vụ sẵn sàng, mới có thể diễn giải trực tiếp ngân sách thành thời lượng. Luôn giữ đúng đơn vị của SLI.

## 5. Tốc độ tiêu thụ ngân sách và ý nghĩa của cảnh báo

Số ngân sách đã dùng cho biết điều gì đã xảy ra trong cửa sổ đánh giá. Tốc độ tiêu thụ ngân sách (error budget burn rate) cho biết tình trạng hiện tại đang làm ngân sách cạn nhanh đến đâu.

\[
\text{Burn rate}=\frac{\text{Tỷ lệ sự kiện lỗi quan sát được}}{1-\text{SLO}}
\]

Với SLO 99,9%, tỷ lệ lỗi cho phép là 0,1%:

- Burn rate 1x: đang tiêu thụ ngân sách đúng tốc độ tương ứng với việc dùng hết ngân sách trong toàn bộ cửa sổ.
- Burn rate 2x: nếu kéo dài, ngân sách sẽ cạn nhanh gấp đôi tốc độ dự kiến.
- Burn rate 14,4x: nếu kéo dài một giờ trong cửa sổ 30 ngày, dịch vụ tiêu thụ khoảng 2% ngân sách tháng trong giờ đó.

Ví dụ, trong một giờ có 100.000 yêu cầu hợp lệ và 1.440 yêu cầu thất bại. Tỷ lệ lỗi quan sát được là 1,44%. Với SLO 99,9%, burn rate là:

\[
\frac{1,44\%}{0,1\%}=14,4x
\]

Đây là tốc độ cao dù tổng ngân sách trong 30 ngày có thể vẫn còn. Nếu chờ đến khi ngân sách cạn mới phát cảnh báo, đội trực sẽ nhận tín hiệu quá muộn để ngăn mục tiêu bị vi phạm.

Vì vậy, cảnh báo nên quan tâm đồng thời đến mức ảnh hưởng và tốc độ tiêu thụ ngân sách. Một tỷ lệ lỗi tăng trong vài giây nhưng nhanh chóng tự phục hồi có thể không cần gọi người trực. Một mức lỗi thấp hơn nhưng kéo dài nhiều giờ có thể âm thầm tiêu thụ phần lớn ngân sách. Dùng các cửa sổ ngắn và dài kết hợp giúp nhận biết cả sự cố đột ngột lẫn suy giảm kéo dài.

### Chọn mức cảnh báo

| Loại tín hiệu | Hành động phù hợp | Ví dụ |
|---|---|---|
| Burn rate cao, có ảnh hưởng người dùng và duy trì qua các cửa sổ kiểm tra | Page đội trực | Burn rate vượt ngưỡng nhanh trong cả cửa sổ 1 giờ và 5 phút |
| Burn rate thấp hơn nhưng kéo dài, ngân sách giảm đều | Ticket hoặc cảnh báo trong giờ làm việc | Xu hướng lỗi tiêu thụ ngân sách nhanh hơn kế hoạch trong nhiều ngày |
| Chỉ số hạ tầng biến động nhưng SLI vẫn ổn định và chưa có nguy cơ gần hạn | Dashboard hoặc cảnh báo không đánh thức | CPU tăng ngắn hạn nhưng độ trễ và tỷ lệ thành công vẫn trong mục tiêu |
| Tín hiệu cho thấy một thành phần sắp cạn tài nguyên và có đường dẫn rõ đến ảnh hưởng dịch vụ | Page hoặc cảnh báo theo mức độ khẩn cấp | Dung lượng hàng đợi tăng liên tục, thời gian xử lý sắp vượt giới hạn SLO |

Không có một ngưỡng burn rate dùng được cho mọi dịch vụ. Ngưỡng phải phù hợp với cửa sổ SLO, lưu lượng, mức độ ảnh hưởng và thời gian đội trực cần để khắc phục. Ví dụ 14,4x cho cửa sổ 30 ngày là một điểm khởi đầu phổ biến cho cảnh báo tiêu thụ nhanh, không phải giá trị mặc định bắt buộc.

## 6. Từ SLO đến một cảnh báo có thể hành động

Một quy trình thiết kế thực tế có thể đi theo các bước sau:

1. **Chọn hành trình người dùng quan trọng.** Ví dụ đăng nhập, tìm kiếm hoặc thanh toán.
2. **Định nghĩa SLI.** Ghi rõ sự kiện hợp lệ, điều kiện thành công, nguồn dữ liệu và cách xử lý retry hoặc timeout.
3. **Thống nhất SLO và cửa sổ đánh giá.** Mục tiêu phải có chủ sở hữu và có thể đo được.
4. **Tính ngân sách lỗi.** Xác định số sự kiện lỗi cho phép trong cửa sổ.
5. **Đặt điều kiện cảnh báo theo burn rate.** Kết hợp cửa sổ dài để xác nhận mức tiêu thụ và cửa sổ ngắn để xác nhận tình trạng vẫn đang diễn ra.
6. **Gắn cảnh báo với người chịu trách nhiệm.** Xác định severity, service, team, môi trường, kênh nhận và thời gian phản hồi.
7. **Viết runbook.** Nêu cách xác minh ảnh hưởng, nơi xem dashboard, các phụ thuộc cần kiểm tra, biện pháp giảm thiểu và cách xác nhận phục hồi.
8. **Kiểm thử từ đầu đến cuối.** Tạo điều kiện thử có kiểm soát và xác minh cảnh báo đến đúng người với đủ ngữ cảnh.

Ví dụ quy tắc Prometheus minh họa cho SLO 99,9% với cửa sổ đánh giá 30 ngày:

```yaml
groups:
  - name: api-slo-alerts
    rules:
      - alert: ApiHighErrorBudgetBurn
        expr: |
          slo:api_error_budget_burn_rate:rate1h > 14.4
          and
          slo:api_error_budget_burn_rate:rate5m > 14.4
        for: 2m
        labels:
          severity: page
          service: api
          team: payments-oncall
        annotations:
          summary: API is consuming its error budget rapidly
          description: Check the API SLI, affected endpoints and dependencies.
          runbook: api-high-error-budget-burn
```

Hai recording rule trong biểu thức phải tính burn rate từ cùng định nghĩa SLI và cùng tỷ lệ lỗi cho phép. Điều kiện trên yêu cầu cả cửa sổ 1 giờ và 5 phút vượt ngưỡng, sau đó duy trì thêm 2 phút trước khi phát cảnh báo. Các con số chỉ mang tính minh họa; cần hiệu chỉnh theo lưu lượng, thời gian phát hiện và thời gian khắc phục của dịch vụ.

Một cảnh báo hữu ích phải có đủ ngữ cảnh để người trực bắt đầu xử lý: dịch vụ nào bị ảnh hưởng, SLI nào suy giảm, mức burn rate và cửa sổ đo, thời điểm bắt đầu, phạm vi endpoint hoặc khu vực bị ảnh hưởng, dashboard liên quan và đường dẫn runbook. Nếu người nhận phải tự tìm xem cảnh báo nói về hệ thống nào hoặc phải làm gì, cảnh báo chưa hoàn chỉnh.

## 7. Giảm nhiễu bằng grouping, inhibition và định tuyến

Khi nhiều chuỗi metric cùng vi phạm điều kiện, hệ thống có thể tạo ra hàng chục hoặc hàng trăm thông báo cho một sự cố. Grouping gom các cảnh báo có cùng ngữ cảnh thành một nhóm thông báo. Các nhãn thường phù hợp để nhóm gồm `alertname`, `service`, `cluster` hoặc `environment`. Tránh nhóm theo nhãn có cardinality cao như `request_id`, `user_id` hoặc giá trị thay đổi liên tục, vì chúng làm nhóm bị chia nhỏ và tăng nhiễu.

Inhibition tạm ngăn một cảnh báo cấp thấp được gửi khi đã có cảnh báo cấp cao hơn mô tả cùng nguyên nhân hoặc phạm vi ảnh hưởng. Ví dụ, khi toàn bộ dịch vụ trong một cluster đã được xác nhận ngừng hoạt động, có thể ức chế các cảnh báo warning của từng endpoint trong cùng cluster. Điều kiện inhibition phải có các nhãn tương đương như `service` và `cluster` để tránh vô tình che giấu cảnh báo của dịch vụ khác.

Grouping và inhibition không được làm mất tín hiệu độc lập có ý nghĩa. Cần kiểm tra rằng cảnh báo gốc vẫn đến đúng đội, các sự cố ở cluster khác vẫn được gửi và cảnh báo con được phát trở lại khi điều kiện ức chế không còn đúng.

Định tuyến nên dựa trên quyền sở hữu dịch vụ và mức độ khẩn cấp. Ví dụ, cảnh báo `severity=page` của API thanh toán đến đội trực thanh toán; cảnh báo `severity=ticket` có thể tạo công việc cho đội sở hữu trong giờ làm việc. Nhãn dùng để định tuyến cần được chuẩn hóa, có người chịu trách nhiệm và được kiểm tra khi đổi tên đội hoặc chuyển giao dịch vụ.

## 8. Runbook và vòng phản hồi sau cảnh báo

Runbook nối tín hiệu đo lường với hành động cụ thể. Với cảnh báo burn rate cao của API, người trực có thể thực hiện trình tự sau:

1. Mở dashboard SLI và xác nhận tỷ lệ yêu cầu lỗi, burn rate, cửa sổ đo và thời điểm bắt đầu.
2. Xác định endpoint, khu vực, phiên bản hoặc nhóm người dùng bị ảnh hưởng; kiểm tra xem dữ liệu có đủ lưu lượng và có thay đổi bất thường ở mẫu số hay không.
3. Đối chiếu thời điểm sự cố với lần triển khai gần nhất, cấu hình, feature flag và tình trạng các dịch vụ phụ thuộc.
4. Chọn biện pháp giảm thiểu phù hợp như rollback, tắt feature flag, chuyển lưu lượng hoặc khôi phục phụ thuộc.
5. Xác nhận SLI phục hồi qua các cửa sổ ngắn và dài; kiểm tra cảnh báo đã được giải quyết và không còn nhóm cảnh báo liên quan.
6. Ghi lại nguyên nhân, thời lượng ảnh hưởng, ngân sách đã tiêu thụ và hành động ngăn tái diễn.

Việc cảnh báo đã resolved không có nghĩa ngân sách lỗi được hoàn lại. Những sự kiện lỗi đã xảy ra vẫn nằm trong cửa sổ đánh giá cho đến khi chúng trượt ra khỏi cửa sổ đó. Sau sự cố, đội ngũ cần dùng dữ liệu ngân sách còn lại để cân nhắc rủi ro của các thay đổi tiếp theo và ưu tiên công việc cải thiện độ tin cậy.

## 9. Kiểm thử đường truyền cảnh báo

Một rule đúng cú pháp vẫn có thể thất bại trong vận hành nếu dữ liệu SLI sai, nhãn định tuyến thiếu, receiver không hoạt động hoặc runbook không truy cập được. Hãy kiểm thử cả chuỗi:

| Điểm kiểm tra | Cách xác minh |
|---|---|
| Thu thập SLI | Tạo một số yêu cầu thành công và thất bại có kiểm soát; kiểm tra tử số, mẫu số và tỷ lệ lỗi |
| Tính burn rate | Đối chiếu kết quả recording rule với phép tính từ dữ liệu mẫu |
| Kích hoạt rule | Tạo tình huống vượt ngưỡng trong môi trường thử nghiệm và xác nhận thời gian `for` hoạt động đúng |
| Grouping | Tạo nhiều alert cùng dịch vụ và xác nhận chúng được gom theo nhãn dự kiến |
| Inhibition | Kích hoạt alert cha và alert con; xác nhận chỉ tín hiệu phù hợp bị ức chế |
| Routing | Xác nhận đúng receiver, đội trực, severity và kênh nhận |
| Runbook | Mở được dashboard và hướng dẫn; các bước đầu tiên đủ để xác định ảnh hưởng |
| Recovery | Khôi phục điều kiện thử và xác nhận alert resolved, thông báo kết thúc được xử lý đúng |

Nên chạy thử định kỳ và sau khi thay đổi SLO, recording rule, nhãn, cấu hình Alertmanager hoặc lịch trực. Một bài kiểm thử chỉ xác nhận rule chuyển sang trạng thái firing là chưa đủ; phải xác nhận người chịu trách nhiệm nhận được thông báo và có thể thực hiện bước đầu tiên của runbook.

## 10. Những lỗi thiết kế thường gặp

- **Cảnh báo theo metric mà không gắn với tác động.** CPU hoặc bộ nhớ cao có thể là dấu hiệu hữu ích, nhưng cần hiểu nó đe dọa SLI nào và trong khoảng thời gian nào.
- **Chọn SLI dễ đo nhưng không đại diện trải nghiệm.** Ví dụ kiểm tra tiến trình còn sống trong khi giao dịch thanh toán vẫn thất bại.
- **Mẫu số không ổn định hoặc không được định nghĩa.** Thay đổi cách lọc lưu lượng có thể làm SLI cải thiện giả tạo.
- **Chỉ cảnh báo khi ngân sách đã cạn.** Tín hiệu khi đó thường đến quá muộn; cần quan sát tốc độ tiêu thụ.
- **Dùng một ngưỡng cho mọi dịch vụ.** Mỗi SLO, lưu lượng và thời gian khắc phục có đặc điểm riêng.
- **Cửa sổ ngắn gây nhiễu hoặc cửa sổ dài phát hiện quá chậm.** Kết hợp nhiều cửa sổ và kiểm thử với dữ liệu thực tế.
- **Grouping quá rộng hoặc inhibition sai nhãn.** Có thể che mất sự cố độc lập hoặc gộp những dịch vụ không liên quan.
- **Cảnh báo không có người nhận và hành động.** Mỗi cảnh báo cần chủ sở hữu, mức độ khẩn cấp và runbook phù hợp.
- **Không xử lý trường hợp không có dữ liệu.** Mẫu số bằng không, exporter ngừng hoạt động hoặc pipeline thu thập lỗi cần tín hiệu riêng.

## 11. Tình huống áp dụng: API thanh toán

Đội thanh toán đặt SLO: ít nhất 99,9% yêu cầu thanh toán hợp lệ thành công trong 30 ngày. SLI được tính từ các yêu cầu đi qua điểm đo đã thống nhất ở gateway; retry không được tính thành nhiều giao dịch người dùng độc lập.

Trong cửa sổ hiện tại có 10 triệu yêu cầu hợp lệ. Ngân sách lỗi là 10.000 yêu cầu. Đã ghi nhận 4.000 yêu cầu lỗi, tức 40% ngân sách đã dùng. Con số này cho biết đội còn khoảng 60% ngân sách, nhưng chưa cho biết có cần đánh thức người trực ngay lúc này hay không.

Trong giờ vừa qua, 100.000 yêu cầu hợp lệ có 1.440 yêu cầu thất bại. Tỷ lệ lỗi là 1,44%, tương đương burn rate 14,4x. Nếu tỷ lệ này tiếp tục duy trì, dịch vụ sẽ tiêu thụ khoảng 2% ngân sách 30 ngày trong một giờ. Nếu điều kiện ở cửa sổ 1 giờ và 5 phút đều vượt ngưỡng trong thời gian xác nhận, cảnh báo page được gửi đến đội trực thanh toán.

Người trực mở dashboard, xác định lỗi tập trung ở endpoint xác nhận thanh toán sau lần triển khai gần nhất, kiểm tra phụ thuộc xử lý giao dịch và thực hiện rollback nếu bằng chứng cho thấy phiên bản mới gây lỗi. Sau khi rollback, đội kiểm tra SLI và burn rate ở cả hai cửa sổ, xác nhận thông báo resolved, ghi nhận ngân sách đã tiêu thụ và tạo công việc khắc phục nguyên nhân gốc.

Tình huống này cho thấy hai câu hỏi cần được giữ riêng: “Ngân sách đã dùng bao nhiêu?” và “Tốc độ tiêu thụ hiện tại có cần hành động ngay không?”. Câu hỏi đầu hỗ trợ quản trị độ tin cậy trong cả cửa sổ; câu hỏi thứ hai quyết định chính sách cảnh báo và mức độ khẩn cấp.

## 12. Tự kiểm tra

1. Một SLI về tỷ lệ yêu cầu thành công cần xác định rõ những thành phần nào ngoài tử số?
2. Với SLO 99,95%, tỷ lệ lỗi cho phép là bao nhiêu?
3. Vì sao burn rate 14,4x trong một giờ có thể cần page dù ngân sách 30 ngày chưa cạn?
4. Khi nào nên dùng grouping và khi nào inhibition phù hợp?
5. Cần xác minh những bước nào để chứng minh cảnh báo đã đến đúng đội và có thể hành động?

**Gợi ý trả lời:** Cần định nghĩa mẫu số và phạm vi sự kiện hợp lệ; tỷ lệ lỗi cho phép là 0,05%; burn rate cao có thể tiêu thụ nhanh một phần đáng kể ngân sách và báo hiệu nguy cơ vi phạm SLO; grouping gom các cảnh báo cùng ngữ cảnh còn inhibition giảm tín hiệu cấp thấp khi có cảnh báo cha phù hợp; kiểm thử phải đi từ dữ liệu SLI, rule, grouping/inhibition, routing đến receiver và runbook.

Khi SLI được định nghĩa đúng, SLO đặt kỳ vọng đo được và ngân sách lỗi thể hiện mức sai lệch có thể chấp nhận, cảnh báo có thể tập trung vào những thay đổi đòi hỏi hành động. Đó là nền tảng để xây dựng một chiến lược cảnh báo vận hành rõ ràng, ít nhiễu và gắn với trải nghiệm người dùng.
