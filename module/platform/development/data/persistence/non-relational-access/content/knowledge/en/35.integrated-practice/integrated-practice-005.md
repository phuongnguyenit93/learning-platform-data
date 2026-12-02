# Tạo thao tác Redis có điều kiện với định dạng dữ liệu và chính sách độ bền rõ ràng

## Mục tiêu thực hành

Một lệnh Redis chạy thành công chưa đủ chứng minh rằng thao tác nghiệp vụ đúng. Ứng dụng còn phải biết dữ liệu được mã hóa thế nào, điều kiện cập nhật được kiểm tra ở đâu, khóa hết hạn lúc nào, và kết quả có thể mất trong tình huống nào.

Trong bài thực hành tổng hợp này, ta xây dựng kho **phiếu báo giá tạm thời** cho ứng dụng Java. Redis phù hợp với việc truy cập theo khóa và quản lý thời hạn ngắn. Khi khách hàng chấp nhận báo giá, ứng dụng phải chuyển kết quả sang nơi lưu trữ có chính sách độ bền phù hợp với đơn hàng. Không xem một khóa Redis còn tồn tại là bằng chứng thanh toán hoặc cam kết tồn kho.

Sau bài học, bạn có thể:

- Tạo khóa chỉ khi chưa tồn tại và gắn hạn dùng ngay trong thao tác tạo.
- Cập nhật dựa trên phiên bản đã đọc, phát hiện hai người cùng sửa một báo giá.
- Quy định JSON, kiểu số, token phiên bản và khả năng đọc dữ liệu cũ.
- Phân biệt tính nguyên tử, nhân bản, lưu xuống đĩa và tính nhất quán sau failover.
- Xử lý kết quả không xác định khi kết nối bị ngắt và đo giới hạn mất dữ liệu của cấu hình triển khai.

## 1. Tình huống và hợp đồng nghiệp vụ

Ứng dụng có ba thao tác chính:

| Thao tác | Điều kiện | Kết quả mong muốn |
|---|---|---|
| Tạo báo giá | Khóa chưa tồn tại; thời điểm hết hạn còn ở tương lai | Tạo đúng một giá trị kèm hạn dùng |
| Đọc báo giá | Khóa tồn tại và dữ liệu đọc được | Trả dữ liệu cùng token phiên bản |
| Sửa báo giá | Giá trị hiện tại trùng với bản mà người sửa đã đọc | Thay toàn bộ JSON, giữ nguyên hạn dùng |

Ta thống nhất các quy tắc sau:

1. Mỗi báo giá có mã định danh mới, khó trùng; không tái sử dụng mã của báo giá đã hết hạn.
2. Thời gian sống tối đa là 15 phút. Các lần sửa không kéo dài hạn dùng.
3. Mỗi lần sửa được chấp nhận tạo một `revisionToken` mới. Token của một lần thử phải được giữ nguyên khi gửi lại chính lần thử đó.
4. Các dịch vụ ghi dữ liệu phải đi qua cùng hợp đồng. Quyền Redis không được phát cho trình duyệt hoặc người dùng cuối.
5. Báo giá có thể bị mất trong phạm vi được công bố. Nếu nghiệp vụ không chấp nhận mất dữ liệu, Redis phải được đặt trong một thiết kế có nguồn dữ liệu bền vững phù hợp.

Đây là lựa chọn mô hình key-value trong phạm vi truy cập NoSQL bằng Java. MongoDB có thể phù hợp hơn nếu cần truy vấn các trường linh hoạt và lưu tài liệu lâu dài; Cassandra thường được thiết kế theo mẫu truy vấn phân tán và phân vùng; Neo4j phù hợp với truy vấn quan hệ dạng đồ thị. Trong bài này, đường truy cập chính chỉ là `quoteId`, nên không tạo thêm chỉ mục tìm kiếm cho các trường JSON.

## 2. Thiết kế khóa và định dạng dữ liệu

### 2.1. Quy ước khóa

Ví dụ:

```text
lp:quote:v1:{6e755efd-8757-43ac-a506-c3ef9412d1f0}:value
```

Các thành phần thể hiện ứng dụng, loại dữ liệu, phiên bản hợp đồng khóa và mã báo giá. Cặp dấu `{...}` là hash tag dùng khi chạy Redis Cluster: những khóa có cùng phần trong ngoặc sẽ cùng hash slot. Ví dụ một khóa biên nhận của báo giá này có thể dùng cùng hash tag.

Không dùng một hash tag chung cho mọi báo giá: điều đó sẽ gom tải vào một slot. Phiên bản trong tên khóa cũng không thay thế cho phiên bản schema bên trong dữ liệu.

### 2.2. JSON lưu dưới Redis String

```json
{
  "schemaVersion": 1,
  "quoteId": "6e755efd-8757-43ac-a506-c3ef9412d1f0",
  "creationId": "d7f19144-f61d-45aa-b03a-9070651d5492",
  "revisionToken": "d6b6fa65-57b8-43be-8584-04936439eb63",
  "status": "DRAFT",
  "currency": "VND",
  "amountMinor": "125000",
  "expiresAtEpochMs": 1796014800000
}
```

Thời điểm trong ví dụ chỉ minh họa định dạng; khi chạy phải tạo deadline thực tế ở tương lai.

| Trường | Hợp đồng |
|---|---|
| `schemaVersion` | Số nguyên; phiên bản không hỗ trợ phải được báo lỗi rõ ràng |
| `quoteId` | Trùng định danh trong khóa; bất biến |
| `creationId` | Token bất biến của lần tạo; giúp đối chiếu khi gửi lại yêu cầu tạo |
| `revisionToken` | Token mới cho mỗi lần sửa được chấp nhận |
| `status` | Giá trị thuộc tập trạng thái được API cho phép |
| `currency` | Mã tiền tệ; không tự suy ra từ locale của máy Java |
| `amountMinor` | Chuỗi số nguyên không âm theo đơn vị nhỏ nhất mà nghiệp vụ quy định |
| `expiresAtEpochMs` | Số mili giây Unix, bất biến trong vòng đời báo giá |

Với VND, nghiệp vụ trong ví dụ quy định một đơn vị lưu trữ là một đồng. Với tiền tệ khác, quy tắc đơn vị phải được khai báo riêng. Không dùng `double` để tính tiền. Java có thể chuyển `amountMinor` thành `BigInteger` hoặc kiểu số nguyên có kiểm tra giới hạn; khi tính theo tỷ lệ phải quy định cách làm tròn.

Quy ước bổ sung:

- Mã hóa UTF-8; kích thước tối đa của **toàn bộ JSON đã mã hóa** là 64 KiB.
- Không đưa tên lớp Java hoặc đối tượng Java serialization vào dữ liệu dùng chung giữa các dịch vụ.
- Không dựa vào thứ tự trường JSON để xác định tính tương đương nghiệp vụ.
- Reader xử lý trường tùy chọn theo quy tắc tương thích; trường bắt buộc thiếu hoặc schema chưa hỗ trợ phải tạo lỗi dữ liệu, không giả thành “không tìm thấy”.
- Writer bảo toàn các trường bất biến và kiểm tra chuyển trạng thái hợp lệ trước khi gửi lệnh Redis.

Ta sẽ dùng so sánh toàn bộ chuỗi JSON cho CAS. Vì vậy reader cần giữ lại **chuỗi gốc đã đọc** để làm điều kiện cập nhật. Không parse rồi serialize lại bản cũ: thay đổi khoảng trắng hoặc thứ tự trường cũng tạo chuỗi khác. Phần payload mới được serialize một lần và giữ nguyên trong các lần thử lại của cùng thao tác.

## 3. Vì sao đọc rồi ghi thông thường làm mất cập nhật?

Giả sử A và B cùng đọc phiên bản `r1`:

```text
A đọc r1                  B đọc r1
A tính báo giá mới         B tính báo giá mới
A SET giá trị r2
                          B SET giá trị r3
```

B đã ghi đè kết quả của A mặc dù B chưa từng đọc `r2`. Việc từng lệnh `GET` hoặc `SET` là nguyên tử không làm toàn bộ chuỗi xử lý này trở thành một thao tác có điều kiện.

Một số lựa chọn thường gặp:

| Cách làm | Điều kiện thật sự được kiểm tra | Giới hạn |
|---|---|---|
| `SET ... NX` | Khóa chưa tồn tại | Phù hợp tạo mới, không kiểm tra phiên bản đã đọc |
| `SET ... XX` | Khóa đang tồn tại | Vẫn có thể ghi đè phiên bản mới của người khác |
| `WATCH` và `MULTI`/`EXEC` | Khóa được theo dõi không bị thay đổi trước `EXEC` | Phải xử lý giao dịch bị hủy và quản lý kết nối đúng |
| Lua với so sánh rồi ghi | Giá trị hiện tại đúng bằng giá trị kỳ vọng | Cần giới hạn thời gian chạy và quy định rõ kết quả |

Bài này chọn Lua cho thao tác cập nhật một khóa. Không cần dựng thêm distributed lock chỉ để thực hiện phép so sánh rồi ghi này.

## 4. Tạo mới: điều kiện tồn tại và hạn dùng đi cùng nhau

Mẫu cơ bản:

```redis
SET lp:quote:example "payload" NX PX 900000
```

Lệnh gắn giá trị và TTL trong cùng một thao tác. Không tách thành `SETNX` rồi `PEXPIRE`: nếu tiến trình chết giữa hai lệnh, khóa có thể tồn tại mà không có hạn dùng.

Với báo giá, deadline phải cố định qua các lần thử lại. Nếu mỗi lần gửi lại đều cấp thêm 15 phút, một yêu cầu cũ có thể vô tình sống lâu hơn hợp đồng. Ta dùng thời điểm hết hạn tuyệt đối `PXAT` và script kiểm tra thời điểm theo đồng hồ Redis.

Triển khai cần hỗ trợ `PXAT` và `KEEPTTL`; kiểm tra khả năng này với phiên bản Redis và môi trường triển khai đã chọn trước khi áp dụng mã. Không âm thầm bỏ tùy chọn khi môi trường chưa hỗ trợ.

### 4.1. Lua tạo báo giá

```lua
-- KEYS[1]: khóa báo giá
-- ARGV[1]: JSON đã serialize
-- ARGV[2]: expiresAtEpochMs, chuỗi chữ số thập phân

local maxBytes = 65536
local maxLifetimeMs = 900000

if #ARGV[1] == 0 or #ARGV[1] > maxBytes then
    return 'INVALID_SIZE'
end

if not string.match(ARGV[2], '^%d+$') then
    return 'INVALID_DEADLINE'
end

local deadline = tonumber(ARGV[2])
local serverTime = redis.call('TIME')
local nowMs = tonumber(serverTime[1]) * 1000
    + math.floor(tonumber(serverTime[2]) / 1000)

if not deadline or deadline <= nowMs then
    return 'EXPIRED'
end

if deadline > nowMs + maxLifetimeMs then
    return 'DEADLINE_TOO_FAR'
end

local result = redis.call(
    'SET', KEYS[1], ARGV[1], 'NX', 'PXAT', ARGV[2]
)

if result then
    return 'CREATED'
end

return 'EXISTS'
```

`TIME` và các phép tính ở đây chỉ phục vụ deadline mili giây trong phạm vi hiện tại; không dùng Lua number để xử lý số tiền lớn hoặc bộ đếm 64 bit tùy ý. Giá trị `expiresAtEpochMs` trong JSON và đối số thứ hai phải do cùng một đối tượng đã được kiểm tra tạo ra.

Script chỉ có một lệnh ghi, ở cuối sau các kiểm tra. Redis không cho các lệnh từ client khác chen vào giữa phần kiểm tra và lệnh ghi của script. Điều này bảo vệ điều kiện tạo mới trên node đang xử lý khóa; nó không tự tạo thêm cam kết về đĩa hoặc failover.

### 4.2. Ý nghĩa của kết quả tạo

- `CREATED`: Redis đã thực hiện lệnh tạo trong lần gọi này.
- `EXISTS`: khóa đã có giá trị; cần đọc và đối chiếu hợp đồng, không mặc định đây là cùng yêu cầu.
- `EXPIRED`: deadline đã qua; không tự gia hạn để tiếp tục một yêu cầu cũ.
- `INVALID_SIZE`, `INVALID_DEADLINE`, `DEADLINE_TOO_FAR`: yêu cầu không hợp lệ; sửa yêu cầu hoặc cấu hình thời gian, không retry mù quáng.

Nếu nhận `EXISTS`, API có thể đọc JSON và đối chiếu `creationId` bất biến để nhận diện một lần tạo đã được thực hiện trước đó. Phải kiểm tra cả định danh và nội dung nghiệp vụ mà yêu cầu tạo cam kết; cùng một token nhưng payload khác là lỗi sử dụng token.

TTL giới hạn cả khoảng thời gian đối chiếu. Sau khi khóa hết hạn, sự vắng mặt của khóa không chứng minh rằng thao tác tạo chưa từng thành công.

## 5. Cập nhật bằng CAS và giữ nguyên hạn dùng

CAS là compare-and-set: chỉ ghi nếu giá trị hiện tại vẫn đúng bằng giá trị mà client đã đọc.

### 5.1. Lua cập nhật

```lua
-- KEYS[1]: khóa báo giá
-- ARGV[1]: nguyên chuỗi JSON đọc được trước đó
-- ARGV[2]: nguyên chuỗi JSON mới

local maxBytes = 65536

if #ARGV[1] == 0 or #ARGV[1] > maxBytes
    or #ARGV[2] == 0 or #ARGV[2] > maxBytes then
    return 'INVALID_SIZE'
end

local current = redis.call('GET', KEYS[1])
if not current then
    return 'MISSING'
end

if current ~= ARGV[1] then
    return 'CONFLICT'
end

local remainingMs = redis.call('PTTL', KEYS[1])
if remainingMs == -1 then
    return 'TTL_REQUIRED'
end

if remainingMs <= 0 then
    return 'MISSING'
end

redis.call('SET', KEYS[1], ARGV[2], 'KEEPTTL')
return 'UPDATED'
```

`KEEPTTL` giữ nguyên thời điểm hết hạn của khóa. Chỉ ghi `SET key value` sẽ làm mất TTL hiện tại; gắn lại `PX 900000` sẽ kéo dài hạn dùng. Cả hai đều sai hợp đồng của báo giá này.

`PTTL` có các kết quả đặc biệt:

| Kết quả | Diễn giải trong bài |
|---|---|
| `-2` | Khóa không còn tồn tại |
| `-1` | Khóa tồn tại nhưng không có hạn dùng; vi phạm chính sách dữ liệu |
| `0` hoặc số dương rất nhỏ | Sắp hết hạn; ứng dụng không nên kỳ vọng còn đủ thời gian cho bước nghiệp vụ tiếp theo |

Nếu khóa sai kiểu dữ liệu, `GET` tạo lỗi Redis. Đây là lỗi hợp đồng dữ liệu hoặc nhầm namespace, không phải `MISSING`. Giữ riêng lỗi này để phát hiện việc một thành phần khác ghi Hash/List vào vùng khóa String.

Script so sánh chuỗi nguyên vẹn; script không xác thực schema JSON hoặc quyền của người dùng. API Java chịu trách nhiệm parse, validate, kiểm tra quyền và xây payload mới. Nếu nhiều ứng dụng có quyền ghi trực tiếp cùng namespace, tất cả phải tuân thủ hợp đồng hoặc cần một lớp dịch vụ thống nhất làm điểm ghi.

### 5.2. Token phiên bản và hiện tượng quay lại giá trị cũ

Nếu payload chỉ chứa trạng thái nghiệp vụ, một chuỗi có thể đổi từ A sang B rồi trở về A. Client giữ A sẽ không biết đã có thay đổi ở giữa. Đây là vấn đề thường gọi là ABA.

Mỗi lần sửa hợp lệ phải tạo `revisionToken` mới và không tái sử dụng token cũ. Ngay cả khi giá tiền trở lại số trước đó, chuỗi JSON vẫn khác vì token khác. UUID ngẫu nhiên phù hợp khi chấp nhận xác suất trùng cực nhỏ; nếu yêu cầu chứng minh thứ tự hoặc không trùng tuyệt đối, cần một cơ chế cấp phiên bản đáp ứng yêu cầu đó.

Một lần retry của cùng thao tác giữ nguyên payload mới và token mới đã tạo. Không cấp token khác cho mỗi lần gửi qua mạng, vì như vậy không còn nhận diện được cùng một lần thử logic.

### 5.3. Nguyên tử không có nghĩa là rollback

Lua chặn việc xen kẽ lệnh từ client khác trong lúc script chạy. Nhưng nếu script đã ghi rồi gặp lỗi ở lệnh sau, các lần ghi trước đó không tự được rollback như một giao dịch cơ sở dữ liệu có cơ chế hoàn tác.

Hai script trên cố ý kiểm tra trước và chỉ có một lệnh ghi ở cuối. Khi mở rộng sang nhiều khóa, phải phân tích cả trường hợp lỗi giữa chừng, giới hạn tài nguyên và quy tắc cùng hash slot. Không suy ra rằng mọi script nhiều lệnh đều có tính chất “thành công toàn bộ hoặc không thay đổi gì”.

## 6. Gọi từ Java với Lettuce

Ví dụ dưới đây thể hiện phần truy cập Redis. `CREATE_LUA` và `UPDATE_LUA` là hai chuỗi nhiều dòng chứa nguyên script ở trên. Ứng dụng thực tế phải cung cấp cấu hình dependency Lettuce, JSON mapper và validator tương ứng với bộ thư viện đang dùng.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

public final class QuoteStore implements AutoCloseable {
    private static final int MAX_BYTES = 65_536;

    private final StatefulRedisConnection<String, String> connection;
    private final RedisCommands<String, String> commands;
    private final String createLua;
    private final String updateLua;

    public QuoteStore(RedisClient client, String createLua, String updateLua) {
        this.connection = client.connect();
        this.commands = connection.sync();
        this.createLua = createLua;
        this.updateLua = updateLua;
    }

    private static String key(UUID quoteId) {
        return "lp:quote:v1:{" + quoteId + "}:value";
    }

    private static void checkSize(String value) {
        if (value == null) {
            throw new IllegalArgumentException("JSON is required");
        }
        int bytes = value.getBytes(StandardCharsets.UTF_8).length;
        if (bytes == 0 || bytes > MAX_BYTES) {
            throw new IllegalArgumentException("Invalid UTF-8 payload size");
        }
    }

    public synchronized String readRaw(UUID quoteId) {
        return commands.get(key(quoteId));
    }

    public synchronized String create(
            UUID quoteId, String newJson, long expiresAtEpochMs) {
        checkSize(newJson);
        return commands.eval(
            createLua,
            ScriptOutputType.VALUE,
            new String[] {key(quoteId)},
            newJson,
            Long.toString(expiresAtEpochMs)
        );
    }

    public synchronized String compareAndSet(
            UUID quoteId, String expectedRawJson, String newJson) {
        checkSize(expectedRawJson);
        checkSize(newJson);
        return commands.eval(
            updateLua,
            ScriptOutputType.VALUE,
            new String[] {key(quoteId)},
            expectedRawJson,
            newJson
        );
    }

    @Override
    public synchronized void close() {
        connection.close();
    }
}
```

`RedisClient` nên được quản lý ở phạm vi vòng đời ứng dụng và được `shutdown()` khi ứng dụng dừng. Ví dụ dùng kết nối tới Redis đơn lẻ hoặc endpoint primary thích hợp; với Redis Cluster cần dùng client và cơ chế định tuyến Cluster tương ứng. Việc tên khóa có hash tag không tự biến `RedisClient` thành Cluster client.

Lettuce cho phép nhiều cách dùng kết nối; việc đồng bộ các phương thức ở đây chỉ để ví dụ có luồng truy cập rõ ràng. `synchronized` không phải cơ chế chống tranh chấp giữa các instance Java. Điều kiện thực sự được kiểm tra trong Redis.

Luồng ứng dụng khi sửa:

```text
1. GET và giữ nguyên raw JSON.
2. Parse raw JSON; kiểm tra schema, quoteId, deadline và quyền sửa.
3. Kiểm tra chuyển trạng thái; tính số tiền bằng quy tắc nghiệp vụ.
4. Tạo JSON mới với revisionToken mới, giữ creationId và deadline cũ.
5. Gọi compareAndSet(raw cũ, raw mới).
6. UPDATED -> áp dụng chính sách xác nhận độ bền.
   CONFLICT -> trả xung đột hoặc đọc lại rồi tính lại nghiệp vụ.
   MISSING -> báo hết hạn/không tìm thấy theo hợp đồng API.
   TTL_REQUIRED -> ghi nhận lỗi chính sách dữ liệu để xử lý.
```

Không bắt mọi ngoại lệ rồi chuyển thành “không tồn tại”. Timeout, mất kết nối, lỗi phân quyền, sai kiểu dữ liệu và thiếu khóa có ý nghĩa khác nhau.

## 7. Chính sách độ bền cần trả lời những gì?

Độ bền không phải một nút bật/tắt duy nhất. Trước khi chọn cấu hình, hãy ghi rõ:

- Mất bao nhiêu báo giá đã xác nhận là chấp nhận được, trong sự cố nào?
- Khi primary chết, dữ liệu nào có thể còn trên replica được chọn để thay thế?
- Khi toàn bộ cụm khởi động lại, dữ liệu có thể được phục hồi từ đâu?
- Bao lâu hệ thống khôi phục được dịch vụ, và việc đó đã được đo chưa?
- Khi không đủ mức xác nhận yêu cầu, API trả kết quả gì?

### 7.1. Phân biệt các lớp bảo đảm

| Cơ chế | Giải quyết phần nào | Không tự bảo đảm điều gì |
|---|---|---|
| Script Lua | Kiểm tra và ghi không bị client khác chen giữa trên node thực thi | Không tự lưu xuống đĩa hoặc bảo vệ mọi tình huống failover |
| Replica | Có thêm bản sao dữ liệu khi replication tiến triển | Không mặc định mọi ghi đã được xác nhận đều có trên mọi replica |
| `WAIT` | Chờ một số replica xác nhận đã nhận các ghi trước đó của kết nối | Không biến Redis thành hệ thống đồng thuận mạnh; không xác nhận fsync trên đĩa |
| RDB | Khôi phục từ snapshot đã tạo thành công | Các ghi sau snapshot có thể bị mất |
| AOF | Ghi nhật ký để phát lại khi phục hồi | Mức mất dữ liệu phụ thuộc chính sách fsync và các lớp bên dưới |
| TTL | Kết thúc vòng đời logic của khóa | Không phải một cơ chế lưu trữ bền vững |

Nếu chỉ lưu trong bộ nhớ, việc mất toàn bộ các bản sao đang giữ dữ liệu có thể làm mất toàn bộ báo giá đang sống. Có replica giúp chịu một số sự cố, nhưng không thay thế kế hoạch khôi phục và lưu trữ lâu dài.

### 7.2. Ví dụ cấu hình cần được kiểm chứng

Một môi trường thử nghiệm có thể bắt đầu từ:

```conf
appendonly yes
appendfsync everysec
maxmemory-policy noeviction
```

Ý nghĩa cần được ghi cùng cấu hình:

- AOF được bật để phục hồi từ nhật ký.
- `everysec` thường được mô tả bằng cửa sổ mất dữ liệu khoảng một giây trong một số sự cố, nhưng không phải cam kết tuyệt đối “không bao giờ mất quá một giây”. Hành vi còn phụ thuộc lịch fsync, thiết bị lưu trữ và loại sự cố.
- `noeviction` tránh chủ động loại bỏ một báo giá còn hạn để nhường bộ nhớ. Khi thiếu bộ nhớ, thao tác cần cấp phát có thể thất bại; ứng dụng phải xử lý lỗi và hệ thống phải có dung lượng dự phòng.

Đây là ví dụ để thực hành, không phải mặc định phù hợp mọi hệ thống. Nếu chọn eviction cho cache, API phải chấp nhận rằng dữ liệu có thể biến mất trước TTL. Nếu chọn `appendfsync always`, cần đo chi phí ghi trên phần cứng thực tế và vẫn phân tích sự cố lưu trữ; không mô tả nó là bảo đảm tuyệt đối trước mọi hỏng hóc.

### 7.3. Dùng WAIT đúng nghĩa

Ví dụ sau là hai bước liên tiếp trên **cùng một kết nối tới primary đã nhận ghi**:

```redis
EVAL "...script cập nhật..." 1 lp:quote:example "old" "new"
WAIT 1 200
```

Lệnh thứ hai chờ tối đa khoảng thời gian cấu hình cho ít nhất một replica xác nhận replication của các ghi trước đó trên kết nối. Trong Lettuce, API tương ứng thường được gọi qua `waitForReplication`; phải đối chiếu chữ ký với phiên bản driver được dự án chọn.

Trong Redis Cluster, cần bảo đảm `WAIT` được gửi tới đúng kết nối/node đã nhận ghi, không gửi tùy ý qua một node khác. Không đặt `WAIT` trong script rồi kỳ vọng nó chặn như một bước chờ riêng bên ngoài.

Các điểm xử lý bắt buộc:

1. Chỉ diễn giải kết quả cập nhật sau khi biết script trả `UPDATED` hoặc tạo trả `CREATED`.
2. Nếu `WAIT 1 200` trả `0`, thao tác ghi **vẫn có thể đã thành công** trên primary. Đây là thiếu xác nhận replication, không phải rollback.
3. Nếu kết nối đứt giữa hai bước, kết quả replication không xác định. Kết nối mới không tiếp nối lịch sử ghi của kết nối cũ để đưa ra cùng một chứng nhận.
4. Dù `WAIT` đạt số lượng yêu cầu, failover vẫn cần được phân tích theo chính sách chọn replica và trạng thái hệ thống; không công bố linearizability chỉ từ lệnh này.
5. `WAIT` không thay thế chính sách fsync. Nếu môi trường có cơ chế xác nhận AOF riêng và bạn dùng nó, phải kiểm tra điều kiện hỗ trợ và chính xác ý nghĩa xác nhận.

Một hợp đồng API có thể phân biệt `APPLIED`, `APPLIED_REPLICATION_ACKED` và `OUTCOME_UNKNOWN`. Đặt tên cho mức xác nhận đúng với bằng chứng thực tế; tránh dùng một cờ `durable=true` cho nhiều cấu hình có ý nghĩa khác nhau.

## 8. Timeout, retry và kết quả không xác định

### 8.1. Lệnh có thể đã chạy dù Java nhận lỗi

```text
Java gửi CAS -> Redis ghi thành công -> kết nối đứt -> Java không nhận UPDATED
```

Retry một lệnh ghi sau lỗi mạng không đồng nghĩa thao tác đầu tiên chưa chạy. Đây là lý do cần token của thao tác và payload bất biến trong lần thử lại.

Sau timeout của CAS:

| Giá trị đọc lại từ primary | Có thể kết luận gì? |
|---|---|
| Chuỗi đúng bằng payload mới, có revisionToken của lần thử | Phiên bản do lần thử này tạo đang hiện diện tại thời điểm đọc |
| Chuỗi đúng bằng bản kỳ vọng cũ | Có thể thử lại cùng CAS; điều kiện vẫn sẽ được kiểm tra nguyên tử |
| Một phiên bản khác | Có xung đột hoặc đã có cập nhật tiếp; chưa đủ bằng chứng nói lần thử trước chưa từng thành công |
| Không có khóa | Có thể hết hạn, bị mất sau failover hoặc chưa từng tạo; không đủ để kết luận lịch sử |

Đọc từ replica có thể thấy dữ liệu chưa cập nhật. Khi đối chiếu kết quả một lần ghi vừa bị timeout, dùng primary phù hợp với tuyến ghi và vẫn tôn trọng giới hạn của failover.

Nếu một ghi từng thành công rồi bị mất sau failover, đọc lại không thể tái dựng điều đã mất. Token giúp đối chiếu dữ liệu đang có; token không tự tạo ra lịch sử bền vững.

### 8.2. Khi cần trả lời chắc chắn cho yêu cầu cũ

Nếu API phải trả lại kết quả của một thao tác ngay cả sau nhiều lần sửa tiếp theo, cần giữ biên nhận theo `operationId` trong một khoảng thời gian đã công bố. Biên nhận phải chứa định danh yêu cầu, dấu vết payload và kết quả đã ghi nhận.

Khi mở rộng Lua để ghi cả dữ liệu và biên nhận:

- Các khóa liên quan phải cùng hash slot khi dùng Redis Cluster.
- Kiểm tra biên nhận và payload trước khi thực hiện thao tác; cùng operationId nhưng yêu cầu khác phải bị từ chối.
- Chọn TTL biên nhận dài hơn cửa sổ retry cần hỗ trợ; đừng tuyên bố idempotency vô thời hạn khi biên nhận có hạn.
- Phân tích lỗi script sau lần ghi đầu tiên vì Lua không tự rollback các ghi đã thực hiện.
- Áp dụng chính sách độ bền cho cả biên nhận; một biên nhận mất cùng dữ liệu không cung cấp bảo đảm mạnh hơn.

Nếu kết quả cần tồn tại qua vòng đời báo giá hoặc là chứng cứ tài chính, lưu biên nhận vào nơi lưu trữ bền vững phù hợp. Việc cập nhật Redis và cơ sở dữ liệu khác là bài toán nhiều hệ thống; không có giao dịch nguyên tử xuyên hai nơi chỉ nhờ gọi hai API liên tiếp.

### 8.3. Chính sách retry có giới hạn

Retry lỗi kết nối tạm thời với số lần tối đa, deadline toàn yêu cầu và khoảng chờ có jitter. Một lần retry dùng lại operationId, payload và deadline ban đầu.

Không tự động retry vô hạn các kết quả sau:

- `CONFLICT`: đọc lại và tính lại nghiệp vụ hoặc trả xung đột cho người dùng.
- `EXPIRED`/`MISSING`: xử lý vòng đời báo giá, không âm thầm tạo lại dữ liệu cũ.
- `TTL_REQUIRED`, sai kiểu hoặc schema không hỗ trợ: lỗi dữ liệu/chính sách cần điều tra.
- Lỗi ACL hoặc thiếu bộ nhớ: cần xử lý cấu hình/dung lượng, không tạo bão retry.

## 9. Tính nhất quán, mở rộng và giới hạn vận hành

### 9.1. Ranh giới nguyên tử

Hai client cùng CAS trên cùng một giá trị kỳ vọng: nhiều nhất một phép thay đổi từ giá trị ấy sang một giá trị mới được chấp nhận, miễn là mọi writer tuân thủ hợp đồng token và dữ liệu không bị quay về bản cũ.

Điều này không đồng nghĩa với giao dịch giữa nhiều báo giá, cập nhật tồn kho và tạo đơn hàng trong một bước. Nếu nghiệp vụ chấp nhận báo giá kéo theo trừ tồn kho, phải thiết kế ranh giới giao dịch và quá trình phục hồi riêng.

### 9.2. Script ngắn và khóa nóng

Lua phải chạy nhanh vì script dài làm chậm xử lý lệnh khác trên node. Giới hạn 64 KiB giúp giữ chi phí truyền và so sánh hữu hạn, nhưng vẫn phải đo p95/p99 với dữ liệu và tải thực tế.

Không quét toàn bộ namespace hoặc xử lý danh sách không giới hạn trong script. Nếu một báo giá bị sửa liên tục bởi rất nhiều client, nó vẫn là khóa nóng; thêm shard không tự chia nhỏ tính tranh chấp của cùng một khóa.

### 9.3. Bảo mật và quan sát

Cấu hình TLS và ACL theo môi trường; chỉ cấp quyền các lệnh cần thiết và namespace phù hợp. Script không phải cách vượt ACL: tài khoản thực thi vẫn cần quyền cho các lệnh được gọi.

Theo dõi ít nhất:

- Độ trễ tạo/đọc/CAS và tỉ lệ timeout.
- Số lượng `CONFLICT`, `MISSING`, `TTL_REQUIRED` và lỗi kiểu/schema.
- Số lần thiếu replica ack theo chính sách xác nhận đã chọn.
- Bộ nhớ, lỗi thiếu bộ nhớ, eviction nếu có và trạng thái persistence/replication.
- Số lần đối chiếu sau timeout cho kết quả không xác định.

Không log toàn bộ JSON hoặc URI kết nối chứa mật khẩu. Có thể log quoteId, operationId, loại kết quả và thời gian; cân nhắc băm định danh nếu chính sách dữ liệu yêu cầu. Không dùng quoteId làm nhãn metric có số lượng giá trị không giới hạn.

## 10. Kịch bản kiểm chứng của bài thực hành

Thực hiện trên môi trường thử nghiệm tách biệt. Không suy ra chất lượng độ bền chỉ từ unit test hoặc từ việc nhận được `OK`.

### 10.1. Điều kiện tạo và cập nhật

| Kịch bản | Cách thử | Kết quả cần quan sát |
|---|---|---|
| Tạo lần đầu | Khóa mới, deadline hợp lệ | `CREATED`; giá trị có hạn dùng |
| Tạo cạnh tranh | Hai client tạo cùng khóa | Một lần `CREATED`; lần còn lại `EXISTS` |
| Deadline đã qua | Gửi deadline trong quá khứ | `EXPIRED`; không có khóa mới |
| Hai người cùng sửa | Cùng raw cũ, hai payload/token mới | Một `UPDATED`, một `CONFLICT` |
| Sửa sau hết hạn | Đợi khóa hết hạn rồi CAS | `MISSING` |
| Khóa không TTL | Trong môi trường thử, tạo cùng khóa mà không gắn TTL | `TTL_REQUIRED`; không bị sửa |
| Khóa sai kiểu | Trong môi trường thử, tạo Hash tại khóa đó | Lỗi kiểu được phân loại, không chuyển thành thiếu khóa |
| JSON có Unicode | Payload chứa tiếng Việt và ký tự nhiều byte | Giới hạn tính theo byte UTF-8, không theo số ký tự |
| Cùng nghiệp vụ, token khác | Giá tiền trở lại giá cũ sau một lần sửa | CAS dùng bản trước đó vẫn bị từ chối |

Để kiểm tra deadline được giữ, đặt một hạn tuyệt đối, đọc `PTTL`, thực hiện CAS rồi đọc lại `PTTL`. TTL sau không được nhảy trở lại 15 phút. Khi so sánh phải tính thời gian đã trôi qua và sai số đo; không yêu cầu hai số TTL bằng nhau tuyệt đối.

### 10.2. Lỗi mạng và khôi phục

1. Ngắt đường phản hồi sau khi đã gửi ghi; quan sát Java nhận timeout và thực hiện đối chiếu bằng token.
2. Làm replica chậm hoặc ngắt replica; kiểm tra thiếu ack không bị báo thành “chưa ghi”.
3. Thử failover trên môi trường có replica; so sánh các yêu cầu đã nhận ack với dữ liệu còn lại sau chuyển primary.
4. Dừng tiến trình Redis rồi khởi động lại với cấu hình persistence đã chọn; ghi nhận dữ liệu phục hồi và thời gian khôi phục.
5. Nếu muốn đánh giá sự cố máy/nguồn điện, dùng môi trường và phương pháp thử phù hợp. Dừng tiến trình không mô phỏng đầy đủ mất điện hoặc mất thiết bị lưu trữ.

Báo cáo cần tách **mục tiêu** với **kết quả đo**. Ví dụ “mục tiêu mất tối đa một giây dữ liệu” chưa phải kết luận nếu chưa kiểm chứng đúng loại sự cố và cấu hình.

## 11. Bài tập hoàn thiện

Hãy hoàn thiện một API Java có ba endpoint hoặc ba phương thức tương ứng tạo, đọc và sửa báo giá. Kết quả nộp gồm:

1. Hợp đồng JSON, quy tắc tương thích schema và giới hạn kích thước.
2. Hai thao tác có điều kiện sử dụng script trên, cùng cách quản lý kết nối và vòng đời client.
3. Bảng ánh xạ kết quả Redis sang kết quả nghiệp vụ, có mục riêng cho kết quả không xác định.
4. Chính sách persistence, replication, eviction và mức xác nhận mà API công bố.
5. Bằng chứng chạy các kịch bản tranh chấp, hết hạn và timeout.
6. Mô tả ranh giới khi chuyển báo giá thành đơn hàng bền vững.

Một lời giải đạt yêu cầu phải giải thích được ba câu hỏi: điều kiện nào được kiểm tra nguyên tử, một kết quả đã xác nhận còn có thể mất trong tình huống nào, và ứng dụng làm gì khi không biết lần ghi trước đã thành công hay chưa. Đó là nền tảng để dùng Redis có trách nhiệm trong một hệ thống Java sử dụng nhiều mô hình lưu trữ NoSQL.