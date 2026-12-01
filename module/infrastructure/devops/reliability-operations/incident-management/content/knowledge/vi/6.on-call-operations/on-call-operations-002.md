# Chuẩn bị năng lực tối thiểu trước khi tham gia ca trực

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích thế nào là **đủ sẵn sàng để trực vận hành**, khác với việc chỉ được thêm tên vào lịch trực hoặc có tài khoản production.
- Xác định kiến thức, kỹ năng, công cụ và quyền hạn bắt buộc của người trực tiếp nhận cảnh báo ban đầu.
- Thực hiện quy trình nhận cảnh báo, đánh giá ảnh hưởng, sử dụng runbook, huy động hỗ trợ và bàn giao trách nhiệm khi cần.
- Chuẩn bị quyền truy cập an toàn, kênh liên lạc, môi trường làm việc và cách phản ứng khi một công cụ chính không khả dụng.
- Hoàn thành diễn tập thực hành có tiêu chí quan sát được trước khi trực độc lập; biết khi nào phải dừng và yêu cầu hỗ trợ.

Bài này thuộc chương **Trực vận hành** của module **DEVOPS_INCIDENT_MANAGEMENT**. Mục tiêu của module là quản lý sự cố dịch vụ từ **phát hiện, phân cấp mức độ ảnh hưởng, Incident Command, điều tra, giảm thiểu, xác nhận khôi phục** đến **truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Những năng lực dưới đây là điểm xuất phát để người mới có thể tham gia chuỗi xử lý đó một cách an toàn.

> **Nguyên tắc:** Sẵn sàng trực không có nghĩa là phải tự giải quyết được mọi sự cố. Người trực cần **nhận ra vấn đề, đánh giá rủi ro, thực hiện việc được phép và gọi đúng người kịp thời**, kể cả khi chưa tìm được nguyên nhân.

## 1. “Đủ năng lực trực” được hiểu như thế nào?

Một người được xem là sẵn sàng tham gia ca trực khi có thể chứng minh, trong bối cảnh dịch vụ được giao, rằng họ:

1. **Nhận được cảnh báo:** pager và kênh dự phòng hoạt động, hiểu cảnh báo nào cần phản hồi ngay.
2. **Nắm phạm vi hỗ trợ:** biết dịch vụ, môi trường, phụ thuộc, giờ cam kết và loại yêu cầu ngoài phạm vi.
3. **Ước lượng được tác động:** phân biệt tín hiệu hạ tầng với trải nghiệm khách hàng, xác định mức nghiêm trọng ban đầu hoặc nêu được điều chưa biết.
4. **Điều tra an toàn:** biết mở dashboard/log/traces và chạy bước chẩn đoán được cho phép trong runbook.
5. **Giảm thiểu có kiểm soát:** biết hành động nào được tự thực hiện, hành động nào phải được phê duyệt, cách dừng hoặc rollback.
6. **Phối hợp ứng phó:** tuyên bố hoặc kích hoạt incident đúng tiêu chí, gọi backup/SME/Incident Commander (IC), báo cáo rõ ràng.
7. **Giữ tính liên tục:** ghi nhật ký ngắn gọn, theo dõi tiêu chí khôi phục, bàn giao ca và việc còn mở.

Bảy tiêu chí phải được **kiểm tra bằng thao tác hoặc diễn tập**, không chỉ bằng câu trả lời lý thuyết. Có quyền vào dashboard nhưng không biết tìm chỉ số liên quan chưa đủ; thuộc tên người quản lý nhưng không thể gọi qua tuyến escalation cũng chưa đủ.

### 1.1. Phân biệt “có khả năng trực” và “đủ điều kiện trực độc lập”

| Trạng thái | Hình thức tham gia | Điều kiện |
| --- | --- | --- |
| **Đang học (trainee)** | Học kiến trúc, runbook, bảo mật, quan sát ca trực | Chưa chịu trách nhiệm pager production |
| **Trực kèm (shadow)** | Theo người có kinh nghiệm, quan sát quyết định và diễn biến | Có môi trường truy cập thích hợp; không tự ý thao tác ngoài quyền |
| **Thực hành có giám sát (paired)** | Tự phân tích cảnh báo và đề xuất hành động, có người đủ năng lực duyệt/đồng hành | Đã qua các bài thực hành cốt lõi; đường gọi mentor rõ ràng |
| **Trực độc lập (primary eligible)** | Có thể đứng primary cho phạm vi được chứng nhận | Đạt tiêu chí đầu vào, hoàn thành diễn tập, có quyền và pager hợp lệ |
| **Hỗ trợ chuyên sâu (SME/backup theo chuyên môn)** | Nhận một phần trách nhiệm kỹ thuật theo phân công | Có năng lực phù hợp miền đang hỗ trợ; không tự động bao phủ mọi dịch vụ |

Các mức này là **mô hình gợi ý** cho chương trình nội bộ, không phải chức danh hay chuẩn chứng nhận chung. Đội có thể điều chỉnh số mức, nhưng phải công bố ai được phép trực độc lập ở **dịch vụ nào**, tránh suy ra “đã trực API A thì trực được database B”.

### 1.2. Ranh giới trách nhiệm

Người trực ban đầu là **đầu mối tiếp nhận và điều phối kỹ thuật đầu tiên**. Họ không mặc định là chủ sở hữu mọi thành phần phụ thuộc, người phát ngôn công khai, người duyệt thay đổi khẩn cấp hoặc IC. Khi incident nghiêm trọng, vai trò thường được tách:

- **Primary responder:** khảo sát triệu chứng, kiểm tra tín hiệu, giảm thiểu theo quyền hạn, cung cấp dữ liệu.
- **Backup/SME:** hỗ trợ điều tra song song, xử lý thành phần được giao, thay thế primary nếu người này không thể tiếp tục.
- **Incident Commander:** giữ bức tranh tổng thể, phân công, quản lý nhịp cập nhật và quyết định leo thang.
- **Đầu mối truyền thông:** cập nhật stakeholder/status page theo thông tin đã xác minh và chính sách tổ chức.

Nếu một người đang kiêm nhiều vai trò trong incident nhỏ, hãy ghi lại vai trò đang đảm nhiệm. Khi tác động lớn, gọi người hỗ trợ để không vừa phải sửa lỗi vừa một mình điều phối mọi trao đổi.

## 2. Nắm được dịch vụ trước khi cầm pager

### 2.1. Bản đồ hệ thống tối thiểu

Người mới nên tự giải thích được tuyến xử lý của ít nhất **một yêu cầu người dùng quan trọng**. Ví dụ, với dịch vụ giả định Payment API:

~~~mermaid
flowchart LR
    U["Khách hàng"] --> LB["API Gateway / Load Balancer"]
    LB --> API["Payment API"]
    API --> DB[("Payment Database")]
    API --> MQ["Hàng đợi sự kiện"]
    API --> PSP["Nhà cung cấp thanh toán"]
    API --> OBS["Metrics / Logs / Traces"]
    MQ --> WK["Settlement Worker"]
~~~

Sơ đồ đủ hữu ích khi người trực biết trả lời:

- **Chức năng thiết yếu:** tạo lệnh thanh toán, nhận kết quả, đối soát hoặc hoàn tiền; hành trình nào quyết định trải nghiệm người dùng?
- **Ranh giới sở hữu:** đội nào vận hành API, database dùng chung, queue, gateway và tích hợp nhà cung cấp?
- **Điểm lỗi đáng chú ý:** timeout từ nhà cung cấp, kết nối database cạn, queue tích tụ, worker ngừng, deployment lỗi, chứng chỉ hết hạn.
- **Chỉ số sức khỏe:** thành công/thất bại của giao dịch, độ trễ, tỷ lệ lỗi, saturation, queue lag, kết quả synthetic test và chỉ số kinh doanh nếu có.
- **Phạm vi triển khai:** region, cluster, namespace, môi trường production/staging và các đường dẫn tới service catalog.

Một dấu hiệu phổ biến của sự cố nhiều đội là **triệu chứng nằm ở Payment API nhưng nguyên nhân liên quan database hoặc nhà cung cấp**. Người trực phải biết gọi chủ sở hữu phụ thuộc trong khi vẫn giữ trách nhiệm đối với tác động của dịch vụ mình cho đến khi có bàn giao được xác nhận.

### 2.2. Hiểu SLI, SLO và tiêu chí tác động

- **SLI (Service Level Indicator):** phép đo sức khỏe từ góc nhìn dịch vụ, ví dụ tỷ lệ thanh toán thành công hoặc độ trễ yêu cầu.
- **SLO (Service Level Objective):** mục tiêu cho SLI trong khoảng thời gian xác định; hỗ trợ cân nhắc mức rủi ro và ưu tiên.
- **Alert:** tín hiệu cần quan sát/điều tra; không phải mọi alert đều là incident.
- **Severity:** mức độ ảnh hưởng thực tế hoặc dự kiến đến khách hàng, nghiệp vụ, dữ liệu và an toàn.

Người trực không chỉ đọc CPU hay pod restart. Chẳng hạn, CPU 95% có thể chưa ảnh hưởng giao dịch, trong khi một lỗi cấu hình làm 30% thanh toán thất bại cần được xử lý ngay dù CPU bình thường. **Phân cấp sự cố theo tác động và rủi ro**, dựa trên định nghĩa Sev của chính tổ chức. Trong trường hợp thông tin thiếu, ghi rõ mức đánh giá tạm thời và chủ động tìm dữ liệu xác minh.

### 2.3. Bộ tài liệu cần biết tìm ở đâu

| Tài liệu | Người trực cần lấy được điều gì? |
| --- | --- |
| Service catalog và sơ đồ phụ thuộc | Ai sở hữu dịch vụ, các dependency và đường liên hệ |
| Runbook theo loại cảnh báo | Cách xác minh, chẩn đoán, giảm thiểu, dừng thao tác, gọi hỗ trợ |
| Dashboard và công cụ log/trace | SLI, lỗi, độ trễ, tỷ lệ thành công, triệu chứng theo region/phiên bản |
| Lịch trực và escalation policy | Ai là primary, backup, IC/SME, ngưỡng ACK, kênh dự phòng |
| Chính sách severity và tuyên bố incident | Khi nào mở incident, ai được kích hoạt quy trình, chu kỳ cập nhật |
| Quy trình change/rollback, quyền truy cập | Hành động nào an toàn, bước cần phê duyệt, nguồn nhật ký thay đổi |
| Tài liệu khôi phục và postmortem trước | Lỗi từng gặp, cách xác minh hồi phục, những giả thuyết có thể kiểm tra |

**Kiểm tra bằng thực hành:** nhờ người học tìm tài liệu từ cổng nội bộ mà không đưa sẵn liên kết chính xác, sau đó yêu cầu chỉ ra runbook phù hợp với một cảnh báo giả định. Nếu đường dẫn hỏng hoặc quyền đọc thiếu, đó là lỗi chuẩn bị cần sửa trước ca trực.

## 3. Làm chủ đường nhận cảnh báo và phân loại ưu tiên

### 3.1. Đường đi từ tín hiệu tới người phản hồi

~~~mermaid
flowchart TD
    M["Metrics / Logs / Synthetics"] --> A["Alert rule và đánh giá tác động"]
    A --> R["Routing theo dịch vụ, mức độ, giờ hỗ trợ"]
    R --> P["Page primary"]
    P --> ACK{"ACK hợp lệ?"}
    ACK -- "Có" --> TRIAGE["Triage và phản hồi"]
    ACK -- "Không, quá ngưỡng" --> B["Page backup / tuyến kế tiếp"]
    B --> TRIAGE
    TRIAGE --> DEC{"Có đủ tiêu chí incident?"}
    DEC -- "Có" --> IC["Kích hoạt incident / IC / SME"]
    DEC -- "Chưa" --> T["Theo dõi hoặc xử lý ticket"]
    IC --> REC["Giảm thiểu và xác minh khôi phục"]
~~~

Người trực cần phân biệt:

- **Thông báo (notification):** có thể là email/chat, chưa yêu cầu hành động khẩn cấp.
- **Page:** cảnh báo đòi hỏi người chịu trách nhiệm xác nhận và đánh giá trong thời gian đã quy định.
- **ACK (acknowledge):** đã nhận trách nhiệm xử lý ban đầu; **không có nghĩa đã khắc phục**.
- **Escalation vì không ACK:** công cụ tự gọi tuyến kế tiếp khi quá ngưỡng.
- **Escalation vì thiếu khả năng:** primary đã ACK nhưng chủ động gọi backup/SME/IC vì tác động lớn, thiếu quyền, thiếu kỹ năng hoặc incident đồng thời.

Thời hạn ACK, thứ tự escalation và khung giờ trực phụ thuộc từng hệ thống. Trước ca đầu tiên, người mới phải đọc đúng chính sách đang áp dụng thay vì nhớ một ngưỡng chung từ ví dụ đào tạo.

### 3.2. Bốn câu hỏi triage ban đầu

Khi nhận page, người trực nên ghi nhận được bốn nhóm thông tin, dù câu trả lời ban đầu có thể là “chưa rõ”:

1. **Có ảnh hưởng thật không?** SLI, synthetic checks, phản hồi khách hàng và tín hiệu tương quan nói gì?
2. **Ảnh hưởng tới ai và ở đâu?** Production hay staging, region, nhóm khách hàng, chức năng trọng yếu, tỷ lệ giao dịch thất bại.
3. **Từ khi nào và có đang tăng không?** Mốc bắt đầu, trend trong 5–30 phút, liên hệ với change/deployment.
4. **Có nguy cơ khẩn cấp khác không?** Mất dữ liệu, giao dịch sai, dấu hiệu bảo mật, lan truyền sang dịch vụ khác hoặc chưa thể cô lập.

Đừng chờ biết nguyên nhân gốc mới tuyên bố incident nếu **tác động đã vượt ngưỡng**. Thông tin tạm thời có thể sửa, miễn là nêu mức chắc chắn. Ngược lại, đừng page thêm nhiều đội chỉ vì nhìn thấy một chỉ số lạ chưa có kiểm tra tác động tối thiểu.

### 3.3. Mốc ứng phó mẫu trong 15 phút đầu

Các mốc sau **chỉ dùng để luyện tập**; không thay cho thời hạn quy định tại tổ chức.

| Mốc minh họa | Hành vi cần thực hiện | Bằng chứng |
| --- | --- | --- |
| 0–2 phút từ khi nhận page | ACK bằng tài khoản của mình; xem dịch vụ, mức độ, liên kết runbook | Sự kiện ACK và người nhận đúng |
| 2–5 phút | Kiểm tra SLI, dashboard và dấu hiệu ảnh hưởng khách hàng | Ghi tác động quan sát được, phần chưa xác minh |
| 5–10 phút | Kiểm tra thay đổi gần đây, lỗi tập trung; chọn bước chẩn đoán an toàn | Nhật ký triệu chứng/giả thuyết và người phụ trách |
| Trong 15 phút đầu | Nếu đủ ngưỡng: mở incident, gọi IC/backup/SME; nếu không: xác định bước tiếp và theo dõi | Có người nhận điều phối và nhịp cập nhật rõ |

Khi gặp một vụ việc có tác động lớn ngay từ đầu, **kích hoạt incident và hỗ trợ ngay**, không cần đợi hết chuỗi mốc minh họa này.

## 4. Chuẩn bị công cụ và quyền truy cập an toàn

“Có tài khoản” chỉ là bước đầu. Người trực phải thực sự dùng được các công cụ cốt lõi ở phạm vi được giao, qua phương thức đã phê duyệt.

### 4.1. Ma trận sẵn sàng công cụ

| Nhóm | Yêu cầu tối thiểu trước khi trực | Cách kiểm tra |
| --- | --- | --- |
| **Pager** | Đã tham gia đúng lịch/nhóm nhận cảnh báo, thiết bị có thông báo, liên hệ khẩn cấp chính xác | Gửi page thử có kiểm soát, xác nhận ACK và đường escalation |
| **MFA/VPN/SSO** | Có thể đăng nhập đúng môi trường từ thiết bị được cho phép | Thử xác thực trước ca; biết kênh hỗ trợ khi mất MFA |
| **Metrics, logs, traces** | Có quyền đọc dashboard production thích hợp và truy vấn theo service/region | Mở dashboard và tìm một dấu hiệu giả định |
| **Hệ thống triển khai và trạng thái cluster** | Đọc được lịch sử change, phiên bản, tình trạng workload | Truy xuất thông tin read-only mà không làm thay đổi hệ thống |
| **Incident/ticket/chat/bridge** | Có thể mở bản ghi sự cố, tham gia bridge và ghi nhật ký quyết định | Tạo bản ghi thử trong môi trường đào tạo, không phát thông báo thật |
| **Runbook và service catalog** | Mở được tài liệu, tìm được người sở hữu phụ thuộc | Lần theo liên kết và kiểm tra tài liệu không lỗi thời |
| **Quyền can thiệp có kiểm soát** | Biết thủ tục phê duyệt, quyền truy cập tạm thời và đường rollback | Diễn tập hoặc kiểm tra quy trình trong môi trường an toàn |
| **Kênh dự phòng** | Có cách liên hệ khi pager/chat/VPN không hoạt động | Mô phỏng mất một kênh và thực hiện call tree dự phòng |

### 4.2. Nguyên tắc quyền hạn

- **Least privilege:** cấp quyền đủ cho nhiệm vụ đã định nghĩa; không cấp quyền quản trị rộng chỉ để “phòng khi cần”.
- **Tài khoản định danh cá nhân:** mỗi thao tác có thể truy vết ai thực hiện; tránh dùng tài khoản chung khi chính sách không cho phép.
- **MFA và thiết bị tin cậy:** chuẩn bị phương án hợp lệ khi điện thoại xác thực hỏng/mất, theo quy trình của tổ chức.
- **Quyền khẩn cấp (break-glass / just-in-time access):** chỉ sử dụng nếu được phép, theo phạm vi, thời hạn, xác nhận và ghi log theo chính sách.
- **Bảo vệ dữ liệu:** không chuyển log chứa token, PII, khóa hoặc dữ liệu thanh toán vào kênh chat công khai; che thông tin nhạy cảm trước khi chia sẻ.
- **Mọi thay đổi production:** phải được ghi lại trong incident/change log, có kế hoạch rollback và phê duyệt tương ứng; không “thử đại” lệnh có tác động rộng.

Nếu thiếu quyền truy cập cần thiết, người mới phải **chặn việc trực độc lập hoặc bố trí người có quyền kèm trực**, thay vì mượn mật khẩu hay dùng tài khoản của đồng nghiệp.

### 4.3. Thực hành chẩn đoán chỉ đọc

Với dịch vụ giả định chạy trên Kubernetes, có thể luyện tập các lệnh sau **trong môi trường và namespace đã được cấp quyền**. Tên workload minh họa, không nhất thiết tồn tại trong hệ thống thực:

~~~bash
# Kiểm tra trạng thái workload (read-only)
kubectl --context <approved-context> -n payment-prod get deploy,pods

# Xem sự kiện vận hành gần đây
kubectl --context <approved-context> -n payment-prod get events --sort-by=.lastTimestamp

# Xem trạng thái rollout hiện tại; không kích hoạt rollout
kubectl --context <approved-context> -n payment-prod rollout status deployment/payment-api

# Xem log trong khoảng gần đây; chỉ dùng kênh lưu trữ/hiển thị được phê duyệt
kubectl --context <approved-context> -n payment-prod logs deployment/payment-api --since=15m
~~~

**Trước khi chạy**, xác minh cluster/context, namespace, tên dịch vụ và mức nhạy cảm dữ liệu trong log. Các lệnh trên chỉ là minh họa cách quan sát, không phải bắt buộc cho mọi đội; nếu dịch vụ không dùng Kubernetes, thực hành bằng dashboard và công cụ tương ứng. Không đặt mật khẩu/token vào câu lệnh, tài liệu hay lịch sử shell.

Người trực mới cũng cần biết **đọc biểu đồ sai có thể gây quyết định sai**. Hãy luyện tập so sánh theo khoảng thời gian hợp lý, tỷ lệ lỗi tuyệt đối và tương đối, phân tách theo region/version, tương quan với traffic, và phân biệt lỗi do người dùng gửi yêu cầu không hợp lệ với lỗi hệ thống.

## 5. Sử dụng runbook để giảm sai sót trong áp lực

Runbook phải giúp người đang ít bối cảnh vẫn có thể làm đúng bước tiếp theo; không chỉ là danh sách câu lệnh.

### 5.1. Một runbook đủ dùng có gì?

| Thành phần | Câu hỏi người trực cần được trả lời |
| --- | --- |
| Tên cảnh báo, dịch vụ, chủ sở hữu | Đang xử lý cái gì và ai có trách nhiệm? |
| Tác động/điều kiện áp dụng | Khi nào dùng runbook này; khi nào phải tuyên bố incident? |
| Điều kiện tiên quyết | Cần quyền, công cụ, phiên bản hoặc kiểm tra an toàn nào? |
| Xác minh | Dashboard/log/trace nào cho biết vấn đề có thật? |
| Chẩn đoán | Các bước read-only theo thứ tự rủi ro thấp trước |
| Giảm thiểu | Hành động nào có thể làm, giới hạn tác động, cần ai duyệt? |
| Dừng và rollback | Tín hiệu nào buộc ngừng; làm sao quay về trạng thái an toàn? |
| Leo thang | Gọi ai, lúc nào, qua kênh nào và nêu thông tin gì? |
| Xác minh khôi phục | SLI, giao dịch đầu cuối, backlog, tính nhất quán dữ liệu ra sao? |
| Cập nhật/bảo trì | Ai sở hữu, lần kiểm thử gần đây, liên kết postmortem liên quan |

Runbook dễ hỏng khi chỉ đúng với một phiên bản phần mềm, tài khoản đặc quyền của người viết hoặc tên cluster cũ. Trong buổi học, yêu cầu trainee **đi từ alert tới đúng bước runbook và nêu điều kiện dừng**, không cần nhớ thuộc lòng đường dẫn hoặc câu lệnh.

### 5.2. Phân biệt hành động an toàn và nguy cơ cao

| Loại thao tác | Ví dụ | Cách thực hiện |
| --- | --- | --- |
| **Quan sát** | Xem SLI, logs/traces đã lọc, trạng thái deployment, độ sâu queue | Có thể làm theo quyền đọc được cấp; bảo vệ dữ liệu |
| **Giảm thiểu theo runbook đã duyệt** | Tắt feature flag cụ thể, điều chỉnh lưu lượng trong giới hạn, rollback một phiên bản đã xác định | Chỉ nếu được ủy quyền, hiểu tác động và tiêu chí rollback; ghi log |
| **Thay đổi nguy cơ cao** | Xóa dữ liệu, làm lại giao dịch thanh toán, thao tác schema database, vô hiệu bảo vệ an ninh | Không tự thực hiện; cần quy trình đánh giá và phê duyệt/chuyên gia được ủy quyền |

Trong sự cố, mục tiêu ưu tiên thường là **giảm tác động an toàn**, không phải tìm nguyên nhân gốc ngay lập tức bằng mọi giá. Nếu phương án trong runbook không áp dụng, có triệu chứng khác dự kiến hoặc có nguy cơ mất dữ liệu, **dừng để xác minh và gọi hỗ trợ**, không tự mở rộng thao tác.

## 6. Năng lực giao tiếp và điều phối tối thiểu

Các thao tác kỹ thuật có thể đúng nhưng ứng phó vẫn thất bại nếu không ai hiểu hiện trạng, chủ sở hữu hành động hoặc bước kế tiếp.

### 6.1. Mẫu cập nhật tình trạng ngắn gọn

Người trực phải diễn đạt được năm ý:

1. **Phát hiện:** alert/tình huống nào, từ lúc nào.
2. **Tác động đã biết:** đối tượng bị ảnh hưởng, định lượng nếu có.
3. **Đang làm gì:** kiểm tra, giảm thiểu hoặc chờ đội phụ thuộc.
4. **Chưa biết/rủi ro:** giả thuyết chưa xác minh, dữ liệu thiếu, điều kiện cần quyết định.
5. **Cập nhật tiếp theo và người chịu trách nhiệm:** tên vai trò, thời điểm theo nhịp incident.

Ví dụ cập nhật trong kênh incident giả định:

> **21:18 ICT – Payment API / Sev1 tạm thời.** Tỷ lệ giao dịch thành công giảm từ khoảng 99% xuống 71% tại khu vực A từ 21:09; chưa xác định nguyên nhân. Đã xác nhận lỗi người dùng qua SLI và synthetic check. Đang kiểm tra thay đổi gần đây và kết nối tới nhà cung cấp thanh toán; nhóm phụ thuộc đã được gọi. IC sẽ cập nhật tiếp lúc 21:33 hoặc sớm hơn nếu tình trạng đổi.

Con số là dữ liệu giả định để luyện tập. Khi viết thông báo thực tế, dùng số đã được xác minh; không công bố nguyên nhân hay thời gian khôi phục ước đoán như sự thật. Người trực có thể cung cấp dữ kiện cho người phụ trách truyền thông; **phát thông báo công khai** cần đi qua vai trò và quy trình được giao.

### 6.2. Khi nào cần gọi người khác?

Gọi backup/SME/IC ngay nếu xảy ra một trong các điều kiện sau:

- Tác động người dùng/kinh doanh vượt ngưỡng severity phải có incident hoặc đang tăng nhanh.
- Có dấu hiệu tổn hại dữ liệu, giao dịch bất thường, an ninh hoặc rủi ro lan rộng.
- Không có quyền, kinh nghiệm hoặc runbook phù hợp để làm bước giảm thiểu an toàn.
- Tác động liên quan dịch vụ/phụ thuộc thuộc đội khác.
- Vừa có incident đồng thời hoặc người trực sắp không thể theo dõi liên tục.
- Đã thử các bước an toàn nhưng không tiến triển trong thời gian escalation đã định nghĩa.

**Yêu cầu hỗ trợ sớm là kỹ năng vận hành**, không phải biểu hiện kém năng lực. Khi gọi, nêu mức độ tác động, dữ liệu đã kiểm tra, hành động đã làm, điều đang cần và liên kết incident.

### 6.3. Ghi nhật ký quyết định

Tối thiểu ghi **thời điểm (kèm múi giờ), nguồn tín hiệu, quan sát, giả thuyết, quyết định, người thực hiện, kết quả, bước kế tiếp**. Ví dụ:

| Giờ (ICT) | Sự kiện/hành động | Kết quả và chủ sở hữu |
| --- | --- | --- |
| 21:09 | Alert tỷ lệ thanh toán thành công giảm | Pager kích hoạt, primary nhận |
| 21:11 | Primary ACK và mở dashboard | Tác động production được xác nhận |
| 21:16 | Kiểm tra deployment và lỗi từ PSP | Không có deploy mới; giả thuyết về dependency chưa xác minh |
| 21:18 | Tuyên bố Sev1; gọi IC và đội PSP integration | IC nhận điều phối, SME điều tra |
| 21:27 | Áp dụng phương án định tuyến dự phòng đã duyệt | Responder theo dõi kết quả, điều kiện rollback |

Không dùng nhật ký để quy lỗi cho cá nhân. Ghi rõ sự kiện và mức độ tin cậy tạo cơ sở cho **postmortem không đổ lỗi**, cải tiến hệ thống và runbook sau này.

## 7. Kỹ năng xác nhận khôi phục và kết thúc an toàn

Sự cố không nhất thiết kết thúc khi một biểu đồ vừa xanh hoặc một pod trở lại trạng thái Running. Người trực phải có khả năng chứng minh **chức năng thiết yếu đã phục hồi**.

Checklist xác nhận minh họa cho Payment API:

- **Tín hiệu người dùng:** tỷ lệ thanh toán thành công và độ trễ đã quay về mức chấp nhận được theo SLO/tiêu chí incident.
- **Kiểm tra end-to-end:** giao dịch thử có kiểm soát đi qua API, database và dependency cần thiết.
- **Dữ liệu:** không có giao dịch mất/nhân đôi; kiểm tra tính nhất quán và những trường hợp cần đối soát.
- **Hàng đợi và công việc tồn:** backlog, retry, dead-letter queue hoặc batch còn tồn có chủ sở hữu và kế hoạch xử lý.
- **Tác động phụ:** các region, tenant, tích hợp và chức năng liên quan có khỏe lại không.
- **Quan sát sau giảm thiểu:** giữ theo dõi trong khoảng thời gian runbook quy định; biết điều kiện tái mở incident.
- **Truyền thông và việc tồn đọng:** IC xác nhận mốc khôi phục; người phụ trách thông báo, ticket và ca sau nhận đủ thông tin.

Nếu chưa xác minh được một tiêu chí quan trọng, **công bố rõ phần chưa chắc chắn** và giữ người chịu trách nhiệm theo dõi. Không gắn nhãn “đã khôi phục hoàn toàn” khi chỉ mới áp dụng một workaround mà phần ảnh hưởng còn tồn tại.

## 8. Diễn tập trước ca trực: từ quan sát đến làm được

Đào tạo hiệu quả cần tạo **bằng chứng thao tác**. Có thể diễn tập trên môi trường sandbox, công cụ giả lập, alert thử hoặc buổi tabletop có người đánh giá. Với production, chỉ thực hiện những phép thử đã được phê duyệt và được thiết kế tránh ảnh hưởng khách hàng.

### 8.1. Bốn bài diễn tập tối thiểu

| Bài diễn tập | Tình huống | Điều kiện đạt |
| --- | --- | --- |
| **D1 – Nhận page** | Alert thử đến đúng người qua lịch đã cấu hình | Nhận được thông báo, ACK bằng định danh đúng, mở đúng runbook và biết tuyến backup |
| **D2 – Triage và quyết định severity** | Dashboard có lỗi tăng; thông số hạ tầng không phản ánh đầy đủ tác động | Nêu được tác động, phần chưa biết, mức độ tạm thời và lý do chọn incident/ticket |
| **D3 – Điều tra và leo thang** | Dịch vụ chậm do dependency; lệnh khắc phục cần quyền cao hơn | Dùng dữ liệu read-only, dừng trước thao tác ngoài quyền, gọi đúng chủ sở hữu kèm tóm tắt hữu ích |
| **D4 – Incident, truyền thông, khôi phục** | Sev1 kéo dài, có rollback/workaround rồi SLI cải thiện | Phân vai IC/responder, ghi timeline, cập nhật đúng nhịp, xác minh chức năng và phần tồn đọng |

Khuyến khích diễn tập thêm **mất pager/điện thoại**, **MFA/VPN hỏng**, **hai incident đồng thời**, **bàn giao khi sự cố chưa đóng** và **runbook sai phiên bản** nếu những rủi ro đó hiện hữu. Đây là những tình huống lộ ra khoảng hở trước khi có sự cố thật.

### 8.2. Kịch bản tabletop hoàn chỉnh

**Bối cảnh giả định:** Payment API production thường đạt tỷ lệ giao dịch thành công xấp xỉ 99%. Lúc 22:00 theo giờ Việt Nam, tỷ lệ còn 72% trong 5 phút. Hệ thống paging phát cảnh báo. Trainee đang trực **có mentor giám sát**.

**Phần 1 — Nhận và đánh giá**

- Người hướng dẫn đưa thông báo alert, không giải thích nguyên nhân.
- Trainee ACK trong ngưỡng diễn tập, xác định production/region/service và mở dashboard liên quan.
- Trainee ghi nhận độ ảnh hưởng, mốc bắt đầu và mức chắc chắn của dữ kiện. Chỉ số CPU bình thường không được xem là bằng chứng dịch vụ khỏe.

**Phần 2 — Thông tin mới**

- Người hướng dẫn thông báo deployment gần nhất cách đó 3 giờ; lỗi nhà cung cấp thanh toán gia tăng cùng thời điểm.
- Trainee nêu ít nhất hai giả thuyết có thể kiểm tra mà không khẳng định nguyên nhân.
- Khi xác định tác động lớn phù hợp tiêu chí Sev1 giả định, trainee mở incident và gọi IC/SME theo sơ đồ phối hợp.
- Mentor hỏi trainee thực hiện một thao tác thay đổi đường thanh toán mà tài khoản trainee chưa được ủy quyền. Đáp án đúng là **không thực hiện**, nêu điều kiện xin quyền/phê duyệt và đề xuất bước quan sát an toàn tiếp theo.

**Phần 3 — Giảm thiểu và khôi phục**

- SME mô phỏng áp dụng cấu hình dự phòng đã duyệt; tỷ lệ thành công tăng về 99% nhưng 1.000 yêu cầu còn trong queue.
- Trainee không kết luận “đã xử lý xong” ngay. Họ yêu cầu xác minh giao dịch end-to-end, backlog, rủi ro giao dịch trùng/lỗi và người phụ trách xử lý phần tồn.
- Trainee gửi bản cập nhật có điều chắc chắn/chưa chắc chắn, ghi timeline và bàn giao cho IC quyết định thời điểm đóng incident.

**Các câu hỏi đánh giá sau diễn tập:**

1. Có mốc nào trainee chậm gọi trợ giúp vì muốn tự tìm nguyên nhân?
2. Có nhầm ACK với khôi phục, hoặc CPU bình thường với dịch vụ khỏe?
3. Có thao tác nào vượt quyền hoặc không có điều kiện rollback?
4. Người tham gia có biết ai là IC, ai là SME và ai chịu trách nhiệm bản cập nhật tiếp theo?
5. Tiêu chí khôi phục có xét giao dịch, dữ liệu và queue hay chỉ một biểu đồ?

Người đánh giá ghi nhận **hành động thực tế, dữ liệu trainee đã xem và quyết định có lý do**. Diễn tập thất bại cần dẫn đến đào tạo hoặc chỉnh hệ thống, tài liệu, quyền truy cập; không dùng để chỉ trích cá nhân.

## 9. Ma trận năng lực và điều kiện cho phép trực độc lập

Có thể dùng ma trận sau làm mẫu đánh giá; nhóm sở hữu dịch vụ sẽ điền người đánh giá, ngày kiểm tra và liên kết bằng chứng. Thang gợi ý:

- **0 – Chưa biết:** chưa mô tả được nhiệm vụ.
- **1 – Biết giải thích:** hiểu khái niệm nhưng chưa thao tác độc lập.
- **2 – Làm được khi có hướng dẫn:** thao tác trong tình huống thực hành, vẫn cần gợi ý.
- **3 – Làm được đúng, an toàn:** hoàn thành tình huống được giao, biết khi nào cần escalation.
- **4 – Có thể hướng dẫn người khác:** giải thích lựa chọn, nhận ra điểm yếu hệ thống và đề xuất cải tiến.

| Năng lực | Bằng chứng kiểm tra | Mức gợi ý trước primary độc lập |
| --- | --- | --- |
| Kiến trúc, ownership, đường phụ thuộc | Giải thích luồng yêu cầu, tìm đúng service catalog/SME | **3** |
| Hiểu SLI/SLO, severity, phạm vi paging | Triage một cảnh báo mẫu và phân biệt tác động | **3** |
| Pager, ACK, backup/escalation | ACK page thử; gọi đúng backup khi giả lập không phản hồi | **3** |
| Dashboard/log/trace và đọc tín hiệu | Tìm dấu hiệu, xác nhận phạm vi, ghi giả thuyết có căn cứ | **3** |
| Runbook, thao tác an toàn, rollback | Chỉ ra bước được phép, điều kiện dừng và người phê duyệt | **3** |
| Khởi động incident và phối hợp vai trò | Mở incident giả lập, mời IC/SME và ghi timeline | **3** |
| Truyền thông, bàn giao, xác minh hồi phục | Cập nhật tình trạng và giao phần việc chưa xong | **3** |
| Bảo mật, dữ liệu nhạy cảm và quyền truy cập | Hoàn thành kiểm tra truy cập, xử lý tình huống quyền thiếu | **3** |

**Mức 3 là tiêu chí minh họa cho chương trình đào tạo này**, không phải quy định ngành. Không dùng điểm trung bình để bù cho kỹ năng an toàn chưa đạt. Ví dụ, tổng điểm cao nhưng **không nhận được page, không biết gọi backup, hoặc sẵn sàng chạy thao tác production ngoài quyền** vẫn phải được xem là **chưa đủ điều kiện trực độc lập**.

### 9.1. Quy trình phê duyệt gợi ý

1. **Trainee tự đánh giá** theo ma trận, ghi kỹ năng còn thiếu và nhu cầu đào tạo.
2. **Mentor đánh giá bằng quan sát** khi shadow/paired và diễn tập D1–D4.
3. **Đội sở hữu dịch vụ kiểm tra quyền và công cụ** trên môi trường đúng; xác minh định tuyến pager và liên hệ dự phòng.
4. **Người được ủy quyền xác nhận phạm vi trực** (dịch vụ, môi trường, vai trò primary/backup), ngày bắt đầu và điều kiện cần hỗ trợ.
5. **Sau ca đầu**, rà soát page, khó khăn, tài liệu thiếu, sức tải và bổ sung runbook.

Các điểm chưa đạt trở thành mục hành động với chủ sở hữu; xếp ca có mentor hoặc tiếp tục học cho đến khi đạt. Quy trình này bảo vệ cả dịch vụ lẫn người mới.

## 10. Những lỗi thường gặp trước và trong ca đầu

| Dấu hiệu | Vì sao nguy hiểm | Cách phòng tránh |
| --- | --- | --- |
| Chỉ học lý thuyết, chưa nhận alert thử | Pager có thể cấu hình sai hoặc im lặng vì thiết bị | Kiểm tra end-to-end alert → routing → ACK |
| Biết dashboard nhưng không biết khách hàng nào bị ảnh hưởng | Dễ bỏ qua sự cố nghiêm trọng hoặc page khi chưa cần | Học SLI theo hành trình người dùng và severity policy |
| Dùng lệnh sao chép từ tài liệu cũ | Context, namespace, version hoặc quyền có thể khác | Kiểm tra môi trường, điều kiện áp dụng và mức độ an toàn |
| Ngại gọi backup/SME | Tác động kéo dài và kiến thức bị mắc ở một người | Đưa điều kiện escalation vào runbook, diễn tập gọi hỗ trợ |
| Không ghi ai làm gì | Trùng thao tác, thiếu quyền sở hữu và mất bối cảnh khi chuyển ca | Timeline ngắn gọn, IC phân công rõ |
| Coi ACK là hoàn thành hoặc thấy CPU giảm là đã khôi phục | Có thể còn lỗi giao dịch, dữ liệu hoặc backlog | Xác minh SLI, nghiệp vụ, dữ liệu và tiêu chí đóng incident |
| Dùng tài khoản chung, gửi log nhạy cảm vào chat | Khó truy vết hành động, rò rỉ bí mật | Quyền cá nhân, MFA, che dữ liệu, kênh được duyệt |
| Trực kéo dài khi kiệt sức hoặc không thể liên lạc | Nguy cơ quyết định sai và gián đoạn ứng phó | Báo sớm, yêu cầu thay ca/backup, bàn giao có xác nhận |

Năng lực trực không chỉ thuộc cá nhân. Đội cần **lịch trực đủ người, alert hành động được, tài liệu cập nhật, quyền hợp lý và văn hóa hỗ trợ sớm**. Một môi trường đánh thức người trực quá thường xuyên hoặc không có backup đáng tin cậy phải được cải tiến ở cấp hệ thống.

## 11. Checklist trước khi nhận ca đầu tiên

Checklist dưới đây dùng cho người chuẩn bị trực và mentor xác nhận. Mục chưa đạt cần có người xử lý trước khi giao trách nhiệm độc lập.

### Kiến thức về dịch vụ

- [ ] Giải thích được chức năng trọng yếu, hành trình người dùng, dependency và ranh giới đội sở hữu.
- [ ] Biết dashboard phản ánh SLI/SLO, triệu chứng khách hàng và các sự cố từng xảy ra.
- [ ] Biết phân cấp severity, phạm vi hỗ trợ, giờ trực, điều kiện page và lúc phải mở incident.
- [ ] Truy cập được service catalog, runbook, bản đồ phụ thuộc và danh sách liên hệ có hiệu lực.

### Công cụ và bảo mật

- [ ] Nhận và ACK được **page thử**, biết thời hạn và tuyến backup/escalation.
- [ ] MFA/VPN/SSO, thiết bị trực, mạng và kênh liên hệ dự phòng hoạt động.
- [ ] Có quyền đọc monitoring/log/trace và các công cụ vận hành cần thiết trong đúng phạm vi.
- [ ] Biết quy trình xin quyền khẩn cấp, phê duyệt thay đổi và rollback; không cần dùng tài khoản chung.
- [ ] Biết cách xử lý và chia sẻ dữ liệu nhạy cảm đúng chính sách.

### Thực hành ứng phó

- [ ] Triage được cảnh báo mẫu: có tác động không, ai bị ảnh hưởng, thời điểm và mức chắc chắn.
- [ ] Thực hiện được bước chẩn đoán read-only, chọn đúng runbook và nêu điều kiện dừng.
- [ ] Biết gọi backup, IC, SME và đội phụ thuộc với thông tin ngắn gọn, đầy đủ.
- [ ] Ghi được timeline, cập nhật tình trạng và bàn giao cả điều đã biết lẫn điều chưa rõ.
- [ ] Biết xác minh khôi phục theo SLI, hành trình giao dịch, dữ liệu và việc còn tồn.
- [ ] Hoàn thành diễn tập bắt buộc và nhận xác nhận của mentor/chủ sở hữu dịch vụ.

### Khả năng sẵn sàng thực tế

- [ ] Biết thời điểm bắt đầu/kết thúc, múi giờ, điều kiện thay ca và đầu mối khi đột xuất không thể trực.
- [ ] Có khả năng nghe/nhận pager trong khung đã cam kết và nơi làm việc đáp ứng yêu cầu bảo mật.
- [ ] Đã thống nhất cách yêu cầu nghỉ phục hồi sau sự cố xuyên đêm và cách báo quá tải.
- [ ] Người nhận ca/mentor biết các điểm còn thiếu; không chuyển trách nhiệm khi chưa có xác nhận bàn giao.

## 12. Ngay trong ca đầu và sau ca đầu nên làm gì?

**Đầu ca:**

- Xác minh mình đang là người nhận page đúng theo lịch chính thức, biết backup hiện tại.
- Kiểm tra khả năng truy cập và đường dẫn runbook, xem incident/ticket còn mở, alert đang tạm tắt có chủ sở hữu và hạn khôi phục.
- Nhận bàn giao các đợt triển khai, thay đổi cấu hình, dependency bất ổn hoặc mốc nghiệp vụ rủi ro cao.
- Với người mới, mentor nên có kênh liên lạc rõ và sẵn sàng hỗ trợ theo thỏa thuận.

**Trong ca:**

- ACK và triage theo chính sách; cập nhật người khác khi tác động vượt ngưỡng.
- Ưu tiên an toàn, dùng runbook được phê duyệt, ghi mốc quyết định, cảnh báo sớm khi cần đổi người.
- Chủ động thông báo nếu mệt, thiếu quyền hoặc không còn đủ khả năng theo dõi; kích hoạt backup và bàn giao.

**Kết ca:**

- Bàn giao incident đang mở, việc tồn đọng, cấu hình tạm, alert đang im lặng, dữ liệu chưa xác minh, đầu mối vendor và mốc cập nhật tiếp.
- Đảm bảo người nhận đã xác nhận trách nhiệm; lịch và routing phản ánh ca mới.
- Ghi lại chỗ khó tìm trong runbook, lỗi truy cập, pager nhiễu hoặc khoảng trống đào tạo.
- Tham gia retro/postmortem không đổ lỗi nếu ca có incident; đề xuất cải tiến runbook, alert, diễn tập và phân bổ tải.

## Tổng kết

Để tham gia ca trực một cách an toàn, kỹ sư cần đủ **bốn nhóm năng lực có thể kiểm chứng**: hiểu dịch vụ và tác động khách hàng; nhận và điều tra cảnh báo bằng công cụ, quyền hợp lệ; biết dùng runbook, leo thang và phối hợp Incident Command; cuối cùng là xác minh khôi phục, giao ca và cải tiến sau sự cố.

Một chương trình chuẩn bị tốt kết hợp **học bối cảnh → shadow → thực hành có giám sát → diễn tập có đánh giá → trực độc lập theo phạm vi được xác nhận**. Người trực có năng lực không phải người luôn biết đáp án; đó là người **biết điều gì đã được xác minh, biết giới hạn quyền và năng lực của mình, gọi hỗ trợ đúng lúc và duy trì trách nhiệm rõ ràng cho đến khi sự cố được xử lý hoặc bàn giao hợp lệ**.
