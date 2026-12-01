# Đối chiếu môi trường kiểm thử với các đặc điểm quan trọng của sản xuất

Môi trường kiểm thử cần đủ giống production ở những đặc điểm có thể làm thay đổi hành vi, hiệu năng, bảo mật và khả năng vận hành của dịch vụ. Nếu staging dùng phiên bản cơ sở dữ liệu khác, cấu hình mạng đơn giản hơn, dữ liệu nhỏ hơn nhiều hoặc không có các phụ thuộc thực tế, một bộ kiểm thử xanh vẫn có thể bỏ sót lỗi chỉ xuất hiện sau khi phát hành.

Đối chiếu môi trường (environment comparison) là việc xác định những đặc điểm quan trọng của production, so sánh chúng với môi trường kiểm thử, đánh giá sai khác và chứng minh các sai khác đó không làm mất giá trị của bằng chứng kiểm thử. Mục tiêu là tạo môi trường đại diện cho các rủi ro cần kiểm tra, đồng thời giữ việc kiểm thử an toàn, có thể lặp lại và phù hợp chi phí.

Trong Operational Readiness, kết quả đối chiếu là đầu vào cho quyết định Go/No-Go. Người đánh giá cần biết phiên bản phần mềm nào đã được thử, trên cấu hình nào, với dữ liệu và tải ra sao, phụ thuộc nào là thật hay mô phỏng, và phần nào vẫn phải xác minh bằng canary hoặc theo dõi production. Với module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, nhóm cần xây dựng được cách so sánh có cấu trúc và quản lý mọi sai khác có ảnh hưởng đến readiness.

## Vì sao môi trường kiểm thử cần đại diện cho production?

Mỗi môi trường có mục đích khác nhau. Development giúp lập trình viên phản hồi nhanh; môi trường tích hợp kiểm tra tương tác giữa thành phần; test hoặc QA kiểm tra chức năng và hồi quy; staging hoặc pre-production hỗ trợ xác minh release candidate trong điều kiện gần production; production phục vụ người dùng thật và chịu tải, dữ liệu, phụ thuộc cùng các sự kiện thực tế.

Tên gọi và số lượng môi trường khác nhau giữa các tổ chức. Điều quan trọng là nhóm hiểu mục tiêu của từng môi trường và không dùng kết quả của một môi trường để khẳng định những điều môi trường đó không thể chứng minh.

| Môi trường | Mục đích chính | Loại bằng chứng phù hợp | Giới hạn thường gặp |
|---|---|---|---|
| Development | Phản hồi nhanh trong quá trình xây dựng | Kiểm thử đơn vị, kiểm tra thành phần, thử cấu hình cục bộ | Ít phụ thuộc thật, dữ liệu nhỏ, không đại diện năng lực production |
| Integration / QA | Kiểm tra giao tiếp và hành vi giữa các thành phần | Kiểm thử tích hợp, hợp đồng API, luồng nghiệp vụ, hồi quy | Topology và dữ liệu có thể đơn giản hơn production |
| Staging / Pre-production | Xác minh release candidate và quy trình phát hành trong điều kiện đại diện | Kiểm thử đầu cuối, tải, bảo mật, migration, backup/restore, failover, quan sát | Vẫn có thể khác production về quy mô, dữ liệu, tải và phụ thuộc |
| Production | Xác nhận hành vi thực tế và duy trì chất lượng dịch vụ | Canary, synthetic monitoring, telemetry, SLI/SLO, sự cố và phản hồi người dùng | Thử nghiệm phải được kiểm soát để tránh gây ảnh hưởng người dùng hoặc dữ liệu |

Một staging được gọi là “giống production” chưa đủ. Nhóm phải xác định giống ở điểm nào và có bằng chứng gì. Ví dụ, staging có thể dùng cùng phiên bản runtime, database engine và cấu hình TLS nhưng ít node hơn. Sai khác về số node có thể chấp nhận cho kiểm thử chức năng, nhưng không đủ để chứng minh năng lực hoặc khả năng chịu lỗi ở quy mô production.

## Xác định những đặc điểm production cần đối chiếu

Không phải mọi thông số đều cần giống hệt. Hãy chọn đặc điểm có khả năng làm thay đổi kết quả kiểm thử hoặc cách vận hành, dựa trên kiến trúc, mức độ quan trọng, dữ liệu, lưu lượng và các sự cố đã xảy ra. Bảng sau là danh mục gợi ý.

| Nhóm đặc điểm | Nội dung cần so sánh | Rủi ro khi sai khác |
|---|---|---|
| Phần mềm và runtime | Phiên bản ứng dụng, thư viện, runtime, hệ điều hành, kiến trúc CPU, image/container base, agent và sidecar | Khác hành vi thư viện, lỗi tương thích, khác cách quản lý tài nguyên hoặc bảo mật |
| Compute và topology | Loại instance, CPU/RAM, số replica, node pool, scheduler, autoscaling, zone và failure domain | Kiểm thử không tái hiện được giới hạn tài nguyên, phân phối tải hoặc lỗi theo vùng |
| Mạng và DNS | VPC/VNet, subnet, route, firewall, proxy, ingress/egress, DNS, TLS, service mesh và giới hạn kết nối | Timeout, lỗi phân giải tên, handshake, MTU hoặc định tuyến chỉ xuất hiện ở production |
| Danh tính và quyền | IAM, service account, role, policy, workload identity, secret store, chứng thư và cơ chế luân chuyển | Quyền thiếu hoặc thừa, lỗi xác thực, bí mật không được cấp đúng cách |
| Dữ liệu và lưu trữ | Database engine/version, schema, index, storage class, IOPS, dung lượng, mã hóa, backup và retention | Migration lỗi, truy vấn chậm, thiếu dung lượng hoặc không thể khôi phục |
| Middleware và phụ thuộc | Cache, message broker, search, object storage, API nội bộ và nhà cung cấp bên ngoài | Khác quota, semantics, độ trễ, retry, ordering hoặc chế độ lỗi |
| Cấu hình ứng dụng | Environment variables, feature flags, timeout, retry, connection pool, cache policy, concurrency và giới hạn request | Hành vi chạy khác, quá tải phụ thuộc, lỗi cấu hình hoặc mở tính năng ngoài dự kiến |
| Năng lực và lưu lượng | Số người dùng, request rate, burst, kích thước payload, phân bố endpoint, concurrency và tăng trưởng dữ liệu | Kết quả tải không đại diện, không phát hiện điểm nghẽn hoặc saturation |
| Khả năng sẵn sàng | Số vùng, replica, quorum, failover, health check, circuit breaker và quy trình phục hồi | Không phát hiện lỗi đơn điểm, thời gian phục hồi hoặc lỗi lan truyền |
| Quan sát và vận hành | Log, metric, trace, dashboard, alert rules, routing, on-call, runbook và audit trail | Không phát hiện hoặc không xử lý được sự cố trong production |
| Bảo mật và tuân thủ | Network policy, encryption, scanning, admission policy, data classification, retention và audit | Bằng chứng kiểm thử không bao phủ kiểm soát production |
| Phát hành và thay đổi | CI/CD, artifact, deployment strategy, migration, rollback, approvals và change windows | Release candidate được thử khác artifact hoặc quy trình thực tế |
| Thời gian và khu vực | Time zone, locale, clock synchronization, certificate expiry, lịch chạy và vị trí triển khai | Lỗi ngày giờ, lịch, token, chứng thư hoặc độ trễ liên vùng |

### 1. Phiên bản phần mềm và artifact

Môi trường kiểm thử nên chạy đúng artifact dự kiến phát hành hoặc artifact được tạo từ cùng commit, dependency lock và quy trình build. Nếu staging và production dùng hai image được build riêng, dù cùng mã nguồn, chúng vẫn có thể khác thư viện, biến build hoặc base image.

Ghi nhận tối thiểu commit hoặc release identifier, image digest, phiên bản runtime, thư viện quan trọng, migration bundle và cấu hình triển khai. Với container, đối chiếu image digest thay vì chỉ so sánh tag có thể bị ghi đè. Nếu production dùng nền tảng CPU hoặc kiến trúc khác, cần kiểm tra binary, native dependency và hiệu năng có liên quan.

### 2. Compute, topology và failure domain

So sánh loại tài nguyên, giới hạn CPU/RAM, request/limit, số replica, node pool, autoscaling, zone và cách phân phối workload. Một staging chỉ có một replica không thể chứng minh hành vi khi production có nhiều replica, leader election, session affinity hoặc xử lý đồng thời.

Với dịch vụ cần khả năng chịu lỗi, kiểm tra topology có thể tái hiện các failure domain quan trọng: mất một node, mất một zone, pod bị restart, autoscaler không mở rộng kịp hoặc scheduler không thể đặt workload. Nếu staging nhỏ hơn, cần mô tả phần nào đã được kiểm thử bằng mô phỏng, phần nào cần kiểm chứng ở production theo phạm vi an toàn.

### 3. Mạng, DNS và bảo mật kết nối

Mạng là nguồn sai khác phổ biến vì môi trường kiểm thử thường có ít firewall rule, ít hop hoặc không đi qua proxy và service mesh như production. Đối chiếu subnet, route, ingress/egress, NAT, DNS resolver, TLS version, certificate chain, mTLS, proxy timeout, network policy và giới hạn kết nối.

Kiểm tra cả đường đi từ client đến dịch vụ và từ dịch vụ đến dependency. Một API có thể truy cập được từ staging nhưng production bị chặn egress; DNS cache hoặc TTL khác nhau cũng có thể làm thời gian chuyển đổi endpoint khác. Không dùng cách mở quyền mạng rộng để làm kiểm thử xanh; mọi ngoại lệ cần được ghi nhận và xử lý đúng chính sách bảo mật.

### 4. Danh tính, quyền và bí mật

Production thường sử dụng service identity, workload identity, role và secret store có kiểm soát chặt hơn môi trường test. Đối chiếu cách ứng dụng nhận danh tính, quyền truy cập database, queue, object storage, KMS, API và cách cấp, luân chuyển, thu hồi secret hoặc certificate.

Không sao chép credential production sang môi trường kiểm thử. Dùng danh tính riêng có quyền tối thiểu, dữ liệu giả lập hoặc tài khoản test và cơ chế cấp bí mật tương đương về hành vi. Nếu production có chính sách admission, image signing, secret rotation hoặc kiểm tra chứng thư tự động, staging cần có cách kiểm tra các cơ chế đó trước phát hành.

### 5. Dữ liệu và lưu trữ

Đối chiếu database engine và phiên bản, schema, index, collation, isolation level, extension, connection limit, storage class, IOPS, mã hóa, backup, retention và cơ chế replication. Một database test nhỏ có thể khiến truy vấn thiếu index vẫn chạy nhanh; dữ liệu production có phân bố và mức skew khác có thể làm kế hoạch truy vấn thay đổi.

Khi cần dữ liệu đại diện, ưu tiên dữ liệu tổng hợp hoặc dữ liệu đã được ẩn danh theo chính sách. Việc ẩn danh cần bảo toàn các đặc tính cần kiểm thử như quan hệ khóa, phân bố giá trị, kích thước bản ghi và skew, nhưng không được để lộ thông tin nhận diện hoặc bí mật. Không mặc định dữ liệu production có thể được sao chép sang staging. Quyền truy cập, mã hóa, retention và xóa dữ liệu kiểm thử phải được quản lý.

Kiểm tra migration trên bản sao dữ liệu đại diện về cấu trúc và quy mô. Đo thời gian migration, khóa bảng, dung lượng phát sinh, tính tương thích ngược và cách ứng dụng cũ/mới cùng hoạt động trong giai đoạn rollout. Nếu staging không đủ dung lượng hoặc dữ liệu, ghi rõ giới hạn của bằng chứng.

### 6. Middleware và dịch vụ phụ thuộc

Liệt kê các phụ thuộc quan trọng như cache, message broker, search engine, object storage, identity provider, payment gateway hoặc API bên ngoài. So sánh phiên bản, cấu hình, quota, timeout, retry, ordering, retention, delivery semantics và cơ chế xác thực.

Có thể dùng sandbox hoặc stub cho một số phụ thuộc trong kiểm thử chức năng. Tuy nhiên, stub không chứng minh quota, độ trễ, lỗi mạng, giới hạn rate hoặc semantics của nhà cung cấp thật. Với phụ thuộc trọng yếu, cần có kiểm thử hợp đồng, sandbox chính thức hoặc thử nghiệm production có kiểm soát theo chính sách. Ghi rõ phụ thuộc nào là thật, mô phỏng và chưa được xác minh.

### 7. Cấu hình, feature flag và giới hạn

So sánh cấu hình hiệu lực sau khi mọi nguồn cấu hình được hợp nhất: manifest, Helm values, environment variables, ConfigMap, secret reference, feature flags và cấu hình do control plane cung cấp. Kiểm tra timeout, retry, backoff, connection pool, thread pool, concurrency, payload size, rate limit, cache TTL và các giới hạn ứng dụng.

Các giá trị có thể khác giữa staging và production vì nhu cầu quy mô, nhưng khác biệt phải có lý do và được kiểm soát. Feature flag cần có giá trị mặc định, chủ sở hữu, phạm vi người dùng, ngày xem xét và kế hoạch tắt. Một flag bật trong staging nhưng tắt trong production có thể khiến kiểm thử không bao phủ code path sắp chạy; ngược lại, bật nhầm flag production có thể mở hành vi chưa được phê duyệt.

### 8. Quan sát và quy trình vận hành

Đối chiếu cách thu thập log, metric, trace, correlation ID, dashboard, alert rule, notification routing và audit log. Staging cần tạo được tín hiệu tương tự production để kiểm tra instrumentation và cảnh báo, nhưng có thể định tuyến đến kênh thử nghiệm để tránh đánh thức ca trực thật.

Kiểm tra người vận hành có thể tìm thấy dashboard, biết alert nào tương ứng với runbook và có quyền thực hiện các bước được mô tả hay không. Nếu production dùng agent hoặc collector khác, hãy xác minh phiên bản, cấu hình và giới hạn dữ liệu. Một hệ thống chỉ có log nhưng thiếu metric về saturation hoặc thiếu trace qua dependency có thể khó chẩn đoán dù kiểm thử chức năng đạt.

## Cách đánh giá mức độ tương đồng cần thiết

Không cần nhân bản toàn bộ production cho mọi môi trường. Việc cố tạo một bản sao 1:1 có thể tốn kém, khó bảo trì và làm lộ dữ liệu. Thay vào đó, đánh giá mức độ tương đồng theo rủi ro và loại kiểm thử.

| Mức tương đồng | Đặc điểm | Kiểm thử phù hợp | Điều không thể kết luận chỉ từ mức này |
|---|---|---|---|
| Chức năng tương đương | Cùng hợp đồng API, logic chính và phiên bản ứng dụng; dependency có thể được mô phỏng | Unit, component, contract và phần lớn kiểm thử chức năng | Không chứng minh năng lực, HA, bảo mật mạng production hoặc hành vi quota thật |
| Cấu hình đại diện | Runtime, phiên bản middleware, cấu hình bảo mật và các giới hạn quan trọng tương đương | Integration, end-to-end, migration và một số kiểm thử bảo mật | Không tự chứng minh hiệu năng hoặc khả năng chịu lỗi ở quy mô production |
| Topology và tải đại diện | Số node/replica, failure domain, tài nguyên, dữ liệu và tải gần với production trong phạm vi cần kiểm tra | Load, stress, soak, failover và recovery | Không đảm bảo mọi biến động lưu lượng hoặc sự cố thực tế đều đã được bao phủ |
| Production-like có kiểm soát | Artifact, nền tảng, cấu hình và quy trình triển khai gần như production; dependency thật hoặc sandbox chính thức khi cần | Release rehearsal, kiểm thử vận hành, backup/restore, rollout và rollback | Vẫn cần quan sát production vì lưu lượng và dữ liệu thật luôn có khác biệt |

Chọn mức tương đồng dựa trên câu hỏi kiểm thử. Kiểm thử giao diện không cần cùng số lượng node production. Kiểm thử autoscaling cần giới hạn và tín hiệu scaling đại diện. Kiểm thử restore cần cùng cơ chế backup, quyền và loại dữ liệu. Kiểm thử failover cần topology có failure domain tương ứng. Không dùng một nhãn “staging parity: high” để thay cho phân tích từng đặc điểm.

## Quy trình đối chiếu môi trường

```mermaid
flowchart TD
    A[Xác định release candidate và mục tiêu kiểm thử] --> B[Lập hồ sơ đặc điểm production]
    B --> C[Thu thập cấu hình và bằng chứng môi trường test]
    C --> D[So sánh theo từng nhóm đặc điểm]
    D --> E[Phân loại sai khác theo rủi ro]
    E --> F{Sai khác có ảnh hưởng bằng chứng?}
    F -- Không --> G[Ghi lý do và chấp nhận sai khác]
    F -- Có --> H[Đồng bộ, mô phỏng hoặc bổ sung kiểm thử]
    H --> I[Chạy lại kiểm thử và lưu kết quả]
    G --> J[Đánh giá readiness và điều kiện phát hành]
    I --> J
```

### Bước 1: Xác định release candidate và mục tiêu kiểm thử

Ghi phiên bản hoặc artifact, commit, cấu hình triển khai và phạm vi thay đổi. Xác định câu hỏi cần trả lời: chức năng, tương thích, năng lực, bảo mật, khả năng chịu lỗi, khôi phục hay quy trình phát hành. Cùng một môi trường có thể đủ cho kiểm thử chức năng nhưng chưa đủ cho kiểm thử năng lực.

### Bước 2: Lập hồ sơ đặc điểm production

Thu thập cấu hình production từ nguồn có thẩm quyền như Infrastructure as Code, deployment manifest, cloud inventory, platform policy, cấu hình runtime, tài liệu mạng và hệ thống quan sát. Ghi phiên bản và thời điểm lấy dữ liệu. Phân biệt cấu hình mong muốn với cấu hình thực tế đang chạy; drift có thể khiến hai nguồn khác nhau.

Không cần đưa bí mật hoặc dữ liệu nhạy cảm vào bảng so sánh. Ghi tham chiếu an toàn đến secret store hoặc policy, cùng loại quyền và cơ chế cấp phát cần xác minh.

### Bước 3: Thu thập cấu hình môi trường kiểm thử

Lấy thông tin từ chính môi trường đang chạy release candidate. Ghi artifact digest, runtime, tài nguyên, topology, dependency, cấu hình mạng, quyền, dữ liệu, telemetry và feature flags. Dùng cùng một thời điểm hoặc khoảng thời gian gần nhau khi so sánh vì cấu hình có thể thay đổi liên tục.

### Bước 4: So sánh và phân loại sai khác

Với mỗi đặc điểm, ghi giá trị production, giá trị test, mức độ tương đồng, lý do sai khác, rủi ro, kiểm thử bị ảnh hưởng và cách bù đắp. Phân biệt sai khác đã được thiết kế có chủ đích với drift ngoài dự kiến. Sai khác không có chủ sở hữu hoặc không rõ nguồn gốc cần được điều tra.

### Bước 5: Xử lý sai khác quan trọng

Có bốn cách xử lý thường dùng:

- Đồng bộ cấu hình hoặc thành phần test với production khi sai khác không có lý do hợp lệ.
- Mô phỏng có kiểm soát một phụ thuộc hoặc lỗi không thể tái tạo trực tiếp, đồng thời ghi rõ giới hạn của mô phỏng.
- Bổ sung kiểm thử khác, chẳng hạn contract test, load test, chaos/fault injection hoặc kiểm thử trên một canary production an toàn.
- Chấp nhận sai khác có điều kiện khi rủi ro được hiểu, có người phê duyệt, biện pháp bù đắp và phạm vi phát hành cụ thể.

Không nên “sửa” môi trường test bằng cách mở quyền hoặc giảm kiểm soát bảo mật nếu production không có cấu hình đó. Nếu cần một ngoại lệ để kiểm thử, phải cô lập phạm vi và không để ngoại lệ trở thành cấu hình release.

### Bước 6: Chạy lại kiểm thử và lưu bằng chứng

Sau khi đồng bộ hoặc bổ sung kiểm thử, chạy lại các trường hợp chịu ảnh hưởng. Lưu kết quả, môi trường, artifact, cấu hình, dữ liệu, tải, thời điểm, người thực hiện và giới hạn. Nếu chỉ chạy lại một phần, ghi rõ phần nào chưa được xác minh.

### Bước 7: Đưa kết quả vào quyết định readiness

Tổng hợp các sai khác còn mở, tác động đến tiêu chí ORR, rủi ro được chấp nhận và điều kiện trước/sau phát hành. Nếu một sai khác làm mất giá trị của kiểm thử thiết yếu, cần bổ sung bằng chứng hoặc hoãn phát hành theo chính sách. Với sai khác có thể quản lý, ghi điều kiện rollout, ngưỡng dừng, người theo dõi và thời điểm đánh giá lại.

## Ma trận sai khác và đánh giá rủi ro

Một ma trận giúp người đánh giá nhìn thấy rõ điều gì khác nhau và quyết định nào còn cần thiết. Mẫu dưới đây dùng các giá trị giả định để minh họa.

| Đặc điểm | Production | Test / staging | Mức độ ảnh hưởng | Bằng chứng hoặc biện pháp bù đắp | Trạng thái |
|---|---|---|---|---|---|
| Runtime | Java 21, image digest theo release | Java 21, cùng image digest | Thấp | Kiểm tra artifact digest và startup | Đạt |
| Database | PostgreSQL phiên bản production, dữ liệu lớn | Cùng major version, dữ liệu tổng hợp nhỏ | Trung bình/cao với hiệu năng | Migration test, query plan và load test với tập dữ liệu đại diện | Cần xác minh năng lực |
| Topology | Nhiều replica trên nhiều zone | Ít replica, một zone | Cao với HA/failover | Diễn tập failover ở môi trường topology đại diện hoặc canary có kiểm soát | Chưa đủ bằng chứng HA |
| Egress | Firewall và proxy production | Egress được giới hạn khác | Cao với dependency | Kiểm tra route, DNS, TLS và policy qua môi trường production-like | Đang xử lý |
| Identity | Workload identity và quyền tối thiểu | Service account test riêng | Trung bình | Kiểm thử quyền tương đương, không sao chép credential | Đạt có điều kiện |
| Alert routing | Kênh trực production | Kênh thử nghiệm | Thấp nếu logic tương đương | Gửi alert thử và xác nhận payload, receiver, runbook | Đạt |

Các mức “thấp”, “trung bình”, “cao” phải được xác định theo ma trận rủi ro của tổ chức. Không nên kết luận sai khác là chấp nhận được chỉ vì test pass; cần xem sai khác có làm mất tính đại diện của kiểm thử hay không.

## Các phương pháp kiểm chứng tính đại diện

### Infrastructure as Code và kiểm tra drift

Khai báo hạ tầng bằng code giúp so sánh các tham số có thể quản lý phiên bản, review thay đổi và tái tạo môi trường. Có thể dùng chung module hoặc template với biến theo môi trường để giữ cấu trúc nhất quán. Trước phát hành, chạy kiểm tra drift giữa cấu hình mong muốn và cấu hình thực tế, sau đó phân tích những khác biệt liên quan.

Không nên ép mọi môi trường dùng cùng một giá trị. Ví dụ, số replica hoặc kích thước node có thể khác vì chi phí; điều cần giữ là giới hạn và hành vi liên quan được kiểm chứng. Các ngoại lệ nên được thể hiện trong cấu hình có quản lý, có lý do và người phê duyệt.

### Contract test và dependency sandbox

Contract test xác minh giao diện, schema, mã lỗi và hành vi giao tiếp giữa các thành phần. Sandbox của nhà cung cấp có thể kiểm tra tích hợp mà không tác động giao dịch thật. Tuy nhiên, contract test không thay thế kiểm tra quota, hiệu năng, độ sẵn sàng hoặc hành vi lỗi của hệ thống bên ngoài. Hồ sơ readiness cần nêu rõ điều gì đã được kiểm tra và điều gì vẫn phụ thuộc cam kết của nhà cung cấp.

### Load, stress và soak test

Tạo tải có phân bố gần với production về endpoint, payload, concurrency, burst và thời lượng. Load test kiểm tra tải dự kiến; stress test tìm giới hạn; soak test phát hiện suy giảm theo thời gian như memory leak, tích tụ queue hoặc connection leak. So sánh latency percentile, error rate, throughput, CPU, memory, disk, connection pool và saturation.

Nếu staging có ít tài nguyên hơn, không thể suy ra tuyến tính rằng tăng gấp đôi node sẽ tăng gấp đôi throughput. Cần hiểu điểm nghẽn, cơ chế chia tải, dependency và chi phí phối hợp. Khi không thể tái tạo toàn bộ quy mô production, ghi giới hạn và dùng canary hoặc telemetry sau phát hành để xác minh phần còn lại.

### Fault injection và diễn tập phục hồi

Tạo lỗi có kiểm soát như dừng một instance, làm chậm dependency, mất kết nối, từ chối DNS hoặc đầy disk để kiểm tra timeout, retry, circuit breaker, alert và recovery. Thử backup/restore bằng đúng cơ chế, quyền và loại dữ liệu dự kiến. Thử failover trên topology đại diện và đo thời gian phục hồi.

Các thử nghiệm gây ảnh hưởng phải có phạm vi, người giám sát, điều kiện dừng và môi trường được phê duyệt. Không tự ý gây lỗi trên production. Nếu cần xác minh một hành vi chỉ có thể thấy ở production, dùng canary nhỏ, synthetic request hoặc diễn tập được phê duyệt với cơ chế bảo vệ.

### Security validation

Đối chiếu image scanning, dependency scanning, secret scanning, policy-as-code, IAM, network policy, TLS, encryption, audit và các kiểm soát runtime. Kiểm tra cả cách cấu hình được áp dụng, không chỉ sự hiện diện của công cụ. Một môi trường staging dùng tài khoản quản trị rộng có thể che giấu lỗi phân quyền production.

Không sử dụng dữ liệu nhạy cảm hoặc bí mật production trong kiểm thử nếu không có căn cứ và kiểm soát được phê duyệt. Ghi rõ nguồn dữ liệu, cách ẩn danh, quyền truy cập, thời hạn lưu và quy trình xóa.

## Kiểm soát sai khác giữa môi trường

Sai khác không nhất thiết là lỗi; sai khác không được nhận diện và không có người chịu trách nhiệm mới là rủi ro. Mỗi sai khác cần được phân loại và quản lý trong hồ sơ môi trường hoặc release evidence.

Một sai khác có thể thuộc một trong các nhóm:

- **Có chủ đích và đã được chứng minh:** khác biệt về quy mô hoặc dữ liệu có lý do, và có bằng chứng bù đắp cho mục tiêu kiểm thử.
- **Có chủ đích nhưng chưa đủ bằng chứng:** khác biệt được biết trước nhưng ảnh hưởng đến một kiểm thử quan trọng chưa được xác minh.
- **Ngoài dự kiến (drift):** cấu hình thực tế khác cấu hình đã phê duyệt hoặc khác hồ sơ môi trường.
- **Chưa rõ nguồn gốc:** không biết ai tạo ra hoặc vì sao khác biệt tồn tại; cần điều tra trước khi chấp nhận.

Với mỗi mục, ghi owner, rủi ro, kiểm thử bị ảnh hưởng, biện pháp bù đắp, thời hạn và điều kiện đóng. Sai khác liên quan đến bảo mật, dữ liệu, quyền truy cập, phục hồi hoặc khả năng phát hiện sự cố cần được xem xét nghiêm ngặt hơn.

## Ví dụ: đối chiếu staging với production trước khi phát hành API

Một nhóm chuẩn bị phát hành phiên bản mới của API xử lý giao dịch. Production chạy nhiều replica trên nhiều zone, kết nối đến database dùng managed service và gửi một số tác vụ qua message broker. Staging dùng cùng image và phiên bản database nhưng ít replica, dữ liệu tổng hợp nhỏ và broker sandbox.

Nhóm xác định mục tiêu kiểm thử là xác minh chức năng, migration, khả năng chịu tải, hành vi khi broker chậm và quy trình rollback. Họ lập ma trận so sánh và nhận thấy ba sai khác quan trọng:

1. **Quy mô database:** staging có ít dữ liệu hơn nhiều. Nhóm tạo dữ liệu tổng hợp có phân bố và kích thước đại diện, chạy migration và đo query plan, thời gian khóa cùng thời gian thực thi.
2. **Topology nhiều zone:** staging chỉ có một zone. Nhóm không coi kết quả kiểm thử chức năng là bằng chứng HA; họ tổ chức một diễn tập failover ở môi trường có topology phù hợp hoặc kiểm thử canary theo quy trình được phê duyệt.
3. **Message broker sandbox:** sandbox không đại diện quota và độ trễ của broker production. Nhóm chạy contract test, mô phỏng timeout và retry, xác nhận queue limit, alert và hành vi khi dependency chậm; quota thực tế được xác nhận từ cấu hình và thông tin nhà cung cấp.

Sau kiểm thử, nhóm lưu artifact digest, phiên bản database, dữ liệu tạo, kết quả migration, biểu đồ tải, kết quả fault injection và danh sách sai khác còn lại. ORR xem xét liệu bằng chứng đã đủ cho phạm vi rollout dự kiến hay cần giới hạn rollout và tăng giám sát. Nếu chưa có bằng chứng về failover, nhóm không được tuyên bố đã xác minh khả năng chịu lỗi nhiều zone chỉ dựa trên staging một zone.

Trong rollout, nhóm theo dõi SLI, độ trễ, lỗi broker, queue depth và saturation. Nếu các chỉ số vượt guardrail, release manager dừng mở rộng hoặc rollback theo kế hoạch. Sau khi ổn định, kết quả production được dùng để cập nhật hồ sơ môi trường và cải thiện lần đối chiếu tiếp theo.

## Mẫu hồ sơ đối chiếu môi trường

Mẫu YAML sau minh họa cách lưu các đặc điểm và sai khác. Tổ chức có thể điều chỉnh schema cho công cụ quản lý cấu hình hiện có.

```yaml
service: example-api
release:
  version: "2026.12.0"
  artifact_digest: "sha256:replace-with-real-digest"
comparison:
  production_snapshot: "YYYY-MM-DDTHH:MM:SSZ"
  test_snapshot: "YYYY-MM-DDTHH:MM:SSZ"
  characteristics:
    - name: "runtime"
      production: "Java 21"
      test: "Java 21"
      difference: false
      evidence: "link-to-runtime-inventory"
    - name: "database-data-volume"
      production: "production-scale"
      test: "representative-synthetic-data"
      difference: true
      risk: "query plan and migration duration may differ"
      mitigation: "run representative load and migration test"
      owner: "database-owner"
      status: "verified-with-limits"
release_decision:
  result: "conditional"
  conditions:
    - "Use staged rollout"
    - "Monitor database latency and queue depth"
    - "Stop rollout when approved guardrails are exceeded"
```

Các giá trị `replace-with-real-digest`, ngày tháng, liên kết và owner là chỗ thay thế minh họa. Hồ sơ thật phải trỏ đến bằng chứng có thể truy cập và dùng định danh release thực tế.

## Checklist dùng trong Operational Readiness Review

Trước khi kết luận môi trường kiểm thử đủ đại diện, người đánh giá có thể kiểm tra:

- [ ] Release candidate, commit và artifact digest đã được xác định rõ.
- [ ] Runtime, thư viện, image và phiên bản middleware quan trọng đã được đối chiếu.
- [ ] Topology, tài nguyên, autoscaling và failure domain phù hợp với mục tiêu kiểm thử.
- [ ] Network, DNS, TLS, ingress/egress và policy đã được so sánh.
- [ ] Danh tính, quyền, secret và certificate được kiểm tra bằng cơ chế tương đương, không chia sẻ credential production.
- [ ] Database, schema, dữ liệu đại diện, storage, migration và backup/restore đã được đánh giá.
- [ ] Phụ thuộc thật, sandbox, stub và mô phỏng được phân biệt rõ; quota và giới hạn quan trọng có bằng chứng.
- [ ] Cấu hình ứng dụng, feature flag, timeout, retry, pool và rate limit đã được kiểm tra.
- [ ] Tải, concurrency, burst, thời lượng và dữ liệu kiểm thử có tính đại diện cho câu hỏi cần trả lời.
- [ ] Log, metric, trace, dashboard, alert routing và runbook được xác minh.
- [ ] Sai khác có ảnh hưởng được ghi nhận với owner, rủi ro, biện pháp bù đắp và hạn xử lý.
- [ ] Các phần không thể chứng minh ở staging có kế hoạch xác minh production an toàn, chẳng hạn canary hoặc synthetic monitoring.
- [ ] Quyết định readiness nêu rõ phạm vi, giới hạn, điều kiện dừng và người chấp nhận rủi ro còn lại.

Checklist là điểm bắt đầu cho thảo luận. Một mục được đánh dấu hoàn thành cần có bằng chứng tương ứng; mục không áp dụng phải có lý do. Nếu một sai khác làm mất giá trị của kiểm thử trọng yếu, không nên đánh dấu đạt chỉ vì các mục khác đã hoàn thành.

## Những sai lầm thường gặp

- **Cho rằng staging giống production chỉ vì cùng mã nguồn:** artifact, runtime, cấu hình và phụ thuộc vẫn có thể khác. Đối chiếu image digest, dependency và cấu hình hiệu lực.
- **Chỉ so sánh CPU và RAM:** bỏ qua mạng, IAM, dữ liệu, middleware, quota, topology và quy trình vận hành. Dùng danh mục theo rủi ro của dịch vụ.
- **Dùng dữ liệu quá nhỏ hoặc không đại diện:** bỏ sót vấn đề truy vấn, migration, dung lượng và phân bố dữ liệu. Tạo dữ liệu tổng hợp phù hợp, tuân thủ chính sách dữ liệu.
- **Dùng stub cho mọi dependency:** kiểm thử không phát hiện giới hạn, độ trễ, quota và semantics của hệ thống thật. Bổ sung contract test, sandbox hoặc kiểm chứng có kiểm soát.
- **Bỏ qua drift:** cấu hình thực tế có thể khác IaC hoặc hồ sơ đã duyệt. Kiểm tra drift và quản lý sai khác có chủ sở hữu.
- **Cố đồng nhất mọi giá trị:** làm môi trường đắt đỏ hoặc khó bảo trì mà không tăng giá trị kiểm thử. Giữ tương đồng ở đặc điểm quan trọng và ghi rõ ngoại lệ.
- **Chấp nhận sai khác không có bằng chứng bù đắp:** người duyệt không biết giới hạn của kết quả test. Liên kết sai khác với rủi ro, kiểm thử thay thế và quyết định phát hành.
- **Đưa bí mật hoặc dữ liệu thật sang staging tùy tiện:** tăng rủi ro lộ dữ liệu và quyền truy cập. Dùng credential riêng, dữ liệu tổng hợp/ẩn danh và kiểm soát tương đương.
- **Dùng staging để khẳng định mọi hành vi production:** môi trường thử nghiệm không thể tái tạo hoàn toàn lưu lượng và sự kiện thật. Kết hợp bằng chứng tiền production với canary và quan sát production.

Đối chiếu môi trường có ý nghĩa khi nhóm hiểu sai khác nào ảnh hưởng đến loại kiểm thử nào, có bằng chứng để xử lý hoặc bù đắp và biết giới hạn còn lại trước khi phát hành. Cách làm này giúp ORR đưa ra quyết định dựa trên điều kiện thực tế, đồng thời giúp nhóm vận hành tiếp nhận dịch vụ với thông tin rõ ràng về phạm vi đã được xác minh.
