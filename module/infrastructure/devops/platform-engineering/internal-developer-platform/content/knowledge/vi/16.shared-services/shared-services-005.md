# Phân biệt tài nguyên dành riêng với dịch vụ dùng chung giữa nhiều ứng dụng

Internal Developer Platform (IDP) cung cấp các khả năng để nhóm ứng dụng tự tạo dịch vụ, cấp tài nguyên và triển khai theo lộ trình chuẩn. Một quyết định kiến trúc quan trọng là chọn tài nguyên dành riêng (dedicated) hay dịch vụ dùng chung (shared) cho từng nhu cầu. Ví dụ, một ứng dụng có thể dùng database riêng, một schema riêng trong database dùng chung hoặc một dịch vụ database được quản lý chung bởi nhóm nền tảng. Tương tự, cache, message broker, object storage, secrets, observability và ingress có thể được cung cấp theo nhiều mức cô lập.

Không có một mô hình phù hợp cho mọi workload. Tài nguyên dành riêng thường tăng mức cô lập và quyền kiểm soát nhưng có thể làm tăng chi phí, số lượng thành phần phải vận hành và thời gian cấp phát. Dịch vụ dùng chung tận dụng năng lực tốt hơn, giảm trùng lặp và đơn giản hóa vận hành, nhưng cần kiểm soát tenancy, quota, bảo mật, hiệu năng và phạm vi ảnh hưởng. IDP cần biến lựa chọn này thành các dịch vụ có đặc tính rõ ràng, để nhóm ứng dụng chọn theo nhu cầu và rủi ro thực tế.

## 1. Phân biệt tài nguyên dành riêng và dịch vụ dùng chung

**Tài nguyên dành riêng** là một instance hoặc phạm vi tài nguyên được cấp cho một ứng dụng, nhóm hoặc tenant cụ thể. Ví dụ: một database instance riêng, một cluster cache riêng, một queue riêng hoặc một namespace có tài nguyên và quyền được giới hạn cho một dịch vụ.

**Dịch vụ dùng chung** là một hệ thống hoặc pool năng lực phục vụ nhiều ứng dụng. Mỗi ứng dụng có thể được tách bằng database/schema, tenant ID, topic, queue, bucket prefix, namespace hoặc policy truy cập. Dùng chung không có nghĩa mọi ứng dụng truy cập cùng dữ liệu hoặc có cùng quyền; thiết kế multi-tenant tốt phải tạo ranh giới logic và vận hành rõ ràng.

| Khía cạnh | Dành riêng (dedicated) | Dùng chung (shared) |
|---|---|---|
| Phân bổ | Instance hoặc phạm vi tài nguyên được cấp riêng | Nhiều ứng dụng cùng dùng một nền tảng hoặc pool |
| Cô lập | Thường có ranh giới tài nguyên mạnh hơn | Dựa vào tenant, namespace, schema, quota và policy |
| Hiệu năng | Ít cạnh tranh trực tiếp với tenant khác hơn | Có nguy cơ noisy neighbor nếu không giới hạn tải |
| Chi phí | Có thể cao do tài nguyên nhàn rỗi và overhead riêng | Có thể tiết kiệm nhờ pooling và chia sẻ năng lực |
| Vận hành | Nhiều instance, bản vá và cấu hình cần quản lý | Quản lý tập trung nhưng cần xử lý tác động đa tenant |
| Khả năng tùy biến | Dễ đáp ứng cấu hình đặc thù trong phạm vi cho phép | Cần tuân thủ cấu hình chung và giới hạn của nền tảng |
| Phạm vi sự cố | Có thể giới hạn trong một ứng dụng nếu cô lập tốt | Một lỗi nền tảng có thể ảnh hưởng nhiều ứng dụng |
| Cấp phát | Có thể lâu hơn nếu phải tạo instance mới | Thường nhanh hơn khi cấp tenant hoặc logical resource |

Ranh giới cần được mô tả chính xác. Một database instance có thể dành riêng cho một ứng dụng nhưng vẫn nằm trong cluster hạ tầng dùng chung. Một namespace Kubernetes có thể dành riêng về mặt logic nhưng các pod vẫn dùng chung node, network và control plane. Vì vậy, không nên chỉ dùng nhãn “dedicated” hoặc “shared” mà không nêu rõ lớp nào được cô lập.

## 2. Phân tích theo từng lớp tài nguyên

Một hệ thống có thể dùng mô hình kết hợp: một số lớp dành riêng, một số lớp dùng chung. Khi chọn mô hình, hãy phân tích riêng compute, dữ liệu, mạng, danh tính và dịch vụ phụ trợ.

| Lớp | Ví dụ dành riêng | Ví dụ dùng chung | Ranh giới cần đánh giá |
|---|---|---|---|
| Compute | VM hoặc node pool riêng | Cluster hoặc node pool dùng chung | CPU, memory, scheduling, kernel, quota và noisy neighbor |
| Container runtime | Cluster hoặc namespace được cô lập mạnh | Nhiều workload cùng cluster | RBAC, network policy, admission policy, resource quota và control plane |
| Database | Instance riêng cho ứng dụng | Cluster chung với database/schema riêng | Data isolation, connection pool, backup/restore và workload contention |
| Cache | Cluster hoặc instance riêng | Cache service chung với key namespace/tenant | Key isolation, memory quota, eviction và latency |
| Messaging | Broker hoặc cluster riêng | Broker chung với topic/queue riêng | ACL, partition, throughput, retention và consumer lag |
| Object storage | Storage account/bucket riêng | Bucket chung với prefix hoặc tenant policy | IAM, encryption, lifecycle, versioning và data leakage |
| Secrets | Vault hoặc namespace riêng | Secret manager chung với policy theo path/tenant | Identity, path ACL, audit và rotation |
| Observability | Stack riêng | Metrics/logs/traces platform dùng chung | Tenant labels, query isolation, retention và chi phí ingest |
| Network | VPC/VNet hoặc segment riêng | Shared network fabric | Segmentation, routing, firewall, ingress và egress |

Việc chia sẻ một control plane không nhất thiết đồng nghĩa chia sẻ data plane. Chẳng hạn, một nền tảng quản lý nhiều database instance có thể dùng chung portal, API và control plane nhưng vẫn tạo data plane riêng cho workload quan trọng. Ngược lại, một dịch vụ được quảng bá là “database riêng” có thể vẫn dùng chung storage backend hoặc host vật lý. Cần nêu chính xác mức cô lập mà nhà cung cấp hoặc nhóm nền tảng cam kết.

## 3. Chọn mô hình tenancy phù hợp

Tenancy mô tả cách nhiều ứng dụng hoặc nhóm cùng sử dụng một dịch vụ và cách hệ thống tách dữ liệu, quyền, cấu hình cũng như năng lực của họ. Một số mô hình phổ biến:

| Mô hình | Cách tổ chức | Ưu điểm | Hạn chế |
|---|---|---|---|
| Pool | Nhiều tenant dùng chung phần lớn thành phần và lưu trữ | Hiệu quả tài nguyên, dễ vận hành tập trung | Yêu cầu tenant isolation rất chặt; tác động lỗi có thể rộng |
| Silo | Mỗi tenant có instance hoặc stack riêng | Cô lập tốt, dễ tùy biến và giới hạn blast radius | Tốn tài nguyên, nhiều bản cài đặt và chi phí bảo trì |
| Bridge | Chia sẻ một số lớp, tách riêng lớp khác | Cân bằng hiệu quả và cô lập | Kiến trúc phức tạp hơn, cần xác định ranh giới rõ |

Ví dụ, dịch vụ observability có thể dùng chung ingestion và query control plane nhưng tách tenant theo organization, index hoặc project. Database có thể dùng chung cluster nhưng mỗi ứng dụng có database riêng. Một dịch vụ có yêu cầu tuân thủ cao có thể được cấp instance riêng trong khi vẫn dùng chung control plane cấp phát và quản lý backup.

IDP nên cung cấp mô hình tenancy như một thuộc tính của service offering. Nhóm ứng dụng không cần tự thiết kế cách phân tách tenant ở tầng hạ tầng, nhưng cần hiểu mô hình được chọn, dữ liệu nào được tách, giới hạn nào áp dụng và trách nhiệm của từng bên.

## 4. Đưa yêu cầu nghiệp vụ và rủi ro vào quyết định

Không nên chọn dedicated chỉ vì “an toàn hơn” hoặc shared chỉ vì “rẻ hơn”. Cần xác định yêu cầu thực tế của workload và đánh đổi được chấp nhận.

Các câu hỏi quan trọng:

- **Mức độ quan trọng:** dịch vụ có ảnh hưởng đến giao dịch, doanh thu hoặc hoạt động thiết yếu không?
- **Phân loại dữ liệu:** có dữ liệu cá nhân, bí mật kinh doanh, dữ liệu được quản lý hoặc yêu cầu lưu trữ theo khu vực không?
- **Hiệu năng:** tải có biến động mạnh, cần latency ổn định hoặc có đợt xử lý lớn không?
- **Cô lập:** một tenant có thể gây ảnh hưởng đến tenant khác qua CPU, memory, connection, queue hoặc storage không?
- **Tùy biến:** ứng dụng cần phiên bản engine, extension, cấu hình mạng hoặc retention riêng không?
- **Phục hồi:** RTO/RPO và cách restore có cần độc lập theo ứng dụng không?
- **Tuân thủ:** có yêu cầu audit, key ownership, vị trí dữ liệu hoặc bằng chứng riêng không?
- **Chi phí:** ứng dụng có đủ nhu cầu để sử dụng instance riêng hiệu quả không?
- **Vận hành:** nhóm nào có khả năng quản lý, giám sát và xử lý sự cố cho mô hình đã chọn?

Một dịch vụ ít tải và dữ liệu không nhạy cảm có thể phù hợp với shared offering có quota rõ. Một dịch vụ có tải lớn, cần extension riêng hoặc có yêu cầu phục hồi độc lập có thể phù hợp với dedicated offering. Mức độ quan trọng cao không tự động buộc phải dùng tài nguyên riêng; một nền tảng dùng chung có kiến trúc HA, tenant isolation và SLO phù hợp vẫn có thể đáp ứng. Quyết định phải dựa trên bằng chứng về rủi ro và năng lực thực tế.

## 5. Bảo đảm cô lập dữ liệu và quyền truy cập

Đối với dịch vụ dùng chung, tenant isolation là điều kiện nền tảng. Việc tách dữ liệu cần được thực thi ở phía dịch vụ và lớp lưu trữ, không chỉ dựa vào giao diện hoặc quy ước đặt tên.

Các biện pháp thường dùng:

- Gán tenant ID hoặc resource ID ổn định cho mỗi ứng dụng.
- Kiểm tra quyền ở mọi API và thao tác truy vấn; tenant không thể tự gửi tenant ID khác để đọc dữ liệu.
- Dùng database/schema, bucket prefix, topic hoặc namespace riêng theo mô hình đã chọn.
- Áp dụng ACL, row-level security hoặc policy ở lớp dữ liệu khi phù hợp.
- Mã hóa khi truyền và khi lưu; quản lý khóa theo yêu cầu cô lập.
- Tách secret và workload identity theo ứng dụng, môi trường và phạm vi sử dụng.
- Ghi audit cho truy cập quản trị và thao tác vượt ranh giới thông thường.
- Kiểm thử truy cập chéo tenant bằng negative test.

Một lỗi thường gặp là backend tin `tenantId` trong request mà không xác minh nó thuộc danh tính đã xác thực. Một lỗi khác là chỉ lọc tenant ở truy vấn danh sách nhưng quên ở endpoint đọc chi tiết hoặc export. Cần kiểm tra mọi đường đọc, ghi, tìm kiếm, backup, restore và hỗ trợ vận hành.

## 6. Kiểm soát noisy neighbor và phân bổ năng lực

Noisy neighbor xảy ra khi một ứng dụng dùng quá nhiều tài nguyên hoặc tạo tải bất thường, làm giảm chất lượng của tenant khác. Vấn đề có thể xuất hiện ở CPU, memory, disk I/O, connection pool, database locks, cache memory, message throughput, API rate limit hoặc log ingestion.

Các biện pháp kiểm soát:

- Quota theo tenant, service hoặc project.
- Rate limit và concurrency limit cho API hoặc thao tác tốn tài nguyên.
- Resource request/limit và scheduling policy.
- Giới hạn connection pool, query timeout và transaction duration.
- Giới hạn throughput, message size, retention và queue depth.
- Admission control hoặc fair-share scheduling.
- Cảnh báo khi tenant sử dụng vượt baseline hoặc có hành vi bất thường.
- Cơ chế nâng cấp sang profile hoặc dedicated tier khi nhu cầu tăng ổn định.

Quota cần gắn với nhu cầu và khả năng hệ thống. Quá thấp sẽ khiến ứng dụng thường xuyên bị throttling; quá cao có thể làm tổng quota danh nghĩa vượt năng lực thực. Nền tảng cần theo dõi mức sử dụng thực tế, headroom và mức tăng trưởng để điều chỉnh giới hạn.

## 7. So sánh chi phí theo tổng chi phí sở hữu

So sánh chi phí không chỉ dựa trên giá instance. Dedicated thường có chi phí cơ sở cao hơn do phải duy trì năng lực riêng, nhưng có thể giảm chi phí sự cố, đáp ứng yêu cầu tuân thủ hoặc tránh cạnh tranh hiệu năng. Shared giảm tài nguyên nhàn rỗi nhưng phát sinh chi phí nền tảng multi-tenant, phân tách, quota, quan sát, hỗ trợ và điều phối.

| Khoản chi | Dedicated | Shared |
|---|---|---|
| Compute/storage nền | Thường phải giữ năng lực riêng | Có thể pooling và tăng hiệu suất sử dụng |
| Vận hành | Nhiều instance và cấu hình riêng | Tập trung nhưng cần quản lý nhiều tenant |
| Backup/restore | Dễ đặt lịch và chính sách riêng | Cần đảm bảo khôi phục đúng tenant và không ảnh hưởng tenant khác |
| Quan sát | Có thể phát sinh stack hoặc retention riêng | Có thể dùng chung nền tảng nhưng cần phân tách dữ liệu và quota ingest |
| Nâng cấp | Có thể chọn lịch riêng | Thường theo lịch chung hoặc theo nhóm tenant |
| Sự cố | Có thể khoanh vùng nhỏ hơn | Có thể tác động nhiều tenant và tăng chi phí hỗ trợ |

IDP có thể công bố các tier như `shared-standard`, `shared-high-throughput` và `dedicated`. Mỗi tier cần mô tả phạm vi cô lập, giới hạn, SLO, chính sách backup, khả năng tùy biến và cách tính chi phí. Không nên chỉ đặt tên “premium” hoặc “enterprise” mà không nêu khác biệt kỹ thuật.

## 8. Đánh giá độ tin cậy và phạm vi ảnh hưởng

Dịch vụ dùng chung tạo hiệu quả nhưng có thể làm tăng blast radius. Một lỗi trong control plane, broker, database cluster hoặc cấu hình policy có thể ảnh hưởng nhiều ứng dụng. Dedicated có thể giảm phạm vi ảnh hưởng nhưng vẫn phụ thuộc vào network, identity, storage, control plane hoặc nhà cung cấp chung.

Khi đánh giá cần xem xét:

- Failure domain của compute, storage, network và control plane.
- SLO của dịch vụ dùng chung và cách phân bổ error budget.
- Cơ chế failover, backup, restore và diễn tập phục hồi.
- Khả năng cô lập tenant khi một tenant bị lỗi hoặc bị xâm phạm.
- Hành vi suy giảm khi một thành phần chung không sẵn sàng.
- Khả năng tách hoặc di chuyển tenant khỏi pool khi cần.

Ví dụ, một Redis cluster dùng chung có thể đạt độ sẵn sàng cao nhưng nếu một ứng dụng tạo key quá lớn hoặc làm đầy memory, eviction có thể ảnh hưởng dữ liệu cache của các ứng dụng khác. Cần quota theo tenant, key namespace, giới hạn memory hoặc tách pool cho workload quan trọng. Với message broker, một tenant tạo quá nhiều message có thể làm tăng queue lag cho tenant khác; quota throughput và partition strategy giúp giảm tác động.

## 9. Quyết định mô hình cho từng loại dịch vụ phụ trợ

Mỗi loại dịch vụ có đặc tính cô lập khác nhau. Không nên áp dụng một quy tắc chung cho database, cache, queue và object storage.

### Database

Các lựa chọn gồm instance riêng, database riêng trong cluster chung hoặc schema riêng trong database dùng chung. Instance riêng phù hợp khi cần phiên bản, extension, tài nguyên, backup/restore hoặc bảo mật độc lập. Database riêng trong cluster chung có thể cân bằng chi phí và phân tách logic. Schema riêng thường hiệu quả cho workload đơn giản nhưng cần kiểm soát chặt quyền, connection pool, migration và truy vấn chéo.

Phải xác định backup và restore theo tenant. Nếu một tenant cần khôi phục về thời điểm trước, thao tác restore không được ghi đè dữ liệu của tenant khác. Cần kiểm thử quy trình export/import hoặc point-in-time recovery ở đúng mức cô lập.

### Cache

Cache có thể dùng chung cluster với key prefix/namespace theo tenant hoặc tách instance cho ứng dụng có tải lớn. Cần giới hạn memory, key size, TTL, connection và command tốn tài nguyên. Cache thường có thể tái tạo, nhưng một số hệ thống dùng cache như nơi lưu session hoặc dữ liệu quan trọng; khi đó cần đánh giá persistence và rủi ro mất dữ liệu.

### Message broker

Broker dùng chung có thể phân tách theo topic, queue, virtual host hoặc namespace và ACL. Cần quota về message rate, kích thước, retention, partition và consumer. Dedicated broker phù hợp khi cần throughput cao, isolation mạnh hoặc lịch nâng cấp riêng. Cần xem xét liệu một tenant có thể gây backlog hoặc làm cạn disk của broker chung hay không.

### Object storage

Bucket riêng tạo ranh giới quản lý và policy tương đối rõ; prefix riêng trong bucket chung có thể hiệu quả hơn nhưng cần policy chống truy cập chéo, lifecycle và quota. Phải kiểm soát public access, encryption, versioning, retention và khả năng khôi phục/xóa đúng phạm vi tenant.

### Secrets và identity

Secret manager có thể dùng chung control plane với path hoặc namespace riêng. Quyền đọc cần gắn với workload identity, service và environment. Không dùng một credential chung cho nhiều ứng dụng nếu điều đó làm mất khả năng thu hồi và audit theo tenant. Một số hệ thống có thể yêu cầu vault hoặc key riêng.

### Observability

Metrics, logs và traces thường được thu thập qua nền tảng dùng chung để giảm chi phí. Cần phân tách theo tenant, kiểm soát quyền truy vấn, giới hạn ingestion và retention. Log có thể chứa dữ liệu nhạy cảm nên quyền xem cần được đánh giá riêng với quyền xem metadata dịch vụ. Workload có yêu cầu tuân thủ cao có thể cần storage hoặc retention độc lập.

## 10. Cung cấp lựa chọn dedicated/shared qua service catalog

Service catalog nên trình bày lựa chọn theo nhu cầu và đặc tính vận hành, không chỉ theo tên kỹ thuật. Mỗi offering cần có:

- Mô tả loại dịch vụ và tình huống phù hợp.
- Mô hình tenancy và lớp nào được cô lập.
- SLO hoặc cam kết vận hành, nếu có.
- Giới hạn quota, throughput, storage, connection và retention.
- Chính sách bảo mật, backup, restore và vị trí dữ liệu.
- Khả năng tùy biến, phiên bản và lịch bảo trì.
- Chi phí hoặc phương pháp tính chi phí.
- Điều kiện để chọn tier dedicated và quy trình yêu cầu ngoại lệ.
- Nhóm sở hữu, kênh hỗ trợ và tài liệu vận hành.

Ví dụ service offering:

| Offering | Mô hình | Phù hợp khi | Giới hạn cần công bố |
|---|---|---|---|
| `postgres-shared` | Cluster dùng chung, database riêng theo service | Ứng dụng thông thường, tải vừa | Connection, storage, backup window, version và quota |
| `postgres-dedicated` | Instance riêng | Cần cô lập tài nguyên, cấu hình hoặc phục hồi độc lập | Kích thước, HA tier, chi phí và lịch nâng cấp |
| `redis-shared` | Cluster chung, tenant namespace | Cache có thể tái tạo, tải vừa | Memory quota, key policy, TTL và throughput |
| `redis-dedicated` | Instance/cluster riêng | Tải lớn hoặc cần isolation mạnh | Capacity, failover, persistence và chi phí |

Người dùng nên được hướng dẫn bằng các câu hỏi đơn giản: dữ liệu có yêu cầu cô lập riêng không, tải dự kiến là bao nhiêu, có cần restore độc lập không, và dịch vụ có cần cấu hình đặc thù không. Nếu không có yêu cầu đặc biệt, offering shared được kiểm soát có thể là lựa chọn mặc định. Với workload có rủi ro cao, portal có thể yêu cầu thông tin bổ sung hoặc approval trước khi cung cấp dedicated.

## 11. Kiểm soát vòng đời và thay đổi giữa các mô hình

Một ứng dụng có thể bắt đầu với dịch vụ dùng chung rồi chuyển sang dedicated khi tải hoặc yêu cầu tuân thủ tăng. Ngược lại, một ứng dụng giảm tải có thể chuyển từ dedicated sang shared để giảm chi phí. Đây là thay đổi kiến trúc và cần kế hoạch migration.

Quy trình chuyển đổi cần xác định:

1. Định danh tài nguyên nguồn và đích, owner và phạm vi dữ liệu.
2. Tương thích phiên bản, schema, extension, protocol và cấu hình.
3. Cách sao chép hoặc đồng bộ dữ liệu, bao gồm xử lý thay đổi trong thời gian chuyển đổi.
4. Thời điểm cutover, freeze hoặc dual-write nếu cần.
5. Kiểm tra tính toàn vẹn, quyền, network, backup và observability ở đích.
6. Kế hoạch rollback và tiêu chí hoàn tất.
7. Thu hồi tài nguyên cũ và cập nhật service catalog sau khi xác minh.

Không nên xóa nguồn ngay sau khi bắt đầu copy. Cần xác minh ứng dụng đã kết nối tới đích, dữ liệu đã đồng bộ, các consumer đã chuyển và có thể rollback trong khoảng thời gian đã định. Với database hoặc broker, migration có thể cần maintenance window hoặc chiến lược tương thích dữ liệu.

## 12. Quản lý quota, chargeback và trách nhiệm sử dụng

Dịch vụ dùng chung cần quota để một tenant không tiêu thụ toàn bộ năng lực. Dịch vụ dedicated cũng cần quota và budget để tránh cấp tài nguyên vượt nhu cầu. IDP nên gắn tài nguyên với service ID, owner team, environment và cost center.

Các chỉ số và quy tắc có thể gồm:

- Storage, memory, CPU, connection, throughput và số lượng resource theo tenant.
- Giới hạn tốc độ tạo hoặc xóa tài nguyên.
- Cảnh báo trước khi vượt quota và quy trình yêu cầu tăng giới hạn.
- Chi phí theo tenant hoặc service, gồm chi phí nền tảng phân bổ.
- Thời gian tồn tại của tài nguyên thử nghiệm và quy trình dọn dẹp.
- Chủ sở hữu chịu trách nhiệm xử lý tài nguyên không còn sử dụng.

Chargeback hoặc showback giúp nhóm hiểu chi phí do dịch vụ tạo ra. Với shared service, cách phân bổ có thể dựa trên usage thực tế, quota reserved hoặc mô hình kết hợp. Phải công bố cách tính để tránh nhóm hiểu nhầm chi phí của mình.

## 13. Theo dõi sức khỏe đa tenant và xử lý sự cố

Một shared service cần quan sát cả sức khỏe tổng thể lẫn trải nghiệm theo tenant. Metrics tổng thể có thể tốt trong khi một tenant cụ thể bị throttling hoặc lỗi truy cập. Ngược lại, một tenant quá tải có thể làm SLO của toàn nền tảng suy giảm.

Nên theo dõi:

- Availability và latency của endpoint dùng chung.
- Throughput, saturation, queue depth, connection pool và error rate.
- Usage/quota theo tenant và số lần throttling.
- Tỷ lệ lỗi hoặc timeout theo service ID và environment.
- Dấu hiệu truy cập chéo tenant hoặc policy deny bất thường.
- Backup age, restore test, replication lag và storage capacity.
- Incident ảnh hưởng tenant nào, thời điểm và phạm vi chức năng.

Dashboard và alert cần phân biệt sự cố toàn nền tảng với sự cố cục bộ. Runbook nên mô tả cách cô lập tenant gây tải bất thường, cách khôi phục một tenant và cách thông báo đến các nhóm bị ảnh hưởng. Thao tác điều tra cần tôn trọng quyền truy cập dữ liệu của từng tenant.

## 14. Thiết kế onboarding và tự phục vụ theo mô hình đã chọn

Khi người dùng yêu cầu dịch vụ qua IDP, portal hoặc API nên thu thập đủ thông tin để chọn mô hình phù hợp. Không nên buộc lập trình viên tự hiểu chi tiết triển khai multi-tenant.

Một luồng yêu cầu tham khảo:

```mermaid
flowchart TD
    A[Chọn loại dịch vụ phụ trợ] --> B[Chọn nhu cầu và môi trường]
    B --> C[Đánh giá dữ liệu, tải, SLO và phục hồi]
    C --> D{Đáp ứng offering shared?}
    D -- Có --> E[Kiểm tra quota và tenant policy]
    D -- Không --> F[Đánh giá offering dedicated / ngoại lệ]
    F --> G[Approval và capacity check]
    E --> H[Provision tenant hoặc resource]
    G --> H
    H --> I[Áp dụng identity, network, backup và observability]
    I --> J[Đăng ký catalog và trả thông tin kết nối]
```

Thông tin trả về nên gồm endpoint hoặc resource reference, tenant/service ID, quota, tier, owner, hướng dẫn kết nối, chính sách backup và liên kết dashboard. Secret hoặc credential chỉ được cấp qua secret manager hoặc cơ chế bảo vệ tương ứng; không hiển thị giá trị nhạy cảm trong trang catalog.

## 15. Ví dụ: chọn database shared hay dedicated

Giả sử hai ứng dụng cùng cần PostgreSQL. `catalog-api` là dịch vụ nội bộ, tải vừa, dữ liệu không yêu cầu cô lập đặc biệt và có thể dùng backup theo lịch chung. `payment-ledger` xử lý giao dịch quan trọng, cần cửa sổ bảo trì riêng, khả năng phục hồi độc lập và yêu cầu kiểm soát truy cập chặt hơn.

Với `catalog-api`, IDP có thể cung cấp `postgres-shared`: một database riêng trong cluster dùng chung, role riêng, quota connection và storage, backup theo policy chuẩn, metrics được gắn service ID. Nền tảng quản lý cluster, nâng cấp và capacity. Nhóm ứng dụng quản lý schema migration và truy vấn trong giới hạn.

Với `payment-ledger`, IDP có thể cung cấp `postgres-dedicated`: instance riêng với cấu hình HA, backup/restore, key policy và maintenance window phù hợp. Nhóm nền tảng vẫn quản lý provisioning, patching và quan sát; nhóm ứng dụng quản lý schema và workload. Dedicated không có nghĩa ứng dụng tự chịu trách nhiệm toàn bộ hạ tầng, cũng không loại bỏ phụ thuộc vào network hoặc control plane chung.

Hai offering cần cùng một hợp đồng kết nối ở mức sản phẩm, ví dụ service ID, endpoint reference, secret reference và thông tin backup. Ứng dụng có thể chuyển tier sau này qua quy trình migration có kiểm thử và phê duyệt. Quyết định ban đầu dựa trên yêu cầu dữ liệu, SLO, phục hồi, tải và chi phí, không chỉ dựa vào tên ứng dụng.

## 16. Những sai lầm thường gặp khi lựa chọn shared và dedicated

- **Coi shared là kém an toàn mặc định:** một dịch vụ multi-tenant có kiểm soát tốt có thể đáp ứng yêu cầu cao; cần đánh giá cơ chế cô lập thực tế.
- **Coi dedicated là cô lập hoàn toàn:** tài nguyên riêng vẫn có thể dùng chung host, storage, network, identity hoặc control plane.
- **Chỉ tách bằng tên hoặc prefix:** định danh tenant không thay thế authorization và kiểm tra ở lớp dữ liệu.
- **Không có quota:** một tenant có thể gây noisy neighbor hoặc cạn năng lực chung.
- **Không kiểm thử restore theo tenant:** backup toàn hệ thống không chứng minh có thể khôi phục riêng một tenant.
- **Gộp SLO toàn nền tảng với SLO từng tenant:** số liệu tổng thể có thể che giấu trải nghiệm kém của một ứng dụng.
- **Không công bố chi phí và giới hạn:** người dùng chọn tier mà không hiểu quota, retention hoặc chi phí phát sinh.
- **Không có lộ trình migration:** khi nhu cầu thay đổi, ứng dụng phải tự di chuyển hoặc tạo ngoại lệ ngoài quy trình.
- **Cấp dedicated nhưng không có owner:** instance riêng vẫn cần người chịu trách nhiệm cấu hình, sử dụng và vòng đời.

## 17. Mẫu đánh giá mô hình tài nguyên

Trước khi thêm một offering vào service catalog, nhóm nền tảng có thể dùng mẫu sau:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Workload và owner | Ứng dụng nào dùng dịch vụ, ai chịu trách nhiệm? |
| Phân loại dữ liệu | Dữ liệu có yêu cầu cô lập, vị trí hoặc retention riêng không? |
| Mô hình tenancy | Pool, silo hay bridge; lớp nào dùng chung và lớp nào tách riêng? |
| Cô lập | Identity, data, network, compute và control plane được bảo vệ ra sao? |
| Hiệu năng | Quota, throughput, latency và noisy neighbor được kiểm soát thế nào? |
| Độ tin cậy | SLO, failure domain, backup, restore và RTO/RPO là gì? |
| Tùy biến | Phiên bản, extension, cấu hình và maintenance window có giới hạn nào? |
| Chi phí | Giá cơ sở, usage, chi phí vận hành và cách phân bổ được công bố ra sao? |
| Quan sát | Có metrics theo tenant, cảnh báo và runbook không? |
| Vòng đời | Cấp phát, nâng cấp, migration, scale và deprovision diễn ra thế nào? |
| Ngoại lệ | Điều kiện chọn dedicated hoặc vượt quota cần approval nào? |
| Tài liệu | Endpoint, quota, credential flow, backup và hỗ trợ được mô tả ở đâu? |

Phân biệt tài nguyên dành riêng với dịch vụ dùng chung giúp IDP cung cấp lựa chọn phù hợp cho từng ứng dụng. Khi mô hình tenancy, ranh giới cô lập, quota, SLO, chi phí và vòng đời được công bố rõ, nhóm phát triển có thể tự chọn dịch vụ theo nhu cầu còn nhóm nền tảng duy trì được hiệu quả sử dụng tài nguyên và kiểm soát rủi ro trên toàn hệ thống.
