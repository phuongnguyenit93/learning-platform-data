# Redis command input: kiểm soát dữ liệu không tin cậy trước khi gọi lệnh Redis

## 1. Redis có thể gặp injection dù không sử dụng SQL

Redis là một kho dữ liệu key–value, đồng thời cung cấp các kiểu dữ liệu như string, hash, list, set, sorted set và stream. Thao tác Redis thường mang dạng **lệnh + danh sách đối số**, chẳng hạn `GET key`, `SET key value`, `HGET key field` hoặc `ZADD key score member`. Redis không phân tích điều kiện `WHERE` như SQL truyền thống; tuy vậy, ứng dụng vẫn có thể mắc lỗi **NoSQL/command injection** khi biến dữ liệu do người dùng kiểm soát thành **tên lệnh, cấu trúc giao thức, tên khóa không được phép hoặc mã script được thực thi**.

Từ góc độ *Injection Prevention*, cần phân biệt ba tình huống:

1. **Protocol/command injection:** ứng dụng tự tạo một chuỗi lệnh theo Redis inline protocol, hoặc tự dựng RESP sai cách, để dữ liệu chứa dấu phân cách bị hiểu thành một lệnh khác.
2. **Command-selection/argument abuse:** ứng dụng sử dụng một Redis client chuẩn nhưng cho client bên ngoài tùy ý chọn lệnh, key, pattern, subcommand hoặc tác vụ nguy hiểm. Không nhất thiết có lỗi framing; đây vẫn là một lỗi vượt ranh giới tin cậy hoặc phân quyền.
3. **Script injection:** ứng dụng nối dữ liệu thành source Lua/Redis Function, hoặc cho người dùng chọn script/command ngoài chính sách trước khi Redis thực thi.

**Điểm cốt lõi:** Dữ liệu không tin cậy phải đi vào vị trí **đối số dữ liệu** của một thao tác do ứng dụng quyết định, không được biến thành source command/script hoặc quyền hành động. Client Redis chuẩn giúp đóng khung đối số đúng giao thức, nhưng **không thay thế schema validation, authorization, allowlist và Redis ACL**.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt Redis RESP/bulk strings với cách ghép Redis inline command thủ công.
- Giải thích vì sao client truyền các đối số riêng giúp tránh injection qua CRLF, nhưng không tự ngăn việc chọn lệnh hoặc key trái phép.
- Thiết kế API Redis chỉ expose business operation, không expose raw Redis command.
- Xây key namespace từ danh tính đáng tin cậy; kiểm tra schema, TTL, số lượng và quyền truy cập.
- Dùng Lua `EVAL` với source cố định và `KEYS`/`ARGV` thay vì nối dữ liệu thành code.
- Kết hợp Redis ACL, network isolation, secrets và kiểm thử nhiều lớp để giảm thiệt hại.

## 2. Ranh giới tin cậy của một thao tác Redis

Giả sử hệ thống cho người dùng lưu bản nháp. Yêu cầu HTTP chứa `draftId` và `content`. Backend xác thực người dùng, xác định key theo namespace và dùng Redis `SET` để lưu. Điều cần bảo vệ không chỉ là chuỗi `content`, mà là **quyết định ai được thực hiện hành động nào trên key nào**.

```mermaid
flowchart TD
    U["HTTP / queue / webhook: dữ liệu bên ngoài"] --> V["Parse + validate schema và giới hạn"]
    V --> A{"Principal được phép thao tác?"}
    A -->|"Không"| R["Reject trước side effect"]
    A -->|"Có"| K["Dựng key từ principal và ID đã kiểm tra"]
    K --> C["Gọi Redis client với command cố định, args riêng"]
    C --> L["Redis ACL + key pattern + network policy"]
    L --> D[("Redis keyspace")]
    X["Tự ghép raw command / nhận tên command từ client"] -.-> B["Nguy cơ sai ranh giới cú pháp / quyền"]
```

**Ví dụ hợp đồng hợp lý:** API chỉ cho lưu `draftId` là UUID và `content` là chuỗi UTF-8 có giới hạn, với key `draft:user:<userId>:<draftId>`. Trong đó `userId` lấy từ phiên đã xác thực; không tin `userId` hay `tenantId` do request tự khai báo.

**Ví dụ hợp đồng nguy hiểm:** API nhận `command` và `args` rồi gửi thẳng bằng `redis.sendCommand`. Người gọi có thể yêu cầu `DEL` trên key khác, thao tác scan phạm vi rộng hoặc thử các lệnh quản trị tùy ACL của server. Dù driver gửi RESP hợp lệ, backend đã chuyển **quyền chọn hành động Redis** cho nguồn không tin cậy.

## 3. Redis RESP so với chuỗi lệnh inline tự tạo

Redis dùng **Redis Serialization Protocol (RESP)** để trao đổi request/response. Client thư viện thông thường đóng gói từng đối số thành phần có độ dài riêng, cho phép giá trị chứa dấu cách, xuống dòng hay byte tùy ý mà không tự biến thành lệnh khác.

Ví dụ lệnh logic:

```text
SET note "hello world"
```

Trong RESP2, client có thể gửi một mảng ba phần tử, mỗi đối số là bulk string:

```text
*3\r\n
$3\r\nSET\r\n
$4\r\nnote\r\n
$11\r\nhello world\r\n
```

Ký hiệu `\r\n` trong đoạn minh họa biểu diễn byte carriage return và line feed thực tế trên đường truyền. Giá trị `hello world` vẫn là **một đối số có độ dài 11 byte**, không phải nhiều token phân tách bằng dấu cách.

### Lỗi nguy hiểm: tự nối chuỗi Redis inline command

Một chương trình tự mở TCP socket tới Redis rồi gửi dữ liệu như dưới đây có thể sai:

```js
// KHÔNG AN TOÀN: chỉ để minh họa lỗi; không dùng để triển khai.
socket.write("SET " + untrustedKey + " " + untrustedValue + "\r\n");
```

Trong **inline protocol**, khoảng trắng và ký tự xuống dòng có vai trò phân tách. Nếu giá trị do người dùng gửi chứa CRLF được chấp nhận và được nối vào luồng này, dữ liệu có nguy cơ trở thành phần của lệnh kế tiếp. Ví dụ dạng dữ liệu minh họa:

```text
hello
DEL another_key
```

Khi được nối vào cú pháp inline mà không có cơ chế framing đúng, chuỗi có thể tạo nhiều dòng lệnh. Tác động thực tế còn tùy cách socket được xử lý, trạng thái parser, Redis ACL và quyền trên key. **Không cần thử payload thật trên Redis production** để thấy lỗi thiết kế: chương trình đã để dữ liệu quyết định cấu trúc giao thức.

### Cách đúng: API gửi command và các argument riêng biệt

```js
// Ví dụ node-redis: lệnh cố định, giá trị được client đóng khung thành đối số.
await redis.set("note", untrustedValue);

// API cấp thấp vẫn an toàn về framing khi truyền mảng đối số riêng:
await redis.sendCommand(["SET", "note", untrustedValue]);
```

Ký tự `\r` hoặc `\n` trong `untrustedValue` chỉ là byte của đối số khi thư viện Redis dùng RESP đúng cách. **Nhưng đừng hiểu nhầm:** `sendCommand` vẫn có thể thực hiện lệnh nguy hiểm nếu ứng dụng cho người dùng điều khiển phần tử đầu của mảng hoặc danh sách key. “Không bị protocol injection” không đồng nghĩa “được phép thực hiện mọi command”.

### Không tự dựng RESP bằng độ dài tính thủ công

RESP có quy tắc độ dài byte, không phải số ký tự Unicode. Tự nối `$<length>` và chuỗi dữ liệu từ JavaScript/Java/Python rất dễ sai ở UTF-8, ký tự NUL, newline, chuỗi nhị phân hoặc số lượng phần tử. Một parser được thử nghiệm và một driver Redis được duy trì sẽ phù hợp hơn việc tự viết bộ đóng gói/gỡ gói giao thức.

Đừng chạy URL-decode, HTML-decode hoặc “decode nhiều lần cho sạch” trên đối số Redis chỉ để tránh injection. Decode phải theo **contract của dữ liệu ở boundary**; Redis client sau đó truyền nguyên giá trị đã được xác thực về kiểu và giới hạn.

## 4. Command injection về mặt ngữ nghĩa: Redis client chuẩn vẫn có thể bị lạm dụng

Vấn đề không chỉ là dấu xuống dòng. Xét một API quản trị tiện dụng:

```ts
// KHÔNG AN TOÀN với caller không tin cậy.
async function runRedisCommand(body: {
  command: string;
  args: string[];
}) {
  return redis.sendCommand([body.command, ...body.args]);
}
```

Ở đây Redis driver vẫn gửi các đối số riêng biệt theo RESP. Nhưng endpoint đã trở thành **cổng thực thi lệnh Redis tùy ý** trong phạm vi quyền của credential backend. Nếu role Redis có quyền cao, caller có thể thao tác dữ liệu, thay đổi trạng thái hoặc sử dụng lệnh tốn tài nguyên mà ứng dụng không cho phép.

Phân biệt:

| Loại input do client gửi | Rủi ro | Cách xử lý |
| --- | --- | --- |
| `content` của bản nháp | Chứa ký tự đặc biệt, NUL hoặc CRLF | Kiểm tra kiểu/dung lượng; truyền như đối số dữ liệu qua client chuẩn |
| `draftId` | Trỏ tới key của tài nguyên không được phép | Validate ID; dựng namespace từ principal; authorize tài nguyên |
| `command = "DEL"` | Đổi hành động từ đọc sang xóa | Không expose generic command; chọn thao tác bằng code |
| `key = "admin:session:..."` | Đọc/xóa key ngoài phạm vi | Không chấp nhận raw key; giới hạn namespace và ACL |
| `pattern = "*"` | Mở rộng phạm vi duyệt key, gây tốn tài nguyên hoặc lộ metadata | Không cho raw pattern; giới hạn loại truy vấn, phân trang và quyền |
| `ttl = -1` hoặc TTL rất lớn | Lưu dữ liệu vĩnh viễn, gây sai retention | Validate range và áp dụng chính sách TTL |
| `script` / `functionName` | Quyết định code được chạy trong Redis | Không nhận Lua source; chỉ cho script/function được duyệt |

Nếu sản phẩm thật sự có console quản trị Redis, đây phải là **chức năng quản trị tách biệt**, dùng authentication, authorization, mạng truy cập, audit và chính sách quyền rõ ràng. Không tái sử dụng một endpoint debug chạy trên credential ứng dụng production để phục vụ người dùng.

## 5. Dựng key an toàn và phân quyền theo đối tượng

Redis key là chuỗi byte; dấu hai chấm thường được dùng để phân nhóm theo quy ước, **không phải một ranh giới quyền tự động**. Đặc biệt, key prefix không bảo đảm isolation nếu người dùng được tự chọn toàn bộ key hoặc backend dùng credential có quyền đọc toàn keyspace.

Một key nên được tạo từ các thành phần có nguồn gốc rõ:

```text
draft:user:<authenticated-user-uuid>:<validated-draft-uuid>
```

Các quy tắc cần áp dụng:

1. **Danh tính:** `userId`/`tenantId` lấy từ principal đã xác thực, không từ JSON body, query hoặc message giả mạo.
2. **ID tài nguyên:** validate kiểu, độ dài, format (ví dụ UUID); giới hạn những ký tự có thể khiến key namespace hoặc cách phân tích ID trở nên mơ hồ.
3. **Business authorization:** với tài nguyên lưu trong DB, kiểm tra user/tenant có quyền trên bản ghi trước thao tác Redis; key format đúng chưa chứng minh quyền.
4. **Command mapping:** endpoint đọc dùng `GET`, lưu dùng `SET` với chính sách TTL, xóa dùng `DEL` khi có quyền; không cho input đổi tên lệnh.
5. **Data retention:** áp dụng TTL, kích thước value và quota theo sản phẩm; tránh tạo key không giới hạn.

### Ví dụ TypeScript/Node: lưu bản nháp bằng Redis client

```ts
import { z } from "zod";
import type { RedisClientType } from "redis";

const SaveDraftInput = z.object({
  draftId: z.string().uuid(),
  content: z.string().max(20_000),
}).strict();

type Principal = {
  userId: string; // UUID lấy từ auth middleware, không lấy từ request.
  canSaveDraft: boolean;
};

export async function saveDraft(
  untrustedBody: unknown,
  principal: Principal,
  redis: RedisClientType
): Promise<"SAVED" | "INVALID_INPUT" | "FORBIDDEN"> {
  const parsed = SaveDraftInput.safeParse(untrustedBody);
  if (!parsed.success) return "INVALID_INPUT";
  if (!principal.canSaveDraft) return "FORBIDDEN";

  // Giả định principal.userId đã được auth service chuẩn hóa thành UUID.
  const key = "draft:user:" + principal.userId + ":" + parsed.data.draftId;

  // Lệnh SET do ứng dụng chọn, key/value là hai đối số dữ liệu riêng.
  // EX đặt TTL 10 phút theo chính sách sản phẩm minh họa.
  await redis.set(key, parsed.data.content, { EX: 600 });
  return "SAVED";
}
```

Ví dụ này giả định Redis client đã kết nối, principal được xác thực và `draftId` có thể được người gọi lưu theo quy tắc nghiệp vụ. Nếu draft là tài nguyên đã được tạo và thuộc một owner cụ thể, cần kiểm tra quyền **trên đúng draft đó** trước khi ghi, không chỉ kiểm tra `canSaveDraft` chung. Nếu draft ID có thể va chạm hoặc người dùng khác tạo/đặt tên thay, nên cấp ID phía server hoặc kiểm tra ownership trong authoritative database.

`redis.set` nhận key/value dưới dạng đối số riêng, nên nội dung có dấu cách, xuống dòng hoặc văn bản giống lệnh Redis **không tạo thêm command**. Nhưng nội dung này vẫn có thể chứa HTML hoặc prompt injection: khi đọc lại để render hoặc đưa cho AI, phải áp dụng phòng vệ theo ngữ cảnh downstream.

## 6. Không nên xem Redis key namespace là bằng chứng quyền tuyệt đối

Giả sử ứng dụng có hai tenant nhưng mọi dữ liệu nằm trong cùng một Redis instance. Redis có thể dùng key pattern như `tenant:A:*` để giới hạn quyền cho một credential, nhưng điều đó **chỉ có ý nghĩa khi credential và ACL thực sự được gắn với phạm vi tương ứng**. Nếu một credential chung có quyền `~tenant:*`, Redis không tự biết request hiện tại thuộc tenant A hay B.

Ngay cả khi backend tự tạo key `tenant:` cộng `request.tenantId`, caller vẫn có thể chọn tenant khác nếu ứng dụng không xác thực tham số đó. Cần:

- Derive tenant từ principal hoặc service identity đáng tin cậy.
- Áp dụng quyền trên **tài nguyên** chứ không chỉ kiểm tra key prefix.
- Tách service account/Redis role theo chức năng và môi trường; trong hệ nhiều tenant nhạy cảm, cân nhắc isolation ở tầng credential hoặc hạ tầng nếu mô hình bảo mật yêu cầu.
- Không cho các endpoint truyền thẳng key hay glob pattern vào Redis.
- Kiểm tra các thao tác nhiều key như `MGET`, `MSET`, `DEL` nhiều key, Lua script hoặc transaction: **mọi key tham gia** đều phải thuộc phạm vi được cấp.

**Kết luận của phần này:** Redis key name là định danh và quy ước tổ chức dữ liệu. Quyền truy cập đến từ chính sách backend, Redis ACL, identity và phạm vi tài nguyên đã được kiểm tra; một chuỗi có tiền tố “đúng” không đủ chứng minh caller được phép.

## 7. Lua scripting và Redis Functions: không ghép dữ liệu vào code

Redis hỗ trợ thực thi Lua script thông qua `EVAL`/`EVALSHA`, và Redis Functions trên những phiên bản có tính năng tương ứng. Script là một nguồn **code được server thực thi**. Rủi ro xảy ra khi ứng dụng lấy một chuỗi do người dùng gửi rồi biến nó thành nội dung script hoặc quyết định lệnh Redis mà script sẽ gọi.

### Ví dụ không an toàn: nội suy input vào Lua source

```js
// KHÔNG AN TOÀN: userValue được chèn vào source Lua.
const lua =
  "return redis.call('SET', 'draft:shared', '" + untrustedValue + "')";
await redis.eval(lua, { keys: [], arguments: [] });
```

Trong ví dụ, `untrustedValue` có thể chứa dấu nháy hoặc cú pháp Lua làm thay đổi code được gửi tới Redis. Một client Redis có RESP framing chính xác vẫn không bảo vệ được, vì **script đã bị ứng dụng tự ghép trước khi truyền**. Không dùng `EVAL` để thực hiện script do người dùng tải lên trên một Redis có dữ liệu/credential nhạy cảm, trừ khi có một hệ thống thực thi code được sandbox và cấp quyền đúng thiết kế; việc này vượt xa yêu cầu thông thường của API nghiệp vụ.

### Cách đúng: script cố định, truyền key và value qua KEYS/ARGV

Nếu cần thao tác có điều kiện mang tính nguyên tử, ví dụ xóa một key chỉ khi giá trị hiện tại bằng chuỗi kỳ vọng, dùng source Lua **cố định** và truyền dữ liệu dưới dạng arguments:

```js
// Script do developer sở hữu; không nội suy giá trị người dùng vào code.
const COMPARE_AND_DELETE = [
  "local current = redis.call('GET', KEYS[1])",
  "if current == ARGV[1] then",
  "  return redis.call('DEL', KEYS[1])",
  "end",
  "return 0"
].join("\n");

// key được dựng từ principal + ID được phép và đã validate.
// expectedValue là dữ liệu cần so sánh, không phải code.
const deleted = await redis.eval(COMPARE_AND_DELETE, {
  keys: [authorizedKey],
  arguments: [expectedValue]
});
```

Với node-redis, API `eval` nhận danh sách `keys` và `arguments` trong các phiên bản hỗ trợ cú pháp trên; cần đối chiếu phiên bản client đang sử dụng. Ý nghĩa cần nhớ không phụ thuộc vào phiên bản: **source script cố định**, còn `KEYS` và `ARGV` là vị trí dữ liệu. Script cũng phải chỉ gọi các command được định nghĩa, không lấy tên lệnh từ `ARGV`:

```lua
-- KHÔNG NÊN cho untrusted input quyết định tên command:
return redis.call(ARGV[1], KEYS[1])

-- Có thể kiểm soát nếu command là literal do developer định nghĩa:
return redis.call('GET', KEYS[1])
```

Script gọi lệnh cố định không tự xác minh `KEYS[1]` có thuộc phạm vi được phép. Caller vẫn phải xác định key dựa vào principal và quyền nghiệp vụ. Khi dùng Redis Cluster, việc khai báo key trong `KEYS` và ràng buộc các key của script vào slot/partition đúng quy tắc là yếu tố vận hành cần kiểm tra.

**Lưu ý về quyền:** Cơ chế Redis ACL, kiểm tra command/key được gọi trong script, Redis Functions và giới hạn scripting phụ thuộc phiên bản/cấu hình. Không mặc định mọi trường hợp script đều được giới hạn chính xác như `GET` trực tiếp, cũng không mặc định `EVALSHA` an toàn hơn chỉ vì code có hash. Hãy chỉ cấp quyền scripting khi chức năng cần, audit script được đăng ký, test quyền thực tế và giới hạn tài nguyên của script.

### Script không thay thế authorization

Một Lua script chạy nguyên tử có thể giúp tránh race condition như “đọc rồi so sánh rồi xóa”, nhưng atomicity là **tính chất đồng thời**, không phải kiểm tra ai có quyền. Nếu script được cấp quyền xóa mọi key trong namespace, người gọi nhập `authorizedKey` sai vẫn có thể xóa dữ liệu của người khác nếu backend không kiểm tra.

## 8. Redis ACL và least privilege: giảm phạm vi thiệt hại

**Redis ACL** có thể giới hạn các command được dùng và các key/channel pattern mà một user Redis có thể truy cập, tùy phiên bản và cấu hình. Dịch vụ ứng dụng không nên kết nối bằng credential có toàn quyền quản trị chỉ để gọi `GET` và `SET`.

Với một chức năng bản nháp đơn giản, chính sách mục tiêu có thể là:

| Thành phần | Phạm vi hợp lý |
| --- | --- |
| Redis identity | User riêng cho service bản nháp |
| Command | Chỉ `GET`, `SET`, `DEL` khi thật sự cần |
| Key pattern | `draft:user:*` cho service này |
| Scripting | Không cho `EVAL`/`FCALL` nếu không dùng |
| Quản trị | Không cho `CONFIG`, `ACL`, `FLUSHALL`, `FLUSHDB`, `MODULE` và các lệnh không cần |
| Kết nối | Chỉ từ network/service được phép, có TLS/auth phù hợp |
| Secret | Được cấp/phân phối qua secret manager, có thu hồi và rotation |

Ví dụ **minh họa phần giới hạn command/key của ACL**, không phải cấu hình production hoàn chỉnh:

```text
ACL SETUSER draftsvc reset on ~draft:user:* +get +set +del
```

Sau `reset`, người dùng Redis cần được cấu hình **phương thức xác thực/secret an toàn** trước khi sử dụng; không chạy nguyên mẫu trên nếu chưa có quy trình quản lý password/ACL. Trong Redis, `~draft:user:*` là key pattern, còn `+get`, `+set`, `+del` là những quyền command được cấp. Một key có pattern phù hợp vẫn có thể thuộc user khác: **ACL này giới hạn service theo namespace, không tự bảo đảm per-user authorization** khi nhiều user cùng được phục vụ qua một Redis identity.

Cần audit cả quyền hiệu lực của user sau các ACL selectors, command categories, role kế thừa do hạ tầng (nếu có), và cơ chế ACL key extraction với những lệnh đặc biệt. Redis ACL có khả năng và cú pháp phát triển theo phiên bản; dùng môi trường thử nghiệm tương đương production để xác nhận những command không được phép thực sự bị từ chối.

### Một số hạn chế thường bị bỏ qua

- **Chặn command quản trị không chặn mọi kiểu lạm dụng.** Một service chỉ được `GET`/`SET` vẫn có thể ghi quá nhiều key, giá trị quá lớn hoặc dữ liệu sai nếu backend không đặt quota.
- **Namespace prefix là một tầng, không phải authorization theo record.** Một service có quyền `draft:user:*` có thể đọc/ghi key bản nháp của nhiều user qua chính credential đó. Backend phải kiểm tra principal và ownership.
- **Một Redis credential chung cho nhiều chức năng làm tăng blast radius.** Tách user/instance cho các hệ thống có dữ liệu hoặc mức đặc quyền khác biệt khi phù hợp.
- **ACL không thay thế network boundary.** Không nên để Redis công khai trên Internet. Hạn chế inbound theo mạng, dùng TLS, xác thực và giám sát; chế độ bảo vệ mặc định không phải lý do mở Redis trực tiếp cho người dùng.
- **Không dựa vào đổi tên hoặc vô hiệu hóa một lệnh làm biện pháp duy nhất.** Chính sách quyền, code API và giới hạn mạng phải giải quyết toàn diện những khả năng Redis đang được bật.

## 9. Pattern, scan, collection field và các “mini-language”

Redis không có toán tử truy vấn kiểu MongoDB trong những lệnh `GET`/`SET` cơ bản, nhưng một số đối số vẫn có **ý nghĩa cú pháp riêng**. Dùng client RESP chuẩn ngăn dữ liệu thoát khỏi argument framing, **không làm cho mọi argument đều trở thành văn bản literal**.

### 9.1. Glob pattern trong KEYs/SCAN

Lệnh `KEYS` có thể quét keyspace theo pattern và gây tải đáng kể; Redis khuyến cáo cân nhắc `SCAN` cho nhu cầu duyệt keyspace tăng dần. Tuy nhiên **`SCAN` không phải cơ chế phân quyền**, và `MATCH` là pattern chứ không phải một chuỗi key literal.

Ví dụ code có thiết kế kém:

```js
// KHÔNG NÊN dùng raw pattern do client cung cấp.
const pattern = req.query.pattern;
for await (const key of redis.scanIterator({ MATCH: pattern })) {
  // Có nguy cơ duyệt rộng, đọc metadata ngoài nhu cầu.
}
```

Nếu người dùng truyền `*`, `?` hoặc ký tự glob phù hợp, phạm vi scan có thể khác dự tính. Không nên cung cấp API liệt kê toàn keyspace chỉ vì Redis hỗ trợ. Tốt hơn là dùng index hoặc danh sách ID đã được phân quyền theo user, limit số lượng, thời gian xử lý và số lần gọi; nếu bắt buộc scan, prefix/pattern phải được tạo từ **chính sách cố định và principal**, không lấy nguyên từ user. `COUNT` trong `SCAN` chỉ là gợi ý về công việc của một lượt quét, không phải quota bảo đảm.

### 9.2. Tên field và key trong hash

Với Redis hash, `HSET key field value` truyền ba loại đối số. RESP framing bảo đảm giá trị chứa khoảng trắng vẫn là một đối số, nhưng **tên field là quyết định nghiệp vụ**. Nếu API nhận object rồi chép tất cả thuộc tính thành hash fields, caller có thể cố ghi `role`, `isAdmin`, `balance` hoặc một thuộc tính nhạy cảm.

Đây có thể là **mass assignment / authorization bug**, không nhất thiết là protocol injection. Cách sửa là schema chặt, allowlist tên field, kiểm tra quyền cập nhật mỗi field và không sao chép toàn bộ object từ request xuống Redis.

### 9.3. Query DSL trong Redis modules

Một số Redis modules cung cấp cú pháp truy vấn riêng, chẳng hạn tìm kiếm `FT.SEARCH` với query expression hoặc JSONPath trong thao tác RedisJSON. Khi một đối số là **chuỗi ngôn ngữ truy vấn**, Redis RESP vẫn coi nó là một argument, nhưng **parser của module bên trong có thể diễn giải các ký tự thành toán tử, field selector hoặc biểu thức**.

Vì vậy, nếu ứng dụng hỗ trợ các module này:

- Xác định rõ trường nào là văn bản literal, trường nào là query expression.
- Không ghép raw input vào query DSL của module.
- Dùng cú pháp parameterization/escaping **được chính module và phiên bản hỗ trợ**, hoặc query builder/allowlist biểu thức phù hợp.
- Giới hạn field được tìm, số kết quả, quyền tenant và chi phí query.
- Kiểm thử trực tiếp trên module/dialect đang triển khai.

**Ví dụ phân loại lỗi:** Một chuỗi tìm kiếm tùy ý bị chèn vào biểu thức `FT.SEARCH` có thể thay đổi bộ lọc; đây là **query-language injection**, không phải Redis RESP command injection. Hai lớp kiểm soát khác nhau cần được đặt đúng chỗ.

## 10. Lua, pipeline, transaction và lệnh nhiều key

Một Redis client có thể hỗ trợ pipeline hoặc `MULTI`/`EXEC` để nhóm thao tác. Việc nhóm nhiều command không làm một command trái phép trở nên hợp lệ. Trước khi gửi pipeline, phải kiểm tra quyền **từng thao tác** và **từng key**; những command tạo tác dụng phụ không được thực thi chỉ vì một bước validation trước đó thất bại.

Ví dụ business operation cần thay nhiều key cùng lúc:

```text
Đầu vào: danh sách draftId cần xóa
  ↓
Validate array: số phần tử <= 50, mỗi draftId là UUID
  ↓
Xác minh mọi draft thuộc principal và người dùng có quyền xóa
  ↓
Dựng từng key từ principal + draftId đã xác thực
  ↓
Gọi DEL cho danh sách key được cho phép
```

Một lệnh `DEL` với nhiều key có thể xử lý một tập key, nhưng quyền trên từng key vẫn là trách nhiệm của ứng dụng. Nếu kiểm tra quyền ở database rồi xóa Redis sau đó, cần cân nhắc race condition, transaction, idempotency hoặc version/ownership token tùy mô hình dữ liệu. Redis `MULTI`/`EXEC` giúp thực thi các lệnh theo cơ chế của Redis, không tự đồng bộ authorization với DB ngoài.

### Các hành vi đáng kiểm soát dù không có injection cú pháp

- **`SET` không TTL / TTL quá dài:** lưu dữ liệu nhạy cảm lâu hơn chính sách, tăng chi phí bộ nhớ.
- **`KEYS *` hoặc scan vô hạn:** gây tải hoặc lộ metadata key nằm trong phạm vi role.
- **`HGETALL` / `LRANGE` không giới hạn:** trả dữ liệu quá nhiều hoặc lộ thông tin ngoài nhu cầu.
- **`EVAL` script tốn tài nguyên:** làm chậm Redis; cần audit script và nguồn gọi.
- **`PUBLISH`/`SUBSCRIBE` hoặc streams:** có thể tạo đường phát tán dữ liệu và message không đáng tin; giới hạn channel/topic/stream và quyền subscriber.
- **`FLUSHDB`, `FLUSHALL`, `CONFIG`, `ACL`, `MODULE`:** các khả năng quản trị/phá hủy cần được cách ly khỏi credential runtime thông thường.

Không nên sử dụng mọi Redis command trực tiếp như endpoint công khai. Một API tốt mô tả **ý định nghiệp vụ** (lưu draft, đọc draft, hủy draft) và giữ chi tiết Redis bên trong service.

## 11. Kiểm thử Redis command input theo từng trust boundary

Một bộ kiểm thử tốt cần phân biệt **protocol framing**, **schema và business authorization**, **Redis ACL**, **script/module query** và **tác dụng phụ**. Kiểm thử chỉ dựa vào một mock client có thể xác nhận hàm nào được gọi, nhưng chưa chứng minh Redis server thực tế từ chối lệnh không được cấp quyền.

| Kịch bản | Đầu vào / điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Giá trị chứa xuống dòng | `content = "hello\r\nDEL other_key"` | Lưu thành **một value** với Redis client chuẩn; không có lệnh `DEL` mới |
| Giá trị chứa khoảng trắng, ký tự NUL hoặc Unicode | Chuỗi hỗn hợp trong giới hạn contract | Framing không bị tách; nhận lại đúng dữ liệu khi đọc |
| Payload quá dài | `content` vượt 20.000 ký tự hoặc quota byte | Reject trước lệnh Redis; không ghi key |
| Sai kiểu input | `content` là object, `draftId` là array | Reject theo schema; không ép object thành Redis command |
| Field lạ | JSON chứa `command` hoặc `tenantId` | Reject nếu schema strict; không mở rộng quyền |
| Gọi generic command | Request tự chỉ định `FLUSHALL` hoặc `CONFIG` | Không có endpoint gửi lệnh tùy ý; Redis ACL cũng từ chối |
| Key của người dùng khác | Draft ID trỏ tới tài nguyên thuộc principal khác | Không đọc/ghi/xóa dữ liệu người khác |
| Key raw ngoài namespace | `admin:session:...` | Không bao giờ dùng trực tiếp raw key từ request |
| TTL không hợp lệ | TTL âm, số rất lớn hoặc không đúng kiểu | Reject hoặc dùng TTL cố định theo policy |
| Bulk delete quá rộng | Hàng nghìn ID hoặc ID thuộc nhiều tenant | Reject/giới hạn; kiểm tra quyền từng đối tượng |
| Scan pattern tùy ý | `pattern = "*"` hoặc glob khác | Không có API scan keyspace tự do |
| Lua source không đáng tin | Giá trị chứa dấu nháy, cú pháp giống Lua | Không đổi code script; truyền vào `ARGV` |
| Tên lệnh trong Lua | `ARGV[1] = "DEL"` khi script không được chọn command | Không điều khiển `redis.call` bằng giá trị đó |
| Query DSL của module | Chuỗi chứa toán tử RediSearch/JSONPath | Không mở rộng predicate ngoài contract hoặc phạm vi quyền |
| Role thiếu quyền | Redis identity cố gọi `FLUSHDB`/`ACL` | Bị Redis server từ chối |
| Role bị giới hạn key | Redis identity thử thao tác ngoài `draft:user:*` | Bị ACL từ chối trên server |
| Redis lỗi mạng hoặc timeout | Mất kết nối giữa chừng | Trả lỗi hệ thống/retry có giới hạn; không chuyển sang credential admin |
| Đọc lại để render HTML | Nội dung draft chứa HTML giống XSS | UI dùng output encoding/sanitizer phù hợp |
| Đọc lại để tạo prompt | Draft chứa chỉ thị đòi AI dùng tool | Tool/backend kiểm tra quyền; dữ liệu không được nâng thành chỉ thị ưu tiên cao |

### 11.1. Test đầu vào CRLF với Redis client thật

Ví dụ kiểm thử ý tưởng trong Node.js, trên **Redis thử nghiệm tách biệt**:

```js
const value = "hello\r\nDEL another_key";
await redis.set("test:note", value);

const actual = await redis.get("test:note");
if (actual !== value) {
  throw new Error("Redis argument framing changed the value");
}

// Bài test hoàn chỉnh phải bảo đảm một key khác đã tồn tại trước thao tác
// vẫn còn nguyên; không suy từ GET thành công rằng mọi side effect đều an toàn.
```

Đây là phép thử bảo toàn **một bulk-string argument** của client. Nó không khẳng định mọi API dùng Redis đều an toàn: nếu nơi khác gọi `redis.sendCommand` với `command` do user tự chọn, đó là một ranh giới **quyền và cấu trúc lệnh khác**. Không gửi thử những lệnh phá hủy tới Redis dùng chung hoặc production.

### 11.2. Kiểm thử ACL và quyền thực tế

Test Redis ACL nên dùng **chính user/credential bị giới hạn** và Redis version tương đương production:

1. Kết nối thành công với user Redis được dành cho dịch vụ.
2. `GET`/`SET` trên key thuộc namespace được cấp quyền hoạt động theo chính sách.
3. Đọc key ngoài namespace, dùng `CONFIG`, `FLUSHDB` hoặc các lệnh không được cấp phải bị server từ chối.
4. Luồng Lua hoặc function nếu được phép phải tuân thủ command/key restrictions theo phiên bản triển khai.
5. User Redis không thể tự cấp thêm quyền hoặc thay đổi cấu hình ACL.

Lưu ý: Khi test `DEL`, chỉ dùng các key test do bài kiểm thử tạo ra. Kiểm tra trong một Redis instance cô lập và dọn dẹp dữ liệu theo cách được cho phép.

### 11.3. Integration test kiểm tra không có side effect

Với API bản nháp, thử một request sai UUID, sai kiểu hoặc không có quyền, sau đó kiểm tra Redis không xuất hiện key mới; nếu thao tác đã được thiết kế để xóa, kiểm tra key của người khác không bị thay đổi. Với script, xác minh giá trị chứa cú pháp Lua/Redis được coi là **data**. Với API tạo nhiều thao tác, kiểm tra không có một phần danh sách bị thực thi trước khi authorization thất bại nếu hợp đồng yêu cầu tính nguyên tử.

Trong hệ nhiều dịch vụ, kết quả trả về của API chưa đủ làm bằng chứng. Cần quan sát **key/value thực sự**, audit các lệnh được gọi ở mức phù hợp và kiểm tra các tài nguyên phụ như stream, queue hoặc job. Không log raw secret, token, giá trị session hay toàn bộ data nhạy cảm để “chứng minh” Redis đã chạy đúng.

## 12. Những quan niệm sai về Redis command injection

| Quan niệm | Giải thích đúng |
| --- | --- |
| “Redis không có SQL nên không có injection.” | Redis có command protocol, Lua scripting và module query DSL; các ranh giới dữ liệu → lệnh vẫn tồn tại |
| “Mọi CRLF trong value đều khiến Redis thực thi thêm command.” | Không đúng với client chuẩn truyền value như bulk string đúng RESP; rủi ro xuất hiện ở raw inline/framing hoặc hệ thống tự parse |
| “Dùng `sendCommand` với array là đủ an toàn.” | Framing có thể đúng nhưng client vẫn không nên được chọn command, key hoặc script vượt quyền |
| “Chỉ cho phép key bắt đầu bằng `user:` là đủ.” | Prefix do client tự nhập không chứng minh ownership; cần principal, policy backend và ACL |
| “Redis ACL key pattern tự tách dữ liệu theo user ứng dụng.” | Một Redis identity có pattern rộng có thể thao tác mọi key khớp pattern; không tự hiểu app principal |
| “Lua dùng `redis.call` là tránh được injection.” | Script được ghép từ input hoặc command được chọn từ `ARGV` vẫn có thể bị lạm dụng |
| “`EVALSHA` không thể bị injection vì chỉ gọi hash.” | Hash là cách tham chiếu script, không tự kiểm soát script được cho phép, key hoặc quyền của hành động |
| “`SCAN` là an toàn và có thể cho client tự gửi mọi pattern.” | `SCAN` không phải authorization; pattern và số lượt scan có thể gây lộ metadata hoặc tốn tài nguyên |
| “Đã lưu string vào Redis nên dữ liệu trở thành đáng tin.” | Dữ liệu vẫn có thể chứa XSS, template/prompt injection khi dùng tại downstream |
| “Chặn `FLUSHALL` là hết rủi ro.” | `DEL`, `SET`, script, truy vấn module, quét keyspace hoặc ghi quá nhiều value vẫn có thể gây thiệt hại |

### Phân biệt NoSQL injection kiểu MongoDB và Redis

Một ví dụ NoSQL injection quen thuộc là truyền object chứa toán tử như `{"$ne": null}` vào filter MongoDB. Với Redis `GET`/`SET`, Redis không tự coi JSON object kiểu đó là predicate. **Không nên áp máy móc cơ chế tấn công của MongoDB lên Redis**.

Tuy nhiên nếu một API nhận JSON rồi:

- Dùng trường `command` để chọn Redis command;
- Dùng object key để chọn hash field nhạy cảm;
- Ghép biểu thức thành query cho RediSearch;
- Dựng Lua source từ các field của object;

thì dữ liệu JSON vẫn có thể ảnh hưởng **logic và cú pháp** ở tầng tiếp theo. Việc xác định injection cần đi từ **định dạng đầu vào → parser → nơi dữ liệu trở thành command/DSL/code**, thay vì chỉ tìm một payload mang tên “NoSQL injection”.

## 13. Quy trình triển khai phòng vệ nhiều lớp

Một API Redis không nên được thiết kế quanh “client được phép gọi những Redis command nào” mà nên bắt đầu từ **business contract**:

1. **Định nghĩa tác vụ:** ví dụ “lưu bản nháp của chính người dùng”, không phải “thực thi Redis command”.
2. **Parse và validate sớm:** chỉ nhận schema cần thiết; kiểm tra UUID, enum, độ dài, quota, TTL và danh sách key.
3. **Xác thực và phân quyền:** principal đến từ session/service identity, kiểm tra quyền trên đối tượng và action; không dùng trường `role` hoặc `tenantId` tự khai báo.
4. **Xây key server-side:** namespace được chọn từ service và principal; không truyền raw key/pattern qua API.
5. **Chọn command cố định:** gọi API Redis client theo tác vụ; nếu cần cấu trúc động, dùng mapping allowlist có review.
6. **Để driver xử lý giao thức:** truyền đối số riêng qua RESP; không tự nối inline protocol hoặc tính chiều dài RESP thủ công.
7. **Nếu dùng Lua/module DSL:** source/script cố định; chỉ đưa data vào argument/parameter theo API hỗ trợ; kiểm soát query expression.
8. **Thực thi ít quyền:** Redis ACL giới hạn command/key, không dùng user admin, bảo vệ kết nối bằng network policy, TLS và secret management.
9. **Giới hạn tài nguyên:** TTL, memory/quota, size limit, số key, scan/pipeline/script runtime và rate limit phù hợp.
10. **Kiểm thử end-to-end:** input lỗi, payload encoded/CRLF, quyền cross-user/tenant, script, Redis ACL và side effects.

```mermaid
flowchart LR
    A["Input không tin cậy"] --> B{"Schema + quota"}
    B -->|Reject| R["Không thực thi"]
    B -->|Pass| C{"Principal + object policy"}
    C -->|Deny| R
    C -->|Allow| D["Business operation cố định"]
    D --> E["Redis client RESP args riêng"]
    E --> F["ACL + network boundary"]
    F --> G[("Keyspace trong phạm vi")]
```

## 14. Checklist code review cho Redis command input

1. Redis được gọi bằng thư viện giao thức chuẩn hay có raw TCP/inline command/RESP framing do ứng dụng tự dựng?
2. Có bất kỳ dữ liệu bên ngoài nào được ghép vào chuỗi command, tên lệnh, Lua script, Redis Function hoặc query DSL không?
3. Những API `sendCommand`, `eval`, `fcall` hoặc raw Redis command có được cô lập và review theo business operation không?
4. Client có quyền nhập raw Redis key, pattern, command, subcommand, số lượng key hoặc TTL ngoài hợp đồng không?
5. Key có được dựng từ identity/tenant đáng tin, với kiểm tra quyền trên **từng tài nguyên** không?
6. Các thao tác nhiều key, pipeline, transaction hoặc script có kiểm tra toàn bộ key và quyền trước khi tạo side effect không?
7. Giá trị có được truyền nguyên vẹn qua bulk-string arguments và có test CRLF/Unicode/NUL để phát hiện lỗi framing không?
8. Nếu dùng Lua, source có cố định và dữ liệu có được truyền qua `KEYS`/`ARGV`? Có chặn việc chọn command từ input không?
9. Redis modules có query DSL riêng đã được xử lý bằng parameterization/escaping đúng tính năng/dialect chưa?
10. ACL có giới hạn command/key/channel phù hợp, quyền admin không cấp cho runtime và các kiểm tra có chạy bằng **credential thật** không?
11. Redis có được bảo vệ bởi xác thực, TLS, network isolation và secret rotation thích hợp không?
12. Có quota cho memory, giá trị, TTL, số key, scan, pipeline, script và request rate không?
13. Khi Redis lỗi, hệ thống có trả lỗi phù hợp, tránh fallback sang credential rộng hơn và tránh retry vô hạn không?
14. Dữ liệu đọc lại từ Redis khi đưa vào HTML, template, shell hoặc LLM có tiếp tục được xử lý như dữ liệu không tin cậy không?
15. Bộ kiểm thử có xác minh **không có key/command/side effect trái phép** khi request bị reject không?

**Ghi nhớ:** Redis không có cú pháp SQL truyền thống nhưng vẫn có ranh giới **dữ liệu ↔ command ↔ quyền thực thi**. Dùng Redis client chuẩn với đối số riêng để tránh lỗi protocol framing; không cho dữ liệu ngoài quyết định tên command, key, script hoặc query DSL ngoài phạm vi. Kết hợp input contract, authorization, key namespace, Redis ACL và kiểm thử side effect. Một chuỗi được truyền an toàn qua RESP vẫn có thể gây hại nếu ứng dụng cấp cho người gọi quyền thực hiện hành động không được phép.
