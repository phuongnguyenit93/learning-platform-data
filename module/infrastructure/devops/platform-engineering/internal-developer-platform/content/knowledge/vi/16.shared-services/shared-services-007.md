# Xử lý thay đổi phiên bản và khả năng tương thích với ứng dụng

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Các ứng dụng thường dùng chung những dịch vụ phụ trợ như database, cache, message broker, object storage, identity, DNS, ingress, secret manager, artifact registry và nền tảng quan sát. Khi một dịch vụ phụ trợ thay đổi phiên bản, giao thức hoặc cấu hình, nhiều ứng dụng có thể bị ảnh hưởng cùng lúc.

Nhóm Platform Engineering cần quản lý thay đổi theo vòng đời có thể dự đoán: biết consumer nào đang phụ thuộc, xác định thay đổi có tương thích hay không, thử nghiệm với ứng dụng đại diện, triển khai theo từng giai đoạn và có phương án xử lý khi kết quả không đạt. Một phiên bản mới không tự động đồng nghĩa tốt hơn cho mọi ứng dụng. Mục tiêu là giữ dịch vụ phụ trợ được cập nhật và an toàn trong khi ứng dụng có đủ thời gian, thông tin và công cụ để thích nghi.

## 1. Vì sao thay đổi phiên bản của shared service có phạm vi ảnh hưởng lớn?

Shared service được nhiều ứng dụng hoặc team sử dụng. Một thay đổi tại lớp dùng chung có thể tác động tới nhiều consumer mà không cần thay đổi mã nguồn của chúng. Ví dụ:

- Database nâng phiên bản engine có thể thay đổi hành vi SQL, extension, planner, driver hoặc yêu cầu kết nối.
- Message broker nâng phiên bản có thể thay đổi protocol, authentication mechanism, giới hạn message hoặc semantics của client.
- Cache thay đổi phiên bản hoặc cấu hình có thể ảnh hưởng serialization, eviction, cluster topology và client timeout.
- Ingress controller hoặc service mesh thay đổi có thể ảnh hưởng TLS, routing, timeout, header và retry behavior.
- Secret manager hoặc identity provider thay đổi API, token lifetime hoặc certificate có thể làm ứng dụng không xác thực được.
- Observability agent thay đổi format log, metric labels hoặc protocol export có thể làm dashboard và alert mất dữ liệu.

Rủi ro không chỉ đến từ việc API bị xóa. Một thay đổi vẫn có thể gây lỗi dù interface không đổi, chẳng hạn timeout mặc định ngắn hơn, thuật toán retry khác, thứ tự event thay đổi, cipher suite bị loại bỏ hoặc giới hạn connection bị điều chỉnh.

Vì vậy, compatibility cần được đánh giá ở nhiều lớp: giao diện, giao thức, dữ liệu, hành vi, vận hành và bảo mật. Chỉ kiểm tra ứng dụng có biên dịch được với client library mới là chưa đủ để khẳng định tương thích.

## 2. Phân biệt các loại phiên bản

Một shared service có thể có nhiều lớp phiên bản độc lập. Cần xác định rõ phiên bản nào đang được nói tới khi ghi nhận dependency hoặc lên kế hoạch nâng cấp.

| Loại phiên bản | Ví dụ | Ý nghĩa |
|---|---|---|
| Service/engine version | Database engine, Redis, Kafka hoặc object storage gateway | Phiên bản phần mềm thực thi ở phía provider |
| API version | REST API `/v1`, `/v2` hoặc GraphQL schema revision | Hợp đồng request/response mà consumer gọi |
| Protocol version | TLS, wire protocol của database hoặc broker protocol | Quy tắc trao đổi dữ liệu giữa client và server |
| Client/SDK version | Database driver, broker client, cloud SDK | Thư viện ứng dụng dùng để kết nối và gọi dịch vụ |
| Data/schema version | Database schema, event schema, serialized cache object | Cấu trúc dữ liệu được ghi và đọc bởi nhiều phiên bản ứng dụng |
| Configuration/profile version | TLS policy, connection profile, backup policy | Bộ cấu hình và hành vi được nền tảng công bố |
| Adapter/provider version | IDP integration adapter hoặc IaC provider plugin | Cách nền tảng giao tiếp với dịch vụ phụ trợ |

Các lớp này có thể tương thích hoặc độc lập với nhau. Một engine version mới có thể vẫn hỗ trợ wire protocol cũ, nhưng client SDK mới có thể yêu cầu API mới. Một API giữ nguyên nhưng schema event thay đổi vẫn có thể phá consumer.

### Ghi nhận dependency theo phiên bản

Service catalog hoặc resource metadata nên lưu các thông tin đủ để xác định quan hệ phụ thuộc:

- Service phụ trợ và instance mà ứng dụng đang dùng.
- Engine/API/protocol version nếu có thể truy xuất.
- Client library và phiên bản đang dùng trong ứng dụng.
- Schema hoặc contract version của dữ liệu trao đổi.
- Profile bảo mật, network và cấu hình kết nối.
- Owner ứng dụng và kênh liên hệ.
- Trạng thái hỗ trợ, lần xác minh tương thích gần nhất và exception đang hiệu lực.

Không phải lúc nào cũng cần lưu mọi patch version của mọi thư viện trong catalog. Có thể lấy chi tiết từ SBOM, lockfile, deployment metadata hoặc service manifest. Catalog cần ít nhất một liên kết có thể truy vết tới nguồn chi tiết và consumer owner.

## 3. Khả năng tương thích là gì?

Một thay đổi tương thích khi consumer hiện tại vẫn hoạt động đúng theo hợp đồng đã cam kết mà không cần thay đổi ngoài những điều kiện được công bố. Tuy nhiên, “tương thích” có nhiều chiều.

### Các chiều tương thích

| Chiều | Câu hỏi cần kiểm tra | Ví dụ rủi ro |
|---|---|---|
| Source compatibility | Mã nguồn hiện tại có tiếp tục biên dịch hoặc dùng API không? | Xóa method trong SDK |
| Wire/protocol compatibility | Client cũ có giao tiếp được với server mới không? | Loại bỏ protocol version cũ |
| Data compatibility | Phiên bản cũ và mới có đọc/ghi cùng schema được không? | Đổi kiểu cột hoặc event field |
| Behavioral compatibility | Hành vi quan sát được có còn đúng như trước không? | Thay đổi timeout, ordering hoặc retry |
| Operational compatibility | Ứng dụng có đáp ứng latency, throughput và availability không? | Giới hạn connection thấp hơn |
| Security compatibility | Cơ chế xác thực, TLS và quyền có còn phù hợp không? | Ngừng cipher hoặc token flow cũ |
| Configuration compatibility | Cấu hình cũ còn hợp lệ và giữ cùng semantics không? | Đổi tên flag hoặc giá trị mặc định |

Một thay đổi có thể tương thích ở một chiều nhưng không tương thích ở chiều khác. Ví dụ, một API có thể giữ nguyên request/response nhưng thay đổi rate limit làm consumer gửi burst bị lỗi. Cần đánh giá theo cách ứng dụng thực sự sử dụng shared service.

### Backward và forward compatibility

- **Backward compatibility:** phiên bản mới tiếp tục hỗ trợ consumer hoặc dữ liệu từ phiên bản cũ trong phạm vi đã định.
- **Forward compatibility:** consumer hoặc hệ thống mới có thể xử lý dữ liệu hay thông điệp được tạo bởi phiên bản mới hơn theo quy tắc đã thiết kế.

Không nên mặc định một hệ thống có cả hai. Ví dụ, một consumer có thể bỏ qua field event chưa biết để hỗ trợ forward compatibility; nhưng nếu producer đổi semantics của field hiện tại thì consumer vẫn có thể xử lý sai.

### SemVer và giới hạn của nó

Semantic Versioning (SemVer) thường biểu diễn phiên bản dạng `MAJOR.MINOR.PATCH`:

- `MAJOR`: thay đổi không tương thích theo hợp đồng đã công bố.
- `MINOR`: bổ sung chức năng theo cách tương thích ngược.
- `PATCH`: sửa lỗi tương thích với hợp đồng hiện tại.

SemVer hữu ích cho API, SDK, package hoặc contract được quản lý theo quy tắc này. Nó không tự chứng minh engine, managed service hay cấu hình provider tương thích với ứng dụng. Một nhà cung cấp có thể dùng cách đánh phiên bản khác; IDP cần ghi rõ nguồn và semantics của version, không tự diễn giải mọi version theo SemVer.

## 4. Lập compatibility matrix cho consumer

Compatibility matrix giúp nhóm nền tảng biết ứng dụng nào được hỗ trợ với phiên bản dịch vụ nào. Ma trận có thể tập trung vào những cặp phiên bản có ý nghĩa thay vì liệt kê toàn bộ tổ hợp.

Ví dụ minh họa cho một shared database:

| Database engine | Driver v4 | Driver v5 | Ứng dụng cũ | Trạng thái |
|---|---|---|---|---|
| Engine 14 | Có | Có | Đã kiểm chứng | Đang hỗ trợ |
| Engine 15 | Có | Có | Đã kiểm chứng một phần | Hỗ trợ theo profile |
| Engine 16 | Cần kiểm tra | Có | Chưa xác minh | Pilot |
| Engine 17 | Không xác nhận | Không xác nhận | Chưa xác minh | Chưa hỗ trợ |

Các ô “có” hoặc trạng thái trong ví dụ cần được thay bằng kết quả test và tài liệu thực tế. Không nên suy luận rằng driver mới luôn tương thích với mọi engine cũ hoặc engine mới luôn tương thích với driver cũ.

### Phạm vi kiểm thử trong matrix

Một compatibility matrix tốt cần ghi:

- Phiên bản service và client/SDK.
- Runtime và framework version của ứng dụng.
- Cấu hình kết nối và profile bảo mật.
- Các thao tác hoặc API được kiểm thử.
- Kết quả functional, performance và resilience test.
- Môi trường, ngày kiểm thử và test suite version.
- Giới hạn đã biết và trạng thái hỗ trợ.

Nếu một ứng dụng dùng tính năng đặc thù, cần thêm test cho tính năng đó. Chỉ chạy một health check hoặc một truy vấn đơn giản không đủ chứng minh toàn bộ hành vi ứng dụng tương thích.

### Consumer inventory

Trước khi thay đổi shared service, nhóm nền tảng cần biết consumer nào đang kết nối. Nguồn dữ liệu có thể gồm service catalog, connection metadata, identity usage, network flow, broker consumer group, database connection logs và deployment manifest.

Không nên chỉ dựa vào traffic quan sát trong vài phút để kết luận không còn consumer. Một batch job có thể chạy theo tháng; một disaster recovery process chỉ hoạt động khi có sự cố. Cần kết hợp metadata owner, thời gian quan sát đủ dài và xác nhận từ team liên quan.

## 5. Quản lý schema và hợp đồng dữ liệu

Thay đổi phiên bản shared service thường kéo theo thay đổi dữ liệu. Khả năng tương thích cần được xem xét cả ở schema database, event message, cache serialization và object format.

### Database schema: expand-and-contract

Một cách phổ biến để thay đổi schema mà không buộc tất cả ứng dụng nâng cấp cùng lúc là chiến lược expand-and-contract:

1. **Expand:** thêm bảng, cột hoặc cấu trúc mới theo cách vẫn tương thích với ứng dụng hiện tại.
2. **Dual compatibility:** ứng dụng mới có thể đọc/ghi cấu trúc mới; ứng dụng cũ vẫn hoạt động trong giai đoạn chuyển tiếp.
3. **Backfill:** chuyển hoặc bổ sung dữ liệu nếu cần, có kiểm soát tải và khả năng tiếp tục.
4. **Migrate consumers:** nâng cấp các ứng dụng để dùng cấu trúc mới.
5. **Verify:** xác nhận không còn consumer đọc/ghi cấu trúc cũ và dữ liệu đã đồng bộ.
6. **Contract:** loại bỏ cấu trúc cũ trong một thay đổi riêng sau khi điều kiện an toàn đạt.

Ví dụ, muốn đổi `customer_name` thành `display_name`, có thể thêm cột mới, ứng dụng ghi cả hai trong giai đoạn chuyển tiếp, backfill dữ liệu, chuyển reader sang cột mới, rồi mới ngừng ghi và xóa cột cũ sau thời gian xác minh.

Không nên gộp expand và contract vào một lần deploy nếu ứng dụng được phát hành độc lập hoặc có nhiều phiên bản cùng chạy. Cần đánh giá lock, thời gian migration, dung lượng, replication lag và khả năng rollback.

### Event schema evolution

Với message broker hoặc event bus, producer và consumer có thể được nâng cấp ở thời điểm khác nhau. Một schema evolution an toàn thường ưu tiên:

- Thêm field optional có default hoặc semantics rõ.
- Consumer bỏ qua field không biết khi contract cho phép.
- Không đổi ý nghĩa của field hiện tại mà không version hóa.
- Không tái sử dụng tên field đã xóa cho ý nghĩa mới.
- Kiểm tra enum và union để consumer cũ không bị lỗi khi gặp giá trị mới.
- Duy trì schema registry compatibility policy nếu hệ thống có sử dụng.

Một event version mới cần có quy tắc producer/consumer rõ ràng. Có thể dùng version trong envelope, subject hoặc schema registry; cách chọn phụ thuộc kiến trúc. Điều quan trọng là consumer biết cách xử lý message mới và producer không phát hành thay đổi phá vỡ trong im lặng.

### Cache serialization

Cache thường được xem là dữ liệu tạm, nhưng việc thay đổi định dạng object có thể làm ứng dụng lỗi khi đọc key cũ. Cách xử lý có thể gồm:

- Version hóa key namespace, ví dụ `v2:orders:<id>`.
- Cho reader hiểu cả định dạng cũ và mới trong giai đoạn chuyển tiếp.
- Ghi định dạng mới trước khi chuyển reader nếu có thể.
- Dùng TTL để dữ liệu cũ tự hết hạn khi phù hợp.
- Xóa cache có kiểm soát nếu dữ liệu có thể tái tạo và việc invalidation đã được đánh giá.

Không nên xóa toàn bộ cache tùy tiện khi thay đổi phiên bản. Cache có thể chứa dữ liệu đắt để tái tạo hoặc đang giúp bảo vệ database khỏi tải lớn.

## 6. Lập kế hoạch thay đổi phiên bản

Trước khi nâng cấp một shared service, cần có change plan dựa trên bằng chứng. Một quy trình tham khảo:

1. Xác định service, phiên bản hiện tại, phiên bản mục tiêu và lý do thay đổi.
2. Đọc release notes, breaking changes, security advisories và support policy của provider.
3. Liệt kê consumer, owner, client version, schema và mức độ quan trọng.
4. Phân loại thay đổi: patch, minor, major, config, protocol hoặc data migration.
5. Kiểm tra compatibility matrix và xác định khoảng trống chưa được xác minh.
6. Thiết kế test plan, migration, rollout, rollback hoặc recovery.
7. Xác định maintenance window, thông báo, approval và tiêu chí dừng.
8. Thử nghiệm trong môi trường cô lập hoặc canary.
9. Triển khai theo giai đoạn và theo dõi chỉ số.
10. Xác nhận kết quả, cập nhật catalog và đóng change record.

### Đánh giá mức rủi ro

Rủi ro thay đổi phụ thuộc vào nhiều yếu tố:

- Số lượng consumer và mức criticality của chúng.
- Có breaking change về API, protocol hoặc schema không.
- Thay đổi có yêu cầu downtime, restart hoặc migration không.
- Dữ liệu có thể phục hồi và rollback đến mức nào.
- Có thể chạy song song phiên bản cũ/mới không.
- Khả năng quan sát và phát hiện lỗi có đủ không.
- Thời gian hỗ trợ của phiên bản cũ và áp lực bảo mật.

Một patch bảo mật có thể cần ưu tiên cao dù phải kiểm thử gấp. Một major upgrade có thể cần thời gian dài để xử lý consumer. Quyết định nên cân bằng rủi ro tiếp tục dùng phiên bản cũ với rủi ro thay đổi.

## 7. Thử nghiệm và triển khai theo giai đoạn

Không nên nâng cấp shared service cho toàn bộ consumer cùng lúc nếu có thể thử nghiệm theo phạm vi nhỏ hơn. Một lộ trình có thể gồm:

```mermaid
flowchart LR
    PLAN["Compatibility assessment"] --> LAB["Lab / isolated test"]
    LAB --> CANARY["Canary instance hoặc consumer"]
    CANARY --> PILOT["Pilot với một nhóm owner"]
    PILOT --> STAGE["Mở rộng theo cohort"]
    STAGE --> GENERAL["General rollout"]
    GENERAL --> VERIFY["Verify và cập nhật support matrix"]
    CANARY -. "không đạt" .-> STOP["Stop / rollback / remediation"]
    PILOT -. "không đạt" .-> STOP
    STAGE -. "không đạt" .-> STOP
```

### Lab và test cô lập

Lab giúp kiểm tra thay đổi mà không tác động consumer production. Có thể dùng dữ liệu tổng hợp, bản sao đã được làm sạch hoặc workload mô phỏng. Test cần bao gồm functional behavior, performance, connection handling, authentication, failover, backup/restore và schema migration khi phù hợp.

### Canary và pilot

Canary giới hạn tác động ban đầu tới một instance hoặc nhóm consumer nhỏ. Pilot mở rộng cho một số team đại diện có owner đồng ý tham gia. Cần chọn consumer đủ đa dạng để phát hiện khác biệt về runtime, driver, traffic pattern và cách sử dụng tính năng.

Không nên chọn chỉ một ứng dụng đơn giản nếu shared service còn phục vụ các workload stateful, batch hoặc critical khác. Pilot cần có tiêu chí thành công và dừng rõ ràng.

### Theo dõi trong rollout

Những tín hiệu có thể theo dõi:

- Error rate, connection failure và authentication failure.
- Latency p50/p95/p99 và throughput.
- CPU, memory, storage, IOPS và replication lag.
- Queue lag, retry, dead-letter và consumer rebalance.
- Cache hit ratio, eviction và timeout.
- Schema migration progress và lock duration.
- Application SLI/SLO, alert và support ticket.
- Tỷ lệ consumer đã xác nhận tương thích.

Tiêu chí dừng nên được xác định trước, ví dụ error rate vượt ngưỡng, latency tăng bất thường, replication lag kéo dài hoặc một consumer critical không thể hoạt động. Không nên tiếp tục rollout chỉ vì service health check vẫn pass trong khi ứng dụng đang gặp lỗi.

## 8. Rollback, roll-forward và giới hạn phục hồi

Rollback là quay về phiên bản hoặc cấu hình trước; roll-forward là sửa lỗi bằng một phiên bản hoặc thay đổi mới. Cần lựa chọn dựa trên loại thay đổi và trạng thái dữ liệu.

| Loại thay đổi | Khả năng rollback | Lưu ý |
|---|---|---|
| Patch binary không đổi schema | Thường có thể nếu artifact cũ còn tương thích với dữ liệu | Kiểm tra config và state được tạo bởi version mới |
| Thay đổi cấu hình | Có thể nếu giá trị cũ còn được hỗ trợ | Lưu config revision và biết tác động restart |
| API/protocol deprecation | Có thể chuyển consumer về client cũ nếu server vẫn hỗ trợ | Cần kiểm tra thời gian hỗ trợ và security posture |
| Database engine major upgrade | Có thể phức tạp hoặc không hỗ trợ downgrade tại chỗ | Có thể cần restore hoặc migration sang instance mới |
| Database schema contract | Không phải lúc nào đảo ngược được | Dùng expand-contract và backup đã kiểm thử |
| Event schema change | Message đã phát có thể vẫn tồn tại trong retention | Consumer phải xử lý nhiều version trong giai đoạn chuyển tiếp |
| Cache serialization | Có thể cần giữ reader tương thích hoặc dùng namespace mới | Tránh flush hàng loạt nếu cache quan trọng |

Không nên hứa rollback trước khi kiểm tra khả năng của provider và dữ liệu. Với database, downgrade engine có thể không được hỗ trợ; phương án có thể là restore backup hoặc chuyển sang instance mới. Backup chỉ có giá trị khi đã kiểm tra khả năng restore, thời gian phục hồi và tính nhất quán.

### Quyết định rollback hay roll-forward

Rollback phù hợp khi phiên bản cũ vẫn tương thích với trạng thái dữ liệu và việc quay lại giảm rủi ro. Roll-forward phù hợp khi dữ liệu đã được chuyển đổi theo cách phiên bản cũ không đọc được hoặc lỗi có thể sửa nhanh bằng bản vá. Quyết định cần căn cứ vào evidence, không chỉ vào việc deploy binary cũ có dễ hay không.

## 9. Deprecation và kết thúc hỗ trợ

Một shared service hoặc API không thể duy trì mọi phiên bản vô thời hạn. Deprecation là quá trình thông báo một phiên bản hoặc capability sẽ ngừng được khuyến nghị hoặc hỗ trợ. End of support (EOS) là mốc kết thúc hỗ trợ đã công bố.

Quy trình deprecation nên gồm:

1. Công bố phiên bản/capability bị deprecate, lý do và phiên bản thay thế.
2. Công bố thời hạn chuyển đổi và ngày EOS.
3. Xác định consumer còn sử dụng từ catalog và telemetry.
4. Thông báo trực tiếp tới owner, kèm hướng dẫn migration và test.
5. Theo dõi adoption, exception và consumer chưa phản hồi.
6. Escalate theo criticality khi gần EOS.
7. Chỉ ngừng phục vụ sau khi điều kiện đã công bố được đáp ứng hoặc có quyết định rủi ro được phê duyệt.

### Support window

Tổ chức nên định nghĩa support window cho từng loại shared service. Ví dụ, service có thể hỗ trợ phiên bản hiện hành và một số phiên bản trước đó trong thời gian chuyển tiếp. Thời hạn thực tế phụ thuộc vòng đời upstream, mức độ rủi ro bảo mật, chi phí vận hành và khả năng chạy song song.

Không nên chọn một thời hạn chung cho database, broker, SDK và agent nếu semantics và mức độ ảnh hưởng khác nhau. Cần công bố version support matrix dễ tra cứu trong catalog hoặc tài liệu nền tảng.

### Exception có thời hạn

Một ứng dụng legacy có thể chưa nâng cấp được trước EOS. Exception cần ghi owner, lý do, phiên bản đang dùng, rủi ro, biện pháp giảm thiểu, người phê duyệt và ngày hết hạn. Exception không nên trở thành cách giữ phiên bản cũ vô thời hạn. Nền tảng cần theo dõi và nhắc owner trước khi hết hạn.

## 10. Vai trò của IDP trong quản lý tương thích

IDP có thể biến quản lý phiên bản thành một phần của trải nghiệm self-service và vận hành nền tảng.

### Service catalog và dependency graph

Catalog nên liên kết service phụ trợ với các consumer, owner, version và môi trường đang dùng. Dependency graph giúp đánh giá phạm vi tác động khi thay đổi phiên bản. Dữ liệu cần có nguồn và thời điểm cập nhật để tránh xem một quan hệ cũ là hiện trạng.

### Template và client profile

Template dự án có thể ghim phiên bản client/SDK được hỗ trợ, cung cấp dependency lockfile, cấu hình TLS và ví dụ kết nối. Khi shared service có phiên bản mới, template mới có thể dùng client tương thích; dự án hiện có nhận thông báo và hướng dẫn nâng cấp riêng.

### Policy và workflow

Policy có thể ngăn tạo consumer mới dùng phiên bản đã EOS, yêu cầu TLS tối thiểu hoặc bắt buộc schema compatibility check. Workflow có thể tạo migration request, kiểm tra dependency, xin approval và triển khai theo cohort.

### Trạng thái tương thích trong catalog

Một service có thể hiển thị trạng thái như:

- `SUPPORTED`: phiên bản hiện được hỗ trợ.
- `DEPRECATED`: vẫn hoạt động nhưng cần kế hoạch chuyển đổi.
- `EOL`: đã hết hỗ trợ theo chính sách.
- `PILOT`: đang thử nghiệm, chưa dùng rộng rãi.
- `UNKNOWN`: chưa có bằng chứng xác minh tương thích.

Các trạng thái này là ví dụ. Cần xác định rõ ai cập nhật, nguồn dữ liệu và hành động đi kèm. `UNKNOWN` không được hiểu là tương thích.

## 11. Ví dụ: nâng cấp message broker

Giả sử nền tảng vận hành một message broker dùng chung cho nhiều ứng dụng. Provider chuẩn bị nâng cấp cluster từ phiên bản hiện tại lên phiên bản mới. Một số consumer dùng client library cũ; một số producer phát event theo schema version riêng.

Một kế hoạch an toàn có thể gồm:

1. Thu thập consumer group, producer identity, client version và owner từ catalog, broker metadata và telemetry.
2. Đọc release notes để xác định protocol, authentication, quota, message size và behavior thay đổi.
3. Lập compatibility matrix cho client, runtime và broker version.
4. Kiểm thử producer/consumer contract, ordering, retry, dead-letter và rebalance trong lab.
5. Nâng cấp một cluster hoặc tenant pilot, theo dõi lag, error rate, throughput và consumer restart.
6. Thông báo owner các consumer cần nâng client hoặc thay đổi cấu hình.
7. Mở rộng theo từng cohort sau khi tiêu chí canary đạt.
8. Xác minh tất cả consumer quan trọng, cập nhật catalog và deprecate protocol/client cũ theo support window.

Nếu một consumer không tương thích, không nên nâng cấp toàn bộ cluster rồi chờ ứng dụng tự sửa. Có thể duy trì cluster hoặc listener tương thích trong giai đoạn chuyển tiếp nếu kiến trúc và chính sách cho phép; nếu không, cần kế hoạch migration riêng cho consumer đó.

## 12. Mô hình metadata cho version và compatibility

Một service phụ trợ có thể công bố thông tin version và support như sau:

```yaml
apiVersion: platform.example/v1
kind: SharedServiceRelease
metadata:
  name: events-broker
  owner: platform-messaging
spec:
  serviceVersion: "4.2"
  protocolVersions:
    - "3"
  support:
    status: supported
    supportUntil: "2027-06-30"
  compatibility:
    supportedClientRanges:
      - "client >= 5.0, < 7.0"
    requiredTls: "TLSv1.2+"
    schemaPolicy: backward-compatible
  migration:
    targetRelease: "5.0"
    noticeDate: "2026-12-01"
    endOfSupportDate: "2027-06-30"
  consumers:
    inventoryRef: "catalog://shared-services/events-broker/consumers"
```

Đây là ví dụ mô hình dữ liệu. Cú pháp version range, protocol name và support status cần được chuẩn hóa theo hệ thống thực tế. Metadata nên liên kết tới release notes, compatibility test report, migration guide và danh sách consumer. Không nên chỉ ghi một chuỗi version mà thiếu thông tin về protocol, client hoặc thời hạn hỗ trợ.

## 13. Đo lường chất lượng quản lý phiên bản

Nhóm nền tảng cần đo cả tiến độ nâng cấp và tác động tới consumer:

| Chỉ số | Ý nghĩa |
|---|---|
| Consumer inventory coverage | Tỷ lệ consumer có owner và version được nhận diện |
| Compatibility test coverage | Tỷ lệ cặp version quan trọng có test evidence |
| Upgrade adoption | Tỷ lệ consumer đã chuyển sang version được hỗ trợ |
| Deprecated consumer count | Số consumer còn dùng phiên bản bị deprecate |
| EOL exposure | Số workload đang phụ thuộc phiên bản hết hỗ trợ |
| Change failure rate | Tỷ lệ thay đổi phiên bản gây incident hoặc rollback |
| Upgrade lead time | Thời gian từ thông báo đến khi consumer hoàn tất migration |
| Compatibility incident count | Số sự cố do protocol, schema, client hoặc behavior không tương thích |
| Rollback / recovery duration | Thời gian phục hồi sau thay đổi không đạt |

Metric cần phân tích theo criticality, service type và team owner. Một tỷ lệ adoption cao không đủ nếu các consumer critical chưa được xác minh. Tương tự, số lượng exception thấp không phải lúc nào cũng tốt nếu ứng dụng legacy bị bỏ sót trong inventory.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ kiểm tra SemVer của API | Bỏ qua protocol, schema và behavioral compatibility | Đánh giá nhiều chiều và theo consumer thực tế |
| Cho rằng engine mới luôn tương thích client cũ | Ứng dụng có thể lỗi kết nối hoặc hành vi | Compatibility matrix và test với client version đang dùng |
| Nâng cấp shared service cho mọi consumer cùng lúc | Phạm vi ảnh hưởng lớn và khó cô lập lỗi | Lab, canary, pilot và rollout theo cohort |
| Không có consumer inventory | Không biết ai bị ảnh hưởng hoặc ai cần migration | Kết hợp catalog, telemetry và xác nhận owner |
| Thay đổi database schema theo kiểu phá vỡ một lần | Ứng dụng cũ và mới không thể chạy song song | Expand-and-contract và migration nhiều bước |
| Thay event schema không kiểm tra consumer | Consumer cũ có thể parse lỗi hoặc hiểu sai | Schema compatibility policy và contract test |
| Dùng rollback như cam kết mặc định | Có thể mất dữ liệu hoặc không downgrade được engine | Xác minh restore/roll-forward và giới hạn rollback |
| Không công bố EOS và support window | Consumer bị động khi phiên bản ngừng hỗ trợ | Deprecation notice, migration guide và escalation |
| Cho exception không thời hạn | Rủi ro bảo mật và chi phí vận hành kéo dài | Owner, approval, mitigation và expiry |
| Cập nhật catalog mà không có bằng chứng | Trạng thái tương thích không đáng tin cậy | Gắn test report, ngày xác minh và nguồn dữ liệu |

## Câu hỏi tự kiểm tra

1. Một shared service có những lớp phiên bản nào và vì sao cần phân biệt engine, API, protocol, client và schema version?
2. Source, wire, data, behavioral, operational và security compatibility khác nhau như thế nào?
3. SemVer giúp ích ở đâu và không thể chứng minh điều gì?
4. Compatibility matrix cần ghi những phiên bản, cấu hình và test evidence nào?
5. Làm thế nào để xác định consumer dùng shared service, kể cả batch job hoặc workload ít hoạt động?
6. Vì sao database schema nên dùng expand-and-contract khi nhiều phiên bản ứng dụng cùng tồn tại?
7. Producer và consumer cần tuân thủ quy tắc nào khi event schema thay đổi?
8. Khi nào rollback khả thi và khi nào cần roll-forward hoặc restore từ backup?
9. Một kế hoạch canary cần metric và điều kiện dừng nào?
10. Deprecation, EOS và exception có thời hạn cần được quản lý ra sao trong IDP?
11. Metric nào cho biết tổ chức đang giảm rủi ro tương thích thay vì chỉ tăng tỷ lệ nâng cấp?

Quản lý phiên bản shared service cần bắt đầu từ hiểu biết về consumer và hợp đồng tương thích. Khi IDP ghi nhận dependency, kiểm thử nhiều chiều, triển khai theo giai đoạn, công bố support window và cung cấp migration workflow, nhóm nền tảng có thể cập nhật dịch vụ phụ trợ an toàn hơn mà vẫn giúp ứng dụng duy trì hành vi ổn định.
