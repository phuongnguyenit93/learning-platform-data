# Phát hiện bất thường để bảo vệ OAuth 2.0 token khỏi replay và lạm dụng

## 1. Vì sao phát hiện bất thường quan trọng với opaque bearer token?

Một hệ thống đặt **opaque access token** trong header `Authorization: Bearer ...`, Resource Server (RS) gọi **token introspection** để xác minh token còn hoạt động, đúng audience và đủ scope. Về mặt giao thức, một request có token hợp lệ có thể được xử lý. Nhưng **token hợp lệ về mặt kỹ thuật không chứng minh người gửi chính là bên được phép nắm giữ token**.

Giả sử một bearer access token `T1` bị sao chép từ log hoặc máy Client. Kẻ tấn công gửi cùng `T1` từ một mạng khác, gọi liên tục endpoint xuất dữ liệu. Nếu `T1` còn `active:true`, đúng audience, scope và không có ràng buộc bên gửi, RS có thể không phân biệt được request của Client hợp lệ với request của kẻ tấn công **chỉ dựa trên giá trị token**.

**Phát hiện bất thường (anomaly detection)** bổ sung khả năng quan sát *cách credential được sử dụng*: tần suất, trình tự hành động, nguồn kết nối, thay đổi mẫu lưu lượng, loại dữ liệu được truy cập và những dấu hiệu vi phạm ràng buộc. Mục tiêu là **phát hiện sớm lạm dụng tiềm năng, ưu tiên điều tra và kích hoạt phản ứng phù hợp**, kể cả khi token còn active.

Đây là bài thuộc chương **Replay protection**, với đề tài **“Phát hiện bất thường”**, trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Trọng tâm là thiết kế phát hiện bất thường quanh **OAuth 2.0 opaque access token**, khác biệt với JWT và cách phối hợp **scope, audience, thời hạn, revocation, caching, introspection và khả năng chịu lỗi**.

> **Quy tắc quan trọng:** Anomaly detection là một **lớp bổ sung**, không thay thế token validation hay authorization. Đừng dùng hệ thống phát hiện bất thường để hợp thức hóa token `active:false`, sai audience, thiếu scope hoặc không được phép truy cập bản ghi.

## 2. Không phải mọi lần sử dụng lại token đều là replay attack

Thuật ngữ **replay** phải gắn với cơ chế chống replay cụ thể. Một bearer access token thường được thiết kế để dùng **nhiều lần** trong thời hạn của nó.

| Hành vi | Kết luận hợp lý | Cơ chế kiểm soát phù hợp |
| --- | --- | --- |
| Client gửi `T1` để gọi 20 API hợp lệ | **Bình thường**, nếu phù hợp quyền và mẫu sử dụng | Validate token, scope, audience, rate limits |
| Hai request khác nhau dùng cùng access token `T1` | Chưa đủ bằng chứng bị đánh cắp | Phân tích ngữ cảnh và hành vi |
| Cùng refresh token `R1` đã **ROTATED** lại được gửi đến AS | **Tín hiệu reuse rõ** theo chính sách rotation | Phát hiện family reuse và revoke active successor |
| Cùng DPoP proof `jti` bị trình lại trong cửa sổ freshness | Tín hiệu proof replay nếu validator triển khai đúng | Reject proof theo RFC 9449, lưu `jti` atomically |
| Token `T1` được dùng song song từ các nguồn mạng khác nhau, gọi download hàng loạt | **Bất thường**, nhưng chưa xác nhận theft | Risk scoring, điều tra, step-up hoặc thu hồi theo policy |
| Request bị từ chối vì token sai issuer/audience | **Validation failure**, không phải chỉ một điểm anomaly | Từ chối trước; ghi tín hiệu bảo mật nếu hữu ích |
| Một user đăng nhập hợp lệ từ mạng di động rồi chuyển sang Wi-Fi | Có thể là biến đổi bình thường | Dùng ngữ cảnh, không mặc định coi là tấn công |

Sự khác biệt:

- **Chống replay ở cấp giao thức**: có tính chất kiểm tra xác định, ví dụ một refresh token chỉ được tiêu thụ một lần hoặc một DPoP `jti` không được chấp nhận hai lần trong ranh giới đã quy định.
- **Phát hiện bất thường theo hành vi**: đánh giá bằng chứng không hoàn hảo như số lượng request, địa chỉ mạng, đường dẫn API và mức độ dữ liệu truy cập.

**Đừng gọi sự kiện “cùng opaque access token xuất hiện ở hai HTTP request” là bằng chứng chắc chắn của tấn công.** Nếu không có sender-constraining hoặc nonce/proof per-request, bearer access token đơn thuần không có tính chất single-use.

## 3. Threat model: kẻ tấn công muốn làm gì?

Anomaly detection có ích khi nó trả lời một **kịch bản tấn công cụ thể**, không chỉ hiển thị biểu đồ nhiều màu.

| Nguồn token có thể bị lộ | Khả năng kẻ tấn công | Tín hiệu cần quan sát |
| --- | --- | --- |
| Access log chứa Bearer header hoặc token trong URL | Dùng lại bearer token còn hạn | Nguồn mạng mới, request pattern khác, dữ liệu bị đọc bất thường |
| XSS hoặc mã độc ở browser Client | Lấy token và gửi ra ngoài | Đột biến truy cập, chuyển từ hành vi UI sang API hàng loạt |
| Máy mobile/desktop bị xâm nhập | Dùng token hoặc khóa/proof nằm cùng thiết bị | Khó phân biệt với Client hợp lệ; cần phòng vệ endpoint và ràng buộc bổ sung |
| Refresh token bị đánh cắp | Xin access token mới qua token endpoint | Refresh reuse, grant/session anomalies, issuer-side telemetry |
| Mã nguồn hoặc CI làm lộ client secret | Xin token qua grant được phép | Token issuance tăng, grant/Client origin khác, scope/resource bất thường |
| Client tích hợp bị lỗi | Retry bão, gửi token sai audience, gọi API quá mức | Tăng 401/403/429, timeout, request sequence lỗi |
| Insider có quyền truy cập dữ liệu | Dùng credential hợp lệ cho hoạt động trái phép | Xuất dữ liệu lớn, truy cập đối tượng hiếm, thay đổi workflow |

**Không phải mọi tấn công sẽ tạo mẫu khác biệt rõ.** Kẻ tấn công có thể đi chậm, dùng proxy ở cùng khu vực hoặc chiếm chính thiết bị hợp lệ. Vì vậy không được coi “risk score thấp” là bằng chứng credential chưa bị lộ.

Ngược lại, một thay đổi hợp lệ như ứng dụng triển khai bản mới hoặc khách hàng chuyển mạng có thể tạo cảnh báo. Hệ thống phải quản lý **false positives** để không buộc người dùng đăng nhập lại hàng loạt.

## 4. Đặt anomaly detection vào pipeline xác thực và cấp quyền

Một pipeline bảo vệ API nên phân biệt **quyết định bắt buộc** với **đánh giá rủi ro bổ sung**:

1. Nhận Bearer credential từ **nguồn được API chấp nhận**, qua HTTPS.
2. Xác định AS/issuer từ cấu hình tin cậy; introspect opaque token hoặc dùng cache còn hiệu lực.
3. Từ chối nếu `active` không phải boolean `true`, token không đúng issuer/audience, hết hạn hoặc không đạt ràng buộc sender.
4. Kiểm tra **scope của route** và **quyền trên bản ghi/tenant**.
5. Ghi sự kiện bảo mật tối thiểu đã chuẩn hóa; **không ghi raw token**.
6. Áp dụng anomaly rules/risk engine vào ngữ cảnh request; quyết định điều khiển bổ sung theo chính sách.
7. Thực thi nghiệp vụ hoặc trả lỗi tương ứng, ghi audit kết quả cuối.

```mermaid
flowchart TD
    A[Request API với opaque bearer token] --> B[Kiểm tra header, HTTPS, giới hạn đầu vào]
    B --> C[Introspection hoặc cache hợp lệ]
    C --> D{Active, issuer, aud, exp, sender binding hợp lệ?}
    D -- Không --> X[Từ chối: invalid token/verification failure]
    D -- Có --> E{Đủ scope và quyền bản ghi?}
    E -- Không --> Y[403 hoặc 404 theo policy]
    E -- Có --> F[Thu thập tín hiệu đã chuẩn hóa]
    F --> G[Risk/anomaly evaluation]
    G --> H{Policy response}
    H -- Rủi ro thấp --> I[Cho phép thao tác]
    H -- Trung bình --> J[Giới hạn/challenge/step-up nếu hỗ trợ]
    H -- Cao, bằng chứng mạnh --> K[Chặn và kích hoạt revoke/điều tra]
    X --> L[Audit không ghi credential]
    Y --> L
    I --> L
    J --> L
    K --> L
```

**Thứ tự trong sơ đồ là mô hình logic, không bắt buộc mọi request phải gọi một service risk engine đồng bộ.** Một số tín hiệu có thể được thu tại gateway, AS hoặc pipeline bất đồng bộ. Nhưng quyết định cuối phải duy trì nguyên tắc **không cho qua token chưa xác minh**, và các hành động chặn phải có chính sách tránh tự tạo từ chối dịch vụ.

## 5. Những tín hiệu phát hiện bất thường có ích

| Tín hiệu | Ví dụ | Cần lưu ý |
| --- | --- | --- |
| **Request rate** | Từ 2 req/s lên 800 req/s với một token | Batch hợp lệ có thể tạo spike; giới hạn theo Client/route |
| **Distinct origin / ASN** | Cùng fingerprint token từ nhiều nhà mạng trong thời gian rất ngắn | NAT, proxy, mobile roaming và API gateway gây nhiễu |
| **Geo-velocity** | Hai request gợi ý địa điểm xa nhau trong thời gian khó di chuyển | GeoIP không chính xác; VPN và proxy hợp lệ |
| **HTTP method/route shift** | Token chỉ từng đọc rồi bắt đầu gọi export/update hàng loạt | Phải kiểm tra scope và quyền, không chỉ thống kê |
| **Sensitive action burst** | Nhiều lần export hoặc refund liên tiếp | Cần context doanh nghiệp và chính sách hạn mức |
| **Deny ratio** | Một Client đột ngột tạo nhiều 401/403 | Có thể do token hết hạn hàng loạt hoặc lỗi cấu hình |
| **Unusual object fan-out** | Đọc hàng chục nghìn ID khác nhau | Có thể là job hợp lệ; kiểm tenant và object-level auth |
| **Refresh/token issuance anomalies** | Số refresh, `invalid_grant` hoặc client auth failure tăng | Cần telemetry từ AS, không suy từ RS |
| **DPoP/mTLS proof failures** | `jti` lặp, key/certificate binding mismatch | Vi phạm ràng buộc có ý nghĩa bảo mật trực tiếp |
| **Concurrency pattern** | Cùng token có hai luồng truy cập nhạy cảm cách xa nhau | Phân tích thời gian/network; không khẳng định theft chỉ từ token reuse |
| **Token age / expiry proximity** | Lưu lượng tăng mạnh ngay trước `exp` | Có thể do Client refresh sai hoặc cố khai thác thời hạn |
| **Revocation-lag symptom** | Token tiếp tục được chấp nhận sau sự kiện revoke | Phải điều tra cache/replica lag, không chỉ phát hiện người dùng bất thường |

Một tín hiệu đơn lẻ hiếm khi đủ kết luận. Ví dụ **truy cập từ hai ASN** có thể là một người dùng chuyển từ Wi-Fi sang 4G hoặc một hệ thống backend có nhiều egress NAT. Kết hợp tín hiệu với **ngữ cảnh Client registration, token type, scope, audience, route, tenant và lịch sử hoạt động** sẽ hữu ích hơn.

## 6. Phân loại tín hiệu: bằng chứng mạnh, dấu hiệu yếu và lỗi vận hành

Cần tách ba nhóm:

### 6.1. Bằng chứng vi phạm ràng buộc rõ ràng

- Một refresh token **đã rotation/consumed** được gửi lại trong một family theo chính sách chống replay.
- Một DPoP proof có `jti` đã được chấp nhận, xuất hiện lại trong phạm vi kiểm tra replay của cùng khóa/ngữ cảnh.
- Sender proof mTLS/DPoP không khớp khóa/chứng chỉ đã ràng buộc với token.
- Token đã revoke, inactive hoặc sai audience vẫn được dùng.

Các tín hiệu này hỗ trợ **từ chối request ngay** khi giao thức/chính sách yêu cầu. Tuy nhiên **vẫn phải xác thực caller và phạm vi trước khi dùng một tín hiệu để thu hồi credential khác**, tránh biến hệ thống thành công cụ DoS.

### 6.2. Dấu hiệu hành vi cần đánh giá

- Geo-velocity không bình thường.
- Tăng rate đột biến ở endpoint có dữ liệu nhạy cảm.
- Một token xuất hiện ở hai mạng không thường gặp.
- Đột ngột quét nhiều object ID hoặc gọi endpoint hiếm.

Những điều này không chứng minh token đã bị đánh cắp; phù hợp với **risk scoring, adaptive controls, cảnh báo và điều tra**.

### 6.3. Lỗi hạ tầng và cấu hình

- Introspection timeout/HTTP `5xx`.
- AS/RS đồng hồ lệch hoặc cache hết TTL.
- Replica AS chưa thấy token mới/revocation.
- SDK lỗi tạo nhiều refresh request đồng thời.
- Gateway làm mất header `Authorization`.

Chúng có thể tạo các mẫu trông giống tấn công nhưng **cần xử lý availability và consistency đúng tầng**. Không gộp mọi `401` thành “token bị replay”.

## 7. Theo dõi một token mà không ghi raw bearer token

Để biết nhiều request có dùng **cùng access token** hay không, hệ thống cần một định danh liên kết nội bộ. **Không dùng raw access token làm log key, metric label hoặc trace ID**.

Một lựa chọn là **fingerprint/HMAC** được tính trong môi trường tin cậy:

```text
token_ref = HMAC_SHA256(
    telemetry_key,
    "oauth-observability-v1" ||
    issuer_id || token_type || tenant_id || raw_token
)
```

Lợi ích:

- Liên kết những sự kiện dùng cùng token **trong phạm vi được thiết kế** mà không ghi credential thô.
- Không cần lưu token thô tại log backend hoặc SIEM.
- Khóa HMAC riêng cho telemetry giúp tách khỏi khóa HMAC của AS dùng lookup token state.

Nhưng **fingerprint vẫn là dữ liệu nhạy cảm dạng pseudonymous**: nó có thể liên kết hoạt động, gây rò riêng tư và làm tăng cardinality của hệ thống. Phải giới hạn quyền đọc, retention, môi trường, mục đích và không công bố nó trong error response.

### Ví dụ Node.js tạo fingerprint

```javascript
import { createHmac } from "node:crypto";

function tokenFingerprint(rawToken, context, telemetryKey) {
  if (typeof rawToken !== "string" ||
      rawToken.length === 0 ||
      rawToken.length > 8192) {
    throw new Error("invalid_token_input");
  }
  const { issuerId, tenantId, tokenType } = context;
  if (!issuerId || !tenantId || !tokenType) {
    throw new Error("missing_trust_context");
  }

  const mac = createHmac("sha256", telemetryKey);
  const fields = [
    "oauth-observability-v1",
    issuerId, tenantId, tokenType, rawToken
  ];
  // Length-prefix ngăn ghép chuỗi mơ hồ.
  for (const value of fields) {
    const encoded = Buffer.from(value, "utf8");
    const prefix = Buffer.alloc(4);
    prefix.writeUInt32BE(encoded.length);
    mac.update(prefix);
    mac.update(encoded);
  }
  return mac.digest("base64url");
}

// telemetryKey lấy từ secret manager ở workload tin cậy;
// không ghi rawToken, telemetryKey hoặc fingerprint ra log công khai.
```

**Mã ví dụ không phải token validator.** Chỉ dùng fingerprint cho sự kiện sau khi request được parse theo contract, phân quyền phù hợp và xác định issuer/tenant tin cậy. Đừng lấy `issuerId`/`tenantId` chỉ từ header do Client tự khai rồi coi là đã phân tách tenant an toàn.

## 8. Định dạng sự kiện chuẩn hóa ở Gateway/RS/AS

Anomaly detection cần **schema sự kiện nhất quán**, nhưng không cần trích xuất toàn bộ introspection response:

```json
{
  "event_id": "evt-api-1284",
  "event_type": "oauth.access_request_evaluated",
  "occurred_at": "2030-05-01T09:02:14.180Z",
  "issuer_ref": "issuer-primary",
  "rs_ref": "orders-api",
  "tenant_ref": "tenant-17",
  "client_ref": "orders-mobile",
  "token_ref": "hmac-fingerprint-internal-only",
  "route_template": "/orders/{id}",
  "method": "GET",
  "decision": "authorized",
  "source_network_class": "mobile-network",
  "risk_signal_codes": [],
  "correlation_id": "req-93bd"
}
```

Đây là **schema ứng dụng minh họa**, không phải trường chuẩn bắt buộc của RFC 7662. Các định danh và thời điểm có thể bị dùng để liên kết hành vi, nên phải có quyền truy cập, thời gian lưu và bảo vệ dữ liệu cá nhân phù hợp.

### Nên thu thập gì?

| Trường | Mục đích | Rủi ro nếu thu sai |
| --- | --- | --- |
| Event ID và correlation ID | Deduplication, điều tra luồng | Dùng token làm correlation ID |
| Issuer/RS/tenant đáng tin | Tách trust domain | Trộn hai issuer có cùng `sub` |
| Token fingerprint nội bộ | Liên kết các request cùng token | Rò định danh hành vi qua nhiều hệ thống |
| Route **template** | Phân tích loại thao tác | Ghi path thật có dữ liệu/token |
| Decision và reason code | Phân biệt 401/403/rate limit/outage | Ghi toàn bộ metadata hoặc secret vào error |
| IP prefix/ASN nếu được phép | Phát hiện nguồn mạng mới | Lưu IP đầy đủ không cần thiết, phụ thuộc GeoIP |
| Sensitive action category | Tính rủi ro theo chức năng | Gộp sai thao tác đọc và xuất dữ liệu |
| Timestamp/clock health | Phân tích thứ tự, cửa sổ tốc độ | Đồng hồ lệch tạo “impossible travel” giả |

Không log **header `Authorization`, refresh token, client secret, DPoP private key, cookie phiên, query có credential** hoặc nội dung đối tượng nhạy cảm chỉ để “tăng độ chính xác AI”.

## 9. Sự kiện nào thu tại Authorization Server, sự kiện nào tại Resource Server?

**AS** có thông tin cấp/thu hồi token; **RS** có ngữ cảnh request API. Muốn hiểu một vụ lạm dụng phải **tương quan**, nhưng không cần trao đổi credential thô.

| AS telemetry | RS telemetry |
| --- | --- |
| Token issuance theo Client, grant và resource được cấp | API route, method, quyết định và business action |
| Refresh success/failure; `invalid_grant`, reuse signal | Bearer token được trình và metadata validation |
| Grant/session/refresh family revocation | Introspection cache hit/miss và thời điểm enforcement |
| Client auth errors; grant/scope request anomalies | Deny ratio, object fan-out, export/download volume |
| Sender proof failure tại token endpoint | Sender proof failure tại RS nếu triển khai |
| AS token store/replication health | RS clock health, downstream errors, gateway policy |

```mermaid
sequenceDiagram
    autonumber
    participant C as Client hoặc attacker
    participant R as Resource Server
    participant A as Authorization Server
    participant T as Security telemetry pipeline
    participant D as Risk/Detection service
    C->>R: API request + opaque access token
    R->>A: Introspect khi cache miss
    A-->>R: active và metadata được phép
    R->>R: Kiểm active/issuer/audience/scope/quyền
    R-->>C: API response theo authorization
    R->>T: Event đã redact + token_ref nội bộ
    A->>T: Issuance/refresh/revoke event phù hợp
    T->>D: Chuẩn hóa, dedupe và correlation
    D->>D: Rule/score và xử lý policy
    D-->>R: Tín hiệu quyết định khi có kênh được xác thực
    D-->>A: Đề nghị revoke qua luồng có quyền khi cần
```

Nếu risk engine **bất đồng bộ**, một request có thể hoàn thành trước khi cảnh báo được phát hiện. Nếu muốn **chặn request đang xử lý**, phải thiết kế **đường quyết định đồng bộ** có timeout, chứng thực response, fallback được phê duyệt và bảo vệ chống DoS. Không giả định một pipeline audit async tự có thể thu hồi ngay.

## 10. Nhận diện nguồn mạng: IP/ASN là tín hiệu, không phải danh tính

Địa chỉ IP hữu ích để thấy thay đổi nguồn truy cập, nhưng có nhiều ngoại lệ:

- Một người dùng mobile đổi từ Wi-Fi sang 4G trong vài giây.
- Carrier-grade NAT khiến hàng nghìn thiết bị dùng chung IP công cộng.
- Một backend có nhiều egress gateway/region.
- VPN doanh nghiệp khiến các request xuất phát từ điểm kết nối khác nhau.
- IPv6 privacy addresses thay đổi theo thời gian.
- Trình duyệt/Client được phân phối qua edge mạng toàn cầu.

**Không bind opaque bearer token cứng vào một IP** nếu kiến trúc không đáp ứng, vì sẽ gây lỗi nghiêm trọng cho người dùng di động hoặc dịch vụ phân tán. Sender-constraining dựa trên bằng chứng mật mã như mTLS/DPoP có ý nghĩa khác với “IP hôm nay khác hôm qua”.

### Cẩn thận với `X-Forwarded-For`

Nếu RS đứng sau một reverse proxy, việc lấy “Client IP” từ header do người gọi trực tiếp có thể giả mạo là sai. Chỉ tin chuỗi forwarded headers theo **cấu hình danh sách proxy tin cậy**, xác định hop nguồn đúng và kiểm tra đường đi. Một header `X-Forwarded-For: 127.0.0.1` do attacker tự gắn **không chứng minh** request đến từ localhost.

GeoIP cũng không phải GPS chính xác. Không lấy chênh lệch địa lý làm nguyên nhân duy nhất để thu hồi toàn bộ grant của người dùng.

## 11. Impossible travel và thay đổi địa lý

Một rule phổ biến là phát hiện cùng token hoặc session xuất hiện ở hai vị trí rất xa trong một khoảng ngắn:

```text
Sự kiện 1:
  token_ref = T_hash
  location_estimate = City A
  time = 09:00 UTC

Sự kiện 2:
  token_ref = T_hash
  location_estimate = City B
  time = 09:02 UTC

Rule:
  distance(A, B) / delta_time > threshold
  => possible_impossible_travel
```

Nhưng phải xử lý nhiều yếu tố:

1. **Nguồn địa điểm** có thể chỉ là IP geolocation suy đoán, không phải vị trí thực.
2. **Thời gian sự kiện** có thể bị xáo trộn do queue, đồng hồ lệch hoặc retry.
3. **Vị trí của proxy/VPN** có thể khác vị trí người dùng.
4. Một **service account** chạy nhiều vùng không phù hợp rule thiết kế cho điện thoại cá nhân.
5. Hệ thống có thể quan sát **hai request thuộc cùng token** nhưng được gửi qua một hệ thống tổng hợp hợp lệ.

Vì vậy kết luận phù hợp là **risk signal cần xác minh**, không phải “token chắc chắn bị đánh cắp”. Nên kết hợp cùng hành động nhạy cảm, sự kiện thiết bị/phiên, rate và lịch sử theo Client loại tương ứng.

## 12. Tần suất request, object fan-out và hành động nhạy cảm

Một bearer token có scope `orders.read` có thể được dùng đọc nhiều đơn hàng hợp lệ. Nhưng đột biến từ vài bản ghi sang hàng chục nghìn bản ghi trong một phút có thể là dấu hiệu **data scraping hoặc exfiltration**.

Ví dụ nhóm tín hiệu:

| Rule | Điều kiện minh họa | Hành động phù hợp |
| --- | --- | --- |
| RPS vượt baseline | 500 req/min thay vì 20 req/min | Rate limit, cảnh báo, xem loại Client |
| Unique object ID tăng mạnh | Hàng nghìn `/orders/{id}` khác nhau | Kiểm tra quyền object-level, chặn enumeration |
| Export burst | 100 lần export trong 1 phút | Giới hạn xuất dữ liệu hoặc step-up nếu flow hỗ trợ |
| Sensitive method shift | Từ GET thông thường sang POST/PATCH nhạy cảm | Đánh giá scope, business policy và rủi ro |
| Tỷ lệ 403 tăng | Token thử nhiều route không có scope | Điều tra client bug hoặc privilege probing |
| Tỷ lệ 401 tăng | Nhiều token không hợp lệ | Kiểm tra AS outage, hết hạn hàng loạt, token guessing |

Các ngưỡng trên **hoàn toàn là ví dụ**. Một batch job có quyền chính đáng có thể có 10.000 request/phút, trong khi một endpoint thanh toán đã đáng cảnh báo khi có vài refund liên tiếp. **Per-client-type và per-route baselines** giảm false positives.

Quan trọng: **scope không thay thế phân quyền trên bản ghi**. Một token có `orders.read` vẫn không được đọc đơn hàng thuộc tenant khác. Nếu hệ thống thiếu object-level authorization, anomaly detection chỉ cảnh báo sau khi dữ liệu đã bị truy cập — không giải quyết lỗi gốc.

## 13. Mẫu trình tự request và hành vi chuyển vai trò

Thống kê RPS chỉ mô tả “bao nhiêu”; **sequence analysis** xem “theo thứ tự nào”.

Ví dụ một ứng dụng đơn hàng bình thường:

```text
GET /orders
GET /orders/42
GET /orders/42/items
```

Một luồng đáng xem xét:

```text
GET /orders/1
GET /orders/2
GET /orders/3
...
GET /orders/5000
POST /orders/5000/export
```

Nhưng **trình tự khác thường không tự chứng minh gian lận**. Một công cụ migration được ủy quyền có thể quét dữ liệu tuần tự. Cần so sánh với **mục đích Client, scope, audience, tenant, chính sách rate và business event**.

Đừng suy ra rằng một OAuth scope tự mang thông tin hành vi. `orders.read` thường chỉ mô tả một nhóm quyền được cấp; quyết định “đọc 5000 đơn/phút có chấp nhận không” có thể là **rate/business policy** độc lập.

### Phân biệt Service Client và User Client

Một access token phát qua `client_credentials` có thể đại diện chính **service**, không phải người dùng cuối. Rule dựa trên “thiết bị người dùng di chuyển” không phù hợp service-to-service. Với Client nhiều worker, đa vùng, cần baseline theo workload và ràng buộc credential rõ.

## 14. Risk scoring: kết hợp tín hiệu theo mức độ và độ tin cậy

Một cơ chế phát hiện có thể gắn điểm:

```text
minh họa:
  new_asn_for_token            +15
  geo_velocity_unusual         +15
  sensitive_export_burst       +25
  object_fanout_high           +20
  recent_invalid_scope_probes  +15

  >= 60: high risk
  30-59: medium risk
  < 30: monitor
```

**Các trọng số/ngưỡng này chỉ để giải thích cấu trúc**, không phải cấu hình an toàn chung. Một hệ thống cần hiệu chỉnh theo dữ liệu hợp lệ, tính mùa vụ, nền tảng Client và mức thiệt hại có thể xảy ra. Cần tránh **cộng nhiều tín hiệu tương quan như thể chúng độc lập**: “IP mới” và “ASN mới” thường là cùng một biến đổi mạng.

Một policy rõ ràng:

| Mức | Điều kiện minh họa | Phản ứng |
| --- | --- | --- |
| **Low** | Mẫu hợp lý, validation đầy đủ | Cho phép và audit tối thiểu |
| **Medium** | Tín hiệu yếu hoặc thay đổi behavior chưa xác minh | Theo dõi, giới hạn tốc độ/khối lượng, step-up khi hệ thống hỗ trợ |
| **High** | Tổ hợp tín hiệu mạnh ở hành động nhạy cảm | Chặn thao tác nhạy cảm, cảnh báo bảo mật, xem xét revoke |
| **Critical / protocol violation** | Proof replay/binding mismatch đã xác thực hoặc token inactive | Từ chối theo giao thức; xử lý revocation/incident theo chính sách |

**Risk score không được làm điều kiện bỏ qua validation.** Token `active:false` không hợp lệ kể cả nếu score bằng 0; token sai audience không thể được cho qua chỉ vì Client có danh tiếng tốt.

## 15. Ví dụ code: bộ đánh giá tín hiệu nguy cơ đơn giản

Đoạn mã JavaScript sau nhận **sự kiện đã chuẩn hóa và không chứa raw token**. Nó minh họa cách phân loại, không phải bộ máy detection production.

```javascript
const DEMO_POLICY = Object.freeze({
  highRiskScore: 60,
  mediumRiskScore: 30
});

function scoreAccessEvent(event) {
  // Caller phải bảo đảm event đã được xác thực/chuẩn hóa,
  // token validation và authorization không bị bỏ qua.
  const evidence = new Set(event.signalCodes ?? []);
  let score = 0;
  const reasons = [];

  const weights = new Map([
    ["NEW_NETWORK_FOR_TOKEN", 15],
    ["GEO_VELOCITY_UNUSUAL", 15],
    ["SENSITIVE_EXPORT_BURST", 25],
    ["OBJECT_FANOUT_HIGH", 20],
    ["RECENT_SCOPE_PROBING", 15]
  ]);

  for (const [signal, weight] of weights) {
    if (evidence.has(signal)) {
      score += weight;
      reasons.push(signal);
    }
  }

  const level =
    score >= DEMO_POLICY.highRiskScore ? "HIGH" :
    score >= DEMO_POLICY.mediumRiskScore ? "MEDIUM" : "LOW";

  return { level, score, reasons };
}

const sample = scoreAccessEvent({
  signalCodes: [
    "NEW_NETWORK_FOR_TOKEN",
    "SENSITIVE_EXPORT_BURST",
    "OBJECT_FANOUT_HIGH"
  ]
});
// sample.level === "HIGH" (15 + 25 + 20 = 60).
```

**Giới hạn quan trọng:** Code không tự sinh tín hiệu và không chứng minh Client bị chiếm quyền. Trong production phải có cửa sổ thời gian, baseline theo loại Client, chống duplicate event, phân quyền sự kiện, version policy, quan sát độ chính xác và cơ chế rollback. Tránh cho một source dễ giả mạo tự gửi `signalCodes=["..."]` để làm khóa tài khoản.

## 16. Sliding-window detection: rate limit khác anomaly scoring

**Rate limit** có thể là biện pháp thực thi tức thời, còn **anomaly scoring** sử dụng mẫu lịch sử. Chúng có thể kết hợp nhưng không giống nhau.

Ví dụ một cửa sổ 60 giây đếm số request được xác minh cho một token fingerprint nội bộ:

```text
window_key = issuer_id || rs_id || tenant_id || token_ref || route_class
window_length = 60 seconds

count = atomic_increment(window_key, bounded_ttl)

if count > allowed_limit_for_client_class:
    enforce_throttle_policy()
    emit("RATE_ANOMALY")
else:
    continue_other_checks()
```

Các điểm cần thiết kế:

- **Atomic increment** ở nơi lưu counter; nhiều RS instance không được mỗi node cho qua toàn bộ quota của riêng mình nếu quota cần toàn cụm.
- **Cardinality và giới hạn bộ nhớ**: attacker có thể tạo vô số token ngẫu nhiên để gây bùng nổ key. Chỉ tạo counter cho token đã được xác minh hoặc có giới hạn bảo vệ riêng ở ingress.
- **Thời gian**: dùng TTL/monotonic duration của hệ thống counter phù hợp; đồng hồ lệch gây cửa sổ sai.
- **Quota hierarchy**: có thể cần theo Client, tenant, route, IP class và token, tránh một Client hợp lệ vượt quota chỉ vì nhiều user.
- **Timeout/failure**: lựa chọn fallback theo độ nhạy của route; không được để lỗi risk counter biến token inactive thành active.

**Không dùng raw access token làm key Redis có thể bị dump hoặc log.** Dùng HMAC fingerprint với giới hạn retention và ACL phù hợp.

## 17. DPoP: kiểm tra replay của proof khác phát hiện hành vi bất thường

**DPoP (RFC 9449)** là một cơ chế chứng minh bên gửi sở hữu khóa mật mã. Trong các giao thức hỗ trợ, Client gửi **DPoP proof JWT** gắn với HTTP method/URI, thời điểm và định danh `jti`; RS/AS xác minh proof theo ngữ cảnh.

Các thành phần quan trọng có thể gồm:

| Thuộc tính | Ý nghĩa kiểm tra |
| --- | --- |
| `jti` | Định danh duy nhất của proof, phục vụ phát hiện proof replay trong cửa sổ cần thiết |
| `iat` | Thời điểm proof được tạo, phải nằm trong freshness policy |
| `htm` | HTTP method, so với request thật |
| `htu` | HTTP URI đích theo quy tắc canonicalization của profile |
| `ath` | Hash của access token khi proof dùng với access token tại RS |
| `nonce` | Ràng buộc thêm với server nonce khi bên nhận áp dụng |
| Chữ ký và khóa/JWK | Chứng minh proof được ký bởi khóa liên quan tới token binding |

**Chỉ nhìn thấy `jti` trùng là chưa đủ** nếu chưa xác minh chữ ký, khóa, token binding, method, URI, freshness và những điều kiện bắt buộc khác. Những trường này phải được kiểm theo **RFC 9449 và profile triển khai**, không chỉ decode JWT rồi tin payload.

### Replay cache cho `jti` cần atomicity

Sau khi các điều kiện cần thiết đã được xác minh, một receiver có thể lưu `jti` theo **khóa/bối cảnh và cửa sổ freshness**:

```text
replay_key = HMAC(
  replay_cache_key,
  issuer || receiver || proof_key_thumbprint || jti
)

result = atomic_insert_if_absent(replay_key, ttl=proof_acceptance_window)
if result == ALREADY_PRESENT:
    reject_proof_replay()
else:
    continue_request_authorization()
```

**TTL và key semantics phải khớp cửa sổ `iat`/nonce/freshness**. Một cache chỉ nằm ở một RS instance trong cụm có thể bỏ lọt replay khi request đến instance khác; cần xác định shared-state hoặc ràng buộc routing đáp ứng threat model.

Không lấy `jti` làm secret hay thay thế chữ ký. DPoP proof có `jti` mới nhưng chữ ký sai vẫn phải từ chối, và access token có DPoP binding không được chấp nhận như **Bearer không ràng buộc**.

## 18. mTLS sender-constraining và những điểm phát hiện bất thường

Với **mTLS** và certificate-bound access token theo profile phù hợp (ví dụ RFC 8705), token có thể ràng buộc với chứng chỉ của Client. Nếu attacker chỉ lấy raw token nhưng không có khóa/cert phù hợp, request không đáp ứng sender-binding.

Tín hiệu đáng chú ý:

- Bearer/access token bị trình nhưng chứng chỉ không khớp binding;
- Chứng chỉ Client bị thu hồi/hết hạn và request vẫn được thử;
- Một token dự kiến certificate-bound lại được gateway chuyển thành request không còn chứng cứ mTLS;
- Lưu lượng tới endpoint nhạy cảm tăng bất thường từ workload/certificate khác.

**Phải xác thực chuỗi TLS và bảo đảm thông tin cert không bị giả mạo qua header tùy ý**. Nếu TLS terminate tại gateway và RS nhận metadata cert qua header, gateway/RS phải thiết lập **trust boundary**, xóa header do Client tự gửi và bảo vệ hop nội bộ.

Anomaly engine không thay thế bước **verify cert/token binding**. Từ chối vì binding mismatch là quyết định mật mã/giao thức, còn việc ghi cảnh báo và thống kê là bước bổ sung.

## 19. Refresh token reuse detection là tín hiệu mạnh từ AS

Khi AS triển khai **refresh token rotation**, mỗi refresh hợp lệ làm token cũ bị thay thế. Nếu một refresh token **đã tiêu thụ** lại được trình, AS có thể phát hiện **reuse**. Đây là bằng chứng tốt hơn nhiều so với “IP của access token thay đổi”.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client hợp lệ
    participant X as Bên giữ bản sao refresh token
    participant A as Authorization Server
    participant S as Refresh token family state
    participant R as Resource Server
    C->>A: Refresh bằng R1
    A->>S: Atomic consume R1, tạo R2
    S-->>A: Commit
    A-->>C: Access A2 + refresh R2
    X->>A: Dùng lại R1
    A->>S: R1 đã ROTATED?
    S-->>A: Có, family còn ACTIVE
    A->>S: Revoke active successor/family theo policy
    A-->>X: invalid_grant
    A->>R: Tín hiệu invalidation nếu thiết kế hỗ trợ
    Note over R: Introspection kế tiếp xét trạng thái grant/access
```

**AS có thể không phân biệt được** request nào thuộc Client hợp lệ và request nào thuộc attacker nếu hai bên cùng giữ R1. Chính sách cần tránh việc chỉ từ chối R1 mà **vẫn để refresh successor active** khi nó có thể thuộc attacker.

Với public Client, RFC 9700 yêu cầu cơ chế bảo vệ chống replay thích hợp khi phát refresh token, ví dụ **rotation hoặc sender-constraining**. Nhưng **reuse detection không mặc nhiên thu hồi mọi access token đã phát**: đó là quyết định riêng của AS và phải được RS nhìn thấy qua introspection/trạng thái phù hợp.

## 20. Opaque access token, introspection và phản ứng khi nghi ngờ theft

Đối với **opaque access token**, RS thường xác minh bằng **RFC 7662 Token Introspection**:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_access&token_type_hint=access_token
```

AS có thể trả:

```json
{
  "active": true,
  "client_id": "orders-mobile",
  "sub": "user-123",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

Và sau khi token bị AS vô hiệu theo policy:

```json
{
  "active": false
}
```

**`active` là trường bắt buộc của một introspection response thành công theo RFC 7662; các trường còn lại tùy chọn theo chuẩn và có thể bắt buộc theo hợp đồng AS–RS.** RS phải kiểm tra đúng issuer/audience, scope, thời hạn, sender-binding nếu có và quyền trên bản ghi.

Nếu risk engine nghi ngờ T1 bị lấy cắp, hệ thống có thể:

1. **Cảnh báo/điều tra** mà chưa thay đổi trạng thái khi tín hiệu yếu.
2. **Giới hạn thao tác nhạy cảm** hoặc yêu cầu xác thực lại qua flow đáng tin nếu policy hỗ trợ.
3. **Thu hồi access token hoặc grant** khi bằng chứng và chính sách đủ mạnh.
4. **Introspection trả `active:false`** cho token bị thu hồi; RS từ chối khi nhìn thấy trạng thái.
5. **Phát invalidation cache** để giảm thời gian RS dùng snapshot `active:true`, nhưng vẫn cần TTL trần.

**RS không được tự đặt `active:true` vì risk score thấp.** Nếu AS trả `active:false` hoặc không thể xác minh token, request không được cấp quyền.

## 21. Cache introspection và độ trễ phát hiện/revocation

Một hệ thống có thể dùng:

```text
10:00:00 RS cache introspection T1: active=true, TTL 20s
10:00:05 Detection service xác định nguy cơ cao, AS revoke T1
10:00:07 Client/attacker gửi T1 vào cùng RS
10:00:07 RS cache hit: vẫn có snapshot active=true
10:00:20 Cache hết hạn; introspection mới trả active=false
```

Vì vậy:

- **Phát hiện bất thường lúc 10:00:05 không đồng nghĩa enforcement lúc đó**.
- Event invalidation giúp giảm stale window nếu đến đúng và được xử lý, nhưng có thể thất lạc.
- TTL dương phải giới hạn bởi `exp` nếu biết, chính sách revoke và ngân sách staleness.
- Introspection cache key phải gắn **token cụ thể, issuer, RS/caller, tenant/trust context** khi làm thay đổi kết quả.
- Không gia hạn cache đã hết hạn vì AS timeout; khi không có bằng chứng hợp lệ thì **fail closed**.

```text
positive_ttl = min(
  configured_max_ttl,
  remaining_access_token_lifetime_if_known,
  allowed_revocation_staleness,
  other_policy_limits
)

if positive_ttl <= 0:
    do_not_cache_positive()
```

**Clock skew và replica lag** còn có thể tạo độ trễ hoặc false alerts. Một detector cần theo dõi **nguồn thời gian và thứ tự sự kiện**, không xem mọi request mang timestamp lạ là replay.

## 22. Thiết kế phản ứng theo rủi ro: tránh làm gián đoạn cả hệ thống

Một anomaly detector có thể thấy cùng token ở hai địa chỉ IP. Nếu tự động revoke **mọi phiên của toàn tenant** ngay lập tức, attacker chỉ cần cố tạo alert là có thể gây từ chối dịch vụ lớn.

Nên tách các mức hành động:

| Hành động | Khi nào cân nhắc | Rủi ro chính |
| --- | --- | --- |
| **Audit và alert** | Tín hiệu đơn lẻ, độ tin cậy thấp | Alert fatigue, dữ liệu bị giữ quá lâu |
| **Rate limit theo route/Client** | Burst, scraping, vượt quota | Chặn cả batch hợp lệ nếu baseline sai |
| **Step-up authentication** | Hành động nhạy cảm, còn khả năng xác minh lại | Không phải mọi OAuth flow đều hỗ trợ; UX phức tạp |
| **Chặn operation nhạy cảm** | Rủi ro cao, chưa đủ bằng chứng revoke toàn phiên | Giảm availability, cần phân loại route chuẩn |
| **Revoke token cụ thể** | Credential bị lộ rõ hoặc rủi ro đủ mạnh theo policy | Phải xử lý cache/invalidation, Client retry |
| **Revoke refresh family/grant** | Refresh reuse hoặc compromise theo chính sách | Người dùng hợp lệ phải authorization lại |
| **Revoke mọi user sessions** | Account compromise có bằng chứng/threat nghiêm trọng | Blast radius cao, tránh tự động từ tín hiệu yếu |

**Step-up authentication không đơn giản là RS hỏi lại mật khẩu trong request API.** Một flow an toàn phải do hệ thống danh tính/AS hỗ trợ, có ngữ cảnh và ràng buộc chính xác, tránh gửi mật khẩu qua API tùy tiện. Nếu không có khả năng step-up, hệ thống có thể **từ chối action nhạy cảm và hướng Client qua authorization flow được thiết kế**.

Một request bị chặn vì rate limit không nhất thiết có token sai; không làm rò nội dung risk rule và user/session detail trong response công khai.

## 23. Mã HTTP: token không hợp lệ, thiếu scope, rate limit hay hạ tầng lỗi?

| Tình huống | Phản hồi thường phù hợp | Ghi chú |
| --- | --- | --- |
| Thiếu Bearer credential | **401 Unauthorized** | Bearer challenge, không đọc token từ URL |
| AS trả `active:false` hoặc token sai audience/issuer | **401**, có thể `invalid_token` | Không retry vô hạn bằng token đã revoked |
| Token hợp lệ nhưng thiếu scope route | **403 Forbidden**, có thể `insufficient_scope` | Không phải bằng chứng token bị replay |
| Token đủ scope nhưng không có quyền bản ghi | **403** hoặc **404** theo policy | Object-level authorization độc lập |
| Bị rate limit theo chính sách | **429 Too Many Requests** khi phù hợp | Có thể kèm `Retry-After`, tránh tiết lộ detection rule |
| Hành động bị từ chối do risk policy | **403** hoặc kết quả challenge theo API contract | Không tự đánh dấu token invalid nếu chưa revoke |
| AS timeout/`5xx`, cache hết hạn | **503** hoặc lỗi hạ tầng phù hợp | **Fail closed**, không giả `active:true` |
| Refresh token đã rotation bị reuse | Token endpoint thường `invalid_grant` | Cần xử lý family state tại AS |
| DPoP proof replay/binding mismatch | Lỗi theo DPoP/token profile cụ thể | Không trộn với Bearer error theo suy đoán |

Ví dụ Bearer challenge cho token đã bị thu hồi:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Ví dụ rate limit:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Cache-Control: no-store
```

Không sử dụng `401 invalid_token` cho mọi lỗi anomaly: Client sẽ tưởng access token chắc chắn đã hết hạn và cố refresh, có thể tạo **refresh storm** hoặc làm hỏng phiên hợp lệ.

## 24. Triển khai detection pipeline chịu lỗi và có bảo vệ

Một pipeline thực tế có thể dùng **event producer** ở gateway/RS/AS, **message broker**, **stream processor**, **rule engine**, **case management** và **action executor** có quyền hạn giới hạn.

```mermaid
flowchart LR
    G[Gateway và Resource Servers] --> P[Redaction/normalization]
    A[Authorization Server] --> P
    P --> B[Event bus có ACL]
    B --> W[Window aggregations]
    W --> D[Rules / risk decisions]
    D --> O[Alert/case management]
    D --> X[Policy action service]
    X --> S[AS revoke API / trusted admin workflow]
    S --> I[RS cache invalidation]
```

Những yêu cầu hệ thống:

1. **Schema versioning**: event được thay đổi có kiểm soát; không im lặng bỏ field cần thiết.
2. **Authentication/authorization**: chỉ producer tin cậy được gửi sự kiện và chỉ action service có quyền mới được yêu cầu revoke.
3. **Deduplication**: retry publish không làm tăng score hoặc revoke lặp không cần thiết.
4. **Ordering**: sự kiện có thể đến sai thứ tự; dùng event time/ingestion time và chính sách late events.
5. **Bounded state**: giới hạn bộ nhớ, TTL và cardinality cho token fingerprint.
6. **Backpressure**: khi event bus chậm, không tràn bộ nhớ RS/AS hoặc bỏ token validation.
7. **Disaster recovery**: sau restart, không hồi sinh family/token đã revoke; khôi phục detector mà không mất ranh giới an ninh.
8. **Least privilege**: detection service đọc telemetry **không mặc nhiên có quyền revoke mọi Client/tenant**.

Nếu risk pipeline bất đồng bộ bị lỗi, hệ thống vẫn phải **thực thi authentication, introspection, scope/audience/object authorization, rate limits cốt lõi**. Đối với endpoint nhạy cảm có yêu cầu risk decision đồng bộ, mất risk service phải dẫn đến hành vi **được định nghĩa trước** (ví dụ từ chối/challenge), không mặc định chấp nhận.

## 25. Clock skew, event delay và ngụy tạo “impossible travel”

Khi RS vùng A chạy nhanh 7 giây và vùng B chậm 5 giây, cùng một hành vi thật có thể bị quan sát **đảo thứ tự** hoặc với khoảng cách thời gian âm.

```text
Thời gian thực:
    R1 từ vùng A lúc 10:00:00
    R2 từ vùng B lúc 10:00:04

Event timestamp không đồng bộ:
    R1 ghi 10:00:07
    R2 ghi 09:59:59

Sự kiện có vẻ diễn ra đảo chiều.
```

Detector cần:

- Đồng bộ và giám sát NTP/chrony hoặc nguồn thời gian tin cậy tương đương.
- Ghi **event time và ingestion time** khi cần, cùng độ không chắc chắn đo lường.
- Xử lý out-of-order events bằng **watermark/windowing** thích hợp.
- Không tự cộng hàng phút leeway vào token `exp` chỉ để làm anomaly metric “đẹp hơn”.
- Phân biệt **network delay, queue backlog, cache TTL, clock skew và replication lag**.

Một rule địa lý dựa trên timestamp từ Client **không đáng tin** nếu Client có thể tự gửi giá trị đó. Chỉ dùng nguồn thời gian/metadata được kiểm soát, với độ chính xác phù hợp.

## 26. Tính riêng tư, dữ liệu cá nhân và nguy cơ giám sát quá mức

Phát hiện bất thường dễ dẫn đến thu thập nhiều dữ liệu hơn cần thiết. Một hệ thống có thể cố lưu IP đầy đủ, vị trí, user agent, thiết bị, route và token fingerprint cho **mọi request vĩnh viễn**. Cách đó tăng rủi ro quyền riêng tư và thiệt hại nếu kho telemetry bị lộ.

Nguyên tắc:

1. **Data minimization**: mỗi field phải gắn với một detection use case.
2. **Purpose limitation**: không dùng telemetry security cho profiling ngoài mục đích khi chưa có cơ sở/chính sách.
3. **Retention hữu hạn**: log chi tiết ngắn hạn, số liệu tổng hợp lâu hơn nếu phù hợp.
4. **Access control**: chỉ đội/bộ phận có nhu cầu được xem sự kiện nhạy cảm.
5. **Pseudonymization có giới hạn**: HMAC token_ref giúp giảm rò raw token, nhưng vẫn cho phép liên kết hành vi.
6. **Môi trường/tenant isolation**: không tái sử dụng khóa telemetry để theo dõi người dùng xuyên tenant/issuer tùy tiện.
7. **Audit truy cập dữ liệu**: biết ai đã đọc hoặc xuất bản ghi điều tra.
8. **Chính sách pháp lý/vận hành**: tôn trọng yêu cầu bảo vệ dữ liệu cá nhân áp dụng trong hệ thống cụ thể.

**Không bao giờ ghi raw refresh token để dễ tìm reuse.** AS có thể dùng digest/HMAC + token family/lineage và giữ trạng thái token đã consumed mà không cần lưu credential gốc.

## 27. Giảm false positives, đánh giá chất lượng detector và triển khai rule

Một rule mới có thể phát hiện theft nhưng cũng có thể khóa phiên của hàng nghìn người dùng hợp lệ. Cần thử nghiệm **trước khi bật hành động cưỡng chế**:

### Quy trình đề xuất

1. **Xác định threat scenario:** muốn phát hiện stolen bearer, refresh reuse hay data exfiltration?
2. **Tạo feature có bằng chứng:** IP/ASN đáng tin, route classification, token_ref, event time.
3. **Chạy shadow mode:** chỉ tính score/cảnh báo, không revoke hoặc block.
4. **So sánh với ground truth:** incident đã xác nhận, abuse reports, test red-team trong môi trường cho phép.
5. **Đo precision/recall** khi có nhãn đủ tốt; thống kê false-positive rate theo Client, tenant và loại workflow.
6. **Hiệu chỉnh theo phân khúc:** public Client, confidential service, mobile, BFF, partner API.
7. **Canary rollout:** chỉ áp dụng cưỡng chế trong phạm vi nhỏ đã được duyệt và có rollback.
8. **Giám sát hậu triển khai:** số revoke, step-up, retry storm, support tickets và lỗi người dùng.

Không xem các nhãn “tấn công” được tạo từ chính rule là **ground truth độc lập**. Ví dụ nếu rule gán mọi IP mới là theft, rồi tính precision bằng nhãn do cùng rule tạo, kết quả sẽ đánh lừa người vận hành.

### Phân biệt alert severity với confidence

Một sự kiện có thể có **mức thiệt hại tiềm năng cao** nhưng **bằng chứng yếu**. Ví dụ một token có quyền refund lớn xuất hiện từ IP mới: độ nhạy cảm cao, nhưng chỉ IP mới chưa chắc là theft. Nên theo dõi **impact** và **confidence** riêng, tránh tự động revoke trên cơ sở một điểm số duy nhất chưa hiệu chỉnh.

## 28. Checklist kiểm thử phát hiện bất thường và replay protection

| Kịch bản | Tín hiệu/kết quả mong đợi |
| --- | --- |
| Client hợp lệ gọi API 10 lần với cùng access token | Không đánh dấu protocol replay chỉ vì lặp token |
| Stolen bearer từ nguồn khác | Tín hiệu nguồn mạng và hành động bất thường; phản ứng theo policy |
| Mobile đổi Wi-Fi sang 4G | Không tự revoke do IP/ASN đổi đơn lẻ |
| Service account nhiều vùng | Baseline phù hợp, không áp dụng impossible travel của user |
| Gateway nhận `X-Forwarded-For` giả mạo | Chỉ dùng proxy chain tin cậy để suy source IP |
| Token bị AS revoke | Introspection `active:false`, RS từ chối dù risk thấp |
| Token sai audience | RS từ chối trước risk evaluation |
| Token đúng scope nhưng truy cập bản ghi sai tenant | RS từ chối ở object-level authorization |
| Tăng 403 do SDK bug | Detector phân biệt lỗi Client và privilege probing có thể xảy ra |
| Export burst từ Client được ủy quyền | Rate/quantity policy theo Client type và scope |
| Raw token xuất hiện trong log giả lập | Redaction ngăn lưu credential, phát cảnh báo leak theo quy trình |
| Token fingerprint không có quyền truy cập | Không lộ raw token; khóa telemetry và retention được bảo vệ |
| Token chưa xác minh tạo nhiều request rác | Không tạo vô hạn key trong detection state |
| DPoP `jti` tái sử dụng ở hai RS instance | Replay cache/validator chặn theo ranh giới thiết kế |
| DPoP proof chữ ký sai với `jti` mới | Từ chối proof; không chỉ tin `jti` |
| mTLS token dùng với chứng chỉ khác | Từ chối binding mismatch |
| Refresh token R1 dùng lại sau rotation | AS phát hiện reuse và xử lý active family |
| Hai refresh request hợp lệ đồng thời | Transaction nguyên tử; Client single-flight giảm duplicate |
| Lost response refresh | Chính sách retry/false positive được kiểm thử |
| AS introspection timeout | RS không cấp quyền khi cache không hợp lệ |
| Event duplicate | Detector dedupe, không tăng score hai lần |
| Event đến sai thứ tự | Windowing không tạo kết luận quá chắc chắn |
| Clock skew ±5 giây | Alert geovelocity/sequence xét độ không chắc chắn |
| Risk engine outage | Endpoint nhạy cảm tuân thủ fallback có bảo vệ |
| Detection service bị giả mạo action | Không gọi revoke vì thiếu authentication/authorization |
| Revocation event bị mất | RS vẫn chặn trong giới hạn cache TTL nếu state AS visible |
| Rule mới chạy canary | Không tăng false positives vượt ngân sách đã chấp thuận |
| Log audit/kho SIEM bị truy cập trái phép | Không chứa raw bearer, refresh token hoặc client secret |

Nên kết hợp **unit test rule**, **integration test AS–RS**, **test nhiều instance** cho atomic replay detection, **test chaos/outage**, và **red-team simulation có quyền** để đánh giá khả năng phát hiện cùng độ trễ chặn thật.

## 29. Tình huống thực tế: token bị lấy cắp và dùng để xuất đơn hàng

Một hệ thống có:

- Client `orders-dashboard` dùng **opaque bearer access token** `T1` với `scope=orders.read orders.export`.
- RS `orders-api` xác minh qua introspection và cache dương tối đa 8 giây.
- AS có revocation state và event invalidation.
- Telemetry service ghi token HMAC fingerprint, route template, ASN class và risk signal; không lưu raw token.

### Bước 1: request hợp lệ

Người dùng gọi:

```http
GET /orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_T1
```

RS xác minh `active:true`, đúng issuer/audience, đủ `orders.read` và người dùng có quyền đọc đơn 42. Detector thấy hành vi bình thường.

### Bước 2: kẻ tấn công lấy token

Do một APM bị cấu hình sai, raw Bearer header xuất hiện trong log bị lộ. Kẻ tấn công sao chép T1 và gửi nhiều request export từ nguồn mạng mới. **Token chưa tự hết hạn** và không có sender constraint, nên chỉ dựa vào `active` có thể không đủ phát hiện danh tính bên gửi.

Anomaly engine có các tín hiệu:

```text
NEW_NETWORK_FOR_TOKEN        +15
SENSITIVE_EXPORT_BURST       +25
OBJECT_FANOUT_HIGH           +20
-------------------------------
DEMO_SCORE                   =60 / HIGH
```

Đây là **chỉ số minh họa**, không phải bằng chứng pháp lý hay kết luận chắc chắn tài khoản bị đánh cắp.

### Bước 3: thực thi phản ứng có kiểm soát

Theo chính sách của API nhạy cảm:

1. Dừng hoặc rate-limit thao tác export đang có rủi ro cao qua đường quyết định được xác thực.
2. Gửi cảnh báo tới đội an ninh; xem xét bằng chứng nguồn mạng, request ID và sự kiện access token issuance.
3. Nếu xác nhận đủ dấu hiệu compromise theo policy, AS revoke T1 và các credential/grant liên quan trong **phạm vi hợp lý**.
4. Gửi cache invalidation; RS introspection kế tiếp nhận `active:false`.
5. Ngăn rò tiếp tại APM/log, đánh giá dữ liệu đã bị truy cập và thông báo theo quy trình sự cố.

### Bước 4: kiểm tra hiệu quả

Không chỉ xác nhận AS đã lưu `revoked_at`. Kiểm thử token T1 ở **mọi RS instance**, đo thời gian từ AS commit tới lần cuối RS chấp nhận T1. Kiểm tra cache TTL, clock skew, replica lag, event delivery và lỗi network. Nếu T1 vẫn dùng được 30 giây dù cache được hứa tối đa 8 giây, đó là lỗi cần điều tra riêng.

### Điều gì thay đổi nếu dùng DPoP hoặc mTLS?

Nếu token được ràng buộc đúng với proof key/chứng chỉ và attacker **chỉ** lấy raw token từ log, request có thể bị từ chối ngay do thiếu proof hợp lệ. Khi đó anomaly detection vẫn hữu ích để ghi nhận nỗ lực sử dụng token sai binding, nhưng **kiểm tra sender-binding là lớp ngăn chặn trực tiếp**.

## 30. Bài tập thiết kế: xây một detector không gây DoS

Hãy thiết kế hệ thống phát hiện bất thường cho **API thanh toán có opaque access token**, 3 vùng RS, AS nhiều instance và 3 nhóm Client: SPA/BFF, native mobile và service-to-service.

### Ràng buộc

1. Không ghi raw token, refresh token hoặc client secret vào log/event bus.
2. Không chấp nhận token sai `active`, issuer, audience hoặc scope vì score thấp.
3. Một IP mới hoặc GeoIP khác **không tự revoke grant**.
4. Mỗi Client type có baseline và route policy phù hợp.
5. Event có thể đến sai thứ tự, lặp hoặc bị mất; detector vẫn có giới hạn resource.
6. Nếu risk service bị lỗi, các route thanh toán nhạy cảm phải có **fallback được phê duyệt**.
7. Khi quyết định revoke, cần xác định **token/family/grant scope** và SLO enforcement ở mọi RS.
8. Có thể phân biệt **DPoP proof replay**, **refresh token reuse** và **access token behavioral anomaly** trong audit.

### Những câu hỏi phải trả lời

| Câu hỏi | Điểm cần thiết kế |
| --- | --- |
| Nhận diện cùng token bằng gì? | HMAC fingerprint, issuer/tenant, retention và IAM |
| IP source đáng tin từ đâu? | Trusted proxy chain, gateway policy |
| Rủi ro nào có thể chặn ngay? | Validation/proof violations so với behavioral alerts |
| Counter/window ở đâu? | Atomicity, cardinality, time handling, multi-region |
| Khi nào step-up? | Supported AS/IdP flow, loại giao dịch và UX |
| Khi nào revoke? | Confidence + impact, phê duyệt, scope token/family/grant |
| Event bị mất thì sao? | Outbox/replay, TTL, reconciliation, monitoring |
| Làm sao đo hiệu quả? | False positives, detection latency, enforcement latency, incident outcomes |
| Làm sao phản ứng với attacker giả mạo sự kiện? | Producer authentication, action authz và idempotency |

**Tiêu chí chấp nhận:** Một request hợp lệ được cho phép đúng quyền, một proof replay bị từ chối đúng profile, một stolen bearer hành xử bất thường có thể được phát hiện/giới hạn, và không một tín hiệu IP yếu đơn lẻ nào cho phép khóa hàng loạt tài khoản.

## 31. Những hiểu lầm thường gặp

1. **“Access token dùng lại hai lần là replay attack.”** Sai: bearer access token thường có thể dùng nhiều request.
2. **“Opaque token không thể bị replay vì không đọc được payload.”** Sai: ai nắm bearer token có thể thử sử dụng nó.
3. **“`active:true` chứng minh Client chưa bị xâm nhập.”** Sai: chỉ phản ánh token còn active trong ngữ cảnh introspection.
4. **“Risk score thấp cho phép bỏ qua issuer, audience hoặc scope.”** Không bao giờ.
5. **“Cùng token ở hai IP nghĩa chắc chắn bị đánh cắp.”** Không: mobile/VPN/NAT và multi-region là ngoại lệ phổ biến.
6. **“Có GeoIP là biết chính xác người dùng đang ở đâu.”** Sai: GeoIP là ước lượng.
7. **“Cùng DPoP `jti` lặp nhưng chữ ký chưa kiểm vẫn đủ kết luận replay.”** Không: phải xác minh proof theo profile.
8. **“DPoP và refresh token rotation là một cơ chế.”** Không: một bên ràng buộc proof, một bên theo dõi dòng refresh token.
9. **“Hash token trong database giúp phát hiện stolen bearer ở mọi nơi.”** Không; hash at rest không thay hành vi và sender-binding.
10. **“Có anomaly alert là token đã được RS chặn ngay.”** Không: còn action path, AS state, cache và consistency.
11. **“Revoke refresh family tự revoke mọi access token đã phát.”** Không mặc định; phải có chính sách AS.
12. **“Cần log raw token để điều tra tốt.”** Không: fingerprint có kiểm soát và audit metadata thường phù hợp hơn.
13. **“Chỉ theo dõi HTTP 401 là đủ.”** Không: abuse có thể dùng token hợp lệ và nhận 200.
14. **“Tắt risk service thì cứ cho qua mọi thao tác nhạy cảm.”** Không: phải có fallback đã được thẩm định.
15. **“Tất cả Client nên có cùng ngưỡng impossible travel.”** Không: service nhiều vùng khác mobile.
16. **“Một sự kiện `password_changed` hoặc `reuse` không có chữ ký/ACL cũng nên dùng để revoke cho an toàn.”** Sai: tạo nguy cơ DoS.
17. **“HTTP 429 luôn có nghĩa token không hợp lệ.”** Không: nó thường biểu thị giới hạn lưu lượng.
18. **“Có DPoP/mTLS thì không cần quan sát hành vi.”** Không: khóa và thiết bị có thể bị xâm nhập, còn lạm dụng từ Client hợp lệ.
19. **“Một mô hình ML có độ chính xác cao là đủ để bỏ authorization ở API.”** Không: policy và phân quyền vẫn là bắt buộc.
20. **“Cứ lưu sự kiện chi tiết vĩnh viễn để tăng khả năng điều tra.”** Không: cần data minimization và retention.

## 32. Câu hỏi tự kiểm tra

1. Vì sao cùng một bearer access token được dùng cho nhiều request không mặc nhiên là replay attack?
2. Cơ chế phát hiện bất thường bổ sung điều gì cho `active`, issuer, audience và scope validation?
3. Hãy nêu ba nguồn làm lộ opaque token và ba tín hiệu có thể xuất hiện khi token bị lạm dụng.
4. Phân biệt **proof replay**, **refresh token reuse** và **behavioral anomaly**.
5. Những tín hiệu nào có tính xác định mạnh hơn IP hoặc GeoIP khác thường?
6. Vì sao `X-Forwarded-For` cần xử lý theo trusted proxy chain?
7. Làm sao tạo token fingerprint để liên kết sự kiện mà không ghi raw token?
8. Vì sao HMAC fingerprint vẫn cần phân quyền và retention như dữ liệu nhạy cảm?
9. Một rule impossible travel có thể sai vì những nguyên nhân hợp lệ nào?
10. Làm sao chọn baseline khác nhau cho mobile Client và `client_credentials` service?
11. Tại sao hai sự kiện tương quan không nên được tính là hai bằng chứng độc lập hoàn toàn?
12. Khi risk score cao nhưng token còn active, nên đánh giá những phản ứng nào trước khi revoke mọi phiên?
13. Khi DPoP `jti` lặp trong cùng freshness window, điều kiện gì phải được xác minh và lưu atomically?
14. Sender-binding bằng mTLS khác kiểm tra IP như thế nào?
15. Refresh token R1 đã rotation được dùng lại cho thấy điều gì, và tại sao phải cân nhắc active successor?
16. Nếu phát hiện stolen bearer và AS revoke token, điều gì làm RS vẫn có thể chấp nhận token trong thời gian ngắn?
17. Khi AS introspection timeout mà cache đã hết hạn, RS nên làm gì?
18. Tại sao detector event stream cần dedupe, watermark/late-event handling và bounded cardinality?
19. Một false positive do Client chuyển từ Wi-Fi sang 4G có thể tạo hậu quả gì nếu risk response quá rộng?
20. Những metric nào chứng minh detection nhanh nhưng enforcement tại mọi RS vẫn đúng?
21. Vì sao không nên log raw token ngay cả khi dùng để truy vết sự kiện an ninh?
22. Hãy thiết kế một case study xuất dữ liệu hàng loạt trong đó risk policy chặn được hành vi nhạy cảm nhưng không tự khóa toàn tenant.

**Ghi nhớ:** **Phát hiện bất thường trong replay protection** là quan sát **hành vi sử dụng credential và các vi phạm ràng buộc**, không phải khẳng định mọi lần dùng lại bearer access token đều là replay. Với **opaque access token**, RS phải xác minh token qua **introspection RFC 7662** hoặc cơ chế tin cậy, kiểm tra **`active`, issuer, audience, scope, thời hạn và quyền trên tài nguyên**; sau đó anomaly detection có thể dùng **fingerprint HMAC, route/rate/object fan-out, nguồn mạng và tín hiệu từ AS** để đánh giá rủi ro. **DPoP/mTLS** giúp kiểm tra sender-binding theo profile, còn **refresh token rotation** giúp phát hiện credential cũ bị tái sử dụng. Khi phát hiện nguy cơ, hãy phản ứng theo **mức độ và bằng chứng**, bảo vệ telemetry khỏi lộ token, kiểm soát false positives và DoS, đồng thời bảo đảm **thu hồi, cache introspection, consistency và fail-closed** thực sự có hiệu lực tại mọi Resource Server.
