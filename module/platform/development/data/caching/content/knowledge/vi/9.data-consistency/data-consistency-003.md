# Yêu cầu đọc thấy dữ liệu vừa ghi của chính người dùng

> **Chương:** Nhất quán dữ liệu  
> **Module:** DATA_CACHING

Người dùng đổi tên hiển thị thành “An” và nhận thông báo **lưu thành công**. Ngay sau đó, ứng dụng chuyển đến trang hồ sơ nhưng vẫn hiển thị tên cũ “Anh”. Database có thể đã commit đúng; sự sai lệch đến từ cache cũ, read replica trễ hoặc một chỉ mục tìm kiếm chưa cập nhật. Vấn đề này thường được gọi là vi phạm **read-your-writes consistency** (*đọc thấy các lần ghi của chính mình*).

Trong module **DATA_CACHING**, cache được dùng để giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Bài học tập trung vào một yêu cầu nhất quán có ý nghĩa trực tiếp với trải nghiệm người dùng: **sau khi hệ thống xác nhận một lần ghi thành công, những lượt đọc tiếp theo trong cùng phạm vi phiên phải phản ánh lần ghi đó hoặc trạng thái mới hơn**. Chúng ta sẽ thiết kế yêu cầu này xuyên qua cache key, TTL, eviction, invalidation, read replica, Redis, Caffeine, Spring Cache và các cơ chế đo lường.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa chính xác cam kết **read-your-writes** (RYW), thời điểm bắt đầu và phạm vi áp dụng.
2. Phân biệt RYW với *eventual consistency*, *monotonic reads*, *strong/linearizable reads* và tính nguyên tử của thao tác ghi.
3. Chỉ ra các điểm có thể phục vụ bản cũ: cache L1/L2, replica, materialized view, search index, CDN hoặc lớp ứng dụng.
4. Thiết kế các cách bảo đảm RYW: đọc từ primary, session version/token, kiểm tra phiên bản của cache, chờ replica đạt mốc, hoặc session overlay.
5. Biết vì sao `@CacheEvict`, `@CachePut` và TTL **một mình chưa phải** bằng chứng bảo đảm RYW.
6. Kiểm thử và giám sát mức độ nhất quán cùng chi phí độ trễ, bộ nhớ, tải nguồn khi triển khai.

## 2. Read-your-writes là cam kết gì?

Giả sử người dùng `U` thực hiện thao tác ghi `W` trên đối tượng `X`. Sau khi hệ thống **xác nhận `W` đã commit thành công**, mọi lần đọc tiếp theo của `U` trong **phạm vi phiên/ngữ cảnh được bảo đảm** phải phản ánh `W` hoặc một trạng thái **muộn hơn theo thứ tự ghi hợp lệ**.

~~~text
T1  U gửi PUT /profile          -> đặt displayName = "An"
T2  Database commit phiên bản 12
T3  API trả 200 OK, version = 12
T4  U gửi GET /profile

Yêu cầu RYW: GET ở T4 không được trả bản version 11
chưa chứa thay đổi đã được xác nhận ở T3.
~~~

**Lưu ý quan trọng về “thấy dữ liệu vừa ghi”:** nếu một người dùng khác thay đổi đối tượng sau phiên bản 12 và phiên bản 13 đã commit, người dùng `U` có thể đọc **version 13**. RYW không bắt mọi lượt đọc mãi trả chính xác giá trị đã ghi ở version 12. Nó yêu cầu **không đọc lùi** về trạng thái trước ghi đã được xác nhận.

### Điều kiện phải được xác định trong contract

- **Mốc bắt đầu:** sau khi nào write được xem là thành công? Thường là sau commit bền vững ở nguồn có thẩm quyền, không phải sau khi xếp lệnh vào hàng đợi.
- **Phạm vi:** một request, tab, session đăng nhập, tài khoản xuyên thiết bị, hay toàn hệ thống? RYW cổ điển là một bảo đảm theo *session*; muốn xuyên thiết bị cần chia sẻ mốc ghi của người dùng giữa các thiết bị.
- **Phạm vi dữ liệu:** một đối tượng, tập thuộc tính hay một truy vấn tổng hợp? Cam kết trên trang chi tiết dễ hơn cam kết rằng kết quả search đã được lập chỉ mục.
- **Mức đáp ứng:** trả bản đủ mới, **chờ** một replica bắt kịp, **chuyển sang primary**, hay trả lỗi rõ ràng nếu chưa đáp ứng được; không thể mặc định trả bất kỳ bản cũ nào.
- **Thời hạn:** nếu dùng cơ chế bảo đảm tạm thời sau ghi, phải mô tả khi nào và vì sao có thể kết thúc; không được để TTL của một cờ tạm khiến lần đọc lại regress.

Một product requirement rõ ràng có thể là: “Sau khi cập nhật hồ sơ trả 200 và phiên bản `v`, mọi GET hồ sơ từ phiên đăng nhập đó phải trả version ≥ `v`; nếu cache/replica chưa theo kịp, đọc từ primary hoặc báo lỗi tạm thời, không trả phiên bản thấp hơn.”

## 3. Ví dụ vi phạm RYW dù database hoàn toàn đúng

Kiến trúc đơn giản:

~~~text
Mobile/Web
   |
   v
Application instance
   |----> Caffeine L1 (cục bộ)
   |----> Redis L2 (chia sẻ)
   |----> Read replica
   |----> Primary database (ghi)
~~~

Dòng thời gian:

~~~text
10:00:00.000  GET /profile -> Redis có version 11 -> trả tên "Anh".
10:00:01.000  PUT /profile -> primary commit version 12, tên "An".
10:00:01.030  PUT trả 200 OK.
10:00:01.040  GET /profile -> instance khác vẫn hit Caffeine version 11.
10:00:01.050  GET trả tên "Anh" -> VI PHẠM read-your-writes.
10:00:02.000  Event invalidation mới đến instance đó.
~~~

Có thể thay Caffeine bằng Redis stale hoặc read replica lag để gây cùng biểu hiện. **Cache hit** chỉ có nghĩa một bản sao còn tồn tại và được provider coi là hợp lệ theo chính sách cache; nó **không chứng minh** bản sao chứa lần ghi đã commit.

Ngay cả khi update database rồi `DEL` Redis, một cache L1 khác vẫn có thể giữ entry. Ngay cả khi cả hai cache đều miss, query tới **read replica trễ** vẫn có thể trả version 11 rồi điền lại cache. Vì vậy phải xem đường đọc **từ đầu tới cuối**, không chỉ đoạn cache.

## 4. RYW khác các mức nhất quán liên quan

| Khái niệm | Nội dung chính | Hệ quả với bài toán cache |
| --- | --- | --- |
| **Eventual consistency** | Khi ngừng ghi, các bản sao cuối cùng có xu hướng hội tụ về cùng trạng thái. | Một thời gian sau commit vẫn có thể đọc bản cũ; **không bảo đảm RYW**. |
| **Read-your-writes** | Sau ghi được xác nhận, session không đọc trạng thái **trước ghi của chính mình**. | Cần biết mốc ghi tối thiểu và tránh bản sao không đủ mới. |
| **Monotonic reads** | Sau khi đã thấy version mới hơn, session không đọc lùi về version cũ hơn. | Hữu ích khi đọc nhiều replica; có thể kết hợp RYW. |
| **Monotonic writes** | Các thao tác ghi của cùng session được thực hiện theo thứ tự đã xác định. | Giúp tránh write sau bị xử lý trước; không tự bảo đảm các read. |
| **Linearizable read/write** | Mọi thao tác có thể được sắp theo một thứ tự duy nhất tôn trọng thời gian thực. | Mạnh hơn RYW; chi phí và ràng buộc hệ thống thường cao hơn. |
| **Atomic transaction** | Thay đổi nguồn được commit cùng nhau hoặc không commit. | Không đồng nghĩa L1/L2/replica đọc ngay được bản mới. |

**RYW yếu hơn linearizability.** Nó ưu tiên quan hệ giữa **write đã thành công và read tiếp theo của cùng người dùng/session**. Những người dùng khác có thể tạm thấy bản cũ nếu hệ thống không hứa bảo đảm mạnh hơn. Một hệ thống có thể hỗ trợ RYW cho trang hồ sơ nhưng chỉ eventual consistency cho trang tìm kiếm, miễn contract làm rõ điều đó.

### RYW và monotonic reads phối hợp thế nào?

Giả sử session từng đọc version 15, sau đó một read ở replica khác trả version 14. Dù không có write mới của session, **monotonic reads** bị vi phạm. Nếu session vừa ghi version 16 rồi đọc version 14, **RYW cũng bị vi phạm**. Một cơ chế `minimumVisibleVersion` có thể theo dõi **max(version đã đọc, version do mình ghi)** nếu muốn bảo đảm cả hai; cần xác định version đó có thực sự so sánh được trong cùng phạm vi dữ liệu.

## 5. Version/token: biết một bản sao đã đủ mới hay chưa

Một cách mạnh để thực thi RYW là gắn dữ liệu và lần ghi với **version đơn điệu** do nguồn có thẩm quyền phát hành.

~~~json
{
  "id": 42,
  "displayName": "An",
  "version": 12
}
~~~

Sau khi update, API trả version đã commit:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"displayName":"An","version":12}
~~~

Ứng dụng giữ `minimumRequiredVersion = 12` cho các read tương ứng. Mỗi lần đọc cache/replica:

~~~text
if cachedVersion >= minimumRequiredVersion:
    có thể dùng cache nếu còn hợp lệ theo các điều kiện khác
else:
    không trả cache cũ; đọc nguồn đủ mới hoặc chờ/báo lỗi
~~~

**So sánh version chỉ có nghĩa khi cùng miền version.** Ví dụ `product:42.version=12` không thể so trực tiếp với `orders:900.version=12` để kết luận toàn bộ báo cáo đơn hàng đã đủ mới. Với một truy vấn tổng hợp, có thể cần **snapshot watermark**, log sequence position, version nhóm hoặc vector phiên bản của các nguồn liên quan.

### Ai tạo và tin cậy version?

Version nên được tạo từ nguồn ghi đáng tin cậy (sequence, row version, commit position hay định danh có thứ tự đã quy định). Không dùng chỉ riêng `System.currentTimeMillis()` trên nhiều node để suy thứ tự commit: clock skew và độ chính xác timestamp có thể làm so sánh sai. Nếu client gửi một version yêu cầu tối thiểu, server cần **ràng buộc token với session/đối tượng và xác thực tính hợp lệ**; không tin một chuỗi tùy ý mà client tự nâng lên.

### Khi có nhiều lần ghi

~~~text
U ghi version 12 thành công.
U ghi tiếp version 13 thành công.
Session minimumRequiredVersion = max(12,13) = 13.
~~~

Đối với cùng một đối tượng có version tăng đơn điệu, session không được dùng token 12 để đọc lại 12 sau khi đã xác nhận 13. Nếu có nhiều aggregate độc lập, phải giữ mốc theo aggregate hoặc một commit watermark có khả năng so sánh trên phạm vi lớn hơn.

## 6. Luồng đọc có version barrier

~~~mermaid
flowchart TD
    A[GET sau lần ghi được xác nhận] --> B[Lấy minimumRequiredVersion của session]
    B --> C[Tra cache L1 / L2]
    C --> D{Có value đủ mới và còn hiệu lực?}
    D -->|Có| E[Trả cached value]
    D -->|Không| F{Read replica đã đạt mốc version?}
    F -->|Có| G[Đọc replica / nguồn đủ mới]
    F -->|Không hoặc không biết| H[Đọc primary hoặc chờ replica]
    H --> I{Kết quả phản ánh mốc yêu cầu?}
    G --> I
    I -->|Có| J[Trả dữ liệu, cache nếu an toàn]
    I -->|Không / timeout| K[Trả lỗi tạm thời có thể retry, không trả bản cũ]
~~~

**Điểm cốt lõi:** một request có yêu cầu `minVersion=12` **không thể** lấy bản `version=11` từ Redis và trả “thành công” chỉ vì key chưa hết TTL. Cache entry phải mang đủ metadata để so sánh hoặc phải bị bỏ qua ở đường đọc có RYW.

Trong hệ thống chỉ có primary và không có bản sao trên đường đọc, đọc primary sau khi write đã commit có thể là phương án đơn giản nhất. Nhưng nếu tầng ứng dụng vẫn tra cache trước, phải **bypass/validate cache** để bảo đảm request thật sự đọc tới primary khi cần.

### Sơ đồ write–read với token

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant API as API
    participant P as Primary DB
    participant C as Cache
    participant R as Read replica
    U->>API: PUT profile (tên An)
    API->>P: UPDATE + COMMIT
    P-->>API: Version 12 đã commit
    API-->>U: 200 OK + token yêu cầu version 12
    U->>API: GET profile + minVersion 12
    API->>C: GET profile
    C-->>API: Value version 11
    Note over API,C: Version 11 < 12, không được trả
    API->>R: Có snapshot chứa version 12?
    R-->>API: Chưa chắc / chưa theo kịp
    API->>P: SELECT profile
    P-->>API: Value version 12
    API-->>U: 200 OK, tên An, version 12
~~~

Sơ đồ là một phương án minh họa; tùy database, việc biết replica “đã đạt version 12” có thể dựa vào replication position/watermark, không chỉ kiểm tra version của một row. Hãy chọn tín hiệu đủ tin cậy để không tạo ra kết luận giả.

## 7. Phương án A: đọc primary sau khi ghi

Với phạm vi hẹp, cách dễ lý giải nhất là: **sau write thành công, những read cần RYW đi tới primary**, tránh cache/replica cũ.

~~~text
PUT /profile
  -> primary commit thành công
  -> trả ACK có thông tin session đã ghi

GET /profile trong phiên sau đó
  -> bypass entry cũ (nếu không đủ version)
  -> SELECT trên primary
  -> trả snapshot phản ánh write đã commit
~~~

**Ưu điểm:** dễ bảo đảm trên một nguồn dữ liệu có semantics đọc phù hợp; không phải đợi replica. **Nhược điểm:** tăng lưu lượng primary, độ trễ và chi phí; có thể tạo hot spot nếu mọi request của user luôn bypass cache sau ghi.

### Lưu ý về transaction và isolation

Ghi phải **được commit trước khi xác nhận thành công** theo contract. Một request đọc dùng transaction snapshot bắt đầu **trước** commit có thể vẫn thấy bản cũ tùy isolation. Phải tạo read phù hợp với thứ tự write đã hoàn thành, không giả định “mọi SELECT trên primary đều luôn thấy mọi write” trong mọi snapshot.

### Sticky read hay session routing?

Một triển khai tối ưu có thể cho các read liên quan đi primary **trong một cửa sổ sau ghi** hoặc đến khi replica bắt kịp. Nhưng cửa sổ thời gian, ví dụ “3 giây sau write”, là **heuristic**: replication lag có thể dài hơn 3 giây. Muốn RYW được cam kết cứng phải dùng điều kiện phiên bản/watermark hoặc primary fallback đáng tin cậy, không chỉ dựa vào đồng hồ.

## 8. Phương án B: cache có version và fallback đủ mới

Cache value nên mang version để ứng dụng quyết định có dùng được hay không:

~~~json
{
  "kind": "FOUND",
  "sourceVersion": 12,
  "value": {"id":42,"displayName":"An"}
}
~~~

Một ví dụ Java sử dụng Caffeine, với repository giả định trả snapshot từ **primary**:

~~~java
record Versioned<T>(long version, T value) {}

final class ProfileReadService {
    private final Cache<String, Versioned<ProfileDto>> localCache;
    private final ProfileRepository primaryRepository;

    ProfileReadService(
            Cache<String, Versioned<ProfileDto>> localCache,
            ProfileRepository primaryRepository) {
        this.localCache = localCache;
        this.primaryRepository = primaryRepository;
    }

    ProfileDto read(
            String tenantId, long profileId, long minimumVersion) {
        String key = tenantId + ":profile:" + profileId;

        Versioned<ProfileDto> cached = localCache.getIfPresent(key);
        if (cached != null && cached.version() >= minimumVersion) {
            return cached.value();
        }

        // Route này phải thực sự dùng primary đã nhận write commit.
        Versioned<ProfileDto> latest =
            primaryRepository.readCommittedVersion(tenantId, profileId);

        if (latest.version() < minimumVersion) {
            throw new ConsistencyUnavailableException(
                "Cannot satisfy read-your-writes yet");
        }

        // Đơn giản nhất: trả latest; tránh ghi đè một cache version mới hơn.
        return latest.value();
    }
}
~~~

**Giới hạn của đoạn code:** đây là **đường đọc minh họa**, không phải toàn bộ API production. Các kiểu repository/exception do ứng dụng định nghĩa, `minimumVersion` phải được lấy từ state session/token đáng tin cậy, và key phải chứa mọi ngữ cảnh ảnh hưởng kết quả. Ví dụ **không ghi kết quả fallback về cache** để tránh một reader chậm ghi version cũ đè version mới. Nếu muốn cache thêm, cần cơ chế **so sánh version và cập nhật nguyên tử** với store tương ứng.

### Vì sao đọc đúng rồi vẫn có thể làm hỏng cache?

~~~text
Reader A đọc primary version 12 nhưng chưa SET cache.
Writer B commit version 13, SET cache version 13.
Reader A hoàn thành chậm, SET cache version 12.

Kết quả: cache bị ghi lùi thành version 12.
~~~

Chỉ kiểm tra `version>=minVersion` ở request A không đủ bảo đảm cache chung. Cần guard khi ghi (atomic compare-and-set, fencing/generation, hoặc cơ chế chỉ ghi khi không có bản mới hơn), đồng thời xử lý trường hợp key đã bị xóa/TTL hết.

## 9. Phương án C: write-through hoặc cập nhật cache sau commit

Sau khi ghi nguồn, hệ thống có thể **cập nhật cache bằng bản mới**:

~~~text
1. Primary COMMIT profile version 12.
2. Cập nhật Redis key profile:42 = {version:12,...}.
3. Trả ACK.
4. GET kế tiếp hit Redis version 12.
~~~

Phương án này có thể mang lại latency tốt cho hot key, nhưng chỉ **cập nhật cache không tự bảo đảm RYW**:

- Nếu cache update **thất bại**, entry version 11 có thể còn.
- Nếu có Caffeine L1 tại instance khác, nơi đó vẫn có version 11.
- Hai writer cập nhật cache **khác thứ tự commit** có thể ghi lùi phiên bản.
- Một loader đang tải version 11 có thể `SET` sau khi invalidation/update version 12.
- Nếu DTO cache gồm nhiều bảng, kết quả ghi có thể chưa bao gồm mọi thay đổi dẫn xuất.

Do đó, update cache là cách **giảm xác suất đọc cũ và giảm miss**, không thay thế kiểm tra **version barrier** nếu RYW là cam kết phải đáp ứng.

### Invalidate sau commit thì sao?

~~~text
Primary COMMIT version 12
-> DEL Redis profile:42
-> GET miss
-> Loader đọc từ read replica còn version 11
-> Cache lại version 11
~~~

Ngay cả `DEL` đã chạy đúng, lần nạp từ replica chậm có thể điền lại bản cũ. Vì vậy, luồng sau invalidation vẫn cần kiểm soát **nguồn đọc**, version và race với loader.

## 10. Phương án D: chờ read replica bắt kịp mốc ghi

Nhiều hệ thống tách read replica để giảm tải primary. Replica có thể chậm vài mili giây hoặc lâu hơn; một lượt đọc ngay sau write có thể tới trước khi replica áp dụng commit.

Để giữ RYW mà vẫn khai thác replica:

1. Sau commit, nhận một **commit position/watermark** có khả năng xác định bản sao đã áp dụng thay đổi.
2. Khi session đọc, kiểm tra replica mục tiêu đã tiến tới **ít nhất mốc cần thiết** chưa.
3. Nếu replica đủ mới, đọc replica và kiểm tra kết quả theo contract.
4. Nếu chưa, **chờ có giới hạn** hoặc chuyển sang primary; nếu vẫn không đáp ứng, trả lỗi có thể retry **thay vì bản cũ**.

~~~text
write acknowledged at log position LSN=500

Replica A replay position = 497 -> chưa đủ, không dùng cho RYW
Replica B replay position = 503 -> có thể dùng nếu visibility/snapshot
                                 và semantics của hệ DB được bảo đảm
~~~

Ví dụ `LSN=500` là minh họa logic, không phải API áp dụng cho mọi database. PostgreSQL, MySQL và các hệ khác có cách biểu diễn replication position và điều kiện visibility khác nhau. Một replica “đã nhận dữ liệu qua mạng” chưa chắc đã **áp dụng và có thể đọc** commit; phải chọn tín hiệu tương ứng với bảo đảm mong muốn.

### Không dùng đồng hồ làm bằng chứng duy nhất

Quy tắc “sleep 100 ms rồi đọc replica” hoặc “stick to primary 5 giây” có thể phù hợp như tối ưu best-effort dưới độ trễ thường thấy, **nhưng không chứng minh RYW** khi lag kéo dài bất thường. Dùng mốc commit và hành vi fallback có giới hạn rõ ràng nếu yêu cầu là SLA về tính nhất quán.

## 11. Phương án E: session overlay khi không thể đổi pipeline ngay

Trong một số giao diện, hệ thống có thể giữ **giá trị vừa ghi trong session state** và ưu tiên trả nó cho người đã ghi:

~~~text
U cập nhật displayName = "An", write thành công version 12.
Session overlay cho profile 42 = {version:12, displayName:"An"}.

GET profile 42:
  nếu cache/replica còn version 11:
     chỉ với session U, có thể hiển thị overlay version 12
  nếu nguồn đã version >= 12:
     bỏ overlay, dùng bản mới.
~~~

Ưu điểm là trải nghiệm giao diện tốt ngay sau thao tác ghi; giảm việc chờ replication. Nhưng overlay phù hợp **giá trị đầy đủ, có phạm vi và dễ xác minh**, không tự giải quyết mọi query dẫn xuất.

**Cảnh báo:**

- Không dùng overlay chưa được database commit như thể đã ghi thành công.
- Nếu người khác đã ghi version 13, overlay version 12 không được che version 13 mà hệ thống đã biết.
- Không truyền overlay của user A sang user B qua cache dùng chung.
- Khi dữ liệu phụ thuộc nhiều bảng (giá, khuyến mãi, tồn kho), ghép payload chỉ từ giá trị vừa sửa có thể thiếu các thay đổi khác.
- Với màn hình search/count, việc chèn một row vào kết quả cũ có thể sai sort, pagination và membership; cần contract riêng hoặc fallback đọc nguồn đủ mới.
- Overlay phải có TTL/cleanup và session isolation để không tích tụ vô hạn.

Session overlay có thể giúp **read-your-own-result ở UI**, nhưng nếu backend API đã hứa RYW trên mọi read, backend vẫn phải xác minh dữ liệu đủ mới hoặc thực hiện đường đọc phù hợp. Đừng nhầm thao tác “cập nhật optimistic UI” với bằng chứng server-side consistency.

## 12. Cache key, phiên đăng nhập và quyền truy cập

Một session muốn biết “mình đã ghi version nào” cần cơ chế theo dõi **đúng người dùng, đúng đối tượng và đúng tenant**.

Ví dụ:

~~~text
cache:tenant:acme:profile:42                  -> giá trị dùng chung (nếu quyền cho phép)
session:abc:min-version:profile:42            -> mốc RYW của session abc
session:def:min-version:profile:42            -> mốc RYW khác
~~~

**Không nhất thiết tạo một bản sao dữ liệu cache riêng cho mọi user.** Có thể giữ cache giá trị dùng chung kèm version, còn mỗi session chỉ giữ **mốc version tối thiểu**. Cách này tránh nhân bản nhiều payload giống nhau.

Tuy nhiên, các nguyên tắc bảo mật vẫn bắt buộc:

- Kiểm tra quyền đối với đối tượng **trước khi trả dữ liệu**, kể cả khi cache hit.
- Không dùng `profile:42` chung nếu hai tenant có ID 42 với quyền/nguồn khác nhau.
- Không cho client tự nâng/thay `minVersion` để gây tải primary vô hạn hoặc truy cập dữ liệu người khác.
- Nếu token mang phiên bản, nên dùng token opaque hoặc có chữ ký/ràng buộc ngữ cảnh; tránh đặt thông tin bí mật trong payload token đọc được.
- Khi logout hoặc revoke quyền, session overlay/token cũ không được vượt qua kiểm tra quyền mới.

**Cùng người dùng trên nhiều thiết bị** không mặc nhiên có RYW xuyên thiết bị nếu mỗi thiết bị giữ token cục bộ. Muốn bảo đảm theo tài khoản, cần lưu/đồng bộ session watermark theo tài khoản và đối tượng hoặc một mốc toàn cục tương thích.

## 13. Xử lý null, not found và xóa đối tượng

Giả sử người dùng tạo sản phẩm ID 900 và nhận 201 Created. Cache trước đó đã negative-cache:

~~~json
{"kind":"ABSENT","key":"product:900","knownVersion":5}
~~~

Sau khi tạo sản phẩm version 6, GET từ cùng session **không thể tiếp tục trả 404 từ entry ABSENT version 5**. Cần invalidation/ghi lại sentinel hoặc áp dụng version barrier để bỏ qua kết quả phủ định cũ.

Ngược lại, sau khi người dùng **xóa** sản phẩm, RYW phải hiểu rằng lần đọc tiếp theo cần thấy trạng thái **đã xóa**. Nếu một cache còn `FOUND(product)` từ version cũ, trả sản phẩm đó là sai. Cơ chế có thể dùng tombstone:

~~~json
{"kind":"DELETED","version":14}
~~~

**Tombstone** cho biết một thao tác xóa đã xảy ra ở version cụ thể; nó khác “cache key không tồn tại” và khác timeout. Trong DB có version theo từng row, cần thiết kế cách biểu diễn tombstone sau DELETE (hoặc dùng event/commit watermark), vì hàng đã bị xóa không còn có `row.version` để đối chiếu.

Các trạng thái phải tách rõ:

| Trạng thái | Có thể đáp ứng RYW không? |
| --- | --- |
| Cache miss | Chưa biết; phải đọc nguồn hoặc có fallback đủ mới. |
| `FOUND` với version ≥ yêu cầu | Có thể, nếu quyền và phạm vi dữ liệu đúng. |
| `FOUND` với version thấp hơn | **Không**; cần bypass/load đủ mới. |
| `ABSENT` cũ sau thao tác tạo mới | **Không**; là negative cache stale. |
| `DELETED` có version phù hợp sau thao tác xóa | Có thể là kết quả đúng, tùy contract. |
| Timeout/cache error/DB error | Không chứng minh dữ liệu vắng mặt; xử lý lỗi rõ. |

**Không cache exception hay timeout thành `ABSENT`.** Một lần tải thất bại không cung cấp bằng chứng về nội dung dữ liệu mới nhất.

## 14. RYW với danh sách, tìm kiếm và dữ liệu tổng hợp

Đọc một bản ghi có version tương đối đơn giản; đọc một danh sách có `ORDER BY`, `LIMIT` và bộ lọc **khó hơn nhiều**.

Ví dụ người dùng tạo sản phẩm giá 199.000 đồng, category keyboard, sau đó mở:

~~~sql
SELECT id, price
FROM products
WHERE tenant_id = 'acme'
  AND category = 'keyboard'
  AND active = TRUE
ORDER BY price ASC
LIMIT 20 OFFSET 0;
~~~

Kết quả cache cũ có thể **không có sản phẩm mới**. Chỉ kiểm tra version của những row đang nằm trong list không chứng minh query đã thấy INSERT đó. Tương tự:

- Thay giá có thể đổi **thứ tự** và đẩy hàng khác sang trang sau.
- Chuyển category có thể làm bản ghi **rời nhóm cũ và vào nhóm mới**.
- Xóa đối tượng có thể làm **count và pagination** sai.
- Một materialized view hoặc search index có thể cập nhật chậm hơn primary ngay cả khi cache đã bị xóa.

### Watermark của kết quả dẫn xuất

Khi một hệ thống có khả năng xác định index/snapshot đã áp dụng tới một mốc commit `L`, query dẫn xuất có thể mang metadata:

~~~json
{
  "queryKey": "tenant:acme:category:keyboard:page:1",
  "appliedThrough": 510,
  "items": [42, 7, 13]
}
~~~

Nếu write của người dùng đã commit tại `L=512`, kết quả `appliedThrough=510` **chưa đủ** để khẳng định RYW, dù item list trông hợp lý. Cần đợi view/index lên tới ít nhất 512 hoặc query một nguồn có snapshot đủ mới.

**Chú ý:** watermark phải thực sự chứng nhận rằng tất cả thay đổi liên quan đến query đã được áp dụng; số sequence “lớn hơn” nhưng thiếu event trước đó hoặc index xử lý không theo thứ tự **không đủ**. Với nhiều nguồn và phân vùng, có thể cần watermark theo partition hoặc vector vị trí, không phải một con số toàn cục.

## 15. Caffeine: cache local không chia sẻ lịch sử ghi của session khác

Caffeine nhanh vì lưu dữ liệu trong JVM. Nhưng nếu có nhiều instance:

~~~text
Instance A: Caffeine profile:42 version 11
Instance B: Caffeine profile:42 version 11

PUT đi qua A -> DB commit version 12 -> A invalidate profile:42
GET sau đó qua B -> B vẫn có version 11
~~~

Nếu ứng dụng có RYW barrier phiên bản, B thấy `cached.version=11 < minVersion=12` và **bỏ qua entry cũ**. Nếu chỉ dựa vào `invalidate` tại A, RYW có thể bị vi phạm.

### Mẫu Caffeine mang metadata phiên bản

~~~java
Cache<String, Versioned<ProfileDto>> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

// Đường đọc RYW: chỉ trả hit đủ version.
Versioned<ProfileDto> cached = cache.getIfPresent(
    tenantId + ":profile:" + profileId);

if (cached != null && cached.version() >= minimumVersion) {
    return cached.value();
}

// Nếu cache thiếu hoặc version quá cũ, chọn nguồn đáp ứng barrier.
return primaryRepository.readCommittedVersion(
    tenantId, profileId).value();
~~~

Đoạn rút gọn cuối **phải bổ sung kiểm tra version của kết quả primary** trước khi trả như mục 8; giả định kết quả primary đủ mới là một tiền đề của ví dụ này. Trong implementation production, nên gom logic vào service thay vì rải các nhánh đọc khác nhau trên nhiều controller.

`expireAfterWrite` giới hạn thời gian sống của entry từ lần ghi cache; `expireAfterAccess` có thể kéo dài thời gian giữ bản cũ khi đọc liên tục. **Cả hai không bảo đảm RYW**, vì request có thể đến trước expiration. Invalidation đúng sự kiện giảm nguy cơ, còn **version barrier** là cơ chế xác minh tại thời điểm phục vụ read.

## 16. Redis: cache dùng chung vẫn cần kiểm tra version

Redis giúp nhiều instance dùng chung một key, nhưng không mặc nhiên giữ nó đồng bộ nguyên tử với transaction của database:

~~~redis
SET cache:tenant:acme:profile:42 \
  '{"version":11,"value":{"id":42,"displayName":"Anh"}}' EX 300

# Sau khi DB đã commit version 12, một GET có thể vẫn trả version 11.
GET cache:tenant:acme:profile:42
~~~

Trong ví dụ, backslash là cách trình bày nhiều dòng; khi chạy Redis CLI thật có thể đặt toàn bộ `SET` trên một dòng. Một cache hit `version=11` **không được dùng** cho request mang `minVersion=12`.

### Hai thao tác chính sau ghi

**Invalidate:** xóa entry cũ sau commit:

~~~redis
DEL cache:tenant:acme:profile:42
~~~

**Update:** thay bằng entry mới:

~~~redis
SET cache:tenant:acme:profile:42 \
  '{"version":12,"value":{"id":42,"displayName":"An"}}' EX 300
~~~

Hai lệnh diễn đạt hai chiến lược thay thế, không phải bắt buộc chạy cùng nhau. Cả hai có thể thất bại sau khi DB commit; callback hoặc event cũng có thể đến trễ. Với nhiều writer, `SET` version 11 đến muộn có thể ghi đè version 12. Để tránh ghi lùi, cần **compare-and-set nguyên tử theo version** (ví dụ Lua/script Redis với kiểm tra version) hoặc cache key generation/fencing phù hợp.

Không thể dùng `MULTI/EXEC` của Redis để biến **database commit và Redis SET/DEL** thành một giao dịch nguyên tử chung. Khi yêu cầu đồng bộ bền vững, transactional outbox/CDC với retry có thể giúp sự kiện invalidation cuối cùng được thực thi; **vẫn cần đường đọc bảo đảm RYW trước khi sự kiện được xử lý**.

### Redis cache miss sau invalidation chưa đủ

~~~text
PUT commit version 12
-> DEL Redis
-> GET Redis MISS
-> Loader đọc read replica version 11
-> SET Redis version 11
-> GET tiếp theo có thể lại thấy dữ liệu cũ
~~~

Giải pháp nằm ở **chọn nguồn đọc đã đủ mới và điều kiện công bố cache**, không chỉ ở `DEL`.

## 17. Spring Cache: annotation là công cụ, không phải hợp đồng RYW

Spring Cache đơn giản hóa cache-aside bằng `@Cacheable`, `@CachePut`, `@CacheEvict`. Tuy nhiên, các annotation **không tự hiểu “version nhỏ nhất mà người dùng vừa ghi”**.

~~~java
@Service
public class ProfileService {
    private final ProfileRepository repository;

    public ProfileService(ProfileRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "profiles", key = "#p0 + ':' + #p1")
    public ProfileDto read(String tenantId, Long profileId) {
        return repository.readReplica(tenantId, profileId);
    }

    @CacheEvict(cacheNames = "profiles", key = "#p0 + ':' + #p1")
    public void updateDisplayName(
            String tenantId, Long profileId, String name) {
        repository.updateDisplayName(tenantId, profileId, name);
    }
}
~~~

Đây là **anti-pattern nếu coi nó tự bảo đảm RYW**. Sau khi evict, loader vẫn đọc replica có thể trễ. Nếu cache Caffeine cục bộ, instance khác vẫn giữ entry. Khi có transaction ngoài phương thức hoặc proxy interceptor, cache evict còn có thể xảy ra trước khi transaction thực sự commit; cần kiểm tra cấu hình.

### Thiết kế tách service có RYW barrier

Một cấu trúc rõ ràng hơn:

~~~text
ProfileCommandService:
    ghi primary trong transaction
    commit thành công
    trả committedVersion / session token
    phát invalidation sau commit (outbox nếu cần bền vững)

ProfileReadService:
    nhận requiredVersion đã xác thực
    đọc cache entry có version
    nếu entry.version >= requiredVersion: có thể trả
    nếu thấp hơn/miss: đọc primary hoặc replica đã xác nhận watermark
    không phục vụ bản cũ hơn requiredVersion
~~~

Có thể dùng Spring `CacheManager` trực tiếp để đọc metadata version và quyết định fallback thay vì dựa hoàn toàn vào `@Cacheable`. Nếu sử dụng `@Cacheable` cho một đường đọc riêng, phải định nghĩa được cách key/condition/session version ảnh hưởng đến phép cache lookup và tránh cache nhiều bản không được giới hạn.

**Lưu ý:** `@CachePut` luôn gọi phương thức và lưu kết quả theo key, hữu ích khi có DTO mới, nhưng không giải quyết transaction boundary/race. `@CacheEvict` xóa entry theo key, nhưng không chặn replica cũ điền lại. Với proxy Spring mặc định, self-invocation có thể bỏ qua annotation. Khi cần invalidation sau commit, dùng transaction-aware orchestration hoặc `@TransactionalEventListener(AFTER_COMMIT)`; listener nội bộ không là cơ chế giao sự kiện bền vững qua crash.

## 18. Race condition: vì sao một bản sao đủ mới hôm nay có thể bị ghi lùi?

Một trường hợp nguy hiểm là **stale repopulation**:

~~~text
T1  Reader A cache MISS, đọc replica version 11 nhưng chưa ghi cache.
T2  Writer B commit version 12 trên primary.
T3  B invalidate Redis/Caffeine.
T4  Reader A hoàn thành chậm và SET cache version 11.
T5  U vừa ghi version 12 đọc lại qua cache version 11.
~~~

Nếu có version barrier, lượt đọc T5 phải **bỏ qua** entry cũ. Nếu cũng muốn bảo vệ cache chung khỏi bị ghi lùi, cần version/generation hoặc điều phối công bố:

- **Version-aware read:** chỉ trả entry có version đủ cao.
- **Version-aware write:** không thay entry mới bằng entry có version thấp hơn theo phép kiểm tra–ghi nguyên tử.
- **Generation key:** loader ghi vào namespace gắn thế hệ nó đọc trước khi tải; request sau invalidation dùng thế hệ mới.
- **Đọc nguồn đủ mới:** nếu fallback đọc replica trễ, việc điền cache có thể vẫn sai.
- **TTL hữu hạn:** có thể giảm thời gian stale tồn tại, không thay thế barrier của một lần đọc RYW.

Một reader kiểm tra `currentVersion` rồi `SET` bằng hai thao tác riêng vẫn có race ở giữa. Nếu cần tính đúng đắn mạnh, version compare và ghi phải được điều phối nguyên tử trong store phù hợp; với nhiều tầng cache còn phải xét từng L1/L2.

## 19. RYW trong hệ thống nhiều vùng và sự cố mạng

Trong kiến trúc nhiều vùng, request ghi có thể đi tới primary vùng A, còn request đọc kế tiếp của cùng session được load balancer đưa tới vùng B. Vùng B có cache/replica với độ trễ đồng bộ:

~~~text
Region A primary:  version 12 đã commit
Region B replica:  mới áp dụng đến version 11
Session U:         yêu cầu tối thiểu version 12
~~~

Để bảo đảm RYW, vùng B phải **route** đến nơi có dữ liệu đủ mới, **chờ** đồng bộ có giới hạn, hoặc **trả lỗi có thể retry** nếu không thể đáp ứng. Việc cố trả version 11 để giảm latency là **đánh đổi công khai tính nhất quán**, không còn thực hiện cam kết RYW.

### Sự cố khi không thể đáp ứng được

Nếu primary tạm không khả dụng và replica chưa theo kịp, dịch vụ phải có chính sách:

1. Giới hạn deadline chờ để không làm request treo vô hạn.
2. Báo trạng thái tạm thời chưa thể bảo đảm nhất quán (ví dụ lỗi dịch vụ tạm thời theo contract) và cho phép retry.
3. Không che lỗi bằng giá trị null, 404 hoặc kết quả trống nếu nguồn chưa xác nhận.
4. Đo số request không đáp ứng RYW, vùng/replica liên quan và lag.
5. Khi buộc phải hiển thị bản cũ vì UX, **phải ghi rõ đó là chế độ best-effort/stale**, không gắn nhãn RYW thành công.

Chính sách timeout/fallback chịu tác động trực tiếp tới availability và latency. RYW là một **yêu cầu nhất quán có chi phí**, vì thế phải được thỏa thuận theo từng hành trình người dùng và loại dữ liệu.

## 20. Kiểm thử tính đúng đắn bằng trường hợp cạnh tranh thực

### Ma trận kiểm thử

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| PUT commit version 12, GET ngay qua cùng instance | Không trả version 11. |
| PUT qua A, GET qua instance B có Caffeine version 11 | B bỏ qua bản 11 hoặc đọc nguồn đủ mới. |
| Redis giữ version 11 sau commit 12 | Không phục vụ entry 11 cho session có minVersion 12. |
| Redis DEL xong, read replica vẫn version 11 | Không nạp/không trả version 11 cho read yêu cầu RYW. |
| Replica xác nhận áp dụng đến commit 12 | Có thể đọc replica nếu snapshot và query đáp ứng đúng. |
| Session ghi version 12 rồi 13 | Mốc tối thiểu tăng lên 13, không đọc lùi. |
| Người dùng khác commit version 14 | Có thể đọc 14; RYW không bắt giữ nguyên 13. |
| Một reader cũ SET version 11 sau update version 12 | Không trả 11 cho session RYW; bảo vệ cache khỏi write-back cũ nếu cần. |
| Tạo đối tượng sau negative cache `ABSENT` | Không trả 404 cũ cho người vừa tạo. |
| Xóa đối tượng sau khi cached `FOUND` | Không trả object cũ cho người vừa xóa. |
| Query danh sách từ materialized view chậm | Không cam kết đã gồm row mới nếu watermark chưa đạt. |
| Một session chuyển thiết bị | Theo contract: token/version được đồng bộ hoặc giới hạn bảo đảm theo thiết bị. |
| Primary/replica không thể đạt version yêu cầu | Trả lỗi/fallback rõ, không nói bản cũ là hợp lệ. |
| User không có quyền với object | Không bypass authorization vì token version. |

### Tạo tình huống race có kiểm soát

Trong test tích hợp, có thể dùng latch/barrier hoặc proxy giả lập độ trễ để ép thứ tự:

~~~text
1. Seed cache với version 11.
2. Giữ read replica ở version 11.
3. PUT từ session U, commit version 12; chờ ACK.
4. GET ngay qua instance khác còn giữ Caffeine version 11.
5. Kiểm tra response.version >= 12 hoặc nhận lỗi nhất quán có chủ đích.
6. Cho replica bắt kịp 12; GET lại phải thành công.
7. Tạo reader chậm ghi version 11 sau commit 12; xác minh cơ chế chống ghi lùi.
~~~

Để kiểm thử đúng contract, phải xác minh **commit và ACK đã thực sự xảy ra** trước khi bắt đầu read. Một read chạy đồng thời **trước khi write hoàn tất** có thể có semantics khác; không dùng nó để kết luận RYW bị vi phạm nếu contract chỉ áp dụng cho read sau write đã được xác nhận.

## 21. Đo lường vận hành và lựa chọn chiến lược

| Chỉ số | Mục đích |
| --- | --- |
| `ryw_required_reads_total` | Số request có yêu cầu minVersion/watermark. |
| `ryw_cache_rejected_stale_total` | Số cache hit bị bỏ qua vì version thấp. |
| `ryw_primary_fallback_total` | Số request phải quay về primary để đủ mới. |
| `ryw_replica_wait_duration` | p50/p95/p99 thời gian chờ replica bắt kịp. |
| `ryw_unavailable_total` | Số request không thể đáp ứng RYW trong deadline. |
| `cache_hit/miss` và `source_load_total` | Chi phí cache và tải nguồn thay đổi. |
| `replication_lag` hoặc applied watermark | Mức chậm của read replica/index theo semantics hệ dữ liệu. |
| `commit_to_invalidation_lag` | Độ trễ từ commit tới cache thay đổi. |
| `stale_response_incidents` | Số lần thực tế trả bản cũ trái contract. |
| API read/write p50/p95/p99 | Đánh giá tác động latency của barrier/fallback. |
| Cache memory/eviction, invalidation rate | Xác định chi phí của nhiều version, key thế hệ và đợt miss. |

Không dùng raw user ID, token hoặc cache key có cardinality cao làm nhãn metric. Tổng hợp theo service, nhóm API, loại nguồn, vùng và chiến lược fallback; các log có định danh phục vụ điều tra phải được bảo vệ theo chính sách dữ liệu.

### Cân nhắc giữa các phương án

| Phương án | Độ phức tạp | Đổi lại về latency/tải | Điều kiện phù hợp |
| --- | --- | --- | --- |
| **Đọc primary cho read sau write** | Thấp–trung bình | Tăng read QPS/latency trên primary | Ít read cần RYW, phạm vi object rõ, primary chịu tải. |
| **Cache version + minVersion** | Trung bình | Giữ hit nhanh khi entry đủ mới; fallback khi stale | Nguồn có version đáng tin và contract theo key. |
| **Replica watermark + wait/fallback** | Trung bình–cao | Giảm tải primary nhưng có thể phải chờ | Database có commit position/replica state đủ kiểm chứng. |
| **Update cache sau commit** | Trung bình | Giảm miss nhưng phải xử lý stale overwrite và lỗi | Key nóng, DTO mới sẵn có; nên kết hợp barrier khi cần bảo đảm cứng. |
| **Session overlay** | Trung bình | UX phản hồi nhanh, tốn state phiên | Trường hợp read đơn giản, giá trị được xác nhận, phạm vi hạn chế. |
| **Generation/snapshot version cho query** | Cao | Nhiều key hoặc tải lại khi generation đổi | Danh sách/search/materialized view có watermark tin cậy. |

Không chọn giải pháp dựa riêng vào hit rate. Một cache có hit rate 99% nhưng trả phiên bản cũ ngay sau khi người dùng lưu thành công là **không đạt yêu cầu RYW**.

## 22. Bài tập tình huống

### A. Hồ sơ đổi tên nhưng trang vẫn hiện tên cũ

PUT hồ sơ commit version 20 rồi GET ngay qua instance có Caffeine version 19. TTL vẫn còn 10 phút. Có được trả cache hit không? Đề xuất một cách bảo đảm.

**Gợi ý:** không nếu session yêu cầu `minVersion=20`. Kiểm tra version, bỏ qua entry 19 và đọc primary hoặc replica đạt mốc; đồng thời invalidate/update cache sau commit để giảm fallback về sau.

### B. Redis đã xóa cache nhưng người dùng vẫn thấy bản cũ

Sau commit, service gọi `DEL` Redis thành công. GET tiếp theo miss rồi loader đọc read replica đang trễ 2 giây. Vì sao vẫn có thể vi phạm RYW?

**Gợi ý:** cache miss không chứng minh replica đủ mới. Loader cần kiểm tra watermark/version hoặc đọc primary; nếu không, bản cũ có thể bị cache lại.

### C. Version của sản phẩm và version của báo cáo

Người dùng vừa tạo order version 10, nhưng trang tổng hợp doanh thu có trường `version=12`. Có thể kết luận báo cáo chứa order mới không?

**Gợi ý:** không nếu hai version thuộc các miền khác nhau. Cần snapshot/report watermark chứng nhận đã áp dụng commit của order vào kết quả tổng hợp.

### D. Hai người cùng cập nhật

U ghi trạng thái `active=true` ở version 30. Người dùng V ghi `active=false` ở version 31 sau đó. U GET và thấy version 31. RYW có bị vi phạm không?

**Gợi ý:** không; trạng thái 31 mới hơn và có thể thay thế lựa chọn ở 30. RYW không bảo đảm “giá trị cuối cùng của tôi không bao giờ bị ai thay đổi”.

### E. Chờ một số mili giây rồi đọc replica

Hệ thống luôn `sleep(100ms)` sau PUT rồi GET replica. Tại sao đây là best-effort, không phải bảo đảm RYW?

**Gợi ý:** replication lag có thể vượt 100 ms khi tải cao hoặc lỗi mạng. Cần điều kiện đạt commit watermark hoặc fallback primary.

### F. Xóa đối tượng nhưng cache vẫn trả FOUND

Sau DELETE thành công version 40, một cache khác vẫn có `FOUND(version=39)`. Bài toán RYW nên biểu diễn thế nào?

**Gợi ý:** không được trả FOUND cũ; kiểm tra version và đọc nguồn đủ mới hoặc dùng tombstone/deletion watermark tin cậy. Không đồng nhất cache miss với “đã xóa”.

## 23. Checklist trước khi phát hành

- [ ] Contract xác định rõ **sau ACK commit**, phạm vi session, loại read và loại đối tượng phải có RYW.
- [ ] Response ghi cung cấp version/commit position đáng tin cậy hoặc server lưu mốc theo session.
- [ ] Cache entry có metadata để so sánh hoặc có đường bypass đủ tin cậy.
- [ ] Session dùng `max` của các version đã được xác nhận trong cùng miền phiên bản; không bị giảm mốc.
- [ ] Cache key, token và kiểm tra quyền phân tách tenant/người dùng đúng cách.
- [ ] Read replica/index có tín hiệu “đã áp dụng đủ mới”, không chỉ dựa vào thời gian chờ cố định.
- [ ] Có fallback primary/chờ có giới hạn/lỗi có thể retry, **không trả bản cũ thay thế** khi contract yêu cầu RYW.
- [ ] Invalidation/update cache sau commit; chấp nhận rằng event có thể đến trễ hoặc mất nếu không có outbox/CDC.
- [ ] Có cơ chế chống stale repopulation hoặc version-aware read khi loader chậm.
- [ ] Negative cache, null, DELETE và trường hợp bản ghi không tồn tại được xử lý theo version/snapshot.
- [ ] Với query dẫn xuất, có watermark hoặc phạm vi đảm bảo được tuyên bố chính xác.
- [ ] Test qua nhiều instance, replica lag, crash, cache timeout và race concurrent.
- [ ] Đo số read RYW, cache bị từ chối vì stale, primary fallback, replica wait và vi phạm thực tế.
- [ ] Chỉ tối ưu hit rate/TTL/capacity sau khi yêu cầu độ mới và tính đúng đắn đã rõ.

## Tổng kết

**Read-your-writes consistency** yêu cầu: **sau một lần ghi đã được xác nhận, người dùng không đọc lại trạng thái có trước chính lần ghi đó** trong phạm vi session/đối tượng đã cam kết. Cache L1/L2, Redis, read replica và search index đều có thể làm lộ bản cũ dù primary đã commit. TTL, `@CacheEvict`, `@CachePut` và `DEL` giúp giảm stale nhưng **không phải bằng chứng nhất quán**. Các cách thực thi đáng tin cậy gồm **đọc primary khi cần, duy trì minVersion/commit watermark theo session, kiểm tra version ở cache, đợi replica đủ mới hoặc trả lỗi rõ ràng nếu không thể đáp ứng**. Với dữ liệu dẫn xuất phải xét cả snapshot và query membership, không chỉ version của các row hiện có. Thiết kế tốt cần đo **tỷ lệ đáp ứng RYW, số lần fallback, độ trễ, tải nguồn và stale incidents**, qua đó giữ lợi ích của cache mà không đánh đổi trải nghiệm vừa ghi xong đã thấy dữ liệu cũ.
