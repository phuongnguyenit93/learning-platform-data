# Cung cấp cơ sở dữ liệu, cache, hàng đợi và lưu trữ đối tượng theo nhu cầu

> **Chương:** Dịch vụ phụ trợ  
> **Ngữ cảnh:** Internal Developer Platform (IDP) trong Platform Engineering.  
> **Trọng tâm:** Thiết kế các dịch vụ dữ liệu dùng chung như một tập **offering tự phục vụ** có hợp đồng rõ ràng, từ cấp phát, kết nối, vận hành đến sao lưu, mở rộng và thu hồi.  
> **Phạm vi:** Cơ sở dữ liệu, cache, queue/event streaming và object storage phục vụ những golden path tạo dịch vụ, cấp tài nguyên và triển khai an toàn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao dịch vụ dữ liệu phụ trợ phải được cung cấp như **sản phẩm nội bộ có vòng đời**, chứ không phải chỉ là một nút bấm tạo tài nguyên cloud.
2. Phân biệt nhu cầu dùng **database**, **cache**, **queue/event stream** và **object storage** theo dữ liệu, ngữ nghĩa truy cập, độ trễ, độ bền và khả năng mở rộng.
3. Thiết kế service offering có scope, class/tier, quyền, quota, đầu vào/đầu ra, điều kiện READY, cam kết hỗ trợ và giới hạn rõ ràng.
4. Tổ chức tự phục vụ thông qua portal, service catalog, software template, CLI và API với workflow bất đồng bộ, idempotency, reconciliation và audit.
5. Tích hợp IAM, network isolation, secret management, encryption, data classification, backup/restore và policy-as-code tại các ranh giới đáng tin.
6. Phân chia trách nhiệm giữa application team, platform team, nhóm chuyên trách dữ liệu và nhà cung cấp managed service.
7. Thiết kế các hoạt động **day-2**: monitor, scale, rotate credentials, upgrade, backup, restore, migration, deprovision và xử lý tài nguyên mồ côi.
8. Đánh giá chi phí và giá trị bằng coverage, tỷ lệ tự phục vụ hoàn tất, time-to-ready, hoạt động hỗ trợ, tài nguyên nhàn rỗi và guardrail.
9. Thực hành chọn offering và thiết kế golden path cho ứng dụng có database, cache, queue và object storage mà không tự xây lại mọi hệ thống dữ liệu.

## 1. Tại sao cần self-service cho dịch vụ phụ trợ?

Một nhóm phát triển ứng dụng thường cần nhiều thứ hơn repository và pipeline. Một dịch vụ đặt hàng, chẳng hạn, có thể cần:

- PostgreSQL để lưu giao dịch và dữ liệu nghiệp vụ có quan hệ.
- Redis hoặc một cache phù hợp để giảm độ trễ những truy vấn đọc lặp lại.
- Queue để xử lý gửi email, lập hóa đơn hoặc tác vụ không cần hoàn thành đồng bộ trong HTTP request.
- Object storage để lưu file đính kèm, hóa đơn PDF hoặc ảnh sản phẩm.

Nếu mỗi nhu cầu đều phải gửi ticket, trao đổi kích thước, chờ cấp quyền, tìm thông tin kết nối và tự hỏi ai vận hành backup, nhóm ứng dụng khó tập trung vào logic sản phẩm. Một IDP có thể tạo ra **lộ trình chuẩn**: chọn offering, khai báo nhu cầu tối thiểu, để nền tảng cấp phát qua hệ thống sẵn có và nhận binding đủ an toàn để dùng.

Tuy vậy, tạo database chỉ là **bước đầu của vòng đời**. Nếu platform cho phép tạo tài nguyên nhưng không quản lý backup, credential, ownership, monitor, giới hạn chi phí hay xóa khi hết nhu cầu, tổ chức có thể nhận về nhiều rủi ro hơn lợi ích.

### 1.1. Bài toán sản phẩm, không chỉ bài toán API

Một trải nghiệm self-service có giá trị phải trả lời:

1. **Tôi nên chọn dịch vụ nào?** Database, cache, queue hay object storage phù hợp với job?
2. **Tôi được hỗ trợ những gì?** Environment, loại dữ liệu, công suất, vùng và class nào?
3. **Tôi cần cung cấp thông số gì?** Chỉ những thông tin người dùng có thẩm quyền quyết định.
4. **Hệ thống kiểm soát gì?** Quyền, quota, mạng, mã hóa, retention, chính sách dữ liệu.
5. **Khi nào có thể sử dụng?** Không coi HTTP 202 hoặc hạ tầng tồn tại là trạng thái READY.
6. **Ứng dụng kết nối thế nào?** Identity, secret reference, endpoint, TLS, network path, runtime configuration.
7. **Khi lỗi thì làm gì?** Trạng thái theo bước, nguyên nhân, retry an toàn, hỗ trợ.
8. **Ai chịu trách nhiệm sau khi tạo?** Backup, schema, query, message processing, cost, incident.
9. **Có thể sửa hoặc xóa không?** Scale, nâng version, rotate, restore, thu hồi và bảo toàn dữ liệu.

**Nguyên tắc:** IDP bán cho developer một **khả năng sử dụng được với trách nhiệm công khai**, không bán một đối tượng IaC vừa tạo xong.

### 1.2. Tách ba khái niệm

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Backend provider** | Hệ thống thực sự vận hành tài nguyên | Managed PostgreSQL, Redis-compatible service, message broker, object store |
| **Platform offering** | Hợp đồng tự phục vụ có giới hạn và mức hỗ trợ | PostgreSQL dev/test standard, queue xử lý background, private object bucket |
| **Service instance** | Tài nguyên được tạo cho một ứng dụng/owner cụ thể | Database **orders-dev**, queue **orders-email-dev**, bucket **orders-files-dev** |

Một provider có thể nằm sau nhiều offering khác nhau. Ví dụ dev/test có thể dùng database tiêu chuẩn có TTL, còn production yêu cầu HA, backup/restore, on-call và kiểm tra dữ liệu riêng. Không nên quảng cáo hai trường hợp như một offering nếu hợp đồng vận hành của chúng khác nhau.

## 2. Chọn đúng dịch vụ theo Jobs to Be Done

Đừng bắt đầu bằng câu hỏi “nhóm đang dùng cloud nào?” hoặc “portal cần plugin gì?”. Bắt đầu bằng tính chất dữ liệu và cách ứng dụng sử dụng nó.

| Nhu cầu | Dịch vụ khởi điểm đáng xem xét | Lý do | Câu hỏi phải làm rõ |
| --- | --- | --- | --- |
| Lưu đơn hàng, thanh toán, giao dịch có ràng buộc | **Relational database** | Truy vấn và giao dịch với ràng buộc nhất quán | Quan hệ dữ liệu, transaction, schema, restore |
| Đọc nhanh kết quả có thể tái tạo | **Cache** | Tránh lặp truy vấn/chi phí tính toán, giảm latency | TTL, eviction, stale data, cache miss |
| Chạy tác vụ nền và tách thời điểm xử lý | **Queue** | Producer không phải chờ consumer làm xong | Retry, duplicate, DLQ, thời gian xử lý |
| Phân phối chuỗi sự kiện có thể đọc lại | **Event stream/log** | Nhiều consumer, replay, phân vùng và retention | Ordering, partition, offset, retention, schema |
| Lưu file, ảnh, backup artifact hoặc dữ liệu dạng blob | **Object storage** | Đối tượng lớn, truy cập theo key, lifecycle | Quyền, versioning, retention, size, download |
| Tìm kiếm full-text, phân tích chuyên biệt | **Service chuyên biệt** có thể cần riêng | Không nhất thiết thuộc bốn offering mặc định | Nguồn dữ liệu, index, consistency, TCO |

**Cache không thay thế database nguồn** trừ khi có thiết kế dữ liệu và mức bền được xem xét cụ thể. **Queue không tự đảm bảo xử lý đúng một lần**. **Object storage không thay thế hệ thống cơ sở dữ liệu quan hệ** khi cần join và transaction. Những khác biệt này cần được giải thích ngay trong catalog.

### 2.1. Một bảng câu hỏi lựa chọn ngắn

1. Có cần transaction và ràng buộc giữa nhiều bản ghi không?
2. Dữ liệu có thể bị mất hoặc tái tạo nếu cache evict toàn bộ không?
3. Công việc có thể được thực hiện sau response HTTP không?
4. Có cần mỗi consumer nhận thông điệp riêng hay một nhóm worker cùng xử lý?
5. Có cần replay sự kiện theo thời gian hoặc nhiều nhóm đọc độc lập không?
6. Đối tượng là file/blob lớn hay record cần tìm kiếm theo nhiều thuộc tính?
7. Dữ liệu cần lưu bao lâu; có phân loại nhạy cảm hoặc yêu cầu xóa?
8. Độ trễ, thông lượng, khả dụng, RPO/RTO và chi phí chấp nhận được là gì?

Nếu nhu cầu chưa rõ, offering nên hướng tới **discovery/assisted** thay vì cho tạo một cluster tùy ý mà đội platform không có khả năng duy trì.

## 3. Kiến trúc tham chiếu của dịch vụ phụ trợ trong IDP

Tổ chức thường đã có cloud provider, IaC, Kubernetes/operator, IAM, secret manager và observability. IDP nên **tái sử dụng năng lực chuyên trách**, chỉ bổ sung một lớp hợp đồng, chính sách, điều phối và trải nghiệm cần thiết.

~~~mermaid
flowchart TB
    subgraph UX["Trải nghiệm nhà phát triển"]
      P["Developer portal / Service catalog"]
      T["Software templates"]
      C["CLI / Self-service API client"]
    end
    subgraph PLATFORM["Lớp sản phẩm IDP"]
      O["Offering catalog + eligibility"]
      V["Validation, authz, quota và policy"]
      W["Workflow, status, audit, reconciliation"]
      B["Service binding + lifecycle"]
    end
    subgraph BACKEND["Hệ thống chuyên trách"]
      I["IaC / Cloud APIs / Operators"]
      IAM["IAM / Secret manager / Network"]
      D["Managed database"]
      R["Managed cache"]
      Q["Queue / Event stream"]
      S["Object storage"]
      OBS["Monitoring / Backup / Cost"]
    end
    P --> O
    T --> O
    C --> O
    O --> V
    V --> W
    W --> I
    W --> B
    I --> D
    I --> R
    I --> Q
    I --> S
    B --> IAM
    I --> OBS
~~~

Sơ đồ là mô hình trách nhiệm, **không yêu cầu mỗi ô thành microservice**. Một bản MVP có thể dùng portal action, template và pipeline IaC đã có. Chỉ xây workflow engine riêng khi công cụ hiện tại không đáp ứng durable state, retry, audit và reconciliation đã chứng minh cần thiết.

### 3.1. Giữ nguồn sự thật ở nơi phù hợp

| Dữ liệu | Nguồn sự thật phù hợp | IDP thường nên lưu |
| --- | --- | --- |
| Trạng thái database/broker/bucket thực tế | Provider, operator hoặc hệ thống quản lý resource | Resource ID, offering ID, lifecycle refs |
| IaC desired state | Repository/state backend được quản lý có trách nhiệm | Run ID, version module, trạng thái reconcile |
| Danh tính và entitlement | IAM/SSO và policy engine | Actor, policy decision, scope được phê duyệt |
| Giá trị secret | Secret manager | Secret reference và metadata không nhạy cảm |
| Owner và dependency | Service catalog/nguồn ownership có thẩm quyền | Liên kết instance tới application và team |
| Metric/log/trace | Observability platform | Dashboard URL, correlation IDs |
| Yêu cầu self-service | Workflow/state store của IDP | Idempotency key, từng bước, error, audit |
| Cost và billing | Nguồn dữ liệu cloud/FinOps | Mapping service/team/cost-center để truy vấn |

**Đừng tạo thêm bản sao dữ liệu vận hành** nếu không có cơ chế đồng bộ và lý do rõ ràng. Một “database catalog” mới lưu khác tên/owner so với service catalog có thể làm sai chính sách quyền và trách nhiệm.

## 4. Service offering là hợp đồng, không chỉ là nhãn hiển thị

Một offering giúp người dùng biết **được làm gì, trong điều kiện nào và có thể kỳ vọng mức phục vụ nào**.

Một capability card nên có:

| Thành phần | Câu hỏi |
| --- | --- |
| Mục đích | Dịch vụ dùng cho công việc gì? |
| Đối tượng | Team, role và người dùng nào đủ điều kiện? |
| Class / tier | Dev/test nhỏ, standard production, critical production khác nhau ra sao? |
| Provider abstraction | Những thông số nào người dùng cần biết? |
| Input | Tên, owner, environment, size, region, data class, retention |
| Output | Request ID, resource ref, endpoint, identity/secret ref, status URL |
| READY | Kết quả kiểm tra nào chứng minh tài nguyên có thể dùng? |
| Guardrails | IAM, network, encryption, quota, audit, policy, owner |
| Ops contract | Backup/restore, monitoring, maintenance, SLI/SLO, support |
| Lifecycle | Scale, rotate, upgrade, export, delete, retention |
| Exclusions | Các kiểu workload, production, dữ liệu hoặc feature chưa hỗ trợ |
| Cost | Tier, quota và cách phân bổ chi phí |
| Version | Phiên bản offering/API/module, thay đổi phá vỡ tương thích |

### 4.1. Ví dụ phạm vi hai tier

*Các giá trị dưới đây là giả định để minh họa cách định nghĩa scope; không phải định mức chuẩn.*

| Thuộc tính | PostgreSQL Dev/Test | PostgreSQL Production Standard |
| --- | --- | --- |
| Mục đích | Phát triển và kiểm thử với dữ liệu đã được phép | Ứng dụng production trong phạm vi công bố |
| Vùng | Vùng dev đã chỉ định | Vùng production được phê duyệt |
| Tính sẵn sàng | Có thể chấp nhận gián đoạn bảo trì | Mục tiêu SLO cụ thể và phương án HA theo tier |
| Backup | Theo chính sách dev/test; có thể không bảo đảm PITR | Backup, PITR/restore nếu hợp đồng yêu cầu |
| Dữ liệu | Dữ liệu giả/được phép | Phân loại đã được đánh giá và áp guardrail tương ứng |
| Quyền | Identity theo team/workload | Identity tách biệt, kiểm toán và kiểm soát chặt hơn |
| Support | Giờ làm việc theo offering | On-call/incident theo mức đã công bố |
| Thu hồi | TTL/cleanup theo policy môi trường | Quy trình phê duyệt, bảo toàn dữ liệu và retention |

Không suy ra “production” tự động được HA, sao lưu liên vùng hay hỗ trợ 24/7. Những điều đó chỉ tồn tại nếu tổ chức đã thiết kế, kiểm thử và công bố.

### 4.2. Mandatory guardrail khác với recommended default

Ví dụ offering cache:

- **Bắt buộc:** identity hợp lệ, truy cập mạng có kiểm soát, quota, owner, secret không xuất hiện trong log.
- **Mặc định:** TTL 15 phút, size small, eviction policy phù hợp use case được hỗ trợ.

Người dùng có thể thay TTL hoặc size trong khoảng được phép. Đổi mặc định hợp lệ không phải ngoại lệ policy. Ngược lại, việc yêu cầu public internet access cho database private có thể bị chặn bởi policy hoặc phải được đánh giá riêng, không thể giải quyết bằng cách override template.

## 5. Offering cơ sở dữ liệu: cấp dữ liệu bền vững có trách nhiệm

Database thường mang dữ liệu có giá trị và state dài hạn. Cấp database không chỉ là tạo endpoint; cần một hợp đồng về **lưu trữ, truy cập, tính nhất quán, sao lưu, phục hồi, nâng cấp và schema**.

### 5.1. Chọn loại database theo nhu cầu

Một offering relational như PostgreSQL/MySQL phù hợp khi có quan hệ, transaction, schema và truy vấn SQL. Những nhu cầu về key-value/document hoặc hệ thống phân tán có thể cần loại database khác.

Nhóm nền tảng không nên quảng cáo “một database cho mọi workload”. Các đặc tính như transaction, index, partition, query, replica, durability và vận hành có khác biệt thật; cần chỉ rõ loại đã được kiểm thử và hỗ trợ.

### 5.2. Đầu vào cho yêu cầu database

Ví dụ các trường hợp lý:

| Trường | Mục đích | Quy tắc |
| --- | --- | --- |
| Service/owner | Truy trách nhiệm, phân bổ chi phí | Bắt buộc và xác minh qua catalog/team registry |
| Environment | Xác định quyền, mạng, tier | Chỉ nhận môi trường offering hỗ trợ |
| Engine/version | Tính tương thích ứng dụng | Chọn từ version hỗ trợ, có lịch EOL |
| Size class | VCPU/RAM hoặc gói tài nguyên | Preset trong quota |
| Storage/quota | Dung lượng lưu dữ liệu và giới hạn tăng trưởng | Có trần hoặc hướng xin mở rộng |
| Data classification | Kích hoạt guardrail dữ liệu | Không chỉ tin chuỗi tự khai nếu có nghĩa vụ cao |
| Backup/retention tier | Chọn khả năng bảo vệ dữ liệu hợp lệ | Không cho tắt kiểm soát bắt buộc |
| Region/network | Vị trí và đường kết nối | Trong vùng và mạng được phép |
| Application binding | Liên kết quyền truy cập với workload | Identity theo service và quyền tối thiểu |

Không đẩy mọi tham số low-level lên form. Những cấu hình như subnet, engine flags, endpoint discovery, monitoring preset hay maintenance defaults có thể được quyết định từ offering, trong phạm vi chính sách đã phê duyệt.

### 5.3. Điều kiện READY của database

Một provider báo instance đã “available” chưa chắc app có thể dùng. READY ở cấp offering có thể yêu cầu:

1. Instance/cluster tồn tại với engine/version đúng.
2. Network path từ workload thuộc scope đã được kiểm tra hoặc xác minh theo cơ chế phù hợp.
3. Identity/role và secret reference đã được tạo đúng; TLS được áp dụng khi yêu cầu.
4. Database/schema khởi tạo cơ bản theo phạm vi, nếu offering hứa làm.
5. Monitoring, ownership, nhãn chi phí và backup policy được gắn.
6. Có endpoint/reference và hướng kết nối.
7. Có kiểm tra truy cập an toàn bằng danh tính thích hợp; không dùng tài khoản quản trị như thông tin ứng dụng.

**READY không đồng nghĩa schema nghiệp vụ hoặc migration của ứng dụng đã chạy.** Thông thường nhóm ứng dụng sở hữu migration; nếu IDP cung cấp migration workflow thì phải công bố hợp đồng riêng.

### 5.4. Backup và restore là hai khả năng khác nhau

Một câu “có backup” chưa chứng minh khả năng phục hồi. Khi thiết kế offering, cần xác định:

- Dữ liệu nào được backup; snapshot, log và metadata nào liên quan?
- Tần suất backup và độ mới có thể khôi phục.
- Retention và nơi lưu, encryption và quyền truy cập backup.
- Khả năng Point-in-Time Recovery (PITR) nếu được hỗ trợ.
- Ai được yêu cầu restore và ai phê duyệt với dữ liệu production.
- Có thể restore sang instance khác để kiểm tra mà không ghi đè dữ liệu hiện tại không?
- Bao lâu cần diễn tập restore; bằng chứng thành công ở đâu?
- RPO/RTO mục tiêu là gì, đo và kiểm tra như thế nào?

\[
RPO = \text{mức mất dữ liệu tối đa được chấp nhận tính theo thời gian}
\]

\[
RTO = \text{thời gian tối đa mong muốn để khôi phục dịch vụ sau sự cố}
\]

RPO/RTO là **mục tiêu phục hồi**, không phải tự động được đảm bảo chỉ vì chọn managed database hoặc bật backup. Công bố chúng theo workload/tier và kiểm chứng bằng restore drill.

### 5.5. Các vấn đề day-2 riêng của database

- Schema migration và khả năng tương thích khi rolling deploy.
- Connection pooling và giới hạn connection; tránh mỗi pod tạo pool vô hạn.
- Index/slow queries, lock contention và capacity.
- Scale storage/compute, replicas và các tác động tới lag.
- Upgrade engine và thời gian bảo trì.
- Rotate credential không làm ngắt ứng dụng quá mức.
- Phân quyền schema/database, tránh ứng dụng dùng role admin.
- Restore, export/import và xóa có quy trình tránh mất dữ liệu.

Một golden path tốt cung cấp tài liệu và tín hiệu vận hành tối thiểu cho những việc này, thay vì dừng hỗ trợ ngay sau provisioning.

## 6. Offering cache: giảm độ trễ nhưng không hứa sai về độ bền

Cache thường giữ dữ liệu **có thể tái tạo**, nhằm giảm tải database hoặc tăng tốc truy cập. Nó có những rủi ro đặc thù: stale data, cache stampede, miss, eviction và tăng tải nguồn khi cache lỗi.

### 6.1. Những câu hỏi về ngữ nghĩa

| Câu hỏi | Ý nghĩa thiết kế |
| --- | --- |
| Dữ liệu có thể tái tạo không? | Nếu không, cần xem xét hệ thống lưu trữ bền khác |
| Cache-aside, write-through hay chiến lược khác? | Ai chịu trách nhiệm đồng bộ và invalidation? |
| TTL và freshness yêu cầu? | Dữ liệu cũ được chấp nhận trong bao lâu? |
| Khi miss thì làm gì? | Đọc lại nguồn và giới hạn tải như thế nào? |
| Khi cache không sẵn sàng? | Fallback, degrade hay chặn request? |
| Cần bao nhiêu key, kích thước và throughput? | Chọn size class và quota |
| Có dùng cache cho session hoặc lock? | Phải làm rõ tính nhất quán, durability và failure semantics |

### 6.2. Mặc định và guardrail

Một offering cache dev/test có thể định nghĩa:

- Size preset nhỏ và giới hạn số instance/team.
- Network private, IAM hoặc credential theo engine.
- Encryption và secret management phù hợp.
- TTL gợi ý cho dữ liệu có thể tái tạo.
- Eviction policy được công bố.
- Endpoint, dashboard hit/miss, memory utilization và error.
- Cách xóa/reset cache và giới hạn hỗ trợ.

**TTL và eviction không thay thế quy tắc dữ liệu nguồn.** Cần nêu rõ nếu một engine có persistence/replication khác nhau giữa các tier. Không gọi cache là nơi lưu dữ liệu có độ bền tương đương database trừ khi offering thực sự cam kết các đặc tính đó và ứng dụng thiết kế theo chúng.

### 6.3. READY và trách nhiệm sau cấp phát

Cache READY khi tài nguyên dùng được trong scope, network/identity đúng, endpoint được cung cấp và kiểm tra kết nối đạt. Nhưng việc **đúng đắn của dữ liệu cache** thuộc thiết kế ứng dụng: lựa chọn key, invalidation, chống thundering herd, xử lý miss/fallback và hạn chế cache poisoning.

Nền tảng có thể cung cấp SDK/template gợi ý retry và timeout an toàn, nhưng không thể tự bảo đảm dữ liệu nghiệp vụ không stale nếu ứng dụng không có chiến lược invalidation.

### 6.4. Ví dụ cache-aside

~~~text
function loadProduct(productId):
    value = cache.get("product:" + productId)
    if value exists:
        return value

    value = database.getProduct(productId)
    if value exists:
        cache.set("product:" + productId, value, ttl=300s)
    return value

function updateProduct(productId, change):
    database.updateProduct(productId, change)
    cache.delete("product:" + productId)
~~~

Đây chỉ là minh họa. Trong hệ thống có concurrency, việc invalidation sau write vẫn có thể xuất hiện race và dữ liệu stale; thiết kế thực tế cần cân nhắc thứ tự commit, cache version, TTL, retry và consistency theo yêu cầu nghiệp vụ.

## 7. Offering hàng đợi và event stream: tách producer khỏi consumer

Message queue hỗ trợ công việc bất đồng bộ: producer tạo message, consumer nhận và xử lý. Event stream thường tập trung vào chuỗi sự kiện có partition/offset, retention và khả năng nhiều consumer đọc lại tùy công nghệ.

Đừng dùng chung từ “queue” để che giấu khác biệt giữa:

- **Work queue:** Một đơn vị công việc thường được một worker trong nhóm xử lý; có retry/visibility timeout hoặc ack phù hợp.
- **Pub/sub:** Một event được phân phối tới nhiều subscriber theo mô hình provider hỗ trợ.
- **Event stream/log:** Consumer có thể theo dõi offset, replay trong thời hạn lưu và xử lý event có partition.

### 7.1. Hợp đồng phải nói rõ delivery semantics

| Khía cạnh | Câu hỏi bắt buộc |
| --- | --- |
| Delivery guarantee | At-most-once, at-least-once hay bảo đảm cụ thể nào theo provider/tier? |
| Duplication | Consumer cần idempotent hoặc deduplication không? |
| Ordering | Theo message, group/partition hay không được bảo đảm? |
| Ack/visibility | Khi nào message coi là xử lý xong; khi worker lỗi ra sao? |
| Retry | Backoff, số lần thử, retryable lỗi nào? |
| Dead-letter | Khi nào chuyển DLQ; ai theo dõi và replay? |
| Retention | Message còn trong hệ thống bao lâu? |
| Payload | Giới hạn kích thước, schema/version, dữ liệu nhạy cảm? |
| Throughput | Tốc độ publish/consume, burst và backpressure? |
| Consumer ownership | Ai vận hành worker, lag và lỗi nghiệp vụ? |

Nhiều hệ thống có tính năng “exactly-once” trong phạm vi hoặc thao tác nhất định, nhưng **không nên suy ra toàn bộ side effect nghiệp vụ luôn xử lý chính xác một lần**. Ví dụ nhận event hai lần có thể làm gửi email hai lần nếu ứng dụng không idempotent.

### 7.2. Một offering queue an toàn

Ví dụ giả định:

- Tạo queue theo namespace/team và môi trường.
- Có chính sách publish/consume tách quyền.
- Có retention, timeout, retry và DLQ mặc định trong giới hạn hỗ trợ.
- Có metric depth, oldest age, processing failures và DLQ count.
- Có quota, cảnh báo và nhãn chi phí.
- Có hướng xử lý poison message và replay dưới sự kiểm soát.
- Dùng HTTPS/TLS hoặc đường truyền được bảo vệ theo provider.
- Không đặt toàn bộ payload nhạy cảm trong telemetry.

Đội ứng dụng sở hữu **ngữ nghĩa xử lý thông điệp**: idempotency key, kiểm soát side effect, sự tương thích schema và cách xử lý lỗi nghiệp vụ. Đội nền tảng sở hữu offering, quyền, tích hợp, tình trạng broker/queue trong phạm vi hợp đồng.

### 7.3. Thiết kế consumer idempotent

~~~text
function handle(message):
    if processedStore.has(message.eventId):
        acknowledge(message)
        return

    beginTransaction()
    if not processedStore.has(message.eventId):
        applyBusinessChange(message)
        processedStore.save(message.eventId)
    commitTransaction()
    acknowledge(message)
~~~

Pseudocode giả định một nơi lưu dấu idempotency và thay đổi nghiệp vụ có thể cùng transaction. Nếu không, cần thiết kế phù hợp (ví dụ transactional outbox/inbox), xử lý ack sau commit và chấp nhận retry có kiểm soát.

### 7.4. Đừng mặc định “database write + publish queue” là atomic

Một luồng xử lý đặt hàng:

1. Lưu order vào database.
2. Publish event **OrderCreated** lên broker.

Nếu bước 1 thành công, bước 2 thất bại, hệ thống có đơn hàng nhưng không có event. Nếu publish trước commit, consumer có thể thấy event mà order chưa được ghi. Khi yêu cầu nhất quán giữa state và event, có thể dùng **transactional outbox**: ghi order và outbox record trong cùng database transaction; một worker xuất bản event từ outbox, có retry và idempotency.

Đây là pattern ở cấp ứng dụng; IDP có thể cung cấp template, tài liệu và tích hợp queue, nhưng **không tự tạo bảo đảm atomic xuyên các dịch vụ** chỉ vì cấp queue tự động.

## 8. Offering lưu trữ đối tượng: quản lý blob và vòng đời dữ liệu

Object storage thích hợp cho file, ảnh, tài liệu, backup artifact, dữ liệu dạng blob và các đối tượng truy cập theo key. Nó không mặc nhiên có ngữ nghĩa filesystem POSIX hoặc relational database.

### 8.1. Điều cần hiểu trước khi tạo bucket/container

- **Dữ liệu nào?** Ảnh sản phẩm, hóa đơn, log artifact hay dữ liệu người dùng?
- **Ai đọc/ghi?** Workload identity, nhóm ứng dụng, external consumer?
- **Public hay private?** Mặc định private và chỉ mở theo chính sách.
- **Kích thước và lưu lượng?** Dung lượng trung bình, object size, request rate.
- **Retention và deletion?** TTL, lifecycle tiering, legal hold hoặc yêu cầu xóa.
- **Versioning?** Có cần khôi phục phiên bản cũ không; chi phí version cũ?
- **Encryption/key management?** Ai quản lý key và quyền giải mã?
- **Data locality?** Region, cross-region replication và yêu cầu pháp lý.
- **Download/upload?** Direct-to-object-store, presigned URL hay proxy qua app?
- **Consistency?** Provider có bảo đảm gì cho read/list sau write hoặc delete? Không suy từ một engine sang mọi provider.

### 8.2. Mặc định an toàn cho object storage

Một offering private bucket dev/test thường nên có:

- Public access bị chặn theo policy mặc định.
- Owner/service identity rõ, quyền chỉ đọc/ghi đúng prefix hoặc bucket.
- Encryption at rest và transport theo tiêu chuẩn áp dụng.
- Vùng triển khai thuộc phạm vi hỗ trợ.
- Versioning và retention theo nhu cầu/tier; không ép mọi bucket giữ vô hạn.
- Lifecycle rules để chuyển hoặc xóa object quá hạn theo chính sách.
- Quota/giới hạn chi phí và metric storage/request.
- Audit cho thao tác quản trị và truy cập khi yêu cầu.
- Đường thu hồi bucket có kiểm soát, không xóa nhầm dữ liệu production.

**Quyền chia sẻ file không đồng nghĩa biến bucket thành public.** Một presigned URL có thể cho phép truy cập giới hạn theo hành động và thời hạn, nhưng cần lưu ý phạm vi quyền, thời hạn hiệu lực và khả năng URL bị chia sẻ. URL có chữ ký không thay thế kiểm tra quyền người dùng trong ứng dụng.

### 8.3. READY của object storage

Đối với offering private bucket, READY có thể nghĩa là bucket đã tạo trong region đúng, policy truy cập áp dụng, encryption/lifecycle được cấu hình, app identity có quyền cần thiết và thử truy cập đúng phạm vi thành công. Không nhất thiết phải upload dữ liệu thật của người dùng để kiểm tra; có thể dùng object kiểm thử an toàn, thu hồi sau khi xác minh.

Đội ứng dụng chịu trách nhiệm nội dung, tên key, phân loại dữ liệu, quy trình xóa nghiệp vụ, xử lý file không tin cậy và chính sách truy cập ở lớp business. Nền tảng chịu trách nhiệm cấu hình bucket, IAM, lifecycle offering, log/audit và tình trạng hạ tầng theo cam kết.

### 8.4. Những bẫy đặc thù

| Bẫy | Hệ quả | Kiểm soát |
| --- | --- | --- |
| Bucket công khai ngoài ý định | Rò rỉ dữ liệu | Block public access, policy kiểm tra ở provider |
| Object cũ không bao giờ hết hạn | Cloud cost tăng, retention vượt mục đích | Lifecycle, TTL và review dữ liệu |
| Versioning bật nhưng không dọn version cũ | Dung lượng tăng ngầm | Retention riêng cho versions/delete markers |
| App dùng credential admin | Vượt quyền toàn bucket hoặc account | Workload identity, quyền tối thiểu theo action/prefix |
| Proxy mọi file qua app | Tăng tải và chi phí compute/egress | Cân nhắc direct upload có kiểm soát |
| Xóa bucket khi còn dữ liệu quan trọng | Mất dữ liệu khó phục hồi | Approval, data lifecycle, delete protection |
| Dùng object listing như transaction database | Race/consistency/atomicity không phù hợp | Thiết kế state/index theo dữ liệu và provider guarantees |

## 9. Một service catalog rõ ràng cho bốn nhóm dịch vụ

Trong portal, mỗi offering nên giúp lập trình viên **so sánh đúng chức năng và giới hạn**, không chỉ thấy tên công cụ.

| Offering | Khi chọn | Khi không chọn | Metadata quan trọng |
| --- | --- | --- | --- |
| Relational DB | Dữ liệu transaction, schema, SQL | Cache tạm hoặc lưu blob khối lượng lớn | Engine, version, storage, backup, RPO/RTO, connection |
| Cache | Giá trị đọc lặp, có thể tái tạo, độ trễ thấp | Dữ liệu bắt buộc không mất khi eviction | TTL, eviction, size, hit/miss, persistence tier |
| Work Queue | Tác vụ nền, retry, decoupling | Cần query database hoặc atomic write+publish mặc định | Retry, DLQ, retention, ordering, visibility |
| Event Stream | Nhiều consumer, log sự kiện, replay | Tác vụ đơn giản không cần lưu/replay event lâu | Partition, offset, schema, retention, lag |
| Object Storage | File/blob, artifact, upload/download | Transaction record và quan hệ SQL | Region, encryption, access policy, lifecycle |

### 9.1. Offering và instance không nên bị lẫn trong catalog

Một **offering** có thể là “PostgreSQL Dev Standard”. Một **instance** là “postgresql/orders-dev-01” thuộc team-orders và được tạo từ offering đó. Thông tin instance nên có:

- Owner và application/workload liên quan.
- Môi trường, data class, cost center và resource ref.
- Trạng thái READY/DEGRADED/DELETING và event gần nhất.
- Phiên bản offering/module/engine và đường nâng cấp.
- Link dashboard, runbook, support và chi phí.
- Ngày tạo, expiration/TTL và policy bảo vệ.
- Phạm vi backup/restore, retention và cách yêu cầu thay đổi.

Đừng đưa endpoint, tên user hoặc secret value nhạy cảm lên trang catalog rộng rãi. Chỉ hiển thị metadata phù hợp theo quyền; secret luôn qua cơ chế quản lý danh tính/bí mật.

## 10. Hợp đồng self-service API và trạng thái bất đồng bộ

Provision database hoặc broker có thể mất nhiều phút. Một API phù hợp trả request ID và status URL thay vì giữ kết nối HTTP mở tới khi mọi bước hoàn tất.

### 10.1. Request giả định cho database

~~~http
POST /v1/data-services
Idempotency-Key: team-orders-postgres-dev-2026-001
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "offeringId": "postgresql-dev-standard",
  "serviceId": "order-api",
  "ownerTeam": "team-orders",
  "environment": "dev",
  "region": "approved-dev-region",
  "size": "small",
  "dataClassification": "test"
}
~~~

**Payload là ví dụ thiết kế**, không phải API của một sản phẩm thực. Credential cần được lưu/truyền theo chuẩn bảo mật; không đưa token mẫu này vào log hoặc tài liệu thực như một giá trị dùng được.

### 10.2. Phản hồi đã tiếp nhận

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req-data-201
Content-Type: application/json

{
  "requestId": "req-data-201",
  "state": "PENDING",
  "offeringId": "postgresql-dev-standard",
  "statusUrl": "/v1/requests/req-data-201"
}
~~~

**202 Accepted không phải READY.** IDP phải xác nhận kết quả từ provider và các bước kiểm soát trước khi báo hoàn tất.

### 10.3. Trạng thái READY có binding an toàn

~~~json
{
  "requestId": "req-data-201",
  "state": "READY",
  "resourceId": "db-orders-dev-01",
  "serviceId": "order-api",
  "binding": {
    "kind": "postgresql",
    "endpointReference": "internal/db-orders-dev-01",
    "credentialReference": "secrets/team-orders/db-orders-dev-01",
    "workloadIdentity": "workload/team-orders/order-api",
    "tlsRequired": true
  },
  "operations": {
    "dashboardUrl": "https://observe.example.org/db/orders-dev-01",
    "documentationUrl": "https://docs.example.org/data/postgresql-dev",
    "supportRoute": "platform-data-support"
  }
}
~~~

Không đưa mật khẩu, access key hoặc secret plaintext vào payload. **Reference** vẫn có thể là thông tin nhạy cảm ở một số môi trường; cần áp authorization trước khi trả.

### 10.4. Lỗi có thể xử lý

~~~json
{
  "requestId": "req-data-201",
  "state": "FAILED",
  "failedStep": "network-access-validation",
  "error": {
    "code": "NETWORK_POLICY_DENIED",
    "message": "Workload khong thuoc network scope duoc phep",
    "retryable": false,
    "remediation": "Chon environment duoc ho tro hoac xin danh gia network policy"
  },
  "createdResourceReferences": [
    "db-orders-dev-01"
  ],
  "cleanupState": "PENDING_RECONCILIATION"
}
~~~

Người dùng cần biết có phần tài nguyên đã tạo hay chưa, ai chịu trách nhiệm cleanup và có nên retry không. Không trả trực tiếp stack trace, thông tin mạng nội bộ quá chi tiết hoặc dữ liệu bí mật cho mọi client.

### 10.5. Hợp đồng trạng thái

| Trạng thái | Ý nghĩa | Hành động khả dĩ |
| --- | --- | --- |
| **PENDING** | Được nhận, đang chờ xử lý | Theo dõi request ID |
| **VALIDATING** | Đang kiểm tra entitlement, quota, policy | Chờ hoặc nhận yêu cầu bổ sung |
| **PROVISIONING** | Gọi IaC/provider | Theo dõi tiến trình, không gửi trùng |
| **BINDING** | Tạo identity, network, secret reference | Kiểm tra quyền và connectivity |
| **READY** | Đạt điều kiện dùng được theo offering | Ứng dụng sử dụng service binding |
| **FAILED** | Một bước đã thất bại | Xem remediation, retry có kiểm soát |
| **DEGRADED** | Tài nguyên tồn tại nhưng chất lượng suy giảm | Xem incident/runbook và phạm vi tác động |
| **DELETING** | Đang thu hồi theo quy trình | Chờ kết quả, bảo toàn dữ liệu theo chính sách |
| **DELETED** | Resource đã thu hồi, metadata/audit theo retention | Không tiếp tục dùng binding |

Không phải API nào cũng cần mọi trạng thái này. Điều quan trọng là hợp đồng **nhất quán**, có mốc chốt kết quả và không giấu thất bại một phần.

## 11. Idempotency, reconciliation và quản lý lỗi một phần

Một workflow cấp dịch vụ dữ liệu có thể đi qua nhiều hệ thống và tạo tài nguyên có chi phí thực. Nếu timeout giữa các bước, retry mù quáng dễ tạo **database/bucket/queue trùng**, quyền thừa hoặc secret không có owner.

### 11.1. Idempotency

Ví dụ một developer gửi yêu cầu tạo PostgreSQL, trình duyệt timeout rồi gửi lại. Nếu cùng Idempotency-Key và cùng payload hợp lệ, server nên trả cùng kết quả/yêu cầu đã ghi nhận trong cửa sổ idempotency của hợp đồng thay vì tạo database mới.

Cần:

- Định nghĩa phạm vi key theo actor/team/operation.
- Chống dùng cùng key với payload khác.
- Lưu request-resource mapping bền vững đủ thời gian.
- Kiểm tra quyền ở mỗi lần truy cập kết quả.
- Xử lý các retry sau timeout nhưng thao tác provider đã thành công.

### 11.2. Reconciliation

**Reconciliation** là đối chiếu desired state của offering/request với trạng thái thực tế của provider. Ví dụ workflow ghi “PROVISIONING” nhưng database thực tế đã tạo xong và binding chưa hoàn tất; hệ thống cần tiếp tục từ bước phù hợp, không tạo thêm một instance.

Có thể dùng IaC state, operator/controller hoặc workflow engine có reconciliation sẵn. Không cần tự viết một engine mới nếu công cụ hiện có đủ đáp ứng.

### 11.3. Lỗi một phần và bù trừ

Một quy trình có thể tạo instance thành công, nhưng secret binding thất bại. Nhiều bước không thể rollback như transaction của một database:

- Giữ instance trong trạng thái **UNBOUND / FAILED** và cho resume an toàn.
- Hoặc xóa instance nếu chưa có dữ liệu, không vi phạm retention và đã được phép.
- Với dữ liệu production hoặc có người dùng tạo dữ liệu, không tự xóa khi retry bị lỗi.
- Ghi lại những artifact đã tạo, người chịu trách nhiệm và thời hạn xử lý.

Quy tắc cleanup phải dựa trên **mức rủi ro dữ liệu**, không chỉ “rollback mọi thứ khi có lỗi”.

### 11.4. Sơ đồ workflow

~~~mermaid
flowchart TD
    A["Nhận request + idempotency"] --> B["Authn/Authz và eligibility"]
    B --> C["Validate input + quota + data policy"]
    C -->|Denied| R["Từ chối + remediation"]
    C -->|Allowed| D["Tạo IaC/provider resource"]
    D --> E{"Provider sẵn sàng?"}
    E -->|Chưa| F["Retry/backoff hoặc reconcile"]
    F --> E
    E -->|Không thể hoàn tất| G["FAILED + partial resource inventory"]
    E -->|Có| H["Identity + network + secret binding"]
    H --> I{"Kết nối/điều kiện READY đạt?"}
    I -->|Không| G
    I -->|Có| J["Register instance + monitor + audit"]
    J --> K["READY + refs + runbook"]
    G --> L["Resume / compensate / support"]
~~~

Mũi tên retry trong sơ đồ mang tính khái niệm; thực tế phải có **giới hạn lần thử, timeout và xử lý dead-letter/stuck state** để không tạo vòng lặp vô hạn.

## 12. IAM, network, secrets và phân loại dữ liệu

Một self-service workflow không thể chỉ dựa vào việc form ẩn bớt tùy chọn. Các điểm thực thi đáng tin phải kiểm soát truy cập, mạng, dữ liệu và vòng đời.

### 12.1. Identity và quyền tối thiểu

- Developer được xác thực qua SSO hoặc hệ thống danh tính đã được tổ chức quản lý.
- IDP kiểm tra quyền tạo/sửa/xóa ở cấp offering, owner, môi trường và quota.
- Workload nhận identity riêng để truy cập tài nguyên; không dùng credential quản trị chung.
- Quyền publish/consume của queue tách riêng; quyền read/write/delete của object storage tách riêng.
- Database role ứng dụng khác role quản trị hoặc migration khi hợp đồng yêu cầu.
- Khi thu hồi quyền, cần kiểm tra binding và credential còn hiệu lực nào tồn tại.

### 12.2. Mạng và kết nối

Một database private READY có nghĩa app thuộc phạm vi hỗ trợ **có đường kết nối đã kiểm chứng**, không có nghĩa database mở ra internet.

- Cấp quyền truy cập mạng theo workload/environment hoặc phân đoạn đã phê duyệt.
- Dùng TLS khi policy yêu cầu; xác thực certificate/server phù hợp.
- Không coi “nằm trong cùng cluster” là bằng chứng đủ an toàn.
- Tách dev/test và production theo kiến trúc/guardrail tổ chức.
- Giới hạn egress/ingress và tích hợp DNS/service discovery.
- Đảm bảo kiểm tra kết nối không vô tình dùng tài khoản admin hoặc bypass policy.

### 12.3. Quản lý secret và credential rotation

- Ưu tiên workload identity/short-lived credentials nếu provider hỗ trợ và phù hợp.
- Nếu cần password/token, tạo và giữ trong secret manager; ứng dụng truy cập thông qua cơ chế được phê duyệt.
- Không đưa secret vào catalog, response API, ticket hoặc logs.
- Có owner cho việc rotate, revoke và xử lý consumer cũ.
- Cân nhắc dual credentials/overlap khi ứng dụng cần chuyển không downtime.
- Sau revoke hoặc xóa resource, thu hồi binding và kiểm tra tài khoản bị bỏ lại.

### 12.4. Chính sách theo phân loại dữ liệu

Một offering production chứa dữ liệu nhạy cảm có thể cần mã hóa, vùng lưu, backup retention, audit, xóa theo quyền và phê duyệt khác với offering dev dùng dữ liệu giả.

IDP phải hỏi hoặc suy ra đúng ngữ cảnh, kiểm tra policy **ở server/provider**, ghi dấu kiểm toán và phân luồng trường hợp ngoài phạm vi. Không mặc định một trường dropdown do người dùng tự chọn là chứng minh pháp lý/tuân thủ.

### 12.5. Ma trận guardrail

| Dịch vụ | Rủi ro thường gặp | Guardrail nền tảng |
| --- | --- | --- |
| Database | Exposed endpoint, role admin, mất dữ liệu | Private network, least privilege, backup tier, restore test |
| Cache | Mở port, chứa dữ liệu nhạy cảm, suy giảm nguồn khi miss | Private access, memory quota, TTL, monitor |
| Queue/stream | Publish/consume trái quyền, message tồn lâu, poison message | Entitlement, DLQ/retry, retention, audit |
| Object storage | Public bucket, leak link, retention sai | Block public access, scoped identity, lifecycle, encryption |
| Mọi loại | Resource không có owner, chi phí tăng, không có đường xóa | Owner required, quota, tags, expiry, lifecycle |

## 13. Service binding: từ “đã tạo resource” tới “ứng dụng dùng được”

Trong một IDP, **service binding** mô tả cách một application hoặc workload nhận quyền và thông tin kết nối tới service instance.

Binding tốt:

1. Liên kết **application/service ID**, **resource ID** và **owner**.
2. Chỉ cấp quyền cho workload identity được phép ở environment đúng.
3. Cung cấp endpoint/configuration reference, không phát tán secret.
4. Tự động thiết lập hoặc kiểm tra network policy.
5. Cho phép ứng dụng xác minh kết nối bằng cách an toàn.
6. Hiển thị trạng thái binding và lỗi có thể khắc phục.
7. Hỗ trợ đổi quyền, rotate credentials, rebind khi scale hoặc chuyển môi trường.
8. Thu hồi binding khi ứng dụng hoặc instance ngừng sử dụng.

### 13.1. Ví dụ binding không chứa credential

~~~yaml
apiVersion: platform.example.org/v1
kind: ServiceBinding
metadata:
  name: order-api-postgresql-dev
spec:
  application: order-api
  ownerTeam: team-orders
  environment: dev
  resourceRef: db-orders-dev-01
  identityRef: workload/team-orders/order-api
  connection:
    endpointRef: internal/db-orders-dev-01
    secretRef: secrets/team-orders/db-orders-dev-01
    tls: required
  permissions:
    - connect
    - read-write-application-schema
  lifecycle:
    revokeOnApplicationDeletion: true
~~~

Đây là **schema khái niệm**, không phải một Kubernetes CRD hoặc chuẩn Service Binding API được khẳng định là có sẵn. Nếu tổ chức đã dùng một chuẩn binding phù hợp, nên tận dụng thay vì tạo thêm mô hình riêng.

### 13.2. Đừng tạo database credential bằng cách chép password vào pipeline

Một anti-pattern:

~~~text
# Không nên:
create database -> print password to CI log
-> paste password into repository environment file
-> share password in team chat
~~~

Luồng phù hợp hơn:

~~~text
create resource -> create least-privilege identity
-> store/refer credential in managed secret system
-> bind workload identity and network scope
-> validate access -> return references and documentation
~~~

Các secret reference và endpoint cũng cần được hiển thị theo quyền, nhưng quan trọng là giá trị bí mật **không phải output thông thường của API cấp tài nguyên**.

## 14. Golden path mẫu: tạo dịch vụ HTTP cùng data dependencies

Giả sử developer tạo ứng dụng **order-api** ở môi trường dev, cần PostgreSQL, queue background và object storage; cache là lựa chọn tùy nhu cầu. Một golden path có thể:

1. Khởi tạo repository, pipeline và metadata owner từ template.
2. Kiểm tra quyền, loại dữ liệu và scope của mỗi offering.
3. Cấp PostgreSQL dev theo size và backup policy phù hợp.
4. Cấp queue xử lý email với retry, DLQ và quyền publish/consume.
5. Cấp bucket private cho tài liệu thử nghiệm, lifecycle TTL và scoped access.
6. Tạo binding từ service identity tới từng resource; không in credential.
7. Deploy ứng dụng dùng configuration refs, chạy smoke test.
8. Đưa instance/resource refs vào service catalog và liên kết dashboard/runbook.
9. Trả trạng thái READY khi các điều kiện bắt buộc đã đạt; nếu một dependency lỗi, báo partial failure và cách resume/cleanup.
10. Theo dõi cost, quota, ownership và xóa tài nguyên dev theo chính sách khi không còn dùng.

~~~mermaid
flowchart TD
    A["Developer: Create order-api"] --> B["Template HTTP + owner + policy"]
    B --> C["PostgreSQL Dev"]
    B --> D["Work Queue + DLQ"]
    B --> E["Private Object Bucket"]
    B -. "Khi có nhu cầu" .-> F["Cache"]
    C --> G["Workload identity + bindings"]
    D --> G
    E --> G
    F --> G
    G --> H["Build / deploy / health check"]
    H --> I["Catalog + dashboard + runbook"]
    I --> J["READY + lifecycle + support"]
~~~

Nếu queue không thể cấp phát, có thể đánh dấu **FAILED/PARTIALLY_READY** thay vì cho rằng dịch vụ đã hoàn tất. Hợp đồng cần nêu dependency nào bắt buộc, dependency nào tùy chọn và khi nào có thể sử dụng an toàn ở trạng thái suy giảm.

### 14.1. Tại sao không tự xây lại database, cache và broker?

Các hệ thống chuyên trách có trách nhiệm phức tạp: replication, durability, backup, patching, network, security, performance tuning và incident response. Đội platform nên cân nhắc sử dụng **managed services, operators hoặc công cụ đang có** rồi bổ sung:

- Service catalog và offering có phạm vi rõ.
- Template và API nhận intent người dùng.
- Guardrail, entitlement và quota.
- Workflow provisioning + binding.
- Trạng thái, kiểm toán, quan sát và lifecycle.

Chỉ tự vận hành hoặc xây thành phần mới khi nhu cầu, rủi ro, chi phí và năng lực vận hành đã được chứng minh. “Portal có nút Create Database” không có nghĩa đội platform phải tự viết database server.

## 15. Day-2 operations: trách nhiệm bắt đầu sau khi READY

Với dịch vụ dữ liệu có trạng thái, **ngày cấp phát xong không phải ngày kết thúc trách nhiệm**. Một offering self-service phải nói rõ những hoạt động người dùng có thể thực hiện, hoạt động cần phê duyệt và hoạt động do đội vận hành thực hiện.

| Hoạt động | Database | Cache | Queue/Stream | Object storage |
| --- | --- | --- | --- | --- |
| Theo dõi sức khỏe | CPU, storage, connection, replication, query | Memory, hit/miss, eviction, latency | Depth/lag, age, retry, DLQ | Requests, errors, storage, egress |
| Scale | Compute/storage/replicas theo tier | Memory/nodes/shards khi hỗ trợ | Consumer, partitions/throughput khi thích hợp | Capacity phần lớn đàn hồi, kiểm soát throughput/chi phí |
| Backup/restore | Rất quan trọng theo data tier | Tùy durability và vai trò cache | Retention/replay theo công nghệ | Versioning/replication/restore theo policy |
| Rotate credential | DB roles, workload identity | Access key/identity theo engine | Producer/consumer identity | IAM keys/role, signed URLs |
| Upgrade | Engine và schema compatibility | Engine/protocol/client | Broker/client/schema và message version | SDK/API/configuration |
| Xử lý dữ liệu lỗi thời | Retention, archival, delete | TTL, eviction, invalidation | DLQ/replay, retention | Lifecycle rules, delete/version cleanup |
| Deprovision | Cần bảo vệ dữ liệu | Clear và revoke binding | Drain/retention/consumer impact | Xử lý object, version, retention/hold |

### 15.1. Một lifecycle hữu ích

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Provisioning: Allowed
    Validating --> Rejected: Policy denied
    Provisioning --> Binding: Provider available
    Provisioning --> Failed: Provisioning error
    Binding --> Ready: Access + checks passed
    Binding --> Failed: Binding error
    Ready --> Updating: Scale / rotate / upgrade
    Updating --> Ready: Reconciled
    Updating --> Degraded: Partial impact
    Ready --> Degraded: Incident
    Degraded --> Ready: Recovery verified
    Failed --> Provisioning: Safe resume
    Ready --> Deleting: Approved deprovision
    Degraded --> Deleting: Approved deprovision
    Deleting --> Deleted: Cleanup verified
    Deleted --> [*]
~~~

Không phải mọi provider hỗ trợ mọi chuyển trạng thái. Cần định nghĩa chi tiết cách xử lý **yêu cầu hủy khi đang provisioning**, instance chưa binding, resource có dữ liệu hoặc job restore đang chạy.

### 15.2. Deprovision không thể là một lệnh xóa mù

Trước khi xóa tài nguyên:

1. Xác minh người yêu cầu có quyền xóa và instance thuộc đúng owner/environment.
2. Xác định dữ liệu có phân loại, retention, legal hold hoặc quy trình phê duyệt không.
3. Kiểm tra service bindings và consumers còn dùng.
4. Với queue/stream, quyết định xử lý message còn tồn và DLQ.
5. Với database, quyết định snapshot/export/backup cuối theo hợp đồng.
6. Với object storage, xét version cũ và lifecycle/delete markers; bucket có thể không xóa được khi còn object.
7. Thu hồi quyền, secret, network, catalog refs và alert sau khi provider hoàn tất.
8. Ghi audit cùng kết quả, chi phí hoặc tài nguyên còn treo.

Một queue dev có thể xóa tự động theo TTL; một database production chứa dữ liệu nghiệp vụ không thể áp cùng quy tắc. **Self-service deletion** cần phân tầng quyền và rủi ro không kém self-service creation.

### 15.3. Rotation và upgrade là những hành trình sản phẩm

Nếu provider thay đổi secret, engine version hoặc endpoint, consumer ứng dụng có thể ngừng kết nối. Offering nên công bố:

- Có hỗ trợ zero-downtime rotate hay không và điều kiện.
- Thời hạn công bố trước khi upgrade.
- Version hỗ trợ, thời điểm EOL và mức tương thích.
- Khả năng thử upgrade ở dev/test.
- Backout, restore hoặc migration khi rollback không khả thi.
- Người thực hiện, kênh hỗ trợ và mức ảnh hưởng.

Đo cả tỷ lệ upgrade hoàn tất và số dịch vụ chưa chuyển, không chỉ số phiên bản mới đã có.

## 16. Mức dịch vụ, reliability và phục hồi

Một managed service có thể có cam kết riêng của nhà cung cấp, nhưng **IDP không thể mặc nhiên sao chép cam kết đó thành SLO end-to-end của offering**. Nếu ứng dụng không có đường kết nối hoặc binding bị lỗi, provider có thể “healthy” nhưng người dùng vẫn không làm việc được.

### 16.1. SLI, SLO và SLA ở ba lớp

| Lớp | Chỉ số / mục tiêu cần xem | Chủ thể |
| --- | --- | --- |
| **Self-service workflow** | Tỷ lệ yêu cầu đủ điều kiện đạt READY, thời gian request-to-ready | IDP/platform workflow |
| **Managed resource** | Khả dụng/latency/replication theo dịch vụ và tier | Provider/nhóm vận hành tài nguyên |
| **Application experience** | Sức khỏe chức năng nghiệp vụ, độ trễ app và tác động người dùng cuối | Application team cùng các phụ thuộc |

- **SLI:** phép đo kỹ thuật hoặc kết quả.
- **SLO:** mục tiêu cho SLI theo cửa sổ và scope xác định.
- **SLA:** thỏa thuận chính thức, có thể có nghĩa vụ/kết quả ràng buộc, không mặc định bằng mọi SLO.

Ví dụ giả định: “Trong một kỳ 28 ngày, ít nhất 95% yêu cầu PostgreSQL dev tiêu chuẩn hợp lệ đạt trạng thái READY trong 30 phút, loại trừ các yêu cầu bị policy từ chối hoặc user cancel theo quy tắc đo được công bố.” Đây là **một ví dụ viết mục tiêu**, không phải mức SLO được khuyến nghị áp cho mọi tổ chức.

Không được tùy tiện loại tất cả lỗi provider khỏi mẫu số chỉ để giữ SLO đẹp; quy tắc lỗi thuộc trách nhiệm hỗ trợ phải được thống nhất rõ.

### 16.2. RPO, RTO, HA, durability và backup

Những khái niệm dễ bị trộn lẫn:

- **High availability (HA):** giảm downtime khi một thành phần lỗi, không tự ngăn xóa nhầm dữ liệu.
- **Backup:** bản sao phục vụ phục hồi theo chính sách, không mặc nhiên đảm bảo thời gian khôi phục.
- **PITR:** phục hồi dữ liệu về một thời điểm trong khoảng hệ thống hỗ trợ.
- **RPO:** mục tiêu giới hạn mức mất dữ liệu theo thời gian.
- **RTO:** mục tiêu giới hạn thời gian khôi phục dịch vụ.
- **Durability:** khả năng dữ liệu đã ghi tồn tại qua lỗi theo cam kết dịch vụ, khác với availability.
- **Replication:** tạo bản sao/truyền trạng thái; có thể nhân rộng cả thao tác xóa nhầm hoặc corruption nếu không có cơ chế bảo vệ.

Một queue có retention hoặc event stream có replay không tự động bảo đảm tái xử lý mọi side effect nghiệp vụ. Một bucket có versioning không tự động thay thế chiến lược backup dữ liệu tổng thể nếu còn chính sách delete/retention, key management và quyền quản trị phải quản lý.

### 16.3. Mẫu runbook theo dịch vụ

| Nhóm | Runbook tối thiểu |
| --- | --- |
| Database | Kết nối lỗi, đầy storage, connection exhaustion, replication lag, restore drill |
| Cache | Memory pressure, hit rate giảm, cache stampede, failover, dữ liệu stale |
| Queue/Stream | Consumer lag, DLQ tăng, poison message, publish throttling, replay có kiểm soát |
| Object storage | Access denied, public access policy, 4xx/5xx, lỗi upload, lifecycle/retention |
| Common IDP workflow | Request kẹt, provider timeout, idempotency conflict, cleanup thất bại |

Runbook phải có owner và đường escalation. Với sự cố diện rộng, cần có status và thông báo người dùng về phạm vi ảnh hưởng và bản cập nhật tiếp theo; không đưa ra ETA khôi phục nếu chưa có căn cứ.

## 17. Ma trận trách nhiệm: platform, ứng dụng và provider

Đội nền tảng không thể chịu trách nhiệm chất lượng truy vấn SQL của mọi ứng dụng, nhưng cũng không thể tuyên bố “tự phục vụ thì ứng dụng tự lo tất cả”. Hợp đồng phải phân chia rõ.

| Công việc | Platform team | Application team | Data/SRE/provider |
| --- | --- | --- | --- |
| Offering và self-service UX | Chủ trì scope, API, docs, template | Góp nhu cầu, kiểm tra use case | Góp giới hạn hệ thống |
| Tạo và cấp quyền tài nguyên | Policy, workflow, binding, audit | Chọn thông số trong quyền | Provider/operator thực thi |
| Database schema và query | Template và hỗ trợ kết nối | Thiết kế schema, migration và query | Hỗ trợ chuyên môn khi có hợp đồng |
| Cache key/TTL nghiệp vụ | Preset và tài liệu | Invalidation, fallback, kiểm soát stale | Sức khỏe engine |
| Message handler | Cấp queue, DLQ và metrics | Idempotency, ack, retry nghiệp vụ, schema | Broker availability và hỗ trợ |
| Nội dung file/object | Bucket, IAM, lifecycle guardrail | Nội dung, phân loại, quyền business | Storage durability và hạ tầng |
| Backup / restore | Thiết kế tích hợp và yêu cầu backup theo tier | Chọn mức phù hợp, kiểm tra dữ liệu sau restore | Thực thi kỹ thuật theo hợp đồng |
| Sự cố nền tảng | Triage capability và cung cấp status | Cung cấp symptom, giảm tác động ứng dụng | Điều tra provider/resource theo vai trò |
| Chi phí | Quota, tags, quan sát và báo cáo | Sizing, xoá resource không dùng, dữ liệu | Billing và tối ưu hạ tầng |
| Ngừng sử dụng | Quy trình xóa an toàn và audit | Phê duyệt dữ liệu và thông báo consumer | Deprovision/retention thực thi |

RACI thực tế cần được tổ chức điều chỉnh. Một “managed database” có thể do nhóm dữ liệu nội bộ sở hữu và platform chỉ cung cấp API orchestration. Khi đó support route phải chuyển đúng chủ thể, không để người dùng đoán.

## 18. Quota, sizing và chi phí vận hành

Self-service có thể làm tăng số tài nguyên vì tạo dễ hơn. Thiết kế sản phẩm cần cho phép nhóm phát triển tự chủ **trong các giới hạn sử dụng được chấp nhận**, không chỉ dời các ticket cũ sang hóa đơn cloud.

### 18.1. Nguồn chi phí theo từng dịch vụ

| Dịch vụ | Chi phí thường cần xem | Những phần dễ bỏ sót |
| --- | --- | --- |
| Database | Compute, storage, IOPS, backup, replica, network | Retained backups, connection/load, maintenance |
| Cache | Node/memory, replicas, throughput | Overprovisioned memory, không dùng mà vẫn chạy |
| Queue/Stream | Request/message, broker/partition, throughput, storage | Retry storm, retention dài, DLQ tồn đọng |
| Object storage | GB-month, request, retrieval, egress, replication | Old versions, incomplete uploads, lifecycle tiers |
| IDP integration | Workflow engine, audit, logs, support/on-call | CI runner, retries, reconciliation và migration |

Một giá dịch vụ được quảng bá theo “đơn giá mỗi GB” có thể chưa gồm request/egress/replication. Khi thiết kế UI, nên hiển thị **khoảng ước lượng và các giả định** thay vì khẳng định một chi phí cố định không kiểm chứng.

### 18.2. Quota và lựa chọn có kiểm soát

Một offering có thể giới hạn:

- Số instance/queue/bucket trên team hoặc environment.
- Kích thước tier, CPU/memory/storage và rate.
- Số connection, retention, TTL, replica và vùng.
- Số message hoặc throughput trong kỳ.
- Phân loại dữ liệu và môi trường production được phép.
- Ngân sách và người phê duyệt khi vượt hạn mức.

Các giới hạn có thể là **mandatory policy**, còn preset mặc định là **khuyến nghị**. Người dùng đổi small sang medium trong quota không cần ngoại lệ chính sách, nhưng có thể cần lựa chọn tier mới khi workload đã vượt phạm vi.

### 18.3. Tính thử chi phí tài nguyên dev không thu hồi

Giả định một môi trường test database tốn **15 đơn vị tiền cho 30 ngày** ở mức sử dụng đều, không có phụ phí khác. Một nhóm tạo 12 instance tương đương và quên xóa cả tháng:

\[
12 \times 15 = 180\ \text{đơn vị tiền}
\]

Nếu mỗi instance chỉ cần dùng 10 ngày, và chi phí được giả định tỷ lệ với thời gian tồn tại, chi phí ước tính:

\[
12 \times 15 \times \frac{10}{30} = 60\ \text{đơn vị tiền}
\]

Chênh lệch trong mô hình đơn giản là **120 đơn vị tiền**. Trong thực tế, billing có thể có đơn giá tối thiểu, phí storage/backup còn tồn, capacity reservations và những khoản không tuyến tính; phải đối chiếu hóa đơn thật trước khi tuyên bố tiết kiệm.

### 18.4. TTL không được xóa nhầm dữ liệu có nghĩa vụ giữ

TTL phù hợp với môi trường dev/test tạm, queue thử nghiệm hoặc dữ liệu giả. Với production và dữ liệu cần retention, cơ chế xóa cần phân loại dữ liệu, owner và phê duyệt.

Ví dụ các tín hiệu nên theo dõi:

- Instance quá thời hạn nhưng còn chạy.
- Bucket vẫn chứa dữ liệu sau khi ứng dụng đã retired.
- Queue không có consumer nhưng DLQ tồn đọng.
- Database đã không kết nối trong một kỳ dài nhưng còn backup/replica.
- Cache vẫn chiếm node lớn dù hit rate thấp.

Không tự động xóa chỉ vì không có hoạt động vài ngày; có thể tồn tại nhu cầu DR hoặc batch theo kỳ. Đề xuất cleanup phải được xác minh với owner và chính sách.

## 19. Đánh giá chất lượng trải nghiệm và hiệu quả đầu tư

Để chứng minh shared services thực sự giúp đội ứng dụng, cần đo **độ bao phủ nhu cầu, tỷ lệ chọn self-service, tỷ lệ hoàn tất, thời gian tới kết quả, chất lượng vận hành và chi phí**.

### 19.1. Định nghĩa các trạng thái đo

- **Demand:** một nhu cầu độc lập, đã loại retry trùng.
- **Eligible:** nhu cầu thuộc offering, môi trường, quyền và quota hỗ trợ.
- **Adopted:** người dùng chọn self-service thay vì ticket/cách khác.
- **Completed:** resource READY và binding dùng được.
- **Self-served:** hoàn tất không cần nhân sự platform thao tác thay.
- **Out of scope:** nhu cầu hợp lệ nhưng chưa có offering hoặc không được hỗ trợ.
- **Denied:** yêu cầu vi phạm quy tắc bắt buộc; khác out-of-scope.
- **Failed:** lỗi workflow/provider/binding trong một hành trình đã được tiếp nhận.

### 19.2. Ví dụ chuỗi mẫu số

Trong tháng có 100 nhu cầu tạo dịch vụ phụ trợ, sau khi loại retry trùng:

- 75 thuộc offering đã hỗ trợ.
- 60 trong 75 chọn self-service.
- 54 trong 60 đạt READY không cần can thiệp.

| Chỉ số | Công thức | Kết quả |
| --- | --- | ---: |
| Coverage | 75 / 100 | **75%** |
| Adoption trong scope | 60 / 75 | **80%** |
| Success trong lượt IDP | 54 / 60 | **90%** |
| Self-service completion trong scope | 54 / 75 | **72%** |
| Tỷ lệ tổng nhu cầu đã tự phục vụ | 54 / 100 | **54%** |

Nếu chỉ báo cáo **90% success**, tổ chức không nhìn thấy 25 yêu cầu ngoài scope và 15 yêu cầu đủ điều kiện nhưng chưa chọn IDP. Nếu chỉ báo **54% total**, có thể bỏ qua chất lượng workflow trong scope. Cần dùng cả hai góc nhìn.

### 19.3. Scorecard cho shared services

| Góc nhìn | Chỉ số | Dùng để quyết định |
| --- | --- | --- |
| Nhóm ứng dụng | p75 request-to-READY có xác minh kết nối | Workflow có nhanh và sử dụng được? |
| Nhóm ứng dụng | Tỷ lệ hoàn tất self-service / eligible journeys | Có giảm handoff? |
| Nhóm ứng dụng | Số vòng retry/ticket trên mỗi 100 job | UX, policy và lỗi có dễ xử lý? |
| Nhóm ứng dụng | Khảo sát theo tác vụ và khả năng tìm offering | Dễ chọn đúng loại resource? |
| Tổ chức | Số resource có owner và phân bổ cost center | Có trách nhiệm và quản trị chi phí? |
| Tổ chức | Tài nguyên quá TTL, unused instances | Có lãng phí do cấp dễ? |
| Tổ chức | Backup/restore drill đạt và coverage theo tier | Khả năng phục hồi có được kiểm chứng? |
| Tổ chức | Policy bypass, credential exposure, audit gaps | Self-service có an toàn? |
| Tổ chức | Tải support/on-call và TCO/100 successful jobs | Có mở rộng được? |
| Vận hành | Provider failure, stuck jobs, DLQ, cache pressure | Có vấn đề nền tảng cần sửa? |

Nên phân khúc theo database/cache/queue/storage, dev/test/production, runtime, service owner, version và mức độ quan trọng. Một con số trung bình chung dễ che giấu việc database production chậm hoặc object storage có số request lớn nhưng đơn giản.

## 20. Tình huống: một đội ứng dụng muốn tự tạo cả bốn dịch vụ

**Bối cảnh giả định:** Công ty An Lạc có IDP cung cấp repo template, service catalog, pipeline và provisioning API. Nhóm **team-orders** cần chạy **order-api** ở dev/test.

Job của đội:

> Tạo môi trường cho dịch vụ đặt hàng, lưu bản ghi đơn hàng bền vững, đẩy xử lý email sang nền, lưu tài liệu giả và cải thiện truy vấn đọc lặp lại; không cần nhờ SRE cấu hình quyền hoặc tài nguyên thủ công.

### 20.1. Phân tích nhu cầu

| Nhu cầu | Offering | Bằng chứng cần hỏi |
| --- | --- | --- |
| Lưu đơn hàng và trạng thái giao dịch | PostgreSQL Dev Standard | Transaction, schema, dữ liệu thử, restore |
| Giảm độ trễ đọc catalog sản phẩm | Cache Dev Small | TTL, invalidation, fallback khi miss |
| Gửi email xác nhận bất đồng bộ | Work Queue Dev | Retry, duplicate, DLQ, thứ tự nếu cần |
| Lưu hóa đơn PDF dữ liệu giả | Private Object Storage Dev | Access, retention, encryption, lifecycle |

Nhóm không được chọn Redis làm nơi lưu order chính chỉ vì Redis “nhanh” nếu họ chưa đánh giá durability và consistency của workload. Họ cũng không nên chuyển mọi file PDF thành hàng trong relational database nếu cách truy cập phù hợp object storage hơn.

### 20.2. Hành trình tự phục vụ

1. Developer chọn template **HTTP service** và khai báo owner.
2. Portal hiển thị bốn offering với scope, size default và điều kiện dữ liệu.
3. Người dùng chọn PostgreSQL, queue và bucket; cache là tùy chọn.
4. IDP đánh giá quyền, quota, region, network và data classification.
5. Workflow dùng IaC/provider APIs cấp các resource, ghi request IDs.
6. Identity và binding theo workload được tạo, secret giữ trong secret manager.
7. CI/CD deploy order-api với references và smoke tests.
8. Service catalog hiển thị resource refs, owner, dashboard và lifecycle.
9. Người dùng nhận READY khi các dependency bắt buộc có thể sử dụng.
10. Khi kết thúc đợt thử, resources được xem xét thu hồi theo chính sách TTL.

### 20.3. Lỗi thực tế giả định và cách xử lý

Trong quá trình thử:

- PostgreSQL được tạo thành công.
- Bucket có policy private hợp lệ.
- Queue bị provider throttling, chưa có DLQ.
- Cache chưa được cấp vì optional.

**Phản hồi không tốt:** “HTTP 200, dịch vụ đã sẵn sàng”.

**Phản hồi đúng hơn:** “Request đang FAILED/PARTIAL, PostgreSQL và bucket đã tạo, queue chưa đáp ứng điều kiện; giữ các resource hiện có có kiểm soát, thử lại bằng idempotency key khi provider phục hồi, hoặc cleanup nếu request bị hủy và không có dữ liệu cần giữ”.

Nếu ứng dụng yêu cầu queue để gửi email, không được đánh dấu toàn bộ golden path là READY chỉ vì database đã tạo. Có thể trả trạng thái **PARTIALLY_READY** nếu hợp đồng cho phép, kèm chính xác chức năng nào bị suy giảm.

### 20.4. Quyết định sản phẩm sau pilot

Giả sử 20 hành trình đủ điều kiện bắt đầu:

- 16 hoàn tất end-to-end không cần can thiệp.
- 3 thất bại do binding/network thiếu thông tin.
- 1 bị treo do queue provisioning lỗi retry.
- Một số database dev tồn tại quá TTL.

Nhóm platform không nên thêm broker mới ngay vì “queue khó dùng”. Cần phân tích luồng trạng thái, retry, policy error và lifecycle trước. Đối với lỗi binding, có thể phát hành cải tiến nhỏ hơn: kiểm tra network/identity sớm và hiện cách sửa cụ thể. Với TTL, ưu tiên owner notification và cleanup đáng tin trước khi mở production.

## 21. Lộ trình triển khai offering theo từng cấp trưởng thành

Không nên phát hành bốn loại dịch vụ cho mọi workload ở production ngay từ đầu.

| Giai đoạn | Phạm vi đề xuất | Điều kiện nghiệm thu |
| --- | --- | --- |
| **Discovery** | Phân tích JTBD, số ticket, kiểu dữ liệu, rủi ro, provider hiện có | Danh sách nhu cầu đủ điều kiện và owner |
| **MVP một offering** | Ví dụ PostgreSQL dev/test tiêu chuẩn, một size/tier | Tạo, binding, READY, lỗi có cách sửa, xóa an toàn |
| **Pilot golden path** | Một nhóm app dùng resource trong hành trình thực | Hoàn tất end-to-end, IAM/quota/audit đạt |
| **Mở rộng loại phụ trợ** | Cache, queue, object storage theo demand | Từng offering có contract, metrics, lifecycle |
| **Chuẩn hóa day-2** | Restore, rotate, scale, upgrade, delete, runbook | Sự cố và thay đổi được xử lý theo trách nhiệm |
| **Đánh giá staging/production** | Data class, SLO, HA, RPO/RTO, on-call | Kiểm soát và restore drill đạt, owner rõ |
| **Quản lý vòng đời** | Version, migration, deprecation, cleanup | Không để resource và consumer bị bỏ rơi |

**Phạm vi hẹp không có nghĩa bảo mật lỏng.** Ngay cả pilot dev/test vẫn cần quyền, quota, audit, owner và hạn chế dữ liệu phù hợp.

## 22. Các anti-pattern cần tránh

| Anti-pattern | Vì sao nguy hiểm | Giải pháp tốt hơn |
| --- | --- | --- |
| Portal chỉ có nút Create DB | Không có binding, trạng thái, lifecycle | Offering end-to-end tới READY và hỗ trợ |
| Coi provider available là app READY | Có thể thiếu quyền, mạng, secret | Kiểm tra connectivity/binding trong scope |
| Tạo credential rồi đưa vào API/log | Rò rỉ quyền và khó rotate | Workload identity/secret reference |
| Self-service dùng chung admin account | Vượt quyền giữa team/môi trường | Entitlement và service identity riêng |
| Tạo resource trùng khi HTTP timeout | Chi phí tăng, state mơ hồ | Idempotency + reconciliation |
| Rollback xóa database đã có dữ liệu | Mất dữ liệu | Phân biệt partial success, cleanup có phê duyệt |
| Dùng cache làm nguồn dữ liệu duy nhất | Mất dữ liệu khi eviction/failure | DB bền hoặc thiết kế durability minh bạch |
| Hứa queue “exactly once” cho mọi side effect | Xử lý trùng và lỗi nghiệp vụ | Idempotent consumer, outbox/inbox |
| Tắt DLQ hoặc không ai theo dõi | Poison message kẹt vô thời hạn | Retry policy, DLQ ownership, replay runbook |
| Bucket công khai để “cho dễ upload” | Nguy cơ lộ dữ liệu | Private bucket, scoped access, signed URL có kiểm soát |
| Backup được bật nhưng chưa restore thử | Có thể không phục hồi được | Restore drill, RPO/RTO theo tier |
| TTL tự xóa cả production | Mất dữ liệu hoặc vi phạm retention | Lifecycle theo data class và phê duyệt |
| Chỉ đo số resource tạo | Không biết app có dùng được không | Completion đến READY, adoption và cost |
| Copy mọi provider option lên form | UX phức tạp và khó bảo trì | Preset theo job và scope rõ |
| Xây lại database/broker engine | Chi phí và rủi ro vận hành lớn | Tái dùng provider/operator đã phù hợp |
| Không có upgrade/deprecation plan | Runtime/engine EOL và consumer mắc kẹt | Versioned offering, migration và owner |
| Không phân biệt dev/test và production | Hứa sai về backup, HA, dữ liệu | Tier, SLO và exclusions riêng |

## 23. Bài tập thực hành có số liệu

Bạn là platform engineer thiết kế offering data services cho 12 nhóm ứng dụng. Công ty đã có IAM, secret manager, managed database, queue service, object storage và IaC; cache có thể được cung cấp qua managed service.

Một tháng quan sát được:

- 120 nhu cầu tạo resource phụ trợ độc lập, sau khi khử retry.
- 84 nhu cầu nằm trong phạm vi dev/test offering hiện tại.
- 63 trong 84 nhu cầu đủ điều kiện chọn self-service.
- 54 trong 63 hành trình IDP đạt READY và có binding đúng, không cần platform thao tác thay.
- 9 hành trình IDP không hoàn tất: 4 vì permission/network, 3 vì quota, 2 vì provider timeout.
- 8 instance database dev và 4 cache dev bị bỏ quên sau đợt kiểm thử.
- Nhóm cần lưu hóa đơn thử nghiệm và xử lý email bất đồng bộ trong order-api.

### Yêu cầu

1. Chọn offering phù hợp cho **order records, cache sản phẩm, gửi email và hóa đơn PDF**; nêu lý do và rủi ro dữ liệu từng loại.
2. Viết danh sách đầu vào tối thiểu và điều kiện READY cho một database dev.
3. Phân biệt đâu là **default khuyến nghị** và đâu là **guardrail bắt buộc** đối với size, IAM, secret, backup và quota.
4. Thiết kế self-service API bất đồng bộ, trạng thái lỗi và idempotency key để tránh tạo tài nguyên trùng.
5. Xác định cách phân chia trách nhiệm về database schema, cache invalidation, message idempotency và bucket lifecycle.
6. Đề xuất cơ chế xử lý **provider timeout sau khi resource đã được tạo**, không xóa nhầm dữ liệu.
7. Tính coverage, adoption trong scope, success trong số hành trình IDP và tỷ lệ tổng nhu cầu được tự phục vụ.
8. Đặt ba outcome metrics và bốn guardrails cho pilot.
9. Lập một bảng TCO sơ bộ, bao gồm cả chi phí hỗ trợ, backup, telemetry, retained storage và cleanup.
10. Mô tả tiêu chí để offering có thể chuyển từ dev/test sang production.

### 23.1. Hướng dẫn tính toán

\[
\text{Coverage}=84/120=70\%
\]

\[
\text{Adoption trong scope}=63/84=75\%
\]

\[
\text{Success trong số hành trình IDP}=54/63\approx85{,}7\%
\]

\[
\text{Self-service completion trong scope}=54/84\approx64{,}3\%
\]

\[
\text{Tỷ lệ tổng nhu cầu được tự phục vụ}=54/120=45\%
\]

**Diễn giải:** 85,7% success trên những hành trình IDP đã bắt đầu không có nghĩa 85,7% mọi nhu cầu đã được phục vụ. Cần phân tích 36 yêu cầu ngoài phạm vi, 21 yêu cầu đủ điều kiện nhưng chưa chọn IDP và 9 hành trình không hoàn tất.

### 23.2. Gợi ý thiết kế

- **Order records:** relational DB với transaction, schema migration, quyền tối thiểu và backup theo tier.
- **Cache sản phẩm:** cache có TTL/invalidation, không xem là nguồn dữ liệu duy nhất.
- **Email background:** work queue có retry, DLQ, idempotent consumer.
- **PDF thử nghiệm:** private object storage với encryption, scoped IAM và lifecycle phù hợp.

Với lỗi provider timeout, kiểm tra resource theo request ID/idempotency key trước khi retry, reconcile trạng thái và tiếp tục binding nếu tài nguyên đã tạo. Không tạo instance mới mù quáng; không xóa instance chứa dữ liệu khi chưa xác định rủi ro.

Tài nguyên dev bỏ quên là tín hiệu cần TTL, owner notification và cleanup, nhưng vẫn phải bảo vệ dữ liệu theo chính sách. Khi chuẩn bị production, cần có RPO/RTO phù hợp, restore test, SLO, on-call, policy theo data class, migration và khung hỗ trợ.

## 24. Checklist trước khi công bố offering data services

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| Đã nêu đúng JTBD và loại dữ liệu? | Chọn DB/cache/queue/stream/object storage có lý do |
| Có phân biệt offering với provider/instance? | Capability catalog và service instance metadata rõ |
| Scope có môi trường, dữ liệu, tier và loại trừ? | Không hứa production khi mới hỗ trợ dev/test |
| Người dùng biết chọn cấu hình nào? | Preset, lựa chọn thay thế và quota dễ hiểu |
| READY có ý nghĩa sử dụng được? | Provider state + identity + network + binding |
| API có idempotency và request status? | Không tạo trùng khi retry |
| Lỗi một phần có cách xử lý? | Resume, reconcile hoặc cleanup có kiểm soát |
| IAM, secret, network và encryption phù hợp? | Không phát credential hoặc quyền quản trị chung |
| Có owner và audit? | Truy được actor, team, resource và policy version |
| Backup/restore theo tier rõ? | Retention, restore drill, RPO/RTO khi cam kết |
| Dữ liệu có lifecycle và retention? | TTL, delete protection và phê duyệt theo class |
| Có hỗ trợ rotate, scale và upgrade? | Runbook, version, maintenance và support |
| Message semantics minh bạch? | Retry, DLQ, duplicate, ordering, replay theo provider |
| Object access được kiểm soát? | Private, scoped identity, policy và lifecycle |
| Có giám sát và hỗ trợ lỗi? | Metrics, alerts, correlation ID, escalation |
| TCO/chi phí được minh bạch? | Storage, backup, requests, egress, license, support |
| Có đo coverage/adoption/completion? | Mẫu số đúng, dedup retry, READY verified |
| Guardrail không bị hy sinh để tăng adoption? | IAM, quota, owner, cost, orphan resources |
| Có lộ trình ngừng hỗ trợ? | Deprecation, migration, revoke và cleanup |
| Đã pilot theo scope có thể kiểm chứng? | Developer thật hoàn tất job, ghi outcome và rủi ro |

## 25. Ghi nhớ

- **Dịch vụ phụ trợ tự phục vụ là sản phẩm có vòng đời**, không chỉ là thao tác tạo database, cache, queue hoặc bucket.
- Chọn đúng loại tài nguyên theo **ngữ nghĩa dữ liệu**: database bền cho transaction; cache cho dữ liệu có thể tái tạo; queue/stream cho công việc và event bất đồng bộ; object storage cho blob/file và lifecycle.
- Mỗi offering cần mô tả **đối tượng, scope, preset, quota, policy, điều kiện READY, hỗ trợ và day-2 operations**. Một provider có thể phục vụ nhiều tier nhưng không mặc nhiên có chung cam kết.
- **API 202 Accepted không có nghĩa resource dùng được.** Cần trạng thái theo bước, kiểm tra identity/network/binding, idempotency và reconciliation.
- Guardrail như IAM, network private, secret reference, encryption, owner, audit và retention phải được thực thi tại ranh giới đáng tin.
- Database cần backup **và** restore đã kiểm chứng; cache cần chiến lược TTL/invalidation; queue cần hiểu duplicate, ordering và DLQ; object storage cần kiểm soát quyền, version và lifecycle.
- Không xóa dữ liệu chỉ để rollback một workflow lỗi. Phân biệt resource có thể tái tạo với state quan trọng và thiết kế deprovision theo mức rủi ro.
- **Managed service không thay thế trách nhiệm của application team** về schema, message handler, object content và hành vi nghiệp vụ. Platform, app và provider cần ma trận trách nhiệm rõ.
- Self-service có thể làm **chi phí tăng** nếu không có quota, TTL và cleanup. Đo cùng lúc completion, reliability, security, support và TCO.
- Bắt đầu bằng offering hẹp nhưng dùng được end-to-end; mở rộng sang production khi đã có bằng chứng về vận hành, data policy, RPO/RTO, SLO và hỗ trợ.

**Câu hỏi tự kiểm tra:** Nếu IDP cấp PostgreSQL và queue trong 8 phút nhưng ứng dụng không thể kết nối database, queue thường gửi lại message và các resource dev không được xóa, bạn sẽ thay đổi hợp đồng READY, service binding, trách nhiệm vận hành và guardrail như thế nào trước khi công bố offering là “supported”?
