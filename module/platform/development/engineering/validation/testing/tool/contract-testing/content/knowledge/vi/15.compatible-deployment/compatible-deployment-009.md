# Rollback và ghi lại phiên bản thực sự đang chạy

Khi một bản phát hành Inventory Service gây lỗi sau triển khai, nhóm có thể cần quay lại image đã hoạt động ổn định trước đó. Trong lúc xử lý, có hai việc phải làm song song: **khôi phục ứng dụng về một phiên bản đã biết**, và **cập nhật thông tin triển khai trong Pact Broker để phản ánh đúng phiên bản đang chạy**.

Hai việc này có liên quan nhưng không phải một. Lệnh rollback của Kubernetes, Helm hoặc GitOps thay đổi workload trong môi trường. Lệnh ghi nhận deployment của Pact Broker chỉ cập nhật **bằng chứng về phiên bản ứng dụng đang được triển khai**. Broker không tự khởi động container cũ, không chuyển traffic, không hoàn tác database và cũng không xác nhận pod đã sẵn sàng.

Nếu hệ thống rollback Inventory Service từ version `I-302` về `I-298` nhưng Broker vẫn ghi `I-302` là version đang deployed, các quyết định `can-i-deploy` tiếp theo có thể dựa trên một trạng thái môi trường sai. Ngược lại, nếu ghi `I-298` trước khi workload thực sự chạy ổn định, Broker sẽ phản ánh một trạng thái chưa xảy ra.

Bài học này giải thích cách phối hợp rollback với Pact Broker trong hệ thống Java/Spring, cách xác định **phiên bản thực sự đang chạy**, và cách ghi nhận deployment/undeployment đúng thời điểm. Nội dung bao gồm rolling deployment, canary, GitOps, database migration, kiểm tra tương thích trước rollback và các ví dụ CLI. Những lệnh dưới đây là ví dụ vận hành; cần đối chiếu phiên bản Pact Broker CLI, nền tảng triển khai và quy trình release của tổ chức trước khi áp dụng.

## 1. Rollback là gì trong triển khai tương thích?

**Rollback** là đưa một ứng dụng hoặc một phần workload về phiên bản trước đó khi phiên bản mới gây lỗi hoặc không đáp ứng tiêu chí vận hành. Với microservice, rollback thường có nghĩa triển khai lại một artifact đã được build trước đó, ví dụ image có commit SHA hoặc digest đã lưu.

Ví dụ:

```text
InventoryService
  I-298  = phiên bản ổn định trước đó
  I-302  = phiên bản vừa triển khai, phát sinh lỗi

Trước sự cố:
  Production chạy I-302

Sau rollback thành công:
  Production chạy I-298
```

Rollback có thể bao gồm:

- Dừng rollout phiên bản mới.
- Khôi phục image hoặc artifact cũ.
- Khôi phục cấu hình runtime tương thích với artifact đó.
- Chuyển traffic về các instance đã biết ổn định.
- Kiểm tra health/readiness và hành vi nghiệp vụ.
- Xử lý schema/database/event changes nếu phiên bản mới đã ghi dữ liệu.
- Cập nhật deployment records để phản ánh trạng thái thực tế.

Không phải mọi sự cố đều phù hợp với rollback. Nếu version mới đã thực hiện một migration không tương thích ngược hoặc phát event mà consumer cũ không thể đọc, khôi phục binary cũ có thể làm sự cố nặng hơn. Quyết định rollback phải xét cả **code, dữ liệu, message và các service đang giao tiếp**.

## 2. Desired version khác actual running version

Một hệ thống triển khai có thể chứa nhiều khái niệm phiên bản:

| Khái niệm | Ví dụ | Nguồn quan sát |
|---|---|---|
| **Desired version** | Image I-298 trong manifest GitOps | Git, Helm values, deployment spec |
| **Scheduled version** | Image mà scheduler đang tạo pod | Kubernetes workload/controller |
| **Actual running version** | Image digest và build identity của pod đang phục vụ traffic | Runtime/pod/container và ứng dụng |
| **Healthy version** | Các instance đã qua readiness/health và smoke test | Orchestrator, monitoring, smoke tests |
| **Pact Broker deployment record** | InventoryService I-298 được ghi là deployed ở production | Pact Broker |
| **Release version** | Artifact I-298 được phát hành cho bên khác cài đặt | Release system |

Các giá trị có thể tạm thời khác nhau trong quá trình rollout hoặc rollback. Ví dụ Git đã được cập nhật về I-298 nhưng Kubernetes vẫn còn pod I-302 đang phục vụ request. Lúc đó desired version là I-298, actual running set vẫn gồm I-302 và có thể chưa có I-298.

**Không lấy desired state làm bằng chứng duy nhất cho actual state.** Pact Broker cần được cập nhật theo phiên bản thực sự đang được triển khai, theo chính sách ghi nhận môi trường của tổ chức.

### 2.1. Tại sao sự khác biệt này quan trọng?

Giả sử Billing Service chuẩn bị deploy version `B-117`. `can-i-deploy` kiểm tra compatibility dựa trên các phiên bản provider/consumer mà Broker biết đang ở production.

Nếu Broker ghi InventoryService `I-302` nhưng thực tế đã rollback về `I-298`, kết quả có thể không đại diện cho môi trường hiện tại. Nếu Broker ghi I-298 trong khi pod I-302 vẫn đang nhận traffic, quyết định cũng có thể sai.

Mục tiêu là đồng bộ ba bằng chứng:

1. **Artifact identity:** binary/image nào đã được build và triển khai.
2. **Runtime observation:** phiên bản nào thực sự đang chạy và nhận traffic.
3. **Pact Broker record:** phiên bản nào được ghi nhận deployed/released cho environment.

## 3. Pact Broker ghi nhận điều gì?

Pact Broker quản lý pacticipants, application versions, Pact content, provider verification results và các quan hệ deployment/release theo môi trường. Với deployment, Broker có thể ghi nhận một application version đã được triển khai vào một environment.

Lệnh dạng:

```bash
pact-broker record-deployment \
  --pacticipant "InventoryService" \
  --version "I-298" \
  --environment "production"
```

có ý nghĩa **ghi nhận** rằng version `I-298` của pacticipant `InventoryService` đã được triển khai vào `production`. Lệnh này không triển khai image I-298.

Tương tự, lệnh undeployment:

```bash
pact-broker record-undeployment \
  --pacticipant "InventoryService" \
  --version "I-302" \
  --environment "production"
```

ghi nhận version I-302 đã không còn được triển khai trong environment theo workflow của Broker. Nó không dừng pod, xóa ReplicaSet hoặc thay đổi traffic.

| Thao tác | Hệ thống chịu trách nhiệm | Điều xảy ra |
|---|---|---|
| Rollback image | Kubernetes/Helm/GitOps hoặc nền tảng deploy | Thay đổi workload |
| Readiness/smoke test | Runtime/observability/test pipeline | Xác nhận ứng dụng có hoạt động |
| `record-deployment` | Pact Broker | Ghi nhận version được triển khai |
| `record-undeployment` | Pact Broker | Ghi nhận version không còn được triển khai |
| `can-i-deploy` | Pact Broker | Đánh giá bằng chứng tương thích cho version/environment |

**Broker là sổ ghi nhận và đánh giá compatibility, không phải deployment controller.** Đừng dùng lệnh Broker như một thao tác rollback.

## 4. Quy trình rollback tổng quát

```mermaid
flowchart TD
    A[Phát hiện sự cố ở version mới] --> B[Đóng băng hoặc dừng rollout]
    B --> C[Xác định image/version đang thực sự chạy]
    C --> D[Chọn version trước đó đã biết]
    D --> E{Version cũ tương thích dữ liệu và service hiện tại?}
    E -->|Không hoặc chưa rõ| F[Đánh giá migration, event và phương án khôi phục]
    F --> E
    E -->|Có| G[Thực hiện rollback workload]
    G --> H[Kiểm tra pods, readiness, traffic và smoke tests]
    H --> I{Actual state đã ổn định?}
    I -->|Chưa| J[Tiếp tục khắc phục / rollback kế hoạch dự phòng]
    I -->|Rồi| K[Cập nhật deployment records trong Pact Broker]
    K --> L[Kiểm tra lại compatibility matrix]
    L --> M[Theo dõi và ghi nhận sự cố]
```

Thứ tự có ý nghĩa:

1. Xác định sự cố và dừng việc mở rộng rollout.
2. Thu thập actual running versions, không chỉ đọc manifest.
3. Xác định version rollback đã được lưu trữ và có thể triển khai.
4. Kiểm tra tính tương thích với schema dữ liệu, event và consumer/provider versions hiện tại.
5. Thực hiện rollback trên nền tảng deployment.
6. Xác nhận tất cả instance/traffic ở trạng thái mong muốn.
7. Cập nhật Pact Broker deployment records theo trạng thái thực tế.
8. Chạy lại các compatibility checks cần thiết và tiếp tục theo dõi.

Trong sự cố nghiêm trọng, việc khôi phục traffic có thể cần được ưu tiên. Tuy nhiên, deployment record phải được cập nhật ngay khi có đủ bằng chứng runtime, không để thông tin Broker sai kéo dài. Ghi nhận quá sớm cũng có rủi ro tương tự.

## 5. Xác định phiên bản thực sự đang chạy

Một version string chỉ hữu ích nếu có thể nối tới artifact đã build. Với Java/Spring, nên gắn build identity vào image và ứng dụng.

Một bộ nhận diện tốt có thể gồm:

- Git commit SHA đầy đủ.
- Build ID hoặc release identifier.
- Container image digest bất biến.
- Application name/pacticipant.
- Build timestamp và provenance.
- Runtime environment.

Ví dụ metadata của image:

```text
Application: InventoryService
Git commit: 4f2c301a...
Build ID: inventory-2026.12.12.184
Image: registry.example.test/inventory@sha256:abc123...
Pact version: 4f2c301a...
```

Không nên chỉ dùng tag `latest` hoặc `production` vì tag có thể được trỏ sang image khác. Image digest và commit SHA giúp xác định chính xác artifact cần khôi phục.

### 5.1. Đưa build identity vào Spring Boot

Spring Boot có thể cung cấp thông tin build qua Actuator info endpoint hoặc một endpoint nội bộ được bảo vệ. Ví dụ cấu hình Gradle tạo build info (chi tiết phụ thuộc plugin/version dự án):

```groovy
springBoot {
    buildInfo()
}
```

Và ứng dụng có thể truy xuất `BuildProperties`:

```java
import org.springframework.boot.info.BuildProperties;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
final class BuildIdentityController {

    private final BuildProperties build;

    BuildIdentityController(BuildProperties build) {
        this.build = build;
    }

    @GetMapping("/internal/build-identity")
    BuildIdentity identity() {
        return new BuildIdentity(
            build.getName(),
            build.getVersion(),
            build.getTime()
        );
    }
}

record BuildIdentity(
    String application,
    String version,
    java.time.Instant buildTime
) {}
```

Ví dụ này giả định build metadata được tạo và endpoint chỉ được mở theo chính sách nội bộ. `BuildProperties.getVersion()` chỉ đáng tin nếu pipeline đã gắn version bất biến, chẳng hạn commit SHA/build ID, thay vì một giá trị chung như `SNAPSHOT`.

Endpoint identity không nên lộ secrets, environment variables nhạy cảm, connection strings hoặc thông tin nội bộ không cần thiết. Có thể expose qua Actuator với quyền truy cập giới hạn thay vì tạo endpoint mới.

### 5.2. Quan sát cả pod, không chỉ một instance

Trong rolling deployment, các pod có thể chạy nhiều versions cùng lúc. Một lần gọi load balancer chỉ trả version của một pod; điều đó không chứng minh tất cả replicas đã chuyển đổi.

Cần tổng hợp:

- Desired image của workload.
- Image ID/digest thực tế trên từng pod.
- Build identity trả về từ từng instance.
- Readiness status và số replicas available.
- Traffic distribution hoặc service mesh routing.
- Các job/worker/background consumer vẫn đang chạy version cũ.

Nếu InventoryService có HTTP API và Kafka consumer cùng một deployment, có thể cần xác minh cả web pods lẫn worker pods. Chỉ cập nhật Broker khi đã hiểu **những phiên bản nào thực sự còn hoạt động trong environment**.

## 6. Ghi nhận actual version sau rollback

Giả sử production ban đầu chạy I-302. Nhóm rollback về I-298 và đã xác nhận toàn bộ replicas đang chạy image digest của I-298.

Khi đó, ví dụ:

```bash
pact-broker record-deployment \
  --pacticipant "InventoryService" \
  --version "I-298" \
  --environment "production"
```

Nếu I-302 đã được ghi nhận deployed trước đó và giờ không còn chạy:

```bash
pact-broker record-undeployment \
  --pacticipant "InventoryService" \
  --version "I-302" \
  --environment "production"
```

Thứ tự cụ thể và việc có cần ghi nhận cả hai thao tác hay không phụ thuộc mô hình deployment và cách Broker quản lý các version đồng thời. Với rolling/canary, có thể cần ghi nhận nhiều version cùng tồn tại trong thời gian chuyển tiếp. **Không undeploy version cũ hoặc version mới chỉ dựa trên ý định rollout; hãy dựa trên actual state.**

### 6.1. Rollback không tạo ra một application version mới

Nếu rollback bằng cách chạy lại đúng artifact I-298, application version vẫn là I-298. Sự kiện triển khai lại có thể là một deployment event mới trong lịch sử môi trường, nhưng không cần bịa một application version mới như `I-298-rollback-2` nếu binary không thay đổi.

Nếu có thay đổi code/config đóng gói tạo artifact mới, hãy xác định một version mới và đánh giá nó như build mới. Cấu hình runtime bên ngoài artifact cũng cần được truy vết nếu nó ảnh hưởng behavior; không gắn nhãn binary cũ cho một tổ hợp code/config hoàn toàn khác mà không có provenance.

### 6.2. Đừng record version theo tên release nếu Broker dùng commit version

Nếu consumer/provider verification đã publish version `4f2c301` nhưng deployment record dùng `v2.8.1`, Broker có thể xem đó là application version khác. Cần một chính sách version thống nhất giữa:

- Publish Pact.
- Publish provider verification results.
- Build image.
- Rollback/deploy.
- `can-i-deploy`.
- `record-deployment`/`record-undeployment`.

Nếu muốn dùng release version, hãy bảo đảm **mọi pipeline** sử dụng cùng định danh hoặc có ánh xạ được quản lý rõ. Không để từng pipeline tự chọn version string khác nhau.

## 7. Kiểm tra tương thích trước khi rollback

Version trước đó từng chạy tốt không có nghĩa nó tương thích với toàn bộ hệ thống hiện tại. Trong thời gian version mới hoạt động, các service khác có thể đã được nâng cấp, database đã thay đổi hoặc message schema mới đã được phát.

Ví dụ:

```text
InventoryService I-298:
  tương thích với OrderService O-100

InventoryService I-302:
  thêm response field expiresAt
  publish event version 2

OrderService O-110:
  hiện đã phụ thuộc expiresAt

ShippingService S-210:
  hiện chỉ hỗ trợ event version 2
```

Rollback InventoryService về I-298 có thể khiến O-110 thiếu `expiresAt` và ShippingService không nhận được event version 2. Nếu chỉ kiểm tra health endpoint, service vẫn có thể báo healthy trong khi tích hợp nghiệp vụ bị hỏng.

Trước khi rollback, xem xét:

- Consumer versions đang deployed/released.
- Provider verification results của version cũ.
- Pact content mà consumer hiện tại yêu cầu.
- Event/message schema versions đang được publish và consume.
- Database schema và dữ liệu đã ghi bởi version mới.
- Các service khác đã triển khai trong khoảng thời gian version mới hoạt động.
- Tính tương thích của API, event và side effects.

### 7.1. Dùng can-i-deploy để đánh giá version rollback

Nếu version I-298 đã được publish và có verification history, có thể hỏi Broker liệu version đó có đủ bằng chứng tương thích với môi trường hiện tại hay không:

```bash
pact-broker can-i-deploy \
  --pacticipant "InventoryService" \
  --version "I-298" \
  --to-environment "production"
```

Đây là ví dụ CLI. URL/token được cấu hình qua CI secret store; flags và authentication cần khớp phiên bản CLI.

Lệnh này không tự chạy integration tests và không đánh giá database migration. Nó kiểm tra compatibility evidence mà Broker biết về version I-298 và các application versions liên quan tới production. Nếu Broker thiếu deployment records hoặc verification results, kết quả có thể là thiếu bằng chứng chứ không nhất thiết là implementation chắc chắn không tương thích.

**Đừng bỏ qua can-i-deploy chỉ vì I-298 từng chạy production trước đây.** Môi trường xung quanh có thể đã thay đổi kể từ lần đó.

### 7.2. Nếu can-i-deploy báo FAIL hoặc UNKNOWN

- **FAIL:** có bằng chứng contract mismatch giữa version rollback và một version liên quan. Điều tra trước khi đưa version cũ trở lại.
- **UNKNOWN/insufficient evidence:** Broker chưa có đủ thông tin hoặc verification. Cần bổ sung bằng chứng hoặc đánh giá thủ công theo quy trình sự cố.
- **PASS:** các quan hệ contract được Broker đánh giá có đủ bằng chứng tương thích; vẫn cần kiểm tra data migration, runtime và hạ tầng.

Không biến UNKNOWN thành PASS bằng cách tự ghi deployment record trước khi triển khai. Deployment record không phải verification result.

## 8. Rollback và database migration

Một rủi ro lớn là **code cũ không đọc được schema mới**.

Ví dụ I-302 đã đổi cột `reservation_status` thành `status_code`, đồng thời migration xóa cột cũ. Nếu rollback binary về I-298 vẫn truy vấn `reservation_status`, ứng dụng có thể khởi động nhưng request thất bại.

Một chiến lược thường dùng là **expand-contract**:

1. **Expand:** thêm schema mới nhưng giữ schema cũ.
2. Deploy code có thể đọc/ghi theo giai đoạn tương thích.
3. Migrate/backfill dữ liệu.
4. Chuyển traffic và xác nhận các phiên bản cũ không còn cần schema cũ.
5. **Contract:** chỉ xóa schema cũ sau khi không còn ứng dụng cần nó.

Trong giai đoạn rollback còn có thể xảy ra, migration nên được thiết kế sao cho code trước vẫn chạy được. Nếu migration phá hủy dữ liệu hoặc xóa field, cần có phương án khôi phục dữ liệu riêng; rollback binary không đủ.

### 8.1. Migration không phải lúc nào cũng rollback được

Có những migration không đảo ngược an toàn, ví dụ:

- Gộp hai field và bỏ thông tin gốc.
- Thay đổi đơn vị tiền hoặc cách làm tròn mà không lưu dữ liệu cũ.
- Xóa bảng/column đã có dữ liệu.
- Thay đổi mã hóa/hash không còn khả năng đọc ngược.
- Chuyển trạng thái nghiệp vụ theo quy tắc mới.
- Gửi message/event không thể thu hồi.

Trong các trường hợp này, có thể cần **roll forward** (sửa bằng một version mới) thay vì rollback. Quyết định phải dựa trên khả năng tương thích dữ liệu, không chỉ việc image cũ còn trong registry.

### 8.2. Cẩn thận với event và outbox

Nếu I-302 đã publish event `ReservationCreated` version 2, việc rollback producer về I-298 không thu hồi các event đã nằm trong Kafka. Consumer vẫn có thể đọc chúng sau rollback hoặc replay từ offset cũ.

Phải xác định:

- Event v2 có còn trong retention không?
- Consumer cũ có đọc được event v2 không?
- Outbox của version mới còn pending records không?
- Publisher cũ có thể gửi lại event với schema cũ sau rollback không?
- Có cần dual-read/dual-write trong giai đoạn chuyển đổi không?
- Idempotency key và event ID có giữ được ý nghĩa qua rollback không?

Pact message verification có thể kiểm tra payload tương thích, nhưng không tự bảo đảm event đã phát có thể thu hồi hoặc replay an toàn.

## 9. Rolling deployment và nhiều version cùng chạy

Không phải mọi rollback đều chuyển tức thời từ I-302 về I-298. Trong rolling update:

```text
Thời điểm T0:
  5 pods I-302

Thời điểm T1:
  3 pods I-302
  2 pods I-298

Thời điểm T2:
  5 pods I-298
```

Ở T1, cả hai versions có thể phục vụ traffic. Nếu Broker chỉ ghi I-298 ngay lúc bắt đầu rollback, nó bỏ sót I-302 vẫn đang chạy. Nếu ghi I-302 đến tận T2, Broker cũng không phản ánh trạng thái đang chuyển đổi.

Tùy mô hình environment và khả năng Broker, có thể ghi nhận nhiều versions cùng deployed trong giai đoạn rollout. Khi một version không còn chạy, ghi nhận undeployment của nó. Điều quan trọng là metadata môi trường phải phản ánh **các phiên bản đang thực sự hiện diện**, theo mức chi tiết mà workflow yêu cầu.

### 9.1. Canary và blue/green

Với canary:

```text
90% traffic -> I-298
10% traffic -> I-302
```

Cả hai versions đang chạy và có thể ảnh hưởng consumer. Một lần canary rollback cần xác nhận I-302 đã ngừng nhận traffic và instance đã bị loại bỏ trước khi ghi nhận undeployment hoàn tất.

Với blue/green, hai deployment có thể cùng tồn tại nhưng chỉ một màu nhận traffic. Nhóm phải quyết định chính sách ghi nhận theo “đang deployed” hay “đang phục vụ traffic” và áp dụng nhất quán. Nếu Broker environment chỉ phản ánh những version đang phục vụ, cần bảo đảm các version standby không bị hiểu nhầm là version active; nếu tổ chức ghi nhận mọi artifact đã deploy, cần xem xét ảnh hưởng tới compatibility matrix.

Không nên dùng một quy ước ở deploy pipeline và quy ước khác ở rollback pipeline.

## 10. Xác minh actual version trên Kubernetes

Ví dụ các lệnh quan sát (không phải lệnh đã chạy trong bài học):

```bash
kubectl get deployment inventory-service -n production \
  -o wide

kubectl get pods -n production \
  -l app=inventory-service \
  -o wide
```

Để xem image được khai báo trong deployment:

```bash
kubectl get deployment inventory-service -n production \
  -o jsonpath='{.spec.template.spec.containers[*].image}'
```

Để xem image ID runtime trên từng pod:

```bash
kubectl get pods -n production \
  -l app=inventory-service \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

Các lệnh này giúp quan sát desired image và runtime image ID; cách chọn container, namespace, label và output phải phù hợp workload thực. Đối với nhiều container trong một pod, cần kiểm tra đúng container ứng dụng, không chỉ sidecar.

### 10.1. Đừng nhầm image tag với image digest

Kết quả:

```text
registry.example.test/inventory:release-2.8
```

chỉ cho biết tag được tham chiếu. Tag có thể bị ghi đè. Một digest:

```text
registry.example.test/inventory@sha256:...
```

định danh image content chính xác hơn. Khi rollback, nên dùng digest đã lưu trong release manifest/provenance để tránh kéo nhầm image do tag trôi.

### 10.2. Đợi rollout và kiểm tra readiness

Ví dụ:

```bash
kubectl rollout status deployment/inventory-service \
  -n production
```

Lệnh trả thành công chỉ cho biết rollout controller đạt điều kiện của nó; cần thêm kiểm tra ứng dụng, smoke test và traffic. Readiness probe có thể pass trong khi một endpoint nghiệp vụ vẫn lỗi hoặc consumer chưa nhận event.

Sau rollback, quan sát:

- Desired/available/ready replicas.
- Pod restarts và crash loops.
- Build identity từ từng instance.
- HTTP 5xx/latency/error rate.
- Kafka consumer lag, publish/consume failures.
- Database errors và transaction failures.
- Business metrics như số reservation tạo thành công.

Chỉ khi actual state đủ ổn định mới cập nhật Broker records theo quy ước.

## 11. Rollback trong GitOps

Nếu dùng Argo CD, Flux hoặc hệ thống GitOps khác, **Git là nguồn desired state**. Một lệnh chỉnh trực tiếp Kubernetes có thể bị controller reconcile ngược về image mới.

Quy trình đúng thường là:

1. Chọn commit/manifest thể hiện version rollback.
2. Cập nhật GitOps source theo quy trình khẩn cấp.
3. Merge/approve theo emergency policy nếu quy định yêu cầu.
4. Chờ controller reconcile.
5. Kiểm tra workload và image digest thực tế.
6. Kiểm tra traffic/health.
7. Cập nhật Pact Broker records.
8. Ghi incident và kế hoạch sửa lỗi ở branch chính.

Nếu thực hiện rollback thủ công ngoài GitOps, phải nhanh chóng đồng bộ lại source of truth. Nếu không, controller có thể tự triển khai lại version lỗi sau vài phút.

Một lần rollback tạm thời bằng `kubectl rollout undo` không phải bằng chứng GitOps desired state đã được thay đổi. Broker record cũng không sửa GitOps repository.

### 11.1. Ai chịu trách nhiệm ghi Broker deployment?

Nên đặt bước record ở **deployment pipeline** hoặc release controller sau khi đã quan sát actual state. Không để Pact provider test job tự ghi deployment chỉ vì test pass; provider verification và deployment là hai sự kiện khác nhau.

Với rollback khẩn cấp, pipeline/automation xử lý sự cố nên ghi nhận version sau khi rollback xác nhận thành công. Nếu người vận hành thực hiện ngoài pipeline, quy trình incident phải có bước cập nhật Broker với người chịu trách nhiệm và bằng chứng.

## 12. Rollback và Pact Broker: trình tự cập nhật records

Một ví dụ state ban đầu:

```text
Pact Broker environment: production

InventoryService:
  I-302 deployed

OrderService:
  O-110 deployed

ShippingService:
  S-210 deployed
```

Sau sự cố và rollback thành công:

```text
Runtime observation:
  InventoryService pods: all I-298
  I-302: no active instances

Desired state:
  InventoryService I-298

Broker target state:
  InventoryService I-298 deployed
  InventoryService I-302 undeployed
```

Các lệnh minh họa:

```bash
pact-broker record-deployment \
  --pacticipant "InventoryService" \
  --version "I-298" \
  --environment "production"

pact-broker record-undeployment \
  --pacticipant "InventoryService" \
  --version "I-302" \
  --environment "production"
```

Nếu CLI/API workflow của tổ chức yêu cầu thứ tự khác, hãy theo tài liệu của phiên bản đang dùng và bảo đảm không có khoảng thời gian dài ghi nhận một trạng thái không đúng. Một số môi trường rollout cần ghi version mới trước, sau đó undeploy version cũ; rollback thì cập nhật tương ứng khi actual state đã chuyển.

### 12.1. Nếu version lỗi chưa từng được record deployed?

Có thể pipeline chỉ ghi deployment sau khi rollout hoàn tất. Nếu I-302 thất bại trước thời điểm đó, Broker có thể chưa hề ghi I-302 là deployed. Khi ấy không cần ghi undeployment cho một deployment record không tồn tại; chỉ cần xác nhận Broker state và record I-298 khi nó thực sự đang chạy.

Không tạo lịch sử giả chỉ để cân bằng số lệnh record/undeploy. Hãy đọc trạng thái Broker hoặc deployment history đã lưu để biết thao tác cần thực hiện.

### 12.2. Nếu version cũ và mới cùng còn chạy?

Nếu rollback từng phần hoặc canary, đừng undeploy I-302 cho tới khi nó thực sự không còn instance/traffic theo định nghĩa environment. Record các versions đang deployed theo workflow hỗ trợ nhiều versions, rồi cập nhật khi từng nhóm instance chuyển đổi.

## 13. Release và deployment không giống nhau

Pact Broker phân biệt thông tin version đã được **deployed** vào một environment với version đã được **released** cho người dùng/khách hàng triển khai theo mô hình phân phối phù hợp.

- **Deployment:** nhóm kiểm soát runtime environment và có thể quan sát version đang chạy.
- **Release:** artifact được công bố cho người khác sử dụng; tổ chức có thể không biết chính xác mọi runtime instance của khách hàng.

Nếu InventoryService là một ứng dụng SaaS do nhóm vận hành, ghi deployment theo môi trường như staging/production thường phù hợp. Nếu một SDK/service artifact được phát hành cho khách hàng tự triển khai, record release có thể phù hợp hơn.

Một rollback deployment không nhất thiết có nghĩa một release artifact cũ bị “thu hồi”. Tổ chức cần dùng đúng thao tác Broker cho mô hình phân phối, không dùng deployment record thay cho release record.

## 14. Provider verification không phải deployment record

Một provider version có thể verify tất cả Pact và chưa được triển khai. Ngược lại, một version có thể được triển khai do quy trình khẩn cấp nhưng chưa có đủ verification evidence.

| Sự kiện | Bằng chứng được tạo |
|---|---|
| Consumer Pact test PASS | Consumer tạo được Pact từ interaction thực |
| Provider verification PASS | Provider version đáp ứng Pact content đã xác minh |
| `can-i-deploy` PASS | Broker có đủ compatibility evidence theo môi trường/versions liên quan |
| Deployment thành công | Workload đã triển khai theo tiêu chí runtime |
| `record-deployment` | Broker được thông báo version đã deployed |
| Rollback thành công | Workload đã quay lại version cũ theo tiêu chí runtime |
| `record-undeployment` | Broker được thông báo version không còn deployed |

Không publish provider verification result PASS cho version cũ chỉ vì version đó đã chạy production trước đây. Không record deployment cho version mới chỉ vì verification PASS. Mỗi bước phải gắn với sự kiện thật.

## 15. Khi rollback làm thay đổi ma trận tương thích

Giả sử trước sự cố:

```text
OrderService O-110 requires Pact P7
InventoryService I-302 verifies P7 PASS
ShippingService S-210 requires event contract E4
InventoryService I-302 emits E4
```

Nhưng I-298 chỉ hỗ trợ Pact P6 và event E3. Rollback về I-298 có thể làm hệ thống quay lại trạng thái không tương thích với O-110/S-210.

Khi đó, các lựa chọn có thể là:

- Rollback consumer O-110 hoặc ShippingService S-210 về versions tương thích với I-298, nếu an toàn.
- Duy trì provider version mới và roll forward bằng hotfix.
- Triển khai một provider version trung gian giữ tương thích với cả consumer cũ và mới.
- Tạm chuyển traffic hoặc tắt feature mới theo cơ chế tương thích đã thiết kế.
- Chọn phương án phục hồi khác nếu data/event đã thay đổi không thể đảo ngược.

Pact Broker giúp phát hiện **contract compatibility**, nhưng quyết định ứng phó sự cố vẫn cần dữ liệu vận hành và nghiệp vụ. Một bản rollback an toàn phải tương thích với **những versions đang thực sự chạy**, không chỉ versions đã chạy ở thời điểm phát hành trước.

## 16. Rollback consumer cũng cần cập nhật records

Nếu OrderService O-110 được rollback về O-104, cần xác định:

- O-110 đã thực sự ngừng chạy chưa?
- Có pod/job/consumer group nào vẫn dùng O-110?
- O-104 có tương thích với InventoryService hiện tại không?
- Có message đã được publish bởi O-110 nhưng O-104 không hiểu không?
- Pact Broker có record O-110 và O-104 trong production hay không?

Sau khi O-104 thực sự được triển khai và O-110 không còn deployed, record version tương ứng:

```bash
pact-broker record-deployment \
  --pacticipant "OrderService" \
  --version "O-104" \
  --environment "production"

pact-broker record-undeployment \
  --pacticipant "OrderService" \
  --version "O-110" \
  --environment "production"
```

Không chỉ cập nhật provider records. Pact Broker theo dõi cả consumer và provider pacticipants; version nào đang deployed cũng có thể ảnh hưởng đến selectors và compatibility decisions.

## 17. Canary rollback và nhiều phiên bản thực sự đang chạy

Với canary, một phần traffic có thể vẫn đi tới version lỗi trong lúc rollback:

```text
Trước rollback:
  80% I-298
  20% I-302

Trong rollback:
  95% I-298
   5% I-302

Sau rollback:
  100% I-298
```

Nếu version I-302 còn nhận traffic, nó vẫn có thể gây lỗi. Không record undeployment quá sớm chỉ vì tỷ lệ traffic giảm. Phải xác nhận instance đã bị loại khỏi service/route và không còn worker background xử lý.

Với blue/green:

- Blue I-298 có thể đang nhận traffic.
- Green I-302 có thể đã được deploy nhưng chưa nhận traffic.
- Nếu switch traffic thất bại và quay lại blue, cần ghi nhận version theo định nghĩa deployment environment mà nhóm đã chọn.
- Nếu Broker environment được dùng để theo dõi **mọi version đã deploy**, green có thể vẫn được xem là deployed cho tới khi gỡ workload; nếu theo dõi active serving version, policy cần ghi rõ cách xử lý.

Không được để các pipeline hiểu khác nhau về “deployed”. Một nơi ghi mọi pod đã provision, nơi khác chỉ ghi version đang nhận traffic, sẽ làm ma trận Broker khó diễn giải.

## 18. Kiểm tra sau rollback: runtime và nghiệp vụ

Sau khi workload báo ready, chạy kiểm tra phù hợp:

**Health/readiness:** ứng dụng đã khởi động, dependency kết nối và instance được phép nhận traffic.

**Build identity:** endpoint/metadata runtime cho thấy đúng commit/image digest I-298 trên tất cả instance thuộc scope.

**Smoke tests:** các thao tác quan trọng như tạo reservation, đọc reservation, hủy reservation có hành vi đúng.

**Contract-sensitive flows:** gọi consumer/provider paths có liên quan tới Pact đã được xác minh của I-298.

**Message processing:** kiểm tra producer publish và consumer xử lý message cũ/mới, consumer lag và dead-letter queues.

**Data integrity:** kiểm tra database migration, số lượng bản ghi, trạng thái nghiệp vụ và không có dữ liệu mới bị mất.

**Observability:** error rate, latency, retries, restarts và business metrics đã trở lại ngưỡng.

Không cần mọi sự cố đều chạy lại toàn bộ test suite trước khi khôi phục. Nhưng tiêu chí tối thiểu phải được xác định trong runbook để biết khi nào rollback đủ điều kiện xem là hoàn tất và khi nào Broker record được cập nhật.

## 19. Ví dụ runbook cho InventoryService

Tình huống: sau khi triển khai I-302, tỷ lệ `5xx` tăng; bản trước I-298 được xác định là artifact ổn định.

### Giai đoạn A — Xác định

1. Mở incident và dừng rollout I-302.
2. Ghi nhận thời gian, deployment ID, image digest, commit SHA.
3. Quan sát tất cả replicas, workers và traffic để xác định versions thực tế.
4. Xác định consumer/provider versions đang chạy có phụ thuộc field hoặc event mới của I-302 không.
5. Kiểm tra migration đã chạy và event mới đã được publish chưa.

### Giai đoạn B — Đánh giá rollback

1. Xác minh image I-298 vẫn có trong registry và digest chính xác.
2. Kiểm tra I-298 có đọc được schema/database hiện tại không.
3. Kiểm tra I-298 có tương thích với OrderService/ShippingService versions đang deployed không.
4. Chạy `can-i-deploy` cho I-298 vào production nếu dữ liệu Broker đủ.
5. Nếu compatibility/data chưa rõ, quyết định roll forward hoặc phương án phối hợp khác theo incident policy.

### Giai đoạn C — Thực hiện

1. Cập nhật GitOps/Helm/deployment source về artifact I-298.
2. Chờ controller triển khai.
3. Xác minh tất cả replicas thực sự chạy digest I-298.
4. Xác minh traffic đã rời I-302.
5. Chạy smoke tests và kiểm tra error/latency.
6. Xác nhận message consumers và background jobs không còn dùng version mới ngoài ý muốn.

### Giai đoạn D — Đồng bộ Broker

1. Xác nhận actual version I-298 là version được xem là deployed.
2. Record I-298 deployed vào production.
3. Record undeployment I-302 khi I-302 không còn deployed theo policy.
4. Kiểm tra Broker hiển thị version/environment phù hợp.
5. Chạy lại compatibility checks liên quan cho các bản deploy tiếp theo.

### Giai đoạn E — Đóng incident

- Lưu lại version trước/sau, image digest và thời gian.
- Ghi lý do rollback, Pact mismatch nếu có, migration/event impact.
- Tạo issue sửa lỗi và kế hoạch verify trên branch.
- Giữ lại artifact và logs cần thiết đã loại bỏ secrets.
- Theo dõi môi trường sau rollback trong khoảng thời gian quy định.

## 20. Lệnh minh họa: kiểm tra, rollback và record

Các lệnh sau chỉ mô tả ý tưởng; placeholder cần thay bằng giá trị đã xác minh trong môi trường thực.

**1. Kiểm tra version hiện tại trong Pact Broker:**

```bash
pact-broker describe-version \
  --pacticipant "InventoryService" \
  --version "I-302"
```

**2. Kiểm tra compatibility của version rollback:**

```bash
pact-broker can-i-deploy \
  --pacticipant "InventoryService" \
  --version "I-298" \
  --to-environment "production"
```

**3. Rollback workload** bằng cơ chế của nền tảng. Ví dụ Kubernetes nếu không dùng GitOps hoặc đã phối hợp với GitOps source:

```bash
kubectl rollout undo deployment/inventory-service \
  -n production

kubectl rollout status deployment/inventory-service \
  -n production
```

Lệnh `rollout undo` dựa vào lịch sử ReplicaSet và không thay thế kiểm tra image digest/commit. Trong GitOps, cần cập nhật source of truth để controller không triển khai lại version lỗi.

**4. Sau khi actual runtime xác nhận I-298:**

```bash
pact-broker record-deployment \
  --pacticipant "InventoryService" \
  --version "I-298" \
  --environment "production"
```

**5. Khi I-302 thực sự không còn deployed:**

```bash
pact-broker record-undeployment \
  --pacticipant "InventoryService" \
  --version "I-302" \
  --environment "production"
```

**6. Xác minh lại thông tin môi trường** bằng Broker UI/API hoặc lệnh mô tả environment/version phù hợp với CLI version đang cài. Không suy ra record đã đúng chỉ vì lệnh trả exit code 0; kiểm tra dữ liệu được lưu và đối chiếu với runtime.

## 21. Tự động hóa record mà không ghi nhận sai

Có thể tích hợp Pact Broker commands vào deployment pipeline. Nhưng điều kiện chạy phải dựa trên **bằng chứng rollout**, không chỉ trạng thái job đã gửi lệnh deploy.

Một logic khái quát:

```text
deploy(version):
  verify can-i-deploy(version, target environment)
  deploy workload
  wait for rollout
  inspect actual running instances
  run health and smoke checks

  if actual state is stable and matches version:
      record-deployment(version)
      record-undeployment(old versions no longer running)
  else:
      do not claim deployment success
      trigger recovery/incident path
```

Với rollback:

```text
rollback(targetVersion):
  verify target artifact and compatibility
  restore targetVersion in deployment source
  wait for runtime transition
  inspect all active instances and traffic

  if actual state is targetVersion:
      record-deployment(targetVersion)
      record-undeployment(failed versions no longer running)
  else:
      report partial/mixed state
      keep records aligned with observed deployment policy
```

Các hàm `record-deployment` và `record-undeployment` phải xử lý retry idempotent theo khả năng CLI/API. Nếu job timeout sau khi lệnh Broker đã thành công nhưng trước khi nhận response, cần đọc lại Broker state trước khi chạy lại hoặc kết luận thất bại. Tránh cập nhật record bằng một version lấy từ biến pipeline cũ sau khi rollback thủ công.

### 21.1. Tách quyền deploy và quyền record

Deployment controller có quyền thay đổi workload. Broker token có quyền ghi deployment metadata. Có thể dùng hai identities hoặc một job có scope phù hợp; tránh cấp token admin toàn Broker cho mọi application container.

Credential nên:

- Được lấy từ secret manager/CI secret store.
- Có quyền đúng pacticipant/environment nếu Broker hỗ trợ phân quyền tương ứng.
- Không được ghi vào logs.
- Có rotation/revocation.
- Không nằm trong Pact artifact hoặc image layer.

## 22. Rollback khi nhiều ứng dụng được triển khai cùng đợt

Một release có thể nâng cấp cả OrderService và InventoryService. Nếu sự cố phát sinh, rollback riêng InventoryService có thể không đủ.

Ví dụ:

```text
Before release:
  OrderService O-104
  InventoryService I-298

After release:
  OrderService O-110
  InventoryService I-302

Rollback only InventoryService:
  OrderService O-110
  InventoryService I-298
```

Nếu O-110 yêu cầu Pact P7 mà I-298 chưa đáp ứng, trạng thái sau rollback vẫn không tương thích. Cần có **rollback plan theo cặp hoặc theo thứ tự**:

- Rollback cả hai service về O-104/I-298 nếu an toàn.
- Hoặc giữ I-302 và roll forward bằng hotfix.
- Hoặc triển khai provider trung gian đáp ứng cả consumer cũ và mới.
- Hoặc disable feature ở consumer nếu có feature flag được thiết kế tương thích.

Pact Broker có thể giúp đánh giá từng version với các versions liên quan, nhưng không tự chọn chiến lược rollback nhiều service. Incident commander/owner của các service phải phối hợp.

## 23. Những lỗi thường gặp khi ghi lại version sau rollback

| Lỗi | Hậu quả | Cách tránh |
|---|---|---|
| Record version cũ ngay khi bắt đầu rollback | Broker báo version chưa thực sự chạy | Chờ actual runtime xác nhận |
| Chỉ sửa manifest Git nhưng không quan sát pods | Desired state đúng, runtime còn version lỗi | Đọc image digest và build identity từng instance |
| Quên undeploy version lỗi | Broker nghĩ version lỗi vẫn đang chạy | Ghi undeployment sau khi version không còn deployed |
| Undeploy quá sớm trong canary | Bỏ sót version còn nhận traffic | Xác minh route/instances trước |
| Dùng tag trôi nổi như `latest` | Không biết binary thực sự | Dùng commit SHA/digest bất biến |
| Ghi release string khác version đã publish Pact | Broker không nối được evidence | Dùng một application version convention |
| Rollback binary sau destructive migration | App cũ không đọc được database | Kiểm tra expand-contract/backup/restore |
| Bỏ qua consumer đã nâng cấp | Provider cũ phá vỡ contract hiện tại | can-i-deploy và compatibility matrix |
| Chỉ kiểm tra health endpoint | API nghiệp vụ/message vẫn lỗi | Smoke, contract-sensitive và data checks |
| Coi record-deployment là rollback | Không có workload nào thay đổi | Thực hiện deployment bằng platform controller |
| Ghi deployment khi CI job chỉ gửi request | Broker không phản ánh actual result | Chờ rollout và quan sát runtime |
| Không xử lý version đang chạy song song | Environment record thiếu hoặc sai | Ghi nhận mọi version theo deployment policy |
| Không cập nhật Broker sau rollback thủ công | can-i-deploy dựa trên trạng thái cũ | Incident runbook có bước record bắt buộc |
| Record một PASS giả cho version cũ | Compatibility evidence sai | Chỉ publish verification result từ verifier thật |

## 24. Kiểm tra sau khi cập nhật Pact Broker

Sau rollback, cần xác nhận ba lớp dữ liệu:

**Runtime:**

- Các pods/instances có đúng image digest và build identity không?
- Có worker hoặc consumer group nào vẫn chạy version lỗi không?
- Traffic có còn đi tới version đã rollback không?
- Health và smoke tests có đạt không?

**Pact Broker:**

- Pacticipant có đúng tên không?
- Application version được record có trùng version runtime không?
- Environment đúng là production/staging tương ứng không?
- Version không còn chạy đã được undeploy theo policy chưa?
- Có nhiều versions đang chạy mà record chỉ còn một version không?
- Verification results vẫn gắn đúng provider version/content không?

**Compatibility:**

- Version rollback có đáp ứng consumer versions hiện đang deployed không?
- Consumer rollback có đáp ứng provider versions hiện tại không?
- Các Pact mới pending/WIP có còn fail không?
- Có thiếu verification evidence cho các cặp version không?
- `can-i-deploy` cho lần triển khai tiếp theo có dùng đúng environment state không?

Đừng cố làm cho Broker matrix “đẹp” bằng cách xóa lịch sử hoặc publish verification result giả. Mục đích là giữ một bản ghi trung thực để quyết định tiếp theo có cơ sở.

## 25. Bài thực hành: cập nhật environment sau rollback

Giả sử ban đầu:

```text
Pact Broker / production:
  OrderService O-110
  InventoryService I-302
  ShippingService S-210

Runtime:
  OrderService O-110
  InventoryService I-302 (5 pods)
  ShippingService S-210
```

InventoryService I-302 có lỗi tăng 5xx. Nhóm quyết định rollback về I-298.

**Câu 1 — Ngay sau khi gửi lệnh rollback, Broker nên ghi I-298 deployed chưa?**

Chưa. Lệnh đã gửi không chứng minh pod đã chạy I-298 hoặc traffic đã chuyển. Chờ quan sát rollout và runtime.

**Câu 2 — Trong lúc rollout có 3 pods I-302 và 2 pods I-298, ghi nhận gì?**

Theo policy environment, phản ánh cả hai versions nếu cả hai đang được xem là deployed. Không undeploy I-302 khi nó vẫn hoạt động.

**Câu 3 — Sau khi 5 pods đều chạy I-298 và I-302 không còn traffic, làm gì?**

Record I-298 deployed; record undeployment I-302 theo workflow. Kiểm tra Broker state sau cập nhật.

**Câu 4 — can-i-deploy I-298 báo FAIL với OrderService O-110. Có thể bỏ qua vì I-298 từng chạy tốt không?**

Không. O-110 có thể đã thay đổi contract trong thời gian I-302 được triển khai. Phải rollback consumer, roll forward provider hoặc phối hợp version khác.

**Câu 5 — I-298 đọc không được database schema mới. Pact Broker có thể giải quyết không?**

Không. Pact Broker kiểm tra contract evidence; cần đánh giá database migration và data recovery riêng. Nếu schema không tương thích, rollback binary có thể không an toàn.

**Câu 6 — I-302 chưa từng được record-deployment vì rollout thất bại giữa chừng. Có cần record-undeployment I-302 không?**

Không tự động. Kiểm tra Broker state; chỉ undeploy một deployment record thực sự tồn tại và version thực sự không còn deployed theo policy.

**Câu 7 — Sau khi rollback, có cần tạo application version mới tên I-298-rollback không?**

Không nếu chạy lại đúng artifact I-298. Giữ application version bất biến; deployment history thể hiện sự kiện triển khai lại.

## 26. Checklist rollback và record version thực tế

- [ ] Ghi nhận provider/consumer pacticipant và application version gây sự cố.
- [ ] Xác định actual runtime version bằng commit/build identity và image digest.
- [ ] Dừng hoặc giới hạn rollout trước khi quyết định rollback.
- [ ] Xác minh artifact rollback còn tồn tại và đúng digest.
- [ ] Kiểm tra `can-i-deploy` cho version rollback vào environment đích nếu có dữ liệu phù hợp.
- [ ] Đánh giá các consumer/provider versions đang deployed/released.
- [ ] Kiểm tra database migrations và khả năng tương thích code cũ.
- [ ] Kiểm tra event/message đã publish, retention, outbox và replay.
- [ ] Cập nhật source of truth của GitOps/Helm/deployment controller.
- [ ] Xác nhận actual runtime sau rollback, không chỉ desired manifest.
- [ ] Kiểm tra tất cả pods, workers, canary/blue-green instances và traffic.
- [ ] Chạy readiness, smoke, data integrity và contract-sensitive checks.
- [ ] Record version thực sự deployed bằng đúng pacticipant/version/environment.
- [ ] Record undeployment cho version không còn chạy, đúng thời điểm và policy.
- [ ] Nếu nhiều versions cùng hoạt động, phản ánh đầy đủ trạng thái đó.
- [ ] Không dùng `latest`, branch hoặc environment làm application version.
- [ ] Không tạo version mới giả khi chỉ triển khai lại cùng artifact.
- [ ] Không ghi verification PASS thủ công để làm ma trận xanh.
- [ ] Kiểm tra Pact Broker state sau khi cập nhật.
- [ ] Chạy compatibility gate cho các lần deploy tiếp theo.
- [ ] Ghi lại incident, thời điểm rollback, digest, version và bằng chứng runtime.
- [ ] Thu hồi/giới hạn credentials dùng trong incident và bảo vệ logs khỏi secrets.

**Kết luận:** rollback chỉ hoàn tất khi **workload đã thực sự chạy phiên bản được khôi phục**, dữ liệu và các service liên quan vẫn tương thích, và các deployment records phản ánh đúng trạng thái môi trường. Pact Broker không thực hiện rollback thay nền tảng triển khai; nó lưu nhận diện phiên bản và bằng chứng tương thích để những quyết định tiếp theo không dựa trên trạng thái cũ. Hãy dùng version bất biến, quan sát image/build identity của mọi instance, kiểm tra compatibility trước rollback và chỉ record deployment/undeployment sau khi actual state được xác nhận.
