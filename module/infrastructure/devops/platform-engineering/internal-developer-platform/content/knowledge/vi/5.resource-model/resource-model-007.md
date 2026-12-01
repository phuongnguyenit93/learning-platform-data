# Phân biệt trạng thái mong muốn, trạng thái quan sát được và trạng thái hiệu lực

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Để những thao tác này có thể tự động hóa và phục hồi khi gặp lỗi, nền tảng cần mô hình hóa trạng thái tài nguyên một cách rõ ràng. Ba khái niệm quan trọng là **trạng thái mong muốn** (desired state), **trạng thái quan sát được** (observed state) và **trạng thái hiệu lực** (effective state).

Ba trạng thái trả lời ba câu hỏi khác nhau:

- **Desired state:** người dùng hoặc hệ thống khai báo muốn tài nguyên có cấu hình và vòng đời như thế nào?
- **Effective state:** sau khi áp dụng mặc định, policy, quota, phụ thuộc và khả năng của provider, cấu hình mục tiêu nào thực sự được chấp nhận để thực thi?
- **Observed state:** hệ thống đích đang có tài nguyên và cấu hình thực tế ra sao tại thời điểm quan sát?

Ví dụ, lập trình viên yêu cầu một database development có dung lượng 20 GB. Policy của nền tảng giới hạn môi trường development ở 10 GB và template mặc định bật mã hóa. Yêu cầu ban đầu là desired state. Sau khi chuẩn hóa, kiểm tra policy và áp dụng mặc định, effective state có thể là database 10 GB, có mã hóa. Provider trả về thông tin database thực tế đang tồn tại là observed state. Nếu provider mới cấp được database 8 GB hoặc mã hóa chưa bật, observed state chưa khớp effective state và controller cần tiếp tục xử lý hoặc báo lỗi.

## 1. Ba khái niệm và mối quan hệ

### Trạng thái mong muốn (desired state)

Desired state biểu diễn ý định khai báo về tài nguyên. Nó thường đến từ thao tác self-service của lập trình viên, template, cấu hình do team quản lý hoặc một hệ thống tự động. Desired state có thể mô tả:

- Tài nguyên cần tồn tại hay cần được thu hồi.
- Loại tài nguyên, kích thước, vùng, runtime và phiên bản.
- Cấu hình mạng, nhãn, quyền truy cập và chính sách backup.
- Quan hệ với service, môi trường hoặc tài nguyên phụ thuộc.
- Các thuộc tính vận hành như số replica, giới hạn CPU/memory hoặc thời gian tồn tại.

Desired state nên mô tả kết quả mà người dùng muốn đạt được thay vì liệt kê từng lệnh phải chạy. Ví dụ, “đảm bảo namespace `team-commerce-dev` tồn tại với quota 4 CPU và 8 GiB memory” là một khai báo trạng thái. Controller có thể quyết định cần tạo mới, cập nhật hay không làm gì dựa trên trạng thái hiện tại.

Desired state thường được lưu bền vững và có phiên bản. Khi người dùng thay đổi cấu hình từ 4 CPU lên 6 CPU, nền tảng cần biết đó là một thế hệ cấu hình mới để theo dõi việc thực thi và tránh nhầm kết quả cũ với yêu cầu mới.

### Trạng thái quan sát được (observed state)

Observed state là dữ liệu đọc được từ hệ thống thực thi hoặc provider, phản ánh tình trạng tài nguyên tại thời điểm quan sát. Nguồn có thể là Kubernetes API, cloud API, database service, hệ thống CI/CD hoặc một controller chuyên biệt.

Observed state có thể gồm:

- Tài nguyên có tồn tại hay không.
- ID do provider cấp, địa chỉ truy cập và thời điểm tạo.
- Cấu hình provider báo cáo, chẳng hạn kích thước, region, replica hoặc network binding.
- Trạng thái hoạt động như `creating`, `ready`, `degraded`, `deleting` hoặc `error`.
- Điều kiện sức khỏe, lỗi gần nhất và thời điểm cập nhật cuối.

Observed state là ảnh chụp theo thời gian, không phải sự thật bất biến. API của provider có thể trả dữ liệu trễ, cache có thể chưa đồng bộ và sự kiện có thể đến không đúng thứ tự. Vì vậy, hệ thống cần lưu thời điểm quan sát và nguồn dữ liệu, đồng thời có cơ chế đọc lại khi quyết định quan trọng phụ thuộc vào độ mới.

### Trạng thái hiệu lực (effective state)

Trong mô hình của IDP, effective state là cấu hình mục tiêu đã được nền tảng chuẩn hóa và chấp nhận sau khi áp dụng các quy tắc có liên quan. Nó thể hiện điều mà hệ thống sẽ cố gắng duy trì ở tài nguyên thực tế.

Effective state có thể được hình thành từ:

- Desired state do người dùng hoặc hệ thống gửi lên.
- Giá trị mặc định từ template hoặc platform profile.
- Policy về quyền, quota, vùng triển khai, bảo mật và tiêu chuẩn vận hành.
- Các giá trị được suy ra từ môi trường hoặc quan hệ phụ thuộc.
- Khả năng thực tế của provider và giới hạn của loại tài nguyên.
- Các biến đổi được chấp thuận trong quá trình admission hoặc provisioning.

Effective state giúp phân biệt ý định ban đầu với cấu hình hợp lệ mà nền tảng có thể triển khai. Nó cũng tạo ra điểm kiểm tra rõ ràng trước khi gọi provider. Nếu yêu cầu không thể được chấp nhận, hệ thống cần từ chối hoặc đưa vào trạng thái chờ quyết định; không nên âm thầm tạo một effective state khác mà người dùng không được thông báo.

Thuật ngữ effective state có thể được các nền tảng khác nhau sử dụng theo cách khác nhau. Trong bài này, nó được dùng theo nghĩa “cấu hình mục tiêu đã giải quyết và được chấp thuận”. Nó không đồng nghĩa với observed state, vốn mô tả kết quả đang có ở hệ thống đích.

## 2. Luồng từ ý định đến tài nguyên thực tế

Ba trạng thái tạo thành một chu trình kiểm soát:

```mermaid
flowchart TB
    USER["Lập trình viên / Template / Automation"] --> DES["Desired state<br/>Ý định khai báo"]
    DES --> VALIDATE["Chuẩn hóa và kiểm tra<br/>Identity · Policy · Quota · Defaults"]
    VALIDATE -->|Được chấp nhận| EFF["Effective state<br/>Cấu hình mục tiêu"]
    VALIDATE -->|Không hợp lệ| REJECT["Từ chối hoặc chờ phê duyệt"]
    EFF --> CTRL["Controller / Reconciler"]
    CTRL --> PROVIDER["Cloud · Kubernetes · Database · CI/CD"]
    PROVIDER --> OBS["Observed state<br/>Tình trạng thực tế"]
    OBS --> COMPARE["So sánh và đánh giá sai lệch"]
    COMPARE -->|Đã khớp| READY["Converged / Ready"]
    COMPARE -->|Còn sai lệch| CTRL
    COMPARE -->|Lỗi hoặc cần quyết định| ACTION["Retry · Escalate · Approval"]
    ACTION --> CTRL
```

Luồng điển hình gồm các bước:

1. Người dùng gửi desired state qua portal, CLI hoặc API.
2. API xác thực principal, kiểm tra quyền và xác nhận dữ liệu đầu vào.
3. Nền tảng áp dụng defaults, policy, quota và thông tin phụ thuộc để tính effective state.
4. Nếu yêu cầu được chấp nhận, hệ thống lưu cấu hình mục tiêu và tạo hoặc cập nhật workflow.
5. Controller hoặc worker gọi provider để đưa tài nguyên về effective state.
6. Hệ thống đọc observed state từ provider và so sánh với effective state.
7. Nếu đã khớp theo tiêu chí đã định nghĩa, tài nguyên được đánh dấu hội tụ; nếu chưa, controller tiếp tục reconcile hoặc báo lỗi cần can thiệp.

Một request được tiếp nhận thành công không có nghĩa tài nguyên đã sẵn sàng. Tương tự, một lệnh provider trả về thành công chưa chắc chứng minh mọi thuộc tính mong muốn đã được áp dụng. Nền tảng cần xác nhận observed state theo điều kiện readiness thay vì chỉ dựa vào kết quả của một API call.

## 3. Ví dụ: cấp namespace development

Giả sử `team-commerce` yêu cầu namespace Kubernetes có quota CPU và memory cụ thể.

**Desired state do người dùng khai báo:**

```yaml
resource:
  kind: namespace
  name: team-commerce-dev
  environment: development
  owner: team-commerce
  requested:
    cpu: "6"
    memory: 12Gi
    networkAccess: internal
```

Policy của tổ chức giới hạn namespace development ở 4 CPU và 8 GiB memory. Template mặc định yêu cầu label owner, environment và bật network policy nội bộ. Sau khi đánh giá, nền tảng tạo effective state:

```yaml
resource:
  kind: namespace
  name: team-commerce-dev
  owner: team-commerce
  effective:
    cpuQuota: "4"
    memoryQuota: 8Gi
    networkAccess: internal
    labels:
      owner: team-commerce
      environment: development
    networkPolicy: default-internal
  policyVersion: dev-namespace-v3
```

Trong ví dụ này, effective state nhỏ hơn mức CPU và memory người dùng yêu cầu. Đây là một thay đổi có ý nghĩa đối với người dùng, vì vậy IDP cần trả thông tin rằng quota đã áp dụng giới hạn 4 CPU và 8 GiB, kèm đường dẫn yêu cầu nâng quota nếu có quy trình ngoại lệ. Nếu policy quy định yêu cầu vượt quota phải bị từ chối thay vì tự giảm, kết quả phải là deny; nền tảng không được tự chọn cách diễn giải khác.

Sau khi controller gửi cấu hình tới Kubernetes, observed state có thể được đọc như sau:

```yaml
observed:
  exists: true
  phase: Active
  cpuQuota: "4"
  memoryQuota: 8Gi
  labels:
    owner: team-commerce
    environment: development
  networkPolicy: default-internal
  lastObservedAt: "2026-12-01T09:20:00Z"
```

Nếu các thuộc tính được quản lý đã khớp với effective state và các điều kiện readiness đạt yêu cầu, resource có thể được đánh dấu `Ready`. Nếu namespace tồn tại nhưng network policy chưa được tạo, observed state vẫn chưa hội tụ và controller cần tiếp tục thực hiện bước còn thiếu.

## 4. Tính toán effective state một cách minh bạch

Effective state không nên là một phép biến đổi khó giải thích. Nền tảng cần xác định thứ tự áp dụng và nguồn của từng giá trị. Một trình tự thường dùng là:

1. Xác thực cấu trúc và kiểu dữ liệu của yêu cầu.
2. Xác định principal, team, service và môi trường liên quan.
3. Nạp template version và defaults áp dụng.
4. Đánh giá policy, quota, giới hạn và điều kiện phê duyệt.
5. Chuẩn hóa đơn vị, tên, nhãn và các tham số provider.
6. Kiểm tra capability của provider và các phụ thuộc bắt buộc.
7. Tạo effective state, ghi nhận nguồn giá trị và policy version.

Thứ tự cụ thể có thể khác nhau. Ví dụ, policy có thể cấm một giá trị ngay khi nhận request, hoặc áp dụng một default bắt buộc sau khi template được chọn. Điều quan trọng là các quy tắc không mâu thuẫn, có thứ tự xác định và có thể kiểm thử.

### Phân biệt mặc định, ràng buộc và ghi đè

- **Default:** giá trị được điền khi người dùng không cung cấp, ví dụ storage class mặc định.
- **Constraint:** giới hạn mà giá trị phải tuân thủ, ví dụ tối đa 4 CPU cho môi trường development.
- **Mutation có kiểm soát:** biến đổi giá trị theo quy tắc công bố, ví dụ thêm label bắt buộc hoặc chuẩn hóa tên.
- **Override được phê duyệt:** ngoại lệ có owner, lý do, thời hạn và audit record.

Không nên gộp tất cả thành “giá trị cuối” mà không giữ nguồn gốc. Khi người dùng thắc mắc vì sao yêu cầu 6 CPU nhưng chỉ được cấp 4 CPU, nền tảng cần giải thích được policy nào đã áp dụng, phiên bản nào và có cách yêu cầu ngoại lệ hay không.

### Yêu cầu không thể thỏa mãn

Nếu provider không hỗ trợ thuộc tính bắt buộc hoặc policy xung đột với template, nền tảng cần có quyết định rõ ràng:

- Từ chối request với mã lỗi và lý do có thể hành động.
- Yêu cầu người dùng chọn một cấu hình khác.
- Chuyển sang trạng thái chờ phê duyệt nếu quy trình cho phép ngoại lệ.
- Chọn một provider hoặc profile thay thế nếu lựa chọn đó đã được công bố và được người dùng chấp thuận.

Không được âm thầm bỏ qua một thuộc tính bảo mật hoặc thay đổi cấu hình quan trọng chỉ để workflow báo thành công.

## 5. Reconciliation: đưa trạng thái thực tế về mục tiêu

Reconciliation là quá trình liên tục hoặc lặp lại so sánh trạng thái quan sát được với trạng thái mục tiêu, rồi thực hiện hành động cần thiết để giảm sai lệch. Controller thường thực hiện vòng lặp này.

Một vòng reconcile có thể diễn ra như sau:

1. Đọc effective state và phiên bản mong muốn hiện tại.
2. Đọc observed state từ provider hoặc cache có quy tắc freshness rõ ràng.
3. Tính toán phần khác biệt giữa hai trạng thái.
4. Xác định hành động cần thực hiện: create, update, wait, delete, retry hoặc escalate.
5. Thực thi hành động bằng danh tính có quyền tối thiểu.
6. Đọc lại observed state để xác nhận kết quả.
7. Ghi condition, thời điểm và lỗi gần nhất; lên lịch reconcile tiếp theo nếu cần.

Ví dụ pseudo-code:

```text
function reconcile(resource):
    target = loadEffectiveState(resource.id)
    actual = provider.observe(resource.providerRef)

    if target.lifecycle == "absent":
        if actual.exists:
            provider.delete(actual.id)
            return WAITING_FOR_DELETION
        return CONVERGED

    if not actual.exists:
        provider.create(target)
        return PROGRESSING

    diff = compareManagedFields(target, actual)
    if diff.isEmpty:
        return CONVERGED

    provider.apply(diff)
    return PROGRESSING
```

Đây là pseudo-code mô tả ý tưởng. Controller thực tế cần xử lý timeout, lỗi tạm thời, retry có backoff, khóa hoặc điều phối thao tác đồng thời, giới hạn tốc độ và kết quả không xác định khi provider mất kết nối.

### Idempotency và khả năng phục hồi

Reconcile có thể chạy nhiều lần vì worker khởi động lại, event bị gửi lặp hoặc provider phản hồi chậm. Do đó, thao tác cần idempotent hoặc có cơ chế nhận biết hành động đã thực hiện. “Đảm bảo namespace tồn tại với cấu hình X” thường an toàn hơn “tạo namespace mới” mỗi lần controller chạy.

Nếu lệnh tạo đã tới provider nhưng phản hồi bị mất, controller không nên lập tức gửi một lệnh tạo khác. Nó cần đọc lại trạng thái hoặc tra cứu theo idempotency key/resource identity để xác định kết quả trước khi retry.

### Reconcile không đồng nghĩa với ghi đè mọi thay đổi

Một số thuộc tính được nền tảng quản lý hoàn toàn; một số thuộc tính có thể được nhóm sản phẩm điều chỉnh; một số khác do provider tự sinh. Controller cần biết field nào thuộc quyền sở hữu của IDP và field nào phải giữ nguyên. So sánh toàn bộ object rồi ghi đè có thể xóa cấu hình do một hệ thống khác quản lý.

Mô hình field ownership hoặc managed fields giúp xác định thành phần nào có quyền thay đổi từng thuộc tính. Với thay đổi thủ công ngoài băng (out-of-band), nền tảng cần policy rõ ràng: tự đưa về trạng thái hiệu lực, cảnh báo và chờ người duyệt, hay chấp nhận thay đổi rồi cập nhật desired state. Quyết định phụ thuộc mức độ nhạy cảm của tài nguyên.

## 6. Drift: khi observed state khác effective state

Drift là sai lệch giữa cấu hình mục tiêu và trạng thái thực tế. Drift có thể xảy ra do thay đổi thủ công, một controller khác, cập nhật provider, thao tác lỗi một phần hoặc dữ liệu trạng thái chưa kịp đồng bộ.

Một số ví dụ:

- Namespace bị sửa quota thủ công vượt giới hạn đã được IDP chấp nhận.
- Network policy bị xóa ngoài dự kiến.
- Database bị thay đổi storage class bởi một automation khác.
- Deployment thực tế có số replica thấp hơn effective state.
- Tài nguyên đã bị xóa trong cloud nhưng catalog vẫn ghi là đang hoạt động.

Không phải mọi khác biệt đều là drift cần tự động sửa. Provider có thể thêm metadata do hệ thống quản lý; địa chỉ IP hoặc resource ID có thể được sinh động; metric quan sát có thể thay đổi liên tục. So sánh nên tập trung vào các field được quản lý và chuẩn hóa dữ liệu trước khi quyết định.

### Cách xử lý drift

| Cách xử lý | Khi phù hợp | Điểm cần lưu ý |
|---|---|---|
| Auto-remediate | Quy tắc rõ, hành động an toàn và tài nguyên thuộc quyền quản lý của IDP | Ghi audit, giới hạn tốc độ và tránh vòng lặp sửa lỗi |
| Alert-only | Thay đổi có rủi ro hoặc cần đánh giá của con người | Cần owner và thời hạn xử lý cảnh báo |
| Require approval | Tài nguyên production hoặc thay đổi có tác động lớn | Hiển thị diff, người phê duyệt và thời hạn |
| Adopt observed state | Thay đổi được xác nhận là hợp lệ và cần trở thành cấu hình mục tiêu mới | Cập nhật desired/effective state và lưu lý do |
| Quarantine / restrict | Vi phạm nghiêm trọng cần ngăn mở rộng tác động | Có quy trình phục hồi và tránh làm gián đoạn ngoài dự kiến |

IDP nên phân loại drift theo mức độ nghiêm trọng và loại thuộc tính. Một label mô tả có thể chỉ cần cảnh báo; một network rule làm lộ tài nguyên có thể cần phản ứng nhanh theo policy. Mọi hành động sửa đổi nên có audit trail và khả năng truy ngược về nguyên nhân.

## 7. Trạng thái hội tụ và điều kiện sẵn sàng

Không nên dùng một trường `status` duy nhất để mô tả mọi khía cạnh. Tài nguyên có thể tồn tại nhưng chưa sẵn sàng; workflow có thể hoàn tất một phần; policy có thể hợp lệ nhưng provider đang mất kết nối.

Một mô hình có thể dùng phase tổng quát cùng các conditions chi tiết:

```yaml
status:
  phase: Progressing
  observedGeneration: 12
  conditions:
    - type: Accepted
      status: "True"
      reason: PolicyPassed
    - type: Provisioned
      status: "True"
      reason: ProviderResourceExists
    - type: Configured
      status: "False"
      reason: NetworkPolicyPending
      message: Network policy chưa được áp dụng
    - type: Ready
      status: "False"
      reason: NotConverged
  lastObservedAt: "2026-12-01T09:20:00Z"
```

Ví dụ trên cho thấy tài nguyên đã được chấp nhận và provider đã tạo, nhưng cấu hình network policy còn thiếu nên chưa `Ready`. `observedGeneration` giúp biết controller đã xử lý tới phiên bản desired state nào. Nếu người dùng cập nhật cấu hình lên generation 13, trạng thái từ generation 12 không được trình bày như kết quả của yêu cầu mới.

Điều kiện `Ready` nên được định nghĩa theo loại tài nguyên. Với namespace, có thể cần namespace tồn tại, quota và network policy đã áp dụng. Với database, có thể cần instance sẵn sàng, endpoint truy cập được và backup policy đã xác nhận. Với pipeline, có thể cần cấu hình hợp lệ và một lần chạy kiểm tra thành công. Điều kiện này nên phản ánh khả năng người dùng có thể tiếp tục công việc.

## 8. Phiên bản, lịch sử và khả năng truy vết

Desired state, effective state và observed state cần được gắn với định danh và thời điểm để có thể giải thích lịch sử. Một record hữu ích có thể bao gồm:

| Trường | Mục đích |
|---|---|
| `resourceId` | Định danh ổn định của tài nguyên trong IDP |
| `generation` | Phiên bản desired state hiện tại |
| `effectiveRevision` | Phiên bản cấu hình mục tiêu đã được chấp nhận |
| `policyVersion` | Phiên bản policy đã dùng khi tính effective state |
| `templateVersion` | Phiên bản template hoặc profile liên quan |
| `observedGeneration` | Generation mà controller đã quan sát và xử lý |
| `providerRef` | Định danh tài nguyên ở hệ thống đích |
| `lastObservedAt` | Thời điểm lấy observed state gần nhất |
| `conditions` | Các điều kiện tiến độ, sức khỏe và hội tụ |
| `correlationId` | Liên kết request, workflow, event và log |

Khi một yêu cầu thất bại, người vận hành cần biết desired state ban đầu, effective state sau policy, observed state trước và sau hành động, cùng lỗi provider trả về. Dữ liệu này giúp xác định lỗi xuất phát từ đầu vào, policy, controller, provider hay một thay đổi bên ngoài.

Không nhất thiết lưu mọi bản quan sát thô mãi mãi. Nền tảng cần xác định retention theo mục đích: trạng thái hiện tại phục vụ điều khiển, lịch sử thay đổi phục vụ audit, telemetry phục vụ phân tích và log chi tiết phục vụ điều tra. Dữ liệu nhạy cảm cần được giới hạn quyền đọc và thời gian lưu.

## 9. Những lỗi mô hình hóa thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Coi request được tiếp nhận là tài nguyên đã sẵn sàng | Người dùng bắt đầu sử dụng khi provisioning chưa hoàn tất | Tách request/job state khỏi resource readiness |
| Dùng desired state như observed state | Hệ thống báo cấu hình mục tiêu như thể provider đã áp dụng | Lưu và đọc observed state từ nguồn thực thi |
| Không lưu effective state hoặc policy version | Khó giải thích vì sao cấu hình cuối khác yêu cầu | Ghi cấu hình đã giải quyết, nguồn giá trị và policy version |
| Tự giảm hoặc thay đổi yêu cầu mà không thông báo | Người dùng không biết tài nguyên được cấp khác ý định | Công bố mutation, giải thích policy hoặc từ chối |
| Retry lệnh create không idempotent | Có thể tạo tài nguyên trùng và phát sinh chi phí | Dùng stable identity, idempotency và observe-before-retry |
| Reconcile mọi field trong object | Ghi đè thay đổi do provider hoặc hệ thống khác quản lý | Xác định managed fields và ownership |
| Tự sửa mọi drift | Có thể gây gián đoạn hoặc xung đột với thay đổi hợp lệ | Phân loại drift, áp dụng approval hoặc alert khi cần |
| Không gắn trạng thái với generation | Kết quả cũ có thể bị hiểu là kết quả của yêu cầu mới | Dùng generation và observedGeneration |
| Không lưu thời điểm quan sát | Người dùng không biết dữ liệu trạng thái đã cũ hay mới | Lưu lastObservedAt và quy tắc freshness |

## 10. Câu hỏi kiểm tra thiết kế

Khi xây dựng mô hình tài nguyên cho IDP, hãy kiểm tra:

1. Desired state được tạo từ đâu, ai có quyền thay đổi và mỗi thay đổi có generation hay không?
2. Những defaults, policy, quota và phụ thuộc nào tham gia tính effective state?
3. Khi effective state khác desired state, người dùng có được giải thích và chấp thuận theo quy tắc không?
4. Observed state đến từ nguồn nào, có timestamp và quy tắc freshness hay không?
5. Controller so sánh những field nào, ai sở hữu từng field và cách tránh ghi đè thay đổi hợp lệ ra sao?
6. Reconcile có an toàn khi chạy lặp, worker khởi động lại hoặc provider trả kết quả không xác định không?
7. Drift được phân loại và xử lý theo mức độ rủi ro như thế nào?
8. Điều kiện `Ready` được định nghĩa riêng cho từng loại tài nguyên ra sao?
9. Người vận hành có thể truy vết từ request đến effective state, provider action và observed state không?

Khi tách bạch desired state, effective state và observed state, IDP có thể giải thích rõ người dùng đã yêu cầu điều gì, nền tảng chấp nhận cấu hình nào và hệ thống thực tế đang ở đâu. Đây là nền tảng để controller reconcile an toàn, phát hiện drift, phục hồi sau lỗi và cung cấp trạng thái đáng tin cậy cho lập trình viên.
