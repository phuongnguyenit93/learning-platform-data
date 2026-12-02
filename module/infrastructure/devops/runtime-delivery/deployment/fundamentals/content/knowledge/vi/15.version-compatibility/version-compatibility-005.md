# Định dạng phiên người dùng và dữ liệu bộ nhớ đệm dùng chung

Trong một lần triển khai rolling hoặc blue-green, phiên bản cũ và phiên bản mới có thể cùng phục vụ request trong một khoảng thời gian. Chúng thường dùng chung session store, Redis, distributed cache hoặc một kho dữ liệu trung gian khác. Nếu hai phiên bản hiểu định dạng dữ liệu khác nhau, request có thể thành công ở instance này nhưng thất bại khi được chuyển sang instance khác.

Ví dụ, phiên bản cũ lưu session với trường **user_id**, còn phiên bản mới đổi thành **subject_id**. Một request đăng nhập đi vào instance mới có thể tạo session mà instance cũ không đọc được. Tương tự, phiên bản mới ghi cache value theo cấu trúc mới nhưng instance cũ vẫn mong đợi trường cũ. Kết quả có thể là người dùng bị đăng xuất, giỏ hàng biến mất, cache miss tăng, request lỗi hoặc dữ liệu bị ghi đè.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, tương thích phiên bản cần được xem xét cả ở giao diện ứng dụng lẫn dữ liệu được chia sẻ giữa các instance. Bài học này tập trung vào định dạng session và shared cache: cách thiết kế schema có thể cùng tồn tại qua nhiều phiên bản, cách chuyển đổi dữ liệu từng bước và cách giữ đường rollback trong khi phiên bản cũ vẫn có thể đọc dữ liệu mới được ghi.

## 1. Vì sao session và cache dễ gây lỗi khi rollout?

Trong một ứng dụng chạy một instance, dữ liệu trong bộ nhớ có thể được tạo và đọc bởi cùng một phiên bản code. Khi mở rộng thành nhiều instance hoặc triển khai nhiều phiên bản song song, dữ liệu có thể được ghi bởi một instance và đọc bởi instance khác.

Các trường hợp thường gặp:

- Session được lưu trong Redis hoặc database để người dùng không mất trạng thái khi request đi đến instance khác.
- Cookie chứa session payload được ký hoặc mã hóa ở phía server.
- Cache dùng chung lưu kết quả truy vấn, hồ sơ người dùng, giỏ hàng hoặc quyền truy cập.
- Cache key được nhiều service hoặc phiên bản ứng dụng cùng sử dụng.
- Một phiên bản ghi cấu trúc mới trong khi phiên bản cũ vẫn đang chạy.
- Cache invalidation hoặc session renewal được thực hiện bởi nhiều phiên bản cùng lúc.

Vấn đề cốt lõi là dữ liệu tồn tại lâu hơn một process. Code có thể được thay thế trong vài phút, nhưng session có thể tồn tại nhiều giờ hoặc nhiều ngày; cache có thể còn hiệu lực đến khi TTL hết hoặc có invalidation. Vì vậy, vòng đời dữ liệu phải được tính cùng vòng đời triển khai.

### 1.1. Session và cache phục vụ mục đích khác nhau

| Thuộc tính | Session | Shared cache |
|---|---|---|
| Mục đích | Giữ trạng thái hoặc ngữ cảnh của một phiên người dùng | Tăng tốc truy cập hoặc giảm tải cho nguồn dữ liệu |
| Vòng đời | Thường theo phiên đăng nhập hoặc thời hạn bảo mật | Theo TTL, invalidation hoặc chính sách cache |
| Nội dung | User identity, trạng thái xác thực, CSRF state, cart/session context | Query result, profile, lookup, computed value |
| Yêu cầu quan trọng | Tính liên tục, kiểm soát truy cập và thu hồi | Tính đúng của dữ liệu, khả năng tái tạo và hiệu năng |
| Khi mất dữ liệu | Có thể buộc đăng nhập lại hoặc mất trạng thái người dùng | Thường có thể nạp lại từ nguồn dữ liệu chính |
| Rủi ro schema | Không đọc được session có thể làm gián đoạn người dùng | Không đọc được cache có thể làm tăng tải hoặc trả dữ liệu sai |

Cache không nên là nguồn dữ liệu duy nhất cho trạng thái nghiệp vụ quan trọng nếu hệ thống không có cơ chế lưu trữ bền vững và phục hồi phù hợp. Session cũng cần phân biệt dữ liệu tiện ích với thông tin xác thực hoặc quyền truy cập có yêu cầu bảo mật cao.

## 2. Các dạng lưu trữ session

### 2.1. Session phía server

Với server-side session, client thường chỉ giữ một session identifier trong cookie. Dữ liệu session được lưu trong Redis, database hoặc session store dùng chung. Khi request đến, ứng dụng dùng identifier để tải session.

Ưu điểm:

- Có thể thu hồi session ở phía server.
- Cookie nhỏ vì chỉ chứa định danh hoặc token tham chiếu.
- Có thể chia sẻ session giữa nhiều instance.
- Có thể cập nhật dữ liệu session mà không cần client gửi lại toàn bộ payload.

Rủi ro khi triển khai:

- Các phiên bản phải hiểu cùng định dạng record trong session store.
- Serializer hoặc schema thay đổi có thể làm instance cũ không đọc được record mới.
- Redis/database có thể bị ghi bởi nhiều phiên bản với thứ tự khác nhau.
- TTL hoặc cơ chế refresh có thể bị thay đổi ngoài dự kiến.

### 2.2. Cookie-based session

Với cookie-based session, một phần hoặc toàn bộ payload được lưu ở client trong cookie. Server xác minh chữ ký hoặc giải mã cookie khi nhận request.

Ưu điểm:

- Giảm nhu cầu truy vấn session store cho mỗi request.
- Có thể mở rộng theo stateless pattern nếu thiết kế phù hợp.

Rủi ro khi triển khai:

- Phiên bản cũ có thể không hiểu payload được phiên bản mới phát hành.
- Cookie có thể vượt giới hạn kích thước của trình duyệt hoặc proxy.
- Key ký hoặc key mã hóa cần được dùng nhất quán trong giai đoạn chuyển đổi.
- Thay đổi format có thể khiến toàn bộ cookie hiện tại mất hiệu lực.
- Client có thể tiếp tục gửi cookie cũ cho đến khi hết hạn hoặc bị xóa.

Chữ ký cookie chỉ bảo vệ tính toàn vẹn và xác thực nguồn phát hành theo key được tin cậy; nó không tự mã hóa nội dung. Nếu payload có thông tin nhạy cảm, cần lựa chọn cơ chế bảo vệ phù hợp và tránh đưa dữ liệu không cần thiết vào cookie.

### 2.3. Session trong bộ nhớ của từng instance

Một số ứng dụng lưu session trực tiếp trong memory của process. Cách này đơn giản nhưng không phù hợp nếu load balancer có thể gửi các request tiếp theo đến instance khác hoặc instance bị thay thế khi rollout. Sticky session có thể giảm khả năng request đổi instance, nhưng không giải quyết được việc instance bị restart, scale-in hoặc chuyển traffic sang phiên bản mới.

Với hệ thống cần sẵn sàng cao, nên dùng session store chia sẻ hoặc thiết kế session stateless có kiểm soát. Nếu giữ session trong memory, cần xác định rõ giới hạn mất trạng thái và hành vi khi instance bị thay thế.

## 3. Tương thích schema qua nhiều phiên bản

Khi thay đổi session hoặc cache schema, cần xem xét cả hai chiều đọc và ghi:

- **Backward compatibility:** phiên bản mới có thể đọc dữ liệu được ghi bởi phiên bản cũ.
- **Forward compatibility:** phiên bản cũ có thể đọc hoặc bỏ qua dữ liệu được ghi bởi phiên bản mới.
- **Read compatibility:** reader hiểu được những schema version cần hỗ trợ.
- **Write compatibility:** writer không tạo dữ liệu khiến một reader còn đang chạy bị lỗi.

Trong rollout hỗn hợp, chỉ bảo đảm phiên bản mới đọc được dữ liệu cũ là chưa đủ. Instance cũ có thể nhận request sau khi instance mới đã ghi dữ liệu. Vì vậy, cần xác định tập phiên bản đồng thời tồn tại và đảm bảo mọi reader trong tập đó xử lý được dữ liệu mà mọi writer có thể tạo.

### 3.1. Thay đổi có tính mở rộng

Các thay đổi thường dễ tương thích hơn:

- Thêm trường optional có default an toàn.
- Giữ nguyên ý nghĩa và kiểu dữ liệu của trường hiện tại.
- Thêm enum value khi reader cũ có thể xử lý giá trị chưa biết theo cách an toàn.
- Giữ trường cũ trong thời gian chuyển tiếp.
- Cho phép reader bỏ qua trường không nhận diện nếu schema cho phép.

Các thay đổi rủi ro cao:

- Đổi tên hoặc xóa trường đang được phiên bản cũ sử dụng.
- Đổi kiểu dữ liệu, ví dụ integer thành string.
- Thay đổi đơn vị hoặc semantics mà không đổi tên/schema version.
- Chuyển cấu trúc lồng nhau sang cấu trúc phẳng mà không giữ tương thích.
- Thay đổi cách serialize enum hoặc timestamp.
- Thay đổi key format khiến reader cũ không tìm được record.

### 3.2. Schema envelope và version marker

Một cách dễ quản lý là lưu schema version cùng dữ liệu:

~~~json
{
  "schema_version": 2,
  "user_id": "u-2048",
  "auth_state": {
    "authenticated": true,
    "roles": ["buyer"]
  },
  "preferences": {
    "locale": "vi-VN"
  }
}
~~~

Reader có thể kiểm tra schema version và chọn bộ giải mã phù hợp. Version marker không tự tạo ra compatibility; code vẫn phải định nghĩa rõ version nào được hỗ trợ, cách chuyển đổi và cách xử lý version không nhận diện.

Không nên âm thầm đọc dữ liệu version mới bằng cách giả định các trường thiếu có giá trị mặc định nếu điều đó có thể thay đổi quyền truy cập hoặc trạng thái nghiệp vụ. Với dữ liệu xác thực, lỗi không rõ ràng nên được xử lý theo chính sách an toàn, ví dụ yêu cầu xác thực lại hoặc từ chối session.

### 3.3. Bỏ qua trường không biết và xử lý enum mới

Reader có thể được thiết kế để bỏ qua trường không nhận diện nhằm hỗ trợ thêm field. Tuy nhiên, enum mới cần được xử lý cẩn thận. Nếu phiên bản cũ nhận trạng thái **suspended** nhưng chỉ hiểu **active** và **disabled**, việc mặc định thành **active** có thể mở quyền truy cập sai.

Với trường ảnh hưởng đến bảo mật hoặc nghiệp vụ:

- Định nghĩa hành vi rõ cho giá trị không nhận diện.
- Dùng default an toàn theo domain.
- Ghi metric khi gặp schema/enum mới.
- Không chuyển giá trị không hiểu thành trạng thái có quyền cao hơn.
- Kiểm thử old reader với dữ liệu do new writer tạo.

## 4. Thiết kế session format để rollout hỗn hợp

Giả sử phiên bản cũ lưu:

~~~json
{
  "user_id": "u-2048",
  "roles": ["buyer"],
  "expires_at": "2026-12-02T10:00:00Z"
}
~~~

Phiên bản mới muốn nhóm thông tin xác thực vào object **identity** và thêm locale:

~~~json
{
  "schema_version": 2,
  "identity": {
    "user_id": "u-2048",
    "roles": ["buyer"]
  },
  "locale": "vi-VN",
  "expires_at": "2026-12-02T10:00:00Z"
}
~~~

Nếu phiên bản mới ghi cấu trúc thứ hai ngay khi phiên bản cũ còn chạy, old reader có thể không tìm thấy **user_id** hoặc **roles**. Có thể dùng một giai đoạn chuyển tiếp:

~~~json
{
  "schema_version": 2,
  "user_id": "u-2048",
  "roles": ["buyer"],
  "identity": {
    "user_id": "u-2048",
    "roles": ["buyer"]
  },
  "locale": "vi-VN",
  "expires_at": "2026-12-02T10:00:00Z"
}
~~~

Trong giai đoạn này:

1. Reader mới ưu tiên **identity**, nhưng có thể đọc session cũ chỉ có **user_id** và **roles**.
2. Writer mới ghi cả trường cũ và trường mới.
3. Reader cũ vẫn đọc được các trường cũ.
4. Hệ thống đo số session còn dùng định dạng cũ.
5. Chỉ xóa trường cũ khi mọi reader cũ đã ngừng hoạt động và session cũ đã hết hạn hoặc được chuyển đổi.

Dual-write làm payload lớn hơn và có thể tạo inconsistency nếu hai bản sao của cùng một trường không được cập nhật đồng bộ. Vì vậy, cần một nguồn giá trị chuẩn trong code, tạo hai representation từ cùng một object và kiểm thử rằng chúng luôn tương đương.

### 4.1. Session có thời hạn làm thay đổi chiến lược migration

Session thường có TTL. Nếu thời hạn tối đa là 12 giờ, một bản ghi cũ có thể vẫn tồn tại sau khi toàn bộ instance cũ đã được thay thế. Chỉ chờ rollout hoàn tất là chưa đủ để xóa reader cũ.

Có thể chọn:

- Hỗ trợ đọc format cũ cho đến khi session hết TTL.
- Chuyển đổi session khi đọc và ghi lại theo format mới.
- Chạy job migration có kiểm soát nếu store hỗ trợ cập nhật an toàn.
- Thu hồi session và yêu cầu người dùng đăng nhập lại khi thay đổi bảo mật hoặc schema không thể tương thích.

Không nên xóa session hàng loạt chỉ để đơn giản hóa rollout nếu tác động đến người dùng chưa được đánh giá và thông báo phù hợp.

### 4.2. Session version và session revocation

Một số hệ thống dùng session version hoặc authentication epoch để thu hồi toàn bộ session sau thay đổi bảo mật. Đây là cơ chế khác với schema version:

- Schema version cho biết cách giải mã cấu trúc dữ liệu.
- Session version/revocation version cho biết session có còn được chấp nhận về mặt bảo mật hay không.

Không nên dùng schema version làm cơ chế thu hồi mà không có thiết kế rõ. Tương tự, không nên chấp nhận session chỉ vì schema được đọc thành công; cần xác minh trạng thái tài khoản, quyền hiện tại và chính sách thu hồi theo yêu cầu của hệ thống.

## 5. Tương thích shared cache

Cache dùng chung thường được truy cập bởi nhiều instance hoặc service. Một cache key và value có thể tồn tại qua nhiều lần deploy, vì vậy cần quản lý cả key schema, value schema và quy tắc invalidation.

### 5.1. Cache key là một phần của hợp đồng

Ví dụ key cũ:

~~~text
user:2048:profile
~~~

Phiên bản mới đổi cấu trúc value hoặc semantics của profile nhưng vẫn dùng cùng key. Nếu new writer ghi value mới, old reader có thể giải mã sai. Có thể tách namespace:

~~~text
user:2048:profile:v1
user:2048:profile:v2
~~~

Versioned key giúp hai schema cùng tồn tại mà không ghi đè lẫn nhau. Tuy nhiên, nó cũng có thể làm cache miss tăng khi phiên bản mới bắt đầu dùng namespace mới. Nguồn dữ liệu chính phải đủ capacity để phục vụ cache miss trong giai đoạn chuyển đổi.

### 5.2. Value envelope

Cache value có thể lưu metadata schema:

~~~json
{
  "schema_version": 2,
  "generated_at": "2026-12-02T09:30:00Z",
  "data": {
    "user_id": "u-2048",
    "display_name": "Nguyen An",
    "locale": "vi-VN"
  }
}
~~~

Envelope giúp reader xác định format và hỗ trợ metric theo schema version. Nếu cache value không có version, reader có thể phải suy đoán từ field hoặc kiểu dữ liệu, dễ gây lỗi khi cấu trúc thay đổi.

### 5.3. Cache key version và cache value version

Hai loại version giải quyết hai vấn đề khác nhau:

- Key version tách không gian lưu trữ để các phiên bản không ghi đè cùng một key khi schema hoặc semantics không tương thích.
- Value schema version cho reader biết cách giải mã nội dung của một entry.

Có thể dùng một hoặc cả hai. Nếu chỉ thay đổi cách serialize value nhưng key semantics vẫn giữ nguyên, value version có thể đủ. Nếu thay đổi ý nghĩa của dữ liệu hoặc cách định danh cache entry, nên cân nhắc namespace mới.

### 5.4. Cache không phải nguồn sự thật

Cache thường có thể bị xóa, hết TTL hoặc mất do failover. Ứng dụng phải có cách nạp lại từ nguồn dữ liệu chính. Nếu cache chứa dữ liệu duy nhất hoặc trạng thái không thể tái tạo, hệ thống cần xem lại kiến trúc lưu trữ và durability thay vì xem đó là cache thông thường.

Khi đổi cache namespace, cần ước lượng cache cold-start:

- Bao nhiêu request sẽ miss ngay sau rollout?
- Database hoặc service nguồn chịu được lượng truy vấn tăng thêm không?
- Có thể warm cache theo batch và giới hạn tốc độ không?
- Có thể giữ namespace cũ trong thời gian rollback không?
- Cache miss có kích hoạt nhiều request rebuild cùng lúc không?

## 6. Cache invalidation và dữ liệu cũ

Một cache entry có thể hợp lệ về schema nhưng không còn đúng về nội dung. Tương thích phiên bản vì vậy cần xét cả format và freshness.

### 6.1. TTL và invalidation

TTL giới hạn thời gian entry được giữ. Invalidation chủ động xóa hoặc đánh dấu entry không còn hợp lệ khi dữ liệu nguồn thay đổi.

Khi triển khai:

- Không rút TTL hoặc xóa toàn bộ cache mà không ước lượng tải lên nguồn dữ liệu.
- Xác định phiên bản nào có quyền invalidation và cách truyền invalidation event.
- Kiểm tra hai phiên bản có dùng cùng cache namespace hay không.
- Tránh để old version tái tạo entry theo schema cũ sau khi new version đã invalidation.
- Theo dõi cache hit/miss và nguồn tải trong giai đoạn chuyển đổi.

### 6.2. Cache stampede

Cache stampede xảy ra khi nhiều request cùng thấy một entry đã hết hạn hoặc bị xóa và đồng thời truy vấn nguồn dữ liệu để tạo lại. Khi deploy, việc đổi namespace hoặc flush cache có thể khiến nhiều entry cùng miss, tạo tải đột biến.

Biện pháp giảm thiểu:

- Warm cache trước khi chuyển traffic.
- Dùng single-flight hoặc request coalescing để gộp các lần rebuild cùng key.
- Dùng distributed lock có TTL khi phù hợp.
- Áp dụng jitter cho TTL để tránh nhiều key hết hạn cùng lúc.
- Giới hạn concurrency và tốc độ rebuild.
- Có stale-while-revalidate nếu nghiệp vụ cho phép trả dữ liệu cũ trong thời gian ngắn.

Stale data không phù hợp với mọi loại dữ liệu. Quyền truy cập, số dư, trạng thái thanh toán hoặc dữ liệu bảo mật cần freshness và invalidation nghiêm ngặt hơn nội dung ít thay đổi.

### 6.3. Invalidation qua nhiều namespace

Khi v1 và v2 cùng tồn tại, một thay đổi ở nguồn dữ liệu có thể cần invalidation cả hai namespace. Nếu chỉ xóa **profile:v2**, phiên bản cũ có thể tiếp tục đọc **profile:v1** đã lỗi thời.

Có thể dùng:

- Invalidation event chứa logical entity ID và được mọi phiên bản hiểu.
- Generation/version token dùng chung để reader kiểm tra entry có còn hợp lệ.
- Dual invalidation trong thời gian chuyển đổi.
- TTL ngắn hơn trong giai đoạn migration.

Không nên chỉ dựa vào key version để giải quyết freshness. Key version giải quyết schema coexistence; invalidation vẫn cần xử lý dữ liệu thay đổi.

## 7. Chiến lược chuyển đổi schema: expand, migrate, contract

Một cách an toàn để thay đổi session hoặc cache schema là chia thành nhiều giai đoạn. Mục tiêu là không yêu cầu mọi instance và mọi record chuyển đổi cùng một lúc.

### Giai đoạn 1: Expand

- Thêm field mới hoặc schema version mới.
- Reader mới đọc được cả format cũ và mới.
- Giữ field cũ hoặc namespace cũ để old reader vẫn hoạt động.
- Chưa xóa hay đổi semantics của dữ liệu cũ.
- Kiểm thử old reader với dữ liệu do new writer tạo.

### Giai đoạn 2: Migrate

- Triển khai reader mới trước hoặc theo thứ tự tương thích đã định.
- Writer mới ghi representation mới; nếu cần, dual-write representation cũ trong giai đoạn chuyển tiếp.
- Chuyển đổi record cũ theo on-read hoặc batch job.
- Theo dõi số record theo schema version.
- Xác minh không còn reader hoặc writer cũ phụ thuộc vào format sắp bỏ.

### Giai đoạn 3: Contract

- Dừng ghi field hoặc namespace cũ.
- Chờ TTL/session lifetime và rollback window phù hợp.
- Xác minh tỷ lệ record cũ bằng không hoặc nằm trong phạm vi đã được xử lý.
- Xóa code đọc format cũ.
- Xóa field/key cũ hoặc dọn dữ liệu cũ theo kế hoạch.

Contract là bước có thể làm rollback khó hơn. Chỉ thực hiện khi phiên bản cũ không còn cần đọc dữ liệu đó và đã có phương án phục hồi hoặc roll-forward.

~~~mermaid
flowchart LR
    A["Schema cũ"] --> B["Expand: reader hiểu cũ + mới"]
    B --> C["Migrate: writer mới / chuyển record"]
    C --> D["Đo và xác minh record cũ"]
    D --> E{"Còn reader hoặc record cũ?"}
    E -->|Có| D
    E -->|Không| F["Contract: bỏ format cũ"]
~~~

## 8. Dual-read, dual-write và chuyển đổi khi đọc

### 8.1. Dual-read

Reader thử format mới trước; nếu không có hoặc chưa hỗ trợ, nó đọc format cũ và chuyển đổi trong memory.

Ví dụ logic:

~~~text
value = read(cache_key_v2)
if value is missing:
    legacy = read(cache_key_v1)
    if legacy exists:
        value = convert_v1_to_v2(legacy)
        write(cache_key_v2, value)
return value
~~~

Đây là pseudocode. Cần xử lý lỗi parse, TTL, race condition và quyền ghi. Không nên biến mọi lỗi đọc v2 thành fallback v1 nếu điều đó che giấu dữ liệu hỏng hoặc lỗi truy cập.

### 8.2. Dual-write

Writer ghi cả representation mới và cũ trong giai đoạn coexistence. Cách này giúp old reader và new reader cùng hoạt động, nhưng tạo thêm vấn đề:

- Hai lần ghi có thể không atomic.
- Một lần ghi thành công, lần còn lại thất bại.
- Retry có thể tạo thứ tự ghi khác nhau.
- Cache invalidation phải bao phủ cả hai key.
- Payload và write load tăng.

Nếu dùng dual-write, cần xác định nguồn giá trị chuẩn, thứ tự ghi, cách phát hiện partial failure và cách reconcile. Với cache có thể tái tạo, có thể chấp nhận một số write thất bại và để cache miss nạp lại; với session hoặc dữ liệu quan trọng, cần thiết kế consistency chặt chẽ hơn.

### 8.3. Read repair hoặc migration on-read

Khi reader mới gặp record cũ, nó chuyển đổi và ghi lại theo schema mới. Cách này dàn trải chi phí migration theo traffic thực tế, nhưng record ít được truy cập có thể giữ format cũ rất lâu.

Nên kết hợp:

- Metric đếm số lần đọc từng schema version.
- TTL hoặc deadline cho record cũ.
- Batch migration cho dữ liệu ít được truy cập nhưng cần chuyển đổi.
- Cơ chế compare-and-set/version check để tránh ghi đè update mới.

### 8.4. Không dùng dual-write như giải pháp mặc định

Dual-write có thể hữu ích trong giai đoạn chuyển đổi, nhưng không nên kéo dài vô thời hạn. Nó làm tăng độ phức tạp và có thể tạo hai nguồn dữ liệu không đồng nhất. Cần đặt điều kiện kết thúc và owner chịu trách nhiệm contract.

## 9. Tương thích khi rollback

Rollback ứng dụng có thể đưa code về phiên bản cũ trong khi session/cache đã được phiên bản mới ghi. Vì vậy, kế hoạch rollback phải xét dữ liệu tồn tại sau khi chuyển phiên bản.

Trước rollout, trả lời:

- Old reader có đọc được session do new writer tạo không?
- Old code có bỏ qua field mới an toàn không?
- Old version có thể đọc cache key/value mới không?
- Nếu dùng namespace mới, old version có còn dữ liệu cache riêng để phục vụ không?
- Key ký/mã hóa cookie có còn được old version tin cậy không?
- TTL của record mới có dài hơn rollback window không?
- Có thể roll-forward nếu old version không đọc được dữ liệu mới không?

### 9.1. Giữ khả năng đọc ngược trong rollback window

Một chiến lược thường dùng:

1. Triển khai code mới có reader tương thích với schema cũ và mới.
2. Trong thời gian rollback window, writer tiếp tục giữ field cũ hoặc ghi representation cũ song song.
3. Chỉ contract sau khi đã đóng cửa sổ rollback và xác minh mọi instance cũ đã ngừng.
4. Nếu cần rollback, đưa code cũ trở lại khi dữ liệu vẫn còn ở format mà nó hiểu.

Không nên contract schema trong cùng một release đã đổi writer nếu chưa có bằng chứng phiên bản cũ không còn cần dữ liệu. Nếu không thể giữ tương thích ngược, cần chuẩn bị roll-forward hoặc session invalidation có kiểm soát.

### 9.2. Cookie signing/encryption key rotation

Nếu cookie-based session dùng chữ ký hoặc mã hóa, xoay key cũng là một thay đổi tương thích phiên bản. Có thể dùng key ring với:

- Một key hiện tại để ký cookie mới.
- Một hoặc nhiều key cũ chỉ để xác minh/giải mã cookie đã phát hành.
- Thời hạn giữ key cũ dựa trên cookie max-age và rollback window.
- Quy trình thu hồi khẩn cấp nếu key bị lộ.

Không chia sẻ private key hoặc secret qua log/config không bảo vệ. Việc hỗ trợ nhiều key phải được thiết kế rõ trong thư viện session; không tự thử giải mã tùy tiện bằng mọi key không xác định.

## 10. Kiểm thử tương thích phiên bản

Kiểm thử chỉ với phiên bản mới đọc dữ liệu do chính nó ghi sẽ bỏ sót lỗi mixed-version. Cần kiểm thử theo ma trận writer-reader.

### 10.1. Ma trận tối thiểu

| Writer | Reader | Câu hỏi |
|---|---|---|
| Old | Old | Hành vi hiện tại có còn đúng? |
| Old | New | Phiên bản mới có đọc được dữ liệu cũ? |
| New | Old | Phiên bản cũ có đọc được dữ liệu mới trong rollout/rollback? |
| New | New | Schema mới hoạt động đúng? |
| Old và New cùng ghi | Old và New cùng đọc | Có race, ghi đè hoặc inconsistency không? |

Không phải mọi cặp đều được hỗ trợ. Nếu new writer không thể tạo dữ liệu mà old reader hiểu, rollout cần bảo đảm old reader đã được loại bỏ trước khi new writer bắt đầu ghi format mới.

### 10.2. Test session

- Tạo session bằng phiên bản cũ, đọc bằng phiên bản mới.
- Tạo session bằng phiên bản mới, đọc bằng phiên bản cũ nếu rollback yêu cầu.
- Kiểm tra session hết hạn và refresh.
- Kiểm tra cookie ký bằng key hiện tại và key cũ trong giai đoạn rotation.
- Kiểm tra field thiếu, field lạ, enum lạ và payload hỏng.
- Kiểm tra thu hồi session và thay đổi quyền.
- Kiểm tra nhiều request đồng thời cập nhật cùng session.

### 10.3. Test shared cache

- Old writer tạo value, new reader đọc.
- New writer tạo value, old reader đọc nếu cần coexistence.
- Kiểm tra cache key v1/v2 và invalidation giữa namespace.
- Kiểm tra TTL, stale entry và cache miss.
- Kiểm tra cache stampede khi namespace mới lạnh.
- Kiểm tra partial failure trong dual-write.
- Kiểm tra fallback khi cache unavailable hoặc payload parse lỗi.

### 10.4. Test rolling và rollback thực tế

Trong staging, triển khai theo thứ tự tương tự production:

1. Giữ một số instance cũ hoạt động.
2. Đưa một phần instance mới vào.
3. Tạo session và cache entry từ cả hai phiên bản.
4. Chuyển request qua lại giữa old và new instance.
5. Thử pause và rollback khi dữ liệu mới đã được ghi.
6. Xác minh session, cache, quyền truy cập và business state.
7. Chỉ sau đó mới kiểm tra giai đoạn contract.

Test này phát hiện vấn đề mà unit test riêng từng phiên bản không thể mô phỏng.

## 11. Quan sát schema và hành vi trong thời gian chuyển đổi

Không nên dựa vào việc rollout đã hoàn tất để kết luận dữ liệu cũ không còn tồn tại. Cần telemetry để theo dõi quá trình chuyển đổi.

Các chỉ số hữu ích:

- Số session theo schema version.
- Tỷ lệ session deserialize thành công/thất bại.
- Số lần fallback từ schema mới sang schema cũ.
- Số session bị invalidated hoặc buộc đăng nhập lại.
- Tỷ lệ cache hit/miss theo namespace và schema version.
- Cache parse error và unknown schema version.
- Dual-write partial failure.
- Invalidation lag giữa các namespace.
- Cache rebuild rate, stampede và database load.
- Số record cũ còn lại theo TTL hoặc thời điểm tạo.

Log và metric nên gắn với service version, release ID và schema version. Không ghi session payload, cookie, token hoặc dữ liệu cá nhân vào log để hỗ trợ điều tra; chỉ ghi metadata đã được giảm thiểu.

### 11.1. Điều kiện kết thúc migration

Có thể đặt điều kiện contract khi:

- Không còn instance chạy phiên bản cũ.
- Không còn request hoặc job cũ ghi schema cũ.
- Số session/cache record cũ bằng không hoặc đã quá TTL được quy định.
- Fallback reader không còn được gọi trong cửa sổ quan sát đủ dài.
- Invalidation hoạt động cho namespace mới.
- Rollback window đã đóng hoặc có phương án roll-forward được phê duyệt.
- Dashboard và release evidence xác nhận các điều kiện trên.

Nếu dữ liệu cũ không tự hết hạn, cần migration hoặc cleanup có kiểm soát và xác minh số lượng trước/sau.

## 12. Ví dụ: thay đổi session và cache trong một rolling deployment

Giả sử dịch vụ **account-api** thay đổi cách lưu profile và session.

Phiên bản **3.4**:

- Session dùng **user_id** và **roles**.
- Cache profile dùng key **profile:{user_id}**.
- Value có các trường **name** và **email**.

Phiên bản **3.5**:

- Session thêm **schema_version** và object **identity**.
- Cache profile thêm locale, status và chuẩn hóa tên trường.
- Muốn dùng namespace cache v2.

Quy trình:

1. **Release chuẩn bị:** bổ sung reader ở phiên bản 3.5 có thể đọc session cũ và cache v1.
2. **Expand:** triển khai reader mới nhưng vẫn giữ writer tương thích; old instance tiếp tục hoạt động.
3. **Mixed rollout:** new writer ghi session có cả trường cũ và object identity mới. Cache v2 được tạo song song; cache v1 vẫn được giữ cho old reader.
4. **Migrate:** request đọc cache v2 trước; nếu miss, đọc v1, chuyển đổi và ghi v2. Theo dõi số lần fallback.
5. **Verify:** kiểm tra session được đọc qua cả old/new instance, quyền truy cập không thay đổi và cache invalidation cập nhật cả hai namespace.
6. **Close rollback window:** sau khi mọi instance cũ đã ngừng và dữ liệu cũ đã hết TTL, dừng dual-write.
7. **Contract:** xóa reader v1 và dọn namespace cũ theo retention policy.

Nếu có lỗi ở bước mixed rollout, phiên bản 3.4 vẫn đọc được các trường session cũ và cache v1. Đội ngũ có thể rollback code trong cửa sổ đã định mà không cần chuyển đổi dữ liệu ngược ngay lập tức.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Đổi tên field session ngay trong một release | Old instance không đọc được session mới | Expand, giữ field cũ và contract sau |
| Chỉ kiểm thử new reader với new writer | Bỏ sót lỗi mixed-version | Test ma trận old/new writer-reader |
| Dùng chung cache key cho value không tương thích | Old reader parse sai hoặc trả dữ liệu lỗi | Versioned key hoặc value envelope |
| Flush toàn bộ cache khi deploy | Cache miss và tải database tăng đột biến | Warm-up, sampling và invalidation có kiểm soát |
| Chỉ chờ rollout xong rồi xóa schema cũ | Session cũ vẫn tồn tại sau rollout | Tính TTL/session lifetime và theo dõi schema distribution |
| Dual-write không có xử lý partial failure | Hai representation khác nhau | Một nguồn giá trị chuẩn, metric và reconcile |
| Dùng sticky session thay cho schema compatibility | Request lỗi khi instance bị thay hoặc session đổi node | Dùng shared store và reader tương thích |
| Dùng schema version để bỏ qua lỗi dữ liệu | Session sai có thể được chấp nhận | Validate schema và xử lý lỗi theo chính sách an toàn |
| Xoay signing key mà không giữ key xác minh cũ | Cookie hiện tại bị từ chối hàng loạt | Key ring và overlap theo max-age |
| Không invalidation cả namespace | Phiên bản cũ tiếp tục đọc cache stale | Invalidation event hoặc generation token chung |
| Xóa cache cũ trước khi rollback window kết thúc | Rollback có thể gây cold cache hoặc lỗi đọc | Giữ namespace cũ theo retention plan |

## 14. Checklist tương thích session và shared cache

### Schema và reader/writer

- [ ] Đã ghi lại schema hiện tại và schema mục tiêu.
- [ ] Đã xác định các phiên bản có thể cùng tồn tại trong rollout.
- [ ] New reader đọc được dữ liệu cũ.
- [ ] Old reader xử lý được dữ liệu mới nếu rollback/coexistence yêu cầu.
- [ ] Field, enum và semantics có default an toàn.
- [ ] Unknown schema version được xử lý có chủ đích.

### Session

- [ ] Đã xác định server-side hay cookie-based session.
- [ ] Session TTL và max-age được tính vào migration window.
- [ ] Cookie signing/encryption key có kế hoạch overlap/rotation.
- [ ] Session revocation được tách khỏi schema version.
- [ ] Không ghi credential hoặc session payload vào log.
- [ ] Có phương án chuyển đổi hoặc thu hồi session có kiểm soát.

### Shared cache

- [ ] Cache key và value schema có version khi cần.
- [ ] Namespace cũ được giữ đủ lâu cho old reader và rollback.
- [ ] Invalidation bao phủ các namespace đang hoạt động.
- [ ] Có kế hoạch warm-up và giới hạn cache stampede.
- [ ] Nguồn dữ liệu chính chịu được cache miss tăng thêm.
- [ ] Dual-write/read-repair có xử lý lỗi và điều kiện kết thúc.

### Rollout và phục hồi

- [ ] Đã kiểm thử old writer/new reader và new writer/old reader.
- [ ] Đã thử request qua lại giữa các instance cũ và mới.
- [ ] Đã kiểm thử rollback sau khi dữ liệu mới được ghi.
- [ ] Chưa contract schema trong rollback window.
- [ ] Có metric theo schema version, fallback, parse error và cache miss.
- [ ] Có điều kiện rõ để kết thúc migration và dọn format cũ.

## 15. Kết luận

Session và shared cache là hợp đồng dữ liệu giữa các instance, nên cần được quản lý như một phần của compatibility plan. Trong rollout hỗn hợp, phiên bản cũ có thể đọc dữ liệu do phiên bản mới ghi; session có thể tồn tại sau khi code cũ đã ngừng; cache có thể giữ entry cũ hoặc bị cold-start khi đổi namespace.

Thiết kế schema có version, giữ reader tương thích, dùng expand-migrate-contract và kiểm thử ma trận writer-reader giúp nhiều phiên bản cùng hoạt động an toàn. Với session, cần tính TTL, revocation và key rotation; với cache, cần quản lý key/value version, invalidation, warm-up và stampede. Chỉ xóa format cũ khi đã xác minh không còn reader/writer phụ thuộc và rollback window đã được xử lý. Nhờ vậy, triển khai và phục hồi có thể diễn ra mà không làm gián đoạn phiên người dùng hoặc gây lỗi dữ liệu dùng chung.
