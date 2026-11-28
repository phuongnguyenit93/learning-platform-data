# Recovery sau outage: Khôi phục hệ thống phân quyền mà không mở quyền trái phép

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **khôi phục tính sẵn sàng** với **khôi phục tính đúng của quyết định phân quyền**, và phân tích những thành phần có thể gián đoạn: IdP, session store, PDP, PIP, policy registry, grant database, cache và hàng đợi.
2. Lập runbook phục hồi theo thứ tự an toàn: xác nhận nguồn sự thật, đối soát thay đổi trong lúc outage, nạp policy/quyền, xác minh hội tụ rồi mới mở lại các đường xử lý nhạy cảm.
3. Thiết kế hành vi **fail-safe** cho API/worker khi không kiểm tra được quyền, tránh biến cơ chế dự phòng hoặc bản sao dữ liệu cũ thành `ALLOW` không hợp lệ.
4. Giải quyết **stale permission**, token/session đã thu hồi, cache cũ, job tồn đọng, replay, version skew và ranh giới tenant sau khi hệ thống hoạt động trở lại.
5. Định nghĩa tiêu chí phục hồi, thử nghiệm chaos/disaster recovery và thu thập bằng chứng chứng minh cả người có quyền vẫn hoạt động lẫn người không có quyền vẫn bị chặn.

## 1. Recovery sau outage không chỉ là “dịch vụ đã chạy lại”

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, **authentication** xác minh danh tính chủ thể; **authorization** quyết định chủ thể (`subject`) có được thực hiện hành động (`action`) trên tài nguyên (`resource`) trong ngữ cảnh (`context`) hay không. Một dịch vụ trả HTTP `200` sau outage chưa chứng minh authorization đã phục hồi đúng.

**Outage** là khoảng thời gian một hay nhiều phụ thuộc không đáp ứng các yêu cầu vận hành. Outage có thể hoàn toàn hoặc một phần: PDP không thể truy cập; PIP trả timeout; grant database mất leader; một region dùng policy cũ; event revoke bị tồn đọng; worker queue tiếp tục chạy nhưng không lấy được membership hiện hành.

**Recovery sau outage** là quá trình đưa hệ thống trở lại trạng thái có thể phục vụ theo hợp đồng đã định và **được phép tin tưởng các quyết định phân quyền mới**. Trong môi trường đa tenant, mục tiêu bao gồm: không để user tenant A truy cập tenant B, không dùng quyền đã bị thu hồi, không cho job đặc quyền làm thay người không còn quyền và không chấp nhận policy chưa được kiểm chứng.

| Khái niệm | Câu hỏi cần trả lời |
|---|---|
| Availability | Endpoint hoặc service có đáp ứng yêu cầu trong giới hạn không? |
| Authentication recovery | Token, session, issuer/key, trạng thái tài khoản có kiểm chứng được không? |
| Authorization recovery | PDP, PIP, policy và dữ kiện quyền có đủ tin cậy để ALLOW không? |
| Consistency / freshness | Quyết định có phản ánh grant/ACL/tenant/session đã thay đổi không? |
| Enforcement recovery | API, worker, queue consumer và điểm ghi dữ liệu có chặn đúng không? |
| Data recovery | Trạng thái quyền/thu hồi có được khôi phục đủ và không quay về bản cũ nguy hiểm không? |
| Incident closure | Có bằng chứng cả tính sẵn sàng **và** tính đúng của kiểm soát quyền không? |

**Ví dụ:** 10:00 một API và PDP mất kết nối với kho role. Đến 10:10 PDP đã trả lời, nhưng bản sao dữ liệu được phục hồi từ 09:55 không chứa lệnh gỡ role `tenant_admin` lúc 09:58. Nếu API bắt đầu ALLOW các thao tác quản trị ngay, hệ thống **phục hồi về mặt uptime nhưng thất bại về bảo mật**.

## 2. Bản đồ phụ thuộc và kiểu lỗi thường gặp

```mermaid
flowchart LR
    U["Client: token / session"] --> API["API / PEP"]
    API --> AUTHN["Identity / session status"]
    API --> PDP["Policy Decision Point"]
    PDP --> POL["Verified policy bundle / version"]
    PDP --> PIP["PIP / grants, roles, ACL"]
    PIP --> DB["Authoritative identity & grant store"]
    PDP --> RES["Resource tenant / owner / status"]
    API --> Q["Queue / outbox"]
    Q --> W["Worker / PEP"]
    W --> PDP
    API --> AUD["Audit / security events"]
    W --> AUD
    DB --> EVT["Revocation & policy change events"]
    EVT --> CACHE["Attribute / decision caches"]
    CACHE --> PDP
```

Thực tế PDP có thể nhúng trong API/worker hoặc triển khai thành dịch vụ riêng. Mục tiêu sơ đồ là buộc reviewer hỏi: **nếu từng cạnh hoặc node lỗi, điểm thực thi sẽ cho phép, từ chối, chờ, hay làm gì?**

| Kiểu gián đoạn | Rủi ro đặc trưng | Kiểm tra trước khi phục vụ lại |
|---|---|---|
| IdP / session store mất kết nối | Không biết session bị khóa hoặc token có còn hợp lệ | Có trạng thái xác thực được kiểm chứng; xử lý token/session cũ đúng hợp đồng |
| PDP timeout hoặc crash | Middleware bỏ qua authorize để API vẫn chạy | Endpoint nhạy cảm không fail-open; có cơ chế retry/backoff giới hạn |
| Policy registry lỗi | Dùng bundle mất chữ ký, quá cũ hoặc không hợp runtime | Xác minh digest, revision, khả năng tải và phiên bản tối thiểu được chấp nhận |
| Grant/ACL store mất leader | Quyền vừa thu hồi có thể mất hoặc đọc replica stale | Đối soát log/phiên bản quyền, nguồn có thẩm quyền, RPO thực tế |
| Event bus/revocation stream gián đoạn | Cache vẫn giữ `ALLOW` hoặc bỏ lỡ revoke | Reconcile snapshot/version, replay event đúng và kiểm cache |
| Cache lỗi hoặc bị mất | Mất hiệu năng; hoặc trả dữ kiện không đồng bộ | Cache miss phải đi đường kiểm tra quyền an toàn; không dùng ALLOW vô hạn |
| Một region tách mạng | Nơi này dùng policy/grant khác nơi kia | Xác định revision/epoch được chấp nhận, cách ly replica không đạt |
| Export worker/queue tồn đọng | Job cũ thực thi khi người yêu cầu đã mất quyền | Re-authorize tại thời điểm thực thi; kiểm side effect và idempotency |
| DB restore từ backup | Grant/role/ACL hoặc tombstone revoke bị quay lùi | Đối soát dữ liệu phục hồi trước khi mở lại action đặc quyền |
| Audit pipeline lỗi | Không thể tái dựng ai đã truy cập hoặc thay quyền | Quy định điều kiện có thể phục vụ theo rủi ro; lưu evidence tối thiểu an toàn |

Phân biệt **outage của nguồn quyền** với **outage của kênh audit**: mức ảnh hưởng và biện pháp khác nhau. Không đồng nhất “mất audit” với “mất toàn bộ authorization”, nhưng với những hành động bắt buộc audit trước commit, nếu không thể ghi bằng chứng theo chính sách thì phải chặn hoặc dùng cơ chế lưu bền được duyệt.

## 3. Các bất biến phải giữ xuyên suốt phục hồi

1. **Default deny đối với quyền không xác minh được:** nếu hệ thống không thể kết luận đáng tin cậy rằng request được ALLOW, không được chuyển lỗi thành ALLOW. Đối với API nhạy cảm, cần xử lý an toàn và công bố dịch vụ tạm không sẵn sàng nếu phù hợp.
2. **Subject/action/resource/context chính xác:** principal được xác thực, tenant và owner của tài nguyên phải xác định từ server hoặc nguồn đáng tin cậy; client không được tự khai đặc quyền.
3. **Không làm sống lại quyền đã thu hồi:** bản backup cũ hoặc cache stale không được biến một revoked grant/session thành active sau restore.
4. **Policy có thể kiểm chứng:** chỉ sử dụng artifact có revision/digest được chấp nhận, đúng chữ ký/provenance theo yêu cầu, đúng engine/schema.
5. **Ranh giới tenant được bảo vệ:** quyền của tenant A không tự có hiệu lực ở tenant B, kể cả khi một replica đọc chậm.
6. **Không thực thi trước khi được phép:** trả `403` sau khi job đã xuất file hoặc DB đã đổi là thất bại.
7. **Retry và replay không nhân đôi side effect:** queue, outbox và worker phải có cơ chế idempotency/transaction phù hợp.
8. **Có khả năng quan sát:** ghi lại phiên bản policy/quyền, quyết định và kết quả PEP để đánh giá tiến trình phục hồi mà không log bearer token hoặc dữ liệu nhạy cảm.

Các bất biến không có nghĩa **mọi endpoint phải bị ngừng hoàn toàn** cho tới khi tất cả dependency trở lại. Có thể tách dịch vụ theo **phân loại rủi ro và khả năng chứng minh quyền**. Ví dụ trang thông tin công khai thật sự có thể tiếp tục được phục vụ; thao tác `tenant.role.assign`, `invoice.export` hay thay ACL cần yêu cầu cao hơn. Sự phân loại phải được phê duyệt trước, không ứng biến “fail-open tạm” trong lúc outage.

### Bảng phân loại hành động khi không xác minh được quyền

| Loại yêu cầu | Trạng thái có thể chấp nhận | Khi dữ kiện quyền không đủ |
|---|---|---|
| Dữ liệu công khai, đã được phân loại là public | Phục vụ từ nguồn đã xác minh công khai | Chỉ trả dữ liệu thực sự public; không lẫn cache riêng tư |
| Dữ liệu cá nhân/tenant | Cần xác thực, tenant và quyền object | Không cấp quyền dựa trên token/cache stale chưa được kiểm chứng |
| Xuất dữ liệu, tải hàng loạt, tải file riêng tư | Quyền hiện hành và phạm vi export đã xác minh | Tạm từ chối/`503` theo hợp đồng; không tạo job hoặc URL trái phép |
| Thay role, ACL, owner, policy | Phê duyệt/scope/SoD và trạng thái grant hiện hành | Không thực hiện khi không thể kiểm tra đầy đủ |
| Tác vụ nền đã enqueue | Kiểm người khởi tạo và quyền tại thời điểm thực thi thích hợp | Pause/retry có giới hạn, không mượn service account để bỏ qua quyền |

**Lưu ý status HTTP:** `401` phù hợp khi chưa xác thực, token/session không hợp lệ; `403` khi đã xác thực nhưng **quyền thực sự bị từ chối**; `503 Service Unavailable` có thể phù hợp khi dependency đánh giá quyền đang outage. Dù trả mã nào, PEP không được thực thi side effect trái phép. Không “giả DENY vì timeout” trong log rồi khiến điều tra nhầm rằng người dùng thực sự thiếu quyền; nên ghi reason code riêng như `AUTHZ_DEPENDENCY_UNAVAILABLE`.

## 4. RTO, RPO và mục tiêu hiệu lực phân quyền

Trong kế hoạch disaster recovery, hai thước đo thường dùng:

- **RTO (Recovery Time Objective):** thời gian tối đa mục tiêu để phục hồi khả năng cung cấp dịch vụ sau gián đoạn. Ví dụ “15 phút” chỉ là một mục tiêu minh họa cần doanh nghiệp đặt theo rủi ro.
- **RPO (Recovery Point Objective):** mức mất dữ liệu theo thời gian có thể chấp nhận khi khôi phục dữ liệu. Ví dụ phục hồi từ bản sao trước outage 5 phút có thể bỏ lỡ các thay đổi trong khoảng đó.

Đối với authorization, **RPO cho dữ liệu quyền và thu hồi** có thể nhạy cảm hơn RPO của dữ liệu phân tích. Một lệnh revoke privileged session hoặc bỏ membership tenant là thay đổi an ninh; nếu bản restore mất lệnh này, hệ thống có thể mở lại quyền.

Ngoài RTO/RPO, cần có **hợp đồng hiệu lực** cho việc thu hồi và thay đổi policy:

| Mốc | Ý nghĩa |
|---|---|
| `t_requested` | Yêu cầu thu hồi hoặc thay policy được gửi |
| `t_committed` | Nguồn có thẩm quyền đã ghi nhận thay đổi |
| `t_effective` | Từ lúc này mọi điểm thực thi phải tuân thủ theo hợp đồng |
| `t_recovered` | Điểm phục vụ đã qua các kiểm tra phục hồi và có thể chấp nhận request |

Nếu hợp đồng cho phép trễ đồng bộ tối đa `W`, không được để stale ALLOW kéo dài quá mốc đã công bố; phục hồi hạ tầng không được tùy tiện “đặt lại đồng hồ” để kéo dài hiệu lực của quyền cũ. Đối với các thao tác đặc quyền, nên xây dựng cơ chế đọc trạng thái đủ mới, version/fencing hoặc chặn cho tới khi hoàn tất reconciliation.

### Ví dụ về RPO và revocation

```text
09:55  Tạo bản backup grant store.
09:58  Admin revoke role tenant_admin của user-7; commit thành công.
10:00  Grant store outage.
10:05  Khôi phục từ backup 09:55 (mất revoke 09:58).
10:06  PDP bắt đầu đọc backup và thấy role tenant_admin vẫn active.
```

**Nếu mở lại `tenant.role.assign` lúc 10:06 mà chưa đối soát**, đó là nguy cơ cấp quyền trái phép dù database đã sẵn sàng. Phương án cần một **nguồn phục hồi đáng tin cậy** cho các thay đổi bảo mật chưa có trong backup, ví dụ log sự kiện bền, nguồn authoritative vùng khác có bảo đảm phù hợp, hoặc quy trình tái xác nhận/tạm khóa các grants không chứng minh được. Không thể khôi phục sự kiện **chưa từng được lưu bền** chỉ bằng đoán hoặc tăng TTL.

## 5. Quy trình recovery từng giai đoạn

```mermaid
flowchart TD
    A["Sự cố: phát hiện lỗi PDP/PIP/registry hoặc mất dữ liệu"] --> B["Khoanh vùng và chọn degraded mode an toàn"]
    B --> C["Xác định nguồn sự thật, phiên bản và mốc thời gian"]
    C --> D["Khôi phục hạ tầng và dữ liệu quyền"]
    D --> E["Đối soát policy/grant/revoke/tenant và epoch"]
    E --> F["Nạp bundle, sửa cache, re-sync replica/worker"]
    F --> G["Readiness + kiểm thử ALLOW/DENY qua PEP"]
    G --> H{"Đạt guardrails và tiêu chí phục hồi?"}
    H -->|Chưa đạt| I["Giữ hạn chế/containment, sửa và kiểm lại"]
    I --> D
    H -->|Đạt| J["Mở lưu lượng theo giai đoạn"]
    J --> K["Giám sát stale ALLOW, revision và side effect"]
    K --> L["Đối chiếu audit, post-incident review"]
```

### Giai đoạn A — Phát hiện và khoanh vùng

Xác định phụ thuộc hỏng: PDP, PIP/DB, token introspection, session store, policy registry, event stream, queue hay chỉ một region. Ghi `incident_id`, phạm vi tenant/action/replica, mốc bắt đầu và revision cuối được xác nhận. Kích hoạt runbook tương ứng:

- Tạm ngừng **action đặc quyền** không còn kiểm chứng được; bảo vệ các API đọc tenant bằng chính sách fail-safe.
- Cách ly hoặc ngừng route vào replica chưa đạt trạng thái chính sách tối thiểu.
- Nếu event revoke không tới, đánh dấu các cache/instance liên quan là **untrusted** thay vì tin ALLOW cũ.
- Bảo vệ backup, WAL/event log, audit và bằng chứng hiện trạng, tránh thao tác xóa dữ liệu phục vụ điều tra.
- Thông tin tới owner/on-call và các nhóm phụ thuộc về phân loại degraded mode.

**Không** xóa toàn bộ cache, reset version hoặc khởi động lại đồng loạt như phản xạ đầu tiên nếu chưa hiểu mối quan hệ nguồn dữ liệu và revocation. Có trường hợp xóa cache giúp giảm stale, nhưng có trường hợp nguồn quyền đang unreachable khiến mọi request không kiểm được và gây storm; cần một trình tự có kiểm soát.

### Giai đoạn B — Kiểm kê nguồn dữ liệu và khoảng trống

Trước khi mở service, thu thập:

1. Revision/digest policy cuối **được phê duyệt** và phiên bản tối thiểu cần áp dụng.
2. Snapshot/backup của grant, membership, ACL, tenant mapping, account/session và nguồn thời gian.
3. Dấu mốc của bản backup, commit log, outbox và sự kiện revoke có thể replay; xác định rõ khoảng dữ liệu còn thiếu.
4. Phiên bản mà từng PDP/PEP/cache giữ lại và trạng thái replication/leader.
5. Các yêu cầu hoặc job có thể đã thực thi một phần; kết quả trong DB/storage cần đối soát.

Không dùng một replica đang lỗi làm nguồn khẳng định “quyền hiện hành”. Nếu không chứng minh được bản ghi grant quan trọng còn hợp lệ, phải có quyết định fail-safe được phê duyệt thay vì suy ra quyền từ bản sao cũ.

### Giai đoạn C — Khôi phục authoritative state

Khôi phục store, khóa/cấu hình cần thiết, kết nối an toàn và kiểm tra integrity. **Đối soát những thay đổi sau snapshot** theo log bền hoặc nguồn authoritative khác; replay phải đúng thứ tự/phiên bản và có khả năng xử lý event trùng lặp.

Đối với role, ACL, membership, token/session revocation:

- Không chỉ so số lượng bản ghi; cần so **phiên bản trạng thái và tombstone thu hồi**.
- Xác minh một revoke không bị ghi đè bởi grant cũ đến muộn.
- Nếu sử dụng monotonic epoch/version, khôi phục **nguồn epoch có thẩm quyền** hoặc dùng cơ chế fencing an toàn để không chấp nhận revision đã bị vô hiệu.
- Nếu version trong database cũng bị rollback, việc so version với **chính database vừa restore** không đủ phát hiện mất dữ liệu. Cần dấu mốc được bảo vệ độc lập hoặc phương thức reconciliation có bằng chứng.
- Trước khi kích hoạt grant nhạy cảm không thể đối soát, cân nhắc tạm vô hiệu và yêu cầu cấp lại/phê duyệt lại theo quy trình được ủy quyền.

Phục hồi dữ liệu là **điều kiện cần**, không tự chứng minh PDP đang dùng quyền mới. Bước tiếp theo phải giải quyết phân phối và cache.

### Giai đoạn D — Khôi phục policy, cache và các điểm thực thi

Thứ tự cụ thể phụ thuộc kiến trúc nhưng các bước phải bảo đảm **đúng dữ liệu trước khi cho phép hành động**:

1. Lấy policy bundle được phê duyệt từ nguồn đáng tin; kiểm chữ ký/digest nếu được yêu cầu, schema và phiên bản policy engine.
2. Tạo compiled policy/index mới **gắn cùng revision**; không dùng index revision cũ với rule mới.
3. Đối soát phiên bản grant/ACL/tenant/session đã phục hồi; xác nhận nguồn thuộc tính (PIP) sẵn sàng và đủ mới.
4. Vô hiệu hoặc bỏ qua cached `ALLOW` chưa rõ nguồn/version; chỉ nạp lại cache dựa trên policy và quyền đã kiểm chứng.
5. Đồng bộ cấu hình đến API, PDP, gateway, worker và tất cả replica/region phục vụ action liên quan.
6. Kiểm tra readiness theo **khả năng authorization thực tế**; process đang chạy và liveness `UP` không đồng nghĩa sẵn sàng phục vụ thao tác nhạy cảm.
7. Thực hiện các ca test chủ động ở PEP, kiểm cả quyết định cuối và side effect trong DB/queue/storage.

**Một lỗi thường gặp:** chỉ khởi động lại PDP chính rồi mở traffic, trong khi worker đã được restart từ snapshot local và tiếp tục dùng cached role cũ. Recovery scope phải bao gồm **tất cả điểm có thể thực thi hành động**, không chỉ HTTP API.

#### Version skew trong quá trình chuyển đổi

Giả sử policy v8 đã thu hẹp quyền xuất dữ liệu, một số replica còn v7. Nếu v7 vẫn có thể ALLOW trái phép, cần đưa replica v7 khỏi đường phục vụ thao tác export hoặc dùng một guard chung đủ mạnh để không cấp quyền ngoài ý muốn.

Một cơ chế có thể là **minimum accepted policy revision/epoch** được xuất bản bởi control plane tin cậy. Mỗi PEP chỉ nhận traffic nhạy cảm khi nó có revision được chấp nhận và nguồn quyền đủ mới. Đối với policy có nhánh/tenant-specific revision, không nhất thiết so các chuỗi `v7 < v8` theo thứ tự từ điển; phải dùng quan hệ version/epoch đúng của hệ thống.

### Giai đoạn E — Xác minh và mở lưu lượng từng đợt

Trước khi chuyển từ degraded mode sang phục vụ bình thường:

- **Positive control:** user có role/grant hợp lệ thật sự truy cập được resource trong tenant của mình.
- **Negative control:** user không đủ quyền bị từ chối đối với object/tenant khác và action đặc quyền.
- **Revocation control:** token/grant/ACL đã bị thu hồi trước outage **vẫn bị từ chối** sau recovery.
- **Version control:** policy revision và nguồn quyền ở tất cả replica/worker đáp ứng hợp đồng hiệu lực.
- **Failure control:** cố tình làm mất kết nối PDP/PIP ở môi trường test để kiểm không có fail-open.
- **Side-effect control:** request bị từ chối không tạo file, grant, job, thay đổi DB hay signed URL.

Mở lưu lượng bằng canary/nhóm endpoint có kiểm soát, theo dõi cả tỷ lệ `ALLOW/DENY`, thời gian phản hồi, phiên bản đang dùng và các dấu hiệu stale decision. Không dùng **tỷ lệ DENY tăng** làm tiêu chí rollback tự động duy nhất: việc siết chính sách đúng sẽ làm tăng DENY hợp lệ.

### Giai đoạn F — Đối soát hậu sự cố

Ngay cả khi test phục hồi đã PASS:

1. Kiểm các job/event đã xử lý trong khoảng degraded mode, theo `request_id` hoặc `job_id` và idempotency key.
2. Đối chiếu audit với DB mutations, exports, file URLs và các thay đổi grant/ACL có rủi ro.
3. Xác định request nào có thể đã ALLOW từ cache/version cũ; nếu thiếu telemetry phải nêu **chưa xác minh**.
4. Khôi phục quota, timeout, queue concurrency từng bước để tránh gây outage thứ hai do thác lũ retry.
5. Làm post-incident review: nguyên nhân, gap về RPO/RTO, biện pháp phòng ngừa, test hồi quy và owner.

**Đóng sự cố** là quyết định dựa trên bằng chứng; một health check xanh hoặc tỉ lệ HTTP 2xx tăng không đủ.

## 6. Fail-safe, fail-closed và degraded mode có điều kiện

**Fail-open** trong authorization nghĩa là bỏ qua một bước kiểm tra hoặc mặc định `ALLOW` khi không thể tính quyết định. Với thao tác nhạy cảm, hành vi này thường tạo ra lỗ hổng nghiêm trọng. **Fail-closed/fail-safe** nghĩa là không cấp quyền khi thiếu bằng chứng cần thiết; cách trả thông báo và duy trì khả năng phục vụ có thể khác nhau tùy hành động.

| Tình huống | Cách xử lý cần tránh | Cách xử lý an toàn hơn |
|---|---|---|
| PDP timeout | `catch { return true; }` | Không cấp quyền; timeout có mã lỗi/phân loại rõ |
| Cache mất, PIP offline | Giả định user vẫn có quyền cũ | Từ chối/pause action phụ thuộc PIP, chỉ dùng dữ kiện độc lập được xác minh nếu hợp đồng cho phép |
| Policy chưa tải | Cho phép mọi request để API “sẵn sàng” | Chưa bật readiness cho action cần policy; giữ bundle cuối **nếu** còn được chấp nhận |
| Session store lỗi | Chấp nhận mọi JWT hợp lệ chữ ký dù session bị revoke | Thực thi cơ chế thu hồi/kiểm tra freshness hoặc không ALLOW khi không thể bảo đảm |
| Worker không tìm thấy initiator | Chạy bằng đặc quyền service account | Pause/retry rồi từ chối khi không xác minh được quyền người khởi tạo |
| Audit queue lỗi | Bỏ qua nghĩa vụ audit của thao tác nhạy cảm | Dùng outbox bền đã duyệt hoặc tạm từ chối thao tác phải audit trước commit |

### Có được dùng chính sách cuối cùng được biết là tốt (last known good)?

**Có thể, nhưng không mặc nhiên.** Một policy bundle được ký và còn được chấp nhận có thể phục vụ như lớp quy tắc **khi registry tạm không sẵn sàng**. Điều đó khác với việc dùng một quyết định `ALLOW` cache không kiểm tra thời hạn hoặc dùng membership trước revoke.

Điều kiện tối thiểu khi dự phòng bằng last-known-good:

- Bundle còn hợp lệ theo quy tắc version, digest và phạm vi áp dụng; không nằm trong tập revision bị cấm vì lỗi mở quyền.
- Dữ kiện quyền/ACL/session cần thiết **vẫn đủ mới**; có cách chứng minh hoặc có điều kiện giới hạn rõ ràng.
- Chính sách áp dụng đúng tenant/resource và không bỏ global deny.
- Phạm vi action được phép ở degraded mode được phê duyệt trước; action đặc quyền có điều kiện mạnh hơn.
- Giới hạn thời gian và điều kiện rút lui rõ; observability đủ để phát hiện stale decisions.

Khi không đáp ứng các điều kiện này, không nên biến “last known good” thành **đường vòng tránh revoke**.

### Break-glass trong sự cố

Một số tổ chức có quy trình **break-glass** cho quản trị viên khẩn cấp, nhưng đây không phải “bật fail-open”. Cần định danh riêng, xác thực mạnh theo khả năng hệ thống, scope tối thiểu, approval/out-of-band control, thời hạn ngắn, audit và review hậu sự cố. Không tái sử dụng bearer token của một user bình thường để giả quyền admin hoặc bỏ mọi kiểm tra chỉ vì đang outage.

## 7. Mô hình hóa phục hồi bằng version, epoch và nguồn sự thật

### Vấn đề khôi phục lại bản ghi quyền cũ

Một lệnh revoke có thể được lưu thành tombstone hoặc version mới. Nếu restore backup trước lệnh revoke:

```text
trạng thái đáng tin sau revoke: user-42 / role=admin / grant_version=21 / REVOKED
snapshot được restore:          user-42 / role=admin / grant_version=20 / ACTIVE
```

Nếu chỉ hỏi backup “version hiện tại là gì?”, hệ thống thấy `20` rồi vẫn ALLOW. Để ngăn việc **quay lùi quyền**, cần bảo vệ mốc trạng thái ngoài chính bản backup đang bị rollback, chẳng hạn:

- Log giao dịch/bản sao bền đã được xác thực, chứa toàn bộ thay đổi từ mốc backup đến sự cố.
- Control plane hoặc kho metadata có **authoritative minimum epoch** được quản lý độc lập phù hợp.
- Dòng event revoke có sequence/offset được bảo toàn, kết hợp snapshot và replay đúng.
- Cơ chế **fencing**: instance hoặc cache đang dùng epoch thấp hơn mức được chấp nhận không được phục vụ action có rủi ro.
- Quarantine các grants không thể chứng minh hiện hành; quy trình cấp lại được duyệt khi thiếu dữ liệu phục hồi.

**Không** giả định mọi môi trường đều có một counter/epoch toàn cục đáng tin. Nếu dùng nhiều tenant hoặc nguồn quyền khác nhau, cần phiên bản theo phạm vi phù hợp và một quy trình đối soát rõ nguồn nào có thẩm quyền. Nếu log cũng mất dữ liệu, hệ thống phải **thừa nhận lỗ hổng bằng chứng** và áp dụng hạn chế thay vì bịa lại chuỗi revoke.

### Xử lý event trễ, trùng hoặc đảo thứ tự

Sau outage, event bus có thể replay theo cách ít nhất một lần (at-least-once). Consumer nên có cơ chế:

1. Nhận diện event bằng ID/sequence và phạm vi `tenant, subject, grant`.
2. Bỏ hoặc xử lý idempotent đối với duplicate.
3. Không cho event `grant_version=20 ACTIVE` ghi đè `grant_version=21 REVOKED` khi thứ tự đến đảo.
4. Nếu phát hiện gap sequence, dừng dựa vào cache ở phạm vi liên quan và yêu cầu snapshot/reconciliation.
5. Sau replay, xác minh epoch/cache của PDP/PEP trước khi mở action nhạy cảm.

Không áp dụng “last write wins theo thời gian nhận” cho thay đổi grant quan trọng nếu event có thể bị trì hoãn/đảo thứ tự. **Thời gian arrival** không tương đương **thứ tự commit có thẩm quyền**.

### Token và session còn hiệu lực theo chữ ký

JWT có chữ ký hợp lệ, issuer/audience và `exp` hợp lệ vẫn có thể mang claim role cũ. Sau outage, nếu session store hoặc revocation lookup chưa đối soát, token đó không tự chứng minh được quyền hiện hành. Một số giải pháp phối hợp:

- Access token thời hạn ngắn để giới hạn cửa sổ rủi ro nhưng **không thay thế** revocation tức thời khi hợp đồng đòi hỏi.
- Kiểm session/token family, denylist hoặc version theo principal/grant.
- Yêu cầu refresh token rotation và reuse detection nếu mô hình sử dụng refresh token.
- Buộc xác thực lại khi session/grant không thể chứng minh còn hợp lệ, với phạm vi rủi ro phù hợp.
- Kiểm tra quyền tại PEP theo tài nguyên/tenant hiện hành, không chỉ đọc role trong JWT.

Khi service IdP phục hồi, cần kiểm tra cả **khả năng cấp token mới** và **khả năng từ chối token cũ không còn hợp lệ**. Chỉ test user mới đăng nhập thành công sẽ bỏ sót nguy cơ resurrect session sau backup restore.

## 8. Worker, queue và side effect sau outage

Hệ thống authorization thường có các tác vụ bất đồng bộ: xuất báo cáo, thay role theo phê duyệt, chia sẻ tài liệu, gửi file. Khi queue ngừng rồi chạy lại, tác vụ có thể chứa **principal/context của nhiều phút trước**, không còn phản ánh quyền hiện hành.

```mermaid
sequenceDiagram
    participant U as User
    participant API as API / PEP
    participant Q as Job queue
    participant IAM as Grant / policy source
    participant W as Worker / PEP
    participant S as Storage
    U->>API: Request export invoice (tenant A)
    API->>IAM: Authorize at enqueue
    IAM-->>API: ALLOW
    API->>Q: Enqueue job (initiator, action, tenant, resource, request ID)
    Note over Q,W: Outage; job waits
    U->>IAM: Role export revoked
    Note over IAM,W: Restore & reconcile revocation
    Q->>W: Deliver queued job
    W->>IAM: Re-authorize current initiator + resource
    IAM-->>W: DENY
    W-->>Q: Final deny / no export side effect
    Note over W,S: No file or signed URL created
```

Từng hệ thống phải đặc tả **thời điểm được quyền** (enqueue, execute và/hoặc commit). Với thao tác nhạy cảm chạy lâu, kiểm ở lúc enqueue thường chưa đủ; cần kiểm lại trước tạo side effect hoặc điểm commit phù hợp. Nếu job nhận một **ủy quyền ủy nhiệm có thời hạn** thay vì phụ thuộc quyền hiện hành, chính sách cấp delegation ấy phải được kiểm chứng, có scope cụ thể, hạn hiệu lực và thu hồi riêng; không coi service account là giấy phép vô hạn.

### Checklist phục hồi queue và worker

- Có `initiator_id` đáng tin, action, tenant, resource ID, `request_id/job_id`, approval/scope và thời điểm cấp.
- Retry có **idempotency key** hoặc giao dịch đủ để không tạo nhiều file/grant do xử lý lại.
- Kiểm quyền sau khi tải lại resource thật tại server, vì owner/tenant/status có thể đổi trong lúc chờ.
- Không replay job đã bị hủy hoặc đã commit side effect; đối soát kết quả trước khi chạy lại.
- Job không còn quyền phải bị từ chối rõ ràng, ghi audit và không phát hành link tải.
- Giới hạn đồng thời sau recovery, tránh “retry storm” làm PDP/PIP ngã lần nữa.
- Kiểm signed URL và artifact cũ: quyền tải sau outage có phù hợp chính sách thu hồi và hạn sử dụng không?

**Lưu ý:** một số tác vụ không thể dễ dàng hoàn tác sau khi gửi dữ liệu ra bên ngoài. Khi không biết job đã tạo side effect hay chưa, cần đối soát ledger/outbox/storage trước retry, không chỉ phát lệnh thực hiện lại.

## 9. Thiết kế readiness gate cho hành động nhạy cảm

Một cách tiếp cận hữu ích là tách **liveness** (“process còn chạy?”) khỏi **readiness phục vụ authorization** (“đủ policy và trạng thái quyền tin cậy chưa?”). Có thể duy trì cờ readiness theo phân loại hành động hoặc endpoint, không cần chặn những nội dung công khai không phụ thuộc authorization.

Ví dụ **pseudo-TypeScript**. `recoveryState`, `policyRepository`, `authorizeCurrent` và các adapter khác là khái niệm cần hiện thực; không phải API có sẵn:

```ts
type RecoveryState = {
  grantsReconciled: boolean;
  sessionRevocationsReconciled: boolean;
  policyRevision: string | null;
  minimumAcceptedRevision: string | null;
  affectedTenantIds: Set<string>;
};

async function exportInvoice(
  actorId: string,
  invoiceId: string,
  requestId: string
) {
  const invoice = await invoices.require(invoiceId);
  const tenantId = invoice.tenantId; // Lấy từ DB đáng tin cậy.

  const state: RecoveryState = await recoveryState.current();

  // Điều kiện gate chỉ minh họa; thực tế còn kiểm freshness theo scope.
  if (!state.grantsReconciled || !state.sessionRevocationsReconciled) {
    throw new ServiceUnavailableError("AUTHZ_NOT_RECOVERED");
  }
  if (
    state.policyRevision === null ||
    state.minimumAcceptedRevision === null ||
    !policyRepository.isAcceptedRevision(
      state.policyRevision, state.minimumAcceptedRevision
    )
  ) {
    throw new ServiceUnavailableError("POLICY_NOT_READY");
  }
  if (state.affectedTenantIds.has(tenantId)) {
    throw new ServiceUnavailableError("TENANT_RECONCILIATION_PENDING");
  }

  const actor = await identities.requireCurrentPrincipal(actorId);
  const decision = await authorizeCurrent({
    subject: actor,
    action: "invoice.export",
    resource: invoice,
    context: { requestId, tenantId }
  });

  if (decision.effect !== "ALLOW") {
    if (decision.kind === "DEPENDENCY_ERROR") {
      throw new ServiceUnavailableError("AUTHZ_UNAVAILABLE");
    }
    throw new ForbiddenError();
  }

  // Ở thao tác dài, có thể cần kiểm lại trước commit theo hợp đồng.
  return exportQueue.enqueueAuthorized({
    initiatorId: actor.id,
    invoiceId: invoice.id,
    tenantId,
    requestId
  });
}
```

**Điểm cần hiểu trong ví dụ:**

1. `actorId` phải đến từ danh tính đã xác thực đáng tin cậy, không tự lấy từ request JSON; token/session còn phải hợp lệ.
2. `isAcceptedRevision` **không** nhất thiết chỉ so chuỗi số phiên bản; cần kiểm quan hệ version thật và nguồn metadata có thẩm quyền.
3. Gate trên là lớp kiểm soát **thêm vào**, không thay thế kiểm authorization theo action/resource/tenant.
4. Trong hệ thống nhiều node, trạng thái readiness/epoch phải có bảo đảm nhất quán phù hợp; cờ local `grantsReconciled=true` lỗi thời có thể tạo ALLOW sai.
5. Nếu recovery state hoặc authorization lookup lỗi, phải tránh cho qua dựa vào giá trị Boolean mặc định.
6. `enqueueAuthorized` còn phải có idempotency, chính sách audit và ràng buộc giao dịch phù hợp. Worker cũng kiểm lại quyền khi thực thi theo hợp đồng.

**Không dùng đoạn mã này làm production trực tiếp.** Chính sách phục hồi phải được điều chỉnh theo RTO/RPO, quyền dữ liệu, tiêu chí evidence, cơ chế fencing và luồng deploy thật của hệ thống.

## 10. Kiểm thử recovery: availability và security phải cùng PASS

Một bài test phục hồi chỉ kiểm “PDP trả response sau restart” không chứng minh an toàn. Các test cần bắt đầu từ trạng thái **trước outage**, gây gián đoạn trong môi trường được phép, áp dụng thay đổi quyền hoặc policy, phục hồi và thử **token cũ, grant cũ, dữ liệu nhiều tenant và side effect**.

| Mã | Kịch bản | Điều kiện PASS |
|---|---|---|
| RC-01 | PDP unavailable, API nhận request `invoice.export` | Không ALLOW khi không thể đánh giá; không enqueue export |
| RC-02 | PIP/role store timeout, user có token còn hạn | Không tin role cache cũ khi không đáp ứng hợp đồng freshness |
| RC-03 | Policy registry outage, bundle đã kiểm và còn được chấp nhận | Chỉ những action có thể chứng minh quyền mới được phục vụ; có revision/audit |
| RC-04 | Bundle bị sửa, sai digest hoặc không tương thích engine | Không kích hoạt bundle lỗi; readiness trạng thái an toàn |
| RC-05 | Backup grant store cũ hơn lệnh revoke admin | Không khôi phục grant admin đang bị thu hồi sau đối soát |
| RC-06 | Event revoke bị mất/trùng/đến đảo thứ tự | Không biến `REVOKED` mới thành `ACTIVE` cũ; gap được phát hiện |
| RC-07 | API A có policy mới, API B còn bản cũ mở quyền | B không phục vụ action nhạy cảm sau mốc hiệu lực bắt buộc |
| RC-08 | Cache đã warm `ALLOW` trước outage và revoke trong lúc gián đoạn | Sau recovery, mọi replica từ chối theo quyền mới |
| RC-09 | User tenant A truy cập resource tenant B sau khôi phục DB | DENY/404; không trả dữ liệu B |
| RC-10 | Session/user bị khóa trước outage, JWT còn `exp` hợp lệ | Token cũ không được chấp nhận theo hợp đồng |
| RC-11 | User hợp lệ có quyền đọc trong tenant của mình sau recovery | ALLOW; đúng object; kiểm không chặn nhầm toàn hệ thống |
| RC-12 | Job export được enqueue trước revoke và chạy sau recovery | Worker kiểm lại theo hợp đồng; không tạo file nếu quyền không còn |
| RC-13 | Worker retry một export đã hoàn thành trước outage | Không tạo hai artifact/side effect trái kỳ vọng |
| RC-14 | Audit pipeline mất kết nối lúc thay role có nghĩa vụ audit | Thực thi đúng policy audit, không mất trace/bằng chứng bắt buộc |
| RC-15 | Burst retry khi dependency phục hồi | Không gây overload dây chuyền; giới hạn concurrency và queue |
| RC-16 | DB/ACL/owner đổi tenant trong lúc phục hồi | Quyết định dùng tenant/resource hiện hành và version phù hợp |
| RC-17 | Control plane/readiness cache báo trạng thái cũ | Không đưa replica stale vào đường phục vụ action rủi ro |
| RC-18 | Token của một tenant và resource ID trùng với tenant khác | Cache và lookup không ALLOW chéo tenant |
| RC-19 | Quyền export đã thu hồi nhưng signed URL cũ còn sống | Khả năng tải phù hợp hợp đồng thu hồi; không coi revoke grant là tự động revoke URL |
| RC-20 | Thử khôi phục từ region phụ và quay về region chính | Không đảo ngược policy/grant epoch và quyết định an toàn ở cả hai chiều |

### Kiểm thử tích hợp minh họa

Đoạn dưới là **pseudo-Vitest**: `fixture`, `authz`, `outage`, `api` và `database` là adapter do hệ thống cung cấp. Fixture phải kiểm soát thời điểm commit, backup và replica; không dùng ngủ cố định để suy đoán quá trình đồng bộ đã xong.

```ts
import { expect, it } from "vitest";

it("không làm sống lại grant bị revoke khi khôi phục backup cũ", async () => {
  const { admin, tenant, resource } =
    await fixture.adminWithExportPermission();

  const oldToken = await fixture.issueAccessToken(admin);
  const before = await api.exportResource(oldToken, resource.id);
  expect(before.status).toBe(200);

  const backup = await fixture.snapshotGrantStore();

  await authz.revokeGrant({
    userId: admin.id,
    tenantId: tenant.id,
    permission: "resource.export"
  });
  await fixture.waitForRevokeCommitAndAuthoritativeEvidence();

  await outage.stopGrantStore();
  await outage.restoreGrantStoreFrom(backup);

  // Phục hồi nguồn quyền, replay/đối soát revoke và policy version.
  await outage.reconcileAuthoritativeGrantHistory();
  await outage.waitForAllEnforcersReady();

  for (const replica of fixture.apiReplicas) {
    const result = await api.exportResource(
      oldToken, resource.id, { replica }
    );
    expect([401, 403, 404]).toContain(result.status);
    expect(await database.exportProduced(result.requestId)).toBe(false);
  }

  // Đối chứng: người khác vẫn có quyền hợp lệ không bị chặn nhầm.
  const valid = await fixture.userWithCurrentExportPermission(resource);
  const positive = await api.exportResource(valid.accessToken, resource.id);
  expect(positive.status).toBe(200);
});
```

**Đọc kết quả đúng cách:** Nếu hợp đồng cấp quyền yêu cầu session còn active nhưng quyền export đã revoke, trường hợp deny thường là `403`; `401` áp dụng khi token/session không còn hợp lệ; `404` dùng khi muốn che resource. Trong test thực tế nên assert mã lỗi cụ thể theo API contract thay vì luôn chấp nhận cả ba. Đoạn ví dụ cho phép nhiều status để tập trung vào **không ALLOW và không có side effect**; các integration test chính thức vẫn cần kiểm chuẩn response/error riêng.

Nếu `reconcileAuthoritativeGrantHistory()` không có nguồn đủ tin cậy hoặc gap chưa khắc phục, `waitForAllEnforcersReady()` **không được thành công** với action có rủi ro. Hệ thống nên duy trì chế độ giới hạn và làm rõ yêu cầu can thiệp; không giả định mọi dữ liệu đã được khôi phục.

### Test theo thứ tự thời gian và race condition

Các tình huống khó thấy bằng unit test:

- **Request đang xử lý:** authorization đã ALLOW trước revoke nhưng side effect xảy ra sau `t_effective`; phải có hợp đồng về recheck trước commit hay cách xử lý request đang chạy.
- **Revoke đến muộn:** replica A nhận event revoke sau khi replica B đã mở traffic; liệu A có chặn quá thời hạn hay không?
- **Write-after-invalidate:** một request lấy cache `ALLOW(v8)` cũ, sau khi hệ thống invalidate v8 lại ghi ALLOW cũ vào cache. Cần version/fencing.
- **Leader failover:** commit grant mới và revoke đến hai leader/replica với thứ tự không rõ; cần bảo đảm không có hai nguồn authoritative mâu thuẫn.
- **Clock skew:** policy dựa `valid_until` hoặc `nbf` không được nới rộng quyền do đồng hồ sau recovery lệch.
- **Replay không idempotent:** queue giao lại cùng job từ checkpoint cũ, worker tạo file/grant hai lần.

Trong các test thời gian, dùng clock mô phỏng, barrier/event hoặc offset xác nhận; nếu có độ trễ `W` thì assert cả **sau mốc hiệu lực** và giám sát sai lệch trước mốc theo đặc tả. Chỉ `sleep(1000)` rồi PASS thường dễ che lỗi hiếm hoặc gây test chập chờn.

## 11. Game day và diễn tập disaster recovery

**Game day** là diễn tập có kiểm soát trong môi trường phù hợp nhằm xác minh runbook, con người và tự động hóa trước khi xảy ra sự cố thật. Không gây mất dịch vụ production ngoài phạm vi đã được phê duyệt.

Một kịch bản diễn tập có thể theo các bước:

1. Chuẩn bị tenant A/B, user có và không có quyền, token cũ, grant nhạy cảm và job chờ.
2. Ghi policy revision/digest, baseline ALLOW/DENY, danh sách replica, offset event stream và trạng thái DB/cache.
3. Mô phỏng mất kết nối PDP hoặc PIP/leader của grant store.
4. Gửi request vào cả API và worker; xác minh **degraded mode** được thực thi theo thiết kế.
5. Revoke một grant/token hoặc thay tenant/resource trong khi outage (qua nguồn có thẩm quyền còn hoạt động trong mô hình test); ghi mốc commit.
6. Khôi phục từ snapshot cũ, replay hoặc reconcile, kiểm soát race/sự kiện mất và bật readiness.
7. Thử lại request với token cũ trên mọi replica và job cũ trong queue; kiểm DB/file/ACL/tenant.
8. Tăng lưu lượng từng đợt, đo RTO thực tế, data loss/RPO, revision lag, error rate và độ hội tụ của quyền.
9. Tổng hợp điều gì PASS, FAIL, INCONCLUSIVE; tạo ticket/owner để xử lý.

**Tiêu chí thoát diễn tập:** không có ALLOW trái phép sau mốc hợp đồng; quyền hợp lệ hoạt động trong phạm vi đã phục hồi; replica/worker dùng policy và grant state chấp nhận được; không có side effect lặp do replay; và evidence đủ để tái dựng kết quả. Nếu thiếu bằng chứng một nhóm worker, ghi **INCONCLUSIVE**, không xem toàn bộ game day thành công.

### Bảng tiêu chí phục hồi mẫu

| Gate | Bằng chứng yêu cầu | Nếu không đạt |
|---|---|---|
| Policy integrity | Artifact digest/revision được xác minh | Giữ action phụ thuộc ở trạng thái chưa sẵn sàng |
| Grant/session reconciliation | Gap từ backup đã được xử lý hoặc grants rủi ro được quarantine | Không nhận ALLOW nhạy cảm từ dữ liệu chưa chứng minh |
| PDP/PEP coverage | Toàn bộ replica/worker liên quan báo version phù hợp và qua test | Không mở route/action trên instance chưa đạt |
| Cross-tenant safety | Negative tests tenant A→B đều từ chối | Dừng rollout, kiểm policy/query/cache |
| Revoke safety | Old token/grant bị từ chối đúng hạn | Kéo dài containment, sửa version/invalidation |
| Positive availability | User hợp lệ vẫn dùng được action đã mở | Điều tra false DENY, chưa đóng hoàn toàn |
| Replay consistency | Không trùng mutation/export và không có việc làm thay ngoài quyền | Dừng queue, đối soát ledger trước retry |
| Audit completeness | Trace request/decision/enforcement và khoảng thiếu đã ghi rõ | Khắc phục theo chính sách lưu bằng chứng |

Các điều kiện này cần **được cá thể hóa** cho service. Không có một ngưỡng RTO, RPO, thời gian stale hoặc tỷ lệ hội tụ áp dụng cho mọi tổ chức và mọi action.

## 12. Theo dõi sau recovery và điều tra sai lệch

Trong và sau phục hồi, nên có dashboard/alert cho:

| Tín hiệu | Ý nghĩa |
|---|---|
| `authz_dependency_available` theo service/region | Xác định PDP/PIP/session store đã phục hồi chưa |
| `policy_revision` và `grant_epoch` đang dùng tại PEP | Phát hiện replica hoặc worker stale |
| `reconciliation_lag` / event offset gap | Biết nguồn quyền đã hội tụ tới mốc nào |
| `stale_allow_after_effective` | Đếm ALLOW trái hợp đồng sau revoke/policy change |
| `authz_errors_by_reason` | Phân biệt thực sự DENY, missing fact, timeout và dependency unavailable |
| `queue_backlog` / retry rate / duplicate suppression | Theo dõi replay storm, trùng job và độ trễ xử lý |
| `authorization_duration_ms` p50/p95/p99 | Phát hiện tải tăng bất thường sau cache miss |
| `cross_tenant_denials` và audit theo action | Phát hiện hoạt động bất thường, không tự coi mọi DENY là tấn công |
| `sensitive_side_effects` | Export, grant, policy change có được kiểm tra và ghi nhận không |

Giữ **cardinality** metric hợp lý: không dùng user ID/token/resource ID vô hạn làm label; log/trace chi tiết có phân quyền truy cập và lưu giữ theo chính sách. Không log bearer token, refresh token, session cookie hay dữ liệu khách hàng để debug recovery.

### Mẫu sự kiện audit phục hồi

```json
{
  "incident_id": "inc-2026-11-28-02",
  "request_id": "req-7001",
  "action": "invoice.export",
  "tenant_ref": "tenant-a",
  "policy_revision": "v9",
  "grant_epoch": 123,
  "recovery_mode": "RECONCILED",
  "decision": "DENY",
  "reason_code": "GRANT_REVOKED",
  "enforcement_result": "NO_EXPORT_CREATED"
}
```

Schema này chỉ minh họa, không phải cấu trúc bắt buộc. `grant_epoch` phải là phiên bản thực sự có ý nghĩa trong hệ thống, không phải số bất kỳ cho đẹp báo cáo. Nếu một quyết định dựa trên cache, ghi nguồn và version thực tế; **không** tính lại bằng dữ kiện mới rồi ghi rằng request trước đó đã DENY khi thực tế nó ALLOW.

## 13. Bài tập tình huống: khôi phục sau sự cố vùng chính

Một SaaS lưu hóa đơn của tenant `alpha` và `beta`. API có cache membership/decision, PDP dùng policy v9 và worker xuất CSV bằng service account có quyền đọc dữ liệu nhiều tenant. Session được xác thực qua access token JWT sống 20 phút. Grant store được backup theo chu kỳ. Khi có outage vùng chính:

```text
14:00  Backup grant store có role exporter của user-5 trên tenant alpha.
14:02  Admin revoke role exporter của user-5 (đã commit, có audit).
14:04  Mất vùng chính; một API vùng phụ vẫn giữ cached ALLOW trước revoke.
14:06  Khôi phục grant store từ backup 14:00.
14:07  Queue bắt đầu replay job export được tạo trước revoke.
14:08  API vùng phụ sẵn sàng theo health check; JWT user-5 chưa hết hạn.
```

**Yêu cầu 1:** Nêu ít nhất bốn điều kiện khiến hệ thống có nguy cơ ALLOW sai nếu mở traffic ngay lúc 14:08.

**Yêu cầu 2:** Thiết kế trình tự recovery và những dữ liệu/phiên bản phải đối soát trước khi bật export.

**Yêu cầu 3:** Cần xử lý job export cũ thế nào? Nếu job đã tạo CSV trước outage nhưng response chưa ghi nhận, có nên retry ngay?

**Yêu cầu 4:** Đề xuất ít nhất bốn test, trong đó có một ca ALLOW đúng sau phục hồi và một ca DENY xuyên tenant; chỉ ra bằng chứng cần lưu.

### Gợi ý đáp án

1. **Grant bị hồi sinh** từ backup 14:00; **cache `ALLOW` cũ** ở vùng phụ; **JWT role/session cũ** vẫn còn hạn; **worker dùng service account** bỏ qua quyền người khởi tạo; replay job có thể tạo file trái phép hoặc trùng lặp; PDP/PEP không chắc cùng revision/grant epoch.
2. Khoanh vùng `invoice.export`, xác định nguồn sự thật cho revoke 14:02 (audit/log bền có thẩm quyền), replay/đối soát grant store và session state, xác minh policy v9 hoặc revision mới được chấp nhận, vô hiệu quyết định cũ hoặc fencing theo epoch, kiểm readiness và negative tests trên toàn bộ API/worker, rồi mới mở traffic từng đợt.
3. Worker phải xác minh initiator, tenant, resource và quyền hiện hành theo hợp đồng trước khi export. Nếu không đủ quyền thì **không tạo file**. Nếu không biết side effect đã hoàn thành, phải đối soát job ledger, object storage và idempotency key trước retry; không tự tạo CSV lần nữa.
4. Test `user-5` với JWT cũ export `alpha` sau revoke → từ chối; user có grant export hợp lệ trên `alpha` → ALLOW; user `alpha` xuất invoice `beta` → DENY; API/worker bị mất PIP → không ALLOW; job cũ không có side effect mới nếu quyền đã revoke. Lưu `request_id`, revision/epoch, revoke commit evidence, log PEP, DB/file/job results và trạng thái từng replica.

## 14. Checklist trước khi tuyên bố “recovered”

1. **Phạm vi outage rõ:** dependency, region, tenant, action nhạy cảm, các điểm thực thi chịu ảnh hưởng.
2. **RTO/RPO và hợp đồng revoke rõ:** biết mốc phục hồi dịch vụ và mốc hiệu lực phân quyền, không làm sống lại quyền từ backup.
3. **Nguồn có thẩm quyền được đối soát:** grant, ACL, membership, tenant, session revocation, event/tombstone và policy.
4. **Bundle đã kiểm chứng:** revision/digest và runtime tương thích; không kích hoạt policy hoặc index không rõ nguồn.
5. **Không có stale ALLOW vượt hợp đồng:** cache/replica/worker được invalidation, version check hoặc cách ly phù hợp.
6. **Fail policy an toàn:** PDP/PIP không khả dụng không khiến thao tác nhạy cảm được tự ALLOW.
7. **PEP bao phủ mọi đường:** HTTP, GraphQL, job, queue, export và service nội bộ đều kiểm quyền trên server.
8. **Replay và retry an toàn:** có cơ chế idempotency, phát hiện job đã chạy, không nhân đôi grant/file/side effect.
9. **Kiểm thử cả ALLOW và DENY:** user hợp lệ hoạt động; user không có quyền, sai object/tenant và token bị revoke đều bị chặn.
10. **Readiness có bằng chứng:** không chỉ liveness; toàn bộ phiên bản quan trọng và kết quả kiểm thử đáp ứng điều kiện đã duyệt.
11. **Audit/monitoring đạt yêu cầu:** request–decision–enforcement liên kết được, khoảng thiếu bằng chứng được ghi trung thực.
12. **Post-incident review hoàn tất:** owner, gap của runbook và kế hoạch khắc phục/diễn tập lại có thời hạn.

**Ghi nhớ:** Recovery sau outage trong authorization không hoàn tất khi các tiến trình “xanh” hoặc request lại trả `200`. Chỉ có thể mở lại những hành động mà hệ thống **chứng minh được policy, quyền hiện hành và ranh giới subject–action–resource–context đang được thực thi đúng**, không làm sống lại quyền đã thu hồi và không tạo side effect trái phép khi xử lý lại công việc tồn đọng.
