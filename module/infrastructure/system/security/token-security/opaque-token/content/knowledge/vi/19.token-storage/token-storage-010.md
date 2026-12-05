# Sao lưu token store trong hệ thống OAuth 2.0 opaque access token

> **Chương:** Token storage  
> **Bài học:** Sao lưu token store  
> **Phạm vi:** OAuth 2.0 opaque access token, Authorization Server (AS), Resource Server (RS), introspection theo RFC 7662, revocation theo RFC 7009, hệ thống lưu token/grant/refresh family và vận hành khôi phục sau sự cố.  
> **Mục tiêu:** Hiểu dữ liệu nào phải sao lưu, bảo vệ bản sao, giữ tính nhất quán của token và grant, xác định RPO/RTO, sử dụng snapshot/PITR và đặc biệt **không vô tình làm token đã bị thu hồi trở lại hợp lệ sau khi restore**.

## 1. Sao lưu token store không chỉ là sao chép database

Một **opaque access token** có thể chỉ là một chuỗi bí mật ngẫu nhiên như:

```text
access_token = "jG9r...k3Qp"  // Giá trị giả định, không phải token thật
```

AS giữ trạng thái liên kết với token: issuer, client, scope, audience, thời điểm cấp/hết hạn, grant, revocation, sender binding và những chính sách khác. Khi RS cần xác minh token, nó thường gọi **OAuth 2.0 Token Introspection** để nhận `active` cùng metadata thích hợp.

Nếu kho dữ liệu token bị mất, hệ thống có thể:

- Không xác minh được những token vốn còn hiệu lực.
- Không cấp hoặc làm mới token đúng cách.
- Đánh mất thông tin **token nào đã bị thu hồi**.
- Đánh mất trạng thái **refresh token rotation** và các dấu hiệu token cũ đã được sử dụng.
- Mất liên kết session–grant–token, khiến logout và khóa tài khoản không đồng nhất.
- Làm các RS quan sát trạng thái khác nhau do cache/replica.
- Mất audit cần thiết để điều tra sự cố bảo mật.

**Backup** là một bản sao dữ liệu và metadata có thể dùng để khôi phục theo một mục tiêu đã xác định. **Restore** là quá trình xây dựng lại trạng thái có thể sử dụng từ backup và những bản ghi thay đổi bổ sung nếu có. Hai việc không giống nhau: một file backup tồn tại **không chứng minh** hệ thống khôi phục an toàn.

Đặc điểm khác biệt của token store so với dữ liệu nghiệp vụ thông thường là: **khôi phục trạng thái cũ có thể thay đổi lại quyết định xác thực và phân quyền**. Một token đã revoked lúc 10:05 không được trở lại active chỉ vì database được phục hồi từ snapshot lúc 10:00.

## 2. Phân biệt ba nơi lưu trước khi lập kế hoạch backup

Trong kiến trúc OAuth có thể có ba loại kho mang tên gần giống nhau:

| Nơi lưu | Dữ liệu thường giữ | Có cần backup không? | Mối nguy nổi bật |
| --- | --- | --- | --- |
| **AS token/grant store** | Opaque token lookup, grant, refresh token family, revocation, client/session liên kết | Có, nếu là nguồn sự thật bền vững | Restore cũ làm mất revocation hoặc khôi phục quyền đã hủy |
| **Backend/BFF token store** | Access/refresh token có thể giải mã, liên kết phiên người dùng | Tùy yêu cầu duy trì phiên; thường cần khi phiên phải sống qua sự cố | Backup chứa ciphertext có thể giải mã thành bearer credential |
| **RS introspection cache** | Kết quả `active`, `aud`, `scope`, `exp` đã xác minh | Thường **không** nên backup làm nguồn sự thật | Cache cũ sau restore có thể cho dùng token đã revoked |

Một OAuth client backend dùng `client_credentials` có thể chỉ giữ access token ngắn hạn trong memory và xin token mới khi cần; **không nhất thiết phải backup access token**. Một BFF muốn bảo toàn phiên đăng nhập dài hạn có thể cần backup encrypted refresh token và session metadata, nhưng phải bảo vệ khóa và vòng đời token.

RS nên xem cache introspection là **dữ liệu tái tạo được**. Khi restart hoặc sau restore, giải pháp an toàn mặc định là **xóa cache, introspect lại** thay vì tải snapshot cũ chứa `active: true` rồi coi như có quyền.

Bài này tập trung nhất vào **AS token store** vì nó quyết định hiệu lực của opaque reference token, đồng thời trình bày các khác biệt quan trọng cho BFF và RS.

## 3. Cần sao lưu những thực thể nào?

Một token store thực tế có thể phân dữ liệu thành nhiều bảng hoặc service:

| Thực thể | Ví dụ trường | Vì sao liên quan restore? |
| --- | --- | --- |
| **Opaque access token record** | lookup key, client, grant, audience, scope, `exp`, `nbf`, `revoked_at` | Quyết định token hiện tại có active không |
| **Authorization grant** | subject, client, consent, grant status, version | Một grant bị revoked có thể vô hiệu nhiều token |
| **Refresh token family** | family ID, parent ID, current token version, consumed/reused, revoked | Ngăn replay token đã rotate |
| **Client registration/policy** | client status, allowed grants/resources, credential metadata | Client bị khóa không nên được cấp token nữa |
| **Subject/session dependency** | account disabled, session/logout state, auth version | Có thể là điều kiện để token active hoặc được làm mới |
| **Revocation events/ledger** | target, sequence, commit time, policy epoch | Cần chống rollback và phục hồi thu hồi đã được công nhận |
| **Audit/outbox** | request correlation, action, event version, delivery state | Hỗ trợ điều tra và phát lại invalidation |
| **Key metadata** | lookup key ID, encryption key ID, algorithm/version | Đọc/tra token sau đổi khóa đúng cách |

Không phải hệ thống nào cũng lưu tất cả thực thể trong cùng một database. Có thể có **DB token**, **DB grant**, **identity store**, **secret manager**, **message broker/outbox** và **KMS** riêng. Kế hoạch sao lưu phải xem đây là **một tập trạng thái logic** và làm rõ mốc nhất quán giữa các hệ thống.

Ví dụ token record có `revoked_at = null`, nhưng grant liên quan đã bị thu hồi. Nếu restore token và grant ở **hai thời điểm khác nhau**, AS có thể quyết định sai.

## 4. Source of truth, cache và dữ liệu tái tạo

Một câu hỏi cần trả lời trước khi chọn công cụ backup:

> **Nếu dữ liệu này biến mất, thành phần nào có quyền tạo lại trạng thái đúng và mới nhất?**

Phân loại:

- **Nguồn sự thật (source of truth):** trạng thái đã commit mà các yêu cầu cấp quyền/thu hồi phải dựa vào; cần backup hoặc cơ chế durability tương đương.
- **Dữ liệu có thể tái tạo:** cache introspection, cache tra cứu metadata hoặc index sinh từ dữ liệu gốc; thường có thể xóa rồi xây lại.
- **Dữ liệu lịch sử/audit:** không phải lúc nào quyết định `active` cũng đọc trực tiếp, nhưng có thể quan trọng cho điều tra, kiểm toán hoặc bằng chứng đã revoke.
- **Bí mật/khóa:** có vòng đời riêng trong KMS/HSM/secret manager; một bản backup database không đủ để đọc dữ liệu đã mã hóa nếu khóa bị mất.

**Không coi Redis snapshot là backup hoàn chỉnh** chỉ vì ứng dụng hiện dùng Redis để tra token. Phải biết Redis đang là source of truth bền vững hay chỉ là cache, và chế độ persistence/replication có đáp ứng RPO/RTO không.

Tương tự, một bản replica đang chạy **không tự động thay thế backup**: lỗi thao tác xóa, cập nhật sai quyền hoặc mã độc có thể lan sang replica gần như ngay lập tức. Backup cần khả năng phục hồi **về mốc trước sự cố**, kèm cơ chế bảo vệ dữ liệu mới hơn có ý nghĩa bảo mật.

## 5. Kiến trúc backup tổng quan

```mermaid
flowchart TB
    subgraph Online["Hệ thống phục vụ"]
      AS[Authorization Server]
      TS[(Token + Grant + Refresh State)]
      OUT[(Transactional Outbox / Revocation Ledger)]
      RS[Resource Server + Introspection Cache]
      AS --> TS
      AS --> OUT
      RS -->|Introspection| AS
    end
    TS -->|Consistent snapshot + WAL/log| BK[(Encrypted Backup Storage)]
    OUT -->|Durable journal / checkpoint| BK
    KMS[Key Management / Secret Store] -->|Quản lý key riêng| BK
    BK -->|Phục hồi trong vùng cách ly| ST[(Restore Staging)]
    ST -->|Xác minh integrity + revocation fence| G{Restore Gate}
    G -->|Pass| NEW[Token Store phục vụ mới]
    NEW -->|Cache flush / re-introspect| RS
```

Sơ đồ thể hiện **mô hình đề xuất**, không phải giao thức bắt buộc của RFC OAuth. Với môi trường khác, nguồn log có thể là PostgreSQL WAL, MySQL binlog, database change stream, event store, hoặc một cơ chế replication có durable checkpoints.

Điều quan trọng là **không đưa database vừa restore vào phục vụ ngay khi đã khởi động được**. Cần kiểm mốc dữ liệu, trạng thái thu hồi, khóa, policy và khả năng dùng dữ liệu đó để cấp quyền an toàn.

## 6. Từ “backup thành công” đến “restore an toàn”

Một backup được coi là có giá trị khi có thể chứng minh:

1. **Đọc được:** dữ liệu không bị hỏng, object tồn tại, quyền truy cập đủ trong sự cố.
2. **Toàn vẹn:** không bị sửa hoặc thay thế trái phép.
3. **Giải mã được:** có khóa và quyền KMS/HSM phù hợp, không lộ khóa.
4. **Nhất quán:** token–grant–refresh family và transaction có quan hệ đúng.
5. **Đủ mới:** đáp ứng **Recovery Point Objective (RPO)** đã cam kết.
6. **Khôi phục đủ nhanh:** đáp ứng **Recovery Time Objective (RTO)**.
7. **An toàn về hiệu lực:** không làm credential bị thu hồi, bị tiêu thụ hoặc hết hạn trở lại được chấp nhận.
8. **Không phá ranh giới vận hành:** nguồn primary cũ bị fence và cache/replica được đồng bộ sau cutover.

Trong những bài toán đơn giản, một snapshot nhất quán + PITR là đủ để khôi phục database; nhưng **nghiệp vụ bảo mật** đòi hỏi thêm kế hoạch xử lý những thay đổi đã xảy ra **sau mốc phục hồi**.

Đây là lý do bài toán này cần phối hợp giữa đội database, security, identity và SRE thay vì chỉ đặt lịch `pg_dump`.

## 7. RPO và RTO của token store

**RPO (Recovery Point Objective)** là lượng dữ liệu thay đổi tối đa có thể bị mất về mặt thời gian khi khôi phục. **RTO (Recovery Time Objective)** là thời gian dịch vụ được phép gián đoạn trước khi khôi phục khả năng vận hành theo mục tiêu.

Ví dụ:

```text
Backup snapshot gần nhất: 10:00
Sự cố bắt đầu:           10:10
Có WAL tới:              10:09:55
RPO thực tế:             khoảng 5 giây thay đổi chưa được ghi vào recovery source

RTO mục tiêu:            15 phút để khôi phục endpoint cấp token/introspection
```

Số liệu trên chỉ là **minh họa**, không phải cam kết cho hệ thống đang vận hành.

Với token store, không nên chỉ hỏi “mất tối đa mấy phút dữ liệu?”. Cần hỏi tiếp:

- Trong khoảng RPO, đã **cấp token nào**? Sau restore, client có thể giữ token mà AS không tìm thấy.
- Đã **thu hồi token/grant nào**? Sau restore, token cũ có thể bị coi active nếu mất sự kiện thu hồi.
- Đã **rotate refresh token nào**? Sau restore, token refresh cũ có thể bị xem là chưa tiêu thụ.
- Đã **khóa client/subject nào**? Chính sách bảo mật có thể bị lùi về trạng thái trước khóa.
- Những RS nào đang cache `active: true` từ trước/sau mốc restore?

**RPO vài giây có thể vẫn không chấp nhận được cho revocation quan trọng**. Nếu hệ thống có yêu cầu “revocation không được bị đảo ngược”, cần cơ chế bổ sung bảo toàn trạng thái thu hồi sau mốc backup hoặc phương án vô hiệu hóa bảo thủ.

## 8. Rủi ro lớn nhất: token bị thu hồi được “hồi sinh” sau restore

Hãy xét tình huống:

```text
10:00  Snapshot AS token store: token T active, revoked_at = null.
10:05  Người dùng logout; AS commit revocation T.
10:07  DB primary bị hỏng; snapshot 10:00 được restore.
10:08  Nếu không replay revocation:
       token T lại có revoked_at = null.
10:09  RS introspect T từ AS đã restore:
       có nguy cơ nhận active=true.
```

```mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng / Admin
    participant AS as Authorization Server
    participant DB as Primary Token Store
    participant B as Snapshot 10:00
    participant RS as Resource Server

    DB->>B: T active tại 10:00
    U->>AS: Revoke T lúc 10:05
    AS->>DB: Commit revoked_at
    DB-->>AS: Commit OK
    Note over DB: 10:07 database lỗi
    B-->>DB: Restore bản cũ
    RS->>AS: Introspect T
    AS->>DB: Tra trạng thái T
    DB-->>AS: revoked_at = null trong snapshot
    Note over AS,RS: Nguy cơ cho phép token từng bị revoked
```

**Đây không phải lỗi riêng của RFC 7662.** Introspection chỉ phản ánh dữ kiện mà AS xem là hiện tại. Nếu AS mất sự kiện thu hồi và không có nguồn dữ liệu khác, nó **không thể suy từ snapshot rằng T từng bị revoke**.

### Ba hướng bảo vệ

1. **Phục hồi tới điểm đủ mới bằng log transaction/PITR**, bao gồm cả commit thu hồi cần bảo toàn.
2. **Revocation journal/ledger bền vững, độc lập hoặc có durability mạnh hơn** snapshot, để replay các sự kiện revoke/grant disable sau restore. Journal phải được bảo vệ, có thứ tự/sequence và tính nhất quán với commit.
3. **Fail closed hoặc vô hiệu hóa một tập token/grant có thể bị ảnh hưởng**, nếu không thể chứng minh đã phục hồi đầy đủ revocation. Ví dụ tăng global/token-issuance epoch hoặc chặn toàn bộ cohort token trước mốc incident theo một policy an toàn.

Không có cách “đọc thêm trường `exp`” để biết token đã từng bị thu hồi. Token còn hạn theo `exp` vẫn có thể không được sử dụng vì revocation.

## 9. Khi không thể xác minh đầy đủ lịch sử revocation

Điều nguy hiểm là **coi recovery thành công** khi backup đã import xong, dù khoảng log giữa snapshot và sự cố không còn.

Một quy tắc khôi phục an toàn:

```text
Nếu KHÔNG chứng minh được các revocation quan trọng đã được replay:
  KHÔNG cho AS/RS tiếp tục nhận các token có thể chịu ảnh hưởng
  Cho đến khi:
    - tìm được nguồn trạng thái mới hơn đáng tin, HOẶC
    - vô hiệu hóa cohort token/grant liên quan, HOẶC
    - hệ thống áp dụng một policy bảo thủ tương đương.
```

Ví dụ **epoch/fence** có thể đặt theo phạm vi issuer hoặc grant:

```text
token_record.issued_epoch = 41
current_accept_epoch = 42

Nếu mọi token epoch < 42 được quy định là không còn hợp lệ:
  token epoch 41 -> active=false dù snapshot ghi revoked_at=null.
```

Đây là **cơ chế thiết kế tùy chọn**, không phải trường tiêu chuẩn của RFC 7662. Epoch chỉ hữu ích khi giá trị **current_accept_epoch** được lưu ở nguồn được bảo vệ khỏi rollback và AS/RS thực sự kiểm nó khi ra quyết định. Nếu epoch cũng nằm trong snapshot cũ, restore có thể lùi chính epoch và làm cơ chế mất tác dụng.

**Tradeoff:** vô hiệu cohort lớn làm người dùng phải đăng nhập lại và hệ thống phải cấp token mới. Trong trường hợp mất lịch sử thu hồi, đây có thể là lựa chọn an toàn hơn chấp nhận lại token đã revoke.

## 10. Refresh-token rotation còn nhạy hơn access-token revocation

Access token thường có lifetime ngắn; refresh token có thể sống lâu và được dùng để xin access token mới. Khi hỗ trợ refresh token rotation:

```text
09:00  Refresh token R1 đang hợp lệ.
09:05  Client dùng R1 -> nhận R2; AS đánh dấu R1 đã tiêu thụ.
09:08  Snapshot cũ (09:00) được restore.
09:09  Nếu không replay rotation:
       AS có thể tưởng R1 còn hợp lệ.
```

Trong hệ thống có **refresh token reuse detection**, trạng thái token đã dùng, family version, parent-child link và family revocation là dữ liệu an ninh trọng yếu. Nếu restore cũ làm mất `consumed_at`, hệ thống có thể không nhận diện replay R1.

Cần sao lưu hoặc bảo vệ nhất quán:

- Refresh family ID, token lookup/fingerprint và current version.
- Trạng thái token refresh đã tiêu thụ hoặc đã revoked.
- Mối quan hệ cấp mới/rotate (parent–child) khi thiết kế cần.
- Thời điểm và lý do family revocation.
- Grant/subject/client ràng buộc family.
- Token epoch/version hoặc chống replay nếu kiến trúc có.

**Không “tự sửa” bằng cách tắt reuse detection trong lúc restore.** Nếu không tin cậy lịch sử rotation, một lựa chọn bảo thủ là yêu cầu cấp grant/đăng nhập lại cho family ảnh hưởng.

### Race giữa refresh và backup

Một snapshot chụp giữa cập nhật “tiêu thụ R1” và “cấp R2” có thể tạo family sai nếu hai thao tác không transactionally consistent. Vì vậy cần transaction hợp lý cho rotation, hoặc log sự kiện có thứ tự và idempotent replay. Backup nhất quán không thay thế việc thiết kế **giao dịch cấp token/rotate** đúng.

## 11. Các chiến lược backup thường dùng

| Chiến lược | Cách hoạt động | Điểm mạnh | Điểm cần chú ý |
| --- | --- | --- | --- |
| **Full snapshot** | Chụp toàn bộ dữ liệu ở một mốc | Restore tương đối đơn giản | Khoảng mất thay đổi từ snapshot đến sự cố |
| **Incremental backup** | Chỉ lưu thay đổi từ mốc trước | Tiết kiệm dung lượng/thời gian truyền | Chuỗi phụ thuộc, nhiều bước restore |
| **Transaction log/WAL/binlog** | Lưu liên tục thay đổi đã commit | Có thể **Point-in-Time Recovery (PITR)** | Đảm bảo log archive đủ bền và đủ thứ tự |
| **Cross-region replica** | Đồng bộ trạng thái sang vùng khác | Hỗ trợ failover nhanh | Không phải backup lịch sử; xóa sai có thể lan sang replica |
| **Immutable/offline backup** | Bản backup không dễ sửa/xóa trong retention | Giảm tác hại ransomware/nhầm lẫn admin | Phải quản lý khóa, restore drill và quyền |
| **Event/revocation journal** | Lưu các thay đổi an ninh dạng log có thứ tự | Hỗ trợ khôi phục quyết định thu hồi | Replay cần idempotent, phối hợp commit |

Tùy dữ liệu và sản phẩm, có thể kết hợp **snapshot hàng giờ/ngày + WAL liên tục + revocation ledger được bảo vệ + backup bất biến**. Không có lịch “mỗi đêm một lần” nào đúng cho mọi token store.

### Về `pg_dump` và snapshot logic

Với PostgreSQL, một logical dump có thể mang snapshot nhất quán ở mức database theo cơ chế của công cụ, nhưng **không tự tạo cùng mốc nhất quán** với một database grant ở hệ thống khác, với Kafka event store hoặc KMS. Nếu chia dữ liệu trên nhiều nguồn, cần một cơ chế consistency/checkpoint riêng.

Nếu dùng managed database, cần nắm rõ khả năng PITR, retention WAL, quyền restore và cách tạo snapshot mã hóa. Không giả định provider tự bảo đảm mọi phụ thuộc OAuth ngoài database chính.

## 12. Nhất quán giữa token, grant và revocation khi backup

Giả sử AS dùng hai bảng:

```text
tokens:
  T -> grant G, exp 11:00, revoked_at = null

grants:
  G -> revoked_at = 10:05
```

Nếu token snapshot tại 10:02 và grant snapshot tại 10:06, dữ kiện có thể vẫn hợp lý trong ví dụ này. Nhưng khi lưu chéo nhiều nguồn theo thứ tự khác, có thể tạo một trạng thái **không từng tồn tại ở bất kỳ thời điểm thực tế nào**.

Ví dụ refresh rotation:

```text
Token store snapshot: R2 mới được cấp.
Refresh family snapshot: current token vẫn R1.
=> Sau restore, hai nguồn mâu thuẫn.
```

Các phương án phù hợp:

1. **Một database transactionally consistent** cho token/grant/refresh family nếu có thể.
2. **Distributed snapshot/checkpoint** có coordination khi trạng thái nằm nhiều hệ thống.
3. **Event sourcing hoặc outbox pattern** với log có thứ tự và quy tắc replay để dựng trạng thái nhất quán.
4. **Reconciliation/fail-closed** cho record không thể xác minh đủ quan hệ sau restore.

Không khuyến nghị “restore token DB trước, grant DB theo backup gần nhất” nếu không có kiểm tra mốc. Cần tài liệu về **consistency boundary**: những tập dữ liệu nào phải cùng một transaction hoặc cùng một logical checkpoint.

### Transactional outbox

Nếu AS cập nhật `revoked_at` và phát event invalidation, một hướng triển khai là **ghi trạng thái và outbox event trong cùng transaction**. Worker sau đó gửi event và đánh dấu delivery. Khi restore, outbox giúp biết những event nào cần phát lại. Cần thiết kế consumer idempotent vì gửi lại cùng event là tình huống có thể xảy ra.

Tuy nhiên outbox **cùng bị rollback** nếu chỉ restore snapshot cũ mà không replay WAL. Nó không tự tạo bản sao bền vững vượt qua RPO; phải có durability/replication phù hợp.

## 13. Mô hình backup database có transaction log

Một workflow ví dụ đối với PostgreSQL:

```text
Bước 1: Chọn một base backup nhất quán tại checkpoint C0.
Bước 2: Archive WAL liên tục kể từ C0.
Bước 3: Sao lưu manifest: checkpoint, timeline, timestamp, key IDs.
Bước 4: Ghi nhận điểm khôi phục an toàn C_target.
Bước 5: Restore base backup vào môi trường cách ly.
Bước 6: Replay WAL đến C_target, kiểm tính liên tục của log.
Bước 7: Kiểm grant, revoked, refresh family và key metadata.
Bước 8: Chỉ phục vụ sau khi restore gate PASS.
```

**PITR** là khôi phục dữ liệu về một mốc đã chọn, dựa trên backup và chuỗi transaction log. Cơ chế chính xác tùy database/cloud provider và không thể được thay bằng việc sao chép nóng thư mục database không nhất quán.

Một pseudo-manifest:

```yaml
backup_id: as-state-2030-01-01-1000
database_id: as-token-state-prod
source_cluster: auth-primary
base_checkpoint: LSN-EXAMPLE-1000
wal_archive_complete_through: LSN-EXAMPLE-1009
backup_created_at: "2030-01-01T10:00:00Z"
data_encryption_key_id: kms-alias/token-backup
hmac_lookup_key_versions:
  - v4
  - v5
manifest_digest: "<signed-or-authenticated-digest>"
```

Các tên LSN, key và ID chỉ là **giá trị minh họa**, không phải backup thật. Manifest cần được bảo vệ tính toàn vẹn và truy cập; không chứa plaintext HMAC key, client secret hoặc bearer token.

### Vì sao phải kiểm chuỗi log liên tục?

Nếu thiếu một đoạn WAL/binlog, replay có thể bị lỗi hoặc không khôi phục được những transaction quan trọng. Không được tuyên bố “đã tới 10:09:59” khi một số commit từ 10:05–10:07 không có nguồn đáng tin.

Đặc biệt phải biết **mốc thu hồi cuối cùng đã được công nhận** trong hệ thống phục vụ trước sự cố. Không có bằng chứng về commit sau snapshot thì cần áp dụng phương án khôi phục bảo thủ, không đoán.

## 14. Backup consistency và các giao dịch đang diễn ra

Một backup đáng tin cần phân biệt:

- Transaction đã **commit trước checkpoint**.
- Transaction **chưa commit** hoặc đang diễn ra.
- Transaction commit **sau checkpoint** và sẽ được phục hồi bằng log.
- Tác vụ gửi event ra broker **sau commit** nhưng chưa xác nhận delivery.

Đối với việc cấp token, nguyên tắc là **ghi trạng thái thành công trước khi trả bearer token**. Tuy vậy, nếu token đã cấp sau mốc restore và commit không có trong nguồn recovery, client có thể giữ một access token mà AS sau restore **không tìm thấy**. Đây thường là **false negative/availability impact**, không phải tự động là lỗ hổng mở quyền, miễn AS không cấp quyền cho token không có record.

Đối với revocation, mất transaction làm nguy cơ **false positive về authorization**: token đáng lẽ inactive lại được coi active. Hai hậu quả không cân xứng về rủi ro.

Với refresh rotation, restore thiếu transaction có thể vừa làm phiên lỗi vừa tạo replay risk. Do đó phân loại commit theo **loại sự kiện bảo mật**, không chỉ đếm số transaction mất.

## 15. Khóa HMAC lookup và dữ liệu mã hóa khi backup

AS thường không cần lưu raw opaque access token. Nó có thể lưu:

```text
lookup_key = HMAC-SHA256(K_lookup, raw_token)

database:
  lookup_key -> token/grant metadata
```

Khi restore, nếu mất `K_lookup`, AS không thể tính lookup key mới cho token do RS gửi, dù database có đầy đủ record.

### Cần sao lưu key như thế nào?

- Giữ khóa trong **KMS/HSM/secret manager** với quyền và chính sách backup/DR riêng.
- Manifest chỉ lưu **key identifier và version**, không chứa raw key.
- Bảo vệ tính sẵn sàng của KMS ở vùng DR; xác định quy trình phục hồi key metadata/aliases.
- Xác minh một ứng dụng DR **thực sự sử dụng được khóa**, không chỉ nhìn thấy alias.
- Tách quyền đọc backup database khỏi quyền giải mã/đọc secret.
- Lập kế hoạch thu hồi khóa nếu backup/key bị xâm phạm.

**Một backup database mã hóa đầy đủ mà mất khóa giải mã có thể không sử dụng được.** Ngược lại, nếu backup và khóa giải mã cùng bị lấy, attacker có thể đọc dữ liệu bên trong. Phải cân bằng availability và isolation.

### Bẫy rotation HMAC

Nếu AS chỉ lưu HMAC(K1, token) và không lưu raw token, không thể chuyển toàn bộ record cũ thành HMAC(K2, token) khi không có chính token. Cách vận hành:

1. Giữ **keyring phiên bản K1/K2** theo cửa sổ token còn hạn.
2. Token mới dùng K2; token cũ dùng K1 để lookup đến khi hết hạn hoặc bị thu hồi.
3. Ghi version hoặc sử dụng lookup nhiều khóa có giới hạn.
4. Chỉ xóa K1 khi không còn token cần tra bằng K1 và hết retention sử dụng key theo chính sách.

Một backup được phục hồi có thể chứa token record dùng K1 dù AS hiện hành đã chuyển sang K2. Nếu K1 không còn, phải **fail closed/vô hiệu cohort liên quan**, không cố chấp nhận token theo metadata đoán.

## 16. Mã hóa backup và quản lý khóa độc lập

Bản sao token store chứa metadata nhạy cảm ngay cả khi không có raw bearer token: danh tính, session/grant mapping, scope, audience, lịch sử thu hồi và các dấu vết hoạt động.

Do đó cần:

- **Encryption at rest** cho backup bằng thuật toán/dịch vụ đã được kiểm thử.
- **TLS** khi truyền dữ liệu từ database đến backup storage và từ đó đến môi trường restore.
- **Envelope encryption/KMS** để bảo vệ data key và quản lý key version.
- **Integrity/authenticity** cho backup manifest và các object; không chỉ kiểm độ dài file.
- **Least privilege**: tài khoản backup có quyền đọc/tạo bản sao cần thiết nhưng không mặc nhiên được xóa mọi bản backup.
- **Tách người có quyền restore và người có quyền phá retention** ở những hệ thống rủi ro cao.
- **Audit** mọi hoạt động list/read/export/delete/restore backup.
- **Không để raw token, client secret hoặc khóa mã hóa** trong tên file, đường dẫn hay metadata object.

**Lưu ý:** mã hóa dữ liệu trước khi backup và mã hóa toàn bộ backup có thể là hai lớp khác nhau. Nếu BFF lưu encrypted refresh token, backup database vẫn phải được bảo vệ, vì ciphertext, AAD, session mapping và key metadata đều có giá trị đối với attacker.

### Không đặt chìa khóa cùng chiếc hộp

Một lỗi điển hình:

```text
backup.zip
  token_store.sql
  db_password.txt
  encryption_key.txt
```

Khi kẻ tấn công có file backup, họ đồng thời có mọi thành phần để đọc dữ liệu. Không nên đóng gói key/credential plaintext cùng backup để “dễ restore”. Thay vào đó, chuẩn bị quy trình DR để những identity được ủy quyền có thể **lấy hoặc sử dụng key qua KMS/HSM**.

## 17. Bảo vệ backup khỏi xóa nhầm và ransomware

Replicate dữ liệu sang vùng khác không đủ nếu cùng một identity có thể xóa cả primary và bản sao. Cần xem xét:

| Cơ chế | Mục đích | Giới hạn |
| --- | --- | --- |
| **Immutable retention / object lock** | Ngăn xóa/sửa backup trong khoảng giữ | Chọn retention và quyền bypass cẩn thận |
| **Separate security account/project** | Cô lập blast radius khỏi AS runtime | Cần IAM và network được kiểm soát |
| **Offline hoặc logically air-gapped copy** | Giảm khả năng xóa hàng loạt qua tài khoản bị chiếm | Tăng độ phức tạp restore |
| **Versioning và cross-region copy** | Giữ nhiều thế hệ và vùng phục hồi | Không thay thế immutability hoặc PITR |
| **MFA/approval cho phá retention** | Ngăn một thao tác admin phá mọi bản sao | Cần quy trình khẩn cấp được diễn tập |
| **Monitoring deletion/export** | Phát hiện thao tác bất thường | Chỉ hiệu quả nếu alert và response đủ nhanh |

Nguyên tắc “3-2-1” là một khung tham khảo cho sao lưu nhiều bản và nhiều môi trường, nhưng với token store phải bổ sung **kiểm revocation/refresh rotation an toàn khi restore**. Nhiều bản sao giống nhau của trạng thái sai hoặc đã bị rollback vẫn không bảo đảm authorization đúng.

## 18. Ranh giới lưu giữ dữ liệu và quyền riêng tư

Backup thường có retention dài hơn dữ liệu token đang hoạt động. Điều này tạo ra hai bài toán:

1. **Dữ liệu nhạy cảm còn tồn tại trong backup** sau khi token đã hết hạn và bản ghi online bị dọn.
2. **Restore snapshot cũ có thể đưa record đã xóa** trở lại database nếu thiếu bước reconciliation/purge.

Cần có chính sách:

- Dữ liệu token/grant/audit được lưu bao lâu và vì mục đích nào.
- Thời hạn backup và key phù hợp với yêu cầu vận hành, pháp lý và quyền riêng tư áp dụng.
- Ai được truy vấn dữ liệu lịch sử trong backup và vì sao.
- Cách thực hiện **re-deletion/reconciliation** sau restore dựa trên danh sách xóa/tombstone đáng tin.
- Cách xóa bản backup hết retention và kiểm soát bản sao phụ/DR.
- Nếu dùng crypto-erasure, cần chứng minh không còn đường giải mã cho phạm vi dữ liệu đó và hiểu tác động lên khả năng phục hồi.

Không tự tuyên bố một lịch retention cụ thể là nghĩa vụ của mọi tổ chức: quy định phụ thuộc jurisdiction, loại dữ liệu và chính sách.

**Không sử dụng dữ liệu token đã hết hạn trong backup để cấp quyền mới.** Nếu phục hồi bản ghi cũ, AS vẫn phải kiểm thời gian hiện tại, grant, revocation và policy mới trước khi trả `active: true`.

## 19. BFF/server-side token vault có backup khác AS

BFF có thể giữ encrypted access/refresh token để thực hiện API request thay người dùng. Vì BFF cần khôi phục **raw bearer token**, backup của BFF đặc biệt nhạy cảm.

```text
AS token store:
  HMAC(T) -> trạng thái, grant, scope, aud, exp

BFF token/session store:
  session_ref -> encrypted_access_token
                 encrypted_refresh_token
                 encryption_key_version
                 tenant_id / subject_id / grant_id
                 session_expiry / refresh_version
```

Các kiểm tra sau restore cho BFF:

- Cookie phiên cũ có còn được chấp nhận theo policy không?
- BFF có giải mã được token chỉ sau khi xác minh đúng session/tenant không?
- Refresh token ciphertext sau restore có thuộc **current family member** không?
- Grant hoặc phiên đã logout sau mốc backup có bị hồi sinh không?
- Nếu BFF có dữ liệu cũ hơn AS, refresh token cũ bị AS từ chối thì backend xử lý đúng hay cố retry?
- Nếu AS cũng restore về trạng thái cũ, có nguy cơ **cả hai bên cùng quên rotation/revocation** không?

Một giải pháp bảo thủ có thể là **vô hiệu các session BFF chịu ảnh hưởng bởi khoảng phục hồi không chắc chắn** và yêu cầu đăng nhập lại. Đây là đánh đổi availability có chủ đích để bảo vệ quyền truy cập.

### Không backup raw token ra môi trường test

Nếu cần test restore, nên dùng token giả/cấu hình đã cô lập hoặc một môi trường DR có ranh giới bảo mật như production. Không tải backup chứa token và metadata người dùng production xuống laptop phát triển hoặc staging ít được bảo vệ.

## 20. RS introspection cache sau restore: ưu tiên invalidation

Một kết quả introspection trước sự cố:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893495600
}
```

Sau một restore, RS có thể vẫn giữ cache này. Nhưng trạng thái token ở AS có thể bị thay đổi trong quá trình recovery: token bị thu hồi hàng loạt, grant version được nâng, hoặc keyring bị đổi.

Vì thế quy trình cutover nên:

1. Phát tín hiệu **cache generation/version** mới cho RS/gateway khi có hỗ trợ.
2. **Xóa cache introspection cũ** hoặc dùng namespace mới theo generation.
3. Yêu cầu introspection lại qua AS đã qua restore gate.
4. Giữ các kiểm `exp`, `aud`, `scope`, `nbf` và quyền nghiệp vụ tại mọi request.
5. Không phục hồi `active: true` từ snapshot cache như chứng cứ cấp quyền hiện tại.

Nếu AS không sẵn sàng và cache đã quá TTL, RS **không được kéo dài quyền vô hạn**. Nếu chính sách cho phép cache còn hạn qua outage, phải biết rõ giới hạn thời gian thu hồi và rủi ro được chấp nhận.

**Đừng gửi event “token restored = active” đến RS.** Restore dữ liệu không phải quyết định cấp quyền mới.

## 21. Split-brain và việc chuyển primary sau khôi phục

Một tình huống nguy hiểm khác là **primary cũ và primary đã restore cùng phục vụ**:

```text
Cluster A: vẫn tiếp nhận revocation mới.
Cluster B: được restore từ backup cũ.
Một số RS hỏi A, một số RS hỏi B.
=> Cùng token T có thể nhận active=false ở A, active=true ở B.
```

Cần có **fencing**:

- Xác định một nguồn sự thật/leader có quyền ghi tại mỗi thời điểm.
- Cắt đường ghi và introspection nhạy cảm từ primary cũ nếu không còn được chọn.
- Bảo vệ DNS/service discovery/routing để RS không đi tới vùng chưa qua restore gate.
- Chặn replica chậm đưa dữ liệu cũ vào primary mới.
- Kiểm transaction sequence, epoch và trạng thái grant trước khi nhận traffic.
- Ghi audit mốc cutover, cluster/timeline ID và người phê duyệt.

Một backup có dữ liệu “đúng” nhưng được chạy song song với nguồn khác **không phải khôi phục nhất quán**. Vấn đề nằm ở quyền ra quyết định và thứ tự cập nhật, không chỉ trong file SQL.

## 22. Khôi phục theo thời gian: token expiry không dừng khi hệ thống lỗi

Thời gian hiệu lực vẫn tiếp tục trôi khi hệ thống đang outage.

Ví dụ:

```text
10:00  Snapshot chứa token T exp=10:15.
10:05  Primary lỗi.
10:25  Restore xong từ snapshot 10:00.
```

Tại 10:25, T phải **inactive** dù snapshot ghi T có vẻ active ở 10:00. AS phải so sánh `exp` với **đồng hồ hiện tại đáng tin cậy**, không với `backup_created_at` hoặc một “giờ hệ thống lúc backup”.

Tương tự:

- Token có `nbf` ở tương lai tại lúc snapshot có thể đã tới giờ lúc restore; chỉ được dùng nếu còn grant hợp lệ, chưa revoked và không bị recovery policy chặn.
- Session absolute timeout và refresh token expiry vẫn phải được tính theo giờ hiện tại.
- Cache TTL không được kéo dài bằng việc tái sử dụng `created_at` của snapshot.
- Clock skew giữa các region/AS replica cần được giám sát, nhất là khi khôi phục từ máy có NTP sai.

**Không reset `issued_at`, `nbf` hoặc `exp` về thời điểm restore** để “giữ khách hàng đăng nhập”; hành vi đó gia hạn credential ngoài chính sách phát hành ban đầu.

## 23. Một restore gate để kiểm an toàn trước khi phục vụ

Một cách thiết kế là đưa hệ thống sau restore vào trạng thái **chưa nhận traffic** và chạy một bộ điều kiện bắt buộc:

| Điều kiện kiểm | Mục tiêu |
| --- | --- |
| Snapshot + log chain verified | Không thiếu/hỏng dữ liệu mà restore đã tuyên bố có |
| Backup manifest đúng issuer/cluster | Không restore nhầm database môi trường khác |
| Key versions available | HMAC lookup và encryption ciphertext hoạt động |
| Token–grant–family consistency | Không có ref mồ côi, current refresh token trùng |
| Revocation watermark current | Không hồi sinh token/grant đã thu hồi |
| Refresh rotation state current | Không chấp nhận lại refresh token đã tiêu thụ |
| Client/subject policy reconciled | Tài khoản/client đã khóa không tự mở |
| Current time and expiry enforced | Token quá hạn vẫn inactive |
| Primary fencing confirmed | Không có hai leader/AS state độc lập |
| RS cache invalidation prepared | Cache active cũ không vượt qua recovery policy |
| Test introspection known token states | Token active hợp lệ và token revoked có kết quả đúng |
| Logs/alerts/audit enabled | Có thể phát hiện lệch trạng thái sau cutover |

### Pseudocode gate phía vận hành

```javascript
async function assertRestoreCanServe(ctx) {
  const manifest = await ctx.verifyBackupManifest();
  if (!manifest.valid || manifest.issuer !== ctx.expectedIssuer) {
    throw new Error("Wrong or untrusted token-store backup");
  }

  if (!(await ctx.verifyTransactionLogContinuity())) {
    throw new Error("Incomplete recovery log chain");
  }

  if (!(await ctx.requiredKeysAvailable())) {
    throw new Error("Missing HMAC/encryption key version");
  }

  if (!(await ctx.grantAndRefreshConsistencyPass())) {
    throw new Error("Inconsistent token/grant/refresh state");
  }

  // Giá trị watermark phải từ nguồn không bị rollback cùng snapshot.
  const recoveredSequence = await ctx.recoveredSecuritySequence();
  const requiredSequence = await ctx.authoritativeSecuritySequence();

  if (recoveredSequence < requiredSequence) {
    // Có thể chuyển sang kế hoạch revoke cohort/invalidate all
    // nhưng KHÔNG được tự pass.
    throw new Error("Revocation or refresh events not fully recovered");
  }

  if (!(await ctx.oldPrimaryFenced())) {
    throw new Error("Split-brain risk");
  }

  if (!(await ctx.cacheResetOrVersionBumpReady())) {
    throw new Error("Stale introspection cache risk");
  }

  return { safeToServe: true, recoveredSequence };
}
```

Đây là **pseudocode minh họa policy**, không phải phần mềm backup sẵn dùng. Các hàm `authoritativeSecuritySequence()` và `verifyTransactionLogContinuity()` phải có nguồn bằng chứng **độc lập/đáng tin**. Nếu cả “required sequence” lẫn “recovered sequence” đều lấy từ cùng snapshot đã rollback, phép so sánh có thể giả tạo cảm giác an toàn.

Nếu không thể chứng minh một điều kiện quan trọng, gate phải **fail closed** hoặc chuyển sang quy trình chấp nhận rủi ro có phê duyệt và cơ chế vô hiệu token tương ứng, không tự động tiếp nhận traffic.

## 24. Runbook khôi phục sau sự cố: từng bước

Một runbook thực tế cần được chuẩn bị **trước** sự cố và tập dượt định kỳ. Các bước tham khảo:

### Giai đoạn 1 – Phát hiện và cô lập

1. Xác định sự cố: lỗi ổ đĩa, mất vùng cloud, xóa nhầm, tấn công ransomware hay corruption logic.
2. Dừng các đường ghi nguy hiểm; không để một tiến trình lỗi tiếp tục hủy dữ liệu/log.
3. Ghi nhận **mốc cuối cùng có bằng chứng** của token issuance, revocation và refresh rotation.
4. Bảo vệ và giữ audit/log cần điều tra; tránh làm hỏng bằng chứng khi dọn hệ thống.

### Giai đoạn 2 – Chọn điểm phục hồi

5. Xác minh backup object, manifest, checksum/authenticity và key ID.
6. Chọn base backup và chuỗi WAL/binlog liên tục đáp ứng RPO.
7. Đánh giá những revocation/refresh events **sau recovery point**: có nguồn replay riêng hay phải invalidate cohort?
8. Xác nhận không khôi phục nhầm issuer, tenant, staging/production hoặc mã hóa sai key set.

### Giai đoạn 3 – Restore cách ly

9. Phục hồi vào **cluster cô lập**, chưa nối vào tuyến AS production.
10. Khôi phục schema, token, grant, refresh family và dữ liệu phụ thuộc theo checkpoint nhất quán.
11. Replay log/event theo thứ tự, idempotent; rà soát outbox và trạng thái đã giao.
12. Thử HMAC lookup với test token được phép, keyring version và ciphertext/keys liên quan.
13. Kiểm chủ thể/client/grant đã disable và những revocation test vectors.

### Giai đoạn 4 – Đảm bảo quyền truy cập

14. Chạy **restore gate**; áp dụng global/grant epoch hoặc thu hồi cohort nếu thiếu lịch sử.
15. Xác nhận primary cũ đã **fence** và không có writer khác đang nhận traffic.
16. Đổi cache generation hoặc flush introspection caches ở RS/gateway.
17. Kiểm callback/token endpoint/introspection bằng các token thử nghiệm, không đưa token thật vào log.
18. Cutover traffic có kiểm soát, theo dõi lỗi và latency.

### Giai đoạn 5 – Sau phục hồi

19. Đo RPO/RTO **thực tế**; so với cam kết.
20. Rà soát các token cấp sau mốc restore bị mất record (khách hàng có thể phải xin token mới).
21. Đối soát revocation/refresh reuse và những session bị vô hiệu bảo thủ.
22. Kiểm tra backup mới đang chạy trên primary phục hồi và quy trình key/retention.
23. Viết post-incident review, cập nhật playbook và diễn tập lại.

**Không nên coi “restore DB xong và service healthcheck xanh” là kết thúc runbook**. Healthcheck TCP/SQL không chứng minh hệ thống không chấp nhận token đã revoked.

## 25. Tình huống thực tế: restore từ snapshot mất 7 phút revocation

Giả sử một doanh nghiệp vận hành:

```text
Issuer:          https://auth.example.com
Resource Server: Orders API
Access token:    Opaque reference token
Access TTL:      30 phút
Refresh:         Rotation và reuse detection
Snapshot:        10:00
Sự cố primary:   10:10
Recovery log:    Chỉ có dữ liệu tới 10:03
```

Trong khoảng 10:03–10:10 đã có:

| Thời điểm | Sự kiện | Tác động nếu restore chỉ tới 10:03 |
| --- | --- | --- |
| 10:04 | AS cấp token T2 | Client giữ T2, AS sau restore có thể không tìm thấy → gián đoạn |
| 10:05 | Người dùng thu hồi T1 | Snapshot có thể cho T1 active lại → **rủi ro bảo mật** |
| 10:06 | Refresh R1 → R2 | AS có thể quên R1 đã tiêu thụ → **replay risk** |
| 10:07 | Client `partner-x` bị khóa | AS có thể xem client vẫn enabled → **rủi ro bảo mật** |
| 10:09 | RS cache active cho T1 | Cache cần invalidation sau recovery |
| 10:10 | Primary lỗi | Recovery bắt đầu |

Có hai đường:

**Đường A – Có revocation/rotation journal đáng tin hơn:** replay sự kiện 10:03–10:10 theo thứ tự, kiểm grant/client và restore gate, sau đó cho AS phục vụ khi các điều kiện đạt. Những token được cấp trong khoảng trống có thể cần được phục hồi từ transaction log hoặc để inactive nếu không có record.

**Đường B – Không có lịch sử thu hồi đầy đủ:** không thể xác nhận T1/R1/`partner-x` đã ở trạng thái mới. Cần **vô hiệu hóa có chủ đích** những token/grant/session thuộc phạm vi không chắc chắn, có thể dùng epoch/grant fence hoặc yêu cầu xác thực lại; đồng thời đảm bảo client bị khóa vẫn bị khóa dựa vào nguồn policy độc lập mới hơn.

Một thiết kế không hỗ trợ xác minh/replay/fencing **không nên tự động đưa snapshot 10:00 vào phục vụ** khi biết có thể đã có security state mới hơn.

### Sự đánh đổi cần thông báo vận hành

Khôi phục an toàn có thể khiến một số người dùng mất phiên, access token phải cấp lại hoặc công việc batch cần retry. Đó là **tác động availability** được quản trị, thường tốt hơn cho phép credential đã revoked hoạt động trở lại mà không ai biết.

## 26. Monitoring và cảnh báo liên quan backup

Không nên chỉ đo “backup job success”. Những chỉ số quan trọng:

| Chỉ số | Nó cảnh báo điều gì? |
| --- | --- |
| `last_successful_backup_age` | Backup quá cũ so với chính sách |
| `last_verified_restore_age` | Đã lâu chưa kiểm restore thực tế |
| `WAL_archive_lag` / log gap | RPO có nguy cơ không đạt |
| `backup_manifest_integrity_failures` | Backup có thể bị hỏng/sửa |
| `encrypted_backup_object_count` | Thiếu bản sao hoặc retention bất thường |
| `KMS_decrypt_availability` | Có dữ liệu nhưng không thể restore |
| `revocation_checkpoint_lag` | Thu hồi được commit nhưng chưa bền ở nguồn recovery |
| `refresh_family_checkpoint_lag` | Có nguy cơ replay refresh sau rollback |
| `cache_invalidation_delay` | RS còn chấp nhận trạng thái cũ |
| `restore_gate_failures` | Recovery chưa an toàn để phục vụ |
| `unexpected_active_after_revoke` | Dấu hiệu dữ liệu trạng thái sai lệch nghiêm trọng |

Metrics không nên chứa **raw access token, refresh token, client secret hoặc HMAC key**. Dùng internal ID, fingerprint bảo vệ và correlation ID nếu cần đối soát. Một biến cố đáng lo cần cảnh báo sớm là **revocation ledger lag cao hơn ngưỡng an toàn**, vì backup mới nhưng thiếu log thu hồi vẫn có thể nguy hiểm.

## 27. Những sai lầm phổ biến khi sao lưu token store

| Sai lầm | Vì sao nguy hiểm | Cách khắc phục |
| --- | --- | --- |
| “Có replica là có backup.” | Lỗi xóa/corruption có thể lan sang replica | Backup có version, PITR và bản sao độc lập |
| Backup token table mà bỏ grant/refresh family | Restore ra trạng thái không nhất quán | Xác định consistency boundary |
| Chỉ làm full snapshot mỗi đêm | Có thể mất các revocation trong ngày | WAL/PITR hoặc journal/fencing phù hợp |
| Restore snapshot rồi mở traffic ngay | Token revoked có thể active lại | Restore gate, replay hoặc cohort invalidation |
| Lưu backup và key plaintext cùng object | Ai lấy backup có thể giải mã | KMS/HSM và tách quyền |
| Không ghi key version | Token HMAC/ciphertext có thể không tra/giải được | Keyring/manifest/version |
| Xóa K1 ngay khi chuyển HMAC sang K2 | Token cũ còn hạn trở thành không tra cứu được | Retain key theo cohort hoặc thu hồi có chủ đích |
| Backup RS introspection cache rồi tải lại | `active:true` cũ có thể bị dùng sau revocation | Flush cache hoặc đổi generation |
| Dùng snapshot production để test ở laptop | Rò metadata và credential thật | DR cô lập, test data/permission phù hợp |
| Bỏ kiểm `exp` sau restore | Token đã hết hạn được dùng | Tính hiệu lực theo thời gian hiện tại |
| Reset expiry bằng thời điểm restore | Tự gia hạn credential | Giữ `iat`/`nbf`/`exp` gốc |
| Không fence primary cũ | Hai nguồn sự thật cạnh tranh | Leader/fencing/cutover có kiểm soát |
| Không test refresh rotation | Token R1 từng tiêu thụ có thể được dùng lại | Restore drill với reuse scenario |
| Backup không immutable và mọi admin có quyền xóa | Ransomware/xóa nhầm hủy toàn bộ bản sao | IAM tách biệt, object lock, bản sao offline |
| Tuyên bố “RPO 0” mà không đo log durability | Mất commit thu hồi khi vùng hỏng | Kiểm durability, monitoring, diễn tập |
| Restore DB nhưng không restore/đối soát client policy | Client bị khóa có thể được mở lại | Reconcile nguồn policy đáng tin mới nhất |
| Chỉ test healthcheck `/health` | SQL xanh không chứng minh token revoked bị từ chối | Security regression test |
| Không biết backup chứa PII nào | Rủi ro quyền riêng tư/retention | Data inventory, encryption và retention |

## 28. Ma trận kiểm thử backup và restore

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| Tạo base snapshot lúc DB có giao dịch hoạt động | Có mốc nhất quán; không xuất hiện transaction nửa vời |
| Restore cùng đủ WAL chain | Dữ liệu tới checkpoint đích đúng |
| Thiếu một đoạn WAL | Restore gate không tuyên bố phục hồi đầy đủ |
| Backup object bị thay byte | Integrity/authenticity check thất bại |
| Restore nhầm backup issuer khác | Chặn trước cutover |
| Mất KMS key hoặc key permission | Không cho đọc/cho phép token dựa trên phỏng đoán |
| Token active trước snapshot, chưa revoked và còn hạn | Introspection đúng policy nếu không bị epoch fence |
| Token revoked sau snapshot nhưng có log replay | Sau restore vẫn `active: false` |
| Token revoked sau snapshot, không có log | Restore không phục vụ cohort ảnh hưởng khi chưa có phương án bảo vệ |
| Token cấp sau snapshot mất record | AS không tự xem token đó active |
| Token có `exp` trước thời điểm restore | Vẫn inactive |
| Token có `nbf` tương lai | Không được dùng trước mốc |
| Refresh R1 đã consumed, R2 được cấp sau snapshot | Không cho replay R1 sau restore |
| Refresh family thiếu parent/current link | Fail closed hoặc vô hiệu family |
| Grant revoked nhưng access record còn `revoked_at=null` | AS kiểm grant và từ chối |
| Client disabled sau snapshot | Policy mới được reconcile/fence |
| RS cache `active:true` trước restore | Invalidate hoặc đổi generation |
| BFF session đã logout sau snapshot | Không hồi sinh phiên mà chưa đối soát |
| BFF encrypted refresh token tráo tenant | AEAD/AAD hoặc authorization chặn |
| HMAC key K1 đã rotate sang K2 | Restore lookup đúng version hoặc vô hiệu cohort có chủ đích |
| Database replica đọc trạng thái thu hồi cũ | Giới hạn lag theo SLA; không mặc định revocation tức thì |
| Old primary còn nhận write khi cutover | Fencing test ngăn split-brain |
| Backup bị xóa bằng quyền ứng dụng AS | IAM/immutability chặn nếu không được phép |
| Region chính không sẵn sàng | DR có thể truy cập backup và KMS theo RTO |
| Restore thành công nhưng introspection credential RS sai | Phân loại lỗi AS–RS, không suy token client invalid |
| Audit, log, trace khi backup/restore | Không chứa raw token, secret hay encryption key |
| Test định kỳ với token bị revoke | Chứng minh không có `active:true` sau phục hồi |
| Restore gây reset session rộng | Có thông báo và policy fallback phù hợp |

**Không chỉ kiểm số row hoặc checksum của database.** Test bắt buộc nên bao gồm **hành vi xác minh token** qua introspection và hành vi refresh token rotation, vì đó mới là tác động bảo mật của restore.

## 29. Checklist production

### Dữ liệu và consistency

- [ ] Lập bản đồ mọi token/grant/refresh/client/session store và dependency.
- [ ] Phân biệt nguồn sự thật với cache có thể tái tạo.
- [ ] Định nghĩa consistent snapshot và checkpoint cho các thực thể liên quan.
- [ ] Có WAL/PITR hoặc log event để khôi phục thay đổi sau snapshot.
- [ ] Có nguồn đáng tin để xác định revocation/refresh watermark cuối cùng.
- [ ] Không bỏ quên outbox/invalidation và policy khóa client/subject.

### Bảo mật backup

- [ ] Mã hóa backup và đường truyền; key không nằm cùng archive.
- [ ] Quản lý HMAC/encryption key version, khả năng truy cập trong DR.
- [ ] Tách quyền backup, restore, delete và bypass retention.
- [ ] Duy trì ít nhất một bản sao độc lập/immutable theo threat model.
- [ ] Không chép production token store xuống môi trường test không đủ bảo vệ.
- [ ] Có audit truy cập backup và kiểm chính sách retention/quyền riêng tư.

### An toàn khi restore

- [ ] Restore vào vùng cách ly, không mở traffic trước security gate.
- [ ] Nếu thiếu revocation sau checkpoint, replay từ nguồn tin cậy hoặc vô hiệu cohort có thể ảnh hưởng.
- [ ] Nếu mất refresh rotation state, không cho reuse token cũ.
- [ ] Không reset expiry/nbf hoặc phục hồi grant đã bị thu hồi.
- [ ] Fence primary cũ và không để split-brain.
- [ ] Flush/version RS introspection cache sau cutover.
- [ ] Test token active hợp lệ, revoked, expired, pending và client bị disable.
- [ ] Fail closed khi không chứng minh được dữ kiện bảo mật bắt buộc.

### Vận hành

- [ ] Xác định RPO/RTO và kiểm bằng restore drill thực tế.
- [ ] Giám sát WAL/log archive lag, backup age, KMS availability và revocation checkpoint.
- [ ] Có runbook xử lý dữ liệu bị mất ngoài RPO, gồm tác động session/token.
- [ ] Thử kịch bản mất một vùng, xóa nhầm, ransomware và hỏng backup.
- [ ] Audit kết quả restore, ghi nhận checkpoint/epoch/cutover và postmortem.
- [ ] Không chạy vòng Content QA của bước khác khi chỉ đang viết bài STEP 4.

## 30. Câu hỏi tự kiểm tra

**1. Vì sao sao lưu database token store không đủ để bảo đảm khôi phục an toàn?**

Vì bản sao có thể thiếu **revocation, refresh rotation, grant/client policy** đã thay đổi sau mốc snapshot. Dữ liệu nhất quán tại một thời điểm cũ chưa chắc tạo quyết định cấp quyền đúng tại thời điểm phục hồi.

**2. Token T bị revoke lúc 10:05, snapshot lúc 10:00. Sau restore T có được xem active không?**

Không được chấp nhận chỉ vì snapshot còn `revoked_at=null`. Cần replay revocation từ nguồn tin cậy hoặc vô hiệu cohort token liên quan khi không chứng minh được trạng thái mới.

**3. RPO và RTO khác nhau thế nào?**

RPO giới hạn lượng thay đổi dữ liệu có thể mất khi restore; RTO giới hạn thời gian gián đoạn dịch vụ được chấp nhận.

**4. Vì sao mất trạng thái refresh token rotation sau restore nguy hiểm?**

Vì AS có thể xem một refresh token đã tiêu thụ vẫn hợp lệ, tạo nguy cơ replay hoặc bỏ qua reuse detection.

**5. Có nên backup cache introspection `active:true` của RS để tăng tốc restart không?**

Thường không. Cache có thể tái tạo và sau restore cần bị invalidated/versioned; dùng cache cũ có thể chấp nhận token từng bị thu hồi.

**6. AS chỉ lưu HMAC(K1,T) và mất K1. DB backup còn nguyên có tra T được không?**

Không tính được lookup key tương ứng nếu không có K1. Cần bảo vệ vòng đời khóa và kế hoạch DR; không tự cho token qua khi lookup thất bại.

**7. Tại sao key và backup không nên lưu chung?**

Vì kẻ lấy được cả ciphertext lẫn key có thể giải mã dữ liệu. Phải bảo vệ key bằng cơ chế quyền độc lập.

**8. Replica online có thay backup không?**

Không. Lỗi xóa nhầm hoặc dữ liệu sai có thể lan tới replica; cần bản sao có version/PITR và khả năng chọn mốc khôi phục.

**9. Token hết hạn lúc 10:15, restore xong lúc 10:25 từ snapshot 10:00. Có được cho token hoạt động thêm 15 phút không?**

Không. `exp` vẫn là mốc tuyệt đối; AS/RS dùng thời gian hiện tại, không reset lifetime khi restore.

**10. Tại sao phải fence primary cũ?**

Để không có hai nguồn trạng thái khác nhau cùng nhận ghi và trả introspection; nếu có split-brain, cùng token có thể active ở một vùng và inactive ở vùng khác.

**11. Vì sao không thể chỉ dựa vào healthcheck sau restore?**

Vì database có thể truy vấn bình thường nhưng vẫn thiếu revocation/refresh events. Cần kiểm security behavior với token revoked, expired, pending và grant bị hủy.

**12. Nếu không có log thu hồi tin cậy sau snapshot, lựa chọn bảo thủ có thể là gì?**

Vô hiệu hóa một cohort token/grant/session có thể bị ảnh hưởng, nâng epoch đáng tin và yêu cầu cấp token hoặc đăng nhập lại. Điều này giảm availability nhưng tránh hồi sinh credential đã thu hồi.

## 31. Tài liệu tham khảo và hướng học tiếp

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): quan hệ client, AS, RS, access token, refresh token và grant.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bảo vệ bearer token và hành vi lỗi.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): ngữ nghĩa `active`, metadata, caller authorization và caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): thu hồi token và bảo vệ revocation endpoint.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): khuyến nghị về bảo vệ token, grant và refresh token rotation.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519.html): ý nghĩa thời gian `nbf`/`exp` khi đối chiếu với JWT.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): cách hạn chế token theo protected resource.
- [PostgreSQL Documentation — Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/current/continuous-archiving.html): khái niệm base backup/WAL/PITR của PostgreSQL.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): quản lý key/secret, rotation, least privilege và audit.
- [NIST SP 800-34 Rev. 1 — Contingency Planning Guide for Federal Information Systems](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final): nguyên tắc lập kế hoạch dự phòng, khôi phục và diễn tập.
- [NIST SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): vòng đời và quản trị khóa mật mã.

> **Ghi nhớ:** **Sao lưu token store là sao lưu khả năng đưa ra quyết định xác minh token một cách đúng và an toàn**, không chỉ chép bảng dữ liệu. Cần bảo vệ nhất quán token, grant, refresh family và sự kiện thu hồi; mã hóa backup, tách khóa và thử restore. Trọng tâm bảo mật là **không phục hồi quyền đã bị hủy**: nếu một snapshot cũ không thể chứng minh đã replay đủ revocation/refresh rotation, hệ thống phải có cơ chế fencing/invalidation hoặc fail closed trước khi phục vụ. **RPO/RTO, PITR, cache invalidation và restore drill** cùng quyết định chất lượng của kế hoạch sao lưu.
