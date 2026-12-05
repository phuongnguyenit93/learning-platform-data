# Clock skew: sai lệch đồng hồ khi kiểm tra thời hạn opaque access token

## 1. Vì sao sai lệch vài giây có thể làm OAuth 2.0 gặp lỗi?

Một **Authorization Server (AS)** phát hành opaque access token có thời hạn 15 phút. **Resource Server (RS)** nhận token, gọi introspection để kiểm tra trạng thái và dùng metadata `exp` nếu được cung cấp. Nếu đồng hồ của AS và RS lệch nhau 5 giây, một yêu cầu ở sát thời điểm hết hạn có thể cho hai kết luận khác nhau:

- Đồng hồ RS **chạy nhanh**: RS có thể cho rằng token đã hết hạn, trong khi AS vẫn trả `active: true`.
- Đồng hồ RS **chạy chậm**: RS có thể thấy `exp` chưa tới, trong khi AS đã coi token hết hạn hoặc đã thu hồi.
- Các instance RS khác nhau về đồng hồ hoặc thời điểm làm mới cache: cùng một bearer token có thể thành công ở node này và thất bại ở node khác.

Hiện tượng đó gọi là **clock skew**, tức sai lệch giữa cách các máy quan sát thời gian. Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, cần hiểu nó để xác minh opaque token qua **OAuth 2.0 Token Introspection (RFC 7662)** an toàn, đồng thời quản lý scope, audience, thời hạn, revocation, caching và khả năng chịu lỗi.

**Clock skew không làm token tự có thêm quyền.** Nhưng nó có thể khiến hệ thống **từ chối sớm** hoặc, nếu xử lý thiếu chặt chẽ, **chấp nhận quá thời hạn dự định**. Đây vừa là vấn đề tính khả dụng, vừa là vấn đề an ninh.

> **Nguyên tắc:** Đồng bộ đồng hồ là nền tảng. Chỉ áp dụng khoảng dung sai thời gian (*leeway*) nhỏ, có giới hạn và theo hợp đồng; không coi clock skew là lý do bỏ qua `active`, `exp`, `nbf`, audience, scope hoặc trạng thái thu hồi.

## 2. Đồng hồ của những thành phần nào liên quan?

Một hệ thống phân tán có nhiều nguồn thời gian:

| Thành phần | Dùng thời gian để làm gì? | Rủi ro khi lệch giờ |
| --- | --- | --- |
| **Authorization Server** | Ghi thời điểm phát hành, hạn dùng, đánh giá trạng thái token/grant | Phát token với mốc quá khứ/tương lai; introspection trả khác nhau giữa AS instance |
| **Resource Server** | Xác minh thời hạn metadata, hết hạn cache, lập audit | Chấp nhận muộn hoặc từ chối sớm |
| **Client** | Lên lịch xin token mới dựa trên `expires_in`, làm mới trước hạn | Refresh quá sớm/quá muộn; request API thất bại |
| **Kho trạng thái AS** | Lưu `expires_at`, `revoked_at`, thời điểm phiên bản grant | Các writer/reader có thể quan sát trạng thái và timestamp không nhất quán |
| **Cache introspection RS** | Tính thời gian sống entry, nhận invalidation | Metadata `active:true` có thể được dùng quá lâu |
| **Gateway/sidecar** | Xác minh JWT hoặc sender proof nếu được giao nhiệm vụ | Kết quả khác logic trong RS |
| **Hệ thống audit** | Ghi thứ tự sự kiện, theo dõi trễ thu hồi | Đánh giá sai thời gian sự cố hoặc SLO |

Clock skew khác với **độ trễ mạng**, **replication lag** và **cache staleness**:

- *Clock skew*: đồng hồ hai máy không cùng chỉ đúng một thời điểm.
- *Network latency*: request/response truyền từ máy này sang máy khác cần thời gian.
- *Replication lag*: bản sao trạng thái token chưa thấy bản ghi mới hoặc sự kiện thu hồi.
- *Cache staleness*: RS dùng một snapshot introspection từ trước thay đổi trạng thái.

Những yếu tố có thể **cộng dồn**, nhưng cần đo riêng để tìm đúng nguyên nhân. Nếu một RS dùng cache 60 giây sau khi revoke, đồng bộ đồng hồ hoàn hảo **không làm cache nhận biết revoke ngay**.

## 3. Những mốc thời gian thường gặp: `exp`, `nbf`, `iat` và `expires_in`

### 3.1. `exp` — expiration time

`exp` là thời điểm token **không còn được chấp nhận** theo ngữ nghĩa claim tương ứng. Trong **JWT (RFC 7519)**, thời điểm hiện tại phải **trước** thời điểm `exp` để token còn hợp lệ:

```text
Hợp lệ theo ranh giới exp (không áp dụng leeway):
    now < exp

Hết hạn:
    now >= exp
```

**Tại đúng thời điểm `exp`, token đã hết hạn**, không phải còn dùng được trong một giây cuối. Những triển khai tự dùng `now <= exp` dễ gây lỗi ranh giới.

### 3.2. `nbf` — not before

`nbf` là thời điểm token **chưa được dùng trước thời điểm này**:

```text
Hợp lệ theo ranh giới nbf (không áp dụng leeway):
    now >= nbf
```

Nếu RS đi trước đồng hồ AS 3 giây, token có `nbf` được cấp theo AS có thể bị RS xem là chưa đủ điều kiện hoặc đủ điều kiện sớm tùy cách đồng hồ được đặt.

### 3.3. `iat` — issued at

`iat` mô tả thời điểm token được phát hành. **`iat` không phải mặc định là điều kiện hết hạn hoặc hiệu lực bắt đầu**. Một hệ thống có thể có chính sách từ chối `iat` nằm quá xa trong tương lai, hoặc giới hạn tuổi token cho một hoạt động nhạy cảm, nhưng phải **định nghĩa rõ chính sách riêng**.

Không thay thế `nbf` bằng `iat` hoặc tự kết luận mọi token có `iat > now` là giả nếu profile/hợp đồng không quy định. Ngược lại, một `iat` cách hiện tại nhiều giờ không tự chứng minh token đã hết hạn nếu `exp` và chính sách không cho biết như vậy.

### 3.4. `expires_in` — thời lượng, không phải mốc tuyệt đối

Trong token response OAuth 2.0, `expires_in` thường là **số giây tuổi thọ access token được biểu diễn tương đối**. Ví dụ:

```json
{
  "access_token": "otk_example_reference",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

Client có thể dùng `expires_in` để **lên lịch refresh sớm**, nhưng RS **không được lấy giá trị do Client tự gửi** làm thời hạn tin cậy. Nguồn có thẩm quyền cho RS là trạng thái và metadata token được AS xác minh, hoặc cơ chế token validation được hai bên thỏa thuận.

## 4. Đơn vị thời gian: giây Unix, mili giây và múi giờ

Trong RFC 7519, `exp`, `nbf` và `iat` sử dụng kiểu **NumericDate**: số giây kể từ epoch Unix `1970-01-01T00:00:00Z`, theo quy ước thời gian POSIX/UTC. NumericDate có thể biểu diễn phần lẻ giây. Khi RFC 7662 trả các mốc này, ngữ nghĩa thời gian tương ứng được áp dụng.

Các lỗi thường gặp:

| Sai lầm | Ví dụ | Hậu quả |
| --- | --- | --- |
| Nhầm giây với mili giây | So `exp=1893456000` với `Date.now()≈1893456000000` | Token bị coi hết hạn rất sớm |
| Nhầm timezone | Coi `exp` là 20:00 giờ địa phương dù thực tế biểu diễn UTC | Lệch hàng giờ, không phải vài giây |
| Ép `exp` thành chuỗi và so từ điển | `"100" < "99"` theo so chuỗi | Kết quả sai |
| Làm tròn không có quy tắc | `Math.round(nowSeconds)` | Sai ranh giới quanh `exp` |
| Dùng giờ hiển thị của máy người dùng để cấp quyền server-side | Client tự khai thời gian | Người gọi có thể chỉnh hoặc giả lập |
| Không kiểm tra dữ liệu thời gian | JSON `exp` thành object/`NaN` trong mã | Logic có thể bỏ qua điều kiện hết hạn |

**UTC không phải biện pháp đồng bộ đồng hồ**. Hai máy đều hiển thị UTC vẫn có thể lệch 7 giây. Múi giờ là cách **biểu diễn** thời gian; clock skew là sai lệch **thời điểm mà các máy cho là hiện tại**.

Nếu một ứng dụng đang ở múi giờ `Asia/Ho_Chi_Minh`, việc hiển thị ngày giờ cho người dùng có thể chuyển sang UTC+07:00, nhưng kiểm tra token vẫn nên so sánh **timestamp tuyệt đối** theo hợp đồng, không thêm/bớt 7 giờ bằng tay.

## 5. Ví dụ cùng token, ba máy khác nhau về thời gian

Giả sử một opaque token có `exp` tương ứng **12:00:10 UTC**. Tại thời điểm thực tế **12:00:08 UTC**:

| Thành phần | Thời gian đồng hồ đang báo | Nhận định nếu so `now < exp` |
| --- | --- | --- |
| AS đúng giờ | 12:00:08 | Token chưa hết hạn |
| RS-A chạy nhanh 4 giây | 12:00:12 | Cho rằng token đã hết hạn, từ chối sớm |
| RS-B chạy chậm 5 giây | 12:00:03 | Cho rằng còn 7 giây, dù thực tế chỉ còn 2 giây |

Đến thời điểm thực tế **12:00:13 UTC**, RS-B vẫn báo **12:00:08**. Nếu chỉ kiểm tra đồng hồ RS và metadata `exp`, nó có thể **chấp nhận token quá hạn thực tế 3 giây**.

Khi RS gọi introspection **mới** và AS đã đánh giá token là `active:false`, RS phải từ chối dù đồng hồ RS vẫn chậm. Tuy nhiên nếu RS có **cache dương từ trước**, câu chuyện phức tạp hơn vì cache chưa có phản hồi mới.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R1 as RS-A clock nhanh +4s
    participant R2 as RS-B clock chậm -5s
    participant A as AS clock chuẩn
    Note over A: exp của token = 12:00:10 UTC
    Note over C: Thời điểm thực tế 12:00:08 UTC
    C->>R1: Request với opaque token
    R1->>A: Introspect
    A-->>R1: active=true, exp=12:00:10
    R1->>R1: Local now=12:00:12, đã vượt exp
    R1-->>C: Từ chối sớm theo policy
    C->>R2: Request với cùng token
    R2->>A: Introspect
    A-->>R2: active=true, exp=12:00:10
    R2->>R2: Local now=12:00:03, chưa hết exp
    R2-->>C: Có thể cho phép nếu đủ audience/scope/quyền
```

Sơ đồ chỉ minh họa ảnh hưởng clock skew đối với **bước kiểm tra `exp` tại RS**. Một triển khai khác có thể ủy thác điều kiện thời gian cho AS đã xác thực hoặc có hợp đồng leeway riêng, nhưng **không có quy tắc chung rằng mọi RS phải cho phép sau `exp`**.

## 6. Clock skew liên hệ thế nào với token introspection?

Theo **OAuth 2.0 Token Introspection (RFC 7662)**, RS có thể gửi token tới AS:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_reference&token_type_hint=access_token
```

Ví dụ AS trả:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "iat": 1893455100,
  "nbf": 1893455100,
  "exp": 1893456000
}
```

**`active` là thuộc tính bắt buộc trong một phản hồi introspection thành công.** Các trường `exp`, `nbf`, `iat`, `scope`, `aud` và `iss` là **tùy chọn theo RFC 7662**, nhưng một hợp đồng RS–AS có thể yêu cầu chúng để kiểm tra đầy đủ.

**Introspection `active:true` là nhận định AS về trạng thái token tại thời điểm AS kiểm tra**, không phải một “chứng chỉ vĩnh viễn”. RS phải kiểm tra thêm scope/audience/quyền tài nguyên và, nếu hợp đồng yêu cầu, kiểm tra cả thời gian với chính sách clock skew.

Nếu AS trả:

```json
{
  "active": false
}
```

RS **phải từ chối**. Không được lập luận “AS có thể chạy nhanh 5 giây nên vẫn cho qua token dù `active:false`”. `active:false` cũng có thể do token bị thu hồi, không tồn tại hoặc không được công bố trạng thái cho caller; không thể mặc định đây chỉ là lỗi đồng hồ.

Nếu AS timeout hoặc trả `5xx`, đó là **không xác minh được**, không phải một `active:true` ngầm định.

## 7. Phân biệt đồng hồ AS và đồng hồ RS trong quyết định cuối cùng

AS và RS có thể chịu các trách nhiệm khác nhau:

- **AS** đánh giá token có đang tồn tại, thuộc grant hợp lệ, chưa bị thu hồi và còn hiệu lực theo đồng hồ/chính sách có thẩm quyền không.
- **RS** kiểm tra metadata có đến từ **AS tin cậy**, `active`, đúng audience, đủ scope và quyền truy cập bản ghi. RS có thể áp dụng kiểm tra `exp` hoặc `nbf` bổ sung nếu hợp đồng yêu cầu.

Có hai mô hình thiết kế:

| Mô hình | Cách kiểm tra thời gian | Yêu cầu |
| --- | --- | --- |
| **AS quản lý hoàn toàn hiệu lực thời gian** | RS tin vào `active` từ introspection mới và không tự tính `exp` nếu hợp đồng cho phép | AS phải kiểm tra hạn đúng; RS phải có cache/TTL phù hợp và xác thực nguồn |
| **AS xác minh trạng thái, RS kiểm tra `exp`/`nbf` thêm** | RS áp dụng policy thời gian trên metadata do AS trả | Cần mốc thời gian có mặt, đơn vị đúng, đồng hồ RS đồng bộ và quy tắc leeway chính xác |

Mô hình đầu **không cho phép RS tin snapshot `active:true` không giới hạn**. Nếu cache introspection, RS cần deadline bảo thủ; khi cache hết hiệu lực phải introspect lại.

Mô hình thứ hai tạo thêm một lớp kiểm soát nhưng có thể gây **false rejection** nếu đồng hồ RS chạy nhanh. Ngược lại, nếu RS dùng dung sai quá rộng cho `exp`, nó có thể **mở rộng thời gian sử dụng token** ngoài ý định.

Không có lợi ích khi cả AS lẫn RS đều “cộng thêm vài phút” vào cùng một hạn dùng mà không thiết kế rủi ro tổng thể. **Leeway của nhiều tầng không được tự cộng dồn để tạo một cửa sổ chấp nhận lớn hơn mong muốn**.

## 8. Leeway là gì và được phép áp dụng đến đâu?

**Leeway** là một khoảng thời gian dung sai nhỏ được cấu hình để tránh từ chối sai do đồng hồ hoặc độ trễ. RFC 7519 cho phép một mức dung sai nhỏ cho `exp` và `nbf` trong quá trình xác minh JWT để tính đến clock skew; chuẩn **không bắt buộc một con số duy nhất**.

Ví dụ khi một JWT verifier chấp nhận leeway `L=3` giây:

```text
Không leeway:
    exp hợp lệ khi now < exp
    nbf hợp lệ khi now >= nbf

Một chính sách JWT có leeway 3s:
    exp có thể được chấp nhận khi now < exp + 3
    nbf có thể được chấp nhận khi now + 3 >= nbf
```

**Đây là lựa chọn của một policy xác minh JWT**, không phải nghĩa bắt buộc của RFC 7662 và không phải khuyến nghị mặc định kéo dài hạn opaque access token.

### Cân nhắc khác nhau cho `exp` và `nbf`

| Kiểm tra | Dung sai có thể giúp gì? | Nguy cơ |
| --- | --- | --- |
| **`nbf`** | Tránh từ chối token vừa được cấp khi đồng hồ RS còn chậm | Chấp nhận token **trước thời điểm được phép sử dụng** |
| **`exp`** | Tránh từ chối sớm khi đồng hồ RS chạy nhanh | Cho phép token **sau thời điểm hết hạn** |
| **`iat`** | Tránh coi token mới phát hành là “đến từ tương lai” vì đồng hồ RS chậm | Bỏ qua token có timestamp bất thường do sai cấu hình hoặc tấn công nếu dùng quá rộng |

Với API nhạy cảm, có thể chọn **không cho leeway phía sau `exp`** và thay vào đó đồng bộ đồng hồ nghiêm ngặt, dùng khoảng an toàn (*safety margin*) để ngừng dùng token **sớm hơn**. Nếu policy chấp nhận leeway `exp`, cần ghi rõ **thời gian sử dụng được mở rộng tối đa** và kiểm thử.

**Không dùng một biến cấu hình `CLOCK_SKEW=300` ở mọi thành phần mà không xét nó kéo dài những điều kiện nào.** Với bearer token bị đánh cắp, thêm 300 giây có thể là mở thêm 5 phút sử dụng token.

## 9. Không tự mở rộng `exp` khi đã có `active:false` từ AS

Giả sử token có `exp=12:00:10` và RS đo `now=12:00:12`. AS trả:

```json
{"active": false}
```

RS phải từ chối, **bất kể đã cấu hình leeway 3 giây cho việc kiểm tra `exp` cục bộ**. Dung sai không biến một token đã được AS kết luận inactive thành active.

Ngược lại, giả sử AS trả `active:true`, nhưng `exp` có mặt và RS đo `now=12:00:12`:

- Nếu hợp đồng RS yêu cầu `now < exp` không leeway → RS từ chối.
- Nếu hợp đồng áp dụng leeway giới hạn cho `exp` → RS có thể chấp nhận trong khoảng đó khi mọi điều kiện khác đạt, đồng thời chịu rủi ro mở rộng lifetime.
- Nếu AS là nguồn quyết định thời gian duy nhất theo hợp đồng → RS vẫn phải áp dụng TTL/cache policy và quyền tài nguyên, không tự tăng `active` sau khi cache hết hạn.

Điều quyết định là **policy được định nghĩa trước**, không phải sửa quy tắc tạm thời vì một request cụ thể thất bại.

### Với `nbf` cũng vậy

Token có `nbf` trong tương lai và AS trả `active:false` không thể được RS cho phép bằng cách “trừ 5 giây”. Nếu AS trả `active:true` nhưng `nbf` trong tương lai theo đồng hồ RS, RS phải tuân thủ hợp đồng kiểm tra thời gian đã định nghĩa, không tự chọn cách có lợi cho availability nhất.

## 10. Đồng hồ lệch bao nhiêu thì chấp nhận được?

Không có một con số áp dụng cho mọi hệ thống. Một dịch vụ đọc ảnh công khai có thể có yêu cầu khác API tài chính hoặc API điều khiển hạ tầng. Điều cần quy định:

1. **Mức sai lệch đồng hồ tối đa** chấp nhận cho AS, RS, gateway và các node xác minh.
2. **Leeway riêng** cho các kiểm tra cần dung sai, nếu có; không nhất thiết dùng cùng mức cho `exp`, `nbf` và proof replay.
3. **Ngân sách rủi ro**: token có được chấp nhận quá `exp` không và trong bao lâu?
4. **Ngưỡng cảnh báo và hành động** khi NTP mất đồng bộ hoặc độ lệch vượt ngưỡng.
5. **Kiểm tra đồng bộ đa vùng**: các AS/RS instance khác nhau phải đưa ra quyết định nhất quán theo chính sách.

Ví dụ chính sách **minh họa**, không phải giá trị tiêu chuẩn:

```yaml
time_validation:
  clock_offset_warning_seconds: 1
  clock_offset_critical_seconds: 3
  not_before_leeway_seconds: 2
  expiration_leeway_seconds: 0
  cache_expiration_safety_margin_seconds: 3
```

Diễn giải: hệ thống muốn phát hiện đồng hồ sai hơn 1 giây, hành động ở ngưỡng 3 giây, cho phép dung sai tối đa 2 giây ở `nbf` theo hợp đồng và **không cho token sống quá `exp` vì leeway RS**. Cache có safety margin để giảm rủi ro đồng hồ RS chạy chậm.

**Không sao chép nguyên cấu hình này vào production.** Các giá trị phải xuất phát từ yêu cầu nghiệp vụ, độ chính xác thời gian thực tế, SLO và threat model.

## 11. Đồng bộ thời gian: NTP, chrony, PTP và sự giám sát

Phòng ngừa clock skew tốt hơn sửa mọi lỗi bằng leeway rộng. Trong hạ tầng thực tế, máy chủ cần cơ chế đồng bộ thời gian như **NTP** (ví dụ dịch vụ `chrony`/`systemd-timesyncd` trên hệ điều hành phù hợp) hoặc **PTP** khi cần độ chính xác cao và nền tảng hỗ trợ.

Một số thực hành:

- Dùng **nguồn thời gian đáng tin cậy**, có cấu hình và giám sát; tránh lấy thời gian từ một endpoint tùy ý do Client kiểm soát.
- Theo dõi **clock offset**, tình trạng đồng bộ, độ ổn định và nguồn đồng bộ ở từng node.
- Cảnh báo khi offset vượt ngưỡng; xác định liệu một RS lệch giờ có cần **ngừng cấp quyền** tới khi đồng bộ lại không.
- Kiểm tra image/container, host clock và môi trường ảo hóa; container thường dùng đồng hồ host, nên lỗi host ảnh hưởng mọi container trên đó.
- Kiểm tra hành vi sau restart, snapshot/restore VM, suspend/resume và failover vùng.
- Xác nhận chính sách tương thích với cách hệ thống xử lý leap second hoặc *leap smear* của nhà cung cấp hạ tầng.

**NTP không bảo đảm mọi node luôn đúng tuyệt đối**. Độ trễ mạng, thiết bị, cấu hình, nguồn đồng bộ, tấn công vào đường thời gian và sự kiện hệ thống có thể gây sai lệch. Theo dõi offset thực tế quan trọng hơn chỉ kiểm tra “dịch vụ NTP đang chạy”.

### Không lấy giờ từ HTTP `Date` chưa được xác thực

Một AS có thể trả header `Date`, nhưng RS không nên tự coi đó là nguồn thời gian chuẩn để nới quyền, đặc biệt nếu response có thể bị trung gian thay đổi hoặc không có hợp đồng. Có thể dùng timestamp từ hệ thống tin cậy cho **quan sát/đối chiếu**; cơ chế hiệu chỉnh đồng hồ phải thuộc tầng quản trị thời gian, không do từng request OAuth tự quyết.

## 12. Wall clock và monotonic clock dùng khác nhau

Đây là khác biệt quan trọng cho bảo mật:

| Loại đồng hồ | Dùng cho việc gì? | Lưu ý |
| --- | --- | --- |
| **Wall clock / UTC timestamp** | So sánh mốc tuyệt đối `exp`, `nbf`, `iat` và ghi audit | Có thể nhảy tiến/lùi khi chỉnh giờ, khởi động lại hoặc đồng bộ |
| **Monotonic clock** | Đo thời lượng timeout, TTL trong một tiến trình, latency | Không biểu diễn một ngày giờ UTC và không dùng trực tiếp để so `exp` |

Ví dụ `expires_at=12:00:10 UTC` cần được so với một **wall clock UTC tin cậy**. Nhưng cache entry có `ttl=5 giây` nên được quản lý theo **thời gian trôi qua** bằng cơ chế monotonic của runtime/cache nếu có.

Nếu wall clock RS bị chỉnh lùi 2 phút sau khi cache được tạo, một TTL triển khai bằng biểu thức `expires_at_wall - now_wall` có thể vô tình dài hơn. Monotonic deadline giúp TTL tiến về phía hết hạn trong cùng tiến trình, dù wall clock có điều chỉnh nhỏ.

Tuy nhiên **monotonic không giải quyết hết**:

- Sau restart, cần tái tạo trạng thái cache theo quy tắc đáng tin cậy; không tái dùng deadline monotonic của một tiến trình cũ.
- Khi wall clock không còn đáng tin, so `exp` tuyệt đối vẫn có rủi ro.
- Cache phân tán có thể có TTL do server cache quản lý; phải hiểu đồng hồ và cơ chế của hệ thống đó.

**Một chiến lược tốt thường dùng cả hai**: wall clock được đồng bộ để kiểm tra timestamp tuyệt đối và monotonic duration để quản lý timeout/TTL.

## 13. Cache introspection: chỗ clock skew dễ trở thành lỗ hổng

Opaque token thường được RS xác minh bằng introspection; việc gọi AS trên mọi request có thể tốn latency. RS có thể **cache phản hồi `active:true` trong thời gian ngắn** nếu chính sách cho phép.

Giả sử AS trả:

```json
{
  "active": true,
  "exp": 1893456000,
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"]
}
```

Để không giữ metadata quá lâu, cache dương cần có TTL giới hạn bởi nhiều điều kiện:

```text
remaining_seconds = exp - trusted_rs_now

positive_ttl = min(
    configured_max_positive_ttl,
    remaining_seconds - expiration_safety_margin,
    revocation_staleness_budget,
    other_security_limits
)

if positive_ttl <= 0:
    do_not_cache_as_positive()
else:
    cache_verified_metadata_for_bounded_ttl(positive_ttl)
```

`expiration_safety_margin` là khoảng **rút ngắn**, không phải kéo dài, TTL nhằm xử lý clock skew theo policy. Nếu RS có thể chạy chậm vài giây, dùng `exp - now` không margin có thể khiến một cache entry sống **quá `exp` trong thời gian thực**.

**Cảnh báo:** Không chỉ tính TTL một lần rồi bỏ mọi kiểm tra. Khi cache hit, RS vẫn phải xác minh cache còn hạn, đối chiếu audience/scope/quyền và xét chính sách thời gian hiện tại nếu hợp đồng yêu cầu. Nếu `exp` thiếu, RS cần hợp đồng AS–RS đủ tin cậy để chọn TTL bảo thủ hoặc không cache; nếu `exp` là bắt buộc thì phải từ chối.

### Cache key và trạng thái theo resource

Cache key không chỉ là token hay `sub` khi kết quả introspection phụ thuộc issuer, RS/caller, audience, tenant hoặc policy. Có thể tạo **fingerprint/HMAC được bảo vệ** từ token và các chiều ngữ cảnh để không ghi raw token vào key dễ lộ. Cache dương phải được bảo vệ và không chia sẻ metadata tùy tiện giữa các RS.

**Không gia hạn TTL khi AS mất kết nối**. Nếu thời gian cache đã hết nhưng introspection timeout, RS không được giữ token “active thêm 5 phút cho ổn định dịch vụ”.

## 14. Clock skew, thu hồi token và độ trễ phát hiện

Một token có thể bị thu hồi **trước** `exp`. Thời gian RS ngừng chấp nhận sau revoke phụ thuộc vào:

- AS cam kết thay đổi trạng thái lúc nào (`t_commit`).
- Các AS replica có thấy revoke đúng lúc hay không.
- RS có đang dùng cache introspection dương hay không.
- Sự kiện invalidation có tới mọi RS instance hay không.
- Đồng hồ và metric có được đo trên cùng một cơ sở thời gian tin cậy hay không.

```mermaid
sequenceDiagram
    autonumber
    participant R as Resource Server
    participant K as Introspection cache
    participant A as Authorization Server
    R->>A: Introspect token T
    A-->>R: active=true, exp=...
    R->>K: Cache với TTL bảo thủ
    Note over A: t_commit: revoke token T
    Note over R: Đồng hồ RS lệch -4 giây
    R->>K: Request tiếp, cache hit
    K-->>R: Metadata active=true từ trước revoke
    Note over R: Sau khi TTL hết/invalidation
    R->>A: Introspect lại T
    A-->>R: active=false nếu AS thấy revoke
    R->>R: Từ chối token
```

Leeway **không phải cơ chế khôi phục trạng thái thu hồi**. Dù thời gian local RS còn trước `exp`, một response `active:false` từ AS tin cậy phải bị từ chối.

### Không đo SLO thu hồi chỉ bằng hai timestamp tùy ý

Nếu AS ghi `t_commit=12:00:05` nhưng đồng hồ RS lệch 4 giây, việc lấy `t_enforced_RS - t_commit_AS` trực tiếp có thể tạo **độ trễ âm hoặc sai vài giây**. Để đo SLO chính xác cần đồng bộ thời gian, đo offset/độ không chắc chắn và có thể dùng phép đo end-to-end từ một tác nhân kiểm thử có đồng hồ monotonic đáng tin cậy.

Một tuyên bố “mọi RS từ chối trong 10 giây sau revoke” cần kiểm thử **toàn bộ các zone/instance**, không chỉ xác nhận AS database đã ghi `revoked_at`.

## 15. Clock skew tại AS: token vừa cấp nhưng RS chưa dùng được

Clock skew có thể ảnh hưởng cả **thời điểm phát hành**:

1. AS-A tạo token lúc đồng hồ của nó báo 12:00:05, ghi `nbf=12:00:05`.
2. RS-B đang chậm 8 giây nên báo 11:59:57.
3. Token vừa được Client nhận và gọi API.
4. Nếu RS-B kiểm tra `now >= nbf` độc lập, nó từ chối dù token vừa phát hành thành công.

Đây là **false rejection do clock skew**, không nhất thiết là token giả. Cách giải quyết:

- Đồng bộ AS-A và RS-B trước hết.
- Xác định RS có cần tự kiểm tra `nbf` hay AS `active` đã là nguồn quyết định theo hợp đồng.
- Nếu dùng leeway cho `nbf`, giới hạn nó bằng mức đã chấp nhận và đánh giá hệ quả chấp nhận sớm.
- Không biến mọi `active:false` từ AS thành `active:true` bằng “clock skew”.

Một vấn đề khác là **read-after-issue replication lag**: AS-A đã ghi token nhưng AS-B chưa thấy bản ghi. Đó là **độ trễ dữ liệu**, không phải sai đồng hồ. Tăng leeway `nbf` không chữa được lỗi AS introspection chưa đọc thấy token.

### Khi AS phát hành `exp` dựa trên đồng hồ sai

Nếu AS clock nhanh hoặc chậm nhiều, ngay **timestamp ghi vào token record** cũng có thể khác thời điểm thực. Giải pháp không phải chỉ sửa verifier RS: cần bảo vệ **đồng hồ nguồn phát hành**, kiểm thử issuance và cân nhắc thu hồi/reissue những token được phát sai thời gian theo mức độ rủi ro.

## 16. Clock skew trong Client: làm mới token trước hạn

Client thường nhận `expires_in` và có thể phải xin access token mới trước khi token hết hạn. Nếu Client đợi tới đúng **giây cuối cùng**:

- Network latency và thời gian xử lý request có thể khiến token hết hạn trước khi RS kiểm tra.
- Client clock không chính xác có thể lên lịch trễ.
- Một cụm nhiều Client instance có thể cùng refresh, gây *thundering herd*.

Ví dụ `expires_in=900` giây, Client có thể lập lịch refresh **sớm hơn hạn** một khoảng phù hợp với latency, độ lệch giờ và độ biến thiên tải. Một cách tính dựa trên thời lượng:

```text
received_at_mono = monotonic_now()
expires_in_seconds = 900
refresh_early_seconds = configured_safety_window

refresh_deadline_mono =
    received_at_mono + expires_in_seconds - refresh_early_seconds
```

Client không nên sửa `expires_in` thành một con số lớn hơn để “khỏi phải refresh”. Trường này dùng để điều phối lịch trình; **RS vẫn có quyền từ chối** dựa trên trạng thái thật tại AS.

Khi dùng refresh token rotation, các request refresh đồng thời cần cơ chế quản lý nhất quán ở Client và giao dịch nguyên tử tại AS. Đồng hồ được đồng bộ **không thay thế** chống replay hoặc bảo vệ refresh token.

## 17. Opaque token và JWT khác nhau thế nào về clock skew?

| Chủ đề | Opaque access token + introspection | JWT access token xác minh cục bộ |
| --- | --- | --- |
| Nguồn trạng thái | AS quản lý token/grant và trả `active` | RS kiểm chữ ký và claim từ JWT đã được phát hành |
| Kiểm tra `exp` | Có thể ở AS và/hoặc RS theo hợp đồng | RS thường kiểm tra trực tiếp claim `exp` |
| Kiểm tra `nbf` | AS/RS theo hợp đồng, field có thể không được trả | RS kiểm `nbf` nếu có theo profile/verifier |
| Clock skew điển hình | Lệch AS–RS, RS cache, AS replicas | Lệch issuer–verifier và các gateway xác minh |
| Leeway | **Chính sách riêng**, RFC 7662 không bắt buộc mở rộng `exp` | RFC 7519 cho phép leeway nhỏ khi xác minh `exp`/`nbf` |
| Thu hồi trước hạn | AS có thể trả `active:false` khi thấy trạng thái mới | Cần cơ chế trạng thái bổ sung nếu muốn thu hồi ngay |
| Khi AS outage | RS có thể không introspect được khi cache miss | RS có thể verify cục bộ nếu có khóa tin cậy và policy phù hợp |
| Vai trò của cache | Cache response introspection có TTL và nguy cơ stale | Cache khóa/JWKS hoặc trạng thái revoke cũng có giới hạn riêng |

**Đọc claim JWT không đồng nghĩa xác minh**. Trước khi tin `exp`/`nbf`/`iss`/`aud`, RS phải xác minh chữ ký, thuật toán và nguồn khóa theo issuer đã cấu hình, cùng token type/profile phù hợp. Không lấy dữ liệu claim từ một JWT chưa xác minh để quyết định cấp quyền.

Với opaque token, đừng thử Base64-decode chuỗi rồi suy ra `exp`. **Token format không quyết định một mình policy thời gian**; cơ chế xác minh và hợp đồng AS–RS mới là nguồn tin cậy.

## 18. Ví dụ mã kiểm tra thời hạn tại RS theo chính sách bảo thủ

Ví dụ **Node.js/JavaScript minh họa** sau giả định **RS đã nhận một introspection response từ AS được xác thực**, hợp đồng yêu cầu `exp` kiểu Number và yêu cầu kiểm tra `iss`, `aud`. RS chọn **không kéo dài `exp`**, cho leeway nhỏ với `nbf` và dùng safety margin để tránh chấp nhận sát hạn.

```javascript
const POLICY = Object.freeze({
  issuer: "https://auth.example.test",
  audience: "https://orders-api.example.test",
  requiredScope: "orders.read",
  notBeforeLeewaySeconds: 2,
  expirationSafetyMarginSeconds: 3
});

function validNumericDate(value) {
  // RFC 7519 NumericDate có thể chứa phần lẻ giây.
  return typeof value === "number" && Number.isFinite(value);
}

function matchesAudience(aud, expected) {
  if (typeof aud === "string") return aud === expected;
  return Array.isArray(aud) &&
    aud.every(x => typeof x === "string") &&
    aud.includes(expected);
}

function parseScopeSet(rawScope) {
  if (typeof rawScope !== "string") return new Set();
  if (rawScope.length === 0) return new Set();
  // Giả định response scope tuân thủ danh sách SP-delimited.
  return new Set(rawScope.split(" "));
}

function validateIntrospectionMetadata(meta, nowMillis = Date.now()) {
  if (!meta || typeof meta !== "object" || Array.isArray(meta)) {
    return { ok: false, reason: "bad_response" };
  }
  if (meta.active !== true) {
    return { ok: false, reason: "inactive" };
  }
  if (meta.iss !== POLICY.issuer ||
      !matchesAudience(meta.aud, POLICY.audience)) {
    return { ok: false, reason: "issuer_or_audience_mismatch" };
  }

  if (!validNumericDate(meta.exp)) {
    return { ok: false, reason: "missing_or_invalid_exp" };
  }
  if (meta.nbf !== undefined && !validNumericDate(meta.nbf)) {
    return { ok: false, reason: "invalid_nbf" };
  }
  if (meta.iat !== undefined && !validNumericDate(meta.iat)) {
    return { ok: false, reason: "invalid_iat" };
  }

  const nowSeconds = nowMillis / 1000; // JS Date.now() là ms.

  // Bảo thủ: ngừng dùng sớm, KHÔNG cộng leeway vào exp.
  if (nowSeconds >=
      meta.exp - POLICY.expirationSafetyMarginSeconds) {
    return { ok: false, reason: "expired_or_too_close_to_expiry" };
  }

  if (meta.nbf !== undefined &&
      nowSeconds + POLICY.notBeforeLeewaySeconds < meta.nbf) {
    return { ok: false, reason: "not_yet_valid" };
  }

  const grantedScopes = parseScopeSet(meta.scope);
  if (!grantedScopes.has(POLICY.requiredScope)) {
    return { ok: false, reason: "insufficient_scope" };
  }

  return { ok: true, principal: meta.sub ?? null };
}
```

**Đây chỉ là một thành phần của middleware**, không phải toàn bộ token validation. Trước khi gọi hàm, RS phải đã xác thực AS và introspection caller, kiểm tra HTTP/schema, xử lý timeout/`5xx`, TTL cache, giới hạn token size và xác định issuer đáng tin từ cấu hình. Sau khi `ok:true`, RS vẫn phải kiểm tra quyền trên bản ghi, tenant, Client và các sender constraints nếu có.

Phần xử lý `iat` trong ví dụ chỉ kiểm tra **kiểu dữ liệu**, không kiểm tra “quá xa tương lai”, vì đó phải là policy **được chọn riêng**. Nếu route yêu cầu điều kiện `iat` khác, cần viết rõ và kiểm thử.

Đoạn `parseScopeSet` minh họa; production nên kiểm tra cú pháp `scope` theo hợp đồng, không chấp nhận dữ liệu malformed hoặc wildcard ngầm định. **Bảo vệ đồng hồ RS khỏi sai lệch lớn** vẫn cần thiết dù có safety margin.

## 19. Ví dụ tính TTL cache không vượt mốc thời gian

Một phản hồi introspection có thể được dùng nhiều request nếu RS cache ngắn hạn. Giả sử RS có `nowSeconds` đã được đồng bộ, `exp` bắt buộc và chính sách cho phép cache tối đa 10 giây.

```javascript
function positiveCacheTtlSeconds(meta, nowSeconds, config) {
  if (meta?.active !== true ||
      typeof meta.exp !== "number" ||
      !Number.isFinite(meta.exp)) {
    return 0;
  }

  const remaining =
    meta.exp - nowSeconds - config.expirationSafetyMarginSeconds;
  return Math.max(
    0,
    Math.min(
      config.maxPositiveTtlSeconds,
      config.revocationStalenessBudgetSeconds,
      remaining
    )
  );
}

// Ví dụ cấu hình (không phải mức mặc định chung):
// maxPositiveTtlSeconds: 10
// revocationStalenessBudgetSeconds: 6
// expirationSafetyMarginSeconds: 3
```

Khi cache entry được tạo, một implementation nên đặt **deadline bằng monotonic duration** trong thời gian tiến trình còn sống, thay vì liên tục cộng tuổi thọ dựa trên wall clock có thể chỉnh lùi.

**Tuy nhiên, TTL và kiểm tra `exp` không phải hai thứ độc lập tuyệt đối.** Nếu đồng hồ AS phát hành `exp` sai 2 phút hoặc RS clock lệch lớn hơn safety margin đã thiết kế, ngay cả công thức bảo thủ cũng không bảo đảm deadline theo thời gian thực. Vì vậy cần **đo offset và có hành vi fail closed khi vượt ngưỡng**.

### `exp` không có trong introspection response

RFC 7662 không bắt buộc `exp`. Có hai khả năng được thiết kế trước:

1. Hợp đồng API/RS yêu cầu `exp` → thiếu `exp` là **lỗi thiếu bằng chứng**, RS từ chối và không cache dương.
2. Hợp đồng AS bảo đảm `active` và lifetime qua cách khác → RS có thể chọn không cache hoặc cache rất ngắn trong một giới hạn được phê duyệt; không tự tạo `exp` từ timestamp Client cung cấp.

Nếu đồng hồ không đáng tin, **không dùng HTTP response `Date` hoặc `expires_in` do Client tự khai để tự khôi phục quyền**.

## 20. Sự cố clock jump, VM restart và đồng hồ bị chỉnh lùi

Ngoài độ lệch ổn định vài giây, đồng hồ máy có thể **nhảy đột ngột** khi:

- VM/container host được restore từ snapshot;
- NTP thực hiện bước chỉnh giờ lớn sau khi mất đồng bộ;
- Một node resume từ suspend/hibernation;
- Máy bị thay đổi cấu hình thời gian hoặc nguồn đồng bộ;
- Sự cố hạ tầng hoặc thao túng giờ hệ thống.

### Trường hợp nhảy lùi

Nếu RS từ 12:00:20 nhảy lùi thành 12:00:00, một token có `exp=12:00:10` có thể **trông như còn hạn trở lại** nếu ứng dụng chỉ dựa trên local wall clock.

**Không cho phép “hồi sinh” token đã xác nhận hết hạn** chỉ vì đồng hồ đi lùi. Cơ chế bảo vệ có thể gồm theo dõi clock health, đánh dấu node không đáng tin khi phát hiện jump lớn, không tái sử dụng cache đã hết hạn, và bắt buộc xác minh lại qua nguồn đáng tin khi phục hồi.

### Trường hợp nhảy tiến

Nếu đồng hồ nhảy tiến 2 phút, RS có thể từ chối hàng loạt token còn sống. Đừng “sửa” bằng cách đặt leeway 5 phút cho mọi token. Cần xử lý nguồn thời gian và xác định hành vi trong thời gian dịch vụ không thể tin mốc `now`.

Đối với cache, dùng monotonic duration và tái thiết lập an toàn sau restart. Với token validation, nguồn thời gian có thẩm quyền và chính sách clock health vẫn là yêu cầu bắt buộc.

## 21. Leeway không áp dụng giống nhau cho mọi giao thức liên quan

Ngoài `exp`/`nbf`, một hệ thống OAuth có thể có các timestamp khác:

| Bề mặt | Ví dụ | Quy tắc cần nhớ |
| --- | --- | --- |
| **JWT access token** | `exp`, `nbf`, `iat` | Dung sai theo RFC 7519 và token profile đã cấu hình |
| **Opaque token introspection** | `active`, optional `exp`/`nbf` | AS là nguồn trạng thái; RS kiểm tra theo hợp đồng |
| **Client assertion JWT** | `exp`, `iat`, `jti` | Có hạn riêng, audience AS và chống replay theo phương thức client auth |
| **DPoP proof** | `iat`, `jti`, `htu`, `htm` | Cửa sổ thời gian/replay theo profile DPoP; **không** copy leeway access token |
| **TLS certificate** | `notBefore`, `notAfter` | Kiểm tra chứng chỉ theo stack TLS/PKI, không tự nới rộng vì token clock skew |
| **Session cookie** | `Max-Age`, `Expires` | Cơ chế lifetime riêng; không đồng nhất với `exp` access token |
| **Refresh token** | Hạn tuyệt đối, idle timeout, rotation state | AS quyết định hiệu lực theo chính sách; không phải cứ có `expires_in` của access token là refresh token hết hạn giống vậy |

Nếu đặt **một biến leeway chung** rồi áp dụng cho cả JWT signature verification, DPoP proof freshness, client assertion và cache TTL, có thể vô tình kéo dài cửa sổ replay. Mỗi loại credential cần một **threat model và policy thời gian riêng**, được kiểm thử.

## 22. Xử lý lỗi 401/403/503 khi vấn đề liên quan thời gian

RS cần phân biệt token thực sự không hợp lệ với lỗi không thể xác minh:

| Tình huống | Nhận định | Phản hồi thường phù hợp |
| --- | --- | --- |
| Không có bearer token | Thiếu credential | `401`, `WWW-Authenticate: Bearer` |
| Introspection trả `active:false` | Token không hoạt động trong ngữ cảnh caller | `401`, có thể `invalid_token` |
| Token hết `exp` theo hợp đồng đã xác minh | Không hợp lệ về thời gian | `401`, có thể `invalid_token` |
| Token trước `nbf` ngoài dung sai cho phép | Chưa được chấp nhận | `401`, có thể `invalid_token` |
| Token hợp lệ nhưng thiếu scope | Không đủ phạm vi thao tác | `403`, có thể `insufficient_scope` |
| Đúng scope nhưng không có quyền trên bản ghi | Không đủ quyền nghiệp vụ | `403` hoặc `404` theo chính sách |
| AS timeout/`5xx`, cache đã hết hạn | Không thể xác minh | **Fail closed**; `503` hoặc lỗi hạ tầng phù hợp |
| Clock health RS vượt ngưỡng, không thể tin `now` | Không thể xác minh thời gian an toàn | Không cấp quyền; thông báo sự cố vận hành phù hợp |
| Introspection credential RS bị từ chối | Lỗi giữa RS–AS | Không coi là token của Client chắc chắn đã hết hạn |

Ví dụ `401` theo **RFC 6750**:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Không trả JSON nội bộ chứa `sub`, token, đồng hồ chính xác của hệ thống hay phân tích bảo mật nhạy cảm cho Client. Trong log vận hành được bảo vệ, ghi **loại quyết định** và trạng thái clock health để phân biệt lỗi đồng hồ với revoke thật.

## 23. Theo dõi clock skew và các chỉ số cần đo

Một hệ thống chỉ log `token_expired` không thể biết thực tế token đã hết hạn hay node đang chạy sai giờ. Cần thêm những chỉ số hạ tầng và token validation:

| Metric gợi ý | Đo điều gì? | Dấu hiệu đáng chú ý |
| --- | --- | --- |
| `clock_offset_seconds` | Độ lệch thời gian đo bởi dịch vụ đồng bộ tại mỗi node | Vượt warning/critical threshold |
| `clock_sync_healthy` | Trạng thái nguồn đồng bộ | Mất đồng bộ kéo dài |
| `clock_jump_events_total` | Số lần phát hiện bước nhảy đồng hồ | VM restore, time sync lỗi |
| `token_expired_denials_total` | Số request bị từ chối do `exp` | Tăng mạnh ở một RS node |
| `token_not_before_denials_total` | Số request bị từ chối do `nbf` | Tăng khi AS/RS lệch giờ |
| `introspection_latency_ms` p95/p99 | Độ trễ gọi AS | Cần tính trong cache/refresh margin |
| `introspection_cache_hit_ratio` | Tỉ lệ dùng snapshot | Quá cao với TTL lớn có thể tăng revocation staleness |
| `introspection_error_rate` | Timeout/`5xx`/schema lỗi | RS không xác minh được nhiều request |
| `revocation_commit_to_enforced_ms` | Trễ revoke end-to-end | Vượt SLO bảo mật |
| `refresh_early_failures_total` | Client refresh thất bại dù đã lên lịch sớm | Credential/grant/đồng hồ Client có vấn đề |

Metric phải có **nhãn cardinality phù hợp**, không đặt raw token, refresh token, email hoặc `sub` làm label. Audit có thể dùng request ID và issuer/RS ID đã kiểm soát; nếu cần token fingerprint thì phải được bảo vệ và có retention rõ.

### Dùng histogram theo tuổi còn lại

Một quan sát hữu ích là phân bố `exp - now` tại thời điểm RS nhận request. Nếu rất nhiều request bị từ chối trong **1–3 giây trước hạn** trên cùng một node, cần kiểm tra clock offset, độ trễ request và safety margin. Không tự khắc phục bằng cách kéo dài hạn mọi token thêm 60 giây.

## 24. Checklist kiểm thử clock skew và token expiration

| Test | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Ranh giới `exp` | `now = exp - 0.001`, không margin | Còn trước thời điểm hết hạn |
| Đúng `exp` | `now = exp` | Hết hạn khi không có leeway `exp` |
| Sau `exp` | `now = exp + 1` | Từ chối theo policy strict |
| Ranh giới `nbf` | `now = nbf` | Qua kiểm tra `nbf` khi không có ràng buộc khác |
| Trước `nbf` | `now = nbf - 5`, leeway 2s | Từ chối |
| Trong leeway `nbf` | `now = nbf - 1`, leeway 2s | Có thể qua kiểm tra `nbf` theo policy, vẫn phải qua mọi kiểm tra khác |
| RS clock nhanh | RS +4s, AS đúng giờ, token sát `exp` | Từ chối sớm theo strict policy; phát hiện offset |
| RS clock chậm | RS -5s, token đã hết hạn theo AS | AS `active:false` phải bị từ chối |
| AS replica khác giờ | Hai AS instance trả kết quả khác nhau | Phát hiện/sửa nguồn thời gian và policy nhất quán |
| Introspection `active:false` | RS đặt leeway 30s | **Vẫn từ chối**, không override AS |
| `exp` thiếu | Route yêu cầu `exp` | Không tự cấp quyền hoặc cache dương |
| `exp` là chuỗi | `"1893456000"` | Không ép kiểu khi schema yêu cầu số |
| `exp` là mili giây | Giá trị 13 chữ số không phù hợp hợp đồng | Validation phát hiện bất thường; không tự chuyển hoặc cấp quyền |
| `iat` tương lai nhỏ | Clock RS chậm vài giây | Xử lý theo policy `iat`, không tự suy ra token giả |
| `iat` quá xa trong tương lai | Token metadata không phù hợp profile | Chặn/cảnh báo theo hợp đồng đã định nghĩa |
| Clock jump lùi | RS giờ nhảy lùi 2 phút | Không hồi sinh token/cache đã hết hạn |
| Clock jump tiến | RS giờ nhảy tiến 2 phút | Cảnh báo clock health và không nới leeway đại trà |
| Cache gần `exp` | `remaining=2s`, margin=3s | Không cache dương theo công thức |
| Cache TTL quá hạn | AS mất kết nối sau khi entry hết TTL | Fail closed, không gia hạn |
| Revoke khi RS còn cache | AS commit revoke, RS cache dương ngắn hạn | Độ trễ chặn trong ngân sách được phê duyệt |
| Two-zone test | RS ở hai vùng với offset khác nhau | Kết quả tuân thủ cùng policy |
| JWT verify | JWT chưa kiểm chữ ký có `exp` hợp lệ | Không tin claim trước khi xác minh chữ ký |
| Client refresh scheduling | `expires_in` và network latency mô phỏng | Refresh trước hạn với safety window |
| Sender proof | DPoP proof `iat` lệch | Áp dụng cửa sổ và replay policy riêng |
| Sự cố time sync | NTP bị ngắt hoặc offset vượt ngưỡng | Alarm/fail-closed theo runbook |

Nên kết hợp **unit test dùng clock giả (fake clock)**, **contract test mock AS**, và **integration/end-to-end test** trên các node/zone thực. Không dùng `sleep(900)` để chờ token hết hạn trong unit test: có thể điều khiển clock giả để kiểm tra ranh giới millisecond một cách xác định. Test hạ tầng phải đánh giá riêng clock skew với replica lag và cache staleness.

## 25. Tình huống thiết kế: ba vùng và mục tiêu revoke 10 giây

Một hệ thống B2B có:

- **AS** gồm các instance ở hai vùng, phát opaque token lifetime 15 phút;
- **orders-api** có ba cụm RS, mỗi cụm có introspection cache;
- Mục tiêu: token đã bị thu hồi tại AS phải được **mọi RS từ chối trong tối đa 10 giây**, dưới điều kiện vận hành đã định nghĩa;
- Người dùng thường gửi request liên tục vào sát thời điểm access token hết hạn.

Đội phát triển phát hiện RS vùng C lệch **-4 giây**, trong khi AS replica có thể trễ thấy revoke **2 giây**. RS cache dương **8 giây**.

Nếu chỉ cộng các giới hạn minh họa, **2 giây replication + 8 giây TTL = 10 giây**, nhưng chưa có phần dự phòng cho network, clock offset và tình huống cache được **làm mới sau revoke bằng kết quả stale từ AS replica**. Vì vậy **không thể khẳng định SLO 10 giây được bảo đảm**.

### Thiết kế kiểm soát

1. Đồng bộ đồng hồ AS/RS và cảnh báo offset; không cho một RS clock không đáng tin tiếp tục tự xác nhận hạn token.
2. Đọc trạng thái revoke từ nguồn có consistency đáp ứng mục tiêu; hoặc giới hạn đo được `t_visible - t_commit`.
3. Hạ TTL dương phù hợp với **tổng ngân sách**, trừ safety margin và latency dự phòng.
4. Áp dụng event invalidation nếu cần rút ngắn trễ, nhưng không dựa tuyệt đối vào event có thể thất lạc.
5. Kiểm tra `active`, audience, scope, quyền nghiệp vụ mỗi request; không cho cache hit đồng nghĩa bỏ authorization.
6. Khi AS timeout và cache hết hạn, **không cấp quyền**.
7. Kiểm thử clock offset +4/-4 giây, replica lag, cache miss/hit và failover cùng lúc; đo từ revoke commit đến lần cuối RS chấp nhận token.

**Không nên chỉ tăng `exp` thêm 30 giây cho mọi token** để giảm lỗi dùng token sát hạn. Cần sửa refresh scheduling, đồng bộ thời gian và thời lượng sống hợp lý. Nếu toàn hệ thống cần thêm thời gian hoạt động, đó là quyết định **lifetime của token**, phải được AS cấp và quản trị, không phải RS tự cộng ngầm.

## 26. Runbook khi nhiều request cùng báo token hết hạn

Một đợt lỗi `401 invalid_token` hoặc `token_expired` tăng mạnh không nhất thiết do hàng loạt người dùng bị đăng xuất. Quy trình điều tra:

1. **Xác nhận phạm vi:** tất cả RS hay một vùng/host? Có trùng thời điểm deployment, VM restore hoặc NTP incident?
2. **Kiểm tra clock health:** offset, nguồn đồng bộ, clock jump, timestamp AS và RS; không dựa vào thời gian hiển thị từ browser.
3. **Đối chiếu introspection:** AS trả `active:false` hay `active:true` nhưng RS tự từ chối do `exp`/`nbf`?
4. **Kiểm tra loại lỗi:** timeout/`5xx`/credential introspection có bị ghi nhầm thành `invalid_token` không?
5. **Kiểm tra cache:** TTL, safety margin, thời điểm cache được tạo, cache hit/miss và invalidation.
6. **Kiểm tra Client:** `expires_in`, lịch refresh sớm, concurrent refresh và request retry sau khi token đã hết hạn.
7. **Cô lập node lệch giờ:** áp dụng chính sách bảo mật/khả dụng đã quy định; sửa nguồn thời gian trước khi mở nhận request lại.
8. **Xác minh phục hồi:** test ranh giới `exp`/`nbf`, revoke và token mới trên mọi vùng sau khi time sync ổn định.

**Tránh workaround nguy hiểm:** tắt kiểm tra `exp`, chấp nhận `active:false`, kéo dài cache khi AS lỗi hoặc đặt leeway nhiều phút mà chưa đánh giá tác động. Những biện pháp này có thể che lỗi đồng hồ bằng cách mở rộng cửa sổ sử dụng bearer token.

## 27. Những nhầm lẫn cần tránh

1. **“Đổi tất cả máy sang UTC là hết clock skew.”** Sai: UTC là cách biểu diễn; đồng hồ vẫn có thể lệch giây.
2. **“Theo RFC 7662, `exp` luôn được trả.”** Sai: `active` là trường bắt buộc; `exp` là tùy chọn theo chuẩn.
3. **“AS trả `active:false` nhưng RS có leeway thì vẫn cho qua.”** Sai: không override kết quả inactive đáng tin cậy.
4. **“Leeway luôn có lợi và không ảnh hưởng an ninh.”** Sai: leeway `exp` có thể kéo dài đời token, leeway `nbf` có thể cho sử dụng sớm.
5. **“`iat` là thời điểm token hết hạn.”** Sai: nó là thời điểm phát hành, không thay `exp`.
6. **“`expires_in` là số giây Client được phép tự sửa.”** Sai: giá trị AS thông báo để Client điều phối, không phải nguồn quyền ở RS.
7. **“`exp` là mili giây vì JavaScript dùng `Date.now()`.”** Sai: NumericDate tính bằng giây.
8. **“Nếu cache dùng monotonic clock thì AS/RS không cần NTP.”** Sai: so mốc tuyệt đối vẫn cần wall clock đáng tin.
9. **“Clock skew, replication lag và cache TTL là cùng một lỗi.”** Sai: nguyên nhân và biện pháp khác nhau.
10. **“Tăng leeway 5 phút sửa được lỗi token vừa cấp ở AS replica khác.”** Không: nếu replica chưa có bản ghi, cần sửa consistency.
11. **“Clock skew không ảnh hưởng revocation SLO vì revoke dùng event.”** Sai: đo lường giữa node và xử lý cache vẫn liên quan.
12. **“JWT được parse là đã xác minh `exp`.”** Sai: claim chưa xác thực không phải bằng chứng.
13. **“Node clock bị chỉnh lùi thì token hết hạn có thể hợp lệ trở lại.”** Không được cho phép hồi sinh token do thay đổi đồng hồ.
14. **“Dùng cùng leeway cho access token và DPoP proof là hợp lý.”** Không mặc nhiên; cửa sổ replay và threat model khác nhau.
15. **“AS outage thì bỏ qua kiểm tra thời gian để giữ uptime.”** Sai: không có bằng chứng còn hiệu lực phải fail closed.

## 28. Câu hỏi tự kiểm tra

1. Clock skew khác timezone, network latency và replication lag như thế nào?
2. Tại đúng thời điểm `exp` theo ngữ nghĩa RFC 7519, token còn hợp lệ không nếu không có leeway?
3. `nbf` và `iat` khác nhau ra sao? Vì sao không dùng `iat` thay `nbf`?
4. `expires_in` từ AS được Client dùng để làm gì? Vì sao RS không tin thời gian do Client tự khai?
5. Nếu RS clock chạy nhanh 4 giây và AS còn báo `active:true`, điều gì khiến RS có thể từ chối sớm?
6. Nếu RS clock chạy chậm nhưng AS trả `active:false`, có được cấp quyền nhờ leeway không?
7. RFC 7662 có bắt buộc trả `exp`/`nbf`/`iat` trong mọi introspection response không?
8. Vì sao phải phân biệt policy kiểm tra `exp` của JWT verifier với opaque token introspection?
9. Leeway `exp` và leeway `nbf` tạo những loại rủi ro khác nhau nào?
10. Nếu muốn không cho token sống quá hạn, vì sao nên chọn **expiration safety margin** thay vì cộng thêm leeway `exp`?
11. Tại sao một cache TTL dùng monotonic duration vẫn cần hệ thống wall clock được đồng bộ?
12. Khi một RS clock nhảy lùi 2 phút, cơ chế nào ngăn token hoặc cache đã hết hạn “sống lại”?
13. Nếu AS replica chưa thấy token mới, tăng leeway `nbf` có giải quyết được không?
14. Một mục tiêu revoke 10 giây cần tính những thành phần trễ nào ngoài TTL cache?
15. Client nên dùng `expires_in` và safety window để refresh ra sao?
16. Trong sự cố `401` tăng trên một vùng, cần kiểm tra dữ liệu nào để phân biệt clock skew với revoke thật?
17. DPoP proof và JWT client assertion có nên dùng cùng leeway access token không? Vì sao?
18. Cần những test ranh giới nào để tránh lỗi `now <= exp`, nhầm giây/mili giây và trường thời gian sai kiểu?

**Ghi nhớ:** **Clock skew là sai lệch đồng hồ giữa các thành phần OAuth 2.0**, dễ làm token bị từ chối sớm hoặc được chấp nhận quá hạn. Với **opaque access token**, Resource Server thường dựa vào **introspection RFC 7662** và phản hồi `active` của AS; `exp`, `nbf`, `iat` là metadata tùy chọn theo chuẩn nhưng có thể bắt buộc theo hợp đồng. Hãy **đồng bộ và giám sát đồng hồ**, phân biệt `exp`/`nbf`/`iat`/`expires_in`, dùng **leeway nhỏ có chủ đích**, không override `active:false`, và giới hạn **cache TTL theo `exp`, revocation budget cùng safety margin**. Khi không đủ bằng chứng xác minh, RS phải **không cấp quyền**; đồng thời tiếp tục kiểm tra issuer, audience, scope và quyền trên tài nguyên cụ thể. **Sửa nguồn thời gian và thiết kế vòng đời token tốt hơn việc kéo dài token ngầm định ở RS.**
