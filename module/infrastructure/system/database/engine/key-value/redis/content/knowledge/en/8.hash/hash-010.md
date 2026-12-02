# Cập nhật từng phần, phiên bản thực thể và thay đổi lược đồ

## 1. Bài toán: cập nhật một phần thực thể mà vẫn giữ tính nhất quán

Redis lưu dữ liệu dưới các key, với nhiều cấu trúc như String, Hash, Set, Sorted Set và Streams. **Hash** phù hợp khi một thực thể có nhiều thuộc tính nhỏ cần đọc hoặc cập nhật độc lập: hồ sơ người dùng, trạng thái đơn hàng, bộ đếm theo đối tượng hoặc metadata cache. Mỗi Hash là **một Redis key** chứa các cặp **field → value**; field và value thực chất là dữ liệu byte, không phải cột có schema hoặc kiểu Java được Redis tự kiểm tra.

Ví dụ hồ sơ người dùng:

~~~text
Key: app:user:42
  _schema       -> "1"
  _rev          -> "7"
  display_name  -> "An"
  city          -> "Ha Noi"
  visits        -> "12"
~~~

Ứng dụng có thể chỉ sửa **city** mà không cần thay **display_name**. Tuy nhiên, khi nhiều worker cùng cập nhật, khi cấu trúc field thay đổi qua các lần phát hành hoặc khi key có TTL, việc ghi Hash có thể dẫn đến mất cập nhật, hiểu sai phiên bản và lỗi tương thích.

Ba vấn đề cần giải quyết tách bạch:

1. **Cập nhật từng phần (partial update):** chỉ sửa các field được yêu cầu, không xóa nhầm các field còn lại.
2. **Phiên bản thực thể (entity revision):** phát hiện một worker đang ghi lên trạng thái đã bị worker khác thay đổi.
3. **Phiên bản lược đồ (schema version):** biết các field đang tuân theo định dạng dữ liệu nào và chuyển từ định dạng cũ sang mới an toàn.

Đây là bài học về thiết kế dữ liệu Hash và giao thức cập nhật tại tầng ứng dụng. Redis cung cấp các lệnh nguyên tử trên một key, nhưng **không tự hiểu schema, version hay quy tắc nghiệp vụ**. Những quy tắc đó phải được ứng dụng định nghĩa và duy trì nhất quán.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Dùng **HSET, HGET, HMGET, HDEL, HEXISTS, HSETNX, HINCRBY** đúng với ngữ nghĩa cập nhật.
- Phân biệt **field bị bỏ qua**, **field nhận chuỗi rỗng** và **yêu cầu xóa field** trong một bản vá (patch).
- Giải thích tại sao **HSET nguyên tử** vẫn có thể gây **lost update** ở mức nghiệp vụ.
- Thiết kế **_rev** và **_schema** tách biệt, dùng **WATCH/MULTI/EXEC** hoặc Lua để kiểm tra revision khi ghi.
- Lập kế hoạch đổi tên field, thêm/xóa field và nâng schema trong môi trường nhiều phiên bản ứng dụng.
- Xử lý TTL, Redis Cluster, Java Lettuce, kích thước Hash và quan sát lỗi khi vận hành.

## 2. Hash và các lệnh cập nhật từng phần

### 2.1. Field khác với Redis key

~~~mermaid
flowchart LR
    A["Redis key: app:user:42"] --> H["Hash"]
    H --> F1["display_name = An"]
    H --> F2["city = Ha Noi"]
    H --> F3["visits = 12"]
    H --> F4["_rev = 7"]
    H --> F5["_schema = 1"]
~~~

Đây là **một** key Redis, không phải năm key riêng. TTL mặc định của Redis được đặt trên **key** Hash đó; các field không có TTL riêng theo mô hình truyền thống. Một số phiên bản Redis mới cung cấp thêm hạn dùng theo field, sẽ phân biệt ở phần TTL.

Các lệnh thường dùng:

| Lệnh | Vai trò | Ý nghĩa phản hồi cần nhớ |
| --- | --- | --- |
| **HSET key field value [field value ...]** | Tạo hoặc cập nhật một/nhiều field | Integer: **số field được thêm mới**, không phải số field thực sự thay đổi |
| **HGET key field** | Đọc một field | String hoặc null nếu field/key không tồn tại |
| **HMGET key field ...** | Đọc các field được chỉ định | Danh sách giá trị theo thứ tự field; phần tử thiếu là null |
| **HGETALL key** | Đọc toàn bộ field/value | Một tập field/value; key vắng trả tập rỗng |
| **HEXISTS key field** | Kiểm tra field tồn tại | Integer 1 hoặc 0 |
| **HSETNX key field value** | Chỉ thêm field nếu field chưa tồn tại | Integer 1 nếu thêm, 0 nếu đã có field |
| **HDEL key field [field ...]** | Xóa field | Integer: số field được xóa |
| **HINCRBY key field n** | Tăng trường số nguyên | Integer: giá trị mới |
| **HINCRBYFLOAT key field n** | Tăng trường số thực | Giá trị số mới được biểu diễn theo giao thức/client |
| **HLEN key** | Đếm số field | Integer |
| **HSTRLEN key field** | Đếm số byte của value của field | Integer; field vắng trả 0 |
| **HSCAN key cursor ...** | Duyệt từng phần các field | Cursor tiếp theo và nhóm field/value |

Redis Hash không kiểm tra rằng **visits** luôn là số hay **city** luôn là văn bản. Lệnh **HINCRBY** chỉ hoạt động khi value hiện tại có dạng số nguyên được Redis chấp nhận. Field chứa **"twelve"** sẽ gây lỗi thay vì tự chuyển sang 12.

### 2.2. Một lần HSET chỉ sửa các field được liệt kê

~~~bash
redis-cli -p 6379 HSET lab:hash:user:42 display_name An city "Ha Noi" visits 12
redis-cli -p 6379 HSET lab:hash:user:42 city "Da Nang"
redis-cli -p 6379 HGETALL lab:hash:user:42
~~~

Sau lệnh thứ hai, **city** chuyển thành **Da Nang**; **display_name** và **visits** giữ nguyên. Nếu field **city** đã tồn tại, HSET thường trả **0** vì không có field mới, dù giá trị đã được sửa. **0 không phải lỗi**.

Một HSET nhận nhiều cặp field/value thực hiện các thay đổi đó trong **một lệnh Redis**; các lệnh khác không xen vào giữa các cập nhật field của chính lệnh này. Nhưng hai HSET riêng biệt có thể được xử lý theo thứ tự bất kỳ khi nhiều client gửi đồng thời.

### 2.3. HDEL là xóa field, không phải đặt giá trị null

~~~bash
redis-cli -p 6379 HDEL lab:hash:user:42 city
redis-cli -p 6379 HEXISTS lab:hash:user:42 city
redis-cli -p 6379 HGET lab:hash:user:42 city
~~~

HDEL thực sự loại field khỏi Hash; sau đó HEXISTS trả **0**, HGET trả null. Ngược lại:

~~~bash
redis-cli -p 6379 HSET lab:hash:user:42 city ""
~~~

lưu một field **city có value chuỗi rỗng**, nên HEXISTS trả **1**. Redis không có giá trị null kiểu SQL ở bên trong một Hash field thông thường. Nếu ứng dụng lưu văn bản **"null"**, đó là chuỗi bốn ký tự chứ không phải field không tồn tại.

**HDEL key** xóa một hoặc nhiều field được chỉ định. Khi field cuối cùng bị xóa, Hash trống không còn được giữ như một key Hash rỗng có thể truy cập thông thường; key đó biến mất. Nếu muốn một thực thể trống vẫn tồn tại, cần một quy ước metadata rõ ràng hoặc một nguồn lưu trữ khác.

## 3. Thiết kế một API partial update đúng ngữ nghĩa

Giả sử API nhận:

~~~json
{
  "displayName": "Binh",
  "city": ""
}
~~~

Một bản vá hợp lý phải phân biệt ba trường hợp:

| Trạng thái trong patch | Tác động mong muốn | Redis Hash |
| --- | --- | --- |
| Field **không xuất hiện** | Giữ nguyên giá trị cũ | Không gửi thao tác cho field đó |
| Field xuất hiện với chuỗi rỗng **""** | Lưu giá trị rỗng hợp lệ | **HSET key field ""** |
| Field được đánh dấu **xóa** theo hợp đồng API | Field phải biến mất | **HDEL key field** |

Đừng tự suy ra một JSON **null** là xóa hay bỏ qua nếu API chưa định nghĩa rõ. Một API PATCH có thể quy định null là xóa; một API khác coi null là giá trị bị cấm. Ở tầng service, hãy chuyển đầu vào thành các nhóm **setFields** và **deleteFields** rõ ràng, kiểm tra quyền và schema trước khi gửi lệnh.

Ví dụ một patch cần cập nhật và xóa đồng thời:

~~~text
SET city = "Hue"
DELETE nickname
~~~

Nếu code gọi **HSET city** rồi **HDEL nickname** thành hai lệnh riêng, client khác có thể nhìn thấy trạng thái trung gian và thay đổi dữ liệu chen vào. Nếu hai thay đổi phải được quan sát như **một đơn vị nguyên tử**, dùng một transaction **MULTI/EXEC** hoặc một Lua script phù hợp. Tuy nhiên, các lệnh trong Redis transaction **không tự rollback** những lệnh đã thành công khi một lệnh sau gặp lỗi runtime; phải kiểm tra và chuẩn bị dữ liệu kỹ trước khi thực hiện.

### 3.1. HSETNX để thêm mặc định cho field chưa có

~~~bash
redis-cli -p 6379 HSETNX lab:hash:user:42 locale vi-VN
redis-cli -p 6379 HSETNX lab:hash:user:42 locale en-US
redis-cli -p 6379 HGET lab:hash:user:42 locale
~~~

Lần đầu thêm field **locale** nếu chưa có; lần sau không ghi đè. Điều kiện của **HSETNX** áp dụng **cho field**, không phải cho toàn Redis key. Nếu key Hash chưa tồn tại, HSETNX có thể tạo Hash và field mới. Không dùng HSETNX như một cách bảo đảm toàn bộ thực thể chỉ được khởi tạo một lần hoặc như cơ chế compare-and-swap cho nhiều field.

### 3.2. Bộ đếm trong Hash

~~~bash
redis-cli -p 6379 HINCRBY lab:hash:stats:42 views 1
redis-cli -p 6379 HINCRBY lab:hash:stats:42 views 5
redis-cli -p 6379 HGET lab:hash:stats:42 views
~~~

HINCRBY là thao tác tăng một field số nguyên một cách nguyên tử, an toàn hơn quy trình **HGET → tính lại trong Java → HSET**. Nếu Hash hoặc field chưa tồn tại, Redis có thể khởi tạo giá trị đếm từ 0. Với số quá lớn hoặc value không đúng dạng số nguyên, lệnh có thể báo lỗi.

Khi field bộ đếm là một phần của thực thể được bảo vệ bằng **_rev**, một HINCRBY riêng trên bộ đếm **không tự tăng _rev**. Nếu revision nhằm phản ánh **mọi** thay đổi của thực thể, phải thực hiện tăng bộ đếm và revision trong cùng một thao tác nguyên tử phù hợp, hoặc tách bộ đếm sang key riêng với quy tắc nhất quán độc lập.

## 4. Tính nguyên tử của HSET và giới hạn với nhiều writer

Redis chủ yếu thực thi logic các lệnh theo thứ tự trên luồng chính của một instance. Vì vậy, **một HSET cập nhật nhiều field là nguyên tử theo góc nhìn các lệnh Redis khác trên instance đó**. Nhưng một chuỗi đọc-sửa-ghi phía Java **không** nguyên tử chỉ vì các thành phần của nó đều gọi Redis.

### 4.1. Hai writer sửa hai field khác nhau

~~~text
Ban đầu: {display_name: "An", city: "Ha Noi"}

Service A: HSET key display_name "Binh"
Service B: HSET key city "Hue"

Kết quả: {display_name: "Binh", city: "Hue"}
~~~

Hai lệnh HSET chỉ ghi vào các field riêng, vì vậy thường không ghi đè lẫn nhau. Đây là lợi thế của partial update so với lưu một đối tượng JSON làm **một String**, nơi hai writer cùng đọc JSON rồi ghi lại toàn bộ thường dễ mất cập nhật.

Tuy nhiên, nếu một nghiệp vụ yêu cầu **city và display_name phải thay đổi cùng nhau**, hai HSET độc lập vẫn có thể làm ứng dụng quan sát trạng thái không hợp lệ. Phân chia field không thay cho quy tắc transaction.

### 4.2. Hai writer sửa cùng một field: lost update

~~~text
T0: key.city = "Ha Noi"
T1: A đọc city -> "Ha Noi"
T2: B đọc city -> "Ha Noi"
T3: A HSET key city "Da Nang"
T4: B HSET key city "Hue"
T5: key.city = "Hue"
~~~

Cả hai HSET đều thành công. Nếu B đưa ra quyết định dựa trên dữ liệu cũ ở T2, cập nhật của B có thể không còn hợp lệ nhưng Redis không tự phát hiện. Đây là **last writer wins** ở field đó.

### 4.3. HGETALL rồi HSET toàn bộ field dễ làm mất cập nhật hơn

Một mẫu nguy hiểm:

~~~text
Service A đọc toàn bộ Hash
Service B cập nhật city = "Hue"
Service A thay display_name trong đối tượng cũ,
          rồi HSET lại toàn bộ field cũ, trong đó city = "Ha Noi"
~~~

Service A đã ghi đè cập nhật city của B một cách vô tình. Để tránh:

- Chỉ gửi những field thật sự đổi khi không có ràng buộc toàn thực thể.
- Dùng **revision/compare-and-set** nếu quyết định cập nhật dựa trên snapshot của toàn thực thể.
- Dùng một lệnh/script/transaction phù hợp cho nhóm field có quan hệ bất biến nghiệp vụ.

Sự khác nhau giữa **cập nhật chỉ một field** và **ghi lại toàn bộ snapshot cũ** là một quyết định thiết kế API quan trọng.

## 5. Phân biệt _rev của thực thể và _schema của lược đồ

Nên định nghĩa hai trường metadata riêng với mục đích khác nhau:

| Trường | Đại diện cho | Khi nào thay đổi? |
| --- | --- | --- |
| **_rev** | Revision của một *thực thể cụ thể*, dùng kiểm tra xung đột giữa các writer | Mỗi lần thay đổi trạng thái thuộc phạm vi được bảo vệ bằng revision |
| **_schema** | Phiên bản **hình dạng dữ liệu**: tập field, tên field, cách mã hóa value, quy tắc đọc | Khi dữ liệu được chuyển sang cách biểu diễn mới |

Ví dụ:

~~~text
app:user:42: _schema=1, _rev=7
app:user:43: _schema=1, _rev=15
~~~

Hai user cùng dùng schema phiên bản 1 nhưng có số revision khác nhau, vì họ có lịch sử cập nhật khác nhau. Sau khi migration chỉ user 42 sang schema 2, dữ liệu có thể là:

~~~text
app:user:42: _schema=2, _rev=8
app:user:43: _schema=1, _rev=15
~~~

**Schema version không phải entity revision.** Nếu dùng chung một field **version** cho cả hai mục đích, code dễ nhầm “schema đang ở v2” với “bản ghi đã được sửa hai lần”. Nên dùng tên trường rõ ràng, ví dụ **_schema**, **_rev**, hoặc quy ước tương đương được thống nhất trong ứng dụng.

### 5.1. Revision phải có một hợp đồng writer thống nhất

Nếu quy định “mọi thay đổi nội dung thực thể đều tăng _rev”, tất cả các đường ghi phải tuân thủ: API, background job, script bảo trì, migration, import và các consumer Stream. Một lệnh HSET trực tiếp cập nhật city mà **không tăng _rev** sẽ làm vô hiệu khả năng phát hiện xung đột của các writer dùng CAS.

Không thể lấy thời gian hệ thống của client làm một revision đáng tin cậy thay cho bộ đếm nguyên tử: các máy có thể lệch đồng hồ hoặc phát sinh nhiều cập nhật trong cùng mili giây. Một revision tăng đơn điệu trong phạm vi key, được cập nhật cùng dữ liệu, dễ kiểm chứng hơn.

Với key có TTL, sau khi key hết hạn rồi được tạo lại, _rev có thể bắt đầu từ 1. Nếu cần nhận biết **thực thể mới khác thế hệ trước**, thêm một định danh **generation/creation-id** hoặc định danh bản ghi bền vững từ nguồn dữ liệu có thẩm quyền. Chỉ số revision tái sử dụng sau khi key bị xóa **không** tự ngăn hiện tượng ABA (mất rồi tái xuất hiện cùng phiên bản).

## 6. Kiểm tra revision trước khi ghi: compare-and-set

**Compare-and-set (CAS)** nghĩa là chỉ ghi bản vá nếu trạng thái hiện tại còn khớp với điều kiện đã biết, thường là revision được trả về ở lần đọc trước. Nếu không khớp, trả kết quả **conflict** để ứng dụng đọc lại và quyết định xử lý, thay vì ghi đè âm thầm.

~~~mermaid
sequenceDiagram
    participant A as Service A
    participant B as Service B
    participant R as Redis
    A->>R: Đọc _rev = 7
    B->>R: Đọc _rev = 7
    A->>R: CAS(expected=7, city=Hue)
    Note over R: So sánh 7, cập nhật city và _rev=8
    R-->>A: SUCCESS
    B->>R: CAS(expected=7, city=Da Nang)
    Note over R: _rev hiện là 8
    R-->>B: CONFLICT
~~~

Với hợp đồng revision đúng, chỉ một trong hai bản vá dựa trên **cùng một revision cũ** thành công. Redis phải thực hiện **so sánh và cập nhật trong cùng một thao tác nguyên tử**; làm HGET rồi HSET qua hai lời gọi riêng vẫn có race condition.

### 6.1. Cách 1: WATCH / MULTI / EXEC

Ứng dụng có thể dùng optimistic locking tích hợp của Redis:

1. **WATCH key** trên một connection để Redis theo dõi thay đổi của key.
2. **HGET/HMGET** đọc revision và dữ liệu cần thiết trên cùng connection; ứng dụng kiểm tra expected revision và điều kiện nghiệp vụ.
3. Nếu điều kiện hợp lệ, **MULTI** rồi đưa lệnh cập nhật dữ liệu và _rev vào hàng đợi.
4. **EXEC**: nếu key bị thay đổi trong thời gian WATCH, transaction có thể bị hủy và trả null; nếu không, các lệnh đã xếp được thực thi theo thứ tự.
5. Nếu có conflict, ứng dụng có thể **UNWATCH** nếu còn cần hủy trạng thái theo dõi, đọc lại hoặc trả lỗi xung đột cho caller.

Ví dụ gõ trong **một phiên redis-cli tương tác**, giả sử key đã có **_rev=7**:

~~~bash
redis-cli -p 6379
~~~

~~~text
WATCH lab:hash:entity:42
HMGET lab:hash:entity:42 _rev city
MULTI
HSET lab:hash:entity:42 _rev 8 city Hue
EXEC
~~~

**Quan trọng:** trước khi gõ MULTI, phải kiểm tra thủ công kết quả HMGET và chỉ tiếp tục nếu _rev đúng kỳ vọng; nếu sai, dùng UNWATCH. Đây là minh họa trình tự, không phải lệnh tự động thực thi điều kiện ở phía server.

**Điểm cần đọc đúng:** HSET trong MULTI trả **QUEUED** khi xếp hàng, chưa phải ghi thành công. **EXEC** là nơi biết transaction có thực thi hay bị hủy do WATCH. Nếu EXEC trả mảng kết quả, phải kiểm tra lỗi từng lệnh; Redis transaction không cung cấp rollback kiểu SQL cho các lỗi runtime. WATCH gắn với **connection**, vì vậy không được đọc bằng một connection rồi gửi MULTI/EXEC trên connection khác tùy tiện.

Trong Redis Cluster, các key tham gia transaction phải tuân thủ giới hạn **cùng hash slot**. WATCH một Redis Hash chỉ theo dõi key đó, không theo dõi riêng một field. Thay đổi bất kỳ field nào của Hash có thể làm transaction bị hủy, dù hai writer thực tế sửa hai field độc lập.

### 6.2. Cách 2: Lua script kiểm tra và cập nhật trong một lượt

Nếu cần tránh nhiều round trip của WATCH và giảm logic phối hợp ở client, có thể dùng Lua. Ví dụ dưới đây giả định các entity đang theo **schema 2**, có **_rev** dạng số nguyên dương trong khoảng nhỏ được kiểm soát, và cập nhật đồng thời **display_name**, **city**:

~~~lua
-- KEYS[1]: tên Redis Hash, chẳng hạn lab:hash:entity:42
-- ARGV[1]: revision mà client đã đọc (dạng chuỗi)
-- ARGV[2]: display_name mới
-- ARGV[3]: city mới
local key = KEYS[1]
local schema = redis.call('HGET', key, '_schema')
if not schema then
    return -1  -- thiếu entity hoặc metadata schema
end
if schema ~= '2' then
    return -3  -- schema không phù hợp
end

local current = redis.call('HGET', key, '_rev')
if not current then
    return -2  -- thiếu revision
end
if current ~= ARGV[1] then
    return 0   -- xung đột revision, không ghi
end

local n = tonumber(current)
if not n or n < 1 or n >= 1000000000000 then
    return -2  -- revision hỏng hoặc ngoài miền đã thống nhất
end

-- Một HSET duy nhất thay tất cả field và revision.
redis.call('HSET', key,
    'display_name', ARGV[2],
    'city', ARGV[3],
    '_rev', tostring(n + 1))
return 1
~~~

Quy ước kết quả của script mẫu:

| Trả về | Ý nghĩa ở tầng nghiệp vụ |
| --- | --- |
| **1** | Bản vá được áp dụng; revision tăng thêm 1 |
| **0** | Conflict: revision hiện tại không khớp expected |
| **-1** | Entity/metadata schema không hiện diện |
| **-2** | Revision thiếu hoặc không hợp lệ |
| **-3** | Entity đang dùng schema khác, cần xử lý tương thích/migration |
| Redis Error reply | Lỗi thật, chẳng hạn sai kiểu key hoặc thiếu bộ nhớ |

Script thực hiện kiểm tra và một HSET như một đường xử lý nguyên tử trên Redis server; với key khác cùng server, lệnh không chen vào giữa phép kiểm tra và ghi này. Đây là ví dụ cơ chế CAS **cho toàn entity**: mặc dù chỉ hai field được sửa, revision của toàn bản ghi vẫn tăng.

**Lưu ý quan trọng về Lua:** tính nguyên tử theo thứ tự thực thi không đồng nghĩa rollback tự động. Nếu script thực hiện nhiều thao tác ghi rồi gặp lỗi runtime ở thao tác sau, Redis có thể giữ những thay đổi đã xảy ra trước lỗi. Vì vậy, script mẫu kiểm tra điều kiện **trước** khi thực hiện **một HSET** cho toàn bộ field cần cập nhật. Với script phức tạp hơn, kiểm tra kiểu dữ liệu, miền giá trị, tham số và rủi ro lỗi trước mọi thao tác ghi.

Các script phải ngắn và có lượng công việc giới hạn: một Lua script chạy lâu có thể giữ đường thực thi lệnh Redis, khiến client khác tăng độ trễ. Ở Redis Cluster, truyền tên key thông qua **KEYS** và tuân thủ hash slot nếu script dùng nhiều key.

### 6.3. Khi nào không cần revision?

Không phải mọi field cần CAS:

- Bộ đếm lượt xem độc lập có thể dùng **HINCRBY** thay vì phải CAS một snapshot cũ.
- Một field cache mà “ghi sau thắng” là chính sách chấp nhận được có thể dùng **HSET** trực tiếp.
- Một cập nhật mang tính idempotent, chỉ dựa trên thông tin mới và không phụ thuộc snapshot cũ, có thể không cần khóa lạc quan.

Nhưng nếu hai field liên quan đến bất biến như **amount** và **currency**, hoặc một cập nhật chỉ hợp lệ khi entity vẫn ở trạng thái **draft**, cần kiểm soát revision, expected state hoặc thiết kế transaction phù hợp. Quy tắc phải nhất quán giữa các writer.

## 7. Thay đổi lược đồ Hash: thêm, đổi tên, xóa và đổi cách mã hóa field

Redis Hash là cấu trúc không có schema bắt buộc: một entity có thể chứa field cũ và mới cùng lúc. Điều đó giúp triển khai linh hoạt nhưng cũng khiến nhiều phiên bản ứng dụng dễ đọc sai nếu không có hợp đồng định dạng.

Giả sử:

~~~text
Schema 1 (ứng dụng cũ):
  _schema = "1"
  _rev    = "7"
  name    = "Nguyen Van An"
  city    = "Ha Noi"

Schema 2 (ứng dụng mới):
  _schema       = "2"
  _rev          = "8"
  display_name  = "Nguyen Van An"
  city          = "Ha Noi"
  locale        = "vi-VN"    (tùy chọn)
~~~

Thay đổi **name → display_name** ảnh hưởng code đọc/ghi. Thêm field **locale** có thể tương thích ngược nếu reader cũ bỏ qua field lạ; ngược lại, đổi cách biểu diễn **city** từ chuỗi thành JSON hoặc xóa field cũ có thể làm ứng dụng cũ hỏng.

### 7.1. Các loại thay đổi phổ biến

| Loại thay đổi | Ví dụ | Cách xử lý gợi ý |
| --- | --- | --- |
| **Thêm field tùy chọn** | Thêm locale | Reader mới hỗ trợ default; không giả định mọi entity đã có field |
| **Thêm field bắt buộc** | Thêm country_code | Cần backfill hoặc quy tắc suy ra hợp lệ; kiểm tra trước khi coi entity đã ở schema mới |
| **Đổi tên field** | name → display_name | Giai đoạn tương thích đọc cả hai; migration rồi bỏ field cũ khi an toàn |
| **Đổi kiểu/định dạng value** | visits từ văn bản tùy ý sang số nguyên | Kiểm tra/chuyển đổi giá trị, xử lý dữ liệu không hợp lệ |
| **Tách một field thành nhiều field** | full_address → street, district | Xem việc chuyển đổi có mất dữ liệu không, cần nguồn gốc bổ sung không |
| **Xóa field** | bỏ legacy_flag | Ngừng dùng ở ứng dụng trước, sau đó HDEL có kiểm soát |
| **Thay bất biến nghiệp vụ** | status không còn cho phép tùy ý sửa | Cần kiểm soát trên tất cả writer, không chỉ thêm _schema |

Vì Redis lưu String/bytes trong field, “đổi kiểu” thường là **đổi cách ứng dụng giải mã**. Một reader Java giả định visits luôn là Long có thể gặp lỗi parse dù Redis HGET vẫn thành công.

### 7.2. Chuẩn tương thích trong thời gian triển khai nhiều phiên bản

Ví dụ một giai đoạn migration an toàn có thể gồm:

1. **Reader tương thích:** bản ứng dụng mới đọc **display_name** nếu có, nếu không thì đọc **name**; đồng thời nhận ra _schema=1/2.
2. **Ổn định writer:** kiểm soát các service và job vẫn đang ghi **name**; nếu còn writer cũ, phải có chiến lược dual-write hoặc khóa giai đoạn nâng schema.
3. **Chuyển dữ liệu:** migration chuyển entity sang schema 2, cập nhật _rev, _schema và dữ liệu liên quan một cách có kiểm tra.
4. **Theo dõi:** đo số entity schema 1 còn lại, số lỗi parse, revision conflict và tỷ lệ reader phải fallback.
5. **Thu hẹp tương thích:** chỉ gỡ nhánh đọc cũ và HDEL field cũ sau khi đã xác nhận không còn writer/reader phụ thuộc.

**Không nên đổi _schema lên 2 trước rồi mới ghi các field v2 ở những lệnh tách biệt**: trong khoảng giữa, reader mới có thể nhìn thấy **_schema=2** nhưng thiếu dữ liệu mà schema 2 yêu cầu. Cần gộp chuyển đổi liên quan trong một transaction/script trên cùng key và kiểm tra kết quả.

Một reader mới cũng không nên mặc định rằng thấy field display_name tức toàn bộ entity đã được migrate. Trong thời gian dual-write, cả hai field có thể cùng tồn tại; **_schema** mới là tuyên bố về hợp đồng dữ liệu, cần được duy trì đúng.

### 7.3. Lazy migration và migration hàng loạt

| Chiến lược | Khi phù hợp | Đánh đổi |
| --- | --- | --- |
| **Lazy migration (read-repair)** | Nhiều entity ít truy cập, muốn dàn đều chi phí | Đường đọc có thể tăng latency; có thể gặp xung đột khi nhiều reader cùng migrate |
| **Backfill theo batch** | Cần biết tiến độ và hoàn tất trước ngày cutover | Có tải quét/ghi; phải giới hạn tốc độ và xử lý writer đồng thời |
| **Dual-read / dual-write tạm thời** | Triển khai nhiều phiên bản ứng dụng chồng lấn | Tăng độ phức tạp, dễ lệch nếu hai đường ghi không thực hiện cùng một thao tác |
| **Nâng schema khi ghi** | Mỗi lần sửa entity tự chuyển dữ liệu cũ nếu cần | Logic CAS phức tạp hơn; cần kiểm tra phiên bản đầu vào |

Với backfill trên Hash keyspace lớn, tránh dùng **KEYS \*** trong production; dùng **SCAN** theo batch để tìm key, rồi kiểm tra **_schema** từng key. SCAN không tạo snapshot nhất quán, có thể trả key trùng hoặc không phản ánh một số thay đổi đồng thời; migration phải **idempotent**, có checkpoint và metric.

### 7.4. Ví dụ migration có kiểm tra schema và revision

Ví dụ dưới đây chuyển entity từ schema 1 có field **name** sang schema 2 có field **display_name**. Script thực hiện:

1. Đọc **_schema**, **_rev**, **name** và kiểm tra đầy đủ trước khi ghi.
2. Chỉ chạy khi schema hiện tại là 1 và revision bằng expected từ client.
3. Trong **một HSET**, tạo display_name, đặt **_schema=2** và tăng **_rev**.
4. Giữ field **name** trong giai đoạn tương thích để reader cũ còn có thể đọc; dọn field này trong một đợt riêng sau khi đã ngừng phụ thuộc vào nó.

~~~lua
-- KEYS[1]: Redis Hash đang dùng schema 1
-- ARGV[1]: revision dự kiến, dưới dạng chuỗi
local key = KEYS[1]
local schema = redis.call('HGET', key, '_schema')
if not schema then return -1 end     -- không có metadata
if schema == '2' then return 0 end   -- đã ở schema mới
if schema ~= '1' then return -2 end  -- không hỗ trợ

local revision = redis.call('HGET', key, '_rev')
local oldName = redis.call('HGET', key, 'name')
if not revision or not oldName then return -3 end
if revision ~= ARGV[1] then return -4 end

local n = tonumber(revision)
if not n or n < 1 or n >= 1000000000000 then return -3 end
redis.call('HSET', key,
    'display_name', oldName,
    '_schema', '2',
    '_rev', tostring(n + 1))
return 1
~~~

Các kết quả **0, -1, -2, -3, -4** phải được ứng dụng diễn giải theo hợp đồng script, không coi chúng là Redis Error reply. Nếu hai migration worker cùng đọc schema 1 và revision 7, worker chạy trước ghi schema 2/revision 8, worker chạy sau sẽ thấy schema 2 và trả **0**, không nhân đôi việc chuyển đổi.

Giữ **name** khi chuyển schema có chủ đích để tạo một giai đoạn tương thích. **Nó không tự làm ứng dụng cũ an toàn**: nếu một writer cũ vẫn sửa **name** sau khi schema 2 đã được tạo, **name** và **display_name** có thể khác nhau. Trước khi cho phép ghi vào schema 2, phải bảo đảm writer cũ đã được nâng cấp, ngừng ghi hoặc thực hiện dual-write nguyên tử theo một hợp đồng chung.

Khi mọi reader/writer đã ngừng phụ thuộc **name**, một job dọn dẹp có thể kiểm tra lại schema/revision và dùng HDEL xóa field cũ. Nếu revision được dùng để theo dõi **mọi thay đổi field**, việc dọn cũng phải tăng revision trong cùng thao tác. Không nên dùng HDEL hàng loạt không kiểm tra chỉ vì một bản ghi từng được quan sát ở schema 2 trước đó.

### 7.5. Khi nào migration bị coi là lỗi?

Phải dừng hoặc đưa vào hàng đợi xử lý thủ công khi:

- Field bắt buộc của schema cũ bị thiếu hoặc nội dung không chuyển đổi an toàn được.
- Revision không hợp lệ, key là String/List thay vì Hash, hoặc dữ liệu do nhiều ứng dụng ghi không theo quy ước.
- Một writer chưa nâng cấp vẫn viết field cũ hoặc không cập nhật **_rev**.
- TTL/eviction khiến key có thể biến mất trước khi nhận kết quả, đặc biệt nếu Redis chỉ là cache của cơ sở dữ liệu nguồn.
- Quy trình migration có nguy cơ xóa một field vẫn được phiên bản ứng dụng đang chạy sử dụng.

Không được đánh dấu **_schema=2** chỉ để cho một reader vượt qua bước kiểm tra version nếu các bất biến dữ liệu của schema 2 chưa được bảo đảm.

## 8. TTL, xóa field và vòng đời thực thể

### 8.1. TTL của key Hash

Trong mô hình TTL theo key, Redis hết hạn **toàn bộ Hash**, bao gồm cả **_schema**, **_rev** và mọi field. Ví dụ:

~~~bash
redis-cli -p 6379 HSET lab:hash:session:42 _schema 2 _rev 1 state active
redis-cli -p 6379 EXPIRE lab:hash:session:42 300
redis-cli -p 6379 TTL lab:hash:session:42
~~~

**HSET trên một key Hash còn tồn tại thường giữ TTL của key**, khác với thao tác SET thay thế giá trị của một String key thường làm mất TTL cũ nếu không chỉ định chính sách. Tuy nhiên, **HSET tạo một Hash mới từ key chưa tồn tại không tự đặt TTL**. Nếu application crash giữa HSET tạo mới và EXPIRE, có thể còn key không có hạn dùng như mong đợi.

Nếu việc tạo Hash cùng TTL cần nguyên tử đối với các client khác, có thể ghép trong **MULTI/EXEC** hoặc Lua, với các lệnh và điều kiện được kiểm tra phù hợp. Ví dụ trong **một kết nối redis-cli tương tác**:

~~~text
MULTI
HSET lab:hash:session:43 _schema 2 _rev 1 state active
EXPIRE lab:hash:session:43 300
EXEC
~~~

Giao dịch này thiết lập TTL ở cuối quá trình; không có lệnh khác xen giữa hai lệnh đã xếp khi EXEC thực thi. Nhưng nó **không** phải thao tác create-if-absent: nếu key đã tồn tại, HSET có thể ghi đè các field được chỉ định và EXPIRE đặt lại hạn dùng. Nếu cần khởi tạo thực thể chỉ một lần, phải thêm điều kiện kiểm soát sự tồn tại thích hợp, chẳng hạn WATCH/transaction hoặc script.

### 8.2. HDEL field cuối cùng và nguy cơ tái tạo thực thể

Khi Hash mất hết field, Redis không giữ một Hash rỗng như một key tồn tại có thể truy vấn. Một lệnh HSET tiếp theo trên cùng tên key có thể tạo thực thể mới mà **không có _schema, _rev hoặc TTL** nếu writer không khởi tạo metadata đầy đủ.

Nên xác định rõ vòng đời:

- **Soft delete:** ghi trạng thái **deleted**/tombstone và revision theo hợp đồng, có thể kèm TTL nếu phù hợp.
- **Hard delete:** DEL toàn key, khiến mọi field và metadata biến mất.
- **Tái tạo:** dùng generation ID/creation ID khi cần phân biệt đối tượng mới với cùng tên key cũ.

Một bản ghi bị xóa rồi tạo lại với **_rev=1** có thể làm một writer lâu đời nhầm thế hệ thực thể. CAS chỉ theo revision cần được bổ sung generation nếu hiện tượng này có ý nghĩa nghiệp vụ.

### 8.3. TTL theo field ở phiên bản Redis mới

Redis **7.4 trở lên** đưa vào những lệnh phục vụ **hash field expiration**, chẳng hạn **HEXPIRE**, **HPEXPIRE**, **HTTL**, **HPTTL**. Chúng cho phép đặt hoặc truy vấn thời hạn ở cấp field, khác với EXPIRE/TTL ở cấp key. Khả năng này phụ thuộc **phiên bản Redis và dịch vụ managed** đang dùng; không mặc định mọi cluster hoặc thư viện Java đều hỗ trợ.

Ví dụ về mặt cú pháp trên phiên bản có hỗ trợ:

~~~text
HEXPIRE user:42 120 FIELDS 1 verification_code
HTTL user:42 FIELDS 1 verification_code
~~~

Nếu thiết kế sử dụng TTL theo field, phải kiểm tra rõ hành vi khi field được sửa, di chuyển/migration và cách client hiển thị trạng thái hết hạn. Không được suy từ TTL của **key** ra TTL từng field. Metadata **_schema** và **_rev** thường cần vòng đời gắn với toàn thực thể; để chúng tự hết hạn trong khi các field nghiệp vụ còn tồn tại có thể làm hỏng hợp đồng CAS.

## 9. Redis Cluster: một Hash là một key, không phải nhiều shard

Mỗi Redis Hash, dù chứa hàng trăm field, vẫn là **một Redis key**, thuộc **một hash slot** trong Redis Cluster. Redis không tự chia các field của một Hash sang nhiều master.

~~~text
app:user:{42}:profile       -> một Redis Hash -> một slot
app:user:{42}:permissions   -> một Redis Hash -> cùng slot nhờ tag {42}
app:user:{43}:profile       -> có thể thuộc slot/master khác
~~~

Một script/transaction chỉ thao tác trên **một Hash key** không có CROSSSLOT do các field khác nhau. Nếu code cần cập nhật **profile** và **permissions** trong một transaction, hai **key** phải cùng slot theo quy tắc Redis Cluster. Hash tag giúp các key liên quan cùng slot; field trong cùng Hash không cần hash tag riêng.

Điều cần cân nhắc:

| Quyết định | Lợi ích | Đánh đổi |
| --- | --- | --- |
| Một Hash cho một user | Cập nhật field độc lập, truy vấn theo key đơn giản | Toàn bộ Hash và CPU xử lý nó nằm trên một master |
| Nhiều Hash theo chức năng | TTL/vòng đời khác nhau, thay đổi schema độc lập | Giao dịch nhiều key cần cùng slot hoặc phối hợp ở ứng dụng |
| Một Hash khổng lồ cho cả tenant | Truy vấn một key thuận tiện trong một số trường hợp | Hot key, phản hồi HGETALL lớn, khó phân tải/giới hạn bộ nhớ |
| Hash tag theo user | Co-location các key của một user | Không thể transaction nguyên tử giữa các user khác slot |

Với một thực thể có nhiều field cùng vòng đời, Hash có thể tiết kiệm overhead so với tạo một Redis key cho từng thuộc tính. Nhưng không nên biến một Hash thành bảng dữ liệu chứa hàng triệu entity độc lập chỉ vì muốn “có một key duy nhất”: một key rất lớn khó phân tải và có thể tăng chi phí thao tác/quét.

Redis replication và failover thường bất đồng bộ: ngay cả khi CAS trả thành công ở primary, một ghi vừa xác nhận có thể chưa tới replica được thăng cấp khi primary hỏng. Revision giúp phát hiện **xung đột writer**, nhưng **không** tự bảo đảm RPO=0 hay cam kết bền vững xuyên sự cố. Với bản ghi quan trọng, xác định nguồn dữ liệu có thẩm quyền, persistence, backup và chính sách khôi phục thích hợp.

## 10. Ví dụ Java Lettuce: đọc Hash và cập nhật bằng CAS

Trong ứng dụng Java, Redis client như Lettuce cung cấp các hàm thao tác Hash. Ví dụ dùng Java 17, Lettuce phù hợp với Redis server và một Redis instance cục bộ dành cho học tập. Nếu triển khai production, bổ sung dependency, xác thực, TLS, timeout, giám sát và xử lý lỗi theo môi trường.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.Map;

public final class RedisHashRevisionDemo {
    private RedisHashRevisionDemo() {}

    // Một script ngắn: chỉ thay field khi entity ở schema 2
    // và revision chưa đổi so với lần đọc của caller.
    static final String CAS_SCRIPT = """
        local schema = redis.call('HGET', KEYS[1], '_schema')
        if schema ~= '2' then return -3 end
        local oldRev = redis.call('HGET', KEYS[1], '_rev')
        if not oldRev then return -2 end
        if oldRev ~= ARGV[1] then return 0 end
        local n = tonumber(oldRev)
        if not n or n < 1 or n >= 1000000000000 then return -2 end
        redis.call('HSET', KEYS[1],
            'display_name', ARGV[2],
            'city', ARGV[3],
            '_rev', tostring(n + 1))
        return 1
        """;

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        String key = "lab:java:hash:user:42";

        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            // Chỉ xóa key ở môi trường lab, không dùng cách này
            // để khởi tạo một entity đang phục vụ người dùng.
            redis.del(key);
            redis.hset(key, Map.of(
                "_schema", "2",
                "_rev", "1",
                "display_name", "An",
                "city", "Ha Noi"
            ));

            Map<String, String> snapshot = redis.hgetall(key);
            String expectedRev = snapshot.get("_rev");

            Long result = redis.eval(
                CAS_SCRIPT,
                ScriptOutputType.INTEGER,
                new String[] { key },
                expectedRev, "Binh", "Hue"
            );

            if (result == 1L) {
                System.out.println("Updated: " + redis.hgetall(key));
            } else if (result == 0L) {
                System.out.println("Conflict: reload before retry");
            } else {
                System.out.println("Invalid entity/schema: " + result);
            }

            redis.del(key); // dọn dữ liệu lab
        } finally {
            client.shutdown();
        }
    }
}
~~~

Trong mã trên, **HGETALL** chỉ tạo một snapshot để đọc. Snapshot có thể trở nên cũ bất kỳ lúc nào; chính script CAS mới kiểm tra revision trước khi ghi. Kết quả **1** là cập nhật thành công, **0** là conflict, giá trị âm là tín hiệu nghiệp vụ do script quy ước. Một Redis Error reply hoặc timeout có thể làm Lettuce ném exception, không được diễn giải thành conflict.

Nếu gọi **HSET** trực tiếp ở một đường ghi khác mà không cập nhật **_rev**, CAS ở các đường còn lại có thể không phát hiện thay đổi đó. Cần tập trung các writer qua một repository/service hoặc script có cùng hợp đồng revision. Khi đọc dữ liệu từ HGETALL, hãy kiểm tra các field bắt buộc, schema version và kiểu value trước khi dựng đối tượng domain.

### 10.1. Mã hóa dữ liệu và giá trị null trong Java

Các phương thức Hash của Lettuce thường trả:

| Lời gọi | Kết quả có thể nhận |
| --- | --- |
| **hget(key, field)** | String hoặc null nếu field không tồn tại |
| **hgetall(key)** | Map các field/value; có thể rỗng |
| **hset(key, Map)** | Số field **mới thêm**, không phải số field thực sự sửa |
| **hsetnx(key, field, value)** | Boolean tương ứng field đã được thêm hay không (tùy kiểu API của thư viện) |
| **hincrby(key, field, amount)** | Long là giá trị mới |
| **hdel(key, fields...)** | Long là số field được xóa |

Đừng dùng kết quả 0 của HSET để kết luận thao tác không cập nhật: HSET trả 0 nếu chỉ ghi đè những field có sẵn. Đừng dùng null của HGET như bằng chứng Redis lỗi; nó có thể là field chưa tồn tại. Khi field chứa JSON hoặc số được lưu dạng String, lỗi giải mã sang đối tượng Java là lỗi **schema/serializer ở ứng dụng**, không nhất thiết là lỗi server Redis.

### 10.2. Retry khi kết nối mất giữa lúc ghi

Nếu ứng dụng gửi CAS và gặp timeout, có thể script đã chạy thành công nhưng phản hồi bị mất. Retry cùng expected revision thường trả conflict vì revision đã tăng; điều đó **không chứng minh một writer khác đã thay đổi dữ liệu**. Ứng dụng cần đọc lại để xác minh trạng thái mong muốn, kiểm tra request ID hoặc dùng chiến lược idempotency phù hợp.

Một bản vá mang tác dụng phụ đối với hệ thống ngoài Redis (ví dụ gửi email, thanh toán) cần có cơ chế chống thực thi trùng ngoài CAS. Revision chỉ kiểm soát một Redis entity ở thời điểm server xử lý lệnh.

## 11. Thực hành Redis Hash: partial update, CAS và migration

Thực hành trên Redis **lab** tại cổng **6379**. Các lệnh tạo/xóa key với tiền tố **lab:hash:**; không dùng trên dữ liệu production. Đổi host/port, cơ chế TLS/xác thực theo môi trường thật.

### Bước 1 — Khởi tạo và đọc một entity theo schema 2

~~~bash
redis-cli -p 6379 DEL lab:hash:entity:42
redis-cli -p 6379 HSET lab:hash:entity:42 _schema 2 _rev 1 display_name An city "Ha Noi"
redis-cli -p 6379 HGETALL lab:hash:entity:42
redis-cli -p 6379 HMGET lab:hash:entity:42 _schema _rev display_name city
~~~

Kỳ vọng Hash chứa đúng **_schema=2**, **_rev=1**, **display_name=An**, **city=Ha Noi**. Thứ tự cặp field/value từ HGETALL không phải hợp đồng ứng dụng nên không dựa vào thứ tự đó; HMGET trả theo thứ tự field đã yêu cầu.

### Bước 2 — Partial update trên Hash không dùng revision

Dùng một Hash khác để minh họa các phép cập nhật đơn giản, tránh vi phạm hợp đồng CAS của entity ở bước 1:

~~~bash
redis-cli -p 6379 HSET lab:hash:partial:42 name An city "Ha Noi"
redis-cli -p 6379 HSET lab:hash:partial:42 city Hue
redis-cli -p 6379 HGET lab:hash:partial:42 name
redis-cli -p 6379 HGET lab:hash:partial:42 city
redis-cli -p 6379 HSETNX lab:hash:partial:42 locale vi-VN
redis-cli -p 6379 HSETNX lab:hash:partial:42 locale en-US
redis-cli -p 6379 HDEL lab:hash:partial:42 city
redis-cli -p 6379 HEXISTS lab:hash:partial:42 city
~~~

HSET cập nhật **city** nhưng giữ **name**. HSETNX locale chỉ thêm field lần đầu; lần thứ hai trả 0. HDEL xóa city và HEXISTS trả 0. Nếu thay HDEL bằng HSET city **""**, HEXISTS sẽ trả 1 vì field vẫn tồn tại.

### Bước 3 — Cập nhật entity theo CAS

Chạy script Lua dưới dạng một dòng ở terminal, kết hợp điều kiện revision và ghi **trong cùng lượt gọi Redis**:

~~~bash
redis-cli -p 6379 EVAL "local s=redis.call('HGET',KEYS[1],'_schema'); if s~='2' then return -3 end; local v=redis.call('HGET',KEYS[1],'_rev'); if not v then return -2 end; if v~=ARGV[1] then return 0 end; local n=tonumber(v); if not n or n<1 or n>=1000000000000 then return -2 end; redis.call('HSET',KEYS[1],'display_name',ARGV[2],'city',ARGV[3],'_rev',tostring(n+1)); return 1" 1 lab:hash:entity:42 1 Binh Hue
redis-cli -p 6379 HMGET lab:hash:entity:42 _rev display_name city
~~~

Lần đầu kỳ vọng trả **1**, và HMGET cho **2, Binh, Hue**. Nếu chạy lại **cùng EVAL với expected revision 1**, script trả **0** và không ghi lần nữa vì **_rev** đã là 2. Nếu muốn cập nhật tiếp, ứng dụng phải đọc lại revision mới và đánh giá điều kiện nghiệp vụ trước khi dùng expected revision 2.

### Bước 4 — Thực hiện migration một Hash cũ

~~~bash
redis-cli -p 6379 HSET lab:hash:legacy:43 _schema 1 _rev 4 name Lan city "Ha Noi"
redis-cli -p 6379 HGETALL lab:hash:legacy:43
~~~

Sau đó dùng script migration rút gọn, giữ field cũ trong giai đoạn tương thích:

~~~bash
redis-cli -p 6379 EVAL "local s=redis.call('HGET',KEYS[1],'_schema'); if not s then return -1 end; if s=='2' then return 0 end; if s~='1' then return -2 end; local v=redis.call('HGET',KEYS[1],'_rev'); local name=redis.call('HGET',KEYS[1],'name'); if not v or not name then return -3 end; if v~=ARGV[1] then return -4 end; local n=tonumber(v); if not n or n<1 or n>=1000000000000 then return -3 end; redis.call('HSET',KEYS[1],'display_name',name,'_schema','2','_rev',tostring(n+1)); return 1" 1 lab:hash:legacy:43 4
redis-cli -p 6379 HGETALL lab:hash:legacy:43
~~~

Kỳ vọng script trả **1**. Sau migration, entity có **_schema=2**, **_rev=5**, field **display_name=Lan** và vẫn giữ **name=Lan** để hỗ trợ giai đoạn tương thích. Gọi lại script trả **0** vì schema đã là 2; migration có tính idempotent trong tình huống không có writer cũ tiếp tục thay đổi dữ liệu.

### Bước 5 — Kiểm tra TTL và bộ đếm

~~~bash
redis-cli -p 6379 EXPIRE lab:hash:partial:42 300
redis-cli -p 6379 TTL lab:hash:partial:42
redis-cli -p 6379 HSET lab:hash:partial:42 city DaNang
redis-cli -p 6379 TTL lab:hash:partial:42
redis-cli -p 6379 HINCRBY lab:hash:stats:42 views 1
redis-cli -p 6379 HINCRBY lab:hash:stats:42 views 5
redis-cli -p 6379 HGET lab:hash:stats:42 views
~~~

HSET cập nhật Hash đang tồn tại và **giữ TTL key**. HINCRBY trên Hash stats cho kết quả **1** rồi **6** nếu trước đó field views chưa có. Đây là bộ đếm riêng; không dùng ví dụ này để giả định HINCRBY tự cập nhật **_rev** ở một entity versioned.

### Bước 6 — Dọn dữ liệu lab

~~~bash
redis-cli -p 6379 DEL lab:hash:entity:42 lab:hash:partial:42 lab:hash:legacy:43 lab:hash:stats:42
~~~

DEL trả số key thực sự được xóa. Không dùng FLUSHDB/FLUSHALL để dọn một bài thực hành, và không chạy các lệnh DEL trên Redis chia sẻ dữ liệu thật.

## 12. Hiệu năng, giám sát và vận hành schema migration

### 12.1. Đọc những field cần thiết thay vì đọc toàn bộ Hash lớn

**HGETALL** trả toàn bộ field/value của một Hash. Với Hash nhỏ, đây là cách đơn giản để dựng một entity. Với Hash có hàng chục nghìn field hoặc giá trị lớn, HGETALL có chi phí tỷ lệ với tổng dữ liệu phải lấy, mã hóa và truyền; một lệnh lớn có thể làm độ trễ của các client khác tăng.

Nếu chỉ cần **_schema**, **_rev**, **city** để quyết định cập nhật, sử dụng:

~~~bash
redis-cli -p 6379 HMGET app:user:42 _schema _rev city
~~~

**HMGET** trả những field được yêu cầu, giúp giảm byte phản hồi và tránh tải toàn bộ snapshot không cần thiết. Nếu muốn duyệt một Hash lớn, có thể dùng **HSCAN**:

~~~bash
redis-cli -p 6379 HSCAN app:user:42 0 COUNT 100
~~~

HSCAN trả một cursor và dữ liệu của lượt quét. Ứng dụng phải tiếp tục với cursor mới cho đến khi cursor quay về **0**; **COUNT** chỉ là gợi ý lượng công việc, một lượt có thể trả ít field hoặc không field nào. HSCAN **không** là snapshot nhất quán nếu Hash bị sửa trong lúc duyệt; ứng dụng phải chịu được khả năng gặp phần tử lặp và trạng thái thay đổi.

Nên tách rõ hai mục tiêu:

- **Đọc một entity nhỏ cho nghiệp vụ:** HGETALL hoặc HMGET tùy số field cần thiết.
- **Điều tra/backfill một Hash rất lớn:** HSCAN từng lượt, kiểm soát tải và xử lý lặp; không dùng HGETALL để truyền cả Hash qua mạng chỉ vì thao tác đơn giản hơn.

Một key Hash quá lớn vẫn là một key duy nhất trên một master; Redis Cluster không tự phân tán từng field của nó. Nếu thao tác trên một Hash cực lớn trở thành nút thắt, cân nhắc chia thành nhiều key với ranh giới nghiệp vụ và hash tag phù hợp, hiểu rằng transaction nhiều key có thêm ràng buộc.

### 12.2. Những chỉ số cần theo dõi

| Chỉ số / công cụ | Điều cần biết |
| --- | --- |
| **HLEN key** | Hash hiện có bao nhiêu field |
| **MEMORY USAGE key** | Bộ nhớ Redis sử dụng cho key, hữu ích để phát hiện Hash lớn |
| **TYPE key** | Key có còn là Hash hay bị ghi đè thành kiểu khác |
| **TTL / PTTL key** | Key có sắp hết hạn, đã mất hoặc chưa được gắn TTL hay không |
| **INFO commandstats** | Nhóm lệnh nào thường xuyên hoặc tốn thời gian xử lý |
| **SLOWLOG GET** | Có lệnh xử lý chậm ở server, ví dụ HGETALL rất lớn hay script dài |
| **INFO memory / INFO cpu** | Tải và bộ nhớ chung của instance |
| **Metric ứng dụng: CAS conflict** | Bao nhiêu yêu cầu bị từ chối do revision không khớp |
| **Metric ứng dụng: schema distribution** | Tỷ lệ entity theo từng _schema, số entity còn cần migration |
| **Metric ứng dụng: parse failures** | Field sai kiểu, thiếu hoặc có value không giải mã được |

Một vài lệnh quan sát trên Redis lab:

~~~bash
redis-cli -p 6379 HLEN lab:hash:entity:42
redis-cli -p 6379 MEMORY USAGE lab:hash:entity:42
redis-cli -p 6379 TYPE lab:hash:entity:42
redis-cli -p 6379 INFO commandstats
redis-cli -p 6379 SLOWLOG GET 10
~~~

SLOWLOG không bao gồm toàn bộ thời gian chờ mạng, queue của client hoặc độ trễ trong application. Khi đo hiệu năng cập nhật Hash, cần thêm các phân vị **p50/p95/p99** ở phía Java, thời gian chờ lấy connection và số lần retry/timeout.

### 12.3. Khi tỷ lệ conflict tăng

Conflict không nhất thiết là lỗi hệ thống: một revision CAS hoạt động đúng có thể từ chối nhiều bản vá khi nhiều client cùng sửa một entity nóng. Tuy nhiên, tỷ lệ xung đột cao có thể báo hiệu:

1. Có quá nhiều worker cùng chỉnh một thực thể.
2. Phạm vi revision quá rộng: hai field độc lập vẫn làm invalid snapshot của nhau.
3. Một writer cập nhật quá nhiều field không cần thiết, gây conflict và tăng tải.
4. Dữ liệu cache được rebuild/migrate thường xuyên, đổi revision dù không có thay đổi nghiệp vụ.
5. Client retry dồn dập sau timeout, khiến áp lực lên entity nóng tăng.

Giải pháp có thể gồm chia phần dữ liệu độc lập sang những Hash/key khác, tuần tự hóa công việc theo entity, gộp các cập nhật có thể gộp, điều chỉnh API patch hoặc chấp nhận last-writer-wins ở những field thực sự không cần CAS. Không tắt revision kiểm soát xung đột chỉ để giảm metric conflict khi nghiệp vụ cần bảo toàn cập nhật.

### 12.4. Các lỗi cần phân biệt

| Tình huống | Nhóm lỗi | Hướng xử lý |
| --- | --- | --- |
| **HGET** trả null | Kết quả dữ liệu thông thường | Phân biệt field thiếu và entity thiếu qua metadata/quy tắc API |
| **HSET** trả 0 | Không thêm field mới | Có thể đã cập nhật value, không phải lỗi |
| Script CAS trả 0 | Conflict nghiệp vụ | Đọc lại revision, hợp nhất patch hoặc trả xung đột |
| Script migration trả mã âm | Không đạt điều kiện schema/revision | Chẩn đoán và xử lý entity, tránh vòng retry vô hạn |
| **WRONGTYPE** | Key hiện không phải Hash | Tìm lỗi schema, đụng tên key hoặc thao tác ghi sai |
| **NOAUTH / NOPERM** | Thiếu xác thực hoặc quyền | Sửa ACL/tài khoản, không mở quyền quá rộng |
| **OOM** | Từ chối ghi do cấu hình/tình trạng bộ nhớ | Kiểm tra maxmemory, eviction, payload và dung lượng |
| **MOVED / ASK** | Cập nhật topology Cluster | Dùng cluster-aware client và refresh route |
| Timeout khi chạy CAS | Không biết chắc đã ghi chưa | Xác minh trạng thái; dùng request ID/idempotency trước retry |

Lưu log loại thao tác, mã lỗi, schema version, revision kỳ vọng, kết quả và độ trễ. Tránh log nguyên giá trị field chứa token, thông tin người dùng hoặc dữ liệu nhạy cảm.

## 13. Checklist thiết kế và những nhầm lẫn thường gặp

### 13.1. Bảng lựa chọn nhanh

| Nhu cầu | Lựa chọn | Ghi nhớ |
| --- | --- | --- |
| Sửa một field độc lập | **HSET** | Không xóa các field khác |
| Sửa nhiều field cùng lúc | **Một HSET với nhiều cặp field/value** | Các field được cập nhật trong một lệnh |
| Xóa một thuộc tính | **HDEL** | Không giống lưu chuỗi rỗng |
| Thêm field mặc định nếu thiếu | **HSETNX** | Điều kiện trên field |
| Tăng bộ đếm trong Hash | **HINCRBY** | Nguyên tử với riêng field số nguyên |
| Cập nhật theo snapshot cũ | **WATCH/MULTI/EXEC hoặc Lua CAS** | So sánh revision/expected state rồi ghi |
| Biết entity dùng định dạng nào | **_schema** | Không dùng nó làm revision xung đột |
| Phát hiện writer cạnh tranh | **_rev** | Tăng cùng dữ liệu trên mọi đường ghi liên quan |
| Di chuyển sang định dạng mới | **Migration có kiểm tra _schema/_rev** | Hỗ trợ phiên bản cũ và tiến trình rollout |
| Duyệt Hash lớn | **HSCAN** | Cursor, không phải snapshot |
| Bảo toàn TTL của key Hash | **EXPIRE/TTL và quy tắc tạo mới** | HSET mới không tự gắn TTL |
| Giao dịch trên nhiều Hash trong Cluster | **Hash tag cùng slot** | Không có giao dịch nguyên tử xuyên nhiều master |

### 13.2. Các kết luận sai dễ gặp

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “HSET trả 0 nghĩa là không có gì thay đổi.” | HSET trả số field mới được thêm; ghi đè field cũ thường trả 0. |
| “Hai writer sửa Hash bằng HSET thì luôn an toàn.” | Mỗi lệnh nguyên tử, nhưng hai writer có thể ghi đè nhau hoặc vi phạm bất biến nghiệp vụ. |
| “Cập nhật một field bắt buộc phải HGETALL trước.” | HSET/HGET/HMGET có thể thao tác trực tiếp trên các field cần thiết. |
| “HGET trả null giống field chứa chuỗi rỗng.” | Null biểu thị field/key không có; chuỗi rỗng là value hợp lệ. |
| “Revision và schema version là một.” | _rev theo dõi các lần sửa thực thể; _schema chỉ định định dạng dữ liệu. |
| “WATCH khóa key cho một client.” | WATCH là kiểm soát lạc quan; nó khiến EXEC có thể abort khi key thay đổi. |
| “Lua script lỗi sẽ rollback mọi ghi trước lỗi.” | Redis script không tự rollback các thao tác ghi đã hoàn tất trước lỗi runtime. |
| “Đổi _schema lên 2 là migration xong.” | Field thực tế, reader/writer, chuyển đổi và kiểm chứng phải nhất quán với schema 2. |
| “HSET luôn tạo TTL như SET EX.” | HSET trên key chưa tồn tại có thể tạo Hash không có TTL; cần chính sách hạn dùng riêng. |
| “Các field Hash được chia khắp các master Cluster.” | Một Hash là một Redis key, thuộc một hash slot trên một master. |
| “CAS thành công bảo đảm dữ liệu không mất khi primary chết.” | Replication bất đồng bộ có thể làm mất ghi gần thời điểm failover. |

### 13.3. Câu hỏi tự kiểm tra

1. Vì sao **HSET key city Hue** không làm mất field display_name, nhưng **HSET toàn bộ snapshot cũ** có thể ghi đè dữ liệu vừa được service khác sửa?
2. Một HSET cập nhật ba field có nguyên tử đối với các lệnh khác không? Điều đó có bảo đảm hai request độc lập không mất cập nhật không?
3. Vì sao nên dùng **_schema** và **_rev** riêng thay vì một trường version?
4. WATCH đặt trên key hay từng field? Điều gì xảy ra nếu một writer khác thay field không liên quan trước EXEC?
5. Nếu CAS trả conflict sau một lần timeout, có thể khẳng định worker khác đã sửa entity không?
6. Khi đổi **name** thành **display_name**, vì sao không nên cập nhật **_schema=2** trong một lệnh rồi cập nhật field sau?
7. Điều gì xảy ra với key nếu HDEL xóa field cuối cùng? Cơ chế revision xử lý entity bị xóa rồi tạo lại như thế nào?
8. Tại sao không nên dùng HGETALL cho một Hash cực lớn trên đường yêu cầu latency thấp?
9. Khi một Hash có TTL 300 giây, HSET cập nhật field có làm TTL key mất đi như SET một String thông thường không?
10. Một Hash có một triệu field có được Redis Cluster chia thành nhiều slot để tăng tốc cập nhật không?

**Gợi ý:** (1) HSET một field chỉ đổi field đó, còn ghi snapshot cũ có thể chép lại giá trị stale; (2) một lệnh nguyên tử nhưng request độc lập vẫn có thể xung đột; (3) schema và lịch sử sửa thực thể là hai chiều khác nhau; (4) WATCH theo key, nên có thể abort dù field khác; (5) không, lần thử ban đầu có thể đã thành công; (6) reader có thể thấy schema mới nhưng dữ liệu chưa chuyển; (7) key biến mất, cần generation nếu phân biệt thế hệ; (8) tốn thời gian và kích thước phản hồi; (9) HSET thường giữ TTL key khi key còn tồn tại; (10) không, mỗi Hash là một key/slot.

Điểm cốt lõi của việc thiết kế Redis Hash là **cập nhật đúng phạm vi field, kiểm soát những phụ thuộc giữa các field và tách việc thay đổi dữ liệu khỏi việc thay đổi định dạng dữ liệu**. HSET/HDEL/HINCRBY phù hợp với thao tác đơn giản; revision cùng CAS giúp ngăn ghi đè dựa trên snapshot cũ; schema version và migration tương thích giúp triển khai nhiều phiên bản ứng dụng Java an toàn hơn. Những cơ chế đó chỉ phát huy tác dụng khi mọi writer tuân thủ chung hợp đồng dữ liệu, TTL, xử lý lỗi và quy trình kiểm chứng thực tế.
