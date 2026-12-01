# Kiểm tra tính đúng đắn, độ mới và khả năng truy cập dữ liệu

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao **dịch vụ hoạt động lại** không đồng nghĩa dữ liệu **đúng**, **đủ mới** và **truy cập được bởi người dùng hợp lệ**; phân biệt ba nhóm thuộc tính này trong việc xác nhận phục hồi dịch vụ.
- Chọn các **bất biến dữ liệu** (*invariants*), nguồn sự thật (*source of truth*), mốc đối soát và phép thử phù hợp cho dữ liệu đồng bộ, bất đồng bộ, cache, replica, read model, file và tích hợp bên ngoài.
- Đo độ mới theo **phiên bản/sự kiện nguồn, replication hoặc CDC lag, watermark, TTL và độ trễ hiển thị**; phân biệt dữ liệu mới với dữ liệu đơn thuần được trả nhanh, đồng thời tránh lỗi do clock skew hoặc sự kiện không phát sinh.
- Xác minh **khả năng truy cập** của các vai trò được phép, phân biệt false deny với expected deny, thử ranh giới tenant, chính sách bảo mật và đường tải dữ liệu end-to-end.
- Xây dựng **recovery gates** theo hành trình, cohort, SLI, hạn nghiệp vụ, cửa sổ đủ thời gian quan sát, tính toàn vẹn, quyền truy cập và trạng thái giao dịch còn tồn.
- Điều phối kiểm tra và phục hồi an toàn trong **Incident Command**, đưa ra thông báo đúng mức khi API đã khỏe nhưng dữ liệu còn thiếu/sai/cũ/khó truy cập, và chuyển bài học vào runbook, postmortem không đổ lỗi, diễn tập.

## 1. Vì sao dữ liệu là điều kiện phục hồi riêng?

Sau khi một dịch vụ đơn hàng gặp sự cố và được khởi động lại, gateway trả HTTP `200 OK`, các pods ở trạng thái `Ready`, CPU đã giảm. Tuy vậy:

- Khách vừa thanh toán thấy màn hình **“Chưa thanh toán”** vì bản đọc dữ liệu ở replica chậm cập nhật.
- Một số đơn được ghi trạng thái **CONFIRMED** dù provider vẫn chưa xác nhận kết quả cuối; có nguy cơ sai lệch giữa hai hệ thống.
- Người mua mở hóa đơn nhưng nhận `403 Forbidden` vì signer hoặc policy của object storage chưa được khôi phục đúng.
- Một nhân viên hỗ trợ có thể xem nhầm tài liệu thuộc tenant khác nếu ranh giới phân quyền bị nới để “chữa lỗi 403”.

Bốn sự kiện này không phải cùng một loại lỗi. Chúng lần lượt liên quan đến **độ mới**, **tính đúng đắn/ngữ nghĩa**, **khả năng truy cập hợp lệ** và **kiểm soát truy cập trái quyền**. Tỷ lệ HTTP 2xx cao ở gateway không đủ đo bất kỳ kết quả nào trong số đó.

Trong chương **Phục hồi dịch vụ** của **DEVOPS_INCIDENT_MANAGEMENT**, xác nhận khôi phục phải dựa trên tác động người dùng, tính toàn vẹn giao dịch, an toàn và sự ổn định. Mục đích của bài không phải chứng minh “mọi byte trong cơ sở dữ liệu đều chính xác tuyệt đối”, mà là xác định **những điều kiện dữ liệu trọng yếu cần được kiểm tra với bằng chứng đủ tin cậy** trước khi Incident Commander công bố trạng thái phục hồi.

> **Nguyên tắc:** “Có thể truy vấn được” không đồng nghĩa “dữ liệu đúng”; “dữ liệu đúng ở nguồn” không đồng nghĩa “người dùng đang nhìn thấy bản mới nhất”; và “một người tải được dữ liệu” không đồng nghĩa “mọi người đúng quyền đều tải được mà không lộ dữ liệu”.

### 1.1. Ba trục và ba câu hỏi

| Trục | Câu hỏi trọng tâm | Một ví dụ thất bại dù API trả 200 |
| --- | --- | --- |
| **Correctness – tính đúng đắn/toàn vẹn** | Giá trị, quan hệ, trạng thái và side effect có tuân theo hợp đồng nghiệp vụ không? | Payment đã thành công nhưng order ledger ghi sai hoặc một hoàn tiền bị ghi hai lần |
| **Freshness – độ mới** | Thông tin được người dùng thấy có phản ánh thay đổi nguồn trong độ trễ được phép không? | Trang đơn hiển thị trạng thái của 7 phút trước dù DB nguồn đã cập nhật |
| **Accessibility – khả năng truy cập hợp lệ/an toàn** | Người đủ quyền có đọc/dùng được dữ liệu đúng phạm vi, còn người sai quyền có bị chặn? | Seller hợp lệ gặp 403, hoặc seller B thấy hóa đơn shop A |

Ba trục **có quan hệ nhưng không thay thế nhau**. Read replica có thể chứa bản **đúng ở thời điểm cũ** nhưng không đạt SLA độ mới. Một tài liệu PDF hoàn toàn đúng vẫn vô dụng nếu người cần nó không tải được. Một API cho phép tải tài liệu nhanh nhưng trả tài liệu **sai tenant** là thất bại an toàn nghiêm trọng.

### 1.2. Không gộp “data recovery” vào “server up”

```mermaid
flowchart LR
    A[Người dùng và vai trò] --> G[Gateway / AuthN / AuthZ]
    G --> API[Business API]
    API --> DB[(Canonical writer / ledger)]
    DB --> CDC[CDC / event stream]
    CDC --> R[(Read replica / search index)]
    API --> Q[[Async queue]]
    Q --> W[Worker / reconciliation]
    W --> DB
    API --> O[(Document object storage)]
    R --> UI[View / search / dashboard]
    O --> DL[Authorized download]
    UI --> A
    DL --> A
```

Trong ví dụ này, writer có thể phục hồi trước CDC, replica, search index, worker, object storage và chính sách tải file. **Đường đi kỹ thuật khác nhau phục vụ những hành trình khác nhau**; một health check ở writer không chứng minh mọi nút trên sơ đồ đã khôi phục.

## 2. Hiểu đúng “tính đúng đắn”: không chỉ so hai bảng bằng nhau

### 2.1. Tính đúng đắn bao gồm những gì?

| Khía cạnh | Câu hỏi kiểm tra | Ví dụ |
| --- | --- | --- |
| **Integrity** | Dữ liệu có mất, trùng, sai khóa, sai quan hệ hay vi phạm constraint không? | Một logical order tạo hai dòng settlement |
| **Semantic correctness** | Trạng thái có phản ánh đúng luật nghiệp vụ và bằng chứng bên ngoài không? | Provider xác nhận từ chối nhưng order lại ghi PAID |
| **State transition** | Các bước thay đổi có theo state machine hợp lệ không? | Đơn CANCELLED lại chuyển DISPATCHED không có căn cứ |
| **Idempotency** | Cùng một logical operation có tạo side effect tối đa một lần theo hợp đồng không? | Retry sau timeout dẫn đến hai charges |
| **Authorization/integrity** | Actor đúng quyền có sửa đúng resource, có audit phù hợp không? | Seller shop B sửa đơn shop A |
| **Reconciliation** | Dữ liệu ở các hệ thống có được đối chiếu theo nguồn, thời điểm và khóa nghiệp vụ? | Payment provider ledger ↔ nội bộ ↔ order state |
| **Provenance** | Có biết dữ liệu được tạo từ nguồn nào, revision/snapshot nào, lúc nào? | Invoice hiển thị tổng tiền của phiên bản đơn cũ |

Một operation **bị từ chối đúng quy tắc** có thể là kết quả nghiệp vụ **đúng**, không phải lỗi kỹ thuật. Ví dụ provider từ chối thanh toán do không đủ tiền, order phải có trạng thái cuối thích hợp; không được đổi thành “PAID” để tăng tỷ lệ thành công.

### 2.2. Định nghĩa bất biến (*invariants*) trước khi đo

Một số bất biến minh họa cho hệ thống đơn hàng:

1. Mỗi **logical payment intent** không tạo nhiều charge thành công trái hợp đồng idempotency.
2. Trạng thái `PAID` phải có bằng chứng provider/ledger hợp lệ, không chỉ một HTTP response tạm thời.
3. Tổng tiền và tiền tệ trên hóa đơn phải khớp snapshot giao dịch đã được chấp nhận và các quy tắc làm tròn.
4. Một order thuộc đúng tenant/shop và chỉ principal đủ quyền mới được đọc/sửa.
5. Khi một event có khóa duy nhất đã xử lý thành công, retry không được tạo state transition trùng không hợp lệ.
6. Các kết quả **UNKNOWN** sau network timeout phải được đối soát, không tự ép thành `FAILED` hoặc `SUCCEEDED`.

**Hợp đồng nghiệp vụ phải quyết định** bất biến nào thực sự đúng. Ví dụ “một order không bao giờ có hai payment intents” có thể sai với nghiệp vụ cho phép đổi phương thức thanh toán; phải khóa vào đúng **logical intent và side effect** chứ không đặt một quy tắc quá rộng.

### 2.3. Chọn nguồn sự thật theo câu hỏi

“Source of truth” không phải lúc nào cũng là một bảng:

- **Payment final outcome:** có thể cần xác nhận từ provider và ledger theo hợp đồng; cache ứng dụng không đủ.
- **Order lifecycle:** canonical order state kết hợp event/audit xác định chuyển trạng thái.
- **Invoice content:** bản tài liệu/snapshot ký phát hành và business transaction tương ứng.
- **Search availability:** source catalog là nguồn cho sản phẩm, search index là bản dẫn xuất với ngưỡng chậm trễ.
- **User access:** identity provider, policy được duyệt, resource ownership và audit, không chỉ `role` nằm trong một log.

Khi hai nguồn bất đồng, **không tự chọn nguồn có tỷ lệ thành công cao hơn**. Cần ghi source, revision, timestamp, tính nhất quán và quy tắc phân xử. Trong incident có thể dùng trạng thái `UNKNOWN` để bảo toàn an toàn cho tới khi đối soát xong.

### 2.4. Những dấu hiệu không chứng minh correctness

- API trả 200/202.
- Một consumer đã ACK message.
- Replica đã kết nối lại với primary.
- CRC/checksum của file chỉ chứng minh bytes không đổi theo phép kiểm đó, **không chứng minh** file thuộc đúng người/đúng nghiệp vụ.
- Hai dashboard cùng một pipeline báo giống nhau.
- Không có duplicate lỗi trong logs đang mất dữ liệu.
- Một sample nhỏ không phát hiện vi phạm invariant.

Ngược lại, một **bằng chứng sai lệch thực** trong charge, tenant isolation hay trạng thái cuối có thể đủ để giữ hard gate không đạt, dù success rate trung bình cao.

## 3. Hiểu đúng “độ mới”: dữ liệu được cập nhật đến mốc nào?

### 3.1. Freshness không phải latency của một truy vấn

Một query có thể trả 200 trong **40 ms** nhưng nội dung là bản snapshot **10 phút trước**. Cần phân biệt:

- **Response latency:** thời gian để trả câu trả lời cho request.
- **Data age:** dữ liệu người dùng nhận được bắt nguồn từ revision/snapshot/sự kiện ở thời điểm nào.
- **Replication/CDC lag:** nguồn đã commit tới đâu và consumer/read model áp dụng tới đâu.
- **Visibility delay:** thời gian từ khi thay đổi nguồn thành công tới khi một actor hợp lệ có thể nhìn thấy thay đổi.
- **Business staleness budget:** mức trễ tối đa sản phẩm cho phép (ví dụ tình trạng đơn tối đa 120 giây).
- **Cache TTL:** thời hạn cache *có thể* giữ bản cũ; không đủ một mình bảo đảm giới hạn độ mới nếu invalidation, queue hoặc index lag thêm vào.

Ví dụ khách thanh toán lúc 14:10 và trạng thái nguồn đã xác nhận lúc 14:11, nhưng trang order status lúc 14:16 vẫn hiển thị `PENDING`. Truy vấn 50 ms **không giúp đạt freshness gate**.

### 3.2. Consistency model ảnh hưởng cách xác minh

| Tính chất/cam kết | Ý nghĩa cần kiểm tra | Ví dụ phục hồi |
| --- | --- | --- |
| **Strong/linearizable read** (nếu được bảo đảm) | Read sau một write đã commit phải phản ánh một thứ tự nhất quán phù hợp | Đọc nguồn writer/đường strong-consistency có kết quả mới |
| **Read-your-writes** | Cùng phiên/người dùng nhìn thấy thay đổi do mình tạo sau commit | Buyer vừa tạo đơn nhìn thấy đơn ngay dù replica chậm |
| **Monotonic reads** | Một người dùng không thấy trạng thái lùi về revision cũ giữa các lần đọc | Trang order từ CONFIRMED không nhảy lại PENDING vì đổi replica |
| **Eventual consistency** | Các bản sao có thể trễ nhưng cần hội tụ trong điều kiện và giới hạn sản phẩm quy định | Search index cập nhật sau source catalog |
| **Snapshot/report freshness** | Báo cáo phản ánh dữ liệu tới mốc chốt xác định | Tài chính xem báo cáo “as of 14:00”, không bị trình bày như realtime |

**Không mặc định tất cả hệ thống cam kết linearizability**. Với một sản phẩm chấp nhận cập nhật eventual, “dữ liệu đúng” có thể bao gồm bản cũ trong một độ trễ được phép; nhưng nếu vượt ngưỡng thì vẫn là suy giảm. Cần ghi rõ contract của từng hành trình.

### 3.3. Các loại timestamp phải được phân biệt

| Timestamp | Nơi tạo | Dùng để trả lời | Rủi ro |
| --- | --- | --- | --- |
| `event_time` | Khi sự kiện nghiệp vụ xảy ra hoặc được tạo | Thứ tự/ngữ nghĩa sự kiện | Clock skew, sự kiện đến muộn |
| `source_commit_time` | Khi write được commit ở nguồn | Từ lúc nào thay đổi nguồn có hiệu lực | Đồng hồ nguồn và timezone |
| `export_time` | Exporter/CDC phát thay đổi | Hệ thống truyền dữ liệu trễ ở đâu | Retry, buffering |
| `ingest_time` | Pipeline/index nhận được record | Độ trễ ingest | Không phải T0 nghiệp vụ |
| `applied_at` | Read model áp dụng event | Khi nào bản sao đã bắt kịp | Clock lệch với nguồn |
| `observed_at` | User/synthetic đọc và kiểm tra | Tác động hiển thị tới người dùng | Cache/CDN/permission khác nhau |

Không trừ hai timestamp từ **hai máy chưa đồng bộ** rồi tuyên bố lag chính xác vài mili-giây. Khi có thể, dùng **commit offset/LSN, sequence number, source watermark và applied watermark cùng hệ thống thứ tự**; dùng timestamp chỉ khi semantics và đồng hồ đủ tin cậy.

### 3.4. Watermark hữu ích hơn một ảnh chụp “replica connected”

Giả sử source event stream đã commit tới `sequence=12.500`, trong khi read model áp dụng đến `sequence=12.140`. Khoảng cách **360 events** cho biết nó chưa bắt kịp nhưng **không quy đổi trực tiếp ra giây** nếu tần suất sự kiện thay đổi. Muốn kiểm tra ngưỡng thời gian, cần biết mốc commit/snapshot tương ứng hoặc đo độ trễ hiển thị theo các events cụ thể.

```text
Source high watermark:  sequence 12.500
Applied watermark:      sequence 12.140
Difference:              360 events

Kết luận: read model CHƯA bắt kịp nguồn.
KHÔNG kết luận: read model trễ đúng 360 giây.
```

Nếu nguồn **không có event mới** trong 10 phút, `time() - last_applied_event_time` vẫn tăng, nhưng điều đó **không tự chứng minh replica bị lỗi**. Một heartbeat có watermark hoặc synthetic write/read an toàn (nếu được phép) giúp phân biệt “không có thay đổi” với “bản sao không hoạt động”.

### 3.5. Cách xác minh độ mới theo người dùng

Chọn một thay đổi nguồn có **commit/revision đã biết** trong test tenant, rồi xem khi nào đường đọc mà người dùng thật dùng nhìn thấy revision đó. Đối với production, ưu tiên quan sát event đang có hoặc synthetic được duyệt, không tự ghi giao dịch thật.

- Cùng actor ngay sau write → kiểm tra read-your-writes nếu contract yêu cầu.
- Actor khác có quyền → kiểm tra visibility sau replication/CDC/cache.
- Mobile app cũ và web → kiểm tra client cache, CDN, ETag và session behavior.
- Search/report → kiểm tra index/snapshot watermark; không lấy `HTTP 200` làm dấu hiệu đủ mới.
- Nếu có nhiều region/tenant → kiểm tra độ trễ ở **nhóm chịu tác động**, không trung bình toàn cầu.

**Một bản ghi không thay đổi** có thể nhìn vẫn “đúng”; để kiểm tra freshness phải dùng dữ liệu có mốc thay đổi phù hợp hoặc watermark đáng tin, không chỉ đọc các records bất động trong nhiều ngày.

## 4. Hiểu đúng “khả năng truy cập”: thành công đối với ai và ở lớp nào?

### 4.1. Accessibility gồm nhiều tầng

Một người dùng đủ quyền muốn tải hóa đơn cần đi qua:

```mermaid
flowchart LR
    U[Buyer được phép] --> L[Login / session / MFA]
    L --> A[API AuthZ + tenant/resource scope]
    A --> M[Metadata / invoice link]
    M --> S[Signer / KMS / object storage]
    S --> C[CDN / HTTPS download]
    C --> V[PDF đúng và đọc được]
```

Các thất bại có thể gồm:

- `401` do session/token không hợp lệ hoặc token cache chưa làm mới.
- **False deny** `403` với actor/tài nguyên thực sự được phép.
- Object storage signer dùng key cũ, URL hết hạn trước khi người dùng tải, KMS policy không giải mã được.
- File tồn tại nhưng object ACL/tenant mapping sai.
- URL truy cập được nhưng trả nhầm file hoặc file hỏng.
- File chỉ truy cập được ở nội bộ VPC, không dùng được từ mạng/ứng dụng khách.
- Backend 200 nhưng response latency/size vượt trải nghiệm chấp nhận.
- **False allow**: principal không đủ quyền tải được tài liệu của người khác.

Tách **availability** (đường có thể sử dụng) khỏi **authorization correctness** (người nào được phép). Không giải quyết false deny bằng việc nới policy vô hạn, sử dụng admin token cho mọi tài khoản hay bỏ qua tenant isolation.

### 4.2. Positive và negative tests phải đi cùng nhau

| Tình huống | Kỳ vọng hợp lệ | Nếu không đạt |
| --- | --- | --- |
| Buyer-A tải invoice của order A | Được phép, đúng nội dung, trong deadline | False deny/unavailable/wrong content |
| Buyer-B tải invoice của order A | Từ chối, không lộ metadata/file | False allow/security incident |
| Seller-ShopA xem đơn shop A theo quyền được cấp | Đúng dữ liệu và quyền | Lỗi truy cập hợp lệ |
| Seller-ShopB xem/sửa đơn shop A | Từ chối theo policy | Vi phạm tenant isolation |
| Finance read-only xem báo cáo org A | Đọc được, độ mới theo contract | Lỗi availability/freshness |
| Finance read-only sửa settlement | Từ chối, không side effect | Vi phạm phân quyền |
| Token cũ trước rollback / token mới sau rollback | Hành vi theo chính sách refresh/revocation | Lỗi cache/claim propagation |

Phép thử negative chỉ được thực hiện bằng **account, tenant và dữ liệu test được ủy quyền**. Không dò ID của khách hàng thật hoặc thử vượt quyền để “xác minh nhanh”. Nếu đã có dấu hiệu truy cập trái quyền thật, cần phối hợp quy trình xử lý bảo mật, bảo toàn chứng cứ và giới hạn ảnh hưởng.

### 4.3. HTTP error cần đọc theo ngữ nghĩa

Một yêu cầu bị `403` vì người dùng không có quyền có thể là **hành vi hệ thống đúng**. Ngược lại, `200` trả dữ liệu sai tenant là lỗi nghiêm trọng. Vì vậy:

- Với **positive accessibility SLI**, mẫu số gồm **những intents hợp lệ từ principal được phép**; false deny được tính là thất bại.
- Với **negative security gate**, đo kiểm tra từ chối đúng và **không có mutation/đọc trái quyền** trong phạm vi audit và tests.
- Không gộp hai mẫu số khác loại để có một “access success rate” làm đẹp dashboard.
- Không loại request của người được phép bị từ chối khỏi mẫu số chỉ vì chúng không qua AuthZ handler.

### 4.4. Tính đúng của quyền cũng phải ổn định qua rollback

Rollback ứng dụng hoặc khôi phục database có thể kéo theo role mapping/session policy ở các phiên bản khác nhau. Cần xác nhận **policy version/effective time**, token issuance time, cache TTL và những đường đi qua worker hay pre-signed URL. Không mặc định việc sign-in mới thành công có nghĩa session cũ cũng khỏe.

## 5. Chuyển ba trục thành recovery gates

### 5.1. Định nghĩa hành trình, cohort và ngưỡng trước khi xem kết quả

Một hợp đồng kiểm tra cần có:

1. **User journey:** khách đang làm việc gì, trạng thái cuối kỳ vọng.
2. **Principal và quyền:** ai được phép đọc/sửa, tenant nào, false allow/deny được xử lý ra sao.
3. **Logical operation:** đơn vị đếm không nhân lên bởi HTTP retries hoặc event deliveries.
4. **Canonical reference:** nguồn nào dùng xác minh correctness, version/offset nào.
5. **Freshness contract:** mức trễ được phép, snapshot/replica/index nào và cách đo.
6. **Accessibility contract:** actor đúng quyền có thực hiện được từ thiết bị/route thật không, deadline bao lâu.
7. **Điều kiện an toàn:** không charge/refund trùng, sai tenant, mất audit hoặc phá state machine.
8. **Cửa sổ và độ tin cậy:** số mẫu, cửa sổ trưởng thành, telemetry lag, phân nhóm và thời gian ổn định.
9. **Tồn đọng:** pending/unknown/retry/DLQ, owner và điều kiện bàn giao nếu chính sách cho phép.

**Ngưỡng ví dụ không phải tiêu chuẩn chung.** Business owner và IC chọn theo SLO, mức độ nghiêm trọng, dữ liệu/khả năng chịu lỗi của dịch vụ và ràng buộc an toàn, thay vì tự đặt 99% để “dễ pass”.

### 5.2. Mẫu recovery gate ba trục

| Gate | Đơn vị và kết quả | Ngưỡng minh họa | Điều kiện bổ sung |
| --- | --- | --- | --- |
| **Correctness/outcome** | Logical orders có trạng thái cuối được xác minh khớp nguồn nghiệp vụ trong 5 phút | ≥ 99% trên cohort đủ hạn | Không phát hiện side effect trùng/mất sai; unknown được đối soát |
| **Freshness** | Authorized order-state reads phản ánh revision nguồn theo visibility budget | ≥ 99% không vượt 120 giây | Mẫu phải chứa những bản ghi **có thay đổi**, kiểm tra watermark |
| **Accessibility** | Authorized invoice download intents trả **đúng tài liệu** trong 5 giây | ≥ 99% trên cohort có đủ mẫu | Không sai tenant, không lộ file cho người không đủ quyền |
| **Stability** | Các gates qua những cửa sổ liên tiếp sau phục hồi | 2 cohort 10 phút, ví dụ | Mỗi outcome đã đủ thời hạn và ingest lag |
| **Backlog/data integrity** | Tồn đọng/unknown, replay và audit an toàn | Theo policy | Không dùng DLQ làm “chỗ giấu” kết quả chưa xong |
| **Telemetry confidence** | Nguồn đếm đầy đủ, đủ mới và có đối chứng | Theo runbook | Không đọc no-data thành zero success/failure |

Nếu một trong các **hard safety gates** bị vi phạm, không công bố phục hồi đầy đủ dù cả ba tỷ lệ đều đạt. Một tỷ lệ trên nhiều hàng không được dùng để che một vi phạm tenant isolation hoặc duplicate charge.

### 5.3. Thành công kỹ thuật khác thành công người dùng

Ví dụ `GET /invoice/{id}` có 99,9% HTTP 200 nhưng chỉ 75% tài liệu **đúng, không hỏng, đúng quyền và tải thành công trong 5 giây**. Gate accessibility phải dùng điều kiện **đúng tài liệu và quyền**, không phải chỉ HTTP 200.

Tương tự, một order API có thể ghi `CONFIRMED` ngay cả khi payment provider chưa chắc kết quả: tính đúng phải đối soát **bên ngoài + nội bộ**, không chỉ đếm status field trùng với nhãn mong muốn.

### 5.4. Hai cửa sổ đủ hạn và các ngưỡng an toàn

Giả sử correctness deadline là 5 phút. Với cohort bắt đầu **14:55–15:05**, phải chờ ít nhất **15:10**, cộng thời gian ingest/audit được kiểm chứng, mới kết luận toàn bộ outcome đúng hạn. Trong lúc chờ, **guardrails bảo mật và duplicate side effects vẫn cần giám sát liên tục**; không đợi đủ cửa sổ mới phản ứng khi có dấu hiệu nguy hiểm.

Không có số lượng cửa sổ hay thời lượng chung cho mọi dịch vụ. Một chức năng ít traffic hoặc có nghiệp vụ kéo dài nhiều giờ có thể cần synthetic, báo cáo chưa đủ dữ liệu hoặc một chính sách xác nhận khác đã được duyệt.

## 6. Phép đo correctness và khoảng bất định

### 6.1. Không gọi mọi trạng thái chưa biết là sai

Với 1.000 logical orders hợp lệ đã đủ 5 phút để đánh giá:

- 992 đơn đã đối soát và **đúng kết quả cuối trong hạn**.
- 5 đơn đã xác định **không đạt** điều kiện đúng kết quả cuối trong hạn (trễ, failed theo contract hoặc mismatch đã xác minh).
- 3 đơn **UNKNOWN** vì chưa có bằng chứng cuối để phân loại.

Nếu mẫu số được kiểm chứng đầy đủ, ba nhóm không trùng, tỷ lệ hợp lệ nằm trong khoảng:

```text
Lower bound = 992 / 1000       = 99,2%
Upper bound = (992 + 3) / 1000 = 99,5%

Tỷ lệ đúng outcome trong hạn nằm trong [99,2%, 99,5%].
```

Đây là **khoảng giới hạn logic**, **không phải khoảng tin cậy thống kê**. Nếu gate tối thiểu là 99%, lower bound đạt **gate tỷ lệ** nhưng ba UNKNOWN vẫn cần owner và quy trình đối soát. Nếu trong ba UNKNOWN có payment timeout sau commit, không được tự replay bằng idempotency key mới.

### 6.2. Dữ liệu sai khác dữ liệu chưa đầy đủ

- **Mismatch đã xác minh:** provider ghi một trạng thái, canonical ledger ghi khác theo contract. Đây là correctness issue cần phân loại và xử lý.
- **Pending hợp lệ:** operation đang tiến hành, chưa quá deadline. Không đếm vào tập đã đủ hạn, cũng không ghi failed sớm.
- **Overdue pending:** đã quá deadline, chưa có final outcome. Theo SLI có thể là **not on-time** với độ tin cậy tương ứng, đồng thời trạng thái side effect có thể **UNKNOWN**.
- **Unknown due to missing telemetry:** nguồn không đủ để xác định state; không thể suy thành “không có lỗi”.
- **Known late:** đã có final outcome đúng nhưng muộn hơn deadline; không tính on-time, vẫn cần xem ảnh hưởng người dùng.

Một sự cố có thể vừa làm giảm correctness SLI theo hạn vừa để lại nguy cơ dữ liệu chưa được đối soát. Đừng nhập chung mọi vấn đề thành “DB corruption”; mô tả riêng kết quả, độ mới và thiếu bằng chứng.

### 6.3. Xác định mẫu số độc lập với lỗi

Nếu chỉ lấy những rows đã thành công từ read model để làm mẫu số, các operations **mất event** không được đếm và tỷ lệ sẽ cao giả. Mẫu số nên đến từ nguồn ghi nhận logical intents đủ tin cậy, xét đúng cohort/time, có cơ chế đối soát với ingress/audit. Không đếm retries, duplicate webhook hoặc multiple events thành nhiều logical orders.

Khi nguồn intent cũng thiếu, khoảng ở trên **không còn hợp lệ**. Ghi rõ mức bất định mẫu số, tìm nguồn đối chứng và giữ gate ở trạng thái **UNVERIFIED** thay vì bịa một tỷ lệ chính xác.

## 7. Quy trình phục hồi theo từng trục, không gây thêm rủi ro

### Bước 1. Xác định user impact và danh sách dữ liệu trọng yếu

IC ghi hành trình, vùng, vai trò/tenant, thời điểm T0, mức severity theo chính sách; phân loại **dữ liệu sai**, **dữ liệu cũ**, **không truy cập được** và **truy cập sai quyền**. Một customer-facing symptom có thể liên quan nhiều trục cùng lúc.

### Bước 2. Khoanh vùng source, derived data và đường truy cập

Vẽ đường writer → binlog/WAL/CDC → consumer → read model/cache/index → API/CDN → actor. Đánh dấu payment/provider, audit và object storage. Xác định nguồn nào là canonical cho từng field, nơi nào chứa bản dẫn xuất và tính nhất quán được cam kết.

### Bước 3. Kiểm tra chất lượng bằng chứng trước khi kết luận

Xem:

- Tử số, mẫu số logical operations, phân nhóm và thời gian.
- Event/commit/ingest/observed timestamps, clock skew và sampling.
- Source high watermark, applied watermark, dead-letter/retry, ingest lag.
- Business ledger, provider result, audit coverage và phép thử tenant.
- Config/role/feature flag version đã thực sự có hiệu lực.

Nếu logs/traces mất đúng lúc overload, không coi “không thấy mismatch” là bằng chứng không có mismatch. Các nguồn dùng chung collector có thể thất bại đồng thời.

### Bước 4. Đặt giả thuyết theo cơ chế và chọn phép kiểm tra an toàn

Ví dụ:

- **H1 – Writer sai dữ liệu:** nếu đúng, canonical state không khớp provider/audit; read model bắt kịp cũng sẽ đọc sai.
- **H2 – CDC/replica trễ:** canonical state đúng nhưng applied watermark tụt, các reads vẫn thấy revision cũ.
- **H3 – Quyền tải tài liệu sai:** object tồn đúng nhưng signer/ACL từ chối actor hợp lệ; negative test có thể còn chặn đúng.
- **H4 – Chỉ telemetry sai:** nguồn nghiệp vụ và synthetic thực khỏe, nhưng pipeline metric/query không đủ coverage.

Các giả thuyết **có thể cùng đúng**. Tập trung phép kiểm tra đọc có giới hạn và bằng chứng phân biệt, không tăng load production để chứng minh suy đoán.

### Bước 5. Chọn biện pháp giảm thiểu và dữ liệu cần bảo vệ

Có thể tạm hiển thị **“đang xác minh trạng thái thanh toán”** thay vì hiển thị `PAID` chưa chắc chắn; tắt một thao tác ghi rủi ro trong lúc đối soát; đọc từ nguồn đáng tin hơn trong phạm vi capacity cho phép; tạm hạn chế chức năng file nếu có rủi ro lộ chéo tenant.

**Không** tự ý tắt AuthZ, flush mọi cache, replay toàn bộ events, tăng worker vô hạn hoặc ghi đè canonical state chỉ để làm dashboard xanh. Mỗi can thiệp cần owner, phạm vi, lợi ích, tác dụng phụ, guardrails và rollback/compensation plan.

### Bước 6. Phục hồi pipeline theo thứ tự có căn cứ

Tùy hệ thống, có thể:

1. Xác minh writer/canonical ledger đã ổn định và **không mất committed writes** vượt cam kết.
2. Kiểm tra event log/CDC checkpoint và điều kiện resume an toàn.
3. Phục hồi read model/replica, xem watermark/lag, tránh reprocess gây side effect trùng.
4. Kiểm tra cache invalidation/TTL và khả năng đọc revision mới.
5. Sửa signer/ACL/KMS/policy đúng mức quyền, test authorized/unauthorized với fixtures.
6. Đối soát payment/orders/invoices tồn với nguồn thật; xử lý unknown theo idempotency.
7. Mở lại chức năng theo cohort/canary an toàn; theo dõi kết quả người dùng và tài nguyên.

Thứ tự thực tế có thể khác và cần tuân runbook. Không coi thao tác “rebuild index” hay “resume CDC” hoàn tất là bằng chứng người dùng đã thấy dữ liệu đúng.

### Bước 7. Kiểm tra ba gates theo cohort đã đủ hạn

Đo separately:

- **Correctness:** các logical operations có final state phù hợp canonical/provider/ledger và invariants.
- **Freshness:** những reads đủ điều kiện nhìn thấy revision/snapshot trong visibility budget.
- **Accessibility:** actor đúng quyền truy cập được đúng resource trong deadline, actor sai quyền vẫn bị từ chối và không có side effect.

Kiểm tra cohort/vùng/client/tenant chịu ảnh hưởng trước, rồi các nhóm liên quan để tránh tạo **spillover**. Nếu một gate chưa đủ bằng chứng, không gán HEALTHY.

### Bước 8. Đối soát phần tồn và xác nhận năng lực ổn định

Theo dõi pending/unknown, retry/DLQ, các event đã commit nhưng chưa materialize, invoice chưa tải được, trạng thái tiền tệ cần đối soát. Đánh giá capacity khi traffic bình thường trở lại; source-lag giảm chưa đủ nếu pipeline có thể tiếp tục tụt ở peak.

### Bước 9. Ghi quyết định, truyền thông và bàn giao

IC tổng hợp bằng chứng, hard gates, trạng thái từng cohort, T_effective và T_recovered. Communications lead công bố **phần nào đã khôi phục, phần nào còn thiếu**, không đánh đồng “API online” và “dữ liệu đã đúng/đủ mới/an toàn”. Những trường hợp còn tồn phải có owner, thời hạn, kênh hỗ trợ và điều kiện tái mở.

```mermaid
flowchart TD
    A[User thấy sai/cũ/không truy cập được dữ liệu] --> B[IC phân loại impact, role, cohort]
    B --> C[Map canonical source, replicas, CDC, cache, file và AuthZ]
    C --> D[Kiểm tra evidence quality / clocks / watermarks]
    D --> E[Giả thuyết & phép kiểm tra có phản chứng]
    E --> F[Giảm thiểu an toàn, bảo toàn dữ liệu]
    F --> G[Repair hoặc resume pipeline có kiểm soát]
    G --> H[Đo correctness + freshness + authorized access]
    H --> I{Có vi phạm safety/tenant/payment?}
    I -- Có --> S[Dừng, cô lập, đối soát và kích hoạt quy trình phù hợp]
    S --> E
    I -- Không --> J{Các gates đủ hạn và ổn định?}
    J -- Chưa --> K[Ghi DEGRADED hoặc UNVERIFIED, tiếp tục xử lý]
    K --> D
    J -- Đạt --> L[IC xác nhận phạm vi phục hồi, truyền thông, monitoring]
```

## 8. Truy vấn minh họa: đo mà không làm sự cố nặng hơn

Các tên metrics/tables sau **đều là ví dụ giả định**. Hệ thống thực phải xác định metric type, labels, quyền truy cập, sampling, semantics và retention. Truy vấn production cần phạm vi và chi phí giới hạn; tránh full scan, truy vấn cross-tenant trái quyền và xuất PII.

### 8.1. HTTP 5xx là tín hiệu sớm, không phải tính đúng dữ liệu

```promql
sum by (region) (
  rate(http_server_requests_total{
    service="orders-api", status_code=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (region) (
    rate(http_server_requests_total{service="orders-api"}[5m])
  ),
  1e-6
)
```

Một API 200 có thể trả state cũ hoặc sai. Nếu chuỗi 5xx **không tồn tại**, biểu thức có thể trả **no series**; không được tự chuyển thành zero khi chưa kiểm tra denominator, target health và observability coverage.

### 8.2. CDC và read model lag: nguồn, đích, heartbeat

```promql
# Gauge lag do pipeline đã tính đúng theo watermark/commit source:
max by (region, projection) (
  read_model_visibility_lag_seconds{
    service="order-read-model"
  }
)
```

```promql
# Counter event bị từ chối/không apply thành công, tên giả định:
sum by (region, projection) (
  rate(read_model_apply_failures_total[5m])
)
```

Một gauge `visibility_lag_seconds` phải có **định nghĩa chính xác** (mốc source nào và mốc applied nào). Nếu nó chỉ là `time() - last_seen_event_timestamp`, hệ thống ít event sẽ báo sai là trễ; nếu exporter bị chết, gauge có thể stale hoặc biến mất. Kết hợp source heartbeat/watermark, target health và phép thử visibility thực tế.

### 8.3. Authorized download success phải gắn đúng tài liệu

```promql
# Đếm các kết quả tải tài liệu đã kiểm tra đúng, không phải chỉ HTTP 200.
sum by (region, client_type) (
  increase(invoice_authorized_downloads_total{
    outcome="correct_document_within_deadline"
  }[10m])
)
```

Không tự chia counter này cho một counter request từ **cohort khác** để suy SLI. Trường hợp signed URL 200 nhưng trả file sai tenant phải là **safety incident**, không phải thành công. Đo riêng mẫu số logical download intents được phép; xem expired link retries và số tác vụ chưa rõ.

### 8.4. SQL minh họa đối soát trạng thái cuối

Giả sử bảng audit có một hàng mỗi **logical order**; kết quả `verified_final_within_deadline` đã được business reconciliation job kiểm tra dựa trên canonical ledger/provider contract, chứ **không phải cờ lấy từ read replica chưa đồng bộ**:

```sql
-- PostgreSQL-like pseudocode; bound parameters only.
-- :from_utc, :to_utc, :as_of_utc, :scope_id are approved.
SELECT
    COUNT(*) AS eligible_orders,
    COUNT(*) FILTER (
      WHERE verified_final_within_deadline = TRUE
    ) AS verified_correct_on_time,
    COUNT(*) FILTER (
      WHERE reconciliation_outcome = 'UNKNOWN'
    ) AS unknown_outcomes
FROM order_reconciliation_audit
WHERE approved_scope = :scope_id
  AND started_at >= :from_utc
  AND started_at < :to_utc
  AND started_at <= :as_of_utc - INTERVAL '5 minutes';
```

Giả định bắt buộc: `verified_final_within_deadline=TRUE` và `reconciliation_outcome='UNKNOWN'` **không giao nhau**, một row = một logical order, nguồn audit đủ đầy và deadline thật đúng 5 phút theo contract. Nếu 1 operation đã hoàn tất nhưng muộn, nó thuộc **known not-on-time**, không phải UNKNOWN. Phải xác định **mẫu số được ghi nhận độc lập với kết quả**, nếu không các operations mất event sẽ biến mất khỏi phép đo.

### 8.5. Dùng revision/offset thay vì chỉ thời điểm đọc

Ví dụ pseudocode cho một phép đối chiếu bounded:

```text
expected_source_revision = order_event_log.latest_committed_revision(order_id)
observed_read_revision   = order_read_model.revision_returned_to_actor(order_id)

Nếu observed < expected:
    read model chưa bắt kịp revision nguồn ở thời điểm kiểm tra.

Nếu observed == expected:
    bản đọc đã thấy revision đó, nhưng vẫn phải kiểm tra
    nội dung đúng, quyền truy cập và trạng thái nghiệp vụ cuối.

Nếu không có cách đối chiếu revision:
    ghi là chưa đủ bằng chứng, dùng watermark/ledger/audit phù hợp.
```

Đây chỉ là mô hình giải thích, không phải lệnh chạy trên hệ thống thật. Chỉ thử trong phạm vi có quyền; nếu revision được tạo ở nhiều nguồn hoặc có conflict resolution, quy tắc so thứ tự phải theo contract thực tế.

## 9. Phục hồi sau failover, replay và khôi phục từ bản sao lưu

### 9.1. RTO/RPO không phải bằng chứng toàn bộ dữ liệu đã đúng

- **RTO – Recovery Time Objective:** mục tiêu thời gian khôi phục chức năng/khả năng phục vụ đã định nghĩa. Không phải một “đồng hồ” tự xác minh correctness.
- **RPO – Recovery Point Objective:** mục tiêu mức dữ liệu có thể mất tính từ điểm khôi phục (theo quy định/thiết kế), thường biểu đạt theo thời gian. Không phải ngưỡng freshness mặc định của UI.
- **Freshness SLI:** độ trễ từ thay đổi nguồn tới lúc người dùng thấy đúng revision trên một đường đọc cụ thể.
- **Reconciliation completeness:** mức đối soát trạng thái cuối và side effects với nguồn thật.

Một hệ thống có RPO tối đa 5 phút không có nghĩa mọi read replica được phép trễ 5 phút trong vận hành bình thường. Cũng không có nghĩa backup phục hồi xong thì các writes sau checkpoint đã được đối soát; cần xác định những committed writes có tồn tại ở canonical store mới hoặc log có thể replay hay không.

### 9.2. Sau failover, cần kiểm tra điều gì?

| Vùng kiểm tra | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| **Writer election/fencing** | Có còn writer cũ nhận ghi hoặc split-brain không? | Cluster/fencing state và consistency controls |
| **Commit durability** | Những commits đã ACK trước failover có còn không? | Transaction/commit logs và bounded reconciliation |
| **CDC continuity** | Source offset/WAL/LSN và consumer checkpoint có khoảng trống hoặc duplicate không? | Stream offsets, producer/applied watermarks, DLQ |
| **Read replicas** | Mỗi reader theo region đã bắt kịp và có revision đúng? | Replication lag và targeted read visibility |
| **Caches/CDN** | Bản cũ có còn được phục vụ vượt TTL/contract không? | Cache version, purge/invalidation audit, client checks |
| **Object storage** | File tồn, đúng tenant, checksum/metadata và signer hoạt động? | Verified download + content/ownership checks |
| **Security** | AuthZ, session/keys/KMS và policy restore có giữ least privilege? | Positive/negative synthetic và audit |
| **Payment/provider** | Các kết quả “timeout sau commit” đã được đối soát? | Provider contract, idempotency ledger |
| **Observability** | Các nguồn đo có đủ coverage sau failover không? | Scrape/collector heartbeat, event counters, query freshness |

### 9.3. Vì sao replay hoặc rebuild có thể làm tình hình xấu hơn?

Nếu CDC consumer nhận lại một event, hệ thống **at-least-once delivery** có thể giao event lặp; handler cần idempotent hoặc guard theo event ID/operation ID. Nếu một event chứa side effect tài chính, không chạy lại bằng ID mới để “đảm bảo được xử lý”. Tương tự, rebuild search index có thể tạo tải lớn trên primary, làm DB lại quá tải ngay khi người dùng đang trở lại.

Trước khi replay, backfill hay rebuild:

1. Biết rõ source checkpoint và khoảng cần xử lý.
2. Phân biệt **dữ liệu thiếu** với **dữ liệu đã xử lý nhưng chưa hiển thị**.
3. Xác định sự kiện có side effect, idempotency/duplicate behavior.
4. Đánh giá dependency capacity, chọn bounded batch/rate limit.
5. Có owner, người phê duyệt, audit, guardrails, điều kiện dừng.
6. Đo applied watermark, business correctness/freshness, DLQ và tác động người dùng sau từng nấc.

Không dùng sự cố production đang diễn ra như môi trường thử nghiệm tùy tiện. Khi độ bất định cao, cô lập chức năng có nguy cơ làm sai dữ liệu và đối soát theo runbook thường an toàn hơn một replay diện rộng.

## 10. Case study giả định: API hồi phục nhưng trạng thái đơn cũ và hóa đơn không tải được

> **Toàn bộ tên hệ thống, mốc giờ, số liệu, thresholds và kết quả dưới đây là giả định đào tạo.** Chúng không đại diện cho SLO, mức severity hay chính sách chính thức của bất kỳ dịch vụ nào.

### 10.1. Kiến trúc và tiêu chí

Một nền tảng đơn hàng dùng:

```mermaid
flowchart LR
    B[Buyer app] --> G[API gateway + AuthZ]
    G --> W[(Canonical order writer)]
    W --> C[CDC stream]
    C --> R[(Order read model / cache)]
    G --> R
    W --> L[Payment reconciliation ledger]
    G --> S[Signed invoice URL service]
    S --> O[(Invoice object storage)]
    O --> B
```

Có ba hành trình/gates minh họa:

| Trục | Hành trình và điều kiện đúng | Gate ví dụ |
| --- | --- | --- |
| **Correctness** | Order mới có trạng thái cuối được đối soát nhất quán với payment ledger trong 5 phút | ≥ 99% logical orders đủ hạn trong 2 cửa sổ 10 phút |
| **Freshness** | Authorized order-state read thấy dữ liệu trong visibility budget 120 giây so với thay đổi canonical | ≥ 99% eligible reads có mốc source đáng tin |
| **Accessibility** | Buyer hợp lệ tải **đúng hóa đơn của mình** trong 5 giây | ≥ 99% authorized download intents |
| **Safety** | Không ghi nhận mới duplicate charges, unauthorized invoice access; reconciliation đầy đủ | Hard gate theo quy định, không đánh đổi |
| **Stability/coverage** | Đủ số mẫu theo vai trò/vùng và telemetry đáng tin | Hai cohort liên tiếp đã trưởng thành |

Các mức trên **chỉ là minh họa**. Correctness không có nghĩa “mọi payment đều thành công”; một trạng thái từ chối hợp lệ được đối soát nhất quán cũng là kết quả **đúng**. Gate về sai lệch dữ liệu hoặc quyền truy cập có thể đòi hỏi điều kiện chặt hơn tỷ lệ SLI.

### 10.2. Diễn biến và bằng chứng

**Bối cảnh giả định:** DB primary failover làm writer ngừng phục vụ ngắn, CDC consumer không resume đúng checkpoint; read model tiếp tục phục vụ bản cũ. Cùng lúc quá trình khôi phục hạ tầng làm signer/policy object storage thiếu quyền cho các **buyer hợp lệ**, khiến invoice bị false deny. Payment callbacks trong giai đoạn gián đoạn tạo một số outcome cần đối soát.

| Giờ (giả định) | Diễn biến | Điều được phép kết luận |
| --- | --- | --- |
| 13:40–13:50 | Canonical ledger, read model và invoice download đều gần baseline | Có nguồn so sánh |
| 14:01 | DB primary failover bắt đầu | Sự kiện kích hoạt ứng viên |
| 14:03 | Giao dịch mới bắt đầu timeout hoặc thiếu kết quả cuối | T0 tác động người dùng đầu tiên |
| 14:06 | CDC consumer bị kẹt ở checkpoint cũ; read model hiển thị trạng thái trễ | Nhánh lỗi freshness |
| 14:10 | Signer/policy lưu trữ sau khôi phục từ chối một số buyer hợp lệ | Nhánh lỗi accessibility; không được nới quyền mù quáng |
| 14:12 | Writer và API hoạt động lại, health probes xanh | Technical recovery, **chưa có đủ ba gates** |
| 14:18 | Support và business SLI xác nhận đơn cũ, invoice còn lỗi; IC điều phối | Đang khắc phục với hai nhánh điều tra |
| 14:24 | CDC resume từ checkpoint đã kiểm chứng; đo source/applied watermark | Đã can thiệp, chưa coi là dữ liệu đã bắt kịp |
| 14:29 | Sửa scoped signer/ACL với positive/negative tests ở test tenant | Đang phục hồi access an toàn |
| 14:32 | Reconciliation xử lý các payment outcomes chưa rõ bằng ledger/provider | Đang phục hồi correctness |
| 14:34 | Applied watermark tăng, backlog read model bắt đầu giảm | Đang phục hồi freshness |
| 14:35–14:45 | Chức năng cải thiện nhưng chưa đạt toàn bộ ngưỡng | Partial recovery |
| 14:45–14:55 | Cửa sổ Verify 1 cho ba trục | Chưa đủ hai cửa sổ và deadline |
| 14:55–15:05 | Cửa sổ Verify 2 | Đợi đúng hạn 5 phút + ingest |
| 15:12 | Cả hai cohort đủ hạn, audit/ACL/watermark đối chiếu, residual có kết quả | Đủ dữ kiện đề xuất khôi phục |
| 15:15 | IC xác nhận recovered trong phạm vi và truyền thông | T_recovered giả định |
| Sau 15:15 | Giám sát, bàn giao và postmortem không đổ lỗi | Không coi mọi cải tiến dài hạn đã xong |

**T0 được ghi 14:03** theo user impact, không phải 14:01 khi failover bắt đầu hay 14:18 lúc IC tiếp nhận. Khi tính MTTR theo chính sách, phải phân biệt technical recovery 14:12 với business/data recovery 15:15.

### 10.3. Bảng cohort và phép tính được kiểm tra

Mỗi cửa sổ là 10 phút, nhưng **mẫu số là ba tập logical intents khác nhau**:

- Correctness: **1.000** logical orders bắt đầu trong cửa sổ, đã đủ 5 phút để đối soát kết quả cuối.
- Freshness: **500** authorized order-state reads có mốc revision/sự kiện nguồn đủ tin cậy và đối chiếu được; dùng các nhóm có thay đổi gần đây, không chỉ records bất động.
- Accessibility: **250** authorized invoice download intents, mỗi intent xét kết quả đúng file/tenant và thời hạn 5 giây; retries không bị đếm thành intents mới.

| Cohort/cửa sổ | Đúng outcome ≤ 5 phút (n=1.000) | Đủ mới ≤ 120 giây (n=500) | Tải đúng file ≤ 5 giây (n=250) |
| --- | ---: | ---: | ---: |
| Baseline 13:40–13:50 | 996/1.000 = **99,6%** | 498/500 = **99,6%** | 249/250 = **99,6%** |
| Incident 14:10–14:20 | 810/1.000 = **81,0%** | 315/500 = **63,0%** | 155/250 = **62,0%** |
| Partial 14:35–14:45 | 981/1.000 = **98,1%** | 455/500 = **91,0%** | 240/250 = **96,0%** |
| Verify 1, 14:45–14:55 | 996/1.000 = **99,6%** | 497/500 = **99,4%** | 249/250 = **99,6%** |
| Verify 2, 14:55–15:05 | 995/1.000 = **99,5%** | 496/500 = **99,2%** | 249/250 = **99,6%** |

Đọc kết quả:

```text
Partial:
  Correctness  = 981 / 1000 = 98,1% < 99,0% (chưa đạt)
  Freshness    = 455 / 500  = 91,0% < 99,0% (chưa đạt)
  Accessibility= 240 / 250  = 96,0% < 99,0% (chưa đạt)

Verify 1:
  Correctness 99,6% ; Freshness 99,4% ; Accessibility 99,6%

Verify 2:
  Correctness 99,5% ; Freshness 99,2% ; Accessibility 99,6%

=> Cả ba gate TỶ LỆ đạt ở hai cửa sổ đã trưởng thành.
=> Safety, dữ liệu đối soát, role/tenant coverage và stability
   vẫn phải được kiểm tra riêng trước quyết định recovered.
```

**Không suy từ bảng rằng 190 operations ở hàng incident đã bị ghi dữ liệu sai:** 810 là số operations đã xác minh đúng và trong hạn; phần còn lại có thể gồm known late, mismatch hoặc UNKNOWN, cần phân loại. Tỷ lệ correctness ở đây là **SLI kết quả được xác minh đúng hạn**, không phải tỷ lệ “bytes không bị hỏng”. Với invoice, 249/250 success cũng không cho phép bỏ qua bất kỳ bằng chứng truy cập trái tenant nào.

### 10.4. Bằng chứng cơ chế cho từng trục

**Correctness:**

- So business ledger của logical order với provider callback/status theo hợp đồng và audit tại nguồn, không lấy trạng thái cache làm canonical.
- Trong ví dụ có **18 payment outcomes cũ** từ giai đoạn lỗi cần đối soát; đến 15:12, cả 18 có kết quả đã xác minh và không có thao tác thu tiền trùng mới trong phạm vi kiểm tra.
- Những orders hoàn thành trễ vẫn được ghi rõ là late đối với SLI on-time, không chuyển chúng thành thành công đúng hạn.

**Freshness:**

- Source watermark đã tiến trong lúc applied watermark của read model đứng từ 14:06; sau 14:24 applied tiếp tục tăng và tới các cửa sổ Verify thì visibility tests đạt ngưỡng.
- Đo cả mốc source revision và kết quả user-facing; chỉ thấy consumer “RUNNING” không đủ.
- Kiểm tra client cache/CDN nếu app vẫn hiển thị bản cũ dù read model đã bắt kịp.

**Accessibility:**

- Test buyer hợp lệ tải được đúng hóa đơn qua đường sử dụng thật; thử buyer từ tenant test khác **bị từ chối** và không nhận nội dung.
- Sửa signer/ACL đúng phạm vi và ghi policy effective time. Không bật public-read để chữa 403.
- Audit không phát hiện mới hành vi truy cập trái tenant trong phạm vi và cửa sổ được kiểm tra; điều này **không chứng minh tuyệt đối** không có lỗ hổng ngoài phạm vi.

### 10.5. Ma trận ba trục theo thời gian

| Trục/trạng thái | 14:12 API up | 14:52 partial (cohort 14:35–14:45) | 15:12 verified |
| --- | --- | --- | --- |
| Canonical writer/API | UP | UP | UP |
| Order correctness/outcome | UNVERIFIED/DEGRADED | 98,1%, chưa đạt | Đạt hai cohorts và audit |
| Read-model freshness | STALE | 91,0%, chưa đạt | Đạt hai cohorts, watermark phù hợp |
| Authorized invoice access | FALSE DENY | 96,0%, chưa đạt | Đạt hai cohorts và negative tests |
| Unauthorized access | Chưa có đủ bằng chứng | Đang thử chính sách an toàn | Không ghi nhận false allow trong scope được duyệt |
| Legacy payment unknown | Chưa đối soát | Đang xử lý | 18/18 đã đối soát, không còn UNKNOWN trong nhóm này |
| Full data recovery | **Chưa** | **Chưa** | Có cơ sở để IC xét recovered |

Hàng “14:52 partial” dùng số liệu **cửa sổ 14:35–14:45** sau khi logical orders cuối cửa sổ đủ hạn 5 phút (14:50) và nguồn audit có thêm độ trễ ingest giả định 2 phút. Vì vậy **14:52 là mốc đánh giá hậu kiểm cho cohort**, không phải ảnh chụp số liệu đã biết tại 14:40. Trong incident thật, phải ghi mốc quan sát **sau khi cửa sổ đủ hạn và ingest lag**, còn thông báo trước đó chỉ dùng tín hiệu và operations đã trưởng thành.

### 10.6. Thông báo theo mức xác minh

**14:14 – API phục hồi kỹ thuật, dữ liệu chưa đủ xác minh:**

> Các API đơn hàng đã tiếp nhận yêu cầu trở lại sau thay đổi hạ tầng. Tuy nhiên, một số trạng thái đơn có thể hiển thị chậm, việc tải hóa đơn đang bị từ chối với một số người dùng hợp lệ, và đội đang đối soát các kết quả thanh toán trong thời gian gián đoạn. Chúng tôi chưa xác nhận phục hồi dữ liệu hoàn toàn.

**14:38 – Đang phục hồi:**

> Hệ thống đồng bộ trạng thái đơn đã hoạt động trở lại và độ trễ dữ liệu đang giảm; chính sách tải hóa đơn đã được điều chỉnh theo phạm vi được phép. Một số giao dịch cũ vẫn cần đối soát và các chỉ số người dùng chưa đạt đủ cửa sổ xác minh. Đội tiếp tục giám sát quyền truy cập, độ mới và tính đúng dữ liệu.

**15:15 – Phục hồi theo chính sách của ca:**

> Các hành trình đối soát trạng thái đơn, xem dữ liệu cập nhật và tải hóa đơn hợp lệ đã đáp ứng tiêu chí phục vụ trong các cửa sổ đã xác minh. Những giao dịch từng có kết quả chưa rõ đã được đối soát trong phạm vi ảnh hưởng, và các kiểm tra an toàn truy cập theo kế hoạch không phát hiện vấn đề mới. Incident Commander xác nhận phục hồi dịch vụ trong phạm vi đã công bố và tiếp tục giám sát tăng cường.

Không tiết lộ nội dung thanh toán, order IDs, tài liệu khách hàng, token hay cấu hình bảo mật nhạy cảm trong thông báo công khai.

## 11. Những bẫy khó trong ba phép kiểm

### 11.1. Một bản ghi đúng về nội dung nhưng sai về thời điểm

Một trang xem trạng thái đơn có thể hiển thị một trạng thái **từng đúng tại T−10 phút**. Nếu sản phẩm cam kết trạng thái mới trong 2 phút, nó vi phạm freshness gate dù không có lỗi parse hay trùng tiền. Ghi rõ đó là **stale data**, không vội coi canonical database bị sai.

### 11.2. Dữ liệu cập nhật rất mới nhưng lại sai

Read model có thể bắt kịp source mỗi giây nhưng source đã ghi logic sai, ví dụ đóng tiền nhầm trạng thái hoặc áp dụng mapping tenant lỗi. Freshness tốt không chứng minh correctness; cần kiểm tra invariants và reconciliation với nguồn nghiệp vụ đáng tin.

### 11.3. Dữ liệu đúng và mới nhưng người dùng không đọc được

Một signed URL hết hạn trước khi người dùng tải file, KMS policy sai hoặc session cũ giữ role claim lỗi có thể tạo false deny. Cần đo **authorized user end-to-end access**, không chỉ database read success. Không sửa bằng cách làm tài liệu public.

### 11.4. Dữ liệu dễ truy cập nhưng sai người

Một response 200 đưa file đúng bytes cho **sai tenant** là vi phạm nghiêm trọng. Đây không phải thất bại nhỏ bị bù bằng 99,9% accessibility. Tách hard security gate khỏi tỷ lệ truy cập hợp lệ.

### 11.5. Replica tụt lag rồi lại tụt ở peak

Sau khi consumer được phục hồi, applied watermark đuổi kịp lúc traffic thấp. Nếu throughput xử lý event nhỏ hơn tốc độ event mới khi peak, freshness lại xuống. Recovery phải xét **headroom và stability**, không chỉ điểm backlog về 0.

### 11.6. Index rebuild làm mất tính đầy đủ tạm thời

Khi rebuild, một số tài liệu có thể chưa được index, làm tìm kiếm không trả kết quả dù source có. Query thành công với empty result không phải là kết quả người dùng đúng. Cần kiểm tra coverage và quyền truy cập, không coi 200 search là toàn bộ đã phục hồi.

### 11.7. Unknown outcome sau timeout

Một payment timeout có thể đã commit tại provider. Gửi lại với key mới có thể thu hai lần. Cho phép trạng thái UNKNOWN với owner và reconciliation an toàn tốt hơn việc “điền cho đủ 100% dữ liệu”.

### 11.8. Độ mới giả do clock skew hoặc không có sự kiện

Nếu source ghi event time sai, độ mới tính bằng timestamp có thể âm hoặc lớn bất thường. Nếu không có event mới, age của event cuối tăng mà replica vẫn khỏe. Dùng revision/offset, watermark, heartbeat và phép kiểm visibility có nguồn mốc rõ.

### 11.9. Một nguồn đo mất đồng thời với dịch vụ

Khi collector bỏ logs do quá tải, “không thấy lỗi permission/mismatch” không có giá trị phản chứng mạnh. Kiểm tra dropped records, ingest lag, business ledger, provider audit và kiểm thử có phạm vi độc lập.

### 11.10. Tỷ lệ tổng che cohort nhỏ rủi ro cao

Nếu phần lớn traffic đọc catalog ở region B tốt còn người dùng thanh toán tại region A bị dữ liệu cũ, tỷ lệ data read chung có thể gần 100%. Chọn gates cho **nhóm thực bị ảnh hưởng**, không chỉ toàn dịch vụ.

## 12. Mẫu runbook: hợp đồng xác minh dữ liệu sau incident

Mẫu YAML sau là **tài liệu đào tạo**, không phải cấu hình production:

```yaml
service: order-platform
purpose: "TRAINING_ONLY"
incident_scope:
  region: "region-A"
  journeys:
    - order_final_state
    - order_status_read
    - invoice_download
  roles:
    - "buyer"
    - "support_scoped"
measurement:
  unit: "logical operation / authorized read intent"
  source_of_truth: "canonical ledger + approved provider audit"
  time_source: "event/commit UTC; ingestion lag tracked separately"
  require_mature_outcomes: true
  denominator: "verified independent eligible intents by cohort"
  unknown_outcomes: "separate; never auto-success"
gates:
  correctness:
    min_verified_on_time: "99.0%"
    deadline: "5 minutes"
    invariants:
      - "no new duplicate charge"
      - "ledger/provider reconciliation complete in scope"
  freshness:
    min_within_budget: "99.0%"
    visibility_budget: "120 seconds"
    evidence: "source/applied watermark + updated-entity reads"
  accessibility:
    min_authorized_success: "99.0%"
    deadline: "5 seconds"
    positive_test: "correct invoice to authorized buyer"
    negative_test: "cross-tenant access denied without side effect"
  stability:
    windows: "2 consecutive mature 10-minute cohorts"
    traffic: "representative and capacity safe"
  observability:
    condition: "fresh, complete evidence or approved alternate"
  residual:
    condition: "pending, DLQ and unknown reconciled or owned by policy"
safety:
  do_not_bypass_authz: true
  no_unbounded_replay: true
  payment_idempotency_required: true
decision:
  approver: "Incident Commander under local policy"
  if_fail: "DEGRADED/UNVERIFIED/UNSAFE, continue mitigation"
  if_pass: "recovered in declared scope + enhanced monitoring"
```

Những ngưỡng 99%, 120 giây, 5 giây và hai cửa sổ chỉ là ví dụ. Khi tạo runbook thật, phải điền **định nghĩa SLI, data owner, business owner, security owner, ngưỡng riêng của từng hành trình và phương án xử lý vi phạm hard gate**.

### 12.1. Mẫu bảng chứng cứ trước quyết định của IC

| Gate | Bằng chứng cần lưu | Trạng thái được ghi |
| --- | --- | --- |
| Correctness | Logical cohort, reconcile audit, invariant results, unknown | PASS/FAIL/UNVERIFIED |
| Freshness | Source/applied watermark, updated-entity visibility, TTL/cache | PASS/FAIL/UNVERIFIED |
| Authorized access | Positive role/tenant test, real-user download success, client coverage | PASS/FAIL/UNVERIFIED |
| Unauthorized access | Negative tests, audit, không side effect | PASS/FAIL/UNVERIFIED |
| Pending & data integrity | Legacy operations, idempotency, DLQ, owner | PASS/FAIL/OWNED FOLLOW-UP theo policy |
| Stability/telemetry | Các cửa sổ đủ hạn, headroom, collector/ingest health | PASS/FAIL/UNVERIFIED |
| IC decision | T_effective, T_recovered, người duyệt, phạm vi và thông báo | APPROVED/NOT APPROVED |

**Không dùng “UNVERIFIED” thay cho “PASS”.** Khi thiếu bằng chứng và không có giải pháp kiểm chứng thay thế đáng tin, quyết định phục hồi đầy đủ cần chờ hoặc thu hẹp **phạm vi công bố** một cách minh bạch theo chính sách.

## 13. Incident Command: trách nhiệm, quyết định và giao tiếp

| Vai trò | Trách nhiệm trong phục hồi dữ liệu |
| --- | --- |
| **Incident Commander (IC)** | Chốt phạm vi/severity, cho phép thay đổi có guardrails, phân cấp mức chắc chắn, xác nhận gates và mốc recovered |
| **Business/Data owner** | Định nghĩa bất biến, final outcome, ngưỡng freshness và cách đối soát |
| **Database/Storage SME** | Kiểm tra writer, commit durability, replica/CDC offset, object integrity, recovery path |
| **Payment/Integration SME** | Đối soát external outcomes, idempotency và callback/retry an toàn |
| **Identity/Security SME** | Xác minh AuthN/AuthZ, tenant isolation, signer/KMS/ACL, negative tests và audit |
| **SRE/Observability** | Business SLI, latency, lag/watermarks, dữ liệu thiếu, alerts và nhóm bị ảnh hưởng |
| **Operations/Remediation lead** | Thực hiện resume/backfill/flag/ACL fix theo quyền hạn, guardrails và rollback |
| **Communications lead** | Thông báo đúng trạng thái các hành trình, những hạn chế còn tồn và hướng dẫn khách |
| **Scribe/Timeline owner** | Ghi T0, T_apply, T_effective, kết quả gates, residual và quyết định |

### 13.1. Tách bốn mốc cần báo cáo

- **T0:** người dùng bắt đầu bị ảnh hưởng bởi dữ liệu sai/cũ/khó truy cập.
- **T_technical_up:** API, writer hoặc hạ tầng bắt đầu hoạt động trở lại.
- **T_data_verified:** tất cả chứng cứ correctness, freshness, access và an toàn cần thiết đã đủ.
- **T_recovered/T_close:** IC xác nhận theo chính sách và bàn giao/đóng incident.

Không dùng thời điểm “DB failover complete” làm T_recovered nếu read replica, invoice signer và pending payment chưa khôi phục. Nếu chỉ một hành trình đã phục hồi, ghi rõ **partial recovery**.

### 13.2. Khi một trục đạt nhưng trục khác chưa

| Tình trạng | Thông điệp trung thực |
| --- | --- |
| Writer/API lên, CDC còn trễ | “Tiếp nhận đã khôi phục; một số dữ liệu hiển thị còn chậm.” |
| Read model mới, ledger chưa đối soát | “Thông tin cập nhật đang được hiển thị, nhưng một số kết quả giao dịch còn đang xác minh.” |
| Dữ liệu đúng/mới, invoice download false deny | “Trạng thái đơn đã khôi phục; tải tài liệu còn hạn chế với một nhóm người dùng.” |
| SLI cao nhưng phát hiện cross-tenant access | “Đội đang xử lý rủi ro truy cập dữ liệu theo quy trình bảo mật; chưa xác nhận phục hồi an toàn.” |
| Tất cả tỷ lệ đạt, còn unknown có owner | “Đã đạt các tiêu chí phục vụ trong phạm vi; các trường hợp còn cần đối soát được quản lý theo chính sách.” |

Không công bố “không có dữ liệu nào bị mất” chỉ dựa trên việc không tìm thấy log lỗi; một kết luận loại trừ mất dữ liệu cần bằng chứng về commit durability, backfill/reconciliation và phạm vi kiểm tra.

## 14. Postmortem không đổ lỗi và cải tiến phòng ngừa

Postmortem cần giải thích **vì sao API xanh trước khi dữ liệu đáng tin**, thay vì dừng ở “người trực quên kiểm tra replica”. Những câu hỏi hữu ích:

1. Vì sao failover phục hồi writer nhưng CDC không tự resume an toàn từ checkpoint?
2. Vì sao alert chỉ đo `up`/5xx chứ không có source/applied watermark và user-visible freshness?
3. Vì sao chính sách object storage signer bị thay sai quyền khi hạ tầng được phục hồi?
4. Vì sao business outcome và payment status thiếu nguồn đối soát đủ sớm?
5. Có phải đội đồng nhất `200 OK` với kết quả dữ liệu đúng/mới?
6. Vì sao chưa có owner/residual queue cho những outcomes chưa rõ sau timeout?
7. Sự thiếu dữ liệu telemetry có làm kết luận phục hồi sớm hơn thực tế không?
8. Có thể thay đổi runbook, permissions, synthetic và canary thế nào để lỗi tương tự bị phát hiện trước?

### 14.1. Mẫu ghi hồi cứu phục hồi dữ liệu

```text
Incident / user journey / severity:
Affected roles, tenants, regions, client versions:
T0 / T_detect / T_technical_up / T_data_verified / T_recovered:
Canonical sources, read models, CDC and relevant checkpoints:
Invariants, payment/ledger reconciliation, unknown outcomes:
Freshness contracts, source/applied watermarks, cache/TTL:
Authorization/tenant tests, file access, signer/ACL versions:
Business SLI numerator, denominator, maturity and sampling:
Decisions, guardrails, T_apply / T_effective, rollback options:
Residual operations / DLQ, owners, communication:
Uncertainty and alternative hypotheses:
Action items, owners, validation and game day:
```

### 14.2. Hành động cải tiến có cách kiểm chứng

| Lỗ hổng | Hành động | Cách kiểm định |
| --- | --- | --- |
| Writer khỏe nhưng read model cũ | Alert CDC high/applied watermark, user-visible freshness SLI | Diễn tập dừng consumer nhưng API vẫn xanh |
| Bỏ sót commits khi failover | Commit durability/reconciliation runbook, checkpoint verification | Failover simulation staging với đối soát event offsets |
| Payment timeout sau commit | Provider/ledger idempotency và unknown handling | Test timeout-after-commit không gây charge trùng |
| Signed URL/ACL sai sau rollback | Config contract test và positive/negative tenant tests | Test buyer hợp lệ tải được, buyer khác bị chặn |
| Chỉ dùng 5xx làm recovery | Ba gates đúng/mới/truy cập vào incident dashboard | Game day API 200 nhưng read model stale |
| Cache/CDN cũ | Revision-aware invalidation, TTL/staleness budget rõ | Cập nhật test record và đo visibility theo client |
| Log/trace thiếu lúc overload | Collector/ingest coverage, business audit independent | Mất telemetry một phần, vẫn biết user impact |
| Backfill gây DB overload | Bounded replay, rate limit, capacity guardrails và owner | Load test staging, đo retry/DLQ và đầu ra |
| Không phân biệt các mốc phục hồi | Timeline có T_technical_up và T_data_verified | Review incident thực, đối chiếu thông điệp công khai |

### 14.3. Game day “API xanh, dữ liệu chưa đúng”

Một buổi diễn tập **chỉ trong sandbox/staging hoặc phạm vi được phê duyệt rõ**:

1. Cho gateway và DB writer trở lại trạng thái khỏe sau một failover giả lập.
2. Dừng consumer CDC; read model tiếp tục trả 200 với revision cũ.
3. Cho một test buyer mở invoice với signer ACL sai, tạo false deny; negative test cross-tenant vẫn phải bị chặn.
4. Tạo vài logical payment operations có timeout-after-commit giả lập, không dùng tiền thật.
5. Yêu cầu đội phân biệt correctness, freshness, access, đặt gates và nguồn kiểm chứng.
6. Cho đội khôi phục CDC từ checkpoint được duyệt, theo dõi watermark, tránh replay side effect trùng.
7. Sửa signer/ACL theo least privilege và kiểm tra quyền hai chiều với fixtures.
8. Đối soát payment unknown trong test ledger, xác minh không duplicate.
9. Chỉ tuyên bố phục hồi khi hai cửa sổ outcome đã trưởng thành, các security/data hard gates đạt.
10. Viết status update và postmortem không đổ lỗi, chốt owner các action items.

Không chủ động gây lỗi production, quét dữ liệu khách thật, bỏ AuthZ hoặc replay thanh toán ngoài quy trình được cấp quyền.

## 15. Checklist trực on-call trước khi xác nhận phục hồi dữ liệu

- [ ] Đã định nghĩa **hành trình và người dùng bị ảnh hưởng**, không chỉ HTTP/API health.
- [ ] Đã phân biệt **correctness, freshness, accessibility** và trạng thái từng trục.
- [ ] Có source of truth/ledger/contract rõ cho từng trường dữ liệu quan trọng.
- [ ] Đã kiểm tra state machine, idempotency, duplication, loss, tenant ownership và audit.
- [ ] Những payment/provider outcomes không rõ được giữ UNKNOWN và có đối soát an toàn.
- [ ] Có baseline và nguồn độc lập để kiểm tra canonical vs derived data.
- [ ] Tử số/mẫu số đo **logical operations** hoặc authorized read intents đúng định nghĩa.
- [ ] Các cohort đủ deadline, source và ingest time được phân biệt, telemetry đủ tin cậy.
- [ ] Đã dùng revision/commit offsets/watermarks hoặc phép test visibility phù hợp để đo độ mới.
- [ ] Đã kiểm tra CDC/replica/cache/CDN/index không còn phục vụ bản vượt staleness budget.
- [ ] Query nhanh/200 không được dùng thay cho freshness hoặc correctness.
- [ ] Actor đúng quyền đọc/tải được đúng dữ liệu trong deadline và từ đường truy cập thật.
- [ ] Actor không đủ quyền vẫn bị chặn; không có false allow hoặc sai tenant trong phạm vi kiểm chứng.
- [ ] Không có thay đổi AuthZ/KMS/ACL nới quyền thiếu phê duyệt để chữa false deny.
- [ ] Tồn đọng ready/in-flight/retry/DLQ và payment unknown có kết quả hoặc owner theo policy.
- [ ] Các gates theo cohort/region/role đã đạt đủ stability windows và workload đại diện.
- [ ] Đã xem cache TTL, session/token cũ, signer lifetime và khả năng rollback safe.
- [ ] Có bằng chứng headroom cho replay/backfill và nguồn dữ liệu khi traffic tăng trở lại.
- [ ] IC đã ghi T0, T_technical_up, T_data_verified, T_recovered và nguồn xác minh.
- [ ] Communications lead mô tả đúng **phần đã khôi phục và giới hạn còn tồn**, không nói quá.
- [ ] Những lỗ hổng được chuyển thành runbook, dashboard, test và postmortem không đổ lỗi.

## 16. Bài tập tự kiểm tra và gợi ý

**Bài 1 – API đã lên.** DB writer và API `/health` đều xanh, nhưng app vẫn hiển thị trạng thái đơn 7 phút trước. Có thể nói data recovered không?

**Gợi ý:** Chưa nếu visibility budget nhỏ hơn 7 phút. Kiểm tra read model, CDC high/applied watermark, cache và đường client. Tách technical up khỏi freshness gate.

**Bài 2 – Correct hay fresh?** Search index bắt kịp source mỗi giây, nhưng nguồn đã ghi sai tenant ID vào invoice. Gate nào không đạt?

**Gợi ý:** Correctness và hard security/data integrity không đạt. Freshness tốt không chứng minh dữ liệu đúng hay được phân quyền chính xác.

**Bài 3 – Fresh hay accessible?** Invoice PDF đúng và mới trong object storage, nhưng buyer hợp lệ nhận 403. Cần kiểm tra gì?

**Gợi ý:** Accessibility/false deny: signer, KMS/ACL, token/session, URL expiry, tenant-resource scope và đường tải thực. Không nới policy cho public access.

**Bài 4 – Unauthorized access.** Buyer B tải được invoice của buyer A vì signed URL cho phép đọc chéo tenant. Nếu 99,9% yêu cầu tải đúng, có thể recovered không?

**Gợi ý:** Không. Đây là false allow, hard security gate không đạt. Cần xử lý an toàn theo chính sách và kiểm tra audit, không dùng tỷ lệ tốt để bù.

**Bài 5 – Đếm event hay thời gian.** Source offset 12.500, applied 12.140. Read model chậm bao nhiêu?

**Gợi ý:** Kém source 360 events theo hệ thứ tự đó; chưa biết số **giây**. Cần event-time/watermark hợp lệ hoặc visibility test để quy đổi.

**Bài 6 – Không có event mới.** `time()-last_event_timestamp` bằng 600 giây khi hệ thống không có thay đổi trong 10 phút. Replica chắc chắn lỗi?

**Gợi ý:** Không. Có thể không có event mới. Dùng heartbeat, source high watermark, applied offset và synthetic visibility test được phép.

**Bài 7 – Tính khoảng logic.** Có 1.000 logical orders, 992 verified-correct-on-time, 5 known not-on-time, 3 unknown. Xác định khoảng tỷ lệ.

**Gợi ý:** Lower = 99,2%; upper = 99,5%. Gate tỷ lệ 99,0% đạt bằng lower bound nhưng unknown vẫn cần đối soát và safety gate.

**Bài 8 – Đọc bảng ba trục.** Giai đoạn partial có correctness 981/1000, freshness 455/500 và accessibility 240/250. Với ngưỡng 99% cả ba, có thể recovered không?

**Gợi ý:** Không. Tương ứng 98,1%, 91,0%, 96,0%; tất cả thấp hơn 99%, chưa kể kiểm tra an toàn dữ liệu và cửa sổ ổn định.

**Bài 9 – Hai cửa sổ đã đủ hạn.** Verify 1/2 cùng đạt ba tỷ lệ nhưng đến 15:05 mới kết thúc cửa sổ cuối, correctness deadline 5 phút và ingest lag khoảng 2 phút. Khi nào có thể chốt đầy đủ outcome?

**Gợi ý:** Khoảng 15:12 nếu độ trễ ingest và audit được xác minh theo giả định. Không tuyên bố recovered tại 15:05; vẫn theo dõi hard guardrails liên tục.

**Bài 10 – Timeout sau commit.** Provider đã có thể thu tiền, ứng dụng thấy timeout; người trực định retry bằng key mới để làm order thành công. Có an toàn không?

**Gợi ý:** Không. Outcome chưa rõ cần kiểm tra provider/ledger và idempotency; key mới có thể tạo charge trùng. Không ép unknown thành success/fail.

**Bài 11 – Rebuild index.** Một lệnh rebuild hoàn tất, query search 200 nhưng trả thiếu nhiều sản phẩm trong cohort mới. Kết luận?

**Gợi ý:** Chưa đạt completeness/correctness hoặc freshness tùy contract. Kiểm tra applied watermark, index coverage, product visibility và nguồn dữ liệu, không chỉ HTTP 200.

**Bài 12 – Queue ready = 0.** Sau backfill, ready queue trống nhưng DLQ có 200 events và 30 invoice statuses chưa xác minh. Có thể tuyên bố dữ liệu đủ đúng không?

**Gợi ý:** Không chỉ từ queue ready. Phải phân loại DLQ, in-flight, reconciliation audit, logical statuses; không replay mù quáng.

**Bài 13 – RTO và RPO.** RTO là 30 phút, RPO là 5 phút. Có nghĩa UI được phép hiển thị dữ liệu chậm 5 phút trong vận hành bình thường không?

**Gợi ý:** Không. RPO về mục tiêu mất dữ liệu tại recovery point, RTO về thời gian khôi phục theo định nghĩa; freshness phải có contract/SLI riêng.

**Bài 14 – Quyền và tải file.** Signed URL trả 200 cho người mua hợp lệ, nhưng file thuộc order của khách khác. Kết quả accessibility thành công?

**Gợi ý:** Không. Đúng bytes/tenant/resource là một phần điều kiện thành công; đây là lỗi correctness/authorization, có thể nghiêm trọng hơn false deny.

**Bài 15 – Không có dữ liệu.** Một dashboard báo 0 mismatches khi collector ngừng ingest 10 phút. Đây có phải phản chứng mạnh cho lỗi dữ liệu?

**Gợi ý:** Không. No-data khác zero; kiểm tra collector/heartbeat, sampling, audit/ledger nguồn độc lập, không công bố pass khi không có coverage.

**Bài 16 – Bản cập nhật trạng thái.** Viết lại “Dịch vụ đã hoàn toàn bình thường” khi API và writer khỏe nhưng read model chậm, invoice download còn 403 cho một số buyer.

**Gợi ý:** “API và nguồn ghi đơn hàng đã hoạt động trở lại. Tuy nhiên, một số trạng thái đơn hiển thị chậm và một nhóm người dùng chưa tải được hóa đơn. Đội đang khôi phục đồng bộ dữ liệu và chính sách truy cập, đối soát các giao dịch còn thiếu kết quả; chưa xác nhận phục hồi đầy đủ.”

**Bài 17 – Postmortem.** Trong ca API xanh nhưng replica cũ và signer sai, hãy đề xuất hai hành động đo được.

**Gợi ý:** Đặt user-visible freshness SLI với source/applied watermark alert và test consumer restart/failover; bổ sung contract test signer/ACL với positive/negative tenant cases sau rollout/rollback, có owner và tiêu chí game day.

---

**Ghi nhớ:** **Kiểm tra tính đúng đắn, độ mới và khả năng truy cập dữ liệu** là ba phần riêng biệt của **phục hồi dịch vụ**. API hoạt động, writer nhận giao dịch và dashboard 5xx xanh vẫn có thể cùng tồn tại với **trạng thái sai, bản đọc cũ hoặc quyền truy cập lỗi/nguy hiểm**. Hãy kiểm tra bất biến và đối soát theo nguồn, đo visibility bằng revision/watermark, thử truy cập đúng/sai quyền bằng dữ liệu test được phép, đánh giá business SLIs theo cohort đủ hạn và giữ hard safety gates. Incident Commander chỉ xác nhận phục hồi trong **phạm vi được chứng minh**, bàn giao tồn đọng an toàn và dùng postmortem không đổ lỗi để cải tiến runbook, alert và diễn tập.

