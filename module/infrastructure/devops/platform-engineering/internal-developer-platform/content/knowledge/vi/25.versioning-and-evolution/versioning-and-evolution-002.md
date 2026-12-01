# Thiết kế thay đổi tương thích với người dùng và công việc đang chạy

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Nền tảng liên tục tiến hóa: portal được bổ sung tính năng, template thay đổi, API được mở rộng, workflow được nâng cấp, policy được siết chặt và runtime platform được cập nhật. Những thay đổi này cần phục vụ nhu cầu mới mà không làm người dùng mất khả năng hoàn thành công việc đang làm.

Một thay đổi được xem là an toàn khi người dùng hiện tại vẫn có thể hoàn thành các tác vụ đã bắt đầu, các tích hợp đang hoạt động tiếp tục vận hành trong khoảng hỗ trợ đã công bố và người dùng có đủ thông tin để chuyển sang cách mới. Điều này đặc biệt quan trọng với workflow bất đồng bộ: request có thể chạy hàng giờ, resource có thể đang được tạo dở, approval có thể đang chờ và nhiều worker có thể đang xử lý cùng một phiên bản định nghĩa.

Thiết kế thay đổi tương thích vì thế phải xét cả người dùng, dữ liệu, API, cấu hình, artifact và trạng thái công việc đang chạy. Không thể chỉ deploy phiên bản code mới rồi giả định mọi request cũ sẽ tự hoạt động đúng.

## 1. Tương thích trong vòng đời thay đổi của IDP

Một thay đổi của IDP có thể tác động đến nhiều đối tượng:

- Developer đang dùng portal hoặc CLI.
- Service owner đang quản lý service và environment.
- Template hoặc project được tạo từ phiên bản trước.
- API client, webhook consumer và automation.
- Workflow đã được khởi chạy nhưng chưa hoàn tất.
- Tài nguyên đang tồn tại theo schema hoặc runtime profile cũ.
- Policy, approval và quyền đang được áp dụng.
- Nhóm vận hành đang dựa vào dashboard, alert hoặc runbook hiện tại.

Ví dụ, IDP thay đổi trường `environmentType` thành `environment`. Một request mới có thể dùng trường mới, nhưng một workflow đang chờ approval có thể vẫn lưu payload cũ. Nếu worker phiên bản mới chỉ đọc trường mới, request cũ có thể không được tiếp tục. Tương tự, khi đổi schema resource hoặc template, các service đã tạo từ template cũ vẫn cần được build, deploy và nâng cấp theo cách có kiểm soát.

### Tách thay đổi mới khỏi cam kết cũ

Mỗi thay đổi cần xác định:

1. Hành vi hiện tại nào đang được người dùng hoặc consumer sử dụng?
2. Hành vi mới muốn bổ sung hoặc thay thế điều gì?
3. Ai và loại công việc nào có thể bị ảnh hưởng?
4. Có thể hỗ trợ đồng thời cách cũ và mới trong một khoảng thời gian không?
5. Dữ liệu hoặc trạng thái nào cần migration?
6. Nếu rollout không đạt, có thể rollback hay phải roll-forward?
7. Người dùng cần được thông báo và hỗ trợ như thế nào?

Đây là cơ sở để chọn chiến lược thay đổi thay vì áp dụng một cách triển khai giống nhau cho mọi trường hợp.

## 2. Phân loại thay đổi theo mức ảnh hưởng

Không phải thay đổi nào cũng cần version mới hoặc approval giống nhau. Nên phân loại theo hành vi mà consumer quan sát được.

| Loại thay đổi | Ví dụ | Cách xử lý thường phù hợp |
|---|---|---|
| Presentation-only | Đổi bố cục, màu sắc, nhãn hoặc tài liệu trợ giúp | Preview, accessibility test, publish và theo dõi phản hồi |
| Additive behavior | Thêm bộ lọc log tùy chọn hoặc thêm trường response optional | Giữ default cũ, kiểm tra consumer và phát hành tương thích |
| Default/config change | Đổi runtime profile mặc định hoặc TTL | Đánh giá tác động, công bố thay đổi, cho phép override có kiểm soát |
| Contract change | Đổi API field, event schema hoặc error semantics | Versioning, compatibility tests và migration window |
| Workflow change | Thêm bước approval, đổi retry hoặc thay output state | Version workflow, hỗ trợ execution cũ và kiểm tra state migration |
| Resource/data migration | Đổi schema resource, database hoặc secret reference | Expand-and-contract, migration và verification |
| Security/policy change | Bắt buộc MFA, đổi permission hoặc chặn cấu hình cũ | Đánh giá risk, thông báo, exception có thời hạn và audit |
| Removal/breaking change | Xóa API, template version hoặc capability | Deprecation, consumer inventory, migration plan và retirement gate |

Một thay đổi presentation có thể trở thành behavioral change nếu nó đổi default, enum hoặc action được gọi. Một policy thay đổi có thể làm workflow đang chờ bị từ chối. Phân loại cần dựa trên semantics và tác động thực tế, không chỉ tên file hoặc thành phần được sửa.

## 3. Nguyên tắc thiết kế thay đổi tương thích

Những nguyên tắc sau giúp giảm rủi ro khi IDP phát triển:

1. **Add before remove:** bổ sung cách mới trước, duy trì cách cũ trong thời gian chuyển tiếp rồi mới loại bỏ.
2. **Preserve defaults:** không đổi hành vi mặc định một cách bất ngờ; nếu cần đổi, công bố và cho phép người dùng chuẩn bị.
3. **Build once, promote immutably:** artifact đã kiểm tra cần giữ nguyên digest qua các môi trường.
4. **Version long-lived definitions:** workflow, template, policy và resource schema cần có version rõ ràng.
5. **Pin in-flight work:** mỗi execution cần biết nó được khởi chạy từ version nào và có thể tiếp tục theo semantics nào.
6. **Make migration observable:** ghi nhận ai đã chuyển, ai còn dùng cách cũ và trạng thái migration.
7. **Keep rollback realistic:** xác định trước dữ liệu và trạng thái nào có thể đảo ngược.
8. **Communicate before removal:** người dùng cần biết thời hạn, lý do và cách chuyển đổi trước khi tính năng bị retire.

Các nguyên tắc này không yêu cầu duy trì mọi phiên bản mãi mãi. Chúng tạo ra khoảng chuyển tiếp đủ để người dùng và hệ thống phụ thuộc thay đổi có kế hoạch.

## 4. Thiết kế API và cấu hình có thể tiến hóa

API và cấu hình là bề mặt tích hợp mà người dùng, CLI, template và automation dựa vào. Khi thay đổi, cần xem xét cả schema lẫn semantics.

### Ưu tiên mở rộng có thể bỏ qua

Ví dụ, API tạo environment hiện nhận:

```json
{
  "serviceId": "svc-orders",
  "environmentType": "staging"
}
```

IDP muốn bổ sung runtime profile. Có thể thêm trường optional:

```json
{
  "serviceId": "svc-orders",
  "environmentType": "staging",
  "runtimeProfile": "standard-service"
}
```

Consumer cũ vẫn gửi request như trước; server áp dụng default đã công bố. Consumer mới có thể chọn profile cụ thể. Cách này chỉ tương thích nếu default giữ nguyên hành vi hiện tại và server không yêu cầu trường mới ngay lập tức.

### Không đổi semantics âm thầm

Các trường hợp cần thận trọng:

- Đổi default từ `development` sang `production`.
- Đổi `timeoutSeconds` từ thời gian chờ thành deadline tổng thể.
- Đổi `replicas: 0` từ scale-to-zero sang giá trị tự động.
- Đổi `owner` từ team chịu trách nhiệm sang người gửi request.
- Đổi `status: READY` từ “resource đã tạo” sang “ứng dụng đã sẵn sàng nhận traffic”.

Schema có thể không thay đổi nhưng consumer vẫn quan sát hành vi khác. Nếu semantics thay đổi, cần field hoặc version mới, migration guide và test chứng minh cách cũ vẫn được hỗ trợ trong giai đoạn chuyển tiếp.

### Missing, null và default

Với API cập nhật resource, cần định nghĩa rõ:

- Field bị thiếu: giữ giá trị hiện tại hay dùng default?
- Field bằng `null`: xóa cấu hình, bỏ qua hay biểu thị không xác định?
- Field có giá trị mặc định: default được áp dụng ở client, API hay controller?
- Khi default đổi: resource cũ có bị thay đổi khi reconcile không?

Những quy tắc này đặc biệt quan trọng với PATCH API và declarative configuration. Thay đổi default ở server có thể làm hàng nghìn resource đổi trạng thái khi controller reconcile, dù manifest không được chỉnh sửa.

## 5. Tương thích với template và project đã được tạo

Template thường được dùng để tạo repository, pipeline, cấu hình runtime và tài liệu ban đầu. Sau khi repository được tạo, nó thuộc quyền quản lý của team phát triển và có thể đã thay đổi đáng kể.

Không nên coi template là một bản sao luôn đồng bộ với mọi project được sinh ra. Cần phân biệt:

- **Template version:** phiên bản mẫu được dùng tại thời điểm khởi tạo.
- **Generated project:** repository hoặc service đã được tạo từ template.
- **Template update:** thay đổi mới cho project được tạo trong tương lai.
- **Project migration:** thay đổi có chủ đích được áp dụng vào project hiện có.

### Version hóa template

Template nên có ID và version bất biến. Service catalog có thể lưu `templateRef` và `templateVersion` tại thời điểm tạo service. Khi template mới được phát hành, project cũ không tự động bị ghi đè.

Ví dụ metadata:

```yaml
service:
  id: svc-orders
  template:
    id: node-api
    version: "2.3.0"
  generatedAt: "2026-12-01T09:00:00Z"
  sourceRevision: "a1b2c3d4"
```

Đây là ví dụ minh họa. Template version giúp biết project được khởi tạo từ đâu; nó không chứng minh project hiện tại vẫn giống template. Muốn nâng cấp, cần so sánh thay đổi và tạo migration có thể review.

### Cập nhật project hiện có

Một quy trình an toàn có thể:

1. Phát hành template version mới và ghi changelog.
2. Phân loại thay đổi có thể tự động áp dụng và thay đổi cần chỉnh tay.
3. Tạo pull request cho project hiện có thay vì ghi trực tiếp vào branch chính.
4. Hiển thị diff, file bị ảnh hưởng và hướng dẫn xử lý conflict.
5. Chạy test của project sau khi áp dụng migration.
6. Cho team owner review và merge theo quy trình của repository.

Không nên tự động thay toàn bộ file do developer sở hữu. Template migration cần bảo toàn custom code và chỉ sửa vùng đã được định nghĩa hoặc tạo patch rõ ràng.

## 6. Quản lý workflow đang chạy khi định nghĩa thay đổi

Workflow của IDP có thể kéo dài từ vài giây đến nhiều giờ hoặc nhiều ngày. Ví dụ, provisioning environment chờ cloud capacity, release chờ approval, database migration chạy theo batch hoặc decommission chờ certificate authority phản hồi.

Khi workflow definition thay đổi, cần phân biệt hai thứ:

- **Workflow definition version:** logic và cấu hình các step.
- **Workflow execution:** một lần chạy cụ thể với input, state và lịch sử riêng.

Mỗi execution nên pin definition version tại thời điểm bắt đầu. Worker xử lý step tiếp theo cần biết version đó, tránh việc một execution nửa đầu chạy logic cũ nhưng nửa sau bất ngờ dùng logic mới.

### Ba chiến lược cho execution đang chạy

| Chiến lược | Cách hoạt động | Khi phù hợp |
|---|---|---|
| Finish on old version | Execution hiện tại tiếp tục bằng definition đã pin | Thay đổi mới không sửa lỗi nghiêm trọng và version cũ vẫn an toàn |
| Controlled migration | Chuyển state execution sang version mới qua migration function | Cần sửa lỗi hoặc thay đổi cấu trúc nhưng state có thể chuyển đổi có kiểm chứng |
| Cancel and restart | Hủy execution cũ, tạo execution mới theo version mới | Công việc có thể khởi động lại an toàn và có cleanup/compensation rõ |

Không nên tự động chuyển tất cả execution sang definition mới chỉ vì đã publish version. Một step đang chạy có thể phụ thuộc input/output schema cũ, retry counter, lease hoặc approval đã được tạo.

### Version pinning và worker compatibility

Execution record có thể lưu:

- `workflowId` và `workflowVersion`.
- `executionId` và input snapshot.
- `stateSchemaVersion`.
- `currentStepId` và step output đã lưu.
- Artifact/provider adapter version cần thiết.
- Policy revision và approval reference.

Worker cần xác định execution version có được hỗ trợ không. Nếu worker mới không còn đọc được state cũ, phải giữ worker tương thích, migrate state hoặc dừng execution có kiểm soát. Không được bỏ qua step hoặc tự tạo lại resource chỉ vì state không đọc được.

### Ví dụ execution đang chờ approval

Giả sử workflow `create-service@3.1` đã tạo repository và pipeline, sau đó chờ owner phê duyệt quyền production. Trong lúc đó, nền tảng phát hành `create-service@3.2` với một bước kiểm tra policy mới.

Execution cũ có thể tiếp tục theo `3.1` nếu policy hiện tại cho phép và thay đổi mới không phải biện pháp bảo mật khẩn cấp. Nếu policy mới bắt buộc áp dụng ngay, execution cần được đánh giá lại ở thời điểm thực thi bước production, kể cả khi definition version vẫn là `3.1`. Version pinning giữ logic workflow ổn định nhưng không đóng băng các policy bảo mật bắt buộc.

## 7. Tương thích trạng thái và dữ liệu trong công việc dài hạn

Workflow bất đồng bộ lưu state qua nhiều lần worker chạy. Khi schema state thay đổi, dữ liệu cũ cần tiếp tục đọc được hoặc được chuyển đổi có kiểm soát.

### State schema evolution

Ví dụ state cũ:

```json
{
  "stateVersion": 1,
  "environmentName": "orders-staging",
  "phase": "WAITING_APPROVAL"
}
```

State mới muốn lưu resource reference có cấu trúc:

```json
{
  "stateVersion": 2,
  "target": {
    "serviceId": "svc-orders",
    "environmentId": "env-orders-staging"
  },
  "phase": "WAITING_APPROVAL"
}
```

Không nên chỉ đổi code đọc state sang `target.environmentId` rồi deploy, vì execution cũ vẫn lưu `environmentName`. Có thể dùng một trong các cách:

- Reader hỗ trợ cả version 1 và 2 trong thời gian chuyển tiếp.
- Chạy migration state từ v1 sang v2 trước khi worker mới xử lý.
- Giữ execution cũ trên worker/version cũ đến khi hoàn tất.
- Dùng adapter chuyển đổi ở ranh giới để logic nội bộ chỉ nhận một canonical model.

Migration cần idempotent, có version nguồn/đích, kiểm tra dữ liệu và ghi audit. Không nên tự suy đoán resource ID từ tên nếu tên có thể thay đổi hoặc không duy nhất.

### Step input/output compatibility

Một step có thể nhận output từ step trước. Nếu step mới đổi tên field, đổi kiểu hoặc đổi ý nghĩa, execution đã lưu output cũ có thể không tiếp tục được. Cần giữ output contract tương thích hoặc migrate state trước khi step consumer mới chạy.

### Event và callback đến muộn

Webhook hoặc event có thể đến sau khi workflow definition đã nâng version. Event cần chứa execution ID, event type và schema version đủ để router chọn handler phù hợp. Không nên dispatch event cũ vào handler mới chỉ dựa trên tên event.

Nếu event được giao lặp, handler cần idempotent và xác minh execution state trước khi áp dụng. Event đến muộn sau khi execution đã kết thúc cần được xử lý theo policy: ignore có audit, ghi nhận late event hoặc tạo remediation task, không được mở lại workflow một cách ngầm định.

## 8. Thay đổi resource và database bằng expand-and-contract

Resource schema và database schema có thể được sử dụng bởi nhiều phiên bản controller hoặc ứng dụng cùng lúc. Expand-and-contract giúp chuyển đổi mà không yêu cầu mọi consumer dừng đồng thời.

Một trình tự phổ biến:

1. **Expand:** thêm field, table, endpoint hoặc cấu trúc mới mà consumer cũ vẫn hoạt động.
2. **Dual support:** reader/worker hỗ trợ cả biểu diễn cũ và mới.
3. **Migrate writers:** chuyển producer hoặc controller sang ghi cấu trúc mới.
4. **Backfill:** chuyển dữ liệu cũ nếu cần và xác minh kết quả.
5. **Observe:** đo lượng consumer còn dùng cấu trúc cũ.
6. **Contract:** loại bỏ cấu trúc cũ sau khi không còn dependency hợp lệ.

Ví dụ đổi tên `environmentName` thành `environmentId`: trước tiên thêm `environmentId`, cập nhật API và controller để đọc cả hai, migrate resource cũ sang ID, chuyển client sang field mới, rồi mới bỏ `environmentName` trong một release tương thích được công bố.

### Kiểm soát migration

Migration cần có:

- Precondition và postcondition.
- Kích thước batch, concurrency và rate limit.
- Checkpoint và khả năng tiếp tục sau lỗi.
- Idempotency và conflict detection.
- Backup hoặc recovery plan nếu dữ liệu không thể tái tạo.
- Báo cáo số bản ghi thành công/thất bại.
- Thời gian quan sát trước khi contract.

Không nên xóa field hoặc table cũ ngay sau khi migration job báo hoàn tất. Cần xác minh consumer và controller đã chuyển, kể cả consumer ít hoạt động hoặc job chạy định kỳ.

## 9. Feature flags và rollout theo nhóm người dùng

Feature flag cho phép tách việc triển khai code khỏi thời điểm bật tính năng. Nó hữu ích khi cần thử nghiệm với một nhóm nhỏ hoặc duy trì cách cũ trong thời gian chuyển tiếp.

Một rollout có thể gồm:

1. Deploy code hỗ trợ cả behavior cũ và mới.
2. Giữ flag tắt mặc định.
3. Bật cho internal users hoặc một team pilot.
4. Theo dõi lỗi, latency, task completion và phản hồi.
5. Mở rộng theo cohort hoặc tỷ lệ traffic.
6. Bật mặc định sau khi đạt tiêu chí.
7. Xóa code path cũ và flag khi migration hoàn tất.

### Flag cần có owner và thời hạn

Flag không nên tồn tại vô thời hạn. Metadata có thể gồm:

- Flag ID và mô tả behavior.
- Owner và mục đích.
- Default theo environment.
- Cohort hoặc rule áp dụng.
- Ngày tạo, ngày review và expiry.
- Metric/alert dùng để quyết định rollout.
- Kế hoạch xóa flag và code path cũ.

Không dùng feature flag làm authorization. Ẩn một tính năng hoặc tắt button không thay thế backend policy. Với thay đổi bảo mật bắt buộc, flag không nên cho phép một team tùy ý bật lại behavior không an toàn.

### Tránh cấu hình flag tạo ra quá nhiều tổ hợp

Nhiều flag tương tác có thể tạo hàng trăm tổ hợp behavior khó kiểm thử. Chỉ tạo flag khi có mục tiêu rollout cụ thể, giới hạn cohort và kế hoạch loại bỏ. Với một số thay đổi có thể dùng versioned API hoặc profile rõ ràng thay vì thêm flag dài hạn.

## 10. Progressive delivery và tiêu chí dừng

Thay đổi có blast radius lớn nên được phát hành từng bước. Progressive delivery có thể áp dụng cho portal, API, controller, workflow và runtime platform.

Một chiến lược thường dùng:

| Giai đoạn | Phạm vi | Bằng chứng cần theo dõi |
|---|---|---|
| Internal | Nhóm nền tảng và test environment | Smoke test, error rate, compatibility tests |
| Pilot | Một số team/service đại diện | Task completion, feedback, lỗi theo workload |
| Canary | Một phần traffic hoặc một cluster | SLI/SLO, latency, resource usage, failed execution |
| Cohort rollout | Mở rộng theo team hoặc environment | Adoption, migration status, support tickets |
| General availability | Tất cả scope đủ điều kiện | Error budget, reliability và deprecation usage |

Tiêu chí dừng cần được xác định trước khi rollout, ví dụ:

- Tỷ lệ workflow fail tăng vượt ngưỡng.
- Thời gian provisioning hoặc deployment tăng đáng kể.
- Execution cũ không thể resume.
- Số lỗi authorization hoặc policy denial tăng bất thường.
- Resource drift hoặc duplicate resource xuất hiện.
- Consumer critical chưa tương thích.
- Chi phí hoặc capacity vượt giới hạn.

Không nên mở rộng rollout chỉ dựa trên health check của service mới. Cần quan sát hành vi của người dùng và công việc thực tế.

## 11. Rollback, roll-forward và khả năng đảo ngược

Rollback không phải lúc nào cũng là lựa chọn an toàn. Một phiên bản mới có thể đã ghi dữ liệu mà code cũ không đọc được, workflow có thể đã thực hiện side effect hoặc policy mới có thể đã thu hồi quyền.

### Phân biệt các cách phục hồi

- **Rollback code:** quay lại artifact hoặc config version trước.
- **Roll-forward:** phát hành bản sửa mới để đưa hệ thống về trạng thái đúng.
- **Data restore:** phục hồi dữ liệu từ backup hoặc snapshot.
- **Compensation:** thực hiện hành động bù cho side effect đã xảy ra.
- **Pause/resume:** dừng nhận việc mới nhưng cho execution đang chạy tiếp tục hoặc chờ xử lý.

Trước khi release cần phân loại thay đổi có thể đảo ngược, có thể bù trừ hoặc không thể đảo ngược. Ví dụ, đổi màu portal dễ rollback; xóa cột database sau khi dữ liệu đã bị loại bỏ có thể không thể rollback; gửi webhook tới hệ thống bên ngoài có thể cần compensation thay vì xóa sự kiện.

### Tương thích ngược khi rollback

Nếu phiên bản mới đã ghi state v2, code cũ chỉ đọc v1 có thể không chạy được. Có thể duy trì dual-read/dual-write có thời hạn, hoặc đảm bảo migration chỉ thêm field và không xóa field cũ trước khi rollback window kết thúc.

Không nên giữ dual-write quá lâu nếu hai biểu diễn có thể lệch nhau. Cần metric so sánh, reconciliation và thời điểm dừng rõ ràng.

### Rollback workflow đang chạy

Nếu workflow version mới có lỗi, không nhất thiết hủy tất cả execution. Có thể:

- Dừng tạo execution mới theo version lỗi.
- Giữ execution đã qua checkpoint an toàn tiếp tục bằng version tương thích.
- Chuyển execution chưa thực hiện side effect sang version trước nếu state tương thích.
- Tạo remediation/compensation cho execution đã tạo resource một phần.
- Đánh dấu execution không thể migrate để operator xử lý thủ công.

Quyết định cần dựa trên state và side effect thực tế. Không nên replay toàn bộ workflow nếu điều đó tạo repository, database hoặc credential trùng lặp.

## 12. Thay đổi policy và bảo mật mà không làm gián đoạn không cần thiết

Policy có thể cần thay đổi vì lỗ hổng, yêu cầu tuân thủ hoặc cách tổ chức thay đổi. Những thay đổi này có thể tác động tới người dùng đang có quyền hoặc workflow đang chờ.

### Phân loại policy change

- **Clarification:** làm rõ thông báo hoặc reason code mà không đổi quyết định.
- **Additive restriction:** thêm điều kiện cho request mới nhưng có giai đoạn chuyển tiếp cho resource hiện tại.
- **Immediate security control:** chặn một hành vi đang tạo rủi ro thực tế.
- **Permission model migration:** chuyển từ role cũ sang role/scope mới.

Với thay đổi không khẩn cấp, có thể chạy shadow evaluation để đo request nào sẽ bị deny trước khi enforce. Với thay đổi bảo mật khẩn cấp, cần ưu tiên containment dù có thể làm gián đoạn workflow; sau đó cung cấp hướng dẫn remediation và audit.

### Không đóng băng policy bảo mật cùng workflow version

Workflow cần pin definition để giữ logic ổn định, nhưng không nên pin toàn bộ policy bảo mật theo cách bỏ qua thay đổi bắt buộc. Khi execution tới bước nhạy cảm như deploy production hoặc cấp secret, policy hiện hành có thể cần được đánh giá lại. Nếu quyết định thay đổi, cần lưu policy revision và reason code để giải thích.

### Thông báo và exception

Nếu policy mới yêu cầu developer bổ sung MFA hoặc thay workload identity, cần có thời hạn, hướng dẫn và kênh hỗ trợ. Exception cần scope, owner, approval, mitigation và expiry; không nên trở thành cách vô thời hạn để giữ behavior cũ.

## 13. Thông báo thay đổi và hỗ trợ người dùng

Một thay đổi kỹ thuật có thể đúng nhưng vẫn gây gián đoạn nếu người dùng không biết phải làm gì. Communication là một phần của migration plan.

Thông báo nên trả lời:

- Điều gì thay đổi và vì sao?
- Ai bị ảnh hưởng và làm sao xác định scope?
- Khi nào thay đổi bắt đầu, khi nào cách cũ ngừng được hỗ trợ?
- Người dùng cần làm gì và ước tính công sức ra sao?
- Có công cụ migration, example hoặc test fixture nào?
- Điều gì xảy ra nếu chưa hoàn thành trước hạn?
- Ai là owner và kênh hỗ trợ/escalation ở đâu?

### Kênh thông báo theo mức ảnh hưởng

| Mức thay đổi | Kênh phù hợp |
|---|---|
| Nội dung portal nhỏ | Release notes hoặc changelog trong portal |
| API/template migration | Developer announcement, catalog notice, pull request hoặc migration guide |
| Workflow change ảnh hưởng execution đang chạy | Thông báo tới owner của execution và service liên quan |
| Security policy hoặc credential change | Thông báo trực tiếp theo owner/scope, kèm thời hạn và hướng dẫn |
| Breaking change có EOS | Nhiều lần nhắc trước hạn, dashboard adoption và escalation |

Thông báo nên dựa trên inventory consumer thực tế. Không nên chỉ gửi tới một mailing list chung nếu có thể xác định service owner bị ảnh hưởng.

## 14. Ví dụ end-to-end: nâng cấp workflow tạo service

Giả sử workflow `create-service@2.4` tạo repository, cấu hình pipeline, cấp namespace và đăng ký catalog. Phiên bản mới `create-service@3.0` thay schema input, bổ sung bước kiểm tra policy và đổi cấu trúc execution state.

Một kế hoạch tương thích có thể gồm:

1. Publish `3.0` dưới trạng thái candidate và kiểm tra template/API contract.
2. Giữ `2.4` hoạt động cho execution đã khởi chạy.
3. Thêm adapter đọc input cũ và chuyển về canonical input mới cho request mới trong giai đoạn chuyển tiếp.
4. Viết state migration từ schema v1 sang v2 và kiểm thử trên snapshot execution.
5. Chạy `3.0` với internal users và một nhóm service pilot.
6. Theo dõi provisioning success, duplicate resource, execution resume, policy denial và thời gian hoàn tất.
7. Mở rộng cho request mới; không tự chuyển execution cũ trừ khi migration đã được xác minh.
8. Thông báo deprecation cho `2.4`, liệt kê owner và execution còn tồn tại.
9. Chờ execution cũ hoàn tất hoặc xử lý exception có thời hạn.
10. Retire `2.4` khi không còn execution/consumer hợp lệ và có bằng chứng cleanup.

Luồng này giúp workflow mới được đưa vào sử dụng mà không buộc công việc đang chạy phải đổi semantics giữa chừng.

## 15. Mô hình metadata cho change và migration

Một change record có thể chứa:

```yaml
apiVersion: platform.example/v1
kind: PlatformChange
metadata:
  name: create-service-v3-rollout
  owner: platform-engineering
spec:
  component: workflow
  target:
    id: create-service
    version: "3.0.0"
  changeClass: breaking-with-migration
  affectedConsumers:
    - developer-portal
    - service-bootstrap-cli
  compatibility:
    oldVersionSupportedUntil: "2027-03-31"
    inFlightExecutionPolicy: finish-on-pinned-version
    stateMigration: create-service-state-v1-to-v2
  rollout:
    stages:
      - internal
      - pilot
      - cohort
      - general
  rollback:
    strategy: stop-new-executions-and-preserve-old-workers
  communication:
    noticeRequired: true
    migrationGuide: docs/migrations/create-service-v3.md
status:
  phase: PILOT
```

Đây là ví dụ mô hình hóa. Change record thực tế cần liên kết tới test report, artifact digest, policy decision, approval và dashboard rollout. Ngày hỗ trợ cũ phải được xác định theo số consumer và thời gian migration thực tế.

### Các trạng thái migration

Một migration có thể theo dõi các trạng thái:

- `PLANNED`: đã xác định scope và owner.
- `READY`: test và công cụ migration đã sẵn sàng.
- `PILOT`: đang áp dụng cho nhóm nhỏ.
- `ROLLING_OUT`: đang mở rộng.
- `COMPLETED`: consumer/resource trong scope đã chuyển.
- `BLOCKED`: còn dependency hoặc lỗi chưa giải quyết.
- `EXCEPTION`: có consumer được miễn trừ có thời hạn.
- `RETIRED`: version cũ đã ngừng phục vụ.

Trạng thái migration cần tách khỏi trạng thái health của service. Một service có thể healthy trong khi vẫn đang dùng contract cũ; một migration có thể completed ở phần lớn consumer nhưng còn một exception.

## 16. Đo lường khả năng tiến hóa an toàn

Nhóm nền tảng cần đo cả tốc độ thay đổi và tác động tới người dùng/công việc.

| Chỉ số | Ý nghĩa |
|---|---|
| Change failure rate | Tỷ lệ thay đổi gây incident, rollback hoặc remediation |
| Compatibility incident count | Số sự cố do API, schema, config hoặc workflow version mismatch |
| In-flight execution completion rate | Tỷ lệ workflow đang chạy hoàn tất qua đợt nâng cấp |
| Execution resume failure rate | Tỷ lệ execution không thể tiếp tục sau deploy hoặc worker restart |
| Migration adoption | Tỷ lệ consumer/resource đã chuyển sang version mới |
| Deprecated version usage | Số request, execution hoặc consumer còn dùng version cũ |
| Migration lead time | Thời gian từ thông báo đến khi consumer hoàn tất chuyển đổi |
| Rollback/roll-forward duration | Thời gian đưa hệ thống về trạng thái ổn định |
| Feature flag age | Thời gian flag tồn tại trước khi được loại bỏ |
| User task completion | Tỷ lệ người dùng hoàn thành tác vụ sau thay đổi |
| Support ticket rate | Số yêu cầu hỗ trợ phát sinh do thay đổi |

Metric cần phân tích theo component, version, environment, team và loại workflow. Không nên chỉ đo số release hoặc số migration hoàn tất; cần biết công việc đang chạy có bị gián đoạn và người dùng có hoàn thành tác vụ hay không.

## 17. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Deploy workflow mới rồi xử lý mọi execution bằng definition mới | Execution cũ có thể đọc sai input/state hoặc chạy lặp side effect | Pin version và xác định chính sách execution đang chạy |
| Đổi default mà không thông báo | Người dùng tạo resource với cấu hình khác dự kiến | Giữ default cũ hoặc có migration/notice rõ |
| Ghi đè project đã sinh từ template | Mất custom code hoặc cấu hình của team | Template version và migration qua pull request |
| Xóa field/schema ngay sau khi thêm field mới | Consumer cũ không còn hoạt động | Expand, dual support, migrate, observe rồi contract |
| Rollback code sau khi state đã đổi schema | Worker cũ không đọc được state mới | State compatibility, migration hoặc giữ worker tương thích |
| Dùng feature flag vô thời hạn | Tích lũy nhiều code path và tổ hợp khó test | Owner, expiry và kế hoạch loại bỏ |
| Coi policy version như workflow version | Execution có thể bỏ qua security rule mới | Re-evaluate policy ở điểm thực thi nhạy cảm |
| Retire version chỉ dựa vào ngày phát hành | Consumer hoặc execution còn chạy bị gián đoạn | Consumer inventory và retirement gate dựa trên evidence |
| Hứa rollback cho mọi thay đổi | Có thể mất dữ liệu hoặc khôi phục quyền không mong muốn | Phân loại reversible, compensatable và irreversible |
| Chỉ thông báo qua release notes chung | Owner bị ảnh hưởng không biết phải hành động | Thông báo theo consumer/service scope |

## Câu hỏi tự kiểm tra

1. Vì sao thay đổi IDP cần xét cả người dùng, resource, integration và workflow đang chạy?
2. Presentation-only, additive, default/config, workflow, data migration và breaking change khác nhau như thế nào?
3. Vì sao thêm field mới thường an toàn hơn đổi semantics của field hiện tại?
4. Template version khác project đã được sinh ra và project migration như thế nào?
5. Vì sao mỗi workflow execution cần pin definition version?
6. Khi workflow definition thay đổi, khi nào nên finish-on-old-version, migrate state hoặc cancel-and-restart?
7. Làm thế nào để worker mới đọc được state cũ mà không tạo lại side effect?
8. Expand-and-contract giúp resource schema và database schema tương thích ra sao?
9. Feature flag cần owner, cohort, metric và expiry như thế nào?
10. Vì sao policy bảo mật hiện hành có thể cần được đánh giá lại dù workflow version đã pin?
11. Khi nào rollback code không an toàn và cần roll-forward hoặc compensation?
12. Communication plan cần cung cấp thông tin nào cho consumer bị ảnh hưởng?
13. Metric nào cho biết thay đổi không làm gián đoạn công việc đang chạy?

Thiết kế thay đổi tương thích giúp IDP tiến hóa mà vẫn giữ được niềm tin của người dùng và tính liên tục của công việc. Khi mỗi thay đổi có phân loại, version, migration path, rollout gate và chính sách cho execution đang chạy, nhóm nền tảng có thể cải tiến nhanh hơn mà không làm request cũ mất khả năng hoàn tất hoặc buộc các team nâng cấp đồng loạt ngoài kế hoạch.
