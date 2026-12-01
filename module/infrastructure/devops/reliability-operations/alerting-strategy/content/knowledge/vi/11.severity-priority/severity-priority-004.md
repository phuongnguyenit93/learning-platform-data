# Đánh giá thời điểm cần phản ứng so với giờ làm việc

Một cảnh báo có thể xuất hiện lúc 10 giờ sáng hoặc 2 giờ sáng, nhưng thời điểm xuất hiện không tự quyết định mức độ nghiêm trọng của vấn đề. Một lỗi nhỏ trong báo cáo nội bộ có thể chờ đến giờ làm việc tiếp theo; một sự cố làm gián đoạn thanh toán hoặc tiêu thụ error budget rất nhanh cần người trực phản hồi ngay cả vào cuối tuần. Vì vậy, thiết kế cảnh báo phải xem xét đồng thời mức ảnh hưởng, tính khẩn cấp, thời gian còn lại để hành động và khả năng hỗ trợ ngoài giờ.

Trong **DEVOPS_ALERTING_STRATEGY**, mục tiêu là đưa đúng cảnh báo đến đúng người vào đúng thời điểm dựa trên sức khỏe dịch vụ, SLO và tác động tới người dùng. Bài này hướng dẫn đánh giá thời điểm phản ứng so với giờ làm việc, phân biệt severity với priority, thiết kế chính sách page/ticket, áp dụng lịch trực và ngày nghỉ, thiết lập escalation, cùng cách kiểm thử các tình huống trong và ngoài giờ.

## 1. Severity, urgency và priority là ba khái niệm khác nhau

Khi quyết định có cần đánh thức người trực hay không, cần phân biệt ba yếu tố:

- **Severity (mức độ nghiêm trọng):** mức độ ảnh hưởng của sự cố tới người dùng, dịch vụ, dữ liệu hoặc mục tiêu vận hành.
- **Urgency (tính khẩn cấp):** mức độ nhanh chóng cần có hành động trước khi tác động tăng lên, trở nên khó đảo ngược hoặc vượt một thời hạn.
- **Priority (thứ tự ưu tiên):** thứ tự xử lý được quyết định từ severity, urgency, phạm vi công việc và nguồn lực hiện có.

Giờ làm việc là một yếu tố của lịch hỗ trợ và khả năng tiếp nhận. Nó có thể ảnh hưởng đến kênh thông báo, người nhận và thời hạn xử lý ticket, nhưng không nên tự động làm giảm severity của cùng một tác động.

Ví dụ, nếu checkout ngừng hoạt động lúc 2 giờ sáng, mức ảnh hưởng đến người dùng vẫn nghiêm trọng như lúc 2 giờ chiều. Chính sách trực 24/7 cần đánh thức đội on-call. Nếu một báo cáo nội bộ bị chậm lúc 2 giờ sáng nhưng vẫn có thể hoàn thành trước giờ làm việc và không có deadline nghiệp vụ, một ticket xử lý vào sáng hôm sau có thể phù hợp.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Severity | Vấn đề gây ảnh hưởng lớn đến đâu? | Toàn bộ người dùng không thể thanh toán |
| Urgency | Cần hành động trong bao lâu? | Nếu không khắc phục trong 15 phút, giao dịch sẽ tiếp tục thất bại |
| Priority | Công việc nào phải được xử lý trước? | Page đội checkout ngay; lỗi báo cáo nội bộ xếp sau |
| Support window | Đội nào có thể tiếp nhận vào thời điểm này? | Đội on-call trực 24/7, đội báo cáo làm việc giờ hành chính |

## 2. Đánh giá tác động trước khi xét giờ làm việc

Bước đầu tiên là xác định tác động đang xảy ra hoặc có khả năng xảy ra. Không nên quyết định chỉ dựa trên tên alert, giá trị metric hoặc việc alert xuất hiện ngoài giờ.

Các chiều tác động thường cần xem xét:

| Chiều tác động | Câu hỏi đánh giá |
|---|---|
| Người dùng | Có bao nhiêu người dùng hoặc khách hàng bị ảnh hưởng? |
| Hành trình nghiệp vụ | Đăng nhập, thanh toán, đặt hàng hoặc thao tác quan trọng có bị gián đoạn không? |
| Phạm vi dịch vụ | Một instance, một route, một region hay toàn dịch vụ bị ảnh hưởng? |
| SLO/error budget | SLI có đang vi phạm mục tiêu hoặc burn budget nhanh không? |
| Dữ liệu | Có nguy cơ mất, sai lệch hoặc không thể khôi phục dữ liệu không? |
| Thời hạn nghiệp vụ | Có batch, settlement, đối soát hoặc thời điểm chốt nào sắp đến không? |
| Khả năng giảm thiểu | Có workaround an toàn để trì hoãn xử lý đến giờ làm việc không? |

Một alert CPU cao trên một pod có thể chỉ là ticket nếu dịch vụ vẫn đủ capacity và không ảnh hưởng SLO. Cùng chỉ số đó có thể cần page nếu nhiều replica cùng cạn tài nguyên, hàng đợi tăng nhanh và request người dùng bắt đầu timeout.

Cần dựa trên bằng chứng có thể kiểm tra như dashboard, tỷ lệ request lỗi, latency SLI, synthetic check, số replica ready và trạng thái dependency. Nếu chưa biết tác động, runbook phải hướng dẫn cách xác minh và có quy tắc escalation khi không thể đánh giá an toàn.

## 3. Đánh giá tính khẩn cấp và thời gian còn lại

Urgency không chỉ là mức độ khó chịu của vấn đề. Nó phản ánh khoảng thời gian còn lại trước khi tác động trở nên nghiêm trọng hơn hoặc một cơ hội xử lý an toàn bị mất.

Có thể đánh giá urgency bằng các câu hỏi:

1. Tác động đã xảy ra hay mới là nguy cơ?
2. Tác động đang tăng nhanh hay ổn định?
3. Nếu chờ đến giờ làm việc tiếp theo, hậu quả sẽ thay đổi thế nào?
4. Có deadline bên ngoài hoặc thời hạn nghiệp vụ sắp tới không?
5. Có workaround an toàn và đã được kiểm chứng không?
6. Có người hoặc hệ thống trực ngoài giờ đủ quyền để giảm thiểu không?
7. Nếu trì hoãn, việc khôi phục có khó hơn hoặc tốn kém hơn không?

Ví dụ, một pipeline báo cáo thường chạy lúc 01:00 và hoàn tất trước 03:00. Nếu lúc 01:15 pipeline đang chậm nhưng có đủ thời gian xử lý tự động, có thể theo dõi hoặc tạo ticket. Nếu dữ liệu phải được gửi cho đối tác lúc 02:00 và đang có nguy cơ trễ, urgency tăng lên dù mức độ ảnh hưởng hiện tại chưa lớn.

Một cách đơn giản để diễn đạt thời gian là **time to impact**: khoảng thời gian dự kiến trước khi vấn đề vượt ngưỡng chấp nhận. Time to impact càng ngắn, nhu cầu phản ứng càng khẩn cấp. Đây là ước lượng cần có bằng chứng và mức độ tin cậy; không nên coi một con số dự báo thiếu cơ sở là cam kết chính xác.

## 4. Phân loại severity và priority

Mỗi tổ chức cần quy ước riêng, nhưng một mô hình bốn mức có thể giúp thống nhất cách ra quyết định. Severity mô tả tác động; priority quy định tốc độ và thứ tự xử lý.

| Mức | Mô tả tác động | Phản ứng điển hình |
|---|---|---|
| Sev 1 / Critical | Dịch vụ hoặc hành trình thiết yếu ngừng hoạt động diện rộng; nguy cơ mất dữ liệu hoặc tác động nghiêm trọng đang diễn ra | Page ngay, trực 24/7, kích hoạt quy trình incident |
| Sev 2 / High | Một phần đáng kể người dùng hoặc chức năng quan trọng bị ảnh hưởng; SLO burn nhanh hoặc capacity sắp cạn | Page on-call theo chính sách, điều tra khẩn cấp |
| Sev 3 / Medium | Tác động giới hạn, có workaround, chưa cần đánh thức người trực nếu không có deadline gần | Ticket ưu tiên trong giờ hỗ trợ hoặc theo lịch đã thống nhất |
| Sev 4 / Low | Tác động nhỏ, cải thiện hoặc bảo trì có kế hoạch | Backlog hoặc xử lý theo chu kỳ |

Bảng trên là ví dụ để xây dựng chính sách, không phải thang đo bắt buộc. Cần viết tiêu chí cụ thể cho từng dịch vụ. Chẳng hạn, một chức năng nội bộ có thể được phân loại Sev 2 nếu nó hỗ trợ quy trình tài chính có deadline gần, dù số người dùng ít.

Priority có thể được biểu diễn bằng P1, P2, P3, P4 hoặc tên tương đương. Điều quan trọng là mỗi mức phải có mục tiêu phản hồi và người chịu trách nhiệm rõ ràng. Không nên dùng severity và priority thay thế cho nhau nếu tổ chức cần phân biệt tác động với thứ tự công việc.

## 5. Quyết định page hay ticket ngoài giờ

Giờ làm việc nên quyết định cách tiếp nhận công việc khi tác động cho phép trì hoãn. Nó không phải bộ lọc chung để tắt mọi thông báo ngoài giờ.

Một ma trận quyết định minh họa:

| Tác động và urgency | Trong giờ làm việc | Ngoài giờ làm việc |
|---|---|---|
| Critical, đang ảnh hưởng người dùng | Page ngay và mở incident | Page ngay, kích hoạt on-call 24/7 |
| High, time-to-impact ngắn | Page hoặc gọi đội chịu trách nhiệm | Page on-call nếu chờ đến sáng làm tăng tác động |
| Medium, có workaround an toàn | Ticket ưu tiên trong ca hiện tại | Ticket được xếp hàng cho đầu giờ hỗ trợ kế tiếp |
| Low, không có deadline gần | Backlog hoặc ticket thường | Backlog; không đánh thức người trực |
| Batch/deadline sắp đến | Theo dõi và xử lý trước hạn | Đánh thức người có trách nhiệm nếu thời hạn không thể chờ |

Trước khi chọn ticket ngoài giờ, phải xác nhận rằng:

- Có workaround hoặc dịch vụ vẫn ở trạng thái chấp nhận được.
- Không có nguy cơ vượt SLO hoặc deadline trước khi đội trở lại.
- Ticket có owner, thời hạn tiếp nhận và thông tin đủ để bắt đầu xử lý.
- Hệ thống có cơ chế đưa ticket vào hàng đợi đầu giờ và không làm mất thông báo.
- Nếu tình trạng xấu đi, có điều kiện tự động nâng cấp sang page.

Nếu không thể xác nhận các điều kiện này, nên chọn phương án an toàn hơn theo chính sách on-call và yêu cầu của dịch vụ.

## 6. Kết nối quyết định với SLO và error budget

SLO giúp đánh giá tác động theo chất lượng dịch vụ thay vì chỉ theo một chỉ số hạ tầng. Với SLO 99,9%, error budget là 0,1% sự kiện không đạt mục tiêu trong cửa sổ đã định. Burn rate cho biết tốc độ tiêu thụ budget so với tốc độ trung bình được phép.

Một alert burn rate cao trên cửa sổ ngắn và dài có thể yêu cầu page bất kể thời điểm trong ngày, vì chờ đến giờ làm việc có thể khiến budget cạn hoặc tác động người dùng kéo dài. Một slow burn nhỏ, có workaround và còn đủ budget có thể tạo ticket theo giờ hỗ trợ.

Ví dụ chính sách minh họa:

| Tín hiệu SLO | Điều kiện | Hành động |
|---|---|---|
| Fast burn | Burn rate cao trên cả cửa sổ ngắn và dài, volume đủ lớn | Page 24/7 |
| Medium burn | Suy giảm duy trì, chưa có tác động diện rộng | Ticket ưu tiên; page nếu time-to-impact ngắn |
| Slow burn | Budget giảm từ từ, còn khả năng lập kế hoạch | Ticket trong giờ làm việc |
| No data hoặc telemetry stale | Không thể xác minh SLO do mất dữ liệu | Đánh giá mức criticality của pipeline giám sát; page nếu mất khả năng phát hiện sự cố quan trọng |

Không nên dùng một ngưỡng burn rate giống nhau cho mọi dịch vụ. Mức độ quan trọng, cửa sổ SLO, lưu lượng, khả năng giảm thiểu và thời gian phản hồi của đội trực đều ảnh hưởng đến quyết định.

## 7. Xác định lịch hỗ trợ và múi giờ

Chính sách giờ làm việc phải được mô tả rõ ràng và có thể máy kiểm tra. Cụm từ “trong giờ hành chính” là chưa đủ nếu không chỉ rõ lịch áp dụng.

Một lịch hỗ trợ cần xác định:

- Múi giờ chuẩn của dịch vụ hoặc đội trực.
- Ngày làm việc trong tuần và thời gian bắt đầu/kết thúc ca.
- Cuối tuần, ngày lễ và ngày nghỉ đặc biệt.
- Lịch hỗ trợ riêng theo quốc gia hoặc khu vực nếu đội phân tán.
- Lịch on-call 24/7 và người dự phòng.
- Cách xử lý khi ca trực giao nhau hoặc không có người nhận.
- Thời điểm chuyển ticket từ ngoài giờ sang đầu giờ làm việc.

Không nên dựa vào múi giờ máy chạy Prometheus hoặc Alertmanager nếu nó khác múi giờ chính sách. Dùng múi giờ được khai báo rõ trong lịch và kiểm thử thay đổi giờ mùa hè ở những khu vực có áp dụng daylight saving time.

Ví dụ minh họa một đội hỗ trợ theo giờ địa phương:

| Ngày | Khung giờ | Loại hỗ trợ |
|---|---|---|
| Thứ Hai–Thứ Sáu | 09:00–18:00 | Hỗ trợ thông thường và ticket ưu tiên |
| Thứ Bảy, Chủ Nhật | Không có ca thường trực | Ticket được xếp hàng; page qua on-call khi đạt tiêu chí |
| Ngày lễ | Theo lịch nghỉ đã công bố | On-call cho dịch vụ critical |

Đây chỉ là lịch ví dụ. Lịch thật cần được thống nhất với đội sở hữu và cập nhật khi có thay đổi nhân sự hoặc ngày nghỉ.

## 8. Thiết kế on-call và đường escalation

Page chỉ có ý nghĩa khi có người nhận và có cơ chế tiếp nhận. Một quy trình on-call cần chỉ rõ primary, secondary, người quản lý incident và đội chuyên môn hỗ trợ.

Một chuỗi escalation minh họa:

~~~mermaid
flowchart TD
    A[Alert đạt điều kiện page] --> B[Primary on-call được gọi]
    B --> C{Xác nhận trong thời hạn?}
    C -- Có --> D[Phân loại và bắt đầu xử lý]
    C -- Không --> E[Escalate tới secondary]
    E --> F{Secondary xác nhận?}
    F -- Có --> D
    F -- Không --> G[Escalate tới incident lead hoặc manager]
    D --> H{Cần chuyên gia khác?}
    H -- Có --> I[Gọi đội phụ thuộc hoặc specialist]
    H -- Không --> J[Tiếp tục giảm thiểu]
    I --> J
    J --> K[Xác nhận phục hồi và cập nhật incident]
~~~

Quy tắc escalation phải ghi rõ:

1. Kênh gọi primary và cách xác nhận đã nhận page.
2. Thời gian chờ trước khi gọi secondary.
3. Vai trò tiếp theo nếu cả primary và secondary không phản hồi.
4. Cách gọi đội phụ thuộc hoặc người có quyền thực hiện thay đổi.
5. Người chịu trách nhiệm cập nhật tình hình và chuyển giao ca.
6. Cách đóng incident sau khi xác nhận phục hồi.

Thời gian xác nhận trong ví dụ chính sách có thể là 5 phút cho page critical và 10–15 phút cho mức thấp hơn, nhưng cần căn cứ vào yêu cầu dịch vụ và khả năng tổ chức. Không đặt thời hạn mà hệ thống paging không thể thực thi hoặc không có người dự phòng.

## 9. Phân biệt acknowledge, response và resolution

Đo thời gian phản hồi cần định nghĩa các mốc rõ ràng. Việc người trực bấm acknowledge không đồng nghĩa sự cố đã được điều tra hoặc khắc phục.

| Mốc | Ý nghĩa |
|---|---|
| Detection time | Thời điểm hệ thống xác định điều kiện cảnh báo |
| Notification time | Thời điểm gửi thông báo đến receiver |
| Acknowledgement time | Thời điểm người trực xác nhận đã nhận |
| Engagement time | Thời điểm người có trách nhiệm bắt đầu điều tra hoặc hành động |
| Mitigation time | Thời điểm tác động được giảm xuống mức chấp nhận |
| Resolution time | Thời điểm dịch vụ phục hồi theo tiêu chí đã định |

Nên đo ít nhất thời gian từ firing đến notification, notification đến acknowledge và acknowledge đến engagement. Nếu page được gửi nhưng không có người xác nhận, đó là lỗi của đường tiếp nhận và cần escalation. Nếu đã acknowledge nhưng không có hành động, cần quy trình điều phối hoặc gọi hỗ trợ.

Với ticket ngoài giờ, có thể có hai mốc: thời điểm ticket được tạo và thời điểm đội bắt đầu xử lý trong giờ làm việc. Báo cáo cần thể hiện rõ thời gian chờ ngoài giờ để không làm sai lệch chỉ số phản hồi của đội.

## 10. Routing theo giờ hỗ trợ

Nên giữ điều kiện phát hiện hoạt động liên tục. Việc phân biệt giờ làm việc được áp dụng ở tầng routing, paging hoặc quản lý ticket. Như vậy, hệ thống vẫn ghi nhận alert firing ngoài giờ, giữ lịch sử và có thể nâng cấp nếu tác động tăng.

Một cấu hình Alertmanager rút gọn minh họa routing theo severity:

~~~yaml
route:
  receiver: default-notifications
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: production-oncall
    - matchers:
        - severity="ticket"
      receiver: team-ticket-queue
~~~

Trong ví dụ này, page được gửi đến hệ thống on-call; ticket được gửi vào hàng đợi của đội. Hệ thống ticket có thể giữ công việc để đội tiếp nhận vào đầu giờ làm việc, còn paging service áp dụng lịch trực thực tế.

Alertmanager hỗ trợ time intervals để giới hạn thời gian một route hoạt động hoặc tạm ngừng gửi thông báo. Khi sử dụng, cần kiểm tra thứ tự route, hành vi fallback và receiver khi route không hoạt động. Không áp dụng mute interval rộng cho tất cả alert chỉ vì ngoài giờ; các page critical phải tiếp tục đến người trực. Alert vẫn được đánh giá khi notification bị mute, nhưng người nhận có thể không biết vấn đề đang xảy ra nếu không có một đường thông báo khác.

Nếu cần lịch on-call phức tạp theo người, ca trực, ngày lễ và escalation, nên để hệ thống paging/on-call chuyên dụng quản lý lịch. Alertmanager tập trung vào phân loại và chuyển alert đến receiver, còn paging service quản lý người trực và việc gọi/escalate.

## 11. Những trường hợp cần phản ứng ngoài giờ

Một số loại sự cố thường cần được xem xét cho page 24/7 nếu tác động hoặc urgency đạt tiêu chí:

- Dịch vụ production thiết yếu ngừng hoạt động hoặc tỷ lệ lỗi tăng diện rộng.
- SLO burn nhanh, error budget có nguy cơ cạn trước khi đội trở lại.
- Không đủ capacity để phục vụ tải hiện tại hoặc sắp xảy ra cascading failure.
- Dữ liệu có nguy cơ mất, sai lệch hoặc không thể khôi phục.
- Pipeline quan trọng không hoàn tất trước deadline nghiệp vụ.
- Hệ thống giám sát hoặc alerting cốt lõi mất khả năng phát hiện sự cố quan trọng.
- Sự cố đang lan rộng giữa các region hoặc dependency.

Các trường hợp này cần được định nghĩa theo dịch vụ và runbook. Không phải mọi alert thuộc các nhóm trên đều tự động là critical; cần xét phạm vi, thời gian, workaround và bằng chứng tác động.

Ngược lại, một số vấn đề thường có thể chờ giờ làm việc nếu không có deadline gần và không gây ảnh hưởng đáng kể:

- Cảnh báo tối ưu hiệu năng chưa tác động SLO.
- Một instance lỗi nhưng dịch vụ vẫn đủ replica và capacity.
- Báo cáo nội bộ trễ nhưng còn trong cửa sổ hoàn thành.
- Cảnh báo dung lượng còn đủ thời gian xử lý theo kế hoạch.
- Công việc bảo trì hoặc cải thiện có thể lên lịch.

## 12. Hạn chế cảnh báo ngoài giờ mà không che sự cố

Cảnh báo ngoài giờ quá nhiều làm tăng mệt mỏi của người trực. Tuy nhiên, giảm page bằng cách mute rộng hoặc hạ severity tự động có thể khiến sự cố nghiêm trọng bị bỏ sót.

Nên cải thiện theo các cách:

- Xem lại false positive và alert không có hành động sau mỗi ca trực.
- Dùng SLO và tác động người dùng để xác định page.
- Tạo ticket cho vấn đề có thể trì hoãn, kèm owner và hạn tiếp nhận.
- Dùng grouping và deduplication để giảm thông báo trùng.
- Dùng inhibition chỉ cho alert thứ cấp khi alert nguyên nhân đã xác nhận cùng phạm vi.
- Tạo lịch bảo trì có thời hạn và matcher hẹp.
- Kiểm tra page delivery, acknowledge và escalation bằng diễn tập.
- Theo dõi số lần page ngoài giờ theo dịch vụ, đội và loại nguyên nhân.

Một alert thường xuyên bị silence hoặc không dẫn đến hành động là dấu hiệu cần xem lại rule, severity hoặc routing. Không nên coi việc người trực bỏ qua alert là bằng chứng rằng vấn đề không quan trọng.

## 13. Runbook quyết định phản ứng trong và ngoài giờ

Runbook cho alert nên hướng dẫn người nhận xác định tác động và quyết định có cần đánh thức thêm người hay không.

Một trình tự thực tế:

1. Xác nhận alert, service, environment, region, severity và thời điểm bắt đầu.
2. Mở dashboard để xem tỷ lệ lỗi, latency, traffic, SLO burn rate và capacity.
3. Xác định số người dùng, route hoặc nghiệp vụ bị ảnh hưởng.
4. Kiểm tra time-to-impact, deadline nghiệp vụ và workaround hiện có.
5. Xác định người trực primary/secondary và đội phụ thuộc cần tham gia.
6. Nếu đạt tiêu chí page, xác nhận tiếp nhận và bắt đầu giảm thiểu; nếu là ticket, ghi rõ owner, hạn xử lý và thời điểm tiếp nhận.
7. Nếu tác động tăng hoặc SLO burn vượt ngưỡng, nâng priority và gọi escalation ngay.
8. Sau khi giảm thiểu, xác nhận SLI phục hồi và cập nhật incident/ticket.
9. Ghi lại quyết định xử lý ngoài giờ hoặc trì hoãn đến giờ làm việc, kèm bằng chứng và người chịu trách nhiệm.

Nếu quyết định chờ đến sáng, runbook cần chỉ rõ điều kiện khiến alert phải tự nâng cấp trước đó. Ví dụ: ticket được tạo lúc 23:00 nhưng nếu tỷ lệ lỗi vượt 10% liên tục 5 phút hoặc synthetic check thất bại trên nhiều region, hệ thống chuyển sang page. Điều kiện nâng cấp cần được kiểm thử.

## 14. Kịch bản kiểm thử chính sách thời gian

Kiểm thử phải xác nhận hành vi ở cả giờ làm việc, ngoài giờ, cuối tuần và ngày lễ. Không chỉ thử việc gửi thông báo; cần thử xác nhận, escalation và fallback.

| Kịch bản | Kết quả mong đợi | Điều cần xác minh |
|---|---|---|
| Sev 1 xảy ra trong giờ làm việc | Page ngay tới on-call và incident lead theo chính sách | Không bị chuyển thành ticket thường |
| Sev 1 xảy ra lúc nửa đêm | Page 24/7 | Không bị mute bởi lịch giờ hành chính |
| Sev 3 xuất hiện trong giờ làm việc | Ticket ưu tiên đến đúng đội | Owner và thời hạn tiếp nhận rõ |
| Sev 3 xuất hiện ngoài giờ | Ticket được xếp hàng cho đầu giờ kế tiếp | Không đánh thức người trực nếu có thể trì hoãn |
| Ticket ngoài giờ chuyển thành tác động nghiêm trọng | Alert nâng cấp sang page | Điều kiện escalation và receiver đúng |
| Primary không acknowledge | Gọi secondary sau thời hạn | Timer và danh sách liên hệ hoạt động |
| Secondary không phản hồi | Escalate đến vai trò tiếp theo | Không dừng ở một người nhận |
| Ngày lễ hoặc cuối tuần | Áp dụng lịch trực thay thế | Calendar và timezone đúng |
| Giao ca giữa hai đội | Người nhận mới có đủ incident context | Không mất owner hoặc trạng thái |
| Receiver chính lỗi | Gửi qua fallback hoặc báo lỗi delivery | Không mất page |
| Alert firing trong thời gian bảo trì | Chỉ silence đúng matcher và thời hạn | Alert critical ngoài phạm vi vẫn được gửi |

Nên dùng receiver thử nghiệm hoặc môi trường staging để diễn tập. Ghi lại timestamp của firing, notification, acknowledge, escalation, engagement và resolution để tính thời gian thực tế.

## 15. Đo hiệu quả của chính sách phản ứng

Sau một thời gian vận hành, cần xem chính sách có đưa cảnh báo đến đúng người và đúng thời điểm không. Một số chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| After-hours page count | Số page ngoài giờ theo dịch vụ và đội |
| Actionable page ratio | Tỷ lệ page dẫn đến hành động hoặc quyết định hợp lệ |
| False positive rate | Tỷ lệ alert không phản ánh vấn đề cần xử lý |
| Acknowledgement time | Thời gian từ notification đến acknowledge |
| Escalation rate | Tỷ lệ page phải chuyển cấp do không có phản hồi |
| Time to engage | Thời gian từ notification đến lúc người có trách nhiệm bắt đầu xử lý |
| Deferred ticket age | Thời gian ticket chờ từ ngoài giờ đến lúc được tiếp nhận |
| SLO impact during deferral | Mức tác động hoặc budget tiêu thụ trong thời gian trì hoãn |

Không nên chỉ tối ưu giảm số page ngoài giờ. Nếu số page giảm nhưng sự cố được phát hiện muộn hơn, SLO suy giảm hoặc ticket bị tồn đọng, chính sách đã chuyển rủi ro sang người dùng và đội vận hành.

Hãy rà soát các sự cố được trì hoãn: liệu workaround có hiệu quả, điều kiện nâng cấp có đủ nhạy và người nhận đầu giờ có xử lý đúng hạn không. Điều chỉnh severity, urgency, lịch trực và runbook dựa trên dữ liệu thực tế.

## 16. Checklist trước khi đưa chính sách vào vận hành

- [ ] Severity mô tả tác động, không phụ thuộc đơn thuần vào giờ xuất hiện.
- [ ] Urgency phản ánh time-to-impact, deadline và khả năng trì hoãn an toàn.
- [ ] Priority gắn với thời gian phản hồi và thứ tự xử lý rõ ràng.
- [ ] Có ma trận page/ticket cho trong giờ và ngoài giờ.
- [ ] Múi giờ, cuối tuần, ngày lễ và lịch thay thế được xác định.
- [ ] Có primary, secondary, escalation và fallback receiver.
- [ ] Mốc detection, notification, acknowledge, engagement và resolution được phân biệt.
- [ ] SLO/error budget được dùng để xác định khi nào cần page.
- [ ] Alert vẫn được đánh giá liên tục; giờ làm việc chỉ ảnh hưởng cách tiếp nhận.
- [ ] Không mute page critical bằng lịch giờ hành chính.
- [ ] Ticket ngoài giờ có owner, hạn tiếp nhận và điều kiện nâng cấp.
- [ ] Runbook mô tả cách đánh giá tác động và quyết định phản ứng.
- [ ] Đã diễn tập giờ làm việc, nửa đêm, cuối tuần, ngày lễ và escalation.
- [ ] Có chỉ số để rà soát page ngoài giờ và các công việc bị trì hoãn.

Một chính sách tốt giữ severity gắn với tác động, dùng urgency để xác định thời gian cần phản ứng và dùng lịch hỗ trợ để chọn người nhận phù hợp. Nhờ đó, sự cố nghiêm trọng vẫn được xử lý 24/7, còn vấn đề có thể trì hoãn được chuyển thành công việc có owner và thời hạn rõ ràng mà không đánh thức người trực không cần thiết.
