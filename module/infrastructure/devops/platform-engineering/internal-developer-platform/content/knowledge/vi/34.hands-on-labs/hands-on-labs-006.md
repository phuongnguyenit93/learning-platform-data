# Kiểm thử gửi lặp, lỗi một phần và dọn tài nguyên tạo chưa hoàn tất

## 1. Mục tiêu của bài thực hành

Một **Internal Developer Platform (IDP)** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Một workflow self-service có thể tạo catalog record, repository, database, identity binding, DNS record và workload. Các bước này gọi nhiều hệ thống khác nhau; mỗi hệ thống có thể commit độc lập, timeout hoặc trả kết quả chậm.

Bài lab này mô phỏng một tình huống thường gặp: developer gửi yêu cầu tạo service hai lần, provider đã tạo database nhưng response bị mất, bước deploy thất bại và một số tài nguyên cần được giữ lại hoặc dọn có kiểm soát. Bạn sẽ kiểm tra operation state, idempotency, provider readback, compensation và cleanup.

Bài tập dùng API và tên trạng thái minh họa. Hãy ánh xạ chúng sang contract của IDP sandbox đang sử dụng; không giả định endpoint ví dụ là API có sẵn trong mọi nền tảng.

### Kết quả cần đạt

Sau lab, bạn có thể:

1. Tạo một service thử nghiệm với owner và operation ID có thể truy vết.
2. Gửi lặp cùng một request và xác minh không tạo resource trùng.
3. Phân biệt retry cùng idempotency key với request mới.
4. Mô phỏng provider commit thành công nhưng response bị mất.
5. Đưa operation ở trạng thái UNKNOWN về trạng thái xác định bằng reconciliation.
6. Làm workflow thất bại sau khi một phần tài nguyên đã được tạo.
7. Chọn giữ, adopt hoặc cleanup từng resource theo preconditions.
8. Xử lý cleanup timeout mà không xóa nhầm resource.
9. Xác minh provider inventory, catalog và operation state hội tụ.
10. Thu thập evidence và đóng lab mà không để lại tài nguyên ngoài ý muốn.

## 2. Mô hình workflow sẽ kiểm thử

Lab sử dụng một service giả lập tên `orders-lab` với các thành phần:

| Thành phần | Mục đích | Nơi kiểm tra |
| --- | --- | --- |
| Catalog record | Lưu service identity và owner | IDP catalog |
| Repository | Chứa source scaffold | Git sandbox hoặc provider simulator |
| Database | Lưu dữ liệu thử nghiệm | Cloud sandbox/provider simulator |
| Identity binding | Cho workload truy cập database | Identity sandbox |
| Deployment | Chạy service trong namespace lab | Runtime sandbox |
| Operation | Theo dõi toàn bộ workflow | Operation API/portal |

Workflow dự kiến:

~~~mermaid
flowchart TD
    A[Submit create-service] --> B[Validate owner and policy]
    B --> C[Create catalog record]
    C --> D[Create repository]
    D --> E[Provision database]
    E --> F[Create identity binding]
    F --> G[Deploy workload]
    G --> H[Verify health]
    H --> I[Mark service READY]
    G -->|Injected failure| J[Recovery decision]
    J --> K[Reconcile, retain or compensate]
~~~

Không phải mọi lab environment đều có đủ provider thật. Nếu chỉ có simulator, hãy xác minh simulator state và contract của adapter; ghi rõ phần nào chưa được kiểm tra với provider thật.

## 3. Chuẩn bị sandbox an toàn

Chỉ thực hiện các thao tác tạo/xóa trong tenant, account hoặc namespace dành riêng cho lab.

### Điều kiện trước khi bắt đầu

- Có quyền tạo resource trong sandbox.
- Có một owner/team thử nghiệm được phép dùng.
- Có quota và budget giới hạn.
- Có thể xem operation history và provider inventory.
- Có provider simulator hoặc fault-injection switch cho các bài timeout.
- Có cách kiểm tra resource ID và tag.
- Có cleanup owner và thời hạn hết hạn.
- Không dùng production credentials, dữ liệu khách hàng hoặc secret thật.

### Không tiếp tục nếu

- Base URL đang trỏ tới production.
- Không xác định được account/project/region.
- Không biết resource nào được phép xóa.
- Sandbox có shared database hoặc shared network resource mà chưa rõ owner.
- Không có cách dừng fault injection.
- Không có quyền đọc provider state để xác minh kết quả.

### Lab variables

Các giá trị dưới đây là placeholder. Thay bằng endpoint/token của sandbox theo hướng dẫn tại môi trường thực tế.

~~~sh
export IDP_BASE_URL="https://idp-sandbox.example.invalid"
export SANDBOX_TOKEN="<sandbox-token>"
export LAB_OWNER="group:default/platform-lab"
export LAB_RUN_ID="lab-2026-12-01-a17"
export LAB_SERVICE="orders-lab-a17"
~~~

Không commit token vào repository, không dán token vào feedback hoặc log. Nếu môi trường cung cấp CLI, dùng CLI tương đương với các request HTTP trong bài.

## 4. Kiểm tra target và baseline inventory

Trước khi tạo resource, xác minh target.

~~~sh
curl --fail --silent --show-error \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  "$IDP_BASE_URL/v1/sandbox"
~~~

Response minh họa:

~~~json
{
  "environment": "sandbox",
  "account": "lab-account",
  "region": "region-a",
  "allowProvisioning": true,
  "allowDelete": true
}
~~~

Nếu response không xác nhận sandbox, dừng lab. Lưu baseline inventory để phân biệt resource có sẵn với resource do bài thực hành tạo.

~~~sh
curl --fail --silent --show-error \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  "$IDP_BASE_URL/v1/resources?tag=lab-run:$LAB_RUN_ID"
~~~

Kết quả ban đầu nên rỗng. Nếu có resource trùng LAB_RUN_ID, chọn run ID mới; không tái sử dụng resource cũ hoặc xóa chúng theo phỏng đoán.

## 5. Ghi lại test plan và expected outcome

Trước khi gửi request, tạo một test record trong ghi chú lab.

| Trường | Giá trị |
| --- | --- |
| Lab run ID | Giá trị LAB_RUN_ID |
| Service | Giá trị LAB_SERVICE |
| Owner | Giá trị LAB_OWNER |
| Environment | Sandbox |
| Request intent | Create service |
| Idempotency key | Một key ổn định cho logical request |
| Expected resource count | Một catalog record, một repository và tối đa một resource mỗi kind |
| Cleanup deadline | Theo TTL của sandbox |
| Evidence location | Operation ID, resource IDs, provider readback |

Mỗi bài tập cần ghi: thao tác, fault được inject, operation state kỳ vọng, provider state kỳ vọng và bằng chứng thực tế. Nếu actual result khác expected, dừng bước tiếp theo và điều tra.

## 6. Bài 1 — Tạo service theo happy path

Bắt đầu với request hợp lệ và không bật fault injection.

### Gửi request

~~~sh
curl --fail --silent --show-error \
  -X POST "$IDP_BASE_URL/v1/service-requests" \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: $LAB_RUN_ID-create-service" \
  -d '{
    "name": "orders-lab-a17",
    "ownerRef": "group:default/platform-lab",
    "template": "http-service-standard",
    "environment": "sandbox",
    "labRunId": "lab-2026-12-01-a17"
  }'
~~~

Endpoint, field và header là ví dụ. Dùng contract tương đương của môi trường thực tế.

Response có thể trả HTTP 202 cùng operation ID:

~~~json
{
  "operationId": "op-lab-a17-001",
  "phase": "QUEUED",
  "statusUrl": "/v1/operations/op-lab-a17-001"
}
~~~

Lưu operation ID. Theo dõi operation cho tới terminal state.

~~~sh
curl --fail --silent --show-error \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  "$IDP_BASE_URL/v1/operations/op-lab-a17-001"
~~~

### Kết quả mong đợi

- Operation chuyển từ QUEUED sang RUNNING rồi SUCCEEDED.
- Catalog record có đúng service name và owner.
- Repository có operation provenance.
- Resource IDs được ghi vào operation/catalog.
- Service chỉ hiển thị READY sau khi deployment health pass.
- Provider inventory có resource đúng run ID.

Nếu môi trường chưa hỗ trợ toàn bộ workflow, ghi lại step chưa được triển khai; không đánh dấu lab pass chỉ vì API trả 202.

## 7. Bài 2 — Gửi lặp cùng request và cùng idempotency key

Đây là bài kiểm tra duplicate submission. Dùng lại chính payload và cùng idempotency key ở Bài 1.

~~~sh
curl --fail --silent --show-error \
  -X POST "$IDP_BASE_URL/v1/service-requests" \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: $LAB_RUN_ID-create-service" \
  -d '{
    "name": "orders-lab-a17",
    "ownerRef": "group:default/platform-lab",
    "template": "http-service-standard",
    "environment": "sandbox",
    "labRunId": "lab-2026-12-01-a17"
  }'
~~~

### Kiểm tra

- API trả lại operation đã có hoặc chỉ ra request đang xử lý.
- Không tạo catalog record thứ hai.
- Không tạo repository thứ hai.
- Không provision database thứ hai.
- Operation history ghi nhận duplicate/replay nếu contract hỗ trợ.
- Resource IDs vẫn giống lần gửi đầu.

Idempotency key phải đại diện cho cùng một logical intent. Cùng key nhưng payload khác cần bị từ chối bằng conflict, không âm thầm dùng kết quả cũ cho request mới.

### Bài kiểm tra bổ sung

Thay một field như template hoặc owner nhưng vẫn dùng key cũ. Expected outcome là conflict/validation error. Không tạo resource mới. Sau đó khôi phục payload đúng và xác minh operation gốc vẫn nguyên vẹn.

## 8. Bài 3 — Gửi đồng thời hai request giống nhau

Nếu sandbox có concurrency test hoặc có thể chạy hai client, gửi hai request cùng payload và cùng idempotency key gần như đồng thời.

Ví dụ chạy trong hai terminal riêng, cùng dùng key:

~~~sh
curl --silent --show-error -X POST "$IDP_BASE_URL/v1/service-requests" \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: $LAB_RUN_ID-concurrent-create" \
  -d '{"name":"orders-lab-concurrent","ownerRef":"group:default/platform-lab","environment":"sandbox"}'
~~~

### Expected outcome

- Chỉ một logical operation được tạo.
- Cả hai caller nhận cùng operation reference hoặc response tương đương.
- Không có hai resource cùng logical identity.
- State transition có một writer hợp lệ.
- Audit có thể truy ra cả hai lần submit.

Nếu có hai operation hoặc hai resource, ghi lại evidence và dừng. Đây là lỗi concurrency/idempotency cần sửa trước khi bật retry tự động ở production.

## 9. Bài 4 — Provider commit thành công nhưng response bị mất

Đây là failure mode quan trọng nhất của lab. Cần provider simulator hoặc fault proxy có khả năng thực hiện commit rồi drop response.

### Cấu hình fault

Bật fault cho đúng một operation/step:
- Target: database provision.
- Fault: commit resource, drop response.
- Scope: LAB_RUN_ID hiện tại.
- Count: một lần.
- Auto-disable: sau khi fault được kích hoạt.

Không inject fault vào provider dùng chung hoặc resource ngoài lab.

### Gửi request

Dùng một service name mới, ví dụ `orders-lab-timeout`, và một idempotency key mới.

~~~sh
curl --silent --show-error \
  -X POST "$IDP_BASE_URL/v1/service-requests" \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: $LAB_RUN_ID-timeout-create" \
  -d '{
    "name": "orders-lab-timeout",
    "ownerRef": "group:default/platform-lab",
    "template": "http-service-standard",
    "environment": "sandbox",
    "labRunId": "lab-2026-12-01-a17"
  }'
~~~

### Kết quả cần quan sát

- Workflow không kết luận chắc chắn rằng database chưa được tạo.
- Step chuyển UNKNOWN, PROVIDER_PENDING hoặc RECONCILING theo contract.
- Provider simulator/inventory cho thấy một database đã được commit.
- Operation chưa báo SUCCEEDED nếu các bước sau chưa hoàn tất.
- Không gửi create request mới với idempotency key khác để “thử lại”.

### Reconcile

Query provider bằng operation ID, idempotency key hoặc tag provenance.

~~~sh
curl --fail --silent --show-error \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  "$IDP_BASE_URL/v1/provider-resources?tag=lab-run:$LAB_RUN_ID"
~~~

Nếu tìm được resource phù hợp, adapter phải liên kết resource ID với operation hiện tại. Sau đó resume workflow hoặc chuyển sang recovery theo policy.

### Assertion

Một logical database intent chỉ có một provider resource ID. Gửi lại cùng request/key sau reconciliation không được tạo database thứ hai.

## 10. Bài 5 — Lỗi ở bước sau khi database đã được tạo

Mô phỏng identity binding hoặc deployment bị từ chối sau khi database đã tồn tại.

### Fault scenario

- Catalog create: success.
- Repository create: success.
- Database provision: success.
- Identity binding: policy deny hoặc provider error.
- Deployment: chưa chạy.

Chọn một reason code có thể tái hiện, ví dụ `IDENTITY_POLICY_DENIED`. Không dùng lỗi ngẫu nhiên không thể kiểm soát.

### Theo dõi operation

~~~sh
curl --fail --silent --show-error \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  "$IDP_BASE_URL/v1/operations/<operation-id>"
~~~

Expected:
- Operation không được đánh dấu READY/SUCCEEDED.
- Completed steps giữ nguyên evidence.
- Failed step có reason code và retry classification.
- Database vẫn có resource ID và owner.
- Workflow ghi rõ recovery strategy: retry, compensate, retain hoặc manual review.

### Quyết định xử lý database

Trả lời các câu hỏi:
1. Database có chứa dữ liệu không?
2. Có consumer hoặc connection nào đã dùng không?
3. Owner đã adopt resource chưa?
4. Retention policy có cho phép xóa không?
5. Có thể resume workflow sau khi sửa identity policy không?

Nếu chưa có data và owner chưa adopt, policy có thể cho phép cleanup sau approval. Nếu có data/consumer hoặc không rõ, giữ resource và chuyển review.

## 11. Bài 6 — Kiểm tra compensation khi deployment thất bại

Tạo một operation mới và inject admission failure tại deployment, ví dụ image signature không hợp lệ.

### Expected state

- Catalog record giữ lịch sử operation.
- Repository không bị xóa nếu đã có commit hoặc retention requirement.
- Database được giữ hoặc retire theo data/owner policy.
- Identity binding chưa dùng có thể được revoke nếu preconditions đạt.
- DNS chưa publish traffic hoặc được remove sau khi xác minh.
- Deployment không được hiển thị READY.
- Operation chuyển COMPENSATING, COMPENSATED hoặc RECOVERY_REQUIRED theo kết quả thực tế.

### Kiểm tra từng compensation

| Resource | Preconditions | Evidence sau hành động |
| --- | --- | --- |
| Identity binding | Đúng owner/operation, chưa có consumer | Provider xác nhận revoked |
| DNS record | Đúng operation, không có traffic/consumer | Authoritative readback |
| Database | Không data, không consumer, retention cho phép | Provider xác nhận deleted hoặc retained |
| Repository | Không có developer commit, cleanup policy cho phép | Repo archived/deleted theo policy |
| Catalog record | Giữ audit/lifecycle history | Phase phản ánh failure/recovery |

Compensation thất bại không được che bằng một trạng thái FAILED chung. Resource còn tồn tại phải có trạng thái và next action rõ.

## 12. Bài 7 — Cleanup timeout sau khi provider đã xóa resource

Một delete request cũng có thể commit nhưng response bị mất.

### Cấu hình fault

- Chọn một resource lab rỗng, được xác nhận thuộc LAB_RUN_ID.
- Bật fault commit-delete-then-drop-response.
- Chỉ áp dụng cho resource ID cụ thể.
- Không dùng wildcard hoặc bulk delete.

### Thực hiện cleanup

~~~sh
curl --silent --show-error \
  -X POST "$IDP_BASE_URL/v1/resources/<resource-id>/cleanup" \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  -H "Idempotency-Key: $LAB_RUN_ID-cleanup-<resource-id>"
~~~

### Expected outcome

- Operation cleanup chuyển UNKNOWN/RECONCILING.
- Không gửi delete lặp với key mới.
- Provider readback xác định resource đã biến mất hay vẫn tồn tại.
- Nếu đã xóa, control plane cập nhật DELETED.
- Nếu chưa xóa, retry cùng logical cleanup operation theo policy.
- Catalog/IaC references được xử lý nhất quán.

Delete API trả 202 chỉ xác nhận request được nhận. Phải poll/readback tới trạng thái terminal.

## 13. Bài 8 — Phát hiện resource mồ côi bằng inventory

Sau các bài fault, so sánh ba nguồn:
1. Operation store.
2. IDP catalog/IaC state.
3. Provider inventory.

### Truy vấn minh họa

~~~sh
curl --fail --silent --show-error \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  "$IDP_BASE_URL/v1/resources?tag=lab-run:$LAB_RUN_ID"

curl --fail --silent --show-error \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  "$IDP_BASE_URL/v1/operations?labRunId=$LAB_RUN_ID"

curl --fail --silent --show-error \
  -H "Authorization: Bearer $SANDBOX_TOKEN" \
  "$IDP_BASE_URL/v1/catalog/components?labRunId=$LAB_RUN_ID"
~~~

Endpoint chỉ là ví dụ. Nếu hệ thống không có filter labRunId, dùng operation IDs và provider IDs đã ghi.

### Đối chiếu

| Provider | Catalog/State | Nhận định |
| --- | --- | --- |
| Có | Có owner và operation | Managed resource |
| Có | Không có mapping | Orphan candidate, cần verify |
| Không | Có mapping | Dangling reference hoặc provider read chưa nhất quán |
| Có | Operation FAILED | Có thể là partial side effect |
| Không rõ | Bất kỳ | UNKNOWN, không cleanup |
| Có | Owner khác hoặc shared | Không thuộc cleanup của lab |

Không xóa resource chỉ vì một inventory query trả rỗng. Kiểm tra source freshness, provider account/region và direct readback.

## 14. Bài 9 — Quarantine và owner review

Chọn một resource được đánh dấu ORPHAN_SUSPECTED trong sandbox.

### Thực hiện

1. Ghi provider resource ID và operation ID liên quan.
2. Xác minh account/project/region.
3. Kiểm tra tags, owner, creation timestamp.
4. Kiểm tra data, consumer và network exposure.
5. Đánh dấu QUARANTINED nếu policy hỗ trợ.
6. Chặn cleanup tự động trong lúc review.
7. Chọn adopt, retain, retire hoặc manual review.

Quarantine không nhất thiết phải disable resource. Với database đang có consumer, giữ nguyên data plane và chỉ hạn chế các thao tác destructive. Ghi rõ người chịu trách nhiệm trong thời gian quarantine.

## 15. Bài 10 — Thực hiện adoption hoặc cleanup có precondition

Chỉ thực hiện trên resource lab đã được xác minh.

### Adoption

Nếu resource cần giữ:
- Tạo logical resource record.
- Gắn provider ID.
- Gắn owner và service reference.
- Ghi source là orphan-recovery/adoption.
- Import/rebind vào state backend theo contract.
- Chạy read-only reconciliation.
- Xác minh không có create/replace/delete ngoài dự kiến.

### Cleanup

Nếu resource đủ điều kiện xóa:
- Kiểm tra không có data/consumer.
- Kiểm tra không có legal hold/retention.
- Xác minh owner chưa claim/adopt.
- Xác minh resource ID và generation.
- Tạo cleanup operation riêng.
- Chạy dry-run/preview nếu có.
- Thực hiện delete với idempotency key ổn định.
- Provider readback xác nhận terminal state.

Không dùng tên resource làm điều kiện xóa duy nhất. Nếu owner hoặc data state chưa rõ, chọn manual review.

## 16. Bài 11 — Retry sau khi sửa nguyên nhân

Một số failure có thể sửa được, ví dụ thiếu quyền hoặc policy input sai.

### Quy trình

1. Giữ operation history cũ.
2. Xác định failed step và reason code.
3. Sửa input/policy/permission theo quy trình được phép.
4. Kiểm tra các completed resources còn hợp lệ.
5. Chọn resume operation hoặc tạo operation mới có liên kết.
6. Reuse resource bằng immutable provider ID nếu policy cho phép.
7. Không chạy lại completed side effect.
8. Xác minh deployment và service health.

Nếu platform không hỗ trợ resume, tạo request mới có liên kết tới operation cũ và resource adoption plan rõ. Không xóa lịch sử cũ hoặc giả vờ request mới là retry của operation trước.

## 17. Kiểm tra idempotency key và request identity

Dùng bảng sau để đánh giá behavior:

| Request | Payload | Idempotency key | Expected |
| --- | --- | --- | --- |
| A | P1 | K1 | Tạo operation/resource |
| B | P1 | K1 | Replay/return operation A |
| C | P2 khác P1 | K1 | Conflict |
| D | P1 | K2 | Logical request mới; uniqueness policy quyết định |
| E | P1, gửi đồng thời | K1 | Một logical operation |

Lưu ý: key khác nhau có thể đại diện một intent mới. Nếu service name hoặc business identity phải unique, uniqueness constraint vẫn phải ngăn resource trùng. Idempotency và business uniqueness giải quyết hai vấn đề liên quan nhưng không giống nhau.

## 18. Kiểm tra operation state machine

Dùng operation history để xác minh transition.

~~~text
QUEUED
  -> RUNNING
  -> RECONCILING
  -> RUNNING
  -> SUCCEEDED

QUEUED
  -> RUNNING
  -> COMPENSATING
  -> COMPENSATED

QUEUED
  -> RUNNING
  -> COMPENSATING
  -> RECOVERY_REQUIRED
~~~

Không phải mọi workflow đều dùng đúng các tên state này. Điều cần kiểm tra:
- Transition hợp lệ và monotonic.
- Completed step có evidence.
- Unknown outcome không bị coi là failure chắc chắn.
- Terminal state không bị event cũ ghi đè.
- Compensation state được theo dõi riêng.
- Caller không thể tự khai operation SUCCEEDED.

## 19. Ghi evidence cho mỗi bài

Mỗi bài cần có bằng chứng trước/sau.

### Evidence record

~~~yaml
labRunId: lab-2026-12-01-a17
testCase: provider-commit-response-lost
request:
  idempotencyKey: lab-2026-12-01-a17-timeout-create
  operationId: op-lab-a17-002
fault:
  type: commit-then-drop-response
  targetStep: database-provision
observed:
  operationPhase: RECONCILING
  providerResourceCount: 1
  catalogResourceCount: 1
assertions:
  duplicateResource: false
  ownerVerified: true
  finalStateConsistent: true
result: PASS
~~~

Không lưu token, secret, raw customer data hoặc nội dung request nhạy cảm vào evidence. Nếu test fail, ghi actual result và mở issue; không sửa evidence để khớp expected.

## 20. Đối chiếu kết quả cuối cùng

Sau khi hoàn tất các bài, tạo bảng reconciliation.

| Resource kind | Expected | Actual | Owner verified | Action |
| --- | ---: | ---: | --- | --- |
| Catalog component | Theo test case | Ghi số thực tế | Có/Không | Retain/archive |
| Repository | Tối đa một mỗi intent | Ghi số thực tế | Có/Không | Retain/archive |
| Database | Tối đa một mỗi intent | Ghi provider IDs | Có/Không | Retain/delete theo policy |
| Identity binding | Theo workflow | Ghi số thực tế | Có/Không | Revoke/retain |
| DNS record | Theo workflow | Ghi số thực tế | Có/Không | Remove/retain |
| Deployment | Theo workflow | Ghi observed state | Có/Không | Delete/retain |
| Unknown resource | 0 khi đóng lab | Ghi số thực tế | Không áp dụng | Investigate |

Đừng chỉ đếm số lượng. So sánh provider IDs, owner, operation provenance, lifecycle state và actual status.

## 21. Dọn lab theo thứ tự dependency

Cleanup cuối lab cần giữ đúng thứ tự và ownership.

### Trước khi dọn

- Dừng fault injection và xác minh đã disable.
- Liệt kê tất cả resource theo LAB_RUN_ID.
- Đối chiếu provider inventory với catalog và operation history.
- Xác định resource nào cần retain để làm evidence.
- Xác định resource nào đã được adopt hoặc shared.
- Xác nhận data/retention policy.
- Kiểm tra cleanup approval và quyền.

### Thứ tự gợi ý

1. Drain/scale down workload thử nghiệm.
2. Gỡ DNS route/endpoint nếu thuộc lab và không còn traffic.
3. Revoke identity binding không còn consumer.
4. Xử lý secret/certificate references theo rotation/revoke policy.
5. Archive/delete repository theo policy.
6. Delete database/queue/storage chỉ khi rỗng, không consumer và được phép.
7. Xóa network/load balancer artifacts theo dependency.
8. Cập nhật catalog và operation lifecycle.
9. Provider readback xác nhận trạng thái cuối.
10. Lưu cleanup evidence rồi đóng lab.

Thứ tự thực tế tùy dependency graph. Không xóa database trước khi xác minh workload đã dừng và không còn consumer.

## 22. Cleanup verification

Sau mỗi delete:
- Poll provider operation tới terminal.
- Query resource bằng immutable ID.
- Kiểm tra catalog/IaC reference.
- Kiểm tra finalizer/cleanup job.
- Kiểm tra provider inventory sau convergence window.
- Ghi timestamp và evidence.

Sau toàn bộ cleanup, query lại theo LAB_RUN_ID. Kết quả phải là:
- Không còn resource cần delete.
- Resource được retain có owner, lý do và expiry/review date.
- Không còn operation UNKNOWN.
- Không còn compensation pending.
- Không còn secret/identity binding ngoài dự kiến.
- Không còn DNS/network artifact trỏ tới workload đã xóa.

Nếu provider inventory có eventual consistency, chờ cửa sổ convergence được định nghĩa và direct-read resource trước khi kết luận.

## 23. Troubleshooting các kết quả thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Hai operation cùng một request | Idempotency store/lock không hoạt động | Kiểm tra key, transaction và concurrency |
| Hai database cùng service | Retry key thay đổi hoặc uniqueness thiếu | Đối chiếu operation/provider IDs |
| Operation FAILED nhưng DB tồn tại | Provider commit trước timeout | Query provider và reconcile |
| Operation READY nhưng deploy chưa healthy | Sai postcondition/state transition | Kiểm tra observed runtime state |
| Cleanup báo success nhưng resource còn | API accepted chưa terminal hoặc stale read | Poll provider operation/direct read |
| Resource biến mất khỏi catalog nhưng còn ở cloud | Control-plane mapping bị xóa trước | Inventory và adoption |
| Finalizer stuck | Controller lỗi hoặc provider unavailable | Kiểm tra finalizer owner/events |
| Resource bị xóa sau owner claim | Race giữa cleanup và adoption | Expected revision, lease/fencing |
| Không tìm thấy resource sau create | Sai account/region hoặc inventory stale | Kiểm tra target và provider request ID |

## 24. Các lỗi cần dừng lab ngay

Dừng và báo sandbox owner nếu:
- Request vô tình trỏ production.
- Fault injection tác động ngoài LAB_RUN_ID.
- Có resource không rõ owner hoặc chứa dữ liệu thật.
- Cleanup preview cho thấy resource ngoài scope.
- Resource shared bị đưa vào cleanup.
- Có duplicate resource ở account ngoài lab.
- Token/secret bị lộ trong output.
- Provider state không thể xác minh.
- Delete operation ảnh hưởng dependency không được phê duyệt.

Không cố “dọn nhanh” khi không chắc resource thuộc ai. Chuyển manual review và giữ evidence.

## 25. Reset lab và xác minh sạch

Nếu sandbox hỗ trợ reset theo run ID, dùng chức năng được cung cấp và xác minh kết quả.

~~~sh
curl --fail --silent --show-error \
  -X POST "$IDP_BASE_URL/v1/sandbox-runs/$LAB_RUN_ID/reset" \
  -H "Authorization: Bearer $SANDBOX_TOKEN"
~~~

Đây là endpoint minh họa, không chạy nếu môi trường không công bố chức năng reset. Reset phải có semantics rõ và chỉ target resource do run này tạo.

Sau reset, query lại provider inventory, catalog và operation store. Nếu resource retained, ghi rõ owner/reason và không đánh dấu sandbox sạch cho tới khi có người chịu trách nhiệm.

## 26. Đánh giá pass/fail cho toàn lab

### PASS khi

- Duplicate request cùng key không tạo side effect trùng.
- Same key/different payload bị conflict.
- Commit-then-timeout được reconcile thành một resource.
- Operation không báo READY trước health verification.
- Partial failure giữ/cleanup resource theo policy.
- Compensation timeout được reconcile trước retry.
- Orphan candidate được quarantine và owner review.
- Cleanup chỉ tác động resource có provenance và precondition hợp lệ.
- Provider, catalog và operation state hội tụ.
- Không còn unknown/pending cleanup ngoài recovery case được ghi nhận.

### FAIL khi

- Retry tạo resource trùng.
- Timeout bị xem như chắc chắn chưa commit.
- Operation báo success khi postcondition chưa đạt.
- Cleanup xóa resource có owner/data/consumer chưa rõ.
- Resource bị mất mapping mà không có recovery path.
- Compensation lỗi nhưng operation bị đóng.
- Không thể truy vết ai/operation nào tạo hoặc xóa resource.
- Lab để lại resource không có owner và expiry.

Một lab FAIL vẫn có giá trị nếu evidence đầy đủ và issue được ghi lại. Không chỉnh expected result chỉ để làm test pass.

## 27. Bài tập mở rộng

### Thử thách A — Owner claim trong lúc cleanup chờ

1. Đánh dấu một resource lab là ORPHAN_SUSPECTED.
2. Tạo cleanup plan ở trạng thái pending.
3. Cho owner claim/adopt resource trước khi executor chạy.
4. Resume cleanup worker.
5. Xác minh expected revision/adoption state ngăn delete.

### Thử thách B — Worker crash sau provider commit

1. Bật fault crash sau create commit nhưng trước persist resource ID.
2. Restart worker.
3. Xác minh operation được load từ durable store.
4. Query provider theo idempotency key.
5. Rebind resource và tiếp tục workflow.
6. Xác minh chỉ có một provider resource.

### Thử thách C — Compensation thất bại

1. Tạo database và identity binding.
2. Làm deploy fail.
3. Inject lỗi vào revoke identity.
4. Xác minh operation ở COMPENSATING/RECOVERY_REQUIRED.
5. Phục hồi identity provider.
6. Retry compensation với cùng logical key.
7. Verify binding cuối cùng revoked hoặc được owner giữ lại có lý do.

### Thử thách D — Inventory stale

1. Cho provider inventory trả snapshot cũ.
2. Direct-read resource bằng provider ID.
3. Xác minh classifier không đánh dấu resource là absent.
4. Chờ inventory watermark cập nhật.
5. So sánh kết quả sau convergence.

## 28. Báo cáo kết quả lab

Báo cáo ngắn nên gồm:

~~~text
LAB RUN
  run_id:
  environment:
  owner:
  start_time:
  end_time:

TESTS
  duplicate_same_key:
  same_key_different_payload:
  concurrent_duplicate:
  provider_commit_response_lost:
  partial_workflow_failure:
  compensation_failure:
  cleanup_commit_response_lost:
  orphan_detection:
  adoption_or_cleanup:
  final_reconciliation:

RESOURCE SUMMARY
  created:
  retained:
  adopted:
  deleted:
  unknown:
  orphan_remaining:

EVIDENCE
  operation_ids:
  provider_resource_ids:
  audit_refs:
  issues:

RESULT
  PASS / FAIL / BLOCKED
  follow_up_owner:
  cleanup_verified:
~~~

Không đưa access token, secret, email hoặc raw user data vào báo cáo. Nếu còn resource retained, báo cáo phải ghi owner và ngày review.

## 29. Câu hỏi tự kiểm tra

1. Vì sao gửi cùng payload hai lần chưa đủ để chứng minh idempotency?
2. Khi nào cùng idempotency key phải trả conflict?
3. Provider đã commit nhưng response mất thì operation nên ở trạng thái nào?
4. Vì sao không retry create bằng key mới sau timeout?
5. Khi deploy fail, tại sao database không nhất thiết phải bị xóa?
6. Preconditions nào cần có trước khi revoke identity hoặc xóa database?
7. Vì sao delete request accepted không chứng minh resource đã bị xóa?
8. Làm thế nào phân biệt orphan thật với inventory stale?
9. Tại sao adoption có thể an toàn hơn cleanup?
10. Những nguồn nào cần đối chiếu trước khi đóng lab?
11. Điều gì ngăn owner claim và cleanup worker xung đột?
12. Bằng chứng nào chứng minh lab không để lại tài nguyên mồ côi?

**Kết luận:** lab này kiểm tra một chuỗi failure thực tế của IDP: request gửi lặp, provider commit nhưng response bị mất, workflow thất bại sau khi một phần tài nguyên đã được tạo và cleanup có thể timeout. Hãy dùng idempotency key ổn định, operation state bền vững, provider readback và reconciliation trước retry; quyết định retain, adopt hoặc delete dựa trên owner, consumer, data và policy. Chỉ đóng lab khi provider inventory, catalog và operation history đã đối chiếu, mọi resource còn lại có owner/lý do rõ ràng và cleanup evidence xác nhận trạng thái cuối.
