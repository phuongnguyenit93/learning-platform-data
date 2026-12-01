# Tránh cảnh báo trùng giữa nền tảng và ứng dụng

Một dịch vụ đang lỗi có thể đồng thời phát ra nhiều tín hiệu: ứng dụng báo tỷ lệ lỗi tăng, cơ sở dữ liệu báo cạn kết nối, Kubernetes báo pod không sẵn sàng và nền tảng hạ tầng báo node thiếu tài nguyên. Các tín hiệu này có thể cùng xuất phát từ một nguyên nhân, nhưng chúng không nhất thiết là những cảnh báo trùng nhau. Nếu mỗi tầng đều gửi một page độc lập, đội trực nhận nhiều thông báo cho cùng một tác động. Nếu gom hoặc ức chế quá rộng, cảnh báo về ảnh hưởng thật tới người dùng có thể biến mất.

Trong `DEVOPS_ALERTING_STRATEGY`, mục tiêu là thiết kế cảnh báo có thể hành động dựa trên sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Vì vậy, cần phân biệt tín hiệu nền tảng với tín hiệu ứng dụng, quy định rõ quyền sở hữu, xác định đâu là bản sao và đâu là bằng chứng bổ sung, rồi dùng grouping, inhibition và định tuyến để giảm số lần đánh thức mà vẫn giữ đầy đủ dữ liệu điều tra.

Sau bài học này, người học có thể:

- Nhận diện cảnh báo trùng, cảnh báo tương quan và cảnh báo bổ sung giữa các tầng.
- Phân công một chủ sở hữu và một hành động chính cho mỗi điều kiện cần page.
- Chuẩn hóa nhãn và metadata để định tuyến, gom nhóm và tương quan alert.
- Thiết kế grouping, deduplication và inhibition có phạm vi rõ ràng.
- Giữ cảnh báo SLO về tác động người dùng trong khi giảm page lặp từ hạ tầng và ứng dụng.
- Kiểm thử đường truyền đa tầng, xác nhận không page trùng và không làm mất tín hiệu quan trọng.

## 1. Phân biệt cảnh báo trùng với cảnh báo tương quan

Trước khi cấu hình giảm nhiễu, hãy xác định mối quan hệ giữa các tín hiệu. Có ba trường hợp thường gặp.

| Loại tín hiệu | Đặc điểm | Cách xử lý phù hợp |
|---|---|---|
| **Trùng lặp (duplicate)** | Hai rule hoặc hai hệ thống phát hiện cùng một điều kiện, trên cùng đối tượng, cùng ngữ nghĩa và cùng khoảng thời gian; cả hai dẫn tới một hành động giống nhau. | Chọn một cảnh báo chuẩn làm nguồn page; loại bản sao khỏi đường page hoặc deduplicate theo event/fingerprint. Vẫn có thể giữ dữ liệu nguồn để đối chiếu. |
| **Tương quan (correlated)** | Các cảnh báo khác nhau mô tả những triệu chứng có quan hệ nhân quả hoặc cùng chịu tác động của một sự cố. | Liên kết vào cùng incident hoặc nhóm điều tra; giữ từng tín hiệu và xác định tín hiệu nào cần page. |
| **Bổ sung (complementary)** | Các cảnh báo cung cấp thông tin khác nhau, ví dụ ứng dụng đo ảnh hưởng người dùng còn nền tảng chỉ ra thành phần đang suy giảm. | Giữ cả hai trong ngữ cảnh incident; định tuyến tới đội sở hữu phù hợp và tránh gửi nhiều page nếu cùng một người điều phối đã tiếp nhận. |

Ví dụ: một exporter trong ứng dụng và node exporter cùng báo CPU cao. Đây có thể là hai phép đo cùng một hiện tượng nếu chúng cùng nói về CPU của một node và dùng cùng ngưỡng. Nhưng CPU node cao và event loop của ứng dụng bị nghẽn là hai triệu chứng khác nhau; chúng có thể liên quan nhưng không nên bị coi là bản sao. Tương tự, alert database connection saturation và alert tỷ lệ lỗi API tăng không trùng nhau: một alert cho biết thành phần có thể là nguyên nhân, alert còn lại cho biết người dùng đang chịu tác động.

Không dùng tên alert giống nhau làm tiêu chí duy nhất để kết luận trùng. Cần so sánh đối tượng đo, ý nghĩa của metric, cửa sổ thời gian, ngưỡng, mức độ tác động và hành động mà người nhận phải thực hiện.

## 2. Xác lập ranh giới giữa nền tảng và ứng dụng

Một quy tắc hữu ích là giao quyền sở hữu theo thành phần và hành động có thể thực hiện. Đội nền tảng chịu trách nhiệm về các năng lực dùng chung như cluster, node, network, storage, runtime và control plane. Đội ứng dụng chịu trách nhiệm về hành vi dịch vụ như latency, error rate, throughput, queue nghiệp vụ và SLO của sản phẩm. Một thành phần dùng chung có thể ảnh hưởng nhiều dịch vụ; một dịch vụ có thể phụ thuộc nhiều thành phần nền tảng.

| Phạm vi | Ví dụ tín hiệu | Chủ sở hữu chính | Hành động điển hình |
|---|---|---|---|
| Nền tảng/cluster | Control plane không khả dụng, node `NotReady`, lỗi CNI, dung lượng node sắp cạn | Đội platform/runtime | Khôi phục cluster hoặc node, xử lý capacity, network hay control plane |
| Nền tảng dữ liệu dùng chung | Database unavailable, replication lag, connection pool của database dùng chung quá tải | Đội database/platform tương ứng | Khôi phục database, giới hạn tải, xử lý replication hoặc connection capacity |
| Runtime của workload | Pod restart liên tục, container bị OOM, scheduling thất bại | Đội runtime hoặc đội ứng dụng tùy nguyên nhân và quyền vận hành | Kiểm tra tài nguyên, cấu hình deployment, giới hạn hoặc lỗi runtime |
| Ứng dụng và trải nghiệm | Tỷ lệ lỗi API tăng, latency vượt mục tiêu, giao dịch thất bại, SLO burn rate cao | Đội sở hữu dịch vụ | Điều tra code/config/dependency, giảm thiểu tác động và phục hồi SLO |

Không phải mọi alert về pod hoặc container đều thuộc đội platform. Nếu đội ứng dụng sở hữu deployment và có thể sửa resource request, memory leak hoặc cấu hình container, alert cần được định tuyến cho đội ứng dụng. Ngược lại, lỗi CNI hoặc node dùng chung thường cần đội platform xử lý. Khi quyền vận hành chia sẻ, ghi rõ owner chính, đội phối hợp và quy tắc escalation trong danh mục dịch vụ.

Với mỗi điều kiện cần page, chỉ định một cảnh báo chuẩn (canonical alert) có chủ sở hữu chịu trách nhiệm chính. Các rule khác có thể giữ vai trò cung cấp bằng chứng, tạo ticket hoặc cập nhật incident. Một điều kiện có thể có nhiều nhóm phối hợp, nhưng phải có một nơi quyết định hành động và tránh hai đội cùng nhận page để làm cùng một việc.

## 3. Lập danh mục cảnh báo và hợp đồng metadata

Trước khi viết rule, lập danh mục để phát hiện các rule chồng lấn. Với từng alert, ghi tên, ý nghĩa, nguồn metric, đối tượng đo, điều kiện firing, cửa sổ đánh giá, severity, owner, người nhận, runbook, hành động dự kiến và những alert có thể cùng xuất hiện. Đánh dấu rõ alert nào là tín hiệu tác động người dùng, alert nào là tín hiệu nguyên nhân hoặc năng lực nền tảng.

Các nhãn chuẩn nên có cùng cách hiểu giữa hệ thống nền tảng và ứng dụng:

| Nhãn/metadata | Quy ước |
|---|---|
| `layer` | `platform` hoặc `application`, mô tả tầng phát hiện tín hiệu |
| `owner_team` | Đội chịu trách nhiệm chính; dùng mã đội chuẩn từ danh mục nội bộ |
| `environment` | Môi trường như `production`, `staging` |
| `region`, `cluster` | Phạm vi triển khai; alert cấp cluster phải có cluster tương ứng |
| `service` | Tên dịch vụ chuẩn nếu xác định được dịch vụ bị ảnh hưởng; không tự gán một node dùng chung cho một service duy nhất |
| `component` | Thành phần đo hoặc chịu lỗi, ví dụ `node`, `database`, `api`, `worker` |
| `severity` | Mức độ cần phản ứng theo chính sách chung, chẳng hạn `info`, `warning`, `page` |
| `slo` | SLO liên quan khi alert phản ánh mục tiêu dịch vụ |
| `runbook_url`, `dashboard_url` | Liên kết thao tác và bằng chứng quan sát |

Ví dụ hai cảnh báo thuộc hai tầng khác nhau nhưng dùng cùng quy ước:

```yaml
# Tín hiệu nền tảng
alert: PlatformDatabaseConnectionSaturation
labels:
  layer: platform
  owner_team: platform-database
  environment: production
  region: ap-southeast-1
  component: database
  severity: warning
annotations:
  summary: Database dùng chung gần chạm giới hạn kết nối
  runbook_url: https://runbooks.example/platform/database-connections
```

```yaml
# Tín hiệu ứng dụng
alert: ApplicationCheckoutAvailabilityBurn
labels:
  layer: application
  owner_team: team-checkout
  environment: production
  region: ap-southeast-1
  service: checkout
  component: api
  severity: page
  slo: checkout-availability
annotations:
  summary: SLO availability của checkout đang tiêu thụ error budget nhanh
  runbook_url: https://runbooks.example/checkout/availability
```

Alert database không tự nhận `service: checkout` chỉ vì checkout là một consumer. Nếu database phục vụ nhiều dịch vụ, quan hệ phụ thuộc cần được lấy từ service catalog, dependency map hoặc hệ thống quản lý topology. Có thể ghi danh sách dịch vụ bị ảnh hưởng trong annotation hoặc dữ liệu incident đã chuẩn hóa. Không đưa danh sách thay đổi liên tục, request ID, pod ID hay timestamp vào label dùng để tạo fingerprint/group key vì chúng làm tăng cardinality và phá vỡ khả năng gom nhóm.

Metadata cần nhất quán về chính tả, kiểu giá trị và ý nghĩa. Ví dụ, không để `owner_team` ở hệ thống này mang nghĩa đội nhận page nhưng ở hệ thống khác lại là đội viết rule. Nếu thiếu một nhãn bắt buộc, kiểm tra cấu hình phải báo lỗi hoặc chuyển tới tuyến dự phòng có người chịu trách nhiệm; không âm thầm gửi vào một receiver chung không được theo dõi.

## 4. Chọn một cảnh báo chuẩn cho mỗi hành động

Để giảm page trùng, hãy đặt câu hỏi: “Khi điều kiện này xảy ra, đội nào có hành động cụ thể để giảm rủi ro hoặc tác động?” Cảnh báo chuẩn nên phát từ nơi đo được điều kiện đáng tin cậy nhất và có owner thực hiện hành động.

Ví dụ với tình trạng database cạn kết nối:

- Alert nền tảng đo số kết nối database còn lại và khả năng tiếp nhận tải, định tuyến tới đội database khi cần thay đổi capacity hoặc xử lý sự cố database.
- Alert ứng dụng đo tỷ lệ request thất bại và SLO của checkout, định tuyến tới đội checkout khi người dùng bị ảnh hưởng.
- Alert từ từng pod về số connection pool cục bộ có thể là tín hiệu chẩn đoán hoặc cảnh báo nội bộ cho đội ứng dụng; không cần page riêng nếu đã có alert chuẩn và không đòi hỏi hành động độc lập.

Không ép mọi tín hiệu thành một alert duy nhất. Nếu đội platform phải khôi phục database và đội checkout phải bật fallback hoặc giảm tải, hai hành động có owner khác nhau có thể cần hai tuyến xử lý. Hãy gắn chúng vào cùng incident để phối hợp, đồng thời chỉ page từng đội khi họ có việc cần làm. Khi một đội đã nhận incident và có quyền điều phối các đội khác, có thể dùng chính sách escalation của incident thay cho nhiều page đồng thời.

Với metric được xuất hiện ở nhiều nơi, so sánh định nghĩa trước khi xóa rule. Một metric `cpu_usage` ở node có thể là phần trăm CPU máy chủ; metric cùng tên ở ứng dụng có thể là CPU time của process hoặc tỷ lệ sử dụng quota container. Hai giá trị không có cùng mẫu số và không thể thay thế cho nhau chỉ vì tên gần giống. Chuẩn hóa tên, đơn vị, phạm vi và cửa sổ trước khi quyết định cảnh báo nào là chuẩn.

## 5. Grouping và deduplication đúng tầng

Grouping, deduplication và tương quan incident là ba cơ chế riêng:

1. **Deduplication tại nguồn/receiver:** nhận diện lần gửi lặp của cùng event, ví dụ webhook retry có cùng `event_id`, để không tạo nhiều bản ghi hoặc page.
2. **Fingerprint của alert:** nhận diện alert theo bộ nhãn ổn định. Khi nhãn thay đổi, fingerprint có thể thay đổi và hệ thống có thể coi đó là alert khác.
3. **Grouping thông báo:** gom nhiều alert vào một notification dựa trên các nhãn chung. Việc này giảm số thông báo nhưng không tự chứng minh chúng thuộc cùng một sự cố.
4. **Tương quan incident:** kết hợp tín hiệu từ nhiều nguồn dựa trên thời gian, topology, dịch vụ, vùng, SLO và tác động để gắn chúng vào cùng một incident khi phù hợp.

Ví dụ cấu hình route minh họa cách giữ ranh giới grouping riêng cho từng tầng:

```yaml
route:
  receiver: platform-default
  routes:
    - matchers:
        - 'layer="application"'
      receiver: application-oncall
      group_by: [alertname, environment, region, service, slo]
    - matchers:
        - 'layer="platform"'
      receiver: platform-oncall
      group_by: [alertname, environment, region, cluster, component]
```

Đây là ví dụ cấu trúc; tên receiver, matcher và chính sách thời gian phải khớp cấu hình thực tế. Grouping phía Alertmanager giúp gom notification trong một route. Để liên kết alert nền tảng và ứng dụng thành cùng incident, cần cơ chế tương quan ở hệ thống incident hoặc lớp tích hợp có thể tra cứu dependency map. Không giả định rằng hai alert có cùng `group_by` sẽ tự động trở thành một incident.

Chọn group key đủ hẹp để không gom các sự cố độc lập. Với ứng dụng, thường cần phân biệt ít nhất môi trường, vùng, dịch vụ và SLO. Với nền tảng, cần phân biệt cluster hoặc component dùng chung. Nếu một cluster có nhiều dịch vụ và một lỗi database chỉ ảnh hưởng một nhóm consumer, không gom toàn bộ alert của cluster thành một notification không phân biệt được phạm vi.

Các tham số như `group_wait`, `group_interval` và `repeat_interval` quyết định thời gian chờ gom alert mới và nhắc lại. Chọn chúng theo thời gian phát hiện, tốc độ lan truyền và mức khẩn cấp. Một alert page về SLO burn nhanh không nên bị trì hoãn lâu chỉ để chờ tín hiệu nền tảng; alert cảnh báo capacity sớm có thể chờ một khoảng ngắn để gom các thành phần cùng phạm vi. Đo thời gian từ lúc firing đến khi người chịu trách nhiệm nhận được tín hiệu để xác nhận cấu hình không làm chậm phản ứng.

## 6. Inhibition có điều kiện, không che mất tác động người dùng

Inhibition ngăn gửi notification của một alert đích khi alert nguồn có mức ưu tiên hoặc phạm vi nguyên nhân cao hơn đang firing và các nhãn trong `equal` khớp nhau. Đây là cách giảm các cảnh báo thứ cấp bị bao hàm bởi một nguyên nhân đã rõ. Nó không phải cơ chế xóa event, xóa alert khỏi lịch sử hoặc kết luận rằng dịch vụ đã phục hồi.

Ví dụ, khi control plane của một cluster không khả dụng, nhiều cảnh báo `NodeNotReady` và `PodSchedulingBlocked` có thể chỉ là triệu chứng của cùng một sự cố nền tảng. Có thể ức chế notification của những alert hạ tầng thứ cấp trong cùng cluster:

```yaml
inhibit_rules:
  - source_matchers:
      - 'alertname = "ClusterControlPlaneUnavailable"'
    target_matchers:
      - 'alertname =~ "NodeNotReady|PodSchedulingBlocked"'
    equal: [environment, cluster]
```

Quy tắc này chỉ minh họa một quan hệ nguyên nhân cụ thể. Trước khi dùng, xác nhận cả alert nguồn và đích luôn có `environment` và `cluster` với giá trị hợp lệ; kiểm thử trường hợp nhãn bị thiếu hoặc rỗng. Phạm vi `equal` phải đủ hẹp để sự cố ở cluster A không ức chế alert của cluster B.

Không đặt alert SLO hoặc alert phản ánh lỗi giao dịch người dùng làm target inhibition chỉ vì một alert nền tảng đang firing. Ví dụ, `ApplicationCheckoutAvailabilityBurn` vẫn là bằng chứng độc lập rằng người dùng không hoàn tất thanh toán. Alert nền tảng có thể giải thích nguyên nhân và giúp điều phối, nhưng không xóa nhu cầu hiển thị mức độ ảnh hưởng. Có thể tránh page thứ hai bằng cách gắn alert SLO vào incident đang mở và dùng chính sách notification của incident; vẫn giữ trạng thái, thời điểm và dữ liệu SLO trong timeline.

Chỉ dùng inhibition khi alert nguồn thực sự bao hàm hành động của alert đích. Không ức chế cảnh báo chỉ vì chúng cùng có `severity=warning`, cùng cluster hoặc cùng service. Một node pressure alert có thể liên quan đến API latency nhưng không nhất thiết giải thích được lỗi ứng dụng. Nếu đội đích vẫn cần hành động riêng, giữ notification hoặc tạo escalation theo owner.

Phân biệt inhibition với silence và mute timing. Silence là quy tắc tạm thời do người vận hành tạo, thường cho bảo trì hoặc điều tra; phải có người sở hữu, lý do, phạm vi nhãn và thời điểm hết hạn. Mute timing là khoảng thời gian định trước không gửi notification theo lịch. Cả hai không thay thế việc thiết kế quan hệ nguyên nhân. Mọi trường hợp ức chế hoặc tạm ngừng gửi cần tra cứu được để hậu kiểm.

## 7. Định tuyến và điều phối một incident đa tầng

Định tuyến theo owner của hành động, severity và tác động. Cảnh báo ứng dụng về SLO thường tới đội sở hữu dịch vụ. Cảnh báo cluster hoặc network dùng chung tới đội platform. Khi hai tín hiệu cùng mô tả một incident, incident manager nên có một incident ID, một người điều phối và danh sách các đội chịu trách nhiệm cho từng hành động.

Ví dụ: checkout có tỷ lệ lỗi tăng đồng thời database connection saturation phát cảnh báo. Hệ thống tương quan phát hiện checkout phụ thuộc database đó và tạo hoặc tìm incident phù hợp. Incident có thể có:

- **Tín hiệu tác động chính:** `ApplicationCheckoutAvailabilityBurn`, severity `page`, owner `team-checkout`.
- **Tín hiệu nguyên nhân khả dĩ:** `PlatformDatabaseConnectionSaturation`, owner `platform-database`.
- **Hành động ứng dụng:** bật fallback hoặc giảm tải theo runbook checkout.
- **Hành động nền tảng:** xác minh connection limit, pool và tải database theo runbook database.

Người điều phối gắn cả hai alert vào timeline. Đội checkout nhận page vì SLO đang bị ảnh hưởng; đội database nhận escalation theo chính sách khi cần thay đổi ở thành phần họ sở hữu. Nếu incident manager đã tự động thông báo đúng người nhận và xác nhận họ tiếp nhận, không phát thêm page độc lập từ từng nguồn cho cùng một hành động. Nếu hai đội cần phản ứng song song, giữ hai assignment nhưng cùng tham chiếu incident ID.

Khi chưa có incident manager hoặc tích hợp tương quan, đặt quy tắc phối hợp rõ trong runbook: alert ứng dụng giữ vai trò báo tác động; alert nền tảng báo đội sở hữu thành phần; người trực liên kết hai bản ghi khi xác nhận cùng nguyên nhân. Ghi lại cách xử lý duplicate page để có thể cải thiện tự động hóa sau này.

## 8. Kiểm thử để chứng minh không page trùng và không mất cảnh báo

Kiểm thử trên staging hoặc receiver thử nghiệm trước khi bật chính sách production. Dùng event có nhãn kiểm thử, xác nhận notification tới đúng receiver và không đánh thức lịch trực thật. Kiểm thử cả đường đi bình thường lẫn khi một hệ thống nguồn hoặc API incident tạm thời lỗi.

| Tình huống | Kết quả mong đợi |
|---|---|
| Chỉ có alert nền tảng | Notification tới đúng owner nền tảng; không tạo page ứng dụng khi chưa có tác động dịch vụ. |
| Chỉ có alert SLO ứng dụng | Page tới đội sở hữu dịch vụ với dashboard, runbook và dữ liệu SLO. |
| Hai rule phát cùng một điều kiện trên cùng đối tượng | Chỉ một page chuẩn; event nguồn vẫn truy vấn được và rule bản sao được nhận diện. |
| Alert nền tảng và alert ứng dụng cùng xuất hiện trong một sự cố | Cùng incident khi topology/tác động xác nhận quan hệ; giữ cả hai tín hiệu; không gửi hai page trùng cho cùng một hành động. |
| Một cluster dùng chung ảnh hưởng nhiều dịch vụ | Incident hiển thị phạm vi dịch vụ bị ảnh hưởng; không gộp nhầm các dịch vụ không liên quan. |
| Hai sự cố độc lập cùng cluster | Hai incident riêng nếu nguyên nhân và hành động khác nhau; grouping không làm mất khả năng phân biệt. |
| Alert nguồn của inhibition firing | Chỉ notification của các alert đích đã khai báo trong cùng phạm vi bị ức chế; event và trạng thái vẫn được lưu. |
| Alert nguồn resolved | Notification của alert đích được phép gửi lại nếu điều kiện vẫn firing theo chính sách; không tự kết luận dịch vụ đã phục hồi. |
| Thiếu `owner_team`, `cluster` hoặc `environment` | Validation báo lỗi hoặc chuyển tới tuyến dự phòng có owner; không route im lặng. |
| Webhook retry cùng event | Không tạo page hoặc incident trùng; event được upsert theo khóa idempotency. |
| Silence hết hạn | Alert đang firing trở lại luồng notification theo route bình thường. |
| API incident management ngừng hoạt động | Event được giữ để retry; lỗi tích hợp có cảnh báo riêng và không làm mất tín hiệu SLO. |

Với từng ca kiểm thử, ghi lại event ID, fingerprint, group key, incident ID, receiver dự kiến, receiver thực tế, thời gian firing/notification và lý do inhibition nếu có. Kiểm tra cả lịch sử notification lẫn bản ghi alert; chỉ nhìn số lượng page không đủ để chứng minh hệ thống không bỏ sót tín hiệu.

## 9. Đo hiệu quả và duy trì ranh giới cảnh báo

Theo dõi các chỉ số sau để biết việc giảm nhiễu có cải thiện vận hành hay chỉ che đi vấn đề:

- **Tỷ lệ page trùng:** số page lặp cho cùng một hành động hoặc incident trên tổng số page.
- **Tỷ lệ suppression sai:** số alert bị inhibition/grouping làm mất notification cần thiết, được phát hiện qua review hoặc incident.
- **Tỷ lệ định tuyến đúng owner:** số alert tới đúng đội có quyền và khả năng thực hiện hành động.
- **Thời gian nhận tín hiệu:** thời gian từ lúc alert firing tới lúc owner nhận được notification.
- **Tỷ lệ incident có ngữ cảnh đa tầng:** incident có liên kết alert tác động và alert nguyên nhân khi các tín hiệu đó tồn tại.
- **Tỷ lệ alert không có owner/runbook:** cảnh báo không có người nhận hoặc hướng dẫn xử lý rõ ràng.
- **Tỷ lệ alert mồ côi:** alert bị ức chế, silence hoặc route lỗi mà không có dấu vết giải thích và người chịu trách nhiệm.

Định kỳ rà soát các cặp alert thường cùng firing, những notification bị lặp, các inhibition rule và service dependency map. Khi ownership hoặc kiến trúc thay đổi, cập nhật danh mục alert, runbook, route và kiểm thử. Không xóa một rule chỉ vì nó thường xuất hiện cùng rule khác; trước tiên xác nhận rule đó không cung cấp thông tin hoặc hành động độc lập.

Một checklist trước khi đưa quy tắc giảm nhiễu vào production:

- [ ] Xác định alert nào trùng thật, alert nào chỉ tương quan hoặc bổ sung.
- [ ] Chọn canonical alert và owner cho mỗi hành động cần page.
- [ ] Chuẩn hóa `layer`, `owner_team`, `environment`, `region`, `cluster`, `service` và `severity`.
- [ ] Chọn group key phù hợp với phạm vi và không trộn các sự cố độc lập.
- [ ] Giới hạn inhibition vào các triệu chứng thứ cấp có quan hệ nguyên nhân đã xác nhận.
- [ ] Giữ alert SLO và tín hiệu tác động người dùng trong timeline, không ức chế chúng chỉ vì có alert nền tảng.
- [ ] Kiểm tra route, runbook, dependency map, retry và đường dự phòng khi tích hợp lỗi.
- [ ] Chạy các ca kiểm thử duplicate, correlation, inhibition, resolve và silence expiry.
- [ ] Theo dõi tỷ lệ page trùng cùng tỷ lệ suppression sai sau khi triển khai.

Một thiết kế tốt giúp đội trực nhận ít page hơn nhưng vẫn thấy đúng tác động, đúng nguyên nhân khả dĩ và đúng người cần hành động. Nền tảng và ứng dụng tiếp tục phát ra các tín hiệu phù hợp với phạm vi của mình; hệ thống điều phối kết nối chúng thành một bức tranh sự cố nhất quán, không biến nhiều triệu chứng thành nhiều lần đánh thức cho cùng một việc.
