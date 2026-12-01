# Định tuyến cho đội sở hữu phụ thuộc nội bộ hoặc bên ngoài

Một dịch vụ nhiều vùng thường phụ thuộc vào nhiều thành phần do các đội khác nhau vận hành: API dùng chung, cơ sở dữ liệu, message broker, nền tảng định danh, DNS, mạng, nhà cung cấp thanh toán hoặc dịch vụ SaaS. Khi một dependency suy giảm, nhiều dịch vụ tiêu thụ có thể phát cảnh báo cùng lúc. Nếu mọi cảnh báo đều gửi cho đội trực của từng consumer, đội trực sẽ nhận một loạt thông báo trùng lặp và phải tự tìm người sở hữu nguyên nhân. Nếu chỉ gửi cho đội cung cấp dependency, đội consumer có thể không biết tác động tới người dùng của mình.

Bài học này thuộc chương **Nhiều vùng và phụ thuộc** của module **DEVOPS_ALERTING_STRATEGY** — thiết kế cảnh báo vận hành có thể hành động dựa trên sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Trọng tâm là xác định đúng đội chịu trách nhiệm cho dependency nội bộ hoặc bên ngoài, định tuyến theo phạm vi ảnh hưởng, phối hợp đội sở hữu với đội tiêu thụ và duy trì một đường chuyển cấp rõ ràng.

Sau bài học, người vận hành có thể:

- Phân biệt đội sở hữu dependency, đội tiêu thụ và người điều phối sự cố.
- Lập danh mục dependency có owner, mức quan trọng, vùng triển khai và quy trình escalation.
- Gắn metadata ổn định vào alert để định tuyến tới đúng đội.
- Xây dựng route riêng cho dependency nội bộ, tích hợp với nhà cung cấp bên ngoài và sự cố nhiều vùng.
- Dùng grouping và inhibition để giảm thông báo trùng lặp mà vẫn giữ được tín hiệu tác động tới người dùng.
- Viết runbook, kiểm thử route, fallback và vòng đời notification.

## 1. Phân biệt trách nhiệm khi một dependency gặp sự cố

Một dependency có ít nhất hai góc nhìn trách nhiệm:

- **Đội sở hữu dependency (provider/owner team):** chịu trách nhiệm vận hành thành phần, theo dõi sức khỏe, khôi phục dịch vụ và thông báo thay đổi hoặc sự cố.
- **Đội tiêu thụ (consumer team):** chịu trách nhiệm tích hợp dependency vào sản phẩm của mình, đặt timeout/retry/fallback phù hợp, theo dõi SLO của dịch vụ tiêu thụ và giảm tác động tới người dùng.
- **Incident commander hoặc đội điều phối:** điều phối khi sự cố vượt ranh giới một đội, ảnh hưởng nhiều dịch vụ hoặc nhiều vùng; giữ timeline, quyết định ưu tiên và thông tin cập nhật.

Đội sở hữu dependency và đội tiêu thụ không thay thế trách nhiệm của nhau. Ví dụ, nền tảng định danh nội bộ có thể do đội Identity vận hành, trong khi đội Checkout sở hữu hành vi thanh toán và trải nghiệm người dùng của checkout. Khi Identity lỗi, Identity xử lý nguyên nhân nền tảng; Checkout xác định số giao dịch bị ảnh hưởng, áp dụng hành vi dự phòng đã thiết kế và cập nhật tình trạng sản phẩm.

Với dependency bên ngoài, nhà cung cấp chịu trách nhiệm cho dịch vụ theo hợp đồng và cam kết hỗ trợ. Tuy nhiên, đội nội bộ tích hợp nhà cung cấp vẫn là đầu mối chịu trách nhiệm với hệ thống của công ty. Alert phải đi tới đội tích hợp hoặc đội dịch vụ nội bộ có khả năng giảm tác động, mở ticket hỗ trợ nhà cung cấp và phối hợp khôi phục. Không giả định nhà cung cấp bên ngoài sẽ nhận được page từ hệ thống nội bộ.

| Loại dependency | Đội nhận alert chính | Đội phối hợp | Trách nhiệm khi xử lý |
|---|---|---|---|
| API hoặc nền tảng nội bộ | Đội sở hữu API/nền tảng | Các đội consumer bị ảnh hưởng | Owner khôi phục dependency; consumer xác nhận tác động và phương án giảm tải |
| Database hoặc message broker dùng chung | Đội dữ liệu/nền tảng sở hữu cụm | Đội ứng dụng tiêu thụ | Owner xử lý cụm, replication, queue; consumer kiểm tra query, backlog và retry |
| Dịch vụ SaaS hoặc API nhà cung cấp | Đội sở hữu tích hợp nội bộ | Vendor management, procurement hoặc incident commander khi cần | Đội tích hợp xác minh lỗi, mở case với vendor và bảo vệ trải nghiệm người dùng |
| DNS, mạng hoặc cloud control plane bên ngoài | Đội mạng/cloud nội bộ | Các đội dịch vụ bị ảnh hưởng và incident commander | Owner nội bộ điều phối nhà cung cấp, kiểm tra failover và phạm vi vùng |
| Dependency ảnh hưởng nhiều vùng | Owner của dependency và incident commander theo chính sách | Consumer ở các vùng bị ảnh hưởng | Xác định blast radius, trạng thái failover và thứ tự khôi phục |

## 2. Xác định owner trước khi tạo alert

Định tuyến đáng tin cậy bắt đầu từ dữ liệu ownership chính xác. Mỗi dependency quan trọng nên có một bản ghi trong service catalog hoặc dependency registry. Không nên để người viết từng rule tự nhớ tên đội, kênh trực và URL runbook.

Một bản ghi tối thiểu nên có:

| Trường | Mục đích | Ví dụ |
|---|---|---|
| dependency_id | Định danh ổn định, dùng để liên kết metric, alert và runbook | identity-api |
| dependency_type | Phân biệt dependency nội bộ hay bên ngoài | internal / external |
| owner_team | Đội nội bộ chịu trách nhiệm vận hành hoặc tích hợp | identity-platform |
| consumer_services | Dịch vụ tiêu thụ đã đăng ký | checkout, account |
| criticality | Mức quan trọng đối với luồng nghiệp vụ | critical / high / standard |
| supported_regions | Vùng có instance hoặc endpoint được hỗ trợ | ap-southeast-1, eu-west-1 |
| escalation_policy | Chính sách trực và thứ tự chuyển cấp | identity-primary |
| runbook_url | Hướng dẫn xác minh, giảm tác động và khôi phục | URL runbook nội bộ |
| support_path | Cách liên hệ hỗ trợ nội bộ hoặc nhà cung cấp | on-call, vendor portal |
| reviewed_at | Thời điểm owner xác nhận thông tin còn đúng | ngày rà soát gần nhất |

Danh mục cũng nên lưu quan hệ phụ thuộc: service nào gọi dependency nào, theo vùng nào, cho luồng nghiệp vụ nào và có phương án failover nào. Một dependency dùng chung có thể có nhiều consumer; một consumer có thể có nhiều dependency. Quan hệ này giúp incident commander xác định blast radius khi alert gốc xuất hiện.

Hãy thống nhất quy tắc đặt tên cho dependency_id và owner_team. ID phải ổn định qua các lần triển khai, không phụ thuộc pod, IP, hostname tạm thời hoặc tên phiên bản. Tên đội phải khớp danh bạ trực và hệ thống quản lý ownership. Khi đổi owner, cập nhật registry và kiểm thử route trong cùng thay đổi.

Nên kiểm tra chất lượng metadata tự động:

- Mỗi dependency production có owner_team hợp lệ và escalation_policy còn hiệu lực.
- Mỗi dependency critical có runbook và consumer được khai báo.
- Owner phải xác nhận định kỳ, đặc biệt sau tái cấu trúc đội hoặc thay đổi nhà cung cấp.
- Dependency không có owner phải phát cảnh báo cấu hình tới đội nền tảng trung tâm.
- Alert tham chiếu dependency_id không có trong catalog phải đi vào fallback queue để phân loại, không bị bỏ qua.

Nếu hệ thống có nhiều đội, dùng service catalog làm nguồn sự thật và sinh cấu hình route từ dữ liệu đã được review. Tránh sao chép cùng một mapping vào nhiều rule file vì các bản sao dễ lệch nhau.

## 3. Gắn nhãn định tuyến vào alert

Alert cần mang đủ metadata để bộ định tuyến xác định ai phải hành động và vì sao. Các nhãn thường hữu ích gồm:

- **dependency_id:** dependency cụ thể đang có vấn đề.
- **dependency_type:** internal hoặc external.
- **owner_team:** đội nội bộ chịu trách nhiệm dependency hoặc tích hợp.
- **owner_status:** trạng thái ánh xạ ownership, chẳng hạn resolved hoặc unresolved.
- **consumer_team:** đội sở hữu dịch vụ đang tiêu thụ dependency.
- **consumer_service:** dịch vụ bị ảnh hưởng.
- **region:** vùng mà tín hiệu được đo hoặc nơi xảy ra lỗi.
- **impact_scope:** single-region, multi-region hoặc global.
- **severity:** warning, critical theo chính sách phản hồi.
- **alert_family:** nhóm tín hiệu như dependency hoặc consumer_symptom.

Không phải alert nào cũng cần mọi nhãn. Chọn một schema thống nhất, có giá trị rõ ràng và cardinality thấp. Không dùng request_id, user_id, trace_id, session, URL chứa tham số, địa chỉ IP động hoặc mã giao dịch làm nhãn định tuyến. Những giá trị này tạo nhiều chuỗi thời gian, gây khó grouping và làm tăng chi phí lưu trữ. Thông tin chi tiết của một request nên nằm trong log, trace hoặc annotation phù hợp.

Ví dụ một alert cho API định danh nội bộ:

~~~yaml
labels:
  alert_family: dependency
  dependency_id: identity-api
  dependency_type: internal
  owner_team: identity-platform
  owner_status: resolved
  consumer_team: checkout
  consumer_service: checkout-api
  region: ap-southeast-1
  impact_scope: single-region
  severity: critical
annotations:
  summary: "Identity API lỗi tại ap-southeast-1"
  description: "Tỷ lệ yêu cầu lỗi vượt ngưỡng; kiểm tra SLO và consumer bị ảnh hưởng."
  runbook_url: "REPLACE_WITH_IDENTITY_RUNBOOK"
~~~

Ví dụ một alert cho cổng thanh toán bên ngoài:

~~~yaml
labels:
  alert_family: dependency
  dependency_id: payment-gateway
  dependency_type: external
  owner_team: checkout-integrations
  owner_status: resolved
  consumer_team: checkout
  consumer_service: checkout-api
  region: ap-southeast-1
  impact_scope: multi-region
  severity: critical
annotations:
  summary: "Payment gateway suy giảm trên nhiều vùng"
  description: "Đội checkout-integrations xác minh lỗi, trạng thái failover và mở case với nhà cung cấp."
  runbook_url: "REPLACE_WITH_PAYMENT_RUNBOOK"
~~~

Trong ví dụ, owner_team luôn là đội nội bộ có thể hành động. Với dependency ngoài, đó là đội tích hợp; tên nhà cung cấp và mã case hỗ trợ có thể nằm trong annotation hoặc catalog, tùy yêu cầu bảo mật. Không đưa thông tin hợp đồng, token hoặc thông tin xác thực vào label.

Các giá trị region và impact_scope phải phản ánh cùng một định nghĩa trong toàn bộ hệ thống. Region thường mô tả vùng mà phép đo hoặc alert đang đại diện; impact_scope mô tả phạm vi người dùng bị ảnh hưởng. Một alert đo tại một vùng vẫn có thể có impact_scope là global nếu lỗi ở một dependency dùng chung làm gián đoạn mọi vùng.

## 4. Phân biệt alert gốc với alert triệu chứng

Khi dependency suy giảm, có thể xuất hiện hai nhóm alert:

1. **Alert gốc của dependency:** ví dụ tỷ lệ lỗi của identity-api tăng, replication lag của database vượt ngưỡng hoặc probe tới nhà cung cấp thất bại.
2. **Alert triệu chứng của consumer:** ví dụ checkout API tăng latency, login thất bại hoặc queue xử lý giao dịch bị dồn.

Alert gốc thường cần tới owner của dependency. Alert triệu chứng cần giúp consumer biết tác động tới sản phẩm của họ. Nếu cùng một sự cố tạo ra 20 alert từ 20 consumer, hệ thống nên gom chúng thành nhóm và chỉ gửi page cần thiết theo chính sách. Không được loại bỏ hoàn toàn tín hiệu consumer nếu mỗi consumer có SLO, mức ưu tiên hoặc phương án dự phòng khác nhau.

Nên kết hợp nhiều tín hiệu để xác định severity:

- Tỷ lệ lỗi hoặc độ trễ của dependency.
- Số consumer và số vùng bị ảnh hưởng.
- Mức độ tiêu thụ error budget của các SLO liên quan.
- Trạng thái failover: chưa kích hoạt, đã kích hoạt thành công, đang suy giảm hoặc thất bại.
- Khả năng tiếp tục phục vụ luồng nghiệp vụ cốt lõi.

Ví dụ chính sách:

| Tình huống | Mức gợi ý | Định tuyến |
|---|---|---|
| Một probe đơn lẻ thất bại, các tín hiệu khác bình thường | Chưa page; tiếp tục quan sát hoặc warning | Dashboard/notification của owner |
| Dependency có lỗi kéo dài nhưng consumer còn trong SLO | Warning | Owner và consumer notification |
| Một vùng mất dependency, failover thành công nhưng dự phòng bị giảm | Warning hoặc critical tùy mức quan trọng | Owner vùng và consumer owner |
| Dependency critical lỗi ở nhiều vùng, burn rate tăng nhanh | Critical | Owner dependency, consumer chính và incident commander |
| Dependency ngoài ngừng hoạt động, luồng thanh toán hoặc đăng nhập bị gián đoạn | Critical | Đội tích hợp nội bộ, consumer on-call và điều phối sự cố |
| Metadata owner thiếu hoặc không hợp lệ | Critical cho dependency trọng yếu; warning cho dependency thường | Fallback owner và nhóm quản trị catalog |

Không nâng severity chỉ vì tên dependency có chữ critical. Severity phải gắn với tác động thực tế, tốc độ tiêu thụ error budget và khả năng giảm tác động. Ngược lại, một dependency ít lưu lượng vẫn có thể critical nếu nó chặn một luồng nghiệp vụ quan trọng.

## 5. Định tuyến dependency nội bộ

Với dependency nội bộ, alert gốc nên đi tới đội vận hành thành phần đó. Consumer owner cần nhận thông báo khi dịch vụ của họ chịu ảnh hưởng đáng kể hoặc khi họ phải thay đổi hành vi vận hành.

Ví dụ:

- Checkout gọi identity-api. Alert về lỗi identity-api được gửi tới identity-platform-oncall; alert tác động checkout được gửi tới checkout-oncall nếu SLO checkout bị ảnh hưởng.
- Nhiều dịch vụ dùng chung message broker. Alert về cluster hoặc replication thuộc đội Messaging; alert backlog của một consumer cụ thể thuộc đội sở hữu consumer đó.
- Database dùng chung có lag trên một replica ở một vùng. Alert hạ tầng thuộc đội Database; alert về truy vấn hoặc timeout của một ứng dụng vẫn thuộc đội ứng dụng nếu nguyên nhân nằm ở cách consumer sử dụng database.

Trước khi route, hãy xác định tín hiệu được đo ở đâu. Metric từ phía provider cho biết sức khỏe thành phần; metric từ phía consumer cho biết trải nghiệm khi gọi dependency. Khi hai phía cùng phát cảnh báo, cần giữ dependency_id và vùng liên quan để liên kết sự cố.

Nếu nhiều consumer dùng cùng dependency, đừng tạo một page cho từng consumer chỉ vì một probe gốc thất bại. Owner dependency nhận page chính; consumer nhận notification nhóm hoặc page riêng khi SLO của chính consumer bị vi phạm. Với luồng nghiệp vụ có mức ưu tiên cao, chính sách có thể yêu cầu notify consumer ngay cả khi dependency owner đã nhận page.

## 6. Định tuyến dependency bên ngoài

Dependency bên ngoài có thể là API thanh toán, dịch vụ gửi email, SMS, SaaS, DNS, CDN, cloud database hoặc nhà cung cấp kết nối mạng. Đội nội bộ không kiểm soát trực tiếp quá trình sửa chữa của vendor, nhưng vẫn phải kiểm soát cách sản phẩm phản ứng với lỗi.

Alert cần đi tới đội sở hữu tích hợp nội bộ. Runbook của đội đó phải chỉ rõ:

- Cách xác nhận sự cố bằng probe từ nhiều vùng và metric thực tế của consumer.
- Trang trạng thái chính thức hoặc kênh hỗ trợ của nhà cung cấp.
- Mức hỗ trợ theo hợp đồng, cách mở case và thông tin cần cung cấp.
- Timeout, retry, circuit breaker, queue hoặc fallback đang được bật.
- Điều kiện chuyển traffic sang nhà cung cấp hoặc endpoint dự phòng.
- Cách thông báo cho các đội consumer và cập nhật incident commander.
- Tiêu chí xác nhận dịch vụ phục hồi trước khi đưa traffic về đường chính.

Không page trực tiếp một địa chỉ email hoặc webhook không được kiểm soát của vendor. Hệ thống nội bộ nên tạo ticket hoặc thông báo qua integration đã được phê duyệt; đội tích hợp vẫn giữ trách nhiệm theo dõi phản hồi và quyết định bước tiếp theo.

Một probe tới status page của vendor không đủ để chứng minh sản phẩm đang bị ảnh hưởng. Trang trạng thái có thể cập nhật chậm hoặc phản ánh khu vực khác. Hãy đối chiếu với probe từ các vùng của hệ thống, tỷ lệ lỗi và latency ở phía consumer, cùng trạng thái failover. Nếu chỉ một vùng lỗi, route tới owner vùng và đội tích hợp để xác minh đường mạng hoặc endpoint khu vực.

## 7. Cấu hình route theo owner và phạm vi tác động

Với Alertmanager, route là cây phân cấp. Các route con được xét theo thứ tự. Khi một route khớp và continue không bật, việc xét các route cùng cấp dừng lại; khi bật continue: true, Alertmanager tiếp tục xét các route tiếp theo. Điều này cho phép gửi một alert cho owner dependency và đồng thời gửi cho incident commander hoặc consumer owner theo chính sách.

Ví dụ dưới đây minh họa một số đội cố định trong tổ chức:

~~~yaml
route:
  receiver: central-platform-oncall
  group_by: ["alertname", "dependency_id", "region", "owner_team"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - dependency_type="internal"
        - owner_team="identity-platform"
        - severity="critical"
      receiver: identity-platform-oncall
      continue: true

    - matchers:
        - dependency_type="external"
        - owner_team="checkout-integrations"
        - severity="critical"
      receiver: checkout-integrations-oncall
      continue: true

    - matchers:
        - owner_status="unresolved"
        - severity="critical"
      receiver: central-platform-oncall
      continue: true

    - matchers:
        - impact_scope="multi-region"
        - severity="critical"
      receiver: incident-coordinator-oncall
      continue: true

    - matchers:
        - consumer_team="checkout"
        - severity="critical"
      receiver: checkout-oncall

    - matchers:
        - severity="warning"
      receiver: dependency-notifications

receivers:
  - name: central-platform-oncall
    # Khai báo integration trực nền tảng và fallback tại đây.
  - name: identity-platform-oncall
    # Khai báo integration của đội Identity tại đây.
  - name: checkout-integrations-oncall
    # Khai báo integration của đội tích hợp nhà cung cấp tại đây.
  - name: incident-coordinator-oncall
    # Khai báo integration của incident commander tại đây.
  - name: checkout-oncall
    # Khai báo integration của đội Checkout tại đây.
  - name: dependency-notifications
    # Khai báo kênh thông báo warning tại đây.
~~~

Trong cấu hình minh họa:

- Alert critical của identity-api đi tới đội Identity.
- Alert critical của payment-gateway đi tới đội checkout-integrations.
- Nếu alert có phạm vi nhiều vùng, route tiếp tục gửi tới incident coordinator.
- Alert có consumer_team là checkout tiếp tục được gửi tới đội Checkout.
- Alert critical có owner_status là unresolved được chuyển tới central-platform-oncall làm fallback. Pipeline enrich metadata phải đặt trạng thái này khi owner_team rỗng hoặc không tồn tại trong catalog; root receiver vẫn là lớp dự phòng nếu alert không khớp route con nào.
- Warning đi tới kênh notification thay vì tự động page.

Tên receiver là placeholder; cần thay bằng integration thực tế và kiểm tra cú pháp theo phiên bản Alertmanager đang dùng. Receiver fallback ở route gốc giúp alert không khớp route con vẫn có nơi tiếp nhận. Với cấu hình production, nên có route riêng cho owner không xác định và dashboard theo dõi số alert đi qua fallback.

Một lưu ý quan trọng: Alertmanager receiver là cấu hình tĩnh. Không thể giả định rằng chỉ cần đặt owner_team thành một giá trị bất kỳ thì tên receiver tương ứng sẽ tự được tạo. Với số đội ít, khai báo route tường minh như ví dụ. Với nhiều đội hoặc ownership thay đổi thường xuyên, dùng pipeline sinh cấu hình từ catalog hoặc một routing gateway có nhiệm vụ tra owner_team, kiểm tra chính sách và chuyển tiếp tới integration tương ứng. Gateway phải có fallback, audit log và kiểm thử mapping; không xây cơ chế định tuyến động bằng cách ghép chuỗi tên receiver chưa được khai báo.

## 8. Grouping và inhibition giữa provider và consumer

Grouping giúp gom nhiều alert cùng dependency, vùng và owner thành một notification. Với dependency dùng chung, grouping theo alertname, dependency_id, region và owner_team thường hữu ích. Nếu group theo pod hoặc request ID, mỗi instance có thể tạo một notification riêng và làm đội trực mất khả năng nhìn thấy sự cố tổng thể.

Cần chọn nhóm phù hợp với mục tiêu xử lý:

- Group theo dependency_id để owner thấy một sự cố của thành phần dùng chung.
- Giữ region khi lỗi có thể chỉ xảy ra ở một vùng; không gộp hai vùng có hành động khôi phục khác nhau thành một nhóm.
- Giữ consumer_service hoặc consumer_team khi đội consumer cần thấy tác động riêng tới dịch vụ của mình.
- Không group tất cả dependency bên ngoài vào một nhóm chung; sự cố DNS và thanh toán có owner, runbook và hành động khác nhau.

Inhibition có thể tạm chặn alert triệu chứng của consumer khi alert gốc của dependency đã firing trong cùng phạm vi. Ví dụ:

~~~yaml
inhibit_rules:
  - source_matchers:
      - alert_family="dependency"
      - severity="critical"
      - dependency_id=~".+"
      - region=~".+"
    target_matchers:
      - alert_family="consumer_symptom"
      - dependency_id=~".+"
      - region=~".+"
    equal:
      - dependency_id
      - region
~~~

Quy tắc này yêu cầu cả alert nguồn và đích có dependency_id và region không rỗng; hai nhãn đó phải giống nhau mới áp dụng inhibition. Alert gốc critical của identity-api tại một vùng có thể làm giảm alert triệu chứng của consumer tại đúng vùng đó. Alert consumer ở vùng khác vẫn được giữ lại để phát hiện sự cố độc lập hoặc failover không thành công.

Không inhibition chỉ dựa trên severity hoặc dependency_type. Hai alert có thể cùng severity nhưng khác nguyên nhân. Không dùng inhibition để che mất alert có hành động độc lập, chẳng hạn queue consumer vẫn tăng dù dependency đã phục hồi. Trước khi bật rule, xác nhận alert triệu chứng thực sự có dependency_id tương ứng; nếu metadata không đủ, giữ notification và chuyển về điều tra thủ công.

Grouping chỉ gộp notification; inhibition chỉ chặn notification theo quan hệ đã định nghĩa. Cả hai không xóa alert khỏi dữ liệu quan sát và không thay thế việc xử lý nguyên nhân.

## 9. Fallback và chuyển cấp khi owner không phản hồi

Một route chỉ đáng tin cậy khi có đường xử lý nếu owner bị thiếu, sai hoặc không phản hồi. Thiết kế fallback nên bao gồm:

1. **Owner không xác định:** chuyển alert tới đội nền tảng hoặc nhóm quản trị service catalog; giữ nguyên dependency_id, region, severity và runbook.
2. **Không có người trực:** escalation sang secondary/on-call manager theo chính sách; không gửi lặp vô hạn vào cùng một kênh.
3. **Owner đã nhận nhưng sự cố vượt phạm vi:** mở incident chung và mời các owner dependency/consumer liên quan.
4. **Vendor không phản hồi:** đội tích hợp dùng kênh hỗ trợ thay thế theo hợp đồng, đánh giá failover và cập nhật người điều phối.
5. **Dependency đã phục hồi:** xác nhận metric và trải nghiệm consumer trở lại bình thường, sau đó resolve alert và ghi lại case/vendor reference nếu có.

Mỗi critical alert nên có thời gian acknowledge, thời gian chuyển cấp và người chịu trách nhiệm tiếp theo. Các mốc này phải theo chính sách trực của tổ chức. Không đặt một thời gian chung cho mọi dependency nếu mức quan trọng và hợp đồng hỗ trợ khác nhau.

Theo dõi riêng các chỉ số chất lượng định tuyến:

- Tỷ lệ alert có owner hợp lệ.
- Tỷ lệ alert tới đúng receiver ngay lần đầu.
- Thời gian từ firing đến notification và acknowledge.
- Số alert đi qua fallback.
- Số lần route thất bại hoặc receiver trả lỗi.
- Số sự cố bị chuyển nhầm đội hoặc phải chuyển cấp nhiều lần.

Nếu tỷ lệ fallback tăng, hãy sửa catalog, nhãn hoặc generator route. Đừng coi fallback là nơi nhận mặc định cho mọi alert.

## 10. Runbook cho sự cố dependency nhiều vùng

Runbook nên chỉ rõ ai làm gì và cách phối hợp giữa owner, consumer và incident commander. Một luồng xử lý điển hình:

1. **Xác nhận alert:** kiểm tra dependency_id, dependency_type, owner_team, consumer_service, region, impact_scope và severity.
2. **Đánh giá blast radius:** đối chiếu danh sách consumer, số vùng lỗi, tỷ lệ request bị ảnh hưởng và burn rate của các SLO.
3. **Xác định owner:** tra dependency registry; kiểm tra đội trực, escalation policy, runbook và tình trạng route.
4. **Phân loại nguồn:** so sánh probe từ provider và consumer; xác định lỗi nằm ở dependency, đường mạng, cấu hình vùng hay cách consumer gọi dịch vụ.
5. **Kiểm tra failover:** xác nhận traffic đã chuyển đúng vùng/endpoint dự phòng, năng lực còn đủ và retry không gây khuếch đại tải.
6. **Giảm tác động:** áp dụng timeout, circuit breaker, queueing, rate limit hoặc fallback đã được kiểm thử; rollback thay đổi gần nhất nếu có bằng chứng liên quan.
7. **Phối hợp vendor:** với dependency ngoài, đội tích hợp mở case, cung cấp timestamp/region/request correlation phù hợp và theo dõi phản hồi.
8. **Cập nhật trạng thái:** incident commander thông báo vùng, dịch vụ, tác động, hành động đang thực hiện và thời điểm cập nhật tiếp theo.
9. **Xác nhận phục hồi:** kiểm tra health probe, error ratio, latency, backlog và SLO ở từng vùng trước khi khôi phục traffic bình thường.
10. **Đóng sự cố:** resolve alert, lưu timeline, owner đã xử lý, case vendor và hành động phòng ngừa.

Runbook cần có dashboard của provider và consumer, dependency map, trang trạng thái nhà cung cấp, đường dẫn escalation, lệnh hoặc thao tác xác minh và điều kiện rollback. Không đặt token, mật khẩu, khóa API hoặc dữ liệu cá nhân trong nội dung alert hay runbook công khai.

## 11. Kiểm thử định tuyến trước khi đưa vào production

Kiểm thử phải chứng minh alert tới đúng owner và fallback hoạt động khi metadata thiếu. Kiểm tra cấu hình YAML đơn thuần chưa đủ; cần thử cả đường đi của notification.

~~~mermaid
flowchart TD
  A["Metric / synthetic probe"] --> B["Alert rule tạo tín hiệu"]
  B --> C["Enrich dependency metadata"]
  C --> D{"Owner hợp lệ?"}
  D -->|Có| E["Route tới dependency owner"]
  D -->|Không| F["Fallback platform on-call"]
  E --> G["Grouping / inhibition"]
  F --> G
  G --> H{"Phạm vi nhiều vùng?"}
  H -->|Có| I["Incident coordinator"]
  H -->|Không| J["Consumer notification theo tác động"]
  I --> K["Acknowledge và runbook"]
  J --> K
~~~

Ma trận kiểm thử tối thiểu:

| Ca kiểm thử | Dữ liệu đầu vào | Kết quả mong đợi |
|---|---|---|
| Dependency nội bộ critical | dependency_type=internal, owner_team hợp lệ | Page đúng owner team |
| Dependency bên ngoài critical | dependency_type=external, owner_team là đội tích hợp | Page đội tích hợp nội bộ; có bước mở case vendor |
| Sự cố nhiều vùng | impact_scope=multi-region, severity=critical | Owner nhận page và incident coordinator được notify |
| Consumer bị ảnh hưởng | consumer_team và consumer_service hợp lệ | Đội consumer nhận notification/page theo SLO của mình |
| Owner bị thiếu | owner_team rỗng hoặc không tồn tại trong catalog | Alert đi fallback, không bị drop |
| Hai alert cùng dependency và vùng | Cùng dependency_id, region, alert_family | Grouping gộp notification theo chính sách |
| Alert triệu chứng cùng dependency | Alert gốc critical và consumer_symptom có cùng dependency_id/region | Inhibition áp dụng đúng phạm vi |
| Alert ở vùng khác | dependency_id giống nhau nhưng region khác | Không bị inhibition nhầm |
| Receiver lỗi | Integration nhận notification trả lỗi | Có retry/escalation hoặc cảnh báo delivery failure |
| Dependency phục hồi | Metric trở về ngưỡng bình thường | Alert resolved, notification kết thúc đúng vòng đời |

Có thể dùng các công cụ kiểm tra cấu hình của hệ thống đang triển khai, ví dụ lệnh amtool check-config <file-alertmanager.yml>, và kiểm tra rule bằng promtool check rules <file-rules.yml>. Với môi trường staging, tạo alert thử nghiệm có label đại diện cho từng loại dependency và xác nhận notification tới receiver đã đăng ký. Kiểm tra cả trường hợp route không khớp, owner bị xóa khỏi catalog, receiver ngừng hoạt động và hai vùng có trạng thái khác nhau.

Không dùng một alert production có thể gây paging thật để thử route. Dùng receiver kiểm thử, môi trường staging hoặc nhãn kiểm thử đã được cô lập. Sau khi đổi catalog hoặc cấu hình route, chạy lại các ca liên quan và lưu kết quả kiểm thử cùng thay đổi.

## 12. Những lỗi định tuyến thường gặp

- **Chỉ route tới consumer:** nhiều đội consumer cùng page dù nguyên nhân nằm ở một dependency dùng chung. Bổ sung route tới owner dependency và grouping theo dependency_id.
- **Chỉ route tới provider:** consumer không biết SLO sản phẩm đang bị ảnh hưởng. Thêm notification hoặc page cho consumer khi tác động vượt chính sách.
- **Gán owner bằng tên pod hoặc region:** ownership thay đổi theo triển khai và tạo route không ổn định. Dùng owner_team từ catalog.
- **Coi vendor là owner nội bộ:** không có đội chịu trách nhiệm mở case và giảm tác động. Gán owner_team cho đội tích hợp trong công ty.
- **Dùng nhãn cardinality cao:** grouping phân mảnh và hệ thống metric tăng tải. Chỉ dùng nhãn định tuyến ổn định.
- **Dùng inhibition quá rộng:** che mất sự cố độc lập ở vùng khác hoặc consumer khác. Khớp theo dependency_id và region.
- **Không có fallback:** alert thiếu metadata bị gửi vào nơi không ai theo dõi. Có fallback owner và cảnh báo chất lượng catalog.
- **Dùng continue không đúng:** route owner khớp đầu tiên làm các route incident coordinator hoặc consumer không được xét, hoặc bật continue quá rộng khiến một alert gửi tới nhiều đội không cần thiết. Kiểm thử thứ tự route và từng đường đi.
- **Tin vào status page của vendor:** trạng thái công khai không phản ánh đầy đủ vùng hoặc tích hợp của hệ thống. Đối chiếu với probe và metric từ consumer.
- **Không kiểm tra resolved:** notification đã gửi nhưng không có thông tin khi dependency phục hồi. Kiểm tra toàn bộ vòng đời alert.

## 13. Checklist vận hành

- [ ] Mỗi dependency production có dependency_id ổn định và owner_team nội bộ.
- [ ] Dependency nội bộ và bên ngoài được phân loại rõ.
- [ ] Consumer, region, criticality, escalation policy và runbook được khai báo.
- [ ] Alert có metadata đủ để xác định owner, consumer và phạm vi ảnh hưởng.
- [ ] Alert gốc và alert triệu chứng được phân biệt bằng alert_family.
- [ ] Critical alert được route tới owner; sự cố nhiều vùng có incident coordinator.
- [ ] Dependency ngoài được route tới đội tích hợp nội bộ và có quy trình liên hệ vendor.
- [ ] Grouping giữ dependency và region; inhibition chỉ áp dụng cho cùng dependency và cùng vùng.
- [ ] Owner rỗng, route không khớp và receiver lỗi đều có fallback.
- [ ] Đã kiểm thử owner, consumer, vendor, multi-region, grouping, inhibition và resolved.
- [ ] Dashboard theo dõi thời gian định tuyến, acknowledge, fallback và route failure.
- [ ] Catalog ownership được review định kỳ và sau thay đổi tổ chức.

Định tuyến tốt giúp alert đến đúng người có khả năng hành động, đồng thời giữ cho consumer và incident commander đủ thông tin để bảo vệ người dùng. Khi ownership được quản lý như dữ liệu có kiểm soát, alert mang metadata ổn định và mọi route đều có fallback cùng kiểm thử, sự cố dependency nội bộ hoặc bên ngoài có thể được xử lý xuyên suốt giữa các đội và các vùng.

