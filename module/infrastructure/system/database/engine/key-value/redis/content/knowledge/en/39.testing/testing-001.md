# Thiết kế dữ liệu mẫu, tên khóa và dọn dẹp sau kiểm thử

## Mục tiêu và phạm vi

Trong chương **Kiểm thử**, bài này trình bày cách tạo fixture Redis dễ hiểu, cô lập tên khóa và kết thúc test mà không để dữ liệu cũ ảnh hưởng lần chạy sau. Ba việc này liên quan trực tiếp: nếu không biết test sở hữu những key nào, rất khó khởi tạo đúng và dọn đúng phạm vi.

Sau bài học, bạn có thể:

- Chọn dữ liệu mẫu để kiểm tra hành vi thay vì sao chép một database lớn.
- Tạo namespace riêng cho từng lần/test mà vẫn giữ giá trị nghiệp vụ tái hiện được.
- Thiết kế hash tag đúng mục tiêu khi test Redis Cluster.
- Dọn bằng danh sách key hoặc SCAN theo phạm vi sở hữu.
- Xử lý TTL, công việc bất đồng bộ và test chạy song song.
- Viết một fixture Java quản lý dữ liệu và tài nguyên theo lifecycle rõ ràng.

Ví dụ Java dùng Java 17 trở lên, Lettuce và JUnit Jupiter. Ví dụ container dùng API `GenericContainer`/JUnit Jupiter của Testcontainers; cần chọn bộ dependency tương thích với dự án. Bài cung cấp mẫu mã để học và áp dụng, không yêu cầu chạy lệnh dọn dữ liệu trên Redis thật.

## 1. Fixture là trạng thái đầu vào của một hành vi

**Fixture** không chỉ là một tệp JSON. Với Redis, trạng thái đầu vào có thể gồm:

```text
key và kiểu dữ liệu
payload đã serialize
TTL hoặc không có TTL
thành viên Set/Sorted Set và score
Stream entry, group, consumer và pending
khóa đồng bộ, index, marker chống trùng
cấu hình client/topology cần cho phép thử
```

Ví dụ “đọc cache khi có dữ liệu” khác “đọc cache khi key thiếu”, “payload sai schema” hoặc “key đã tồn tại nhưng sai kiểu”. Nếu tất cả test cùng dùng một key `user:1`, kết quả dễ phụ thuộc vào test chạy trước.

Một test độc lập cần mô tả:

```text
Given: trạng thái Redis thuộc quyền test
When: gọi hành vi đang kiểm tra
Then: kiểm tra kết quả và bất biến quan trọng
Finally: dừng nguồn tạo dữ liệu và giải phóng phần thuộc test
```

Không dùng thứ tự chạy các test làm quy trình seed ngầm. Test B không nên cần test A tạo dữ liệu trước, trừ khi chúng được thiết kế rõ là một kịch bản duy nhất có các bước liên tiếp.

## 2. Chọn mức cô lập phù hợp

| Mức cô lập | Lợi ích | Điều vẫn phải quản lý |
|---|---|---|
| Redis/container riêng cho mỗi test | Trạng thái dễ tách hoàn toàn | Chi phí khởi động, lifecycle và tài nguyên CI |
| Một container riêng cho test class/suite | Khởi động ít lần hơn | Namespace riêng giữa test, cleanup và chạy song song |
| Redis kiểm thử dùng chung giữa nhiều worker | Ít hạ tầng hơn | Ownership, ACL, tải cạnh tranh và cleanup rất rõ |
| Một logical database khác trong cùng Redis | Có thể tách một phần keyspace standalone | Vẫn chung server/tài nguyên; không thay thế môi trường riêng |

Redis Cluster chỉ hỗ trợ database 0 theo mô hình thông thường và không dùng SELECT để chia test thành nhiều logical database. Ngay cả standalone, chọn database 15 cũng không chứng minh đó là vùng trống chỉ dành cho test. Xem [SELECT](https://redis.io/docs/latest/commands/select/).

Một prefix không ngăn test làm server khác chậm do script lớn, cấu hình eviction hay thao tác quản trị. Với test tải, failover, persistence, thay CONFIG hoặc script gây áp lực, nên có môi trường riêng đúng mục tiêu thử nghiệm.

### Endpoint phải có nguồn gốc rõ

Test nên lấy host/port từ fixture container hoặc cấu hình test được quản lý. Không mặc định kết nối `localhost:6379` rồi suy rằng đó là Redis tạm của test: có thể một dịch vụ khác đang dùng port đó.

Với Testcontainers, dùng `getHost()` và `getMappedPort(6379)` sau khi container đã khởi động. Port ở host có thể được gán động, khác port trong container. Xem [Testcontainers networking](https://java.testcontainers.org/features/networking/).

Không tự fallback từ container chưa khởi động sang Redis của lập trình viên. Nếu môi trường không đáp ứng được integration test, cần báo đúng lỗi hoặc trạng thái skip theo policy CI của dự án, không chạy nhầm vào một kho dữ liệu khác.

## 3. Tên khóa phải mang phạm vi sở hữu

### 3.1. Một cấu trúc dễ dùng

Có thể thiết kế:

```text
t:<project>:<run-or-test-token>:<domain>:<entity>:<purpose>
```

Ví dụ:

```text
t:redis-learning:7ef031ad2dfb4c17b1593c02cce0ce8e:profile:42:data
t:redis-learning:7ef031ad2dfb4c17b1593c02cce0ce8e:profile:42:lock
t:redis-learning:7ef031ad2dfb4c17b1593c02cce0ce8e:profile:42:index
```

Token duy nhất cô lập test. Phần nghiệp vụ vẫn có ID cố định để dễ đọc và kiểm tra. Đây là hai mục tiêu khác nhau:

- **Tên vật lý duy nhất:** tránh đụng lần chạy/worker khác.
- **Nội dung logic ổn định:** giúp tái hiện lỗi, so sánh expected và hiểu fixture.

Không cần random mọi field chỉ để cô lập test. Một UUID trong namespace thường đã đủ cho mục tiêu tránh va chạm của ví dụ; dữ liệu `user-42`, locale `vi` hoặc score `100` vẫn có thể cố định.

### 3.2. Chọn một bộ ký tự hẹp cho token

Một token hex do fixture tạo giúp đơn giản hóa MATCH và log. Không lấy trực tiếp tên test, branch hay input bất kỳ có chứa `*`, `?`, `[` hoặc dấu gạch chéo ngược vào pattern SCAN.

MATCH dùng glob pattern chứ không phải phép so prefix thuần túy. Nếu bắt buộc đưa ký tự đặc biệt vào prefix, cần escape theo quy tắc Redis và vẫn kiểm tra ownership trên key trả về. Dễ hơn là tạo token từ một alphabet được giới hạn rồi giữ tên test ở metadata/log riêng.

### 3.3. Key builder dùng chung với đường ghi

Ứng dụng được test phải nhận namespace hoặc key strategy từ fixture. Nếu seed dùng prefix nhưng service vẫn ghi `profile:42`, cleanup của fixture không bao phủ dữ liệu service tạo.

Cần xét mọi key phát sinh:

```text
key dữ liệu chính
index theo email/tag
lock hoặc lease
marker idempotency
retry/DLQ hoặc Stream
counter thống kê của luồng thử
```

Đừng coi namespace chỉ là một chuỗi test tự thêm khi seed. Nó là ranh giới được truyền xuyên suốt các thành phần có thể ghi dữ liệu trong test.

### 3.4. Namespace không phải hàng rào phân quyền

Chọn prefix cẩn thận giúp dọn đúng và tránh va chạm, nhưng một client có quyền FLUSHALL vẫn có thể xóa ngoài prefix. Môi trường, credential và ACL phải phù hợp mức cô lập mong muốn. Phần cleanup không nên nhận một endpoint production như một giá trị hợp lệ mặc định.

## 4. Hash tag khi kiểm thử Redis Cluster

Nếu cần nhiều key cùng slot, đặt token/aggregate vào hash tag có chủ đích:

```text
t:redis-learning:<token>:{<token>:cart-42}:items
t:redis-learning:<token>:{<token>:cart-42}:status
```

Hai key cùng tag nằm cùng slot theo quy tắc cluster. Nếu hai aggregate độc lập, dùng tag khác nhau để có thể thử phân bố:

```text
t:redis-learning:<token>:{<token>:cart-43}:items
```

Nếu mọi key của suite đều có tag `{test}`, test có thể vô tình chỉ kiểm tra một slot và che lỗi cross-slot của thiết kế thật. Nếu test script/transaction cùng aggregate, cần giữ cách nhóm slot giống hợp đồng. Xem [Redis Cluster hash tags](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).

Slot được tính trên key byte thật. Nếu ứng dụng dùng serializer key khác UTF-8 String, fixture phải tạo đúng byte hoặc dùng cùng serializer; chuỗi nhìn giống trên Java chưa chắc là key vật lý giống nhau.

Test chạy trên standalone có thể kiểm tra semantics lệnh cơ bản nhưng không chứng minh routing Cluster đúng. Một bộ test có mục tiêu cross-slot cần topology Cluster thật tương ứng.

## 5. Dữ liệu mẫu nhỏ, có chủ đích và đủ biên

### 5.1. Chọn ca kiểm tra theo cấu trúc

| Cấu trúc | Fixture hữu ích | Điều cần kiểm tra |
|---|---|---|
| String | Có key, thiếu key, chuỗi rỗng, Unicode, payload sai version | Phân biệt miss, rỗng và lỗi deserialize |
| Hash | Đủ field, thiếu field bắt buộc, field thêm từ phiên bản mới | Mapper và tương thích schema |
| Set | Tập rỗng theo API, một/nhiều member, member đã có | Membership và idempotency |
| Sorted Set | Score khác nhau, score bằng nhau, cập nhật member | Rank/range theo hợp đồng |
| Stream | Có/không entry, group đã tồn tại, pending chưa ack | Vị trí đọc, giao lại và ownership |
| TTL | Có hạn, không hạn, hết hạn | Policy tồn tại và thời gian |

Đây là danh mục để chọn theo hành vi, không phải yêu cầu mọi test phải seed đủ tất cả cấu trúc.

Redis thường không giữ một collection rỗng sau khi phần tử cuối bị loại theo semantics của loại dữ liệu. Nếu cần thử “không có phần tử”, hãy mô tả kết quả API mong muốn, không tự bịa một key rỗng tồn tại nếu lệnh thực không tạo trạng thái đó.

### 5.2. Không phụ thuộc thứ tự không được bảo đảm

- Với Set, so tập member hoặc membership; không so thứ tự iteration tùy ý.
- Với Hash, so field/value theo tên; không so thứ tự field trả về như một danh sách có thứ tự nghiệp vụ.
- Với Sorted Set, định nghĩa rõ score, range và cách xử lý bằng điểm theo semantics Redis.
- Với Stream dùng ID tự sinh, giữ ID server trả về; không đoán milliseconds hiện tại sẽ tạo một ID cụ thể.

Tham chiếu lệnh: [HGETALL](https://redis.io/docs/latest/commands/hgetall/), [ZRANGE](https://redis.io/docs/latest/commands/zrange/). Dữ liệu có thứ tự đầu ra phải được chọn để phân biệt một kết quả hợp lệ với một test vô tình dựa vào implementation detail.

### 5.3. Seed số lượng tối thiểu làm lộ lỗi

Một test phân trang có thể cần 5–7 phần tử với ranh giới trang, không cần hàng triệu key. Một test tải hoặc độ phức tạp mới cần quy mô đại diện riêng.

Ví dụ cho pagination Sorted Set:

```text
member a score 10
member b score 20
member c score 20
member d score 30
```

Dữ liệu bằng score giúp buộc người viết test xem tie semantics. Nếu nghiệp vụ yêu cầu thứ tự phụ khác Redis, kiểm tra lớp chuyển đổi đó thay vì sửa expected để test tự qua.

### 5.4. Dữ liệu nhạy cảm và dữ liệu lớn

Dùng thông tin tổng hợp. Không sao chép session ID, access token, email thật hoặc payload production chỉ để có fixture “thực tế”. Một fixture nhỏ có tiếng Việt, ký tự nhiều byte, field thiếu và schema version thường kiểm tra format tốt hơn một bản dump không được hiểu rõ.

Giới hạn kích thước payload cũng nên được kiểm tra bằng dữ liệu sinh được từ seed cố định, không bằng một tệp bí mật hay một ảnh cá nhân.

## 6. Tái hiện được: thời gian, random và cấu hình

### 6.1. Giá trị random có seed khác namespace random

Có thể dùng random seed cố định để tạo nhiều payload, đồng thời dùng token mới cho namespace. Khi test lỗi, ghi seed để tái tạo dữ liệu logic.

Ví dụ hồ sơ chạy:

```text
testCase: profile-migration-v1-to-v2
namespace: t:redis-learning:<token>:
payloadSeed: 104729
redisImage: image/tag hoặc digest đã chốt
clientVersion: bộ dependency của lần chạy
```

Không log secrets hoặc toàn bộ payload nhạy cảm. Với key có định danh bí mật, dùng chính sách log phù hợp.

### 6.2. Clock của ứng dụng không thay clock Redis

Nếu logic nghiệp vụ nhận `Clock`, có thể test phép tính thời gian bằng clock cố định. Nhưng TTL của Redis vẫn dựa trên server. Thay clock Java không làm Redis tự hết hạn ngay.

Để test thời hạn:

- Kiểm tra lệnh ghi đã đặt TTL trong khoảng hợp lý.
- Với hành vi hết hạn thật, poll điều kiện có deadline và khoảng poll phù hợp.
- Không đòi TTL chính xác bằng một số tuyệt đối sau nhiều bước network.
- Không dùng một sleep tùy ý dài để che race.

`PTTL` trả thời gian còn lại theo mili giây, `-1` nếu key không có hạn và `-2` nếu key không tồn tại theo semantics lệnh. Xem [PTTL](https://redis.io/docs/latest/commands/pttl/).

### 6.3. TTL dự phòng khác TTL đang kiểm tra

Một TTL 5–10 phút có thể là dây dự phòng cho dữ liệu test nếu JVM chết trước teardown. Nó không thay cleanup sau mỗi test.

Nếu mục tiêu là kiểm tra “key không có TTL”, không đặt TTL dự phòng lên chính key đó rồi tuyên bố đã kiểm tra no-expiration. Có thể dùng container riêng hoặc cơ chế cleanup khác. Không làm thay đổi tính chất đang cần kiểm chứng chỉ để thuận tiện dọn dẹp.

## 7. Cleanup bắt đầu từ việc dừng nguồn ghi

Dòng đời đúng ở mức thiết kế:

```mermaid
flowchart TD
    A[Tạo namespace và fixture] --> B[Chạy hành vi]
    B --> C[Kiểm tra kết quả]
    C --> D[Dừng producer, scheduler và callback của test]
    D --> E[Chờ công việc đang chạy hoặc xác định phần chưa xong]
    E --> F[Xóa đúng key thuộc test]
    F --> G[Đối soát key còn lại]
    G --> H[Đóng subscription, connection và tài nguyên thuộc test]
```

Một async callback vẫn chạy sau teardown có thể tạo lại key vừa xóa. Quét thêm nhiều lần không chữa được việc test chưa dừng nguồn ghi.

Cần quản lý cả thread, executor, scheduled task, Pub/Sub subscription và worker đang blocking. Keyspace đã sạch không chứng minh không còn thread rò rỉ; đóng connection không tự bảo đảm mọi task đã hoàn tất theo hợp đồng.

Nếu test thất bại, cleanup vẫn cần chạy trong `finally` hoặc lifecycle tương ứng. Nếu cleanup cũng lỗi, phải giữ nguyên thông tin lỗi kiểm thử ban đầu và báo lỗi cleanup; không biến một lần dọn thất bại thành PASS.

## 8. Ưu tiên xóa danh sách key đã biết

### 8.1. Ghi nhận ownership trước thao tác tạo

```text
đăng ký key vào ownedKeys
    -> thực hiện lệnh có thể tạo key
    -> chạy test
    -> teardown xóa từng ownedKey
```

Đăng ký trước giúp vẫn có key để dọn nếu ghi đã xảy ra nhưng phản hồi hoặc bước setup sau đó lỗi. Dùng một Set để cùng key được đăng ký nhiều lần vẫn dễ quản lý.

Danh sách trong RAM có giới hạn: không sống qua crash JVM và không tự biết mọi key thư viện sinh ra. Vì vậy cần key strategy đúng, namespace bao phủ các key phát sinh và TTL/container lifecycle làm lớp dự phòng khi phù hợp.

### 8.2. DEL hay UNLINK?

| Lệnh | Ý nghĩa cần chú ý |
|---|---|
| `DEL` | Xóa key và có chi phí xử lý đối tượng theo kiểu/kích thước |
| `UNLINK` | Tách key khỏi keyspace, phần giải phóng bộ nhớ được thực hiện bất đồng bộ theo cơ chế server |

`UNLINK` hữu ích khi dọn object lớn mà muốn giảm thời gian giữ luồng xử lý chính. Nó không phải “đợi một lúc mới làm key biến mất” theo hợp đồng truy cập key; phần thu hồi RAM có thể diễn ra sau. Xem [DEL](https://redis.io/docs/latest/commands/del/) và [UNLINK](https://redis.io/docs/latest/commands/unlink/).

Không assert mức RAM giảm ngay sau UNLINK như bằng chứng cleanup key thành công. Kiểm tra key không còn truy cập được và quan sát tài nguyên theo mục tiêu riêng.

### 8.3. Xóa nhiều key trong Cluster

Một lệnh nhiều key có thể vướng ràng buộc slot hoặc cách client phân phối. Với fixture nhỏ, xóa từng key là cách đơn giản để giữ semantics rõ. Với batch lớn, nhóm theo slot hoặc dùng khả năng cluster-aware phù hợp và kiểm thử riêng.

Không chỉ chuyển `unlink(key)` thành `unlink(allKeys...)` rồi giả định mọi topology có cùng khả năng.

## 9. SCAN theo namespace khi không có danh sách đầy đủ

### 9.1. Thuật toán phải đi hết cursor

Mã giả:

```text
assert prefix có dạng do fixture tạo và kết thúc bằng dấu phân cách
assert nguồn ghi của test đã dừng
cursor = 0

do:
    page = SCAN cursor MATCH (prefix + '*') COUNT 200
    cursor = page.nextCursor

    for key in page.keys:
        assert key thực sự bắt đầu bằng prefix sở hữu
        xóa key theo policy và ràng buộc topology
while cursor != 0

đối soát lại phạm vi khi cần
```

`COUNT` là gợi ý lượng công việc, không phải cam kết mỗi trang có đúng hoặc tối đa 200 key. Một trang có thể rỗng nhưng cursor chưa kết thúc. SCAN có thể trả trùng phần tử; cleanup phải chịu được xóa lại một key không còn tồn tại.

SCAN không tạo snapshot ổn định của toàn database khi dữ liệu thay đổi. Bảo đảm của một vòng quét phụ thuộc việc key tồn tại trong khoảng quét. Xem [SCAN](https://redis.io/docs/latest/commands/scan/).

### 9.2. Pattern hẹp và kiểm tra lại từng key

Prefix `t:redis-learning:<32-hex>:` giúp tạo một MATCH không chứa metacharacter từ input tùy ý. Kiểm tra lại `startsWith(prefix)` là lớp xác minh ownership, không phải thay thế thuật toán escape nếu prefix có glob đặc biệt.

Không tạo pattern `*<test-name>*` rồi xóa mọi key tìm thấy. Nó có thể khớp một key khác chỉ vì có đoạn chữ giống nhau ở giữa.

### 9.3. Quét Cluster cần phạm vi node đúng

Một SCAN trên một node không mặc định là quét mọi primary trong Cluster. Cần API quét cluster-aware hoặc thực hiện trên các node thích hợp theo client/topology.

Đồng thời, tổng chi phí một vòng SCAN vẫn phụ thuộc kích thước keyspace được quét. MATCH hẹp không có nghĩa mọi phiên bản và topology đều nhảy thẳng tới đúng prefix với chi phí không đáng kể.

### 9.4. Cleanup có giới hạn phải báo nếu chưa xong

Có thể đặt deadline hoặc giới hạn số key để ngăn cleanup chạy vô hạn khi có lỗi. Nếu chạm giới hạn mà cursor chưa kết thúc hoặc key vẫn còn, kết quả là cleanup chưa hoàn tất, không được báo sạch.

Trên môi trường chuyên dụng, có thể giữ thông tin container/namespace để điều tra trong thời hạn phù hợp. Không tự giữ mọi container hoặc dữ liệu lỗi vô hạn trên CI; cần policy rõ.

## 10. Vì sao không dùng FLUSHALL hoặc FLUSHDB cho mọi test?

`FLUSHALL` xóa các key trên mọi database của server; `FLUSHDB` xóa key trong database được chọn theo phạm vi lệnh. Chúng không hiểu prefix hoặc ownership của test. Xem [FLUSHALL](https://redis.io/docs/latest/commands/flushall/) và [FLUSHDB](https://redis.io/docs/latest/commands/flushdb/).

Nếu toàn bộ server/database tạm thực sự thuộc duy nhất một fixture và policy cho phép, reset toàn bộ có thể là một lựa chọn. Nhưng trên Redis dùng chung hoặc container chung giữa test song song, nó có thể xóa dữ liệu test khác và tạo lỗi không ổn định.

`KEYS *` rồi xóa cũng không cải thiện ranh giới sở hữu. KEYS có thể thực hiện lượng công việc lớn trên keyspace trong một lệnh; xem [KEYS](https://redis.io/docs/latest/commands/keys/). Chọn SCAN đúng phạm vi hoặc danh sách key đã biết khi cần cleanup theo namespace.

Tên môi trường “test” không đủ để cho phép xóa toàn bộ. Cần biết đúng endpoint, database và chủ sở hữu tại lần chạy thực tế.

## 11. Ví dụ fixture Java với key sở hữu rõ

Ví dụ dưới đây dùng một Redis container chung cho class, nhưng mỗi test có namespace riêng và dọn key đã đăng ký. Image `redis:7.4.2` là mốc cố định minh họa; dự án cần chọn tag/digest đã được phê duyệt cho bộ kiểm thử, không lấy ví dụ này làm khuyến nghị patch vận hành.

Các test dependency cần có JUnit Jupiter, Lettuce và integration Testcontainers/JUnit tương thích. Với dự án đã có BOM của framework, ưu tiên dùng bộ phiên bản được quản lý; artifact Testcontainers có thể thay đổi theo thế hệ thư viện.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.time.Duration;
import java.util.LinkedHashSet;
import java.util.Set;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@Execution(ExecutionMode.SAME_THREAD)
class RedisFixtureTest {
    @Container
    static final GenericContainer<?> REDIS = new GenericContainer<>(
        DockerImageName.parse("redis:7.4.2")
    ).withExposedPorts(6379);

    private final Set<String> ownedKeys = new LinkedHashSet<>();
    private String prefix;
    private RedisClient client;
    private StatefulRedisConnection<String, String> connection;
    private RedisCommands<String, String> commands;

    @BeforeEach
    void setUp() {
        String token = UUID.randomUUID().toString().replace("-", "");
        prefix = "t:redis-learning:" + token + ":";

        RedisURI uri = RedisURI.Builder
            .redis(REDIS.getHost(), REDIS.getMappedPort(6379))
            .withTimeout(Duration.ofSeconds(2))
            .build();
        client = RedisClient.create(uri);
        connection = client.connect();
        commands = connection.sync();
    }

    private String ownKey(String suffix) {
        if (!suffix.matches("[a-z0-9:_-]+")) {
            throw new IllegalArgumentException("Invalid fixture suffix");
        }
        String key = prefix + suffix;
        ownedKeys.add(key); // ghi nhận trước khi có thể tạo dữ liệu
        return key;
    }

    @Test
    void keepsUtf8ValueAndExpirationPolicy() {
        String key = ownKey("profile:42:name");
        commands.set(key, "Nguyễn An", SetArgs.Builder.ex(300));

        assertEquals("Nguyễn An", commands.get(key));
        long ttlMillis = commands.pttl(key);
        assertTrue(ttlMillis > 0 && ttlMillis <= 300_000);
    }

    @Test
    void distinguishesMissingKeyFromEmptyValue() {
        String missing = ownKey("profile:43:name");
        String empty = ownKey("profile:44:name");
        commands.set(empty, "", SetArgs.Builder.ex(300));

        assertNull(commands.get(missing));
        assertEquals("", commands.get(empty));
    }

    @AfterEach
    void tearDown() {
        try {
            if (connection != null) {
                try {
                    if (prefix == null
                            || !prefix.matches("t:redis-learning:[0-9a-f]{32}:")) {
                        throw new IllegalStateException("Invalid cleanup scope");
                    }
                    for (String key : ownedKeys) {
                        if (!key.startsWith(prefix)) {
                            throw new IllegalStateException("Foreign fixture key");
                        }
                        commands.unlink(key);
                    }
                    for (String key : ownedKeys) {
                        assertEquals(0L, commands.exists(key).longValue());
                    }
                } finally {
                    connection.close();
                }
            }
        } finally {
            if (client != null) {
                client.shutdown();
            }
        }
    }
}
```

Các điểm thiết kế:

- Static container được quản lý theo lifecycle class bởi extension trong mô hình ví dụ; namespace vẫn đổi ở mỗi test.
- Test được đánh dấu chạy cùng thread để không dựa vào hỗ trợ parallel của extension; nếu dự án cần parallel phải thiết kế lifecycle và tài nguyên phù hợp.
- Fixture chỉ xóa danh sách key của chính nó, không quét/xóa database toàn cục.
- Các key tạo ra được đặt TTL dự phòng ở test không kiểm tra no-TTL.
- Teardown đóng connection và client cả khi cleanup ném lỗi.
- Không có worker bất đồng bộ trong ví dụ, nên không có nguồn ghi tiếp sau assertion.

Mô hình static/instance container và lưu ý parallel được mô tả tại [Testcontainers JUnit Jupiter](https://java.testcontainers.org/test_framework_integration/junit_5/). Các annotation lifecycle/assertion thuộc [JUnit 5 User Guide](https://docs.junit.org/5.12.2/user-guide/).

Ví dụ này kiểm chứng fixture và một số semantics dữ liệu; nó không kiểm chứng failover, Cluster, serializer object hay logic cache-aside của một service cụ thể. Khi đưa service vào test, phải truyền namespace/key strategy tới chính đường ghi của service.

## 12. Dọn cả trạng thái ngoài key và dữ liệu do framework sinh

### 12.1. Streams và consumer group

Nếu test sở hữu toàn bộ Stream key, xóa đúng key sẽ khác với trường hợp dùng một Stream chung và chỉ sở hữu một group. `XGROUP DESTROY` xóa group theo semantics của lệnh, không đồng nghĩa xóa mọi entry mà test đã thêm. Xem [XGROUP DESTROY](https://redis.io/docs/latest/commands/xgroup-destroy/).

Tốt hơn là tạo Stream riêng theo namespace cho test tích hợp có thể ghi và claim. Khi bắt buộc chia một Stream, cần một hợp đồng ownership cho entry, group, consumer và các worker; không dùng cleanup toàn Stream.

### 12.2. Pub/Sub và blocking worker

Channel Pub/Sub không phải key có thể dọn bằng DEL. Test cần unsubscribe/đóng connection và chờ listener dừng theo lifecycle. Blocking worker cần thời hạn chờ hoặc cơ chế dừng; không chỉ xóa queue rồi để thread chờ vô hạn.

### 12.3. Spring Cache, Session và Repository

Các abstraction có thể sinh prefix, index hoặc key phụ riêng. Fixture phải cấu hình namespace ở đúng thành phần và xem cấu trúc thực tế của phiên bản đang dùng.

Không chỉ đổi key seed trong test rồi giả định `RedisCacheManager` hoặc Spring Session tự dùng prefix đó. Nếu mục tiêu là kiểm tra cleanup của framework, assert hành vi công khai và trạng thái liên quan phù hợp; không tự xóa nửa cấu trúc nội bộ rồi xem đó là trạng thái hợp lệ.

### 12.4. Container tái sử dụng giữ lại trạng thái

Một container được giữ sống có thể còn key, cấu hình và cache script từ lần trước. Namespace mới giúp tránh va chạm dữ liệu nhưng không reset CONFIG, eviction policy hoặc tải nền.

Testcontainers có cơ chế reusable container dạng experimental với điều kiện riêng. Không giả định nó tạo lại môi trường trắng ở mỗi lần test; xem [Reusable Containers](https://java.testcontainers.org/features/reuse/). Test thay đổi trạng thái server toàn cục cần một chiến lược reset hoặc container riêng được kiểm chứng.

## 13. Chạy song song và CI

Các nguồn va chạm không chỉ có hai method trong cùng JVM:

```text
nhiều module cùng CI worker
nhiều JVM fork
nhiều job CI cùng Redis test
lần chạy trước bị kill và còn dữ liệu
developer chạy một test trong lúc suite đang chạy
```

Token theo test/lần chạy làm ranh giới rộng hơn số thứ tự thread. Nếu cả suite dùng một container, tạo ownership phù hợp cho từng test và không đặt cleanup suite thành FLUSHDB trong lúc test con còn hoạt động.

Dọn dữ liệu không được xóa bằng một prefix chung như `t:project:*` khi nhiều job cùng dùng nó. Lớp cha có thể sở hữu container, còn lớp con sở hữu namespace; ranh giới cleanup phải phản ánh đúng phân cấp.

Giới hạn concurrency của test suite cũng là một phần thiết kế. Một môi trường Redis dùng chung quá tải có thể làm TTL/network test thất bại không ổn định dù key đã tách riêng.

## 14. Kiểm chứng chính fixture và cleanup

Một lần test pass không chứng minh cleanup không xóa nhầm. Có thể kiểm tra cơ chế bằng các trường hợp có ý nghĩa:

| Trường hợp | Kỳ vọng |
|---|---|
| Hai namespace cùng tồn tại | Dọn namespace A, dữ liệu B còn nguyên |
| Setup lỗi sau lần ghi đầu | Key đã ghi vẫn nằm trong phạm vi cleanup |
| Key hết TTL trước teardown | Xóa lại không gây báo cáo sai |
| Trang SCAN rỗng, cursor khác 0 | Tiếp tục quét |
| SCAN trả cùng key nhiều lần | Cleanup chịu được xóa lại |
| Writer còn hoạt động | Fixture không tuyên bố đã sạch khi key tiếp tục xuất hiện |
| Cleanup không kết nối được | Báo chưa hoàn tất, giữ thông tin chẩn đoán |
| Key có Unicode hoặc byte đặc biệt | Serializer/manifest khớp key thật, không dựa vào tách chuỗi shell |

Không chuyển danh sách key qua một shell pipeline tách bằng khoảng trắng rồi dùng làm đối số xóa. Key Redis có thể chứa byte/ký tự mà cách tách đó không bảo toàn. Dùng client API xử lý đúng key byte hoặc hợp đồng String của ứng dụng.

### Hồ sơ fixture tối thiểu

```text
Endpoint/topology có nguồn gốc từ đâu?
Test sở hữu server, database, namespace hay từng key?
Token và key builder được truyền tới thành phần nào?
Dữ liệu logic, seed random, clock và schema nào được cố định?
TTL nào là yêu cầu hành vi, TTL nào là dự phòng cleanup?
Ai tạo key phụ, worker, subscription và task nền?
Khi nào dừng writer, khi nào xóa, khi nào đóng client?
Cách đối soát và báo lỗi cleanup chưa hoàn tất?
```

Fixture tốt giúp một lỗi có thể được tái hiện bằng đầu vào rõ ràng. Namespace tốt làm phạm vi sở hữu có thể kiểm tra. Cleanup tốt giải phóng đúng phạm vi đó ngay cả khi hành vi đang kiểm thử thất bại, đồng thời không che một nguồn ghi hoặc một tài nguyên vẫn còn sống.