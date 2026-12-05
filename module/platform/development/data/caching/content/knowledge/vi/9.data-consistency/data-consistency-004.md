# Yêu cầu đọc không quay lại một phiên bản cũ hơn

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích chính xác **monotonic reads**: trong phạm vi một phiên đọc đã được xác định, sau khi thấy phiên bản mới hơn của một đối tượng, lần đọc tiếp theo không được trả lại phiên bản cũ hơn.
- Phân biệt bảo đảm này với **read-your-writes**, **eventual consistency**, **bounded staleness**, **linearizability** và tính nhất quán của một snapshot nhiều đối tượng.
- Xác định một **nguồn phiên bản có thứ tự đáng tin cậy**, thiết kế **watermark/minimum version** được duy trì qua nhiều request và nhiều instance.
- Phân tích các đường gây lùi phiên bản: Caffeine L1, Redis L2, database replica lag, failover, stale refresh, invalidation trễ và request đồng thời.
- Xây dựng cách kiểm tra phiên bản trong đường đọc Spring/Java, cách xử lý khi nguồn chưa đạt phiên bản tối thiểu, cùng phạm vi TTL, eviction và quyền truy cập.
- Thiết kế kiểm thử và metric để đo vi phạm monotonic reads mà không nhầm nó với yêu cầu “luôn đọc bản mới nhất”.

## 1. Vấn đề thực tế: người dùng vừa thấy mới, tải lại trang lại thấy cũ

Trong module **DATA_CACHING**, cache giúp giảm độ trễ và tải nguồn dữ liệu nhưng có thể lưu bản sao ở nhiều vị trí: **Caffeine** trên từng process Java, **Redis** dùng chung và các bản đọc ở database replica. Mỗi bản sao có tốc độ được cập nhật khác nhau.

Giả sử một khách hàng theo dõi trạng thái đơn hàng:

| Thời điểm | Nơi request được phục vụ | Kết quả | Phiên bản nguồn |
| --- | --- | --- | --- |
| T1 | API instance A, cache mới | “Đang giao hàng” | `version=12` |
| T2 | API instance B, cache chưa invalidation | “Đang xử lý” | `version=10` |
| T3 | API instance A, cache mới | “Đang giao hàng” | `version=12` |

Người dùng đã thấy đơn hàng “Đang giao hàng”, nhưng khi chuyển trang lại thấy “Đang xử lý”. Dù hệ thống có thể **hội tụ cuối cùng**, trải nghiệm trên vẫn vi phạm kỳ vọng **đọc không quay lùi**.

**Monotonic reads** là bảo đảm: *sau khi một phiên đọc quan sát phiên bản v của cùng thực thể, mọi lần đọc về sau thuộc phạm vi phiên ấy phải quan sát phiên bản không nhỏ hơn v*. Nó không mặc nhiên đòi hỏi **mọi client** đều thấy phiên bản mới nhất tại mọi thời điểm.

```text
Diễn tiến có thể chấp nhận:
  session S, order 42: v10 -> v10 -> v12 -> v13

Diễn tiến vi phạm:
  session S, order 42: v10 -> v12 -> v11 -> v13
                                  ^^^
                            quay về bản cũ
```

Trong ví dụ, ta giả sử số `version` **tăng đơn điệu theo mỗi thay đổi đã commit của cùng đơn hàng**. Nếu ứng dụng không có trường version thật sự có thứ tự, không được lấy chuỗi thời gian hoặc nhãn bất kỳ rồi so sánh số học tùy tiện.

## 2. “Phiên” và “phiên bản” phải được định nghĩa trước

### 2.1. Phạm vi bảo đảm

Một hệ thống có thể hứa monotonic reads ở các phạm vi khác nhau:

- **Trong một kết nối hoặc một instance:** dễ triển khai nhưng vô nghĩa nếu request tiếp theo được load balancer chuyển sang instance khác.
- **Trong một phiên ứng dụng:** người dùng đăng nhập và gửi nhiều HTTP request, kể cả qua nhiều instance; cần mang thông tin phiên bản theo phiên.
- **Trong một thiết bị/trình duyệt:** có thể dùng token được client duy trì; khi đổi thiết bị, lịch sử đã thấy không tự chuyển theo.
- **Giữa các thiết bị của cùng tài khoản:** cần nơi lưu watermark dùng chung hoặc đồng bộ trạng thái phiên giữa thiết bị.
- **Toàn hệ thống:** mạnh hơn monotonic reads theo phiên; có thể gần yêu cầu đọc mới nhất/linearizable tùy hợp đồng.

Khi phát biểu SLO, phải viết rõ: **phiên là gì, đối tượng nào được so phiên bản, request nào thuộc phiên, trạng thái khi đăng xuất hoặc hết session, và xử lý request đồng thời ra sao**.

### 2.2. Phiên bản phải cùng một hệ thứ tự

Ví dụ với record `orderId=42`:

```text
Order 42:
  v10 = CREATED
  v11 = PACKED
  v12 = SHIPPED
  v13 = DELIVERED
```

Version hợp lệ có thể là bộ đếm tăng trong transaction nguồn, offset/sequence được gán theo một luồng sự kiện có thứ tự hoặc token commit có bảo đảm tương đương **trong đúng phạm vi đối tượng**. Một số lưu ý:

- **Không so trực tiếp timestamp từ nhiều máy** nếu chưa có bảo đảm đồng hồ/thứ tự: đồng hồ có thể lệch hoặc độ phân giải không đủ.
- **Không coi ETag là số thứ tự**: ETag thường là định danh opaque để so bằng/khác, không mang quan hệ lớn–bé mặc định.
- **Không lấy ID ngẫu nhiên hoặc hash làm version có thứ tự**: giá trị lớn hơn về từ điển không có nghĩa trạng thái mới hơn.
- **Không so các version độc lập của hai đối tượng** như thể chúng có chung timeline. Version 80 của order A không “mới hơn” version 50 của order B theo nghĩa nghiệp vụ.
- **Không tái sử dụng version cũ** khi restore, xoá rồi tạo lại đối tượng. Có thể cần `entityGeneration`/epoch cùng `revision` để tránh tình huống ABA.

Với dữ liệu tổng hợp từ nhiều nguồn, một số nguyên duy nhất chỉ hữu ích nếu nó đại diện cho **một snapshot/commit order được định nghĩa rõ**. Có thể cần nhiều version thành phần, snapshot token hoặc một cơ chế giao dịch khác.

## 3. Monotonic reads khác những bảo đảm dễ nhầm

| Bảo đảm | Điều cần thấy | Điều nó **không tự bảo đảm** |
| --- | --- | --- |
| **Eventual consistency** | Bản sao cuối cùng hội tụ nếu ngừng cập nhật và đồng bộ hoạt động | Người đọc có thể thấy v12 rồi v10 trong lúc hội tụ |
| **Monotonic reads** | Trong cùng phiên/phạm vi, đã thấy v12 thì lần sau không được trả dưới v12 | Không nhất thiết nhìn thấy v13 ngay khi v13 commit |
| **Read-your-writes** | Người vừa ghi thành công phải đọc thấy chính thay đổi của mình hoặc mới hơn | Một người chỉ đọc mà chưa ghi vẫn có thể bị quay lùi nếu thiếu monotonic reads |
| **Bounded staleness** | Bản sao không được cũ hơn một ngưỡng so với nguồn theo hợp đồng | Chưa tự đảm bảo không lùi version giữa hai lần đọc trong ngưỡng |
| **Linearizability** | Các thao tác trên đối tượng có hiệu ứng phù hợp thứ tự thời gian thực; đọc sau ghi đã hoàn tất phải thấy trạng thái tương ứng hoặc mới hơn | Đòi hỏi mạnh hơn, thường tăng chi phí phối hợp; không đồng nghĩa mọi thao tác nhiều đối tượng là một transaction |
| **Consistent snapshot** | Nhiều đối tượng/trường cùng phản ánh một snapshot hợp lệ | Monotonic per-key không đảm bảo một response nhiều key là nhất quán với nhau |

Ví dụ source hiện là v15 nhưng một phiên liên tục nhận v12:

```text
source = v15
session S: v12 -> v12 -> v12
```

Chuỗi trên **không vi phạm monotonic reads** vì không có bước giảm version. Tuy nhiên nó có thể vi phạm **yêu cầu độ mới tối đa**. Muốn bảo vệ cả hai, phải định nghĩa thêm freshness SLO, invalidation lag, hoặc read-your-writes nếu có ghi.

Một ví dụ khác: người dùng ghi v13 nhưng trước đó chỉ từng đọc v10. Đường đọc trả v11 không quay lùi so với v10, song **vi phạm read-your-writes**. Vì vậy nếu client có cả đọc lẫn ghi, watermark phải được cập nhật từ **các ghi đã được xác nhận** khi hợp đồng đòi hỏi.

## 4. Các nguyên nhân khiến cache trả phiên bản cũ hơn

### 4.1. Caffeine ở các instance không đồng bộ

Ứng dụng chạy hai instance A và B:

```mermaid
sequenceDiagram
    participant U as Client S
    participant A as API A + Caffeine
    participant B as API B + Caffeine
    participant R as Redis
    U->>A: GET order 42
    A-->>U: v12
    U->>B: GET order 42
    B-->>U: v10 (L1 còn cũ)
    Note over U,B: Vi phạm monotonic reads nếu không kiểm tra minVersion
```

Redis có thể đã chứa v12 nhưng B vẫn hit Caffeine v10 và không hỏi Redis. Chỉ xóa key ở Redis không tự xóa bản sao local của mọi instance. Sticky session đôi khi làm giảm khả năng chuyển instance, nhưng **không phải bảo đảm**: failover, autoscaling và route thay đổi vẫn có thể đưa người dùng tới B.

### 4.2. Database replica lag và failover

Một request đọc primary hoặc replica đã cập nhật tới v12. Request sau đó được route tới replica chậm còn v11, rồi đưa v11 vào cache. Việc cache miss không có nghĩa sẽ đọc nguồn mới nhất; **nguồn của lần refill** cũng cần được xem xét.

Sau failover, nếu một môi trường có thể mất các ghi đã từng được xác nhận do chính sách replication/durability, không thể chỉ “gắn watermark” mà biến thành bảo đảm bền vững. Phải kiểm tra khả năng failover không làm mất version mà client đã thấy; nếu phiên bản yêu cầu không còn ở hệ thống nguồn, API cần báo tình trạng không đáp ứng được hợp đồng thay vì giả vờ đã đọc phiên bản hợp lệ.

### 4.3. Race giữa nạp dữ liệu và invalidation

```text
R: cache miss -> read source v11 ------------> PUT v11
W:                    COMMIT v12 -> EVICT key
T: ------------------------------------------------->
```

Reader R bắt đầu tải v11 trước khi writer commit v12 nhưng ghi v11 **sau** khi writer đã evict. Cache có thể lại chứa giá trị cũ. TTL ngắn chỉ giới hạn thời gian tồn tại của bản sao, không loại bỏ hoàn toàn race này.

### 4.4. Ghi cache theo sự kiện đến sai thứ tự

Event `OrderChanged(v12)` đến trước `OrderChanged(v11)` do retry hoặc mạng. Nếu consumer viết value trong event vào Redis bằng `SET` không kiểm tra, v11 có thể ghi đè v12. Invalidation chỉ xóa key thường an toàn hơn write-value-before-check trong trường hợp này, nhưng vẫn cần quản lý lượt refill cạnh tranh.

### 4.5. Phân trang, bộ nhớ trình duyệt và HTTP cache

Không chỉ Redis/Caffeine: một response đã được lưu ở CDN, trình duyệt hoặc state client cũng có thể hiển thị version cũ sau khi UI đã thấy mới. Vì vậy bảo đảm **end-to-end** phải nêu rõ các lớp trung gian: CDN, HTTP `Cache-Control`, browser cache, ứng dụng mobile offline và bộ nhớ UI. Kiểm tra version chỉ tại API server chưa đủ nếu client tự render một bản cũ từ storage không qua API.

## 5. Nguyên lý thiết kế: phiên giữ một “mốc tối thiểu đã thấy”

Một cách thực hiện monotonic reads là lưu **watermark** hoặc **minimum acceptable version** theo phiên và theo đối tượng:

```text
watermark(session=S, order=42) = 12
```

Quy tắc khi đọc:

1. Lấy `minVersion` mà phiên S yêu cầu cho order 42.
2. Đọc cache (Caffeine/Redis) và kiểm tra `entry.version >= minVersion`.
3. Nếu cache không có entry **hoặc** entry có version nhỏ hơn, không trả nó như kết quả thành công; chuyển sang nguồn có khả năng cung cấp version đạt yêu cầu.
4. Khi nhận dữ liệu với version đáp ứng, cập nhật watermark theo phép `max(old, returnedVersion)`.
5. Nếu không có nơi nào trả được version đạt yêu cầu trong ngân sách timeout, trả lỗi hoặc trạng thái “chưa sẵn sàng” rõ ràng; **không hạ minVersion** chỉ để trả dữ liệu.

```mermaid
flowchart TD
    A[Request S, order 42] --> B[Đọc minVersion của phiên]
    B --> C[Đọc Caffeine/Redis]
    C --> D{Có value và version >= minVersion?}
    D -->|Có| E[Ghi nhận watermark = max cũ, mới]
    D -->|Không| F[Đọc nguồn đủ mới / routing theo minVersion]
    F --> G{Nguồn đạt minVersion?}
    G -->|Có| H[Cache theo chính sách, bảo vệ ghi lùi]
    H --> E
    G -->|Không| I[Đợi có giới hạn, đổi sang primary hoặc trả lỗi]
    E --> J[Trả value và version cho phiên]
```

Watermark là **mốc thấp nhất cho phép** chứ không phải “giá trị chính xác phải trả”. Nếu minVersion=12, v12, v13 và v14 đều hợp lệ với monotonic reads. Nếu source hiện v15 nhưng cache có v12, việc trả v12 vẫn có thể đúng theo monotonic reads, song cần kiểm tra hợp đồng độ mới khác.

### Chọn kho lưu watermark

| Nơi lưu | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Trong request chain trên một thread | Đơn giản trong một luồng xử lý ngắn | Không theo người dùng qua HTTP request hoặc instance |
| HTTP cookie / session token do client giữ | Không cần lưu server cho từng request nếu token chứa đủ thông tin | Token có thể lớn; client phải cập nhật đúng, chống sửa giả và xử lý request song song |
| Session store tập trung | Dùng được qua nhiều instance | Phải có cập nhật nguyên tử, TTL session và cơ chế chịu lỗi |
| Redis lưu watermark | Truy cập nhanh, dùng chung | Redis failover/eviction có thể làm mất mốc nếu không có nguồn phục hồi; cần chính sách bền và lỗi rõ |
| Database/session service bền | Bảo đảm qua restart theo phạm vi thiết kế | Tăng latency/tải nguồn nếu đọc, ghi mốc trên mọi request |

Không phải lúc nào cũng cần lưu watermark của **mọi key** người dùng từng xem. Có thể bảo đảm chỉ cho một nhóm quan trọng (đơn hàng đang theo dõi) hoặc dùng một token snapshot chung nếu nguồn có thứ tự toàn cục phù hợp. Chọn phạm vi để tránh tăng cardinality và chi phí lưu trạng thái phiên.

## 6. Ví dụ Java: kiểm tra version trong đường đọc

Ví dụ sau diễn tả thuật toán **per-order per-session**. Giả sử:

- `OrderSnapshot` mang `orderId`, `tenantId`, `version` và dữ liệu đã commit.
- `OrderCache` có thể đọc một bản sao, trả `null` khi miss.
- `OrderSource.readAtLeastVersion` biết cách đọc nguồn đủ mới (có thể đọc primary hoặc chờ replica tới mốc với timeout) và **không** trả thành công nếu version chưa đạt.
- `SessionVersionStore` có cập nhật `raiseMinVersion` nguyên tử theo `max`; session/key đã được xác thực và xác định quyền truy cập.

```java
record OrderSnapshot(
    String tenantId, long orderId, long version, String status
) {}

interface OrderCache {
    OrderSnapshot get(String tenantId, long orderId);
    void putIfNotOlder(OrderSnapshot value);
}

interface OrderSource {
    // Ném lỗi hoặc timeout nếu chưa thể chứng minh version đạt minVersion.
    OrderSnapshot readAtLeastVersion(
        String tenantId, long orderId, long minVersion);
}

interface SessionVersionStore {
    long minVersion(String sessionId, String tenantId, long orderId);
    long raiseMinVersion(
        String sessionId, String tenantId, long orderId, long observed);
}

final class MonotonicOrderReader {
    private final OrderCache cache;
    private final OrderSource source;
    private final SessionVersionStore sessions;

    MonotonicOrderReader(
            OrderCache cache, OrderSource source, SessionVersionStore sessions) {
        this.cache = cache;
        this.source = source;
        this.sessions = sessions;
    }

    OrderSnapshot read(
            String sessionId, String tenantId, long orderId) {
        // Phân quyền phải được kiểm tra trước khi lấy value.
        long floor = sessions.minVersion(sessionId, tenantId, orderId);
        OrderSnapshot candidate = cache.get(tenantId, orderId);

        if (candidate == null || candidate.version() < floor) {
            candidate = source.readAtLeastVersion(tenantId, orderId, floor);
            cache.putIfNotOlder(candidate);
        }

        // Bắt buộc kiểm tra lại: một request khác trong phiên
        // có thể vừa làm watermark tăng.
        long latestFloor = sessions.raiseMinVersion(
            sessionId, tenantId, orderId, candidate.version());
        if (candidate.version() < latestFloor) {
            candidate = source.readAtLeastVersion(
                tenantId, orderId, latestFloor);
            cache.putIfNotOlder(candidate);
            sessions.raiseMinVersion(
                sessionId, tenantId, orderId, candidate.version());
        }
        return candidate;
    }
}
```

Đây là **mã minh họa ranh giới trách nhiệm**, không phải implementation production hoàn chỉnh. Đặc biệt:

1. `putIfNotOlder` phải so sánh và ghi **nguyên tử tại nơi lưu cache**, không làm kiểu `GET version; if older then SET` với race giữa các worker. Với Redis có thể dùng Lua hoặc thao tác có điều kiện phù hợp trên cùng key; với Caffeine cần sử dụng cơ chế cập nhật nguyên tử của provider.
2. `raiseMinVersion` phải thực hiện `watermark = max(watermark, observed)` **nguyên tử** và trả watermark sau cập nhật. Trong Redis, `SET` mù hoặc phép cộng không đảm bảo điều này.
3. Nếu các request **đồng thời trong cùng phiên** được yêu cầu có bảo đảm theo **thứ tự response hoàn tất**, kiểm tra lại một lần như ví dụ **không đủ để loại mọi race**: watermark còn có thể tăng ngay sau lần kiểm tra. Cần định nghĩa các request chồng lấn trong hợp đồng và, khi cần strict completion-order, tuần tự hóa read/response theo phiên–đối tượng hoặc dùng cơ chế điều phối mạnh hơn.
4. `OrderSource` phải chọn đúng nguồn. Nếu replica trả v11 trong khi phiên yêu cầu v12, phải đợi có giới hạn, đọc primary có thẩm quyền hoặc báo lỗi; không cập nhật watermark xuống 11.
5. Khi session store không sẵn sàng, nếu bảo đảm bắt buộc thì không được mặc định `floor=0` rồi trả bản cũ. Cần fallback có thẩm quyền hoặc trả lỗi rõ.
6. `OrderSnapshot` có thể thuộc tenant/user khác nếu key thiết kế sai; **kiểm tra phiên bản không thay thế phân quyền**.

Ví dụ cũng chưa giải quyết nhiều đối tượng cùng một snapshot, token giả mạo, việc xóa order/tombstone và phân vùng version. Những vấn đề này cần đặt trong hợp đồng trước khi triển khai.

## 7. Mang minimum version qua HTTP và nhiều instance

Một cách giữ trạng thái phía client là gửi **token phiên đã được xác thực** chứa minimum version theo phạm vi, hoặc một số hệ thống dùng header minh họa:

```http
GET /orders/42 HTTP/1.1
X-Session-Min-Version: 12
```

Phản hồi:

```http
HTTP/1.1 200 OK
X-Resource-Version: 13
Content-Type: application/json

{"orderId":42,"status":"DELIVERED","version":13}
```

**Những header trên do ví dụ tự định nghĩa, không phải chuẩn HTTP được mọi cache tự hiểu.** Nếu giá trị `X-Session-Min-Version` do client tự gửi và không được kiểm tra, người gọi có thể yêu cầu version vô lý, gây chờ và làm tăng tải. Nếu token quyết định quy tắc truy cập hay dữ liệu bị lộ, phải gắn nó với session/tenant/resource và áp dụng xác thực, giới hạn kích thước, thời hạn, kiểm soát sửa giả.

Một session token có thể chứa:

```json
{
  "session": "S-opaque",
  "minimumVersions": {
    "tenant-9/order/42": 13
  },
  "issuedAt": "2026-12-01T10:00:00Z"
}
```

JSON trên là **mô tả payload**, không phải token bảo mật được ký. Trong triển khai:

- Không dùng sessionId dự đoán được hoặc lộ thông tin nhạy cảm trong token không bảo vệ.
- Nếu token là nguồn của hợp đồng và do client giữ, server cần xác thực tính toàn vẹn, scope và cách nâng minVersion hợp lệ.
- Client nhận nhiều response song song phải **gộp bằng max**, không ghi đè token v13 bằng phản hồi v12 đến muộn.
- Khi user mở tab/thiết bị khác, mốc có được chia sẻ hay không phải được quy định. Chỉ localStorage của một tab không tự đồng bộ mọi nơi.
- Không phát tán version của nhiều tài nguyên tùy ý vào cookie lớn; kích thước header, quyền riêng tư và cardinality cần ngân sách.

Nếu dùng server-side store, một sessionId an toàn có thể ánh xạ tới watermark được duy trì ở server; response chỉ cần trả version để client hoặc gateway kiểm tra thêm. Khi mất session vì hết hạn theo hợp đồng, hệ thống có thể bắt đầu một phạm vi bảo đảm mới, nhưng **không âm thầm reset giữa một phiên còn đang hoạt động** nếu đã hứa monotonic reads.

## 8. Caffeine + Redis + Spring Cache: kiểm tra trước khi trả

Xét đường đọc:

```text
HTTP Request
   |
   v
Caffeine L1 -> Redis L2 -> Database / read replica / primary
```

Nếu phiên yêu cầu `minVersion=12`, đường đọc phải kiểm tra version tại **mọi điểm định trả dữ liệu**:

| Lớp | Dữ liệu | Hành động |
| --- | --- | --- |
| Caffeine L1 | v10 | Không trả; thử lớp tiếp theo |
| Redis L2 | v11 | Không trả; thử nguồn đủ mới |
| Database replica A | v11 | Replica chưa bắt kịp; đợi có giới hạn hoặc đổi nguồn |
| Primary hoặc replica đã catch up | v12 | Có thể trả và cache có kiểm soát |

Một entry có TTL chưa hết **không tự được chấp nhận** nếu `version < minVersion`. Mặt khác, nếu Redis có v12 nhưng nguồn đã commit v13, trả v12 vẫn phù hợp monotonic reads cho phiên có floor=12; việc phát hiện v13 thuộc yêu cầu độ mới/invalidation khác.

### Spring Cache không tự tạo bảo đảm monotonic reads

Ví dụ:

```java
@Cacheable(
    cacheNames = "orderById",
    key = "#tenantId + ':' + #id"
)
public OrderSnapshot loadOrder(String tenantId, long id) {
    return repository.loadOrder(tenantId, id);
}
```

Nếu method trên trả v10 trực tiếp từ cache trong khi session đã từng thấy v12, `@Cacheable` không tự biết “floor” của phiên. Cần thêm **lớp kiểm tra version** sau cache lookup hoặc thiết kế key/loader có ngữ nghĩa phù hợp; một lời gọi `@Cacheable` thông thường không tự phối hợp các phiên.

Đừng đơn giản thêm `minVersion` vào cache key để tạo một key mới cho mỗi lần phiên tăng mốc, ví dụ `order:42:min12`, rồi coi như đã giải quyết consistency. Cách này có thể làm tăng cardinality và vẫn nạp dữ liệu v11 vào key đó nếu nguồn trả stale. Tốt hơn là cache theo danh tính đối tượng và kiểm tra **version của value** trước khi chấp nhận.

### Khi quyết định xóa key không hợp lệ

Nếu một request thấy L1 v10 nhưng cần v12, có thể **bỏ qua L1** và đi Redis/nguồn; cũng có thể xóa L1 cũ có điều kiện. Cần cẩn thận: lệnh `evict(key)` không kiểm tra version có thể xóa một bản v13 vừa được worker khác ghi thay vào sau khi reader đọc v10. Điều đó không nhất thiết làm sai dữ liệu nhưng tạo miss và tải nguồn. Nếu muốn dọn có điều kiện, dùng compare-and-delete theo version/generation hoặc cách kiểm soát tương đương.

## 9. Khi nguồn chưa đạt minimum version

Đây là điểm đánh đổi chủ yếu của monotonic reads. Giả sử phiên đã thấy v15, nhưng chỉ có replica v13 và primary không sẵn sàng:

| Lựa chọn | Hành vi | Có giữ monotonic reads? |
| --- | --- | --- |
| Trả replica v13 để phản hồi nhanh | Người dùng quay lại bản cũ | **Không** |
| Đợi replica bắt kịp v15 với timeout | Có thể tăng latency | Có, nếu chỉ trả khi đạt v15 |
| Đổi sang primary/nguồn có version v15+ | Tăng tải nguồn mạnh hơn | Có, nếu primary thực sự cung cấp version đạt mốc |
| Trả `503`/`409` theo hợp đồng và gợi ý retry | Tạm không có giá trị để hiển thị | Không phát ra lần đọc thành công bị lùi |
| Trả bản v15 đã được giữ an toàn trong session | Có thể đáp ứng theo hợp đồng của một số màn hình | Có nếu bản đó vẫn được phép dùng, quyền và hiệu lực nghiệp vụ còn đúng |

**Không nên giữ bản v15 cũ ở client bằng mọi giá.** Một số dữ liệu có hạn hiệu lực riêng hoặc đã bị xóa/thu hồi quyền. Monotonic reads phải nằm dưới các ràng buộc bảo mật và nghiệp vụ. Nếu quyền đọc bị thu hồi, trả bản đã lưu có thể là lỗi bảo mật; lúc đó phải ngừng trả value và xử lý theo chính sách truy cập, không dùng “đã thấy trước đây” để bỏ qua kiểm tra quyền.

Phản hồi HTTP khi không đáp ứng floor cần theo hợp đồng API; không có một mã trạng thái duy nhất áp dụng cho mọi hệ thống. Ví dụ `503 Service Unavailable` có thể phù hợp khi nguồn tạm không sẵn sàng, kèm retry policy có backoff. Tránh vòng retry vô hạn hoặc gửi truy vấn cùng một key ồ ạt làm trầm trọng cache stampede.

## 10. Xóa đối tượng, tombstone và thay đổi epoch

Một đối tượng có thể bị xóa hoặc reset:

```text
order 42: v10 -> v11 -> DELETED(v12)
```

Nếu nguồn trả “không tìm thấy” mà không có version, làm sao xác định rằng đó là trạng thái mới hơn v11 thay vì phản hồi của replica chậm không thấy bản ghi? Vì vậy với yêu cầu monotonic reads mạnh, đôi khi cần **versioned tombstone**: một dấu xóa có version v12, được đọc và so thứ tự như mọi trạng thái khác.

Lưu ý:

- Một delete hợp lệ không nhất thiết có nghĩa “trả object cũ là được vì nó có version cao”; ứng dụng phải tuân thủ ý nghĩa DELETED.
- Nếu sau xóa lại tạo `orderId=42`, phải tránh dùng lại `version=1` rồi so nó nhỏ hơn v12 theo sai mô hình. Có thể dùng **epoch/entity-generation** tăng hoặc ID không tái sử dụng.
- Negative caching cần phân biệt **không tồn tại đã xác nhận** với **timeout/replica lag**. Không lưu lỗi nguồn thành NOT_FOUND.
- Với dữ liệu có quyền truy cập, tombstone và event thu hồi phải được xử lý theo chính sách bảo mật, không chờ TTL nếu việc chờ là không chấp nhận được.

## 11. Nhiều khóa trong một response: monotonic per-key chưa đủ

Giả sử một API trả đồng thời:

```json
{
  "order": {"id": 42, "version": 12, "total": 900000},
  "payment": {"orderId": 42, "version": 8, "paidAmount": 700000}
}
```

Hai trường `version` thuộc **hai aggregate khác nhau**; không thể so 12 với 8 để kết luận payment cũ hơn. Hơn nữa, mỗi đối tượng riêng lẻ có thể đạt minimum version của phiên mà **tổ hợp** vẫn chưa là một snapshot hợp lệ: tổng đơn đã đổi nhưng thanh toán chưa được cập nhật tương ứng.

Nếu response cần một ảnh chụp thống nhất, có thể cần:

- Snapshot/transaction isolation tại nguồn có thẩm quyền.
- Một **shared commit watermark** nếu nguồn thực sự cung cấp thứ tự giao dịch chung.
- Event processing checkpoint hoặc materialized view được xây dựng theo cùng phiên bản dữ liệu.
- API định nghĩa rõ trạng thái trung gian, ví dụ payment đang xử lý, thay vì khẳng định hai số liệu đã đồng bộ.

**Monotonic reads per-key không thay thế transaction nhiều key** và không đảm bảo một giao dịch nghiệp vụ như đặt hàng hay chuyển tiền chính xác. Những thao tác quyết định phải sử dụng nguồn và quy tắc giao dịch phù hợp.

## 12. Session watermark và chi phí vận hành

Nếu một hệ thống có 100.000 phiên hoạt động và trung bình mỗi phiên theo dõi 20 order cần giữ floor:

\[
100{,}000 \times 20 = 2{,}000{,}000\ \text{mốc phiên–đối tượng}
\]

Giả sử mỗi mốc có tổng chi phí **ước lượng** 80 byte gồm key, value và metadata:

\[
2{,}000{,}000 \times 80 = 160{,}000{,}000\ \text{byte}
\approx 152.6\ \text{MiB}
\]

Đó mới là sizing minh họa cho watermark, chưa tính replication, fragmentation, overhead hệ thống, phân bố không đều hoặc headroom. Nếu session store dùng Redis Cluster, ngân sách phải được tính **theo shard/node**, không chỉ tổng cụm.

Các lựa chọn giảm chi phí:

- Giới hạn nhóm resource cần bảo đảm monotonic reads, thay vì giữ version của mọi kết quả tìm kiếm chỉ đọc một lần.
- Sử dụng session TTL và cơ chế kết thúc session **theo hợp đồng rõ ràng**; không lặng lẽ xóa watermark khi phiên còn hiệu lực.
- Dùng token gọn khi nguồn có **version chung** hợp lệ, nhưng không gom các version per-key độc lập thành một số tùy tiện.
- Tách metadata phiên khỏi cache có eviction theo `allkeys-lru` nếu sự biến mất của metadata làm vi phạm bảo đảm; áp dụng lưu bền/khôi phục theo yêu cầu.
- Đặt hạn mức header/token, tránh mở rộng danh sách version không kiểm soát.

Giải pháp lưu watermark và version cũng không miễn phí: mỗi request có thể phải đọc và cập nhật watermark, tăng thêm network RTT. Có thể gộp cập nhật, giữ state trong phiên hoặc dùng token, nhưng phải chứng minh không tạo ra cửa sổ quay lùi khi chuyển instance.

## 13. Cạnh tranh giữa nhiều request của cùng một phiên

Với HTTP/2 hoặc nhiều tab, một session có thể phát hai request song song:

```text
Request A: bắt đầu, đọc floor=10, source trả v11
Request B: bắt đầu, đọc floor=10, source trả v12
Response B: hoàn tất trước, client đã thấy v12
Response A: hoàn tất sau, client nhìn thấy v11
```

Nếu hợp đồng xét theo **thứ tự hiển thị/hoàn tất**, đây là một lần quay lùi. Một phép `MAX` nguyên tử khi ghi watermark vẫn chưa tự điều phối việc response A **được gửi hoặc hiển thị** sau khi B đã trả.

Các hướng xử lý:

1. **Client chống render lùi:** mỗi response có version và danh tính resource; state UI chỉ chấp nhận version không nhỏ hơn version đã hiển thị. Với nhiều tab, cần cơ chế chia sẻ mốc nếu hợp đồng bao phủ nhiều tab.
2. **Server kiểm tra ngay trước trả:** sau khi đọc snapshot, kiểm tra floor mới nhất; nếu snapshot nhỏ hơn floor thì tải lại. Vẫn cần xem race tại chính điểm gửi response.
3. **Tuần tự hóa thao tác theo session–resource:** xử lý request hoặc commit phản hồi dưới cơ chế điều phối có thứ tự; mạnh hơn nhưng thêm độ trễ, khó hơn khi nhiều instance.
4. **Định nghĩa các request chồng lấn là concurrent:** nếu yêu cầu chỉ áp dụng cho những request bắt đầu *sau khi* một response hoàn tất, có thể tránh đòi hỏi thứ tự tuyệt đối giữa các response chồng lấn; client vẫn nên chống hiển thị lùi.

Phải thống nhất với đội sản phẩm: “không quay lại phiên bản cũ hơn” nghĩa là **server response** hay **dữ liệu thực sự hiện lên màn hình**? Hai phạm vi này cần test khác nhau.

## 14. Liên hệ với TTL, invalidation và cache stampede

| Cơ chế | Hỗ trợ thế nào | Giới hạn |
| --- | --- | --- |
| **TTL ngắn** | Giảm thời gian entry cũ tồn tại trong cache | Không đảm bảo request sau không đọc bản cũ từ replica |
| **Invalidation sau commit** | Giúp entry được nạp lại sau khi nguồn đổi | Có race read-fill và có thể mất sự kiện |
| **Versioned value** | Cho phép nhận biết bản cache thấp hơn watermark | Không tự có nguồn version có thứ tự hay floor của session |
| **Conditional cache put** | Ngăn một writer chậm ghi version thấp hơn value hiện tại | Không đủ nếu key bị xóa và không còn mốc version tối thiểu đáng tin |
| **Single-flight** | Giảm nhiều request cùng miss và tải nguồn lặp | Không tự tạo nhất quán nếu loader đọc replica chậm |
| **Source primary fallback** | Có thể cung cấp version đủ mới khi replica chậm | Tăng tải/latency; cần bảo đảm replication/failover phù hợp |
| **Cache namespace generation** | Tránh đọc key thuộc thế hệ trước khi pointer chuyển | Không tự biết phiên đã thấy version nào hay đảm bảo refill từ nguồn mới |

Ví dụ nếu 1.000 session cùng yêu cầu version 12 nhưng Redis chỉ có v10, không nên cho 1.000 request độc lập cùng đổ vào primary. Có thể chia sẻ một lượt tải theo `(tenantId, orderId, requiredVersionFloor)` hoặc cơ chế phù hợp, giới hạn concurrent loads và retry với backoff.

Tuy nhiên việc hợp nhất tác vụ theo key phải giữ đúng floor: request cần v15 không thể chấp nhận kết quả v12 chỉ vì đang chờ cùng một load của request khác. Tác vụ cần nâng minVersion mục tiêu hoặc tiếp tục tải đến khi đáp ứng/hết timeout.

## 15. Đo monotonic reads bằng những metric nào?

Không thể suy ra monotonic reads từ hit ratio. Một cache hit 99% vẫn có thể lùi phiên bản nếu phiên chuyển giữa các instance.

| Metric | Điều cần quan sát |
| --- | --- |
| `monotonic_read_violation_count` | Số lần một response/UI cố hiển thị version thấp hơn watermark của phiên |
| `cache_version_below_floor_count` | Có bao nhiêu hit tiềm năng bị từ chối vì version thấp |
| `session_floor_update_conflict_count` | Watermark cạnh tranh có thường xuyên không? |
| `replica_wait_for_version_ms` | Replica cần bao lâu để bắt kịp floor? |
| `primary_fallback_rate` | Bao nhiêu lần buộc đọc primary thay vì replica/cache? |
| `read_version_retry_count` và `timeout_count` | Chi phí khi nguồn chưa đạt floor hoặc không sẵn sàng |
| `api_latency_p95/p99` | Bảo đảm consistency tăng tail latency bao nhiêu? |
| `cache_hit_ratio`, `source_qps` | Tác động lên tốc độ và tải nguồn |
| `invalidation_lag_ms` / `replica_lag_ms` | Nguồn tạo version lệch nằm ở đâu? |
| `session_watermark_store_errors` | Watermark có bị mất/không đọc được? |
| `cache_evictions`, `memory_used` | Ngân sách cache và metadata phiên có ổn không? |

Định nghĩa `violation_count` cần cẩn thận: nếu server **phát hiện rồi chặn** một candidate cũ, đây là **prevented stale candidate**, không phải response sai đã gửi thành công. Nên tách metric *candidate rejected* và *violation actually observed*. Có thể ghi trace sample theo **resource group, tenant bucket hoặc cache layer**, nhưng tránh dùng sessionId, orderId hay cache key đầy đủ làm nhãn metric có cardinality quá lớn và nguy cơ lộ dữ liệu.

Nếu đo end-to-end, UI cần báo event đã thực sự render một version thấp hơn version từng render. Đây là phép đo khác với server đo floor và cache candidate.

## 16. Kịch bản kiểm thử bắt buộc

1. **Lặp đọc một instance:** v10 → v10 → v11; không có hồi quy.
2. **Chuyển instance:** A trả v12; B còn Caffeine v10; request sau qua B phải bỏ qua v10 và tìm v12+.
3. **Redis chưa đồng bộ:** L1 miss, Redis v11 trong khi floor=12; không trả v11.
4. **Replica chậm:** primary v12, replica v10; phải đợi/đổi nguồn hoặc trả lỗi theo timeout.
5. **Failover rollback dữ liệu:** client từng thấy v12 nhưng nguồn sau failover chỉ tới v11; không hạ floor âm thầm.
6. **Reader refill race:** R tải v11, W commit v12 và invalidate, R put trễ; đảm bảo không ghi lùi hoặc request có floor=12 vẫn từ chối v11.
7. **Event đảo thứ tự:** consumer nhận v12 rồi v11; không ghi value v11 đè v12.
8. **Session state mất:** Redis session store restart hoặc entry bị eviction; fallback/đóng phiên rõ ràng theo hợp đồng, không trả phiên bản cũ như bình thường.
9. **Request song song:** B trả v12 trước A trả v11; nếu hợp đồng bao gồm thứ tự hiển thị thì UI không render v11.
10. **Tombstone:** order v12 bị xóa; replica chậm trả “không tìm thấy” không version và bản cache v11; kiểm tra phân biệt các trạng thái.
11. **Đổi epoch:** đối tượng bị xóa và tạo lại, version reset; key/version model phải tránh nhầm lẫn.
12. **Session nhiều thiết bị:** phiên bản đã thấy ở thiết bị A có được duy trì khi thiết bị B đọc hay không theo scope đã công bố.
13. **Quyền truy cập bị thu hồi:** không dùng cached v12 để bypass quyết định quyền mới.
14. **Tải cao:** nhiều session cùng bị từ chối cache cũ; quan sát single-flight, primary fallback, source QPS và p99.
15. **TTL và eviction:** entry v12 bị loại, chỉ có source replica v11; vẫn không trả v11.

### Mẫu test theo trình tự

```text
Given:
  session=S, resource=order42, watermark=10
  L1-A = v12; L1-B = v10
  Redis = v11; primary = v12
When:
  GET via instance A -> return v12; watermark becomes 12
  GET via instance B -> B sees L1 v10, Redis v11
Then:
  B must not return v10 or v11
  B must read an authorized source with version >= 12
  final successful response version >= 12
  session watermark never decreases
```

Trong test thực tế, nên cố ý chặn các điểm `GET cache`, `load source`, `put cache`, `raise watermark` và gửi response bằng latch/điều phối kiểm thử để tái hiện race, thay vì chỉ thử tuần tự khi mọi thao tác đều thành công.

## 17. Bài tập thực hành: trạng thái đơn hàng ở nhiều vùng

Một Order API có hai vùng đọc, dùng Caffeine trên mỗi instance và Redis theo vùng. Database primary ở vùng A; replica vùng B đôi khi trễ 2 giây. Khi người dùng theo dõi đơn 42:

| Bước | Vùng/nguồn | Version thấy được |
| --- | --- | --- |
| 1 | Region A, primary-backed cache | v21 |
| 2 | Region B, Caffeine | v19 |
| 3 | Region B, Redis | v20 |
| 4 | Region B, database replica | v20 |
| 5 | Region A, primary | v21 |

**Yêu cầu:**

1. Phát biểu hợp đồng monotonic reads theo **session S/order 42**, chỉ rõ request nào cần được so theo thứ tự.
2. Sau bước 1, minimum version nên là bao nhiêu? Vì sao bước 2–4 không thể trả giá trị thành công theo hợp đồng?
3. Đề xuất giải pháp đợi replica B bắt kịp v21 hoặc đọc lại primary vùng A có timeout. Mô tả phản hồi nếu cả hai đều không sẵn sàng.
4. Thiết kế cơ chế giữ watermark khi load balancer chuyển session S từ instance vùng A sang vùng B; nêu một nhược điểm của token trên client và một nhược điểm của session store.
5. Nếu người dùng vừa **ghi thành công v22** nhưng chưa từng đọc v22, monotonic reads đơn thuần có yêu cầu v22 không? Cần thêm bảo đảm nào?
6. Hai request song song trả v23 rồi v22 theo thứ tự UI nhận; làm thế nào để tránh hiển thị quay lùi mà không phải khóa mọi request toàn hệ thống?
7. Nếu order bị xóa ở v24 rồi khởi tạo lại theo ID cũ, làm thế nào để tránh “reset version” gây nhầm?
8. Lập bộ metric gồm cache-below-floor, primary fallback, replica wait, response violation và API p99. Giải thích chi phí tải nguồn của bảo đảm mới.

**Gợi ý đáp án:** Sau khi session đã nhận v21, minimum version cho order 42 là 21. Bất kỳ candidate v19 hoặc v20 đều không đạt; ứng dụng phải tìm v21+, chờ có giới hạn hoặc báo lỗi thay vì hạ floor. Một lần ghi v22 chỉ buộc phiên thấy chính lần ghi đó khi có thêm **read-your-writes** hoặc hợp đồng gộp watermark ghi vào phiên. Giao diện nhiều request song song nên so version trước khi render; các thay đổi nghiệp vụ vẫn phải dựa trên nguồn có thẩm quyền.

## 18. Checklist trước khi áp dụng production

- [ ] Đã ghi rõ phạm vi session, resource, tenant và tiêu chí “lần đọc sau” trong hợp đồng.
- [ ] Có version/epoch tăng đơn điệu từ nguồn chuẩn cho từng đối tượng hoặc một thứ tự hợp lệ cho projection.
- [ ] Không dùng timestamp, ETag, hash hoặc ID ngẫu nhiên làm thứ tự nếu chưa có bảo đảm tương ứng.
- [ ] Có watermark/minVersion theo session; cơ chế lưu, TTL, phục hồi và phạm vi chia sẻ được xác định.
- [ ] Watermark cập nhật bằng phép max nguyên tử, không hạ floor khi cache/session store lỗi.
- [ ] Cache hit ở Caffeine/Redis được kiểm tra version trước khi trả; TTL còn hạn không thay thế kiểm tra.
- [ ] Reader có đường chờ replica catch up, fallback nguồn đủ mới hoặc trả lỗi theo timeout rõ ràng.
- [ ] Cache put bảo vệ ghi lùi khi có loader/invalidation chạy cạnh tranh.
- [ ] Đã tính tới xóa record, tombstone, epoch và trường hợp source version reset khi failover/restore.
- [ ] Có chính sách riêng cho read-your-writes, consistent snapshot hoặc linearizability nếu nghiệp vụ cần.
- [ ] Request song song và UI render không âm thầm hiển thị lại version cũ theo phạm vi đã cam kết.
- [ ] Phân quyền và thời hạn hiệu lực nghiệp vụ được kiểm tra độc lập với watermark.
- [ ] Đã giới hạn tải nguồn bằng single-flight, backoff, timeout và concurrency control.
- [ ] Có metric và test cho violation thực tế, candidate bị chặn, replica lag, latency, QPS, memory và session store failures.

## Kết luận

**Yêu cầu đọc không quay lại một phiên bản cũ hơn** là một bảo đảm theo lịch sử quan sát của phiên: sau khi đã thấy v12, lần đọc hợp lệ tiếp theo về cùng đối tượng không được trả v11. TTL, invalidation hay một cache Redis dùng chung đều có ích nhưng không tự tạo bảo đảm này, đặc biệt khi có Caffeine nhiều instance, replica lag và các request đọc/ghi đồng thời. Cần phiên bản có thứ tự đáng tin cậy, mốc tối thiểu theo phiên, kiểm tra phiên bản trước khi trả dữ liệu, đường nạp nguồn đủ mới và cách thất bại an toàn nếu không đáp ứng được mốc. Kiểm thử bằng race, failover và quan sát end-to-end giúp duy trì trải nghiệm không quay lùi mà vẫn đo được tác động đến độ trễ, tải nguồn và dung lượng cache.
