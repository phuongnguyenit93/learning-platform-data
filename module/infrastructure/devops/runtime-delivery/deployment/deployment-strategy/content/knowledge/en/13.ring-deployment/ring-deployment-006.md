# Giữ phiên bản nhất quán trong một nhóm có phụ thuộc chặt

> **Chương:** Triển khai theo vòng  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao các thành phần phụ thuộc chặt cần được phát hành như một nhóm phiên bản có kiểm soát.
2. Phân biệt **nhóm phụ thuộc (coupling group)** với **vòng phát hành (deployment ring)**.
3. Xác định các hợp đồng API, schema, message, event và cấu hình có thể bị phá vỡ khi các thành phần chạy lệch phiên bản.
4. Thiết kế release bundle/version manifest để ghi rõ tổ hợp phiên bản tương thích.
5. Chọn thứ tự triển khai, cơ chế giữ tương thích và điều kiện promotion cho từng vòng.
6. Phối hợp Rolling Update, Blue-Green, Canary hoặc orchestration pipeline để giữ nhóm dịch vụ ở trạng thái nhất quán.
7. Lập kế hoạch pause, rollback và forward fix khi một thành phần trong nhóm gặp lỗi.

## 1. Vì sao phải giữ phiên bản nhất quán trong nhóm phụ thuộc chặt?

Một hệ thống thường gồm nhiều dịch vụ, worker, API gateway, thư viện dùng chung và thành phần dữ liệu. Một số thành phần có thể triển khai độc lập vì giao tiếp qua hợp đồng ổn định. Những thành phần khác lại phụ thuộc trực tiếp vào cấu trúc dữ liệu, giao thức nội bộ hoặc thứ tự xử lý của nhau.

Ví dụ, một luồng đặt hàng gồm:

- **Order API:** nhận yêu cầu và tạo đơn.
- **Pricing service:** tính giá và chiết khấu.
- **Inventory service:** giữ hoặc trừ tồn kho.
- **Payment adapter:** khởi tạo thanh toán.
- **Order worker:** xử lý sự kiện và cập nhật trạng thái đơn.

Một release thay đổi cách Order API gửi event, Pricing service thay đổi cấu trúc kết quả và Order worker thay đổi cách đọc event. Nếu chỉ triển khai một thành phần mà không kiểm tra các thành phần còn lại, hệ thống có thể rơi vào trạng thái không tương thích:

- API mới gửi trường bắt buộc mà worker cũ không hiểu.
- Worker mới giả định event đã có trường mà producer cũ chưa phát.
- Pricing service mới trả cấu trúc tiền tệ khác, nhưng Order API cũ vẫn đọc kiểu cũ.
- Một dịch vụ ghi schema mới trong khi dịch vụ khác chỉ hỗ trợ schema cũ.
- Các phiên bản khác nhau dùng chung cache key nhưng serialize dữ liệu theo format khác nhau.

Trong nhóm phụ thuộc chặt, việc một Pod riêng lẻ Ready không chứng minh toàn bộ nghiệp vụ hoạt động đúng. Cần kiểm tra **tổ hợp phiên bản của cả nhóm**.

**Mục tiêu không phải ép mọi dịch vụ trong hệ thống dùng cùng một version number.** Mục tiêu là bảo đảm các thành phần trong một nhóm có hợp đồng tương thích và được phát hành theo một tổ hợp đã kiểm chứng.

## 2. Phân biệt deployment ring và coupling group

Hai khái niệm này có liên quan nhưng giải quyết hai bài toán khác nhau.

### 2.1. Deployment ring: phát hành cho ai hoặc ở phạm vi nào trước?

Ring là một vòng/nhóm triển khai theo phạm vi tiếp xúc. Một mô hình thường gặp:

1. **Ring 0 — nội bộ:** môi trường test, nhân viên nội bộ hoặc traffic synthetic.
2. **Ring 1 — pilot:** một số tenant, cluster, region hoặc workload được chọn.
3. **Ring 2 — mở rộng:** nhiều tenant/region/workload hơn.
4. **Ring 3 — đại trà:** toàn bộ phạm vi production.

Mỗi ring có điều kiện vào, cửa sổ quan sát, tiêu chí promotion và điều kiện dừng riêng. Ring sau chỉ được mở rộng khi bằng chứng ở ring trước đạt yêu cầu.

### 2.2. Coupling group: những thành phần nào phải tương thích với nhau?

Coupling group là tập dịch vụ hoặc thành phần có quan hệ phụ thuộc đủ chặt để thay đổi một thành phần có thể làm thành phần khác lỗi nếu tổ hợp version không tương thích.

Ví dụ:

- Producer và consumer của cùng event schema.
- API và SDK nội bộ được cập nhật cùng hợp đồng.
- Frontend và backend có thay đổi protocol không tương thích ngược.
- Scheduler và worker dùng chung format job.
- Control service và agent phụ thuộc cùng protocol/config schema.

Một coupling group có thể được phát hành qua nhiều ring. Trong từng ring, nhóm cần giữ tổ hợp phiên bản đã được kiểm thử.

### 2.3. Hai chiều kết hợp

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Deployment ring | Phát hành ở phạm vi nào trước? | Nội bộ → pilot tenant → nhiều tenant → toàn bộ |
| Coupling group | Những thành phần nào phải tương thích cùng nhau? | Order API + event producer + worker |
| Release bundle | Tổ hợp phiên bản nào được phê duyệt? | order-api 3.8, pricing 2.4, worker 5.1 |
| Promotion gate | Khi nào được mở ring tiếp theo? | Contract test, business metrics, error/latency đạt |

Sơ đồ:

```mermaid
flowchart TD
    A[Release bundle đã kiểm thử] --> B[Ring 0: nội bộ]
    B --> C{Cả coupling group đạt?}
    C -->|Không| X[Pause / sửa / rollback]
    C -->|Có| D[Ring 1: pilot]
    D --> E{Health và nghiệp vụ đạt?}
    E -->|Không| X
    E -->|Có| F[Ring 2: mở rộng]
    F --> G{Đủ điều kiện promotion?}
    G -->|Không| X
    G -->|Có| H[Ring 3: đại trà]
    H --> I[Theo dõi sau phát hành]
```

Ở mỗi ring, các thành phần trong release bundle phải được triển khai theo thứ tự và trạng thái tương thích đã định nghĩa. Không nên hiểu ring là một nhóm Pod cùng tên hoặc một replica set.

## 3. Khi nào một nhóm được xem là phụ thuộc chặt?

Không phải mọi service-to-service call đều tạo thành coupling group. Nếu mọi dịch vụ đều bị gộp vào một nhóm, release sẽ chậm, khó rollback và tăng blast radius. Cần xác định coupling dựa trên hợp đồng và khả năng chạy lệch version.

### 3.1. Dấu hiệu phụ thuộc chặt

Một nhóm có thể cần quản lý version cùng nhau khi:

- Hai thành phần dùng chung schema hoặc cấu trúc dữ liệu không tương thích ngược.
- Producer phát message mà consumer chỉ hiểu một version cụ thể.
- Client/server thay đổi protocol hoặc field bắt buộc cùng lúc.
- Một thành phần thay đổi thứ tự gọi hoặc giả định trạng thái của thành phần kia.
- Shared library thay đổi ABI/API mà nhiều service phải nâng cấp đồng bộ.
- Cache key/serialization format dùng chung thay đổi.
- Workflow phân tán có bước ghi dữ liệu mà bước sau phụ thuộc cấu trúc mới.
- Một release yêu cầu migration, controller và worker cùng đạt một trạng thái nhất định.

### 3.2. Kiểm tra khả năng tương thích trước khi gom nhóm

Hãy thử trả lời các câu hỏi:

1. Phiên bản cũ của A có thể gọi phiên bản mới của B không?
2. Phiên bản mới của A có thể gọi phiên bản cũ của B không?
3. Producer cũ và mới có thể cùng ghi message mà consumer hiện tại đọc được không?
4. Consumer mới có thể đọc message đang tồn tại trong queue từ trước không?
5. Code cũ có thể đọc dữ liệu được code mới ghi không?
6. Nếu một thành phần rollback, các thành phần còn lại có tiếp tục hoạt động không?
7. Có thể dùng adapter, versioned endpoint hoặc expand-contract để nới lỏng coupling không?

Nếu hai hướng chạy lệch version đều được kiểm chứng an toàn, có thể triển khai độc lập hơn. Nếu chỉ một tổ hợp cụ thể hoạt động, cần release bundle hoặc điều phối chặt.

### 3.3. Bản đồ coupling

Ví dụ ma trận cho luồng đơn hàng:

| Thành phần | Order API | Pricing | Inventory | Payment adapter | Order worker |
|---|---|---|---|---|---|
| Order API | — | API contract | API contract | Payment contract | Event schema |
| Pricing | API contract | — | Có thể không phụ thuộc | Không trực tiếp | Pricing result schema |
| Inventory | API contract | API contract | — | Không trực tiếp | Inventory event |
| Payment adapter | Payment contract | Có thể nhận amount | Không trực tiếp | — | Payment event |
| Order worker | Event schema | Result schema | Inventory event | Payment event | — |

Bảng này là ví dụ cách ghi nhận hợp đồng, không phải khẳng định mọi hệ thống có cùng topology. Cần dựa trên dependency graph, trace, schema registry, repository ownership và kiểm thử contract thực tế.

## 4. Quản lý tổ hợp phiên bản bằng release bundle

### 4.1. Ghi rõ version set đã kiểm chứng

Một release bundle định danh tất cả artifact và cấu hình cần phối hợp cho một nhóm:

```yaml
apiVersion: delivery.example.com/v1
kind: ReleaseBundle
metadata:
  name: order-flow-2026-11-30
spec:
  components:
    order-api:
      image: registry.example.com/order-api@sha256:1111111111111111111111111111111111111111111111111111111111111111
    pricing:
      image: registry.example.com/pricing@sha256:2222222222222222222222222222222222222222222222222222222222222222
    inventory:
      image: registry.example.com/inventory@sha256:3333333333333333333333333333333333333333333333333333333333333333
    payment-adapter:
      image: registry.example.com/payment-adapter@sha256:4444444444444444444444444444444444444444444444444444444444444444
    order-worker:
      image: registry.example.com/order-worker@sha256:5555555555555555555555555555555555555555555555555555555555555555
  contracts:
    order-event: v3
    pricing-response: v2
    payment-command: v1
  migration:
    target: order-schema-v12
```

Đây là cấu trúc minh họa để mô tả ý tưởng, không phải Kubernetes API chuẩn có sẵn. Một hệ thống có thể lưu release bundle trong Git, artifact repository, pipeline metadata hoặc custom resource do tổ chức tự xây dựng.

Điều cần giữ:

- Artifact được định danh bằng digest bất biến.
- Contract/schema version được ghi rõ.
- Migration version có trạng thái và thứ tự.
- Mỗi component có owner.
- Ring hiện tại và promotion state được ghi lại.
- Tổ hợp trước đó có thể tái triển khai nếu rollback cần thiết.

### 4.2. Tránh dùng tag có thể thay đổi

Không nên lưu một tag như `latest` làm bằng chứng release bundle. Tag có thể trỏ tới image khác ở lần pull sau.

Ưu tiên image digest và release metadata bất biến để biết chính xác tổ hợp nào đã được test và đang chạy ở từng ring.

### 4.3. Version manifest và trạng thái thực tế

Release manifest mô tả trạng thái mong muốn. Cần đối chiếu với trạng thái thực tế:

- Deployment image digest.
- ReplicaSet revision.
- Pod template hash.
- ConfigMap/Secret reference hoặc config revision.
- Schema/migration version.
- Feature flag revision.
- Message schema version đang được producer/consumer dùng.

Nếu một service tự được deploy ngoài pipeline bundle, ring có thể vô tình chạy tổ hợp chưa được kiểm chứng. Audit và drift detection giúp phát hiện trường hợp này.

## 5. Giữ tương thích khi các phiên bản cùng tồn tại

Ngay cả khi nhóm được triển khai theo bundle, các thành phần thường không đổi version trong cùng một mili giây. Trong thời gian rollout, một phần instance cũ và mới vẫn cùng hoạt động. Vì vậy cần thiết kế compatibility.

### 5.1. API contract

Các nguyên tắc an toàn:

- Thêm field tùy chọn trước khi yêu cầu consumer sử dụng.
- Consumer bỏ qua field không biết nếu hợp đồng cho phép.
- Không đổi kiểu dữ liệu hoặc ý nghĩa field hiện hữu mà không version hóa.
- Không đổi enum theo cách consumer cũ không xử lý được.
- Duy trì endpoint/version cũ trong thời gian chuyển đổi.
- Kiểm thử contract giữa các cặp version sẽ cùng tồn tại.

Ví dụ:

- API v1 trả `total` là số nguyên theo đơn vị cents.
- API v2 trả `amount` dạng object gồm `value` và `currency`.
- Nếu Order API cũ chỉ đọc `total`, không thể chuyển toàn bộ Pricing service sang v2 trước khi consumer tương thích.

Có thể dùng adapter hoặc versioned endpoint để hai bên chuyển đổi theo pha.

### 5.2. Event và message schema

Producer/consumer có thể chạy nhiều version trong cùng thời gian. Cần xác định schema compatibility:

- Backward compatibility: consumer mới đọc được message cũ.
- Forward compatibility: consumer cũ đọc được message mới.
- Full compatibility: hỗ trợ cả hai chiều trong giới hạn được định nghĩa.

Tên gọi và quy tắc chính xác tùy schema format/registry. Không giả định một schema thay đổi nhỏ luôn tương thích.

Các câu hỏi bắt buộc:

- Consumer có bỏ qua field không biết không?
- Field mới có optional/default không?
- Enum mới có khiến consumer cũ crash không?
- Message đã nằm trong queue bao lâu?
- Có thể replay message cũ sau khi release không?
- Dead-letter queue có lưu payload của version trước không?

### 5.3. Database schema: expand-contract

Database là điểm dễ làm rollback khó nhất vì dữ liệu tồn tại lâu hơn Pod.

Mẫu triển khai an toàn:

1. **Expand:** thêm cột/bảng/index mới mà code cũ vẫn hoạt động.
2. **Dual compatibility:** code mới đọc được dạng cũ và mới; nếu cần, ghi song song có kiểm soát.
3. **Backfill:** chuyển dữ liệu cũ theo batch, có checkpoint và khả năng tiếp tục.
4. **Switch:** chuyển read/write sang cấu trúc mới sau khi xác minh.
5. **Contract:** chỉ xóa field/format cũ sau khi hết cửa sổ rollback và không còn consumer phụ thuộc.

Không gộp bước xóa schema cũ vào cùng release đầu tiên nếu cần giữ khả năng rollback.

### 5.4. Cache và shared state

Nếu các phiên bản dùng chung cache:

- Version hóa cache key hoặc serialization format khi cấu trúc thay đổi.
- Không để code mới ghi object mà code cũ deserialize không được.
- Có TTL/eviction hoặc kế hoạch invalidation.
- Xem xét rolling restart và cache warm-up.
- Kiểm tra lock/distributed coordination giữa version cũ và mới.

### 5.5. Feature flag và cấu hình

Feature flag có thể giúp điều phối thời điểm bật code path mới, nhưng phải:

- Giữ giá trị nhất quán trong nhóm có cùng contract.
- Có default an toàn nếu flag service mất kết nối.
- Ghi revision của flag trong release record.
- Không bật code path mới trước khi tất cả consumer liên quan tương thích.
- Có thể tắt tính năng mà không để lại dữ liệu không đọc được.

Không dùng flag để che giấu một incompatibility không thể rollback. Nếu code mới đã ghi schema mà code cũ không đọc được, tắt flag không tự khôi phục dữ liệu.

## 6. Chọn thứ tự triển khai trong coupling group

Không phải mọi thành phần phải được khởi động cùng lúc. Thứ tự nên dựa trên quan hệ producer/consumer, compatibility và trạng thái dữ liệu.

### 6.1. Nguyên tắc consumer-first khi mở rộng schema

Nếu consumer mới có thể đọc cả message cũ và mới, nhưng producer mới sẽ bắt đầu phát message mới, thứ tự thường an toàn là:

1. Deploy consumer mới có khả năng đọc cả hai schema.
2. Xác minh consumer mới xử lý message cũ bình thường.
3. Deploy producer mới bắt đầu phát schema mới.
4. Theo dõi consumer lag, error và DLQ.
5. Chỉ bỏ hỗ trợ schema cũ khi queue đã hết message cũ và cửa sổ rollback đã kết thúc.

### 6.2. Khi cần producer-first

Một số thay đổi có thể yêu cầu producer tạo dữ liệu/field bổ sung trước, nhưng chỉ an toàn nếu consumer cũ bỏ qua field mới và schema tương thích forward.

Thứ tự khi đó:

1. Xác minh consumer cũ chịu được field/message mới.
2. Deploy producer bổ sung field optional, giữ nguyên field cũ.
3. Xác minh không có consumer nào lỗi.
4. Deploy consumer mới bắt đầu dùng field bổ sung.
5. Sau thời gian tương thích, mới xem xét bỏ field cũ.

Không chọn consumer-first hay producer-first theo thói quen. Hãy chọn theo contract compatibility đã test.

### 6.3. Khi các version không thể cùng tồn tại

Nếu không thể duy trì tương thích giữa version cũ và mới, có các lựa chọn:

- Blue-Green ở cấp nhóm, chuyển traffic đồng thời khi cả nhóm mới đã sẵn sàng.
- Tạm dừng một luồng ghi hoặc đưa hệ thống vào maintenance window nếu nghiệp vụ cho phép.
- Dùng adapter/translation layer để tạo khoảng tương thích.
- Chia release thành các bước expand/contract để loại bỏ yêu cầu cutover nguyên khối.

Một nhóm không tương thích không nên được rolling từng service tùy tiện nếu trạng thái trung gian có thể làm hỏng dữ liệu hoặc giao dịch.

## 7. Triển khai nhóm phiên bản nhất quán qua các ring

### 7.1. Cùng release bundle, khác phạm vi ring

Ví dụ một release bundle gồm 5 component. Mỗi ring triển khai cùng bộ digest đã kiểm thử, nhưng traffic/audience khác nhau:

| Ring | Phạm vi | Bundle | Điều kiện promotion |
|---|---|---|---|
| Ring 0 | Test nội bộ và synthetic | Bundle R42 | Contract, integration, migration test |
| Ring 1 | Một nhóm tenant pilot | Bundle R42 | Business flow, error, latency, data integrity |
| Ring 2 | Một số region/tenant bổ sung | Bundle R42 | Capacity, dependency và compatibility |
| Ring 3 | Toàn bộ production | Bundle R42 | Tất cả guardrail đạt và owner phê duyệt |

Không rebuild từng component giữa các ring. Promote cùng digest và cùng release bundle để kết quả kiểm thử còn ý nghĩa.

Nếu có cấu hình theo ring, hãy ghi rõ revision cấu hình riêng. Tổ hợp version nhất quán không có nghĩa mọi ring phải dùng cùng endpoint, replica count hoặc secret.

### 7.2. Gate ở cấp component và cấp nhóm

Cần hai lớp kiểm tra:

**Component-level gate**

- Pod/instance Ready và Available.
- Probe và restart ổn định.
- Image digest đúng.
- Resource và dependency health đạt.

**Group-level gate**

- API/contract giữa các service hoạt động.
- Event/message được producer và consumer hiểu đúng.
- Workflow end-to-end hoàn tất.
- Database state và migration tương thích.
- Không có duplicate/lost side effect.
- Business metrics của toàn luồng đạt.

Chỉ component-level gate là chưa đủ cho coupling group. Một Pricing Pod Ready vẫn có thể trả kết quả khiến Order API không xử lý được.

### 7.3. Không promotion khi nhóm đang ở trạng thái nửa vời

Ví dụ release bundle R42 có 5 component:

- Order API đã lên R42.
- Pricing vẫn R41.
- Worker đã lên R42.
- Inventory chưa cập nhật.

Nếu đây là tổ hợp chưa được chứng minh tương thích, không mở traffic sang ring tiếp theo. Hãy giữ ring hiện tại ở mức an toàn, hoàn tất nhóm theo kế hoạch hoặc rollback các thành phần đã đổi.

Một số release có thể chấp nhận version skew có giới hạn. Khi đó phải ghi rõ ma trận tương thích và thời gian tối đa cho trạng thái skew; không tự xem “Pod đều Ready” là bằng chứng.

## 8. Ví dụ Kubernetes: quản lý bundle và rollout nhiều Deployment

### 8.1. Các Deployment dùng digest của cùng release bundle

Ví dụ rút gọn cho hai thành phần:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
        release-bundle: order-flow-r42
    spec:
      containers:
        - name: api
          image: registry.example.com/order-api@sha256:1111111111111111111111111111111111111111111111111111111111111111
          env:
            - name: RELEASE_BUNDLE
              value: order-flow-r42
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-worker
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-worker
  template:
    metadata:
      labels:
        app: order-worker
        release-bundle: order-flow-r42
    spec:
      containers:
        - name: worker
          image: registry.example.com/order-worker@sha256:2222222222222222222222222222222222222222222222222222222222222222
          env:
            - name: RELEASE_BUNDLE
              value: order-flow-r42
```

Các digest và bundle ID chỉ là minh họa. Release pipeline cần sinh giá trị thực từ artifact đã được phê duyệt.

Label release-bundle giúp quan sát Pod thuộc bundle nào; nó không tự điều phối hai Deployment thành một transaction. Kubernetes Deployment controller quản lý từng Deployment độc lập.

### 8.2. Thứ tự rollout bằng pipeline

Một pipeline có thể triển khai theo dependency graph:

```text
verify_bundle(R42)
deploy(order_worker, R42)
wait_ready(order_worker)
run_contract_tests(order_api_old, order_worker_new)

deploy(order_api, R42)
wait_ready(order_api)
run_end_to_end_tests(order_api, order_worker)

if group_health_and_business_metrics_pass:
    promote_ring(R42, next_ring)
else:
    pause_ring(R42)
```

Đây là pseudocode mô tả orchestration. Cần dùng pipeline engine hoặc rollout controller thực tế để thực thi, lưu trạng thái và retry an toàn.

### 8.3. Kiểm tra trạng thái từng component

```bash
kubectl get deployments -n production -l release-bundle=order-flow-r42
kubectl get pods -n production -l release-bundle=order-flow-r42 -o wide
kubectl rollout status deployment/order-worker -n production --timeout=10m
kubectl rollout status deployment/order-api -n production --timeout=10m
```

Label selector chỉ tìm resource có label đó; không thay thế việc xác minh digest, config revision và schema version. Kiểm tra từng component cùng group-level tests.

### 8.4. Vì sao không dùng một lệnh apply như atomic deployment?

Một lệnh apply có thể gửi nhiều resource tới API server, nhưng Kubernetes không cung cấp transaction nguyên tử cho nhiều Deployment. Các controller reconcile độc lập; một Deployment có thể thành công trong khi Deployment khác thất bại.

Vì vậy, release group cần orchestration có trạng thái:

- Theo dõi từng component.
- Chờ readiness và group-level tests.
- Dừng bước kế tiếp khi dependency chưa đạt.
- Ghi lại bundle và revision.
- Xác định hành động phục hồi khi một component lỗi.

## 9. Theo dõi nhất quán phiên bản trong production

### 9.1. Release inventory

Cần có một nơi truy vấn được:

- Bundle ID đang chạy ở mỗi ring.
- Digest của từng component.
- Config/feature flag revision.
- Database migration/schema version.
- Producer/consumer schema version.
- Thời điểm deploy và owner.
- Trạng thái rollout và checkpoint.
- Sai khác được chấp nhận và thời hạn của chúng.

### 9.2. Metrics ở cấp nhóm

Ngoài health của từng service, theo dõi:

| Nhóm tín hiệu | Ví dụ |
|---|---|
| Version skew | Số instance thuộc từng bundle/revision |
| Contract | API 4xx/5xx do schema, deserialize hoặc validation |
| Messaging | Consumer lag, deserialize error, retry, DLQ |
| Workflow | Tỷ lệ hoàn tất order/checkout/job end-to-end |
| Data integrity | Duplicate, missing state, reconciliation mismatch |
| Dependency | DB connection, latency, cache error, downstream timeout |
| Rollout | Thời gian từng component, số lần pause/retry, promotion state |

Gắn bundle ID/version vào log và trace để điều tra lỗi xuyên dịch vụ. Tránh đưa user ID hoặc dữ liệu nhạy cảm vào metric label.

### 9.3. Phân biệt version skew có chủ đích và drift ngoài kế hoạch

Version skew có thể được chấp nhận nếu ma trận compatibility chứng minh các version tương tác an toàn. Drift ngoài kế hoạch xảy ra khi một component được cập nhật độc lập, tạo tổ hợp không nằm trong release bundle hoặc vượt quá cửa sổ hỗ trợ.

Cần cảnh báo khi:

- Có instance chạy digest không nằm trong bundle hiện tại.
- Một component vẫn ở version cũ quá thời hạn cho phép.
- Config revision khác nhau ngoài danh sách được phê duyệt.
- Producer phát schema mới trong khi consumer chưa hỗ trợ.
- Ring mới được mở dù group-level gate chưa đạt.

## 10. Pause, rollback và forward fix ở cấp nhóm

### 10.1. Khi một component thất bại

Giả sử Order API R42 đã triển khai, nhưng Order worker R42 bị lỗi deserialize message. Cần:

1. Pause promotion của ring hiện tại.
2. Xác định message schema và các producer/consumer version đang hoạt động.
3. Giữ traffic hoặc queue ở mức không làm tăng lỗi.
4. Kiểm tra dữ liệu/message đã được ghi hoặc phát.
5. Quyết định rollback component, triển khai consumer fix hoặc giữ nguyên trạng thái chờ điều tra.

Không tự động rollback mọi component chỉ vì một Pod không Ready. Hành động phải dựa trên ma trận tương thích và trạng thái dữ liệu.

### 10.2. Rollback theo bundle

Nếu tổ hợp cũ còn tương thích với dữ liệu hiện tại:

- Đưa traffic của ring về phiên bản stable trước.
- Triển khai lại digest của bundle trước cho các component cần thiết.
- Khôi phục config/flag revision tương ứng.
- Xác minh consumer xử lý được message tồn đọng.
- Kiểm tra migration có cho phép code cũ chạy không.
- Đối soát giao dịch và business metrics.

Rollback từng service độc lập có thể tạo tổ hợp còn tệ hơn. Với coupling group, hãy chọn một trạng thái version set đã biết là tương thích.

### 10.3. Khi không thể rollback toàn nhóm

Có thể không rollback an toàn nếu:

- Migration đã xóa field mà code cũ cần.
- Candidate đã ghi message/schema mà consumer cũ không đọc được.
- Side effect không thể đảo ngược đã phát sinh.
- Một component mới đã thay đổi trạng thái dữ liệu dùng chung.

Khi đó:

- Giữ ring ở trạng thái kiểm soát.
- Ngăn thêm traffic hoặc ghi mới gây lan rộng.
- Triển khai forward fix tương thích.
- Dùng adapter/translation nếu cần.
- Chạy đối soát hoặc compensation theo nghiệp vụ.
- Chỉ tiếp tục promotion khi group-level gate đạt lại.

### 10.4. Runbook quyết định

| Trạng thái | Hành động |
|---|---|
| Tất cả component khỏe, contract đạt, workflow đúng | Tiếp tục ring hiện tại hoặc promotion |
| Một component chưa Ready, chưa nhận traffic | Giữ rollout, điều tra component và capacity |
| Component Ready nhưng group contract fail | Pause promotion, kiểm tra version skew và contract |
| Metrics xấu chỉ ở candidate | Giảm exposure, rollback hoặc forward fix theo data compatibility |
| Schema/message đã không tương thích với bundle cũ | Không rollback mù; giữ trạng thái, forward fix và phục hồi dữ liệu |
| Có drift ngoài bundle | Dừng promotion, xác định owner và khôi phục tổ hợp đã phê duyệt |

## 11. Tình huống thực hành: phát hành nhóm Order Flow qua các ring

### Bối cảnh

Nhóm Order Flow có bốn thành phần:

- Order API v3.7.
- Pricing v2.3.
- Inventory v4.1.
- Order worker v5.0.

Release mới dự kiến:

- Order API v3.8.
- Pricing v2.4.
- Inventory v4.1 (không đổi).
- Order worker v5.1.

Thay đổi gồm event schema order v3 và pricing response v2. Worker v5.0 chỉ đọc event schema v2. Order API v3.7 chỉ hiểu pricing response v1.

### Bước 1 — Xác định coupling group

Order API, Pricing và Order worker thuộc nhóm phụ thuộc trực tiếp. Inventory không đổi version nhưng vẫn là dependency của workflow; cần kiểm tra contract và capacity của nó.

Không kết luận Inventory nằm ngoài release chỉ vì image không đổi. Release bundle vẫn phải ghi rõ phiên bản Inventory được kiểm thử.

### Bước 2 — Thiết kế compatibility

Nếu worker v5.1 đọc được cả event v2 và v3, có thể triển khai worker trước. Nếu Pricing v2.4 giữ response v1 song song với v2, có thể deploy Pricing trước khi Order API chuyển sang dùng response mới.

Nếu các thay đổi không hỗ trợ coexistence, cần adapter hoặc một cutover có kiểm soát ở cấp nhóm.

### Bước 3 — Lập bundle

Ghi digest của cả bốn component, contract version và migration target. Không thay image giữa các ring.

### Bước 4 — Ring 0

- Deploy worker v5.1 và kiểm tra xử lý event v2.
- Deploy Pricing v2.4 và kiểm tra response tương thích.
- Deploy Order API v3.8 với feature path mới chưa bật cho traffic thật.
- Chạy contract/integration test toàn luồng.
- Xác nhận migration và message schema.

### Bước 5 — Ring 1

Cho nhóm tenant pilot dùng bundle đã xác minh. Theo dõi order completion, pricing mismatch, inventory reservation, consumer lag, DLQ và latency.

### Bước 6 — Promotion hoặc pause

Nếu order completion giảm hoặc worker có deserialize error, giữ ring. Kiểm tra version skew, message backlog và dữ liệu đã ghi. Chỉ mở Ring 2 khi toàn bộ luồng đạt guardrail.

### Bước 7 — Rollback hoặc forward fix

Nếu dữ liệu vẫn tương thích, đưa traffic về bundle cũ. Nếu message v3 đã được phát và worker cũ không đọc được, giữ consumer mới hoặc triển khai adapter/forward fix; không rollback worker mù quáng.

### Bài tập cho người học

Ghi lại:

1. Coupling group gồm thành phần nào và vì sao?
2. Bundle cần chứa những digest/config/schema nào?
3. Thứ tự triển khai nào an toàn và điều kiện tương thích là gì?
4. Những kiểm thử nào phải đạt ở cấp component và cấp nhóm?
5. Nếu worker mới lỗi sau khi producer mới phát message, rollback nào an toàn?
6. Điều kiện nào cho phép mở ring tiếp theo?

## 12. Lỗi thường gặp và cách phòng tránh

1. **Gộp toàn bộ microservice thành một coupling group.** Điều này làm release chậm và tăng blast radius; chỉ gom các thành phần có contract/version dependency thực sự.
2. **Cho rằng cùng số version là tương thích.** Hai service có thể cùng số version nhưng contract khác; kiểm tra digest, schema và compatibility matrix.
3. **Triển khai từng service mà không có bundle manifest.** Không biết tổ hợp thực tế đang chạy; lưu release bundle và đối chiếu live state.
4. **Dùng tag mutable.** Không tái tạo được tổ hợp đã test; pin image digest.
5. **Chỉ kiểm tra Pod Ready.** Không phát hiện lỗi event, API hoặc workflow; cần group-level contract và end-to-end tests.
6. **Bật producer schema mới trước khi consumer sẵn sàng.** Message lỗi có thể tích tụ trong queue; xác minh consumer compatibility trước.
7. **Xóa schema cũ quá sớm.** Rollback code cũ thất bại; dùng expand-contract và giữ cửa sổ tương thích.
8. **Promotion một ring khi bundle còn thiếu component.** Ring tiếp theo nhận tổ hợp chưa kiểm chứng; yêu cầu group gate.
9. **Rollback từng service theo cảm tính.** Tạo version skew mới; chọn bundle tương thích đã biết.
10. **Không theo dõi message backlog và side effect.** Lỗi chỉ xuất hiện sau khi xử lý bất đồng bộ; theo dõi queue, DLQ và business reconciliation.
11. **Cho rằng Kubernetes apply nhiều Deployment là atomic.** Controller reconcile độc lập; cần orchestration và state tracking.
12. **Không quy định thời hạn version skew.** Các version cũ tồn tại vô thời hạn và tăng số tổ hợp cần hỗ trợ; đặt compatibility window và kế hoạch contract.

## 13. Checklist giữ phiên bản nhất quán trong coupling group

| Hạng mục | Câu hỏi kiểm tra | Bằng chứng |
|---|---|---|
| Dependency graph | Đã biết producer, consumer và shared state chưa? | Sơ đồ dependency/trace |
| Coupling boundary | Thành phần nào thật sự cần phối hợp version? | Compatibility assessment |
| Release bundle | Có digest và revision của từng component? | Bundle manifest |
| API contract | Các cặp version cùng tồn tại có tương thích? | Contract test |
| Event/message | Producer/consumer có đọc được schema tồn tại? | Schema compatibility test |
| Database | Migration có expand-contract và rollback path? | Migration report, backup/restore test |
| Cache/state | Serialization và key có tương thích? | Integration test |
| Ring assignment | Mỗi ring có scope và owner rõ? | Ring plan |
| Component gate | Pod/instance và dependency khỏe? | Health dashboard |
| Group gate | Workflow end-to-end và data integrity đạt? | E2E/business report |
| Promotion | Có guardrail, sample và approval? | Checkpoint record |
| Rollback | Có bundle cũ và dữ liệu tương thích? | Rollback rehearsal |
| Drift | Live version set có khớp bundle? | Release inventory |
| Expiry | Version skew có thời hạn? | Compatibility window |

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Deployment ring và coupling group khác nhau thế nào?

*Gợi ý trả lời:* Ring xác định phạm vi phát hành theo từng giai đoạn; coupling group xác định các thành phần phải tương thích version với nhau. Một coupling group có thể được phát hành qua nhiều ring.

**Câu 2.** Vì sao không nên chỉ kiểm tra từng Deployment Ready trước khi mở ring tiếp theo?

*Gợi ý trả lời:* Pod Ready chỉ phản ánh điều kiện health của component. Toàn bộ nhóm vẫn có thể lỗi API contract, message schema, workflow hoặc dữ liệu. Cần group-level gate.

**Câu 3.** Khi producer chuẩn bị phát event schema v3, consumer cũ chỉ đọc v2. Nên làm gì trước?

*Gợi ý trả lời:* Triển khai consumer có khả năng đọc cả v2/v3 hoặc adapter tương thích trước khi producer phát schema mới; kiểm tra queue và message cũ.

**Câu 4.** Có thể rollback một service trong coupling group độc lập không?

*Gợi ý trả lời:* Chỉ khi tổ hợp version sau rollback nằm trong ma trận tương thích và dữ liệu hiện tại vẫn đọc/ghi an toàn. Nếu không, rollback theo bundle hoặc forward fix.

**Câu 5.** Vì sao release bundle nên pin image digest?

*Gợi ý trả lời:* Digest định danh artifact bất biến, giúp tái tạo đúng tổ hợp đã kiểm thử và phát hiện drift giữa ring.

**Câu 6.** Kubernetes apply nhiều Deployment trong một lần có tạo ra atomic release group không?

*Gợi ý trả lời:* Không. Mỗi Deployment được controller reconcile độc lập; cần pipeline/orchestrator theo dõi thứ tự, readiness, group test và hành động phục hồi.

**Câu 7.** Khi nào có thể tách một thành phần khỏi coupling group?

*Gợi ý trả lời:* Khi contract được version hóa, các cặp version cùng tồn tại đã được kiểm thử, dữ liệu/message tương thích và rollback độc lập an toàn.

## Kết luận

Giữ phiên bản nhất quán trong nhóm phụ thuộc chặt bắt đầu từ việc xác định đúng **coupling boundary**, hiểu các hợp đồng giữa producer/consumer và ghi rõ tổ hợp artifact/config/schema trong release bundle. Deployment ring quyết định phạm vi phát hành; coupling group quyết định những thành phần phải được kiểm chứng cùng nhau.

Hãy promote cùng release bundle qua các ring, kiểm tra cả health của từng component lẫn workflow end-to-end, và chỉ mở ring tiếp theo khi group-level guardrail đạt. Nếu một thành phần lỗi, chọn pause, rollback theo tổ hợp tương thích hoặc forward fix dựa trên trạng thái dữ liệu/message. Không xem việc mọi Pod đều Ready là bằng chứng rằng cả nhóm đang hoạt động đúng.

