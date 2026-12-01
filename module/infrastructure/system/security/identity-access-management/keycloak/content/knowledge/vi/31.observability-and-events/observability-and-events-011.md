# Dashboard, người nhận cảnh báo và quy trình phản ứng

## Mục tiêu và phạm vi

Một dashboard có thể phát hiện lỗi rõ ràng nhưng người trực không biết ai chịu trách nhiệm. Một cảnh báo có thể tới đúng kênh nhưng không ai nhận xử lý. Một thay đổi có thể làm biểu đồ xanh trở lại trong khi người dùng một tenant vẫn không đăng nhập được. Quan sát hệ thống chỉ trở thành năng lực vận hành khi nối được **tín hiệu → người chịu trách nhiệm → hành động → kiểm chứng phục hồi**.

Với Keycloak, ảnh hưởng trải trên nhiều lớp: xác thực local, MFA, federation, OIDC/SAML, token/refresh, phiên và phân quyền. Vì vậy, quy trình phản ứng cần thể hiện phạm vi danh tính thực tế, thay vì coi mọi sự cố là một pod không khỏe.

Sau bài học, bạn có thể:

- Tổ chức dashboard theo ảnh hưởng dịch vụ và đường điều tra.
- Xác định chủ sở hữu, người nhận đầu tiên và cơ chế chuyển cấp.
- Phân biệt cảnh báo firing, thông báo được gửi, acknowledgement và sự cố đã xử lý.
- Thiết kế grouping, routing, silence và inhibition có giới hạn.
- Viết runbook với bằng chứng đầu vào, hành động và điều kiện dừng.
- Diễn tập từ lỗi giả lập đến thông báo, phối hợp và xác nhận phục hồi.

Nội dung thuộc chương **Quan sát và sự kiện**, áp dụng cho Keycloak làm nền tảng danh tính tập trung với realm, client, người dùng, role/group, OIDC/SAML, MFA, federation, phiên và nhiều tenant. Nội dung độc lập ngôn ngữ/framework ứng dụng, không phụ thuộc Java hay Spring.

## 1. Xây dựng một vòng phản ứng khép kín

```mermaid
flowchart LR
    S[Tín hiệu có chất lượng] --> D[Dashboard và detector]
    D --> R[Routing tới người chịu trách nhiệm]
    R --> A[Nhận xử lý và phân loại]
    A --> I[Điều tra và chọn hành động]
    I --> V[Kiểm chứng chức năng và quyền]
    V --> L[Theo dõi, đóng và cải thiện]
    L --> S
```

Mỗi mũi tên có thể bị đứt: metric không còn được thu, route không khớp nhãn, receiver hỏng, lịch trực sai hoặc runbook cần đăng nhập qua chính Keycloak đang lỗi.

Do đó, cần kiểm tra cả khả năng quan sát lẫn khả năng con người phản ứng. “Rule đang firing” chỉ chứng minh một điều kiện đã được đánh giá là đúng trong hệ thống rule; nó không chứng minh người trực đã biết và đang xử lý.

### 1.1. Các trạng thái cần tách riêng

| Trạng thái | Ý nghĩa |
|---|---|
| Có triệu chứng | Dịch vụ hoặc dữ liệu quan sát cho thấy bất thường |
| Alert firing | Điều kiện rule đạt theo logic và cửa sổ đã đặt |
| Notification được gửi | Hệ thống chuyển thông báo đã thực hiện bước gửi |
| Người nhận đã nhận xử lý | Có người xác nhận trách nhiệm và bước tiếp theo |
| Đã giảm ảnh hưởng | Một phần hoặc toàn bộ người dùng được phục hồi chức năng |
| Đã giải quyết | Đạt tiêu chí phục hồi và xử lý phần an ninh/dữ liệu liên quan |
| Đã đóng hồ sơ | Timeline, quyết định, bằng chứng và việc theo sau đã được ghi |

Một alert resolved không tự chứng minh incident resolved. Query có thể hết dữ liệu hoặc người dùng đã bỏ cuộc nên traffic giảm.

## 2. Bắt đầu từ các dịch vụ danh tính phải giữ

### 2.1. Inventory luồng và chủ sở hữu

Trước khi chọn panel, ghi những luồng mà tổ chức cam kết vận hành:

| Luồng | Phạm vi cần biết | Chủ sở hữu cần xác định |
|---|---|---|
| Login local và MFA | Realm, client, policy và nhóm người dùng | IAM/nền tảng danh tính |
| OIDC authorization/token/refresh | Client, loại flow, session policy | IAM và chủ ứng dụng |
| SAML login/logout | SP/IdP, metadata và trust | IAM và chủ tích hợp |
| Federation/broker | LDAP/IdP, mapping và liên kết tài khoản | IAM và chủ nguồn danh tính |
| Quản trị/provisioning | API/automation và quyền được giao | IAM và chủ automation |
| Phiên/failover | Topology, database/cache và mục tiêu gián đoạn | Nền tảng cùng các chủ hạ tầng |

Không cần mọi khách hàng nhìn cùng một dashboard. Nhưng người chịu trách nhiệm toàn nền tảng phải hiểu những nhóm luồng nào chưa được tín hiệu hiện tại bao phủ.

### 2.2. Tách ảnh hưởng và nguyên nhân

Ví dụ, “login hợp lệ qua IdP A thất bại ở realm R” là ảnh hưởng. “TLS tới IdP A lỗi” là một giả thuyết hoặc nguyên nhân đã xác minh. “CPU thấp” là dữ liệu bối cảnh, không phủ định ảnh hưởng đó.

Keycloak có tài liệu về Service Level Indicators và hướng dẫn dùng metrics khi mục tiêu dịch vụ không đạt; xem [Monitoring performance with Service Level Indicators](https://www.keycloak.org/observability/keycloak-service-level-indicators) và [Troubleshooting using metrics](https://www.keycloak.org/observability/metrics-for-troubleshooting).

Khi chọn chỉ số, đặt tên theo điều nó thực sự đo. Tỷ lệ HTTP 5xx khác tỷ lệ login lỗi; thời gian xử lý HTTP tại server khác thời gian hoàn tất một lần đăng nhập gồm redirect và MFA.

## 3. Thiết kế dashboard theo đường điều tra

### 3.1. Lớp tổng quan: người dùng đang chịu ảnh hưởng gì?

Màn hình đầu tiên nên giúp người trực trả lời nhanh:

- Môi trường/cluster và khoảng thời gian đang xem là gì?
- Dữ liệu còn mới và đủ target không?
- Luồng hợp lệ đại diện có thành công không?
- Lỗi/latency tập trung ở realm, client, IdP hay node nào theo dữ liệu có sẵn?
- Có thay đổi triển khai, cấu hình, secret hoặc chứng thư gần đó không?

Không đặt hàng trăm panel kỹ thuật có cùng độ ưu tiên ở màn hình đầu. Người trực cần thấy phạm vi ảnh hưởng trước khi tìm từng tài nguyên.

### 3.2. Lớp phân tích: tải, độ trễ, lỗi và phụ thuộc

| Nhóm panel | Nội dung gợi ý | Câu hỏi tiếp theo |
|---|---|---|
| Chất lượng dữ liệu | Target đang thu, độ mới mẫu, lỗi ingest/parser | Có thể tin kết luận hiện tại không? |
| Trải nghiệm/luồng | Probe đại diện và kết quả theo flow được cam kết | Nhóm người dùng nào bị ảnh hưởng? |
| Tải | HTTP RPS, active requests, login/refresh rate | Tải đổi hay thời gian giữ công việc tăng? |
| Độ trễ | Phân bố theo route/flow, tỷ lệ dưới ngưỡng | Nhóm chậm tập trung ở đâu? |
| Lỗi | HTTP status và error events theo phạm vi | Từ chối đúng hay lỗi của luồng hợp lệ? |
| Phụ thuộc | Database, cache, LDAP/IdP, network liên quan | Chỗ nào cần bằng chứng sâu hơn? |
| Năng lực và thay đổi | CPU/memory/limits/restart, deploy markers | Có tương quan với thay đổi nào? |

Keycloak cung cấp dashboard mẫu và hướng dẫn trực quan hóa hoạt động trong [Visualizing activities in dashboards](https://www.keycloak.org/observability/grafana-dashboards). Xem chúng như điểm bắt đầu; cần đối chiếu release, metric, nhãn, topology và nguồn dữ liệu thật của tổ chức.

### 3.3. Lớp chi tiết: liên kết tới bằng chứng

Từ panel, cung cấp đường tới truy vấn events/logs/traces hoặc tài liệu cấu hình liên quan với cùng cửa sổ thời gian và phạm vi. Người trực không nên phải nhập lại mọi bộ lọc khi chuyển công cụ.

Liên kết không được chứa access token, client secret hoặc dữ liệu cá nhân không cần thiết. Các nguồn chi tiết vẫn phải kiểm tra quyền; quyền xem một biểu đồ tổng hợp không tự cho phép đọc representation của admin events.

Nếu dashboard theo tenant, bộ lọc tenant không thay cho kiểm soát truy cập tại nguồn. Cần ngăn người xem đổi biến URL/query để nhìn dữ liệu ngoài phạm vi được giao.

### 3.4. Định nghĩa cho mỗi panel

Mỗi panel quan trọng nên có mô tả ngắn:

```text
Mục đích và luồng được đo
Nguồn, tên metric/event và đơn vị
Bộ lọc, nhãn và cửa sổ
Cách tổng hợp nhiều instance
Ý nghĩa của 0, không có traffic và không đủ dữ liệu
Giới hạn của phép đo
Liên kết tới runbook/chủ sở hữu
```

Không dùng màu xanh làm mặc định cho query rỗng. Một panel không có dữ liệu cần thể hiện trạng thái khác với có dữ liệu và không có lỗi.

### 3.5. Health là tín hiệu instance, không phải toàn bộ trải nghiệm

Keycloak phân biệt startup, liveness và readiness ở các health endpoint. Readiness hỗ trợ quyết định instance có nhận request, liveness phục vụ kiểm tra tiến trình hoạt động; xem [Tracking instance status with health checks](https://www.keycloak.org/observability/health).

Không dùng readiness thất bại như một lệnh restart toàn cluster bất kể nguyên nhân. Nếu phụ thuộc chung đang lỗi, restart có thể không khôi phục nó và còn làm tăng gián đoạn.

Health xanh cũng không thay phép thử OIDC/SAML, MFA hoặc tenant cụ thể. Một client sai redirect hay một IdP lỗi có thể không làm tất cả health checks chuyển trạng thái.

## 4. Xác định người nhận và người chịu trách nhiệm

### 4.1. Có một đầu mối cho mỗi sự cố

Một sự cố có thể cần nhiều nhóm, nhưng phải có người đang chịu trách nhiệm điều phối. Tránh trạng thái mỗi người nghĩ một nhóm khác đã nhận.

Ma trận minh họa:

| Nhóm triệu chứng | Đầu mối nhận ban đầu | Nhóm phối hợp |
|---|---|---|
| Đăng nhập/token lỗi diện rộng | Trực nền tảng danh tính | Hạ tầng, database, chủ ứng dụng |
| Một client lỗi sau deploy | Đầu mối danh tính hoặc ứng dụng theo thỏa thuận | Chủ client và IAM |
| IdP/LDAP riêng lỗi | Đầu mối IAM | Chủ nguồn danh tính và mạng |
| Phân quyền/tenant isolation bất thường | Đầu mối an ninh/IAM được giao | Chủ ứng dụng và vận hành |
| Brute force/replay nghi ngờ | Nhóm an ninh theo phạm vi | IAM, proxy/WAF, chủ client |
| Thu thập/cảnh báo hỏng | Chủ nền tảng quan sát | IAM và hạ tầng |

Bảng không ấn định cơ cấu tổ chức dùng chung. Điều cần có là chủ sở hữu cụ thể, cách liên hệ được kiểm chứng và người dự phòng.

### 4.2. Người nhận đầu tiên cần làm gì?

Người nhận không nhất thiết tự giải quyết mọi dependency. Họ cần:

1. Xác nhận đã nhận và đang chịu trách nhiệm ban đầu.
2. Xác minh dữ liệu, mức ảnh hưởng và phạm vi.
3. Chọn phân loại và chuyển cấp phù hợp.
4. Ghi bước tiếp theo và thời điểm cập nhật.
5. Giữ điều phối đến khi người khác nhận bàn giao rõ ràng.

Forward thông báo vào một kênh khác chưa phải bàn giao. Cần có xác nhận từ người/nhóm nhận trách nhiệm.

### 4.3. Lịch trực, kênh dự phòng và phụ thuộc đăng nhập

Kiểm tra lịch trực, múi giờ, thay ca và ngày nghỉ theo thực tế tổ chức. Một địa chỉ nhóm vẫn tồn tại không chứng minh có người theo dõi ngoài giờ.

Cần đường truy cập thông tin/điều phối khi chính Keycloak lỗi. Nếu dashboard, tài liệu runbook và hệ thống gọi người trực đều chỉ đăng nhập qua realm đang hỏng, quy trình có vòng phụ thuộc.

Chuẩn bị phương án truy cập khẩn cấp độc lập theo chính sách, được giới hạn và kiểm toán. Không giải quyết sự cố bằng cách mở đường quản trị yếu tạm thời mà chưa có thiết kế.

## 5. Mức độ cảnh báo và chuyển cấp

### 5.1. Phân loại theo ảnh hưởng và độ khẩn cấp

| Mức minh họa | Điều kiện tổ chức có thể dùng | Kỳ vọng hành động |
|---|---|---|
| Khẩn cấp | Luồng danh tính quan trọng lỗi rộng, rủi ro quyền nghiêm trọng hoặc nguy cơ xâm phạm cần xử lý ngay | Gọi trực và điều phối incident |
| Cần xử lý sớm | Một phần client/tenant lỗi kéo dài hoặc năng lực gần giới hạn với ảnh hưởng rõ | Nhận xử lý theo thời hạn đã cam kết |
| Theo dõi/cải thiện | Xu hướng hoặc vấn đề chưa đòi hành động tức thời | Tạo việc có chủ sở hữu và thời hạn phù hợp |

Tên P1/P2, critical/warning hoặc thời hạn cụ thể phải theo quy ước nội bộ. Không gắn mức khẩn cấp cho mọi login failure; cũng không hạ mức một lỗi quyền truy cập nghiêm trọng chỉ vì ít người dùng bị ảnh hưởng.

### 5.2. Chuyển cấp có điều kiện rõ

Ví dụ điều kiện cần ghi trong runbook:

```text
Không có ai acknowledge trong mục tiêu đã đặt
Phạm vi client/tenant bị ảnh hưởng mở rộng
Không có giả thuyết có thể kiểm chứng sau khoảng điều tra đã giới hạn
Gặp giới hạn quyền hoặc cần chủ dependency can thiệp
Có dấu hiệu xâm phạm hoặc truy cập chéo tenant
Sắp hết thời gian còn lại để phục hồi theo phương án đã chuẩn bị
```

Thời hạn nên được tổ chức chốt và diễn tập. Khi chuyển cấp, gửi phạm vi, bằng chứng đã có và việc cần hỗ trợ, thay vì chỉ gửi lại một ảnh màn hình.

### 5.3. Không đánh đồng nhắc lại với escalation

Một công cụ gửi lại cùng thông báo sau một giờ chỉ nhắc lại, không tự biết người trực đã nhận hay cần gọi cấp khác. Cơ chế acknowledgement và escalation có thể nằm ở hệ thống incident/on-call hoặc quy trình tổ chức riêng.

Phải kiểm chứng tích hợp thực tế. Không coi receiver tồn tại trong file cấu hình là bằng chứng có cơ chế gọi người dự phòng.

## 6. Routing và giảm nhiễu có kiểm soát

### 6.1. Nhãn ổn định để routing

Có thể dùng các nhãn như service, environment, cluster, realm, category, severity và team. Chọn giá trị từ cấu hình có kiểm soát, tránh dùng trực tiếp chuỗi không tin cậy từ request làm nhãn điều phối.

Đặt giá trị biến động như số lỗi hiện tại hoặc mô tả dài vào nội dung thông báo, không làm khóa nhận diện alert thay đổi ở mỗi lần đánh giá. Không dùng user/session/token làm label cảnh báo.

Alertmanager cung cấp grouping, deduplication, routing, silence và inhibition; xem [Alertmanager concepts](https://prometheus.io/docs/alerting/latest/alertmanager/). Những cơ chế này xử lý thông báo; vẫn cần quy trình con người và kiểm chứng phục hồi.

### 6.2. Ví dụ cây route

Đoạn dưới minh họa phần routing, không phải cấu hình hoàn chỉnh. Các receiver chỉ là tên logic và phải được khai báo, nối với kênh thật, bảo vệ credential và thử ở môi trường phù hợp trước khi sử dụng.

```yaml
route:
  receiver: identity-fallback
  group_by: [alertname, environment, cluster, realm]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 2h
  routes:
    - receiver: security-oncall
      matchers:
        - 'service="keycloak"'
        - 'category="security"'
      continue: true

    - receiver: identity-page
      matchers:
        - 'service="keycloak"'
        - 'severity="critical"'

    - receiver: identity-queue
      matchers:
        - 'service="keycloak"'
        - 'severity="warning"'
```

Ý định của ví dụ: cảnh báo security được gửi tới đầu mối an ninh rồi tiếp tục xét các route kế tiếp; cảnh báo critical của Keycloak có thể đồng thời tới đầu mối danh tính. Cảnh báo không khớp nhánh con vẫn cần receiver fallback được theo dõi.

Trong Alertmanager, route con mặc định dừng xét các nhánh cùng cấp sau khi khớp, trừ khi dùng `continue`. Các khoảng group/repeat điều khiển gom và gửi thông báo, không phải thời hạn acknowledgement của con người. Xem [Alertmanager configuration](https://prometheus.io/docs/alerting/latest/configuration/).

Các thời gian và nhãn trong ví dụ phải được thay theo mục tiêu nội bộ; nó chưa cài lịch trực, escalation hay kiểm tra kênh nhận.

### 6.3. Grouping, inhibition và silence khác nhau

| Cơ chế | Mục đích | Giới hạn cần nhớ |
|---|---|---|
| Grouping | Gom các alert liên quan vào thông báo dễ xử lý | Không gom quá rộng làm mất client/tenant bị ảnh hưởng |
| Deduplication | Giảm gửi lặp cho cùng alert theo hệ thống triển khai | Phải kiểm tra nhãn/nguồn có ổn định không |
| Inhibition | Giảm thông báo phụ khi một alert điều kiện khác đang firing | Không che rủi ro an ninh độc lập chỉ vì có incident khả dụng |
| Silence | Tạm ngừng thông báo theo phạm vi và thời gian | Không giải quyết nguyên nhân và không phải xóa dữ liệu |

Đặt silence có chủ sở hữu, lý do, matcher và hạn. Không silence toàn nền tảng lâu dài vì một rule bị ồn. Khi bảo trì, giữ tín hiệu cần thiết để biết ngoài phạm vi dự kiến có xảy ra vấn đề khác không.

## 7. Nội dung thông báo phải giúp bước đầu tiên

### 7.1. Mẫu thông báo

```text
Dịch vụ: Keycloak / nền tảng danh tính
Mức độ và trạng thái: <theo-quy-uoc>
Phạm vi: <environment, cluster, realm, client/IdP neu co>
Quan sát: <chi-so/luong-that-bai va cua-so>
Bắt đầu quan sát: <timestamp va timezone>
Ảnh hưởng đã xác nhận: <pham-vi-da-biet>
Chưa xác định: <diem-con-thieu-bang-chung>
Chủ sở hữu ban đầu: <nhom-truc>
Dashboard/Runbook: <tham-chieu-co-kiem-soat-truy-cap>
Bước đầu: <xac-minh-du-lieu-va-luong-dai-dien>
```

Không ghi “100% người dùng bị ảnh hưởng” khi mới biết một probe thất bại. Nêu điều đã đo và phạm vi được bao phủ.

### 7.2. Giới hạn dữ liệu nhạy cảm

Kênh nhận cảnh báo thường có phạm vi người đọc rộng hơn kho audit. Không đưa access/refresh token, OTP, secret, private key hoặc payload representation vào thông báo.

Username, IP và user ID cũng có thể nhạy cảm. Dùng tham chiếu tới nguồn điều tra có quyền đọc phù hợp khi cần chi tiết; không công khai dữ liệu cá nhân để tạo thuận tiện trong incident.

Một ảnh dashboard có bộ lọc tenant hoặc tên client nội bộ cũng cần được chia sẻ theo phạm vi đúng.

## 8. Runbook cho nền tảng danh tính

### 8.1. Cấu trúc tối thiểu

Runbook cần gắn với một nhóm triệu chứng và có các phần:

1. Mục tiêu, phạm vi và điều kiện bắt đầu.
2. Nguồn dữ liệu cần kiểm tra và giới hạn của chúng.
3. Quyền/truy cập cần có, chủ sở hữu và cách chuyển cấp.
4. Các bước phân loại, giả thuyết và phép kiểm chứng.
5. Hành động giảm ảnh hưởng cùng điều kiện dừng/quay lại.
6. Tiêu chí phục hồi và theo dõi sau thay đổi.
7. Bằng chứng cần giữ và việc cập nhật hồ sơ.

“Restart Keycloak” không phải runbook đầy đủ. Một bước có tác động cần nêu tại sao phù hợp, node/phạm vi nào, điều kiện phụ thuộc và dấu hiệu thành công/thất bại.

### 8.2. Những kiểm tra đầu thường dùng

| Câu hỏi | Nguồn cần xem |
|---|---|
| Dữ liệu còn đủ và mới? | Target inventory, scrape/ingest, parser và thời gian |
| Luồng nào bị ảnh hưởng? | Probe, HTTP/user events, phản ánh đã xác minh |
| Riêng client/tenant hay rộng? | Bộ lọc có dữ liệu thật và inventory tích hợp |
| Có thay đổi gần đây? | Deploy/config revision, admin events, secret/cert lifecycle |
| Dependency có chậm/lỗi? | Database/cache, LDAP/IdP, network/TLS/DNS |
| Có dấu hiệu an ninh? | Lockout, thay quyền, replay/nguồn bất thường và audit liên quan |

Các kiểm tra chỉ đọc thường giúp giảm bất định trước khi can thiệp. Không thay đổi nhiều cấu hình cùng lúc mà không biết thay đổi nào đã tác động.

### 8.3. Giới hạn hành động cần ghi rõ

Những phản ứng sau cần căn cứ và phạm vi phù hợp:

- Tăng replica hoặc DB pool khi dependency đang quá tải.
- Kéo dài timeout/session chỉ để giảm refresh failures.
- Tắt MFA, rotation, TLS hoặc kiểm tra giao thức để flow chạy lại.
- Cấp quyền quản trị rộng khi automation bị từ chối.
- Xóa event/lockout như một cách làm biểu đồ sạch.
- Đổi lại image sau khi database đã migration mà chưa có phương án dữ liệu tương thích.

Runbook cần hướng dẫn kiểm chứng nguyên nhân và chọn hành động được hỗ trợ. Tính khẩn cấp không làm các thay đổi này tự trở thành phù hợp.

## 9. Quy trình phản ứng trong một incident

### 9.1. Nhận và định phạm vi

Người trực xác nhận nhận xử lý, ghi thời gian và kiểm tra chất lượng dữ liệu. Xác định realm/client/IdP/luồng bị ảnh hưởng, mức độ và những gì chưa rõ.

Tạo một nơi lưu timeline/quyết định theo quy trình tổ chức. Ghi nguồn và timezone nhất quán để đối chiếu giữa metrics, events và hệ thống ngoài.

### 9.2. Điều tra bằng giả thuyết có thể kiểm chứng

Ví dụ: “IdP A lỗi sau rotation secret” cần được kiểm tra bằng thời điểm thay đổi, lỗi ở bước liên quan và registration/credential hiện hành. Việc hai sự kiện gần nhau chỉ tạo giả thuyết, chưa chứng minh nhân quả.

Phân công một người điều phối và các người thực hiện phần việc cụ thể. Tránh nhiều người cùng thay một client hoặc cùng retry migration mà không biết nhau.

### 9.3. Giảm ảnh hưởng và quản lý quyết định

Trước mỗi hành động có tác động, ghi:

```text
Giả thuyết hoặc mục đích
Phạm vi tài nguyên/người dùng
Người thực hiện và căn cứ quyền
Thay đổi cụ thể
Tín hiệu cần quan sát sau thay đổi
Điều kiện dừng/quay lại
Thời gian còn lại và phụ thuộc
```

Nếu có dấu hiệu xâm nhập, kết hợp quy trình ứng cứu, bảo toàn bằng chứng và xử lý quyền/khóa phù hợp. Không chỉ khôi phục tốc độ login rồi bỏ qua việc truy cập trái phép có thể còn tồn tại.

### 9.4. Cập nhật người liên quan

Cập nhật ngắn gồm ảnh hưởng đã xác nhận, tiến độ, hành động đang thực hiện và thời điểm cập nhật tiếp theo theo thỏa thuận. Khi chưa rõ nguyên nhân, nói rõ chưa xác nhận thay vì nêu một dependency như thủ phạm chắc chắn.

Không để người điều tra phải liên tục trả lời các câu hỏi trùng lặp ở nhiều kênh. Cơ chế điều phối nên giúp chuyên gia tập trung vào việc được giao.

### 9.5. Xác minh phục hồi

| Khu vực | Điều cần xác minh nếu thuộc phạm vi |
|---|---|
| Thu thập | Metrics/events/probes vẫn có dữ liệu hợp lệ |
| Chức năng | Login, MFA, token/refresh, OIDC/SAML hoặc broker đại diện đạt |
| Quyền | Truy cập hợp lệ được phép, quyền thiếu và chéo tenant bị từ chối |
| Phụ thuộc | Độ trễ/lỗi trở lại mức chấp nhận, không chỉ health tạm xanh |
| Client | Retry storm dừng, storage/session/trust không còn lệch |
| Thay đổi | Không để lại bảo vệ bị tắt hoặc quyền khẩn cấp quá phạm vi |
| Dữ liệu/an ninh | Những tác động phát sinh đã được xử lý hoặc có việc theo sau rõ |

Cần khoảng quan sát sau thay đổi phù hợp với chu kỳ xảy ra lỗi. Một refresh failure theo chu kỳ dài có thể chưa được kiểm chứng chỉ bằng một lần login ngay sau sửa.

## 10. Ví dụ: lỗi broker sau thay đổi credential

Một nền tảng có ba realm. Lúc 09:00 có đợt xoay credential của IdP A. Lúc 09:05, cảnh báo báo lỗi broker tăng ở realm workforce, trong khi HTTP tổng thể và hai realm còn lại khá ổn định.

| Bước | Quyết định có căn cứ |
|---|---|
| Nhận | Trực IAM acknowledge, ghi phạm vi workforce/IdP A |
| Xác minh | Kiểm tra đủ target, event theo bước và luồng thử qua IdP A |
| Phân loại | Tạm xác nhận ảnh hưởng broker, chưa gọi là toàn Keycloak ngừng hoạt động |
| Phối hợp | Gọi chủ IdP và chủ quy trình rotation cùng xem registration/tham chiếu secret |
| Điều tra | Đối chiếu admin events/revision và lỗi ở bước lấy token |
| Xử lý | Cập nhật đúng credential/tham chiếu hiện hành theo quy trình |
| Kiểm chứng | Broker login, first login nếu liên quan, MFA/trust và các client bị ảnh hưởng |
| Theo dõi | Xác nhận dữ liệu còn đủ, không có lỗi quay lại theo chu kỳ |

Nếu credential cũ đã bị thu hồi, chép nó từ backup về không phải giải pháp. Nếu group cảnh báo quá rộng, hai realm khỏe có thể làm mean/tỷ lệ chung che phạm vi workforce; dashboard cần cho phép thu hẹp theo dữ liệu thực sự có.

Sau incident, kiểm tra vì sao rollout credential chưa được xác minh đầy đủ, dashboard/route nào giúp hoặc làm chậm điều tra và việc theo sau thuộc về ai.

## 11. Diễn tập cả con người lẫn công cụ

### 11.1. Các tình huống cần thử

| Tình huống thử được kiểm soát | Điều cần chứng minh |
|---|---|
| Một route/client hợp lệ lỗi | Dashboard và alert định phạm vi đúng |
| Một IdP thử lỗi | Người nhận đúng và chủ dependency được phối hợp |
| Một node mất scrape | Không hiểu nhầm thành hết tải/lỗi |
| Nhiều alert cùng nguyên nhân | Grouping giảm nhiễu nhưng vẫn xem được thành phần ảnh hưởng |
| Cảnh báo có dấu hiệu security cùng lỗi khả dụng | Không bị inhibition che mất đường ứng cứu |
| Người trực chính không nhận | Cơ chế chuyển cấp thật sự gọi được người dự phòng |
| Keycloak/SSO bị gián đoạn | Vẫn truy cập runbook và điều phối theo phương án chuẩn bị |
| Receiver hoặc tích hợp thông báo lỗi | Có phát hiện và đường dự phòng phù hợp |
| Phục hồi và thay ca | Bàn giao rõ người sở hữu, trạng thái và việc còn mở |

Diễn tập dùng môi trường/danh tính/kênh thử được phép và tránh tác động người dùng thật. Mục tiêu là kiểm chứng vòng phản ứng, không chỉ làm rule chuyển firing.

### 11.2. Đo những thời gian có ý nghĩa

Có thể theo dõi thời gian từ triệu chứng tới phát hiện, tới người nhận acknowledge, tới giảm ảnh hưởng và tới xác minh phục hồi. Định nghĩa điểm bắt đầu/kết thúc nhất quán.

Thời gian gửi một webhook thành công khác thời gian một người nhận trách nhiệm. Thời gian alert resolved khác thời gian hoàn tất xử lý quyền hoặc dữ liệu.

Ghi cả alert thiếu runbook, không có owner, sai route, nhiễu hoặc cần quyền mà người trực không có. Những điểm này cần được sửa như các lỗi vận hành cụ thể.

### 11.3. Quản lý phiên bản và kiểm tra lại

Dashboard, rule, route, danh sách owner và runbook cần có revision, chủ sở hữu và quá trình xem xét phù hợp. Khi thay release Keycloak, topology, feature, client hoặc nhóm vận hành, đánh giá những phần bị ảnh hưởng.

Không đổi ngưỡng trong incident rồi quên lý do. Ghi thay đổi tạm thời, thời hạn xem lại và tiêu chí giữ/bỏ sau khi có dữ liệu ổn định.

## 12. Bài tập áp dụng

Bạn nhận một hệ thống có dashboard nhiều panel nhưng không có mô tả đơn vị; mọi alert gửi vào một nhóm chat; một silence toàn realm đã tồn tại lâu; runbook chỉ ghi restart; dashboard và tài liệu chỉ đăng nhập qua chính realm đó.

**Yêu cầu:** đề xuất bộ thay đổi để có vòng phản ứng hoàn chỉnh.

**Hướng phân tích:**

1. Xác định luồng danh tính quan trọng, chủ sở hữu và khoảng trống quan sát.
2. Tổ chức màn hình ảnh hưởng, lớp phân tích và liên kết tới bằng chứng được bảo vệ.
3. Ghi đơn vị, cửa sổ, bộ lọc, cách tổng hợp và trạng thái không đủ dữ liệu cho panel chính.
4. Xác định receiver đầu tiên, lịch trực/dự phòng, acknowledgement và chuyển cấp.
5. Thay silence rộng bằng xử lý nguyên nhân/rule và phạm vi tạm thời có hạn khi cần.
6. Viết runbook có kiểm tra dữ liệu, phân loại, hành động có căn cứ và tiêu chí phục hồi.
7. Chuẩn bị truy cập điều phối khi SSO lỗi theo chính sách, rồi diễn tập.
8. Kiểm chứng từ tín hiệu đến người nhận, hành động và luồng đăng nhập/phân quyền sau phục hồi.

Kết quả bàn giao cần gồm sơ đồ dashboard, ma trận người nhận/chủ sở hữu, logic routing và một runbook đã diễn tập. Những tài sản này phải giúp một người trực khác hiểu tình trạng, nhận trách nhiệm và kiểm chứng dịch vụ danh tính đã trở lại đúng chức năng, ngay cả khi người thiết kế ban đầu không có mặt.