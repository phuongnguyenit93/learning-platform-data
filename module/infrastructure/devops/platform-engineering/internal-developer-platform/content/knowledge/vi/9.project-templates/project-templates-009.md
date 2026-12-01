# Thiết kế hủy thao tác hoặc dọn tài nguyên khi tạo dự án chưa hoàn tất

Quy trình tạo dự án từ template thường bao gồm nhiều bước: tạo repository, đăng ký service catalog, cấp namespace hoặc tài nguyên cloud, cấu hình quyền, khởi tạo pipeline, thiết lập secrets và triển khai lần đầu. Một bước có thể thành công trong khi bước tiếp theo thất bại. Nếu workflow dừng đột ngột mà không ghi nhận những gì đã tạo, tổ chức có thể để lại repository rỗng, namespace không còn owner, quyền truy cập dư thừa hoặc tài nguyên cloud vẫn phát sinh chi phí.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Khuôn mẫu dự án cần đi kèm cơ chế quản lý vòng đời của thao tác khởi tạo: biết bước nào đã hoàn tất, hủy khi còn an toàn, bù trừ những thay đổi đã thực hiện và dọn tài nguyên còn sót. Thiết kế tốt phải bảo vệ dữ liệu và tài nguyên của người dùng, đồng thời giúp đội nền tảng điều tra và phục hồi khi có sự cố.

## 1. Vì sao tạo dự án cần có cơ chế hủy và cleanup?

Một yêu cầu tạo dự án không phải lúc nào cũng là một thao tác nguyên tử. Nó thường điều phối nhiều hệ thống có API, quyền hạn, thời gian xử lý và cách báo lỗi khác nhau. Ví dụ:

1. Tạo repository từ template.
2. Gán nhóm sở hữu và quyền truy cập.
3. Tạo bản ghi service catalog.
4. Cấp namespace, service account và quota.
5. Tạo secrets hoặc liên kết đến secrets manager.
6. Tạo pipeline và cấu hình kiểm tra.
7. Triển khai workload ban đầu.

Giả sử năm bước đầu thành công nhưng bước tạo pipeline thất bại vì hệ thống CI/CD tạm thời không khả dụng. Nếu chỉ đánh dấu toàn bộ yêu cầu là `failed`, người dùng không biết repository, namespace và quyền đã được tạo. Nếu bấm tạo lại, hệ thống có thể tạo thêm tài nguyên hoặc gặp xung đột tên. Nếu tự động xóa mọi thứ ngay lập tức, dữ liệu hoặc repository đã được nhóm bắt đầu sử dụng có thể bị mất.

Một quy trình khởi tạo cần trả lời được:

- Những thay đổi nào đã xảy ra và thay đổi nào mới chỉ được yêu cầu?
- Tài nguyên nào thuộc quyền sở hữu của workflow và có thể dọn an toàn?
- Khi nào nên thử lại, khi nào cần bù trừ và khi nào phải nhờ con người?
- Người dùng có thể hủy ở bước nào?
- Nếu hủy không hoàn tất, trạng thái và hành động tiếp theo là gì?
- Làm sao phát hiện và xử lý tài nguyên mồ côi sau khi worker hoặc hệ thống phụ thuộc gặp lỗi?

Cleanup là một phần của thiết kế workflow, không phải một script xóa tài nguyên chạy sau cùng. Nó cần được xem xét ngay khi xác định các bước tạo dự án, quyền và quan hệ phụ thuộc.

## 2. Phân biệt hủy yêu cầu, dừng workflow và xóa tài nguyên

Ba hành động này liên quan nhưng có tác động khác nhau:

- **Hủy yêu cầu (cancel request):** người dùng hoặc hệ thống yêu cầu không tiếp tục mục tiêu khởi tạo. Đây là ý định cần được kiểm tra quyền và điều kiện.
- **Dừng workflow (stop operation):** bộ điều phối ngừng khởi chạy bước mới, xử lý bước đang chạy và quyết định có cần bù trừ hay không.
- **Xóa tài nguyên (delete resource):** thực hiện thay đổi lên repository, namespace, secrets, quyền hoặc tài nguyên cloud đã được tạo.

Nhận yêu cầu hủy không đồng nghĩa mọi tài nguyên đã bị xóa. Một lệnh tạo namespace có thể đã được gửi đến cloud provider nhưng phản hồi bị timeout; backend chưa biết tài nguyên đã tồn tại hay chưa. Trong tình huống đó, workflow cần truy vấn trạng thái trước khi quyết định tạo lại hoặc xóa.

Nên phân biệt các trạng thái sau:

| Trạng thái | Ý nghĩa |
|---|---|
| `cancel_requested` | Hệ thống đã nhận yêu cầu hủy và đang kiểm tra hoặc dừng các bước |
| `cancelling` | Workflow đang ngừng công việc đang chạy và thực hiện các hành động bù trừ |
| `cleanup_pending` | Có tài nguyên cần dọn nhưng chưa thể xử lý ngay |
| `cleanup_failed` | Một hoặc nhiều bước dọn dẹp thất bại; cần thử lại hoặc can thiệp |
| `cancelled` | Quy trình hủy đạt điều kiện kết thúc đã định nghĩa; phần còn giữ lại được ghi rõ |
| `completed` | Quá trình tạo dự án hoàn tất theo tiêu chí đã xác định |
| `failed` | Khởi tạo thất bại và quy trình xử lý lỗi đã kết thúc hoặc được chuyển sang trạng thái xử lý riêng |

Một operation có thể kết thúc ở trạng thái `cancelled` trong khi một tài nguyên được giữ lại theo chính sách, ví dụ repository đã được người dùng xác nhận giữ để kiểm tra. Giao diện cần cho biết chính xác điều gì đã được dọn và điều gì còn tồn tại.

## 3. Mô hình hóa quá trình tạo dự án như một workflow nhiều bước

Trước khi thiết kế cleanup, hãy mô tả từng bước tạo dự án cùng đầu vào, đầu ra, side effect và cách xác định kết quả. Một bảng workflow cơ bản:

| Bước | Hệ thống tác động | Đầu ra | Side effect cần quản lý |
|---|---|---|---|
| Validate template | Template registry, policy engine | Cấu hình đã kiểm tra | Thường chưa tạo tài nguyên |
| Create repository | Git provider | Repository ID và URL | Repository, branch và file khởi tạo |
| Assign access | Identity/Git provider | Nhóm và quyền đã gán | Thành viên, team permission, deploy key |
| Register catalog | Service catalog | Entity ID | Bản ghi dịch vụ và quan hệ metadata |
| Provision environment | Cloud/Kubernetes | Resource IDs | Namespace, quota, service account, network hoặc database |
| Configure secrets | Secrets manager | Secret references | Secret version, policy và role binding |
| Create pipeline | CI/CD provider | Pipeline ID | Pipeline, webhook, variable và runner configuration |
| Initial deployment | Delivery platform | Deployment reference | Workload, endpoint và các tài nguyên runtime |

### 3.1. Ghi nhận kết quả sau mỗi side effect

Sau khi một hệ thống bên ngoài xác nhận thay đổi, workflow nên lưu kết quả vào kho trạng thái bền vững. Tối thiểu cần biết:

- `operationId` và `stepId`.
- Loại tài nguyên được tạo hoặc thay đổi.
- ID ổn định của tài nguyên ở hệ thống đích.
- Thời điểm tạo và actor thực hiện.
- Trạng thái xác minh của side effect.
- Metadata cần để tìm và dọn tài nguyên.
- Hành động bù trừ tương ứng và trạng thái của hành động đó.

Không nên chỉ dựa vào log văn bản hoặc tên tài nguyên để suy ra thứ gì thuộc workflow. Cần lưu resource ID và quan hệ với operation, vì tên có thể thay đổi hoặc bị tái sử dụng.

### 3.2. Phân biệt chưa tạo, đã tạo và chưa rõ kết quả

Mỗi bước tích hợp cần phân biệt ít nhất ba tình huống:

- `not_started`: chưa gửi yêu cầu tạo.
- `created`: hệ thống đích đã xác nhận tài nguyên tồn tại và đã lưu định danh.
- `unknown`: yêu cầu đã gửi nhưng client timeout hoặc mất kết nối trước khi xác định kết quả.

Trạng thái `unknown` rất quan trọng. Nếu coi nó là `not_started`, retry có thể tạo trùng. Nếu coi nó là `created`, cleanup có thể xóa nhầm một tài nguyên chưa được tạo hoặc không thuộc operation. Khi kết quả chưa rõ, cần truy vấn theo provider request ID, idempotency key hoặc một định danh do workflow cung cấp trước khi quyết định.

### 3.3. Lưu checkpoint và thứ tự phụ thuộc

Checkpoint cho biết những bước nào đã hoàn tất và workflow có thể tiếp tục hoặc bù trừ từ đâu. Các bước tạo thường có quan hệ phụ thuộc: không thể triển khai workload nếu namespace chưa tồn tại; không nên xóa namespace khi workload vẫn còn chạy.

Biểu diễn quan hệ phụ thuộc giúp cleanup đi theo thứ tự ngược với quá trình tạo. Nếu tạo `repository` rồi `pipeline`, có thể cần xóa webhook/pipeline trước khi xóa repository. Nếu tạo namespace rồi workload, cần dừng hoặc xóa workload trước khi xóa namespace.

## 4. Chọn chiến lược bù trừ phù hợp

Trong workflow nhiều hệ thống, không thể luôn dùng một transaction ACID để hoàn tác mọi thay đổi. Một cách tiếp cận phổ biến là *Saga pattern*: chia quy trình thành các bước có hiệu ứng riêng, và định nghĩa hành động bù trừ (compensating action) cho những bước đã thành công nếu quy trình không thể tiếp tục.

### 4.1. Compensation không phải lúc nào cũng là rollback nguyên trạng

Rollback thường gợi ý đưa hệ thống về trạng thái trước thay đổi. Với các dịch vụ bên ngoài, việc đó có thể không khả thi hoặc không an toàn. Compensation là một hành động nghiệp vụ hoặc vận hành nhằm giảm hoặc đảo ngược tác động của bước trước.

Ví dụ:

| Hành động tạo | Compensation có thể có | Lưu ý |
|---|---|---|
| Tạo repository | Archive hoặc xóa repository | Kiểm tra đã có commit hoặc người dùng bắt đầu làm việc chưa |
| Gán quyền team | Thu hồi quyền vừa cấp | Không thu hồi quyền có từ trước hoặc được cấp bởi nguồn khác |
| Tạo catalog entity | Đánh dấu abandoned hoặc xóa entity | Có thể giữ lịch sử để kiểm toán |
| Tạo namespace | Xóa namespace sau khi xác minh rỗng | Cần kiểm tra workload, PVC và tài nguyên liên quan |
| Tạo secret | Thu hồi hoặc xóa secret version | Kiểm tra consumer và chính sách lưu giữ |
| Tạo pipeline | Disable rồi xóa pipeline và webhook | Không xóa pipeline đã được chuyển giao cho nhóm |
| Triển khai workload | Scale về 0 hoặc rollback deployment | Cần cân nhắc traffic và dữ liệu đã phát sinh |

Compensation phải được thiết kế theo semantics của từng hệ thống. Ví dụ, xóa repository có thể không đảo ngược được việc người dùng đã clone mã nguồn; xóa database có thể làm mất dữ liệu đã được ghi sau khi tạo. Vì vậy, không phải mọi side effect đều nên tự động xóa.

### 4.2. Quy trình Saga cho tạo dự án

Một workflow minh họa:

```mermaid
flowchart TD
    A[Nhận yêu cầu tạo dự án] --> B[Validate template và policy]
    B --> C[Tạo repository]
    C --> D[Gán quyền và owner]
    D --> E[Đăng ký catalog]
    E --> F[Cấp môi trường]
    F --> G[Tạo pipeline và secrets]
    G --> H[Deploy lần đầu]
    H --> I[Đánh dấu hoàn tất]
    C -. lỗi bước sau .-> X[Đánh giá hủy hoặc tiếp tục]
    D -. lỗi bước sau .-> X
    E -. lỗi bước sau .-> X
    F -. lỗi bước sau .-> X
    G -. lỗi bước sau .-> X
    X --> Y[Chặn bước mới]
    Y --> Z[Chạy compensation theo dependency ngược]
    Z --> K{Đã dọn đủ?}
    K -->|Có| L[Đóng operation: cancelled/failed]
    K -->|Không| M[cleanup_pending hoặc cleanup_failed]
    M --> N[Retry cleanup hoặc chuyển vận hành xử lý]
```

Quy trình thực tế cần xác định lỗi nào cho phép retry, lỗi nào khiến workflow chuyển sang compensation và trường hợp nào cần chờ người dùng quyết định. Không nên tự động hủy toàn bộ dự án khi một dịch vụ phụ thuộc tạm thời không khả dụng nếu có thể retry an toàn.

### 4.3. Phân loại hành động bù trừ

Có thể phân loại side effect theo khả năng đảo ngược:

| Loại | Đặc điểm | Chiến lược |
|---|---|---|
| Reversible | Có thể hoàn tác gần như đầy đủ và ít rủi ro | Tự động compensation nếu workflow thất bại |
| Conditionally reversible | Chỉ an toàn khi chưa có người dùng hoặc dữ liệu phụ thuộc | Kiểm tra điều kiện trước; có thể yêu cầu xác nhận |
| Irreversible | Không thể khôi phục nguyên trạng hoặc có tác động bên ngoài | Tránh tự động xóa; dùng hành động bù trừ nghiệp vụ hoặc chuyển người xử lý |
| Unknown outcome | Chưa xác định side effect đã xảy ra hay chưa | Reconcile với hệ thống đích trước khi retry hoặc cleanup |

Ví dụ, tạo một branch ban đầu thường dễ xóa nếu chưa có commit của người dùng. Gửi email thông báo hoặc tạo một bản ghi audit không thể “thu hồi” theo nghĩa xóa sự kiện đã xảy ra; thay vào đó, có thể ghi sự kiện đính chính hoặc thông báo hủy.

## 5. Xác định khi nào cho phép hủy

Không phải mọi bước đều có thể dừng tức thời. Giao diện và API nên cung cấp khả năng hủy dựa trên trạng thái operation và đặc tính của bước đang chạy.

### 5.1. Các cửa sổ hủy điển hình

| Giai đoạn | Khả năng hủy | Xử lý cần thiết |
|---|---|---|
| Trước khi gửi side effect | Thường an toàn | Đánh dấu cancelled và không chạy bước tiếp |
| Đang validate | Thường an toàn nếu validation không tạo tài nguyên | Dừng validation hoặc bỏ kết quả khi hoàn tất |
| Đang gọi provider | Có thể không xác định | Kiểm tra provider operation; không giả định request chưa được nhận |
| Sau khi tạo một phần tài nguyên | Có thể cần compensation | Dừng bước mới, xác định tài nguyên thuộc operation và dọn theo chính sách |
| Đang deploy | Có thể cần rollback hoặc scale down | Xác định traffic, migration và dữ liệu đã phát sinh |
| Đã hoàn tất | Không còn là cancel của operation tạo | Tạo yêu cầu thay đổi hoặc decommission riêng |

### 5.2. Hủy hợp tác với bước đang chạy

Khi nhận cancel, workflow nên:

1. Xác thực actor và quyền hủy.
2. Kiểm tra operation còn cho phép hủy không.
3. Ghi `cancel_requested` và event tương ứng.
4. Ngăn worker bắt đầu bước mới.
5. Gửi tín hiệu dừng đến bước đang chạy nếu hệ thống đích hỗ trợ.
6. Xác minh kết quả của lời gọi đang chạy.
7. Chạy compensation hoặc chuyển trạng thái cleanup cần người xử lý.
8. Cập nhật trạng thái cuối cùng và liệt kê tài nguyên còn lại.

Không nên chấm dứt worker bằng cách kill process rồi coi operation đã hủy. Worker có thể đã gửi lệnh tạo tài nguyên nhưng chưa lưu response. Hệ thống cần reconcile để xác định side effect trước khi kết luận.

### 5.3. Hủy bởi người dùng và hủy do hệ thống

Hủy bởi người dùng có thể xảy ra vì họ đổi ý hoặc chọn sai template. Hủy do hệ thống có thể do policy từ chối, hết thời gian chờ, quota vượt giới hạn hoặc một dependency không thể phục hồi.

Hai loại này nên có reason code khác nhau để hỗ trợ phân tích. Ví dụ `USER_CANCELLED`, `POLICY_REJECTED`, `PROVISIONING_TIMEOUT` hoặc `DEPENDENCY_UNAVAILABLE`. Giao diện cần giải thích nguyên nhân và hành động tiếp theo; không gộp tất cả thành một thông báo “Tạo dự án thất bại”.

## 6. Thiết kế idempotency và retry an toàn

Retry và cleanup đều có thể được thực hiện nhiều lần do timeout, worker restart hoặc lỗi kết nối. Vì vậy, mỗi thao tác cần có semantics rõ khi nhận lệnh lặp.

### 6.1. Idempotency cho yêu cầu tạo dự án

Client gửi một idempotency key duy nhất cho ý định tạo dự án. Nếu người dùng bấm nút nhiều lần hoặc trình duyệt timeout rồi gửi lại cùng key, backend trả về operation đã tồn tại thay vì tạo dự án thứ hai.

Ví dụ:

```http
POST /api/v1/project-requests
Idempotency-Key: 1d6d4d6b-3c76-4f9b-a4c0-7f24f6e4d812
Content-Type: application/json
```

```json
{
  "projectName": "orders-service",
  "templateId": "http-service-v3",
  "ownerTeam": "team-order-platform",
  "environmentProfile": "development"
}
```

Server cần ràng buộc key với actor, loại thao tác và nội dung request đã chuẩn hóa. Nếu cùng key nhưng payload khác, trả lỗi xung đột thay vì âm thầm thay đổi ý định ban đầu.

### 6.2. Idempotency ở từng bước provider

Idempotency của request tổng thể không tự động bảo đảm các bước tích hợp đều an toàn. Mỗi bước cần:

- Một step ID ổn định trong operation.
- Một idempotency token hoặc external reference nếu provider hỗ trợ.
- Một quy tắc tìm tài nguyên đã tồn tại trước khi tạo.
- Một cách lưu resource ID sau khi xác nhận.
- Một cách xác định side effect chưa rõ kết quả.

Ví dụ, tên namespace có thể được tạo theo project ID ổn định và gắn label `managed-by=idp`, `operation-id=...`. Khi retry, workflow truy vấn namespace theo định danh và kiểm tra ownership trước khi tạo mới.

### 6.3. Retry có giới hạn và backoff

Chỉ retry tự động những lỗi có khả năng tạm thời, chẳng hạn HTTP 429 hoặc lỗi dịch vụ tạm thời theo hợp đồng của provider. Lỗi validation, policy, permission hoặc tên tài nguyên không hợp lệ cần được sửa nguyên nhân trước.

Một chiến lược retry có thể dùng exponential backoff cùng jitter, số lần thử tối đa và deadline tổng thể. Ví dụ:

```text
delay = min(base_delay * 2^attempt, max_delay) + random_jitter
```

Các giá trị cụ thể cần dựa trên giới hạn của hệ thống phụ thuộc. Retry quá nhanh có thể làm tăng tải trong lúc provider đang suy giảm; retry vô hạn có thể giữ tài nguyên và chi phí trong thời gian không kiểm soát.

### 6.4. Retry cleanup cũng phải idempotent

Lệnh xóa một tài nguyên có thể được gửi nhiều lần. Nếu tài nguyên đã không còn tồn tại, cleanup thường nên xem đó là trạng thái đã đạt được, sau khi xác minh đúng resource ID và phạm vi ownership. Nếu tài nguyên tồn tại nhưng đã được chuyển owner hoặc gắn với một workflow khác, không được xóa chỉ vì tên trùng.

Mỗi compensation nên có trạng thái riêng như `pending`, `running`, `succeeded`, `skipped`, `blocked` hoặc `failed`, cùng mã lỗi và số lần thử. Điều này giúp worker khởi động lại có thể tiếp tục cleanup mà không chạy lại mọi bước tạo.

## 7. Quản lý quyền sở hữu và phạm vi cleanup

Một trong những rủi ro lớn nhất của tự động dọn dẹp là xóa nhầm tài nguyên không thuộc operation hoặc đã được người dùng tiếp quản. Hệ thống cần chứng minh quyền sở hữu trước khi thực hiện hành động phá hủy.

### 7.1. Gắn metadata ownership khi tạo tài nguyên

Tài nguyên được tạo bởi IDP nên mang metadata có thể truy vết, ví dụ:

```yaml
metadata:
  labels:
    managed-by: internal-developer-platform
    project-id: prj-7a92
    operation-id: op-41c8
    owner-team: team-order-platform
    template-id: http-service-v3
  annotations:
    created-at: "2026-12-01T09:30:00+07:00"
    cleanup-policy: project-bootstrap
```

Ví dụ này chỉ minh họa metadata. Cách gắn label hoặc tag cần phù hợp với provider và giới hạn độ dài, ký tự của hệ thống đích.

### 7.2. Xác minh trước khi xóa

Trước khi cleanup, kiểm tra:

- Resource ID có khớp với kết quả đã lưu trong operation không?
- Metadata ownership có trỏ đến đúng project ID và operation ID không?
- Tài nguyên có được tạo trước operation hoặc được chia sẻ với dịch vụ khác không?
- Owner có thay đổi hoặc tài nguyên đã được chuyển giao chưa?
- Có dữ liệu, traffic hoặc consumer mới xuất hiện sau khi tạo không?
- Chính sách retention, backup hoặc legal hold có ngăn xóa không?

Nếu không xác định được quyền sở hữu hoặc có mâu thuẫn giữa metadata, hãy chuyển sang `cleanup_pending` hoặc `blocked` để người có thẩm quyền xem xét. Không dùng wildcard theo tên để xóa hàng loạt tài nguyên.

### 7.3. Phạm vi cleanup phải được xác định trước

Một operation có thể tạo cả tài nguyên mới và thay đổi tài nguyên đã tồn tại. Cleanup mặc định chỉ nên bù trừ những side effect thuộc quyền quản lý của operation. Nếu workflow sửa một repository có sẵn hoặc thêm quyền vào một nhóm hiện hữu, compensation cần hoàn nguyên đúng phần thay đổi do operation tạo ra, không xóa toàn bộ đối tượng.

Nên lưu snapshot hoặc change record trước/sau với các trường phù hợp. Với quyền truy cập, cần biết quyền nào đã tồn tại trước đó để không thu hồi quyền hợp lệ của người dùng.

## 8. Xử lý tài nguyên một phần, tài nguyên mồ côi và cleanup thất bại

Một quy trình tạo dự án có thể bị gián đoạn ở nhiều thời điểm: worker crash, provider timeout, quyền bị thu hồi, mạng lỗi hoặc hệ thống catalog không sẵn sàng. Vì vậy, cleanup cần có cơ chế phát hiện và xử lý trạng thái không nhất quán.

### 8.1. Phân biệt partial project và orphan resource

- **Partial project:** một phần dự án đã được tạo và vẫn còn liên kết với operation đang chạy, đang hủy hoặc đang chờ xử lý.
- **Orphan resource:** tài nguyên do workflow tạo ra nhưng không còn liên kết với một project/operation hợp lệ hoặc không có owner xử lý.
- **Untracked side effect:** thay đổi có thể đã xảy ra ở hệ thống đích nhưng backend chưa lưu được định danh hoặc kết quả.

Ba tình huống này cần cách xử lý khác nhau. Partial project có thể tiếp tục hoặc bù trừ theo workflow; orphan resource cần reconcile và xác định owner; untracked side effect cần truy vấn hệ thống đích trước khi tạo hoặc xóa lại.

### 8.2. Reconciliation định kỳ

Reconciliation là quá trình so sánh trạng thái mong đợi trong IDP với trạng thái thực tế ở các hệ thống đích. Một tác vụ reconciliation có thể:

1. Tìm operation ở trạng thái `running`, `cancelling` hoặc `cleanup_pending` quá lâu.
2. Truy vấn provider theo resource ID, operation ID hoặc ownership labels.
3. So sánh tài nguyên thực tế với step record đã lưu.
4. Phát hiện tài nguyên tồn tại nhưng không có project hợp lệ, hoặc operation báo chưa tạo nhưng resource đã tồn tại.
5. Cập nhật trạng thái nếu có đủ bằng chứng.
6. Tạo cleanup task hoặc chuyển người vận hành xử lý nếu không thể tự quyết định.

Không nên tự động xóa mọi tài nguyên không tìm thấy trong catalog. Có thể có tài nguyên được quản lý bởi IaC hoặc hệ thống khác. Reconciliation cần tôn trọng source of truth và ownership của từng hệ thống.

### 8.3. Cleanup queue và dead-letter handling

Các hành động cleanup nên được ghi vào hàng đợi hoặc workflow bền vững để có thể retry sau khi worker restart. Nếu một hành động thất bại liên tục, chuyển sang dead-letter hoặc trạng thái cần can thiệp với thông tin:

- Resource ID và provider.
- Project ID, operation ID và step đã tạo tài nguyên.
- Compensation dự kiến và số lần đã thử.
- Mã lỗi, thời điểm lỗi gần nhất và correlation ID.
- Lý do cleanup bị chặn nếu có.
- Nhóm owner và hướng dẫn xử lý thủ công.

Hệ thống cần cảnh báo khi cleanup tồn đọng vượt ngưỡng hoặc tài nguyên tiếp tục phát sinh chi phí. Một cleanup task không nên biến mất sau khi hết số lần retry; nó cần trạng thái cuối có thể quan sát và owner tiếp nhận.

### 8.4. Phân biệt cleanup thất bại với tạo dự án thất bại

Ví dụ, tạo repository thành công, cấp namespace thất bại và xóa repository cũng thất bại do Git provider tạm thời không khả dụng. Trạng thái cần thể hiện hai sự kiện: bước tạo môi trường thất bại và compensation xóa repository chưa hoàn tất. Nếu chỉ trả `failed`, người vận hành có thể không biết còn tài nguyên nào cần dọn.

Có thể dùng trạng thái tổng hợp như `failed_cleanup_pending`, hoặc giữ trạng thái operation `cancelling` kèm danh sách compensation đang chờ. Dù chọn mô hình nào, API phải cho biết tài nguyên còn tồn tại và hành động tiếp theo.

## 9. TTL và chính sách dọn tài nguyên tạm thời

Một số tài nguyên của quá trình bootstrap chỉ phục vụ thử nghiệm hoặc môi trường phát triển. TTL (time to live) giúp xác định thời điểm cần review hoặc dọn dẹp, nhưng không thay thế kiểm tra ownership và điều kiện an toàn.

### 9.1. Xác định TTL theo loại tài nguyên

TTL nên dựa trên môi trường, loại tài nguyên, mức quan trọng và nhu cầu sử dụng. Ví dụ, namespace thử nghiệm có thể có thời hạn mặc định; repository dự án có thể không tự xóa vì chứa mã nguồn; tài nguyên production không nên bị dọn chỉ vì hết một khoảng thời gian cố định.

| Loại tài nguyên | Chính sách tham khảo |
|---|---|
| Preview environment | TTL ngắn, cảnh báo trước khi hết hạn, tự dọn nếu không có hoạt động và đủ điều kiện |
| Development namespace | TTL có thể gia hạn bởi owner; kiểm tra workload và dữ liệu trước khi xóa |
| Temporary database | Backup/retention theo chính sách; xác minh không còn consumer |
| Repository khởi tạo chưa dùng | Đánh dấu abandoned hoặc archive trước; xóa theo thời hạn và xác nhận phù hợp |
| Production resource | Quản lý qua quy trình decommission riêng, không dùng TTL tự động thông thường |

### 9.2. Quy trình hết hạn có thông báo

Một quy trình TTL có thể gồm:

1. Đánh dấu tài nguyên sắp hết hạn và thông báo owner.
2. Cho phép owner gia hạn nếu có quyền và lý do.
3. Kiểm tra hoạt động gần đây, consumer, dependency và mức criticality.
4. Chuyển sang trạng thái `cleanup_pending` hoặc `decommissioning`.
5. Thực hiện backup, archive hoặc compensation theo chính sách.
6. Xác minh tài nguyên đã được xử lý và cập nhật catalog.

Đối với tài nguyên được tạo dở dang, TTL có thể giúp tìm các tài nguyên không còn được operation theo dõi. Tuy nhiên, trước khi xóa vẫn phải xác minh project ID, operation ID, owner và quyền quản lý.

### 9.3. Archive, soft delete và hard delete

Không phải cleanup nào cũng cần xóa vĩnh viễn. Có thể phân biệt:

- **Archive:** giữ lại đối tượng ở trạng thái không còn hoạt động để tra cứu hoặc kiểm toán.
- **Soft delete:** đánh dấu đã xóa và ẩn khỏi luồng sử dụng thông thường, có thể phục hồi trong thời hạn nhất định.
- **Hard delete:** xóa dữ liệu hoặc tài nguyên theo cách không thể khôi phục thông thường.

Repository có thể cần archive; catalog entity có thể chuyển sang `retired`; namespace tạm thời có thể xóa sau khi xác minh rỗng. Việc xóa dữ liệu cần tuân theo retention, backup, legal hold và chính sách tổ chức.

## 10. Bảo vệ dữ liệu và tài nguyên khi cleanup

Cleanup là thao tác có khả năng phá hủy. Cần thiết kế guardrail để ngăn xóa nhầm, xóa quá phạm vi hoặc làm mất dữ liệu mà người dùng đã tạo sau bước bootstrap.

### 10.1. Quyền và xác nhận

Người dùng có thể được phép hủy operation của chính mình hoặc của nhóm, nhưng không mặc nhiên có quyền xóa mọi tài nguyên đã được tạo. Backend cần kiểm tra quyền theo operation, project, resource và chính sách của môi trường.

Với hành động có rủi ro cao, giao diện nên nêu rõ:

- Tài nguyên nào sẽ bị xóa hoặc giữ lại.
- Dữ liệu nào có thể mất.
- Hành động có thể phục hồi hay không.
- Có cần phê duyệt hoặc xác nhận bổ sung không.

Không dùng một nút “Hủy” để âm thầm xóa dữ liệu đã có người dùng sử dụng. Có thể tách “Dừng tạo dự án” khỏi “Xóa dự án và tài nguyên”.

### 10.2. Bảo vệ secrets và quyền truy cập

Nếu workflow đã tạo secret hoặc cấp quyền, compensation cần thu hồi đúng secret version hoặc role binding do operation tạo. Không ghi giá trị secret vào log hoặc event history; chỉ lưu reference và metadata cần thiết.

Khi thu hồi quyền, kiểm tra nguồn cấp quyền. Nếu một người dùng có cùng quyền từ một nhóm khác hoặc chính sách khác, cleanup của operation không được xóa quyền độc lập đó.

### 10.3. Audit trail

Mỗi hành động hủy hoặc cleanup cần ghi:

- Ai yêu cầu hoặc hệ thống nào khởi tạo.
- Lý do hủy và thời điểm.
- Operation, project và resource liên quan.
- Policy và quyền đã được kiểm tra.
- Compensation nào đã chạy, kết quả và số lần thử.
- Tài nguyên nào được giữ lại, archive hoặc xóa.
- Ai xử lý ngoại lệ hoặc xác nhận hoàn tất thủ công.

Audit log nên được bảo vệ khỏi chỉnh sửa trái phép và có thời hạn lưu trữ phù hợp. Lịch sử người dùng có thể hiển thị bản tóm tắt; chi tiết nhạy cảm chỉ dành cho người có quyền.

## 11. Thiết kế API và dữ liệu cho cancellation/cleanup

API cần thể hiện rõ ý định hủy, trạng thái xử lý và tài nguyên còn lại. Ví dụ dưới đây minh họa một thiết kế REST.

### 11.1. Yêu cầu hủy operation

```http
POST /api/v1/operations/op-41c8/cancel
Idempotency-Key: 3ab2c1d4-0a73-4d6e-9d4b-4d4d2b4b6a10
Content-Type: application/json
```

```json
{
  "reason": "USER_CANCELLED",
  "cleanupMode": "COMPENSATE_CREATED_RESOURCES"
}
```

Server có thể trả `202 Accepted` nếu việc hủy cần thời gian:

```http
HTTP/1.1 202 Accepted
Location: /api/v1/operations/op-41c8
```

```json
{
  "operationId": "op-41c8",
  "state": "cancelling",
  "message": "Đã nhận yêu cầu hủy; hệ thống đang dừng các bước và xử lý tài nguyên đã tạo.",
  "statusUrl": "/api/v1/operations/op-41c8"
}
```

`202 Accepted` chỉ xác nhận yêu cầu hủy đã được tiếp nhận. Giao diện cần tiếp tục theo dõi cho đến khi có kết quả cuối.

### 11.2. Truy vấn trạng thái và tài nguyên còn lại

```http
GET /api/v1/operations/op-41c8
```

```json
{
  "operationId": "op-41c8",
  "state": "cleanup_pending",
  "reason": "PIPELINE_PROVIDER_UNAVAILABLE",
  "steps": [
    {"id": "repository", "state": "created", "resourceId": "repo-882"},
    {"id": "catalog", "state": "compensated"},
    {"id": "namespace", "state": "cleanup_succeeded", "resourceId": "ns-314"},
    {"id": "pipeline", "state": "not_created"}
  ],
  "remainingResources": [
    {
      "kind": "repository",
      "resourceId": "repo-882",
      "action": "archive_pending",
      "owner": "team-order-platform"
    }
  ],
  "nextAction": "RETRY_CLEANUP_OR_REVIEW"
}
```

Ví dụ thể hiện một dự án đã tạo một phần: catalog entry đã được bù trừ, namespace đã dọn, repository còn chờ archive. Giao diện không nên hiển thị operation là đã hủy hoàn toàn khi vẫn còn tài nguyên cần xử lý.

### 11.3. Mô hình dữ liệu compensation

Một bản ghi step có thể lưu trạng thái tạo và trạng thái bù trừ riêng:

```yaml
operationId: op-41c8
projectId: prj-7a92
stepId: create-namespace
provider: kubernetes
creation:
  state: succeeded
  resourceId: namespace-orders-dev
  completedAt: "2026-12-01T09:32:00+07:00"
compensation:
  action: delete-namespace
  state: pending
  attempts: 0
  lastError: null
ownership:
  projectId: prj-7a92
  operationId: op-41c8
  ownerTeam: team-order-platform
```

Schema thực tế cần được version hóa, phân quyền và lưu trữ bền vững. Không nên lưu credential hoặc secret value trong step record.

### 11.4. Mã lỗi và hành động tiếp theo

API nên trả mã lỗi ổn định và hướng dẫn an toàn, ví dụ:

| Mã lỗi | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| `CANCEL_NOT_ALLOWED` | Operation đã qua bước không thể hủy theo hợp đồng | Xem trạng thái và tạo yêu cầu decommission riêng nếu cần |
| `PROVIDER_OUTCOME_UNKNOWN` | Chưa xác định provider đã tạo tài nguyên hay chưa | Reconcile trước khi retry hoặc cleanup |
| `RESOURCE_OWNERSHIP_MISMATCH` | Metadata không khớp project/operation | Chuyển owner hoặc vận hành xác minh thủ công |
| `CLEANUP_RETRYABLE` | Cleanup thất bại do lỗi tạm thời | Hệ thống retry theo chính sách |
| `CLEANUP_BLOCKED` | Cleanup bị chặn bởi dependency, retention hoặc dữ liệu | Yêu cầu owner/approver xử lý |
| `CLEANUP_PARTIAL` | Một số tài nguyên đã dọn, một số còn tồn tại | Hiển thị danh sách còn lại và trạng thái từng tài nguyên |

## 12. Ví dụ end-to-end: tạo dự án thất bại ở bước cấu hình pipeline

Giả sử lập trình viên khởi tạo `orders-api` từ template HTTP service. Workflow đã tạo repository, gán quyền, đăng ký catalog và cấp namespace. Khi tạo pipeline, CI/CD provider trả lỗi tạm thời.

### 12.1. Đánh giá có nên retry hay compensation

Trước tiên, workflow kiểm tra lỗi. Nếu provider trả `429` hoặc `503` theo hợp đồng retry, có thể thử lại bước tạo pipeline với cùng step idempotency key. Nếu lỗi do quyền hoặc cấu hình không hợp lệ, retry không giải quyết được nguyên nhân.

Nếu người dùng chủ động hủy trong lúc chờ, workflow ngăn các bước mới và kiểm tra side effect hiện có. Các tài nguyên đã tạo được phân loại theo chính sách:

| Tài nguyên | Trạng thái | Xử lý dự kiến |
|---|---|---|
| Repository | Đã tạo, chưa có commit của người dùng | Archive hoặc xóa theo lựa chọn và chính sách |
| Team permission | Được cấp trong operation | Thu hồi đúng permission do operation tạo |
| Catalog entry | Đã đăng ký | Đánh dấu abandoned hoặc xóa theo chính sách |
| Namespace | Đã tạo, chưa có workload | Xác minh ownership và xóa |
| Secret reference | Đã tạo | Thu hồi secret/version và role binding nếu chưa được sử dụng |
| Pipeline | Chưa tạo hoặc kết quả chưa rõ | Reconcile với provider trước khi quyết định |

### 12.2. Chạy compensation theo thứ tự ngược

Workflow dọn những thành phần phụ thuộc trước:

1. Xác minh pipeline chưa tồn tại hoặc đã được xử lý.
2. Thu hồi webhook và quyền deploy nếu đã tạo.
3. Thu hồi secrets và role binding do operation tạo.
4. Xác minh namespace không chứa workload hoặc dữ liệu cần giữ, sau đó xóa.
5. Gỡ catalog entry hoặc đánh dấu abandoned.
6. Thu hồi permission riêng đã cấp cho repository.
7. Archive repository hoặc xóa nếu chính sách cho phép.
8. Ghi kết quả và tài nguyên còn lại vào operation history.

Thứ tự cụ thể phụ thuộc dependency graph. Nếu một bước cleanup thất bại, workflow có thể tiếp tục những compensation độc lập an toàn, nhưng phải giữ lại các bước phụ thuộc vào tài nguyên chưa dọn.

### 12.3. Hiển thị kết quả cho người dùng

Nếu mọi compensation thành công, giao diện có thể hiển thị “Yêu cầu tạo dự án đã được hủy; các tài nguyên được tạo trong lần thử này đã được xử lý theo chính sách”. Nếu repository được giữ lại, cần cung cấp liên kết và lý do.

Nếu namespace đã xóa nhưng repository còn chờ archive, hiển thị `cleanup_pending` với danh sách cụ thể. Người dùng biết dự án chưa hoàn toàn được dọn; đội nền tảng có operation ID để theo dõi và xử lý.

## 13. Vận hành và giám sát cleanup

Cleanup là workflow vận hành quan trọng, cần có chỉ số và cảnh báo riêng. Nếu chỉ đo tỷ lệ tạo dự án thành công mà bỏ qua tài nguyên còn sót, nền tảng có thể trông hoạt động tốt trong khi chi phí và rủi ro tăng dần.

| Chỉ số | Ý nghĩa |
|---|---|
| Cancellation request rate | Tỷ lệ yêu cầu tạo dự án bị người dùng hoặc hệ thống hủy |
| Cancellation completion rate | Tỷ lệ yêu cầu hủy đạt trạng thái cuối theo chính sách |
| Cleanup success rate | Tỷ lệ compensation thành công theo loại tài nguyên |
| Cleanup duration | Thời gian từ cancel request đến khi xử lý xong tài nguyên |
| Orphan resource count | Số tài nguyên không còn liên kết hợp lệ với project/operation |
| Cleanup retry count | Số lần thử lại và nhóm lỗi thường gặp |
| Unknown provider outcomes | Số side effect chưa xác định được kết quả |
| Residual cost | Chi phí ước tính của tài nguyên còn tồn tại sau workflow thất bại |
| Manual intervention rate | Tỷ lệ cleanup cần người vận hành can thiệp |

Nên phân tích theo provider, template version, loại tài nguyên và môi trường để tìm điểm lỗi có hệ thống. Ví dụ, nếu nhiều operation dừng ở bước tạo pipeline, nguyên nhân có thể nằm ở credential integration hoặc quota của CI/CD provider.

### 13.1. Cảnh báo và ownership cho cleanup tồn đọng

Một cleanup task quá hạn cần có owner và escalation. Có thể cảnh báo khi:

- Operation ở `cancelling` hoặc `cleanup_pending` quá thời hạn.
- Một compensation vượt số lần retry.
- Tài nguyên còn tồn tại nhưng không xác định được owner.
- Resource có chi phí cao hoặc thuộc môi trường nhạy cảm chưa được dọn.
- Provider outcome ở trạng thái unknown quá lâu.

Alert cần có operation ID, resource ID, provider, nhóm owner và runbook. Không gửi secret hoặc dữ liệu nhạy cảm vào notification.

### 13.2. Kiểm thử tình huống lỗi

Trước khi phát hành template hoặc workflow, cần thử các tình huống:

- Worker dừng ngay sau khi provider tạo tài nguyên nhưng trước khi lưu kết quả.
- Client timeout và gửi lại cùng idempotency key.
- Provider trả lỗi tạm thời nhiều lần.
- Cancel đến đúng lúc một bước đang chạy.
- Một compensation thành công, compensation tiếp theo thất bại.
- Tài nguyên đã được người dùng thay đổi hoặc tiếp quản trước cleanup.
- Quyền bị thu hồi giữa quá trình tạo và dọn.
- Reconciliation phát hiện resource tồn tại nhưng catalog không có record.

Kiểm thử cần xác nhận không tạo trùng, không xóa nhầm và mọi tài nguyên còn lại đều có trạng thái, owner cùng hành động tiếp theo.

## 14. Những sai lầm thường gặp

- **Xem cancel là xóa ngay:** workflow có thể đang tạo tài nguyên ở hệ thống bên ngoài. Cần dừng bước mới, xác định side effect và bù trừ theo thứ tự.
- **Coi timeout là chưa tạo:** provider có thể đã thực hiện yêu cầu. Phải reconcile trước khi retry hoặc xóa.
- **Dùng một lệnh delete cho mọi tài nguyên:** mỗi loại có semantics, retention và rủi ro dữ liệu khác nhau. Hãy định nghĩa compensation riêng.
- **Cleanup theo tên hoặc wildcard:** có thể xóa tài nguyên không thuộc operation. Dùng resource ID và ownership metadata đã xác minh.
- **Retry không giới hạn:** có thể tạo tải, chi phí và vòng lặp lỗi. Cần backoff, deadline và giới hạn.
- **Xóa repository hoặc database quá sớm:** người dùng có thể đã bắt đầu sử dụng hoặc tạo dữ liệu. Cần kiểm tra hoạt động và chính sách lưu giữ.
- **Không lưu kết quả từng bước:** worker restart khiến hệ thống không biết đã tạo gì. Lưu checkpoint và external resource ID bền vững.
- **Coi cleanup_failed là kết thúc:** tài nguyên vẫn tồn tại và có thể phát sinh chi phí. Cần queue, alert và owner xử lý.
- **Không có audit:** khó xác định ai yêu cầu hủy, hệ thống đã xóa gì và vì sao. Ghi lại actor, lý do và kết quả.
- **Dùng TTL thay cho ownership:** tài nguyên hết hạn vẫn có thể là tài nguyên quan trọng. Kiểm tra owner, dependency và criticality trước khi dọn.

## 15. Checklist thiết kế cancellation và cleanup

Trước khi phát hành một workflow tạo dự án, hãy xác nhận:

- [ ] Các bước tạo được mô tả cùng đầu vào, đầu ra và side effect.
- [ ] Operation lưu checkpoint và resource ID sau mỗi thay đổi được xác nhận.
- [ ] Kết quả `unknown` được phân biệt với `not_started` và `created`.
- [ ] Có dependency graph để xác định thứ tự compensation.
- [ ] Mỗi side effect có compensation hoặc lý do rõ vì sao không thể tự động hoàn tác.
- [ ] Hành động cancel kiểm tra quyền và trạng thái cho phép hủy.
- [ ] Workflow ngăn bước mới sau khi cancel được chấp nhận.
- [ ] Retry và cleanup có idempotency, backoff và giới hạn.
- [ ] Ownership metadata gắn với project ID, operation ID và owner team.
- [ ] Cleanup xác minh resource ID, ownership, dependency và retention trước khi xóa.
- [ ] Tài nguyên không thể xóa tự động có đường xử lý thủ công và owner.
- [ ] Reconciliation phát hiện partial project, orphan resource và unknown side effect.
- [ ] Cleanup queue có retry, dead-letter handling, alert và runbook.
- [ ] TTL có thông báo, gia hạn và kiểm tra trước khi xóa.
- [ ] Audit trail ghi actor, lý do, policy, compensation và kết quả.
- [ ] Giao diện phân biệt cancel requested, cleanup pending, cleanup failed và cancelled.
- [ ] Có kiểm thử worker crash, timeout, retry, cancel race và provider outage.
- [ ] Có chỉ số theo dõi tỷ lệ cleanup thành công, thời gian dọn và tài nguyên còn sót.

Một quy trình tạo dự án đáng tin cậy cần quản lý cả con đường thành công lẫn những lần khởi tạo dở dang. Khi từng side effect có định danh, ownership và hành động bù trừ rõ ràng, IDP có thể hủy hoặc phục hồi workflow một cách có kiểm soát. Người dùng hiểu dự án đang ở trạng thái nào; đội nền tảng biết tài nguyên nào còn tồn tại và ai cần xử lý; tổ chức giảm nguy cơ tài nguyên mồ côi, quyền dư thừa và chi phí phát sinh ngoài dự kiến.
