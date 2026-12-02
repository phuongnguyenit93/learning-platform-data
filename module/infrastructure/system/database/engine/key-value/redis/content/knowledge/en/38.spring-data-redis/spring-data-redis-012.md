# Kiểm tra cấu hình môi trường và lỗi tương thích tuần tự hóa

Một ứng dụng chạy tốt ở local nhưng không đọc được dữ liệu Redis ở môi trường triển khai có thể đang gặp hai nhóm vấn đề khác nhau. Nó có thể kết nối nhầm endpoint, database hoặc namespace. Nó cũng có thể đọc đúng key nhưng không giải mã được byte mà phiên bản ứng dụng khác đã ghi.

Cần xác minh đường đi của dữ liệu trước khi thay serializer, xóa cache hoặc tăng timeout. Bài học xây dựng một quy trình chẩn đoán từ cấu hình có hiệu lực tới kiểu dữ liệu Redis, hợp đồng byte và khả năng tương thích giữa các phiên bản Spring. Mục tiêu là sửa đúng nguyên nhân và giữ được đường phục hồi dữ liệu.

Các ví dụ thuộc tính lấy Spring Boot 3.2 làm mốc; ví dụ Jackson dùng Spring Data Redis 3.2 và Jackson 2. Đây là mốc API cụ thể để giải thích, không phải khẳng định về tên thuộc tính hoặc lớp serializer của mọi dòng phiên bản.

## 1. Lập bản đồ từ request tới byte được đọc

Một lần đọc sản phẩm cần khớp nhiều lớp:

```text
Profile và nguồn cấu hình có hiệu lực
    -> bean template/cache manager thực sự được inject
    -> connection factory và client
    -> endpoint hoặc topology Redis
    -> database và namespace
    -> byte của key
    -> kiểu dữ liệu Redis
    -> byte của value hoặc field
    -> deserializer và schema nghiệp vụ
```

Lỗi ở lớp trước có thể trông giống lỗi lớp sau. Ví dụ, key không tồn tại ở database 0 không chứng minh serializer đã sai; có thể writer đã dùng database 1. Ngược lại, `PING` thành công không chứng minh reader hiểu được value.

Một bản ghi điều tra tối thiểu nên chứa các thông tin không nhạy cảm:

| Nhóm | Thông tin cần biết |
|---|---|
| Bản triển khai | Build ID, dòng Boot/Spring Data/client, thời điểm rollout |
| Môi trường | Profile active, nguồn cấu hình dự kiến, namespace ứng dụng |
| Kết nối | Topology, endpoint phù hợp, port, TLS và database |
| Thành phần dùng dữ liệu | Bean template hoặc cache manager, tên cache nếu có |
| Hợp đồng byte | Serializer key/value/hash field, kiểu DTO, schema version |
| Triệu chứng | Loại thao tác, ngoại lệ gốc, cache miss hay dữ liệu không đọc được |

Không đưa password, token, URI có credential hoặc payload đầy đủ vào bản ghi điều tra mặc định.

## 2. Phân loại triệu chứng trước khi sửa

| Triệu chứng | Hướng kiểm tra đầu tiên |
|---|---|
| Không phân giải được host | DNS và hostname từ môi trường Java |
| Connection refused hoặc connect timeout | Endpoint, port, route và Redis có lắng nghe không |
| TLS handshake lỗi | Cơ chế TLS, trust store, certificate chain và hostname |
| NOAUTH hoặc WRONGPASS | Danh tính và secret có hiệu lực |
| NOPERM | Quyền lệnh và key pattern |
| GET hoàn tất nhưng không có value | Endpoint, database, namespace, TTL và byte key |
| WRONGTYPE | Lệnh đang dùng không khớp kiểu dữ liệu Redis |
| SerializationException hoặc lỗi parse | Writer/reader có cùng hợp đồng byte không |
| ClassCastException sau đọc | Kiểu object thực tế khác kiểu ứng dụng mong đợi |
| Chỉ lỗi khi có pod mới và pod cũ cùng chạy | Hợp đồng dữ liệu giữa phiên bản triển khai |
| Chỉ lỗi với một số key cũ | Lịch sử serializer hoặc schema chưa được chuyển đổi |

Ngoại lệ có thể được Spring và client bọc qua nhiều lớp. Cần đọc nguyên nhân bên trong và thao tác thực tế, không chỉ xử lý mọi lỗi như một `RedisConnectionFailureException` chung.

Không bắt mọi ngoại lệ rồi trả `null` để giữ API không báo lỗi. Cách đó làm cache miss, sai schema, lỗi quyền và mất kết nối trở nên không phân biệt được.

## 3. Xác minh profile và namespace cấu hình

Ví dụ cấu hình Boot tại mốc của bài:

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      host: ${REDIS_HOST}
      port: ${REDIS_PORT:6379}
      username: ${REDIS_USERNAME}
      password: ${REDIS_PASSWORD}
      database: 0
      connect-timeout: 2s
      timeout: 1s
      ssl:
        enabled: true
```

Ví dụ này giả định endpoint yêu cầu TLS và ACL username/password. Một hệ thống không dùng các cơ chế đó cần cấu hình theo hợp đồng thật, không sao chép nguyên mẫu rồi bỏ qua lỗi placeholder hoặc handshake.

Những điểm dễ sai:

- Profile triển khai không được kích hoạt nên `application-prod.yml` không được dùng như dự định.
- Biến môi trường hoặc tham số dòng lệnh ghi đè giá trị trong file.
- Ứng dụng dùng Boot 3.2 nhưng cấu hình theo một ví dụ `spring.redis` của dòng Boot cũ.
- File `.env` tồn tại nhưng công cụ khởi chạy không nạp nó vào môi trường Java.
- Một URI kết nối đang có hiệu lực chứa endpoint khác với các trường host/port được nhìn trong YAML.
- Một bean tự tạo hard-code endpoint và không đọc các thuộc tính chuẩn.

Cần kiểm tra giá trị có hiệu lực theo cách đã lọc bí mật, thay vì chỉ mở file cấu hình trong source rồi kết luận. Nếu dùng Actuator để xem cấu hình, quyền truy cập và cơ chế che giá trị nhạy cảm phải phù hợp; không mở rộng endpoint chẩn đoán chỉ để xem password.

## 4. Host đúng phải được đánh giá từ tiến trình Java

`localhost` bên trong container thường trỏ về container ứng dụng. Nó không tự trỏ tới Redis ở container khác hoặc trên máy phát triển.

Một đường kết nối thành công từ laptop không chứng minh pod có cùng DNS, route và certificate trust. Cần kiểm tra từ môi trường có điều kiện tương đương với ứng dụng.

Với Sentinel, các endpoint dữ liệu do Sentinel trả về phải truy cập được, không chỉ các Sentinel seed. Credential của Sentinel và data node cũng có thể khác nhau.

Với Cluster, seed node chỉ là điểm vào; mọi node mà client được điều hướng tới phải có địa chỉ và chứng chỉ phù hợp. Redis Cluster dùng database 0. Việc một client standalone nhận lỗi `MOVED` không phải một lỗi serializer cần sửa bằng ObjectMapper.

Không thay endpoint nhiều lần theo phỏng đoán rồi dùng cùng key để thử. Hãy ghi rõ topology và danh tính môi trường để tránh vô tình đọc hoặc ghi vào một hệ Redis khác.

## 5. Xác định bean nào thật sự thực hiện thao tác

Một ứng dụng có thể đồng thời có:

```text
StringRedisTemplate
RedisTemplate<String, ProductSnapshot>
RedisCacheManager cho @Cacheable
Redis Repository với mapping riêng
ReactiveRedisTemplate
Một client Lettuce hoặc Jedis tự tạo
```

Chúng không tự dùng cùng serializer và thậm chí có thể không dùng cùng connection factory.

Các câu hỏi cần trả lời:

1. Service lỗi đang inject bean nào? Có qualifier hoặc primary bean không?
2. Có factory hoặc client thủ công làm auto-configuration ngừng tạo bean mặc định không?
3. Cache manager dùng namespace và serialization pair nào?
4. Repository dùng mapping Hash nào, có khác JSON String của template không?
5. Dòng reactive có serialization context riêng không?

Ví dụ, thay `setValueSerializer` của một RedisTemplate không tự sửa serializer của `@Cacheable`. Redis Repository cũng không chỉ dùng value serializer đó để ghi cả entity thành JSON.

Nếu có nhiều Redis độc lập, đặt tên bean, qualifier và quyền sở hữu tài nguyên rõ ràng. Chẩn đoán đúng một factory nhưng request thực tế dùng factory khác sẽ tạo bằng chứng sai.

## 6. Kiểm tra key có đúng là cùng một key không

Một chuỗi Java giống nhau chưa chứng minh byte key giống nhau. String serializer UTF-8 và Java native serializer có thể tạo ra hai byte sequence khác nhau cho cùng chuỗi nhìn trong source.

Ngoài serializer, key còn có thể khác vì:

- Prefix môi trường hoặc tên cache.
- Version namespace.
- Tenant, locale hoặc currency.
- Chữ hoa/chữ thường, khoảng trắng và chuẩn hóa Unicode.
- Delimiter hoặc cách biểu diễn ID.
- Key generator của Spring Cache.

Ví dụ:

```text
catalog:v1:product:815
shop:v1:productById::815
catalog:v2:product:815
```

Đây là ba key khác nhau. Không thấy key thứ nhất không chứng minh một entry được `@Cacheable` ghi dưới key thứ hai bị mất.

Khi cần kiểm tra serializer key, dùng một tên chẩn đoán không chứa dữ liệu nhạy cảm và so byte được serializer tạo ra. Không log byte của mọi key nghiệp vụ để tìm lỗi.

Nếu key cũ được encode bằng Java native serialization, một pattern String thuần có thể không tìm thấy nó theo cách dự đoán. Không vì vậy mà mở một đợt quét không giới hạn toàn bộ production; cần khoanh đúng phạm vi và chọn công cụ kiểm kê có kiểm soát.

## 7. Phân biệt key không tồn tại với value không đọc được

Với một key đã được xác định và được phép kiểm tra:

```redis
TYPE catalog:v1:product:815
PTTL catalog:v1:product:815
```

Nếu là Redis String:

```redis
STRLEN catalog:v1:product:815
GET catalog:v1:product:815
```

Nếu là Redis Hash:

```redis
HGETALL catalog:v1:product:815
```

Các lệnh trên có vai trò khác nhau:

- `TYPE` xác định cấu trúc Redis, không xác định class Java.
- `PTTL` dương là thời hạn còn lại theo mili giây; `-1` là không có TTL, `-2` là key không tồn tại tại lúc kiểm tra.
- `STRLEN` cho biết độ dài byte của String mà không cần hiển thị toàn value.
- `GET` hoặc `HGETALL` xem dữ liệu theo cấu trúc phù hợp, trong phạm vi được phép.

Dữ liệu có thể thay đổi giữa các lệnh, nên một phép kiểm tra tồn tại rồi đọc không tự tạo snapshot nguyên tử. Nếu cần điều tra nhất quán hơn, dùng cơ chế chụp hoặc truy vấn phù hợp với phạm vi vận hành.

Redis String chứa JSON object vẫn là String, không phải Hash. `HGETALL` trên nó trả `WRONGTYPE`; sửa trust store hoặc tăng command timeout không giải quyết được.

### 7.1. Kết quả hiển thị của CLI chưa chắc là byte nguyên gốc

Công cụ dòng lệnh có thể hiển thị dấu nháy và escape để biểu diễn byte. Một chuỗi nhìn có `\"` trên màn hình chưa đủ kết luận dữ liệu đã bị encode JSON hai lần.

Cần kiểm tra chế độ hiển thị, độ dài và byte thực của một payload được phép xem. Chế độ raw hữu ích cho văn bản đã xác định an toàn, nhưng không nên in tùy tiện binary hoặc dữ liệu bí mật ra terminal và log.

## 8. Nhận diện các định dạng thường bị nhầm

| Định dạng đã ghi | Reader mong đợi | Triệu chứng có thể xuất hiện |
|---|---|---|
| UTF-8 văn bản thường | JSON object | Lỗi parse vì không phải JSON mong đợi |
| JSON object | Java native serialization | Header/stream không hợp lệ |
| Java native serialization | JSON | Byte đầu không phải tài liệu JSON |
| JSON object không metadata kiểu | Generic reader trông chờ metadata | Không xác định được type hoặc trả kiểu tổng quát |
| JSON có tên class Java cũ | Reader không còn class tương ứng | Lỗi type ID hoặc class không tìm thấy |
| Một JSON String chứa nội dung JSON | Reader mong một DTO object | Token String khác token object |
| Map/List từ generic reader | Code cast trực tiếp sang DTO | ClassCastException |
| Chuỗi số có dấu nháy JSON | Lệnh INCR của Redis | Giá trị không phải integer hợp lệ |

Một round-trip cùng một serializer chỉ chứng minh writer và reader đó hiểu nhau. Nó không chứng minh khả năng đọc dữ liệu mà writer cũ hoặc dịch vụ ngôn ngữ khác đã tạo.

Java native serialization còn phụ thuộc tương thích class và ranh giới tin cậy. Không thử deserialize mọi payload không rõ nguồn chỉ để đoán kiểu. Nếu cần xử lý dữ liệu cũ, phải biết định dạng, xác minh nguồn và dùng chính sách lớp được phép theo thiết kế bảo mật của ứng dụng.

Tương tự, không bật polymorphic deserialization không giới hạn để làm một ngoại lệ biến mất. Khả năng tạo object runtime từ dữ liệu phải có phạm vi tin cậy rõ ràng.

## 9. Định nghĩa hợp đồng JSON có kiểu cụ thể

Giả sử một DTO được lưu là:

```java
import java.time.Instant;

public record ProductSnapshot(
        int schemaVersion,
        String id,
        String displayName,
        Instant updatedAt) {
}
```

Một tài liệu mẫu:

```json
{
  "schemaVersion": 1,
  "id": "815",
  "displayName": "Compact keyboard",
  "updatedAt": "2026-11-29T10:15:00Z"
}
```

Hợp đồng phải xác định thêm field bắt buộc, ý nghĩa thời gian, phiên bản được chấp nhận và cách xử lý field mới. JSON hợp lệ về cú pháp không tự là một `ProductSnapshot` hợp lệ về nghiệp vụ.

Cấu hình typed serializer ở mốc Spring Data Redis của bài:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JavaTimeModule());
mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

var serializer = new Jackson2JsonRedisSerializer<>(
        mapper, ProductSnapshot.class);
```

Các lớp thuộc Jackson, Jackson Java Time module và Spring Data Redis serializer tương ứng. Dependency cần theo phiên bản được dự án quản lý.

Không cấu hình ngầm rằng một writer dùng ISO-8601 còn reader lại chỉ hiểu timestamp theo một đơn vị khác. Cũng không giả định hai ObjectMapper giống nhau chỉ vì cùng là Jackson; module, naming strategy, date format và type metadata có thể khác.

Generic type `RedisTemplate<String, ProductSnapshot>` không tự tạo serializer trên. Cần gắn nó vào đúng vị trí value serializer và cấu hình key serializer riêng. Nếu dữ liệu nằm trong Hash, phải xác định hash key/hash value serializer hoặc mapping tương ứng.

## 10. Kiểm tra tương thích theo từng chiều thay đổi schema

Các thay đổi sau không có cùng mức rủi ro:

| Thay đổi | Điều cần kiểm tra |
|---|---|
| Thêm một field tùy chọn | Reader cũ xử lý field lạ ra sao |
| Thêm field bắt buộc | Dữ liệu cũ thiếu field được xử lý thế nào |
| Đổi tên field | Reader có alias hoặc migration không |
| String đổi thành object | Reader cũ có còn parse được không |
| Đổi đơn vị tiền hoặc thời gian | Có thay đổi nghĩa dù kiểu JSON giữ nguyên không |
| Đổi package/class trong metadata | Type ID cũ còn được giải mã không |
| Đổi serializer key | Writer mới có tạo một key vật lý khác không |
| Đổi Redis String thành Hash | Mọi lệnh đọc/ghi có cùng đổi cấu trúc không |

Cho phép bỏ qua field JSON chưa biết có thể giúp một số thay đổi bổ sung. Nó không giải quyết field bắt buộc bị thiếu hoặc một field cùng tên đã đổi nghĩa.

Các field số cần được kiểm tra miền giá trị và độ chính xác giữa ngôn ngữ. Giá trị Java `long` không đồng nghĩa mọi reader khác đều giữ được số nguyên đó chính xác trong kiểu số mặc định của mình.

## 11. Ma trận tương thích cho rollout và rollback

Trong rollout cuốn chiếu, có thể có cả writer cũ và writer mới. Dữ liệu trong Redis còn tồn tại sau khi một pod biến mất.

Một ma trận tối thiểu:

| Writer | Reader | Câu hỏi |
|---|---|---|
| Phiên bản cũ | Phiên bản cũ | Baseline hiện tại có đúng không |
| Phiên bản cũ | Phiên bản mới | Reader mới có đọc được dữ liệu đang giữ không |
| Phiên bản mới | Phiên bản cũ | Pod cũ hoặc rollback có đọc được dữ liệu mới không |
| Phiên bản mới | Phiên bản mới | Hợp đồng mới có hoạt động đúng không |

Cần dùng payload mẫu thật của hợp đồng cũ hoặc fixture đã được kiểm soát. Serialize bằng writer mới rồi deserialize ngay bằng reader mới không kiểm tra được hai ô tương thích chéo.

Nếu không hỗ trợ đọc ngược, phải có kế hoạch namespace hoặc cutover tránh hai phiên bản dùng chung dữ liệu không tương thích. Rollback binary mà để nguyên payload mới có thể khiến bản cũ tiếp tục lỗi.

TTL không luôn giải quyết được chuyện này: có key không có TTL, có entry được ghi lại và được kéo dài, hoặc có dữ liệu nghiệp vụ phải giữ lâu hơn thời gian rollout.

## 12. Probe kết nối và probe dữ liệu có mục đích khác nhau

Một `PING` thành công chứng minh một đường lệnh cơ bản đang hoạt động theo quyền hiện tại. Nó không kiểm tra serializer DTO, key prefix, quyền ghi vào namespace nghiệp vụ hoặc sự tương thích với dữ liệu cũ.

Một probe dữ liệu có thể ghi một value chẩn đoán bằng đúng template cần kiểm tra, có key riêng và TTL ngắn, rồi đọc lại bằng đường đó. Ví dụ khái niệm:

```text
key: diag:{probe:<unique-id>}:value
value: một payload mẫu không có thông tin nhạy cảm
TTL: ngắn và được quy định
```

Probe cần nằm trong namespace đã được phép, tránh đụng key thật và có cleanup. Không vì cần chẩn đoán mà ghi đè một key sản phẩm sản xuất.

Một probe tự ghi rồi tự đọc thành công chỉ kiểm tra đường hiện tại. Muốn kiểm tra tương thích, cần thêm đọc payload do writer khác tạo theo hợp đồng đã biết.

Nếu cùng key được đọc qua StringRedisTemplate và typed template, một phía có thể giúp nhìn byte văn bản trong khi phía kia kiểm tra mapping. Không dùng cách đó để tự động chấp nhận mọi định dạng không rõ nguồn trong đường request chính.

## 13. Quy trình xử lý khi phát hiện không tương thích

Trước hết xác định vai trò dữ liệu:

| Vai trò | Hướng phục hồi có thể phù hợp |
|---|---|
| Cache có nguồn sự thật đáng tin cậy | Namespace mới, nạp lại có giới hạn hoặc loại entry lỗi theo phạm vi |
| Dữ liệu tạm có thể tái tạo | Dựng lại theo hợp đồng và vòng đời đã định |
| Dữ liệu công việc chưa hoàn tất | Giữ payload, chuyển đổi có kiểm soát, đối soát kết quả |
| Dữ liệu nghiệp vụ không có bản sao khác | Kế hoạch migration, backup và phục hồi đầy đủ |

Không áp dụng một lệnh xóa toàn Redis chỉ vì một cache đọc lỗi. Cùng instance có thể giữ session, lock, Stream hoặc dữ liệu có vai trò khác.

Một kế hoạch namespace mới có thể là:

```text
catalog:v1:product:815
catalog:v2:product:815
```

Các bước thực hiện:

1. Định nghĩa schema, serializer và TTL của `v2`.
2. Chọn cách dựng dữ liệu mới từ nguồn sự thật hoặc chuyển từ `v1` bằng decoder cũ đã xác định.
3. Triển khai reader/writer theo giai đoạn tương thích đã thiết kế.
4. Giới hạn tốc độ nạp để bảo vệ Redis và nguồn dữ liệu.
5. Theo dõi miss, lỗi decode, độ trễ và chất lượng dữ liệu.
6. Giữ đường rollback phù hợp; chỉ dọn `v1` sau cửa sổ chuyển tiếp và phục hồi.

Dual-read cần được thiết kế cụ thể. Nếu `v2` miss rồi đọc `v1`, reader phải biết chính xác định dạng `v1` và chuyển đổi có validation. Không nối một chuỗi “thử JSON, thử Java native, thử cast” rồi chấp nhận bất kỳ thứ gì giải mã được.

## 14. Giữ đúng TTL và tránh ghi đè dữ liệu mới trong migration

Một thao tác đọc byte cũ rồi ghi lại theo serializer mới có thể vô tình:

- Làm key hết hạn trở thành key không có TTL.
- Đặt lại TTL đầy đủ, kéo dài dữ liệu vốn sắp hết hạn.
- Xóa một key đáng lẽ không có TTL vì xử lý nhầm giá trị âm.
- Ghi dữ liệu cũ đè lên bản mới do một request khác vừa cập nhật.

`PTTL` phải được diễn giải theo ba trạng thái riêng. Thời gian cũng trôi giữa lúc đo TTL và lúc ghi, nên sao chép một con số không tự giữ chính xác mốc hết hạn ban đầu.

Với cache, việc dựng `v2` từ nguồn sự thật và dùng TTL mới có thể là một lựa chọn có chủ đích. Với dữ liệu cần giữ đúng mốc hết hạn, phải có chiến lược bảo toàn hạn và xử lý cạnh tranh thích hợp.

Nếu migrate tại chỗ trong lúc writer còn hoạt động, cần điều kiện phiên bản hoặc so byte cũ trước khi thay. Với Redis Cluster, mọi thao tác nhiều khóa bằng Lua hoặc transaction còn phải tuân theo giới hạn slot.

Migration serializer là một workflow dữ liệu. Không coi việc đổi một bean trong code là bằng chứng byte đã được chuyển đổi an toàn.

## 15. Không dùng fallback để che một triển khai sai

Một cache có thể cho phép đọc nguồn khi Redis gián đoạn. Nhưng nếu mọi lỗi serializer cũng bị biến thành miss mà không metric, một bản triển khai sai có thể làm toàn bộ lưu lượng đổ vào database và tiếp tục ghi định dạng không tương thích.

Chính sách lỗi nên hẹp và có quan sát:

```text
cache miss -> đọc nguồn theo thiết kế
lỗi kết nối tạm thời -> fallback hoặc retry theo ngân sách
lỗi schema/serializer -> ghi nhận loại lỗi, xử lý dữ liệu theo chính sách
lỗi quyền -> sửa cấu hình, không retry nóng
lỗi nghiệp vụ ở nguồn -> truyền đúng lỗi nghiệp vụ
```

Nếu loại một entry lỗi trong cache là hành động được phép, cần giới hạn phạm vi, chống lặp vô hạn và xác minh reader/writer hiện tại đã thống nhất. Xóa rồi nạp lại bằng cùng writer sai chỉ tạo một vòng lỗi mới.

Không tăng timeout để sửa dữ liệu sai định dạng. Không tăng quyền Redis để sửa một `ClassCastException`. Mỗi hướng sửa phải có bằng chứng liên quan tới lớp gây lỗi.

## 16. Theo dõi để phát hiện sai khác giữa môi trường

Các metric hữu ích gồm:

- Lỗi kết nối, xác thực và quyền theo loại thao tác.
- Lỗi serializer theo namespace, schema version đã biết và build ứng dụng.
- Cache hit, miss và fallback, cùng tải nguồn sự thật.
- Kích thước payload và độ trễ encode/decode.
- Lỗi chỉ xuất hiện trong cửa sổ rollout hoặc sau một thay đổi cấu hình.
- Số entry chuyển đổi, thất bại và còn lại trong một đợt migration.

Giữ label có giới hạn. Không đưa từng event ID, key đầy đủ hoặc exception message không kiểm soát vào metric label.

Log nên đủ để nối một lỗi tới build, bean và contract, nhưng không in credential hoặc toàn payload. Có thể dùng schema version, kích thước byte và fingerprint theo chính sách của hệ thống; ngay cả fingerprint cũng cần được đánh giá nếu dữ liệu nguồn có tính nhạy cảm hoặc miền giá trị quá nhỏ.

Theo dõi cả lỗi giải mã bị fallback. API trả thành công không đồng nghĩa cấu hình cache đang đúng.

## 17. Quy trình chẩn đoán ngắn có thể lặp lại

Khi gặp một trường hợp cụ thể:

1. Ghi nhận thao tác, build và ngoại lệ gốc hoặc cache miss quan sát được.
2. Xác minh profile và nguồn cấu hình có hiệu lực, không in bí mật.
3. Xác định đúng bean, connection factory, topology và database.
4. Xác định namespace và byte key, bao gồm prefix cache.
5. Kiểm tra kiểu Redis, TTL và payload trong phạm vi được phép.
6. So định dạng payload với serializer và schema reader đang dùng.
7. Kiểm tra writer nào đã tạo payload và ma trận tương thích giữa các phiên bản.
8. Chọn sửa cấu hình, sửa decoder hoặc migration dựa trên bằng chứng.
9. Readback bằng đúng đường ứng dụng và quan sát lỗi/fallback sau sửa.

Các tình huống nên kiểm chứng trước triển khai gồm profile bị ghi đè, password sai, database sai, key String so với key native serialization, JSON encode hai lần, DTO thiếu field, metadata class cũ, payload của writer trước và giai đoạn pod cũ/mới cùng chạy.

Một kết luận tốt phải chỉ ra được ứng dụng đã tới đâu trong đường dữ liệu, byte nào đang được đọc và hợp đồng nào bị vi phạm. Khi tách rõ cấu hình môi trường khỏi tương thích serializer, việc sửa lỗi Redis trong Spring trở thành một quá trình kiểm chứng có phạm vi thay vì thay đổi cấu hình hoặc xóa dữ liệu theo phỏng đoán.