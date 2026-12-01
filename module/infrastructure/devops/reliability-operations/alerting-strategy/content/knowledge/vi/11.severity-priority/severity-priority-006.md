# Nâng hoặc hạ mức độ khi phạm vi và thời gian lỗi thay đổi

Mức độ nghiêm trọng của một sự cố không phải là nhãn cố định từ lúc cảnh báo đầu tiên xuất hiện đến khi đóng sự cố. Một lỗi ban đầu chỉ ảnh hưởng một vùng có thể lan sang nhiều vùng; một thao tác phụ có thể trở thành hành trình cốt lõi bị gián đoạn; một suy giảm ngắn có thể kéo dài đến mức đe dọa SLO hoặc làm tăng hậu quả nghiệp vụ. Ngược lại, sau khi giảm thiểu thành công, phạm vi ảnh hưởng có thể thu hẹp và dịch vụ có thể phục hồi ổn định.

Trong `DEVOPS_ALERTING_STRATEGY`, việc nâng hoặc hạ mức độ cần dựa trên bằng chứng về **phạm vi ảnh hưởng**, **mức độ tác động**, **thời gian kéo dài**, **tốc độ lan rộng** và **khả năng phục hồi**. Mục tiêu là đưa đúng nguồn lực vào đúng thời điểm: sự cố nghiêm trọng được chuyển cấp nhanh, sự cố đã được kiểm soát không tiếp tục gây gián đoạn không cần thiết cho đội trực, và mọi thay đổi mức độ đều có lý do rõ ràng trong timeline.

## Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt severity của sự cố với priority của công việc và severity của một alert rule.
- Đánh giá phạm vi, mức độ tác động, thời gian và xu hướng để quyết định nâng cấp độ.
- Nhận biết trường hợp cần nâng ngay mà không chờ hết một khoảng thời gian xác nhận.
- Hạ cấp độ dựa trên phục hồi có bằng chứng, phạm vi đã được giới hạn và rủi ro còn lại.
- Thiết kế tiêu chí chuyển cấp nhất quán, có người quyết định và có thời hạn đánh giá lại.
- Kết hợp rule cảnh báo, routing và quy trình incident để thông báo đúng đội khi mức độ thay đổi.
- Ghi lại lý do, thời điểm, người phê duyệt và tác động của mỗi lần nâng hoặc hạ mức độ.

## 1. Phân biệt severity, priority và mức độ của alert

Ba khái niệm này liên quan nhưng không đồng nghĩa.

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Severity của sự cố | Sự cố đang gây hậu quả nghiêm trọng đến đâu? | SEV1: nhiều khách hàng không thể thanh toán; có nguy cơ sai lệch dữ liệu diện rộng |
| Priority của công việc | Công việc cần được xử lý trước những việc khác ở mức nào? | P1: khắc phục trong ca trực; P3: xử lý trong kế hoạch sprint |
| Severity của alert | Rule này yêu cầu phản ứng nào khi điều kiện kích hoạt? | `page`, `ticket`, `warning` hoặc `info` theo quy ước của tổ chức |

Một alert mức `page` có thể góp phần xác định incident SEV1, nhưng không phải lúc nào cũng vậy. Một alert có thể được cấu hình page vì cần người trực kiểm tra ngay, trong khi phạm vi thực tế sau điều tra chỉ tương ứng sự cố mức thấp hơn. Ngược lại, nhiều cảnh báo mức warning riêng lẻ có thể cùng chỉ ra một sự cố nghiêm trọng khi được xem xét tổng thể.

Priority của một ticket cũng không tự động là severity của incident. Một lỗi ít ảnh hưởng nhưng có thời hạn pháp lý gần có thể có priority cao; một sự cố sản xuất diện rộng có severity cao dù công việc khắc phục cần nhiều bước và chưa thể hoàn tất ngay.

Hãy quy định rõ các trường trong công cụ của tổ chức: `alert_severity`, `incident_severity`, `priority`, `response_target` và `owner`. Tránh dùng chung một trường `severity` cho nhiều mục đích mà không có quy ước.

## 2. Xây dựng tiêu chí đánh giá mức độ

Không nên nâng hoặc hạ mức độ chỉ vì một metric vượt ngưỡng hoặc vì một người cảm thấy sự cố “có vẻ lớn”. Hãy xem xét nhiều chiều tác động.

### Phạm vi ảnh hưởng (blast radius)

Xác định ai và phần nào đang bị ảnh hưởng:

- Số lượng người dùng, khách hàng hoặc tenant bị tác động.
- Tỷ lệ traffic hoặc giao dịch bị lỗi.
- Một endpoint, một operation, một dịch vụ hay nhiều dịch vụ.
- Một instance, một vùng triển khai hay nhiều vùng.
- Một nhóm khách hàng, một kênh truy cập hay toàn bộ người dùng.
- Một tác vụ nền hay toàn bộ hành trình đầu cuối.

Phạm vi cần được diễn giải cùng mẫu số. Ví dụ, 200 lỗi trong 1.000 request là 20%; 200 lỗi trong 10 triệu request là 0,002%. Tuy nhiên, số lượng nhỏ vẫn có thể nghiêm trọng nếu đó là giao dịch có giá trị cao hoặc một nhóm khách hàng quan trọng.

### Mức độ tác động tới kết quả người dùng

Đánh giá người dùng có thể hoàn thành việc gì:

- Hành trình cốt lõi như đăng nhập, thanh toán, đặt hàng hoặc truy cập dữ liệu có bị chặn không?
- Chức năng chỉ chậm hay hoàn toàn không sử dụng được?
- Có dữ liệu bị mất, ghi trùng, sai lệch hoặc không thể khôi phục không?
- Có phương án thay thế an toàn và thực tế không?
- Người dùng có thể tiếp tục công việc hay phải dừng hoàn toàn?
- Tác động có liên quan tới bảo mật, quyền riêng tư hoặc tính toàn vẹn dữ liệu không?

Lỗi tính đúng đắn hoặc mất dữ liệu có thể nghiêm trọng ngay cả khi tỷ lệ request lỗi thấp. Không dùng riêng phần trăm traffic để quyết định severity.

### Thời gian kéo dài và tốc độ thay đổi

Thời gian là yếu tố quan trọng nhưng không phải điều kiện duy nhất. Cần biết:

- Sự cố đã kéo dài bao lâu kể từ khi bắt đầu ảnh hưởng?
- Điều kiện có liên tục xấu hay chỉ dao động ngắn?
- Phạm vi có đang mở rộng nhanh không?
- SLI có đang tiêu thụ error budget nhanh hơn mức chấp nhận không?
- Có thời hạn nghiệp vụ mà sau đó hậu quả trở nên khó đảo ngược không?
- Dự báo còn bao lâu trước khi hàng đợi, dung lượng hoặc ngân sách lỗi chạm giới hạn?

Một sự cố nghiêm trọng có thể cần nâng cấp độ ngay khi xuất hiện, không đợi một ngưỡng thời gian. Thời gian kéo dài thường là tín hiệu bổ sung để nâng cấp độ khi sự cố chưa được kiểm soát hoặc đang gây hậu quả tăng dần.

### Khả năng giảm thiểu và phục hồi

Xem xét liệu đội trực đã có biện pháp giảm thiểu hiệu quả chưa:

- Traffic đã được chuyển sang vùng khỏe chưa?
- Tính năng lỗi đã được tắt an toàn hoặc có phương án thay thế chưa?
- Tỷ lệ thành công và độ trễ có phục hồi trên dữ liệu độc lập không?
- Backlog, giao dịch tồn đọng và dữ liệu cần đối soát đã được xử lý chưa?
- Còn nguy cơ tái diễn hoặc mất dự phòng không?
- Có cần giữ incident commander, chuyên gia hoặc nhóm hỗ trợ cho đến khi xác minh xong không?

Một metric trở lại bình thường chưa đủ để hạ mức độ nếu kết quả người dùng chưa phục hồi hoặc rủi ro còn lại vẫn cao.

## 3. Ví dụ khung severity

Mỗi tổ chức cần thống nhất tên mức, tiêu chí và mục tiêu phản hồi. Bảng sau là khung tham khảo, không phải chuẩn bắt buộc cho mọi doanh nghiệp.

| Mức | Tác động điển hình | Phạm vi và thời gian | Phản ứng tham khảo |
|---|---|---|---|
| SEV1 / Critical | Hành trình cốt lõi ngừng hoạt động diện rộng; nguy cơ mất hoặc sai dữ liệu nghiêm trọng; rủi ro an toàn hoặc bảo mật cấp bách | Nhiều vùng hoặc phần lớn người dùng; hậu quả lớn có thể xảy ra ngay | Kích hoạt quy trình sự cố nghiêm trọng, chỉ định incident commander, gọi các đội liên quan và cập nhật thường xuyên |
| SEV2 / High | Một phần đáng kể người dùng không thể hoàn thành chức năng quan trọng; SLO bị vi phạm mạnh hoặc error budget bị tiêu thụ nhanh | Phạm vi đáng kể hoặc suy giảm kéo dài; có thể chưa lan toàn hệ thống | Đội trực và chủ sở hữu dịch vụ xử lý khẩn; cân nhắc chuyển cấp nếu phạm vi tăng hoặc giảm thiểu thất bại |
| SEV3 / Moderate | Chức năng phụ suy giảm, phạm vi nhỏ hoặc có workaround | Tác động giới hạn, có thể xử lý trong giờ làm việc hoặc theo thời hạn đã thống nhất | Giao owner và thời hạn rõ; theo dõi SLI và khả năng lan rộng |
| SEV4 / Low | Lỗi nhỏ, ảnh hưởng thấp, không đe dọa hành trình cốt lõi | Phạm vi rất nhỏ hoặc chỉ là bất thường nội bộ chưa có tác động người dùng | Ghi nhận, theo dõi hoặc đưa vào backlog theo quy trình |

Không nên định nghĩa SEV chỉ bằng số phút hoặc tỷ lệ lỗi. Ví dụ “trên 5% lỗi là SEV2” có thể không phù hợp nếu 5% là lỗi của một endpoint thử nghiệm, hoặc nếu chỉ 0,1% lỗi nhưng toàn bộ giao dịch tài chính quan trọng bị sai.

## 4. Khi nào cần nâng mức độ?

Nâng severity khi bằng chứng cho thấy hậu quả đang tăng, phạm vi mở rộng, khả năng phục hồi giảm hoặc mức hiện tại không còn phản ánh đúng nguồn lực cần huy động.

### Nâng ngay khi có thay đổi nghiêm trọng

Không chờ hết thời gian xác nhận nếu xuất hiện một trong các tình huống đã được chính sách tổ chức xác định là nghiêm trọng, ví dụ:

- Hành trình cốt lõi ngừng hoạt động trên diện rộng.
- Có bằng chứng mất dữ liệu, ghi sai, giao dịch trùng hoặc nguy cơ không thể khôi phục.
- Nhiều vùng hoặc nhiều dịch vụ quan trọng cùng bị ảnh hưởng.
- Rủi ro bảo mật hoặc quyền riêng tư cần phản ứng khẩn cấp.
- Phương án giảm thiểu thất bại và số người dùng bị ảnh hưởng đang tăng nhanh.
- Một giới hạn vận hành sắp chạm ngưỡng gây hậu quả khó đảo ngược.

Trong những trường hợp này, việc chờ một khoảng thời gian chỉ để đủ điều kiện nâng cấp độ có thể làm chậm phản ứng cần thiết.

### Nâng khi phạm vi mở rộng

Ví dụ, lỗi ban đầu chỉ ảnh hưởng một region nhưng sau đó xuất hiện ở nhiều region; một endpoint phụ bắt đầu làm hỏng checkout; hoặc queue consumer chậm khiến nhiều dịch vụ downstream bị trễ. Khi phạm vi mở rộng, hãy đánh giá lại số người dùng, hành trình và đội cần tham gia.

Đừng chỉ đếm số alert firing. Một alert có thể đại diện cho hàng nghìn người dùng; nhiều alert có thể chỉ là nhiều triệu chứng của cùng một vùng lỗi. Dùng dữ liệu SLI, RUM, synthetic, trace và trạng thái nghiệp vụ để xác định blast radius thực.

### Nâng khi thời gian kéo dài hoặc burn rate tăng

Một lỗi có mức ảnh hưởng ban đầu vừa phải có thể trở nên nghiêm trọng nếu kéo dài. Ví dụ:

- Queue age tiếp tục tăng và dự báo sẽ vượt deadline xử lý đơn hàng.
- Error budget bị tiêu thụ với burn rate cao trong nhiều cửa sổ liên tiếp.
- Dịch vụ không phục hồi sau rollback hoặc failover.
- Workaround chỉ giảm được một phần traffic lỗi.
- Thời gian gián đoạn vượt cam kết với khách hàng hoặc mốc nghiệp vụ.

Thời gian phải được tính từ lúc ảnh hưởng bắt đầu, không chỉ từ lúc người trực nhận notification. Nếu phát hiện muộn, hãy dùng timestamp của dữ liệu hoặc sự kiện để xác định thời gian ảnh hưởng thực tế.

### Nâng khi mức độ không còn phù hợp với nguồn lực cần thiết

Nếu cần nhiều đội, incident commander, truyền thông khách hàng hoặc quyết định sản phẩm để kiểm soát sự cố, severity hiện tại có thể quá thấp. Hãy nâng theo tiêu chí đã thống nhất để kích hoạt đúng quy trình và thẩm quyền.

## 5. Khi nào có thể hạ mức độ?

Hạ severity khi tác động đã giảm đủ ổn định và mức phản ứng cao hơn không còn cần thiết. Việc hạ mức độ không có nghĩa là đóng incident hoặc bỏ theo dõi.

### Điều kiện cần kiểm chứng

- Phạm vi ảnh hưởng đã thu hẹp hoặc không còn người dùng mới bị tác động.
- Hành trình quan trọng đã hoạt động lại theo SLI hoặc kiểm tra đầu cuối.
- Các vùng và phân khúc liên quan đều được kiểm tra; không chỉ một dashboard tổng hợp.
- Tỷ lệ lỗi, độ trễ hoặc burn rate đã duy trì trong vùng chấp nhận được qua thời gian ổn định phù hợp.
- Backlog, giao dịch treo, dữ liệu sai và tác vụ bù đã được xử lý hoặc có owner cùng thời hạn.
- Không còn dấu hiệu sự cố đang lan rộng; phương án dự phòng đã được khôi phục hoặc rủi ro còn lại được chấp nhận.
- Incident commander hoặc người có thẩm quyền đã đồng ý thay đổi mức độ theo chính sách.

### Không hạ chỉ vì một mẫu tốt

Một probe thành công hoặc một phút tỷ lệ lỗi bằng không không chứng minh sự cố đã kết thúc. Dùng thời gian ổn định đủ dài để vượt qua chu kỳ tải, retry, batch và các phụ thuộc liên quan. Khoảng thời gian cần dựa trên loại dịch vụ và nhịp hoạt động, không dùng một con số chung cho tất cả.

Với hệ thống có traffic thấp, cần kết hợp synthetic check hoặc giao dịch kiểm thử để xác nhận khả năng phục vụ. Với pipeline batch, chờ ít nhất một chu kỳ xử lý có ý nghĩa hoặc xác minh lô bị trễ đã hoàn tất.

### Hạ mức độ nhưng tiếp tục quản lý incident

Sau khi giảm thiểu, có thể hạ từ SEV1 xuống SEV2 để giảm nhịp cập nhật và số đội phải tham gia, trong khi vẫn giữ incident mở để xử lý backlog và điều tra nguyên nhân. Chỉ đóng incident khi tiêu chí kết thúc đã được đáp ứng, có ghi nhận tác động và các công việc hậu kiểm được giao.

## 6. Ma trận quyết định theo phạm vi và thời gian

Bảng sau giúp định hướng quyết định; người có thẩm quyền vẫn cần xét loại hành trình, dữ liệu và hậu quả cụ thể.

| Phạm vi hiện tại | Thời gian / xu hướng | Tình huống | Hướng xử lý |
|---|---|---|---|
| Nhỏ, có workaround | Ngắn, đang giảm | Một operation phụ chậm trong vài phút | Giữ mức thấp, theo dõi và giao owner |
| Nhỏ, không có workaround | Kéo dài hoặc tái diễn | Một nhóm khách hàng không thể hoàn tất thao tác quan trọng | Nâng nếu hậu quả tích lũy hoặc deadline bị đe dọa |
| Đáng kể | Mới bắt đầu nhưng lan nhanh | Tỷ lệ giao dịch lỗi tăng ở nhiều region | Nâng ngay theo tiêu chí blast radius; không đợi hết cửa sổ dài |
| Đáng kể | Kéo dài, burn rate cao | SLI tiêu thụ nhanh error budget và chưa có giảm thiểu hiệu quả | Nâng cấp nguồn lực và chuyển cấp |
| Rộng | Đã giảm sau giảm thiểu | Traffic đã chuyển vùng, phần lớn người dùng phục hồi | Có thể hạ một mức sau khi xác minh ổn định và rủi ro còn lại |
| Rộng | Metric tốt nhưng backlog còn lớn | API khỏe nhưng giao dịch cũ chưa xử lý | Chưa đóng incident; giữ mức phù hợp với hậu quả còn lại |
| Rất nhỏ | Không còn tác động, ổn định đủ lâu | Probe và dữ liệu nghiệp vụ xác nhận phục hồi | Hạ mức hoặc resolve theo quy trình; tiếp tục hậu kiểm nếu cần |

Phạm vi lớn không tự động có nghĩa SEV1 nếu tác động rất nhỏ và có workaround an toàn. Phạm vi nhỏ cũng không tự động là mức thấp nếu liên quan tới dữ liệu nhạy cảm hoặc giao dịch quan trọng.

## 7. Quy trình nâng hoặc hạ mức độ

Một quy trình rõ ràng giúp mọi người biết ai quyết định và điều gì cần được ghi lại.

1. **Xác minh tín hiệu:** kiểm tra alert, SLI, synthetic/RUM, log và trace; phân biệt lỗi dịch vụ với lỗi telemetry.
2. **Xác định blast radius:** đo số người dùng, tỷ lệ giao dịch, region, operation, tenant và dependency bị ảnh hưởng.
3. **Đánh giá hậu quả:** xác định hành trình bị chặn, dữ liệu có rủi ro, workaround và thời hạn nghiệp vụ.
4. **Đánh giá thời gian và xu hướng:** thời điểm ảnh hưởng bắt đầu, tốc độ lan rộng, burn rate và khả năng phục hồi.
5. **So với tiêu chí severity:** dùng ma trận đã thống nhất, ghi rõ tiêu chí nào được đáp ứng.
6. **Ra quyết định:** incident commander hoặc người được ủy quyền nâng/hạ mức độ; nếu chưa có incident commander, dùng quy tắc escalation dự phòng.
7. **Cập nhật hệ thống:** incident record, kênh điều phối, ticket, dashboard và routing liên quan.
8. **Thông báo thay đổi:** nêu mức cũ, mức mới, thời điểm, lý do, tác động và hành động tiếp theo.
9. **Đánh giá lại:** đặt thời điểm xem xét tiếp theo hoặc điều kiện kích hoạt nâng/hạ lần nữa.
10. **Lưu timeline:** ghi dữ liệu và người quyết định để phục vụ review sau sự cố.

Không để một thay đổi severity chỉ tồn tại trong cuộc trò chuyện miệng. Các đội khác, người mới tham gia và người trực ca sau cần xem được quyết định mới nhất trong incident record.

## 8. Vai trò và thẩm quyền

| Vai trò | Trách nhiệm trong thay đổi severity |
|---|---|
| Người trực / người phát hiện | Báo tín hiệu, cung cấp dữ liệu phạm vi và đề xuất chuyển cấp khi tiêu chí được đáp ứng |
| Service owner | Xác nhận ảnh hưởng kỹ thuật, hành trình, phụ thuộc và khả năng phục hồi |
| Incident commander | Điều phối, quyết định hoặc xác nhận severity theo chính sách và phân bổ nguồn lực |
| Product/business owner | Đánh giá hậu quả khách hàng, deadline, workaround và mức chấp nhận rủi ro |
| Communications / support lead | Cập nhật thông tin cho khách hàng, bộ phận hỗ trợ và các bên liên quan theo thẩm quyền |
| Security / data owner | Tham gia khi có rủi ro bảo mật, quyền riêng tư hoặc tính toàn vẹn dữ liệu |

Trong tình huống nghiêm trọng, người trực nên có quyền kích hoạt quy trình khẩn cấp theo chính sách ngay cả khi chưa liên hệ được người phê duyệt. Quy trình cần nêu rõ cách chuyển giao quyền quyết định và cách rà soát lại sau đó.

## 9. Kết hợp severity với alert routing

### Alert severity là đầu vào cho routing

Trong hệ thống cảnh báo, label như `severity: page`, `severity: warning` hoặc `severity: info` có thể được dùng để chọn receiver. Ví dụ:

```yaml
route:
  receiver: platform-notifications
  routes:
    - matchers:
        - severity = "page"
      receiver: primary-oncall
      continue: false
    - matchers:
        - severity = "warning"
      receiver: service-team-channel
      continue: false
```

Đây là ví dụ rút gọn; cấu hình thực tế cần khai báo receiver và kiểm tra cú pháp theo phiên bản Alertmanager. Routing alert không tự quyết định incident severity. Incident management có thể tổng hợp nhiều alert và nâng mức incident khi phạm vi hoặc hậu quả thay đổi.

### Dùng rule riêng cho mức độ kéo dài

Với điều kiện cần escalation theo thời gian, có thể tạo rule khác có `for` dài hơn hoặc biểu thức riêng cho trạng thái nghiêm trọng hơn. Ví dụ, một rule warning phát hiện queue age vượt 10 phút; một rule page phát hiện queue age vượt 20 phút và kéo dài đủ lâu. Cần đảm bảo hai rule có label và inhibition phù hợp để không tạo notification dư thừa.

```yaml
groups:
  - name: order-queue-severity
    rules:
      - alert: OrderQueueDelayed
        expr: order_queue_oldest_message_age_seconds > 600
        for: 3m
        labels:
          severity: warning
          service: order-processing
        annotations:
          summary: "Queue đơn hàng chậm hơn 10 phút"

      - alert: OrderQueueCriticallyDelayed
        expr: order_queue_oldest_message_age_seconds > 1200
        for: 2m
        labels:
          severity: page
          service: order-processing
        annotations:
          summary: "Queue đơn hàng chậm hơn 20 phút"
```

Rule thứ hai biểu diễn một điều kiện nghiêm trọng hơn. Nó không thay đổi label của alert thứ nhất; hai rule có thể cùng firing. Có thể dùng inhibition để giảm notification warning khi page cùng service đang firing, nhưng phải bảo đảm cảnh báo warning vẫn có thể được xem trong giao diện và không che mất một tình huống độc lập.

### Không dùng label động để giả lập severity thay đổi

Trong Prometheus, alert instance được nhận diện bằng tập labels. Nếu thay đổi `severity` từ warning sang page, fingerprint cũng thay đổi; alert warning có thể kết thúc và alert page mới xuất hiện. Điều này có thể phù hợp khi dùng hai rule riêng, nhưng không phải là cập nhật incident severity có trạng thái liên tục.

Với incident đang mở, hãy cập nhật severity trong hệ thống quản lý incident và gửi thông báo chuyển cấp. Duy trì alert rule ổn định để đo triệu chứng; để quy trình incident quản lý quyết định severity tổng thể dựa trên nhiều nguồn bằng chứng.

## 10. Ví dụ thực tế: checkout lan từ một vùng ra nhiều vùng

Giả sử dịch vụ checkout ban đầu có tỷ lệ lỗi 5xx tăng ở một vùng:

**Giai đoạn 1 — phạm vi nhỏ:**

- Chỉ một vùng có 7% request lỗi; các vùng khác bình thường.
- Một phần nhỏ khách hàng bị ảnh hưởng; có thể chuyển traffic sang vùng khỏe.
- Đội Commerce On-call điều tra và theo dõi SLI theo vùng.
- Mức ban đầu có thể là SEV3 hoặc mức tương đương theo chính sách nội bộ.

**Giai đoạn 2 — phạm vi mở rộng:**

- Tỷ lệ lỗi tăng ở ba vùng; tổng tỷ lệ checkout thành công giảm rõ.
- Workaround chuyển traffic không còn đủ năng lực.
- Error budget bị tiêu thụ nhanh và người dùng không thể hoàn tất giao dịch.
- Incident commander nâng lên SEV2, gọi thêm đội payment và platform, cập nhật stakeholder.

**Giai đoạn 3 — tác động nghiêm trọng:**

- Tất cả vùng đều bị ảnh hưởng; giao dịch thanh toán có trạng thái không nhất quán.
- Có nguy cơ tạo đơn trùng hoặc cần đối soát thủ công.
- Incident được nâng lên SEV1 theo tiêu chí tác động dữ liệu và phạm vi.
- Ưu tiên giảm thiểu, ngăn giao dịch mới tạo sai trạng thái, huy động chuyên gia dữ liệu và cập nhật truyền thông.

**Giai đoạn 4 — giảm thiểu và hạ cấp:**

- Lỗi mới đã giảm sau khi rollback và chuyển traffic.
- Synthetic check và RUM xác nhận các vùng chính đã hoạt động.
- Tuy nhiên, vẫn còn giao dịch cần đối soát và backlog chưa xử lý xong.
- Incident commander có thể hạ từ SEV1 xuống SEV2 khi rủi ro tức thời đã được kiểm soát, nhưng vẫn giữ incident mở và giao owner xử lý dữ liệu tồn đọng.

**Giai đoạn 5 — kết thúc:**

- SLI ổn định qua khoảng theo dõi phù hợp; backlog và giao dịch sai đã được xử lý.
- Không còn người dùng mới bị ảnh hưởng; dự phòng đã được khôi phục.
- Incident được hạ tiếp hoặc đóng theo tiêu chí đã thống nhất; các action item hậu kiểm vẫn được theo dõi riêng.

Ví dụ cho thấy mức độ có thể tăng nhanh khi phạm vi và hậu quả thay đổi, nhưng chỉ nên giảm sau khi đã xác minh cả chất lượng dịch vụ lẫn công việc tồn đọng.

## 11. Ghi nhận thay đổi severity

Mỗi lần nâng hoặc hạ mức độ nên có một bản ghi ngắn trong incident timeline.

| Trường | Nội dung cần ghi |
|---|---|
| Incident ID | Định danh sự cố |
| Mức cũ và mức mới | Ví dụ SEV3 → SEV2 |
| Thời điểm | Timestamp có múi giờ hoặc UTC |
| Người quyết định | Incident commander hoặc người được ủy quyền |
| Lý do | Phạm vi, hậu quả, thời gian, xu hướng hoặc khả năng phục hồi |
| Bằng chứng | Dashboard, SLI, RUM, synthetic, trace hoặc dữ liệu nghiệp vụ |
| Tác động mới | Người dùng, vùng, giao dịch hoặc dữ liệu bị ảnh hưởng |
| Hành động tiếp theo | Đội được huy động, workaround, truyền thông và thời điểm đánh giá lại |

Ví dụ nội dung cập nhật:

```text
10:24 UTC — Severity changed SEV3 -> SEV2
Decision owner: Incident Commander
Reason: checkout failures expanded from one region to three regions;
valid transaction success fell below the service objective for 12 minutes.
Evidence: regional SLI dashboard and synthetic checks.
Action: engage Payment and Platform on-call; reassess scope in 10 minutes.
```

Khi hạ cấp, ghi rõ điều kiện phục hồi nào đã được xác minh và rủi ro nào còn tồn tại. Không dùng lý do mơ hồ như “mọi thứ có vẻ ổn”.

## 12. Những sai lầm thường gặp

- **Chỉ dựa vào thời gian:** sự cố nghiêm trọng cần nâng ngay khi xuất hiện, dù mới kéo dài một phút.
- **Chỉ dựa vào phần trăm lỗi:** bỏ qua số người dùng, loại giao dịch, dữ liệu sai và workaround.
- **Đếm alert thay cho blast radius:** nhiều alert có thể cùng một nguyên nhân; một alert có thể ảnh hưởng diện rộng.
- **Hạ cấp khi một metric vừa bình thường:** bỏ qua backlog, dữ liệu tồn đọng, phụ thuộc và các vùng chưa xác minh.
- **Đánh đồng severity với priority:** ticket có deadline gấp không nhất thiết làm incident nghiêm trọng hơn.
- **Dùng một severity cho cả alert và incident:** làm routing và báo cáo khó hiểu khi nhiều alert cùng đóng góp vào một incident.
- **Đổi label severity tùy tiện:** tạo fingerprint mới và có thể gây firing/resolved không mong muốn.
- **Không có người chịu trách nhiệm quyết định:** các đội gửi thông tin trái ngược hoặc chờ nhau trong lúc tác động tăng.
- **Không ghi lại lý do:** ca trực sau không biết vì sao mức độ đã thay đổi.
- **Đóng incident ngay khi alert resolve:** bỏ sót giao dịch treo, dữ liệu sai hoặc hậu quả chưa được xử lý.

## 13. Bài tập thực hành

Chọn một dịch vụ có hành trình quan trọng, ví dụ checkout, đăng nhập hoặc đồng bộ dữ liệu. Dùng tình huống giả định sau: lỗi ban đầu ảnh hưởng 3% request ở một vùng trong 4 phút; sau đó lan ra ba vùng, ảnh hưởng 25% giao dịch và kéo dài 15 phút; cuối cùng traffic được chuyển hướng nhưng backlog còn tồn đọng.

1. Xác định severity ban đầu và liệt kê bằng chứng hỗ trợ.
2. Nêu điều kiện cụ thể khiến bạn nâng severity khi phạm vi mở rộng.
3. Xác định tình huống nào yêu cầu nâng ngay mà không chờ đủ thời gian.
4. Mô tả ai có thẩm quyền thay đổi mức độ và đội nào cần được gọi.
5. Sau khi traffic phục hồi, liệt kê những kiểm tra cần hoàn tất trước khi hạ severity.
6. Viết hai bản cập nhật incident timeline: một lần nâng và một lần hạ cấp, có timestamp, lý do, bằng chứng và hành động.
7. Đề xuất cách cấu hình alert routing cho warning/page và cách tránh notification trùng khi rule nghiêm trọng hơn cùng firing.

Nhờ một người khác đóng vai incident commander đọc các bằng chứng và đưa ra quyết định độc lập. Nếu hai người chọn mức khác nhau, hãy làm rõ tiêu chí, mẫu số, phạm vi và thẩm quyền trong chính sách severity.

## Mẫu chính sách nâng/hạ mức độ

Mẫu YAML sau là tài liệu tham khảo để nhóm thống nhất tiêu chí. Các ngưỡng và thời gian phải được hiệu chỉnh theo dịch vụ, SLO và chính sách sự cố thực tế; đây không phải schema bắt buộc của một công cụ cụ thể.

```yaml
severity_policy:
  service: checkout
  owner_team: commerce

  levels:
    SEV1:
      triggers:
        - critical_journey_unavailable_wide_scope
        - confirmed_data_integrity_risk
        - security_or_privacy_emergency
      response:
        - incident_commander
        - service_oncall
        - platform_oncall
        - business_communications

    SEV2:
      triggers:
        - significant_user_impact
        - rapid_slo_error_budget_burn
        - workaround_unavailable_or_failing
      response:
        - service_oncall
        - service_owner

    SEV3:
      triggers:
        - limited_scope_with_workaround
        - secondary_journey_degraded
      response:
        - assigned_service_owner

  escalation:
    immediate_if:
      - impact_scope_expands_to_multiple_regions
      - data_integrity_risk_confirmed
      - critical_journey_stops
    reassess_when:
      - impact_duration_exceeds_service_threshold
      - slo_burn_rate_increases
      - mitigation_fails

  downgrade:
    require:
      - user_impact_contained
      - critical_sli_stable_for_defined_window
      - synthetic_checks_pass
      - backlog_and_data_reconciliation_have_owners
      - incident_commander_approval

  record:
    fields:
      - previous_severity
      - new_severity
      - changed_at
      - decision_owner
      - reason
      - evidence_links
      - remaining_risks
      - next_review_at
```

Khi áp dụng, hãy thay các điều kiện ví dụ bằng tiêu chí định lượng hoặc định tính đã được tổ chức phê duyệt. Gắn dashboard và runbook cho từng dịch vụ, đồng thời kiểm tra rằng quy trình chuyển cấp hoạt động ngoài giờ và khi người có thẩm quyền đầu tiên không phản hồi.

Nâng hoặc hạ severity là một quyết định vận hành dựa trên bằng chứng mới. Khi phạm vi mở rộng, hậu quả tăng hoặc thời gian kéo dài làm rủi ro vượt mức chấp nhận, hãy chuyển cấp đủ sớm để huy động nguồn lực. Khi tác động đã được giới hạn và phục hồi ổn định được xác minh, có thể hạ mức phản ứng trong khi tiếp tục xử lý phần việc còn lại. Ghi lại lý do và người quyết định giúp các ca trực phối hợp nhất quán và giúp tổ chức cải thiện chính sách sau mỗi sự cố.
