# Kiểm tra phụ thuộc trước khi xóa để tránh làm gián đoạn dịch vụ khác

## 1. Vì sao không thể xóa dịch vụ phụ trợ chỉ bằng một thao tác?

Trong Internal Developer Platform (IDP), nhiều dịch vụ dùng chung một số năng lực nền tảng như database, message broker, cache, object storage, DNS, secret manager, certificate service, API gateway hoặc hệ thống build. Một tài nguyên có thể được tạo cho một nhóm nhưng sau đó được nhiều dịch vụ khác sử dụng. Nếu xóa nó chỉ vì một yêu cầu đã được gửi hoặc một bản ghi catalog không còn owner, các consumer vẫn hoạt động có thể đột ngột mất kết nối.

Một yêu cầu xóa cần trả lời được các câu hỏi: tài nguyên nào thực sự bị xóa, ai đang sử dụng, dependency nào trực tiếp hoặc gián tiếp bị ảnh hưởng, có traffic hoặc dữ liệu đang hoạt động không, consumer đã có phương án chuyển đổi chưa và ai có quyền xác nhận rủi ro còn lại.

**Kiểm tra phụ thuộc trước khi xóa** là quy trình thu thập bằng chứng, đánh giá tác động và điều phối việc ngừng sử dụng một shared service an toàn. IDP cần kết hợp metadata trong service catalog, cấu hình khai báo, dữ liệu runtime và xác nhận của owner. Khi chưa đủ bằng chứng, hệ thống phải thể hiện rõ điều chưa biết để người chịu trách nhiệm quyết định.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, shared services là những capability được nhiều nhóm sử dụng qua self-service workflow. Vì vậy, vòng đời của chúng phải quản lý cả consumer và provider, từ đăng ký dependency, thay đổi phiên bản, deprecation đến thu hồi tài nguyên.

## 2. Phân biệt các hành động thường bị gọi chung là “xóa”

Trước khi kiểm tra dependency, cần xác định chính xác phạm vi hành động. Xóa một liên kết catalog khác với thu hồi quyền truy cập hoặc phá hủy tài nguyên vật lý.

| Hành động | Tác động | Kiểm tra cần thiết |
|---|---|---|
| Gỡ liên kết khỏi service catalog | Thay đổi khả năng khám phá và metadata | Xác nhận liên kết đã lỗi thời và nguồn metadata được cập nhật |
| Ngừng một consumer sử dụng shared service | Một dịch vụ không còn phụ thuộc vào provider | Kiểm tra consumer đã chuyển sang dependency mới và không còn traffic |
| Thu hồi credential hoặc subscription | Consumer không thể truy cập provider qua quyền đó | Xác minh đúng identity, consumer và thời điểm thu hồi |
| Xóa một instance hoặc tenant riêng | Có thể ảnh hưởng dữ liệu và workload trong phạm vi instance | Kiểm tra owner, dữ liệu, backup, consumer và quy trình khôi phục |
| Xóa shared service hoặc hạ tầng provider | Có thể ảnh hưởng nhiều nhóm và dịch vụ | Đánh giá toàn bộ dependency graph, traffic, dữ liệu, hợp đồng và phê duyệt |

Không nên coi việc một tài nguyên biến mất khỏi catalog là bằng chứng nó không còn được sử dụng. Metadata có thể thiếu hoặc đồng bộ chậm trong khi workload vẫn kết nối trực tiếp tới provider.

## 3. Xây dựng dependency graph

Dependency graph biểu diễn các quan hệ sử dụng giữa service, resource và shared service. Một cạnh có hướng có thể thể hiện “consumer phụ thuộc vào provider”. Ví dụ, `order-status-api` sử dụng database `orders-db`, worker sử dụng queue `orders-events`, còn nhiều service cùng dùng một API gateway.

```mermaid
flowchart TD
    A[order-status-api] --> DB[(orders-db)]
    B[order-event-worker] --> Q[(orders-events)]
    C[shipment-service] --> Q
    A --> G[shared-api-gateway]
    D[customer-portal] --> G
    E[billing-service] --> DB
    G --> I[identity-provider]
```

Nếu xóa `orders-events`, cả `order-event-worker` và `shipment-service` có thể bị ảnh hưởng. Nếu xóa `shared-api-gateway`, nhiều API và portal có thể mất điểm vào. Nếu chỉ kiểm tra service catalog mà thiếu quan hệ runtime hoặc subscription, một số consumer có thể không xuất hiện trong graph.

### 3.1. Quan hệ trực tiếp và gián tiếp

- **Dependency trực tiếp:** consumer gọi provider, đọc/ghi tài nguyên hoặc đăng ký nhận sự kiện trực tiếp.
- **Dependency gián tiếp:** consumer phụ thuộc vào một service khác, và service đó lại phụ thuộc vào provider đang xem xét.
- **Dependency dùng chung theo nền tảng:** nhiều workload phụ thuộc vào một capability như DNS, certificate issuance, logging hoặc identity.
- **Dependency theo thời điểm:** một job chỉ sử dụng tài nguyên trong một cửa sổ chạy hoặc khi xử lý một loại sự kiện nhất định.

Kiểm tra chỉ một cấp quan hệ là chưa đủ. Một service có thể không gọi database trực tiếp nhưng vẫn phụ thuộc vào API trung gian đang dùng database đó. Khi đánh giá tác động, cần duyệt graph theo cả chiều consumer và provider để xác định phạm vi lan truyền.

### 3.2. Thuộc tính của một dependency edge

Một quan hệ hữu ích nên có nhiều thông tin hơn cặp tên service và resource:

| Thuộc tính | Ý nghĩa |
|---|---|
| `consumerRef` | Service hoặc workload sử dụng provider |
| `providerRef` | Shared service hoặc resource được sử dụng |
| `relationshipType` | Database connection, publish, consume, API call, secret reference hoặc subscription |
| `environment` | Development, staging, production hoặc phạm vi khác |
| `ownerRef` | Nhóm chịu trách nhiệm cho consumer hoặc quan hệ |
| `criticality` | Mức độ quan trọng đối với chức năng nghiệp vụ |
| `source` | Git metadata, IaC, catalog, runtime telemetry hoặc subscription registry |
| `lastObservedAt` | Thời điểm gần nhất quan sát được quan hệ |
| `confidence` | Mức tin cậy của bằng chứng |

Ví dụ metadata khái niệm:

```yaml
dependency:
  consumerRef: service:order-event-worker
  providerRef: resource:orders-events
  relationshipType: message-consumer
  environment: production
  ownerRef: group:team-commerce
  criticality: high
  source: runtime-registry
  lastObservedAt: "2026-12-01T03:15:00Z"
  confidence: observed
```

Schema thực tế phụ thuộc catalog và hệ thống quản lý dependency. Điều quan trọng là biết quan hệ đến từ đâu, được cập nhật khi nào và có đủ tin cậy để dùng cho quyết định phá hủy hay không.

## 4. Thu thập bằng chứng từ nhiều nguồn

Không có một nguồn dữ liệu duy nhất luôn biết mọi consumer. IDP nên kết hợp các nguồn phù hợp và phân biệt dữ liệu khai báo với dữ liệu quan sát.

| Nguồn | Có thể phát hiện | Giới hạn |
|---|---|---|
| Service catalog | Owner, dependency được khai báo, môi trường và quan hệ dịch vụ | Có thể thiếu cập nhật hoặc không phản ánh kết nối thực tế |
| Git và cấu hình ứng dụng | Connection string reference, endpoint, topic, resource ID | Một số cấu hình được cấp lúc runtime hoặc lưu trong secret manager |
| Infrastructure as Code | Resource reference, subscription, binding và policy | Có thể có thay đổi ngoài luồng hoặc state chưa cập nhật |
| Cloud/Kubernetes control plane | Workload, service account, endpoint, volume, binding và resource relationship | Không phải lúc nào cũng biết ý nghĩa nghiệp vụ của consumer |
| Runtime telemetry | Kết nối, request, message publish/consume và thời điểm hoạt động | Quan sát trong một khoảng thời gian không chứng minh không có consumer theo mùa hoặc chạy hiếm |
| Access/audit log | Identity, API call, quyền và hoạt động truy cập | Retention có giới hạn; một số truy cập có thể không được ghi đầy đủ |
| Subscription/lease registry | Consumer đã đăng ký sử dụng shared capability | Chỉ tin cậy nếu consumer được yêu cầu đăng ký đầy đủ và record còn mới |
| Owner confirmation | Xác nhận của nhóm sở hữu và người vận hành | Có thể chậm hoặc bỏ sót dependency chưa được biết |

### 4.1. Phân biệt declared, observed và registered dependency

- **Declared dependency:** được khai báo trong Git, catalog hoặc IaC. Nó cho biết ý định thiết kế.
- **Observed dependency:** được nhìn thấy qua traffic, connection, event hoặc runtime telemetry trong một khoảng thời gian.
- **Registered dependency:** consumer đã đăng ký qua workflow, subscription hoặc API của nền tảng.

Ba loại bằng chứng bổ sung cho nhau. Một dependency có thể được khai báo nhưng hiện chưa có traffic vì workload đang scale về zero. Một kết nối có thể được quan sát nhưng chưa có metadata owner. Một subscription có thể tồn tại nhưng đã lỗi thời.

Không nên kết luận “không có consumer” chỉ vì một nguồn không trả về kết quả. Cần xem độ phủ, thời gian quan sát, lịch chạy và mức độ đầy đủ của từng nguồn.

### 4.2. Độ mới và độ tin cậy của bằng chứng

Một consumer chạy theo lịch hàng tháng có thể không xuất hiện trong telemetry của bảy ngày gần nhất. Một kết nối chỉ xuất hiện khi có sự cố cũng có thể không được thấy trong thời gian bình thường. Vì vậy, pre-delete assessment cần ghi rõ cửa sổ quan sát và những giới hạn còn lại.

Với mỗi nguồn, lưu thời điểm đồng bộ gần nhất, trạng thái truy vấn, phạm vi đã kiểm tra và lỗi nếu có. Nếu một nguồn quan trọng không truy cập được, kết quả đánh giá phải là chưa đầy đủ hoặc bị chặn, không được coi nguồn đó là không có dependency.

## 5. Quy trình pre-delete assessment

Trước khi xóa shared service, IDP cần tạo một assessment record để tập hợp kết quả kiểm tra và hỗ trợ quyết định.

### 5.1. Xác định đối tượng và phạm vi

Xác định chính xác resource ID, provider, environment, region, tenant và loại hành động. Kiểm tra yêu cầu là xóa một consumer binding, một instance riêng hay toàn bộ shared service. Xác nhận người gửi có quyền yêu cầu và provider có owner hiện hành.

### 5.2. Tìm consumer trực tiếp và gián tiếp

Truy vấn catalog, Git/IaC, subscription registry, runtime và audit data. Duyệt dependency graph để tìm consumer trực tiếp, các service trung gian và workload liên quan. Nhóm kết quả theo môi trường, owner, criticality và loại quan hệ.

### 5.3. Kiểm tra hoạt động gần đây và hoạt động theo lịch

Xem traffic, connection, message rate, scheduled job, batch window, backup, replication và các lần truy cập theo chu kỳ. Xác định cửa sổ quan sát đủ dài cho loại workload. Kiểm tra các consumer có thể scale về zero hoặc chỉ hoạt động trong thời điểm đặc biệt.

### 5.4. Đánh giá dữ liệu và khả năng khôi phục

Nếu provider chứa dữ liệu, xác định data owner, retention, backup, snapshot, replication và yêu cầu legal/compliance. Kiểm tra restore có thể thực hiện và dữ liệu có thể phục hồi tới mức nào. Không xem việc có snapshot là bằng chứng đã có phương án khôi phục được kiểm thử.

### 5.5. Xác định tác động và kế hoạch thay thế

Với từng consumer, ghi chức năng bị ảnh hưởng, mức độ nghiêm trọng, owner, dependency thay thế, thời gian migration và cách xác minh sau chuyển đổi. Nếu không có phương án thay thế, cần ghi rõ rủi ro và người có quyền chấp nhận.

### 5.6. Xác nhận và tạo quyết định

Tổng hợp bằng chứng, khoảng trống, consumer chưa xác nhận, kế hoạch migration, backup và thời điểm dự kiến. Yêu cầu owner của provider và các consumer quan trọng xác nhận theo policy. Assessment nên có thời hạn; nếu dữ liệu thay đổi hoặc quá cũ, phải chạy lại trước khi xóa.

## 6. Các điều kiện cần chặn thao tác xóa

Một số tình huống nên khiến workflow tự động chuyển sang blocked hoặc require review:

- Còn consumer production đang hoạt động hoặc chưa có kế hoạch chuyển đổi.
- Không resolve được owner của một consumer quan trọng.
- Dependency graph có quan hệ chưa rõ hoặc nguồn dữ liệu thiết yếu không truy cập được.
- Provider còn dữ liệu cần retention, backup hoặc quy trình chuyển giao.
- Còn subscription, credential hoặc binding chưa được thu hồi đúng cách.
- Consumer có lịch chạy hiếm và cửa sổ quan sát chưa đủ dài.
- Có replication, backup, disaster recovery hoặc integration job đang sử dụng provider.
- Assessment đã hết hạn hoặc provider/consumer thay đổi sau lần kiểm tra.
- Yêu cầu xóa vượt quyền của người gửi hoặc chưa có phê duyệt bắt buộc.

Không nên dùng một con số consumer bằng zero như điều kiện duy nhất. Một quan hệ chưa được phát hiện hoặc một job chạy theo quý có thể quan trọng hơn nhiều consumer thử nghiệm đang hoạt động thường xuyên.

## 7. Deprecation trước khi deletion

Với shared service đang có consumer, cách an toàn thường là thông báo ngừng hỗ trợ trước khi xóa. Deprecation tạo khoảng thời gian để consumer tìm phương án thay thế, chuyển đổi và xác minh.

Một quy trình deprecation có thể gồm:

1. **Thông báo:** công bố provider, phiên bản hoặc endpoint sẽ ngừng hỗ trợ, lý do và ngày dự kiến.
2. **Đóng băng consumer mới:** ngăn đăng ký mới hoặc yêu cầu phê duyệt đặc biệt cho dependency mới.
3. **Lập danh sách consumer:** gửi thông báo tới owner và tạo ticket/workflow migration nếu cần.
4. **Cung cấp lựa chọn thay thế:** công bố provider mới, hướng dẫn migration, compatibility và hỗ trợ.
5. **Theo dõi tiến độ:** ghi consumer đã chuyển, đang chuyển, từ chối hoặc chưa phản hồi.
6. **Drain:** ngừng nhận traffic hoặc message mới, chờ request và job hiện tại hoàn tất.
7. **Xác minh không còn sử dụng:** kiểm tra lại dependency, telemetry, subscription và owner confirmation.
8. **Phê duyệt xóa:** tạo quyết định cuối cùng dựa trên assessment mới.

Thời hạn deprecation cần dựa trên mức độ quan trọng, lịch phát hành, hợp đồng dịch vụ và thời gian migration. Không nên áp dụng một khoảng thời gian cứng cho database production và một cache thử nghiệm.

## 8. Thiết kế workflow xóa có kiểm soát

Một workflow deletion nên có trạng thái rõ ràng để người dùng biết yêu cầu đang ở bước nào và vì sao chưa thể tiếp tục.

```mermaid
stateDiagram-v2
    [*] --> requested
    requested --> assessing
    assessing --> blocked: consumers or evidence unresolved
    assessing --> deprecation: active consumers found
    assessing --> approval: no known consumers and checks pass
    blocked --> assessing: evidence updated
    deprecation --> migrating
    migrating --> draining
    draining --> rechecking
    rechecking --> deprecation: consumers remain
    rechecking --> approval: no active consumers
    approval --> rejected
    approval --> scheduled
    scheduled --> final_check
    final_check --> blocked: dependency changed
    final_check --> deleting: checks still pass
    deleting --> deleted
    deleted --> [*]
```

Các bước quan trọng:

- **Requested:** ghi nhận requester, resource, phạm vi và lý do.
- **Assessing:** thu thập dependency và bằng chứng từ các nguồn.
- **Blocked/Deprecation:** yêu cầu giải quyết dependency hoặc thực hiện migration.
- **Migrating/Draining:** chuyển consumer và dừng nhận traffic mới.
- **Rechecking:** kiểm tra lại sau migration và drain.
- **Approval:** người có thẩm quyền xác nhận hành động và phạm vi.
- **Scheduled:** chọn maintenance window phù hợp.
- **Final check:** xác thực lại ngay trước khi thực thi.
- **Deleting:** thực hiện thao tác theo thứ tự đã định, ghi nhận kết quả.
- **Deleted:** lưu tombstone, audit và liên kết tới kết quả.

Workflow cần operation ID để người gửi, provider owner và consumer owner theo dõi tiến độ. Mỗi bước cần lưu người thực hiện, thời gian, bằng chứng và kết quả.

## 9. Tránh race condition giữa kiểm tra và xóa

Một assessment có thể cho thấy không còn consumer, nhưng consumer mới có thể được đăng ký ngay sau đó và trước khi lệnh xóa chạy. Đây là race condition giữa thời điểm kiểm tra và thời điểm thực thi.

Một số cơ chế giúp giảm rủi ro:

- **Freeze đăng ký mới:** chuyển provider sang trạng thái `deprecation` hoặc `delete_pending` để chặn dependency mới.
- **Lease hoặc lock có thời hạn:** chỉ cho một workflow thay đổi lifecycle của provider tại một thời điểm.
- **Version/fencing token:** gắn assessment với version của provider và dependency graph; nếu version thay đổi, yêu cầu đánh giá lại.
- **Final revalidation:** kiểm tra lại consumer, subscription, traffic và policy ngay trước khi xóa.
- **Atomic state transition:** chỉ chuyển provider sang `deleting` nếu version và điều kiện vẫn khớp với assessment được duyệt.
- **Audit mọi thay đổi:** ghi lại ai thêm dependency, ai đóng băng provider và ai xác nhận xóa.

Ví dụ, assessment ghi `dependencyGraphVersion=42`. Trong lúc chờ phê duyệt, một service mới đăng ký sử dụng provider và version tăng lên 43. Final check phát hiện thay đổi và chặn deletion cho tới khi consumer mới được đánh giá. Không dùng một báo cáo cũ để phá hủy tài nguyên hiện tại.

## 10. Phân biệt soft delete, detach và hard delete

Đối với shared service, nên có các bước thu hồi theo mức độ tác động:

- **Detach:** gỡ một consumer khỏi provider sau khi xác nhận consumer đã chuyển đổi.
- **Disable new usage:** ngăn consumer mới đăng ký hoặc tạo binding mới.
- **Soft delete/decommission:** đánh dấu provider không còn được hỗ trợ, ngừng nhận traffic mới và giữ khả năng phục hồi trong thời hạn xác định.
- **Hard delete:** phá hủy tài nguyên, dữ liệu hoặc hạ tầng sau khi mọi điều kiện và phê duyệt hoàn tất.

Soft delete không phải lúc nào cũng có thể đảo ngược hoàn toàn. Với database, xóa instance có thể không khôi phục được dữ liệu nếu backup không hợp lệ. Với secret hoặc certificate, thu hồi có thể khiến consumer mất quyền ngay lập tức. Workflow phải mô tả rõ tác động và điểm không thể quay lại.

## 11. Ví dụ: xóa một message broker dùng chung

Giả sử nền tảng muốn retire broker `orders-events` vì đang chuyển sang dịch vụ messaging mới. Broker được sử dụng bởi `order-event-worker`, `shipment-service` và một scheduled reconciliation job.

**Bước 1 — Assessment:** IDP tìm dependency khai báo trong catalog, subscription của consumer, cấu hình IaC và telemetry publish/consume. Kết quả xác định ba consumer: hai consumer hoạt động thường xuyên và một job chỉ chạy vào cuối ngày.

**Bước 2 — Thông báo:** owner của broker thông báo deprecation, công bố broker thay thế, hướng dẫn chuyển topic, schema và consumer group. Workflow đóng đăng ký consumer mới trừ khi có ngoại lệ.

**Bước 3 — Migration:** mỗi consumer owner chuyển publisher/consumer sang broker mới. IDP ghi trạng thái migration và liên kết tới operation. Với message cần bảo đảm không mất hoặc xử lý trùng, nhóm xác định cách drain, replay, checkpoint và idempotency.

**Bước 4 — Drain:** sau khi tất cả consumer xác nhận, broker cũ ngừng nhận publish mới. Hệ thống chờ consumer group xử lý hết backlog hoặc chuyển message theo quy trình đã phê duyệt. Scheduled job được chạy kiểm chứng trong cửa sổ hoạt động phù hợp.

**Bước 5 — Final check:** IDP kiểm tra traffic publish/consume, subscription, consumer group, audit log và owner confirmation. Nếu vẫn có message hoặc kết nối mới, deletion bị chặn.

**Bước 6 — Approval và delete:** provider owner cùng người có thẩm quyền xác nhận. Workflow lưu cấu hình cần thiết, thực hiện snapshot/retention theo policy, thu hồi binding và credential, rồi xóa broker. Catalog giữ tombstone để truy vết và tránh vô tình đăng ký lại endpoint cũ.

| Consumer | Bằng chứng sử dụng | Hành động trước khi xóa | Điều kiện hoàn tất |
|---|---|---|---|
| `order-event-worker` | Subscription và message consumption gần đây | Chuyển consumer group và xác minh xử lý message | Không còn consumer ở broker cũ; lag bằng zero theo tiêu chí đã định |
| `shipment-service` | Publisher/consumer config và runtime traffic | Chuyển publish/consume sang broker mới | Không còn publish hoặc consume trên broker cũ |
| Reconciliation job | Lịch chạy và audit log | Chạy job kiểm chứng sau migration | Job hoàn tất trên broker mới trong cửa sổ dự kiến |

Ví dụ này cho thấy “không có traffic ngay lúc kiểm tra” chưa đủ để xóa broker: job theo lịch vẫn có thể sử dụng nó sau đó.

## 12. Bảo vệ dữ liệu, credential và khả năng khôi phục

Trước khi xóa provider, cần phân biệt dữ liệu nghiệp vụ, metadata, message chưa xử lý, backup và credential.

- Xác định data owner và retention requirement.
- Kiểm tra backup/snapshot gần nhất và bằng chứng restore đã được thử nghiệm khi cần.
- Xác định message, event hoặc job đang chờ; không xóa backlog nếu chưa có quyết định xử lý.
- Lưu metadata và audit cần thiết theo policy, kể cả khi tài nguyên vật lý đã bị xóa.
- Thu hồi credential, token, certificate và service binding theo đúng thứ tự để không làm consumer đang migration bị gián đoạn.
- Không đưa secret vào assessment record hoặc log; chỉ lưu reference và trạng thái thu hồi.
- Với tài nguyên chứa dữ liệu nhạy cảm, thực hiện xóa hoặc cryptographic erasure theo policy và lưu bằng chứng.

Không phải mọi shared service đều cần giữ snapshot. Cache có thể tái tạo, nhưng database, object storage hoặc broker có thể chứa dữ liệu cần lưu hoặc replay. Quyết định phải dựa trên loại dữ liệu và trách nhiệm owner.

## 13. Quyền, phê duyệt và thao tác khẩn cấp

Người gửi yêu cầu xóa không nhất thiết là người có quyền quyết định tác động tới mọi consumer. Quyền cần phân tách theo vai trò:

- Consumer owner xác nhận dịch vụ của mình đã chuyển đổi hoặc không còn phụ thuộc.
- Provider owner chịu trách nhiệm về vòng đời shared service và đánh giá kỹ thuật.
- Platform operator thực hiện workflow và kiểm tra điều kiện cuối.
- Security, data owner hoặc compliance approver tham gia khi dữ liệu và quyền yêu cầu.
- Người phê duyệt cuối xác nhận hành động phá hủy theo mức độ rủi ro.

Thao tác khẩn cấp có thể cần khi provider bị xâm phạm hoặc tạo rủi ro an toàn. Tuy nhiên, “force delete” phải là quy trình break-glass riêng: lý do, phạm vi, người phê duyệt, tác động dự kiến, phương án giảm thiểu, thời hạn quyền và audit đầy đủ. Nó không nên trở thành nút bỏ qua dependency check thông thường.

Nếu buộc phải ngắt provider ngay, cần thông báo consumer qua kênh vận hành phù hợp và lưu các bước giảm thiểu, như chặn truy cập, chuyển traffic hoặc thu hồi credential. Không được giả định có thể rollback một thao tác phá hủy dữ liệu.

## 14. Mô hình assessment và kết quả kiểm tra

Assessment record nên là một artifact có thể xem lại, có thời điểm hết hạn và liên kết với operation xóa.

Ví dụ cấu trúc khái niệm:

```yaml
deletionAssessment:
  assessmentId: assess-82c1
  providerRef: shared-service:orders-events
  action: decommission
  environment: production
  graphVersion: 42
  checkedAt: "2026-12-01T03:30:00Z"
  evidenceWindowDays: 45
  sources:
    catalog: complete
    subscriptions: complete
    runtimeTelemetry: complete
    auditLogs: partial
  consumers:
    - ref: service:order-event-worker
      owner: group:team-commerce
      status: migration_required
      criticality: high
    - ref: service:shipment-service
      owner: group:team-logistics
      status: migration_required
      criticality: high
  unresolved:
    - "Scheduled reconciliation job owner confirmation pending"
  decision: blocked
  expiresAt: "2026-12-08T03:30:00Z"
```

Các trạng thái đánh giá có thể gồm:

| Kết quả | Ý nghĩa |
|---|---|
| `blocked` | Có consumer chưa chuyển, bằng chứng thiếu hoặc policy không cho phép |
| `deprecation_required` | Cần thời gian thông báo và migration |
| `approval_required` | Kiểm tra kỹ thuật đạt nhưng cần người có thẩm quyền xác nhận |
| `eligible` | Các điều kiện đã đạt tại thời điểm assessment; vẫn cần final check |
| `expired` | Assessment quá hạn hoặc graph version thay đổi |
| `deleted` | Thao tác xóa đã hoàn tất và được ghi nhận |

`eligible` không phải giấy phép xóa vô thời hạn. Workflow phải kiểm tra version, consumer và policy ngay trước khi thực thi.

## 15. Quan sát và cải thiện quy trình deletion

Đội nền tảng nên đo chất lượng phát hiện dependency và độ an toàn của quy trình, không chỉ đo thời gian xóa.

| Nhóm | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Độ đầy đủ dependency | Tỷ lệ consumer có owner, tỷ lệ dependency resolve được | Catalog có đủ thông tin để đánh giá không? |
| Độ mới bằng chứng | Tuổi dữ liệu catalog, telemetry và subscription | Assessment có dựa trên dữ liệu mới không? |
| Tác động | Số consumer bị ảnh hưởng, sự cố sau decommission | Quy trình có phát hiện đúng phạm vi không? |
| Migration | Tỷ lệ consumer hoàn tất trước deadline, thời gian migration | Consumer có đủ thời gian chuyển đổi không? |
| Hiệu quả workflow | Thời gian assessment, số lần bị block, thời gian phê duyệt | Các bước kiểm tra có rõ và hiệu quả không? |
| An toàn | Deletion bị chặn do graph thay đổi, force delete, rollback hoặc recovery event | Guardrails có ngăn được thao tác nguy hiểm không? |
| Chất lượng dữ liệu | Dependency orphan, stale edge, owner unresolved | Catalog cần cải thiện phần nào? |

Nếu nhiều lần xóa bị chặn vì không xác định được owner, cần cải thiện quy trình đăng ký service và ownership. Nếu telemetry phát hiện consumer mà catalog không có, cần bổ sung cơ chế đăng ký hoặc reconcile dependency. Nếu assessment thường xuyên hết hạn, hãy cải thiện phối hợp giữa kiểm tra, phê duyệt và maintenance window.

## 16. Những sai lầm thường gặp

- **Chỉ kiểm tra service catalog:** metadata có thể thiếu hoặc cũ. Hãy kết hợp Git/IaC, subscription, runtime và owner confirmation.
- **Coi không có traffic gần đây là không có consumer:** job theo lịch hoặc workload scale-to-zero có thể chưa chạy. Hãy xét lịch và cửa sổ quan sát.
- **Xóa ngay khi không tìm thấy owner:** có thể làm gián đoạn dịch vụ vẫn hoạt động. Hãy đánh dấu owner unresolved và chặn cho tới khi xử lý.
- **Chỉ kiểm tra dependency trực tiếp:** bỏ sót service phụ thuộc gián tiếp. Hãy duyệt dependency graph theo phạm vi ảnh hưởng.
- **Không đóng đăng ký mới trước khi xóa:** consumer mới có thể xuất hiện sau assessment. Hãy freeze hoặc revalidate bằng version/fencing token.
- **Dùng assessment cũ:** quan hệ có thể thay đổi khi đang chờ phê duyệt. Hãy đặt expiry và final check.
- **Coi soft delete luôn khôi phục được:** dữ liệu hoặc credential có thể đã bị thu hồi. Hãy xác định điểm không thể quay lại.
- **Bỏ qua backlog và scheduled job:** message hoặc tác vụ chưa xử lý có thể bị mất. Hãy drain và kiểm tra theo lịch vận hành.
- **Cho phép force delete không audit:** khó xác định ai chấp nhận rủi ro và vì sao. Hãy dùng break-glass có kiểm soát.
- **Chỉ đo thời gian xóa:** xóa nhanh nhưng gây sự cố là kết quả xấu. Hãy đo tác động và độ đầy đủ dependency.

## 17. Kết luận

Trước khi xóa một shared service, IDP cần xác định chính xác phạm vi hành động, tìm consumer trực tiếp và gián tiếp, kết hợp dependency khai báo với dữ liệu runtime, xác minh owner, hoạt động theo lịch, dữ liệu và phương án khôi phục. Khi còn consumer hoặc bằng chứng chưa đầy đủ, workflow cần chặn hoặc chuyển sang deprecation và migration.

Một quy trình đáng tin cậy có assessment record, dependency graph có nguồn gốc và thời điểm cập nhật, thời hạn deprecation, drain, final revalidation, phê duyệt theo rủi ro và audit. Cơ chế freeze, version hoặc fencing token giúp tránh consumer mới xuất hiện giữa lúc kiểm tra và xóa. Nhờ đó, đội nền tảng có thể thu hồi shared services có trật tự mà không vô tình làm gián đoạn các dịch vụ vẫn đang phụ thuộc.
