# Giữ cấu hình tương thích khi hai phiên bản ứng dụng cùng hoạt động

> **Phạm vi bài học:** Cấu hình và bí mật trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học hướng dẫn thiết kế và phát hành cấu hình để phiên bản ứng dụng cũ và mới có thể cùng chạy an toàn trong Rolling Update, Canary, Blue-Green hoặc khi rollback. Nội dung tập trung vào config contract, version skew, thay đổi additive, ConfigMap/Secret trên Kubernetes, reload cấu hình, xoay vòng credential, feature flag, kiểm tra sức khỏe và khôi phục.

## 1. Vì sao cấu hình cũng cần tương thích phiên bản?

Trong một đợt rollout, ứng dụng thường không chuyển từ v1 sang v2 trong một thời điểm duy nhất. Rolling Update thay Pod theo từng đợt; Canary giữ v1 và v2 cùng phục vụ; Blue-Green giữ hai pool song song; rollback có thể khởi động lại v1 sau khi v2 đã chạy.

Trong khoảng thời gian đó, các instance có thể đọc cấu hình khác nhau. Nếu một cấu hình mới xóa key cũ, đổi kiểu dữ liệu hoặc đổi ý nghĩa, một số instance có thể khởi động lỗi hoặc xử lý nghiệp vụ sai.

Ví dụ Checkout v1 dùng cấu hình:

~~~yaml
pricing:
  tax_rate: 0.08
  currency: VND
  use_new_rounding: false
~~~

Checkout v2 bổ sung cách làm tròn và nguồn thuế:

~~~yaml
pricing:
  tax_rate: 0.08
  currency: VND
  rounding_mode: HALF_UP
  tax_source: regional-rule
  use_new_rounding: true
~~~

Nếu v1 dùng parser strict và từ chối key không biết, việc cập nhật một ConfigMap dùng chung có thể làm v1 lỗi dù binary không thay đổi. Nếu v2 yêu cầu rounding_mode nhưng config cũ chưa có key này, v2 có thể không khởi động hoặc dùng default sai.

Cấu hình cần được quản lý như một contract giữa ứng dụng và môi trường chạy:

~~~text
               Configuration source
                       |
             Config revision C1 / C2
                       |
          +------------+-------------+
          |                          |
       App v1                      App v2
       stable                      candidate
          |                          |
    parse/validate              parse/validate
          |                          |
          +------ compatible --------+
                       |
              runtime behavior
                       |
             health + telemetry
~~~

Cần xác định rõ ứng dụng phiên bản nào có thể đọc cấu hình phiên bản nào, khi nào config được nạp, cách reload và cách quay lại revision trước.

## 2. Phân biệt application version và config version

Application version định danh artifact hoặc code; config version định danh tập cấu hình được áp dụng cho một workload/release. Hai chiều này độc lập:

| Application | Config | Ý nghĩa |
| --- | --- | --- |
| App v1 | Config C1 | Baseline hiện tại |
| App v1 | Config C2 | Phiên bản cũ đọc cấu hình mới |
| App v2 | Config C1 | Phiên bản mới đọc cấu hình cũ |
| App v2 | Config C2 | Tổ hợp mục tiêu |

Ma trận này rất quan trọng khi rollback. Nếu v2 lỗi và v1 phải khởi động lại, cần biết v1 có đọc được C2 không. Nếu không, phải giữ hoặc khôi phục C1 cho pool v1.

### 2.1. Config revision không phải image version

Một image v2 có thể được triển khai nhiều lần với các config revision khác nhau. Ngược lại, config có thể thay đổi mà không build image mới. Ghi nhận tối thiểu:

- service name và service version;
- image digest bất biến;
- config schema version;
- config revision/ID;
- environment và region;
- feature flag revision nếu có;
- thời điểm áp dụng và nguồn thay đổi.

Không nhúng giá trị secret vào release metadata. Chỉ ghi secret reference/version ID không nhạy cảm nếu nền tảng hỗ trợ.

### 2.2. Config là một phần của runtime contract

Config contract bao gồm:

- tên key và cấu trúc;
- kiểu dữ liệu và đơn vị;
- required/optional;
- default và fallback;
- phạm vi giá trị hợp lệ;
- ý nghĩa nghiệp vụ;
- hành vi khi key không tồn tại hoặc không nhận diện;
- thời điểm áp dụng: startup, reload hay mỗi request;
- quyền truy cập và độ nhạy cảm;
- quy tắc tương thích giữa các schema.

Đổi tên key có thể là breaking change dù không sửa code. Đổi giá trị từ giây sang mili giây cũng có thể làm cấu hình parse thành công nhưng timeout sai 1.000 lần.

## 3. Ma trận tương thích giữa app và config

Trước rollout, ghi rõ các tổ hợp phải hoạt động:

| Tổ hợp | Cần kiểm tra | Trạng thái kỳ vọng |
| --- | --- | --- |
| App v1 + C1 | Baseline | PASS |
| App v1 + C2 | Rollback hoặc config rollout khi v1 còn chạy | PASS nếu C2 giữ contract cũ hoặc config được pin riêng |
| App v2 + C1 | Deploy app trước config mới | PASS nếu v2 có default/fallback tương thích |
| App v2 + C2 | Tổ hợp đích | PASS |

Không mặc định mọi tổ hợp phải được hỗ trợ vô thời hạn. Release plan phải chỉ rõ tổ hợp nào có thể xuất hiện trong Rolling Update, traffic shift, failover và rollback window.

### 3.1. Khi nào cần v1 + C2?

Tổ hợp này cần được kiểm thử nếu:

- Config được cập nhật tại nguồn dùng chung và v1 vẫn đang chạy.
- Pod v1 có thể reload file cấu hình mới.
- Rollback v1 có thể sử dụng cùng config revision mới.
- Region hoặc cluster dự phòng nhận config mới trước khi nâng app.
- Một thao tác rollback chỉ đổi image nhưng không đổi ConfigMap/Secret reference.

Nếu v1 không đọc được C2, hãy dùng versioned config riêng cho từng pool hoặc giữ config tương thích trong suốt giai đoạn mixed-version.

### 3.2. Khi nào cần v2 + C1?

Tổ hợp này thường xuất hiện khi deploy binary v2 trước, sau đó mới bật cấu hình mới. v2 nên có default an toàn hoặc fallback tương thích với C1. Nếu không thể chạy v2 với C1, phải triển khai config expansion trước và chứng minh v1 không bị ảnh hưởng.

### 3.3. Ghi rõ ma trận được hỗ trợ

Một release manifest có thể mô tả:

~~~yaml
release:
  service: checkout
  applicationVersion: 2.4.1
  configSchemaVersion: 2
  supportedConfigSchemas:
    - 1
    - 2
  rollbackTarget:
    applicationVersion: 2.3.8
    configSchemaVersion: 1
~~~

Đây là schema minh họa do bài học định nghĩa, không phải API chuẩn của Kubernetes. Pipeline nên kiểm tra metadata này cùng test contract trước khi promote.

## 4. Nguyên tắc thay đổi config an toàn: Add – Migrate – Retire

Thay đổi cấu hình nên được triển khai theo các bước tương tự Expand–Migrate–Contract của database.

### 4.1. Add — thêm key mới theo hướng additive

- Thêm key mới dưới dạng optional hoặc có default an toàn.
- Giữ key cũ.
- Không đổi type hoặc đơn vị của key hiện tại.
- Không thay đổi ý nghĩa key cũ.
- Đảm bảo parser cũ bỏ qua key mới hoặc dùng config revision riêng.
- Kiểm tra config mới vẫn hợp lệ với mọi app version đang chạy.

Ví dụ thêm timeout mới nhưng giữ timeout cũ:

~~~yaml
http:
  request_timeout_seconds: 10
  upstream_timeout_seconds: 8
~~~

### 4.2. Migrate — chuyển ứng dụng sang key mới

- Deploy app có thể đọc cả key cũ và mới.
- Xác định precedence rõ ràng khi cả hai cùng tồn tại.
- Log cảnh báo nếu đang dùng legacy key.
- Chuyển config theo từng environment/region.
- Quan sát hành vi và kiểm tra giá trị runtime thực tế.
- Giữ fallback cho rollback window.

Ví dụ logic:

~~~text
if upstream_timeout_seconds exists:
    use upstream_timeout_seconds
else:
    use request_timeout_seconds
~~~

Nếu cả hai cùng tồn tại, cần quy định key nào có ưu tiên. Không để mỗi service tự chọn precedence khác nhau.

### 4.3. Retire — loại bỏ key cũ sau cùng

Chỉ xóa key cũ khi:

- Không còn app/worker/sidecar dùng key đó.
- Không còn pool cũ có thể nhận traffic.
- Rollback window không cần config cũ.
- Region dự phòng đã nâng cấp.
- Dashboard/log xác nhận legacy fallback không còn được dùng.
- Config owner và service owner chấp thuận.

Xóa key cũ nên là thay đổi riêng, không gộp với lần đầu bật hành vi mới.

## 5. Thiết kế defaults, validation và xử lý key không biết

### 5.1. Default phải an toàn và có ý nghĩa

Default giúp app mới đọc config cũ, nhưng default sai có thể âm thầm thay đổi nghiệp vụ. Ví dụ:

- Retry count mặc định 0 có thể làm mất khả năng phục hồi tạm thời.
- Timeout mặc định 0 có thể được hiểu là vô hạn trong một số thư viện.
- TLS verify mặc định false có thể làm mất bảo vệ.
- Feature flag mặc định ON có thể bật hành vi chưa được kiểm thử.
- Currency mặc định VND có thể sai với tenant khác.

Với cấu hình ảnh hưởng bảo mật, tiền tệ, quyền truy cập hoặc dữ liệu, nên fail closed hoặc yêu cầu giá trị tường minh thay vì đoán.

### 5.2. Required và optional

Ghi rõ mỗi key:

| Thuộc tính | Ví dụ |
| --- | --- |
| Key | database.pool.max_open |
| Type | integer |
| Required | Yes |
| Default | Không có |
| Range | 1–100 |
| Unit | Connection |
| Introduced in | Config schema v2 |
| Removed in | Chưa |
| Sensitivity | Non-secret |
| Reload behavior | Startup only |

Với key mới bắt buộc, cần có giai đoạn app cũ không còn được phép nhận config đó trước khi bật required validation.

### 5.3. Unknown keys

Có hai cách xử lý thường gặp:

- **Tolerant parser:** bỏ qua key không biết và ghi warning có giới hạn.
- **Strict parser:** từ chối config có key không được schema hiện tại hỗ trợ.

Strict validation hữu ích để bắt typo như request_timout, nhưng có thể phá mixed-version nếu config mới được chia sẻ cho app cũ. Có thể dùng versioned config và validate riêng theo app version.

Không âm thầm bỏ qua key quan trọng mà người vận hành nghĩ đã được áp dụng. Config validation nên báo rõ key nào chưa được hỗ trợ và release gate cần phát hiện điều đó.

### 5.4. Type và semantic validation

Kiểm tra cả kiểu lẫn ý nghĩa:

- timeout phải dương và nằm trong giới hạn;
- retry count không âm và có maximum;
- URL phải đúng scheme/host được phép;
- pool size phải phù hợp capacity database;
- currency/region phải thuộc danh mục hợp lệ;
- TLS verification không bị tắt ngoài policy;
- secret reference phải tồn tại và workload có quyền đọc;
- hai key liên quan phải thỏa invariant.

Parse YAML thành công không chứng minh cấu hình đúng.

## 6. Cấu hình bất biến và versioned ConfigMap

Một cách giảm version skew trên Kubernetes là tạo ConfigMap mới cho mỗi config revision, thay vì sửa object đang được nhiều Pod sử dụng.

Ví dụ:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-config-v2
  namespace: production
  labels:
    app.kubernetes.io/name: checkout
    config.example.com/schema-version: "2"
    config.example.com/revision: "2026-11-30-04"
immutable: true
data:
  application.yaml: |
    pricing:
      currency: VND
      rounding_mode: HALF_UP
    http:
      request_timeout_seconds: "10"
~~~

Deployment v2 tham chiếu đúng ConfigMap:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-v2
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
      track: v2
  template:
    metadata:
      labels:
        app: checkout
        track: v2
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:2.4.1
          volumeMounts:
            - name: app-config
              mountPath: /etc/checkout
              readOnly: true
      volumes:
        - name: app-config
          configMap:
            name: checkout-config-v2
~~~

Blue hoặc stable v1 có thể tiếp tục tham chiếu ConfigMap v1. Khi rollback, đưa traffic về pool v1 với config revision đã kiểm chứng.

### 6.1. Immutable ConfigMap

Khi đặt immutable true, data của ConfigMap không thể cập nhật tại chỗ. Muốn thay đổi, tạo object mới với tên/revision mới và cập nhật Pod template. Cách này giúp:

- Có lịch sử config rõ ràng.
- Tránh Pod cũ bất ngờ đọc cấu hình mới.
- Dễ so sánh release.
- Rollback về revision đã biết.
- Tạo thay đổi Pod template để controller triển khai có kiểm soát.

Cần có quy trình dọn ConfigMap cũ sau khi hết rollback window và không còn Pod tham chiếu.

### 6.4. Quản lý revision bằng GitOps

Với GitOps, manifest và reference tới ConfigMap/Secret versioned là một phần của desired state. Mỗi thay đổi config nên có commit/revision được review, kèm app version và config schema tương thích. Pipeline có thể:

- Validate YAML/schema và policy trước khi merge.
- Chạy compatibility test cho app version đang hoạt động.
- Tạo ConfigMap immutable mới hoặc cập nhật reference đến secret version đã pin.
- Cập nhật Pod template để tạo rollout có kiểm soát.
- Ghi commit SHA, release ID và config revision vào deployment event.
- Theo dõi trạng thái sync/health sau khi controller reconcile.

Khi rollback, revert desired state hoặc chọn commit đã biết ổn định theo quy trình repository. Không chỉ sửa trực tiếp ConfigMap trong cluster vì GitOps controller có thể reconcile ngược về revision đang lỗi. Secret value không được commit vào Git; chỉ quản lý reference, template an toàn hoặc encrypted secret theo policy của tổ chức.

### 6.2. Pod template phải tham chiếu revision rõ ràng

Nếu chỉ sửa nội dung ConfigMap mutable mà không thay Pod template, Kubernetes Deployment có thể không tạo rollout mới. Với volume mount, nội dung projected có thể được cập nhật dần nhưng app chưa chắc reload. Với environment variable, process hiện tại không nhận giá trị mới.

Dùng tên versioned ConfigMap trong Pod template hoặc một annotation revision không nhạy cảm để tạo rollout có chủ đích.

### 6.3. Không nhét secret vào ConfigMap

ConfigMap dành cho dữ liệu cấu hình không bí mật. Password, token, private key và credential cần lưu trong Secret hoặc secret manager. Base64 trong Kubernetes Secret không phải encryption. Bật encryption at rest cho etcd, RBAC tối thiểu và quản lý vòng đời credential.

## 7. ConfigMap và Secret cập nhật như thế nào trên Kubernetes?

Cách đưa cấu hình vào container ảnh hưởng trực tiếp đến mixed-version behavior.

| Cách sử dụng | Khi object thay đổi | Lưu ý |
| --- | --- | --- |
| Environment variable từ ConfigMap/Secret | Giá trị trong process hiện tại không tự đổi | Pod cần được restart để nhận giá trị mới |
| Volume mount ConfigMap/Secret | Kubelet cập nhật projected content sau một khoảng trễ | App phải tự reload file an toàn |
| Volume mount dùng subPath | Không nhận cập nhật projected content như volume thông thường | Cần thay Pod hoặc đổi cách mount |
| Versioned immutable object | Pod tham chiếu object cố định | Dễ pin revision và rollback |
| External secret CSI/provider | Phụ thuộc driver/provider và rotation policy | Cần xác minh sync/reload behavior |

### 7.1. Environment variable

Ví dụ:

~~~yaml
envFrom:
  - configMapRef:
      name: checkout-config-v2
  - secretRef:
      name: checkout-db-credentials-v2
~~~

Environment variables được đưa vào container khi process khởi chạy. Sửa ConfigMap hoặc Secret sau đó không thay đổi environment của process đang chạy. Để áp dụng revision mới, cần restart/rollout Pod.

Ưu điểm là cấu hình ổn định trong suốt vòng đời process. Nhược điểm là rotation cần rollout và phải quản lý mixed-version trong thời gian thay thế.

### 7.2. Volume mount

Mount ConfigMap/Secret dưới dạng volume cho phép kubelet cập nhật nội dung projected theo cơ chế eventual update. Ứng dụng phải theo dõi thay đổi và reload đúng cách. Không giả định file đổi là handler tự nhận cấu hình mới.

Nếu ứng dụng đọc file một lần lúc startup, volume update không tự thay đổi cấu hình trong memory. Cần watcher/reload endpoint hoặc rollout Pod.

### 7.3. subPath

Mount file bằng subPath không nhận cập nhật projected ConfigMap/Secret như volume mount thông thường. Nếu dùng subPath, phải có kế hoạch thay Pod khi config thay đổi.

Đây là lỗi phổ biến khi operator thấy ConfigMap đã cập nhật nhưng container vẫn đọc nội dung cũ.

### 7.4. Không reload cấu hình từng phần tùy tiện

Nếu một file chứa nhiều key liên quan, app không nên đọc file trong lúc writer đang thay đổi và áp dụng nửa cũ nửa mới. Dùng snapshot:

1. Đọc toàn bộ revision.
2. Parse và validate vào object mới.
3. Kiểm tra invariant giữa các key.
4. Nếu hợp lệ, atomically đổi pointer sang snapshot mới.
5. Nếu lỗi, giữ last-known-good hoặc fail theo policy.
6. Ghi config revision đã áp dụng.

Với thay đổi có tác động bảo mật hoặc quyền truy cập, không giữ last-known-good vô thời hạn nếu cấu hình đó đã bị thu hồi vì sự cố. Cần policy riêng cho revocation.

## 8. Giữ cấu hình tương thích trong Rolling Update

Rolling Update có Pod v1 và v2 cùng hoạt động. Có hai cách triển khai config:

### 8.1. Versioned config theo Pod template

- v1 tiếp tục dùng ConfigMap/Secret revision C1.
- v2 dùng C2.
- Hai pool/ReplicaSet chạy với cấu hình đã pin.
- Traffic chuyển dần sang v2.
- Rollback đưa traffic về v1 và C1.

Đây là cách dễ kiểm soát nhất khi config có thay đổi schema hoặc semantics.

### 8.2. Shared config tương thích

Nếu mọi version đọc chung một ConfigMap, cấu hình mới phải tương thích với tất cả app version còn chạy. Chỉ thêm key optional khi parser cũ có thể bỏ qua key đó. Không đổi type, tên hoặc ý nghĩa key cũ.

Với shared mutable volume, cập nhật có thể đến các Pod vào thời điểm khác nhau. Cần app chịu được config revision skew và có telemetry để biết mỗi instance đang áp dụng revision nào.

### 8.3. Rollout gates

Trước khi thay Pod:

- Validate config schema.
- Kiểm tra Secret reference và quyền truy cập.
- Chạy compatibility tests v1/C2 và v2/C1 nếu các tổ hợp có thể xuất hiện.
- Xác nhận readiness chỉ thành công sau khi config load/validate xong.
- Theo dõi config revision theo Pod.
- Dừng rollout nếu Pod mới crash hoặc config version không đúng.

Không đánh dấu Ready chỉ vì HTTP server đã mở port nếu config bắt buộc chưa được nạp.

## 9. Canary: tách config rollout khỏi traffic rollout

Canary có thể thử code mới, config mới hoặc cả hai. Nếu đổi đồng thời, khi lỗi xảy ra sẽ khó xác định nguyên nhân.

Một trình tự dễ điều tra:

1. Tạo config revision mới có tính additive.
2. Kiểm thử parser/validator với app v1/v2.
3. Deploy v2 với config mới nhưng hành vi mới chưa bật.
4. Chuyển một phần traffic sang v2.
5. Theo dõi error, latency và config load status.
6. Bật feature flag hoặc key mới cho cohort nhỏ.
7. Quan sát business metric và guardrail.
8. Tăng traffic/variant theo gate.
9. Retire key cũ sau rollback window.

Nếu config và code phải thay cùng lúc, ghi rõ release bundle và có khả năng rollback từng phần.

### 9.1. Config flag và feature flag

Config thường mô tả tham số vận hành; feature flag điều khiển hành vi theo cohort hoặc điều kiện runtime. Hai loại có thể liên quan nhưng không nên dùng thay thế tùy tiện:

- Static config: pool size, timeout, endpoint, TLS mode.
- Dynamic config: hạn mức, ngưỡng, policy có thể cập nhật runtime.
- Feature flag: bật/tắt hành vi hoặc phân nhóm request.
- Secret: credential/private key/token.

Feature flag cần default an toàn, owner, expiry và telemetry. Không đưa secret vào flag hoặc dùng flag như kho credential.

### 9.2. Chuyển config theo cohort

Nếu flag được đánh giá theo user/tenant, cùng một Pod có thể xử lý nhiều variant. Gắn variant vào request/span hoặc exposure event; không gắn variant cố định lên Pod nếu assignment không theo Pod.

## 10. Blue-Green và cấu hình hai pool song song

Blue-Green giữ Blue và Green cùng tồn tại. Mỗi pool nên pin application artifact và config revision:

~~~text
                    Gateway / Service
                           |
                     traffic switch
                       /       \
                      /         \
              Blue pool         Green pool
              App v1            App v2
              Config C1         Config C2
              Stable            Candidate
~~~

Trình tự:

1. Giữ Blue v1/C1 đang phục vụ.
2. Tạo C2 và kiểm tra tương thích.
3. Deploy Green v2/C2.
4. Chạy smoke/synthetic test qua route nội bộ.
5. Xác nhận Secret, certificate và dependency.
6. Chuyển traffic từng bước sang Green.
7. Giữ Blue/C1 trong rollback window.
8. Nếu Green lỗi, route về Blue.
9. Chỉ retire C1 khi Blue không còn là đường rollback.

Không thay nội dung ConfigMap C1 tại chỗ trong khi Blue vẫn cần nó. Pin revision giúp việc failback có thể tái lập.

## 11. Recreate và cấu hình trong thời gian downtime

Recreate dừng app cũ trước khi app mới khởi chạy. Cần bảo đảm config mới đã được kiểm tra trước khi dừng v1:

- Validate syntax/schema.
- Kiểm tra Secret reference và permission.
- Kiểm tra endpoint, certificate và connectivity.
- Khởi chạy candidate trong staging hoặc preflight Job.
- Có config revision cũ để khôi phục.
- Có kế hoạch nếu app mới không Ready.
- Đưa thời gian config load và secret retrieval vào RTO.

Nếu config mới sai, Recreate có thể kéo dài downtime vì không có pool cũ phục vụ. Không chờ đến sau khi dừng v1 mới phát hiện key bắt buộc bị thiếu.

## 12. Xoay vòng Secret và credential khi hai version cùng chạy

Secret rotation là một dạng config migration nhạy cảm. Thay password/key ngay lập tức có thể làm v1 mất kết nối trong khi v2 chưa nhận credential mới.

### 12.1. Rotation có giai đoạn overlap

Với database credential có thể hỗ trợ hai principal:

~~~text
Giai đoạn 1:
  Database chấp nhận credential A
  App v1 dùng A

Giai đoạn 2:
  Tạo credential B, vẫn giữ A
  App v2 được cấp B
  Kiểm tra kết nối và quyền

Giai đoạn 3:
  Rolling update các instance còn dùng A
  Theo dõi connection và authentication failure

Giai đoạn 4:
  Xác nhận không còn client dùng A
  Thu hồi A
~~~

Nếu hệ thống chỉ cho phép một password cho cùng user, cân nhắc tạo user/role mới để có overlap. Cần kiểm tra quyền, connection pool và thời gian tồn tại connection cũ.

### 12.2. TLS certificate rotation

Với certificate/key:

1. Phân phối CA/trust bundle mới trong khi vẫn tin CA cũ.
2. Xác nhận mọi client có thể trust cả hai.
3. Cấp và triển khai certificate mới cho server.
4. Xác minh handshake và hostname/SAN.
5. Chờ connection cũ và certificate cũ hết vòng đời cần thiết.
6. Gỡ trust cũ sau khi không còn endpoint phụ thuộc.

Đổi server certificate trước khi client trust CA mới có thể gây outage. Xoay trust bundle và leaf certificate theo thứ tự phù hợp với topology.

### 12.3. Secret version và application version

Ghi secret reference/version ID không nhạy cảm để biết Pod đang dùng revision nào. Không ghi secret value vào log, metric, annotation, command-line argument hoặc error message.

Không dùng hash của secret có entropy thấp làm label/annotation công khai; giá trị hash có thể hỗ trợ dò đoán. Ưu tiên version identifier do secret manager cấp.

### 12.4. Revocation khẩn cấp

Nếu credential bị lộ, có thể không có thời gian duy trì overlap lâu. Khi đó ưu tiên containment:

- Thu hồi credential bị lộ theo incident policy.
- Cấp credential mới.
- Cập nhật workload và xác minh kết nối.
- Chấp nhận restart có kiểm soát nếu cần.
- Kiểm tra access log và hoạt động bất thường.
- Không giữ credential cũ chỉ để rollback nếu nó không còn an toàn.

## 13. External Secret Manager và đồng bộ secret

Trong cloud/Kubernetes, secret có thể đến từ Vault, cloud secret manager hoặc CSI driver. Cần hiểu đường đi dữ liệu:

~~~text
Secret Manager
      |
      v
External Secrets / CSI provider
      |
      v
Kubernetes Secret hoặc mounted file
      |
      v
Application process
      |
      v
Credential / TLS client
~~~

Mỗi lớp có thể có cache, sync interval và rotation behavior khác nhau.

### 13.1. Những điểm cần xác minh

- Identity của Pod có quyền đọc đúng secret path không?
- Secret version nào được chọn: latest hay pinned version?
- Refresh interval là bao lâu?
- Provider outage thì app dùng last-known value hay fail?
- Secret được mount file hay inject environment?
- App có reload file/key không?
- Connection pool có cần reconnect để dùng credential mới?
- Audit log có ghi ai đọc/rotate secret không?

Không giả định cập nhật secret manager sẽ lập tức thay credential trong process. Kiểm tra cả provider, sync controller, volume và ứng dụng.

### 13.2. Pin hoặc theo dõi version

Với release cần tái lập, pin version ID đã kiểm chứng hoặc ghi lại version được resolve lúc deploy. Dùng latest có thể khiến hai Pod khởi động ở hai thời điểm nhận hai secret revision khác nhau.

Nếu cần tự động rotate latest, phải có overlap và app hỗ trợ refresh. Không trộn hai mô hình pin và latest mà không định nghĩa hành vi rollback.

## 14. Dynamic configuration và reload an toàn

Một số hệ thống cập nhật config mà không restart Pod. Điều này giảm downtime nhưng làm tăng yêu cầu kiểm soát.

### 14.1. Atomic snapshot

Ứng dụng nên:

- Nhận một config revision hoàn chỉnh.
- Parse/validate tất cả key.
- Kiểm tra quan hệ giữa các giá trị.
- Áp dụng như một snapshot nguyên tử.
- Ghi revision đang active.
- Giữ last-known-good nếu policy cho phép.
- Không để request khác nhau đọc nửa config cũ/nửa config mới.

### 14.2. Monotonic revision

Gắn revision tăng dần hoặc version ID để phát hiện update đến sai thứ tự. Nếu Pod đã áp dụng revision 12, không tự quay về revision 10 do event cũ đến trễ, trừ khi đó là rollback được phê duyệt.

### 14.3. Reload và readiness

Nếu config mới không hợp lệ:

- Không đánh dấu config applied.
- Giữ revision cũ nếu safe policy cho phép.
- Phát metric/config error và alert.
- Nếu thiếu credential hoặc policy bắt buộc, readiness có thể chuyển false.
- Không tiếp tục xử lý request bằng giá trị rỗng hoặc default nguy hiểm.

Readiness chỉ nên phản ánh khả năng phục vụ với config hiện tại. Không biến liveness thành kiểm tra dependency tạm thời nếu điều đó gây restart loop.

### 14.4. Config propagation không đồng bộ

Trong rollout đa region, mỗi region có thể nhận revision vào thời điểm khác nhau. Dashboard cần hiển thị config revision theo cluster/Pod và có gate không route traffic đến instance chưa đạt revision yêu cầu.

Nếu config chứa policy dùng chung, hãy quyết định có chấp nhận version skew tạm thời không. Với security policy hoặc authorization, có thể cần đồng bộ chặt hơn.

## 15. Quan sát config revision và phát hiện version skew

Không thể vận hành an toàn nếu không biết Pod đang dùng config nào.

Metric/log/trace nên có metadata bounded:

- service.name;
- service.version;
- environment;
- region/cluster;
- config.schema_version;
- config.revision;
- secret version reference không nhạy cảm;
- feature flag revision hoặc variant khi phù hợp.

Ví dụ structured log:

~~~json
{
  "event": "config.applied",
  "service": "checkout",
  "service_version": "2.4.1",
  "environment": "production",
  "region": "ap-southeast-1",
  "config_schema_version": "2",
  "config_revision": "checkout-config-v2",
  "timestamp": "2026-11-30T10:15:00Z"
}
~~~

### 15.1. Metric nên theo dõi

| Metric | Mục đích |
| --- | --- |
| config_load_success_total | Số lần config load thành công |
| config_validation_error_total | Số lỗi validation |
| config_revision_active | Revision đang active theo instance |
| config_reload_duration_seconds | Thời gian reload |
| config_revision_skew_instances | Số instance còn dùng revision cũ |
| secret_refresh_success_total | Kết quả refresh secret |
| secret_auth_failure_total | Lỗi xác thực sau rotation |
| tls_handshake_error_total | Lỗi TLS |
| feature_flag_evaluation_error_total | Lỗi đánh giá flag |
| app_ready_by_config_revision | Readiness theo config revision |

Không đưa giá trị secret hoặc credential vào labels. Config revision có thể tạo cardinality theo release; dùng bounded revision/retention phù hợp và giữ chi tiết đầy đủ trong logs/deployment event.

### 15.2. Alert và rollout gate

Dừng rollout hoặc không tăng traffic khi:

- Candidate không load được config.
- Config schema version không nằm trong supported list.
- Pod đang dùng sai environment/region revision.
- Secret reference không resolve hoặc permission bị từ chối.
- Authentication failure tăng sau rotation.
- Một số instance chưa nhận revision bắt buộc.
- Feature flag evaluation lỗi hoặc trả fallback ngoài policy.

Không chỉ kiểm tra ConfigMap tồn tại. Cần kiểm tra ứng dụng đã nạp và sử dụng revision đúng.

## 16. Runbook triển khai config tương thích

### Trước release

- Liệt kê config keys và secret dependencies.
- Ghi schema version, type, unit, default và required status.
- Tạo compatibility matrix App v1/v2 với Config C1/C2.
- Kiểm thử parser strict/tolerant và unknown keys.
- Quyết định shared config hay versioned config.
- Xác định config load/reload behavior.
- Kiểm tra secret rotation overlap và permission.
- Chuẩn bị config revision cũ và rollback target.
- Thêm telemetry cho config revision và validation.

### Trong release

1. Tạo config revision mới theo hướng additive.
2. Validate schema và policy trước khi apply.
3. Nếu dùng immutable ConfigMap/Secret, tạo object mới.
4. Deploy candidate với config revision đã pin.
5. Chờ readiness và xác minh config applied.
6. Chạy smoke test qua candidate.
7. Chuyển traffic theo nấc.
8. Theo dõi config skew, auth failure và business metric.
9. Chỉ bật hành vi mới khi mọi dependency cần thiết đã sẵn sàng.

### Khi có lỗi

- Pause rollout hoặc traffic ramp.
- Tắt feature flag nếu lỗi nằm ở behavior mới.
- Chuyển route về pool ổn định nếu tương thích.
- Khôi phục config revision trước cho đúng pool.
- Không sửa object immutable; tạo revision mới nếu cần.
- Kiểm tra secret rotation và credential còn hiệu lực.
- Đối soát dữ liệu/side effect đã phát sinh.
- Ghi rõ app version và config revision sau phục hồi.

### Sau release

- Xác nhận mọi Pod/region dùng revision mục tiêu.
- Theo dõi legacy key/fallback usage.
- Chờ rollback window kết thúc.
- Thu hồi credential cũ sau khi không còn consumer.
- Retire config key cũ bằng thay đổi riêng.
- Xóa ConfigMap/Secret version cũ theo retention policy.
- Lưu release/config audit record.

### Rollback config hay roll-forward config

Nếu config C2 gây lỗi và C1 vẫn tương thích với app đang chạy, khôi phục reference về C1 hoặc tắt behavior mới bằng flag. Nếu C1 không còn tương thích, hoặc C2 đã cần cho trạng thái runtime hiện tại, tạo revision C3 sửa lỗi và triển khai theo gate. Không chỉnh sửa nội dung của một immutable ConfigMap; tạo object revision mới. Với GitOps, commit/revert desired state phải phản ánh quyết định này để controller không ghi đè thao tác phục hồi.

Trước khi rollback config, xác minh app đã nạp revision nào, config reload có atomic không, credential còn hiệu lực không và request đang chạy có đang dùng snapshot cũ hay mới. Sau thay đổi, xác minh revision active trên từng Pod/region và kiểm tra SLI/business behavior.

## 17. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Đổi tên/xóa key ngay trong rollout | App cũ không parse được config | Add–Migrate–Retire |
| Đổi type hoặc unit mà giữ nguyên tên | Parse thành công nhưng behavior sai | Tạo key mới, version schema và chuyển dần |
| Cập nhật ConfigMap mutable dùng chung | Pod cũ có thể reload config không tương thích | Versioned immutable config hoặc shared contract |
| Nghĩ env var tự cập nhật | Process tiếp tục dùng giá trị cũ | Rollout Pod để nạp env mới |
| Dùng subPath và chờ file tự đổi | Mount không nhận projected update như volume thường | Restart Pod hoặc đổi cách mount |
| Nghĩ volume update đồng nghĩa app reload | Process vẫn giữ snapshot cũ | Watcher/reload logic và metric revision |
| Đưa password vào ConfigMap | Lộ credential qua config/log/RBAC | Secret manager/Kubernetes Secret với RBAC và encryption |
| Rotate credential ngay lập tức | Pod cũ mất kết nối | Overlap, rollout, verify rồi revoke |
| Ghi hash secret vào label | Có thể hỗ trợ dò đoán và lộ thông tin | Dùng version ID không nhạy cảm |
| Default thiếu an toàn | TLS/auth/timeout hoặc business logic sai | Fail closed và validation |
| Dùng latest secret mà không kiểm soát | Pod khởi động khác revision | Pin version hoặc thiết kế refresh có overlap |
| Bật feature flag cùng lúc đổi nhiều config | Khó xác định nguyên nhân lỗi | Tách thay đổi và rollout theo gate |
| Không ghi config revision | Không biết instance nào dùng giá trị nào | Structured log/telemetry |
| Retire key cũ ngay khi v2 lên 100% | Rollback/worker cũ có thể cần key | Chờ hết rollback window và xác nhận usage |
| Rollback image nhưng giữ config không tương thích | App cũ không khởi động | Rollback matrix cho cả app và config |

## 18. Bài thực hành: rollout cấu hình mới khi v1 và v2 cùng chạy

### Mục tiêu

- Tạo config schema C2 theo hướng additive.
- Kiểm tra v1/v2 với C1/C2.
- Deploy ConfigMap immutable theo revision.
- Xác minh hành vi env variable và volume mount.
- Mô phỏng secret rotation có overlap.
- Thực hiện Canary và rollback về v1/C1.
- Quan sát config revision và phát hiện skew.

### Điều kiện lab

- Kubernetes cluster thử nghiệm hoặc namespace riêng.
- Checkout v1 và v2.
- ConfigMap C1/C2 và Secret sandbox.
- Readiness endpoint có kiểm tra config validation.
- Dashboard/log theo app version và config revision.
- Secret manager hoặc secret fixture không chứa credential thật.
- Không thay đổi secret hoặc config production trong lab.

### Thực hành A — Tạo config C2

1. Deploy Checkout v1 với C1.
2. Tạo C2 bằng cách thêm key optional rounding_mode.
3. Chạy config validation với app v1 và v2.
4. Nếu v1 strict parser không hỗ trợ C2, giữ C1 riêng cho v1 và pin config revision.
5. Xác nhận app v2 có thể chạy với C1 hoặc ghi rõ vì sao phải deploy C2 trước.
6. Ghi compatibility matrix và release metadata.

### Thực hành B — Versioned ConfigMap

1. Tạo ConfigMap checkout-config-v2 với immutable true.
2. Deploy Checkout v2 tham chiếu object C2.
3. Xác nhận Pod template có tên config revision đúng.
4. Sửa thử ConfigMap immutable và xác nhận API từ chối cập nhật data.
5. Tạo checkout-config-v3 cho lần thay đổi tiếp theo.
6. Quan sát Deployment tạo rollout khi reference thay đổi.

### Thực hành C — So sánh env và volume

1. Deploy một Pod dùng envFrom ConfigMap C1.
2. Thay object test hoặc tạo revision mới.
3. Xác nhận environment trong process hiện tại không tự đổi.
4. Deploy Pod mount ConfigMap dưới dạng volume.
5. Quan sát projected content update theo thời gian.
6. Xác nhận ứng dụng chỉ đổi behavior khi reload logic được gọi.
7. Thử mount bằng subPath và ghi nhận không nhận update như volume thông thường.

### Thực hành D — Secret rotation

1. Tạo credential A cho database sandbox.
2. Tạo credential B với quyền tương đương trong khi A còn hiệu lực.
3. Deploy một pool v2 dùng B.
4. Kiểm tra authentication và connection pool.
5. Drain các instance còn dùng A.
6. Xác nhận không còn client dùng A.
7. Thu hồi A và theo dõi auth failure.
8. Thử rollback v1 trong lab với credential hiện còn hiệu lực hoặc thực hiện bridge config phù hợp.

### Thực hành E — Canary và rollback

1. Giữ v1/C1 phục vụ stable.
2. Deploy v2/C2 vào candidate pool.
3. Chạy smoke test và kiểm tra config applied.
4. Chuyển 5% traffic sang candidate.
5. Theo dõi error, latency, config skew và business metric.
6. Mô phỏng config validation failure.
7. Pause Canary và route về v1/C1.
8. Xác minh candidate không còn nhận request mới và secret cũ vẫn theo policy.
9. Ghi release ID, image digest, config revision và quyết định.

### Nhật ký lab

| Mốc | App | Config | Traffic | Config health | Quyết định |
| --- | --- | --- | --- | --- | --- |
| Baseline | v1 | C1 | v1 100% | PASS | Stable |
| Expand | v1 | C1 + C2 được tạo riêng | v1 100% | Validation PASS | Continue |
| Candidate | v2 | C2 | v1 95%, v2 5% | PASS | Observe |
| Rotation | v1/v2 | Secret A/B overlap | Mixed | Auth PASS | Drain A |
| Failure drill | v2 | C2 invalid | Candidate | Validation FAIL | Pause/rollback |
| Recovery | v1 | C1 | v1 100% | PASS | Verify |
| Contract | v2 | C2/C3 | v2 100% | Legacy usage 0 | Retire after approval |

Các trạng thái là ví dụ. Ghi Pod UID, app version, config revision, secret version reference, timestamp và kết quả kiểm tra. Không ghi secret value vào nhật ký.

## 19. Tự kiểm tra kiến thức

1. Vì sao config version phải được theo dõi độc lập với application version?
2. Những tổ hợp nào cần có trong compatibility matrix khi Rolling Update và rollback?
3. Vì sao thêm key mới có thể làm app cũ lỗi dù không xóa key nào?
4. Phân biệt ConfigMap dùng qua environment variable và volume mount khi object được cập nhật.
5. Vì sao subPath không phù hợp nếu mong chờ projected config update?
6. Tại sao versioned immutable ConfigMap giúp Blue-Green và rollback?
7. Khi nào nên dùng default và khi nào nên fail closed?
8. Vì sao không nên đổi type hoặc unit của key hiện tại tại chỗ?
9. Thứ tự rotation credential A sang B có overlap là gì?
10. Vì sao client cần trust CA mới trước khi server chuyển certificate mới?
11. Nếu ConfigMap volume đã đổi nhưng app vẫn dùng snapshot cũ, cần xử lý gì?
12. Vì sao tắt feature flag không đảo side effect đã xảy ra?
13. Secret revision nên được ghi nhận thế nào để không lộ credential?
14. Điều kiện nào cần đạt trước khi retire key cũ hoặc thu hồi credential cũ?

**Gợi ý đối chiếu:** (1) cùng binary có thể chạy với config khác nhau và config thay đổi độc lập; (2) v1/C1, v1/C2 nếu có thể xuất hiện, v2/C1 và v2/C2; (3) parser strict có thể từ chối unknown key; (4) env của process không tự đổi, volume projected có thể cập nhật nhưng app phải reload; (5) subPath không nhận projected update như volume mount thông thường; (6) mỗi pool pin đúng revision, tránh thay đổi bất ngờ; (7) default cho hành vi an toàn, fail closed cho auth/security/critical business config; (8) app cũ có thể parse sai hoặc hiểu sai semantics; (9) tạo B, cấp cho v2, rollout client, xác minh không còn A rồi revoke A; (10) tránh client từ chối certificate mới; (11) validate snapshot rồi atomically reload hoặc rollout Pod; (12) dữ liệu, payment, event hoặc notification đã phát sinh vẫn tồn tại; (13) dùng secret version/reference ID không nhạy cảm; (14) mọi app/worker/region đã chuyển, usage cũ bằng 0, rollback window kết thúc và owner phê duyệt.

---

**Nguyên tắc vận hành:** coi cấu hình là contract có version. Thêm key mới theo hướng additive, giữ key cũ trong mixed-version và rollback window, pin config revision theo pool khi cần, xác minh app đã nạp đúng revision và xoay credential có giai đoạn overlap. Chỉ retire key hoặc thu hồi secret cũ sau khi mọi consumer đã chuyển và có bằng chứng runtime.
