# Rà soát mức ưu tiên dựa trên sự cố và hành động thực tế

Mức độ của một cảnh báo chỉ có ý nghĩa khi nó dẫn tới phản ứng phù hợp. Một cảnh báo được gắn `critical` nhưng không ai cần hành động ngay sẽ làm đội trực bị gián đoạn không cần thiết. Ngược lại, một cảnh báo được xếp `warning` dù đã gây gián đoạn luồng nghiệp vụ quan trọng có thể khiến sự cố kéo dài. Vì vậy, mức ưu tiên cần được rà soát dựa trên những gì thực sự xảy ra trong incident và hành động mà người nhận đã phải thực hiện.

Trong `DEVOPS_ALERTING_STRATEGY`, severity và priority cần phản ánh tác động tới người dùng, rủi ro SLO, thời gian phản ứng và trách nhiệm xử lý. Bài học này trình bày cách dùng dữ liệu incident để hiệu chỉnh phân loại, đánh giá page và ticket, tìm cảnh báo quá cao hoặc quá thấp, rồi chuyển kết quả rà soát thành thay đổi có thể kiểm chứng.

## 1. Phân biệt severity và priority

Hai khái niệm thường được dùng cùng nhau nhưng trả lời hai câu hỏi khác nhau:

- **Severity (mức độ nghiêm trọng):** sự cố gây ra tác động lớn đến đâu đối với người dùng, dữ liệu, chức năng hoặc hoạt động kinh doanh?
- **Priority (mức ưu tiên):** đội cần xử lý việc này sớm đến mức nào, xét theo mức độ, thời gian còn lại, khả năng giảm thiểu và các công việc cạnh tranh?

Một incident có severity cao thường cần priority cao, nhưng hai giá trị không phải lúc nào cũng giống nhau. Ví dụ, một lỗi dữ liệu nghiêm trọng đã được cô lập và không còn nguy cơ lan rộng vẫn có thể cần điều tra khẩn trương, nhưng phản ứng trực tiếp có thể chuyển từ page sang công việc khắc phục có kiểm soát. Một lỗi có severity trung bình nhưng đang tăng nhanh và sắp ảnh hưởng tới một thời hạn nghiệp vụ quan trọng có thể được ưu tiên xử lý ngay.

| Khía cạnh | Severity | Priority |
|---|---|---|
| Câu hỏi | Tác động nghiêm trọng đến đâu? | Cần hành động khi nào? |
| Dựa trên | Phạm vi người dùng, chức năng, dữ liệu, SLO và hậu quả | Severity, xu hướng, thời gian phản ứng, khả năng giảm thiểu và phụ thuộc |
| Thay đổi khi | Phạm vi hoặc hậu quả của incident thay đổi | Tính khẩn cấp hoặc thứ tự công việc thay đổi |
| Dùng để | Phân loại incident và mức phản ứng | Sắp xếp page, ticket, owner và hạn xử lý |

Không nên dùng một nhãn duy nhất để thay thế cả hai khái niệm nếu quy trình cần phân biệt mức tác động với thời hạn xử lý. Nếu hệ thống alert chỉ có một label `severity`, hãy định nghĩa rõ cách label đó ánh xạ sang paging và ticketing; priority công việc có thể được xác định trong hệ thống incident hoặc issue tracker.

## 2. Xây dựng thang mức độ có tiêu chí quan sát được

Tên như `critical`, `high`, `warning` hoặc `low` chỉ hữu ích khi mọi đội hiểu chúng theo cùng một cách. Hãy mô tả mỗi mức bằng điều kiện quan sát được, tác động và hành động tương ứng. Ví dụ dưới đây là một thang tham khảo; tổ chức cần hiệu chỉnh theo sản phẩm, lịch trực và cam kết dịch vụ.

| Mức | Tác động điển hình | Phản ứng tham khảo |
|---|---|---|
| SEV-1 / Critical | Dịch vụ cốt lõi ngừng hoạt động diện rộng, dữ liệu có nguy cơ mất hoặc sai lệch nghiêm trọng, nhiều người dùng không thể hoàn tất luồng thiết yếu | Page ngay, kích hoạt quy trình incident và chỉ định incident commander |
| SEV-2 / High | Một chức năng quan trọng hoặc một vùng bị suy giảm đáng kể; workaround hạn chế hoặc error budget bị tiêu thụ rất nhanh | Page đội sở hữu, điều tra và giảm thiểu trong thời gian trực |
| SEV-3 / Medium | Suy giảm có phạm vi giới hạn, còn workaround, chưa cần đánh thức người ngoài giờ | Ticket có owner và hạn xử lý rõ; theo dõi xu hướng |
| SEV-4 / Low | Rủi ro nhỏ, bất thường chưa gây tác động đáng kể hoặc việc cải thiện có thể lên kế hoạch | Ticket thường, backlog hoặc dashboard theo dõi |

Thang này không phải quy tắc áp dụng máy móc. Một thao tác ít traffic nhưng liên quan tới khôi phục dữ liệu hoặc tính toàn vẹn có thể cần mức cao dù số người dùng ít. Một cảnh báo CPU cao trên một replica có thể ở mức thấp nếu service vẫn đáp ứng SLO và không có hành động khẩn cấp.

Mỗi mức cần xác định tối thiểu:

- Phạm vi và loại tác động được xem là phù hợp.
- Có cần page hay chỉ tạo ticket.
- Đội chịu trách nhiệm và người có quyền nâng/hạ mức.
- Thời gian xác nhận, cập nhật và xử lý mục tiêu.
- Điều kiện nâng cấp hoặc hạ cấp khi incident thay đổi.

## 3. Dùng dữ liệu incident để kiểm tra phân loại

Rà soát mức ưu tiên không nên chỉ dựa trên cảm nhận sau sự cố. Hãy tập hợp dữ liệu đủ để so sánh cảnh báo ban đầu với tác động thực tế và phản ứng đã diễn ra.

Với mỗi incident, thu thập:

1. Alert rule, alert labels, severity ban đầu và thời điểm bắt đầu firing.
2. SLI/SLO, error budget burn rate, traffic và phạm vi người dùng bị ảnh hưởng.
3. Severity và priority do người điều phối incident xác nhận; mọi lần thay đổi mức.
4. Kênh nhận, đội được page, thời gian acknowledgement và thời gian bắt đầu hành động.
5. Hành động đã thực hiện, quyết định rollback/failover/mitigation và kết quả.
6. Thời điểm tác động bắt đầu, thời điểm được giảm thiểu và thời điểm phục hồi.
7. Alert liên quan, cảnh báo trùng, cảnh báo không có hành động và tín hiệu đã bị bỏ lỡ.
8. Workaround, ticket hậu kiểm và các hành động phòng ngừa còn mở.

Thông tin này giúp trả lời liệu mức cảnh báo có tương xứng với tác động không. Nếu page dẫn tới hành động giảm thiểu trong vài phút và ngăn sự cố lan rộng, mức page có thể hợp lý ngay cả khi incident được xử lý nhanh. Nếu một warning liên tục tạo ticket nhưng mỗi lần đều không có hành động, cần xem lại điều kiện hoặc cách định tuyến.

## 4. Đánh giá cảnh báo quá cao và quá thấp

Hãy phân loại các trường hợp lệch giữa severity ban đầu và incident thực tế:

| Kết quả rà soát | Dấu hiệu | Câu hỏi cần kiểm tra |
|---|---|---|
| Page quá cao | Page được gửi nhưng không có tác động đáng kể và không cần hành động ngoài giờ | Ngưỡng có quá nhạy? Có thiếu điều kiện traffic hoặc thời gian duy trì? |
| Page đúng | Tác động lớn hoặc rủi ro sắp xảy ra; người trực đã thực hiện hành động cần thiết | Page có tới đúng owner và đủ sớm không? |
| Page quá thấp | Sự cố ảnh hưởng lớn nhưng chỉ tạo warning hoặc ticket | SLI có bỏ sót luồng quan trọng? Ngưỡng burn rate hoặc severity mapping có sai? |
| Warning đúng | Cần điều tra hoặc công việc có kế hoạch, chưa cần đánh thức người trực | Ticket có owner, thời hạn và tiêu chí hoàn thành không? |
| Cảnh báo không hành động | Người nhận không thể xác định việc cần làm hoặc không có owner | Rule có thực sự cần cảnh báo? Runbook hoặc định tuyến có thiếu? |
| Không có cảnh báo | Incident được phát hiện qua hỗ trợ khách hàng hoặc kiểm tra thủ công | Thiếu telemetry, ngưỡng, rule hay đường truyền notification? |

Không kết luận một page là sai chỉ vì incident được khắc phục nhanh. Thời gian khắc phục ngắn có thể là kết quả của việc page đúng lúc. Ngược lại, không kết luận warning là phù hợp chỉ vì cuối cùng không có sự cố; cảnh báo có thể đã bị bỏ qua trong một near miss.

## 5. Dùng hành động thực tế làm thước đo

Một cảnh báo tốt cần gắn với một quyết định hoặc hành động cụ thể. Khi rà soát, hãy xem người nhận đã làm gì sau khi thông báo đến:

- Có xác nhận phạm vi ảnh hưởng trên dashboard không?
- Có rollback, failover, scale, disable feature hoặc chuyển traffic không?
- Có liên hệ owner của dependency hoặc đội khác không?
- Có tạo ticket để sửa nguyên nhân gốc không?
- Có chỉ ghi nhận và bỏ qua vì không có hành động phù hợp không?

Nếu nhiều lần page cùng một điều kiện nhưng không có hành động khẩn cấp, hãy xem xét chuyển sang warning/ticket hoặc cải thiện runbook. Tuy nhiên, cần xác minh rằng việc không hành động không phải do thiếu quyền, thiếu tài liệu hoặc thông báo đến sai người. Trước khi hạ severity, hãy hỏi liệu một hành động cụ thể có thể giảm tác động nếu tình huống tái diễn hay không.

Nếu warning thường xuyên dẫn tới rollback, failover hoặc can thiệp trực tiếp, mức hiện tại có thể quá thấp. Hãy kiểm tra độ trễ từ lúc điều kiện xuất hiện đến lúc người nhận phản ứng; nếu chờ tới giờ làm việc khiến tác động tăng, cần nâng lên page hoặc bổ sung điều kiện page rõ ràng.

## 6. Đối chiếu với SLI, SLO và error budget

Incident review cần đối chiếu alert với các chỉ số tác động, không chỉ với trạng thái hạ tầng. Với SLO availability, tỷ lệ lỗi quan sát phải dùng cùng định nghĩa với SLI chính thức. Burn rate cho biết error budget đang bị tiêu thụ nhanh hơn tốc độ cho phép bao nhiêu lần.

Một cảnh báo page có thể phù hợp khi:

- Burn rate rất cao ở cả cửa sổ ngắn và dài.
- SLI của luồng thiết yếu đã vi phạm mục tiêu.
- Error budget còn lại có nguy cơ bị tiêu thụ hết trước khi đội có thể xử lý theo lịch thông thường.
- Một thao tác dữ liệu hoặc bảo mật có hậu quả nghiêm trọng dù chưa phản ánh vào SLI tổng hợp.

Ticket có thể phù hợp khi burn rate tăng chậm, phạm vi tác động giới hạn và còn đủ thời gian xử lý trước khi SLO có nguy cơ vi phạm. Nhưng ticket vẫn cần hạn hoàn thành dựa trên tốc độ tiêu thụ ngân sách; không để một cảnh báo SLO kéo dài vô thời hạn trong backlog.

Ví dụ, với SLO 99,9%, error ratio cho phép là 0,1%. Nếu tỷ lệ lỗi quan sát là 1,44%, burn rate bằng 14,4 lần. Nếu mức này kéo dài trong một giờ của kỳ SLO 30 ngày, khoảng 2% error budget của kỳ đã bị tiêu thụ. Đây là dấu hiệu cần xem xét page nếu dữ liệu traffic và tác động đủ tin cậy.

Không dùng burn rate làm tiêu chí duy nhất. Kiểm tra volume, nhóm người dùng, luồng nghiệp vụ và tình trạng telemetry. Một vùng mất hoàn toàn có thể không còn phát metric request; cần synthetic check hoặc tín hiệu độc lập để tránh nhầm “không có dữ liệu” với “không có lỗi”.

## 7. Đánh giá priority của ticket theo thời hạn và rủi ro

Khi một cảnh báo không cần page, priority của ticket vẫn phải phản ánh thời gian còn lại và mức độ rủi ro. Một ticket tốt cần có:

- Owner chịu trách nhiệm cuối cùng.
- Severity hoặc mức tác động đã xác nhận.
- Hạn xử lý hoặc thời điểm review tiếp theo.
- Error budget hoặc xu hướng SLI liên quan.
- Hành động cần làm và tiêu chí hoàn thành.
- Điều kiện nâng ticket thành incident/page.

Ví dụ phân loại ticket tham khảo:

| Priority | Cách dùng | Thời hạn tham khảo |
|---|---|---|
| P1 | Rủi ro cao, có thể trở thành incident hoặc làm hết error budget sớm | Trong ca trực hoặc trong ngày theo chính sách |
| P2 | Suy giảm có tác động nhưng còn workaround và thời gian xử lý | Trong vài ngày làm việc |
| P3 | Cải thiện độ tin cậy hoặc xử lý rủi ro nhỏ | Theo kế hoạch sprint/backlog |

Các thời hạn trên chỉ là ví dụ. Hãy dùng SLA nội bộ đã thống nhất và tính đến lịch trực, phụ thuộc giữa các đội, thời gian triển khai và cửa sổ thay đổi. Ticket có priority cao nhưng không có owner hoặc hạn xử lý thực tế vẫn không tạo ra hành động.

## 8. Thiết kế vòng phản hồi từ incident tới alert rule

Mỗi incident review nên tạo ra một quyết định rõ về cảnh báo:

1. **Giữ nguyên:** severity, ngưỡng và hành động đã phù hợp; không cần thay đổi rule.
2. **Điều chỉnh ngưỡng hoặc thời gian:** giảm page giả hoặc phát hiện sớm hơn khi có bằng chứng từ dữ liệu lịch sử.
3. **Đổi mức hoặc định tuyến:** warning thành page, page thành ticket, hoặc chuyển tới owner khác.
4. **Bổ sung tín hiệu:** thêm SLI, synthetic check, metric freshness hoặc chiều phạm vi ảnh hưởng còn thiếu.
5. **Sửa runbook hoặc nội dung:** người nhận không hiểu hành động, dashboard hoặc điều kiện escalation.
6. **Loại bỏ cảnh báo:** rule không còn ý nghĩa, trùng với tín hiệu khác hoặc không thể dẫn tới hành động có giá trị.

Mỗi quyết định cần ghi rõ lý do, người thực hiện, ngày hoàn thành và cách xác minh. Không chỉnh ngưỡng chỉ vì một incident đơn lẻ nếu dữ liệu chưa đủ; hãy xem các sự cố tương tự, traffic theo mùa và near miss để tránh overfit.

## 9. Ví dụ: page quá nhạy do thiếu điều kiện traffic

Giả sử rule ban đầu page khi tỷ lệ lỗi vượt 2%:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: |
          sum(rate(http_requests_total{service="checkout", outcome="bad"}[5m]))
          /
          sum(rate(http_requests_total{service="checkout"}[5m])) > 0.02
        for: 1m
        labels:
          severity: page
          team: checkout
```

Incident review cho thấy nhiều page chỉ xuất hiện khi một hoặc hai request lỗi ở thời điểm traffic rất thấp. Không phải mọi page đều vô ích; một số luồng thanh toán ít traffic vẫn quan trọng. Hành động phù hợp là bổ sung volume guard cho SLI tổng hợp và tạo synthetic check riêng cho luồng thiết yếu.

Ví dụ rule có volume guard:

```yaml
      - alert: CheckoutErrorRatioHigh
        expr: |
          (
            sum(rate(http_requests_total{service="checkout", outcome="bad"}[5m]))
            /
            clamp_min(sum(rate(http_requests_total{service="checkout"}[5m])), 1)
          ) > 0.02
          and
          sum(rate(http_requests_total{service="checkout"}[5m])) > 1
        for: 5m
        labels:
          severity: page
          team: checkout
```

Ngưỡng 1 request/giây và `for: 5m` chỉ là ví dụ, phải hiệu chỉnh theo baseline. Luồng thanh toán ít traffic nên có probe hoặc synthetic transaction độc lập, tránh để volume guard làm mất tín hiệu quan trọng. Khi review, ghi nhận cả số page trước/sau thay đổi và các tình huống sự cố thật để kiểm tra việc giảm nhiễu có làm tăng missed detection hay không.

## 10. Ví dụ: warning cần nâng thành page

Một rule ban đầu chỉ tạo ticket khi latency p95 tăng. Incident review cho thấy p95 đã vượt SLO trong nhiều lần liên tiếp, người dùng không thể hoàn tất checkout và đội chỉ phát hiện qua hỗ trợ khách hàng. Đây là dấu hiệu mức cảnh báo thấp hơn tác động thực tế.

Các thay đổi cần cân nhắc:

- Xác định SLI latency hoặc availability phản ánh đúng luồng checkout.
- Thêm cửa sổ ngắn và dài để phát hiện suy giảm nghiêm trọng mà không page vì một đỉnh ngắn.
- Đặt severity/page khi tác động và burn rate vượt ngưỡng đã thống nhất.
- Định tuyến tới Payments on-call thay vì một kênh backlog chung.
- Đưa bước xác minh tác động và rollback/failover vào runbook.
- Kiểm thử thời gian từ khi SLI xấu đi đến khi người trực nhận page.

Không chỉ đổi label `severity` từ `warning` sang `page`. Cần xác minh ngưỡng, owner, receiver, lịch trực và hành động đầu tiên đều sẵn sàng.

## 11. Đo hiệu quả sau khi thay đổi

Sau khi điều chỉnh, theo dõi cả chất lượng phát hiện và gánh nặng vận hành. Một số chỉ số hữu ích:

| Chỉ số | Ý nghĩa | Cách diễn giải |
|---|---|---|
| Actionable page rate | Tỷ lệ page dẫn tới hành động có ý nghĩa | Tăng có thể cho thấy page ít nhiễu hơn; cần đọc cùng missed incidents |
| False-positive page rate | Tỷ lệ page không có tác động hoặc hành động cần thiết theo tiêu chí đã thống nhất | Giảm là tốt nếu không làm bỏ sót sự cố |
| Missed detection | Incident không có cảnh báo phù hợp hoặc phát hiện quá muộn | Cần điều tra nguyên nhân và bổ sung tín hiệu |
| Time to acknowledge | Thời gian từ page tới acknowledgement | Phản ánh khả năng tiếp nhận, không tự chứng minh chất lượng xử lý |
| Time to mitigate | Thời gian tới khi tác động được giảm thiểu | Đo hiệu quả phản ứng và runbook |
| SLO impact | Error budget tiêu thụ và thời gian vi phạm | Cho biết tác động cuối cùng tới độ tin cậy |
| Repeat/no-action count | Số lần alert lặp mà không tạo hành động mới | Có thể chỉ ra grouping, inhibition hoặc điều kiện alert chưa phù hợp |

Không tối ưu một chỉ số riêng lẻ. Giảm số page bằng cách hạ mọi severity có thể làm giảm tải trực nhưng tăng missed detection và SLO impact. Tăng acknowledgement nhanh không có nghĩa dịch vụ được khôi phục nhanh. Hãy kết hợp số liệu với review định tính của người trực.

## 12. Thực hiện review sau incident

Một phiên review tập trung vào hệ thống và quyết định, không đổ lỗi cho cá nhân. Có thể dùng trình tự:

1. Tóm tắt tác động người dùng, dịch vụ/vùng và thời gian incident.
2. Đối chiếu timeline alert firing, page, acknowledgement, hành động và phục hồi.
3. Xác nhận severity ban đầu có phản ánh đúng tác động tại thời điểm đó không.
4. Đánh giá priority: page hay ticket có phù hợp với thời gian phản ứng cần thiết không?
5. Kiểm tra nội dung, owner, routing, runbook, grouping và inhibition.
6. Tìm tín hiệu bị thiếu, cảnh báo trùng hoặc page không hành động.
7. Ghi quyết định giữ/đổi rule, owner và hạn hoàn thành.
8. Đặt ngày review lại sau khi thay đổi được áp dụng.

Đừng chỉ xem các incident lớn. Near miss, warning kéo dài, page bị silence và cảnh báo bị bỏ qua cũng cung cấp bằng chứng về cách chính sách hoạt động. Chọn mẫu đủ đại diện theo service, region, thời điểm và loại tác động.

## 13. Quản lý thay đổi severity và priority

Khi sửa chính sách, hãy lưu lại:

- Phiên bản rule trước và sau.
- Lý do thay đổi và incident/ticket làm bằng chứng.
- Người phê duyệt và owner triển khai.
- Thời điểm áp dụng và môi trường kiểm thử.
- Kết quả kiểm thử với dữ liệu bình thường, sự cố và near miss.
- Chỉ số sẽ dùng để đánh giá sau thay đổi.

Nếu thay đổi có thể làm page nhiều hơn hoặc ít hơn đáng kể, hãy triển khai theo phạm vi nhỏ hoặc thời gian quan sát có kiểm soát. Thông báo cho đội trực về thay đổi có ảnh hưởng tới lịch nhận page, cách escalation hoặc runbook. Tránh thay severity âm thầm khiến người nhận bất ngờ.

## 14. Những sai lầm thường gặp

- **Đồng nhất severity với priority:** tác động và thời hạn xử lý là hai khái niệm liên quan nhưng khác nhau. Định nghĩa riêng nếu quy trình cần cả hai.
- **Dựa vào thời gian khắc phục để đánh giá page:** incident nhanh có thể là kết quả của page đúng lúc. Hãy xem tác động và hành động đã ngăn được điều gì.
- **Hạ page vì người trực không hành động:** có thể do thiếu quyền, sai owner hoặc runbook kém. Xác minh nguyên nhân trước khi đổi mức.
- **Nâng mọi warning thành page sau một incident:** tránh phản ứng quá mức với một trường hợp đơn lẻ; dùng dữ liệu lịch sử và phân tích SLO.
- **Chỉ tối ưu số lượng notification:** giảm thông báo nhưng tăng missed incident là thay đổi thất bại.
- **Ticket không có hạn xử lý:** cảnh báo không page vẫn cần owner, priority và ngày review.
- **Chỉ review incident SEV-1:** bỏ qua near miss và warning kéo dài khiến hệ thống không học từ các dấu hiệu sớm.
- **Chỉ đổi label mà không đổi route:** `severity: page` không có tác dụng nếu Alertmanager vẫn gửi tới receiver warning.
- **Không đo sau thay đổi:** không thể biết rule mới giảm nhiễu hay làm phát hiện muộn hơn nếu không theo dõi kết quả.

## 15. Danh sách kiểm tra khi rà soát

Với mỗi alert hoặc nhóm alert, hãy xác nhận:

- Severity phản ánh đúng tác động người dùng, dữ liệu và SLO không?
- Priority có phản ánh thời gian cần hành động và rủi ro nếu trì hoãn không?
- Page đã dẫn tới hành động khẩn cấp cụ thể hay cần chuyển thành ticket?
- Warning/ticket có từng dẫn tới hành động khẩn cấp hoặc phát hiện quá muộn không?
- Có incident hoặc near miss nào không được alert phát hiện không?
- SLI, burn rate, traffic và phạm vi ảnh hưởng có đủ tin cậy không?
- Owner, route, receiver, runbook và nội dung có phù hợp với mức mới không?
- Có kiểm thử firing, resolved, escalation và ticket deduplication không?
- Có owner, hạn hoàn thành và chỉ số đánh giá cho từng thay đổi không?
- Có ngày review lại để xác nhận kết quả không?

Rà soát mức ưu tiên dựa trên sự cố và hành động thực tế giúp chính sách cảnh báo học từ vận hành thay vì chỉ dựa trên ngưỡng được đặt lúc đầu. Khi severity phản ánh đúng tác động, priority phản ánh đúng thời gian cần hành động và mỗi thay đổi được kiểm chứng bằng dữ liệu incident/SLO, đội trực có thể tập trung vào những vấn đề thực sự cần phản ứng mà vẫn theo dõi đầy đủ các rủi ro cần xử lý theo kế hoạch.
