# Cache introspection và độ trễ hiệu lực thu hồi

Token introspection cho phép resource server hỏi authorization server xem một access token còn hoạt động hay không. Cách kiểm tra này giúp API nhận biết trạng thái thu hồi mới nhất mà authorization server đang công bố, kể cả khi access token có định dạng JWT. Tuy nhiên, gọi introspection cho mọi request có thể làm tăng độ trễ và tải lên dịch vụ trung tâm. Vì vậy, nhiều hệ thống cache kết quả introspection.

Cache giúp request nhanh hơn, nhưng kết quả `active=true` đã lưu có thể tiếp tục được dùng sau khi token bị thu hồi. **Thời gian sống của kết quả cache trở thành một phần của thời gian thu hồi thực tế.** Thiết kế cache phải bắt đầu từ giới hạn trễ thu hồi mà hệ thống cần đáp ứng.

## 1. Introspection trả lời câu hỏi nào?

Theo mô hình OAuth 2.0 Token Introspection, resource server gửi token đến introspection endpoint của authorization server. Endpoint trả về thông tin về trạng thái và thuộc tính của token; trường `active` cho biết token có đang được coi là hoạt động hay không.

Một phản hồi minh họa:

```json
{
  "active": true,
  "scope": "orders:read orders:update",
  "client_id": "web-client",
  "sub": "user-482",
  "aud": ["orders-api"],
  "iss": "https://issuer.example",
  "exp": 1796408100,
  "iat": 1796407500,
  "token_type": "Bearer"
}
```

Các thuộc tính ngoài `active` là tùy chọn theo định dạng phản hồi và chính sách của authorization server. Resource server cần hiểu rõ ý nghĩa các trường mà nhà phát hành cung cấp, kiểm tra audience và quyền phù hợp với tài nguyên đang truy cập.

`active=true` không có nghĩa request được phép tự động. API vẫn phải kiểm tra token thuộc issuer tin cậy, được phát hành cho đúng resource server, có scope hoặc quyền cần thiết và đáp ứng chính sách của endpoint. Introspection trả lời trạng thái token; quyết định phân quyền vẫn thuộc resource server.

Introspection endpoint phải được bảo vệ. Authorization server chỉ nên cho resource server đã được xác thực và được cấp quyền tra cứu token sử dụng endpoint. Trao đổi cần được bảo vệ bằng TLS; token nên được gửi trong request body theo giao thức, không đặt trong URL. Không ghi token nguyên văn vào log, trace hoặc thông báo lỗi.

## 2. Vì sao cache làm chậm hiệu lực thu hồi?

Giả sử API hỏi introspection lúc 10:00:00 và nhận `active=true`. API lưu kết quả trong cache 30 giây. Token bị thu hồi lúc 10:00:05. Nếu API tiếp tục dùng kết quả đã lưu, nó có thể vẫn chấp nhận token đến 10:00:30, dù authorization server đã cập nhật trạng thái.

```mermaid
sequenceDiagram
    participant RS as Resource server
    participant AS as Authorization server
    RS->>AS: Introspect token
    AS-->>RS: active=true
    Note over RS: Cache kết quả đến expires_at
    AS->>AS: Ghi nhận thu hồi token
    Note over RS,AS: RS vẫn có thể dùng kết quả active đã cache
    RS->>RS: Cache hết hạn hoặc nhận invalidation
    RS->>AS: Introspect lại ở request tiếp theo
    AS-->>RS: active=false
    RS->>RS: Từ chối request
```

Khoảng trễ trong ví dụ là khoảng 25 giây sau khi thu hồi. Nếu cache có TTL 30 giây, thời gian còn lại của entry tại thời điểm thu hồi phụ thuộc vào lúc entry được tạo. Trong trường hợp xấu nhất, token vừa được tra cứu và cache ngay trước khi bị thu hồi, nên API có thể dùng kết quả cũ gần hết TTL.

Cần phân biệt ba thời điểm:

- **Thời điểm thu hồi:** authorization server ghi nhận token không còn hoạt động.
- **Thời điểm cache hết hạn hoặc bị vô hiệu hóa:** resource server không còn dùng kết quả introspection cũ.
- **Thời điểm request bị từ chối:** API áp dụng trạng thái mới cho request tiếp theo.

Ba thời điểm này có thể cách nhau. Một request đã được cho phép và đang chạy trước khi cache bị vô hiệu hóa thường không tự bị dừng; nếu cần hủy tác vụ đang thực hiện, hệ thống cần cơ chế riêng ở tầng xử lý tác vụ.

Với cache TTL cố định và không có cơ chế invalidation, độ trễ do cache bị chặn trên bởi phần TTL còn lại tại thời điểm thu hồi. Nếu cache làm mới TTL mỗi khi có request sử dụng entry (sliding expiration), một token được gọi liên tục có thể giữ kết quả `active=true` lâu hơn dự kiến, thậm chí không hết hạn khi traffic liên tục. Vì vậy, thời điểm hết hạn nên được tính từ lúc nhận phản hồi introspection và không được gia hạn chỉ vì cache hit.

## 3. Chọn TTL cho kết quả introspection

TTL quyết định thời gian API có thể dùng lại một kết quả cũ mà không hỏi authorization server. TTL dài giảm số lượt gọi introspection và cải thiện khả năng chịu gián đoạn ngắn, nhưng kéo dài cửa sổ chấp nhận token đã bị thu hồi. TTL ngắn giúp cập nhật trạng thái nhanh hơn, nhưng tăng tải và phụ thuộc vào dịch vụ trung tâm.

Ví dụ, hệ thống đặt TTL dương là 20 giây. Một token được cache ở trạng thái active lúc 14:00:00 và bị thu hồi lúc 14:00:12. Nếu không có invalidation, API có thể tiếp tục dùng kết quả cũ thêm tối đa khoảng 8 giây. Nếu token bị thu hồi ngay sau khi cache entry được tạo, thời gian chờ có thể gần 20 giây.

Khi đặt TTL, cần xét ít nhất:

- Mức trễ thu hồi tối đa mà nghiệp vụ chấp nhận.
- Thời gian authorization server cần để cập nhật trạng thái trên các replica.
- Thời gian truyền và xử lý tín hiệu invalidation nếu có.
- Độ lệch đồng hồ và cách API xử lý thời điểm hết hạn.
- Số lượng resource server, số instance và cách phân phối cache.
- Tải introspection dự kiến và khả năng chịu lỗi của authorization server.

Nếu introspection response có `exp`, cache không được giữ kết quả active lâu hơn thời điểm token hết hạn. Có thể tính TTL hiệu lực như sau:

`TTL hiệu lực = min(TTL cấu hình, exp - thời điểm hiện tại - clock skew)`

Nếu phản hồi không có `exp`, dùng TTL cấu hình có giới hạn và dựa trên hợp đồng với authorization server. Không giả định mọi nhà phát hành đều trả về cùng một tập claim.

TTL phải có giá trị không âm. Nếu token đã hết hạn hoặc thời gian còn lại nhỏ hơn độ dung sai được yêu cầu, API từ chối token thay vì tạo cache entry active. Resource server cũng cần kiểm tra thời hạn theo chính sách của mình; cache không thay thế các kiểm tra bảo mật khác.

## 4. Cache trạng thái active và inactive

Cache kết quả `active=true` và `active=false` có tác động khác nhau.

| Kết quả được cache | Lợi ích | Rủi ro khi TTL quá dài |
|---|---|---|
| `active=true` | Giảm số lượt introspection cho token đang được dùng | Token đã thu hồi tiếp tục được chấp nhận |
| `active=false` | Tránh gọi lặp lại cho token không hợp lệ | Token vừa được kích hoạt hoặc trạng thái vừa thay đổi có thể bị từ chối thêm một khoảng thời gian |

Cache dương thường cần TTL gắn chặt với mục tiêu thu hồi vì nó trực tiếp quyết định thời gian token bị thu hồi còn được chấp nhận. Cache âm có thể dùng TTL ngắn để tránh một token vừa thay đổi trạng thái bị từ chối quá lâu. Token access thông thường nên có định danh riêng; khi trạng thái của token đã bị đánh dấu inactive, việc phát hành token mới nên tạo token mới thay vì tái sử dụng cùng một chuỗi token.

Không nên dùng chung một TTL dài cho mọi kết quả. Có thể cấu hình TTL dương theo mức rủi ro của API và TTL âm ngắn hơn để cân bằng tải với khả năng cập nhật trạng thái.

## 5. Thiết kế cache an toàn

### 5.1. Chọn khóa cache đúng phạm vi

Một cache entry phải đại diện cho đúng token, issuer và ngữ cảnh resource server. Nếu kết quả introspection hoặc quyết định quyền phụ thuộc audience, resource server hoặc chính sách riêng, không được dùng một entry cho nhiều API có quyền khác nhau.

Khóa cache có thể được tạo từ:

`(issuer, resource_server_id, HMAC(cache_secret, token))`

Dùng HMAC hoặc digest thay vì lưu bearer token nguyên văn trong khóa cache giúp giảm nguy cơ lộ credential khi xem dữ liệu cache hoặc log. Secret dùng để tạo HMAC cần được quản lý và xoay vòng theo chính sách vận hành. Cache entry không nên chứa token thô nếu không thật sự cần thiết.

### 5.2. Dùng thời điểm hết hạn tuyệt đối

Khi nhận phản hồi introspection, API tính `expires_at` một lần. Cache hit chỉ đọc entry và kiểm tra thời điểm này; không gia hạn thời điểm hết hạn.

Ví dụ:

```text
received_at = thời điểm nhận phản hồi introspection
ttl = min(positive_ttl, thời gian còn lại đến exp)
expires_at = received_at + ttl

cache.put(key, decision, expires_at)

Khi có request:
  nếu entry tồn tại và now < expires_at:
      dùng decision đã cache
  nếu không:
      gọi introspection và đánh giá lại
```

Trong triển khai thực tế, phép tính thời gian cần dùng nguồn đồng hồ phù hợp và có chính sách xử lý clock skew. Không để cache entry active tồn tại vượt quá `exp` chỉ vì thời điểm trên máy API chậm hơn authorization server.

### 5.3. Phân biệt trạng thái token với quyết định phân quyền

Một số hệ thống cache toàn bộ quyết định “request này được phép” thay vì chỉ cache trạng thái token. Khi đó, entry còn phụ thuộc vào scope, audience, tài nguyên, hành động, tenant hoặc phiên bản chính sách.

Nếu quyền của người dùng thay đổi nhưng cache quyết định phân quyền không được làm mới, API có thể tiếp tục cho phép hành động cũ dù token vẫn active. Nên tách cache trạng thái token khỏi cache quyết định quyền, hoặc đưa toàn bộ ngữ cảnh ảnh hưởng đến quyết định vào khóa và thời hạn cache. Cache quyết định quyền thường cần invalidation khi quyền hoặc chính sách thay đổi.

## 6. Kết hợp TTL với invalidation chủ động

Nếu chỉ dùng TTL, API phải đợi entry tự hết hạn. Có thể rút ngắn độ trễ bằng cách gửi tín hiệu invalidation khi authorization server thu hồi token, phiên hoặc grant.

Một luồng điển hình:

1. Authorization server cập nhật trạng thái token thành inactive.
2. Hệ thống phát sự kiện thu hồi chứa định danh cần thiết, chẳng hạn `iss` và `jti`, hoặc một định danh phiên.
3. Các resource server nhận sự kiện và xóa entry liên quan khỏi cache.
4. Request tiếp theo không còn tìm thấy entry active và phải gọi introspection.
5. TTL vẫn là giới hạn dự phòng nếu một sự kiện bị chậm hoặc thất lạc.

Invalidation cần xử lý được các đặc tính của hệ thống phân tán: sự kiện gửi lặp, đến sai thứ tự, consumer tạm dừng, instance mới khởi động và mất kết nối. Thao tác xóa cache nên idempotent. Consumer cần có khả năng đọc lại sự kiện sau khi phục hồi và đồng bộ lại trạng thái nếu phát hiện khoảng trống.

Nếu cache dùng chung cho nhiều instance, invalidation có thể xóa entry tập trung. Nếu mỗi instance giữ cache trong bộ nhớ, hệ thống phải phân phối sự kiện đến tất cả instance đang phục vụ. Chỉ gửi sự kiện đến một node hoặc một consumer không bảo đảm các API còn lại ngừng dùng kết quả cũ.

Không nên coi sự kiện là cơ chế duy nhất nếu không có bảo đảm giao nhận và khôi phục. TTL hữu hạn là lớp dự phòng quan trọng. Nếu mục tiêu thu hồi là 15 giây, cấu hình TTL 60 giây rồi kỳ vọng sự kiện luôn đến trong vài giây không đáp ứng giới hạn khi sự kiện bị mất.

## 7. Hành vi khi introspection hoặc cache gặp lỗi

Khi cache miss, API thường phải gọi introspection. Nếu authorization server không khả dụng, API cần có chính sách rõ ràng.

- **Fail-closed:** từ chối request khi không thể xác nhận trạng thái token. Cách này bảo vệ tốt hơn trước token đã thu hồi nhưng có thể làm gián đoạn request hợp lệ.
- **Fail-open có giới hạn:** tạm dùng kết quả active đã cache trong một khoảng stale tối đa được định nghĩa trước. Cách này duy trì khả năng phục vụ nhưng kéo dài cửa sổ chấp nhận token.
- **Từ chối khi cache hết hạn:** không dùng kết quả cũ sau `expires_at`; chờ authorization server phục hồi hoặc trả lỗi phù hợp.

Không được âm thầm kéo dài TTL mỗi khi introspection thất bại. Nếu hệ thống cho phép dùng stale entry, phải có giới hạn tuổi stale riêng, chỉ áp dụng cho endpoint được phân loại rủi ro phù hợp và ghi nhận rõ trong telemetry. Các thao tác như thay đổi quyền quản trị, thanh toán hoặc xuất dữ liệu nhạy cảm thường cần chính sách chặt hơn.

Cũng cần tránh tạo cơn bão request khi cache hết hạn đồng loạt. Có thể dùng request coalescing để nhiều request cùng một token chờ một lượt introspection; giới hạn concurrency; đặt timeout; dùng circuit breaker và backoff. Những cơ chế này bảo vệ authorization server nhưng không được biến timeout thành lý do mặc định để chấp nhận token chưa xác minh.

## 8. Ví dụ tính ngân sách độ trễ thu hồi

Một hệ thống đặt mục tiêu: API phải từ chối token bị thu hồi trong tối đa 20 giây. Authorization server cập nhật trạng thái trong tối đa 2 giây. Cache active có TTL tối đa 12 giây. Kênh invalidation thường mất 1 giây nhưng có thể gián đoạn.

Khi invalidation hoạt động, API có thể xóa cache sau khi nhận sự kiện, nên thời gian áp dụng thường gồm thời gian cập nhật trạng thái và thời gian truyền sự kiện. Khi invalidation bị mất, TTL dự phòng quyết định thời gian chờ; ngân sách xấu nhất gần bằng thời gian cập nhật trạng thái cộng TTL còn lại và dung sai đồng hồ. Với các con số trên, hệ thống cần kiểm tra rằng tổng này vẫn nằm trong mục tiêu 20 giây.

Một công thức lập ngân sách bảo thủ là:

`Độ trễ tối đa ≈ độ trễ cập nhật trạng thái + TTL active tối đa + độ trễ áp dụng + dung sai đồng hồ`

Nếu invalidation được bảo đảm trong một giới hạn và được kiểm chứng, có thể đánh giá riêng đường đi có invalidation. Tuy nhiên, SLA cần nêu rõ cách xử lý khi sự kiện không đến; không nên lấy độ trễ trung bình của đường đi tốt nhất làm giới hạn bảo mật.

Ví dụ, nếu mục tiêu là 20 giây nhưng authorization server có thể cập nhật replica trong 5 giây và cache TTL là 20 giây, cấu hình không đáp ứng mục tiêu ngay cả khi invalidation chưa được xét đến. Cần giảm TTL, cải thiện tốc độ cập nhật trạng thái hoặc thiết kế invalidation có bảo đảm và đường dự phòng phù hợp.

## 9. Kiểm thử và quan sát độ trễ

Kiểm thử cần xác nhận cả trạng thái trả về từ introspection lẫn thời điểm từng API thực sự từ chối request. Những tình huống quan trọng gồm:

- Cache `active=true`, thu hồi token ngay sau đó và đo thời gian API tiếp tục chấp nhận.
- Thu hồi token ngay trước khi cache hết hạn; xác nhận entry không bị gia hạn do cache hit.
- Cache `active=false`, sau đó thay đổi trạng thái và đo thời gian API bắt đầu nhận trạng thái mới.
- Gửi request đồng thời khi một entry hết hạn; xác nhận request coalescing tránh nhiều lượt introspection trùng lặp.
- Mô phỏng authorization server chậm hoặc không khả dụng; xác nhận timeout, circuit breaker và fail-open/fail-closed theo chính sách.
- Phát sự kiện invalidation đến nhiều instance; làm một consumer ngừng hoạt động rồi khởi động lại để kiểm tra khả năng đồng bộ.
- Dùng token có `exp` gần kề; xác nhận cache không giữ active vượt quá thời điểm hết hạn.
- Kiểm tra cache key giữa các issuer và audience khác nhau để bảo đảm không dùng nhầm kết quả.

Nên theo dõi tỷ lệ cache hit/miss, tuổi entry active, số entry stale được dùng, độ trễ introspection p95/p99, tỷ lệ lỗi endpoint, số lần invalidation, độ trễ phát đến áp dụng sự kiện và số consumer bị trễ. Một chỉ số quan trọng là thời gian từ lúc authorization server ghi nhận thu hồi đến lúc request đầu tiên bị từ chối ở từng resource server. Có thể ghi nhận thời điểm bằng mã sự kiện hoặc định danh token đã được bảo vệ, tránh ghi bearer token.

## 10. Nguyên tắc thiết kế

- Cache kết quả introspection là một phần của chính sách thu hồi; TTL active phải xuất phát từ mục tiêu độ trễ.
- Tính thời điểm hết hạn tuyệt đối từ lúc nhận phản hồi, không gia hạn TTL theo mỗi cache hit.
- Giới hạn TTL active bởi thời điểm `exp` nếu phản hồi cung cấp claim này.
- Cache âm và cache dương có rủi ro khác nhau; chọn TTL riêng.
- Phân vùng cache theo issuer và ngữ cảnh resource server; không lưu hoặc ghi log bearer token nguyên văn.
- Invalidation giúp cập nhật nhanh nhưng cần TTL dự phòng và quy trình đồng bộ lại.
- Khi introspection lỗi, không tự kéo dài cache vô hạn; quyết định fail-open hay fail-closed theo rủi ro và giới hạn đã công bố.
- Đo độ trễ đầu cuối trên từng API, vì kết quả tốt ở authorization server chưa chứng minh mọi resource server đã áp dụng thu hồi.

Một thiết kế đạt yêu cầu phải chỉ ra được token bị thu hồi có thể còn được chấp nhận tối đa bao lâu, điều gì xảy ra khi invalidation thất bại và cách hệ thống chứng minh giới hạn đó bằng số liệu vận hành.

