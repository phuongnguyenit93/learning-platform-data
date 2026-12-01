# Quản lý vòng đời từ tạo mới đến thay đổi dung lượng và ngừng sử dụng

Internal Developer Platform (IDP) thường cung cấp các năng lực dùng chung như database, cache, message broker, object storage, search, secrets, certificate và dịch vụ quan sát. Nhóm phát triển cần có thể yêu cầu những năng lực này, kết nối chúng với ứng dụng, thay đổi dung lượng khi nhu cầu tăng và ngừng sử dụng khi không còn cần thiết. Nếu mỗi bước đều phải mở ticket cho đội vận hành, thời gian chờ tăng và thông tin về tài nguyên dễ bị phân tán.

**Dịch vụ dùng chung (shared service)** là một năng lực được đội nền tảng hoặc một đội chuyên trách vận hành cho nhiều workload hay nhóm sử dụng theo một hợp đồng được công bố. Một service instance có thể phục vụ một ứng dụng, một nhóm hoặc nhiều consumer tùy mô hình cô lập. Vòng đời của nó bao gồm yêu cầu, cấp phát, cấu hình kết nối, sử dụng, thay đổi, bảo trì, phục hồi và thu hồi.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, shared services là sản phẩm nội bộ có owner, catalog entry, service plan, policy, trạng thái và quy trình vận hành. Quản lý vòng đời cần bảo đảm developer có thể tự phục vụ, còn đội nền tảng vẫn kiểm soát được quyền truy cập, dung lượng, chi phí, tính sẵn sàng và dữ liệu khi tài nguyên được thay đổi hoặc xóa.

## Shared service là một sản phẩm có hợp đồng

Một shared service không chỉ là một database hay cluster mà đội nền tảng tạo sẵn. Để được tiêu thụ an toàn, nó cần có hợp đồng cho biết dịch vụ cung cấp điều gì, ai chịu trách nhiệm, giới hạn nào áp dụng và người dùng thực hiện những thao tác nào trong suốt vòng đời.

Một service offering trong catalog thường mô tả:

| Thuộc tính | Nội dung cần công bố |
|---|---|
| Tên và mục đích | Loại năng lực, trường hợp sử dụng phù hợp và trường hợp không phù hợp |
| Owner | Đội vận hành, kênh hỗ trợ và escalation path |
| Service tier | Mức độ quan trọng, availability target và hỗ trợ |
| Plans | Các cấu hình hoặc mức dung lượng được phép chọn |
| Isolation model | Dùng chung cluster, database riêng, schema riêng hay instance riêng |
| Network access | Cách kết nối, vùng mạng và quy tắc egress |
| Identity and binding | Cách cấp danh tính, credential hoặc endpoint cho consumer |
| Capacity and quota | Giới hạn, cách đo sử dụng và quy trình tăng hạn mức |
| Lifecycle operations | Tạo, bind, resize, upgrade, backup, restore và decommission |
| Reliability | Backup, retention, RPO, RTO, maintenance window và SLO |
| Security | Encryption, access policy, audit và data classification |
| Cost | Cách tính chi phí, owner chịu phí và cảnh báo ngân sách |

Hợp đồng cần dùng ngôn ngữ của consumer. Developer muốn biết họ nhận được endpoint nào, quyền gì, dung lượng bao nhiêu, có thể tăng ra sao và điều gì xảy ra khi dịch vụ bảo trì. Chi tiết cluster, node pool hay cách đội nền tảng triển khai phía sau chỉ cần công bố khi nó ảnh hưởng đến lựa chọn hoặc cam kết của người dùng.

### Phân biệt service offering, instance và binding

Ba khái niệm này giúp mô hình hóa vòng đời rõ ràng:

- **Service offering:** loại dịch vụ được catalog công bố, ví dụ PostgreSQL, Redis hoặc object storage.
- **Service instance:** một tài nguyên hoặc miền tài nguyên được tạo theo plan và thuộc một owner cụ thể.
- **Service binding:** thông tin và quyền để một workload tiêu thụ instance, chẳng hạn endpoint, database name, workload identity hoặc secret reference.

Một offering có thể tạo nhiều instance. Một instance có thể có một hoặc nhiều binding nếu isolation policy cho phép. Xóa một binding thường có nghĩa thu hồi quyền của một consumer; xóa instance có nghĩa ngừng dịch vụ và có thể làm mất dữ liệu của tất cả consumer. Hai thao tác này không được đánh đồng.

## Các vai trò trong vòng đời

Vòng đời shared service có nhiều bên tham gia. Việc xác định owner và quyền ở từng bước giúp tránh trường hợp tài nguyên tồn tại nhưng không ai chịu trách nhiệm hoặc một consumer tự ý thay đổi tài nguyên dùng chung.

| Vai trò | Trách nhiệm |
|---|---|
| Service owner | Chịu trách nhiệm chất lượng, capacity, security, lifecycle và SLO của offering |
| Platform operator | Quản lý catalog, control plane, policy, automation và tích hợp |
| Consumer team | Khai báo nhu cầu, quản lý ứng dụng, binding và dữ liệu theo trách nhiệm |
| Approver | Phê duyệt thao tác vượt quota hoặc có rủi ro cao theo policy |
| Security/compliance | Định nghĩa yêu cầu phân loại dữ liệu, truy cập, retention và audit |
| FinOps hoặc cost owner | Theo dõi phân bổ chi phí, ngân sách và mức sử dụng |
| Automation identity | Thực hiện provision hoặc thay đổi bằng quyền máy được giới hạn |

Một nhóm có thể đảm nhiệm nhiều vai trò, nhưng các thao tác rủi ro cao nên có phân tách nhiệm vụ phù hợp. Ví dụ, người đề xuất tăng dung lượng production có thể không phải người duyệt thay đổi đó.

## Vòng đời tổng thể của một service instance

Một service instance thường đi qua các trạng thái sau. Tên trạng thái là ví dụ; IDP cần chuẩn hóa state machine và định nghĩa chuyển trạng thái cụ thể.

| Trạng thái | Ý nghĩa |
|---|---|
| Requested | Yêu cầu đã được tiếp nhận |
| Validating | Đang kiểm tra input, quyền, quota và policy |
| AwaitingApproval | Đang chờ phê duyệt |
| Provisioning | Đang tạo tài nguyên |
| Configuring | Đang áp dụng cấu hình, network và identity |
| Ready | Đã đạt điều kiện sử dụng và có thể tạo binding |
| Updating | Đang thay đổi cấu hình hoặc phiên bản |
| Resizing | Đang thay đổi dung lượng hoặc capacity |
| Maintenance | Đang trong cửa sổ bảo trì |
| Degraded | Dịch vụ còn hoạt động nhưng một số điều kiện không đạt |
| Failed | Thao tác hoặc instance không đạt tiêu chí |
| Retiring | Đang chuẩn bị ngừng sử dụng |
| Deleting | Đang thu hồi tài nguyên |
| Deleted | Đã xóa theo policy |
| Retained | Tài nguyên đã ngừng phục vụ nhưng dữ liệu được giữ theo thời hạn |

Một operation có thể kết thúc thành công trong khi instance vẫn tiếp tục hoạt động. Ví dụ, operation provision thành công và instance chuyển sang Ready. Sau đó, instance có vòng đời riêng và có thể chuyển sang Degraded hoặc Maintenance. API cần phân biệt trạng thái của operation với trạng thái của resource.

Các chuyển trạng thái phải được kiểm tra. Không thể chuyển thẳng từ Requested sang Ready nếu chưa xác minh tài nguyên và binding. Không thể chuyển từ Retiring về Ready nếu quy trình thu hồi đã xóa dữ liệu hoặc credential; nếu muốn phục hồi, cần một operation restore hoặc reprovision có chủ đích.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> AwaitingApproval
    Validating --> Provisioning
    AwaitingApproval --> Provisioning
    Provisioning --> Configuring
    Configuring --> Ready
    Ready --> Updating
    Ready --> Resizing
    Ready --> Maintenance
    Updating --> Ready
    Resizing --> Ready
    Maintenance --> Ready
    Ready --> Degraded
    Degraded --> Ready
    Ready --> Retiring
    Degraded --> Retiring
    Retiring --> Deleting
    Deleting --> Deleted
    Deleting --> Retained
    Validating --> Failed
    Provisioning --> Failed
    Configuring --> Failed
~~~

Sơ đồ chỉ mô tả các nhánh chính. Thực tế cần thêm quy tắc retry, compensation, cancellation, trạng thái partial failure và quyền cho phép từng transition.

## Tạo mới: từ catalog request đến instance sẵn sàng

Tạo một shared service nên là một quy trình self-service có kiểm soát. Developer bắt đầu từ catalog, chọn offering và plan, khai báo owner, môi trường, phân loại dữ liệu và các thuộc tính cần thiết.

Một quy trình tạo mới thường gồm:

1. **Khám phá offering:** đọc mô tả, service tier, giới hạn, chi phí và hướng dẫn sử dụng.
2. **Chọn plan:** chọn mức dung lượng, isolation và tính năng phù hợp với workload.
3. **Khai báo owner và mục đích:** liên kết instance với service catalog, nhóm chịu trách nhiệm và môi trường.
4. **Xác thực quyền:** kiểm tra caller có được tạo loại instance đó trong phạm vi yêu cầu không.
5. **Kiểm tra policy và quota:** xác minh data classification, region, network, ngân sách và capacity.
6. **Phê duyệt nếu cần:** ví dụ instance production, dữ liệu nhạy cảm hoặc vượt quota.
7. **Provision:** controller hoặc service broker tạo tài nguyên từ provider.
8. **Configure:** áp dụng encryption, backup, monitoring, network policy và maintenance policy.
9. **Verify:** kiểm tra health, connectivity, quota và cấu hình bảo vệ.
10. **Publish:** cập nhật catalog, trả instance ID và cho phép tạo binding.

Yêu cầu nên có idempotency key. Nếu client timeout sau khi provider đã tạo database, lần gửi lại cùng key cần trả về cùng operation hoặc instance thay vì tạo thêm tài nguyên. Operation ID giúp developer theo dõi tiến độ khi việc cấp phát kéo dài.

### Ví dụ yêu cầu tạo PostgreSQL

~~~http
POST /v1/service-instances
Authorization: Bearer <access-token>
Idempotency-Key: orders-db-dev-2026-12
Content-Type: application/json
~~~

~~~json
{
  "offering": "postgresql",
  "plan": "development-small",
  "name": "orders-db-dev",
  "owner": "team-commerce",
  "environment": "development",
  "dataClassification": "internal",
  "region": "region-a"
}
~~~

Response có thể là:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-781
~~~

~~~json
{
  "operationId": "op-781",
  "resource": {
    "id": "dbi-204",
    "kind": "service-instance",
    "statusUrl": "/v1/service-instances/dbi-204"
  },
  "status": "PROVISIONING"
}
~~~

Các endpoint và field chỉ mang tính minh họa. Contract thực tế cần định nghĩa schema, default, error codes, idempotency scope và thời hạn lưu operation.

## Provisioning và binding cho consumer

Sau khi instance được tạo, consumer cần một cách an toàn để kết nối. Binding có thể tạo endpoint, database/schema, role, workload identity hoặc secret reference. Nền tảng nên cấp đúng quyền cần thiết cho từng consumer.

Ví dụ, hai workload cùng sử dụng một PostgreSQL instance có thể nhận hai database role riêng. Nếu một workload bị xâm phạm, việc thu hồi binding của nó không cần làm mất quyền của consumer khác.

Một binding nên lưu:

- Instance ID và consumer workload ID.
- Owner và môi trường.
- Danh tính hoặc principal được cấp.
- Phạm vi quyền như read-only, read-write hoặc admin theo policy.
- Network location và endpoint reference.
- Secret reference hoặc phương thức xác thực.
- Thời điểm tạo, trạng thái và lịch sử thay đổi.
- Thời hạn hoặc điều kiện thu hồi nếu có.

Không nên đưa password hoặc token trực tiếp vào service catalog hoặc event log. Catalog có thể hiển thị nơi lấy secret reference và trạng thái binding, còn credential thực tế được cấp qua secret manager hoặc workload identity.

Khi consumer không còn cần instance, thu hồi binding là bước cần thiết trước hoặc trong quá trình decommission. Nếu instance dùng chung cho nhiều nhóm, cần xác định chính xác binding nào thuộc consumer đang rời đi.

## Thay đổi dung lượng: hiểu đúng nhu cầu capacity

Dung lượng shared service có nhiều chiều. Với database, nó có thể là CPU, memory, storage, IOPS, connection limit, throughput và replica. Với message broker, nó có thể là partition, throughput, retention và consumer capacity. Với object storage, nó có thể là dung lượng, request rate và lifecycle retention.

Không nên mô tả mọi thay đổi bằng một trường size duy nhất. Catalog cần cho biết plan giới hạn những yếu tố nào và thay đổi nào có thể thực hiện online.

Một yêu cầu resize có thể phát sinh khi:

- Storage hoặc memory tiến gần ngưỡng cảnh báo.
- CPU, IOPS hoặc connection pool thường xuyên bão hòa.
- Throughput tăng do lượng consumer hoặc workload tăng.
- Một service chuyển từ development sang production tier.
- Dữ liệu hoặc retention tăng theo thời gian.
- Workload được tối ưu và có thể giảm tài nguyên để tiết kiệm chi phí.

### Vertical và horizontal scaling

**Vertical scaling** tăng hoặc giảm tài nguyên của một instance, ví dụ CPU, memory hoặc storage. Nó thường dễ hiểu nhưng có giới hạn theo kích thước máy và provider; một số thay đổi có thể cần restart hoặc failover.

**Horizontal scaling** tăng số node, replica, shard hoặc partition để phân phối tải. Nó có thể tăng capacity nhưng làm tăng độ phức tạp về replication, consistency, routing, rebalancing và vận hành.

| Cách thay đổi | Ví dụ | Điểm cần đánh giá |
|---|---|---|
| Tăng compute | Thêm CPU hoặc memory cho database | Có cần restart/failover không; có đủ capacity không |
| Tăng storage | Mở rộng volume hoặc storage quota | Có thể mở rộng online không; tốc độ tăng và giới hạn provider |
| Tăng connection capacity | Nâng giới hạn connection hoặc dùng pooler | Database có thực sự xử lý được thêm concurrency không |
| Thêm replica | Thêm read replica hoặc broker node | Replication lag, consistency và failover |
| Chia shard/partition | Phân vùng dữ liệu hoặc message | Key distribution, migration và routing |
| Giảm dung lượng | Hạ plan hoặc thu hẹp tài nguyên | Có nguy cơ mất dữ liệu, giảm headroom hoặc gián đoạn không |

Tăng số replica không nhất thiết tăng khả năng ghi. Read replica có thể tăng năng lực đọc nhưng không làm write throughput tăng tương ứng. Thêm broker node cũng cần xem replication factor, partition placement và network. Đội nền tảng phải mô tả rõ mỗi loại scale cải thiện giới hạn nào.

## Quy trình resize an toàn

Thay đổi dung lượng có thể ảnh hưởng đến latency, availability và chi phí. Không nên thực hiện chỉ vì một metric vượt ngưỡng trong vài phút. Cần phân biệt tải đột biến, xu hướng tăng bền vững, cấu hình chưa tối ưu và giới hạn của dependency.

Một quy trình resize có thể gồm:

1. **Quan sát baseline:** xem xu hướng sử dụng, saturation, growth rate, error và headroom.
2. **Xác định bottleneck:** CPU, memory, storage, IOPS, connection, network hay giới hạn dịch vụ.
3. **Chọn thay đổi:** vertical, horizontal, partition, connection pool hoặc tối ưu workload.
4. **Kiểm tra khả năng provider:** capacity vùng, quota, giới hạn plan và điều kiện downtime.
5. **Đánh giá tác động:** replication lag, connection reset, failover, data migration và chi phí.
6. **Kiểm tra quyền và approval:** production hoặc vượt budget có thể cần phê duyệt.
7. **Thực hiện theo operation:** ghi desired plan, tạo operation và áp dụng theo bước.
8. **Theo dõi:** kiểm tra health, latency, error, capacity và trạng thái hội tụ.
9. **Xác nhận kết quả:** so sánh với tiêu chí đã định nghĩa.
10. **Rollback hoặc tiếp tục:** nếu thay đổi không đạt điều kiện, chuyển về cấu hình an toàn hoặc thực hiện phương án khắc phục.

Đối với thay đổi có thể gây downtime, cần maintenance window, thông báo consumer, drain connection và kế hoạch phục hồi. Với thay đổi online, vẫn cần theo dõi vì provider có thể giới hạn tốc độ hoặc thực hiện rebalance trong nền.

### Ví dụ manifest resize

~~~yaml
apiVersion: platform.example/v1
kind: ServiceInstanceChange
metadata:
  name: orders-db-capacity-change
  owner: team-commerce
spec:
  instanceRef: dbi-204
  changeType: resize
  targetPlan: production-medium
  capacity:
    storageGiB: 500
    readReplicas: 2
  effectiveWindow:
    mode: maintenance-window
    window: sunday-01:00-03:00
  approval:
    required: true
  validation:
    requireBackup: true
    verifyAfterChange: true
~~~

Đây là cấu trúc minh họa. Nền tảng cần xác định plan hợp lệ, thứ tự thay đổi, điều kiện backup, khả năng rollback và trường nào do consumer được khai báo. Người dùng không nên tự gửi trạng thái đã hoàn tất; controller cập nhật observed status sau khi kiểm chứng provider.

## Capacity planning và quota

Một shared service phục vụ nhiều consumer cần dự báo capacity ở cả cấp instance và cấp nền tảng. Nếu chỉ theo dõi tổng CPU hoặc storage, một tenant có thể chiếm phần lớn năng lực và ảnh hưởng các tenant khác.

Nên theo dõi:

- Tổng capacity đã cấp và capacity còn khả dụng.
- Peak và sustained utilization.
- Growth rate của dữ liệu, request và connection.
- Headroom cho failover, maintenance và burst.
- Quota theo tenant, team, environment và service tier.
- Provider quota theo region, account hoặc project.
- Chi phí hiện tại và dự báo theo plan.
- Tác động của scale lên các consumer khác.

Quota là giới hạn chính sách cho người dùng; capacity là khả năng kỹ thuật thực tế của provider. Một team có quota 1 TiB vẫn không thể được cấp thêm nếu region đã hết capacity. Ngược lại, còn capacity không có nghĩa mọi consumer đều được quyền sử dụng mà không cần kiểm tra budget và policy.

Khi không đủ capacity, API nên trả trạng thái hoặc lỗi có thể hành động: thiếu quota, provider capacity unavailable, cần chọn region khác hoặc cần approval. Không nên để operation ở trạng thái Provisioning vô thời hạn.

## Thay đổi cấu hình, phiên bản và bảo trì

Vòng đời shared service không chỉ gồm tạo và resize. Đội vận hành cần thay đổi cấu hình, vá lỗi, nâng cấp phiên bản, xoay vòng credential và thực hiện bảo trì định kỳ.

Một thay đổi cần mô tả:

- Thuộc tính nào thay đổi và giá trị hiện tại/mục tiêu.
- Có yêu cầu restart, failover hoặc migration không.
- Consumer nào bị ảnh hưởng.
- Có thể áp dụng rolling hay cần maintenance window.
- Cần backup hoặc snapshot trước khi thay đổi không.
- Có thể rollback về phiên bản hoặc cấu hình cũ không.
- Tiêu chí xác nhận sau thay đổi.
- Thông báo và thời gian chuẩn bị cho consumer.

Với thay đổi database major version, có thể cần migration dữ liệu hoặc replication sang instance mới rồi chuyển traffic. Với cache, thay đổi cấu hình eviction hoặc memory policy có thể làm giảm hit ratio hoặc gây tải dồn lên database. Với message broker, nâng cấp có thể ảnh hưởng protocol, client compatibility và partition leadership.

Nên tách thao tác cấu hình thông thường khỏi thay đổi có rủi ro cao. Các thay đổi nhỏ có thể self-service trong giới hạn; thay đổi ảnh hưởng toàn instance hoặc nhiều consumer có thể cần approval và maintenance window.

## Backup, restore và disaster recovery

Shared service thường chứa dữ liệu quan trọng của nhiều ứng dụng. Backup phải được thiết kế theo loại dữ liệu, mức quan trọng và cam kết của service tier.

Các khái niệm cần công bố:

- **Backup frequency:** tần suất tạo bản sao lưu.
- **Retention:** thời gian giữ bản backup.
- **RPO:** lượng dữ liệu tối đa có thể mất tính theo thời gian.
- **RTO:** thời gian mục tiêu để khôi phục dịch vụ.
- **Point-in-time recovery:** khả năng khôi phục về một thời điểm.
- **Restore scope:** khôi phục toàn instance, database, schema hay object.
- **DR location:** vị trí dự phòng và quy tắc truy cập.
- **Restore validation:** cách kiểm tra dữ liệu và ứng dụng sau khi phục hồi.

Backup không đồng nghĩa với replication. Replication giúp duy trì bản sao để tăng availability hoặc hỗ trợ đọc, nhưng lỗi xóa nhầm hoặc dữ liệu bị hỏng có thể được sao chép sang replica. Backup cần có lịch sử và khả năng phục hồi độc lập.

Restore cũng là một thao tác thay đổi có rủi ro. Cần xác định target instance, thời điểm khôi phục, dữ liệu có bị ghi đè không, consumer nào cần dừng ghi và cách xác minh sau restore. Nên thử restore định kỳ; một bản backup chưa từng được khôi phục thử chưa chứng minh có thể dùng khi sự cố xảy ra.

## Ngừng sử dụng: decommission có kiểm soát

Xóa một shared service instance có thể làm gián đoạn nhiều workload hoặc khiến dữ liệu không thể phục hồi. Decommission cần là một quy trình riêng, có xác minh dependency, thông báo, backup, thu hồi quyền và retention.

Không nên xóa instance chỉ vì một owner không còn hoạt động hoặc một binding không có traffic trong vài ngày. Cần xác minh tài nguyên không còn được sử dụng và có quyết định rõ về dữ liệu.

Một quy trình decommission thường gồm:

1. **Request retirement:** owner gửi yêu cầu và lý do ngừng sử dụng.
2. **Discover dependencies:** liệt kê consumer, binding, job, pipeline và hệ thống phụ thuộc.
3. **Confirm ownership:** xác minh owner hiện tại và người có quyền phê duyệt.
4. **Notify consumers:** thông báo thời điểm dừng, ảnh hưởng và phương án chuyển đổi.
5. **Freeze changes:** hạn chế tạo binding mới hoặc thay đổi không cần thiết.
6. **Migrate or detach:** chuyển consumer sang instance khác, export dữ liệu hoặc thu hồi binding.
7. **Verify unused:** kiểm tra connection, request, scheduled task và dependency còn hoạt động.
8. **Backup and retain:** tạo backup cuối cùng và áp dụng retention theo policy.
9. **Revoke access:** thu hồi credential, workload identity, network rule và key liên quan.
10. **Delete provider resource:** xóa instance hoặc chuyển sang trạng thái retained.
11. **Update catalog and billing:** đánh dấu Deleted/Retained, ngừng tính phí phù hợp và lưu audit.
12. **Purge after retention:** xóa dữ liệu còn giữ khi hết thời hạn và đáp ứng yêu cầu pháp lý.

### Retire, delete và purge là các hành động khác nhau

- **Retire:** ngừng nhận consumer mới và bắt đầu rút dịch vụ khỏi sử dụng.
- **Delete:** xóa resource khỏi provider hoặc ngừng instance theo cơ chế của dịch vụ.
- **Retain:** giữ snapshot hoặc dữ liệu ở chế độ không phục vụ để đáp ứng retention hoặc khả năng phục hồi.
- **Purge:** xóa vĩnh viễn dữ liệu và bản sao theo chính sách.

Catalog cần phản ánh trạng thái thật. Một instance có thể đã bị xóa khỏi provider nhưng backup vẫn đang được giữ. Trong trường hợp đó, không nên hiển thị đơn giản là đã xóa hoàn toàn nếu dữ liệu vẫn tồn tại trong retention store.

### Kiểm tra dependency trước khi xóa

Service catalog và binding registry nên cho biết workload nào đang sử dụng instance. Có thể kết hợp metadata, network flow, audit và telemetry để xác minh mức sử dụng. Tuy nhiên, không có traffic trong một khoảng thời gian ngắn không chứng minh tài nguyên không còn phụ thuộc; scheduled job hoặc workload theo mùa có thể chỉ truy cập định kỳ.

Nếu còn consumer, hệ thống nên chặn deletion hoặc yêu cầu xác nhận ngoại lệ có chủ sở hữu. Với tài nguyên dùng chung, có thể thu hồi từng binding trước và chỉ xóa instance khi không còn consumer hợp lệ.

~~~mermaid
flowchart TD
    A["Retirement requested"] --> B["Discover consumers and dependencies"]
    B --> C{"Any active consumer?"}
    C -->|Yes| D["Notify and migrate / detach consumers"]
    D --> B
    C -->|No| E["Owner and policy approval"]
    E --> F["Final backup and retention decision"]
    F --> G["Revoke bindings, identities and network access"]
    G --> H["Delete provider resource"]
    H --> I["Update catalog, billing and audit"]
    I --> J["Purge after retention period"]
~~~

## Quản lý dependency và migration giữa instance

Một shared service có thể trở thành dependency quan trọng của nhiều workload. Khi nâng cấp, resize lớn hoặc decommission, nền tảng cần biết consumer nào bị ảnh hưởng và có kế hoạch chuyển đổi.

Migration có thể gồm:

- Tạo instance đích với plan và policy mới.
- Đồng bộ dữ liệu ban đầu.
- Bật replication hoặc cơ chế change data capture nếu phù hợp.
- Kiểm tra schema, version và compatibility.
- Chuyển consumer theo từng nhóm hoặc từng workload.
- Xác minh read/write và consistency.
- Chuyển endpoint hoặc binding.
- Theo dõi lỗi và latency sau cutover.
- Giữ instance nguồn trong một khoảng rollback có kiểm soát.
- Xóa nguồn sau khi owner xác nhận và hết retention cần thiết.

Không phải mọi service đều hỗ trợ migration online. Một số loại dữ liệu cần maintenance window hoặc downtime. Contract phải công bố khả năng và giới hạn này để consumer lập kế hoạch.

Với shared service nhiều tenant, migration có thể diễn ra theo từng tenant để giảm phạm vi ảnh hưởng. Tuy nhiên, cần kiểm tra isolation và tránh để dữ liệu của một tenant được sao chép sang miền truy cập của tenant khác.

## Bảo mật và phân tách tenant

Shared service có thể phục vụ nhiều nhóm, nhưng dùng chung hạ tầng không đồng nghĩa chia sẻ quyền truy cập dữ liệu. Isolation model cần được lựa chọn theo mức độ nhạy cảm, rủi ro và đặc tính dịch vụ.

Các mô hình phổ biến:

| Mô hình | Cách ly | Đánh đổi |
|---|---|---|
| Shared instance, shared schema/namespace | Phụ thuộc mạnh vào authorization ở tầng ứng dụng | Chi phí thấp, nhưng rủi ro ảnh hưởng chéo cao hơn |
| Shared instance, database/schema riêng | Có ranh giới logic theo consumer | Cần quản lý quota, connection và migration |
| Dedicated instance | Tách tài nguyên và cấu hình cho một consumer | Chi phí cao hơn, isolation tốt hơn |
| Dedicated cluster/account | Ranh giới hạ tầng và quyền mạnh hơn | Phức tạp vận hành và capacity planning |

Các kiểm soát nên bao gồm:

- Workload identity riêng cho từng consumer.
- Quyền tối thiểu theo database, schema, bucket hoặc topic.
- Encryption at rest và in transit.
- Network segmentation và private endpoint khi phù hợp.
- Secret rotation và thu hồi binding.
- Audit truy cập và thao tác quản trị.
- Data classification, retention và deletion policy.
- Giới hạn noisy neighbor qua quota và resource isolation.

Không nên cấp một credential quản trị dùng chung cho tất cả consumer. Nếu một workload bị xâm phạm, quyền của nó cần có phạm vi giới hạn và có thể thu hồi độc lập.

## Observability, SLO và hỗ trợ vận hành

Đội service owner cần theo dõi sức khỏe của offering và từng instance. Consumer cần xem trạng thái và các thông tin có thể hành động.

Các tín hiệu thường gồm:

- Availability và request success rate.
- Latency theo phân vị.
- CPU, memory, storage, IOPS và connection saturation.
- Queue lag, throughput và message age đối với broker.
- Replication lag và failover state đối với database.
- Cache hit ratio và eviction rate đối với cache.
- Backup success, restore test và age of last successful backup.
- Provisioning/resize duration và operation failure rate.
- Binding count, active consumers và unused capacity.
- Cost theo instance, team và environment.

SLO nên được định nghĩa theo service tier. Một service development có thể không cần cùng cam kết availability hoặc RTO với service production quan trọng. Không nên công bố một SLO chung mà không nói rõ phạm vi đo, maintenance window và các ngoại lệ.

Khi cảnh báo, cần liên kết instance ID, offering, owner, consumer và runbook. Một sự cố ở shared service có thể ảnh hưởng nhiều ứng dụng; thông báo cần xác định phạm vi consumer bị tác động và trạng thái khắc phục.

## API và automation cho lifecycle operations

Self-service API giúp các thao tác lifecycle có thể được gọi từ portal, CLI, pipeline hoặc workflow. API cần dùng resource identity ổn định và operation record cho công việc kéo dài.

Một bộ endpoint minh họa:

| Method | Endpoint | Mục đích |
|---|---|---|
| GET | /v1/service-offerings | Liệt kê offering và plan |
| POST | /v1/service-instances | Yêu cầu tạo instance |
| GET | /v1/service-instances/{id} | Xem trạng thái và cấu hình hiệu lực |
| POST | /v1/service-instances/{id}/bindings | Tạo binding cho consumer |
| DELETE | /v1/service-instances/{id}/bindings/{bindingId} | Thu hồi binding |
| POST | /v1/service-instances/{id}/changes | Yêu cầu resize hoặc thay đổi cấu hình |
| POST | /v1/service-instances/{id}/backups | Yêu cầu backup theo policy |
| POST | /v1/service-instances/{id}/restores | Yêu cầu restore |
| POST | /v1/service-instances/{id}/retirements | Yêu cầu decommission |
| GET | /v1/operations/{operationId} | Theo dõi thao tác bất đồng bộ |

Các endpoint chỉ minh họa cách tổ chức contract. Mỗi operation cần xác định quyền, approval, idempotency, trạng thái trung gian, lỗi và điều kiện hoàn thành.

API không nên cho phép consumer gửi một lệnh xóa tức thì cho instance dùng chung mà không có bước kiểm tra dependency và policy. Hành động nhạy cảm cần được biểu diễn như một operation có trạng thái và audit.

## Ví dụ: vòng đời PostgreSQL dùng chung

Giả sử team-commerce yêu cầu PostgreSQL cho orders-api. Ban đầu họ chọn plan development-small để thử nghiệm. Khi tải tăng và dữ liệu chuyển sang production, họ cần nâng dung lượng, bật read replica và tăng yêu cầu backup. Sau một thời gian, nhóm chuyển ứng dụng sang một nền tảng dữ liệu khác và muốn ngừng instance cũ.

Một hành trình có kiểm soát:

1. Developer chọn PostgreSQL offering và plan development-small trong catalog.
2. API xác thực owner, môi trường, quota và data classification.
3. Controller tạo instance, bật encryption, backup và network policy.
4. Binding được cấp cho orders-api với role riêng.
5. Metrics cho thấy storage và connection tăng liên tục; owner xem dashboard và đề xuất resize.
6. Policy kiểm tra target plan, capacity vùng, chi phí và maintenance window.
7. Approval được ghi nhận; workflow tạo backup và thực hiện thay đổi dung lượng.
8. Controller xác minh health, storage, connection và replication trước khi operation hoàn tất.
9. Khi chuyển hệ thống, owner tạo instance đích, migration dữ liệu và chuyển binding.
10. Instance cũ được đánh dấu Retiring; catalog xác minh không còn consumer.
11. Credential và network access cũ bị thu hồi; backup cuối được giữ theo retention.
12. Provider resource được xóa, billing được cập nhật và audit record được lưu.
13. Sau khi retention hết hạn, dữ liệu được purge theo policy.

Trong suốt hành trình, service catalog liên kết instance với owner, workload, binding, operation, dashboard và runbook. Nhờ đó, đội nền tảng biết ai đang sử dụng tài nguyên và developer biết thay đổi nào đang diễn ra.

## Xử lý lỗi và các trường hợp một phần

Lifecycle operation có thể thất bại sau khi một số side effect đã xảy ra. Ví dụ, provider đã tăng storage nhưng bước cập nhật catalog bị lỗi. Hoặc backup thành công nhưng resize thất bại. Hệ thống cần lưu checkpoint và trạng thái từng bước để có thể tiếp tục hoặc bù trừ.

Các nguyên tắc:

- Dùng idempotency key cho request tạo và thay đổi.
- Ghi operation state bền vững trước khi trả response tiếp nhận.
- Phân biệt lỗi tạm thời, lỗi policy và unknown outcome.
- Retry có giới hạn và backoff.
- Tra cứu trạng thái provider trước khi lặp thao tác có side effect.
- Ghi rõ partial completion và tài nguyên đã thay đổi.
- Có compensation hoặc hướng dẫn can thiệp thủ công khi không thể rollback.
- Không đánh dấu instance Ready chỉ vì workflow đã kết thúc; cần kiểm tra trạng thái thực tế.
- Khi operation hết hạn, giữ đủ thông tin để operator tiếp tục điều tra.

Với decommission, nếu đã thu hồi một binding nhưng bước xóa instance thất bại, trạng thái cần thể hiện instance đang ở Retiring hoặc Deleting. Không nên trả nó về Ready một cách tự động nếu một phần quyền truy cập đã bị thu hồi.

## Những sai lầm thường gặp

- **Xem shared service như tài nguyên vô chủ:** không có owner, SLO hoặc kênh hỗ trợ.
- **Chỉ quản lý việc tạo mới:** không có quy trình resize, upgrade, backup, restore và retirement.
- **Gộp instance và binding:** thu hồi một consumer có thể vô tình xóa cả tài nguyên dùng chung.
- **Không ghi nhận dependency:** xóa instance khi scheduled job hoặc consumer khác vẫn sử dụng.
- **Dùng một credential cho mọi consumer:** không thể thu hồi độc lập và tăng phạm vi ảnh hưởng khi lộ lọt.
- **Tăng replica mà không xác định bottleneck:** chi phí tăng nhưng giới hạn thực tế không được giải quyết.
- **Không kiểm tra quota và provider capacity:** operation có thể treo hoặc thất bại muộn.
- **Coi replication là backup:** lỗi xóa hoặc hỏng dữ liệu có thể lan sang replica.
- **Không thử restore:** backup tồn tại nhưng không có bằng chứng phục hồi được.
- **Xóa ngay khi owner yêu cầu:** bỏ qua migration, retention, approval và audit.
- **Không tách retire, delete và purge:** trạng thái dữ liệu sau khi ngừng dịch vụ trở nên mơ hồ.
- **Không theo dõi chi phí theo owner:** tài nguyên không còn dùng vẫn tiếp tục tiêu thụ ngân sách.
- **Coi operation thành công là instance khỏe mạnh:** cần phân biệt trạng thái của thao tác với trạng thái thực tế của dịch vụ.

## Checklist quản lý vòng đời shared service

| Giai đoạn | Câu hỏi cần xác nhận |
|---|---|
| Catalog | Offering, plan, owner, SLO, cost và giới hạn có được công bố không? |
| Request | Caller, owner, môi trường và data classification có rõ không? |
| Provision | Có kiểm tra quyền, quota, capacity và approval không? |
| Binding | Consumer có identity và quyền riêng, có thể thu hồi độc lập không? |
| Resize | Bottleneck, tác động, downtime, backup và rollback đã được đánh giá chưa? |
| Upgrade | Compatibility, migration, maintenance window và thông báo đã rõ chưa? |
| Backup | RPO, RTO, retention và restore test có đáp ứng service tier không? |
| Dependency | Có biết workload, job và pipeline nào đang sử dụng instance không? |
| Decommission | Có owner approval, consumer migration, final backup và access revocation không? |
| Retention | Retire, delete, retain và purge có được phân biệt rõ không? |
| Security | Tenant isolation, encryption, network, secrets và audit có đầy đủ không? |
| Operations | Có operation ID, trạng thái, retry, partial failure và runbook không? |
| Cost | Chi phí và capacity được phân bổ theo owner, plan và môi trường không? |
| Observability | Có SLO, capacity metrics, backup status và consumer impact không? |

## Kết luận

Quản lý shared service là quản lý toàn bộ vòng đời của một sản phẩm nội bộ: từ catalog request và provisioning, tạo binding cho consumer, thay đổi cấu hình và dung lượng, nâng cấp, backup/restore cho đến retirement và purge. Mỗi bước cần có owner, quyền, trạng thái, policy và bằng chứng vận hành rõ ràng.

Đối với IDP, self-service API và controller giúp tự động hóa các thao tác phổ biến; service catalog liên kết instance với consumer và owner; policy engine kiểm tra quota, security và approval; telemetry cho biết capacity và mức độ ảnh hưởng. Khi phân biệt offering, instance và binding, đánh giá đúng tác động resize và decommission có kiểm soát, đội nền tảng có thể cung cấp dịch vụ dùng chung hiệu quả mà vẫn bảo vệ dữ liệu, độ tin cậy và ngân sách của tổ chức.

