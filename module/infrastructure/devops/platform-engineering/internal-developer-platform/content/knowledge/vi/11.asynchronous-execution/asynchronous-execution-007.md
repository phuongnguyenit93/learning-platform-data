# Ngăn hai công việc cùng thay đổi một tài nguyên theo cách xung đột

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) tiếp nhận yêu cầu tự phục vụ và điều phối các công việc bất đồng bộ như tạo môi trường, thay đổi cấu hình, mở rộng tài nguyên, triển khai hoặc thu hồi dịch vụ. Nhiều yêu cầu có thể đến gần như cùng lúc và được xử lý bởi nhiều worker, pipeline hoặc controller. Nếu hai công việc cùng đọc rồi ghi một tài nguyên mà không có quy tắc phối hợp, công việc đến sau có thể ghi đè kết quả của công việc trước, tạo cấu hình không nhất quán hoặc xóa tài nguyên mà một operation khác vẫn đang sử dụng.

Đây là bài toán **đồng thời (concurrency)** và **xung đột cập nhật (write conflict)**. Nền tảng cần xác định tài nguyên nào đang được thay đổi, những operation nào có thể chạy song song, lúc nào phải tuần tự hóa và cách phát hiện một kết quả đã lỗi thời. Các cơ chế thường dùng gồm khóa (lock), lease có thời hạn và fencing token, cập nhật lạc quan bằng version/ETag, hàng đợi tuần tự theo khóa tài nguyên và compare-and-swap. Không có một cơ chế duy nhất phù hợp với mọi loại công việc; lựa chọn phụ thuộc vào thời gian thực thi, phạm vi thay đổi, khả năng hỗ trợ của kho trạng thái và mức độ hậu quả khi có ghi đè.

## Xung đột xảy ra như thế nào?

Giả sử một dịch vụ có logical resource ID là env-491. Developer A gửi yêu cầu tăng số replica từ 2 lên 4. Gần như cùng lúc, Developer B gửi yêu cầu thay profile compute. Hai operation được đưa đến hai worker khác nhau. Cả hai đọc cấu hình hiện tại ở version 12. Worker A sửa replica và ghi toàn bộ cấu hình mới. Worker B, vẫn dựa trên version 12, ghi profile mới cùng bản sao cấu hình cũ có replica bằng 2. Kết quả của A bị ghi đè dù operation A có thể đã báo thành công.

Đây là hiện tượng **lost update**. Những dạng xung đột khác gồm:

- **Write-write conflict:** hai operation ghi cùng một trường hoặc cùng một tài nguyên trong khoảng thời gian chồng lấn.
- **Read-write conflict:** một operation đọc dữ liệu để lập kế hoạch, nhưng dữ liệu bị operation khác thay đổi trước khi operation đầu tiên ghi kết quả.
- **Delete-update conflict:** một operation xóa tài nguyên trong khi operation khác đang cập nhật hoặc tạo phụ thuộc đến tài nguyên đó.
- **Create-create conflict:** hai operation cùng tạo tài nguyên có định danh nghiệp vụ duy nhất, dẫn đến tạo trùng hoặc một lần tạo thất bại.
- **Cross-resource conflict:** hai operation thay đổi các tài nguyên khác nhau nhưng có quan hệ phụ thuộc, ví dụ đổi subnet trong khi một operation khác gắn workload vào subnet đó.
- **Out-of-order completion:** operation mới hoàn tất trước operation cũ, nhưng operation cũ ghi kết quả sau và làm trạng thái quay về cấu hình lỗi thời.

Vấn đề không chỉ xuất hiện khi hai người dùng bấm nút cùng lúc. Một người có thể gửi lại request sau timeout, CI pipeline có thể chạy lại, controller có thể reconcile nhiều lần, một thao tác thủ công có thể chạy song song với automation, hoặc hai dịch vụ nền tảng có thể cùng quản lý một resource. Vì vậy, kiểm soát xung đột phải nằm ở lớp lưu trạng thái hoặc ranh giới thực thi có thẩm quyền, thay vì chỉ khóa nút trên giao diện.

## Phân biệt các cơ chế thường bị nhầm lẫn

Một số cơ chế giải quyết các vấn đề khác nhau và có thể cần phối hợp:

| Cơ chế | Mục tiêu chính | Câu hỏi được trả lời |
| --- | --- | --- |
| Idempotency | Một yêu cầu gửi lặp không tạo thêm hiệu ứng ngoài dự kiến | Cùng request được gửi lại thì có tạo thêm tài nguyên không? |
| Mutual exclusion / lock | Chỉ một operation được vào vùng thay đổi được bảo vệ tại một thời điểm | Operation nào đang giữ quyền thay đổi tài nguyên? |
| Optimistic concurrency | Phát hiện dữ liệu đã thay đổi kể từ lúc đọc | Bản ghi tôi định ghi có còn ở version tôi đã đọc không? |
| Serialization / per-resource queue | Sắp xếp các operation có cùng khóa theo thứ tự | Operation nào được chạy trước trên resource này? |
| Fencing token | Ngăn một worker cũ tiếp tục ghi sau khi quyền sở hữu của nó hết hiệu lực | Lệnh ghi này có đến từ lease holder mới nhất không? |
| Transaction | Đảm bảo một nhóm thay đổi trong cùng ranh giới dữ liệu được commit nhất quán | Các thay đổi liên quan có được ghi cùng nhau không? |

Idempotency không tự ngăn hai operation khác nhau cập nhật cùng resource. Lock không tự bảo đảm một request gửi lại không tạo duplicate. Optimistic concurrency phát hiện xung đột nhưng thường yêu cầu caller đọc lại và quyết định hợp nhất hoặc thử lại. Queue tuần tự hóa các công việc có cùng partition key nhưng cần thiết kế key và xử lý hàng đợi đúng. Fencing token bảo vệ tài nguyên trước worker cũ trong một số tình huống lock phân tán. Transaction chỉ bảo vệ phạm vi mà transaction manager thực sự kiểm soát; nó không tự bao trùm một API cloud bên ngoài.

## Xác định đơn vị cần bảo vệ

Trước khi chọn cơ chế, phải xác định **resource identity** và **conflict domain**. Resource identity là định danh ổn định của đối tượng được quản lý. Conflict domain là phạm vi mà hai thay đổi không được phép diễn ra đồng thời hoặc phải được phối hợp.

Ví dụ trong IDP:

| Tài nguyên | Resource key ví dụ | Conflict domain có thể dùng |
| --- | --- | --- |
| Môi trường dịch vụ | environment/env-491 | Toàn bộ thay đổi cấu hình môi trường |
| Database | database/db-42 | Thay đổi topology, storage, version hoặc backup |
| Network | network/net-17 | Thay đổi route, subnet và policy dùng chung |
| Namespace | cluster/prod-a/namespace/team-commerce | Thay đổi quota, policy và cấu hình namespace |
| Deployment | cluster/prod-a/namespace/team-commerce/order-api | Thay đổi desired state của workload |
| Quota của nhóm | quota/team-commerce/production | Các yêu cầu cùng tiêu thụ hoặc điều chỉnh quota |

Khóa quá rộng làm giảm khả năng chạy song song. Ví dụ, khóa toàn bộ project khiến hai service độc lập không thể cấp phát đồng thời. Khóa quá hẹp lại bỏ sót phụ thuộc: hai operation sửa hai object riêng nhưng cùng tác động một subnet hoặc quota chung. Có thể cần nhiều lớp khóa, hoặc một khóa ở cấp resource aggregate khi các thuộc tính phải thay đổi nhất quán.

Nên phân biệt:

- **Logical resource:** đối tượng mà developer nhìn thấy và tham chiếu trong catalog.
- **Physical resource:** tài nguyên cụ thể ở cloud, cluster hoặc hệ thống đích.
- **Aggregate:** tập hợp resource phải giữ một số bất biến chung, ví dụ môi trường gồm network, database và runtime.
- **Shared resource:** tài nguyên được nhiều service dùng chung, ví dụ subnet, cluster hoặc quota pool.

IDP nên duy trì mapping rõ ràng từ logical resource ID đến physical resource ID và xác định thành phần nào có quyền ghi. Nếu hai controller khác nhau cùng sửa một resource vật lý mà không có ownership boundary, lock trong từng controller riêng lẻ không đủ để tránh xung đột xuyên hệ thống.

## Chiến lược 1: Khóa loại trừ (mutual exclusion)

Khóa cho phép một operation giành quyền thay đổi một resource hoặc conflict domain. Operation khác muốn thay đổi cùng resource phải chờ khóa được giải phóng hoặc hết hạn. Mô hình cơ bản:

1. Tạo resource key ổn định.
2. Yêu cầu lock cho key đó.
3. Nếu lock đã có owner, operation chuyển sang WAITING_FOR_LOCK.
4. Khi lấy được lock, ghi nhận owner, thời điểm cấp và thời hạn.
5. Đọc trạng thái mới nhất, thực hiện thay đổi và xác minh kết quả.
6. Giải phóng lock khi hoàn tất hoặc để lease hết hạn nếu worker bị mất.

Một bản ghi lock minh họa:

~~~json
{
  "resourceKey": "environment/env-491",
  "ownerOperationId": "op-82d1",
  "leaseId": "lease-771",
  "acquiredAt": "2026-12-01T09:00:00Z",
  "expiresAt": "2026-12-01T09:02:00Z",
  "fencingToken": 184
}
~~~

Đây là cấu trúc minh họa. Hệ thống thực tế cần lưu lock trong một kho có thao tác atomic, có điều kiện duy nhất theo resource key và hỗ trợ cập nhật/giải phóng có kiểm tra owner. Không nên triển khai lock bằng cách chỉ ghi một file tạm hoặc một biến trong bộ nhớ của worker, vì các worker khác không chia sẻ trạng thái đó.

### Khi nào dùng lock?

Lock phù hợp khi:

- Thay đổi có thời gian thực thi tương đối dài và không dễ phát hiện/hợp nhất xung đột sau đó.
- Tài nguyên có thao tác phá hủy hoặc thay đổi topology, nơi hai operation đồng thời có thể gây hỏng trạng thái.
- Provider hoặc API đích không hỗ trợ version check hay conditional update.
- Cần tuần tự hóa một chuỗi thay đổi để duy trì bất biến.

Lock có thể gây nghẽn nếu giữ quá lâu. Một operation chờ phê duyệt không nên giữ lock tài nguyên trong nhiều giờ nếu chưa cần bắt đầu thay đổi. Nên thực hiện các bước đọc, kiểm tra schema và policy trước; chỉ lấy lock gần thời điểm cần áp dụng thay đổi. Sau khi lấy lock, đọc lại trạng thái vì dữ liệu có thể đã thay đổi trong lúc chờ.

### Lock phải có owner và thời hạn

Lock cần gắn với operation ID hoặc một owner duy nhất, thời điểm tạo và lease expiry. Khi operation kết thúc, chỉ owner hiện tại mới được giải phóng lock. Nếu một worker cũ gửi lệnh release sau khi lease đã được cấp cho worker mới, thao tác release đó không được xóa lock mới.

Việc có timeout không giải quyết mọi vấn đề. Worker có thể bị pause lâu, mất kết nối với lock service nhưng vẫn tiếp tục chạy và gọi provider. Khi lease hết hạn, worker mới có thể lấy lock trong khi worker cũ vẫn còn sống. Đây là lý do lock phân tán thường cần fencing token hoặc cơ chế tương đương ở nơi ghi tài nguyên.

## Lease và fencing token

**Lease** là quyền sở hữu lock trong một khoảng thời gian có giới hạn. Worker phải gia hạn lease khi vẫn cần thực thi. Nếu không gia hạn trước thời điểm hết hạn, worker mất quyền sở hữu. Lease giúp hệ thống phục hồi khi worker chết mà không giữ lock vĩnh viễn.

**Fencing token** là số thứ tự tăng đơn điệu được cấp mỗi lần quyền sở hữu mới được tạo. Ví dụ:

- Operation A lấy lease với token 184.
- A bị pause và lease hết hạn.
- Operation B lấy lease mới với token 185.
- A hoạt động lại và cố ghi bằng token 184.
- Kho dữ liệu hoặc resource gateway từ chối lệnh ghi của A vì token 184 cũ hơn token mới nhất 185.

Fencing token chỉ hữu ích nếu thành phần nhận lệnh ghi có thể kiểm tra token. Nếu worker chỉ kiểm tra lease tại thời điểm bắt đầu rồi gọi provider không hỗ trợ token, worker cũ vẫn có thể ghi sau khi lease hết hạn. Khi đó cần một lớp gateway/controller duy nhất kiểm tra token, hoặc dùng API provider có conditional write/version phù hợp.

Một quy trình lease an toàn cần:

- Cấp token bằng thao tác atomic và bảo đảm token tăng đơn điệu trong phạm vi resource key.
- Gắn token với mọi lệnh ghi có thể kiểm tra.
- Không cho worker cũ gia hạn hoặc giải phóng lease của owner mới.
- Gia hạn theo chu kỳ ngắn hơn đáng kể so với TTL và xử lý thất bại gia hạn như mất quyền.
- Dừng gửi lệnh thay đổi ngay khi không xác nhận được lease.
- Ghi log acquire, renew, expire, release và rejected stale write.

Không nên tự xây dựng thuật toán lock phân tán từ nhiều cache hoặc clock không đồng bộ nếu hệ thống chưa có chuyên môn và yêu cầu phù hợp. Có thể dùng database transaction/unique constraint, dịch vụ coordination hoặc cơ chế lock được nền tảng hạ tầng hỗ trợ, nhưng vẫn phải xác minh semantics thực tế.

## Chiến lược 2: Optimistic concurrency với version hoặc ETag

Thay vì khóa từ đầu, optimistic concurrency cho phép nhiều operation đọc dữ liệu, nhưng chỉ chấp nhận ghi nếu version hiện tại vẫn giống version mà operation đã đọc. Cách này hiệu quả khi xung đột không thường xuyên và thao tác ghi ngắn.

Ví dụ resource có version 12. Worker A và B đều đọc version 12. A ghi thành công và version tăng lên 13. B gửi cập nhật với điều kiện version vẫn là 12; kho dữ liệu từ chối vì resource đã đổi. B phải đọc lại version 13, đánh giá yêu cầu còn hợp lệ không rồi tạo bản cập nhật mới.

Ví dụ HTTP dùng ETag:

~~~http
GET /platform/resources/env-491
~~~

~~~http
HTTP/1.1 200 OK
ETag: "v12"
Content-Type: application/json
~~~

~~~json
{
  "id": "env-491",
  "replicas": 2,
  "computeProfile": "standard"
}
~~~

Client cập nhật có điều kiện:

~~~http
PATCH /platform/resources/env-491
If-Match: "v12"
Content-Type: application/merge-patch+json
~~~

~~~json
{
  "replicas": 4
}
~~~

Nếu resource đã được cập nhật bởi một operation khác, server trả về lỗi điều kiện không còn đúng, thường là HTTP 412 Precondition Failed. Client cần đọc lại resource và quyết định hợp nhất, yêu cầu người dùng xác nhận hoặc tạo operation mới. Có thể dùng HTTP 409 Conflict cho xung đột nghiệp vụ không thể giải quyết bằng điều kiện ETag đơn thuần.

Một API cập nhật nên tránh trả 200 thành công nếu conditional write thất bại. Nếu hệ thống tự merge, phải định nghĩa trường nào có thể merge an toàn và bảo đảm không làm mất invariant. Ví dụ, hai cập nhật độc lập ở trường owner và description có thể merge; hai thay đổi đồng thời ở topology database có thể không.

### Version trong kho dữ liệu

Trong database, có thể dùng cột version và câu lệnh cập nhật có điều kiện:

~~~sql
UPDATE managed_resources
SET replicas = 4,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE resource_id = 'env-491'
  AND version = 12;
~~~

Ứng dụng phải kiểm tra số dòng được cập nhật. Nếu bằng 0, version đã đổi hoặc resource không còn tồn tại; operation cần xử lý conflict thay vì giả định đã ghi thành công.

Trong một controller như Kubernetes, trường metadata.resourceVersion hỗ trợ optimistic concurrency. Client đọc object rồi gửi update/patch theo version; nếu object đã thay đổi, API server có thể từ chối để client lấy trạng thái mới và reconcile lại. Cần tuân thủ semantics của API server và loại patch đang dùng, không tự bỏ qua conflict bằng cách ghi đè vô điều kiện.

## Chiến lược 3: Tuần tự hóa bằng hàng đợi theo resource key

Một hàng đợi có thể phân vùng công việc theo resource key để các operation cùng tác động một resource được xử lý tuần tự, trong khi các resource khác vẫn chạy song song.

Ví dụ:

- op-A cập nhật environment/env-491.
- op-B cập nhật environment/env-491.
- op-C cập nhật environment/env-492.

op-A và op-B đi cùng partition key và được xử lý theo thứ tự. op-C có key khác nên có thể chạy đồng thời. Cách này hữu ích khi nền tảng có nhiều operation dài, đã có queue/workflow engine và muốn điều phối công việc thay đổi resource ở một điểm tập trung.

~~~mermaid
flowchart TD
    A[Operation A: env-491] --> Q1[Partition env-491]
    B[Operation B: env-491] --> Q1
    C[Operation C: env-492] --> Q2[Partition env-492]
    Q1 --> W1[Worker xử lý tuần tự]
    Q2 --> W2[Worker độc lập]
    W1 --> R1[Resource env-491]
    W2 --> R2[Resource env-492]
~~~

Queue serialization cần xử lý:

- **Ordering:** xác định thứ tự theo thời điểm tiếp nhận, mức ưu tiên hoặc sequence number; không giả định mọi broker bảo đảm thứ tự toàn cục.
- **Partition key:** mọi operation có thể xung đột phải dùng cùng một key. Chọn key không đủ rộng sẽ bỏ sót xung đột.
- **Retry:** khi operation đầu thất bại, quyết định operation sau được tiếp tục, dừng hay đánh giá lại.
- **Poison message:** một operation lỗi lặp lại không được chặn vô hạn toàn bộ partition.
- **Fairness:** một resource có nhiều request liên tục không nên làm các request khác đói tài nguyên.
- **Backpressure:** giới hạn tốc độ nhận hoặc số operation chờ để tránh backlog tăng vô hạn.
- **Durability:** queue và trạng thái operation phải bền vững qua restart.

Hàng đợi theo key chỉ tuần tự hóa trong phạm vi queue và partition mà nó quản lý. Nếu một công cụ khác thay đổi trực tiếp resource ngoài luồng đó, vẫn cần conditional update, lock ở ranh giới ghi hoặc cơ chế reconciliation để phát hiện sai lệch.

## Chọn chiến lược theo loại thay đổi

Không nên áp dụng lock cho mọi thao tác hoặc dùng optimistic concurrency cho mọi tài nguyên. Hãy xem xét mức xung đột, thời gian thực thi và khả năng phục hồi:

| Loại công việc | Chiến lược thường phù hợp | Lý do |
| --- | --- | --- |
| Sửa metadata độc lập, ít xung đột | Optimistic concurrency | Ghi nhanh, dễ trả conflict để client đọc lại |
| Thay đổi cấu hình workload | Version/ETag hoặc queue theo resource | Có thể reconcile từ desired state và tuần tự hóa theo workload |
| Thay topology network | Lock/lease hoặc queue theo network aggregate | Nhiều phụ thuộc và tác động rộng |
| Nâng cấp database | Lock/lease kết hợp maintenance window và kiểm tra version | Thay đổi dài, có thể ảnh hưởng dữ liệu và kết nối |
| Tạo resource có tên duy nhất | Unique constraint/idempotency cùng kiểm tra trạng thái | Ngăn duplicate create |
| Thay quota dùng chung | Atomic reservation/transaction theo quota key | Nhiều request cạnh tranh cùng ngân sách |
| Reconcile desired state | Single-writer per key hoặc optimistic compare-and-swap | Controller cần tránh ghi đè quan sát mới hơn |
| Xóa môi trường | Lock/lease trên aggregate và kiểm tra dependency | Phải phối hợp các operation con và thao tác phá hủy |

Có thể kết hợp nhiều cơ chế. Ví dụ, queue theo resource key để tuần tự hóa operation, ETag để phát hiện thay đổi ngoài queue, và idempotency key để xử lý request gửi lặp. Một thao tác database production có thể lấy lease trong lúc thực thi, dùng fencing token ở gateway và vẫn kiểm tra version trước khi commit desired state.

## Xử lý nhiều tài nguyên trong một operation

Một workflow IDP thường thay đổi nhiều resource có quan hệ với nhau. Ví dụ, chuyển môi trường sang subnet mới có thể cần cập nhật route, security policy, database endpoint và workload. Nếu lấy lock nhiều resource, thứ tự acquire không nhất quán có thể tạo deadlock:

- Operation A giữ lock network rồi chờ database.
- Operation B giữ lock database rồi chờ network.
- Cả hai không thể tiếp tục.

Các nguyên tắc giảm rủi ro:

1. Xác định trước tập resource cần thay đổi và dependency graph.
2. Sắp xếp resource key theo một thứ tự toàn cục ổn định khi phải lấy nhiều lock.
3. Giữ thời gian lock ngắn và không chờ tương tác người dùng khi đang giữ lock.
4. Đặt timeout cho việc acquire và thực thi; nếu không lấy đủ lock, giải phóng những lock đã lấy.
5. Theo dõi wait-for graph hoặc thời gian chờ để phát hiện deadlock và starvation.
6. Với workflow kéo dài, cân nhắc Saga/compensation thay vì giữ một transaction hoặc lock xuyên suốt nhiều bước.

Không phải lúc nào cũng cần khóa tất cả resource ngay đầu workflow. Có thể chia thành các bước nhỏ, mỗi bước kiểm tra version và áp dụng thay đổi trong ranh giới riêng. Sau mỗi bước, workflow lưu checkpoint và trạng thái. Nếu một bước thất bại, nó thực hiện compensation hoặc đưa aggregate vào trạng thái cần reconcile.

## Xử lý operation đến trong khi resource đang bị khóa

Khi một operation không lấy được lock ngay, hệ thống cần có chính sách rõ ràng:

- **Wait:** giữ operation ở trạng thái WAITING_FOR_LOCK và đưa vào hàng đợi.
- **Reject:** trả conflict nếu operation cần được gửi lại sau khi caller đọc trạng thái mới.
- **Coalesce:** gộp nhiều yêu cầu cùng mục tiêu cuối, ví dụ các yêu cầu thay đổi replicas thành desired value mới nhất, chỉ khi semantics cho phép.
- **Supersede:** đánh dấu operation cũ không còn cần thiết khi một yêu cầu mới thay thế, sau khi xác nhận không có side effect đang chạy không thể đảo ngược.
- **Cancel:** hủy operation chưa bắt đầu hoặc chưa vượt qua điểm không thể hủy; phải xử lý tài nguyên đã tạo một phần.

Không nên tự động gộp mọi operation. Yêu cầu “tăng replicas lên 5” và “giảm replicas xuống 2” có thể là ý định thay thế nhau, nhưng “rotate credential” và “xóa database” không thể gộp thành một desired state đơn giản. Hệ thống cần phân loại thao tác và bảo toàn ý nghĩa nghiệp vụ.

Giao diện nên hiển thị resource đang được thay đổi, operation sở hữu lock nếu người dùng có quyền xem, lý do chờ và thời điểm cập nhật gần nhất. Tránh lộ thông tin nhạy cảm của operation thuộc nhóm khác; có thể hiển thị thông báo tổng quát rằng resource đang có thay đổi được xử lý.

## Quy trình an toàn cho một operation cập nhật resource

Một luồng mẫu kết hợp version check với lock:

1. Tiếp nhận request, xác thực identity và tạo request ID/operation ID.
2. Kiểm tra schema, quyền, quota và policy; chưa giữ lock trong bước chờ phê duyệt dài.
3. Xác định resource key và conflict domain.
4. Chờ hoặc lấy lease/lock theo chính sách.
5. Sau khi lấy quyền thay đổi, đọc lại resource và version mới nhất.
6. Kiểm tra yêu cầu còn hợp lệ, dependency và precondition.
7. Tạo plan từ trạng thái mới nhất.
8. Áp dụng thay đổi với fencing token hoặc conditional version nếu có.
9. Xác minh provider state và desired state.
10. Ghi kết quả, tăng version, cập nhật operation và phát sự kiện.
11. Giải phóng lock đúng owner.
12. Nếu lỗi, phân loại retryable/conflict/permanent; thực hiện compensation nếu cần.

~~~mermaid
sequenceDiagram
    participant U as Developer
    participant I as IDP API
    participant O as Operation worker
    participant L as Lock / version store
    participant P as Provider
    U->>I: PATCH resource
    I->>I: Validate identity, schema, policy
    I-->>U: 202 Accepted + operationId
    I->>O: Enqueue operation
    O->>L: Acquire lease(resourceKey)
    alt Lease unavailable
        L-->>O: Busy / owner exists
        O->>I: WAITING_FOR_LOCK
    else Lease acquired
        L-->>O: leaseId + fencingToken + version
        O->>L: Read latest state
        O->>O: Revalidate and plan
        O->>P: Apply change with guard
        P-->>O: Applied
        O->>L: Commit version and operation result
        O->>L: Release lease by owner
        O->>I: SUCCEEDED
    end
~~~

Đây là trình tự khái quát. Nếu provider không hỗ trợ fencing token hoặc conditional update, cần có một writer/gateway duy nhất kiểm soát thao tác ghi hoặc dùng cơ chế provider-native phù hợp. Không được giả định việc giữ lock ở một database nội bộ tự động ngăn mọi actor khác sửa resource bên ngoài.

## Ví dụ: hai yêu cầu thay đổi cùng môi trường

Giả sử environment env-491 hiện có replicas=2, computeProfile=standard và version=12. Hai request đến gần nhau:

- op-A muốn replicas=4.
- op-B muốn computeProfile=memory-optimized.

Với optimistic concurrency, cả hai đọc version 12. op-A ghi thành công và version tăng lên 13. op-B gửi cập nhật với If-Match version 12 và nhận 412. Worker B đọc lại version 13, xác nhận thay đổi profile vẫn hợp lệ, tạo plan mới giữ replicas=4 rồi ghi thành version 14. Không có thay đổi nào của A bị mất.

Nếu thay đổi profile có thể gây thay thế instance và cần độc quyền, nền tảng có thể yêu cầu lock. op-A lấy lease trước, cập nhật replicas rồi giải phóng. op-B lấy lease sau, đọc trạng thái mới nhất và áp dụng profile. Thứ tự kết quả rõ ràng và cả hai thay đổi được giữ nếu chúng tương thích.

Một ví dụ resource record:

~~~yaml
resource:
  id: env-491
  version: 14
  desiredState:
    replicas: 4
    computeProfile: memory-optimized
  lastOperationId: op-B
  updatedAt: "2026-12-01T09:12:00Z"
~~~

Record này chỉ minh họa kết quả cuối. Hệ thống cần lưu lịch sử operation riêng để truy vết cả op-A và op-B, không chỉ giữ lastOperationId.

## Ví dụ API xử lý conflict

API có thể dùng ETag để yêu cầu client chỉ cập nhật đúng version mà họ đã đọc:

~~~http
PATCH /platform/resources/env-491
If-Match: "v12"
Idempotency-Key: change-replicas-req-991
Content-Type: application/json
~~~

~~~json
{
  "replicas": 4
}
~~~

Nếu version hiện tại là v13, API trả:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "https://platform.example/problems/version-conflict",
  "title": "Resource changed",
  "status": 412,
  "detail": "Resource env-491 đã được cập nhật kể từ lần đọc gần nhất.",
  "resourceId": "env-491",
  "expectedVersion": "v12",
  "currentVersion": "v13"
}
~~~

Client có thể đọc lại resource, hiển thị khác biệt và cho người dùng xác nhận lại. Với operation bất đồng bộ, API có thể tiếp nhận request rồi phát hiện conflict trong lúc thực thi; khi đó operation kết thúc với mã lỗi conflict có cấu trúc. Cần phân biệt lỗi HTTP của request tạo operation với lỗi cuối cùng của operation.

## Quy tắc cho controller và desired state

Trong mô hình reconciliation, nhiều controller liên tục đọc desired state và observed state rồi điều chỉnh sai lệch. Nếu hai controller cùng ghi một trường hoặc cùng sở hữu một resource, chúng có thể tạo vòng lặp ghi đè:

- Controller A đặt replicas=3.
- Controller B đặt replicas=5.
- A quan sát 5 và đưa về 3.
- B quan sát 3 và đưa về 5.

Kết quả là hệ thống dao động liên tục. Cách giải quyết là xác định ownership của trường và resource, không chỉ thêm retry. Một field manager hoặc ownership model rõ ràng giúp mỗi controller chỉ quản lý phần thuộc trách nhiệm của nó. Nếu hai nguồn khai báo cùng một field, cần báo conflict hoặc yêu cầu một nguồn có thẩm quyền duy nhất.

Các nguyên tắc:

- Mỗi resource hoặc field có một writer có thẩm quyền trong mô hình desired state.
- Controller đọc lại trạng thái mới nhất trước khi ghi và xử lý version conflict.
- Reconcile phải idempotent và có thể chạy lặp.
- Không ghi đè field do controller khác quản lý nếu không có thỏa thuận ownership.
- Dùng generation/resourceVersion hoặc revision để phân biệt desired state mới và observed state cũ.
- Phát hiện drift do thao tác ngoài luồng và có chính sách cảnh báo hoặc sửa lại.

Ví dụ, Terraform có thể sở hữu security group và GitOps sở hữu Deployment trong Kubernetes. GitOps không nên sửa security group mà Terraform đang quản lý; Terraform cũng không nên liên tục ghi đè replica do GitOps quản lý. Ranh giới phải được thể hiện trong repository, module và quyền thực thi.

## Phân bổ quota và tài nguyên dùng chung

Xung đột không chỉ là ghi cùng một resource. Hai request có thể cùng tiêu thụ một quota giới hạn. Ví dụ, nhóm team-commerce còn quota 8 vCPU. Hai operation cùng đọc mức sử dụng 4 vCPU và mỗi operation yêu cầu thêm 3 vCPU. Nếu cả hai kiểm tra riêng rồi cấp phát, tổng mức sử dụng có thể thành 10 vCPU và vượt quota.

Quota cần được cập nhật bằng thao tác atomic hoặc reservation:

1. Đọc quota và mức sử dụng hiện tại.
2. Tính nhu cầu bổ sung.
3. Tạo reservation có điều kiện trong transaction hoặc compare-and-swap.
4. Chỉ tiếp tục provisioning khi reservation thành công.
5. Khi provisioning hoàn tất, chuyển reservation thành usage thực tế.
6. Nếu provisioning thất bại, giải phóng reservation một cách idempotent.

Không nên chỉ kiểm tra quota trước khi enqueue operation rồi tin rằng năng lực vẫn còn khi worker bắt đầu. Trong khoảng chờ, các request khác có thể tiêu thụ phần quota đó. Reservation cần TTL và quy trình reconcile để giải phóng reservation mồ côi khi worker chết.

## Retry sau conflict

Conflict thường là tín hiệu cần đọc lại trạng thái, không phải lỗi tạm thời để retry cùng payload vô hạn. Quy trình xử lý:

- Đọc lại resource và version mới nhất.
- Xác định operation khác đã thay đổi trường nào.
- Kiểm tra yêu cầu ban đầu còn hợp lệ với trạng thái mới không.
- Nếu thay đổi độc lập và có thể merge an toàn, tạo plan mới.
- Nếu ý định xung đột, kết thúc operation với conflict để người dùng quyết định.
- Nếu resource đã bị xóa hoặc chuyển owner, không tự tạo lại hoặc ghi vào resource khác.

Retry có exponential backoff và jitter phù hợp với lỗi tạm thời của dịch vụ phụ thuộc, nhưng không giải quyết một conflict logic. Khi operation được retry, phải dùng idempotency và kiểm tra side effect trước đó để tránh tạo tài nguyên trùng.

Một operation có thể có trạng thái:

| Trạng thái | Ý nghĩa |
| --- | --- |
| WAITING_FOR_LOCK | Đang chờ quyền thay đổi resource |
| CONFLICT_DETECTED | Version hoặc precondition không còn hợp lệ |
| REPLANNING | Đọc lại state và tính toán kế hoạch mới |
| RETRYING | Thử lại một bước có thể retry an toàn |
| NEEDS_USER_ACTION | Không thể tự hợp nhất ý định |
| SUCCEEDED | Thay đổi đã hoàn tất và được xác minh |
| FAILED | Thất bại không thể tiếp tục tự động |

Tên trạng thái thực tế có thể khác; quan trọng là UI và API phân biệt chờ khóa với conflict cần quyết định.

## Bảo mật và quyền điều khiển

Lock không thay thế authorization. Một worker có lock vẫn phải có quyền thực hiện thay đổi đó. Trước khi apply, hệ thống cần xác minh identity, owner, environment, policy và scope. Lock chỉ điều phối cạnh tranh giữa các operation hợp lệ.

Các nguyên tắc bảo vệ:

- Mọi thao tác acquire, renew, release và write phải gắn với danh tính máy hoặc operation đã xác thực.
- Không cho client tự khai báo ownerOperationId hoặc fencing token có quyền tùy ý.
- Kiểm tra owner khi release lock để tránh worker cũ giải phóng lease mới.
- Giới hạn ai có thể xem operation đang giữ lock và thông tin resource.
- Ghi audit event cho lock acquisition, timeout, conflict, rejected stale write và thay đổi cuối.
- Không đưa secret hoặc credential vào lock record, event payload hay log.
- Dùng quyền tối thiểu cho lock store và provider adapter.

Audit event nên có resource key, operation ID, actor/workload identity, thời điểm, token/version, hành động và kết quả. Với resource nhạy cảm, chỉ ghi định danh cần thiết và tham chiếu đến bản ghi chi tiết được bảo vệ.

## Quan sát và đo lường xung đột

Nếu không có telemetry, operation chờ lock có thể trông giống worker bị treo. Đội nền tảng nên theo dõi:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Lock acquisition latency | Thời gian từ yêu cầu lock đến khi lấy được |
| Lock wait time | Thời gian operation ở WAITING_FOR_LOCK |
| Lock hold duration | Thời gian giữ lock thực tế |
| Lock timeout rate | Tỷ lệ acquire hoặc renew thất bại do timeout |
| Lease expiry count | Số lease hết hạn khi operation chưa hoàn tất |
| Stale write rejection | Số lệnh ghi bị từ chối vì fencing token/version cũ |
| Optimistic conflict rate | Tỷ lệ conditional update thất bại do version thay đổi |
| Retry-after-conflict count | Số operation phải đọc lại và lập plan lại |
| Queue age per resource key | Tuổi operation chờ lâu nhất theo resource |
| Deadlock/lock contention incidents | Số lần phát hiện deadlock hoặc tranh chấp nghiêm trọng |
| Orphan lock/reservation count | Số lock hoặc quota reservation cần reconcile |

Metric cần phân đoạn theo resource type, environment, operation type và team. Không nên chỉ tối ưu tỷ lệ conflict thấp: nếu từ chối mọi thay đổi song song, tỷ lệ conflict có thể giảm nhưng thời gian chờ tăng. Mục tiêu là giữ tính đúng đắn với mức song song phù hợp.

Log và trace nên liên kết request ID, operation ID, resource key, lock lease ID, fencing token, resource version và provider request ID. Không ghi toàn bộ cấu hình nhạy cảm vào span hoặc log. Dashboard có thể hiển thị operation đang chờ, owner lock, thời gian giữ và lịch sử conflict theo quyền truy cập.

## Các lỗi thiết kế thường gặp

- **Khóa trong bộ nhớ của worker:** chỉ ngăn xung đột trong một process, không ngăn worker khác hoặc instance khác.
- **Lease hết hạn nhưng worker cũ vẫn ghi:** thiếu fencing token hoặc kiểm tra quyền ở nơi thực sự ghi resource.
- **Release không kiểm tra owner:** worker cũ có thể xóa lock do worker mới đang giữ.
- **Giữ lock trong lúc chờ phê duyệt:** khóa tài nguyên quá lâu và làm backlog tăng.
- **Dùng một lock toàn hệ thống:** giảm concurrency không cần thiết và tạo điểm nghẽn.
- **Resource key không nhất quán:** các operation xung đột dùng khóa khác nhau nên vẫn chạy song song.
- **Retry conflict như lỗi mạng:** gửi lại cùng payload mà không đọc state mới.
- **Idempotency bị xem là lock:** request lặp được xử lý an toàn nhưng hai request khác nhau vẫn có thể ghi đè.
- **Không có version check khi ghi:** một kết quả đọc cũ có thể ghi đè trạng thái mới.
- **Nhiều controller cùng sở hữu một field:** desired state liên tục bị ghi qua lại.
- **Kiểm tra quota không atomic:** nhiều request cùng tiêu thụ một phần quota còn lại.
- **Không xử lý lock mồ côi:** worker chết để lại resource key bị khóa hoặc reservation không được giải phóng.

## Quy trình lựa chọn cơ chế

Khi thiết kế một loại operation mới, hãy đi qua các bước:

1. **Xác định resource và conflict domain:** operation thay đổi object nào, aggregate nào và shared resource nào?
2. **Xác định bất biến cần giữ:** điều gì không được xảy ra, ví dụ hai lần migrate database đồng thời hoặc quota vượt giới hạn?
3. **Kiểm tra hỗ trợ native:** provider, database hoặc API đích có ETag, version, transaction, lock hay conditional update không?
4. **Đánh giá thời gian và tần suất:** thao tác ngắn, ít conflict có thể dùng optimistic concurrency; thao tác dài hoặc phá hủy có thể cần lease/serialization.
5. **Chọn writer có thẩm quyền:** xác định controller, workflow hoặc service duy nhất được phép quản lý desired state của resource/field.
6. **Thiết kế retry và conflict UX:** operation tự replan được trong trường hợp nào, trường hợp nào cần developer xác nhận?
7. **Kiểm tra failure mode:** worker pause, lease expire, network partition, provider timeout, duplicate message, process restart và thao tác thủ công.
8. **Đo và điều chỉnh:** theo dõi contention, wait time, stale writes, retries và tỷ lệ thành công.

Một bài kiểm tra quan trọng là mô phỏng hai operation cùng đọc một version rồi ghi theo thứ tự ngược nhau. Hệ thống phải bảo đảm một trong các kết quả: một operation bị từ chối do version conflict; hai thay đổi được tuần tự hóa; hoặc thay đổi được merge theo quy tắc rõ ràng. Không được để kết quả cuối phụ thuộc ngẫu nhiên vào worker nào hoàn tất sau cùng.

## Checklist triển khai

Trước khi đưa workflow thay đổi resource vào production, hãy xác nhận:

1. Resource key ổn định và được dùng thống nhất bởi mọi operation có thể xung đột.
2. Conflict domain bao phủ đúng các resource và phụ thuộc cần bảo vệ.
3. Có một writer có thẩm quyền cho mỗi resource hoặc field trong desired state.
4. Conditional write/version check được thực hiện ở nơi lưu trạng thái hoặc nơi áp dụng thay đổi.
5. Nếu dùng lock, acquire và release có tính atomic, có owner và TTL.
6. Nếu dùng lease phân tán, worker cũ không thể ghi sau khi mất quyền; fencing token được kiểm tra ở write boundary.
7. Operation không giữ lock trong khi chờ phê duyệt hoặc tương tác người dùng kéo dài.
8. Multi-resource lock có thứ tự nhất quán và timeout để giảm deadlock.
9. Conflict được phân biệt với lỗi tạm thời; retry đọc lại state và replan.
10. Idempotency bảo vệ request gửi lặp, còn concurrency control bảo vệ các request khác nhau.
11. Quota và reservation được cập nhật atomic và có TTL/reconciliation.
12. Có telemetry cho lock wait/hold, conflict, stale write, lease expiry và operation bị kẹt.
13. Có kiểm thử worker pause, lease expiry, duplicate delivery, out-of-order completion và external mutation.
14. Audit ghi lại ai hoặc operation nào đã thay đổi resource, version nào và kết quả ra sao.

## Kết luận

Ngăn hai công việc cùng thay đổi một tài nguyên theo cách xung đột đòi hỏi nền tảng xác định đúng resource identity, conflict domain và writer có thẩm quyền. Lock/lease hữu ích khi cần loại trừ trong lúc thực thi; fencing token ngăn worker cũ tiếp tục ghi sau khi mất lease; optimistic concurrency dùng version hoặc ETag để phát hiện dữ liệu đã đổi; queue theo resource key tuần tự hóa operation cùng đối tượng. Idempotency xử lý request gửi lặp và bổ trợ cho các cơ chế này.

Thiết kế an toàn không chỉ dừng ở việc lấy lock. Nền tảng phải đọc lại trạng thái sau khi có quyền thay đổi, kiểm tra version và policy, xử lý retry/conflict có chủ đích, quản lý nhiều resource theo thứ tự nhất quán và quan sát được thời gian tranh chấp. Khi quyền ghi và trạng thái được điều phối tại ranh giới có thẩm quyền, IDP có thể chạy nhiều operation song song trên các resource độc lập mà vẫn bảo vệ tính nhất quán của từng tài nguyên.
