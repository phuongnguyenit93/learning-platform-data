# PDP latency: đo lường và tối ưu độ trễ quyết định phân quyền

Trong ứng dụng nhiều tenant, một yêu cầu `GET /tenants/A/documents/doc-21` có thể cần kiểm tra vai trò, membership, owner, trạng thái tài liệu, chính sách ABAC và cả quyền cấp theo đối tượng. Nếu mỗi quyết định phải gọi dịch vụ policy ở xa, đọc nhiều nguồn dữ liệu rồi đánh giá một tập quy tắc lớn, độ trễ có thể trở thành phần đáng kể của thời gian phản hồi. Nhưng **bỏ bước phân quyền để nhanh hơn không phải là tối ưu hiệu năng**: đó là tạo lỗ hổng truy cập.

**PDP latency** là thời gian để **Policy Decision Point (PDP)** trả quyết định phân quyền từ đầu vào và dữ liệu chính sách cần thiết. Khi tối ưu, cần xét cả thời gian **Policy Enforcement Point (PEP)** chuẩn bị đầu vào, lấy thuộc tính qua **Policy Information Point (PIP)**, gọi PDP, cưỡng chế kết quả và truy cập tài nguyên. Những phần này thường nằm trên đường xử lý quan trọng của API.

Bài thuộc chương **Performance** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Các ví dụ kết hợp mô hình **subject–action–resource–context**, RBAC/ABAC, phân quyền theo đối tượng và tenant, thực thi ở server, chính sách, kiểm toán và kiểm thử an toàn khi tối ưu hiệu năng.

## 1. PDP, PEP, PIP: đo độ trễ của thành phần nào?

Ba thành phần có trách nhiệm khác nhau:

| Thành phần | Trách nhiệm | Ví dụ thời gian cần đo |
|---|---|---|
| **PEP** (Policy Enforcement Point) | Nhận request, lấy danh tính đã xác thực, gọi policy, chặn ALLOW/DENY và thực thi hành động | Từ lúc bắt đầu kiểm tra quyền đến lúc hoàn tất quyết định |
| **PDP** (Policy Decision Point) | Đánh giá chính sách để xác định ALLOW hoặc DENY | Từ lúc PDP nhận input đủ dữ liệu tới lúc trả effect |
| **PIP** (Policy Information Point) | Cung cấp thuộc tính cần cho rule: membership, ACL, owner, tenant, context | Độ trễ từng lần lấy membership/resource/nhóm |

Có thể triển khai PDP **nhúng trong process** (thư viện/engine cùng service) hoặc **qua RPC/HTTP** tới một dịch vụ riêng. Với PDP từ xa, thời gian client thấy không chỉ là thời gian CPU đánh giá policy mà còn gồm network, connection pool, serialization, xếp hàng và có thể truy vấn thuộc tính ở xa.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant E as API / PEP
    participant M as Membership / PIP
    participant P as PDP
    participant R as Repository

    U->>E: GET document
    E->>E: Authentication + parse action
    E->>M: Lấy membership/attributes đã xác minh
    M-->>E: Subject & tenant context
    E->>R: Resolve metadata tài nguyên theo tenant
    R-->>E: Owner, status, version
    E->>P: Evaluate subject/action/resource/context
    P-->>E: ALLOW hoặc DENY + policyVersion
    alt DENY hoặc evaluation error
        E-->>U: Chặn truy cập
    else ALLOW
        E->>R: Query có tenant/permission scope
        R-->>E: Dữ liệu được phép
        E-->>U: Response
    end
~~~

Trong hệ thống khác, PDP có thể gọi PIP trực tiếp hoặc policy được thực thi ngay trong SQL. **Hãy vẽ luồng thực tế trước khi đo**, tránh gắn nhãn “PDP latency” cho tổng thời gian database và network khi không hiểu các span.

### Hai khái niệm dễ nhầm

- **Policy evaluation latency:** thời gian thực hiện rule trên tập input đã chuẩn bị, ví dụ `eval(input, policy)`.
- **Authorization decision latency:** thời gian PEP phải chờ để có kết quả, có thể bao gồm lấy thuộc tính, kết nối, thực thi policy và retry có kiểm soát.

Báo cáo nên ghi rõ metric đo loại nào. Một PDP có thời gian evaluate rất thấp vẫn có thể khiến API chậm nếu PIP phải truy vấn N lần hoặc RPC xếp hàng dài.

## 2. Phân rã latency trên critical path

Gọi:

- `T_authn`: xác thực/giải mã ngữ cảnh danh tính.
- `T_attributes`: tra membership, ACL, owner, tenant, resource state.
- `T_transport`: serialization, queue và network của các lời gọi policy.
- `T_policy`: đánh giá policy khi input đã sẵn sàng.
- `T_enforce`: xử lý quyết định, dựng query có scope.
- `T_data`: truy cập dữ liệu nghiệp vụ sau khi được phép.

Với một luồng **tuần tự đơn giản**:

~~~text
T_request ≈ T_authn + T_attributes + T_transport
          + T_policy + T_enforce + T_data + T_other
~~~

Công thức này là mô hình khái niệm, không phải phép cộng đúng cho mọi hệ thống: một số thao tác chạy song song, một PIP có thể nằm trong PDP, và việc đo chồng span có thể đếm trùng. Thời gian quan trọng là **critical path thực đo từ request**, không phải tổng tùy ý các số trên dashboard.

Ví dụ ngân sách độ trễ **minh họa**, không phải chuẩn ngành:

| Phần | Ngân sách giả định cho một lần request |
|---|---:|
| Authentication và định tuyến | 8 ms |
| PIP/thuộc tính để quyết định | 20 ms |
| RPC tới PDP và serialization | 12 ms |
| Policy evaluation | 5 ms |
| Cưỡng chế và query dữ liệu | 65 ms |
| Phần còn lại/buffer | 40 ms |
| **Tổng mục tiêu của ví dụ** | **150 ms** |

Con số không nên được sao chép thành SLO thực tế. Hãy chọn ngân sách dựa trên yêu cầu của sản phẩm, khả năng hạ tầng và dữ liệu đo. Đặc biệt, **p95/p99 của từng thành phần không thể cộng lại rồi tuyên bố đó là p95/p99 của tổng request**; percentile phải được tính từ dữ liệu end-to-end tương ứng.

### Những câu hỏi khi thấy request chậm

1. Chậm khi cache miss hay cả cache hit?
2. PDP ở xa chậm vì network/queue hay chính quá trình evaluate?
3. PIP bị N+1 trên từng tài nguyên, group hoặc thuộc tính không?
4. Quyết định có cùng `action`, `resource.type`, `policyVersion` không?
5. Mất thời gian ở cold start/compilation hoặc reload bundle?
6. Một request tải hàng trăm object rồi kiểm tra quyền tuần tự?
7. Hệ thống đang retry quá nhiều và nhân thêm độ trễ trong lúc dịch vụ policy lỗi?
8. Có sự thay đổi tỷ lệ ALLOW/DENY làm phân bố đường xử lý khác trước không?

## 3. Vì sao p50 không đủ: p95, p99, throughput và tail latency

**p50** là mức trung vị: khoảng một nửa phép đo không vượt giá trị đó. **p95** và **p99** mô tả các mức cao của phân bố; p99 thường nhạy với queue, GC pause, network spike, connection reuse hoặc một nhánh truy cập dữ liệu bất thường. Chúng không thể thay thế dữ liệu thô về timeout và số request.

| Metric | Trả lời câu hỏi |
|---|---|
| `p50` | Trải nghiệm điển hình ra sao? |
| `p95`, `p99` | Phần đuôi của phân bố có chậm nghiêm trọng không? |
| `request_rate` | PDP nhận bao nhiêu lần evaluation mỗi giây? |
| `in_flight`, queue depth | Có nghẽn do concurrency hoặc pool quá nhỏ không? |
| `timeout_rate` | Bao nhiêu yêu cầu không nhận được quyết định đúng hạn? |
| `evaluation_error_rate` | Bao nhiêu request không thể đánh giá chính sách? |
| `cache_hit_ratio` | Có giảm số lần đánh giá không, và trên phạm vi nào? |
| `decision_distribution` | Tỷ lệ ALLOW, DENY và ERROR có thay đổi bất thường không? |

Một biểu đồ p50 đẹp nhưng p99 tăng mạnh có thể khiến tác vụ quan trọng thường xuyên timeout, nhất là khi một request cần **nhiều** lần authorization. Ngược lại, tối ưu p99 bằng cách bỏ kiểm tra ACL là đánh đổi không thể chấp nhận.

**SLO phải nói rõ phạm vi:** ví dụ “99% lượt đánh giá PDP trong luồng đọc tài liệu thông thường hoàn thành trong ngưỡng nội bộ đã chọn, ở tải thiết kế, khi dependencies khỏe mạnh”, đi kèm SLO cho **decision availability** và end-to-end request. Ngưỡng, tải, thời gian quan sát và cách tính lỗi phải được công bố; ví dụ này không áp đặt một ngưỡng cố định.

## 4. Nguồn gây chậm PDP phổ biến

| Nguyên nhân | Dấu hiệu | Cách cải thiện và điều kiện an toàn |
|---|---|---|
| **PIP N+1** | Mỗi object hoặc group tạo một DB/RPC call | Batch lookup, query có scope và index; vẫn kiểm tra mọi object được trả |
| **Remote PDP nhiều hop** | Evaluate CPU nhanh, client wait lâu | Kết nối tái sử dụng, bố trí mạng hợp lý, cân nhắc PDP in-process |
| **Cold start / compile policy** | Spike sau rollout/restart | Precompile/load bundle trước nhận traffic, warm-up có kiểm soát |
| **Rule phức tạp hoặc duyệt tập dữ liệu lớn** | CPU/eval time tăng theo số quan hệ | Tiền xử lý dữ liệu, index, policy simplification, partial evaluation khi phù hợp |
| **Thuộc tính dư thừa hoặc payload lớn** | Serialization và parse chiếm nhiều thời gian | Input schema tối thiểu; tránh gửi cả document/token sang PDP |
| **Query membership/ACL thiếu index** | DB wait tăng khi dữ liệu lớn | Index theo tenant/subject/resource; query plan và load test |
| **Connection pool cạn** | Queue và p99 cao khi concurrency tăng | Pool/bulkhead, capacity planning và backpressure |
| **Retry trên timeout** | Traffic PDP tăng trong khi đã lỗi | Deadline chung, retry budget rất nhỏ và idempotent khi hợp lệ |
| **Cache sai hoặc stale** | Hit cao nhưng quyết định sai | Thiết kế lại cache theo đầy đủ scope và revision; ưu tiên an toàn |
| **Log đồng bộ quá nặng** | Decision nhanh nhưng latency PEP cao | Log cấu trúc bất đồng bộ có kiểm soát, bảo đảm audit bắt buộc |
| **Rule gọi nhiều external functions** | Độ trễ không ổn định | Giảm external dependency, cung cấp PIP snapshot phù hợp |

Không có một kỹ thuật đúng cho mọi workload. Nếu đo thấy phần lớn thời gian ở PIP, tối ưu CPU của policy engine có thể hầu như không thay đổi độ trễ API.

## 5. N+1 authorization: lỗi hiệu năng điển hình khi đọc danh sách

Giả sử endpoint danh sách trả 100 tài liệu, và code gọi PDP tuần tự một lần cho mỗi bản ghi:

~~~typescript
// Kém hiệu quả: 1 lần lookup list + N lần remote PDP.
const documents = await repo.listByTenant(tenantId);

const visible = [];
for (const doc of documents) {
  const decision = await remotePdp.decide({
    actorId: principal.userId,
    action: "document.read",
    resourceId: doc.id
  });

  if (decision.effect === "ALLOW") visible.push(doc);
}
return visible;
~~~

Vấn đề không chỉ ở độ trễ. Nếu `listByTenant` đã trả 100 tài liệu mà chưa có authorization, thông tin ngoài quyền có thể đi vào memory, cache, log hoặc pagination. Ngoài ra, phân trang trước rồi lọc sau làm page rỗng hoặc thiếu dữ liệu; count có thể lộ tổng số bản ghi trong tenant.

### Cách tiếp cận tốt hơn

- **Query pushdown:** đưa điều kiện tenant, membership, owner/ACL/ABAC có thể biểu diễn thành predicate vào truy vấn.
- **Batch authorization:** khi policy không thể chuyển xuống SQL, đánh giá tập resource theo batch có giới hạn, nhưng chỉ làm như vậy khi engine hỗ trợ semantics tương đương và không đưa dữ liệu không được phép ra ngoài.
- **Precompute relation/index:** với membership hay group hierarchy có cấu trúc, chuẩn hóa/đánh chỉ mục mối quan hệ đáng tin thay vì dựng lại cho từng object.
- **Policy-aware pagination:** lọc theo quyền **trước** phân trang và count; nếu không thể, thiết kế thuật toán phân trang an toàn thay vì giả số lượng.
- **Đo cả số lần PDP gọi:** `authorization_evaluations_per_request` giúp phát hiện N+1 dù latency mỗi call nhỏ.

Một SQL minh họa cho chính sách **read**: thành viên active tenant được đọc tài liệu do mình sở hữu, tài liệu tenant-visible, hoặc admin trong cùng tenant có quyền đọc.

~~~sql
SELECT d.id, d.title, d.version
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = $1
 AND m.status = 'active'
WHERE d.tenant_id = $2
  AND d.deleted_at IS NULL
  AND (
    d.owner_id = m.user_id
    OR d.visibility = 'tenant'
    OR m.role = 'admin'
  )
ORDER BY d.id
LIMIT $3;
~~~

**Đây là một policy ví dụ, không phải phép dịch tự động cho mọi RBAC/ABAC.** Nếu còn ACL theo nhóm, classification hay policy đặc biệt, query phải biểu diễn đúng các điều kiện đó. Test phải chứng minh SQL và quyết định PDP nhất quán, bao gồm các ca ngoài tenant, tài liệu private và user bị thu hồi membership.

Đối với search/export/batch, không thể áp dụng “nâng performance” bằng cách bỏ kiểm tra từng resource mà không có ràng buộc tương đương ở tầng truy vấn hoặc policy.

## 6. Local PDP và remote PDP: đánh đổi thực tế

| Tiêu chí | PDP trong process / sidecar | PDP tập trung từ xa |
|---|---|---|
| **Độ trễ đường đi** | Thường tránh một số network hop | Có chi phí network/RPC/queue |
| **Quản lý phiên bản** | Cần đồng bộ policy bundle trên nhiều instance | Dễ quản lý tập trung hơn nhưng vẫn có rollout/version |
| **Dữ liệu động** | Cần cơ chế PIP/revision đáng tin | Có thể tích hợp PIP tập trung, vẫn có chi phí truy vấn |
| **Cô lập lỗi** | PDP lỗi có thể ảnh hưởng process hoặc node | Lỗi dịch vụ policy có thể ảnh hưởng nhiều caller |
| **Scale** | Tăng theo số service replicas | Scale PDP độc lập, cần capacity planning |
| **Bảo mật** | Phải bảo vệ quyền sửa bundle/engine trong service | Phải bảo vệ network, mTLS, audience, authz cho evaluate API |
| **Observability** | Cần chuẩn hóa trace/metrics trên các instance | Dễ đo service chung nhưng phải nối span với PEP |

Không thể kết luận luôn dùng local hoặc remote. Nếu policy dùng dữ liệu membership cập nhật liên tục, một local evaluator nhanh nhưng dùng snapshot cũ có thể sai; nếu remote PDP có mọi thuộc tính đáng tin và được tối ưu tốt, nó có thể đáp ứng mục tiêu. Lựa chọn nên dựa trên **độ trễ end-to-end, tính nhất quán quyền, chi phí vận hành và khả năng chịu lỗi**.

**Policy bundle version không đồng nghĩa permission-data version.** Đổi role của user có thể làm quyết định thay đổi dù Rego/Cedar/source policy không hề được deploy mới. Đừng coi việc cache bundle trong process là đủ để bảo đảm dữ liệu authorization hiện hành.

## 7. Giảm chi phí PIP mà không đánh mất tính đúng của quyết định

Một yêu cầu authorization lý tưởng mang **ít thuộc tính nhất nhưng đủ để quyết định chính xác**. Thuộc tính nên đến từ nguồn có thẩm quyền phía server.

| Thuộc tính | Nguồn ví dụ | Lưu ý về hiệu năng và an toàn |
|---|---|---|
| `subject.id` | Token/session đã xác thực | Không tin `userId` do client khai |
| `membership.status/role` | Bảng membership | Query/index theo tenant + subject, xét revoke |
| `resource.tenantId/ownerId` | Repository | Tra cứu có tenant scope, không lấy từ body |
| `resource.status/version` | Bản ghi hiện hành | Hỗ trợ TOCTOU và cache invalidation |
| `groups/ACL` | Quan hệ group/sharing | Batch lookup theo phạm vi có thể truy cập |
| `policyVersion` | PDP/bundle có kiểm soát | Ghi version thực tế được dùng |
| `stepUp/context` | Server-side assurance state | Không dùng lâu dài giá trị đã hết hiệu lực |

Một số cách tối ưu hợp lý:

1. Chỉ tra cứu các thuộc tính rule của **action hiện tại** thực sự cần.
2. Khi cần nhiều membership/group, dùng truy vấn batch thay vì một request cho từng quan hệ.
3. Tránh truy vấn toàn bộ sơ đồ tổ chức nếu chỉ cần membership của tenant đích.
4. Sử dụng index có tenant prefix theo truy vấn phổ biến; đánh giá query plan khi tải tăng.
5. Với dữ liệu không thay đổi trong một request, tránh fetch lặp lại, nhưng không kéo dài một snapshot trái chính sách qua nhiều request.
6. Khi PIP bất khả dụng, trả **evaluation error** và chặn thao tác; không thay bằng thuộc tính do client gửi hoặc ALLOW cache không đáng tin.

**Không đánh đổi bằng cách bỏ kiểm tra tenant:** một query membership theo `user_id` nhưng không có `tenant_id` có thể lấy nhầm role ở tenant khác, vừa sai bảo mật vừa khiến profiling đánh lừa vì query “nhanh”.

## 8. Caching quyết định: giảm latency nhưng phải giữ ranh giới quyền

Cache có thể giảm số lần đánh giá PDP nhưng cũng có thể kéo dài một quyền **đã bị thu hồi**. Cần phân biệt:

- **Policy bundle cache:** giữ mã/chính sách đã được xác minh và có version.
- **PIP data cache:** giữ membership/ACL/owner với chiến lược revision/invalidation rõ.
- **Decision cache:** giữ `ALLOW` hoặc `DENY` cho input tương ứng.
- **Resource/result cache:** giữ dữ liệu nghiệp vụ được trả về; có rủi ro leak dù decision đúng.

### Những chiều phải xem xét khi đặt decision cache key

~~~text
Cache key concept:
  verifiedSubjectId
  + verifiedTenantId
  + action
  + resourceType/resourceId
  + policyVersion
  + membership/ACL/resource revisions
  + security-relevant context
~~~

Không nên nối chuỗi thô dễ va chạm; dùng mã hóa canonical. Không ghi raw access token, cookie hoặc secret vào key hoặc log. Các trường như client IP, thời gian, device assurance và policy conditions chỉ nên đưa vào key khi hệ thống có semantics và tính nhất quán tương ứng; nếu quá biến động thì **không cache decision** là lựa chọn tốt hơn.

Rủi ro ví dụ:

~~~text
T0: Bình được cấp quyền đọc doc-21.
T1: PDP trả ALLOW; service cache trong 10 phút.
T2: Admin thu hồi quyền của Bình.
T3: Bình yêu cầu lại doc-21.
T4: Nếu cache ALLOW cũ được tin vô điều kiện, dữ liệu bị lộ.
~~~

TTL 10 phút là giả định minh họa; **TTL ngắn hơn chỉ thu nhỏ cửa sổ stale**, không tạo bảo đảm revoke ngay. Với hệ thống đòi hỏi thu hồi quyền tức thì, PEP phải kiểm tra revision/nguồn sự thật hiện hành hoặc chọn không cache ALLOW cho action đó.

**Negative caching (DENY/403/404)** cũng cần scope: một `DENY` của user A không được áp cho user B; một 404 trước khi được cấp quyền không được chặn người vừa có quyền. Đừng cho cache hit bỏ qua xác thực hoặc ownership/tenant guard.

### Khi nào không nên cache?

- Quyết định cho action high-risk: cấp admin, chuyển quyền owner, xóa tenant, phê duyệt tài chính.
- Policy phụ thuộc điều kiện thay đổi nhanh hoặc cần bảo đảm thời điểm thực thi.
- Không có cơ chế invalidation/revision đáng tin cho membership và resource.
- Không thể biểu diễn đầy đủ subject/action/resource/context trong key mà không lộ dữ liệu nhạy cảm.
- Cache chung của CDN/proxy không có cơ chế cô lập người dùng và tenant phù hợp.

**Tỷ lệ cache hit không phải metric bảo mật.** Chỉ tối ưu hit ratio khi đã chứng minh mọi hit vẫn tương ứng với quyết định hợp lệ trong ngữ cảnh hiện tại.

## 9. Deadline, timeout và fail closed

Một request không được chờ PDP vô hạn. Nhưng timeout cũng không được chuyển thành ALLOW để “tránh làm người dùng khó chịu”.

Ví dụ cách diễn giải trạng thái:

| Kết quả PDP | Ý nghĩa | Xử lý PEP |
|---|---|---|
| `ALLOW` | Policy đã xác nhận có quyền cho input/version cụ thể | Tiếp tục với guard tại repository |
| `DENY` | Policy xác nhận không cấp quyền | Chặn: 403 hoặc 404 theo hợp đồng |
| **Timeout / unavailable / malformed response** | Chưa có quyết định đáng tin | **Fail closed**, trả lỗi dịch vụ phù hợp; ghi evaluation error |
| Input thiếu thuộc tính bắt buộc | Không đủ cơ sở ra quyết định | Không ALLOW; deny hoặc evaluation error theo hợp đồng policy |
| Mất authentication | Không có principal hợp lệ | 401 theo hợp đồng authn, không giả là DENY policy |

Một hệ thống có thể chọn 503 cho PDP unavailable, nhưng cần phân biệt lỗi hạ tầng với DENY do policy trong audit/telemetry; không giả vờ mọi lỗi PDP là “người dùng không có quyền”.

### Deadline chung thay vì retry không giới hạn

Giả sử PEP dành một budget nhất định cho authorization. Nếu RPC tới PDP đã dùng gần hết budget, retry toàn bộ chuỗi PIP và PDP có thể khiến response chậm hơn, tăng tải khi hệ thống vốn đang lỗi và tạo **retry storm**.

Ưu tiên:

1. Truyền deadline còn lại qua các lời gọi PIP/PDP.
2. Đặt timeout cho network, connection acquire và tổng operation.
3. Retry chỉ khi có cơ sở an toàn, trong một retry budget nhỏ, có backoff/jitter phù hợp.
4. Dùng connection pooling, bulkhead và backpressure để tránh dồn hàng đợi vô hạn.
5. Nếu hết hạn hoặc lỗi không thể đánh giá an toàn, **không thực thi business action**.
6. Đo riêng timeout, cancellation, dependency error và DENY.

**Mã giả TypeScript minh họa** cho một PEP gọi remote PDP. Các interface và error class do ứng dụng cung cấp; đây không phải chương trình production hoàn chỉnh:

~~~typescript
type Principal = { userId: string }; // Từ authentication đáng tin
type Resource = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: string;
  version: number;
};

type Decision =
  | { effect: "ALLOW"; policyVersion: string; decisionId: string }
  | { effect: "DENY"; policyVersion: string; decisionId: string };

interface PdpClient {
  evaluate(input: {
    principalId: string;
    action: "document.update";
    verifiedTenantId: string;
    resource: Resource;
    membershipRole: string;
    membershipStatus: string;
  }, options: { signal: AbortSignal }): Promise<Decision>;
}

async function updateDocumentWithAuthorization(
  actor: Principal,
  requestedTenantId: string,
  documentId: string,
  payload: { title: string; expectedVersion: number },
  deps: {
    repo: ScopedDocumentRepository;
    membership: MembershipStore;
    pdp: PdpClient;
    metrics: AuthorizationMetrics;
  }
) {
  const membership = await deps.membership.get(
    requestedTenantId, actor.userId
  );
  if (!membership || membership.status !== "active") {
    throw new ResourceNotVisibleError();
  }

  const document = await deps.repo.getMetadataInTenant(
    requestedTenantId, documentId
  );
  if (!document) throw new ResourceNotVisibleError();

  // Ví dụ runtime có AbortSignal.timeout; hệ thống thực
  // phải tính deadline chung, không reset budget cho từng bước.
  const signal = AbortSignal.timeout(40); // 40 ms chỉ để minh họa
  const started = performance.now();
  let decision: Decision;

  try {
    decision = await deps.pdp.evaluate({
      principalId: actor.userId,
      action: "document.update",
      verifiedTenantId: requestedTenantId,
      resource: document,
      membershipRole: membership.role,
      membershipStatus: membership.status
    }, { signal });

    deps.metrics.observeDecisionDuration(
      performance.now() - started,
      decision.effect
    );
  } catch (err) {
    deps.metrics.observeEvaluationFailure(
      performance.now() - started
    );
    // Timeout/network/PDP lỗi không phải DENY vì policy.
    // Không tiếp tục UPDATE hoặc dùng ALLOW cũ.
    throw new AuthorizationUnavailableError();
  }

  if (decision.effect !== "ALLOW") {
    throw new ResourceNotVisibleError();
  }

  // UPDATE này vẫn phải kiểm tra tenant, actor, role,
  // owner, status và expectedVersion ở database.
  const updated = await deps.repo.updateOwnedDraftIfAuthorized({
    tenantId: requestedTenantId,
    documentId,
    actorId: actor.userId,
    expectedVersion: payload.expectedVersion,
    title: payload.title
  });
  if (!updated) throw new ConflictOrNotVisibleError();

  return { id: updated.id, version: updated.version };
}
~~~

**Những giới hạn cần lưu ý:** `AbortSignal.timeout` cần runtime hỗ trợ, và việc một signal bị hủy **không bảo đảm mọi client/transport đã dừng**; adapter phải truyền signal vào RPC và xử lý kết quả đến muộn an toàn. Mã chưa minh họa toàn bộ validate input, transaction, tracing hoặc cancellation phía caller. Trong production, dùng **deadline end-to-end còn lại**, không đơn giản cấp mới 40 ms sau các bước PIP đã tiêu thời gian.

Nếu có cache quyết định, PEP vẫn phải áp dụng toàn bộ quy tắc key, revision, invalidation và ràng buộc update. Cache không được biến thành đường bypass của policy trong nhánh timeout.

## 10. Dữ liệu thay đổi khi đang đánh giá: TOCTOU cũng là vấn đề latency

Một cách tối ưu sai là giảm số lần kiểm tra bằng cách đọc metadata một lần, rồi cho phép thao tác lâu sau đó mà không xác minh điều kiện hiện hành.

~~~text
T0: An là owner doc-21, membership active.
T1: PEP gọi PDP → ALLOW.
T2: Một admin chuyển owner doc-21 sang Bình.
T3: An UPDATE doc-21 với WHERE id = ...
T4: Hệ thống cho phép cập nhật dù quyền đã thay đổi.
~~~

Dù thời gian PDP chỉ vài mili giây, một thay đổi đồng thời vẫn có thể xảy ra. Với mutation, cần ràng buộc lại các điều kiện bảo vệ ở **lệnh ghi hoặc transaction phù hợp**:

~~~sql
UPDATE documents AS d
SET title = $1,
    version = version + 1
FROM tenant_memberships AS m
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.owner_id = $4
  AND d.status = 'draft'
  AND d.version = $5
  AND d.deleted_at IS NULL
  AND m.user_id = $4
  AND m.tenant_id = d.tenant_id
  AND m.status = 'active'
  AND m.role IN ('editor', 'admin')
RETURNING d.id, d.version;
~~~

Chính sách ví dụ: editor/admin chỉ được sửa draft do mình sở hữu trong tenant. Đây là query mẫu, không phải biểu thức tương đương với mọi policy RBAC/ABAC. Khi có ACL hoặc quyền cấp đối tượng khác, điều kiện DB phải nhất quán với policy; kiểm thử integration để không xuất hiện **policy drift**.

**Không tối ưu bằng cách bỏ WHERE tenant/owner/status/version hoặc bỏ kiểm tra affected rows**. Một UPDATE nhanh nhưng vượt quyền là thất bại bảo mật.

## 11. Instrumentation: thấy được PDP chậm ở bước nào

Các span telemetry có thể tổ chức:

~~~text
HTTP PATCH /documents/{id}
  ├─ authn.verify
  ├─ authz.resolve_membership
  ├─ authz.resolve_resource
  ├─ authz.pdp.request
  │    ├─ rpc.connect_or_pool_wait
  │    ├─ rpc.transport
  │    └─ pdp.evaluate
  ├─ document.update_scoped
  └─ audit.write
~~~

Nhãn/attribute nên dùng các giá trị có **cardinality thấp** và không chứa PII:

| Telemetry | Nên lưu | Tránh |
|---|---|---|
| Histogram decision latency | action family, resource type, PDP mode, outcome | `userId`, `resourceId`, raw `tenantId` làm label |
| Counter evaluation error | failure class, service, PDP version cohort | Token, raw exception chứa payload |
| Cache hit/miss | cache kind, action family, result | Cache key nguyên văn có ID/token |
| Trace | correlation ID, span latency, policy version khi phù hợp | Toàn bộ input authorization có bí mật |
| Audit event được phân quyền | subject/action/resource/tenant tham chiếu tối thiểu, decisionId, policyVersion | Raw cookie, OTP, JWT, nội dung tài liệu |

Ví dụ log có cấu trúc từ một lượt đánh giá:

~~~json
{
  "eventType": "authorization.evaluation",
  "requestId": "req-91",
  "decisionId": "dec-207",
  "service": "document-service",
  "action": "document.update",
  "resourceType": "document",
  "pdpMode": "remote",
  "policyVersion": "documents-v7",
  "effect": "DENY",
  "durationMs": 19.4,
  "pipDurationMs": 8.1,
  "result": "completed"
}
~~~

Đây là dữ liệu minh họa; `durationMs` không nhất thiết bằng tổng các span con khi có song song hoặc chồng lấn. Với timeout, dùng event hoặc trường `result=evaluation_error` và `failureClass=deadline_exceeded`, **không ghi `effect=DENY` giả** nếu PDP chưa trả quyết định. Nếu `effect=ALLOW` thì cũng chưa thể khẳng định business mutation đã commit: cần sự kiện outcome riêng.

**Sampling:** không bỏ qua toàn bộ trace chậm vì sampling mặc định quá thấp; có thể dùng tail sampling hoặc metric histogram để không đánh mất phân bố độ trễ. Nhưng audit bắt buộc của thay đổi quyền nhạy cảm không được giảm độ tin cậy chỉ để cải thiện latency; dùng outbox/queue và chiến lược lưu phù hợp yêu cầu.

## 12. Tối ưu policy evaluation mà không làm sai semantics

Các kỹ thuật khả thi tùy engine:

- **Giảm nhánh rule không cần thiết:** phân loại theo action/resource type thay vì đánh giá tất cả rule trên mọi request.
- **Index các quan hệ:** nhóm/ACL/resource ancestry được truy vấn theo key có tenant scope.
- **Chuẩn hóa input:** tránh gửi cấu trúc lớn không cần thiết, validate schema trước khi đánh giá.
- **Precompile hoặc compile cache:** nạp/kiểm tra policy bundle một lần khi triển khai, thay vì parse mỗi request.
- **Partial evaluation hoặc policy specialization:** nếu engine hỗ trợ, tiền tính phần policy độc lập với dữ liệu runtime. Phải giữ semantics tương đương và xử lý policy version.
- **Batch membership/ACL lookup:** gom request khi thực sự có nhiều resource cùng context đáng tin.
- **Giảm network hop:** cùng vùng triển khai, connection reuse, cân nhắc local PDP nếu phù hợp.

Mỗi thay đổi tối ưu phải đi kèm **regression tests của quyết định ALLOW/DENY**, đặc biệt khi policy có điều kiện DENY ưu tiên, quyền owner, group, tenant, thời gian và dữ liệu thiếu. Những phép biến đổi “đơn giản hóa rule” phải được chứng minh không làm mở quyền.

Một câu hỏi quan trọng: nếu policy mới nhanh hơn vì **bỏ qua một số thuộc tính ABAC**, đó là tối ưu hay bug? Đó là bug trừ khi có quyết định thay đổi quyền đã được review và test.

## 13. Kiểm thử tải PDP: đo performance và security cùng lúc

Đo PDP bằng input luôn ALLOW của một user giả không đủ. Tải thực tế có nhiều loại request và cả DENY, có distribution không đồng đều theo tenant, action, resource và kích thước quan hệ ACL.

Một kế hoạch benchmark thực tế:

1. Xác định workload đại diện: đọc object, sửa object, list/search, admin action, background job.
2. Tạo fixture có ít nhất **hai tenant**, user cùng role khác owner, user bị khóa, object shared/private, group/ACL phức tạp.
3. Phân biệt **warm cache / cold cache** và policy bundle trước/sau reload.
4. Chạy ở mức tải tăng dần; đo p50/p95/p99 và timeout/error, không chỉ throughput trung bình.
5. Gắn tracing để tách PIP, network/queue, evaluation, repository và audit.
6. Đo **số lần authorization trên mỗi request**; phát hiện N+1 trên list hoặc batch.
7. Simulate một dependency chậm/lỗi để kiểm chứng deadline, backpressure và fail closed.
8. Đổi role, owner, tenant scope, ACL khi tải đang chạy để thử invalidation và tính nhất quán.
9. So sánh bản tối ưu với baseline trên **cùng dữ liệu và điều kiện tải**.
10. Chỉ coi cải thiện là thành công khi tỷ lệ lỗi và quyết định quyền vẫn đúng.

### Ma trận benchmark và an toàn

| Tình huống | Điều cần đo | Bảo đảm an toàn không được vi phạm |
|---|---|---|
| 1 user, 1 object, ALLOW | Baseline latency | Chỉ đúng actor/action/resource/tenant |
| User hợp lệ nhưng sai owner | DENY latency | Không trả body, không update |
| Admin tenant A truy cập object tenant B | DENY latency | Không vượt tenant dù policy CPU nhanh |
| User bị suspended | Latency của deny | Không dùng role ALLOW cũ |
| List/search 100 object với ACL khác nhau | Số lần PIP/PDP gọi, p99 của request | Kết quả, count và pagination đúng scope |
| Policy bundle reload | Cold-start spike | Không dùng policy chưa validate |
| PDP remote timeout | Error/timeout rate | Không fallback ALLOW |
| PIP membership timeout | Error/queue latency | Không lấy role từ body/client |
| Revocation trong lúc cache warm | Hit ratio và response latency | Quyền bị thu hồi không được dùng ngoài hợp đồng |
| Owner chuyển giữa evaluate và UPDATE | Thời gian/lock contention | UPDATE có điều kiện quyền đúng |
| Concurrency cao | Queue depth, p99, saturation | Không bỏ PEP khi tải lớn |
| Retry burst trong sự cố | Traffic amplification | Có budget và backpressure |
| Tài liệu có ACL/group lớn | PIP query time, CPU | Không áp dụng nhầm quyền nhóm/tenant |
| Hai policy version đang rollout | Latency theo version | Decision gắn version thật; không drift |
| Async worker thay quyền qua queue | Queue age và authorization time | Có quyền hợp lệ tại thời điểm theo chính sách |

### Kết quả benchmark phải có gì?

Một báo cáo hữu ích tối thiểu gồm:

- Mô hình PDP (local/remote), số instance, cấu hình pool, số tenant và dữ liệu ACL test.
- Phiên bản policy, thời gian chạy, tải/concurrency và tỷ lệ action/ALLOW/DENY.
- p50/p95/p99 end-to-end và authorization decision latency, timeout/evaluation error rate.
- Số lần PIP/PDP gọi trên request, cache hit/miss, cold/warm, queue depth.
- Những thay đổi đã thực hiện, rủi ro consistency và kết quả security regression.
- Giới hạn phép đo: môi trường staging khác production, dataset nhỏ hơn thực tế, chưa mô phỏng mạng lỗi hoặc rollout.

**Không so sánh hai phiên bản chỉ qua p99 nếu khối lượng request hoặc cache warm-up khác nhau.** Chọn điều kiện benchmark có thể tái lập và công bố độ bất định.

## 14. Bảng quyết định: ưu tiên tối ưu ở đâu?

| Nếu đo được... | Thử giải pháp... | Bắt buộc kiểm tra lại... |
|---|---|---|
| `pdp.evaluate` CPU cao | Simplify/compile/index policy | Kết quả ALLOW/DENY tương đương |
| `pip.lookup` chiếm phần lớn | Batch, index, giảm truy vấn | Thuộc tính chính xác theo tenant, revoke |
| RPC/queue cao | Local PDP, connection reuse, pool | Policy version, workload identity, error handling |
| N+1 trên list | Query pushdown hoặc batch authorization | Filter trước pagination/count/export |
| Lỗi spike sau rollout | Preload/warm policy bundle, canary | Chỉ kích hoạt bundle đã kiểm chứng |
| Cache miss nhiều | Cache policy/attribute có revision hoặc decision hợp lệ | Key đủ scope, invalidation, không stale ALLOW |
| Timeout tăng khi PDP lỗi | Deadline, bulkhead, backpressure | Fail closed, không retry storm |
| DB update nhanh nhưng sai object | **Sửa authorization trước**, không coi là tối ưu | WHERE tenant/owner/version, no side effect |
| Log/audit đồng bộ gây chậm | Outbox/buffer bền vững nếu phù hợp | Không mất audit bắt buộc, không báo success giả |

Ưu tiên tối ưu có căn cứ từ trace và benchmark; **đừng đổi kiến trúc trước khi biết bottleneck**. Một số giải pháp giảm latency có thể làm tăng độ phức tạp bảo mật, vì vậy cần đánh giá đồng thời lợi ích hiệu năng và khả năng chứng minh tính đúng.

## 15. Sai lầm thường gặp

| Sai lầm | Hậu quả |
|---|---|
| Chỉ nhìn thời gian `eval()` mà bỏ network/PIP | Không giải thích được latency PEP thật |
| Chỉ đo p50 hoặc average | Che p99/timeout và saturation |
| Cộng p99 của nhiều span như số end-to-end chính xác | Sai diễn giải percentile |
| Bỏ object-level check vì gateway đã xác thực token | BOLA/IDOR, vượt tenant |
| Cache ALLOW chỉ theo role hoặc userId | Áp nhầm action, resource hoặc tenant |
| Dùng policyVersion để thay membership/ACL revision | Không chặn quyền đã thu hồi |
| Retry PDP không giới hạn khi timeout | Retry storm, tăng p99 và lỗi dây chuyền |
| Timeout/PDP unavailable → ALLOW | Fail open thành lỗ hổng truy cập |
| Biến evaluation error thành DENY audit không phân biệt | Sai nguyên nhân điều tra/đo lỗi |
| Dùng userId/resourceId làm metric label | Cardinality lớn, lộ dữ liệu nhạy cảm |
| Tải hết object rồi lọc ở API | N+1, pagination sai và nguy cơ lộ dữ liệu |
| Batch optimization cho phép partial object ngoài scope | Rò dữ liệu dù throughput tăng |
| Cắt bớt audit bắt buộc để giảm latency mà không có thay thế bền vững | Mất bằng chứng thay đổi quyền |
| Bỏ điều kiện owner/tenant ở UPDATE sau ALLOW | Race/TOCTOU tạo update vượt quyền |
| Test performance mà không kiểm thử DENY/cross-tenant | Thấy “nhanh” nhưng sai phân quyền |

## 16. Checklist triển khai và vận hành

- [ ] Xác định rõ latency của **policy evaluation**, **authorization decision** và request end-to-end.
- [ ] Trace các bước authn, PIP, PDP queue/network/eval, PEP/repository và audit.
- [ ] Theo dõi p50, p95, p99, timeout, evaluation error, saturation và calls/request.
- [ ] Đặt SLO/budget theo workload và tải có căn cứ, không lấy con số ví dụ làm chuẩn.
- [ ] Bảo đảm input PDP từ principal, tenant, resource, role và context đã xác minh.
- [ ] Loại N+1 và query thừa; list/search/count/export được lọc theo quyền trước khi trả.
- [ ] Đánh giá local vs remote PDP dựa trên latency, data freshness, rollout và failure domain.
- [ ] Cache có đầy đủ action/resource/tenant/context/revision; không dùng TTL như bảo đảm revoke tức thời.
- [ ] Timeout và dependency error đều **fail closed**, có deadline, backpressure và audit đúng loại lỗi.
- [ ] Mutation còn guard tenant/owner/status/version tại database chống TOCTOU.
- [ ] Khi tối ưu policy, chạy regression cho ALLOW/DENY, RBAC/ABAC, owner và tenant.
- [ ] Benchmark warm/cold, concurrency, outage, revocation và mixed policy versions.
- [ ] Metric không chứa token/PII hoặc ID có cardinality lớn; audit nhạy cảm vẫn đáng tin.
- [ ] Chỉ công nhận tối ưu khi hiệu năng cải thiện **và bảo đảm authorization không suy giảm**.

### Tự kiểm tra

1. Policy evaluation latency khác authorization decision latency thế nào khi PDP là dịch vụ từ xa?
2. Vì sao một p50 thấp không chứng minh endpoint có trải nghiệm ổn định khi request phải kiểm tra nhiều đối tượng?
3. Vì sao không được cộng p99 của PIP, PDP và DB rồi kết luận đó là p99 request?
4. Một endpoint list có 100 đối tượng nhưng gọi PDP 100 lần tuần tự. Những cách tối ưu nào vừa an toàn vừa tránh N+1?
5. Cache `ALLOW` theo `userId + role` thiếu những chiều nào của quyết định phân quyền?
6. Khi admin thu hồi membership nhưng policy bundle không thay đổi, vì sao `policyVersion` chưa đủ cho cache invalidation?
7. PDP timeout nên được ghi là `DENY` do policy hay `evaluation_error`? PEP có được tiếp tục UPDATE không?
8. Vì sao local PDP có thể nhanh hơn nhưng chưa chắc an toàn hơn remote PDP nếu thuộc tính quyền bị stale?
9. Khi chuyển owner tài liệu giữa lúc PDP đánh giá và lúc SQL UPDATE, cần điều kiện nào để bảo vệ quyền?
10. Làm thế nào thiết kế benchmark để chứng minh bản tối ưu nhanh hơn mà vẫn chặn BOLA, ABAC bypass và truy cập chéo tenant?

**Ghi nhớ:** Tối ưu **PDP latency** là giảm chi phí ra quyết định **mà không thay đổi tập hành động được phép**. Hãy đo đúng critical path, quan sát tail latency, tìm PIP/N+1/network/queue thực sự gây chậm, dùng cache và batching có ranh giới, giới hạn deadline và **fail closed**, rồi kiểm chứng bằng cả bài test hiệu năng lẫn kiểm thử phân quyền cấp đối tượng và tenant.
