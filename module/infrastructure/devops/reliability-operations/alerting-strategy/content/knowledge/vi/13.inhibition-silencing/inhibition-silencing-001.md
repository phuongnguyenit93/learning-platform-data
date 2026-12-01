# Phân biệt ức chế theo quan hệ lỗi với tạm tắt có thời hạn

Một sự cố lớn có thể kích hoạt nhiều cảnh báo liên quan. Khi cả cluster mất kết nối, người trực có thể đồng thời nhận cảnh báo cluster unavailable, node unreachable, pod not ready và request timeout. Một số thông báo cấp thấp chỉ là hệ quả của cùng một lỗi nền; gửi tất cả cùng lúc làm người trực khó nhận ra vấn đề chính. Trong trường hợp khác, đội vận hành chủ động bảo trì một dịch vụ và cần tạm ngừng notification trong một khoảng thời gian đã lên lịch.

Alertmanager cung cấp hai cơ chế thường dùng để giảm những thông báo không cần thiết: **inhibition** (ức chế theo quan hệ giữa các alert) và **silence** (tạm tắt notification bằng các matcher trong một khoảng thời gian). Cả hai đều giúp giảm nhiễu, nhưng được kích hoạt theo những điều kiện khác nhau. Inhibition phụ thuộc vào một alert nguồn đang hoạt động và một alert đích thuộc cùng phạm vi; silence phụ thuộc vào bộ điều kiện do người vận hành tạo ra cùng thời hạn cụ thể.

Trong module DEVOPS_ALERTING_STRATEGY, cần chọn đúng cơ chế để giữ cảnh báo có ý nghĩa, bảo vệ SLO và giúp đội trực tập trung vào hành động. Bài học này giải thích sự khác biệt, cách thiết kế matcher và nhãn phạm vi, cách quản lý silence an toàn, các tình huống dễ gây ức chế quá rộng và cách kiểm thử toàn bộ vòng đời.

## 1. Hai cơ chế cùng giảm notification nhưng giải quyết hai nhu cầu khác nhau

Inhibition phù hợp khi một cảnh báo cấp cao giải thích hoặc làm cho một nhóm cảnh báo cấp thấp trở nên ít hữu ích trong cùng failure domain. Ví dụ, alert RegionUnavailable đang firing có thể làm các cảnh báo InstanceUnreachable của từng máy trong region đó không cần gửi riêng.

Silence phù hợp khi người vận hành chủ động xác định một nhóm alert sẽ không gửi notification trong một khoảng thời gian, chẳng hạn bảo trì có kế hoạch, diễn tập đã thông báo hoặc điều tra một sự cố đã được tiếp nhận. Silence không cần một alert nguồn khác đang firing; nó được áp dụng dựa trên matcher, thời gian và metadata của silence.

| Tiêu chí | Inhibition | Silence |
|---|---|---|
| Điều kiện kích hoạt | Có alert nguồn đang hoạt động và alert đích khớp điều kiện | Alert khớp tất cả matcher của silence trong thời gian hiệu lực |
| Nguồn tạo | Quy tắc cấu hình trong Alertmanager | Người vận hành hoặc automation qua UI/API |
| Phạm vi | Quan hệ giữa source và target trong cùng failure domain | Phạm vi được người tạo chọn rõ |
| Thời hạn | Tự thay đổi theo trạng thái alert nguồn và đích | Có startsAt và endsAt cụ thể |
| Mục đích điển hình | Ức chế triệu chứng phụ khi đã có cảnh báo nguyên nhân/phạm vi lớn hơn | Tạm ngừng notification trong bảo trì hoặc điều tra có kiểm soát |
| Owner | Người quản lý cấu hình alerting | Người tạo/owner của silence và change liên quan |
| Rủi ro chính | Matcher/equal quá rộng khiến cảnh báo độc lập bị ức chế | Matcher quá rộng hoặc thời hạn quá dài làm bỏ lỡ cảnh báo |

Cả hai cơ chế tác động đến notification. Alert vẫn được đánh giá và vẫn có thể xuất hiện trong giao diện hoặc API của Alertmanager; inhibition hay silence không làm Prometheus ngừng tính rule, không xóa alert và không chứng minh dịch vụ đã phục hồi.

## 2. Inhibition hoạt động theo quan hệ source và target

Một inhibition rule xác định hai tập alert:

- **Source alert:** cảnh báo cấp cao hoặc có phạm vi rộng hơn. Nó cung cấp bằng chứng rằng một failure domain đang gặp vấn đề.
- **Target alert:** cảnh báo phụ mà notification có thể gây nhiễu khi source đang hoạt động.
- **Equal labels:** các label phải có cùng giá trị ở source và target để xác nhận chúng thuộc cùng phạm vi.

Ví dụ, khi cluster checkout không khả dụng, các cảnh báo node hoặc pod trong chính cluster đó có thể bị ức chế:

~~~yaml
inhibit_rules:
  - source_matchers:
      - 'alertname="ClusterUnavailable"'
      - 'severity="critical"'
    target_matchers:
      - 'severity="warning"'
      - 'alertname=~"NodeNotReady|PodNotReady|InstanceUnreachable"'
    equal:
      - service
      - cluster
~~~

Rule minh họa yêu cầu source có alertname ClusterUnavailable và severity critical. Target là các alert warning thuộc nhóm node/pod/instance. Hai bên chỉ được ghép khi service và cluster có cùng giá trị.

Nếu cluster A gặp sự cố, cảnh báo node/pod của cluster A có thể bị ức chế; các cảnh báo tương tự của cluster B vẫn được gửi. Nhờ vậy, inhibition giảm thông báo phụ mà vẫn giữ ranh giới failure domain.

Không nên dùng một source matcher chung như `severity="critical"` để ức chế mọi warning trên toàn nền tảng. Một critical của dịch vụ thanh toán không có nghĩa warning của hệ thống đăng nhập hoặc database khác là không quan trọng.

## 3. Equal labels xác định phạm vi ức chế

Danh sách `equal` là phần quyết định source và target có liên quan trong cùng phạm vi hay không. Chọn label dựa trên failure domain và cách đội vận hành xử lý.

| Label | Khi nên dùng trong equal |
|---|---|
| service | Source và target phải thuộc cùng dịch vụ logic |
| region | Chỉ ức chế cảnh báo trong cùng region |
| cluster | Phân biệt các cluster độc lập |
| availability_zone | Dùng khi zone là failure domain có hành động riêng |
| environment | Ngăn alert production ức chế alert staging hoặc ngược lại |
| tenant_cohort | Chỉ dùng khi các nhóm workload có phạm vi và chính sách tách biệt |

Ví dụ, source alert cho region ap-southeast-1 không nên ức chế target ở ap-southeast-2 nếu hai vùng có thể hoạt động độc lập. Khi đó, thêm region vào equal:

~~~yaml
inhibit_rules:
  - source_matchers:
      - 'alertname="RegionUnavailable"'
      - 'severity="critical"'
    target_matchers:
      - 'severity="warning"'
    equal:
      - service
      - environment
      - region
~~~

Không thêm mọi label vào equal theo thói quen. Nếu source alert ở cấp region không có label cluster nhưng target có cluster, thêm cluster có thể khiến hai alert không còn ghép được như ý định. Hãy mô hình hóa label nào có ý nghĩa chung ở cả hai phía.

### Cẩn thận với label bị thiếu

Trong Alertmanager, các label được liệt kê trong `equal` được so sánh theo giá trị; label bị thiếu có thể được xem như giá trị rỗng. Nếu cùng một label thiếu ở cả source và target, chúng có thể được coi là bằng nhau. Đây là nguyên nhân phổ biến khiến inhibition khớp rộng hơn dự kiến.

Ví dụ, nếu source và target đều không có `region`, quy tắc equal theo region không tự tạo ra một ranh giới vùng an toàn. Để tránh trường hợp đó:

- Bảo đảm label phạm vi luôn được gắn trên cả source và target.
- Dùng matcher yêu cầu label có giá trị không rỗng khi phù hợp, ví dụ `region=~".+"`.
- Kiểm tra alert mẫu có label thiếu, rỗng hoặc sai vocabulary.
- Tách rule cho alert cấp toàn cục và alert cấp vùng nếu chúng có schema khác nhau.

Ví dụ thêm điều kiện label bắt buộc:

~~~yaml
inhibit_rules:
  - source_matchers:
      - 'alertname="RegionUnavailable"'
      - 'severity="critical"'
      - 'service=~".+"'
      - 'region=~".+"'
    target_matchers:
      - 'severity="warning"'
      - 'service=~".+"'
      - 'region=~".+"'
    equal:
      - service
      - region
      - environment
~~~

Matcher regex trong Alertmanager được neo theo toàn bộ chuỗi; `.+` yêu cầu có ít nhất một ký tự. Các label service, region và environment vẫn cần được chuẩn hóa ở nguồn telemetry.

## 4. Inhibition không phải là đánh giá nguyên nhân gốc tự động

Alertmanager không phân tích dependency graph để tự kết luận alert nào gây ra alert nào. Quan hệ source/target là chính sách do người thiết kế cấu hình. Nếu chọn source không đúng, inhibition có thể che một vấn đề độc lập.

Ví dụ, database latency cao có thể làm nhiều service chậm. Nhưng không phải mọi alert latency của mọi service đều nên bị ức chế bởi một alert DatabaseHighLatency. Có thể có dịch vụ khác bị chậm vì một nguyên nhân riêng; hoặc database chỉ là một trong nhiều yếu tố.

Trước khi tạo rule, cần xác định:

1. Source có phải là tín hiệu đủ tin cậy về failure domain không?
2. Target có thực sự là triệu chứng phụ của source trong phạm vi equal không?
3. Nếu target vẫn tồn tại sau khi source phục hồi, nó có cần được thông báo không?
4. Source có được phát hiện đủ nhanh và có owner chịu trách nhiệm không?
5. Có trường hợp source firing nhưng target vẫn cần hành động độc lập không?

Nếu không chứng minh được mối quan hệ, hãy dùng grouping để gom notification hoặc giữ các alert độc lập. Inhibition không nên được dùng chỉ để giảm số lượng thông báo.

## 5. Silence hoạt động theo matcher và thời hạn

Silence là một đối tượng có các matcher, thời điểm bắt đầu, thời điểm kết thúc, người tạo và lý do. Khi một alert khớp tất cả matcher trong khoảng hiệu lực, Alertmanager không gửi notification cho alert đó.

Ví dụ, đội Payments lên lịch bảo trì checkout trong 30 phút:

~~~text
Matchers:
  alertname = CheckoutHighErrorRatio
  service   = checkout
  environment = production

Starts at: 2026-12-01T02:00:00Z
Ends at:   2026-12-01T02:30:00Z
Created by: payments-oncall
Comment: Change CHG-1234 - planned checkout database maintenance
~~~

Các giá trị ngày giờ và change ID ở trên chỉ minh họa. Silence thực tế cần được tạo theo thời gian của môi trường và gắn với change/ticket hợp lệ.

Các matcher trong một silence được kết hợp theo logic AND: alert phải khớp tất cả matcher mới bị silence. Nếu chỉ đặt `service="checkout"`, silence có thể áp dụng cho mọi alert của checkout trong thời hạn đó, gồm cả lỗi không liên quan tới bảo trì. Thêm alertname, environment và region nếu cần thu hẹp phạm vi.

Silence có thể được tạo trước thời điểm bắt đầu, có trạng thái pending; khi tới startsAt nó trở thành active và sau endsAt sẽ expired. Hết hạn không làm alert resolved; notification có thể được gửi lại nếu alert vẫn firing và không còn cơ chế suppression nào khác.

## 6. Tạo silence có phạm vi hẹp và có trách nhiệm

Một silence cần thể hiện rõ ai quyết định tạm ngừng notification, vì sao và đến khi nào. Các trường quan trọng:

- **Matchers:** tập điều kiện xác định alert bị ảnh hưởng.
- **StartsAt:** thời điểm silence bắt đầu có hiệu lực.
- **EndsAt:** thời điểm tự hết hạn.
- **CreatedBy:** người hoặc automation tạo silence.
- **Comment:** lý do, change ID, incident ID hoặc liên kết công việc liên quan.

Một ví dụ payload API v2:

~~~json
{
  "matchers": [
    {
      "name": "alertname",
      "value": "CheckoutHighErrorRatio",
      "isRegex": false,
      "isEqual": true
    },
    {
      "name": "service",
      "value": "checkout",
      "isRegex": false,
      "isEqual": true
    },
    {
      "name": "environment",
      "value": "production",
      "isRegex": false,
      "isEqual": true
    }
  ],
  "startsAt": "2026-12-01T02:00:00Z",
  "endsAt": "2026-12-01T02:30:00Z",
  "createdBy": "payments-oncall",
  "comment": "Planned maintenance; change CHG-1234"
}
~~~

Payload minh họa cấu trúc silence của API Alertmanager v2; endpoint và quyền truy cập cần theo cấu hình triển khai. Không đưa token hoặc thông tin xác thực vào payload lưu trong tài liệu hoặc ticket.

Silence nên ngắn hơn hoặc bằng cửa sổ bảo trì được phê duyệt. Nếu công việc kéo dài, owner cần xem xét và gia hạn có chủ đích thay vì tạo silence vô thời hạn. Với một incident đang diễn ra, cần ghi incident ID và người chịu trách nhiệm theo dõi; việc tạm ngừng page không được làm mất trách nhiệm xử lý.

## 7. Regex matcher và phạm vi silence

Regex matcher hữu ích khi cần khớp một nhóm alert có tên theo quy ước, nhưng cũng dễ mở rộng phạm vi ngoài ý muốn. Alertmanager áp dụng regex matcher theo toàn bộ chuỗi, không phải tìm chuỗi con tùy ý.

Ví dụ matcher:

~~~text
alertname=~"Checkout.*"
service="checkout"
environment="production"
~~~

Matcher này khớp các alertname bắt đầu bằng Checkout trong service checkout ở production. Nếu sau này xuất hiện alert CheckoutDataLoss, nó cũng có thể bị silence dù người tạo chỉ định tắt cảnh báo error ratio. Vì vậy, dùng regex chỉ khi nhóm tên có cùng mục đích bảo trì và đã kiểm tra các alert sẽ khớp.

Các quy tắc thực hành:

- Ưu tiên matcher chính xác cho alertname nếu chỉ tạm tắt một loại cảnh báo.
- Thêm service và environment để ngăn ảnh hưởng chéo.
- Thêm region khi chỉ bảo trì một vùng.
- Xem trước các alert khớp trước khi lưu silence.
- Tránh matcher quá rộng như `severity=~".+"` hoặc chỉ `service="checkout"` nếu mục tiêu hẹp hơn.
- Ghi lý do và thời hạn cụ thể để người khác hiểu vì sao notification đang bị tạm ngừng.

Nhiều silence có thể cùng khớp một alert. Hết hạn một silence không làm notification xuất hiện nếu vẫn còn silence khác hoặc alert đang bị inhibition.

## 8. So sánh bằng một tình huống vận hành

Giả sử cluster checkout ở region ap-southeast-1 mất kết nối. Alertmanager nhận:

- `ClusterUnavailable` — critical.
- `NodeNotReady` — warning trên nhiều node.
- `PodNotReady` — warning trên nhiều pod.
- `CheckoutHighErrorRatio` — page do người dùng không thanh toán được.

Có hai quyết định khác nhau:

**Dùng inhibition:** ClusterUnavailable là source; NodeNotReady và PodNotReady trong cùng service/cluster là target. Cảnh báo phụ được ức chế vì chúng mô tả cùng failure domain. CheckoutHighErrorRatio vẫn được gửi nếu nó không thuộc target matcher, vì nó thể hiện tác động trực tiếp tới người dùng.

**Dùng silence:** Đội vận hành có change đã phê duyệt để bảo trì một nhóm node trong 20 phút. Họ tạo silence khớp chính xác các alert node dự kiến trong cluster và region đó, với startsAt/endsAt cùng comment chứa change ID. Các cảnh báo về lỗi thanh toán vẫn tiếp tục được gửi.

Hai cơ chế có thể cùng tồn tại. Một alert target có thể đồng thời khớp silence và inhibition; notification vẫn bị suppression cho tới khi các điều kiện suppression không còn. Vì vậy, khi một alert không được gửi, cần kiểm tra cả silence lẫn inhibition để hiểu nguyên nhân.

## 9. Tương tác với grouping và deduplication

Grouping gom nhiều alert thành một notification group. Inhibition và silence kiểm soát việc notification của alert có được gửi hay không. Deduplication kiểm soát việc gửi lặp theo trạng thái group và lịch gửi. Đây là các cơ chế khác nhau.

| Cơ chế | Tác động | Alert còn tồn tại? |
|---|---|---|
| Grouping | Gom nhiều alert vào một notification | Có |
| Inhibition | Chặn notification của target khi source thỏa điều kiện | Có |
| Silence | Chặn notification của alert khớp matcher trong thời hạn | Có |
| Deduplication | Hạn chế gửi lại notification không có thay đổi cần thông báo | Có |

Một alert bị inhibition vẫn có thể được nhìn thấy trong giao diện Alertmanager và được dùng để điều tra. Một alert bị silence cũng tiếp tục được đánh giá. Không nên xem số notification giảm là bằng chứng số alert firing đã giảm.

Khi thiết kế group_by, giữ các chiều cần thiết để người trực hiểu phạm vi. Khi một alert bị suppression, cần có cách xem nó đang bị silence hay inhibition; nếu template hoặc dashboard chỉ hiển thị alert được gửi, người vận hành có thể không nhận ra các alert phụ vẫn đang firing.

## 10. Điều gì xảy ra khi source phục hồi hoặc silence hết hạn?

Vòng đời của hai cơ chế khác nhau:

- Khi source alert của inhibition không còn firing, điều kiện ức chế không còn được thỏa mãn. Nếu target vẫn firing và không bị suppression bởi rule/silence khác, notification của target có thể được gửi theo lịch xử lý của Alertmanager.
- Khi silence tới endsAt, nó hết hiệu lực tự động. Nếu alert vẫn firing, notification có thể được gửi sau đó.
- Nếu target đã resolved trong lúc bị suppression, không có alert đang firing để gửi page mới; notification resolved phụ thuộc cấu hình và trạng thái group.
- Nếu có nhiều inhibition rule hoặc nhiều silence cùng khớp, alert chỉ hết bị suppression khi không còn điều kiện nào áp dụng.

Do group_wait, group_interval, repeat_interval và trạng thái notification, thời điểm thông báo xuất hiện lại có thể không đúng ngay giây source resolve hoặc silence hết hạn. Hãy kiểm thử hành vi này với phiên bản và cấu hình đang chạy, nhất là các page có mức độ khẩn cấp cao.

Không gia hạn silence chỉ vì notification xuất hiện lại sau khi hết hạn. Trước tiên xác nhận bảo trì còn diễn ra, SLI đang ở trạng thái nào và có cần thay đổi kế hoạch hay không.

## 11. Rủi ro khi inhibition hoặc silence quá rộng

Một quy tắc suppression sai có thể che mất sự cố độc lập. Những lỗi thường gặp:

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Source matcher chỉ chọn severity critical | Một critical bất kỳ có thể ức chế warning không liên quan nếu equal quá rộng/thiếu | Chọn source theo alertname hoặc failure class cụ thể |
| Equal thiếu service/region | Alert ở nhiều phạm vi có thể bị xem là cùng nhóm | Dùng đầy đủ label failure domain |
| Source và target thiếu cùng label | Giá trị rỗng có thể làm phép so khớp rộng hơn dự kiến | Bắt buộc label có giá trị và kiểm thử dữ liệu thiếu |
| Silence chỉ match service | Tắt cả cảnh báo độc lập của service | Thêm alertname, environment, region phù hợp |
| Silence regex quá rộng | Alert mới trong tương lai cũng có thể bị tắt | Ưu tiên matcher chính xác và xem trước phạm vi |
| Silence không có endsAt hợp lý | Bỏ lỡ notification sau bảo trì | Dùng thời hạn ngắn, owner và review |
| Inhibition thay thế việc sửa rule | Cảnh báo phụ vẫn firing nhưng bị che liên tục | Sửa nguyên nhân tạo alert nhiễu và giữ suppression đúng vai trò |
| Không theo dõi alert bị suppression | Đội không biết có cảnh báo nào đang bị chặn | Rà soát trạng thái suppressed và silence định kỳ |

Đặc biệt, không nên tạo inhibition vòng tròn hoặc nhiều rule chồng lấn mà không hiểu quan hệ source/target. Hãy mô hình hóa quan hệ theo một chiều rõ ràng, ví dụ cluster unavailable ức chế node/pod warnings trong cùng cluster.

## 12. Quản lý silence trong bảo trì và incident

Silence là một quyết định vận hành có owner, không phải công cụ để làm sạch dashboard. Trước khi tạo silence:

1. Xác định công việc hoặc incident nào cần tạm ngừng notification.
2. Liệt kê alertname và phạm vi thực sự bị ảnh hưởng.
3. Chọn matcher chính xác, environment và region.
4. Đặt startsAt và endsAt theo cửa sổ đã phê duyệt.
5. Ghi createdBy, comment và change/incident ID.
6. Xem trước alert đang khớp và xác nhận không bao gồm page độc lập.
7. Thông báo cho đội trực liên quan theo quy trình nội bộ.
8. Theo dõi công việc và gỡ silence sớm nếu bảo trì kết thúc trước hạn.

Khi incident đang diễn ra, chỉ silence các notification lặp đã được tiếp nhận nếu có lý do rõ. Giữ các cảnh báo thể hiện thay đổi impact hoặc failure domain mới. Nếu cần giảm lặp, có thể điều chỉnh repeat_interval, grouping hoặc receiver deduplication thay vì tạo silence rộng.

Sau khi công việc kết thúc, xác nhận silence đã hết hạn hoặc được kết thúc, kiểm tra alert còn firing và đối chiếu SLI. Một silence hết hạn không tự đóng incident; người chịu trách nhiệm vẫn phải xác nhận dịch vụ phục hồi.

## 13. Kiểm thử inhibition bằng các cặp source/target

Trước khi đưa rule vào production, tạo dữ liệu thử nghiệm cho từng trường hợp:

| Source alert | Target alert | Label scope | Kết quả mong đợi |
|---|---|---|---|
| ClusterUnavailable firing | NodeNotReady warning | Cùng service và cluster | Target bị ức chế |
| ClusterUnavailable firing | NodeNotReady warning | Khác cluster | Target vẫn được gửi |
| RegionUnavailable firing | CheckoutLatencyHigh | Khác region | Không ức chế |
| Source resolved | Target vẫn firing | Cùng scope | Target không còn bị rule đó ức chế |
| Source matcher không khớp | Target firing | Cùng scope | Target được gửi |
| Source và target thiếu region | Equal có region | Giá trị thiếu ở cả hai | Phải kiểm tra; không giả định đây là ranh giới an toàn |
| Một target khớp nhiều inhibition rule | Nhiều source | Cùng/khác scope | Xác nhận chính xác rule nào đang áp dụng |

Cần kiểm tra cả alert source và target có labels thực tế giống với schema dự kiến. Một rule parse thành công không chứng minh matcher chọn đúng alert hoặc equal giới hạn đúng phạm vi.

## 14. Kiểm thử silence và vòng đời thời hạn

Silence cần được kiểm tra theo thời gian và matcher:

| Trường hợp | Kết quả cần xác minh |
|---|---|
| Alert khớp tất cả matcher trong khoảng active | Notification bị suppression |
| Alert không khớp một matcher | Notification vẫn được xử lý |
| Silence có startsAt trong tương lai | Chưa suppression trước thời điểm bắt đầu |
| Silence hết endsAt | Tự hết hiệu lực |
| Alert vẫn firing khi silence hết hạn | Notification có thể được gửi lại theo lịch group |
| Hai silence cùng khớp | Alert tiếp tục bị suppression cho tới khi cả hai không còn hiệu lực |
| Silence regex | Chỉ các alert khớp toàn bộ regex và matcher khác bị tác động |
| Alertname/service/region đổi | Kiểm tra silence cũ còn khớp không |
| Alert resolved trong thời gian silence | Trạng thái resolved và lịch sử được hiển thị đúng |

Sử dụng staging hoặc receiver thử nghiệm để tránh page ngoài ý muốn. Kiểm tra silence qua giao diện/API và xác nhận createdBy, comment, startsAt, endsAt cùng danh sách alert khớp.

## 15. Kiểm tra cấu hình và vận hành hằng ngày

Một quy trình review nên bao gồm:

- Xác thực cấu hình Alertmanager bằng công cụ phù hợp phiên bản, ví dụ `amtool check-config alertmanager.yml`.
- Kiểm tra source_matchers, target_matchers và equal của từng inhibition rule.
- Xác nhận các label dùng trong equal có mặt, không rỗng và có vocabulary thống nhất.
- Kiểm tra route và group_by để hiểu notification sẽ được gom như thế nào.
- Rà soát silence đang pending/active, owner, comment và thời hạn.
- Tìm silence rộng, regex khó giải thích hoặc thời gian kéo dài bất thường.
- Theo dõi alert bị inhibited/silenced nhưng vẫn firing.
- Kiểm thử notification khi source resolve hoặc silence hết hạn.
- Đối chiếu với SLI/SLO để bảo đảm suppression không che sự cố người dùng.

Nên có báo cáo định kỳ về silence sắp hết hạn, silence không có owner rõ, silence bao phủ nhiều alertname và alert bị suppression kéo dài. Với inhibition, cần review khi thay đổi label schema, severity vocabulary, service topology hoặc failure domain.

## 16. Quy trình chọn đúng cơ chế

Khi một notification có vẻ dư thừa, hãy đi theo các câu hỏi:

1. Có một alert nguồn đang firing và giải thích được các alert phụ trong cùng failure domain không? Nếu có, cân nhắc inhibition.
2. Có một hoạt động bảo trì hoặc điều tra có chủ đích cần tạm ngừng notification không? Nếu có, cân nhắc silence.
3. Nếu chỉ muốn gom các alert liên quan vào một thông báo, grouping có đủ không?
4. Nếu notification lặp do retry hoặc receiver timeout, cần deduplication/idempotency ở lớp nhận không?
5. Các alert bị suppression có còn cần hiển thị để điều tra và theo dõi SLO không?
6. Có owner, phạm vi, thời hạn và cách xác minh sau suppression không?

Ví dụ: nhiều PodNotReady cùng cluster do ClusterUnavailable thì inhibition phù hợp. Bảo trì một region trong 20 phút thì silence hẹp theo alertname/service/region và thời hạn phù hợp. Nhiều instance cùng phát một loại alert nhưng cần một notification tổng hợp thì grouping phù hợp. Receiver nhận lặp cùng event thì xử lý idempotency.

## 17. Checklist trước khi áp dụng suppression

**Đối với inhibition:**

- Source alert đại diện cho failure domain hoặc nguyên nhân đủ tin cậy?
- Target alert thực sự là cảnh báo phụ trong phạm vi đó?
- Source và target có cùng labels trong equal?
- Labels có bị thiếu, rỗng hoặc không nhất quán?
- Rule có thể ức chế cảnh báo độc lập không?
- Đã thử trường hợp khác service, region, cluster và environment?
- Có thể quan sát alert target vẫn firing khi bị ức chế?

**Đối với silence:**

- Matcher có giới hạn đúng alertname/service/environment/region?
- Regex có thể khớp alert mới ngoài dự kiến?
- startsAt và endsAt có đúng cửa sổ được duyệt?
- Có createdBy, comment, owner và change/incident ID?
- Có kiểm tra danh sách alert khớp trước khi lưu?
- Có quy trình theo dõi và kết thúc silence?
- Sau khi hết hạn có xác minh alert và SLI không?

Inhibition và silence đều giúp giảm notification, nhưng cần được dùng theo đúng ngữ cảnh. Inhibition biểu diễn quan hệ giữa một alert nguồn và các alert đích trong cùng failure domain; silence biểu diễn quyết định tạm ngừng notification với matcher và thời hạn rõ ràng. Khi label được chuẩn hóa, phạm vi được giới hạn, owner chịu trách nhiệm và hành vi được kiểm thử cả lúc bắt đầu lẫn lúc kết thúc suppression, đội vận hành có thể giảm nhiễu mà vẫn giữ khả năng phát hiện sự cố quan trọng.
