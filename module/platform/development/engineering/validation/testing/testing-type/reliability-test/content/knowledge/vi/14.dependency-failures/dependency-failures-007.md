# Thay đổi phiên bản hoặc cấu hình của dịch vụ phụ trợ

Một dịch vụ thường dựa vào nhiều thành phần do nhóm khác hoặc nhà cung cấp bên ngoài vận hành: database, cache, message broker, identity provider, API đối tác, thư viện client, DNS, proxy, KMS và dịch vụ lưu trữ. Khi một dependency thay đổi phiên bản hoặc cấu hình, consumer có thể tiếp tục khởi động bình thường nhưng hành vi runtime đã khác. Một trường API đổi ý nghĩa, default timeout thay đổi, chứng thư mới chưa được tin cậy, thuật toán xác thực bị tắt hoặc quota bị điều chỉnh đều có thể gây lỗi lan truyền.

Kiểm thử độ tin cậy cần đánh giá thay đổi dependency như một sự kiện có thể làm thay đổi hợp đồng và miền lỗi. Bài học này hướng dẫn cách nhận diện thay đổi, xác định phạm vi tương thích, kiểm tra cấu hình, triển khai theo từng giai đoạn, tiêm lỗi có kiểm soát và chứng minh hệ thống phục hồi theo SLI/SLO, RTO/RPO. Phạm vi thuộc module kiểm thử độ tin cậy: tập trung vào lỗi phụ thuộc, hành vi khi thay đổi, tính nhất quán và khả năng phục hồi sau sự cố.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt thay đổi phiên bản với thay đổi cấu hình và nhận diện tác động của từng loại.
- Lập danh sách consumer, giao thức, dữ liệu và chức năng chịu ảnh hưởng từ dependency.
- Kiểm tra tương thích API, schema, thư viện client, xác thực, TLS, timeout, retry và quota.
- Thiết kế kiểm thử trước và sau nâng cấp, gồm kiểm thử hợp đồng và chạy song song phiên bản cũ/mới.
- Phát hiện cấu hình sai, cấu hình không đồng nhất giữa instance và lỗi do default thay đổi.
- Triển khai canary hoặc rollout theo đợt với điều kiện dừng, rollback và roll-forward rõ ràng.
- Đo tác động đến SLI/SLO, tính đúng đắn dữ liệu và bằng chứng phục hồi theo RTO/RPO.

## 1. Vì sao thay đổi dependency có thể gây sự cố?

Một dependency có thể thay đổi mà không cần consumer sửa code. Ví dụ, nhà cung cấp cập nhật API, database được nâng phiên bản, proxy thay cipher suite, service mesh đổi chính sách retry hoặc cấu hình quota được điều chỉnh. Consumer vẫn gọi cùng hostname và endpoint nhưng kết quả, thời gian phản hồi hoặc cách xử lý lỗi đã thay đổi.

Các thay đổi thường gặp:

| Loại thay đổi | Ví dụ | Rủi ro có thể xuất hiện |
|---|---|---|
| Phiên bản dịch vụ | Nâng API provider từ v2 lên v3 | Endpoint, schema, status code hoặc semantics thay đổi |
| Phiên bản database | Nâng major/minor, driver hoặc engine | Query plan, transaction, locking, kiểu dữ liệu hoặc replication thay đổi |
| Phiên bản thư viện client | Nâng SDK HTTP, database driver hoặc broker client | Default timeout, retry, pooling, serialization thay đổi |
| Giao thức và bảo mật | Thay TLS, cipher, certificate chain hoặc token format | Handshake lỗi, xác thực thất bại hoặc kết nối bị từ chối |
| Cấu hình runtime | Thay endpoint, timeout, pool size, quota hoặc feature flag | Instance hành xử không đồng nhất, quá tải hoặc timeout dây chuyền |
| Cấu hình dữ liệu | Thay schema, retention, partition hoặc consistency mode | Mất khả năng đọc dữ liệu cũ, message hết hạn hoặc đọc stale |
| Hạ tầng và định tuyến | Thay DNS, proxy, service mesh, load balancer | Kết nối đi sai vùng, tăng latency hoặc mất đường dự phòng |

Thay đổi nhỏ có thể tạo ra ảnh hưởng lớn khi dependency nằm trên đường đi của nhiều chức năng. Một API provider chậm hơn có thể làm đầy connection pool ở consumer; consumer retry nhiều lần có thể làm provider quá tải hơn; các service khác dùng chung pool hoặc quota cũng bị ảnh hưởng. Vì vậy, cần phân tích toàn bộ đường phụ thuộc thay vì chỉ kiểm tra thành phần vừa được nâng cấp.

## 2. Lập hồ sơ thay đổi dependency

Trước khi kiểm thử, ghi lại trạng thái trước và sau thay đổi. Hồ sơ này giúp tái hiện kết quả và phân biệt lỗi do phiên bản, cấu hình, dữ liệu hay môi trường.

### 2.1. Thông tin cần thu thập

- Tên dependency, owner, môi trường, vùng và endpoint logic.
- Phiên bản hiện tại và phiên bản mục tiêu; image digest hoặc artifact ID nếu có.
- Cấu hình hiện tại và cấu hình dự kiến, bao gồm giá trị mặc định.
- API/schema/giao thức được sử dụng và các consumer liên quan.
- Chức năng nghiệp vụ phụ thuộc, mức độ quan trọng và SLO tương ứng.
- Thời điểm thay đổi, cách rollout, thứ tự nâng cấp và thời gian chạy song song.
- Khả năng rollback, điều kiện roll-forward và các thay đổi dữ liệu không thể đảo ngược.
- Bằng chứng từ release note, migration guide, contract test, telemetry và chủ sở hữu provider.

Không ghi secret hoặc giá trị thông tin xác thực vào hồ sơ kiểm thử. Với token, certificate hoặc key, chỉ lưu ID/phiên bản và tham chiếu đến kho bí mật được quản lý an toàn.

### 2.2. Xác định phạm vi consumer

Tìm mọi consumer trực tiếp và gián tiếp. Một dependency có thể được gọi bởi API server, worker, scheduler, job batch, dashboard, tác vụ vận hành và quy trình backup/restore. Consumer hiếm khi chạy cũng cần được xem xét; ví dụ job cuối tháng có thể không xuất hiện trong telemetry của một ngày bình thường.

Với mỗi consumer, ghi:

- Operation hoặc capability sử dụng dependency.
- Giao thức, endpoint, schema và danh tính truy cập.
- Timeout, retry, connection pool và concurrency.
- Dữ liệu gửi/nhận, tính idempotent và yêu cầu thứ tự.
- Hành vi khi dependency chậm, lỗi hoặc không truy cập được.
- Phương án fallback, queue, cache hoặc chế độ suy giảm.

### 2.3. Đọc release note theo rủi ro

Release note thường chứa nhiều thay đổi không liên quan đến hệ thống đang dùng. Hãy lọc theo tính năng và API thực tế mà consumer sử dụng. Tập trung vào breaking changes, deprecation, thay đổi default, thay đổi security policy, giới hạn tài nguyên, thay đổi transaction semantics và hành vi retry.

Không giả định semantic versioning bảo đảm mọi nâng cấp minor hoặc patch đều không ảnh hưởng. Quy ước version chỉ là tín hiệu; hành vi thực tế còn phụ thuộc sản phẩm, cấu hình, feature flag và cách consumer sử dụng API. Với dependency bên ngoài, hãy xác minh bằng contract test và môi trường thử nghiệm của nhà cung cấp.

## 3. Tương thích phiên bản và hợp đồng giao tiếp

### 3.1. API và schema

Kiểm tra cả cấu trúc lẫn ý nghĩa của request/response. Một trường có thể vẫn giữ tên và kiểu dữ liệu nhưng đổi đơn vị, miền giá trị, default hoặc quy tắc làm tròn. Status code mới, error code mới hoặc thứ tự callback thay đổi cũng có thể phá vỡ consumer.

Các câu hỏi cần trả lời:

- Endpoint, method, header và authentication flow có thay đổi không?
- Trường mới có bắt buộc không? Trường cũ có bị xóa hoặc đổi nghĩa không?
- Enum mới được consumer cũ xử lý ra sao?
- Response có thể thiếu trường mà trước đây luôn có không?
- Error code và retryability có thay đổi không?
- Có thay đổi pagination, sorting, idempotency key hoặc consistency guarantee không?

Nếu consumer cũ và provider mới có thể cùng hoạt động, cần bảo đảm hợp đồng tương thích trong giai đoạn chuyển tiếp hoặc có rào chắn ngăn tổ hợp không hỗ trợ. Với thay đổi phá vỡ tương thích, dùng API version mới hoặc chuyển đổi theo pha: mở rộng provider, nâng consumer, quan sát, rồi mới loại bỏ hợp đồng cũ.

### 3.2. Database và driver

Nâng phiên bản database có thể thay đổi optimizer, locking, isolation, replication lag, index behavior hoặc cách xử lý kiểu dữ liệu. Nâng driver có thể thay default fetch size, connection timeout, transaction retry hoặc cách map lỗi.

Kiểm thử cần bao gồm:

- Các query quan trọng và query plan trên tập dữ liệu đại diện.
- Transaction, isolation level, deadlock và lock wait.
- Migration schema và khả năng đọc/ghi của phiên bản ứng dụng cũ.
- Replica lag, failover và read-after-write.
- Pool exhaustion, reconnect và xử lý connection đã bị server đóng.
- Backup, restore và tương thích định dạng giữa công cụ cũ/mới.

Không chỉ chạy migration thành công rồi kết luận nâng cấp an toàn. Cần xác minh dữ liệu, constraint, transaction và luồng nghiệp vụ sau thay đổi.

### 3.3. Message broker và event schema

Nâng broker hoặc client có thể thay đổi acknowledgment, consumer group rebalance, ordering, delivery semantics, compression, retention và TLS. Nâng event schema có thể làm consumer cũ không deserialize được message mới.

Kiểm tra producer cũ với broker mới, producer mới với consumer cũ và message đã nằm trong queue trước nâng cấp. Xác minh redelivery không tạo tác động trùng, offset không bị commit trước khi xử lý xong và dead-letter queue có thể truy vết. Nếu thay đổi schema không tương thích, dùng versioned topic/event hoặc chuyển đổi consumer trước producer theo kế hoạch.

### 3.4. Thư viện client và SDK

Một lần nâng SDK có thể thay đổi default retry, timeout, connection pooling, DNS caching, TLS verification hoặc cách xử lý redirect. Đọc cấu hình mặc định của phiên bản mới và so sánh với giá trị đang dùng trong production. Hãy đặt explicit config cho những hành vi quan trọng thay vì phụ thuộc vào default có thể đổi theo phiên bản.

## 4. Thay đổi cấu hình có thể gây lỗi như thế nào?

Cấu hình là một phần của hành vi runtime. Hai instance cùng chạy một binary nhưng khác timeout, endpoint hoặc feature flag có thể xử lý cùng request theo cách khác nhau.

### 4.1. Các nhóm cấu hình nhạy cảm

| Nhóm | Ví dụ | Hậu quả nếu sai |
|---|---|---|
| Endpoint và định tuyến | Hostname, port, region, proxy | Gọi nhầm môi trường hoặc vùng không sẵn sàng |
| Timeout và retry | Connect/read timeout, max attempts, backoff | Chờ lâu, retry storm hoặc bỏ cuộc quá sớm |
| Pool và concurrency | Connection pool, worker count, max in-flight | Cạn tài nguyên hoặc quá tải dependency |
| Quota và rate limit | Requests/second, burst, token bucket | Bị throttling hoặc vượt giới hạn nhà cung cấp |
| TLS và chứng thư | Trust store, cipher, certificate expiry | Handshake thất bại hoặc kết nối không an toàn |
| Authentication | Audience, issuer, scope, token TTL | Request bị từ chối hoặc cấp quyền sai |
| Cache và retention | TTL, eviction, queue retention | Dữ liệu stale hoặc mất khả năng replay |
| Feature flag | Bật tính năng, rollout percentage | Một phần traffic đi vào luồng chưa sẵn sàng |
| Consistency | Read preference, write concern, quorum | Đọc dữ liệu stale hoặc giảm khả năng ghi |

### 4.2. Default và giá trị kế thừa

Một cấu hình không được khai báo có thể nhận default từ ứng dụng, SDK, container, service mesh hoặc nhà cung cấp. Khi một thành phần được nâng phiên bản, default có thể đổi mà file cấu hình không thay đổi. Hãy so sánh cấu hình hiệu lực (effective configuration) giữa phiên bản cũ và mới, không chỉ diff các file cấu hình.

Ghi lại nguồn của từng giá trị: code default, environment variable, config server, secret store, command-line argument hoặc override theo môi trường. Với các giá trị ảnh hưởng đến reliability như timeout, retry, pool size và consistency mode, cần có giá trị rõ ràng, được review và quan sát được.

### 4.3. Cấu hình không đồng nhất giữa instance

Trong rollout, một số instance có thể nhận cấu hình mới trong khi instance khác vẫn dùng cấu hình cũ. Nếu cấu hình được hot reload, thay đổi có thể áp dụng giữa một request hoặc giữa các bước của một workflow. Nếu cần restart, một phần instance có thể chưa khởi động lại.

Kiểm tra:

- Mọi instance đang dùng đúng config revision.
- Cấu hình được validate trước khi nhận traffic.
- Thời điểm áp dụng config có thể quan sát và truy vết.
- Hot reload có tính nguyên tử đối với nhóm giá trị cần nhất quán.
- Khi config không hợp lệ, instance từ chối readiness hoặc giữ cấu hình cuối cùng đã biết là hợp lệ theo chính sách.
- Rollback config có thể thực hiện và không tạo trạng thái lai ngoài dự kiến.

### 4.4. Xoay vòng secret, token và certificate

Rotation có thể tạo khoảng thời gian mà producer dùng credential mới nhưng provider hoặc consumer chưa tin cậy credential đó. Với certificate, cần kiểm tra trust chain, SAN, thời hạn, đồng hồ hệ thống và việc reload chứng thư. Với token, kiểm tra issuer, audience, scope, clock skew và thời gian sống.

Một quy trình an toàn thường cho phép credential cũ và mới cùng hợp lệ trong một khoảng chuyển tiếp: phát hành credential mới, cập nhật trust/consumer, chuyển dần traffic, xác minh, rồi thu hồi credential cũ. Thứ tự cụ thể phụ thuộc hệ thống xác thực. Kiểm thử cần chứng minh không có khoảng trống xác thực và credential đã thu hồi không còn được chấp nhận.

## 5. Thiết kế kiểm thử trước khi nâng cấp

### 5.1. Baseline trước thay đổi

Thu thập số liệu khi dependency đang ở phiên bản/cấu hình hiện tại:

- Availability, request success rate và tỷ lệ lỗi theo operation.
- p50, p95, p99 latency và thời gian handshake/kết nối.
- Timeout, retry, circuit breaker, connection pool và in-flight request.
- Throughput, queue lag, consumer lag, quota usage và throttling.
- Transaction success, duplicate, data consistency và reconciliation mismatch.
- Tài nguyên CPU, memory, connection, thread và network.

Ghi workload, dữ liệu, thời gian đo, vùng, phiên bản consumer và config revision. Baseline phải đủ đại diện cho giờ cao điểm, batch và luồng ít thường xuyên nếu chúng quan trọng.

### 5.2. Xây dựng ma trận tương thích

Ma trận giúp xác định tổ hợp nào cần thử trong giai đoạn chuyển tiếp.

| Consumer | Dependency cũ | Dependency mới | Cần xác minh |
|---|---|---|---|
| Consumer cũ | Hỗ trợ | Hỗ trợ hoặc bị chặn có chủ đích | Consumer cũ có hiểu response, schema và lỗi mới không? |
| Consumer mới | Hỗ trợ hoặc có fallback | Hỗ trợ | Consumer mới có làm việc với dependency cũ trong rollback window không? |
| Worker cũ | Hỗ trợ | Theo hợp đồng | Job đang chạy và message tồn có thể xử lý an toàn không? |
| Worker mới | Theo hợp đồng | Hỗ trợ | Retry, idempotency và ordering có giữ đúng semantics không? |

Đánh dấu từng ô là `supported`, `blocked by design` hoặc `not applicable`. Với ô bị chặn, cần có kiểm soát triển khai để tổ hợp đó không xuất hiện trong production.

### 5.3. Contract test và kiểm thử tích hợp

Consumer-driven contract test kiểm tra các giả định của consumer về request, response và event. Provider verification xác nhận phiên bản mới vẫn đáp ứng các hợp đồng đang được sử dụng. Bổ sung integration test cho hành vi thực như timeout, auth, transaction, retry và connection lifecycle.

Test fixture nên chứa dữ liệu cũ, dữ liệu mới, trường vắng mặt, giá trị biên và response lỗi. Với dependency bên ngoài, dùng sandbox hoặc simulator có hợp đồng gần với production; ghi rõ phần nào không thể mô phỏng, ví dụ quota thực tế hoặc sự cố vùng của nhà cung cấp.

### 5.4. Kiểm tra cấu hình hiệu lực

Tạo báo cáo diff giữa effective config của phiên bản hiện tại và mục tiêu. Kiểm tra schema, kiểu dữ liệu, giá trị trong giới hạn, biến môi trường bắt buộc, quyền truy cập secret, certificate chain và consistency giữa instance. Không đưa giá trị bí mật vào báo cáo; chỉ ghi trạng thái, ID phiên bản và fingerprint an toàn khi cần.

## 6. Triển khai thay đổi theo từng giai đoạn

### 6.1. Pin phiên bản và tái lập môi trường

Pin version hoặc image digest cho dependency quan trọng để có thể tái lập môi trường và xác định chính xác artifact đang chạy. Tránh dùng tag trôi nổi cho dependency production nếu không có cơ chế kiểm soát thay đổi. Lưu lockfile, SBOM hoặc manifest phù hợp để truy vết thư viện và phiên bản thực tế.

Pinning không thay thế cập nhật bảo mật. Cần có chính sách nâng cấp định kỳ, theo dõi lỗ hổng và thời hạn hỗ trợ, đồng thời kiểm thử phiên bản mới trước khi triển khai rộng.

### 6.2. Canary và rollout theo đợt

Đưa một phần nhỏ consumer hoặc traffic sang dependency mới. Theo dõi SLI riêng cho nhóm canary và so sánh với baseline/cụm đối chứng. Tăng dần phạm vi khi tiêu chí đạt; dừng nếu có thay đổi đáng kể về lỗi, latency, throttling hoặc tính đúng đắn dữ liệu.

Canary cần bao phủ cả các operation quan trọng, không chỉ endpoint phổ biến. Một dependency có thể xử lý tốt request đọc nhưng lỗi ở transaction ghi, hoặc hoạt động tốt ở traffic thấp nhưng throttling khi tải tăng.

### 6.3. Chạy song song và shadow traffic

Nếu có thể, gửi bản sao request đọc hoặc dữ liệu thử đến dependency mới để so sánh kết quả mà không tạo tác động nghiệp vụ thật. Không shadow các thao tác ghi có side effect nếu chưa có cơ chế cô lập. So sánh response, latency, error semantics và kết quả tính toán; che dữ liệu nhạy cảm và tuân thủ giới hạn của provider.

Khi chạy song song hai phiên bản, xác định rõ phiên bản nào là nguồn có thẩm quyền. Tránh dual-write không có idempotency hoặc quy tắc đối soát, vì nó có thể tạo dữ liệu trùng hoặc trạng thái khác nhau.

### 6.4. Thay đổi cấu hình có kiểm soát

Với cấu hình, dùng revision có thể truy vết và triển khai theo nhóm instance. Validate trước khi áp dụng; theo dõi instance nào đã nhận revision. Với thay đổi timeout, retry, pool hoặc quota, thay đổi từng nhóm liên quan và đo kết quả trước khi kết hợp nhiều thay đổi.

Nếu cấu hình được hot reload, thử cả trường hợp reload thành công, reload thất bại và tiến trình bị dừng giữa lúc cập nhật. Giá trị hiệu lực phải là một bộ cấu hình hợp lệ; không để một phần key mới kết hợp với một phần key cũ nếu chúng có quan hệ phụ thuộc.

## 7. Fault injection cho thay đổi phiên bản và cấu hình

Fault injection xác minh hệ thống khi dependency mới hoặc cấu hình mới không hoạt động như kỳ vọng. Thử nghiệm phải có phạm vi, thời lượng, điều kiện dừng và cách phục hồi rõ ràng.

| Kịch bản | Cách tạo lỗi có kiểm soát | Điều cần xác minh |
|---|---|---|
| API breaking change | Provider thử nghiệm bỏ trường hoặc trả enum mới | Consumer xử lý theo hợp đồng; không mất dữ liệu âm thầm |
| Response chậm hơn | Thêm delay vào provider mới | Timeout/deadline, retry budget và breaker không khuếch đại tải |
| Error semantics thay đổi | Provider trả status/error code mới | Phân loại retryable/non-retryable đúng |
| Default timeout đổi | Dùng config revision có timeout khác | Effective config được phát hiện; p99 và thời gian giữ connection nằm trong giới hạn |
| Retry được bật ngoài dự kiến | Cấu hình SDK thử nghiệm retry nhiều lần | Không tạo retry storm hoặc duplicate side effect |
| Connection pool quá nhỏ | Giảm pool trong môi trường test | Queueing và saturation được cảnh báo; không treo request vô hạn |
| Quota giảm | Mô phỏng rate limit/throttling | Backoff, queue, admission control và degraded mode hoạt động |
| Certificate không được tin cậy | Dùng certificate chain thử nghiệm không hợp lệ | Kết nối fail closed, cảnh báo rõ và không tắt xác minh TLS |
| Token claim thay đổi | Dùng issuer/audience/scope thử nghiệm không khớp | Request bị từ chối đúng; không cấp quyền quá mức |
| Config thiếu key | Bỏ biến cấu hình bắt buộc | Validation chặn readiness hoặc giữ config hợp lệ theo chính sách |
| Config không đồng nhất | Cấp revision khác nhau cho một nhóm instance | Drift được phát hiện; rollout dừng hoặc tự hội tụ |
| Provider failover | Làm endpoint/vùng chính không khả dụng | Chuyển sang provider/region dự phòng, đo RTO và đối soát dữ liệu |
| Rollback dependency | Chuyển về phiên bản trước sau khi đã có traffic | Consumer đọc được dữ liệu hiện tại; không mất state hoặc migration không đảo ngược |
| Credential rotation giữa request | Luân phiên credential trong lúc request đang chạy | Request đang xử lý và request mới được xác thực đúng; credential cũ bị thu hồi đúng thời điểm |

### 7.1. Ví dụ: nâng phiên bản dịch vụ định danh

Giả sử Identity Provider nâng phiên bản và thay đổi claim trong access token. Consumer cũ đang đọc claim `tenant`, trong khi phiên bản mới phát claim `tenant_id`.

1. Ghi baseline về tỷ lệ xác thực thành công, token validation latency, lỗi 401/403 và tỷ lệ request theo consumer.
2. Lấy token mẫu từ phiên bản provider hiện tại và phiên bản mới trong môi trường thử nghiệm; xác định schema và semantics.
3. Chạy contract test với consumer cũ và consumer đã cập nhật. Kiểm tra claim thiếu, sai audience, token hết hạn và clock skew.
4. Triển khai consumer có thể đọc cả hai claim theo thứ tự ưu tiên rõ ràng, sau đó mới chuyển provider sang phát claim mới.
5. Canary một nhóm consumer; theo dõi 401/403, latency và phân bố token theo phiên bản.
6. Tiêm lỗi bằng token không hợp lệ và làm chậm endpoint introspection; xác minh fail-closed, timeout và circuit breaker.
7. Nếu lỗi vượt ngưỡng, dừng rollout và khôi phục provider/consumer theo ma trận tương thích. Không tắt signature validation để giảm lỗi.
8. Khi toàn bộ consumer đã chuyển, loại bỏ hỗ trợ claim cũ theo thời hạn đã công bố và xác minh không còn token/consumer cũ.

Tiêu chí đạt gồm: consumer cũ/mới hoạt động trong cửa sổ tương thích đã định nghĩa; token sai bị từ chối; request hợp lệ không bị từ chối ngoài baseline; không có quyền truy cập vượt phạm vi; và đường rollback đã được kiểm chứng.

### 7.2. Ví dụ: thay timeout và retry của SDK

Một SDK mới thay default timeout từ 5 giây xuống 2 giây và tự retry hai lần. Nếu ứng dụng cũng có retry một lần, tổng số lần gọi có thể tăng lên nhiều hơn dự kiến. Trong môi trường thử nghiệm, dùng provider có độ trễ biến thiên và ghi số lần request thực tế ở provider.

Kiểm tra deadline end-to-end, tổng retry ở mọi tầng, idempotency của thao tác ghi, connection pool và tỷ lệ provider throttling. Nếu SDK mới không cho kiểm soát retry theo yêu cầu, cân nhắc cấu hình explicit hoặc giữ phiên bản trước cho đến khi có phương án an toàn. Đánh giá theo hành vi thực tế, không chỉ theo giá trị timeout được ghi trong file cấu hình.

## 8. Rollback, roll-forward và dữ liệu đã phát sinh

Rollback dependency không phải lúc nào cũng đơn giản. Phiên bản mới có thể đã ghi dữ liệu theo schema mới, phát event mới, cập nhật cache hoặc tạo token mà phiên bản cũ không hiểu. Cấu hình mới có thể thay đổi timeout và khiến nhiều request đã được gửi nhưng chưa rõ kết quả.

### 8.1. Điều kiện rollback

Trước rollout, xác định:

- Phiên bản/cấu hình trước đó còn được hỗ trợ và artifact có sẵn không.
- Provider mới có ghi dữ liệu hoặc tạo side effect không thể đảo ngược không.
- Consumer cũ có đọc được dữ liệu và event đã được tạo bởi phiên bản mới không.
- Secret/certificate cũ còn hiệu lực trong khoảng rollback không.
- Schema migration có thể đảo ngược hay cần roll-forward.
- Queue, cache, token và session cần xử lý thế nào khi quay lại.

Nếu rollback không an toàn, định nghĩa phương án roll-forward hoặc degraded mode. Ví dụ, giữ provider mới nhưng tắt feature flag gây lỗi, chuyển thao tác ghi sang queue hoặc giới hạn chức năng cho đến khi bản vá tương thích được triển khai.

### 8.2. Request có kết quả chưa rõ

Khi timeout xảy ra, provider có thể đã commit thao tác nhưng response bị mất. Không được mặc định timeout đồng nghĩa thao tác thất bại. Với thao tác ghi, dùng idempotency key hoặc truy vấn trạng thái theo correlation ID trước khi gửi lại. Đối soát các giao dịch đã xác nhận, đang chờ và chưa rõ kết quả.

### 8.3. Khôi phục cấu hình

Lưu config revision trước thay đổi và xác định cách đưa toàn bộ instance về revision hợp lệ. Sau rollback, kiểm tra instance đã hội tụ, connection pool được tạo lại nếu cần, secret/certificate vẫn hợp lệ và các giá trị phụ thuộc lẫn nhau được khôi phục cùng nhau.

Không xóa cấu hình mới ngay khi một số instance đã nhận nó. Giữ lịch sử revision và log áp dụng để có thể biết instance nào dùng giá trị nào tại thời điểm xảy ra lỗi.

## 9. Đo SLI/SLO trong quá trình thay đổi

Số liệu tổng thể có thể che khuất lỗi chỉ xuất hiện ở phiên bản hoặc config revision mới. Gắn telemetry với `dependency_name`, `dependency_version`, `config_revision`, `consumer_version`, `operation` và `region` khi phù hợp. Tránh đưa token, ID người dùng hoặc dữ liệu nhạy cảm vào metric label.

Các SLI hữu ích:

- Tỷ lệ request thành công theo dependency version và operation.
- p50/p95/p99 latency và connect/handshake time.
- Tỷ lệ timeout, retry, breaker open, connection reset và throttling.
- Số lần xác thực thất bại, lỗi certificate và lỗi deserialize.
- Connection pool utilization, in-flight request, queue depth và consumer lag.
- Tỷ lệ transaction thành công, duplicate side effect và reconciliation mismatch.
- Tỷ lệ instance chạy đúng config revision và thời gian hội tụ sau thay đổi.
- Thời gian phát hiện, dừng rollout, rollback/roll-forward và phục hồi.

SLO phải dựa trên chức năng nghiệp vụ và mức độ quan trọng của dependency. Ví dụ, nâng một dịch vụ định danh có thể cần giữ tỷ lệ xác thực thành công theo SLO hiện tại; nâng broker cần bảo đảm message không mất và queue lag trở lại ngưỡng trong thời hạn. Định nghĩa cửa sổ đo, population, điều kiện loại trừ và baseline trước khi bắt đầu.

Trong canary, so sánh cohort mới với cohort cũ. Dừng rollout khi cohort mới vượt error budget hoặc xuất hiện vi phạm bất biến, ngay cả khi tỷ lệ tổng thể vẫn nằm trong SLO do phần lớn lưu lượng chưa chuyển.

## 10. RTO, RPO và bằng chứng phục hồi

RTO là thời gian từ lúc kích hoạt quy trình phục hồi đến khi dịch vụ đạt lại mức hoạt động đã định nghĩa. Với thay đổi dependency, đo riêng thời gian phát hiện, dừng rollout, chuyển traffic, khôi phục phiên bản/cấu hình, khởi động kết nối, drain queue và xác minh nghiệp vụ.

RPO là lượng dữ liệu có thể mất được chấp nhận. Với dependency thay đổi schema hoặc semantics, xác minh transaction cuối cùng được xác nhận, event đã phát, message còn tồn, thao tác chưa rõ kết quả và khả năng đối soát sau rollback. Nếu provider đã ghi nhận side effect nhưng consumer chưa nhận phản hồi, phải xác định trạng thái thực tế trước khi retry.

Bằng chứng cần lưu:

- Phiên bản, artifact/image digest và config revision trước/trong/sau thay đổi.
- Contract test, integration test và kết quả verify từ provider.
- Baseline và telemetry theo cohort/version/config revision.
- Log rollout, thời điểm chuyển traffic, điều kiện dừng và quyết định của người phụ trách.
- Request ID/correlation ID, idempotency key và trạng thái giao dịch chưa rõ.
- Kết quả đối soát dữ liệu, message, cache và session.
- Thời điểm bắt đầu/kết thúc phục hồi, RTO/RPO thực tế và ngoại lệ được phê duyệt.
- Bằng chứng rằng secret/certificate cũ đã được thu hồi đúng lúc và credential mới hoạt động.

Một bài kiểm thử đạt khi dependency mới đáp ứng hợp đồng, consumer hoạt động trong ngưỡng SLO, dữ liệu không bị mất hoặc nhân đôi ngoài giới hạn đã định, và quy trình phục hồi đáp ứng RTO/RPO. Nếu cần can thiệp thủ công, ghi rõ phần thời gian đó trong RTO và lưu audit trail.

## 11. Lỗi thường gặp

- **Chỉ kiểm tra phiên bản:** bỏ qua default cấu hình thay đổi theo phiên bản.
- **Chỉ diff file cấu hình:** không kiểm tra effective config do nhiều lớp kế thừa.
- **Nâng provider trước khi consumer tương thích:** tạo khoảng thời gian API/schema mới làm consumer cũ lỗi.
- **Bật retry ở nhiều tầng:** tổng số lần gọi vượt ngân sách và gây quá tải dây chuyền.
- **Không pin artifact:** khó tái hiện lỗi hoặc quay lại phiên bản chính xác.
- **Không theo dõi config revision theo instance:** cấu hình lệch nhau nhưng metric tổng thể không thể hiện.
- **Rotate certificate/secret không có thời gian chồng lấn:** một phần client không thể xác thực.
- **Rollback binary nhưng giữ dữ liệu mới:** phiên bản cũ không hiểu schema hoặc event đã được ghi.
- **Đánh giá canary bằng tỷ lệ lỗi toàn hệ thống:** lỗi riêng của cohort mới bị che khuất.
- **Đánh dấu thành công khi chỉ khôi phục kết nối:** dữ liệu và giao dịch chưa được đối soát.

## 12. Quy trình thực hành tổng hợp

Trước khi thay đổi:

1. Xác định dependency, consumer, operation, owner và failure domain.
2. Ghi phiên bản/config hiện tại, mục tiêu, release note và effective config.
3. Xác định hợp đồng, ma trận tương thích, dữ liệu và side effect có thể phát sinh.
4. Đo baseline và đặt SLI/SLO, điều kiện dừng, RTO/RPO.
5. Chuẩn bị artifact/config rollback, runbook và phương án roll-forward.

Trong khi thay đổi:

1. Chạy contract/integration test với dữ liệu cũ, mới và trường hợp biên.
2. Canary theo cohort hoặc instance; theo dõi telemetry theo version/config revision.
3. Thay đổi một nhóm cấu hình có liên quan mỗi lần và xác minh effective config.
4. Dừng rollout khi vượt ngưỡng hoặc vi phạm bất biến; lưu quyết định và bằng chứng.

Sau thay đổi:

1. Xác minh mọi consumer, worker và instance dùng phiên bản/config được phê duyệt.
2. Đối soát transaction, event, queue và dữ liệu có kết quả chưa rõ.
3. Kiểm thử failover hoặc phục hồi trong phạm vi đã định; đo RTO/RPO thực tế.
4. Thu hồi credential cũ sau khi xác minh không còn consumer cần dùng.
5. Cập nhật runbook, dependency map, dashboard và lịch sử thay đổi.

Một dependency được nâng cấp an toàn khi nhóm hiểu rõ hợp đồng và cấu hình hiệu lực, biết consumer nào bị ảnh hưởng, triển khai có thể dừng hoặc quay lại, và có bằng chứng rằng dịch vụ lẫn dữ liệu vẫn đúng sau thay đổi. Kiểm thử phiên bản và cấu hình phải gắn với hành vi runtime, không chỉ với trạng thái cài đặt thành công.
