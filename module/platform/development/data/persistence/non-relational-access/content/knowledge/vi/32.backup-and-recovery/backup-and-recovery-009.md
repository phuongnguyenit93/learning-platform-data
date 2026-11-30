# Ngăn ứng dụng tiếp tục dùng dữ liệu cũ hoặc ghi vào sai môi trường phục hồi

## 1. Bài toán sau khi khôi phục: dịch vụ chạy lại chưa chắc đã an toàn

Ứng dụng Java có thể kết nối MongoDB để lưu đơn hàng, Redis để cache, Cassandra để ghi lịch sử sự kiện và Neo4j để truy vấn quan hệ. Trong tình huống mất một cụm dữ liệu, đội vận hành có thể khôi phục backup sang một cụm mới, chuyển DNS hoặc cấu hình ứng dụng, rồi mở lại traffic. Tuy nhiên, **một số instance ứng dụng, connection pool, worker, cache hoặc tiến trình nền vẫn có thể đang sử dụng dữ liệu cũ**.

Các nguy cơ điển hình:

- Một pod Java còn giữ kết nối tới **primary cũ** sau khi dịch vụ đã chuyển sang cụm khôi phục.
- Một consumer vẫn đọc bản tin từ queue rồi ghi vào database của môi trường cũ trong khi HTTP request mới đã ghi vào môi trường mới.
- Redis cache chứa giá trị mới hơn hoặc cũ hơn mốc dữ liệu vừa được restore từ MongoDB, khiến API trả trạng thái không phản ánh nguồn dữ liệu chính.
- Client driver tự khám phá node từ topology cũ, hoặc DNS thay đổi nhưng **socket đã thiết lập không tự đổi đích**.
- Nhóm vận hành thử restore trong môi trường DR, nhưng biến cấu hình hoặc credential có quyền ghi vào production; một bài smoke test làm thay đổi nhầm dữ liệu thật.
- Khi failback từ cụm dự phòng về cụm chính, một số service quay lại sớm, làm phát sinh hai nhánh ghi độc lập.

Các lỗi này thuộc nhóm **stale read**, **misdirected write**, **split-brain** và **truy cập sai recovery generation**. Chúng có thể gây mất cập nhật, nhân đôi đơn hàng, sai số lượng tồn, lệch cache, hoặc làm cho việc đối soát sau sự cố khó hơn.

Bài học thuộc chương **Sao lưu và khôi phục** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Mục tiêu là thiết kế và kiểm chứng cơ chế giúp ứng dụng Java **chỉ đọc dữ liệu phù hợp với mốc phục hồi đã xác nhận** và **chỉ được ghi vào đúng đích dữ liệu đang được cấp quyền phục vụ**, kể cả khi xảy ra failover, restore, replay và failback.

## 2. Thuật ngữ: cũ về thời điểm, cũ về nhánh dữ liệu, sai về môi trường

| Hiện tượng | Mô tả | Ví dụ |
| --- | --- | --- |
| **Stale read** | Đọc dữ liệu cũ hơn mức nhất quán/độ mới mà nghiệp vụ yêu cầu. | API đọc bản cache Redis trước khi restore, còn nguồn MongoDB đã trở về mốc khác. |
| **Stale write** | Ghi dựa trên trạng thái đã lỗi thời, có thể ghi đè thay đổi hợp lệ mới hơn. | Worker đọc version 6 trước sự cố, sau phục hồi cập nhật document đã ở version 8. |
| **Misdirected write** | Lệnh ghi tới **đích không còn được phép nhận ghi**, dù câu lệnh hợp lệ. | Instance cũ ghi vào cluster A trong khi cluster B đang là nguồn chính. |
| **Split-brain** | Hai phía cùng tin mình có quyền nhận ghi độc lập; tạo hai lịch sử dữ liệu cạnh tranh. | Primary cũ chưa bị cách ly mạng, primary khôi phục cũng được mở cho ghi. |
| **Recovery epoch / generation** | Mã phiên bản tăng có kiểm soát biểu thị một lần thay đổi quyền sở hữu hoặc mốc dữ liệu phục hồi. | Thế hệ 41 phục vụ trước sự cố; thế hệ 42 phục vụ sau khi promote DR. |
| **Fencing** | Ngăn actor/cluster/worker cũ tiếp tục tạo tác động sau khi quyền đã được chuyển. | Thu hồi credential/đường mạng của writer cũ và từ chối token epoch cũ tại điểm ghi. |
| **Failover** | Chuyển quyền phục vụ từ thành phần chính lỗi sang thành phần dự phòng. | Đưa vùng dự phòng lên nhận traffic sau kiểm tra. |
| **Failback** | Chuyển quyền phục vụ trở lại môi trường ban đầu sau khi đồng bộ/kiểm chứng. | Vùng chính đã sửa xong được đưa trở lại làm active writer. |

**Khác biệt quan trọng:** dữ liệu cũ không nhất thiết là sai trong mọi use case. Một màn hình thống kê có thể cho phép trễ vài phút; giao dịch xác nhận thanh toán hoặc cấp quyền truy cập thường cần điều kiện chặt hơn. Ngưỡng chấp nhận phải được ghi theo **read/write contract**, thay vì cấm mọi độ trễ đồng bộ như nhau.

## 3. Đặt bất biến phục hồi trước khi viết code

Một hệ thống có thể dùng các bất biến kiểm tra được sau đây:

1. **Một owner ghi tại một thời điểm:** với mỗi logical dataset hoặc phạm vi ownership, chỉ có một môi trường được phép nhận ghi tại thời điểm đã xác định. Nếu triển khai multi-writer thực sự, phải có giao thức giải quyết xung đột và bất biến riêng; không giả định single-writer khi thực tế chạy active-active.
2. **Writer cũ không thể vượt rào:** khi quyền được chuyển sang generation mới, lệnh ghi từ generation cũ bị chặn tại một điểm **đủ thẩm quyền** (database/proxy/credential/network hoặc cơ chế fencing mà tài nguyên nhận ghi thực sự thực thi).
3. **Đúng đích:** mọi kết nối ghi thuộc ứng dụng phải đi tới cluster/database/keyspace/namespace đúng vai trò và đúng môi trường đã được công bố.
4. **Điểm dữ liệu đã xác nhận:** trước khi mở read traffic, nguồn dữ liệu phục hồi phải đạt mốc đã chọn, kiểm tra được schema, quyền và dữ liệu nghiệp vụ quan trọng.
5. **Không trộn generation:** cache, event checkpoint và read model không được im lặng cung cấp kết quả thuộc lịch sử dữ liệu không tương thích với mốc phục hồi hiện tại.
6. **Ghi có thể đối soát:** các thao tác đã được API xác nhận trước sự cố nhưng chưa có trong dữ liệu restore phải có phương án phát hiện, replay hoặc xử lý ngoại lệ nghiệp vụ.
7. **Từ chối an toàn:** khi không xác định được active owner, recovery generation hoặc tính nhất quán cần thiết, thao tác ghi nhạy cảm bị từ chối hoặc chuyển sang trạng thái chờ; không tự suy đoán đích.

Các bất biến có thể được thực thi ở nhiều lớp. Một trường `active=true` nằm trong cấu hình của **chính cluster cũ** là chưa đủ: nếu cluster cũ bị cô lập khỏi control plane, nó có thể tiếp tục trả `active=true` đã lỗi thời. Cần có cơ chế thu hồi/fencing mà phía cũ **không thể tự bỏ qua**.

## 4. Diễn biến sự cố gây hai nhánh dữ liệu

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as API instance mới
    participant W as Worker cũ
    participant P as Cluster chính A
    participant D as Cluster DR B
    U->>P: Ghi đơn trước sự cố
    Note over P,D: A mất liên lạc; B được restore
    Note over A,D: B được chỉ định là đích mới
    A->>D: Ghi đơn hàng mới
    W->>P: Retry ghi từ queue cũ
    Note over P,D: Hai nhánh dữ liệu khác nhau
    U->>A: Đọc đơn hàng
    A->>D: Chỉ thấy nhánh của B
```

Nếu vẫn cho ghi vào A sau khi B đã được promote, có thể phát sinh hai tập thay đổi khó hợp nhất. Ngay cả khi mạng hồi phục, **không tự đồng bộ ngược A vào B** nếu chưa có kế hoạch reconciliation: các bản ghi và thứ tự cập nhật có thể xung đột.

Phục hồi an toàn cần một ranh giới rõ: **đóng quyền writer cũ → xác minh dữ liệu B → mở quyền writer mới**. Nếu không thể chứng minh A đã bị cách ly, hệ thống cần chọn chế độ không nhận ghi hoặc kỹ thuật fencing mạnh hơn thay vì kích hoạt hai đích song song.

## 5. Tách ba khái niệm: endpoint, identity và quyền ghi

| Thành phần | Chức năng | Điều dễ bị hiểu sai |
| --- | --- | --- |
| **Địa chỉ kết nối (endpoint)** | DNS, SRV, load balancer hoặc host/port dẫn client tới dịch vụ. | DNS đổi không làm socket đang mở tự chuyển cluster. |
| **Danh tính đích (target identity)** | Định danh cluster/dataset/role được xác thực từ cấu hình vận hành hoặc cơ chế identity tin cậy. | Hostname giống nhau không chứng minh dữ liệu thuộc đúng generation. |
| **Quyền tiếp nhận ghi** | Chính sách ai được ghi, vào đích nào, trong generation nào. | `health=UP` hoặc `ping` thành công không có nghĩa được phép ghi. |

Nên định nghĩa một **recovery manifest** do control plane đáng tin cậy quản lý, ví dụ:

```yaml
service: order-api
logicalDataset: orders
activeTargetId: dr-b
activeGeneration: 42
recoveryPoint: "2026-11-29T09:56:00Z"
writeMode: ENABLED
allowedOperations:
  - orders.read
  - orders.write
```

Đây là **mẫu mô tả logic**, không phải schema cụ thể của MongoDB hay API có sẵn. Manifest cần được cấp phát có xác thực, có phiên bản/chuỗi kiểm toán và không cho ứng dụng tự ý thay đổi. `activeTargetId` phải liên kết tới danh tính endpoint/credential/môi trường đã được kiểm chứng, không chỉ một chuỗi cấu hình do request gửi lên.

Thông tin recovery generation hỗ trợ vô hiệu hóa cache, route và lệnh cũ; **nhưng generation chỉ có tác dụng chống split-brain nếu bên nhận ghi hoặc một hàng rào độc lập thực sự kiểm tra nó**. Hai cluster bị tách mạng có thể cùng lưu một generation trước sự cố. Việc mỗi cluster tự đọc bản sao metadata local không bảo đảm chỉ có một writer.

## 6. Một quy trình chuyển quyền ghi an toàn

```mermaid
flowchart TD
    A[Phát hiện sự cố và xác minh phạm vi] --> B[Quiesce: chặn request ghi, consumer, job và retry]
    B --> C[Fence nguồn cũ: credential, network, proxy hoặc token bắt buộc]
    C --> D{Nguồn cũ đã mất khả năng ghi?}
    D -- Không chứng minh được --> E[Giữ write mode đóng; điều tra hoặc dùng cơ chế fencing mạnh hơn]
    D -- Có --> F[Restore và kiểm tra dữ liệu nguồn mới]
    F --> G[Đối soát checkpoint / cache / read model]
    G --> H[Promote và công bố generation mới]
    H --> I[Khởi tạo lại driver, pool, route và credential]
    I --> J[Smoke test đọc, ghi có namespace riêng]
    J --> K{Đạt invariant?}
    K -- Không --> E
    K -- Có --> L[Mở traffic theo giai đoạn và giám sát]
```

**Quiesce** là dừng tạo thêm việc có thể ghi: request handler, scheduler, batch job, consumer, worker retry, CDC/outbox relay và thao tác quản trị. Đừng chỉ đóng HTTP write API mà bỏ qua consumer có credential database riêng.

**Fence** phải có hiệu lực đối với writer/cluster cũ ngay cả khi nó mất liên lạc với điều phối viên. Ví dụ phù hợp tùy kiến trúc là thu hồi quyền IAM/database của credential cũ, chặn egress tới đích cũ từ toàn bộ worker, vô hiệu hóa route/proxy nhận ghi, hoặc yêu cầu token fencing được thực thi tại điểm tài nguyên xử lý ghi. Với kịch bản partition mạng, một lease có thời hạn mà worker tự kiểm tra nhưng không có xác thực tại tài nguyên **không đủ để chống writer cũ**.

**Promote** đích mới chỉ khi backup/replica đạt recovery point đã chọn, schema/index/role đúng, và đường kiểm thử nghiệp vụ đạt yêu cầu. Các bước có thể được tự động hóa, nhưng phải có điều kiện kiểm chứng cụ thể và audit ai/tiến trình nào ra quyết định.

## 7. Write gate trong ứng dụng Java: hàng rào sớm, chưa phải fencing cuối cùng

Bên cạnh quyền tại DB/proxy, một service Java có thể dùng **write gate** để từ chối thao tác ghi khi đang restore hoặc chưa xác minh đích.

Ví dụ hợp đồng dùng một bản mô tả hoạt động được đọc từ nguồn điều phối đáng tin cậy:

```java
import java.time.Clock;
import java.time.Instant;

record RecoveryRoute(
    String activeTargetId,
    long generation,
    boolean writesEnabled,
    Instant validUntil
) {}

interface RecoveryControlPlane {
    RecoveryRoute currentRoute(); // Lỗi/không truy cập được: fail closed
}

final class RecoveryWriteGate {
    private final RecoveryControlPlane controlPlane;
    private final Clock clock;

    RecoveryWriteGate(RecoveryControlPlane controlPlane, Clock clock) {
        this.controlPlane = controlPlane;
        this.clock = clock;
    }

    void requireWritable(String expectedTargetId) {
        RecoveryRoute route = controlPlane.currentRoute();

        if (route == null
                || !route.writesEnabled()
                || route.validUntil() == null
                || !clock.instant().isBefore(route.validUntil())
                || !expectedTargetId.equals(route.activeTargetId())) {
            throw new RecoveryWriteBlockedException(
                "Recovery route is not writable");
        }
    }
}
```

`RecoveryWriteBlockedException` là exception do ứng dụng định nghĩa. `expectedTargetId` phải lấy từ mapping endpoint đã xác thực, **không phải query parameter của client**. Trước lời gọi ghi, adapter có thể gọi `gate.requireWritable(connectedTargetIdentity)` rồi mới gửi command.

**Giới hạn quan trọng:** từ lúc kiểm tra gate đến lúc gửi lệnh có thể xảy ra **time-of-check/time-of-use race**; control plane hoặc route cache có thể chậm cập nhật. Do đó, đoạn mã này chỉ giảm ghi nhầm và tạo lỗi dễ quan sát. Muốn chặn writer cũ tuyệt đối trong tình huống split-brain, cần quyền nhận ghi được kiểm soát **ở ranh giới thật sự xử lý write**, hoặc chặn kết nối cũ bằng cơ chế độc lập có thể chứng minh.

Với hệ thống không thể áp dụng per-command fencing token ở database, các lựa chọn phòng thủ mạnh thường là **cách ly đường mạng tới đích cũ, thu hồi credential cũ và điều phối việc chuyển quyền qua một proxy/chủ sở hữu duy nhất**. Khi không thể xác minh tính độc quyền, không mở chế độ ghi.

### 7.1. Đừng dùng client-provided generation để chọn quyền

Sai:

```java
// Không tin generation hoặc target trong request HTTP.
String target = request.getParameter("target");
long epoch = Long.parseLong(request.getParameter("epoch"));
databaseRouter.writeTo(target, epoch, requestBody);
```

Đúng về nguyên tắc: server xác thực người gọi, quyết định logical dataset và action nghiệp vụ; route, generation và quyền ghi được lấy từ control plane đã xác thực; driver chỉ kết nối tới đích nằm trong allowlist triển khai, với credential có scope phù hợp. Token truy cập của người dùng không phải token fencing của hạ tầng dữ liệu.

## 8. Ngăn stale read khi dữ liệu được khôi phục về mốc cũ

Khi restore về `09:56` sau sự cố `10:00`, dữ liệu mới hơn `09:56` trong cache/graph/projection có thể khiến kết quả trở nên **đi trước nguồn chính**. Ngược lại, cache cũ hơn vẫn có thể trả trạng thái đã không còn đúng.

Đặt một chính sách theo loại read:

| Loại đọc | Mức độ mới cần thiết | Quyết định khi chưa đạt |
| --- | --- | --- |
| Xác nhận đơn đã thanh toán | Đọc dữ liệu nguồn có đủ cam kết nhất quán và đối soát. | Từ chối/chờ hoặc trả trạng thái `PENDING_RECONCILIATION` nếu nghiệp vụ cho phép. |
| Lịch sử đơn hàng hiển thị | Tối thiểu đạt checkpoint đã công bố. | Có thể read-only kèm cảnh báo dữ liệu đang phục hồi. |
| Dashboard thống kê | Có thể cho phép trễ trong ngân sách đã công bố. | Trả timestamp `asOf` và nguồn/độ trễ phù hợp. |
| Recommendation graph | Có thể tắt tính năng hoặc dùng bản phục hồi cũ trong thời gian giới hạn. | Không cho recommendation cũ điều khiển quyền hoặc quyết định quan trọng. |
| Cache catalog | Có thể tái dựng từ nguồn dữ liệu chính. | Invalidate cache của generation cũ và refill có giới hạn tải. |

**Không áp dụng cùng một yêu cầu “strong consistency” cho mọi kho và mọi chức năng.** Cần có hợp đồng cụ thể: điểm checkpoint tối thiểu, deadline, fallback, độ mới cho phép và cách biểu thị dữ liệu chưa hoàn tất đối soát.

### 8.1. Không dùng cache khác generation

Một cách phòng thủ là đưa recovery generation vào namespace của cache:

```text
Trước restore:
  order-view:g41:tenant-a:order-123

Sau restore:
  order-view:g42:tenant-a:order-123
```

Service đang dùng generation 42 sẽ không đọc trực tiếp key thế hệ 41. Key cũ có thể được dọn theo TTL hoặc quy trình cleanup có giới hạn, thay vì `FLUSHALL` toàn Redis.

Ví dụ ứng dụng:

```java
String cacheKey(
        long trustedGeneration, String trustedTenantId, String orderId) {
    return "order-view:g" + trustedGeneration
        + ":tenant:" + canonicalId(trustedTenantId)
        + ":order:" + canonicalId(orderId);
}
```

`canonicalId` là hàm chuẩn hóa/kiểm tra định danh do ứng dụng triển khai. Generation và tenant phải đến từ nguồn tin cậy; không được để request tự chọn generation cũ để xem dữ liệu ngoài chính sách.

**Giới hạn:** namespace theo generation bảo vệ khỏi **cache stale có cùng backend nhưng key cũ**, không tự động ngăn một Java instance còn cấu hình generation 41 tiếp tục đọc cache cũ hoặc truy cập database cũ. Cần đồng thời làm mới route/control-plane, drain instance cũ, giới hạn tuổi cấu hình và áp dụng read gate khi use case yêu cầu.

### 8.2. Chặn dữ liệu đọc đi trước hoặc lùi quá xa

Với read model dựa trên sự kiện, lưu metadata nguồn như `sourceCheckpoint`, `sourceGeneration` và `rebuiltAt`. Khi trả dữ liệu, so sánh checkpoint của projection với điểm dữ liệu được công bố và tính hợp lệ của generation. Ví dụ một projection graph từ sự kiện thế hệ 41 không được tự động dùng để ra quyết định thuộc thế hệ 42 nếu lịch sử sau restore đã phân nhánh.

Khi một nguồn dữ liệu không cung cấp timestamp/sequence đáng tin, đừng tự suy đoán thời điểm đúng từ `updatedAt` do nhiều máy ghi. Cần checkpoint hoặc thứ tự commit được định nghĩa riêng cho pipeline.

## 9. MongoDB: client topology, primary và điểm phục hồi

MongoDB Java Driver có cơ chế phát hiện topology, server selection và connection pool. Trong replica set thông thường, driver chọn primary cho write. Nếu hệ thống khôi phục sang **một replica set/cluster khác**, chỉ thay DNS không chứng minh mọi instance đã ngừng kết nối với đích cũ.

### 9.1. Các bước thực tế

1. Xác định replica set/sharded cluster được cấp quyền ghi, gồm seed list, tên replica set, credential và metadata control-plane.
2. Khi chuyển cluster, chặn write ở API/consumer trước; thu hồi hoặc giới hạn kết nối ghi vào cluster cũ bằng cơ chế hạ tầng thích hợp.
3. Khởi tạo `MongoClient` mới từ **connection string của cụm được promote**; ngừng cấp request mới qua client cũ, chờ/cancel in-flight operations theo deadline và đóng pool cũ.
4. Kiểm tra topology, primary, TLS, credential, schema/index và dữ liệu có checkpoint đã khôi phục trước khi mở ghi.
5. Với lệnh ghi có retry, phân biệt timeout trước/sau khi DB đã commit; sử dụng idempotency key/unique constraint và đối soát, tránh nhân đôi đơn.
6. Nếu dùng Change Streams, kiểm tra resume token và lịch sử oplog: sau PITR/chuyển cluster, token từ timeline cũ có thể không dùng lại được. Cần khởi tạo checkpoint/replay theo quy trình dữ liệu thực tế.

Ví dụ cấu hình MongoDB Java Driver **khi endpoint mới đã được xác thực**, dùng các tùy chọn chuẩn như `replicaSet`, `readPreference`, `w` và `retryWrites` theo driver thực tế:

```java
ConnectionString uri = new ConnectionString(
    "mongodb://mongo-dr-1.internal:27017,mongo-dr-2.internal:27017/"
  + "?replicaSet=ordersDr&readPreference=primary&w=majority&retryWrites=true"
);

MongoClientSettings settings = MongoClientSettings.builder()
    .applyConnectionString(uri)
    .build();

MongoClient newClient = MongoClients.create(settings);
// Kiểm tra dữ liệu/identity qua endpoint đã được xác minh.
// Chỉ công bố client mới cho write path sau bước promotion.
```

**Lưu ý:** `readPreference=primary` và `w=majority` tác động tới cách chọn node đọc và ack ghi **trong cụm hiện tại**, không tự chứng minh cụm là đích phục hồi đúng hoặc đã chứa mọi ghi của lịch sử cũ. Nếu cần đọc một trạng thái đã xác nhận nhất quán trong một cụm, cân nhắc read concern/causal consistency phù hợp; sau restore/chuyển sang cụm khác vẫn cần kiểm tra recovery point ở cấp nghiệp vụ.

Không giữ `MongoClient` của đích cũ trong một singleton không thể thay thế khi failover; thiết kế client factory/router có vòng đời rõ, cấp mới theo generation và đóng tài nguyên cũ an toàn. Đừng dùng `directConnection=true` vào một host ngẫu nhiên để “ép thành primary” trong hệ replica set mà không hiểu topology.

## 10. Redis: cache cũ, primary cũ và dữ liệu phiên

Redis có ba vấn đề thường gặp:

- **Cache stale:** sau restore database chính, Redis vẫn giữ key giá trị trước sự cố.
- **Replica/failover lag:** một Redis replica được promote có thể thiếu ghi mới; client có thể còn kết nối tới master cũ.
- **Dữ liệu không tái tạo được:** session, idempotency key, quota, queue hoặc Redis Streams có thể là dữ liệu nghiệp vụ cần chính sách khôi phục riêng.

### 10.1. Chặn client ghi sai Redis

Với Redis Cluster hoặc Sentinel, client Java (Lettuce/Jedis) có thể thay đổi node theo thông tin topology. Khi chuyển hẳn sang môi trường DR riêng:

1. Ngăn writer/worker cũ và hạn chế quyền truy cập Redis cũ.
2. Xác minh service discovery và topology mới, tạo client connection/pool mới với endpoint/credential phù hợp.
3. Đối chiếu dữ liệu Redis mới có thuộc đúng generation và recovery point; nếu chỉ là cache, đổi namespace hoặc invalidate có kiểm soát.
4. Theo dõi mọi lệnh `SET`, `INCR`, `XADD`, `EVAL` quan trọng từ các instance cũ sau promotion.
5. Kiểm tra mất khóa idempotency/session có thể gây replay, đăng nhập lại hoặc tác động nghiệp vụ nào.

Redis replication trong các cấu hình phổ biến là bất đồng bộ. Các lệnh như `WAIT` có thể giúp chờ xác nhận bản sao nhận dữ liệu trong phạm vi thao tác, **không tạo bảo đảm mạnh rằng write sẽ không mất sau mọi kiểu failover hoặc sự cố lưu trữ**. Chỉ chọn Redis làm nguồn quyết định nghiệp vụ quan trọng nếu thiết kế độ bền và phục hồi thật sự đáp ứng rủi ro.

### 10.2. Không dọn bừa theo tên environment

Một script `redis-cli FLUSHALL` có thể xóa session, queue hoặc dữ liệu của nhiều ứng dụng nếu Redis được chia sẻ. Với cache, ưu tiên namespace generation, TTL và xóa theo tập key có ownership xác định. Với Redis Streams, không thay đổi consumer group offset một cách mù quáng: phải xác định những message đã xử lý, đã ack, pending hoặc cần replay rồi dùng idempotency để tránh trùng.

Sau khi cache bị invalidate, cần giới hạn tốc độ refill để tránh mọi request cùng đổ về MongoDB/Cassandra. Nếu fallback không đủ công suất, chỉ mở traffic từng phần hoặc dùng degraded mode.

## 11. Cassandra: nhiều datacenter, consistency và tránh tái xuất hiện dữ liệu cũ

Cassandra phân phối dữ liệu theo partition key và lưu replica trên nhiều node/datacenter. Khi đổi DC phục vụ, một ứng dụng Java có thể tiếp tục ghi theo contact points/DC cũ nếu chưa cập nhật driver topology, network hoặc quyền.

### 11.1. Đọc/ghi theo consistency level không giải quyết ownership

- `LOCAL_QUORUM` liên quan đến xác nhận trên quorum replica ở local datacenter của request; không chứng minh ghi đã được bền vững ở một DC DR khác.
- `QUORUM` hoặc consistency khác có đánh đổi về latency/availability và phụ thuộc replication setup, nhưng **consistency level không tự là cơ chế fencing hai môi trường phục hồi độc lập**.
- Driver token-aware routing và local datacenter config giúp chọn coordinator/node phù hợp; chưa bảo vệ khỏi việc caller vẫn dùng một session cũ có đủ quyền ghi vào đích đã bị decommission.

Khi chuyển datacenter, cấu hình contact points, local DC, credential và routing phải được xác minh theo phiên bản Java Driver đang dùng. Đóng `CqlSession` cũ sau khi drain, tạo session mới theo đích được promote và kiểm tra schema agreement, replication, keyspace, consistency và checkpoint nghiệp vụ.

### 11.2. Nguy cơ resurrection và xung đột timestamp

Cassandra xử lý nhiều xung đột dựa trên **timestamp của cell**, kết hợp tombstone/TTL và quy tắc hòa giải. Khi tái kết nối node cũ hoặc khôi phục SSTable từ mốc cũ, dữ liệu có thể tương tác phức tạp với timestamp/tombstone hiện có. Việc client tự đặt timestamp quá cao hoặc đồng hồ lệch có thể làm dữ liệu cũ thắng một số cập nhật hợp lệ.

Không tự ý nạp SSTable/node cũ vào cụm active hoặc replay mọi ghi sau recovery point chỉ vì chúng có timestamp lớn. Cần có kế hoạch repair/rebuild, thứ tự thay đổi và đánh giá tombstone/TTL theo phiên bản Cassandra cụ thể. Nếu nguồn cũ đã bị fork thành nhánh ghi độc lập, phải đối soát theo nghiệp vụ trước khi merge.

### 11.3. Kiểm thử mục tiêu

Một test phục hồi Cassandra nên tạo events ở generation 41 rồi chuyển sang generation 42, kiểm tra rằng producer cũ không thể ghi tiếp; đọc timeline từ generation mới không tự có các event sai thuộc nhánh cũ; consumer replay có checkpoint và idempotency rõ ràng. Kiểm tra thêm lỗi coordinator timeout, retry/speculative execution, multi-DC lag và dữ liệu vừa hết TTL.

## 12. Neo4j: routing, bookmarks và graph lệch phiên bản

Neo4j Java Driver có session, transaction, routing và bookmarks theo khả năng của phiên bản. Bookmarks có thể hỗ trợ **causal consistency** giữa các transaction trong cùng ngữ cảnh được hỗ trợ. Tuy nhiên, bookmark từ lịch sử cluster trước khi restore **không tự chứng minh** tính nhất quán của một database khôi phục độc lập về mốc cũ.

### 12.1. Kiểm tra writer và routing

Khi dùng cụm Neo4j có routing, `neo4j://` hoặc biến thể TLS phù hợp thường giúp driver chọn server cho operation. Với cấu hình secure connection thích hợp, ví dụ:

```java
try (Driver driver = GraphDatabase.driver(
        "neo4j+s://graph-dr.example.internal:7687",
        AuthTokens.basic(dbUser, dbPassword))) {

    driver.verifyConnectivity();

    try (Session session = driver.session(
            SessionConfig.builder()
                .withDefaultAccessMode(AccessMode.READ)
                .build())) {

        long count = session.executeRead(tx ->
            tx.run("""
                MATCH (o:Order {tenantId: $tenantId})
                RETURN count(o) AS n
                """, Map.of("tenantId", trustedTenantId))
              .single().get("n").asLong()
        );
    }
}
```

Ví dụ chỉ minh họa **đọc** qua một driver được tạo cho đích mới, không phải cơ chế write fencing. `AccessMode.READ`/`WRITE` là gợi ý định tuyến/phân quyền theo mô hình driver, không thay quyền database và recovery write gate. Với write transaction, chỉ mở sau promotion và phải bảo đảm credential/đường ghi vào graph cũ đã được vô hiệu hóa.

Nếu graph là read model từ Cassandra/MongoDB, ưu tiên xác định source checkpoint và tái dựng graph theo generation mới. Không đọc graph cũ rồi xem các relationship là nguồn chính xác cho authorization nếu chúng phản ánh dữ liệu trước/sau mốc restore không đồng nhất.

### 12.2. Kiểm tra integrity của graph

Sau restore, ngoài kiểm tra driver kết nối được, cần truy vấn những node/relationship có dữ liệu đối soát, kiểm tra constraints/index và trạng thái transaction. Nếu graph ở generation 41 còn chứa quan hệ của đơn hàng đã bị rollback tại MongoDB generation 42, cần loại bỏ/tái dựng các quan hệ này trước khi cho các use case phụ thuộc sử dụng.

## 13. Đường ghi đa kho: outbox, event replay và khả năng idempotent

Một workflow có thể ghi MongoDB rồi phát sự kiện sang Cassandra, cập nhật Redis và tạo graph projection tại Neo4j. Khi đổi recovery generation, mỗi thành phần có thể ở một checkpoint khác nhau.

```mermaid
flowchart LR
    A[MongoDB source of truth + outbox] --> B[Relay / event publisher]
    B --> C[Cassandra event history]
    B --> D[Neo4j graph projection]
    B --> E[Redis cache invalidation]
    F[Recovery control plane] -. Gate / generation .-> B
    F -. Active target .-> A
    F -. Source checkpoint .-> C
    F -. Source checkpoint .-> D
    F -. Cache namespace .-> E
```

Lưu ý: đây là **một kiến trúc tham khảo**, không phải giao dịch phân tán tự động giữa bốn kho. Nếu dùng outbox, bản ghi nghiệp vụ và outbox phải được commit theo cơ chế transaction thực sự hỗ trợ; replay sang các kho khác có thể nhận lại cùng sự kiện nhiều lần.

Các biện pháp quan trọng:

1. **Dừng producer/relay cũ** trước promotion, không chỉ chặn HTTP write.
2. **Chọn checkpoint nguồn** có thể đối soát với recovery point của MongoDB.
3. **Gắn idempotency key/event ID ổn định** để consumer có thể xử lý at-least-once mà không nhân đôi tác động.
4. **Gắn generation vào trạng thái xử lý**, để consumer không âm thầm dùng checkpoint cũ thuộc lịch sử khác.
5. **Không lấy event từ nhánh dữ liệu bị fork** làm nguồn đúng nếu chưa có quy trình reconciliation.
6. **Tái tạo projection/cache** dựa trên nguồn đã khôi phục, hoặc đánh dấu chúng chưa sẵn sàng và tắt tính năng phụ thuộc.
7. **Không tin chỉ vào timestamp wall clock** để quyết định bản ghi nào thắng: dùng sequence/version/commit checkpoint có định nghĩa và điều kiện nghiệp vụ.

Khi kết quả một write trước sự cố không rõ (client timeout nhưng server có thể đã commit), retry vào cluster mới có thể tạo giao dịch trùng. Cần tra cứu trạng thái/idempotency theo nguồn có thẩm quyền; nếu điểm phục hồi chưa có giao dịch đã ack, phải có quy trình đối soát với hệ thống bên ngoài hoặc hành động nghiệp vụ tương ứng.

## 14. Tránh kết nối lạc hướng: DNS, pool, rollout và credential

### 14.1. DNS không phải cơ chế fencing

DNS TTL ngắn giúp điều hướng **kết nối mới**; nó không đóng socket đang mở, không ép tất cả runtime/JVM/driver xóa cache DNS ngay, và không bảo đảm các client tuân thủ TTL theo cùng cách. Một instance có thể giữ MongoClient hoặc CqlSession cũ nhiều giờ nếu không được drain.

Khi cutover:

1. Dừng cấp yêu cầu ghi mới cho generation cũ.
2. Từ control plane, vô hiệu hóa quyền ghi tới đích cũ.
3. Drain request đang thực thi; đặt deadline và xử lý kết quả không chắc chắn theo idempotency.
4. Đóng hoặc thay thế MongoClient, Redis client, Cassandra CqlSession và Neo4j Driver/Session cũ.
5. Khởi tạo client/pool mới từ route đã xác thực; kiểm tra TLS và danh tính endpoint.
6. Chỉ sau smoke test mới cho instance vào pool nhận traffic.

Nếu cần zero-downtime cho một phần chức năng, có thể cho phép **read-only mode** trong giai đoạn chuyển tiếp khi dữ liệu đọc đáp ứng yêu cầu nghiệp vụ. Không đánh đồng HTTP health check xanh với quyền ghi an toàn.

### 14.2. Kiểm soát credential theo môi trường

Một lớp phòng thủ quan trọng là **mỗi môi trường có service identity và credential riêng**, quyền chỉ trong database/keyspace/graph/cache namespace tương ứng. Credential của DR test không thể ghi sang production; credential của generation cũ có thể bị thu hồi hoặc bị chặn ở network/proxy sau khi quyền chuyển.

Không đưa production superuser secret vào test restore. Đặt quyền cấp/thu hồi role tại nguồn đáng tin, có audit. Với kiến trúc mất toàn vùng, kiểm tra rằng cơ chế thu hồi credential/network vẫn hoạt động trong failure mode giả định; nếu không, không tuyên bố đã có fencing chắc chắn.

## 15. Readiness: mở dịch vụ theo mức an toàn, không chỉ theo `ping`

Đưa một service vào load balancer khi nó vừa kết nối được tới DB có thể quá sớm. Một readiness policy khi phục hồi nên xác minh:

| Điều kiện | Cách kiểm tra | Khi thất bại |
| --- | --- | --- |
| Route xác thực thuộc generation hiện hành | Kiểm tra recovery manifest + identity đích theo kênh đáng tin. | Không nhận write traffic. |
| Write fencing của đích cũ đã có hiệu lực | Kết quả từ control plane/network/database + diễn tập âm tính. | Giữ write gate đóng. |
| Điểm dữ liệu phục hồi đã xác minh | Kiểm tra canary/sequence/checkpoint và dữ liệu nghiệp vụ quan trọng. | Chỉ cho phép read có hạn chế hoặc đóng cả route. |
| Cache/projection thuộc đúng generation | Namespace, source checkpoint, quá trình replay/rebuild. | Bỏ cache, tắt feature hoặc trì hoãn. |
| Java driver dùng endpoint mới | Quan sát connection/pool theo đích, reconnect và topology. | Drain/restart instance cũ. |
| Quyền và TLS hợp lệ | Credential, hostname, CA và thao tác đọc/ghi test đúng phạm vi. | Không cấp traffic. |
| Health và hiệu năng tối thiểu | p95/p99, lỗi, queue, replication lag, backlog replay. | Giảm tải hoặc giữ degraded mode. |

Readiness có thể phân biệt **readReady**, **writeReady** và **projectionReady**. Trong Kubernetes hoặc load balancer, cần thiết kế route/tính năng để không chỉ một health endpoint `200 OK` quyết định đồng thời cả read/write. Những thành phần ngoài HTTP như worker và cron job phải tuân thủ cùng recovery policy.

Khi hệ thống chưa mở ghi, API nên trả phản hồi nhất quán theo hợp đồng, ví dụ `503 Service Unavailable` với mã lỗi nghiệp vụ `RECOVERY_WRITE_PAUSED` và `Retry-After` khi có dự báo hợp lý. Không tự động retry vô hạn; client cần idempotency key và giới hạn retry/backoff.

## 16. Luồng failback: đừng chuyển về nguồn cũ chỉ vì nó đã sống lại

Failback cũng cần fencing, vì cluster chính đã hồi phục **không còn mặc nhiên chứa dữ liệu đúng nhất**. Một runbook failback có thể thực hiện:

1. Xác định cluster DR hiện tại là **source of truth** của generation 42.
2. Giữ cluster chính cũ ở trạng thái cách ly/read-only, không để các worker cũ ghi tiếp.
3. Dựng lại hoặc đồng bộ dữ liệu cluster chính **từ nguồn đã được xác nhận**, với công cụ/chiến lược phục hồi phù hợp từng datastore.
4. Đối soát version/checkpoint, số lượng bản ghi có ý nghĩa, index, constraint, tenant/scope và dữ liệu nghiệp vụ.
5. Quiesce write trên DR, chốt recovery checkpoint và thực hiện fencing nguồn sẽ bị hạ quyền.
6. Cấp một **generation mới** (ví dụ 43), công bố đích mới và thay route/credential/client pools theo trình tự.
7. Smoke test và mở lại traffic; theo dõi những instance còn gửi lệnh đến đích cũ.
8. Không tự động merge các write từ cluster A hồi phục với cluster B nếu A đã phân nhánh khi sự cố; phải có kế hoạch giải xung đột.

**Không tái sử dụng generation 41** chỉ vì quay trở lại cùng máy chủ/vùng. Generation biểu thị **lịch sử sở hữu và điểm phục hồi**, không phải tên host. Một writer từ epoch cũ phải luôn bị nhận diện là stale sau hai lần chuyển quyền liên tiếp.

## 17. Phát hiện ghi sai và dữ liệu cũ bằng telemetry

Một dashboard phục hồi nên ưu tiên tín hiệu có thể hành động:

| Nhóm tín hiệu | Ví dụ đo | Ý nghĩa |
| --- | --- | --- |
| Route và quyền ghi | `active_generation`, `active_target_id`, `write_gate_rejections_total` | Phát hiện instance còn giữ route cũ hoặc có write bị từ chối. |
| Endpoint thực tế | Số connection theo cluster/role, lệnh ghi tới target đã decommission. | Phát hiện pool hoặc worker chưa drain. |
| Recovery checkpoint | `source_recovery_point_lag_seconds`, `projection_checkpoint_lag_seconds` | Biết dữ liệu/read model có đạt điểm phục hồi không. |
| Cache | Cache namespace generation, hit/miss, stale generation reject, refill load. | Nhìn việc sử dụng dữ liệu cache cũ hoặc cache stampede. |
| Consumer và retry | Pending event, event replay count, duplicate detected, retry queue age. | Phát hiện sự kiện bị phát lại hoặc tồn đọng. |
| Readiness | `read_ready`, `write_ready`, `projection_ready` theo service/cluster. | Kiểm tra điều kiện mở từng chức năng. |
| Chất lượng dịch vụ | p95/p99 latency, error rate, connection timeout, saturation. | Biết cutover đã vận hành ổn định chưa. |

Tên metric trên là **minh họa**; tránh đặt order ID, tenant ID hoặc toàn bộ endpoint chứa secret thành label có cardinality cao. Log quyết định route gồm generation, logical dataset, target identity đã chuẩn hóa, operation, kết quả và correlation ID; không log token, mật khẩu, payload, thông tin cá nhân.

Cảnh báo nghiêm trọng cần có:

- Bất kỳ **write thành công** tới môi trường đã bị thu hồi quyền sau mốc promotion.
- Một số instance vẫn báo generation cũ sau deadline drain.
- Hai target độc lập đồng thời nhận write cho cùng logical dataset trong mô hình single-writer.
- Read model trả dữ liệu generation sai hoặc checkpoint không phù hợp với recovery point.
- Dữ liệu source-of-truth bị thay đổi bởi worker/consumer chưa chuyển sang thế hệ mới.

Không chỉ đếm lần writer cũ bị từ chối: số lệnh **được chấp nhận sai** mới là bằng chứng fencing đã thất bại và cần kích hoạt incident xử lý mất nhất quán.

## 18. Kiểm thử các điều kiện âm tính trước khi công bố hoàn thành

Nên xây dựng một môi trường thử có hai cụm A/B hoặc hai namespace dữ liệu tách biệt, control plane giả lập có policy rõ, cache và worker có thể giữ kết nối cũ. Dùng dữ liệu tổng hợp và thao tác có thể hoàn nguyên.

| Kịch bản kiểm thử | Kết quả cần chứng minh |
| --- | --- |
| Client cũ còn socket tới A sau khi B được promote | Lệnh ghi từ client cũ không thể được A chấp nhận; lỗi được ghi nhận. |
| DNS đổi sang B nhưng connection pool chưa thay | Instance cũ bị drain/gate chặn; không tạo write ngoài phạm vi. |
| Control plane tạm thời không truy cập được | Write gate fail closed theo chính sách; không tự chuyển sang target cuối cùng từng thấy. |
| Hai operator cùng yêu cầu promote | Chỉ một generation/owner hợp lệ được xác nhận; không mở hai writer. |
| Worker có message trước sự cố, retry sau promotion | Dừng hoặc tái đánh giá generation/đích; xử lý idempotent ở B. |
| Redis còn key thế hệ 41 khi active 42 | API không lấy dữ liệu cũ từ key 41; refill có kiểm soát. |
| Cassandra node/DC cũ kết nối lại | Không tự nhập nhánh ghi sai; có reconciliation và không làm dữ liệu cũ thắng. |
| Neo4j bookmark/graph projection thuộc lịch sử cũ | Không dùng để khẳng định dữ liệu generation mới; projection được kiểm tra/rebuild. |
| Một request đã gửi write và timeout lúc cutover | Có cơ chế xác minh kết quả, không mù quáng retry tạo bản ghi trùng. |
| Restore test cấu hình nhầm credential production | Permission/network guard chặn ghi production; test báo lỗi rõ. |
| Failback sang vùng chính với generation mới | Vẫn chỉ một owner; writer từ cả hai generation cũ bị từ chối. |
| Một index/projection chưa rebuild xong | Readiness theo chức năng vẫn đóng hoặc degraded mode đúng hợp đồng. |

### 18.1. Minh họa kiểm thử write gate bằng JUnit 5

```java
@Test
void blocksWriteWhenRouteIsOldOrDisabled() {
    Clock clock = Clock.fixed(
        Instant.parse("2026-11-29T10:00:00Z"), ZoneOffset.UTC);

    RecoveryControlPlane cp = () -> new RecoveryRoute(
        "dr-b", 42, true, Instant.parse("2026-11-29T10:01:00Z"));

    RecoveryWriteGate gate = new RecoveryWriteGate(cp, clock);

    assertDoesNotThrow(() -> gate.requireWritable("dr-b"));
    assertThrows(RecoveryWriteBlockedException.class,
        () -> gate.requireWritable("primary-a"));
}

@Test
void blocksWriteWhenRouteLeaseExpired() {
    Clock clock = Clock.fixed(
        Instant.parse("2026-11-29T10:02:00Z"), ZoneOffset.UTC);

    RecoveryControlPlane cp = () -> new RecoveryRoute(
        "dr-b", 42, true, Instant.parse("2026-11-29T10:01:00Z"));

    assertThrows(RecoveryWriteBlockedException.class,
        () -> new RecoveryWriteGate(cp, clock)
            .requireWritable("dr-b"));
}
```

Các import/definition ngoài `RecoveryWriteGate` được lược bớt. Unit test chỉ kiểm tra **hàng rào ứng dụng**; test tích hợp cần chứng minh credential/network/proxy hoặc resource fencing thực sự làm **write tại cluster cũ thất bại**, kể cả khi tiến trình cũ không nhận thay đổi control plane.

### 18.2. Thử split-brain và failback có kiểm soát

Trong lab, giả lập A mất liên lạc với điều phối viên nhưng vẫn sống, trong lúc B được restore. Giữ một writer cố ghi vào A bằng kết nối cũ. Nếu B đã được cho phép ghi, bài test phải chứng minh writer A **bị chặn ở tầng xử lý write**. Nếu không thể chứng minh, kiến trúc chưa đáp ứng bất biến một owner; không được “PASS” chỉ vì mọi Java instance vừa restart đều nhìn thấy B.

Tiếp tục failback từ B về A (lần này A phải được dựng lại từ dữ liệu đúng của B). Gán generation 43, xác minh tất cả client/worker chuyển sang A đúng mốc, và giao dịch thuộc generation 42 không được âm thầm ghi vào B sau khi đã hạ quyền.

## 19. Runbook kiểm soát chuyển đổi phục hồi

Một runbook thực hành có thể ghi:

1. **Bắt đầu incident:** ghi logical dataset, các service/worker liên quan, failure scenario, mốc RPO/RTO và người điều phối.
2. **Chặn nguồn tác động:** tạm dừng write routes, scheduled jobs, outbox relays, message consumers; giới hạn request in-flight.
3. **Thiết lập fencing:** thu hồi hoặc chặn quyền ghi đích cũ, xác minh qua policy/infra và phép thử âm tính; khi chưa chắc chắn, giữ write mode đóng.
4. **Xác định recovery point:** chọn snapshot/log/checkpoint sạch và nhất quán, tính khoảng dữ liệu có thể mất.
5. **Khôi phục dữ liệu và phụ thuộc:** dựng database/cluster, schema/index, quyền, KMS, TLS, mạng, app runtime và endpoint.
6. **Đối soát cross-store:** MongoDB source-of-truth, Cassandra event, Neo4j read model và Redis cache theo thiết kế; không trộn dữ liệu từ các nhánh khác nhau.
7. **Promote generation:** công bố route và generation mới từ control plane đã xác thực, cấp credential và client pool mới.
8. **Smoke test:** đọc bản ghi đã biết, ghi thử namespace được phép, kiểm tra lỗi write từ đích cũ, xác minh idempotency và checkpoint.
9. **Mở traffic theo giai đoạn:** ưu tiên tính năng được xác nhận sẵn sàng, theo dõi metrics, retry và các instance còn gửi request sang target cũ.
10. **Theo dõi sau cutover:** tiếp tục giám sát stale reads, consumer backlog, projection lag, cache refill, write gate rejects và phát hiện misdirected write.
11. **Chỉ failback sau đối soát:** không gộp hoặc quay route tự động sang cụm cũ nếu chưa chứng minh dữ liệu và quyền sở hữu đúng.
12. **Kết thúc incident:** ghi mốc thực tế, generation, các đích đã vô hiệu hóa, dữ liệu thiếu/khôi phục, mức đạt RPO/RTO và bằng chứng kiểm thử.

Runbook nên chỉ rõ **quyền ai được promote**, cách hoạt động nếu control plane hay secret manager cũng đang lỗi, và vị trí lưu bằng chứng. Một lệnh operator chạy đúng kỹ thuật nhưng vào sai namespace có thể gây tác động lớn; cần xác thực môi trường trước mọi thao tác destructive hoặc đổi quyền.

## 20. Những cách xử lý tưởng hợp lý nhưng không đủ an toàn

1. **“Chỉ đổi DNS là xong.”** Socket/pool cũ và client discovery có thể tiếp tục kết nối tới cluster cũ.
2. **“Đã bật primary-only reads nên không có dữ liệu cũ.”** Primary trong một cụm vừa restore vẫn có thể cũ hơn điểm dữ liệu mà client kỳ vọng hoặc khác nhánh lịch sử.
3. **“Replica cũ sống lại sẽ tự hòa nhập với cluster mới.”** Nếu có fork lịch sử hoặc conflict, cần xử lý theo cơ chế DB và reconciliation, không tự merge tùy ý.
4. **“Đã kiểm tra epoch ở đầu request là đủ.”** Quyền có thể chuyển giữa check và write; nếu resource không thực thi fencing, race vẫn tồn tại.
5. **“Lease timeout là chống split-brain tuyệt đối.”** Writer cũ có thể tiếp tục dùng quyền trên tài nguyên không kiểm tra token/lease hoặc khi bị partition.
6. **“Toàn bộ dữ liệu Redis đều là cache.”** Idempotency, session và queue có thể không tái tạo được; không xóa tất cả khi chưa phân loại.
7. **“Đóng HTTP API là hết writer.”** Consumer, batch, retry, scheduler, admin script và CDC vẫn có thể ghi.
8. **“Nếu ping DB mới thành công thì writeReady.”** Còn thiếu điểm phục hồi, fencing, dữ liệu nguồn, quyền và trạng thái projection.
9. **“Ghi vào hai cụm cho chắc chắn.”** Dual-write không có giao thức nhất quán/xung đột rõ ràng có thể tạo sai lệch khó giải quyết.
10. **“Có generation trong key là được.”** Instance cũ có thể tiếp tục dùng generation cũ nếu không được drain và chặn quyền.
11. **“Khi failback chỉ cần quay lại endpoint trước sự cố.”** Endpoint cũ có thể chứa dữ liệu nhánh sai; phải đồng bộ từ source-of-truth và cấp epoch mới.
12. **“Thử restore bằng credential có quyền production tiện hơn.”** Cần tách credential/vùng mạng để thao tác phục hồi không thể vô tình viết vào môi trường thật.

## 21. Bài tập thực hành

**Bối cảnh:** một dịch vụ Java lưu đơn trong MongoDB (source of truth), event trong Cassandra, graph quan hệ tại Neo4j và cache Redis. Sau sự cố tại region A, dữ liệu được phục hồi sang region B tới mốc `09:56` và được cấp generation 42. Một pod cũ, một consumer và một Redis namespace generation 41 vẫn tồn tại.

Hãy thiết kế một phương án bảo đảm dữ liệu và route an toàn:

1. **Vẽ đường đọc/ghi** trước và sau cutover. Liệt kê mọi writer: HTTP service, worker, scheduler, CDC/outbox relay, migration/script và tool vận hành.
2. **Định nghĩa recovery manifest** gồm logical dataset, target identity, generation, quyền read/write, recovery point và trạng thái readiness. Xác định control plane đáng tin cậy và cơ chế cập nhật tới service.
3. **Đặt ba bất biến** cho single-writer, stale read và replay. Chỉ rõ điểm thực thi fencing thực sự, giải thích vì sao một `if (epoch == currentEpoch)` ở service không đủ khi hai cụm mất liên lạc.
4. **Thiết kế write gate Java** từ giao diện ở bài; tạo ca kiểm thử route cũ, route hết hạn, service không lấy được control plane và endpoint không thuộc allowlist.
5. **Chuyển MongoDB client**, Redis client, Cassandra `CqlSession` và Neo4j `Driver` sang route B; mô tả cách drain/close pool cũ và kiểm tra kết nối thực tế.
6. **Làm sạch cache theo generation** và xác minh event checkpoint/graph projection tương thích với MongoDB sau restore. Tránh xóa dữ liệu ngoài namespace của ứng dụng.
7. **Diễn tập split-brain** trong môi trường cô lập: giữ một writer cũ ở A, promote B và chứng minh ghi ở A thất bại ngay cả khi writer đó giữ socket cũ.
8. **Kiểm tra replay** một event đã phát trước cutover nhưng đến B sau cutover; chứng minh không nhân đôi tác động và không dùng checkpoint của nhánh bị fork.
9. **Thực hiện failback giả lập**: phục hồi lại A từ nguồn đúng tại B, cấp generation 43, kiểm tra A nhận quyền còn B bị fence, không trộn lịch sử cũ.
10. **Viết báo cáo** gồm recovery point, thời gian cutover, mọi lần thử ghi sai bị từ chối, stale-cache rejects, trạng thái readiness và bằng chứng đối soát dữ liệu.

**Tiêu chí hoàn thành:** ứng dụng Java không đọc nhầm cache hoặc projection thuộc lịch sử phục hồi sai, không nhận ghi ngoài target đã được promote, writer/worker cũ bị fence độc lập với trạng thái bộ nhớ của chúng, mọi client/driver được tạo lại đúng route, dữ liệu đa kho được đối soát theo checkpoint và quy trình failover/failback được kiểm chứng bằng các ca âm tính trong môi trường cô lập.
