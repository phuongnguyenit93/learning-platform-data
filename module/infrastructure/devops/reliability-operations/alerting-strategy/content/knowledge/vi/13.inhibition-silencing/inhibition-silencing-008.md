# Phát hiện quy tắc tạm tắt quá rộng hoặc không còn phù hợp

Silence giúp đội vận hành chủ động ngừng gửi thông báo cho một tập cảnh báo trong một khoảng thời gian, chẳng hạn khi bảo trì đã được lên lịch hoặc khi một sự cố đang được xử lý và thông báo lặp không còn hữu ích. Nhưng một silence có matcher quá rộng có thể che mất những cảnh báo độc lập. Một silence được tạo cho đợt bảo trì hôm qua nhưng không có thời hạn phù hợp có thể tiếp tục chặn thông báo hôm nay. Khi đó, hệ thống vẫn có thể đánh giá alert và giữ trạng thái firing, nhưng người trực không nhận được notification cần thiết.

Quản lý silence không chỉ là tạo một bộ lọc rồi quên đi. Cần xác định đúng phạm vi, lý do, owner, thời hạn và điều kiện kết thúc; đồng thời thường xuyên kiểm tra silence nào đang hoạt động, đang khớp với những alert nào và còn phù hợp với tình trạng hiện tại hay không.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích silence ảnh hưởng tới notification như thế nào và phân biệt silence với inhibition.
- Nhận biết matcher quá rộng, regex không giới hạn, thiếu nhãn phạm vi hoặc thời hạn không phù hợp.
- Xem xét các alert thực tế đang bị silence khớp trước khi áp dụng.
- Thiết kế silence có owner, lý do, thời điểm bắt đầu/kết thúc và liên kết thay đổi.
- Phát hiện silence cũ, không còn cần thiết hoặc che khuất lỗi độc lập.
- Thiết lập quy trình rà soát, hết hạn và kiểm thử silence an toàn.

## 1. Silence làm gì và không làm gì?

Trong Alertmanager, một silence là tập matcher cùng khoảng thời gian hiệu lực. Khi alert có labels khớp với tất cả matcher của silence đang hoạt động, Alertmanager không gửi notification cho alert đó trong thời gian silence còn hiệu lực.

Silence thường được dùng để:

- Tạm ngừng notification trong một cửa sổ bảo trì đã được phê duyệt.
- Tránh nhận thông báo lặp cho một sự cố đã được xác nhận và đang có người xử lý.
- Tạm bỏ qua một cảnh báo đã biết là không hành động được trong một khoảng thời gian ngắn, trong khi đội đang sửa rule hoặc instrumentation.

Silence không dừng việc Prometheus đánh giá rule, không xóa alert instance và không tự sửa dịch vụ. Alert vẫn có thể ở trạng thái pending hoặc firing; chỉ đường gửi notification bị chặn theo matcher và thời gian đã cấu hình. Khi silence hết hạn, alert vẫn đang firing có thể lại được gửi theo notification pipeline.

Vì vậy, silence không phải bằng chứng rằng dịch vụ đã phục hồi. Không dùng việc tạo silence để thay thế xử lý incident, sửa ngưỡng, cập nhật runbook hoặc xác nhận SLO.

## 2. Phân biệt silence, inhibition và grouping

Ba cơ chế có thể cùng xuất hiện trong Alertmanager nhưng có mục đích khác nhau:

| Cơ chế | Điều kiện áp dụng | Tác dụng | Ví dụ |
|---|---|---|---|
| Silence | Một tập matcher và khoảng thời gian cụ thể | Chặn notification của alert khớp trong thời gian silence | Tạm ngừng cảnh báo checkout trong cửa sổ bảo trì đã lên lịch |
| Inhibition | Alert nguồn và alert đích khớp matcher, cùng các nhãn `equal` | Chặn notification của triệu chứng phụ khi alert nguồn đang tồn tại | NodeUnavailable chặn PodNotReady trên cùng node |
| Grouping | Các nhãn trong `group_by` giống nhau trên route | Gửi nhiều alert instance trong cùng notification group | Gom nhiều pod cùng service và cluster vào một thông báo |

Silence thường là quyết định có thời hạn do người vận hành hoặc quy trình tự động tạo. Inhibition mô tả quan hệ giữa alert nguồn và alert phụ. Grouping chỉ đóng gói notification; nó không chặn alert.

Không nên tạo silence rộng để thay thế inhibition. Nếu một cảnh báo phụ luôn là hệ quả của một alert nguồn trong cùng failure domain, inhibition có thể biểu diễn quan hệ đó rõ hơn. Nếu chỉ cần tạm ngừng thông báo trong một đợt bảo trì cụ thể, silence có thời hạn thường phù hợp hơn.

## 3. Dấu hiệu một silence quá rộng

Một silence có nguy cơ che khuất cảnh báo độc lập khi phạm vi matcher lớn hơn phạm vi công việc hoặc sự cố đã được phê duyệt.

Các dấu hiệu thường gặp:

- Chỉ match `severity="page"` hoặc `environment="production"`, khiến nhiều dịch vụ không liên quan cùng bị chặn.
- Chỉ match `alertname` chung như `HighErrorRatio` trong khi nhiều service cùng dùng tên đó.
- Dùng regex rộng như `service=~".*"`, `region=~".+"` hoặc matcher phủ gần như mọi giá trị.
- Không có matcher `service`, `cluster` hoặc `region` dù công việc chỉ liên quan một dịch vụ hay một failure domain.
- Dùng matcher phủ cả production và staging trong khi bảo trì chỉ diễn ra ở một môi trường.
- Silence được tạo ở route hoặc phạm vi chung nhưng không xem trước danh sách alert bị khớp.
- Lý do ghi “maintenance” hoặc “noise” mà không có service, thay đổi, incident hay người chịu trách nhiệm.

Một silence chỉ match theo severity là ví dụ đáng chú ý:

```yaml
matchers:
  - severity="page"
```

Matcher này có thể chặn notification của mọi alert page có label đó, bao gồm checkout, payment, identity và search. Nếu mục đích chỉ là bảo trì checkout tại một region, phạm vi này rộng hơn nhiều so với nhu cầu.

## 4. Dấu hiệu một silence không còn phù hợp

Silence có thể ban đầu đúng nhưng trở nên lỗi thời khi hoàn cảnh thay đổi. Hãy rà soát khi gặp các dấu hiệu:

- Thời gian bảo trì hoặc incident đã kết thúc nhưng silence vẫn còn hiệu lực.
- Change record đã đóng, bị hủy hoặc chuyển sang thời điểm khác.
- Người tạo silence không còn là owner và không có người tiếp nhận.
- Lý do hoặc comment không còn mô tả đúng tình trạng hiện tại.
- Alert đang bị chặn đã đổi service, region, severity hoặc owner sau một lần thay đổi cấu hình.
- Một cảnh báo mới, độc lập xuất hiện nhưng vô tình khớp matcher cũ.
- Silence được gia hạn nhiều lần mà không có đánh giá lại phạm vi và rủi ro.
- Có nhiều silence trùng lặp khiến khó biết cái nào đang chặn notification.

Silence cũ không nhất thiết phải xóa ngay nếu vẫn có lý do hợp lệ, nhưng cần xác nhận owner, phạm vi và thời hạn. Một silence không có người chịu trách nhiệm là rủi ro vận hành vì không ai biết khi nào cần kết thúc.

## 5. Xem trước alert bị khớp trước khi tạo silence

Trước khi lưu silence, hãy xem danh sách alert hiện tại khớp với toàn bộ matcher. Đây là bước quan trọng nhất để phát hiện phạm vi quá rộng.

Quy trình xem xét:

1. Xác định service, environment, cluster hoặc region thuộc phạm vi bảo trì/incident.
2. Viết matcher cụ thể cho từng nhãn cần giới hạn.
3. Xem trước các alert đang firing hoặc pending sẽ khớp.
4. Kiểm tra alert nào trong danh sách không liên quan đến công việc đang diễn ra.
5. Nếu có alert độc lập, thu hẹp matcher trước khi tạo silence.
6. Kiểm tra cả khả năng alert mới xuất hiện trong thời gian silence còn hiệu lực.

Ví dụ cần tạm ngừng notification của checkout trong một region:

```yaml
matchers:
  - service="checkout"
  - environment="production"
  - region="ap-southeast-1"
```

Nếu chỉ một loại cảnh báo bị ảnh hưởng, thêm matcher `alertname`:

```yaml
matchers:
  - alertname=~"^(CheckoutHighErrorRatio|CheckoutLatencyP95High)$"
  - service="checkout"
  - environment="production"
  - region="ap-southeast-1"
```

Matcher regex ở ví dụ trên chỉ cho phép hai tên alert được nêu. Cần xác nhận các label thực tế có tồn tại và có giá trị chuẩn hóa trước khi sử dụng.

## 6. Chọn matcher chính xác và tránh regex quá rộng

Alertmanager hỗ trợ matcher bằng so sánh chính xác và biểu thức chính quy. Chọn loại matcher theo phạm vi cần kiểm soát:

- `=`: giá trị phải bằng chính xác, ví dụ `service="checkout"`.
- `!=`: giá trị phải khác giá trị chỉ định.
- `=~`: giá trị phải khớp regex.
- `!~`: giá trị không được khớp regex.

Khi silence có thể ảnh hưởng nhiều service hoặc môi trường, ưu tiên matcher chính xác. Regex chỉ nên dùng khi có danh sách tên đã được giới hạn và kiểm tra trước.

Ví dụ phạm vi quá rộng:

```yaml
matchers:
  - service=~".*"
  - severity=~"page|warning|ticket"
```

Phạm vi này gần như không giới hạn service và bao phủ nhiều mức độ. Nó có thể che notification của các sự cố độc lập.

Ví dụ phạm vi rõ hơn:

```yaml
matchers:
  - service="checkout"
  - environment="production"
  - cluster="prod-aks-01"
```

Nếu cần regex cho một nhóm alert, neo biểu thức và liệt kê các giá trị cần thiết:

```yaml
matchers:
  - alertname=~"^(CheckoutHighErrorRatio|CheckoutLatencyP95High)$"
```

Không dùng regex mở rộng chỉ vì tiện. Một thay đổi tên alert trong tương lai có thể vô tình làm alert mới khớp silence cũ nếu regex bao phủ theo tiền tố như `Checkout.*`.

## 7. Nhãn bị thiếu có thể mở rộng phạm vi ngoài dự kiến

Matcher cần được đánh giá cùng cách rule tạo labels. Nếu alert không có label mà silence giả định luôn có, hành vi có thể không giống suy nghĩ ban đầu của người tạo. Đặc biệt với các quy tắc inhibition, nhãn `equal` bị thiếu ở cả hai alert có thể được xem như cùng giá trị rỗng; với silence, cần kiểm tra ngữ nghĩa matcher của phiên bản Alertmanager đang chạy và xem trước kết quả thực tế.

Thực hành an toàn:

- Bảo đảm các alert quan trọng luôn gắn `service` và `environment`.
- Chuẩn hóa nhãn `region`, `cluster` và `team` nếu dùng để giới hạn silence.
- Tránh tạo silence dựa vào một label chỉ xuất hiện ở một số loại alert.
- Kiểm tra các alert có label rỗng hoặc thiếu label trong preview.
- Nếu cần tách một service theo region nhưng alert không có label region, sửa instrumentation/rule hoặc dùng một nhãn phạm vi đáng tin cậy khác trước khi tạo silence.

Đừng giả định matcher không khớp với alert thiếu nhãn nếu chưa xác minh hành vi cụ thể. Xem trước danh sách alert thực tế là cách kiểm tra đáng tin cậy hơn.

## 8. Thời hạn, owner và lý do của silence

Mỗi silence cần trả lời được: ai tạo, vì sao tạo, alert nào bị ảnh hưởng và khi nào kết thúc.

Thông tin nên có:

- **Created by:** người hoặc automation chịu trách nhiệm.
- **Comment/reason:** mô tả công việc, incident hoặc lý do tạm ngừng notification.
- **Matchers:** service, environment, cluster/region và alertname cần giới hạn.
- **Starts at / Ends at:** thời điểm bắt đầu và thời hạn kết thúc cụ thể, có múi giờ rõ ràng.
- **Reference:** change ID, maintenance window, incident ID hoặc ticket liên quan.
- **Review/owner:** người tiếp nhận nếu silence cần kéo dài hoặc thay đổi.

Ví dụ comment hữu ích:

```text
CHG-4821: Bảo trì checkout production tại ap-southeast-1.
Owner: Payments on-call.
Phạm vi: CheckoutHighErrorRatio và CheckoutLatencyP95High.
Kết thúc dự kiến: 2026-12-01 23:30 UTC.
Rà soát lại nếu bảo trì kéo dài quá cửa sổ đã phê duyệt.
```

Comment như “noise”, “ignore” hoặc “maintenance” không cung cấp đủ ngữ cảnh cho ca trực sau. Tránh silence vô thời hạn. Nếu công việc cần kéo dài, owner phải đánh giá lại matcher, tác động và thời hạn trước khi gia hạn.

## 9. Rà soát silence đang hoạt động

Silence nên được xem như tài nguyên vận hành có vòng đời. Có thể dùng giao diện Alertmanager, API hoặc công cụ quản trị được tổ chức hỗ trợ để liệt kê silence đang hoạt động và lịch sử liên quan.

Trong mỗi lần rà soát, kiểm tra:

1. Silence nào đang active và khi nào hết hạn?
2. Người tạo và owner hiện tại là ai?
3. Comment/change/incident reference còn hợp lệ không?
4. Matcher có còn giới hạn đúng service, environment và failure domain không?
5. Những alert nào đang bị khớp hiện tại?
6. Có alert độc lập nào mới xuất hiện và bị chặn ngoài ý muốn không?
7. Có silence trùng lặp hoặc silence cũ bao phủ cùng phạm vi không?
8. Có thể kết thúc sớm vì công việc đã hoàn tất không?

Một bảng kiểm kê đơn giản có thể gồm:

| ID | Owner | Phạm vi | Lý do | Hết hạn | Trạng thái rà soát |
|---|---|---|---|---|---|
| silence-001 | Payments on-call | checkout / production / APAC | CHG-4821 | 23:30 UTC | Còn phù hợp |
| silence-002 | Platform on-call | prod-aks-01 / NodeUnavailable | INC-902 | 22:00 UTC | Cần kiểm tra lại sau khi node phục hồi |
| silence-003 | Không rõ | severity=page | Không có reference | Không rõ | Quá rộng, cần owner rà soát ngay |

Các giá trị trong bảng chỉ minh họa cách rà soát. Trong thực tế, lấy ID, owner, matcher, comment và thời hạn từ hệ thống Alertmanager đang dùng.

## 10. Phát hiện silence cũ hoặc không còn phù hợp

Có thể dùng các tiêu chí sau để đánh dấu silence cần rà soát:

- Đã hết hạn nhưng vẫn được giữ trong lịch sử và không cần thiết cho điều tra.
- Còn active sau thời điểm kết thúc change/maintenance/incident.
- Không có owner hoặc reference.
- Có thời hạn dài bất thường so với loại công việc.
- Matcher quá rộng hoặc chứa regex bao phủ nhiều service.
- Alert đang khớp có service, region hoặc owner khác với mục đích ban đầu.
- Silence được gia hạn liên tiếp mà không có đánh giá lại.

Không nên chỉ dựa vào tuổi của silence để kết luận nó sai. Một cửa sổ bảo trì dài có thể hợp lệ nếu được phê duyệt và có owner. Ngược lại, một silence mới tạo vài phút trước vẫn có thể quá rộng nếu nó match toàn bộ `severity="page"`.

Có thể thiết lập chính sách nội bộ, chẳng hạn yêu cầu review khi silence vượt một khoảng thời gian nhất định hoặc khi còn active qua nhiều ca trực. Ngưỡng cụ thể cần dựa trên lịch trực, quy mô hệ thống và quy trình change management của tổ chức.

## 11. Khi nào nên kết thúc hoặc thu hẹp silence?

Khi phát hiện silence không còn phù hợp:

- Nếu maintenance hoặc incident đã kết thúc, kết thúc silence sớm theo quy trình được phép.
- Nếu matcher bao phủ nhiều service, tạo silence mới có phạm vi hẹp hơn sau khi xem trước alert; sau đó kết thúc silence cũ theo quy trình để tránh khoảng trống hoặc overlap không kiểm soát.
- Nếu owner thay đổi, chuyển trách nhiệm và cập nhật reference/comment theo quy trình quản lý.
- Nếu alert mới bị chặn ngoài ý muốn, đánh giá tác động trước khi kết thúc silence; bảo đảm notification của sự cố độc lập được khôi phục.
- Nếu cảnh báo là noise lâu dài, sửa rule, threshold, grouping hoặc instrumentation. Không dùng silence dài hạn để che một rule cần được thiết kế lại.

Không xóa lịch sử cần thiết cho kiểm toán hoặc điều tra. Việc kết thúc silence đang hoạt động và việc dọn dữ liệu lịch sử là hai thao tác khác nhau; tuân theo chính sách lưu trữ và audit của tổ chức.

## 12. Ví dụ: silence bảo trì checkout quá rộng

Một người vận hành tạo silence:

```yaml
matchers:
  - severity="page"
startsAt: "2026-12-01T22:00:00Z"
endsAt: "2026-12-02T00:00:00Z"
comment: "Checkout maintenance"
createdBy: "oncall"
```

Silence này có thể chặn mọi alert page trong mọi service và region trong hai giờ, dù mục đích chỉ là bảo trì checkout ở một region. Nếu payment hoặc identity gặp sự cố độc lập trong cùng thời gian, notification cũng có thể bị chặn.

Một phạm vi hẹp hơn:

```yaml
matchers:
  - service="checkout"
  - environment="production"
  - region="ap-southeast-1"
  - alertname=~"^(CheckoutHighErrorRatio|CheckoutLatencyP95High)$"
startsAt: "2026-12-01T22:00:00Z"
endsAt: "2026-12-01T23:30:00Z"
comment: "CHG-4821: Checkout maintenance; owner Payments on-call"
createdBy: "payments-oncall"
```

Ví dụ thứ hai giới hạn service, môi trường, region và hai alertname cụ thể; thời hạn kết thúc khớp cửa sổ bảo trì. Trước khi tạo, vẫn cần preview để xác nhận đúng alert đang và có thể sẽ khớp. Cú pháp YAML ở đây minh họa các trường thường gặp; hãy dùng định dạng thực tế của giao diện hoặc API đang triển khai.

## 13. Kiểm thử silence và các tình huống biên

Trước khi đưa quy trình silence vào vận hành, kiểm thử trong môi trường staging hoặc môi trường thử:

- Tạo alert thuộc phạm vi dự kiến và xác nhận notification bị chặn trong thời gian silence.
- Tạo alert cùng severity nhưng thuộc service khác; xác nhận notification vẫn được gửi.
- Tạo alert cùng service nhưng khác region/cluster; xác nhận có bị chặn hay không đúng theo yêu cầu.
- Tạo alertname mới có cùng tiền tố để kiểm tra regex có vô tình match không.
- Kiểm tra alert thiếu label quan trọng và quan sát matcher thực tế.
- Xác nhận alert vẫn được đánh giá và hiển thị trạng thái firing khi notification bị silence.
- Để silence hết hạn hoặc kết thúc sớm; xác nhận alert còn firing có thể gửi notification trở lại theo pipeline.
- Kiểm tra comment, owner, thời hạn và audit trail có hiển thị cho ca trực sau.

Không thử bằng cách silence toàn bộ production hoặc cố ý che notification của một sự cố thật. Dùng alert thử, receiver staging hoặc dữ liệu mô phỏng để kiểm tra hành vi.

## 14. Những lỗi thường gặp

- **Silence chỉ theo severity:** chặn mọi alert cùng mức độ, kể cả sự cố độc lập. Thêm service, environment và failure domain.
- **Regex quá rộng:** tên alert mới vô tình bị silence. Neo regex và liệt kê các giá trị được phép.
- **Thiếu thời hạn kết thúc:** silence tiếp tục hoạt động sau bảo trì. Luôn đặt `endsAt` và owner.
- **Comment không có ngữ cảnh:** ca trực sau không biết vì sao notification bị chặn. Ghi change/incident ID, phạm vi và người chịu trách nhiệm.
- **Không preview alert khớp:** tạo silence mà không nhận ra nhiều service bị ảnh hưởng. Kiểm tra danh sách alert trước khi lưu.
- **Gia hạn theo thói quen:** silence dài dần mà không đánh giá rủi ro. Mỗi lần gia hạn phải xác nhận lại phạm vi và thời hạn.
- **Dùng silence để che noise lâu dài:** rule sai tiếp tục tồn tại. Sửa threshold, labels, grouping hoặc instrumentation.
- **Nhầm silence với resolve:** alert vẫn firing nhưng notification bị chặn. Xem trạng thái alert riêng với trạng thái silence.
- **Không kiểm tra alert mới xuất hiện:** matcher có thể chặn cả cảnh báo phát sinh sau khi tạo silence. Rà soát các alert đang khớp trong thời gian hiệu lực.
- **Không kiểm thử hết hạn:** notification có thể không được khôi phục như kỳ vọng. Thử cả kết thúc sớm và tự hết hạn.

## 15. Checklist trước khi tạo hoặc gia hạn silence

- [ ] Có lý do cụ thể gắn với maintenance, incident hoặc ticket.
- [ ] Có owner và người tiếp nhận khi đổi ca.
- [ ] Matcher giới hạn đúng `service`, `environment`, `cluster`/`region` và `alertname` khi cần.
- [ ] Không dùng matcher severity hoặc regex rộng nếu không có lý do được phê duyệt.
- [ ] Đã xem trước toàn bộ alert hiện tại khớp với silence.
- [ ] Đã xem xét alert mới có thể xuất hiện trong thời gian silence.
- [ ] `startsAt` và `endsAt` phản ánh cửa sổ thực tế, có múi giờ rõ ràng.
- [ ] Comment mô tả phạm vi, lý do, owner và reference.
- [ ] Có thời điểm hoặc sự kiện kích hoạt review/kết thúc sớm.
- [ ] Đã kiểm tra alert độc lập ngoài phạm vi vẫn gửi notification.
- [ ] Đã xác nhận alert vẫn được đánh giá dù notification bị silence.
- [ ] Có kế hoạch sửa rule nếu silence đang che noise kéo dài.

### Bài tập vận dụng

Một change chỉ bảo trì dịch vụ checkout tại `production`, region `ap-southeast-1`, từ 22:00 đến 23:00 UTC. Người vận hành tạo silence với matcher `severity="page"` và `endsAt` là 06:00 UTC ngày hôm sau. Trong thời gian đó, dịch vụ identity ở region khác gặp lỗi đăng nhập diện rộng.

Hãy trả lời:

1. Silence hiện tại có vấn đề gì về phạm vi và thời hạn?
2. Những nhãn nào nên được thêm để giới hạn đúng công việc?
3. Cần kiểm tra điều gì trước khi thay thế silence?
4. Nếu lỗi identity đã bị chặn, cần làm gì để khôi phục đường notification và ghi nhận sự việc?

**Gợi ý đáp án:** Silence quá rộng vì chỉ match severity page, có thể chặn identity và các service khác; thời hạn cũng dài hơn cửa sổ change. Cần giới hạn service=checkout, environment=production, region=ap-southeast-1 và alertname liên quan nếu chỉ một số triệu chứng cần tạm ngừng. Preview các alert khớp với silence mới, bảo đảm identity không nằm trong phạm vi, rồi kết thúc silence rộng theo quy trình. Xác nhận alert identity vẫn firing và notification được gửi lại; ghi nhận khoảng thời gian bị chặn, người chịu trách nhiệm và cập nhật quy trình review silence.

## Kết luận

Silence là công cụ tạm ngừng notification có phạm vi và thời hạn; nó không resolve alert hoặc sửa nguyên nhân. Một silence an toàn cần matcher đủ hẹp, preview alert bị khớp, owner rõ ràng, lý do có reference và thời điểm kết thúc cụ thể. Rà soát silence đang hoạt động để tìm matcher quá rộng, owner không còn phù hợp, thời hạn kéo dài hoặc alert độc lập bị chặn. Với noise lâu dài, sửa rule và quy trình thay vì duy trì silence vô thời hạn. Kiểm thử cả alert trong phạm vi, alert ngoài phạm vi và việc gửi notification trở lại sau khi silence kết thúc.
