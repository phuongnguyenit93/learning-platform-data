# Policy evaluation cost — Chi phí đánh giá chính sách phân quyền

> **Chương:** Performance  
> **Học phần:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — nắm nền tảng phân quyền theo **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**; phân biệt xác thực với quyết định cấp quyền; thực hành RBAC, ABAC, quyền cấp đối tượng và tenant, thực thi ở server, quản lý chính sách, kiểm toán và kiểm thử lỗ hổng truy cập.

Mỗi request vào một API riêng tư phải được kiểm tra quyền. Tuy nhiên, khi dịch vụ tăng từ vài chục lên hàng nghìn request mỗi giây, việc lấy role, đọc ACL, tải thuộc tính ABAC, gọi Policy Decision Point (PDP) và ghi audit có thể tạo ra độ trễ đáng kể. **Policy evaluation cost** là tổng chi phí tài nguyên và thời gian để có **một quyết định phân quyền đáng tin cậy và thực thi nó đúng nơi**.

Ví dụ: endpoint `GET /reports` lấy 50 báo cáo. Nếu ứng dụng gọi PDP qua mạng riêng cho từng báo cáo, mỗi lần tốn vài mili giây, độ trễ có thể tăng mạnh. Nhóm phát triển có thể muốn bỏ bước kiểm tra từng đối tượng để nhanh hơn, nhưng điều đó mở đường cho BOLA/IDOR hoặc rò rỉ giữa các tenant. Cách tối ưu đúng là **đổi phương thức đánh giá và truy vấn**, không bỏ ranh giới bảo mật.

Bài học trình bày mô hình chi phí, những điểm nghẽn thường gặp, kỹ thuật đo lường và các chiến lược giảm chi phí mà vẫn giữ nguyên tính đúng đắn của quyết định `allow`/`deny`.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân rã chi phí một yêu cầu phân quyền thành xác minh danh tính, chuẩn bị thuộc tính, tải dữ liệu, đánh giá policy, giao tiếp mạng và thực thi kết quả.
2. Giải thích vì sao một policy đơn giản vẫn có thể chậm do truy vấn ACL, gọi dịch vụ thuộc tính hoặc N+1 authorization.
3. So sánh PDP nhúng trong tiến trình với PDP từ xa theo độ trễ, khả năng mở rộng và yêu cầu nhất quán chính sách.
4. Áp dụng batching, index, query filtering, memoization và caching đúng phạm vi **subject–action–resource–context**.
5. Đo p50/p95/p99, throughput, số lần gọi PDP, cache hit rate, CPU, memory và độ trễ thu hồi quyền.
6. Kiểm thử tối ưu hiệu năng mà không bỏ qua role, tenant, ACL, ABAC, quyền đối tượng, audit và nguyên tắc **fail-closed**.

## 2. Phân biệt chi phí đánh giá policy với toàn bộ latency API

Trong một kiến trúc điển hình:

```text
Client
  -> API xác thực token
  -> PEP chuẩn bị subject, action, resource, context
  -> Lấy role/ACL/thuộc tính cần thiết
  -> PDP đánh giá policy
  -> PEP áp decision (tenant, row/column scope, obligations)
  -> Database hoặc object storage
  -> Trả response và ghi audit
```

**Policy Decision Point (PDP)** quyết định `allow`, `deny` hoặc kết quả lỗi/không xác định theo chính sách. **Policy Enforcement Point (PEP)** chặn hoặc cho phép luồng thao tác và thực thi phạm vi dữ liệu. PDP có thể nằm cùng tiến trình ứng dụng hoặc là dịch vụ riêng.

Về mặt phân tích, thời gian đi qua đường kiểm tra quyền có thể được tách:

\[
T_{\text{authz}} \approx
T_{\text{principal}} +
T_{\text{attributes}} +
T_{\text{policy}} +
T_{\text{transport}} +
T_{\text{enforcement}}
\]

Đây là mô hình gần đúng cho **đường tuần tự**. Nếu các thành phần chạy song song, có cache hoặc được gộp trong cùng truy vấn, không thể cộng tất cả thời gian một cách máy móc. Thời gian xử lý request tổng thể còn gồm truy vấn nghiệp vụ, serialization, network tới client và các công việc khác.

| Thành phần | Ví dụ chi phí | Dấu hiệu |
|---|---|---|
| **Principal / token** | Xác minh JWT, introspection, tải membership | Token validation/identity lookup chậm |
| **Policy input** | Truy xuất role, ACL, resource metadata, ABAC attributes | Nhiều DB query hoặc dịch vụ thuộc tính |
| **Policy evaluation** | So sánh rule, duyệt quan hệ, đánh giá biểu thức | CPU hoặc số bước eval tăng |
| **Transport** | Gọi PDP qua mạng, TLS, serialization | p95 tăng khi PDP xa hoặc mạng bận |
| **Enforcement** | Áp filter tenant, row/column scope, obligations | Query khó tối ưu, tải dư dữ liệu |
| **Audit/observability** | Ghi sự kiện, trace, metrics | Log đồng bộ chặn request |

Không nên tối ưu một hàm `hasRole()` chạy trong microsecond trong khi phần lớn thời gian nằm ở 20 lần truy vấn ACL tuần tự.

### 2.1. Định nghĩa phạm vi phép đo

Trước khi tuyên bố “policy evaluation mất 8 ms”, cần xác định con số đó đo cái gì:

- **Evaluation only:** PDP đánh giá biểu thức với dữ liệu đầu vào đã sẵn sàng.
- **Authorization decision end-to-end:** chuẩn bị input, đọc thuộc tính, gọi PDP, nhận quyết định.
- **Authorization enforcement end-to-end:** toàn bộ đường quyết định và thực thi (lọc dữ liệu, nghĩa vụ).
- **API response time:** request hoàn chỉnh, gồm công việc nghiệp vụ.

Các số liệu phải có nhãn thống nhất. So sánh local engine (đã có input trong bộ nhớ) với remote PDP (phải gọi DB) mà không phân định phạm vi là không công bằng.

## 3. Những yếu tố quyết định chi phí

### 3.1. Số request và số đối tượng cần kiểm tra

Một request đọc đúng một object thường chỉ cần một hoặc vài quyết định. Một request list có thể yêu cầu **hàng trăm quyết định theo đối tượng** nếu hệ thống xử lý từng row riêng biệt.

Ví dụ giả định: API lấy 50 report và thực hiện 50 lời gọi PDP **tuần tự**, mỗi lời gọi mất trung bình 4 ms khi đo ở điều kiện lý tưởng. Chỉ phần này đã xấp xỉ `50 × 4 ms = 200 ms`. Nếu có batch API xử lý toàn bộ trong một round trip, độ trễ có thể giảm đáng kể, nhưng còn phụ thuộc số rule và thuộc tính cần tải.

Đừng ngầm xem batch là an toàn: **mỗi phần tử vẫn phải có quyết định riêng** và việc xử lý kết quả không được gộp `allow` của phần tử A cho phần tử B.

### 3.2. Độ phức tạp của policy

| Mô hình | Điều gì có thể gây tốn kém | Hướng tối ưu |
|---|---|---|
| **RBAC** | Nhiều role/group, role hierarchy, quyền kế thừa | Biên dịch/chuẩn hóa role hiệu lực, index membership |
| **ABAC** | Nhiều thuộc tính và điều kiện, thuộc tính phải lấy từ dịch vụ ngoài | Chỉ lấy thuộc tính cần thiết, batch lookup, snapshot tin cậy |
| **ACL** | Danh sách grant lớn hoặc query mỗi object | Index theo tenant/resource/subject/action, batch ACL |
| **Relationship-based** | Duyệt đồ thị nhóm, kế thừa, quan hệ nhiều cấp | Index/giới hạn traversal, query được tối ưu cho graph |
| **Policy engine dạng rule** | Quét nhiều rule, biểu thức lặp, dữ liệu đầu vào lớn | Tổ chức rule, precompute phần bất biến, profile engine |
| **Context-sensitive** | MFA freshness, risk, thời gian, network, approval | Lấy từ nguồn tin cậy, tránh cache quyết định vượt hạn context |

Độ phức tạp biểu thức trên giấy không đủ mô tả chi phí. Một rule có phép so sánh đơn giản nhưng cần đọc remote service 30 ms có thể chậm hơn hàng trăm phép so sánh trên dữ liệu đã có trong bộ nhớ.

### 3.3. Kích thước input và phạm vi tài nguyên

Đưa toàn bộ JSON báo cáo, danh sách hàng nghìn item hoặc toàn bộ hồ sơ khách hàng vào PDP làm tăng serialization, memory, network và bề mặt lộ dữ liệu. Thông thường PDP chỉ cần metadata liên quan: tenant, owner, classification, ACL references, action và context. Phải cân bằng với tính đúng đắn: **không được bỏ thuộc tính thật sự ảnh hưởng quyết định** chỉ để input gọn.

### 3.4. Cold start, cache miss và thay đổi policy

Một service vừa khởi động có thể chưa tải policy hoặc chưa có cache. Khi cập nhật policy, cache input/compiled policy có thể bị làm mới; tải đột biến đúng lúc đó làm tail latency cao. Benchmarks chỉ đo tình trạng đã warm cache không phản ánh đầy đủ vận hành.

## 4. Kiến trúc PEP/PDP và chi phí trao đổi

```mermaid
flowchart TD
    U[Client request] --> API[API + PEP]
    API --> A[Chuẩn bị principal, action, resource, context]
    A --> L{PDP ở đâu?}
    L -->|Nhúng trong process| E[Local policy engine]
    L -->|Service riêng| N[Network call tới remote PDP]
    N --> R[Remote policy engine]
    E --> D{Decision}
    R --> D
    D -->|Deny hoặc lỗi không xác định| X[Từ chối an toàn]
    D -->|Allow cùng data scope/obligations| Q[PEP áp filter và nghĩa vụ]
    Q --> DB[Đọc/ghi dữ liệu được phép]
```

### 4.1. PDP nhúng (in-process)

**Ưu điểm:** loại bỏ network round trip tới PDP; dễ giảm latency cho các quyết định cần gọi nhiều lần; có thể dùng cache policy đã biên dịch trong bộ nhớ.

**Đánh đổi:** cần phân phối policy và version tới nhiều process; cập nhật/thu hồi có thể đến không đồng đều; tăng CPU/memory ở ứng dụng; phải kiểm tra mọi instance đều dùng policy hợp lệ. Nếu một instance chưa cập nhật rule deny, tối ưu local trở thành rủi ro cấp quyền sai.

### 4.2. PDP từ xa (centralized)

**Ưu điểm:** quản trị policy tập trung; dễ đặt giới hạn/giám sát và triển khai thống nhất theo thiết kế; có thể có service chuyên dụng, batch API và cache thuộc tính chia sẻ.

**Đánh đổi:** thêm network, serialization, retry/timeout và phụ thuộc độ sẵn sàng. Nhiều request song song có thể quá tải PDP; một outage của PDP có thể làm các thao tác riêng tư bị từ chối an toàn.

### 4.3. Sidecar hoặc library

Một sidecar trên cùng host có thể giảm độ trễ mạng so với dịch vụ ở vùng xa, nhưng vẫn có IPC/serialization và vấn đề đồng bộ policy. Library giảm chi phí transport nhưng có thể yêu cầu update phiên bản ứng dụng và policy bundle.

**Không có lựa chọn tốt tuyệt đối.** Phải đo với khối lượng truy cập thực tế, số rule, nguồn thuộc tính, yêu cầu thu hồi và loại thao tác. Chuyển remote sang local nhưng làm mất khả năng áp chính sách mới kịp thời không phải tối ưu hợp lệ.

## 5. Phân tích bottleneck bằng trace và chi phí truy vấn thuộc tính

Giả sử trace cho một request:

```text
GET /reports/report_57
  verify_token             1.2 ms
  load_membership          3.5 ms
  load_resource_metadata   2.4 ms
  load_acl                 9.6 ms
  remote_pdp               5.8 ms
  database_read           12.5 ms
  response_serialization   1.1 ms
```

Những số trên chỉ là **dữ liệu minh họa**, không phải benchmark chuẩn. Từ trace có thể thấy `load_acl` và `database_read` là nơi nên đo sâu trước khi điều chỉnh số lượng biểu thức policy.

### 5.1. N+1 authorization

Mẫu gây tốn kém:

```ts
// MÃ GIẢ: N object => N lần đọc ACL và N lần gọi PDP.
for (const report of reports) {
  const acl = await aclStore.getForReport(report.id);
  const decision = await pdp.check({
    subject, action: "reports:read", resource: report, acl
  });
  if (decision.allow) visible.push(report);
}
```

Với danh sách lớn, giải pháp tốt hơn thường là **lọc theo scope từ database**, **batch ACL lookup**, **batch PDP evaluation** hoặc phối hợp các phương án. Song không nên lấy toàn bộ dữ liệu của mọi tenant rồi lọc ở client hoặc chỉ lọc sau pagination; count, facet và cursor có thể rò rỉ thông tin.

### 5.2. Index và cardinality

Các index cần khớp mẫu truy vấn thật. Ví dụ với ACL theo resource:

```sql
-- Ví dụ schema giả định order_read_grants(tenant_id, order_id, user_id, can_read)
CREATE INDEX idx_order_grants_subject
ON order_read_grants (tenant_id, user_id, order_id);
```

Index giúp tăng tốc tìm grant của subject trong tenant nhưng cũng có chi phí cập nhật và lưu trữ. Thiết kế cuối cùng phải dựa trên query plan, cardinality, loại database và điều kiện truy vấn cụ thể; không có index duy nhất luôn tối ưu.

Nên đo số query/authorization, tỷ lệ cache hit, thời gian từng nguồn attribute và số lần truy vấn lặp cùng key. Cần chú ý `role`, `ACL`, `tenantMembership`, `policyVersion` có thể đến từ các nguồn với mức độ nhất quán khác nhau.

## 6. Pushdown điều kiện quyền vào truy vấn dữ liệu

Nếu một policy có thể chuyển thành điều kiện truy vấn an toàn, database có thể lọc **trước khi** phân trang và tổng hợp, giảm tải PDP trên từng row.

Ví dụ nghiệp vụ: analyst A được xem report trong tenant A thuộc các khu vực được phân công, với một số ACL riêng. Query minh họa:

```sql
SELECT r.id, r.title, r.classification
FROM reports AS r
WHERE r.tenant_id = $1
  AND (
    r.owner_id = $2
    OR r.region_id = ANY($3::text[])
    OR EXISTS (
      SELECT 1
      FROM report_read_grants AS g
      WHERE g.tenant_id = r.tenant_id
        AND g.report_id = r.id
        AND g.user_id = $2
        AND g.can_read = TRUE
    )
  )
ORDER BY r.created_at DESC, r.id DESC
LIMIT $4;
```

**Giới hạn quan trọng:** query trên chỉ đúng nếu chính sách thực sự cho phép owner, khu vực hoặc grant là các điều kiện đủ sau khi đã kiểm tra những điều kiện bắt buộc khác như trạng thái subject, scope `reports:read`, phân loại dữ liệu và MFA. Nếu rule còn phụ thuộc context `restricted`, truy vấn phải đưa điều kiện đó vào hoặc kiểm tra bổ sung **trước khi trả dữ liệu**.

Không được “tối ưu” bằng cách bỏ qua điều kiện khó biểu diễn bằng SQL. Nếu không thể biểu diễn an toàn toàn bộ policy, có thể dùng query prefilter để giảm candidates rồi kiểm tra phần còn lại bằng PDP; cách làm này đòi hỏi thiết kế pagination và counts chính xác, tránh trả tổng số/metadata của các đối tượng bị từ chối.

### 6.1. Count, pagination và scope

Sai lầm:

```text
SELECT all tenant reports LIMIT 50
  -> PDP kiểm tra từng report
  -> giữ lại 12 report
  -> trả total=5000
```

Kết quả có thể làm lộ tổng số report ngoài phạm vi và tạo trang rỗng hoặc thiếu dữ liệu. Với danh sách có phân quyền từng đối tượng, nên:

1. Mô tả **authorized query scope** theo tenant, action, ACL, ABAC và context.
2. Áp scope vào query hoặc index **trước** count, sort, pagination.
3. Khi có chính sách không đẩy xuống query được, dùng giải pháp pagination được thiết kế lại để không lộ/không hứa counts thiếu cơ sở.
4. Kiểm thử dữ liệu user cùng tenant nhưng ACL khác, cũng như tenant khác.

Việc đánh giá quyền trên tập ID trong một request batch có thể hữu ích cho **batch get/update**; không thể tự động thay thế bài toán phân trang truy vấn có phân quyền.

## 7. Batching và song song hóa quyết định

### 7.1. Batch evaluation

Thay vì gửi 50 request tới PDP, API có thể gửi một yêu cầu chứa danh sách resource kèm action và context đã xác minh:

```json
{
  "subjectId": "user_42",
  "tenantId": "tenant_A",
  "action": "reports:read",
  "resourceIds": ["r_1", "r_2", "r_3"]
}
```

PDP trả kết quả **theo từng resource**:

```json
{
  "decisions": [
    {"resourceId": "r_1", "allow": true},
    {"resourceId": "r_2", "allow": false},
    {"resourceId": "r_3", "allow": true}
  ]
}
```

Đây là hợp đồng minh họa, không phải API chuẩn của mọi PDP. Khi nhận kết quả, PEP phải ánh xạ theo **resource ID duy nhất đã yêu cầu**, kiểm tra kết quả đầy đủ, không có duplicate/unknown ID, không dựa vào thứ tự mảng nếu giao thức không cam kết thứ tự.

### 7.2. Rủi ro và giới hạn của batch

- **Mỗi resource có policy riêng:** không dùng `allow=true` cho phần tử đầu tiên để cho cả mảng.
- **Batch update:** cần xác định all-or-nothing hoặc per-item results; phần tử bị từ chối không được phát sinh side effect.
- **Độ lớn batch:** batch quá lớn tăng memory, payload, tail latency và khả năng quá tải. Cần giới hạn kích thước và backpressure.
- **Context khác nhau:** không gộp các quyết định phụ thuộc MFA, tenant, người dùng hoặc action khác nhau vào một cache/decision chung.
- **Partial failure:** nếu thiếu decision cho bất kỳ resource, resource đó không được mặc định `allow`.
- **Quyền sau batch:** nếu ACL bị đổi trước lúc cập nhật dữ liệu, có thể cần version/transaction/revalidation để tránh TOCTOU.

### 7.3. Song song hóa

Song song hóa lời gọi attribute service hoặc PDP có thể giảm thời gian chờ khi các lời gọi độc lập, nhưng **tăng số tác vụ đồng thời** và áp lực lên các dịch vụ. Dùng concurrency limit, timeout, circuit breaker và load shedding phù hợp.

Công thức gần đúng `N × T` cho xử lý tuần tự không còn đúng khi chạy đồng thời: latency có thể tiến gần độ trễ của lời gọi chậm nhất trong một đợt, cộng overhead, nhưng tải tài nguyên và p99 có thể tăng mạnh nếu không giới hạn số lời gọi.

## 8. Caching chính sách, thuộc tính và quyết định

Cache thường là cách giảm chi phí rất hiệu quả, nhưng **cache quyết định `allow` có thể giữ quyền cũ sau khi ACL hoặc role bị thu hồi**.

| Loại cache | Lợi ích | Rủi ro và yêu cầu |
|---|---|---|
| **Policy bundle/compiled policy** | Giảm parse/compile lặp lại | Phải cập nhật phiên bản và phân phối rule mới |
| **Membership/role/attribute** | Giảm query tới identity/attribute provider | Thuộc tính cũ làm PDP tính sai quyền |
| **ACL/relationship lookup** | Giảm số truy vấn đối tượng | Sai tenant/object/grant hoặc quyền bị thu hồi |
| **Authorization decision** | Tránh đánh giá cùng request nhiều lần | Cache `allow` sai key, sống quá lâu |
| **Response/data cache** | Giảm DB và serialization | Cache hit bỏ qua PEP, rò rỉ giữa user/tenant |

### 8.1. Thiết kế decision cache key

Một cache key có thể có các thành phần:

```text
authz:
  tenant_A:user_42:reports.read:report_57:
  policy_v8:entitlement_v23:acl_v11:context_bucket
```

Tùy chính sách, key cần phân biệt **subject, action, resource, tenant, các thuộc tính ngữ cảnh ảnh hưởng quyết định và policy/ACL/role version**. Quyết định cho `reports:read` không được tái dùng cho `reports:export`; quyết định report A không dùng cho report B.

Không lưu token thô, secret hoặc PII không cần thiết vào key. Nếu các yếu tố ngữ cảnh như MFA, rủi ro hoặc thời gian thay đổi nhanh, có thể **không cache quyết định** mà chỉ cache policy bundle hoặc dữ liệu ít nhạy cảm.

### 8.2. TTL và thu hồi quyền

Giả sử `allow` có TTL 60 giây nhưng role bị thu hồi sau 1 giây; nếu API chỉ dựa trên cache, người dùng có thể còn quyền gần 59 giây. Nếu role cache 5 phút và decision cache 60 giây, độ trễ thu hồi có thể vượt 60 giây do các tầng dữ liệu lỗi thời.

Biện pháp thường cần phối hợp:

1. Policy/ACL/entitlement version hoặc epoch đáng tin cậy.
2. Event-driven invalidation đáng tin, xử lý retry/duplicate/mất event.
3. TTL cứng theo yêu cầu bảo mật và hạn session/MFA/grant còn lại.
4. Revalidation ở hành động có hậu quả cao.
5. Kiểm thử cache hit sau khi quyền bị thu hồi, kể cả khi PDP hoặc Redis lỗi.

TTL dương **không tự bảo đảm thu hồi tức thời**. Nếu chính sách yêu cầu quyền mới có hiệu lực ngay khi thao tác thu hồi thành công, phải bảo đảm đường xác minh phiên bản/quyền có độ nhất quán phù hợp.

### 8.3. Không tối ưu bằng stale allow hoặc fail-open

Trường hợp PDP không sẵn sàng:

- Nếu có nguồn quyền tin cậy khác, API có thể đánh giá lại theo phương án đã thiết kế.
- Nếu không xác định được quyền, phải từ chối an toàn hoặc trả lỗi theo hợp đồng.
- **Không** dùng một quyết định `allow` đã hết hạn như fallback nếu điều đó vi phạm chính sách.
- Không bỏ qua kiểm tra ACL/tenant để giữ latency thấp.
- Cache `deny` có thể giảm tải nhưng cũng làm chậm quyền mới được cấp; cần TTL/invalidation riêng.

## 9. Ví dụ TypeScript: đánh giá theo batch với ranh giới tenant và từng object

Ví dụ dưới minh họa endpoint **lấy nhiều report theo danh sách ID** (khác bài toán list có pagination). Token và membership phải được xác minh ở server trước khi gọi; interface repository/PDP cần được triển khai thật. Đối tượng từ tenant khác không được truyền dữ liệu nhạy cảm ra response.

```ts
type Principal = {
  id: string;
  tenantId: string;
  active: boolean;
  scopes: ReadonlySet<string>;
};

type ReportMeta = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "internal" | "restricted";
};

type Decision = {
  resourceId: string;
  allow: boolean;
  fields: readonly ("id" | "title")[];
};

type ReportView = {
  id: string;
  title: string;
};

async function getReportsByIds(
  token: string,
  resourceIds: string[]
): Promise<ReportView[]> {
  const principal = await verifyTokenAndLoadCurrentPrincipal(token);
  if (!principal || !principal.active) throw new HttpError(401, "Unauthorized");
  if (!principal.scopes.has("reports:read")) {
    throw new HttpError(403, "Insufficient scope");
  }

  const uniqueIds = [...new Set(resourceIds)];
  if (uniqueIds.length > 100) throw new HttpError(400, "Too many IDs");

  // Không tải/report ngoài tenant được xác minh.
  const reports: ReportMeta[] = await repository.loadMetadataInTenant(
    principal.tenantId,
    uniqueIds
  );
  const byId = new Map(reports.map(r => [r.id, r]));

  // PDP phải nhận đúng principal, action, từng resource và context tin cậy.
  const raw: Decision[] = await pdp.authorizeBatch({
    principal,
    action: "reports:read",
    resources: reports,
    context: await buildTrustedContext(principal)
  });

  // Fail-closed nếu PDP trả thiếu, trùng hoặc ID không nằm trong input.
  const decisions = new Map<string, Decision>();
  for (const item of raw) {
    if (!byId.has(item.resourceId) || decisions.has(item.resourceId)) {
      throw new HttpError(503, "Invalid authorization response");
    }
    decisions.set(item.resourceId, item);
  }
  if (decisions.size !== reports.length) {
    throw new HttpError(503, "Incomplete authorization response");
  }

  const allowedIds = reports
    .filter(r => decisions.get(r.id)?.allow === true)
    .map(r => r.id);

  // Dữ liệu ứng dụng chỉ được tải trong tenant và ID đã được duyệt.
  const rows: ReportView[] = await repository.loadViewsInTenant(
    principal.tenantId,
    allowedIds
  );

  // Mã giả chỉ hỗ trợ projection chung id,title. Trong policy phức tạp
  // phải áp fields thực tế của từng decision khi tạo response.
  for (const id of allowedIds) {
    const allowedFields = decisions.get(id)?.fields ?? [];
    if (!allowedFields.includes("id") || !allowedFields.includes("title")) {
      throw new HttpError(403, "Field scope insufficient");
    }
  }
  return rows.filter(row => allowedIds.includes(row.id));
}
```

### 9.1. Vì sao batch này vẫn an toàn theo phạm vi đã nêu?

- `principal.tenantId` được xác minh, không lấy trực tiếp từ body/header.
- Metadata được tải **trong tenant**, nên không chuyển nội dung resource tenant khác vào PDP không cần thiết.
- PDP quyết định riêng từng ID; kết quả bị thiếu, trùng hoặc lạ được xử lý fail-closed.
- Chỉ ID được `allow` mới tới bước tải nội dung, và projection phải phù hợp field scope thực tế.
- Số phần tử batch được giới hạn để tránh payload và tải không kiểm soát.

**Giới hạn của ví dụ:** phần `loadMetadataInTenant` và `loadViewsInTenant` cần truy vấn nhất quán theo ranh giới tenant. Nếu resource/ACL có thể thay đổi giữa kiểm tra và tải dữ liệu, cần transaction, version precondition hoặc re-authorization theo mức rủi ro. Ứng dụng cũng phải quyết định hợp đồng đối với ID không có quyền (bỏ qua, trả `404` hoặc kết quả per-item) sao cho không tiết lộ sự tồn tại của đối tượng.

### 9.2. Với list/pagination, hãy dùng authorized query

Không sử dụng ví dụ batch trên như lời giải trực tiếp cho `GET /reports?page=3` khi toàn bộ candidates chưa được lọc quyền. Chọn ID theo trang trước rồi lọc quyền sau có thể làm rò count hoặc sai pagination. Trường hợp list cần chiến lược query/filter có phân quyền như mục 6.

## 10. Đo lường: metrics, tracing, logging và benchmark

Các metric cần gắn với tuyến yêu cầu, loại action, chế độ cold/warm và tình trạng cache. Nên thu thập:

| Metric | Ý nghĩa | Gợi ý phân tích |
|---|---|---|
| `authz_latency_ms` | Thời gian từ lúc bắt đầu chuẩn bị quyết định tới khi PEP có kết quả | p50, p95, p99 theo action/route |
| `pdp_eval_ms` | Thời gian engine đánh giá rule khi input đã sẵn | Tách CPU policy khỏi network/DB |
| `attribute_fetch_ms` | Thời gian tải role, ACL, metadata, context | Tìm nguồn chậm và N+1 |
| `pdp_requests_per_api_request` | Số call PDP cho mỗi API call | Kiểm tra batching |
| `authorization_db_queries` | Số query lấy permission/ACL | Phát hiện truy vấn lặp |
| `decision_cache_hit_ratio` | Tỷ lệ hit của decision cache | Cần đo cùng độ trễ revocation |
| `authz_error_rate` | Lỗi PDP/attribute provider, timeout | Không che giấu lỗi bằng allow |
| `authz_denied_rate` | Tỷ lệ deny theo route/policy | Phát hiện thay đổi bất thường |
| `policy_bundle_version` | Phiên bản đang được PDP/PEP dùng | Phát hiện instance lệch phiên bản |
| `revoke_propagation_ms` | Độ trễ quyền mới được áp ở các đường truy cập | Đối chiếu SLA bảo mật |

### 10.1. p95/p99 quan trọng hơn chỉ số trung bình

Nếu phần lớn request nhanh nhưng 1% request phải đọc ACL từ dịch vụ chậm, trung bình có thể trông tốt trong khi trải nghiệm và độ ổn định ở tải cao kém. Ví dụ p99 là 150 ms có nghĩa **xấp xỉ 99% mẫu hoàn thành không quá 150 ms** trong phân phối được đo; phần còn lại có thể lâu hơn. Cần đủ mẫu, độ dài phép đo và phân loại route để số liệu có ý nghĩa.

**Lưu ý:** p95 của các span nhỏ **không thể cộng** thành p95 của request tổng. Phải đo request end-to-end; các phép tính phần trăm theo từng thành phần không bảo toàn khi cộng.

### 10.2. Trace có ý nghĩa nhưng không lộ dữ liệu

Trace có thể ghi:

```json
{
  "route": "GET /reports/:id",
  "action": "reports:read",
  "decision": "deny",
  "reasonCode": "object_acl_denied",
  "policyVersion": "reports-policy-v8",
  "authzMs": 12.8,
  "attributeFetchMs": 8.6,
  "pdpEvalMs": 0.9,
  "cacheHit": false
}
```

Không gắn access token, session cookie, full JSON policy input, PII, signed URL hoặc nội dung report lên trace/metrics. Cẩn trọng với **high-cardinality labels** như userId/resourceId: không dùng chúng làm nhãn metrics thống kê thông thường vì có thể gây quá tải và lộ thông tin.

### 10.3. Kế hoạch benchmark đúng

1. **Giữ bất biến bảo mật:** dùng cùng bộ policy và dữ liệu quyền khi so phiên bản cũ/mới.
2. **Đo đường thật:** xác minh token, lấy thuộc tính, PDP, enforcement và truy vấn nghiệp vụ, không chỉ unit microbenchmark.
3. **Mô phỏng phân bố request:** read/write/export, resource hợp lệ/sai quyền, nhiều tenant, role/ACL khác nhau.
4. **Đo cold và warm:** khởi động mới, sau thay policy, cache miss/hit, khi quyền bị thu hồi.
5. **Thay tải:** tăng concurrency và throughput; ghi p50/p95/p99, lỗi, CPU, memory, DB/PDP QPS.
6. **Thử lỗi:** PDP chậm, mất mạng, attribute provider timeout, Redis hỏng; xác minh fail-closed.
7. **Đối chiếu tính đúng:** chạy ma trận allow/deny và phạm vi dữ liệu trước/sau mọi tối ưu.
8. **Kết luận theo ngân sách thực tế:** giảm latency nhưng không vượt giới hạn thu hồi, lỗi bảo mật hoặc chi phí vận hành.

## 11. Ví dụ so sánh phương án tối ưu

Bảng số liệu sau **hoàn toàn giả định** cho một hệ thống list/report có dataset và tải giống nhau; mục đích là minh họa cách đọc kết quả, không phải cam kết hiệu năng.

| Phương án | p95 API | PDP calls/request | ACL queries/request | Điểm cần kiểm tra |
|---|---:|---:|---:|---|
| Baseline: mỗi row gọi riêng | 280 ms | 40 | 40 | Có N+1; bảo vệ per-object vẫn đúng |
| Batch ACL + PDP | 110 ms | 1 batch | 1 batch | Mỗi row có decision độc lập |
| Authorized query + PDP cho ngoại lệ | 75 ms | 1–3 | 1–2 | Query không rò count/pagination |
| Thêm cache policy bundle | 67 ms | 1–3 | 1–2 | Version/revocation không lỗi thời |

Nếu một “tối ưu” cho p95 = 10 ms bằng cách **bỏ kiểm tra ACL**, nó không phải cải tiến hợp lệ. Độ trễ thấp chỉ có giá trị khi những request trước đây bị từ chối tiếp tục bị từ chối và dữ liệu trả về không vượt phạm vi.

### 11.1. Performance budget

Một nhóm có thể đặt ngân sách nội bộ giả định:

```text
GET /reports/:id:
  p95 total API        <= 120 ms
  p95 authz end-to-end <=  25 ms
  PDP error rate       < 0.1%   (mục tiêu vận hành)
  cross-tenant allow   = 0      (bất biến bảo mật)
```

Các con số này chỉ là ví dụ cho bài tập; mục tiêu thật phải dựa trên SLO của ứng dụng, mức nhạy cảm, dữ liệu đo và cam kết nhất quán quyền. Không nên dùng “cross-tenant allow < 0.1%” — **một quyết định cấp quyền chéo tenant ngoài chính sách đã là lỗi**.

## 12. Khi PDP hoặc attribute service chậm/lỗi

### 12.1. Timeout và fail-closed

Khi không xác minh được một điều kiện phân quyền bắt buộc, không được mặc định `allow` để cứu latency. Có thể:

- Trả lỗi dịch vụ hoặc từ chối theo giao thức phù hợp.
- Thử nguồn quyền thứ cấp **đáng tin cậy** nếu thiết kế cho phép.
- Áp timeout, giới hạn retry và circuit breaker để tránh giữ tài nguyên vô hạn.
- Ghi nhận `indeterminate`/timeout và audit đủ thông tin mà không lộ dữ liệu nhạy cảm.

Hãy phân biệt **cache dữ liệu** và **decision cache**: có thể tiếp tục phục vụ dữ liệu ít nhạy cảm đã được phép theo policy, nhưng không được tự lấy một `allow` đã quá hạn làm quyết định mới khi nguồn quyền gặp sự cố.

### 12.2. Tránh retry storm

Nếu 1000 API requests cùng timeout ở PDP rồi mỗi request retry 3 lần, hệ thống có thể làm PDP quá tải nặng hơn. Cần backoff, jitter, giới hạn tổng số lần retry, deadline chung, concurrency limit và bulkhead theo quy mô hệ thống. Đối với hành động thay đổi quyền hoặc thanh toán, retry phải giữ tính idempotent và bảo đảm không thực hiện side effect khi quyền chưa xác định.

### 12.3. Tính nhất quán và tail latency

Sử dụng replica ACL chậm cập nhật có thể cải thiện throughput nhưng tạo quyết định sai khi role/grant đã bị thu hồi. Cần xác định mức nhất quán theo rủi ro action. Thời gian thu hồi được cam kết cũng là **một chỉ số hiệu năng-bảo mật**, không chỉ là thời gian chạy PDP.

Đặc biệt, kiểm tra quyền và cập nhật dữ liệu ở hai bước có thể gặp **TOCTOU**. Với hành động có hậu quả cao, dùng transaction, version precondition hoặc revalidation phù hợp; cache và song song hóa không thay thế yêu cầu nhất quán.

## 13. Những “tối ưu” làm suy yếu authorization

| Anti-pattern | Rủi ro | Giải pháp phù hợp |
|---|---|---|
| Bỏ ACL check khi cache hit | Phục vụ dữ liệu cho user không có quyền | PEP vẫn bắt buộc, cache scope/version đúng |
| Chỉ check quyền một phần tử rồi áp toàn batch | BOLA hàng loạt | Decision riêng từng resource |
| Query toàn tenant rồi lọc ở client | Rò row, count và metadata | Authorized query hoặc server-side filtering |
| Cache `allow` vô hạn | Quyền thu hồi vẫn hoạt động | TTL, version/invalidation, revalidation |
| Cache key chỉ có role/action | Trộn tenant, user, resource, context | Key phản ánh đầy đủ điều kiện policy |
| Dùng `stale allow` khi PDP timeout | Fail-open | Fail-closed |
| Tin role/context do client cung cấp để tránh DB | Privilege escalation | Thuộc tính từ nguồn tin cậy |
| Tắt audit cho hành động nhạy cảm | Mất khả năng truy vết | Async/batched audit đáng tin khi phù hợp |
| Không lấy ACL vì UUID khó đoán | IDOR/BOLA | Object-level check |
| Dùng kết quả `read` cho `export` | Vượt action scope | Tách permission theo hành động |
| Không kiểm tra quyền khi worker chạy | Job dùng grant đã thu hồi | Re-authorize hoặc scoped job grant |
| Tối ưu chỉ số trung bình | Che tail latency và lỗi mất kết nối | Đo p95/p99, failure cases, concurrency |

## 14. Ma trận kiểm thử tối ưu hiệu năng

Mọi thay đổi tối ưu authorization nên giữ bộ kiểm thử bảo mật làm tiêu chuẩn chấp nhận.

| Tình huống | Cách kiểm thử | Kỳ vọng |
|---|---|---|
| **Positive control** | User đọc resource được cấp | Allow và trả đúng phạm vi |
| **Same-tenant BOLA** | User cùng role nhưng không có ACL đọc resource khác | Deny |
| **Cross-tenant** | Token A dùng resource ID B | Deny, không trả metadata B |
| **Different action** | Có `read` nhưng không có `export` | Deny export |
| **Batch mixed** | Batch có ID allow và deny | Không ID deny nào được trả/ghi |
| **Batch missing result** | PDP bỏ sót resource trong response | Fail-closed cho resource thiếu hoặc toàn request |
| **Policy update** | Đổi rule khi cache đang có dữ liệu | Sử dụng version mới đúng cam kết |
| **Role/ACL revoke** | Thu hồi grant sau warm cache | Không dùng `allow` cũ vượt cam kết |
| **MFA expiration** | Context MFA hết hạn trước cache TTL | Không dùng quyết định quá hạn MFA |
| **PDP failure** | Remote PDP không đáp ứng | Không cấp quyền mặc định |
| **Attribute provider timeout** | Không tải được ACL/role bắt buộc | Fail-closed |
| **Pagination/count** | Có nhiều object ngoài quyền | Không lộ count/cursor/dữ liệu |
| **Row/column scope** | Xuất report bị giới hạn vùng và cột | Không xuất ngoài scope |
| **Concurrent membership change** | Revoke lúc batch đang chạy | Hành vi đúng mô hình nhất quán |
| **Multi-tenant user** | Hai request tenant khác nhau song song | Không trộn role hoặc cache |
| **Performance regression** | Tải giống baseline, đo latency/CPU/QPS | Đạt budget mà vẫn giữ invariant bảo mật |

### 14.1. Kiểm thử property-based

Các bất biến có thể kiểm tra bằng sinh dữ liệu:

- Thay resource được phép của A bằng resource không được phép của B không được làm quyết định chuyển thành allow.
- Thêm 100 object trái quyền không làm tăng count/aggregate của user.
- Thay action `read` thành `delete` hoặc `export` không được tái dùng cached `read=allow`.
- Thay thứ tự batch hoặc chạy concurrent không đổi quyền của từng resource.
- Thay thứ tự làm nóng cache giữa user/tenant không làm khác tập dữ liệu được phép.
- Tăng cache hit rate không được làm tăng số `allow` sai sau revoke.

Điều quan trọng là đối chiếu **decision và scope hiệu lực**, không chỉ tốc độ và số response thành công.

## 15. Bài thực hành: tối ưu PDP cho SaaS báo cáo

**Bối cảnh:** `GET /reports` đang hiển thị 30 report mỗi trang. API thực hiện 30 lần tải ACL và 30 cuộc gọi tới remote PDP, mỗi report có tenant, owner, region, classification và ACL. Một số report `restricted` yêu cầu MFA mới. Hệ thống có nhiều tenant và người dùng có vai trò khác nhau trong từng tenant.

### Yêu cầu

1. Vẽ đường xử lý từ token verification, PEP, ACL store, PDP, DB tới response và audit; đánh dấu mỗi round trip.
2. Định nghĩa các metric cần đo: p50/p95/p99, số PDP calls, attribute fetch duration, DB queries, CPU/memory, cache hit, deny và revoke propagation.
3. Xây test fixture gồm ít nhất hai tenant, hai analyst cùng tenant nhưng khác ACL, một admin, report `restricted` và role/grant có thể bị thu hồi.
4. Đề xuất hai phương án: (a) batch ACL/PDP, (b) authorized query kết hợp PDP cho các điều kiện không đẩy xuống DB được.
5. So sánh chi phí giả định và xác định rủi ro của từng phương án với pagination, total count, field scope và điều kiện MFA.
6. Nếu sử dụng cache, mô tả key theo subject/action/resource/tenant/context, version, TTL, invalidation và hành vi khi PDP lỗi.
7. Viết test dương/âm cho batch hỗn hợp, BOLA trong cùng tenant, cross-tenant, sai action, context hết hạn, revoke khi cache hit và concurrent request.
8. Chạy benchmark ở nhiều mức tải, cả cold/warm và sau cập nhật policy; xác minh không chỉ latency mà cả phân bố quyết định allow/deny.
9. Chọn phương án theo budget và rủi ro: không chấp nhận tối ưu nếu lộ data count, thiếu ACL hoặc cấp quyền sau revoke vượt cam kết.

**Tiêu chí hoàn thành:** số lời gọi/độ trễ giảm nhờ xử lý tập hợp hoặc truy vấn hiệu quả, nhưng API vẫn áp đúng subject–action–resource–context, quyền cấp đối tượng và tenant, các điều kiện ABAC, cơ chế thu hồi và fail-closed.

## 16. Những nguyên tắc cần nhớ

1. **Policy evaluation cost không chỉ là thời gian chạy biểu thức policy.** Tải principal, role, ACL, metadata, network PDP và enforcement thường tạo phần lớn chi phí.
2. **Đo đúng phạm vi**, nhất là p95/p99 và số lần truy cập phụ thuộc; không chỉ đo microbenchmark của policy engine.
3. **N+1 authorization** là điểm nghẽn phổ biến; batch và authorized query có thể giúp giảm round trip.
4. **Tối ưu phải giữ ranh giới subject–action–resource–context**, cùng tenant, ACL, RBAC/ABAC, row/column scope và nghĩa vụ audit.
5. **Cache và local PDP giảm latency nhưng đòi hỏi versioning, invalidation và kiểm soát thu hồi quyền.**
6. **PDP/attribute provider lỗi không được biến thành allow**; timeout, concurrency limit và circuit breaker cần kết hợp fail-closed.
7. **Đánh giá hiệu năng chỉ hoàn chỉnh khi có kiểm thử bảo mật hồi quy**, bao gồm BOLA, cross-tenant, revoke, cache hit, pagination và race condition.

