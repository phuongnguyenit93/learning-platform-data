# Thiết kế hồ sơ người dùng với Hash và phiên bản dữ liệu

## Mục tiêu bài tập

Trong chương **Bài tập tổng hợp**, bạn sẽ thiết kế một hồ sơ người dùng bằng Redis Hash, rồi bổ sung giao thức cập nhật để hai client không âm thầm ghi đè thay đổi của nhau.

Kết quả cần có là một mô hình dữ liệu và một đường ghi có thể giải thích được:

- Hồ sơ nào thuộc tenant và người dùng nào?
- Client đang hiểu schema nào và đang sửa revision nào?
- Khi hồ sơ bị xóa rồi tạo lại, request cũ có được phép cập nhật không?
- Hai request cùng sửa một revision sẽ nhận kết quả gì?
- Dữ liệu lỗi kiểu, thiếu metadata hoặc không tương thích được xử lý ra sao?

Bài dùng Redis Open Source 7.2 làm mốc và Java 17 với Spring Data Redis 3.5 cho phần tích hợp. Toàn bộ tên, email và timestamp trong ví dụ là dữ liệu giả của lab. Dùng instance/namespace thử nghiệm riêng, với hai phiên redis-cli để quan sát cạnh tranh.

Bài tập coi Hash là trạng thái hồ sơ hiện tại của lab. Nếu trong hệ thống thật Redis chỉ là cache của database khác, version nguồn chuẩn và quy trình đồng bộ phải được thiết kế thêm; không tự coi revision trong cache là transaction xuyên hai hệ thống.

## 1. Đề bài và các bất biến

Mỗi hồ sơ gồm tenant, user ID, tên hiển thị và email. Hệ thống hỗ trợ:

1. Tạo mới khi key chưa tồn tại.
2. Đọc hồ sơ cùng metadata phiên bản.
3. Thay tên hiển thị và email nếu client đang giữ đúng phiên bản.
4. Trả conflict rõ ràng nếu một writer khác đã cập nhật.
5. Từ chối request thuộc vòng đời hồ sơ cũ hoặc schema không hỗ trợ.

Các bất biến của bản thiết kế tham khảo:

| Bất biến | Ý nghĩa |
|---|---|
| Một key cho một hồ sơ | Không chia name/email/revision ra các key độc lập |
| Identity bất biến | tenant_id và user_id không bị patch thay đổi |
| Schema được khai báo | schema_version mô tả cấu trúc/ý nghĩa field |
| Revision tăng | Mỗi patch được chấp nhận tăng revision đúng một lần |
| Generation không đổi trong một vòng đời | Xóa rồi tạo lại phải có generation mới |
| Check và write nguyên tử | Không tách đọc revision rồi ghi thành hai bước không bảo vệ |
| Không tự tạo khi patch thiếu key | PATCH trên hồ sơ đã mất trả NOT_FOUND |
| Không TTL trong mô hình lab này | Key còn tồn tại cho tới thao tác lifecycle có chủ đích |
| Không che lỗi dữ liệu | Sai kiểu hoặc thiếu metadata không biến thành hồ sơ rỗng |

Mỗi patch được chấp nhận đều tăng revision, kể cả tên/email mới giống nội dung cũ. Đây là policy của bài; nếu chọn no-op không tăng, bạn phải định nghĩa và kiểm tra nhất quán.

## 2. Ba loại phiên bản giải quyết ba vấn đề khác nhau

### 2.1. schema_version: hợp đồng biểu diễn

Ví dụ:

```text
schema_version = 1
```

Nó cho reader biết tên field, định dạng số, quy tắc bắt buộc và ý nghĩa dữ liệu. Đổi từ name sang hai field first_name/last_name hoặc đổi đơn vị một field có thể cần schema mới.

Không tăng schema_version mỗi lần người dùng sửa tên. Schema là hợp đồng, không phải bộ đếm cập nhật.

### 2.2. revision: phiên bản cập nhật trong một vòng đời

```text
revision = 1 -> 2 -> 3
```

Client đọc revision 5 gửi kèm expectedRevision=5 khi sửa. Nếu server đã ở revision 6, request phải bị từ chối hoặc đi qua một quy trình merge rõ ràng.

Chỉ lưu một field revision không tự bảo vệ dữ liệu. Tất cả writer phải dùng giao thức kiểm tra revision cùng với thay đổi trong một thao tác được bảo vệ.

### 2.3. generation: phân biệt xóa rồi tạo lại

Giả sử hồ sơ revision 1 bị xóa, sau đó một hồ sơ mới cùng ID được tạo với revision 1. Request cũ giữ expectedRevision=1 có thể vô tình khớp.

Generation là token vòng đời, ví dụ UUID sinh khi tạo mới:

```text
generation = g-20261129-a
```

Token trên chỉ để ví dụ dễ gõ; ứng dụng thật cần token mới khó trùng cho mỗi lần tạo lại. Điều kiện cập nhật là cùng generation **và** cùng revision.

Generation không phải audit log và không tự giải quyết rollback từ backup có cả generation/revision cũ. Phục hồi dataset cần quy trình riêng để tránh nhận request cũ sau khi quay về trạng thái quá khứ.

## 3. Thiết kế key và Hash

### 3.1. Key có tenant và identity rõ ràng

```text
lab:profile:{tenant-a:42}:data
```

Phần trong ngoặc nhọn là hash tag nếu dùng Redis Cluster. Nó cho phép các key liên quan cùng một hồ sơ được đặt cùng slot khi cần mở rộng; bài hiện tại chỉ thao tác một key.

Không dùng cùng một tag cố định cho mọi người dùng, vì có thể dồn toàn bộ dữ liệu vào một slot. Tenant/user ID của bài chỉ chứa chữ ASCII, số, dấu gạch ngang hoặc gạch dưới để tránh nhập dấu phân cách tùy ý. Xem [Redis Cluster hash tags](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).

### 3.2. Hợp đồng field phiên bản 1

| Field | Biểu diễn | Quy tắc |
|---|---|---|
| tenant_id | Text UTF-8 | Khớp tenant của key; bất biến |
| user_id | Text UTF-8 | Khớp user ID của key; bất biến |
| generation | Token text | Bất biến trong vòng đời |
| schema_version | Text số nguyên | Bằng 1 trong giao thức hiện tại |
| revision | Text thập phân chuẩn | Từ 1 tới 9223372036854775807 |
| display_name | Text UTF-8 | Không rỗng, tối đa 200 byte trong lab |
| email | Text UTF-8 | Không rỗng, tối đa 320 byte trong lab |
| created_at_ms | Unix milliseconds dạng text | Bất biến; số dương hợp lệ |
| updated_at_ms | Unix milliseconds dạng text | Metadata của patch gần nhất |

Không dùng timestamp làm revision. Đồng hồ client có thể lệch hoặc lùi; revision mới quyết định thứ tự chấp nhận cập nhật. Timestamp trong bài là metadata thông tin, không được dùng để phân xử writer.

Giới hạn byte không đồng nghĩa số ký tự Unicode. Kiểm tra định dạng email, chuẩn hóa và quy tắc nghiệp vụ thực tế nằm ở tầng ứng dụng. Bài không triển khai email uniqueness trên toàn hệ thống.

### 3.3. Vì sao dùng Hash?

Hash phù hợp khi hồ sơ có các field nhỏ cần đọc/chỉnh theo nhóm. Một HSET có thể ghi nhiều field, và reader có thể lấy đúng field cần dùng.

Hash không biết schema Java, không tự ngăn field lạ, không kiểm tra email và không tự áp dụng optimistic locking. Redis lưu byte; hợp đồng thuộc ứng dụng.

HSET trả số field mới được thêm, không phải số field thay đổi và không phải revision. HSET trả 0 vẫn có thể đã cập nhật thành công những field tồn tại. Xem [HSET](https://redis.io/docs/latest/commands/hset/).

## 4. Tạo mới mà không ghi đè hồ sơ đã có

### 4.1. Ghi seed có điều kiện bằng WATCH

Mở một phiên redis-cli đến Redis lab. Các dòng sau là command trong phiên CLI:

```text
WATCH lab:profile:{tenant-a:42}:data
EXISTS lab:profile:{tenant-a:42}:data
```

Chỉ tiếp tục nhánh tạo nếu EXISTS trả 0:

```text
MULTI
HSET lab:profile:{tenant-a:42}:data tenant_id tenant-a user_id 42 generation g-20261129-a schema_version 1 revision 1 display_name "An" email "an@example.test" created_at_ms 1795900000000 updated_at_ms 1795900000000
EXEC
```

Với key trống, phần tử kết quả HSET thường là 9 vì thêm chín field. Nếu EXEC trả nil do key bị thay đổi sau WATCH, việc tạo chưa được chấp nhận; đọc lại và xử lý như cạnh tranh.

Nếu EXISTS ban đầu trả 1, chạy UNWATCH và xử lý “đã tồn tại”; không tiếp tục HSET để seed đè dữ liệu.

Các timestamp cố định giúp tái hiện lab, không đại diện thời gian hiện tại. Ứng dụng thật tạo timestamp theo policy clock và generation mới cho lần tạo đó.

### 4.2. Những cách tạo không đủ an toàn

```text
EXISTS key
HSET key ...
```

Hai lệnh trên không bảo vệ khoảng giữa kiểm tra và ghi. Writer khác có thể tạo hồ sơ trong khoảng đó.

HSETNX trên riêng field user_id cũng không tự tạo nguyên tử toàn bộ hồ sơ: một số field có thể đã tồn tại hoặc các bước sau thất bại. Không dùng metadata rời rạc làm cờ “hồ sơ hoàn chỉnh” mà thiếu giao thức.

WATCH/MULTI/EXEC của Redis cung cấp nền tảng check-and-set, nhưng không có rollback chung cho lỗi runtime của mọi command. Tham chiếu [Redis transactions](https://redis.io/docs/latest/develop/using-commands/transactions/).

## 5. Đọc nhất quán cùng metadata

### 5.1. Đọc đủ cho màn hình sửa

```text
HMGET lab:profile:{tenant-a:42}:data tenant_id user_id generation schema_version revision display_name email created_at_ms updated_at_ms
```

HMGET trả theo thứ tự field yêu cầu; field/key thiếu có thể trả nil ở vị trí tương ứng. Reader phải kiểm tra metadata bắt buộc và identity trước khi dựng object. Xem [HMGET](https://redis.io/docs/latest/commands/hmget/).

Không đọc revision trước, rồi lần lượt HGET từng field và giả định tất cả thuộc cùng một trạng thái khi writer đang hoạt động.

Với Hash nhỏ có số field được khống chế, HGETALL cũng phù hợp để lấy toàn bộ trong một command. Không dựa vào thứ tự field trả về; map theo tên field. Xem [HGETALL](https://redis.io/docs/latest/commands/hgetall/).

### 5.2. Kết quả đọc của domain

Reader nên phân biệt:

```text
FOUND: đủ field bắt buộc, schema được hỗ trợ, identity hợp lệ
NOT_FOUND: key không tồn tại theo giao thức đọc
CORRUPT: key có nhưng metadata/field bắt buộc không hợp lệ
UNSUPPORTED_SCHEMA: schema tồn tại nhưng reader chưa hiểu
WRONG_TYPE: key không phải Hash
```

Không tự đặt revision=0 khi thiếu field. Điều đó có thể biến lỗi dữ liệu thành cập nhật được chấp nhận.

Một lần đọc nguyên tử cho biết trạng thái tại một thời điểm. Nó không bảo đảm request tiếp theo vẫn còn đúng revision; đó là lý do patch phải kiểm tra lại.

## 6. Tái hiện lost update trước khi sửa

Dùng key scratch tách khỏi hồ sơ chính:

```text
HSET lab:scratch:profile-lost display_name "An" email "old@example.test" revision 1
```

Hai client A và B cùng đọc revision 1. B sửa email:

```text
HSET lab:scratch:profile-lost display_name "An" email "new@example.test" revision 2
```

Sau đó A gửi cả bản cũ với tên mới nhưng email cũ:

```text
HSET lab:scratch:profile-lost display_name "An Nguyen" email "old@example.test" revision 2
```

Email mới của B bị mất. Cả hai cùng gán revision 2 mà không có kiểm tra nguyên tử, nên field version chỉ là trang trí.

Ngay cả nếu cả hai gọi HINCRBY cho revision, tăng counter riêng không bảo vệ bước check và ghi payload. HINCRBY chỉ tăng field số; nó không tự biết expected revision hay generation của request. Xem [HINCRBY](https://redis.io/docs/latest/commands/hincrby/).

Đề nghị người học vẽ timeline và chỉ ra chính xác khoảng trống mà writer khác có thể xen vào.

## 7. Thực hành optimistic locking bằng WATCH

Dùng một key scratch khác để quan sát conflict:

```text
HSET lab:scratch:profile-watch value original revision 1
```

Trong phiên A:

```text
WATCH lab:scratch:profile-watch
HMGET lab:scratch:profile-watch value revision
```

Trong phiên B:

```text
HSET lab:scratch:profile-watch value from-B revision 2
```

Quay lại phiên A:

```text
MULTI
HSET lab:scratch:profile-watch value from-A revision 2
EXEC
```

Kỳ vọng EXEC trả nil vì key đã thay đổi. A không được báo “đã lưu”. A phải đọc lại, cho người dùng giải quyết conflict hoặc tính lại thay đổi theo policy.

Các điểm cần nhớ:

- WATCH và các bước tiếp theo phải ở đúng connection/session.
- WATCH theo key, nên thay đổi một field khác vẫn có thể tạo conflict.
- Lệnh HSET được queue chưa phải bằng chứng đã ghi.
- Khi bỏ nhánh phải UNWATCH/DISCARD phù hợp; không trả connection còn trạng thái transaction vào pool.
- Retry cần giới hạn và phải áp lại ý định cập nhật trên trạng thái mới; không phát lại toàn object cũ một cách mù quáng.

Trong bản ứng dụng, có thể dùng WATCH theo đúng API session của client. Bài chọn Lua cho đường patch tham khảo để gom kiểm tra dữ liệu và cập nhật một key trong một lần gọi.

## 8. Đường patch tham khảo bằng Lua

### 8.1. Hợp đồng đầu vào và đầu ra

Script nhận đúng một key và bảy đối số:

```text
KEYS[1] = key hồ sơ
ARGV[1] = expected tenant_id
ARGV[2] = expected user_id
ARGV[3] = expected generation
ARGV[4] = expected revision
ARGV[5] = display_name mới
ARGV[6] = email mới
ARGV[7] = updated_at_ms mới
```

Đây là thao tác thay đúng hai field nghiệp vụ đã được cho phép, không phải patch một map field tùy ý. Không cho client ghi schema_version, revision, generation hoặc identity bằng HSET trực tiếp.

Script trả một array các bulk string. Phần tử đầu là mã; phần tử thứ hai nếu có là revision/schema liên quan.

### 8.2. Script đầy đủ

Trong dự án thực hành, lưu đoạn sau vào resource `src/main/resources/redis/profile-patch.lua`. Đây là file người học tạo cho lab, không phải cấu hình server:

```lua
local MAX_REVISION = '9223372036854775807'

local function positiveInt64(s)
    if not s or not string.match(s, '^[1-9][0-9]*$') then
        return false
    end
    return #s < 19 or (#s == 19 and s <= MAX_REVISION)
end

local function identifier(s)
    return s and #s >= 1 and #s <= 64
        and string.match(s, '^[A-Za-z0-9_-]+$') ~= nil
end

local function incrementDecimal(s)
    local digits = {}
    local carry = 1
    for i = #s, 1, -1 do
        local digit = string.byte(s, i) - 48 + carry
        if digit == 10 then
            digits[i] = '0'
            carry = 1
        else
            digits[i] = string.char(digit + 48)
            carry = 0
        end
    end
    if carry == 1 then
        table.insert(digits, 1, '1')
    end
    return table.concat(digits)
end

if #KEYS ~= 1 or #ARGV ~= 7 then
    return {'BAD_INPUT'}
end

if not identifier(ARGV[1]) or not identifier(ARGV[2])
    or not identifier(ARGV[3])
    or not positiveInt64(ARGV[4])
    or not positiveInt64(ARGV[7])
    or #ARGV[5] < 1 or #ARGV[5] > 200
    or #ARGV[6] < 1 or #ARGV[6] > 320 then
    return {'BAD_INPUT'}
end

local key = KEYS[1]
local keyType = redis.call('TYPE', key).ok
if keyType == 'none' then
    return {'NOT_FOUND'}
end
if keyType ~= 'hash' then
    return {'WRONG_TYPE'}
end

local meta = redis.call('HMGET', key,
    'tenant_id', 'user_id', 'generation', 'schema_version',
    'revision', 'created_at_ms', 'updated_at_ms')

for i = 1, 7 do
    if not meta[i] then
        return {'CORRUPT_METADATA'}
    end
end

if meta[1] ~= ARGV[1] or meta[2] ~= ARGV[2] then
    return {'IDENTITY_MISMATCH'}
end
if meta[4] ~= '1' then
    return {'SCHEMA_MISMATCH', meta[4]}
end
if not identifier(meta[3])
    or not positiveInt64(meta[5])
    or not positiveInt64(meta[6])
    or not positiveInt64(meta[7]) then
    return {'CORRUPT_METADATA'}
end
if meta[3] ~= ARGV[3] then
    return {'GENERATION_MISMATCH'}
end
if meta[5] ~= ARGV[4] then
    return {'CONFLICT', meta[5]}
end
if meta[5] == MAX_REVISION then
    return {'REVISION_EXHAUSTED'}
end
if redis.call('PTTL', key) ~= -1 then
    return {'TTL_POLICY_MISMATCH'}
end

local nextRevision = incrementDecimal(meta[5])
redis.call('HSET', key,
    'display_name', ARGV[5],
    'email', ARGV[6],
    'revision', nextRevision,
    'updated_at_ms', ARGV[7])

return {'OK', nextRevision}
```

### 8.3. Vì sao xử lý revision như chuỗi?

Revision có thể đi tới giới hạn số nguyên signed 64-bit. Chuyển toàn bộ revision sang số Lua rồi so sánh/cộng có thể gặp giới hạn chính xác của số thực.

Script so sánh dạng thập phân chuẩn, kiểm tra range bằng độ dài và thứ tự chuỗi, rồi cộng một theo từng chữ số. Nó không dùng tonumber cho toàn bộ revision và trả revision dạng bulk string.

Điều kiện “chuẩn” loại các dạng như 01, +1, 1.0 hoặc ký pháp khoa học. Java có thể giữ revision bằng long và truyền Long.toString; JavaScript/JSON client nên giữ revision dạng string nếu có thể vượt phạm vi số nguyên an toàn của client.

Tham chiếu cách Redis ánh xạ kiểu Lua và RESP tại [Redis Lua API](https://redis.io/docs/latest/develop/programmability/lua-api/).

### 8.4. Vì sao chỉ có một thao tác ghi?

Tất cả nhánh kết quả dự kiến đều kiểm tra trước HSET. Không tăng revision trước rồi mới thử ghi payload trong một command khác. Một HSET cuối ghi các field cập nhật cùng revision mới.

Script được chạy nguyên tử đối với sự xen kẽ của client khác, nhưng script dài sẽ chặn server. Bản này chỉ đọc một Hash nhỏ và xử lý revision tối đa 19 chữ số, không quét keyspace hay chờ I/O bên ngoài. Xem [Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/).

Tính nguyên tử không phải cam kết rollback tổng quát sau mọi lỗi runtime. Lỗi Redis/connection ngoài các status dự kiến phải được xử lý riêng. Không coi timeout là bằng chứng script chưa chạy.

### 8.5. Policy TTL được kiểm tra, không tự sửa

Bài chọn hồ sơ không TTL. Nếu key vô tình có TTL, script trả TTL_POLICY_MISMATCH thay vì âm thầm PERSIST. HSET thông thường giữ expiration cấp key, nên bỏ qua điều này có thể khiến hồ sơ vừa sửa vẫn hết hạn. Xem [EXPIRE](https://redis.io/docs/latest/commands/expire/).

Không TTL không bảo vệ khỏi eviction hoặc mất dữ liệu do persistence/failover. Nếu hồ sơ là dữ liệu cần giữ, phải có policy bộ nhớ, backup và phục hồi phù hợp; version không thay các cơ chế đó.

## 9. Gọi script và quan sát kết quả

Sau khi tạo hồ sơ chính ở revision 1, chạy từ terminal tại dự án lab:

```text
redis-cli --eval ./src/main/resources/redis/profile-patch.lua "lab:profile:{tenant-a:42}:data" , tenant-a 42 g-20261129-a 1 "An Updated" "an.new@example.test" 1795900001000
```

Dấu phẩy phân tách danh sách key và đối số của `--eval`. Nếu Redis lab dùng host/port/TLS khác, chọn kết nối tương ứng; không đưa credential vào tài liệu kết quả.

Kỳ vọng array:

```text
OK
2
```

Đọc lại:

```text
HMGET lab:profile:{tenant-a:42}:data generation schema_version revision display_name email updated_at_ms
```

Kỳ vọng generation giữ nguyên, schema_version vẫn 1, revision là 2 và cả name/email đã đổi.

Gửi lại request với expected revision 1:

```text
CONFLICT
2
```

Dữ liệu không được đổi trong nhánh này. Nếu muốn sửa tiếp, phải đọc bản mới và chủ động gửi expected revision 2 sau khi giải quyết conflict.

### 9.1. Diễn giải các mã kết quả

| Mã | Cách xử lý |
|---|---|
| OK | Lấy revision mới trả cho client |
| CONFLICT | Đọc lại và merge/xác nhận ý định; không ép ghi |
| GENERATION_MISMATCH | Request thuộc vòng đời cũ; không cập nhật |
| NOT_FOUND | Không tự tạo lại bằng patch |
| SCHEMA_MISMATCH | Chọn reader/writer/migration tương thích |
| BAD_INPUT | Sửa hợp đồng request |
| WRONG_TYPE / CORRUPT_METADATA | Điều tra dữ liệu hoặc writer sai |
| IDENTITY_MISMATCH | Dừng ghi; kiểm tra key builder/dữ liệu |
| REVISION_EXHAUSTED | Cần quy trình lifecycle; không reset counter tùy ý |
| TTL_POLICY_MISMATCH | Điều tra TTL ngoài hợp đồng |

Mã domain không thay thế exception do ACL, OOM, lỗi kết nối hoặc script không chạy được. Tầng ứng dụng phải giữ được hai nhóm khác nhau.

### 9.2. Bài tập cạnh tranh hai client

Hai client cùng đọc generation và revision hiện tại. Cho cả hai gọi script với cùng expected revision nhưng payload khác nhau.

Tiêu chí:

- Chỉ một request trả OK cho revision đó.
- Request còn lại trả CONFLICT.
- Revision tăng đúng một.
- Hash chứa cả name/email của request thắng, không trộn hai payload.
- Request thua không tự chuyển expected revision sang số mới rồi ghi lại toàn payload cũ.

Dùng rào đồng bộ hoặc barrier trong test thay vì chỉ hy vọng hai thread chạy cùng lúc. Kiểm tra kết quả và trạng thái cuối, không chỉ đếm exception.

## 10. Tích hợp Java với StringRedisTemplate

Phần này giả định dự án đã có connection factory/StringRedisTemplate được cấu hình cho Redis lab. Dùng bộ dependency theo BOM của dự án; ví dụ API tham chiếu Spring Data Redis 3.5. Lua resource ở phần trước phải nằm trong classpath.

```java
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.util.List;
import java.util.Objects;
import java.util.regex.Pattern;

import org.springframework.core.io.ClassPathResource;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.RedisScript;
import org.springframework.scripting.support.ResourceScriptSource;

public final class ProfilePatcher {
    private static final Pattern TOKEN =
        Pattern.compile("[A-Za-z0-9_-]{1,64}");

    private final StringRedisTemplate redis;
    private final Clock clock;
    private final RedisScript<List> patchScript;

    public ProfilePatcher(StringRedisTemplate redis, Clock clock) {
        this.redis = Objects.requireNonNull(redis);
        this.clock = Objects.requireNonNull(clock);
        this.patchScript = RedisScript.of(
            new ResourceScriptSource(
                new ClassPathResource("redis/profile-patch.lua")),
            List.class);
    }

    public PatchResult patch(
            String tenant, String userId, String generation,
            long expectedRevision, String displayName, String email) {
        requireToken(tenant);
        requireToken(userId);
        requireToken(generation);
        requireText(displayName, 200);
        requireText(email, 320);
        if (expectedRevision < 1) {
            throw new IllegalArgumentException("Invalid revision");
        }

        String key = "lab:profile:{" + tenant + ":" + userId + "}:data";
        List<?> result = redis.execute(
            patchScript,
            List.of(key),
            tenant,
            userId,
            generation,
            Long.toString(expectedRevision),
            displayName,
            email,
            Long.toString(clock.millis()));

        if (result == null || result.isEmpty()
                || !(result.get(0) instanceof String code)) {
            throw new IllegalStateException("Unexpected script result");
        }
        String detail = "";
        if (result.size() > 1) {
            if (!(result.get(1) instanceof String text)) {
                throw new IllegalStateException("Unexpected result detail");
            }
            detail = text;
        }
        return new PatchResult(code, detail);
    }

    private static void requireToken(String value) {
        if (value == null || !TOKEN.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid identity token");
        }
    }

    private static void requireText(String value, int maxBytes) {
        if (value == null || value.isBlank()
                || value.getBytes(StandardCharsets.UTF_8).length > maxBytes) {
            throw new IllegalArgumentException("Invalid profile field");
        }
    }

    public record PatchResult(String code, String detail) {}
}
```

Tạo adapter một lần theo vòng đời bean phù hợp, ví dụ truyền Clock.systemUTC() và template lab. Test có thể dùng Clock cố định. Script vẫn xác minh dữ liệu ở server; kiểm tra Java không thay kiểm tra cạnh tranh.

StringRedisTemplate dùng hợp đồng text cho key/argument/result của ví dụ. Đừng đổi một phía sang JDK/JSON serializer rồi mong Lua so sánh cùng byte. Kết quả revision được giữ là String, không ép qua Double.

Spring Data hỗ trợ chạy script, serializer và sử dụng script cache qua EVALSHA rồi fallback EVAL khi cần. Tham chiếu [Spring Data Redis scripting](https://docs.spring.io/spring-data/redis/reference/3.5/redis/scripting.html). Adapter này dùng luồng đồng bộ thông thường, không diễn giải placeholder từ pipeline/transaction.

### 10.1. Mapping ở tầng API

Request sửa cần mang generation/revision được đọc trước đó; không cho backend tự lấy revision mới nhất rồi giả vờ request cũ không conflict.

Khi OK, trả revision mới. Khi CONFLICT, trả thông tin đủ để client đọc lại và quyết định. Không trả “lưu thành công” cho mọi array không rỗng.

Chỉ ánh xạ các mã đã biết; mã lạ hoặc result sai cấu trúc cần được xem là lỗi giao thức. Có thể bổ sung enum và kiểm tra shape trong tầng ứng dụng thay vì để code domain dùng String tùy ý.

### 10.2. Timeout không đồng nghĩa chưa ghi

Nếu script đã chạy nhưng response bị mất, client chưa biết kết quả. Gửi lại cùng expected revision có thể gặp CONFLICT; điều đó chưa đủ chứng minh chính request trước đã thành công, vì writer khác cũng có thể thắng.

Nếu nghiệp vụ cần trả cùng kết quả cho một request lặp, phải bổ sung idempotency key và lưu quyết định theo giao thức nguyên tử tương ứng. Revision xử lý cập nhật cạnh tranh, không thay giao thức idempotency hoàn chỉnh.

Không retry vô hạn khi conflict. Việc ép cập nhật lại bằng revision mới có thể tái tạo lost update ở tầng nghiệp vụ.

## 11. Mở rộng schema mà không trộn với revision

Giả sử schema 2 thêm locale và timezone:

```text
schema_version = 2
locale = vi-VN
timezone = Asia/Ho_Chi_Minh
```

Migration một hồ sơ cũng là thay đổi trạng thái. Nó cần kiểm tra generation, expected revision và schema hiện tại; nếu chấp nhận, cập nhật schema mới cùng revision tăng một.

Một kế hoạch tham khảo:

1. Reader mới hiểu cả schema 1 và 2, với default có ý nghĩa cho field mới.
2. Quyết định writer cũ có được tiếp tục phục vụ hay phải nâng cấp trước.
3. Migration chỉ nhận hồ sơ schema 1 còn đúng revision/generation.
4. Ghi các field mới, schema_version=2 và revision mới trong thao tác được bảo vệ.
5. Kiểm tra số lượng thành công/conflict/lỗi; retry conflict bằng quy trình đọc lại.
6. Dừng writer cũ hoặc để nó từ chối schema 2, không cho ghi lùi schema.
7. Chỉ dọn dữ liệu tương thích cũ khi điều kiện rollout cho phép.

Script tham khảo hiện cố ý chỉ hỗ trợ schema 1 và sẽ trả SCHEMA_MISMATCH trên schema 2. Để hoàn thành bài mở rộng, viết giao thức migration riêng hoặc nâng writer theo hợp đồng đã chọn; không xóa kiểm tra schema cho lệnh chạy được.

Không quét và migrate toàn bộ hồ sơ trong một Lua script dài. Mỗi lần xử lý một phạm vi nhỏ ở client, còn check-and-write của từng hồ sơ giữ nguyên tử. Trong Cluster, chỉ những key được khai báo và phù hợp slot mới được dùng trong script.

Rollback code không tự rollback dữ liệu. Cần trả lời code cũ còn đọc/ghi schema 2 được không trước khi cho phép downgrade.

## 12. Những giới hạn cần giải thích được

### 12.1. Hash chỉ giữ trạng thái hiện tại

revision=17 không có nghĩa Redis giữ sẵn 16 bản trước. Muốn audit/history phải có cơ chế lưu riêng, retention và mô hình truy vấn.

Nếu thêm Stream sự kiện thay đổi, phải giải quyết tính nhất quán giữa cập nhật Hash và ghi event; hai command độc lập có khoảng trống. Việc mở rộng đó là một bài thiết kế khác, không được ngầm coi đã có trong script một key này.

### 12.2. Tất cả writer phải tôn trọng giao thức

Một service dùng HSET trực tiếp vẫn có thể phá mọi bất biến. Redis không tự ép tên field revision thành khóa optimistic.

Giới hạn quyền và keyspace của thành phần ghi, dùng repository/API chung và kiểm tra đường admin/migration. ACL theo key pattern giúp giảm phạm vi truy cập, nhưng không tự thực thi quy tắc “mọi HSET phải tăng revision”.

### 12.3. Version không thay persistence và consistency

Một ghi nguyên tử vẫn có thể chịu cửa sổ mất dữ liệu khi crash/failover theo cấu hình. Đọc replica trễ có thể nhận revision cũ rồi patch primary bị conflict; đây là điều cần dự kiến khi chọn read policy.

Khôi phục backup có thể đưa generation/revision về trạng thái trước. Muốn chống request cũ sau restore phải có quy trình recovery, epoch/đổi generation hoặc nguồn phiên bản đủ thẩm quyền ngoài snapshot bị rollback.

Không dùng updated_at_ms để chữa vấn đề này bằng so sánh “timestamp lớn hơn thắng” mà thiếu hợp đồng clock và nguồn chuẩn.

### 12.4. Email, auth và truy vấn không tự xuất hiện

Bài lưu email như field hồ sơ, không bảo đảm uniqueness, không cung cấp tìm theo email và không làm email trở thành credential.

Không lưu password dạng rõ trong Hash này. Quyền người dùng sửa hồ sơ của mình phải được kiểm tra ở tầng truy cập; tenant_id trong request không phải bằng chứng đã được phân quyền.

Nếu cần chỉ mục email -> user, phải thiết kế thêm kiểm tra uniqueness, cập nhật/xóa index và ràng buộc Cluster. Một Hash theo ID không tự trả lời mọi truy vấn.

## 13. Bộ tiêu chí nghiệm thu của người học

Các ca sau chạy trên fixture riêng; reset bằng giao thức tạo trong môi trường lab, không sửa hồ sơ thật để thử lỗi:

| Ca | Kết quả mong đợi |
|---|---|
| Tạo khi chưa có key | Đủ 9 field, revision 1, generation đúng, PTTL -1 |
| Tạo đồng thời cùng ID | Chỉ một create được chấp nhận |
| Đọc hồ sơ | Name/email đi cùng generation/schema/revision |
| Patch đúng expected | OK, revision tăng một, identity không đổi |
| Hai patch cùng revision | Một OK, một CONFLICT, không trộn payload |
| Request generation cũ | GENERATION_MISMATCH, không ghi |
| Key không tồn tại | NOT_FOUND, không tạo Hash một phần |
| Key String cùng tên | WRONG_TYPE, không đổi thành Hash bằng xóa mù |
| Thiếu metadata bắt buộc | CORRUPT_METADATA, không tự reset revision |
| Schema không hỗ trợ | SCHEMA_MISMATCH, không ghi lùi schema |
| Revision có leading zero | Bị từ chối theo hợp đồng |
| Revision gần giới hạn 64-bit | Tăng đúng dạng thập phân, không mất chữ số |
| Revision bằng giới hạn | REVISION_EXHAUSTED, không reset về 1 |
| TTL dương ngoài policy | TTL_POLICY_MISMATCH, không âm thầm PERSIST |
| Input Unicode vượt byte limit | Bị từ chối, không ghi một phần |
| Timeout sau dispatch | Xử lý kết quả chưa rõ; không báo chắc thất bại |
| Delete rồi create generation mới | Request cũ không sửa được hồ sơ mới |
| Migration cạnh tranh patch | Chỉ một thao tác thắng revision hiện tại |

Với revision lớn, thêm fixture 9007199254740992 rồi patch thành 9007199254740993 để phát hiện đường code vô tình chuyển qua số thực. Tạo fixture này bằng công cụ lab có chủ đích; writer nghiệp vụ vẫn phải dùng giao thức.

Kiểm tra trạng thái trước/sau theo map field, không so byte output HGETALL theo thứ tự. Những nhánh bị từ chối phải giữ nguyên dữ liệu; kết quả OK phải tương ứng đúng revision và payload.

## 14. Bài nộp và phần tự giải thích

Người học cần cung cấp:

- Sơ đồ key, bảng field và ba khái niệm schema/revision/generation.
- Transcript tạo, đọc và hai client cạnh tranh.
- Lua patch cùng adapter Java đã nối đúng serializer/resource.
- Kết quả các ca quan trọng: conflict, generation, schema, thiếu metadata và revision lớn.
- Kế hoạch migration schema 1 sang 2 và rollback.
- Giới hạn thiết kế về idempotency, history, TTL/eviction và recovery.

Các câu hỏi kiểm tra hiểu:

1. Vì sao chỉ HINCRBY revision chưa ngăn lost update?
2. Vì sao timestamp mới hơn không thay được expected revision?
3. Nếu client chỉ sửa tên, có nên gửi lại email cũ mà nó không quan tâm không?
4. Khi xóa/tạo lại cùng user ID, generation giải quyết điều gì?
5. Vì sao restore backup vẫn cần xử lý request cũ dù có generation?
6. Tại sao không chạy script migrate toàn bộ tenant?
7. Khi một client khác HSET trực tiếp, bất biến nào bị phá?
8. Nếu cần cập nhật email index ở key khác, thiết kế phải bổ sung gì?

Một bài đạt yêu cầu không chỉ lưu được vài field vào Hash. Nó phải cho thấy dữ liệu, metadata phiên bản và ý định cập nhật cùng tham gia một giao thức rõ ràng, với conflict và lỗi được quan sát và xử lý đúng.
