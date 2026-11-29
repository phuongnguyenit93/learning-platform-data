# Thiết kế phiên bản khóa và chuyển đổi lược đồ dữ liệu trong Redis

## 1. Bài toán: dữ liệu Redis cũng có “schema”

Redis là hệ thống dữ liệu khóa–giá trị hỗ trợ String, Hash, List, Set, Sorted Set và Streams. Dù Redis không yêu cầu định nghĩa bảng như cơ sở dữ liệu quan hệ, ứng dụng vẫn có một **hợp đồng dữ liệu**: key được đặt tên theo quy tắc nào, mang kiểu Redis gì, giá trị có các trường nào, mã hóa ra sao, TTL bao lâu và ai được phép cập nhật.

Ví dụ, phiên bản đầu của dịch vụ hồ sơ người dùng có thể ghi một String chứa JSON:

~~~redis
SET app:prod:profile:{user:42}:v1 '{"fullName":"An","country":"VN","rev":12}' EX 3600
~~~

Phiên bản mới muốn đọc riêng từng trường bằng Hash:

~~~redis
HSET app:prod:profile:{user:42}:v2 display_name "An" country_code "VN" revision "12" schema_version "2"
~~~

Hai key có **kiểu Redis khác nhau**, cấu trúc khác nhau và có thể được các phiên bản ứng dụng khác nhau truy cập cùng lúc. Nếu thay đổi không có kế hoạch, các lỗi thường gặp là:

- Client cũ gọi `GET` trên một Hash và gặp `WRONGTYPE`.
- Client mới không tìm thấy key do tên key đã đổi hoặc dữ liệu chưa được chuyển.
- Bản ghi bị ghi đè bởi dữ liệu cũ trong lúc backfill.
- TTL bị mất, bị kéo dài hoặc dữ liệu đã xóa xuất hiện trở lại.
- Có hai bản sao v1/v2 nhưng chỉ một bản được cập nhật, làm kết quả API không nhất quán.
- Tăng bộ nhớ, lưu lượng replication và độ trễ do giữ đồng thời hai phiên bản.

Bài này hướng dẫn **thiết kế phiên bản khóa và chuyển đổi lược đồ dữ liệu** cho Redis theo cách có thể triển khai dần, kiểm tra được và có đường lui. Các ví dụ gắn với cache, dữ liệu phiên, ứng dụng Java, Redis Cluster và nhu cầu vận hành thực tế.

Sau bài học, bạn có thể phân biệt schema version với revision của bản ghi; chọn chiến lược đặt tên key; lập kế hoạch chuyển đổi không dừng dịch vụ; xử lý đọc/ghi song song, TTL, cạnh tranh và xóa dữ liệu; đồng thời đánh giá khả năng rollback bằng số liệu cụ thể.

## 2. Ba loại phiên bản dễ bị nhầm

| Khái niệm | Ví dụ | Khi nào thay đổi? | Dùng để làm gì? |
|---|---|---|---|
| **Phiên bản cấu trúc key** | `profile:{user:42}:v1` → `...:v2` | Thay quy tắc key, kiểu Redis hoặc cách tổ chức dữ liệu | Cho phép hai cách biểu diễn tồn tại song song |
| **Phiên bản schema của value** | `schema_version=2` hoặc `"schemaVersion":2` | Thay trường, kiểu dữ liệu hoặc cách diễn giải payload | Reader biết cách parse/validate đúng |
| **Revision của thực thể** | `revision=12` → `revision=13` | Dữ liệu nghiệp vụ bị cập nhật | Phát hiện dữ liệu mới/cũ và xử lý cạnh tranh |

**`v2` không tự động có nghĩa dữ liệu mới hơn `v1`.** Một hồ sơ v1 mang revision 20 có thể mới hơn bản v2 mang revision 18 nếu các writer không đồng bộ. Khi quyết định bản ghi nào thắng, phải có quy tắc về **revision hoặc nguồn ghi có thẩm quyền**, không dựa vào hậu tố tên key.

Ví dụ khác: đổi tên field từ `fullName` sang `display_name` nhưng vẫn dùng JSON có thể chỉ cần nâng phiên bản payload. Chuyển từ JSON String sang Redis Hash là thay đổi **cả kiểu dữ liệu Redis**, nên thường an toàn hơn nếu dùng key mới.

## 3. Xác định hợp đồng dữ liệu trước khi đổi key

Một hợp đồng dữ liệu tối thiểu cần nói rõ:

1. **Namespace:** ứng dụng, môi trường, loại thực thể và định danh: `app:prod:profile:{user:42}:v2`.
2. **Redis type:** String, Hash, Sorted Set, Streams...; reader được phép dùng lệnh nào.
3. **Schema:** tên trường, kiểu giá trị, trường bắt buộc/tùy chọn, encoding, default và validation.
4. **Định danh ổn định:** ID của thực thể có được chuẩn hóa hay không; key có thể chứa dữ liệu cá nhân hay không.
5. **TTL và vòng đời:** key không hết hạn, TTL cố định, sliding expiration hay TTL lấy từ nghiệp vụ.
6. **Quy tắc cập nhật/xóa:** ai là writer chính; có revision/tombstone để tránh ghi đè dữ liệu mới hoặc phục hồi dữ liệu đã xóa hay không.
7. **Tương thích:** các phiên bản Java client nào đang chạy, thời gian có thể đồng tồn tại và điều kiện loại bỏ v1.
8. **Chính sách vận hành:** hạn mức kích thước, theo dõi lỗi, rollback, retention và quyền truy cập.

Với cache, **nguồn sự thật** thường là cơ sở dữ liệu hoặc hệ thống nghiệp vụ khác; Redis có thể được xóa và tái tạo khi cần. Với Redis đang đóng vai trò nguồn dữ liệu quan trọng (chẳng hạn hàng đợi hoặc trạng thái nghiệp vụ), chuyển đổi phải tính tới độ bền, thứ tự ghi, khôi phục và khả năng mất sự kiện. Không mặc định mọi key đều có thể xóa rồi tạo lại.

## 4. Chọn cách đánh phiên bản

### 4.1. Đánh phiên bản ngay trong tên key

Một quy ước dễ quản lý:

~~~text
<app>:<env>:<entity>:{<stable-id>}:v<schema-version>

app:prod:profile:{user:42}:v1
app:prod:profile:{user:42}:v2
app:staging:profile:{user:42}:v2
~~~

Ưu điểm:

- v1 và v2 tồn tại song song nên reader/writer có thể chuyển từng bước.
- Không tạo xung đột `WRONGTYPE` khi v1 là String còn v2 là Hash.
- Có thể đếm/quan sát/thu hồi theo nhóm bằng prefix và pattern.
- Có đường lui rõ ràng nếu giữ v1 còn cập nhật trong giai đoạn rollback.

Chi phí:

- Cần thêm RAM để giữ hai bản sao trong quá trình migration.
- Mọi writer, reader và đường invalidation phải biết đúng phiên bản.
- Phải có quy tắc khi chỉ v1 tồn tại, chỉ v2 tồn tại hoặc hai bản mang revision khác nhau.

**Không đặt số phiên bản phần mềm vào key mỗi lần deploy.** Chỉ nâng `v1` → `v2` khi **hợp đồng dữ liệu thay đổi có chủ ý**. Nếu schema giữ nguyên, nhiều bản phát hành Java có thể dùng cùng v2.

### 4.2. Lưu phiên bản trong value

Nếu kiểu Redis không thay đổi và reader có thể diễn giải được nhiều schema, có thể giữ tên key và lưu field metadata:

~~~json
{
  "schemaVersion": 2,
  "revision": 13,
  "displayName": "An",
  "countryCode": "VN"
}
~~~

Cách này hữu ích với payload JSON hoặc protobuf có schema version. Tuy nhiên, reader cũ phải có cơ chế **bỏ qua trường mới hoặc từ chối schema lạ an toàn**. Nếu reader cũ giả định dữ liệu hoàn toàn có định dạng v1, ghi đè v2 lên cùng key có thể làm reader cũ lỗi ngay.

### 4.3. Khi nào nên chọn phương án nào?

| Kiểu thay đổi | Cách cân nhắc | Lý do |
|---|---|---|
| Thêm trường tùy chọn, reader cũ bỏ qua được | Có thể giữ key, nâng schema trong value | Không nhất thiết cần hai không gian key |
| Đổi JSON String thành Redis Hash | Dùng key v2 riêng | Tránh xung đột kiểu và hỗ trợ migration song song |
| Đổi đơn vị tiền từ đồng sang xu, thay nghĩa field | Bắt buộc hợp đồng schema/version rõ ràng | Cùng kiểu Redis nhưng ngữ nghĩa khác; dễ tạo sai số |
| Đổi prefix cho chuẩn tổ chức | Cân nhắc key mới và giai đoạn chuyển tiếp | Client cũ không tự tìm thấy prefix mới |
| Thay đổi serializer từ Java native sang JSON/protobuf | Cân nhắc phiên bản payload hoặc key mới | Reader cũ không giải mã được byte mới |
| Đổi layout Redis Cluster | Thiết kế hash tag, đường di chuyển và kiểm tra slot | Multi-key operation bị ràng buộc bởi hash slot |

## 5. Ví dụ xuyên suốt: từ String JSON v1 sang Hash v2

Giả sử dịch vụ `ProfileService` (Java) dùng Redis làm cache hồ sơ; dữ liệu nguồn có thể tái dựng từ database. Hợp đồng cũ:

~~~text
Key: app:prod:profile:{user:42}:v1
Redis type: String
Value (JSON UTF-8):
{"fullName":"An","country":"VN","rev":12}
TTL: 3.600 giây từ lần cache
~~~

Hợp đồng mới:

~~~text
Key: app:prod:profile:{user:42}:v2
Redis type: Hash
Fields:
  display_name  = "An"
  country_code  = "VN"
  revision      = "12"
  schema_version = "2"
TTL: không được vượt quá hạn còn lại của v1 nếu backfill
~~~

~~~mermaid
flowchart LR
  A["Ứng dụng cũ"] -->|"GET / SET"| V1[("...:v1<br/>String JSON")]
  B["Ứng dụng mới"] -->|"HGET / HSET"| V2[("...:v2<br/>Hash")]
  V1 -->|"chuyển schema + giữ TTL + kiểm revision"| V2
  C["Nguồn sự thật (database)"] -->|"cập nhật có revision"| A
  C -->|"cập nhật có revision"| B
~~~

Điểm thiết kế quan trọng:

- v1 và v2 có cùng phần định danh `{user:42}`, giúp ánh xạ một-một.
- `revision` là số lần cập nhật của hồ sơ, độc lập với `schema_version`.
- Không dựa vào thứ tự field trong Hash: `HGETALL` trả về tập field/value, không phải object Java theo thứ tự xác định.
- Khi đổi tên field, định nghĩa rõ cách chuyển: `fullName` → `display_name`, `country` → `country_code`.
- V2 dùng Hash để đọc riêng field bằng `HGET` hoặc `HMGET`; điều đó chỉ hữu ích khi nhu cầu đọc riêng trường thực sự tồn tại. Hash vẫn có overhead; không mặc định luôn tiết kiệm RAM hơn JSON.

Thử trên Redis dùng cho học tập, với các key riêng:

~~~redis
SET app:lab:profile:{user:42}:v1 '{"fullName":"An","country":"VN","rev":12}' EX 3600
TYPE app:lab:profile:{user:42}:v1
GET app:lab:profile:{user:42}:v1
PTTL app:lab:profile:{user:42}:v1

HSET app:lab:profile:{user:42}:v2 display_name "An" country_code "VN" revision "12" schema_version "2"
TYPE app:lab:profile:{user:42}:v2
HGETALL app:lab:profile:{user:42}:v2
PTTL app:lab:profile:{user:42}:v2
~~~

Ví dụ `HSET` trên **chưa** thiết lập TTL cho v2. Khi chạy lệnh cuối, `PTTL` của v2 trả `-1` nếu Hash còn tồn tại và chưa có thời gian hết hạn. Đây là lỗi migration rất dễ mắc: v1 hết hạn nhưng v2 sống vô hạn. Trong production phải áp dụng TTL theo chính sách, tốt nhất cùng thao tác chuyển đổi nguyên tử.

## 6. Lộ trình chuyển đổi không dừng dịch vụ

Thay đổi schema là một lần **phối hợp giữa code, dữ liệu và vận hành**. Với nhiều instance Java và deploy rolling, ứng dụng cũ và mới có thể chạy đồng thời; không thể giả định tất cả client đổi phiên bản cùng lúc.

### 6.1. Các giai đoạn triển khai

| Giai đoạn | Reader | Writer | Việc cần hoàn thành |
|---|---|---|---|
| 0. Chuẩn bị | v1 | v1 | Thống kê key, TTL, kích thước, dữ liệu lỗi và xây dựng schema v2 |
| 1. Deploy reader tương thích | Có khả năng đọc v1/v2, cấu hình vẫn ưu tiên v1 | v1 | Chưa đổi hành vi; thu thập metrics cho phiên bản mới |
| 2. Đồng bộ ghi | Có thể vẫn đọc v1 | Tất cả writer được nâng cấp để cập nhật cả v1/v2 hoặc cùng đi qua một lớp ghi có thẩm quyền | Loại bỏ writer cũ ghi riêng v1; theo dõi lỗi ghi không đồng bộ |
| 3. Backfill | Đọc theo cấu hình hiện tại | Tiếp tục duy trì nhất quán | Duyệt v1 theo đợt, tạo v2 còn thiếu, bảo toàn TTL/revision |
| 4. Chuyển đọc | Tăng dần lưu lượng đọc v2, có fallback được kiểm soát | Duy trì cơ chế cập nhật đã chọn | So sánh kết quả, đếm fallback, xác nhận dữ liệu mới nhất |
| 5. Kết thúc cửa sổ rollback | v2 | v2 | Chỉ bỏ cập nhật v1 khi chắc chắn không còn reader cần v1 và đã qua thời gian rollback |
| 6. Thu hồi | v2 | v2 | Xóa v1 dần theo TTL hoặc bằng kế hoạch dọn dẹp có kiểm soát |

Cách triển khai thực tế tùy nguồn sự thật và kiến trúc. Nếu toàn bộ dữ liệu cache có thể tải lại từ database, phương án đơn giản hơn có thể là **đọc miss ở v2 rồi xây lại v2 từ database** thay vì backfill từ v1. Tuy nhiên, nếu dữ liệu chỉ tồn tại trong Redis, không được dùng phương án đó mà không có đường bảo toàn dữ liệu.

### 6.2. Khi nào áp dụng dual-read và fallback?

Sau khi chuyển đọc, reader mới có thể:

1. Đọc key v2.
2. Nếu v2 tồn tại và hợp lệ, dùng v2.
3. Nếu v2 chưa có, đọc v1 rồi chuyển thành mô hình mới **trong bộ nhớ ứng dụng**.
4. Tùy chính sách, ghi lại v2 bằng thao tác idempotent có kiểm tra phiên bản.
5. Nếu cả hai không tồn tại, lấy từ nguồn sự thật hoặc trả cache miss.

Trong giai đoạn có writer cũ chưa được nâng cấp, **không thể mặc định v2 luôn mới hơn v1**. Nếu v1 có revision cao hơn v2, reader cần dùng nguồn ghi có thẩm quyền hoặc quy tắc so sánh revision; tốt nhất chưa chuyển đọc v2 khi vẫn còn writer chỉ biết v1.

**Không fallback vô điều kiện đối với dữ liệu đã xóa.** Nếu một bản ghi bị xóa ở v2 nhưng v1 vẫn tồn tại, reader có thể “hồi sinh” dữ liệu cũ. Xử lý xóa phải có chiến lược riêng: xóa cả hai bản trong giai đoạn chuyển tiếp, hoặc dùng tombstone có revision/expiry phù hợp và được reader tôn trọng.

### 6.3. Mô hình đọc tương thích trong Java

Ví dụ giả mã gần với Jedis, tập trung vào quyết định version. `parseV1Json` và `parseV2Fields` đại diện cho parser/validator của ứng dụng (cần tự triển khai theo model thực tế):

~~~java
Profile readProfile(Jedis jedis, String trustedUserId) {
    // trustedUserId đã được validate; không dùng trực tiếp input tùy ý.
    String base = "app:prod:profile:{user:" + trustedUserId + "}";
    String v2Key = base + ":v2";
    String v1Key = base + ":v1";

    // Dữ liệu Profile nhỏ; không dùng HGETALL vô hạn cho Hash rất lớn.
    Map<String, String> v2 = jedis.hgetAll(v2Key);
    if (!v2.isEmpty()) {
        return parseV2Fields(v2);  // Validate schema_version, revision, fields.
    }

    String legacyJson = jedis.get(v1Key);
    if (legacyJson == null) {
        return null;               // Cache miss; có thể tải từ database.
    }
    return parseV1Json(legacyJson);
}
~~~

Đây là **minh họa cho luồng đọc**, chưa xử lý timeout, Redis Cluster, tombstone, schema không hợp lệ hoặc revision lệch. Trong ứng dụng thực tế, reader phải phân biệt: key v2 không tồn tại, v2 có sai kiểu (`WRONGTYPE`), thiếu field bắt buộc, và Redis timeout. Không biến mọi lỗi giải mã thành cache miss một cách im lặng, vì sẽ che giấu dữ liệu lỗi.

Nếu dùng Spring Data Redis, hãy kiểm tra serializer cấu hình cho từng kiểu dữ liệu; nếu dùng Lettuce, hãy kiểm tra codec tương ứng. Không dùng parser JSON v1 để đọc thẳng payload v2 hoặc giả định `GET` áp dụng cho Hash.

## 7. Backfill an toàn: SCAN, idempotency và giới hạn tải

Backfill là quá trình chuyển dần các key v1 đã tồn tại sang v2. Một lần backfill đúng phải có khả năng chạy lại sau khi worker chết hoặc kết nối ngắt, không ghi đè bản cập nhật mới và không khiến Redis nghẽn vì một lệnh quá lớn.

### 7.1. Liệt kê key theo đợt

Không dùng `KEYS app:prod:profile:*:v1` trên keyspace lớn đang phục vụ traffic, vì `KEYS` duyệt toàn bộ keyspace một lần. Dùng `SCAN`:

~~~redis
SCAN 0 MATCH app:prod:profile:*:v1 COUNT 200
~~~

Redis trả một **cursor** và danh sách key của đợt hiện tại. Gọi `SCAN` tiếp với cursor vừa nhận, dừng khi cursor trả về bằng `0`. `COUNT 200` chỉ là gợi ý lượng công việc, **không bảo đảm trả đúng 200 key**.

Cần biết:

- `SCAN` có thể trả key **trùng lặp**; thao tác chuyển phải idempotent.
- Dữ liệu được thêm/xóa khi đang quét không tạo ra snapshot nhất quán; có thể cần nhiều vòng hoặc đối chiếu cuối.
- `SCAN` trên một node Redis Cluster chỉ quét key thuộc node đó; công cụ migration phải duyệt **từng primary node** theo topology.
- Key có thể hết TTL hoặc bị eviction trong lúc chờ chuyển; tình trạng này không nhất thiết là lỗi.
- Tránh quét hàng triệu key vào một mảng ở Java; xử lý streaming/batch và lưu checkpoint cursor khi phù hợp.

Khi số lượng key lớn, nên giới hạn batch, tốc độ và số kết nối đồng thời; chạy vào khung giờ có tải thấp nếu có thể và theo dõi p95/p99 của các ứng dụng đang sử dụng Redis.

### 7.2. Chuyển đổi phải idempotent

Trạng thái có thể gặp khi worker xử lý một key:

| Trạng thái | Hành động hợp lý |
|---|---|
| Chỉ có v1, đúng schema | Tạo v2 kèm revision và TTL theo quy tắc |
| V1 không tồn tại/đã hết hạn | Bỏ qua, không tạo một v2 vĩnh viễn |
| V2 đã tồn tại cùng revision | Bỏ qua an toàn, xác minh nội dung nếu cần |
| V2 đã tồn tại với revision **mới hơn** | Giữ v2, không ghi đè bằng v1 |
| V1 có revision **mới hơn** | Điều tra dòng ghi; đồng bộ bằng nguồn dữ liệu có thẩm quyền |
| Dữ liệu v1 sai schema | Đưa vào danh sách lỗi để xử lý, tránh ghi key v2 lỗi |
| V2 có sai Redis type/schema | Ghi nhận conflict; không xóa/ghi đè tùy tiện |

Không dùng logic kiểu “đọc v1 → `DEL` v2 → ghi v2” trên một hệ thống có writer hoạt động. Khoảng giữa các lệnh cho phép writer khác cập nhật v2, còn backfill có thể xóa phiên bản mới hơn.

### 7.3. Ví dụ Lua chuyển một key khi đích còn trống

Khi v1 là String JSON và v2 là Hash, một script ngắn có thể gom **đọc v1, kiểm tra v2, chuyển field, đặt TTL** vào một thao tác nguyên tử đối với các lệnh Redis khác. Ví dụ sau chỉ xử lý hồ sơ có các field như mẫu, và **không ghi đè v2 đã tồn tại**:

~~~lua
-- KEYS[1] = "app:prod:profile:{user:42}:v1" (String JSON)
-- KEYS[2] = "app:prod:profile:{user:42}:v2" (Hash)
-- Hai key phải cùng hash slot trong Redis Cluster.

local raw = redis.call('GET', KEYS[1])
if not raw then
  return 'SOURCE_MISSING'
end

if redis.call('EXISTS', KEYS[2]) == 1 then
  return 'TARGET_EXISTS'
end

local ttlMs = redis.call('PTTL', KEYS[1])
if ttlMs == -2 or ttlMs == 0 then
  return 'SOURCE_EXPIRED'
end

local ok, doc = pcall(cjson.decode, raw)
if not ok or type(doc) ~= 'table'
   or type(doc.fullName) ~= 'string'
   or type(doc.country) ~= 'string'
   or type(doc.rev) ~= 'number' then
  return 'INVALID_SCHEMA'
end

redis.call('HSET', KEYS[2],
  'display_name', doc.fullName,
  'country_code', doc.country,
  'revision', tostring(doc.rev),
  'schema_version', '2')

-- PTTL = -1 nghĩa là nguồn không có expiration.
-- PTTL > 0 nghĩa là giữ thời gian sống còn lại của nguồn.
if ttlMs > 0 then
  redis.call('PEXPIRE', KEYS[2], ttlMs)
end

return 'MIGRATED'
~~~

Mục đích của ví dụ:

- `EXISTS` bảo vệ v2 đã có sẵn, tránh backfill ghi đè writer mới.
- `PTTL` đọc TTL còn lại theo **mili giây**; `PEXPIRE` áp dụng thời gian sống còn lại cho v2.
- Với v1 không có TTL (`PTTL = -1`), v2 cũng không có TTL. Nếu nghiệp vụ bắt buộc mọi cache phải hết hạn, phải có chính sách riêng cho trường hợp này.
- Dùng `cjson.decode` để chuyển schema xác định, không ghi JSON thô vào Hash và mong Redis tự hiểu.
- Script không xóa v1, giúp hệ thống còn đường đọc cũ trong giai đoạn chuyển tiếp.

**Giới hạn:** script này chỉ phù hợp làm **bước khởi tạo v2 khi chưa tồn tại**, không phải giải pháp đồng bộ mọi cập nhật. Nếu v1 tiếp tục đổi sau khi script tạo v2, cần dual-write hoặc một cơ chế reconciliation có revision. Nếu v2 tồn tại với revision thấp, trạng thái `TARGET_EXISTS` phải được ghi nhận và xử lý, không tự coi là đồng bộ xong. Script cũng cần giới hạn kích thước JSON và chi phí xử lý; script Lua dài có thể giữ luồng thực thi lệnh Redis và tăng độ trễ client khác.

Không truyền key names qua `ARGV` khi script cần truy cập chúng: Redis Cluster dùng danh sách `KEYS` để kiểm soát hash slot. Đây là ví dụ thiết kế; triển khai production cần kiểm thử theo phiên bản Redis, dữ liệu thực và điều kiện lỗi.

## 8. TTL, eviction và vòng đời khi chuyển schema

TTL là phần quan trọng của hợp đồng cache. Cùng một bản ghi nhưng v1 còn 15 phút và v2 sống vô hạn là một khác biệt nghiệp vụ nghiêm trọng.

### 8.1. `PTTL` và các giá trị đặc biệt

| Kết quả `PTTL key` | Ý nghĩa |
|---:|---|
| Số dương | Thời gian còn lại, tính bằng mili giây |
| `-1` | Key tồn tại nhưng không có expiration |
| `-2` | Key không tồn tại (hoặc đã hết hạn) |
| `0` | Key có thể đang ở sát thời điểm hết hạn; không dùng để tạo key mới sống vô hạn |

Nếu tạo một key mới ở thời điểm T, để giữ hạn hết hạn gốc phải sử dụng **TTL còn lại tại thời điểm chuyển** hoặc thời điểm hết hạn tuyệt đối (khi thiết kế hỗ trợ). Không dùng mặc định `EXPIRE v2 3600` khi v1 chỉ còn 120 giây, vì như vậy v2 tiếp tục sống lâu hơn dữ liệu gốc.

### 8.2. Các lệnh ghi có thể thay đổi TTL

- `SET key value` trên key String thường **xóa expiration trước đó**, trừ khi chỉ rõ tùy chọn phù hợp như `KEEPTTL` (với phiên bản Redis hỗ trợ) hoặc đặt lại TTL qua `EX`/`PX`.
- `HSET` bổ sung/sửa field trên một Hash **đang tồn tại** không tự xóa TTL của chính key Hash đó; nhưng **Hash mới tạo** chưa có TTL nếu không đặt `EXPIRE`/`PEXPIRE`.
- `RENAME` chuyển key cùng metadata expiration sang tên khác khi hợp lệ, nhưng **có thể ghi đè key đích** và không chuyển đổi kiểu String thành Hash; vì thế thường không phù hợp với migration schema song song.
- `DEL`/`UNLINK` xóa key; nếu reader còn fallback sang bản cũ, chỉ xóa v2 có thể làm dữ liệu v1 xuất hiện lại.

Trong Redis Cluster, multi-key transaction/script chỉ áp dụng khi key liên quan nằm cùng hash slot. Các thao tác TTL/đọc ghi cho cùng entity nên được thiết kế để không đòi hỏi giao dịch xuyên slot.

### 8.3. Không thể dựa vào TTL như công cụ đồng bộ duy nhất

TTL và eviction là hai cơ chế khác nhau: Redis có thể xóa key do hết hạn hoặc do chính sách bộ nhớ (`maxmemory-policy`). Vì vậy, `v2` có thể mất trong khi `v1` còn, hoặc ngược lại. Reader phải xử lý cache miss và xây lại dữ liệu theo **nguồn sự thật**; không suy rằng key còn tồn tại là bản mới nhất chỉ vì nó có TTL dài hơn.

Với session, token hoặc dữ liệu có hiệu lực bảo mật, phải thiết kế quy tắc hết hạn rõ ràng và tránh việc migration gia hạn thời gian hợp lệ một cách ngoài ý muốn.

## 9. Đồng thời ghi, dữ liệu cũ và vấn đề “hồi sinh” bản ghi

### 9.1. Vì sao dual-write đơn giản dễ tạo lệch?

Giả sử Java cập nhật v1, sau đó v2 bằng hai request riêng:

~~~text
T0: writer A cập nhật v1 revision 13
T1: writer B cập nhật v1/v2 revision 14
T2: writer A cập nhật v2 revision 13
~~~

Kết quả có thể là v1 revision 14 nhưng v2 revision 13: writer A đến sau ở bước cuối dù cập nhật của A **cũ hơn**. Chỉ “ghi cả hai phiên bản” không giải quyết vấn đề thứ tự ghi.

Phương án cần cân nhắc:

1. **Một nguồn ghi có thẩm quyền:** mutation được serialize ở tầng nghiệp vụ hoặc dựa vào database có revision.
2. **Revision tăng đơn điệu cho từng entity:** reader/backfill phát hiện bản cũ và bản mới.
3. **Compare-and-set (CAS):** chỉ chấp nhận ghi khi revision hợp lệ, triển khai bằng `WATCH`/`MULTI`/`EXEC` hoặc script Lua ngắn khi cùng hash slot.
4. **Idempotency và retry:** retry sau timeout phải an toàn; timeout client không đảm bảo request chưa được Redis xử lý.
5. **Reconciliation:** thống kê và xử lý key v1/v2 khác revision sau backfill và trong giai đoạn dual-write.

Nếu writer đã được nâng cấp có thể ghi cả hai key trong **một transaction Redis** và chúng ở cùng hash slot, transaction giúp tránh việc client khác quan sát trạng thái trung gian giữa các lệnh. Tuy nhiên transaction đơn thuần **không bảo vệ trước việc writer cũ hơn ghi sau**; vẫn cần revision/CAS hoặc cơ chế sắp xếp thay đổi có thẩm quyền.

### 9.2. Xóa, invalidation và tombstone

Cache-aside thường xóa cache khi dữ liệu nguồn thay đổi. Trong thời gian còn hỗ trợ v1, phải invalidation **đúng cả hai key**; nếu chỉ xóa v2 thì fallback v1 có thể trả dữ liệu đã quá hạn về mặt nghiệp vụ.

Đối với xóa thực thể, một chiến lược tombstone lưu `deleted=true` cùng revision cao nhất và TTL đủ dài cho cửa sổ chuyển đổi có thể ngăn backfill tạo lại bản ghi đã xóa. Reader phải ưu tiên tombstone hơn nội dung v1. TTL của tombstone phải dài hơn khoảng thời gian các writer/backfill cũ có thể phát lại dữ liệu, theo chính sách dữ liệu của hệ thống.

Khi Redis chỉ là cache và database là nguồn sự thật, phương án đơn giản và an toàn thường là invalidation cả v1/v2 cùng với việc đọc lại database khi miss. Khi Redis chứa dữ liệu không thể tái tạo, cần thiết kế hẳn cơ chế soft delete/đánh dấu revision trong chính nguồn lưu trữ.

## 10. Redis Cluster và hash tag trong tên key

Redis Cluster phân bổ key vào các **hash slot**. Nếu migration cần thao tác nguyên tử trên cả v1 và v2, nên chọn cách đặt tên giúp hai key cùng slot:

~~~text
app:prod:profile:{user:42}:v1
app:prod:profile:{user:42}:v2
                 ^-------^
                 cùng hash tag
~~~

Hai key trên đều có hash tag `user:42`, nên được Redis Cluster ánh xạ vào cùng slot. Với tên key không có hash tag, chỉ đổi hậu tố `:v1` thành `:v2` thường khiến hash slot khác nhau.

Ví dụ có thể dùng:

~~~redis
CLUSTER KEYSLOT app:prod:profile:{user:42}:v1
CLUSTER KEYSLOT app:prod:profile:{user:42}:v2
~~~

Chạy trên Redis Cluster có quyền cần thiết sẽ thấy **cùng số slot**. Trên Redis standalone, lệnh `CLUSTER KEYSLOT` có thể không khả dụng vì cluster mode chưa bật.

Cẩn trọng khi thiết kế hash tag:

- Tag phải nhất quán ở cả hai phiên bản và không chứa ID lấy từ đầu vào thiếu kiểm soát.
- **Không đặt toàn bộ key của mọi user vào một hash tag chung** như `{profile}`, vì dễ dồn tải một slot/node.
- Script/transaction cần truy cập nhiều key của cùng user thì nhóm cùng tag; không cố nhóm những thực thể không có nhu cầu thao tác nguyên tử với nhau.
- Khi dùng `SCAN` trong cluster, kế hoạch backfill phải duyệt từng primary; đừng chỉ chạy một lệnh trên một node và coi như đã quét toàn bộ cụm.

Khi migration có thêm key checkpoint, lock hoặc tombstone cho cùng entity, cân nhắc có cần cùng slot hay không, và document rõ quan hệ giữa các key đó.

## 11. Kiểm soát rollout, quan sát và rollback

Một kế hoạch rollout tốt phải có **điều kiện chuyển giai đoạn**, không chỉ dựa vào việc quá trình backfill đã chạy đến cursor 0.

### 11.1. Chỉ số cần theo dõi

| Nhóm số liệu | Ví dụ chỉ số | Câu hỏi |
|---|---|---|
| Tiến độ | số key v1 đã quét, số v2 tạo, số bỏ qua, số lỗi | Migration có hoàn tất và xử lý được retry không? |
| Tương thích | số lần read fallback v1, tỉ lệ parse lỗi, `WRONGTYPE` | Còn client nào chưa chuyển schema? |
| Nhất quán | v1/v2 lệch revision, số xung đột, số bản ghi bị hồi sinh | Có ghi đè ngược hoặc mất invalidation không? |
| TTL | tỉ lệ key v2 thiếu TTL, chênh lệch expiration, cache miss rate | Có kéo dài tuổi thọ dữ liệu trái phép không? |
| Hiệu năng | Redis p95/p99, timeout, `SLOWLOG`, bytes trên mạng, số key/giây | Backfill có ảnh hưởng traffic đang chạy không? |
| Tài nguyên | `used_memory`, `maxmemory`, evictions, replication lag, AOF/RDB | Giữ hai schema có vượt giới hạn vận hành không? |
| Triển khai | phiên bản reader/writer còn chạy, tỉ lệ traffic v2 | Đã thực sự hết client phụ thuộc v1 chưa? |

Nên có **feature flag** cho luồng đọc v2, read fallback và ghi v1/v2; rollout theo nhóm nhỏ trước khi mở rộng. Metric nên gắn schema version và trạng thái chuyển đổi, nhưng tránh đặt user ID hay dữ liệu cá nhân làm label có cardinality cao.

### 11.2. Rollback chỉ khả thi khi dữ liệu cũ còn cập nhật

Rollback từ reader v2 về v1 không an toàn nếu:

- Đã dừng ghi v1 nhưng vẫn tiếp tục cập nhật v2.
- Đã xóa v1 hàng loạt.
- Schema mới chứa thông tin không thể chuyển ngược về v1.
- Dữ liệu cũ được tái tạo sai TTL hoặc đã bị stale trong quá trình dual-write.

Vì vậy, trước khi dừng ghi v1, phải xác định **cửa sổ rollback**: trong bao lâu cần giữ dữ liệu v1 được đồng bộ, cách khôi phục writer cũ và điều kiện kết thúc. Sau khi kết thúc cửa sổ này, rollback có thể cần **forward fix** hoặc tái dựng từ database thay vì chỉ đổi feature flag.

### 11.3. Thu hồi v1 có kiểm soát

Chỉ dọn v1 khi đã xác minh không còn reader/writer cần v1, đã xử lý xung đột, đủ thời gian giữ dữ liệu theo chính sách và rollback không còn phụ thuộc vào v1.

- Với cache có TTL phù hợp, có thể để key v1 tự hết hạn.
- Với key v1 tồn tại vĩnh viễn, có thể duyệt theo `SCAN` và xóa theo lô nhỏ bằng `UNLINK` khi phù hợp, tránh gây độ trễ lớn do giải phóng key nặng.
- Không chạy `FLUSHDB`, `FLUSHALL` hoặc `KEYS *` để “dọn migration” trên môi trường chung.
- Kiểm tra prefix/môi trường và quyền truy cập trước khi xóa; bảo đảm các key v2 không khớp pattern xóa.

Ví dụ pattern chỉ để quan sát:

~~~redis
SCAN 0 MATCH app:prod:profile:*:v1 COUNT 100
~~~

Kết quả đếm từ `SCAN` cần xử lý key trùng lặp; để khẳng định đã hết v1, cần đối chiếu sau khi các luồng tạo v1 đã dừng, thay vì coi một lượt SCAN là bằng chứng tuyệt đối.

## 12. Rủi ro đặc thù theo loại dữ liệu

| Loại dữ liệu Redis | Điểm cần chú ý khi đổi schema |
|---|---|
| **Cache String / Hash** | TTL, kiểu dữ liệu, serializer, cache stampede khi v2 miss đồng loạt |
| **Session / token** | Thời hạn hiệu lực không được gia hạn; logout/revoke phải tác động đúng cả schema |
| **Sorted Set** | Thành viên/score có ý nghĩa nghiệp vụ; chuyển đổi cần bảo toàn thứ tự và số học; không tự ý đổi đơn vị |
| **Set / List** | Bảo toàn membership hoặc thứ tự; chuyển đổi phần tử từng đợt có thể không có snapshot nhất quán |
| **Streams** | Entry ID, consumer group, pending entry, ack và thứ tự xử lý; tạo stream v2 không tự di chuyển trạng thái consumer group |
| **Counter / rate limit** | Chuyển key không làm mất số đếm hoặc reset cửa sổ giới hạn trái ý muốn; cần atomicity |
| **Replicated / clustered data** | Kiểm tra hash slot, replication lag, failover và hành vi retry |

Ví dụ với Streams, đổi namespace `stream:orders:v1` sang `stream:orders:v2` không tương đương với việc chỉ copy value: producer, consumer group, checkpoint, pending message và logic ack đều phải được thiết kế riêng. Với cache có thể tái dựng, yêu cầu thường nhẹ hơn nhiều.

## 13. Checklist kiểm thử trước khi chuyển traffic

Dùng môi trường thử nghiệm có quy mô dữ liệu và TTL đại diện. Tối thiểu cần kiểm tra:

1. **Tương thích:** reader v1 gặp key v1; reader v2 gặp key v2; reader mới đọc v1 fallback; tất cả case missing/invalid/wrong type.
2. **Chuyển field:** JSON v1 được parse đúng, dữ liệu UTF-8 giữ nguyên, field thiếu/tùy chọn được xử lý theo hợp đồng.
3. **TTL:** key v1 còn TTL ngắn, không có TTL, đã hết hạn, và key v2 tồn tại sẵn; không tạo key bất tử ngoài ý muốn.
4. **Idempotency:** backfill chạy hai lần, key được trả trùng bởi `SCAN` hoặc worker retry sau timeout vẫn không hỏng dữ liệu.
5. **Đồng thời:** writer cập nhật revision trong lúc backfill; v2 mới hơn không bị ghi đè bởi v1 cũ.
6. **Xóa và rollback:** xóa một hồ sơ trước và trong rollout; reader không fallback làm hồi sinh dữ liệu; rollback vẫn đọc phiên bản chính xác trong cửa sổ cho phép.
7. **Redis Cluster:** v1/v2 có cùng slot nếu cần transaction/script; script không truy cập key ngoài danh sách `KEYS`.
8. **Giới hạn tải:** số key/giây, kích thước batch, tác động lên p95/p99, bộ nhớ và replication được kiểm soát.
9. **Tính quan sát:** lỗi schema, conflict, v2 miss, fallback và số key v1 tồn đọng đều có số liệu và cảnh báo phù hợp.

Không cần dùng dữ liệu production chứa thông tin cá nhân để thử; có thể sinh dữ liệu ẩn danh nhưng giữ phân bố kích thước, TTL và kiểu lỗi tương tự.

## 14. Bài tập thực hành

### Bài 1 — Thiết kế hợp đồng v1/v2

Một API lưu danh sách sản phẩm được yêu thích bằng String JSON `favorites:{userId}:v1`. Phiên bản mới dùng Set để thêm/xóa phần tử nhanh hơn.

Hãy đề xuất tên key v2, lựa chọn prefix/hash tag, kiểu Redis, quy tắc ID, TTL, chính sách xóa và cách kiểm tra số phần tử. Giải thích vì sao không thể dùng `SADD` trực tiếp trên key v1 hiện là String.

### Bài 2 — Viết ma trận rollout

Với hệ thống có ba phiên bản ứng dụng Java chạy đồng thời và một Redis Cluster, lập ma trận ứng dụng nào có thể đọc/ghi v1 và v2 theo từng giai đoạn. Xác định thời điểm được phép bắt đầu backfill, chuyển đọc v2 và dừng dual-write.

**Yêu cầu:** không để một writer chỉ ghi v1 tồn tại sau thời điểm coi v2 là nguồn cache chính, trừ khi đã thiết kế cơ chế đồng bộ có revision phù hợp.

### Bài 3 — Điều tra một migration sai TTL

Cho hai key của cùng một người dùng:

~~~text
PTTL app:lab:profile:{user:42}:v1  -> 120000
PTTL app:lab:profile:{user:42}:v2  -> -1
~~~

Giả sử cả hai key đều đang tồn tại. Hãy giải thích nguy cơ và đề xuất cách sửa dữ liệu v2 an toàn theo chính sách hết hạn của v1, kể cả tình huống v1 có thể hết hạn trong lúc xử lý.

### Bài 4 — Xử lý ghi đè ngược

Đang tồn tại:

~~~text
v1: revision=23
v2: revision=21
~~~

Backfill trả `TARGET_EXISTS` vì v2 đã có. Hãy phân tích vì sao không thể coi migration thành công. Đề xuất cách xác minh nguồn dữ liệu nào mới nhất, cách đồng bộ revision 23 và biện pháp ngăn writer revision 21 ghi đè sau này.

### Bài 5 — Lập kế hoạch dọn key

Có 5 triệu key v1, trong đó 95% có TTL dưới một ngày; vẫn còn một lượng nhỏ không có TTL. Hãy đề xuất chỉ số theo dõi, khoảng chờ trước khi dọn, batch `SCAN`/`UNLINK` có rate limit, phương án xác nhận không còn reader v1 và cách xử lý lỗi phát sinh.

## 15. Câu hỏi tự kiểm tra

1. Vì sao revision 13 của key v1 có thể mới hơn revision 12 của key v2?
2. Khi đổi từ String JSON sang Hash, vì sao dùng cùng tên key có thể làm phát sinh `WRONGTYPE`?
3. `PTTL = -1` khác `PTTL = -2` như thế nào? Khi nào migration có thể vô tình làm tăng TTL?
4. `SCAN` có thể trả key trùng lặp không? Redis Cluster có cần quét nhiều primary node không?
5. Vì sao `EXISTS(v2)` là điều kiện hữu ích cho backfill, nhưng chưa đủ để bảo đảm hai phiên bản đồng bộ?
6. Tại sao transaction Redis giúp nhóm nhiều ghi, nhưng vẫn cần revision/CAS khi nhiều writer cạnh tranh?
7. Chỉ xóa v2 có thể tạo ra lỗi gì nếu reader mới còn fallback sang v1?
8. Điều kiện nào phải đúng trước khi dừng cập nhật v1 và xóa các key v1 còn lại?

**Ghi nhớ:** Thiết kế phiên bản khóa là quản lý **hợp đồng dữ liệu theo thời gian**, không chỉ thêm hậu tố `:v2`. Một migration đáng tin cậy cần đọc tương thích, ghi có quy tắc revision, backfill idempotent, TTL chính xác, cách xử lý xóa/rollback và đo lường đủ rõ để biết khi nào được phép loại bỏ phiên bản cũ.
