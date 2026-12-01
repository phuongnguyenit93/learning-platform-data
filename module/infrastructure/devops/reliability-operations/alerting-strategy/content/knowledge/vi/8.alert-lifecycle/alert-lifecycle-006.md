# Phân biệt xác nhận đã nhận với xử lý xong sự cố

Trong **DEVOPS_ALERTING_STRATEGY**, một cảnh báo chỉ có ích khi thông tin tới đúng người, người đó xác nhận trách nhiệm và sự cố được xử lý đến khi có bằng chứng phục hồi. Hai hành động thường bị nhầm lẫn là **xác nhận đã nhận (acknowledge/ACK)** và **xử lý xong sự cố (resolve/close)**. ACK cho biết một người đã tiếp nhận cảnh báo và chịu trách nhiệm điều phối bước tiếp theo. Resolve cho biết điều kiện gây cảnh báo đã hết hoặc sự cố đã được khắc phục và xác minh theo tiêu chí đã thống nhất.

ACK không chứng minh dịch vụ đã khỏe. Người trực có thể ACK ngay khi vừa đọc page, trong khi lỗi vẫn đang ảnh hưởng người dùng và cần nhiều bước để giảm thiểu. Ngược lại, một alert có thể tự chuyển sang resolved khi metric trở lại bình thường, nhưng incident vẫn cần được xác minh, ghi nhận tác động và đóng theo quy trình quản lý sự cố.

## 1. Phân biệt alert, notification và incident

Trước khi thiết kế ACK và resolve, cần phân biệt ba đối tượng:

| Đối tượng | Vai trò | Ví dụ |
|---|---|---|
| Alert | Biểu diễn một điều kiện giám sát đang đúng hoặc vừa được xác nhận | Tỷ lệ lỗi checkout vượt ngưỡng SLO |
| Notification/page | Thông báo alert tới người hoặc hệ thống nhận | Pager gửi page tới đội Commerce On-call |
| Incident | Hồ sơ điều phối việc ứng phó một sự cố có ảnh hưởng | Incident thanh toán lỗi trên production, có người chỉ huy, timeline và hành động giảm thiểu |

Một incident có thể liên quan tới nhiều alert, và một alert có thể tạo ra nhiều notification theo chính sách nhắc lại hoặc escalation. Vì vậy, số notification, số alert và số incident không nhất thiết bằng nhau.

Alerting engine đánh giá điều kiện và phát trạng thái alert. Alert manager hoặc nền tảng on-call tiếp nhận, grouping, routing và gửi notification. Hành động ACK thường được thực hiện ở nền tảng on-call hoặc incident management có hỗ trợ theo dõi người nhận và trạng thái tiếp nhận. Ví dụ, Prometheus Alertmanager tập trung xử lý nhóm và định tuyến notification; quy trình ACK của con người thường do hệ thống nhận page hoặc công cụ quản lý incident đảm nhiệm.

## 2. ACK nghĩa là gì?

ACK là thao tác xác nhận rằng người nhận đã nhìn thấy cảnh báo, hiểu rằng cần phản ứng và nhận trách nhiệm cho bước xử lý tiếp theo. Một ACK tốt cần lưu được:

- Người xác nhận (actor) hoặc đội nhận trách nhiệm.
- Thời điểm xác nhận và alert/incident được xác nhận.
- Ghi chú ngắn về tình trạng ban đầu hoặc hành động tiếp theo nếu có.
- Chủ sở hữu tiếp theo nếu người ACK chỉ tiếp nhận rồi chuyển giao.
- Trạng thái escalation sau khi ACK, theo chính sách trực.

ACK thường có các tác dụng vận hành như dừng bộ đếm escalation tới người trực kế tiếp, đánh dấu notification đã được tiếp nhận hoặc chuyển trách nhiệm từ hàng đợi sang một cá nhân. Hành vi cụ thể phụ thuộc nền tảng và cấu hình. Cần ghi rõ ACK dừng loại nhắc lại nào, có dừng escalation không và ai vẫn phải được thông báo khi sự cố tiếp tục nghiêm trọng.

ACK **không có nghĩa**:

- Điều kiện alert đã hết đúng.
- Dịch vụ đã phục hồi hoặc người dùng đã hết bị ảnh hưởng.
- Nguyên nhân gốc đã được tìm ra.
- Incident đã được resolve hoặc close.
- Người ACK đã hoàn thành mọi công việc khắc phục.

Ví dụ: lúc 02:10, người trực nhận page do tỷ lệ thanh toán lỗi tăng. Họ ACK lúc 02:12, xác nhận sẽ điều tra và kiểm tra dashboard. Tỷ lệ lỗi vẫn ở mức cao tới 02:25. Trong khoảng thời gian này, ACK đã hoàn thành mục tiêu xác nhận trách nhiệm, nhưng sự cố vẫn đang diễn ra và cần cập nhật tiến độ, giảm thiểu hoặc escalation kỹ thuật nếu cần.

## 3. Resolve và close nghĩa là gì?

Hai khái niệm này cũng nên được phân biệt:

- **Alert resolved:** biểu thức cảnh báo không còn thỏa điều kiện, hoặc hệ thống giám sát phát trạng thái kết thúc theo logic đã cấu hình. Với alert có `keep_firing_for`, trạng thái có thể còn firing thêm một khoảng sau khi metric phục hồi.
- **Incident resolved:** đội ứng phó xác nhận tác động đã chấm dứt và các điều kiện phục hồi của incident đã đạt. Có thể vẫn cần theo dõi để chắc chắn lỗi không tái diễn.
- **Incident closed:** hồ sơ incident được đóng sau khi hoàn tất các bước bắt buộc như xác nhận chủ sở hữu, ghi timeline, lưu kết quả xử lý và tạo follow-up cần thiết.

Không tự động đồng nhất ba mốc này. Một alert có thể resolved vì metric biến mất hoặc query trả về rỗng; đó không phải bằng chứng dịch vụ khỏe. Một alert cũng có thể hết firing sau khi traffic giảm về 0, trong khi người dùng vẫn không thể truy cập. Cần phân biệt phục hồi thật với no-data, lỗi scrape hoặc mất instrumentation.

Với sự cố kéo dài, alert có thể resolved nhưng incident vẫn ở trạng thái monitoring hoặc investigating. Ví dụ, lỗi đã được giảm thiểu bằng cách rollback nhưng đội trực còn cần theo dõi độ ổn định và kiểm tra backlog trước khi đóng incident.

## 4. Mô hình trạng thái cho vòng đời ứng phó

Một workflow tham khảo cho incident có thể gồm:

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| Triggered / Open | Incident được tạo từ alert hoặc báo cáo sự cố | Có người nhận page hoặc đội điều phối tiếp nhận |
| Acknowledged | Người trực xác nhận trách nhiệm | Bắt đầu triage và cập nhật hành động |
| Investigating | Đang xác định phạm vi, triệu chứng và nguyên nhân có khả năng | Có biện pháp giảm thiểu hoặc cần hỗ trợ thêm |
| Mitigating | Đang thực hiện hành động giảm ảnh hưởng | Dịch vụ và trải nghiệm người dùng được xác minh phục hồi |
| Monitoring | Đã giảm thiểu hoặc khôi phục, đang theo dõi để xác nhận ổn định | Đạt tiêu chí ổn định và hoàn tất ghi nhận |
| Resolved | Ảnh hưởng đã chấm dứt theo tiêu chí phục hồi | Hoàn tất bước đóng hồ sơ |
| Closed | Incident được đóng sau kiểm tra cuối | Chỉ mở lại hoặc tạo incident mới nếu sự cố tái diễn theo chính sách |

Tên trạng thái có thể khác nhau giữa các công cụ. Điều quan trọng là tổ chức định nghĩa rõ ý nghĩa, người có quyền chuyển trạng thái và bằng chứng cần có cho từng chuyển tiếp.

```mermaid
stateDiagram-v2
    [*] --> Triggered
    Triggered --> Acknowledged: Người trực nhận trách nhiệm
    Triggered --> Escalated: Quá hạn ACK
    Escalated --> Acknowledged: Người nhận mới ACK
    Acknowledged --> Investigating
    Investigating --> Mitigating
    Mitigating --> Monitoring: Đã giảm thiểu, cần xác minh
    Monitoring --> Mitigating: Tái phát hoặc chưa ổn định
    Monitoring --> Resolved: Đạt tiêu chí phục hồi
    Resolved --> Closed: Hoàn tất ghi nhận
```

Sơ đồ là quy trình incident tham khảo, không phải state machine bắt buộc của mọi alerting platform. Alert rule vẫn có vòng đời riêng như pending, firing và resolved.

## 5. Thiết kế thời hạn ACK và escalation

Mỗi mức độ cảnh báo cần có mục tiêu phản hồi và đường escalation rõ ràng. Thời hạn phải dựa trên mức ảnh hưởng, thời gian chịu đựng của nghiệp vụ và chính sách trực.

Ví dụ minh họa:

| Mức độ | Mục tiêu ACK tham khảo | Nếu chưa ACK | Ghi chú |
|---|---:|---|---|
| P1 – Khẩn cấp | 5 phút | Page lại, gọi người trực dự phòng hoặc incident commander theo lịch | Sự cố diện rộng, mất chức năng cốt lõi hoặc nguy cơ dữ liệu |
| P2 – Cao | 15 phút | Chuyển tới đội/ca trực kế tiếp theo quy trình | Ảnh hưởng có giới hạn nhưng cần phản ứng trong ca trực |
| P3 – Bình thường | Theo giờ làm việc hoặc SLA ticket | Nhắc trong queue và giao owner | Không mặc định page ngoài giờ |

Các thời hạn trên chỉ là ví dụ để thiết kế. Mỗi tổ chức cần điều chỉnh theo staffing, múi giờ, năng lực hỗ trợ và cam kết với người dùng.

Quy trình escalation cần quy định:

1. Bắt đầu tính thời gian từ lúc nào: notification được gửi, được giao tới thiết bị hay được nền tảng xác nhận đã nhận?
2. Thế nào được tính là ACK hợp lệ: bấm xác nhận, phản hồi qua điện thoại hay nhận trách nhiệm trong incident tool?
3. Nếu người nhận ACK nhưng không có tiến triển, ai được gọi hỗ trợ và sau bao lâu?
4. Khi chuyển người phụ trách, trách nhiệm có được chuyển giao tường minh và có người nhận mới xác nhận không?
5. Nếu kênh page lỗi hoặc không có phản hồi, có fallback như cuộc gọi, SMS, bridge hoặc người điều phối không?

ACK chỉ dừng escalation theo quy tắc đã công bố. Với P1, có thể vẫn tiếp tục thông báo tới incident commander hoặc đội phụ trách khác dù primary on-call đã ACK. Tránh cấu hình một ACK cá nhân làm im lặng mọi kênh hỗ trợ khi sự cố cần nhiều đội phối hợp.

## 6. Quy trình xử lý từ lúc page tới khi đóng incident

Một quy trình thực tế có thể tổ chức theo các bước sau:

1. **Phát hiện:** alert firing dựa trên triệu chứng hoặc burn rate SLO; hệ thống tạo incident nếu mức độ yêu cầu.
2. **Thông báo:** route gửi page tới lịch trực của đội sở hữu dịch vụ, kèm severity, dashboard và runbook.
3. **ACK:** người trực xác nhận tiếp nhận trong thời hạn; nền tảng lưu actor và timestamp, sau đó áp dụng chính sách escalation.
4. **Triage:** người trực xác định phạm vi người dùng bị ảnh hưởng, dịch vụ liên quan, thời điểm bắt đầu và mức độ nghiêm trọng.
5. **Điều phối:** chỉ định incident commander hoặc người điều phối khi cần nhiều đội; ghi lại owner và nhiệm vụ cụ thể.
6. **Giảm thiểu:** rollback, chuyển traffic, tắt tính năng, phục hồi dependency hoặc áp dụng hành động an toàn theo runbook.
7. **Xác minh:** kiểm tra SLI/SLO, giao dịch thật hoặc synthetic check, backlog và phản hồi người dùng để xác nhận tác động đã chấm dứt.
8. **Resolve và close:** đánh dấu resolved khi đạt tiêu chí phục hồi; đóng incident sau khi ghi nhận timeline, tác động và follow-up.

Không chờ tìm ra nguyên nhân gốc mới giảm thiểu sự cố. Trong nhiều trường hợp, rollback hoặc chuyển traffic có thể khôi phục dịch vụ trước khi biết chính xác nguyên nhân. Việc điều tra nguyên nhân gốc và phân tích sau sự cố có thể tiếp tục sau khi người dùng đã được bảo vệ.

## 7. Ví dụ timeline: ACK sớm nhưng sự cố vẫn đang diễn ra

Giả sử dịch vụ checkout có cảnh báo P1 do burn rate SLO tăng nhanh:

| Thời điểm | Sự kiện | Trạng thái phù hợp |
|---|---|---|
| 02:10 | Alert firing, page gửi tới primary on-call | Incident Triggered |
| 02:12 | Kỹ sư trực xác nhận nhận page và ghi “đang kiểm tra dashboard” | Acknowledged |
| 02:15 | Xác nhận nhiều giao dịch thanh toán timeout; gọi đội payment hỗ trợ | Investigating |
| 02:19 | Rollback bản phát hành gần nhất | Mitigating |
| 02:25 | Tỷ lệ lỗi giảm, giao dịch thử nghiệm thành công; backlog vẫn đang xử lý | Monitoring |
| 02:40 | Backlog về mức bình thường, SLI ổn định qua cửa sổ xác minh | Resolved |
| 03:00 | Timeline và follow-up đã ghi; incident commander đóng hồ sơ | Closed |

Ở 02:12, ACK là đúng vì đã có người nhận trách nhiệm. Nếu dashboard vẫn đỏ, không được đánh dấu resolved ở thời điểm đó. Nếu alert tự resolve ở 02:25 nhưng backlog còn tồn đọng, incident vẫn nên ở Monitoring cho tới khi xác minh tác động nghiệp vụ đã hết.

## 8. Thiết kế nội dung ACK và cập nhật tiến độ

Một ACK không cần là báo cáo dài, nhưng nên giúp người khác hiểu ai đang phụ trách và bước tiếp theo là gì. Ví dụ:

```text
ACK
Incident: INC-2048
Owner: commerce-oncall/alex
Acknowledged at: 02:12 UTC
Status: Investigating
Initial impact: Checkout requests timing out in ap-southeast
Next action: Compare error rate by release and inspect payment dependency
Next update: 02:20 UTC
```

Các bản cập nhật tiếp theo nên nêu:

- Điều đã xác minh và điều vẫn còn giả thuyết.
- Phạm vi người dùng hoặc giao dịch bị ảnh hưởng.
- Hành động đang thực hiện, người phụ trách và kết quả quan sát.
- Trở ngại hoặc hỗ trợ cần từ đội khác.
- Thời điểm cập nhật tiếp theo.

Tránh cập nhật “đang xử lý” lặp lại mà không nêu hành động hoặc kết quả. Với sự cố P1, nên đặt nhịp cập nhật cố định để incident commander và các đội liên quan có cùng bức tranh.

## 9. Đồng bộ trạng thái alert với incident

Khi tích hợp alerting platform và incident management, cần xác định rõ quy tắc đồng bộ:

| Sự kiện nguồn | Hành động đích gợi ý | Lưu ý |
|---|---|---|
| Alert firing lần đầu | Tạo hoặc cập nhật incident | Group theo service, alert fingerprint hoặc incident key để tránh tạo nhiều incident trùng |
| Người trực ACK notification | Đánh dấu notification/incident acknowledged và gán owner | Không đổi alert condition thành resolved |
| Alert tiếp tục firing sau ACK | Giữ incident mở, cập nhật tín hiệu và tiến độ | Không tạo incident mới cho cùng fingerprint nếu vẫn cùng sự cố |
| Alert resolved | Đánh dấu alert đã kết thúc; chuyển incident sang Monitoring nếu phù hợp | Cần xác minh no-data không bị hiểu nhầm là phục hồi |
| Incident đạt tiêu chí phục hồi | Đánh dấu incident resolved | Có thể cần nhiều alert cùng resolved và SLI ổn định |
| Incident đóng | Lưu kết quả và follow-up | Không nhất thiết xóa lịch sử alert hoặc notification |

Đừng dùng ACK như một tín hiệu để xóa alert khỏi hệ thống giám sát. Nếu nền tảng on-call có tính năng suppress hoặc snooze sau ACK, phải hiểu rõ phạm vi và thời hạn của nó. Metric và alert vẫn cần được đánh giá để phát hiện tình trạng xấu kéo dài, tái phát hoặc mức độ nghiêm trọng tăng lên.

## 10. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Coi ACK là resolve | Sự cố bị đóng khi người dùng vẫn bị ảnh hưởng | Tách trường acknowledged, alert state và incident state |
| ACK không lưu actor hoặc timestamp | Không biết ai nhận trách nhiệm và khi nào | Ghi actor, thời điểm, incident ID và ghi chú |
| ACK dừng mọi escalation | Đội hỗ trợ cần thiết không được gọi khi sự cố kéo dài | Phân biệt primary ACK với escalation theo mức độ/tiến độ |
| Không có timeout ACK | Page có thể nằm im khi người nhận không phản hồi | Đặt deadline và đường escalation có fallback |
| Alert resolved tự động đóng incident | Bỏ sót backlog, tác động còn tồn tại hoặc telemetry mất | Yêu cầu tiêu chí phục hồi và bước xác minh trước khi close |
| Không gửi resolved notification | Người nhận không biết cảnh báo đã kết thúc | Cấu hình và kiểm thử thông báo kết thúc nếu phù hợp |
| Một sự cố tạo nhiều incident trùng | Chia nhỏ điều phối và làm nhiễu timeline | Group/deduplicate bằng fingerprint và khóa incident ổn định |
| Không cập nhật tiến độ sau ACK | Người liên quan không biết tình trạng hoặc cần hỗ trợ gì | Thiết lập nhịp cập nhật và vai trò incident commander |

## 11. Kiểm thử quy trình ACK và resolve

Trước khi đưa tích hợp vào trực production, hãy diễn tập các tình huống sau:

- [ ] Page được gửi đúng đội và đúng người theo lịch trực.
- [ ] ACK ghi nhận đúng actor, timestamp và incident/alert liên quan.
- [ ] ACK dừng đúng bộ đếm escalation được quy định.
- [ ] Không ACK trong thời hạn sẽ chuyển tới người trực dự phòng hoặc escalation target.
- [ ] ACK không làm alert đang firing biến mất khỏi dashboard hoặc ngừng đánh giá metric.
- [ ] Alert tiếp tục firing sau ACK vẫn cập nhật incident hiện tại, không tạo incident trùng.
- [ ] Alert resolved chỉ đánh dấu điều kiện giám sát kết thúc; incident chưa tự close nếu chưa xác minh phục hồi.
- [ ] No-data, scrape failure và query error không bị gửi như thông báo dịch vụ đã phục hồi.
- [ ] Resolved notification được gửi tới đúng người nhận nếu chính sách yêu cầu.
- [ ] Chuyển giao owner có xác nhận của người nhận mới và lưu lại lịch sử.
- [ ] Incident chỉ được close sau khi ghi nhận tác động, timeline và follow-up bắt buộc.

Nên kiểm thử cả đường truyền lỗi: notification provider không khả dụng, điện thoại không nhận page, webhook timeout hoặc người ACK mất kết nối trước khi hệ thống ghi nhận. Có phương án fallback và kiểm tra định kỳ để không phụ thuộc vào một kênh duy nhất.

## 12. Đo hiệu quả của quy trình

Theo dõi các chỉ số sau để đánh giá chất lượng ACK và xử lý sự cố:

- **Time to acknowledge (TTA):** thời gian từ lúc page được gửi hoặc phát hành tới lúc có ACK hợp lệ. Cần thống nhất mốc bắt đầu và cách tính percentile.
- **Tỷ lệ ACK đúng hạn:** phần trăm page được xác nhận trước deadline theo severity.
- **Escalation rate:** tỷ lệ page phải chuyển cấp do không ACK hoặc không có tiến triển.
- **Time to mitigate:** thời gian từ lúc phát hiện tới khi hành động giảm ảnh hưởng có hiệu quả.
- **Time to restore/resolve:** thời gian tới khi dịch vụ và trải nghiệm người dùng đạt tiêu chí phục hồi.
- **Time to close:** thời gian tới khi incident hoàn tất ghi nhận và được đóng.
- **Reopen rate:** tỷ lệ incident phải mở lại vì sự cố tái diễn hoặc xác minh phục hồi chưa đầy đủ.

Không dùng TTA thấp làm đại diện duy nhất cho hiệu quả ứng phó. Một đội có thể ACK rất nhanh nhưng mất nhiều thời gian mới giảm thiểu được sự cố. Cần xem TTA cùng time to mitigate, time to restore, mức ảnh hưởng và tỷ lệ incident mở lại.

## 13. Checklist thiết kế chính sách ACK và resolve

Trước khi áp dụng cho một dịch vụ, hãy xác nhận:

- [ ] Alert, notification và incident được định nghĩa riêng.
- [ ] ACK có nghĩa là nhận trách nhiệm, không phải xác nhận phục hồi.
- [ ] Mỗi severity có deadline ACK và đường escalation cụ thể.
- [ ] Hệ thống lưu actor, timestamp, ghi chú và lịch sử chuyển owner.
- [ ] Quy định rõ ACK ảnh hưởng tới repeat notification và escalation nào.
- [ ] Alert condition tiếp tục được đánh giá sau ACK.
- [ ] Tiêu chí alert resolved và incident resolved/closed được viết rõ.
- [ ] No-data và lỗi telemetry được phân biệt với trạng thái tốt.
- [ ] Có bước xác minh SLI, giao dịch hoặc hành vi người dùng trước khi resolve incident.
- [ ] Có kiểm thử page, ACK, escalation, resolved notification và close.
- [ ] Dashboard theo dõi TTA, escalation, time to mitigate, restore và reopen rate.

Một quy trình đáng tin cậy ghi nhận chính xác hai mốc khác nhau: **đã có người nhận trách nhiệm** và **sự cố đã được khắc phục, xác minh**. Khi ACK không bị nhầm với resolve, đội trực biết ai đang xử lý, escalation vẫn hoạt động khi cần và incident chỉ được đóng khi có bằng chứng dịch vụ đã phục hồi.
