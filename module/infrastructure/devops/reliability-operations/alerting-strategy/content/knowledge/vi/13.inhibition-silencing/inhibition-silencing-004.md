# Tạm tắt cảnh báo cho bảo trì đã được phê duyệt

Trong một đợt bảo trì đã lên lịch, đội vận hành có thể chủ động restart node, nâng cấp database, chuyển traffic hoặc thay đổi mạng. Những thao tác này có thể làm một số cảnh báo đã biết xuất hiện trong thời gian ngắn. Nếu mọi cảnh báo đều paging như khi có sự cố ngoài kế hoạch, người trực sẽ bị làm phiền bởi hoạt động đã được phê duyệt. Nhưng nếu tắt cảnh báo quá rộng hoặc quên thời điểm bật lại, một sự cố thật có thể bị che khuất.

Silence là cơ chế tạm ngăn gửi thông báo cho những alert khớp với bộ điều kiện được chỉ định trong một khoảng thời gian. Nó phù hợp để kiểm soát thông báo trong cửa sổ bảo trì đã phê duyệt. Silence không dừng việc thu thập metric, đánh giá rule hay thay đổi trạng thái alert. Nó chỉ tác động tới việc gửi thông báo trong hệ thống quản lý cảnh báo.

Trong **DEVOPS_ALERTING_STRATEGY**, cần thiết kế silence có phạm vi hẹp, thời hạn rõ, người chịu trách nhiệm và dấu vết phê duyệt. Bài học này hướng dẫn cách lập kế hoạch, tạo, kiểm tra và kết thúc silence an toàn.

## 1. Silence dùng để làm gì?

Silence phù hợp khi đội đã biết trước một hoạt động có thể tạo cảnh báo và đã phê duyệt thời gian, phạm vi cùng người chịu trách nhiệm. Ví dụ:

- Nâng cấp database khiến kết nối bị gián đoạn trong cửa sổ bảo trì.
- Restart một nhóm node có thể làm alert instance của các pod chuyển trạng thái.
- Chuyển traffic giữa hai vùng làm một số health check tạm thời thất bại.
- Thay đổi mạng hoặc load balancer gây mất kết nối ngắn trong phạm vi đã xác định.
- Kiểm thử khôi phục hoặc diễn tập failover có kế hoạch.

Silence không phải cách xử lý một cảnh báo khó chịu hoặc che giấu một sự cố chưa được điều tra. Trước khi tạo silence, phải biết hoạt động nào sẽ diễn ra, alert nào có thể xuất hiện, thành phần nào bị tác động và điều kiện nào cho thấy hoạt động đã vượt ngoài kế hoạch.

### Silence không làm dịch vụ khỏe hơn

Khi silence khớp với alert đang firing:

- Alert vẫn được đánh giá theo rule.
- Metric, log và trạng thái alert vẫn tiếp tục được thu thập hoặc cập nhật.
- Thông báo phù hợp với silence bị tạm ngăn trong thời gian hiệu lực.
- Dashboard vẫn có thể hiển thị alert đang firing.
- Khi silence hết hạn hoặc bị xóa, alert vẫn firing có thể được thông báo theo chính sách gửi của hệ thống.

Vì vậy, silence không thay thế giám sát trong bảo trì. Đội vẫn phải theo dõi dashboard, log, kết quả kiểm tra và các điều kiện dừng thay đổi.

## 2. Phân biệt silence, inhibition và tắt rule

Ba cơ chế có tác động khác nhau:

| Cơ chế | Điều kiện áp dụng | Tác động chính | Trường hợp dùng |
|---|---|---|---|
| Silence | Một bộ matcher được tạo cho một khoảng thời gian cụ thể | Tạm ngăn thông báo của alert khớp matcher | Bảo trì đã lên lịch, diễn tập hoặc thay đổi được phê duyệt |
| Inhibition | Một alert source đang firing và các nhãn quy định khớp với alert target | Ngăn thông báo phụ khi cảnh báo nguyên nhân đã hoạt động | Database down khiến nhiều service báo timeout cùng vùng |
| Tắt rule / ngừng đánh giá | Rule bị disable hoặc không còn được đánh giá | Có thể làm mất cả khả năng phát hiện và trạng thái cảnh báo mới | Chỉ dùng trong thay đổi cấu hình có kiểm soát, khi đã đánh giá đầy đủ rủi ro |

Silence có tính tạm thời và gắn với một matcher cụ thể. Inhibition phản ứng theo quan hệ giữa các alert đang hoạt động. Tắt rule làm thay đổi khả năng phát hiện, vì vậy có rủi ro cao hơn và không nên được dùng thay cho silence trong một cửa sổ bảo trì thông thường.

## 3. Xác định phạm vi trước khi tạo silence

Một silence an toàn phải trả lời được:

1. **Bảo trì nào?** Mã change hoặc ticket phê duyệt là gì?
2. **Thành phần nào?** Service, environment, region, cluster hoặc instance nào bị tác động?
3. **Cảnh báo nào dự kiến xuất hiện?** Có danh sách alertname hoặc loại cảnh báo cụ thể không?
4. **Bắt đầu và kết thúc khi nào?** Thời gian đã được chuyển sang múi giờ thống nhất chưa?
5. **Ai chịu trách nhiệm?** Ai tạo silence, theo dõi bảo trì và xác nhận kết thúc?
6. **Điều gì không được silence?** Có cảnh báo an toàn, dữ liệu, bảo mật hoặc tác động người dùng cần tiếp tục paging không?

Phạm vi silence nên nhỏ nhất đủ để tránh thông báo dự kiến. Nếu bảo trì chỉ ảnh hưởng một cluster production, không silence toàn bộ service ở mọi region và mọi environment. Nếu chỉ một nhóm alert dự kiến xuất hiện, không dùng matcher rộng cho tất cả alert của team.

### Ví dụ về phạm vi

Giả sử đội platform nâng cấp node trong cluster `prod-a` thuộc region `ap-southeast-1`. Các alert dự kiến có thể liên quan đến node và pod trên cluster đó. Một silence phù hợp nên giới hạn bằng những nhãn như:

- `environment = production`
- `cluster = prod-a`
- `region = ap-southeast-1`
- `alertname` thuộc danh sách alert dự kiến trong thay đổi

Không nên silence toàn bộ `team=platform` hoặc `severity=page` vì các nhãn này có thể khớp với cảnh báo không liên quan, kể cả sự cố thật phát sinh trong cùng thời gian.

## 4. Matchers quyết định alert nào bị silence

Trong Alertmanager, silence gồm một hoặc nhiều matcher. Các matcher trong cùng silence phải cùng khớp với labels của alert thì silence mới áp dụng. Một matcher thường chỉ rõ:

- Tên label, ví dụ `service` hoặc `region`.
- Giá trị cần khớp.
- Kiểu so khớp chính xác hoặc biểu thức chính quy.
- Có cho phép label chưa tồn tại hay không, tùy kiểu matcher và phiên bản.

Ví dụ matcher chính xác:

~~~text
environment = production
service = checkout
region = ap-southeast-1
alertname = CheckoutNodeRestart
~~~

Các điều kiện trên kết hợp bằng AND. Alert phải khớp tất cả điều kiện mới bị silence.

### Matcher chính xác và matcher regex

Matcher chính xác phù hợp khi biết rõ một giá trị. Matcher regex hữu ích khi một đợt bảo trì tác động tới một tập instance có quy ước tên ổn định. Tuy nhiên, regex quá rộng có thể khớp nhiều alert ngoài dự kiến.

Ví dụ regex:

~~~text
instance =~ "checkout-worker-[0-3]"
~~~

Hãy kiểm tra regex với danh sách alert labels thực tế trước khi lưu. Đặc biệt chú ý các ký tự đặc biệt, phạm vi khớp và trường hợp label không tồn tại. Không dùng regex kiểu `.*` cho service, environment hoặc alertname nếu không có lý do rõ ràng.

### Không dùng label biến động làm phạm vi silence

Tránh tạo matcher theo request ID, trace ID, timestamp hoặc giá trị metric. Các nhãn này có thể thay đổi liên tục và khiến silence không khớp ổn định hoặc khớp quá ít. Dùng service, component, cluster, region và alertname có semantics rõ.

## 5. Thời gian hiệu lực và múi giờ

Silence cần có thời điểm bắt đầu và kết thúc cụ thể. Thời gian kết thúc phải dựa trên kế hoạch bảo trì, có thêm biên an toàn hợp lý nhưng không kéo dài vô hạn.

Các nguyên tắc:

- Dùng timestamp có múi giờ rõ ràng, ưu tiên UTC/RFC3339 khi API yêu cầu.
- Xác nhận giờ bắt đầu và kết thúc với lịch bảo trì chính thức.
- Đặt thời hạn vừa đủ cho công việc và thời gian xác minh sau thay đổi.
- Nếu bảo trì kéo dài, gia hạn có chủ đích sau khi đánh giá lại.
- Không dùng silence không có thời hạn hoặc để quên silence đã hết mục đích.

Ví dụ, cửa sổ bảo trì được thông báo từ 01:00 tới 02:00 giờ Việt Nam. Khi tạo silence qua API, cần chuyển thời gian sang UTC chính xác và kiểm tra lại trước khi gửi. Đừng nhập một giờ địa phương vào trường timestamp UTC mà không chuyển đổi.

### group_wait không phải thời gian silence

Alertmanager có các tham số như `group_wait`, `group_interval` và `repeat_interval` để điều khiển cách gửi thông báo nhóm. Chúng không thay thế `startsAt` và `endsAt` của silence. Silence xác định khoảng thời gian ngăn thông báo; các tham số group điều khiển thời điểm và nhịp gửi của những thông báo không bị silence.

## 6. Nội dung và dấu vết phê duyệt

Một silence cần có thông tin giải thích tại sao nó tồn tại và ai chịu trách nhiệm. Trong Alertmanager, các trường thường dùng gồm:

- `createdBy`: người hoặc hệ thống tạo silence.
- `comment`: lý do, mã change, phạm vi và người liên hệ.
- `startsAt`: thời điểm bắt đầu.
- `endsAt`: thời điểm kết thúc.
- `matchers`: điều kiện nhận diện alert bị silence.

Comment nên đủ rõ để người trực hiểu đây là hoạt động nào và tìm được hồ sơ phê duyệt. Ví dụ:

~~~text
CHG-2026-1842 | Nâng cấp node cluster prod-a
Owner: Platform On-call
Scope: production / ap-southeast-1 / prod-a
Window: 01:00-02:00 ICT
Expected alerts: CheckoutNodeRestart, NodeNotReady
~~~

Đây là nội dung minh họa. Dùng mã change thật và nhóm owner có thể liên hệ trong hệ thống của tổ chức. Không đưa mật khẩu, token, thông tin khách hàng hoặc dữ liệu nhạy cảm vào comment.

## 7. Ví dụ tạo silence qua Alertmanager API

API tạo silence thường nhận một payload gồm matchers, thời gian bắt đầu/kết thúc, người tạo và comment. Ví dụ minh họa:

~~~json
{
  "matchers": [
    {
      "name": "environment",
      "value": "production",
      "isRegex": false,
      "isEqual": true
    },
    {
      "name": "cluster",
      "value": "prod-a",
      "isRegex": false,
      "isEqual": true
    },
    {
      "name": "region",
      "value": "ap-southeast-1",
      "isRegex": false,
      "isEqual": true
    },
    {
      "name": "alertname",
      "value": "CheckoutNodeRestart|NodeNotReady",
      "isRegex": true,
      "isEqual": true
    }
  ],
  "startsAt": "2026-12-02T18:00:00Z",
  "endsAt": "2026-12-02T19:15:00Z",
  "createdBy": "platform-oncall",
  "comment": "CHG-2026-1842: planned node maintenance in prod-a"
}
~~~

Địa chỉ thời gian trong ví dụ chỉ để minh họa cách biểu diễn UTC. Trước khi gửi, phải xác nhận ngày, múi giờ và matcher phù hợp với labels thực tế. Cú pháp payload có thể khác theo phiên bản Alertmanager; hãy đối chiếu tài liệu của phiên bản đang triển khai.

Với regex alertname, matcher trên chỉ khớp nếu tên alert là một trong các giá trị phù hợp biểu thức. Hãy kiểm tra regex và quy tắc anchoring theo semantics của phiên bản sử dụng. Cách an toàn nhất là thử matcher trên một tập alert mẫu trước khi tạo silence.

Sau khi tạo, lưu lại silence ID để tra cứu, gia hạn hoặc kết thúc sớm. Kiểm tra phản hồi API và xem lại silence trong giao diện để xác nhận matcher, thời gian và trạng thái thực tế.

## 8. Quy trình bảo trì có silence

Một quy trình thực tế có thể gồm các bước:

1. **Tạo change:** ghi mục tiêu, phạm vi, lịch, rủi ro và kế hoạch rollback.
2. **Liệt kê alert dự kiến:** dựa trên thành phần và thao tác sắp thực hiện, không đoán theo tên team chung.
3. **Xin phê duyệt:** xác nhận người chịu trách nhiệm, người theo dõi và thời gian được phép.
4. **Kiểm tra matcher:** dùng alert labels thực tế để xác nhận chỉ các alert dự kiến được khớp.
5. **Tạo silence đúng thời điểm:** không tạo quá sớm nếu chưa cần và không kéo dài quá cửa sổ được duyệt.
6. **Xác nhận silence hoạt động:** kiểm tra silence ID, trạng thái, matcher, startsAt và endsAt.
7. **Thực hiện bảo trì:** theo dõi dashboard, log, synthetic check và chỉ số SLO trong suốt quá trình.
8. **Kết thúc thay đổi:** xác nhận thành phần đã ổn định, dịch vụ phục vụ bình thường và các kiểm tra sau bảo trì đã đạt.
9. **Kết thúc silence sớm nếu phù hợp:** nếu công việc hoàn tất trước hạn và không còn cần suppression, expire hoặc xóa silence theo quy trình.
10. **Rà soát:** kiểm tra alert nào đã bị silence, có cảnh báo bất ngờ nào xuất hiện và ghi lại kết quả trong change.

Silence nên được tạo gần thời điểm bắt đầu bảo trì. Tạo quá sớm làm tăng thời gian cảnh báo bị che trong khi công việc chưa diễn ra. Nếu phải tạo trước để phối hợp, hãy giới hạn thời gian bắt đầu chính xác và xác minh trước khi change window mở.

## 9. Điều gì vẫn phải được theo dõi trong cửa sổ bảo trì?

Không phải mọi cảnh báo đều nên bị silence chỉ vì một phần hệ thống đang được bảo trì. Hãy giữ các tín hiệu độc lập có thể phát hiện tác động ngoài kế hoạch:

- SLI/SLO của chức năng người dùng không nằm trong phạm vi thay đổi.
- Cảnh báo mất dữ liệu, sai dữ liệu hoặc vi phạm an toàn.
- Cảnh báo ở region, cluster hoặc tenant không thuộc change.
- Cảnh báo về một phụ thuộc khác không liên quan tới bảo trì.
- Synthetic check từ đường đi người dùng cần tiếp tục hoạt động.
- Cảnh báo về tiến độ bảo trì vượt thời gian hoặc rollback thất bại.

Nếu bảo trì dự kiến gây gián đoạn một chức năng, vẫn cần có cách xác định mức gián đoạn thực tế. Có thể dùng dashboard riêng, thông báo trạng thái bảo trì hoặc quy trình theo dõi trực tiếp thay cho paging của các alert đã được phê duyệt. Không nên bỏ toàn bộ giám sát chỉ vì một số thông báo được silence.

### Tách cảnh báo dự kiến và bất thường

Ví dụ, restart node có thể tạo `NodeNotReady` trong vài phút. Silence có thể áp dụng cho cluster và alertname đó. Nhưng nếu trong cùng cửa sổ, tỷ lệ thanh toán thất bại tăng mạnh ở một region khác, cảnh báo đó phải tiếp tục được gửi. Một silence theo `team=platform` hoặc `severity=page` có thể che cả lỗi thanh toán không liên quan.

## 10. Gia hạn, kết thúc sớm và xử lý silence hết hạn

Silence cần có vòng đời được quản lý:

- **Gia hạn:** chỉ khi change được phê duyệt kéo dài và phạm vi vẫn đúng. Ghi lại lý do, người duyệt và thời gian kết thúc mới.
- **Kết thúc sớm:** khi bảo trì hoàn tất và dịch vụ đã được xác minh ổn định. Kết thúc silence không có nghĩa alert đang firing tự động resolved.
- **Hết hạn tự nhiên:** khi endsAt tới, silence không còn hiệu lực. Alert vẫn firing có thể được gửi thông báo theo chính sách nhóm và lặp lại.
- **Hủy change:** nếu bảo trì bị hoãn hoặc hủy, không giữ silence đã tạo cho một cửa sổ không còn diễn ra.

Không gia hạn chỉ vì cảnh báo vẫn firing. Trước tiên phải xác định cảnh báo còn là hậu quả dự kiến của bảo trì hay đang báo một vấn đề thật. Nếu công việc vượt phạm vi hoặc thời gian, dừng và đánh giá lại thay đổi theo quy trình.

## 11. Rủi ro khi silence quá rộng hoặc quá lâu

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Matcher chỉ theo `team` | Che tất cả cảnh báo của đội, kể cả lỗi không liên quan | Thêm service, region, cluster và alertname cần thiết |
| Matcher theo `severity=page` | Che mọi page trong môi trường khớp | Không dùng severity làm phạm vi duy nhất |
| Regex quá rộng | Khớp cả alert ngoài kế hoạch | Kiểm tra regex với danh sách alert mẫu |
| Không có endsAt hợp lý | Cảnh báo bị che lâu hơn change | Bắt buộc thời hạn và rà soát silence đang hoạt động |
| Tạo silence trước quá lâu | Mất cảnh báo trong thời gian chưa bảo trì | Căn startsAt theo change window |
| Comment thiếu change ID hoặc owner | Không biết ai phê duyệt và liên hệ ai | Bắt buộc metadata giải thích và owner |
| Không kiểm tra sau bảo trì | Alert vẫn firing nhưng không ai nhận thông báo | Xác minh alert, SLI và trạng thái silence |
| Gia hạn theo thói quen | Kéo dài vùng mù giám sát | Đánh giá lại phạm vi và bằng chứng trước mỗi lần gia hạn |

## 12. Kiểm tra silence trước, trong và sau bảo trì

### Trước bảo trì

- [ ] Change đã được phê duyệt và có owner.
- [ ] Phạm vi service, environment, region, cluster đã được xác nhận.
- [ ] Danh sách alert dự kiến có căn cứ.
- [ ] Matchers đã được thử với labels thực tế.
- [ ] StartsAt và endsAt đúng múi giờ.
- [ ] Comment có change ID, owner và lý do.
- [ ] Có danh sách alert không được silence.
- [ ] Có dashboard và người theo dõi trong cửa sổ.

### Trong bảo trì

- [ ] Silence ID và trạng thái được xác nhận.
- [ ] Không có alert ngoài phạm vi bị suppression.
- [ ] SLI/SLO và synthetic checks vẫn được theo dõi.
- [ ] Tiến độ và thời gian còn lại được cập nhật.
- [ ] Có thể rollback hoặc dừng nếu điều kiện an toàn không đạt.

### Sau bảo trì

- [ ] Chức năng và thành phần đã ổn định.
- [ ] Các kiểm tra sau thay đổi đạt yêu cầu.
- [ ] Silence được kết thúc sớm hoặc hết hạn đúng kế hoạch.
- [ ] Alert còn firing được điều tra và thông báo lại.
- [ ] Change ghi nhận kết quả và mọi bất thường.

## 13. Bài tập tự kiểm tra

Đội platform được duyệt nâng cấp cluster `prod-a` ở region `ap-southeast-1` từ 01:00 tới 02:00 giờ Việt Nam. Dự kiến một số alert `NodeNotReady` và `PodRestarting` xuất hiện. Checkout ở region `ap-southeast-2` không thuộc phạm vi bảo trì.

**Câu hỏi 1:** Có nên tạo silence theo `team=platform` và `severity=page` không?

**Đáp án:** Không. Hai matcher đó quá rộng và có thể che cảnh báo không liên quan. Nên giới hạn theo environment, cluster, region và danh sách alertname dự kiến.

**Câu hỏi 2:** Có nên silence toàn bộ alert của checkout ở mọi region không?

**Đáp án:** Không. Checkout ở ap-southeast-2 không thuộc change và phải tiếp tục gửi cảnh báo bình thường.

**Câu hỏi 3:** Nếu bảo trì hoàn tất lúc 01:35 và các kiểm tra đều đạt, nên làm gì với silence?

**Đáp án:** Kết thúc silence sớm theo quy trình, xác nhận trạng thái alert và dịch vụ. Không cần để silence tồn tại tới 02:00 nếu không còn mục đích.

**Câu hỏi 4:** Nếu lúc 01:20 phát hiện lỗi dữ liệu ngoài phạm vi dự kiến thì sao?

**Đáp án:** Cảnh báo dữ liệu không nên bị silence bởi matcher của node restart. Kích hoạt quy trình điều tra hoặc incident theo mức tác động, đồng thời đánh giá có cần dừng hoặc rollback bảo trì không.

## Ghi nhớ

Silence tạm ngăn thông báo của những alert khớp matcher trong một khoảng thời gian; nó không dừng rule, metric hay trạng thái alert. Dùng silence cho bảo trì đã phê duyệt với phạm vi hẹp, thời hạn rõ, owner và change ID. Kiểm tra matcher bằng labels thực tế, giữ các cảnh báo độc lập ngoài phạm vi, theo dõi SLI/SLO trong cửa sổ và xác minh phục hồi trước khi kết thúc. Không gia hạn silence chỉ vì alert còn firing; hãy xác định nguyên nhân và đánh giá lại rủi ro trước.
