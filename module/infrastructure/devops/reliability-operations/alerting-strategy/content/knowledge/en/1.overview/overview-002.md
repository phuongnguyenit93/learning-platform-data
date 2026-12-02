# Phân biệt giám sát, khả năng quan sát và cảnh báo

Trong vận hành dịch vụ, ba khái niệm **giám sát (monitoring)**, **khả năng quan sát (observability)** và **cảnh báo (alerting)** thường xuất hiện cùng nhau. Chúng liên quan chặt chẽ nhưng giải quyết ba câu hỏi khác nhau:

- Giám sát cho biết những điều kiện đã biết của dịch vụ có đang nằm trong giới hạn mong đợi hay không.
- Khả năng quan sát giúp điều tra trạng thái bên trong dịch vụ, kể cả khi sự cố chưa từng được dự đoán trước.
- Cảnh báo đưa một tín hiệu đủ quan trọng đến đúng người hoặc đội chịu trách nhiệm để họ có thể hành động.

Trong chiến lược cảnh báo vận hành, cần phân biệt rõ ba vai trò này. Nếu coi mọi chỉ số bất thường là một cảnh báo, đội trực sẽ nhận quá nhiều thông báo. Nếu chỉ có cảnh báo mà thiếu dữ liệu quan sát và quy trình điều tra, người trực biết có vấn đề nhưng khó tìm nguyên nhân. Nếu chỉ có dashboard và log mà không có cơ chế cảnh báo, sự cố có thể kéo dài cho đến khi người dùng báo lỗi.

Trong module **DEVOPS_ALERTING_STRATEGY**, mục tiêu là thiết kế cảnh báo có thể hành động dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng; sau đó đặt ngưỡng, giảm nhiễu bằng grouping và inhibition, định tuyến tới đội trực, xây runbook và kiểm thử toàn bộ đường truyền cảnh báo.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích monitoring, observability và alerting khác nhau ở mục tiêu và đầu ra.
2. Mô tả cách metrics, logs và traces hỗ trợ giám sát và điều tra.
3. Phân biệt tín hiệu cần theo dõi, cảnh báo cần người phản hồi ngay và thông tin chỉ cần xem trên dashboard.
4. Liên hệ cảnh báo với SLI, SLO, mức độ ảnh hưởng tới người dùng và quy trình xử lý sự cố.

## 1. Giám sát: kiểm tra những điều kiện đã biết

**Giám sát** là hoạt động thu thập và đánh giá liên tục các tín hiệu của hệ thống để xác định dịch vụ có đang hoạt động theo kỳ vọng hay không. Người vận hành thường bắt đầu bằng những câu hỏi đã biết trước, chẳng hạn:

- Tỷ lệ yêu cầu thành công có giảm dưới mức bình thường không?
- Độ trễ p95 hoặc p99 có vượt mục tiêu không?
- Hàng đợi có tăng liên tục hay worker có ngừng xử lý không?
- Dung lượng đĩa, bộ nhớ hoặc connection pool có tiến gần giới hạn không?
- Health check hoặc synthetic check có thất bại không?

Monitoring thường dựa trên các chỉ số (metrics), phép kiểm tra định kỳ, dashboard và những quy tắc đã được xác định. Một nhóm có thể theo dõi số request mỗi giây, tỷ lệ lỗi, độ trễ, mức sử dụng tài nguyên và trạng thái các dependency. Khi đã biết một điều kiện nào đó báo hiệu rủi ro, nhóm có thể đặt ngưỡng hoặc theo dõi xu hướng của nó.

Ví dụ, dashboard cho thấy tỷ lệ lỗi HTTP 5xx tăng từ 0,1% lên 3% trong mười phút. Đây là tín hiệu giám sát cho thấy hành vi dịch vụ đã lệch khỏi mức mong đợi. Monitoring giúp phát hiện và định lượng sự lệch đó; bản thân nó chưa trả lời đầy đủ nguyên nhân nằm ở lần triển khai mới, cơ sở dữ liệu hay một dependency bên ngoài.

Không phải mọi metric đều cần một cảnh báo. CPU tăng trong một đợt xử lý batch có thể là hành vi bình thường. Một chỉ số hữu ích để phân tích xu hướng hoặc lập kế hoạch dung lượng vẫn có giá trị ngay cả khi không cần đánh thức người trực mỗi khi nó thay đổi.

## 2. Khả năng quan sát: suy luận điều gì đang xảy ra bên trong

**Khả năng quan sát** mô tả mức độ một người có thể suy luận trạng thái nội bộ của hệ thống từ những dữ liệu mà hệ thống phát ra. Nó đặc biệt hữu ích khi câu hỏi chưa được dự đoán trước: một luồng nghiệp vụ cụ thể bị chậm ở đâu, lỗi chỉ xuất hiện tại một vùng triển khai hay chỉ ảnh hưởng đến một phiên bản mới?

Ba loại telemetry thường được dùng cùng nhau là:

| Loại dữ liệu | Cung cấp điều gì | Ví dụ câu hỏi điều tra |
|---|---|---|
| **Metrics** | Các phép đo được tổng hợp theo thời gian, có thể dùng để nhận biết xu hướng và tính SLI | Tỷ lệ lỗi bắt đầu tăng từ lúc nào? Vùng nào có độ trễ cao? |
| **Logs** | Bản ghi sự kiện có ngữ cảnh tại một thời điểm | Request thất bại với lỗi nào? Cấu hình hoặc dependency nào được ghi nhận? |
| **Traces** | Đường đi của một request qua nhiều service hoặc thành phần, gồm các span và thời lượng | Thời gian bị tiêu tốn ở API gateway, service thanh toán hay truy vấn cơ sở dữ liệu? |

Ví dụ, metric cho thấy độ trễ checkout tăng. Log có thể chỉ ra nhiều request gặp timeout khi gọi dịch vụ thanh toán. Trace của một request chậm có thể cho thấy span gọi dịch vụ thanh toán chiếm phần lớn tổng thời gian. Kết hợp các dữ liệu này giúp thu hẹp phạm vi điều tra từ triệu chứng tổng thể đến thành phần có khả năng gây ra vấn đề.

Có metrics, logs và traces chưa tự động có nghĩa là hệ thống có khả năng quan sát tốt. Dữ liệu cần có chất lượng và ngữ cảnh phù hợp: timestamp nhất quán, tên service và môi trường rõ ràng, phiên bản triển khai, vùng hoặc dependency liên quan, cùng mã tương quan như trace ID để nối các sự kiện của cùng một request. Nhãn có độ phân biệt quá cao hoặc log thiếu cấu trúc cũng có thể khiến việc tìm kiếm tốn kém và khó tin cậy.

Observability cũng không đồng nghĩa với việc tạo cảnh báo cho mọi bất thường. Một trace bất thường có thể chỉ phục vụ điều tra; một log lỗi đơn lẻ có thể không ảnh hưởng đến người dùng. Khả năng quan sát cung cấp bằng chứng để hiểu vấn đề, còn quyết định có cần đánh thức người trực hay không thuộc về chiến lược cảnh báo.

## 3. Cảnh báo: chuyển tín hiệu quan trọng thành hành động

**Cảnh báo** là cơ chế đánh giá tín hiệu theo điều kiện đã định và thông báo cho người hoặc hệ thống chịu trách nhiệm khi cần phản hồi. Một cảnh báo vận hành tốt phải trả lời được ít nhất ba câu hỏi:

1. **Điều gì đang xảy ra?** Nêu triệu chứng, service, môi trường và phạm vi ảnh hưởng.
2. **Vì sao cần hành động lúc này?** Cho biết mức độ khẩn cấp, ảnh hưởng tới người dùng hoặc tốc độ tiêu thụ error budget.
3. **Ai cần làm gì tiếp theo?** Xác định đội nhận cảnh báo, hướng dẫn bước đầu và liên kết runbook có liên quan.

Đầu ra của alerting không chỉ là một dòng đỏ trên dashboard. Nó là một luồng vận hành gồm đánh giá điều kiện, gắn nhãn, gom nhóm các cảnh báo liên quan, áp dụng inhibition khi một cảnh báo gốc đã giải thích các cảnh báo phụ, định tuyến tới đội trực và gửi thông báo qua kênh phù hợp. Sau khi nhận, người trực điều tra bằng dashboard, logs và traces, thực hiện runbook, rồi xác nhận dịch vụ phục hồi.

Nên phân biệt ba cách xử lý tín hiệu:

- **Dashboard:** dành cho theo dõi, phân tích xu hướng và điều tra; không nhất thiết cần người phản hồi ngay.
- **Ticket hoặc cảnh báo mức thấp:** dành cho rủi ro cần được xử lý nhưng chưa đòi hỏi đánh thức người trực, ví dụ dung lượng có xu hướng cạn trong vài ngày.
- **Page hoặc cảnh báo khẩn:** dành cho tình huống cần người có trách nhiệm phản hồi nhanh, chẳng hạn giao dịch thất bại trên diện rộng hoặc SLO đang bị tiêu thụ error budget với tốc độ cao.

Ngưỡng cảnh báo cần xét đến thời gian duy trì, mức độ ảnh hưởng và hành động có thể thực hiện. Một giá trị CPU vượt 80% trong một phút có thể chưa đáng page nếu người dùng không bị ảnh hưởng và hệ thống vẫn còn khả năng phục vụ. Ngược lại, tỷ lệ checkout thất bại tăng nhanh có thể cần page ngay cả khi CPU và bộ nhớ vẫn bình thường.

## 4. Cách ba khái niệm phối hợp trong một quy trình

Hãy xem xét một dịch vụ checkout có mục tiêu phục vụ giao dịch thành công trong thời gian cho phép.

1. **Monitoring phát hiện triệu chứng:** metric cho thấy tỷ lệ checkout thành công giảm và độ trễ tăng so với mức kỳ vọng.
2. **Alerting quyết định mức phản hồi:** các tín hiệu được đối chiếu với SLI/SLO và ngưỡng đã thống nhất. Nếu mức tiêu thụ error budget cho thấy người dùng đang chịu ảnh hưởng đáng kể, hệ thống gửi page tới đội sở hữu checkout.
3. **Observability hỗ trợ tìm nguyên nhân:** người trực xem dashboard theo vùng và phiên bản, tìm log có trace ID tương ứng, rồi mở trace để xác định bước xử lý chậm hoặc thất bại.
4. **Đội trực hành động:** người xử lý dùng runbook để kiểm tra dependency, so sánh với lần triển khai gần nhất, thực hiện biện pháp khôi phục được phê duyệt và theo dõi các SLI cho đến khi dịch vụ ổn định.
5. **Cải thiện sau sự cố:** nhóm xem lại tín hiệu nào phát hiện vấn đề sớm, cảnh báo có đủ ngữ cảnh không, có thông báo trùng lặp không và runbook có giúp rút ngắn thời gian xử lý không.

Trong quy trình này, monitoring cung cấp tín hiệu, alerting xác định lúc cần phản hồi và observability giúp hiểu nguyên nhân. Chúng bổ trợ nhau xuyên suốt vòng đời sự cố.

## 5. Dùng SLI và SLO để chọn điều kiện cảnh báo

Một chiến lược cảnh báo nên bắt đầu từ trải nghiệm người dùng và độ tin cậy mà dịch vụ cam kết, thay vì tạo một page cho từng metric hạ tầng.

- **SLI (Service Level Indicator):** phép đo định lượng một khía cạnh dịch vụ mà người dùng quan tâm, chẳng hạn tỷ lệ request hợp lệ hoàn tất thành công trong vòng hai giây.
- **SLO (Service Level Objective):** mục tiêu đặt cho SLI trong một khoảng thời gian, chẳng hạn 99,9% request checkout hợp lệ hoàn tất thành công trong cửa sổ 30 ngày.
- **Error budget:** phần sai lệch được phép theo SLO. Với SLO 99,9%, ngân sách lỗi tương ứng là 0,1% trong cửa sổ đánh giá.

Khi tỷ lệ lỗi tăng, chỉ nhìn một ngưỡng cố định có thể không cho biết mức độ khẩn cấp. **Burn rate** biểu thị tốc độ tiêu thụ error budget so với tốc độ cho phép theo SLO. Burn rate càng cao thì ngân sách càng bị tiêu thụ nhanh. Một chiến lược có thể dùng nhiều cửa sổ thời gian để tránh page vì một đột biến ngắn nhưng vẫn phát hiện sự cố nghiêm trọng đủ nhanh.

Ví dụ minh họa: nếu SLO checkout là 99,9%, nhóm có thể quy định cảnh báo khẩn khi burn rate vượt 14,4 lần trong cả cửa sổ 5 phút và 1 giờ. Đây là một lựa chọn cấu hình mẫu, không phải ngưỡng dùng chung cho mọi dịch vụ. Cần điều chỉnh theo SLO, lưu lượng, thời gian phản hồi mong muốn và mức độ ảnh hưởng thực tế. Cửa sổ ngắn giúp phản ứng nhanh; cửa sổ dài xác nhận vấn đề không chỉ là một dao động thoáng qua.

Không phải mọi rủi ro đều biểu hiện ngay trong SLI. Các tín hiệu về saturation, hàng đợi, chứng chỉ sắp hết hạn hoặc dung lượng có thể giúp phát hiện nguy cơ trước khi người dùng thấy lỗi. Hãy chọn mức cảnh báo theo thời gian còn lại để xử lý và khả năng hành động của đội phụ trách. Nếu không cần phản hồi tức thời, ticket hoặc dashboard có thể phù hợp hơn page.

## 6. Dấu hiệu của một chiến lược cảnh báo có thể hành động

Một cảnh báo nên có các đặc điểm sau:

- **Gắn với triệu chứng hoặc rủi ro rõ ràng:** ưu tiên lỗi và độ trễ mà người dùng gặp phải, SLI/SLO và các dấu hiệu cho thấy dịch vụ sắp mất khả năng phục vụ.
- **Có ngưỡng và cửa sổ hợp lý:** xét cả mức độ vượt ngưỡng lẫn thời gian duy trì; kiểm tra theo lưu lượng và hành vi bình thường của dịch vụ.
- **Có chủ sở hữu:** nhãn service, environment, team và severity nhất quán để định tuyến tới đúng đội trực.
- **Có ngữ cảnh để xử lý:** nội dung thông báo nêu triệu chứng, phạm vi, thời điểm, liên kết dashboard và runbook.
- **Giảm thông báo trùng lặp:** grouping gom các sự kiện cùng nguyên nhân; inhibition tạm chặn cảnh báo phụ khi cảnh báo gốc đã mô tả sự cố. Cần bảo đảm cơ chế này không che mất một ảnh hưởng độc lập.
- **Được kiểm thử từ đầu đến cuối:** xác nhận điều kiện kích hoạt, thời gian chờ, grouping, inhibition, định tuyến, kênh gửi, khả năng nhận thông báo và hướng dẫn trong runbook.

Ví dụ, khi một vùng triển khai mất kết nối tới cơ sở dữ liệu, có thể xuất hiện đồng thời cảnh báo timeout, lỗi request và hàng đợi tăng. Grouping giúp người trực nhìn thấy chúng như một nhóm sự kiện liên quan. Nếu cảnh báo mất kết nối cơ sở dữ liệu đã chỉ ra nguyên nhân gốc, inhibition có thể giảm các cảnh báo phụ gây nhiễu. Tuy nhiên, nếu một vùng khác gặp sự cố độc lập, tín hiệu đó vẫn phải được giữ lại và định tuyến phù hợp.

## 7. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Có dashboard nghĩa là đã có alerting | Dashboard hỗ trợ quan sát; cần quy tắc, người nhận và kênh thông báo để tạo luồng cảnh báo. |
| Có nhiều logs nghĩa là observability tốt | Dữ liệu cần có cấu trúc, ngữ cảnh và khả năng liên kết để trả lời câu hỏi điều tra. |
| Metric nào vượt ngưỡng cũng phải page | Chỉ page khi mức độ khẩn cấp và hành động cần thiết phù hợp; tín hiệu khác có thể ở dashboard hoặc ticket. |
| Alerting sẽ tự tìm ra nguyên nhân | Cảnh báo phát hiện điều kiện cần chú ý; người xử lý dùng telemetry và runbook để điều tra. |
| Giảm số cảnh báo bằng cách tắt các rule gây phiền | Cần sửa điều kiện, grouping, inhibition, nội dung hoặc định tuyến; không được vô tình bỏ qua tín hiệu ảnh hưởng độc lập tới người dùng. |

## 8. Kiểm tra nhanh trước khi đưa cảnh báo vào vận hành

Với mỗi rule mới, hãy kiểm tra:

1. Tín hiệu đại diện cho triệu chứng người dùng hay rủi ro vận hành nào?
2. Điều kiện kích hoạt, cửa sổ đánh giá và mức độ nghiêm trọng đã được giải thích chưa?
3. Khi rule kích hoạt, có người hoặc đội cụ thể chịu trách nhiệm không?
4. Thông báo có đủ ngữ cảnh và runbook để bắt đầu xử lý không?
5. Các cảnh báo liên quan được grouping hoặc inhibition thế nào, và có trường hợp nào bị che khuất không?
6. Đã thử toàn bộ đường truyền từ lúc tạo tín hiệu đến lúc người trực nhận và thực hiện hành động chưa?

Nếu chưa xác định được ai cần làm gì khi cảnh báo xuất hiện, rule đó chưa sẵn sàng để page. Hãy bổ sung chủ sở hữu, ngữ cảnh và hướng dẫn xử lý, hoặc chọn cách theo dõi ít khẩn cấp hơn.

## Kết luận

Giám sát giúp nhận biết điều kiện đã biết đang lệch khỏi kỳ vọng. Khả năng quan sát cung cấp dữ liệu để suy luận trạng thái bên trong và tìm nguyên nhân. Cảnh báo chuyển những tín hiệu cần phản hồi thành thông báo có chủ sở hữu và hành động tiếp theo. Khi ba phần được thiết kế cùng SLI/SLO, mức độ ảnh hưởng tới người dùng, grouping, inhibition, định tuyến và runbook, đội vận hành có thể phát hiện sự cố kịp thời mà vẫn giữ được tín hiệu rõ ràng, hữu ích cho người trực.
