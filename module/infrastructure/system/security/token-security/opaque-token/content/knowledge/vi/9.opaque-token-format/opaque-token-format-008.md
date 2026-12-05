# Khả năng lưu trữ của opaque access token

Một opaque access token thường chỉ là một chuỗi **không tự mô tả đối với Resource Server** (RS), ví dụ `opq_7FQm8Z...`. Độ dài chuỗi token có thể rất nhỏ, nhưng những thông tin cần để hệ thống kiểm tra và quản lý token — chủ thể, client, phạm vi quyền, audience, thời hạn, trạng thái thu hồi — vẫn phải được xác định ở một nơi đáng tin cậy. Vì vậy, khi nói về **khả năng lưu trữ** của opaque token, cần xem xét đồng thời **kích thước token truyền qua mạng**, **dữ liệu và trạng thái do Authorization Server quản lý**, **bộ nhớ đệm xác minh của Resource Server**, và **nơi client giữ token**.

Bài thuộc chương **Định dạng opaque token** trong module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Nội dung giúp phân biệt opaque token với JWT, hiểu mô hình lưu trữ phổ biến, ước lượng dung lượng và tải truy vấn, bảo vệ dữ liệu nhạy cảm, đồng thời thiết kế introspection, scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi.

> **Ý chính:** **Token nhỏ không đồng nghĩa hệ thống không phải lưu trạng thái.** Một opaque token dạng *reference handle* thường ngắn vì metadata nằm ở phía Authorization Server. Tuy nhiên, **opaque không bắt buộc phải có database lưu từng token**: AS cũng có thể phát hành một giá trị tự chứa nhưng được che giấu mà RS không thể diễn giải. Cần phân biệt *tính opaque* với *phương án lưu trữ* trước khi chọn kiến trúc.

## 1. “Khả năng lưu trữ” gồm những lớp nào?

Trong hệ thống OAuth 2.0, ít nhất bốn lớp lưu trữ có mục đích khác nhau:

| Lớp | Thứ được lưu | Ai sử dụng? | Điều cần quan tâm |
|---|---|---|---|
| **Giá trị token** | Chuỗi access token mà client mang theo | OAuth Client và RS khi nhận request | Độ dài, entropy, tính bí mật, vận chuyển qua TLS |
| **Bản ghi trạng thái token** | Client, subject, scope, audience, thời hạn, trạng thái thu hồi, ngữ cảnh phát hành | Authorization Server (AS) hoặc dịch vụ xác minh được ủy quyền | Dung lượng, chỉ mục tra cứu, tính nhất quán, TTL, an toàn dữ liệu |
| **Cache introspection** | Quyết định `active` và metadata đã được AS xác minh | RS hoặc lớp xác minh tin cậy | TTL, giới hạn phát hiện thu hồi, khóa cache, lỗi AS |
| **Kho lưu trữ phía client** | Access token; có thể gồm refresh token nếu được cấp | Web backend, SPA, ứng dụng native hoặc máy–máy | Nguy cơ XSS/đánh cắp, session, thời hạn lưu, chính sách xóa |

**Không được trộn lẫn** bốn lớp này. Ví dụ, tối ưu database token tại AS giúp introspection nhanh hơn; nó **không** làm an toàn hơn một access token đang được lưu sai chỗ trong trình duyệt. Tương tự, cache token còn hạn ở RS không tự giữ cho quyền truy cập vào từng bản ghi nghiệp vụ được cập nhật.

### Ví dụ trực quan

```mermaid
flowchart LR
    C["OAuth Client<br/>Giữ access token"] -->|"Bearer token"| R["Resource Server<br/>Xử lý request"]
    R -->|"Introspection khi cache miss"| A["Authorization Server"]
    A --> D[("Kho token và metadata")]
    R --> K[("Cache introspection<br/>TTL giới hạn")]
    A -->|"Token response"| C
```

Trong sơ đồ, các kho lưu trữ có trách nhiệm riêng. Với token tham chiếu, AS thường cần tra cứu một bản ghi bằng handle/digest của token. Với biến thể opaque không lưu từng token, AS có thể xác minh bằng một định dạng nội bộ có bảo vệ; khi đó yêu cầu về thu hồi và thay đổi trạng thái phải được xử lý bằng cơ chế riêng.

## 2. Opaque là tính chất của giao ước xác minh, không phải một loại database

Một RS nhìn thấy chuỗi:

```text
opq_2vN8L4gYq31xW9hJ...
```

Chuỗi này không cho RS biết `sub`, `scope`, `aud`, `exp` hoặc token đã bị thu hồi hay chưa. Tuy nhiên, AS có nhiều cách thực hiện phần còn lại:

| Mô hình | AS làm gì khi phát hành? | AS làm gì khi introspect? | Đặc điểm lưu trữ |
|---|---|---|---|
| **Reference token / token handle** | Sinh chuỗi bí mật ngẫu nhiên, lưu bản ghi metadata + trạng thái | Tra cứu record theo token hoặc fingerprint an toàn | Thường cần kho tra cứu trạng thái theo từng token |
| **Opaque tự chứa bên trong AS** | Mã hóa và/hoặc bảo vệ một cấu trúc nội bộ chỉ AS hiểu | AS mở và kiểm tra cấu trúc nội bộ bằng khóa tin cậy, kiểm tra trạng thái khác nếu cần | Có thể giảm dữ liệu tra cứu token đơn lẻ; thu hồi sớm thường cần trạng thái bổ sung |
| **Mô hình lai** | Phát hành handle hoặc token nội bộ, đồng thời lưu trạng thái phiên/grant/thu hồi | Xác minh và đối chiếu một hoặc nhiều kho trạng thái | Cân bằng giữa lookup, thu hồi, vận hành và kích thước |

Các lựa chọn trên đều có thể **opaque đối với RS** nếu RS không được định nghĩa để tự xác minh và sử dụng nội dung token. **JWT cũng có thể được introspect**; dạng chuỗi và phương thức kiểm tra không loại trừ hoàn toàn nhau.

Trong phần lớn ví dụ tiếp theo, ta xét kiến trúc **reference opaque access token** vì đây là mô hình giúp hiểu rõ nhất vai trò của lưu trữ và thu hồi. Không suy luận rằng mọi sản phẩm OAuth 2.0 đều bắt buộc phải sử dụng mô hình này.

### Khi nào mô hình tham chiếu phù hợp?

- Muốn AS quyết định trạng thái token khi RS introspect, gồm vô hiệu hóa trước `exp`.
- Cần giới hạn metadata được công bố cho từng RS, thay vì để client tự đọc thông tin bên trong token.
- Có thể vận hành kho trạng thái, chỉ mục tra cứu và endpoint introspection ổn định.
- Chấp nhận hoặc quản lý được độ trễ xác minh, cache và chi phí lưu trữ theo lưu lượng phát hành.

Khi RS phải xác minh hoàn toàn offline trong thời gian dài, access token dạng JWT được xác minh cục bộ có thể thuận lợi hơn; đổi lại, **kiểm tra chữ ký JWT không tự cập nhật trạng thái thu hồi sớm**.

## 3. Lưu gì trong một bản ghi opaque access token?

Một bản ghi token tham chiếu thường phải đủ thông tin để AS quyết định `active` và để RS áp dụng chính sách truy cập. Ví dụ mô hình nội bộ:

```yaml
opaque_access_token_record:
  token_fingerprint: "hmac-sha256-of-token"
  issuer: "https://auth.example.com"
  tenant_id: "tenant-7"
  client_id: "storefront-web"
  subject_id: "user-123"
  scopes: ["orders:read", "orders:write"]
  audiences: ["https://api.example.com/orders"]
  issued_at: 1924988400
  expires_at: 1924992000
  not_before: 1924988400
  status: "active"
  revoked_at: null
  grant_id: "grant-238"
  metadata_version: 1
```

Đây là **schema minh họa**, không phải định dạng OAuth 2.0 bắt buộc. Trường `token_fingerprint` đại diện cho phương án lưu dấu vân tay một chiều để tìm record, thay vì ghi raw bearer token vào database.

| Nhóm dữ liệu | Ví dụ | Ý nghĩa |
|---|---|---|
| **Khóa tra cứu** | HMAC/fingerprint token | Tìm bản ghi tương ứng với chuỗi bearer token |
| **Định danh phát hành** | `issuer`, `client_id`, `tenant_id` | Chống dùng chéo issuer/tenant/client |
| **Chủ thể** | `subject_id` hoặc principal ứng dụng | Cấp ngữ cảnh để RS áp dụng chính sách |
| **Ủy quyền** | `scopes` và `audiences` | Giới hạn hành động và RS đích |
| **Vòng đời** | `issued_at`, `not_before`, `expires_at` | Đánh giá điều kiện thời gian |
| **Thu hồi** | `status`, `revoked_at` | Chấm dứt hiệu lực trước thời hạn |
| **Quan hệ grant/phiên** | `grant_id` | Hỗ trợ chính sách logout, revoke theo grant |
| **Phiên bản chính sách** | `metadata_version` nếu cần | Hỗ trợ di chuyển schema/quy tắc nội bộ |

**Không lưu thêm thông tin chỉ vì database có chỗ.** Nếu RS chỉ cần `sub`, `client_id`, `aud` và `scope`, việc sao chép email, địa chỉ hoặc các thuộc tính cá nhân vào từng token có thể tăng chi phí lưu và hậu quả rò dữ liệu. Giữ metadata tối thiểu, dùng ID tham chiếu hoặc truy vấn dịch vụ nghiệp vụ khi thật sự cần.

### Lưu raw token hay chỉ fingerprint?

Bearer token là **bí mật**: người có token đang hoạt động có thể thử dùng nó để gọi API. Vì vậy, nếu AS dùng token làm khóa tra cứu, có thể cân nhắc:

1. Sinh **32 byte ngẫu nhiên mật mã** bằng CSPRNG để token khó đoán; Base64url không padding của 32 byte có khoảng **43 ký tự** (chưa tính prefix tùy chọn).
2. Tính `fingerprint = HMAC-SHA-256(secret_key, token_bytes)` và lưu fingerprint làm khóa tra cứu.
3. Khi introspect, AS tính lại fingerprint của token được gửi tới và tìm record.
4. Bảo vệ **HMAC secret**, quyền database và log; việc xoay khóa HMAC cần kế hoạch tra cứu hai phiên bản hoặc chuyển đổi phù hợp.

HMAC không phải yêu cầu bắt buộc của RFC 7662; nó là một chiến lược vận hành để **hạn chế phải lưu token gốc**. Với token có entropy cao, hàm băm mật mã phù hợp cũng có thể được cân nhắc tùy threat model. Không dùng thuật toán băm nhanh hoặc chậm như một lý do để **giảm entropy token**; một token có thể dự đoán vẫn nguy hiểm.

## 4. Khả năng lưu trữ của chuỗi token và metadata khác nhau thế nào?

**Độ dài access token truyền qua HTTP** và **dung lượng bản ghi trong kho AS** là hai đại lượng độc lập.

Một token tham chiếu có thể chứa:

```text
opq_s4Xv2KQd8rM7B5nYf1A...
```

Nó có thể chỉ vài chục byte/ký tự. Metadata phía AS lại có thể gồm danh sách scopes, audiences, principal, grant, timestamp, trạng thái và thông tin phiên bản. Số trường metadata càng nhiều, record càng lớn, nhưng **không bắt buộc làm chuỗi access token dài hơn**.

Ngược lại, một JWT access token có thể chứa claim, header và chữ ký nên có thể dài hơn. Tuy vậy, **JWT không luôn dài hơn opaque** và opaque cũng không có kích thước cố định: một opaque token có payload nội bộ được mã hóa có thể dài đáng kể. Không kết luận từ dấu `.`, prefix, Base64url hay độ dài rằng token đã hợp lệ.

| Điều muốn tối ưu | Opaque reference token có thể giúp gì? | Điều phải đánh đổi |
|---|---|---|
| Giảm kích thước token trong header | Client/RS chỉ mang một handle thay vì toàn bộ metadata | Cần kho trạng thái và lookup hoặc xác minh trực tuyến |
| Giữ metadata riêng ở AS | Client không trực tiếp đọc metadata đáng tin cậy từ chuỗi | AS/introspection phải bảo vệ dữ liệu và quyền caller |
| Đổi trạng thái token sớm | AS cập nhật record, trả `active: false` ở lần kiểm tra mới | RS cache có thể giữ `active: true` đến khi hết TTL |
| Không phát tán phiên bản schema token tới client | Có thể đổi schema nội bộ nếu giữ hợp đồng introspection | Cần migration, tương thích schema nội bộ và ổn định AS–RS |
| Giảm chi phí cho RS | RS không cần tự quản lý khóa/giải mã token opaque | RS phụ thuộc AS/introspection hoặc cache đã xác minh |

**Token nhỏ giúp giảm byte trên dây, không có nghĩa giảm mọi chi phí hệ thống.** Một opaque token 43 ký tự vẫn có thể dẫn tới một lần database lookup và một round trip backend-to-backend khi cache miss.

## 5. Vòng đời dữ liệu từ phát hành đến xóa

Lưu trữ token là một **chu trình**, không phải thao tác `INSERT` duy nhất. Với reference token:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant D as Token store
    participant R as Resource Server
    C->>A: Xin access token qua grant phù hợp
    A->>A: Sinh handle CSPRNG và fingerprint
    A->>D: Lưu metadata, exp, status=active
    D-->>A: Commit thành công
    A-->>C: opaque access token
    C->>R: API request + Bearer token
    R->>A: Introspection khi cache miss
    A->>D: Tra cứu fingerprint, đánh giá trạng thái
    D-->>A: Record hoặc không tồn tại
    A-->>R: active và metadata được phép
    opt Token bị thu hồi
        A->>D: Đổi trạng thái revoked/không còn hoạt động
    end
    opt Hết thời hạn lưu
        D->>D: TTL cleanup/retention policy
    end
```

Các điểm cần thiết kế kỹ:

**Phát hành sau commit.** Nếu AS trả access token cho client **trước khi lưu record thành công**, RS có thể nhận token không tra cứu được. Nên chỉ trả token sau khi thao tác ghi cần thiết đã có độ bền phù hợp. Khi phát hành đồng thời nhiều token, cần unique constraint hoặc cơ chế xử lý trùng fingerprint, dù xác suất trùng của token entropy cao rất nhỏ.

**Tra cứu khi introspection.** AS phải xác thực/ủy quyền bên hỏi và phân biệt rõ **token không tồn tại** với **database không khả dụng**. Trường hợp không tìm thấy record khi kho hoạt động bình thường có thể dẫn đến `active: false`; timeout kết nối database là lỗi phụ thuộc, **không được coi là bằng chứng token bị thu hồi**.

**Thu hồi.** Một lệnh thu hồi có thể đổi trạng thái record, vô hiệu hóa grant liên quan hoặc xóa khả năng tra cứu. Nếu cần điều tra, giữ metadata audit theo chính sách lưu giữ riêng; dữ liệu audit không nên là bearer token gốc.

**Hết hạn và dọn dẹp.** Sau `exp`, record có thể được dọn bởi TTL index, job định kỳ hoặc cơ chế expiration của kho key–value. Việc record chưa được xóa về mặt vật lý **không làm token còn hợp lệ**: AS vẫn phải kiểm tra thời hạn trên đường introspection.

## 6. Chọn hệ lưu trữ nào cho token?

Mô hình lưu trữ cần phù hợp yêu cầu về số token sống, tốc độ phát hành, throughput introspection, thời hạn và bảo đảm thu hồi.

| Phương án | Ưu điểm | Hạn chế hoặc điều kiện |
|---|---|---|
| **Cơ sở dữ liệu quan hệ** (SQL) | Transaction, unique constraint, truy vấn metadata/grant, audit có cấu trúc | Cần chỉ mục, partition/cleanup, sizing cho lookup và ghi |
| **Key–value store bền vững** | Tra cứu `fingerprint -> record` nhanh, TTL thuận tiện | Phải xác định durability, replication, eviction, consistency và backup |
| **Redis/in-memory cache làm lớp tăng tốc** | Giảm độ trễ tra cứu, hỗ trợ TTL và giảm tải kho gốc | Eviction/mất dữ liệu cache không được tự suy ra token hợp lệ; cần fallback và chính sách chịu lỗi |
| **Kho phân tán theo shard/tenant** | Phục vụ số lượng token rất lớn, tách tải và miền dữ liệu | Đồng bộ, chuyển shard, consistency thu hồi, lỗi từng vùng |
| **Token opaque tự chứa do AS kiểm tra** | Có thể giảm số bản ghi token cần lưu | Muốn thu hồi sớm có thể phải lưu blacklist, trạng thái phiên/grant hoặc tra cứu bổ sung |

Không có lựa chọn bắt buộc từ tiêu chuẩn OAuth. Ví dụ, Redis có thể là **kho trạng thái chính** nếu cấu hình đủ durability và chính sách bảo mật theo mục tiêu hệ thống; cũng có thể chỉ là cache trước database. Cần xác định rõ **nguồn trạng thái có thẩm quyền** để tránh tình trạng mỗi node AS tự trả câu trả lời không nhất quán.

### Chỉ mục và khóa tra cứu

Đường truy vấn nóng của introspection thường là:

```text
input: bearer_token
fingerprint = HMAC_SHA256(lookup_key, bearer_token)
record = token_store.find_by_unique_fingerprint(fingerprint)
if store unavailable: return dependency_error
if record absent: return active_false
evaluate expiration, revocation, issuer, caller policy
```

Ở kho quan hệ, fingerprint nên được **đánh chỉ mục duy nhất**; có thể có chỉ mục phục vụ `expires_at` để dọn dẹp và `grant_id`/`client_id` nếu cần thu hồi hàng loạt. Mỗi chỉ mục đều làm tăng dung lượng và chi phí ghi; chỉ lập chỉ mục cho đường truy vấn thực tế.

Với token được cấp cho nhiều tenant, có thể thêm tenant/issuer vào khóa tra cứu và shard key. Đừng lấy tenant/issuer tùy ý từ client để chọn một miền tin cậy mà chưa xác minh; routing phải dựa trên cấu hình và ngữ cảnh đáng tin cậy.

### Transaction và thu hồi hàng loạt

Nếu quản trị viên thu hồi mọi token thuộc một `grant_id`, chỉ xóa từng token theo vòng lặp có thể tạo **trạng thái trung gian**. Một phương án là lưu trạng thái grant chung để mỗi introspection kiểm tra cả token lẫn grant; phương án khác là cập nhật nhiều record có bảo đảm transaction hoặc consistency được thiết kế rõ. Mỗi cách tạo chi phí lookup, đồng bộ và cache khác nhau.

Các khóa dùng để mã hóa hoặc HMAC trạng thái cũng có **vòng đời riêng**. Xoay khóa mà không lập kế hoạch có thể làm AS không còn tìm/giải mã được record của token đang sống.

## 7. Ước lượng dung lượng lưu trữ: bắt đầu từ token còn sống

Để sizing, cần phân biệt **số token đồng thời còn hiệu lực** và **số bản ghi tồn tại vật lý**.

Trong điều kiện cấp token với tốc độ tương đối ổn định và tuổi thọ trung bình `L` giây:

```text
N_active ≈ issuance_rate_per_second × average_valid_lifetime_seconds

logical_bytes ≈ N_active × average_record_bytes
physical_bytes ≈ logical_bytes
                 + index_overhead + storage_engine_overhead
                 + replication + retained_expired_or_revoked_records
```

Đây là ước lượng sơ bộ dựa trên quy mô, không phải định luật áp dụng cho mọi traffic. Các phiên bản token mới, nhiều token/phiên, đỉnh cấp token, token bị thu hồi sớm, thời gian dọn rác và phân phối lifetime thực tế đều ảnh hưởng kết quả.

### Ví dụ định lượng

Giả sử hệ thống phát hành trung bình **120 access token/giây**, thời hạn trung bình **15 phút = 900 giây**; mỗi record chiếm khoảng **1 KiB theo giả định lập kế hoạch** (gồm dữ liệu record và một phần overhead, nhưng chưa tính tất cả chỉ mục/nhân bản):

| Đại lượng | Phép tính | Kết quả ước lượng |
|---|---|---|
| Token đồng thời còn sống | `120 × 900` | **108.000 token** |
| Dung lượng logic ở mức 1 KiB/token | `108.000 × 1 KiB` | **~105,5 MiB** |
| Ba bản sao dữ liệu tương đương | `105,5 MiB × 3` | **~316,5 MiB** trước overhead bổ sung |
| Token được cấp trong một ngày | `120 × 86.400` | **10.368.000 lượt cấp** |
| Nếu giữ mọi record trong 7 ngày | `10.368.000 × 7` | **72.576.000 record**, lớn hơn nhiều so với số active |

Con số 1 KiB/token **chỉ để minh họa**; kích thước thực tùy schema, encoding, chỉ mục, lưu trữ HMAC, engine, phân vùng và metadata. Ví dụ cho thấy nếu cần giữ audit lâu dài, nên **tách record dùng để xác minh** với dữ liệu audit đã tối thiểu hóa, thay vì giữ toàn bộ trạng thái nóng nhiều ngày sau `exp`.

### Cần đo những gì trước khi chọn dung lượng?

- Token được cấp mới theo giây/phút và đỉnh tăng đột biến khi user đăng nhập hàng loạt.
- Phân phối lifetime thực tế, không chỉ giá trị `expires_in` mặc định.
- Số token sống đồng thời theo `client_id`, tenant, loại grant và audience.
- Kích thước record thực tế và tổng dung lượng index, replication, backup.
- Tỷ lệ bản ghi hết hạn/thu hồi đang chờ cleanup, thời gian trễ job TTL.
- Tải đọc do introspection, tải ghi do issuance/rotation/revocation.
- Lượng kết nối, latency p95/p99 và chi phí vận hành khi một shard hoặc vùng lỗi.

**Không giới hạn thiết kế ở byte/token.** Trong nhiều hệ thống, chi phí nổi bật là số lượt truy vấn, hot key, hiệu năng đọc/ghi và giới hạn phụ thuộc AS, không phải chỉ dung lượng ổ đĩa.

## 8. TTL, expiration và chính sách xóa dữ liệu

Vòng đời token có thể được nhìn ở ba mốc thời gian:

1. **Thời gian token được dùng (`exp`):** AS phải coi token hết hạn sau mốc này, dù record còn trong database.
2. **Thời gian bản ghi tồn tại trong kho xác minh:** có thể xóa ngay sau `exp` hoặc giữ thêm ngắn hạn cho xử lý vận hành theo chính sách.
3. **Thời gian giữ audit:** có thể dài hơn để phục vụ điều tra/tuân thủ; audit nên tránh chứa raw bearer token hoặc dữ liệu không cần thiết.

Không được suy luận “database còn record nên token còn `active`”. Introspection phải **đánh giá `exp` và trạng thái thu hồi trên đường đọc**. TTL cleanup bất đồng bộ chỉ là công cụ thu hồi dung lượng.

### Minh họa sự khác nhau giữa `exp` và TTL của kho

```text
12:00:00  AS phát token; exp=12:10:00
12:09:50  Token còn hạn theo AS
12:10:00  Token đã hết hạn => introspection active: false
12:10:20  Job TTL mới xóa record vật lý
```

Từ 12:10:00 đến 12:10:20, record có thể còn trên đĩa nhưng token đã không còn được dùng. Tương tự, nếu token bị thu hồi lúc 12:03:00, record có thể còn để audit nhưng introspection phải trả `active: false` khi cập nhật thu hồi đã có hiệu lực.

### Thiết kế cleanup không gây tải đỉnh

Một đợt phát hành token số lượng lớn có thể khiến rất nhiều record hết hạn cùng một lúc. Nếu sử dụng job quét và xóa hàng loạt, cần tính khóa giao dịch, I/O, replication lag và ảnh hưởng tới đường introspection. Có thể dùng TTL index/expiration engine, partition theo thời gian, batch có giới hạn hoặc cơ chế dọn rác phân tán theo nhu cầu thực tế.

Khi dùng cache tại RS, **TTL cache introspection** là đại lượng khác với **TTL record tại AS**. Cần thiết kế cả hai.

## 9. Cache introspection tại Resource Server

Khi RS gửi opaque token tới introspection endpoint, AS có thể trả:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

**`active` là trường cốt lõi** trong RFC 7662; các metadata khác là tùy chọn theo AS và chính sách công bố. RS cần ràng buộc audience, scope, issuer/tenant và các điều kiện thời gian đủ tin cậy cho API của mình; khi thiếu thông tin bắt buộc, không tự cấp quyền.

RS có thể cache kết quả để giảm round trip tới AS. Nhưng một kết quả `active: true` có thể đã **lỗi thời** ngay sau khi token bị thu hồi.

### Ví dụ cửa sổ phát hiện thu hồi

```text
09:00:00  RS gọi introspection -> active: true; cache TTL 60 giây
09:00:12  AS đánh dấu token revoked
09:00:30  RS nhận request -> cache còn hạn, có thể vẫn cho phép
09:01:00  Cache hết hạn
09:01:01  RS gọi lại AS -> active: false
```

Trong ví dụ, cửa sổ RS có thể chấp nhận token đã thu hồi kéo dài khoảng **48 giây**, nếu không có cơ chế xóa cache chủ động và không có điều kiện khác chặn token. Nếu AS có replication lag, cần tính thêm độ trễ cập nhật tại nơi introspection đọc trạng thái.

### Các quy tắc cache cần xác định

| Câu hỏi | Nguyên tắc |
|---|---|
| Cache trong bao lâu? | `TTL ≤ min(TTL_policy, thời gian còn lại đến exp)` khi `exp` đáng tin cậy; không vượt hạn token |
| Thiếu `exp` thì sao? | TTL ngắn theo hợp đồng hoặc không cache, không giả định token vô hạn |
| Key cache nên là gì? | Fingerprint token kết hợp AS/issuer, tenant, RS và ngữ cảnh kiểm tra liên quan |
| Cache `active: false` được không? | Có thể rất ngắn theo chính sách; không cache lỗi mạng/`5xx` thành negative |
| AS bị lỗi thì sao? | Cache **còn hạn** có thể được dùng theo chính sách; cache miss/hết hạn cần fail closed |
| Cache có chứa metadata nhạy cảm? | Bảo vệ bộ nhớ, quyền truy cập, mã hóa khi phù hợp, hạn chế log |
| Thu hồi cần gần tức thời? | TTL ngắn, kiểm tra lại ở hành động nhạy cảm hoặc invalidation đáng tin cậy |
| Quyền trên bản ghi có đổi? | RS vẫn phải kiểm tra quyền nghiệp vụ theo từng request, độc lập cache token |

Với cache phân tán dùng chung cho nhiều RS, cần đặc biệt chú ý **ngữ cảnh introspection**: AS có thể công bố khác nhau cho các caller. Không được lấy phản hồi chứa metadata cho một RS rồi mặc định dùng để cấp quyền ở RS khác.

**HTTP caching và cache ứng dụng** cũng cần thống nhất. Nếu AS áp dụng `Cache-Control: no-store`, không được tùy tiện bỏ qua chỉ thị HTTP đó để tăng hiệu năng; cache cần tuân thủ giao thức và hợp đồng bảo mật của hệ thống.

## 10. Lưu access token tại client như thế nào?

Khả năng lưu trữ của opaque token không dừng ở AS. **Client vẫn phải giữ access token trong khoảng thời gian sử dụng**, và bearer token khó đọc vẫn có thể bị đánh cắp hoặc phát lại.

| Kiểu client | Lựa chọn lưu trữ phù hợp | Rủi ro cần giải quyết |
|---|---|---|
| **Web backend/confidential client** | Lưu token ở backend/secret store hoặc kho phiên được bảo vệ, browser dùng session cookie | Bảo vệ session cookie, CSRF, XSS, truy cập trái phép kho token |
| **Backend for Frontend (BFF)** | BFF giữ token phía server; browser giữ cookie phiên HttpOnly/Secure/SameSite theo chính sách | Session hijacking, CSRF, vận hành kho phiên, logout |
| **SPA thuần** | Có thể giữ access token trong bộ nhớ ứng dụng; cần xem xét luồng refresh/sự cố reload | XSS có thể đọc hoặc sử dụng token; `localStorage` không chống được script độc hại |
| **Ứng dụng native** | Dùng secure storage do OS hỗ trợ khi cần lưu qua phiên (Keychain/Keystore hoặc tương đương) | Thiết bị bị xâm nhập, backup, khóa màn hình, callback |
| **Service-to-service** | Token trong bộ nhớ hoặc credential manager, access có giới hạn | Tránh đưa token vào config, CI log, monitoring hoặc image |

Không có **chỗ lưu nào tuyệt đối an toàn** trước việc client hoặc hệ điều hành đã bị chiếm quyền. Chọn nơi lưu theo môi trường và threat model; giảm thời hạn access token, giới hạn quyền, tránh token không cần tồn tại lâu hơn phiên làm việc.

### Vì sao không đặt token trong URL hoặc log?

Ví dụ cần tránh:

```http
GET /orders?access_token=opq_AAA...
```

Query string có thể bị lưu trong browser history, proxy, server logs, analytics, referrer hoặc công cụ giám sát. Với bearer token, người lấy được chuỗi có thể thử gọi API trong thời gian còn hiệu lực.

Ưu tiên dùng header:

```http
GET /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_AAA...
```

**Không log toàn bộ header `Authorization`**. Che hoặc loại bỏ các trường token trong access logs, exception, traces và request debugging.

### Access token và refresh token không nên có cùng chính sách lưu

Refresh token thường có tuổi thọ dài hơn, được sử dụng tại **token endpoint** để lấy access token mới và không nên gửi cho RS. Việc bảo vệ refresh token, rotation/sender-constraining nếu phù hợp, hạn chế sử dụng theo client và chính sách thu hồi cần được thiết kế riêng. Opaque access token ngắn không tự làm refresh token lưu không an toàn trở nên ít rủi ro.

## 11. Khả năng chịu lỗi của kho trạng thái

Một thiết kế reference token phụ thuộc vào **độ tin cậy của đường lưu và tra cứu**. Nếu kho token bị lỗi, AS có thể không thể introspect; RS phải xử lý đúng sự khác nhau giữa **không tìm thấy token** và **không truy cập được kho dữ liệu**.

```mermaid
flowchart TD
    A["RS gửi token cần kiểm tra"] --> B{"Cache introspection còn hạn?"}
    B -- Có --> C["Dùng metadata đã xác minh"]
    B -- Không --> D["Gọi AS introspection"]
    D --> E{"AS tra cứu được token store?"}
    E -- Không --> F["Lỗi phụ thuộc, không có trạng thái token mới"]
    E -- Có --> G{"Record hoạt động?"}
    G -- Không --> H["active: false -> từ chối token"]
    G -- Có --> I["active: true + metadata được phép"]
    I --> C
    F --> J["RS fail closed nếu không có cache còn hạn"]
    C --> K["Kiểm tra audience, scope, quyền nghiệp vụ"]
```

**Đừng trả `active: false` vì database timeout.** Nó có thể khiến hệ thống ghi nhận sai rằng người dùng/token không hợp lệ, trong khi thực tế AS mất một phụ thuộc. Ngược lại, **không trả `active: true` vì muốn API luôn sẵn sàng** khi không còn dữ liệu xác minh còn hiệu lực.

Các biện pháp vận hành nên cân nhắc:

- **Replication và backup:** bảo vệ kho trạng thái trước sự cố phần cứng; kiểm thử phục hồi.
- **Read consistency:** đảm bảo một token đã thu hồi không tiếp tục được trả `active: true` lâu hơn SLO vì read replica bị trễ.
- **Giới hạn timeout/retry:** dùng timeout, backoff, circuit breaker và giới hạn đồng thời để không khuếch đại lỗi.
- **Cache có kiểm soát:** giảm phụ thuộc kho gốc, nhưng phải giới hạn TTL để không phá yêu cầu thu hồi.
- **Phân vùng và kiểm soát tenant:** tránh một khách hàng gây tải kéo sập toàn bộ nền tảng, ngăn truy cập chéo tenant.
- **Cảnh báo dữ liệu:** theo dõi tỷ lệ lookup lỗi, replication lag, cleanup lag, số token sống và dung lượng index.
- **Diễn tập sự cố:** mất kho token, Redis eviction, full disk, failover, token vừa được cấp nhưng chưa xuất hiện ở replica, thu hồi giữa hai vùng.

### Rủi ro mất dữ liệu khi dùng cache làm nguồn chính

Nếu kho token có tính chất **eviction** như một cache có giới hạn RAM, eviction không kiểm soát có thể làm access token còn hạn **biến mất**. Đây là sự cố tính sẵn sàng; không được khôi phục bằng cách **cho phép token không tìm thấy**. Cần chọn durability/eviction policy phù hợp, dùng kho bền vững phía sau hoặc chấp nhận và mô tả rõ điều kiện hệ thống từ chối token khi mất trạng thái.

### Phục hồi và migration

Khi chuyển schema hoặc khóa HMAC, phải bảo đảm token đang sống vẫn tra cứu được trong giai đoạn chuyển tiếp. Có thể dùng phiên bản hóa fingerprint và dual lookup trong một cửa sổ kiểm soát, sau đó loại khóa cũ khi token cũ đã hết hạn. Migration thất bại không chỉ gây mất dữ liệu mà có thể làm người dùng phải đăng nhập lại, nên cần thử nghiệm backup/restore và canary.

## 12. So sánh khả năng lưu trữ của opaque token và JWT

| Tiêu chí | Opaque access token dạng tham chiếu | JWT access token xác minh cục bộ |
|---|---|---|
| Chuỗi token chứa metadata RS đọc được? | Không đáng tin cậy đối với RS; metadata nằm ở AS | Claim có cấu trúc và đọc được, phải xác minh chữ ký và claim trước khi tin |
| Cần lưu record cho **từng access token**? | **Thường có** nếu dùng handle tra cứu | **Không bắt buộc** nếu chỉ xác minh chữ ký và thời hạn |
| Thu hồi sớm | AS có thể cập nhật record; RS thấy khi xác minh mới | Cần giải pháp bổ sung nếu không muốn chờ `exp` |
| Lookup khi xử lý request | Thường có introspection/cache và đọc kho trạng thái khi miss | Có thể xác minh offline nếu có khóa và chính sách hợp lệ |
| Chỉ mục/TTL record tại AS | Quan trọng với hệ thống stateful | Không bắt buộc cho access token stateless, nhưng audit/refresh/revocation có thể vẫn cần trạng thái |
| Dữ liệu đọc được bởi bên cầm token | Thường ít thông tin đọc được trực tiếp từ handle | Payload JWT ký thông thường có thể đọc được; ký không phải mã hóa |
| Chi phí vận hành chủ đạo | Kho trạng thái, introspection, cache, đồng bộ thu hồi | Phân phối/xoay khóa, thuật toán ký, kiểm tra claim, quản lý thu hồi nếu yêu cầu |
| Phân quyền theo tài nguyên | Vẫn phải được RS kiểm tra | Vẫn phải được RS kiểm tra |

Không nên khẳng định “JWT không cần lưu trữ” trong mọi trường hợp: AS vẫn có thể lưu refresh token, grant, phiên và thông tin audit; hệ thống yêu cầu thu hồi sớm cũng có thể phải lưu trạng thái riêng. Cũng không nên khẳng định “opaque luôn dùng database”: một opaque token tự chứa do AS kiểm tra có tradeoff khác.

## 13. Tình huống thiết kế: nền tảng SaaS nhiều tenant

Giả sử một nền tảng quản lý tài liệu có:

- 6 Resource Server sử dụng opaque bearer access token.
- AS phát hành 120 access token/giây khi tải ổn định; token sống 15 phút.
- Có thể thu hồi token khi quản trị viên khóa phiên.
- RS introspect qua AS, một số RS dùng cache `active: true` trong tối đa 20 giây.
- Cần tách dữ liệu token của từng tenant và giới hạn metadata công bố cho RS.

Một phương án thiết kế:

**Kho token chính:** token handle entropy cao; lưu fingerprint HMAC làm khóa tra cứu và metadata tối thiểu như `client_id`, `sub`, `tenant_id`, `scope`, `aud`, `exp`, `status` và `grant_id`. Có unique index theo fingerprint và chỉ mục phục vụ thu hồi/cleanup khi cần.

**AS introspection:** xác thực RS, truy vấn record, kiểm tra còn hạn/chưa thu hồi và lọc response theo quyền. Khi database không khả dụng, báo lỗi phụ thuộc thay vì trả một trạng thái token không có bằng chứng.

**RS cache:** dùng khóa phân biệt AS/tenant/RS, TTL ≤ 20 giây và không vượt `exp`. Nếu mục tiêu thu hồi cứng là 10 giây, TTL 20 giây chưa đủ nếu không có invalidation/kiểm tra lại được chứng minh.

**Client:** browser không giữ refresh token trong JavaScript nếu kiến trúc BFF có thể giữ token phía server; access token không được ghi vào log hoặc URL.

**Dung lượng:** với tốc độ 120 token/giây và lifetime 900 giây, dự kiến khoảng 108.000 access token còn sống đồng thời trong điều kiện ổn định. Storage thực tế phải cộng record/index/replication, token khác loại, cleanup backlog và audit.

### Một ước lượng tải introspection

Nếu API có **25.000 request/giây** cần token và cache hit đạt **90%** trong thực nghiệm, số request cache miss lý tưởng ở mức:

```text
introspection_rps ≈ 25.000 × (1 - 0,90) = 2.500 request/giây
```

Đây chỉ là công thức sơ bộ: một request API có thể tạo nhiều xác minh, cache stampede hoặc retry khi lỗi làm tải thực tế tăng. Khi không có cache, tải có thể gần số request API. Cần đo đỉnh tải, p95/p99 latency và thông lượng database để xác định AS và kho token có đáp ứng không.

## 14. Những sai lầm thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Opaque nghĩa là phải lưu toàn bộ raw token vào database.” | Có thể lưu fingerprint an toàn làm khóa; cũng có thiết kế opaque không lưu từng token |
| “Token ngắn nên tổng lưu trữ nhỏ.” | Metadata, index, replication và retention có thể chiếm nhiều hơn token handle |
| “Hết hạn thì record sẽ biến mất đúng giây `exp`.” | Xóa vật lý có thể trễ; AS vẫn phải từ chối token đã hết hạn |
| “Database bị lỗi thì coi token không tồn tại và tiếp tục xử lý.” | Phải phân biệt lỗi kho với token không tồn tại; không cấp quyền khi thiếu bằng chứng |
| “Redis/cache có bản ghi token thì AS có thể bỏ mọi kiểm tra.” | AS vẫn đánh giá trạng thái, thời hạn, ngữ cảnh và quyền introspection |
| “Thu hồi token ở AS thì mọi RS biết ngay.” | Cache và đồng bộ nhiều vùng có thể trì hoãn phát hiện |
| “Opaque không đọc được nên lưu ở localStorage chắc chắn an toàn.” | Script độc hại vẫn có thể lấy hoặc dùng bearer token; cần bảo vệ nơi lưu |
| “Cache introspection được dùng cho mọi audience/tenant.” | Metadata và quyền introspection có thể khác theo caller; phải tách ngữ cảnh |
| “JWT luôn không lưu trạng thái.” | Refresh token, grant, revoke/denylist và audit vẫn có thể cần lưu |
| “Chỉ `active: true` là được cấp quyền.” | RS còn phải kiểm tra issuer, audience, scope, thời gian và quyền trên tài nguyên |

## 15. Checklist thiết kế khả năng lưu trữ opaque token

- [ ] Xác định rõ opaque token là **reference handle**, tự chứa bên trong AS hay mô hình lai.
- [ ] Access token được sinh bằng CSPRNG với entropy đủ cao; không thể đoán bằng ID tăng dần.
- [ ] Hạn chế lưu raw bearer token; cân nhắc HMAC/fingerprint và bảo vệ khóa tra cứu.
- [ ] Bản ghi token có metadata tối thiểu cần thiết cho AS và RS, gồm ràng buộc scope/audience/thời gian.
- [ ] Có nguồn trạng thái token có thẩm quyền, durability và consistency phù hợp.
- [ ] Phát hành token sau khi lưu dữ liệu cần thiết thành công; tránh cấp token không thể introspect.
- [ ] Có chỉ mục lookup hiệu quả, cơ chế xử lý trùng, TTL cleanup và retention/audit tách biệt.
- [ ] Đã sizing số token sống, byte/record, index, replication, cleanup backlog và tải introspection.
- [ ] Introspection xác thực/ủy quyền bên hỏi, trả `active` đúng kiểu, phân biệt not-found và storage failure.
- [ ] Cache RS có TTL giới hạn, tách issuer/tenant/audience/caller; không cache lỗi mạng thành `active: false`.
- [ ] Độ trễ thu hồi xét cả AS replication, RS cache và invalidation đã được đo.
- [ ] Client lưu access/refresh token theo loại ứng dụng, chống lộ qua XSS, URL, log hoặc thiết bị.
- [ ] Có timeout, retry có giới hạn, circuit breaker, kế hoạch failover/restore và migration schema/HMAC key.
- [ ] Resource Server vẫn kiểm tra scope, audience, tenant và quyền truy cập từng tài nguyên, bất kể cơ chế lưu token.

## 16. Tự kiểm tra qua tình huống

**Câu 1.** Một RS nhận opaque token với chuỗi 43 ký tự. Có thể suy ra AS chỉ lưu 43 byte cho token không?

**Đáp án:** Không. 43 ký tự mô tả kích thước handle được truyền, còn AS có thể lưu metadata, trạng thái, chỉ mục và bản sao của record; cũng có thể dùng mô hình opaque khác không lưu từng token.

**Câu 2.** Kho token chính bị timeout khi AS đang introspect. AS có được trả `{"active": false}` như thể token không tồn tại không?

**Đáp án:** Không nên đánh đồng lỗi kho với trạng thái token. AS cần thể hiện lỗi dịch vụ; RS không cấp quyền nếu không có cache/kiểm tra còn hạn và xử lý như lỗi phụ thuộc.

**Câu 3.** Token hết hạn lúc 11:00, job xóa record chạy lúc 11:05. Trong khoảng 5 phút đó token còn dùng được không?

**Đáp án:** Không. AS phải đánh giá `exp` và coi token không hoạt động từ lúc hết hạn, bất kể record vật lý còn.

**Câu 4.** RS cache `active: true` trong 60 giây; AS thu hồi token sau 10 giây. Mốc thu hồi có hiệu lực ngay tại RS không?

**Đáp án:** Không được bảo đảm. RS có thể dùng metadata cache còn hạn cho tới khi hết TTL hoặc nhận invalidation đáng tin cậy. Cần đo giới hạn phát hiện thu hồi và điều chỉnh chính sách.

**Câu 5.** Client dùng opaque bearer token và lưu token trong `localStorage`. Token không thể giải mã thành claims. Như vậy có tránh được đánh cắp bởi XSS không?

**Đáp án:** Không. JavaScript độc hại có thể đọc hoặc dùng token lưu trong trình duyệt; tính opaque không chống lại việc lộ bearer credential.

**Câu 6.** Một nền tảng muốn giảm lượng bản ghi token nhưng vẫn cần thu hồi trước thời hạn. Có thể dùng opaque tự chứa không?

**Đáp án:** Có thể, nhưng phải thiết kế trạng thái thu hồi/phiên/grant hoặc cơ chế kiểm tra tương đương, làm giảm lợi ích không lưu trạng thái hoàn toàn. Cần so sánh kiến trúc end-to-end theo chi phí và yêu cầu thu hồi.

## Ghi nhớ

**Khả năng lưu trữ của opaque access token là vấn đề kiến trúc toàn hệ thống.** Trong mô hình reference token, chuỗi token có thể ngắn vì AS giữ metadata và trạng thái có thể tra cứu; điều này hỗ trợ phân quyền và thu hồi nhưng phát sinh chi phí record, chỉ mục, consistency, introspection và cache. **Opaque không bắt buộc đồng nghĩa stateful per-token**, và **JWT không bắt buộc đồng nghĩa không có lưu trữ**. Thiết kế tốt phải kết hợp token entropy cao, metadata tối thiểu, nguồn trạng thái tin cậy, TTL/cleanup đúng, cache giới hạn độ trễ thu hồi, nơi lưu client an toàn và xử lý lỗi AS theo nguyên tắc không cấp quyền khi chưa đủ bằng chứng.

**Tài liệu tham khảo:** [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068).
