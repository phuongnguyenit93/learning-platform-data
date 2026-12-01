# Định nghĩa gói dịch vụ với năng lực, mức hỗ trợ và giới hạn rõ ràng

Một Internal Developer Platform (IDP) thường cung cấp nhiều dịch vụ dùng chung như database, message broker, object storage, secrets management, logging, monitoring, DNS, certificate và artifact registry. Nếu chỉ đưa tên dịch vụ cùng một nút “Tạo mới” lên service catalog, lập trình viên vẫn khó biết họ sẽ nhận được năng lực gì, mức độ hỗ trợ ra sao, giới hạn sử dụng ở đâu và ai chịu trách nhiệm khi có vấn đề.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Vì vậy, mỗi dịch vụ phụ trợ cần được đóng gói thành một sản phẩm có contract rõ: mô tả năng lực, profile hoặc tier, mức hỗ trợ, giới hạn, yêu cầu bảo vệ, chi phí, quy trình onboarding và trách nhiệm vận hành. Gói dịch vụ (service package) giúp người dùng chọn đúng năng lực theo nhu cầu, đồng thời giúp đội nền tảng vận hành nhất quán và kiểm soát được rủi ro.

## 1. Gói dịch vụ là một hợp đồng sử dụng năng lực dùng chung

Một shared service là năng lực kỹ thuật được cung cấp cho nhiều nhóm hoặc ứng dụng. Ví dụ, tổ chức có thể vận hành một nền tảng PostgreSQL dùng chung, một cụm message broker hoặc một dịch vụ secrets tập trung. Người dùng tiêu thụ dịch vụ qua API, portal, CLI, SDK hoặc một workflow được chuẩn hóa.

Gói dịch vụ mô tả chính xác điều người tiêu thụ nhận được và điều họ cần tuân thủ. Nó kết nối ba góc nhìn:

- **Góc nhìn người dùng:** dịch vụ giải quyết công việc gì, chọn gói nào, bắt đầu ra sao và khi có sự cố thì liên hệ ai.
- **Góc nhìn kỹ thuật:** API, cấu hình, giới hạn, cách ly, bảo mật, khả năng mở rộng và phụ thuộc.
- **Góc nhìn vận hành:** owner, SLO, giờ hỗ trợ, lịch bảo trì, quy trình sự cố, backup, phục hồi và chi phí.

Một gói dịch vụ tốt trả lời được những câu hỏi sau trước khi người dùng đăng ký:

1. Năng lực nào được cung cấp và trường hợp sử dụng nào phù hợp?
2. Có những tier/profile nào và chúng khác nhau ở đâu?
3. Mức hỗ trợ và mục tiêu chất lượng dịch vụ là gì?
4. Quota, giới hạn kỹ thuật và giới hạn sử dụng nào áp dụng?
5. Dữ liệu, quyền truy cập và trách nhiệm của consumer được quản lý thế nào?
6. Chi phí được tính, phân bổ hoặc giới hạn ra sao?
7. Làm thế nào để tạo, thay đổi, nâng cấp và ngừng sử dụng?

Gói dịch vụ là một contract có thể được máy đọc và con người hiểu. Nó không chỉ là tên tier trong giao diện hoặc một tài liệu giới thiệu.

### 1.1. Phân biệt shared service, service instance và service package

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Shared service | Năng lực nền tảng được vận hành dùng chung | Nền tảng PostgreSQL nội bộ |
| Service package | Gói năng lực, giới hạn và cam kết được công bố | PostgreSQL Development, PostgreSQL Production HA |
| Service instance | Một instance hoặc namespace được cấp cho consumer | Database `orders_dev` thuộc `orders-api` |
| Subscription/entitlement | Quyền của team hoặc service được sử dụng một package | Team Order được phép dùng tier `standard` |

Một shared service có thể cung cấp nhiều package; mỗi package có thể tạo nhiều instance. Việc tách các khái niệm này giúp quản lý quota và quyền sử dụng ở cấp phù hợp.

### 1.2. Định nghĩa theo kết quả, không theo tên sản phẩm nội bộ

Tên như “Kafka cluster A”, “Postgres RDS small” hoặc “Vault namespace 3” phản ánh implementation. Người dùng thường cần “hàng đợi bền vững cho xử lý đơn hàng” hoặc “database quan hệ cho môi trường development”. Catalog nên mô tả năng lực và outcome trước, sau đó công bố các đặc tính kỹ thuật cần thiết.

Implementation có thể thay đổi theo region, provider hoặc kiến trúc nền tảng. Contract của package cần giữ ổn định nếu hành vi mà consumer nhận được không thay đổi. Nếu semantics thay đổi, cần version hoặc migration path rõ ràng.

## 2. Các thành phần của một service package

Một package có thể được mô tả theo các nhóm thông tin sau:

| Nhóm | Nội dung | Ví dụ |
|---|---|---|
| Identity | ID, tên, mô tả, domain, owner | `postgresql-standard` |
| Capability | Chức năng và giao diện cung cấp | SQL database, backup, private endpoint |
| Use case | Trường hợp phù hợp và không phù hợp | API service, reporting, workload cần giao dịch |
| Tier/profile | Các mức lựa chọn | Development, Standard, Production HA |
| Service level | SLO, availability window, maintenance | SLO availability theo tháng |
| Support | Kênh, giờ hỗ trợ, escalation và owner | Platform Data team, on-call theo tier |
| Limits | Quota, throughput, storage, connection, retention | Giới hạn dung lượng và kết nối |
| Security | Identity, encryption, network, data classification | Private access, encryption at rest |
| Operations | Monitoring, backup, restore, upgrade, incident | Dashboard, runbook, restore process |
| Commercial/FinOps | Pricing unit, budget, cost allocation | Chi phí theo dung lượng và thời gian |
| Lifecycle | Version, deprecation, retirement | Ngày kết thúc hỗ trợ và lựa chọn thay thế |
| Onboarding | Cách yêu cầu, credentials/reference, tài liệu | Self-service API hoặc portal workflow |

Không phải mọi package đều có cùng bộ trường chi tiết. Tuy nhiên, những trường quan trọng cần có định nghĩa nhất quán để catalog có thể lọc, so sánh và áp dụng policy.

## 3. Mô tả năng lực (capability) và phạm vi dịch vụ

Capability mô tả điều dịch vụ có thể làm cho consumer. Cần nêu cả tính năng chính, giao diện, semantics và giới hạn để người dùng không suy diễn vượt quá cam kết.

### 3.1. Mô tả capability theo hành vi

Một mô tả capability nên trả lời:

- Consumer có thể thực hiện những thao tác nào?
- Dữ liệu hoặc thông điệp được lưu và truy xuất theo semantics nào?
- Dịch vụ có bảo đảm thứ tự, độ bền hoặc tính nhất quán nào?
- Có hỗ trợ backup, restore, replication hoặc retention không?
- Cách xác thực, phân quyền và kết nối được cung cấp ra sao?
- Các giao diện và protocol nào được hỗ trợ?
- Những trường hợp nào nằm ngoài phạm vi package?

Ví dụ, package message broker có thể cung cấp topic/queue, consumer group, retention và dead-letter handling. Nhưng nếu package không bảo đảm thứ tự toàn cục hoặc không cung cấp exactly-once processing cho side effect của ứng dụng, điều đó cần được nói rõ.

### 3.2. Phân biệt capability của nền tảng và trách nhiệm của consumer

Nền tảng có thể cung cấp broker, lưu trữ message bền vững và dashboard vận hành. Consumer vẫn cần thiết kế xử lý message lặp, quản lý idempotency, schema evolution và xử lý lỗi nghiệp vụ. Tương tự, database service có thể cung cấp backup và endpoint; application team vẫn chịu trách nhiệm schema, query, migration và quyền ở cấp ứng dụng.

Package nên có mục “platform responsibilities” và “consumer responsibilities” để tránh hiểu nhầm rằng đội nền tảng chịu trách nhiệm cho mọi lỗi phát sinh khi sử dụng dịch vụ.

### 3.3. Nêu rõ non-goals và giới hạn phạm vi

Ví dụ một package object storage có thể hỗ trợ lưu object và lifecycle policy, nhưng không phải hệ thống filesystem POSIX. Một package cache có thể phục vụ dữ liệu có thể tái tạo, không nên được dùng làm nguồn dữ liệu bền vững duy nhất. Việc nêu rõ non-goals giúp người dùng chọn đúng dịch vụ và tránh kiến trúc sai mục đích.

## 4. Thiết kế tier và profile có ý nghĩa

Tier là các gói được phân biệt bởi năng lực, chất lượng, mức hỗ trợ hoặc giới hạn. Tên `Basic`, `Standard`, `Premium` chỉ hữu ích nếu mỗi tier có tiêu chí đo được.

### 4.1. Ví dụ ma trận tier

| Thuộc tính | Development | Standard | Production HA |
|---|---|---|---|
| Mục đích | Phát triển và thử nghiệm | Workload nội bộ hoặc production mức tiêu chuẩn | Workload quan trọng cần tính sẵn sàng cao |
| Isolation | Có thể dùng shared capacity, namespace riêng | Logical isolation và quota rõ | Isolation hoặc dedicated capacity theo yêu cầu |
| Availability target | Best effort hoặc mục tiêu thấp hơn được công bố | SLO tiêu chuẩn | SLO cao hơn theo contract |
| Backup | Giới hạn hoặc theo lịch đơn giản | Backup định kỳ | Backup/replication và restore test theo policy |
| Support | Giờ làm việc hoặc best effort | Kênh hỗ trợ chuẩn | Escalation và on-call theo cam kết |
| Capacity | Quota nhỏ, có thể co giãn | Quota trung bình | Capacity được lập kế hoạch và kiểm soát |
| Change window | Theo lịch nền tảng | Có thông báo trước | Quy trình thay đổi chặt hơn |
| Chi phí | Thấp, phù hợp tài nguyên tạm | Theo mức sử dụng | Cao hơn do dự phòng và hỗ trợ |

Đây là ma trận minh họa, không phải SLA mặc định. Tổ chức cần định nghĩa giá trị cụ thể, phạm vi đo và điều kiện áp dụng trước khi công bố.

### 4.2. Không dùng tier để che giấu các lựa chọn độc lập

Một package có thể có tier về mức hỗ trợ và profile về quy mô tài nguyên. Không nhất thiết mọi lựa chọn phải gộp vào một tên tier. Ví dụ, consumer có thể cần dung lượng lớn nhưng không cần on-call 24/7; hoặc cần hỗ trợ cao nhưng tải thấp.

Tách các chiều độc lập giúp người dùng không phải mua hoặc tiêu thụ những năng lực không cần thiết. Tuy nhiên, số tổ hợp phải được giới hạn ở mức đội nền tảng có thể kiểm thử và vận hành.

### 4.3. Profile là cấu hình được hỗ trợ

Profile có thể đóng gói kích thước, replication, retention, network exposure, backup, quota và monitoring. Người dùng chọn profile thay vì tự nhập hàng chục tham số kỹ thuật.

Profile cần có version và changelog. Nếu thay đổi profile làm tăng chi phí, thay đổi semantics hoặc ảnh hưởng downtime, cần thông báo và có cách chuyển đổi được kiểm soát.

## 5. Định nghĩa service level và SLO

Service level mô tả chất lượng dịch vụ mà consumer có thể kỳ vọng. Cần phân biệt SLI (chỉ số đo), SLO (mục tiêu nội bộ hoặc mục tiêu công bố) và SLA (cam kết chính thức nếu tổ chức có áp dụng).

### 5.1. Chọn SLI phù hợp với capability

Các dịch vụ khác nhau cần chỉ số khác nhau:

| Loại dịch vụ | SLI gợi ý |
|---|---|
| Database | Tỷ lệ kết nối thành công, query availability, latency, replication health |
| Message broker | Publish/consume success, broker availability, message latency, consumer lag |
| Object storage | Request success, read/write latency, durability signals theo provider |
| Secrets manager | API availability, latency, successful secret retrieval, rotation completion |
| Artifact registry | Pull/push success, latency, integrity verification, replication lag |
| DNS/certificate | Resolution success, issuance/renewal success, propagation time |
| Observability platform | Ingestion success, query availability, data freshness, retention compliance |

Chỉ số cần phản ánh điều consumer thực sự cảm nhận. CPU hoặc memory của cluster là tín hiệu vận hành hữu ích nhưng không thay thế SLI ở cấp dịch vụ.

### 5.2. Viết SLO có phạm vi đo rõ

Một SLO cần chỉ rõ:

- SLI được đo là gì và tính theo công thức nào.
- Measurement window và cách tổng hợp.
- Những request hoặc consumer nào nằm trong phạm vi.
- Những loại lỗi hoặc bảo trì nào được loại trừ, nếu có.
- Mục tiêu và ngưỡng cảnh báo.
- Nguồn dữ liệu và dashboard có thể kiểm tra.

Ví dụ minh họa: “Trong mỗi cửa sổ 30 ngày, ít nhất 99,9% request đọc/ghi hợp lệ từ endpoint của package Standard phải hoàn tất thành công theo định nghĩa SLI; request bị từ chối do quota hoặc lỗi xác thực của consumer được phân loại riêng.” Con số và cách loại trừ chỉ là ví dụ; cần được đội dịch vụ xác nhận trước khi công bố.

### 5.3. SLO không phải bảo đảm mọi workload đều có cùng kết quả

SLO của shared service thường đo ở ranh giới dịch vụ. Ứng dụng có thể có trải nghiệm thấp hơn do network, client configuration, connection pool, query, retry hoặc lỗi ở dependency khác. Package nên giải thích phạm vi trách nhiệm và cung cấp telemetry để consumer phân biệt lỗi nền tảng với lỗi ứng dụng.

### 5.4. Quản lý error budget và thay đổi

Nếu tổ chức dùng error budget, package có thể công bố cách theo dõi mức tiêu thụ và quy tắc thay đổi khi SLO bị đe dọa. Ví dụ, khi error budget cạn, đội vận hành có thể hoãn thay đổi rủi ro cao để tập trung cải thiện độ tin cậy. Quy tắc này cần minh bạch để consumer hiểu tác động đến lịch nâng cấp hoặc phát hành.

## 6. Mức hỗ trợ, giờ phục vụ và escalation

Support level mô tả cách consumer nhận trợ giúp. Nó không nên chỉ là nhãn “Standard” hoặc “Premium”; cần ghi rõ phạm vi, thời gian phản hồi mục tiêu, giờ hỗ trợ, kênh và cách escalation.

### 6.1. Nội dung của support contract

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Support owner | Nhóm nào chịu trách nhiệm tiếp nhận và điều phối? |
| Support channel | Portal, ticket queue, chat channel hay paging system nào được dùng? |
| Support hours | Giờ làm việc, múi giờ và ngày nghỉ được tính thế nào? |
| Response target | Thời gian phản hồi mục tiêu theo mức độ ưu tiên là bao lâu? |
| Resolution target | Có mục tiêu khắc phục hay chỉ là nỗ lực hợp lý? |
| Severity model | P1/P2/P3 hoặc mức độ ảnh hưởng được định nghĩa ra sao? |
| Escalation | Khi nào chuyển cấp và ai là người nhận? |
| Consumer duties | Consumer cần cung cấp request ID, logs, reproduction steps nào? |
| Exclusions | Những vấn đề nào thuộc trách nhiệm của application team hoặc provider khác? |

Response target và resolution target là hai khái niệm khác nhau. Đội dịch vụ có thể cam kết xác nhận tiếp nhận trong một khoảng thời gian, nhưng không thể cam kết khôi phục nếu lỗi phụ thuộc nhà cung cấp bên ngoài hoặc cần xử lý dữ liệu phức tạp.

### 6.2. Ví dụ support tier

| Mức hỗ trợ | Phạm vi minh họa | Kênh và thời gian |
|---|---|---|
| Community/Best effort | Tài liệu, FAQ và hỗ trợ theo khả năng | Portal hoặc kênh cộng đồng trong giờ làm việc |
| Standard | Ticket được phân loại và xử lý theo mức độ ảnh hưởng | Business hours, response target theo severity |
| Critical workload | Incident escalation và phối hợp on-call | Theo lịch trực và điều kiện severity đã công bố |

Không nên công bố hỗ trợ 24/7 nếu đội dịch vụ không có lịch trực, runbook, escalation và năng lực xử lý thực tế. Mức hỗ trợ phải phản ánh năng lực đã tổ chức, không chỉ mong muốn trên catalog.

### 6.3. Phân định trách nhiệm khi có sự cố

Đội nền tảng xử lý lỗi trong control plane hoặc shared service theo phạm vi contract. Consumer chịu trách nhiệm cấu hình ứng dụng, quyền ở cấp nghiệp vụ, query, message handler và cách sử dụng tài nguyên. Một sự cố có thể cần hai nhóm phối hợp; package nên nêu cách chuyển tiếp và thông tin cần cung cấp để tránh ticket bị chuyển vòng.

## 7. Công bố quota, limit và capacity

Limit là một phần của contract. Nếu không công bố, người dùng có thể thiết kế workload vượt khả năng dịch vụ hoặc bất ngờ bị từ chối khi đạt ngưỡng.

### 7.1. Phân biệt quota, limit và capacity

- **Quota:** lượng tài nguyên hoặc mức sử dụng được cấp cho một consumer/team trong một phạm vi và thời gian.
- **Limit:** giới hạn kỹ thuật hoặc chính sách mà request không được vượt.
- **Capacity:** năng lực tổng thể của hệ thống và phần còn có thể phục vụ.
- **Rate limit:** giới hạn tốc độ request hoặc thao tác trong một khoảng thời gian.
- **Soft limit:** ngưỡng cảnh báo hoặc khuyến nghị; có thể yêu cầu owner xác nhận khi vượt.
- **Hard limit:** ngưỡng hệ thống từ chối hoặc không cho phép vượt.

Một consumer có thể còn quota nhưng hệ thống đang thiếu capacity ở một region. Ngược lại, hệ thống còn capacity nhưng consumer đã hết quota. API và thông báo lỗi cần phân biệt hai trường hợp.

### 7.2. Các loại giới hạn cần công bố

| Loại dịch vụ | Ví dụ limit |
|---|---|
| Database | Storage, connection count, database count, IOPS, query timeout, backup retention |
| Message broker | Topic/queue count, partition, message size, throughput, retention, consumer group |
| Object storage | Bucket count, object size, request rate, storage quota, lifecycle retention |
| Secrets manager | Secret count, payload size, API rate, rotation interval, access policy count |
| Artifact registry | Package/image size, retention, pull/push rate, storage quota |
| Observability | Ingestion volume, cardinality, retention, query rate, dashboard count |

Giá trị giới hạn cần được gắn với tier, region, thời điểm áp dụng và cách đo. Nếu limit thay đổi, cần thông báo trước và có hướng dẫn điều chỉnh workload.

### 7.3. Cách xử lý khi đạt giới hạn

Package nên mô tả điều gì xảy ra khi chạm limit:

- Request bị từ chối với mã lỗi và thông tin quota hiện tại.
- Thao tác bị throttle hoặc xếp hàng.
- Dữ liệu cũ bị xóa theo retention policy đã công bố.
- Consumer được cảnh báo và có thể yêu cầu tăng quota.
- Tài nguyên không được mở rộng tự động nếu vượt budget hoặc policy.

Không nên âm thầm xóa dữ liệu hoặc giảm chất lượng dịch vụ khi chạm limit mà không có contract. Với giới hạn có thể gây mất dữ liệu, cần nêu rõ hành vi và cơ chế cảnh báo.

### 7.4. Quy trình xin tăng quota

Một yêu cầu tăng quota nên có lý do, thời hạn, mức sử dụng hiện tại, dự báo và owner. Hệ thống có thể tự động duyệt các mức tăng nằm trong policy; các yêu cầu ảnh hưởng capacity hoặc chi phí lớn cần review. Việc tăng quota không đồng nghĩa đội dịch vụ có thể cấp ngay capacity; cần phân biệt entitlement của consumer và capacity thực tế.

## 8. Bảo mật, cách ly và quản lý dữ liệu

Shared service dùng chung hạ tầng nhưng không có nghĩa consumer được truy cập dữ liệu của nhau. Package cần mô tả cách xác thực, phân quyền, isolation, mã hóa và xử lý dữ liệu.

### 8.1. Identity và authorization

- Consumer được định danh bằng workload identity hoặc principal được tổ chức hỗ trợ.
- Quyền được cấp ở phạm vi nhỏ nhất cần thiết, ví dụ database/schema, topic, bucket hoặc secret path.
- Quyền người dùng và quyền workload được phân biệt.
- Credential được cấp và luân chuyển qua cơ chế chuyên dụng.
- Quyền mặc định không nên bao gồm admin hoặc truy cập chéo consumer.

### 8.2. Isolation model

Package nên nói rõ cách ly ở lớp nào:

| Mô hình | Đặc điểm | Cân nhắc |
|---|---|---|
| Shared instance, logical isolation | Nhiều consumer dùng chung cluster/service nhưng có namespace, database hoặc policy riêng | Chi phí thấp hơn; cần kiểm soát noisy neighbor và quyền |
| Dedicated tenant/resource | Consumer có instance hoặc capacity riêng | Cách ly mạnh hơn; chi phí và vận hành cao hơn |
| Hybrid | Control plane dùng chung, data plane hoặc capacity tách theo tier | Linh hoạt nhưng cần contract và topology rõ |

Không nên chỉ dùng từ “isolated” mà không nói rõ isolation ở network, compute, storage, identity hay data layer.

### 8.3. Data classification và retention

Package cần chỉ rõ loại dữ liệu được phép lưu, vùng dữ liệu, encryption at rest/in transit, retention, backup và quy trình xóa. Nếu package không phù hợp dữ liệu nhạy cảm, phải ghi rõ để người dùng không chọn nhầm.

### 8.4. Backup và restore là năng lực có điều kiện

Backup có thể khác theo tier: tần suất, retention, point-in-time recovery, vùng lưu trữ và thời gian khôi phục. Cần công bố RPO/RTO nếu đã được kiểm thử và cam kết trong phạm vi cụ thể. Backup thành công không tự động chứng minh restore có thể thực hiện; nên có kiểm thử phục hồi định kỳ và công bố phạm vi kiểm tra.

## 9. Định nghĩa trách nhiệm và ownership

Một package cần owner rõ ràng ở cả cấp dịch vụ và cấp consumer.

| Vai trò | Trách nhiệm chính |
|---|---|
| Service owner | Chịu trách nhiệm roadmap, contract, chất lượng và vòng đời package |
| Platform operations | Vận hành hạ tầng, capacity, monitoring, backup và incident response |
| Security owner | Xác định và kiểm tra yêu cầu bảo vệ, quyền và xử lý rủi ro |
| Product/consumer owner | Xác định nhu cầu, mức sử dụng và tác động nghiệp vụ |
| Consumer engineering team | Cấu hình ứng dụng, quản lý dữ liệu và sử dụng dịch vụ theo contract |
| FinOps/Cost owner | Định nghĩa cost allocation, budget và theo dõi chi phí |

Trong đội nhỏ, một nhóm có thể đảm nhiệm nhiều vai trò. Tuy nhiên, cần ghi rõ ai có quyền thay đổi contract, ai nhận cảnh báo và ai phê duyệt ngoại lệ.

### 9.1. Ownership ở cấp instance

Mỗi instance được tạo cần liên kết với:

- Service hoặc project ID.
- Owning team và technical contact.
- Package ID và version.
- Environment và criticality.
- Cost center hoặc budget reference.
- Thời điểm tạo, lần review và lifecycle state.
- Kênh hỗ trợ và runbook phù hợp.

Metadata này giúp đội nền tảng tìm consumer khi có sự cố, thay đổi contract hoặc cần deprecation. Không nên chỉ dựa vào người tạo ban đầu vì người đó có thể chuyển nhóm hoặc rời tổ chức.

### 9.2. Ranh giới trách nhiệm trong incident

Package nên mô tả cách phối hợp khi có incident:

1. Consumer xác định phạm vi ảnh hưởng và cung cấp service/resource ID.
2. Shared service owner kiểm tra SLI, capacity và lỗi ở lớp dịch vụ.
3. Consumer kiểm tra cách sử dụng, request pattern và cấu hình client.
4. Hai nhóm chia sẻ correlation ID, thời điểm và bằng chứng liên quan.
5. Sau incident, cập nhật runbook, giới hạn hoặc hướng dẫn nếu cần.

Điều này giảm thời gian phân loại lỗi và tránh giả định mọi vấn đề đều thuộc đội nền tảng.

## 10. Pricing, chargeback và quản lý chi phí

Ngay cả khi shared service không thu tiền nội bộ, chi phí vẫn cần được đo và phân bổ để người dùng hiểu tác động của lựa chọn.

### 10.1. Chọn đơn vị tính chi phí

Tùy loại dịch vụ, có thể tính theo:

- Instance-hour hoặc vCPU/memory-hour.
- Dung lượng lưu trữ theo GB-month.
- Request, operation hoặc message volume.
- Data transfer hoặc egress.
- Số lượng secret, bucket, topic hoặc package.
- Retention và backup storage.
- Tier hỗ trợ hoặc capacity dự phòng.

Chi phí cần phản ánh các thành phần phụ trợ. Một database có thể có chi phí compute, storage, backup, replication, monitoring và network transfer.

### 10.2. Showback và chargeback

- **Showback:** hiển thị chi phí cho team để tăng nhận thức, chưa nhất thiết phân bổ ngân sách.
- **Chargeback:** phân bổ chi phí vào budget hoặc cost center của consumer theo quy tắc được thống nhất.
- **Shared cost allocation:** phân bổ phần chi phí dùng chung theo một driver như số instance, dung lượng, request hoặc mức tiêu thụ.

Package nên công bố cách ước tính, chu kỳ cập nhật và những khoản có thể thay đổi. Nếu giá là estimate, phải ghi rõ giả định và không trình bày như cam kết cố định.

### 10.3. Budget và cost guardrail

Portal có thể hiển thị cost estimate trước khi tạo instance, cảnh báo khi gần budget và yêu cầu phê duyệt với profile có chi phí cao. Hard budget limit chỉ nên áp dụng khi có chính sách và cách xử lý rõ, tránh tự động dừng một dịch vụ production mà không có quy trình an toàn.

## 11. Onboarding và contract tiêu thụ dịch vụ

Một package cần có hành trình từ khám phá đến sử dụng và ngừng dịch vụ. Trải nghiệm tự phục vụ nên giúp người dùng biết họ cần chuẩn bị gì, hệ thống sẽ tạo những gì và kết quả được trả về ở đâu.

### 11.1. Hành trình onboarding

1. Tìm package trong service catalog theo capability hoặc use case.
2. So sánh tier, support, limits, security và cost.
3. Chọn service/project, owner, environment và profile.
4. Xác nhận policy, quota và approval nếu cần.
5. Gửi request qua portal, CLI hoặc API.
6. Theo dõi operation và nhận resource reference.
7. Kết nối workload bằng identity và secret reference.
8. Xem dashboard, runbook, support channel và chi phí.

### 11.2. Output contract

Kết quả cấp phát nên trả những thông tin cần thiết:

- Instance ID và package ID/version.
- Endpoint hoặc resource reference.
- Secret reference thay vì secret value.
- Identity và quyền đã cấp.
- Quota/limit hiện tại và link xem mức sử dụng.
- Dashboard, runbook, support channel.
- Operation ID, trạng thái và thời điểm hoàn tất.
- Metadata owner, environment và cost allocation.

Không trả credential bí mật trong response nếu consumer có thể lấy qua workload identity. Nếu cần hiển thị secret một lần, phải có quy trình bảo vệ và giới hạn rõ.

### 11.3. API và schema có version

Contract API cần định nghĩa input, output, error code, idempotency, authorization và trạng thái bất đồng bộ. Thay đổi breaking cần version mới hoặc migration path. Catalog metadata cũng nên có schema version để consumer không hiểu sai trường khi package được cập nhật.

## 12. Ví dụ package: PostgreSQL dùng chung

Giả sử đội Data Platform cung cấp PostgreSQL cho các ứng dụng nội bộ. Thay vì yêu cầu mỗi developer tự chọn instance type và network, catalog cung cấp ba package theo mục đích.

### 12.1. Ma trận package

| Thuộc tính | `postgres-development` | `postgres-standard` | `postgres-production-ha` |
|---|---|---|---|
| Use case | Local integration/QA và dev workload | Ứng dụng nội bộ hoặc production mức tiêu chuẩn | Dịch vụ nghiệp vụ quan trọng |
| Provisioning | Shared capacity hoặc database riêng trong cluster dùng chung | Instance/profile quản lý | HA profile theo policy |
| Backup | Theo giới hạn package | Backup định kỳ | Backup, replication và restore exercise |
| Isolation | Database/schema và role riêng | Network/access profile riêng | Isolation và access control tăng cường |
| Support | Tài liệu và giờ làm việc | Ticket support theo severity | Incident escalation theo thỏa thuận |
| Limits | Dung lượng, connection và TTL thấp hơn | Quota trung bình được công bố | Capacity được review theo workload |
| Data classification | Không dùng dữ liệu nhạy cảm ngoài policy | Theo profile được phê duyệt | Theo yêu cầu bảo vệ đã đánh giá |

Các giá trị chi tiết như dung lượng, connection, SLO, backup retention và support target phải được đội dịch vụ xác định bằng số liệu vận hành. Bảng này chỉ thể hiện cấu trúc so sánh.

### 12.2. Ví dụ package descriptor

```yaml
apiVersion: platform.example.io/v1
kind: ServicePackage
metadata:
  id: postgres-standard
  name: PostgreSQL Standard
  version: 2.1.0
  owner: team-data-platform
  lifecycle: supported
spec:
  capability:
    category: database.relational
    engine: postgresql
    interfaces:
      - postgres-wire-protocol
    features:
      - private-connectivity
      - automated-backup
      - metrics-and-logs
  targetUseCases:
    - internal-application
    - standard-production-workload
  serviceLevel:
    availabilitySlo: "99.9%"
    measurementWindow: 30d
    supportTier: standard
  limits:
    maxStorageGb: 200
    maxConnections: 300
    maxDatabases: 5
  security:
    encryptionAtRest: required
    encryptionInTransit: required
    networkExposure: private
    dataClassifications:
      - internal
  operations:
    backupProfile: standard-daily
    runbook: https://docs.example.internal/runbooks/postgres
    dashboard: https://observe.example.internal/d/postgres
  pricing:
    model: capacity-plus-storage
    costCenterRequired: true
  onboarding:
    requestApi: /api/v1/service-instances
    documentation: https://docs.example.internal/services/postgres
```

Descriptor trên là ví dụ minh họa. Giá trị SLO, limits, URL và tên trường phải được điều chỉnh theo contract thực tế. Không công bố một giá trị chỉ vì nó xuất hiện trong ví dụ.

### 12.3. Những gì consumer cần biết

Consumer cần biết phiên bản PostgreSQL, extension được hỗ trợ, connection policy, giới hạn connection, cách migration, backup/restore scope, cách lấy secret reference và quy trình yêu cầu tăng quota. Application team chịu trách nhiệm thiết kế schema, query, transaction và xử lý lỗi kết nối trong ứng dụng.

## 13. Ví dụ package: Message Broker dùng chung

Một message broker có thể cung cấp nhiều mức dịch vụ theo độ bền, throughput, retention và hỗ trợ. Package cần làm rõ semantics thay vì chỉ công bố số lượng topic hoặc tên cluster.

### 13.1. Capability cần mô tả

- Protocol và client compatibility.
- Message size và throughput limit.
- Retention và durability policy.
- Partition hoặc queue model.
- Ordering guarantee trong phạm vi nào.
- Delivery semantics và cách xử lý duplicate.
- Consumer group hoặc subscription quota.
- Retry và dead-letter capability.
- Authentication, authorization và encryption.
- Monitoring, lag visibility và support path.

### 13.2. Trách nhiệm của consumer

Consumer cần thiết kế handler idempotent, schema evolution, retry policy và dead-letter handling. Nếu package cung cấp at-least-once delivery, ứng dụng phải chấp nhận khả năng message được giao nhiều lần. Không nên mô tả “exactly once” nếu chỉ có bảo đảm ở một lớp xử lý mà không bao gồm side effect nghiệp vụ bên ngoài.

### 13.3. Ví dụ giới hạn và hành vi

Package có thể quy định message tối đa, retention, request rate và số consumer group. Khi vượt limit, broker có thể trả lỗi hoặc throttle; package phải mô tả mã lỗi, metric và cách yêu cầu tăng quota. Nếu retention hết hạn, message cũ có thể bị loại bỏ theo policy, do đó consumer không nên xem broker như kho lưu trữ vô thời hạn.

## 14. Vòng đời package và quản lý thay đổi

Shared service là sản phẩm dài hạn. Package cần có vòng đời và quy trình thay đổi để người dùng không bị bất ngờ.

### 14.1. Các trạng thái vòng đời

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| `draft` | Đang thiết kế hoặc thử nghiệm nội bộ | Chưa mở cho consumer rộng |
| `preview` | Có thể thử trong phạm vi giới hạn | Công bố điều kiện và giới hạn thử nghiệm |
| `supported` | Được cung cấp chính thức | Có owner, support, runbook và contract |
| `deprecated` | Không khuyến nghị tạo instance mới | Thông báo thay thế và thời hạn migration |
| `retiring` | Đang đóng onboarding và di chuyển consumer | Theo dõi instance còn tồn tại và owner |
| `retired` | Đã kết thúc cung cấp | Giữ lịch sử cần thiết và đóng endpoint theo policy |

### 14.2. Quản lý version

Version của package có thể thay đổi khi capability, limits, API, support tier hoặc implementation ảnh hưởng đến hành vi consumer. Cần phân biệt:

- Patch: sửa lỗi hoặc tài liệu không thay đổi contract.
- Minor: bổ sung capability tương thích ngược hoặc profile mới.
- Major: thay đổi breaking, semantics hoặc yêu cầu migration.

Quy ước version cần được công bố; không nhất thiết phải dùng đúng semantic versioning cho mọi loại package, nhưng phải cho consumer biết mức độ ảnh hưởng.

### 14.3. Thông báo deprecation

Thông báo deprecation cần nêu:

- Package/version bị ảnh hưởng.
- Lý do và rủi ro nếu tiếp tục sử dụng.
- Ngày ngừng onboarding mới và ngày kết thúc hỗ trợ.
- Package thay thế và khác biệt về capability/limit/cost.
- Hướng dẫn migration và cách yêu cầu hỗ trợ.
- Danh sách instance/owner cần hành động.

Không nên xóa package khỏi catalog khi còn consumer đang dùng mà chưa có kế hoạch xử lý. Catalog có thể ẩn khỏi lựa chọn mới nhưng vẫn hiển thị trạng thái deprecated cho instance hiện hữu.

## 15. Đo lường chất lượng service package

Một package được mô tả đầy đủ chưa chắc đã hữu ích. Cần theo dõi khả năng tiêu thụ, chất lượng dịch vụ và chi phí hỗ trợ.

| Mục tiêu | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Discoverability | Thời gian tìm package phù hợp, tỷ lệ request bị chọn sai | Đánh giá chất lượng catalog và mô tả capability |
| Onboarding | Thời gian từ request đến instance ready, tỷ lệ self-service completion | Đánh giá độ đơn giản của quy trình |
| Service reliability | SLI/SLO attainment, incident rate và downtime | Đánh giá chất lượng dịch vụ thực tế |
| Support effectiveness | Response time, ticket volume và resolution time theo tier | Đánh giá năng lực hỗ trợ |
| Limit quality | Tỷ lệ request bị từ chối do quota, số lần tăng quota và utilization | Đánh giá mức phù hợp của limits |
| Cost transparency | Tỷ lệ instance có cost allocation và estimate accuracy | Đánh giá FinOps metadata |
| Security posture | Policy compliance, access review và security incident | Đánh giá mức bảo vệ |
| Lifecycle health | Instance ở version cũ, migration completion và deprecated usage | Đánh giá khả năng nâng cấp |
| Consumer satisfaction | Phản hồi, mức dễ sử dụng và nhu cầu hỗ trợ | Đánh giá trải nghiệm người dùng |

Nên phân tích theo package, tier, environment và consumer segment. Nếu tỷ lệ request bị từ chối cao, nguyên nhân có thể là quota quá thấp, mô tả không rõ hoặc form yêu cầu không phù hợp. Nếu ticket tăng ở một tier, có thể support contract chưa phản ánh đúng nhu cầu.

## 16. Những sai lầm thường gặp

- **Chỉ công bố tên và giá:** người dùng không biết capability, semantics, limits và mức hỗ trợ. Hãy mô tả contract đầy đủ.
- **Tier chỉ khác tên:** `Basic`, `Standard`, `Premium` không có tiêu chí đo được. Hãy nêu rõ năng lực và service level khác nhau.
- **Cam kết hỗ trợ vượt năng lực:** công bố 24/7 nhưng không có on-call và escalation. Hãy gắn support level với vận hành thực tế.
- **Không công bố giới hạn:** consumer chỉ biết quota khi bị từ chối. Hãy công bố limit, cách đo và quy trình tăng quota.
- **Nhầm quota với capacity:** consumer còn quota nhưng hệ thống hết capacity hoặc ngược lại. Hãy trả lý do rõ ràng.
- **Dùng “isolation” không định nghĩa:** không rõ tách biệt ở network, compute hay data. Hãy mô tả lớp cách ly cụ thể.
- **Gộp mọi lựa chọn vào một tier:** người dùng phải trả chi phí cho năng lực không cần. Hãy tách các chiều độc lập khi có ý nghĩa.
- **Không phân định trách nhiệm:** consumer và platform team đẩy lỗi qua lại. Hãy công bố platform/consumer responsibilities.
- **Không version hóa contract:** thay đổi limit hoặc semantics làm ứng dụng lỗi bất ngờ. Hãy quản lý version và migration.
- **Không có owner cho package:** catalog tồn tại nhưng không ai chịu trách nhiệm. Hãy công bố service owner và support route.
- **Không theo dõi chi phí:** shared service có thể trở thành nguồn chi phí không kiểm soát. Hãy dùng cost allocation và budget guardrail.
- **Retire không có migration path:** consumer bị buộc chuyển đổi gấp. Hãy thông báo, lập danh sách owner và theo dõi migration.

## 17. Checklist trước khi công bố một service package

Trước khi mở package trong service catalog, hãy xác nhận:

- [ ] Package có ID, tên, mô tả, owner và trạng thái vòng đời rõ ràng.
- [ ] Capability, use case phù hợp và non-goals được mô tả.
- [ ] Tier/profile có khác biệt cụ thể, có thể kiểm tra và được hỗ trợ.
- [ ] SLO/SLI, measurement window và phạm vi trách nhiệm được định nghĩa.
- [ ] Support channel, giờ hỗ trợ, response target và escalation được công bố.
- [ ] Quota, hard/soft limit, rate limit và hành vi khi vượt ngưỡng được mô tả.
- [ ] Isolation, identity, authorization, encryption và data classification được xác định.
- [ ] Backup, restore, retention, upgrade và incident runbook có owner.
- [ ] Platform responsibilities và consumer responsibilities được phân định.
- [ ] Cost model, cost center, estimate và budget guardrail có sẵn khi cần.
- [ ] Onboarding API/portal, input/output contract và error model được kiểm tra.
- [ ] Package version, deprecation policy và migration path được công bố.
- [ ] Có dashboard và chỉ số theo dõi reliability, support, utilization, cost và adoption.
- [ ] Có quy trình review định kỳ với consumer và owner.

Định nghĩa gói dịch vụ với năng lực, mức hỗ trợ và giới hạn rõ ràng giúp shared services trở thành những sản phẩm nội bộ có thể khám phá, so sánh và tiêu thụ an toàn. Khi capability, tier, SLO, support, quota, bảo mật, chi phí và vòng đời được công bố thành một contract nhất quán, lập trình viên biết mình sẽ nhận được gì và cần chịu trách nhiệm phần nào. Đội nền tảng có cơ sở để vận hành, đo lường và cải tiến dịch vụ dùng chung mà không phải xử lý từng yêu cầu như một ngoại lệ riêng lẻ.
