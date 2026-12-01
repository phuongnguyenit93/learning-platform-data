# Quản lý cảnh báo đang tồn tại khi khởi động lại hệ thống

Khởi động lại Prometheus, Alertmanager hoặc một thành phần trong đường truyền thông báo có thể xảy ra trong lúc cảnh báo đang ở trạng thái Pending hoặc Firing. Sau khi hệ thống hoạt động trở lại, đội trực cần biết cảnh báo nào vẫn còn hiệu lực, cảnh báo nào đã phục hồi, silence nào còn áp dụng và liệu notification có bị gửi lặp hay bị bỏ lỡ hay không. Nếu không quản lý vòng đời trạng thái qua restart, một lần bảo trì có thể tạo ra hàng loạt page trùng lặp hoặc khiến một sự cố đang diễn ra bị hiểu nhầm là đã kết thúc.

Trong module DEVOPS_ALERTING_STRATEGY, quản lý cảnh báo qua restart là một phần của độ tin cậy vận hành. Cần phân biệt trạng thái đánh giá rule trong Prometheus, trạng thái notification trong Alertmanager và trạng thái xử lý sự cố của đội trực. Mỗi lớp có dữ liệu lưu trữ, cơ chế phục hồi và giới hạn riêng. Bài học này trình bày cách chuẩn bị persistence, khởi động lại an toàn, xác minh cảnh báo sau restart và kiểm thử các tình huống mất trạng thái.

## 1. Phân biệt trạng thái rule, alert và incident

Một cảnh báo đi qua nhiều thành phần. Mỗi thành phần quản lý một phần vòng đời:

| Lớp | Trạng thái hoặc dữ liệu | Câu hỏi sau restart |
|---|---|---|
| Prometheus rule evaluation | Inactive, Pending, Firing; thời điểm điều kiện bắt đầu đúng | Rule có tiếp tục tính đúng và giữ thời gian Pending phù hợp không? |
| Alert payload | Labels, annotations, startsAt, endsAt và trạng thái gửi | Alert có còn cùng danh tính và còn hiệu lực không? |
| Alertmanager | Alert groups, silences, notification log và lịch gửi | Silence còn tồn tại? Notification có bị gửi lặp không? |
| On-call / incident process | Người nhận, acknowledgement, owner, timeline và hành động đã thực hiện | Đội trực có còn biết ai đang xử lý và bước tiếp theo là gì không? |

Prometheus quyết định điều kiện alert có đúng dựa trên rule và dữ liệu metrics. Alertmanager nhận alert, gom nhóm, áp dụng silence/inhibition và gửi notification. Hệ thống quản lý incident hoặc quy trình on-call lưu việc ai đã nhận xử lý và sự cố đang ở bước nào.

Trạng thái Firing trong Prometheus không đồng nghĩa người trực đã nhận page. Một notification đã gửi cũng không đồng nghĩa incident đã được khắc phục. Khi khởi động lại, cần kiểm tra riêng từng lớp thay vì chỉ nhìn dashboard có màu xanh hoặc thấy process đã chạy.

## 2. Vòng đời Pending, Firing và Resolved

Một alert rule thông thường đi qua các trạng thái:

1. **Inactive:** biểu thức không thỏa điều kiện hoặc không có alert instance tương ứng.
2. **Pending:** biểu thức đúng nhưng chưa đủ thời gian duy trì trong trường for.
3. **Firing:** điều kiện đã duy trì đủ thời gian và alert được gửi tới Alertmanager.
4. **Resolved:** điều kiện không còn đúng; alert được đánh dấu kết thúc và trạng thái resolved có thể được gửi tới Alertmanager theo cấu hình.

Ví dụ:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          sum(rate(http_requests_total{
            service="checkout",
            outcome="bad"
          }[5m]))
          /
          clamp_min(
            sum(rate(http_requests_total{
              service="checkout",
              outcome=~"good|bad"
            }[5m])),
            0.000001
          ) > 0.02
        for: 10m
        labels:
          severity: page
          service: checkout
          team: payments
~~~

Trong ví dụ, điều kiện phải đúng liên tục 10 phút trước khi chuyển sang Firing. Nếu Prometheus restart khi alert đang Pending, kết quả sau restart phụ thuộc vào khả năng khôi phục trạng thái, dữ liệu TSDB và cấu hình/phiên bản đang chạy. Nếu trạng thái Pending không được khôi phục, thời gian for có thể được tính lại từ đầu, khiến cảnh báo phát muộn hơn dự kiến.

Nếu alert đang Firing trước restart, rule sẽ được đánh giá lại sau khi Prometheus hoạt động. Nếu điều kiện vẫn đúng, alert cần tiếp tục xuất hiện với cùng danh tính. Nếu điều kiện đã phục hồi trong thời gian ngừng hoạt động, lần đánh giá sau restart có thể cho kết quả Resolved. Cần xác minh hành vi thực tế trong phiên bản và cấu hình triển khai thay vì giả định mọi trạng thái luôn được khôi phục giống hệt.

## 3. Dữ liệu nào cần được lưu bền vững?

### Prometheus

Prometheus lưu dữ liệu metrics trong TSDB và dùng dữ liệu trạng thái nội bộ để hỗ trợ khôi phục alert rule. Series nội bộ ALERTS phản ánh trạng thái alert; ALERTS_FOR_STATE được dùng trong cơ chế khôi phục trạng thái alert qua restart ở các phiên bản hỗ trợ.

Khả năng khôi phục phụ thuộc vào việc dữ liệu TSDB còn tồn tại, thời điểm restart, khoảng outage và các tùy chọn khôi phục trạng thái của phiên bản Prometheus. Nếu container bị thay mới nhưng thư mục TSDB không được mount vào persistent volume, dữ liệu và trạng thái cần thiết có thể mất. Khi đó alert Pending có thể bắt đầu lại thời gian for, còn lịch sử metrics trong local TSDB có thể không còn đầy đủ.

Các điểm cần bảo đảm:

- Thư mục TSDB nằm trên persistent volume có vòng đời độc lập với container.
- Quyền sở hữu và quyền ghi của user chạy Prometheus được giữ đúng sau khi mount.
- Dung lượng, retention và tốc độ ghi đáp ứng nhu cầu vận hành.
- Snapshot và backup được kiểm tra khả năng restore.
- Tùy chọn phục hồi alert state được xem theo đúng phiên bản Prometheus đang triển khai.
- Không xóa hoặc thay mới data directory trong một lần restart thông thường.

### Alertmanager

Alertmanager cần lưu trạng thái silence và notification log (nflog) trên storage bền vững. Notification log giúp hệ thống biết notification nào đã được gửi để kiểm soát gửi lặp theo chính sách repeat interval và grouping. Silences lưu thông tin người tạo, matcher, thời gian bắt đầu/kết thúc và lý do ức chế thông báo.

Nếu Alertmanager chạy trong container mà data directory không nằm trên persistent volume, một lần thay container có thể làm mất silences và notification log. Hệ quả có thể gồm:

- Silence đang dùng cho bảo trì biến mất, khiến alert đang hoạt động được gửi lại.
- Notification log mất, khiến notification được gửi lại dù trước restart đã gửi.
- Trạng thái giữa các replica không đồng nhất nếu mỗi replica không có storage riêng ổn định.
- Đội trực khó giải thích vì sao cùng một alert xuất hiện lại sau restart.

Trong triển khai HA, mỗi replica cần storage bền vững riêng theo mô hình được hỗ trợ. Không mount cùng một thư mục dữ liệu ghi đồng thời cho nhiều replica trừ khi tài liệu của phiên bản và storage backend xác nhận cách đó được hỗ trợ. HA gossip/cluster giúp đồng bộ thông tin giữa các node nhưng không thay thế persistence của từng node.

## 4. Phân biệt restart process, restart node và mất storage

Các tình huống khởi động lại có mức rủi ro khác nhau:

| Tình huống | Dữ liệu có thể còn | Rủi ro chính |
|---|---|---|
| Restart process, giữ nguyên data directory | TSDB, silence và notification log tùy thành phần | Khoảng ngừng đánh giá hoặc gửi notification |
| Thay container, giữ persistent volume | Dữ liệu được giữ nếu mount đúng đường dẫn | Sai quyền, sai mount path hoặc sai phiên bản |
| Thay node, gắn lại volume | Có thể khôi phục nếu volume còn nguyên và nhất quán | Thời gian attach, filesystem recovery, dữ liệu mới nhất |
| Xóa hoặc tạo mới data directory | Trạng thái local có thể mất | Alert state, silence và notification dedup bị mất |
| Mất toàn bộ replica HA | Phụ thuộc storage và khả năng khôi phục từng node | Gián đoạn gửi, trạng thái phân tán và notification trùng |
| Restore snapshot cũ | Trạng thái quay về thời điểm snapshot | Alert/notification mới hơn snapshot có thể bị gửi lại |

Không nên gọi mọi trường hợp là “restart bình thường”. Thay process với volume còn nguyên khác hoàn toàn với việc tạo data directory mới. Runbook phải nêu rõ thao tác nào được phép và cách xác nhận storage đã được gắn đúng trước khi service nhận traffic.

## 5. Giữ danh tính alert ổn định qua restart

Alertmanager nhận diện alert dựa trên tập labels. Nếu labels thay đổi sau restart, hệ thống có thể xem alert là một alert instance khác. Ví dụ, thêm pod name, container ID hoặc timestamp vào labels khiến cùng một vấn đề có fingerprint mới sau khi workload được tạo lại.

Các nguyên tắc:

- Giữ labels định danh ổn định như alertname, service, region, environment và team.
- Không đưa timestamp, request ID, pod UID hoặc giá trị ngẫu nhiên vào labels.
- Dùng annotations cho mô tả thay đổi theo thời gian như giá trị hiện tại, liên kết dashboard hoặc thông tin điều tra.
- Đảm bảo label service/region được gắn nhất quán trước và sau restart.
- Kiểm tra external labels của Prometheus để nhận diện nguồn gửi alert trong hệ thống nhiều cluster.

Một alert identity ổn định giúp Alertmanager tiếp tục nhận biết cùng một vấn đề và áp dụng grouping, inhibition, silence và notification log đúng như mong đợi. Nếu đổi label schema trong lúc restart, cần xem đó là thay đổi cấu hình có ảnh hưởng đến vòng đời alert và kiểm thử riêng.

## 6. Khởi động lại Prometheus khi Alertmanager vẫn hoạt động

Khi chỉ restart Prometheus, Alertmanager có thể tiếp tục chạy và giữ các alert đã nhận cho đến khi chúng được cập nhật hoặc hết hạn theo thông tin thời gian của alert và cấu hình liên quan. Trong thời gian Prometheus không gửi cập nhật, trạng thái Alertmanager quan sát được có thể không phản ánh ngay trạng thái mới nhất của dịch vụ.

Trình tự vận hành gợi ý:

1. Kiểm tra Prometheus có persistent volume và rule files hiện hành.
2. Ghi lại alert đang Pending/Firing và các SLO quan trọng trước restart.
3. Xác nhận Alertmanager còn hoạt động và Prometheus có thể kết nối tới các endpoint Alertmanager.
4. Restart Prometheus theo cơ chế của môi trường triển khai.
5. Chờ readiness và rule evaluation hoàn tất.
6. Kiểm tra targets, rule health, query health và các alert đang active.
7. Xác minh alert đang xảy ra tiếp tục có cùng labels và thời điểm bắt đầu hợp lý.
8. Kiểm tra Alertmanager nhận được cập nhật và notification không bị lặp bất thường.
9. Đối chiếu với SLI thực tế và dashboard của dịch vụ.

Không xóa TSDB để “làm sạch” trạng thái khi restart. Nếu cần thay data directory hoặc restore snapshot, đó là một thao tác phục hồi dữ liệu riêng cần kế hoạch, người chịu trách nhiệm và kiểm tra sau restore.

## 7. Khởi động lại Alertmanager khi Prometheus vẫn hoạt động

Khi Alertmanager restart, Prometheus có thể tiếp tục đánh giá rule và gửi alert tới Alertmanager sau khi endpoint sẵn sàng. Trong HA, cần bảo đảm các node còn lại đủ khả năng nhận notification và trạng thái cluster được đồng bộ.

Trình tự gợi ý cho một replica:

1. Xác nhận các replica khác đang healthy và có thể nhận traffic.
2. Kiểm tra storage volume của replica sắp restart được gắn đúng.
3. Xem trạng thái cluster và các silence/notification log quan trọng.
4. Restart một replica tại một thời điểm.
5. Chờ replica join lại cluster và trạng thái peer ổn định.
6. Xác nhận Prometheus gửi alert tới endpoint của replica.
7. Kiểm tra silence còn tồn tại, notification log được đọc và alert groups được tái lập.
8. Quan sát notification trong một khoảng đủ dài để phát hiện gửi lặp hoặc mất thông báo.
9. Chỉ tiếp tục với replica tiếp theo khi replica hiện tại healthy.

Không restart đồng thời mọi replica nếu mục tiêu là duy trì khả năng gửi notification. Với một Alertmanager đơn lẻ, hãy chuẩn bị thời gian gián đoạn, kiểm tra persistence và bảo đảm Prometheus tiếp tục retry/gửi lại alert theo cơ chế của phiên bản đang dùng.

## 8. Khôi phục silence và maintenance window

Silence được dùng để ngừng gửi notification cho alert khớp với các matcher trong một khoảng thời gian. Nó không dừng rule evaluation và không làm alert chuyển sang Inactive. Sau restart, cần xác minh silence còn tồn tại và matcher vẫn khớp với labels hiện tại.

Một silence nên có:

- Matcher đủ hẹp, ví dụ service=checkout và environment=production.
- Người tạo hoặc owner chịu trách nhiệm.
- Lý do bảo trì hoặc điều tra.
- Thời điểm bắt đầu và kết thúc rõ ràng.
- Liên kết ticket/change hoặc incident liên quan nếu có.

Không dùng silence không thời hạn để che một alert chưa được xử lý. Nếu storage bị mất, silence có thể biến mất và alert được gửi lại. Nếu restore snapshot cũ, silence đã hết hạn hoặc được tạo sau snapshot có thể không còn trạng thái đúng. Sau restart cần kiểm tra danh sách silence và thời hạn của chúng.

Ví dụ tạo silence có phạm vi cụ thể qua giao diện hoặc API của Alertmanager cần theo đúng quyền và quy trình tổ chức. Không nên sao chép một silence cũ rồi kéo dài thời hạn mà không xác nhận sự cố/bảo trì vẫn còn.

## 9. Notification log, grouping và nguy cơ gửi trùng

Alertmanager grouping gom các alert có cùng group labels thành một notification group. Notification log ghi nhận notification đã gửi để quyết định khi nào cần gửi lại theo group interval và repeat interval. Khi Alertmanager restart, group được tái tạo từ alert đang nhận; hành vi gửi tiếp phụ thuộc notification log, storage, thời điểm restart và trạng thái notification pipeline.

Các nguyên nhân gửi lặp thường gặp:

- Notification log bị mất do data directory không persistent.
- Alert labels thay đổi khiến fingerprint hoặc group key thay đổi.
- Grouping labels thay đổi trong lúc triển khai cấu hình.
- Restore snapshot cũ làm mất bản ghi notification gần đây.
- Receiver retry hoặc timeout khiến hệ thống không chắc bên nhận đã xử lý notification trước đó.
- Nhiều replica không có trạng thái HA hoặc storage nhất quán theo cách triển khai được hỗ trợ.

Không thể bảo đảm exactly-once delivery chỉ bằng Alertmanager. Receiver có thể đã nhận request nhưng phản hồi bị mất, khiến sender retry. Hệ thống nhận notification nên hỗ trợ idempotency hoặc deduplication theo alert fingerprint, group key và thời điểm/sự kiện phù hợp. Người trực cũng cần xem alert identity và incident ID để tránh tạo nhiều incident cho cùng một vấn đề.

## 10. Xử lý alert Pending/Firing khi dữ liệu bị gián đoạn

Trong lúc Prometheus restart hoặc telemetry bị mất, rule có thể không được đánh giá trong một khoảng thời gian. Sau khi khởi động, cần phân biệt:

- Điều kiện vẫn đúng và alert cần tiếp tục Firing.
- Điều kiện đã phục hồi trong thời gian outage.
- Không có dữ liệu để đánh giá điều kiện.
- Rule hoặc query lỗi nên không thể xác định trạng thái.
- Alert Pending cần khôi phục thời gian duy trì hoặc bắt đầu lại theo chính sách.

Đừng coi query trả về vector rỗng là giá trị 0. Với rule error ratio, không có request có thể khiến biểu thức không trả kết quả. Với metric mất hoàn toàn, rule có thể không tạo alert cho vấn đề telemetry. Nên có alert độc lập cho scrape failure, target biến mất, heartbeat mất và rule evaluation failure.

Các tùy chọn như for và keep_firing_for có tác động khác nhau:

- for yêu cầu điều kiện tồn tại đủ lâu trước khi chuyển Pending sang Firing.
- keep_firing_for giữ alert ở trạng thái Firing thêm một khoảng sau khi điều kiện không còn đúng, giúp giảm flapping hoặc mất dữ liệu ngắn.
- Cơ chế phục hồi trạng thái qua restart là một phần riêng của Prometheus và phụ thuộc dữ liệu trạng thái, phiên bản cùng cấu hình.

Không dùng keep_firing_for để thay thế persistence hoặc khôi phục Pending state. Cần kiểm thử cả điều kiện alert thực sự phục hồi lẫn tình huống telemetry bị mất.

## 11. Trình tự restart an toàn cho hệ thống nhiều thành phần

Một lần restart có thể tác động tới Prometheus, Alertmanager, exporters, service discovery, notification receiver và dashboard. Hãy chia thao tác thành các bước có thể xác minh:

~~~text
Trước restart
   |
   v
Ghi nhận alert, silence, rule và storage
   |
   v
Xác nhận HA / receiver / volume
   |
   v
Restart từng thành phần theo kế hoạch
   |
   v
Chờ readiness và kết nối trở lại
   |
   v
Kiểm tra rule evaluation và active alerts
   |
   v
Kiểm tra silence, grouping, notification log
   |
   v
Gửi alert thử nghiệm và xác nhận receiver
   |
   v
Đối chiếu SLI thực tế, đóng change
~~~

Không có thứ tự restart duy nhất phù hợp cho mọi kiến trúc. Nếu Alertmanager là thành phần đơn lẻ, cần lên lịch gián đoạn notification và xác nhận Prometheus tiếp tục gửi alert sau khi nó trở lại. Nếu có HA, duy trì đủ replica healthy trong toàn bộ quá trình. Nếu restart Prometheus, kiểm tra Alertmanager vẫn giữ được trạng thái alert đang nhận và không coi việc mất cập nhật ngắn là sự cố mới.

Với mỗi bước, xác định điều kiện tiếp tục và điều kiện dừng. Ví dụ, không restart replica kế tiếp khi peer cluster chưa ổn định; không kết thúc bảo trì nếu notification receiver chưa nhận được test alert; không đánh dấu hoàn tất nếu alert đang Firing đã biến mất mà chưa có bằng chứng SLI phục hồi.

## 12. Kiểm tra readiness và health sau khi khởi động

Process đang chạy chưa đủ chứng minh hệ thống cảnh báo sẵn sàng. Kiểm tra từng lớp:

| Thành phần | Kiểm tra | Dấu hiệu cần xác nhận |
|---|---|---|
| Prometheus | HTTP readiness/health, TSDB status, targets | Query và rule evaluation hoạt động |
| Rule engine | Rule health, evaluation duration, evaluation failures | Không có lỗi tải hoặc thực thi rule |
| Alertmanager | Health endpoint và cluster status | Replica healthy, peer ổn định |
| Storage | Volume mount, quyền ghi, dung lượng | Dữ liệu cũ còn và ghi mới được |
| Notification receiver | Test endpoint hoặc synthetic notification | Nhận được notification và phản hồi đúng |
| On-call integration | Acknowledgement hoặc test event | Đúng đội và đúng lịch trực |
| Dashboard | Query SLI và alert state | Có dữ liệu mới và lịch sử đủ để đối chiếu |

Một số endpoint health chỉ xác nhận process hoặc HTTP handler hoạt động. Chúng không xác nhận rule đã đánh giá xong, Alertmanager đã join cluster hay receiver có thể nhận notification. Hãy kết hợp health check kỹ thuật với một test alert end-to-end.

## 13. Ví dụ cấu hình persistence

Ví dụ dưới đây minh họa cách mount data directory bền vững cho Prometheus và Alertmanager bằng Compose. Đường dẫn, user, retention, version và tài nguyên phải được điều chỉnh theo môi trường triển khai:

~~~yaml
services:
  prometheus:
    image: prom/prometheus:VERSION_PINNED
    command:
      - "--config.file=/etc/prometheus/prometheus.yml"
      - "--storage.tsdb.path=/prometheus"
      - "--storage.tsdb.retention.time=15d"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    restart: unless-stopped

  alertmanager:
    image: prom/alertmanager:VERSION_PINNED
    command:
      - "--config.file=/etc/alertmanager/alertmanager.yml"
      - "--storage.path=/alertmanager"
    volumes:
      - ./alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro
      - alertmanager-data:/alertmanager
    restart: unless-stopped

volumes:
  prometheus-data:
  alertmanager-data:
~~~

Tên VERSION_PINNED là placeholder, không phải tag image hợp lệ để chạy nguyên văn. Hãy pin phiên bản đã được kiểm thử, quản lý backup và xác nhận tương thích khi nâng cấp. Named volume giúp dữ liệu sống lâu hơn container, nhưng vẫn cần backup và quy trình restore. Không xem volume local của một host là phương án dự phòng cho mất toàn bộ host.

Trong Kubernetes, dùng StatefulSet và persistent volume claim phù hợp cho các thành phần cần lưu trạng thái. Kiểm tra storage class, reclaim policy, access mode, snapshot và cách gắn lại volume khi pod được lập lịch sang node khác. Tránh dùng emptyDir cho dữ liệu cần tồn tại qua việc thay pod.

## 14. Runbook xử lý cảnh báo sau restart

Khi alert xuất hiện lại hoặc biến mất sau restart, người trực nên đi theo trình tự:

1. **Xác định thành phần đã restart:** Prometheus, Alertmanager, receiver hay toàn bộ node.
2. **Kiểm tra thời điểm:** so sánh thời gian restart với startsAt, endsAt, thời điểm notification và lịch bảo trì.
3. **Xác minh storage:** volume có được mount đúng không, data directory có dữ liệu trước restart không, có lỗi permission hoặc restore không?
4. **Kiểm tra rule:** rule có được load, evaluation có thành công và query có trả dữ liệu không?
5. **Kiểm tra danh tính:** alert labels trước/sau có thay đổi làm tạo fingerprint mới không?
6. **Kiểm tra Alertmanager:** silences, alert groups, peer status và notification log có hợp lý không?
7. **Kiểm tra receiver:** notification đã tới chưa, có retry hoặc dedup ở phía nhận không?
8. **Đối chiếu SLI:** xác nhận sự cố thực sự còn hay đã phục hồi bằng metrics, logs, traces và kiểm tra người dùng.
9. **Cập nhật incident:** giữ owner, acknowledgement và timeline trong hệ thống incident/on-call.
10. **Kết thúc thay đổi:** chỉ đóng change khi alert path hoạt động và trạng thái cảnh báo được giải thích.

Nếu alert biến mất nhưng SLI vẫn xấu, xem đó là vấn đề chưa được giải quyết. Nếu alert gửi lặp nhưng cùng fingerprint và cùng incident, deduplicate theo quy trình; không tắt cảnh báo chỉ để làm sạch notification. Nếu silence mất, tạo lại silence có phạm vi hẹp và thời hạn rõ sau khi xác minh quyền hạn.

## 15. Kiểm thử restart trước khi áp dụng production

Một bài kiểm thử nên bao phủ từng lớp trạng thái:

| Kịch bản | Cách thử | Kết quả cần xác minh |
|---|---|---|
| Prometheus restart khi alert Pending | Làm điều kiện đúng một phần thời gian for rồi restart | Thời gian Pending được khôi phục hoặc bắt đầu lại đúng chính sách |
| Prometheus restart khi alert Firing | Duy trì lỗi qua restart | Alert tiếp tục được đánh giá và gửi với danh tính ổn định |
| Alert phục hồi trong outage | Làm SLI trở lại bình thường khi Prometheus ngừng | Sau restart alert được resolve theo trạng thái mới |
| Alertmanager restart, volume còn | Tạo silence và gửi notification trước restart | Silence và notification log được phục hồi |
| Alertmanager restart, volume mất trong môi trường thử | Thử có kiểm soát trong staging | Xác nhận rủi ro mất silence/dedup và hành vi gửi lại |
| Một replica HA restart | Dừng một node tại một thời điểm | Các node còn lại tiếp tục nhận alert và cluster hội tụ |
| Receiver timeout | Giả lập receiver chậm hoặc mất phản hồi | Retry không tạo incident trùng ngoài chính sách |
| Label thay đổi | Thay đổi label có kiểm soát trong staging | Nhận biết alert fingerprint/group key mới |
| Missing telemetry | Ngắt scrape hoặc heartbeat | Alert mất telemetry độc lập được kích hoạt |

Dùng dữ liệu giả lập và receiver thử nghiệm để tránh đánh thức on-call production ngoài kế hoạch. Không xóa volume production để kiểm thử mất trạng thái. Nếu cần kiểm tra trường hợp mất storage, dùng môi trường staging hoặc bản sao dữ liệu có thể phục hồi.

Với Prometheus, dùng promtool check rules và promtool test rules để xác minh rule, sau đó thực hiện restart test ở môi trường đại diện. Với Alertmanager, kiểm tra cấu hình, silence lifecycle, notification log và hành vi HA theo phiên bản đang chạy. Ghi nhận cả kết quả mong đợi và giới hạn đã biết.

## 16. Theo dõi sức khỏe của chính hệ thống cảnh báo

Hệ thống cảnh báo cần có giám sát riêng để đội vận hành biết khi đường truyền cảnh báo bị lỗi. Một số tín hiệu nên theo dõi:

- Prometheus scrape failures và target availability.
- Rule evaluation failures và evaluation duration.
- Số alert Pending/Firing theo service và severity.
- Alertmanager notification failures, retry và số notification gửi thành công.
- Cluster peer health và thời gian hội tụ.
- Storage volume usage, write errors và snapshot age.
- Thời gian từ alert firing tới receiver acknowledgement.
- Số notification trùng hoặc bị deduplicate ở phía nhận.

Không nên chỉ giám sát Alertmanager bằng một alert do chính Alertmanager gửi qua cùng một đường truyền. Cần một cơ chế kiểm tra độc lập, ví dụ synthetic notification từ hệ thống bên ngoài hoặc health check của nền tảng giám sát. Nếu toàn bộ đường truyền chính bị gián đoạn, cảnh báo về sự gián đoạn đó phải có một kênh thay thế.

## 17. Checklist trước và sau restart

**Trước restart:**

- Ghi lại alert đang Pending/Firing và các incident liên quan.
- Kiểm tra Prometheus TSDB và Alertmanager data directory nằm trên persistent storage.
- Xác nhận volume, quyền ghi, dung lượng và backup.
- Ghi nhận silence đang hoạt động, owner và thời hạn.
- Kiểm tra HA replica, receiver và lịch trực.
- Pin phiên bản và chuẩn bị rollback nếu cấu hình hoặc binary có vấn đề.

**Sau restart:**

- Xác nhận process, readiness và storage mount.
- Xác nhận Prometheus targets và rule evaluations healthy.
- Kiểm tra alert đang active có labels và trạng thái hợp lý.
- Xác nhận Alertmanager peer, silence và notification log.
- Gửi test alert qua đúng receiver và xác nhận acknowledgement.
- Đối chiếu SLI thực tế với alert state.
- Kiểm tra duplicate/missing notification và cập nhật incident timeline.
- Chỉ đóng change khi đường truyền cảnh báo đã được xác minh.

Quản lý cảnh báo qua restart đòi hỏi bảo vệ dữ liệu trạng thái, giữ danh tính alert ổn định và kiểm tra riêng từng lớp trong đường truyền. Khi Prometheus khôi phục rule state đúng cách, Alertmanager giữ được silence và notification log, receiver hỗ trợ deduplication và đội trực đối chiếu với SLI thực tế, việc khởi động lại hệ thống sẽ ít tạo nhiễu hơn và không làm mất dấu sự cố đang diễn ra.
