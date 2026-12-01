# Kiểm tra phân phối cấu hình tới tất cả instance và phát hiện cập nhật một phần

Một thay đổi cấu hình có thể được lưu thành công ở control plane nhưng chưa tới tất cả instance đang chạy. Một số Pod có thể đã nhận revision mới, Pod khác vẫn giữ giá trị cũ; một region đã reload secret nhưng region còn lại chưa cập nhật; hoặc file cấu hình trên container đã đổi nhưng ứng dụng vẫn dùng giá trị được cache trong memory. Nếu chỉ kiểm tra ConfigMap, Secret hay trang quản trị trung tâm, đội vận hành có thể tưởng toàn bộ hệ thống đã cập nhật trong khi fleet đang chạy nhiều cấu hình khác nhau.

Bài học này thuộc chương **Cấu hình và bí mật** của DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, module so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro. Nội dung hướng dẫn xác minh cấu hình đã được phân phối và nạp tới mọi instance, phát hiện cập nhật một phần hoặc cấu hình lệch phiên bản, thiết kế revision/acknowledgement, quan sát trạng thái theo Pod và region, xử lý cập nhật thất bại, cùng kiểm soát secret rotation trên Kubernetes hoặc cloud.

## 1. Phân biệt cấu hình đã lưu, đã phân phối và đã được ứng dụng

Một cấu hình đi qua nhiều lớp trước khi thực sự ảnh hưởng tới hành vi service:

1. Người vận hành hoặc pipeline tạo revision mới tại nguồn cấu hình.
2. Control plane lưu và công bố revision.
3. Agent, kubelet, sidecar hoặc application client nhận thay đổi.
4. File, environment hoặc remote configuration cache được cập nhật.
5. Ứng dụng đọc và validate giá trị mới.
6. Ứng dụng áp dụng cấu hình vào runtime.
7. Instance báo nhận revision và hoạt động với cấu hình đó.

Các trạng thái này không tương đương:

| Trạng thái | Ý nghĩa | Bằng chứng |
| --- | --- | --- |
| Published | Revision đã được lưu ở nguồn trung tâm | Config version/revision tại control plane |
| Delivered | Cơ chế phân phối đã gửi revision tới instance/agent | Delivery status, watch event hoặc agent acknowledgement |
| Mounted/available | File hoặc environment chứa cấu hình mới đã có mặt | File metadata, mounted revision hoặc Pod template |
| Loaded | Process đã đọc và parse cấu hình mới | Application-reported loaded revision |
| Applied | Runtime đã chuyển sang dùng cấu hình mới | Active revision và behavior/health check |
| Acknowledged | Instance xác nhận đã áp dụng revision | Ack record kèm instance ID và timestamp |

Một ConfigMap có resourceVersion mới không chứng minh tất cả process đã reload. Một Secret được mount thành file mới cũng không chứng minh ứng dụng đã đọc file. Cần đo tới trạng thái **Applied** nếu mục tiêu là xác nhận hành vi runtime.

## 2. Vì sao cập nhật cấu hình có thể chỉ tới một phần fleet?

Một số nguyên nhân thường gặp:

- Pod không được restart nên environment variable vẫn giữ giá trị lúc container khởi tạo.
- ConfigMap/Secret được mount qua subPath, nên nội dung mount không tự cập nhật theo cách volume thông thường.
- Kubelet chưa đồng bộ projected volume; cập nhật có thể có độ trễ.
- Ứng dụng không watch file, không poll remote config hoặc cache giá trị cũ trong memory.
- File đã thay đổi nhưng watcher theo dõi inode/file cũ nên bỏ lỡ sự kiện replace.
- Một replica không truy cập được config service hoặc secret provider.
- Agent/sidecar lỗi, mất kết nối hoặc bị giới hạn quyền.
- Một region/cluster có network partition hoặc policy khác.
- Rollout bị pause, Pod mới không schedule được hoặc readiness gate thất bại.
- Nhiều nguồn cấu hình có precedence khác nhau và một nguồn override giá trị mới.
- Secret rotation thay credential ở provider nhưng connection pool vẫn giữ session dùng credential cũ.
- Instance đang chạy version ứng dụng không hiểu schema/config revision mới.
- Một pipeline khác ghi revision mới hơn trong lúc rollout đang diễn ra.

Do đó, cần theo dõi trạng thái trên từng instance và so sánh với revision mong muốn. Không suy luận rằng “đã publish” nghĩa là “đã áp dụng trên toàn hệ thống”.

## 3. Xác định nguồn cấu hình chuẩn và revision

Trước khi phân phối, cần biết đâu là source of truth cho mỗi nhóm cấu hình:

- ConfigMap, manifest hoặc Helm values trong Kubernetes.
- Secret manager hoặc cloud provider secret store.
- Remote configuration service/feature flag platform.
- File được đóng gói cùng artifact.
- Environment variables do Deployment/Job inject.
- Service discovery hoặc control plane của service mesh.
- Database-backed configuration.

Không nên để cùng một key được sửa thủ công ở nhiều nguồn mà không có precedence rõ. Nếu file local, environment variable và remote config cùng chứa PAYMENT_TIMEOUT, cần xác định nguồn nào thắng và cách phát hiện override.

### Mỗi lần thay đổi nên có revision định danh

Một config revision nên có metadata:

| Trường | Mục đích |
| --- | --- |
| config_name | Tên bộ cấu hình |
| revision | Version bất biến hoặc sequence tăng đơn điệu |
| environment | Môi trường áp dụng |
| scope | Service, namespace, cluster, region hoặc tenant |
| schema_version | Phiên bản cấu trúc cấu hình |
| created_at | Thời điểm tạo |
| created_by | Pipeline/actor tạo thay đổi |
| change_id | Ticket/release/change record |
| content_digest | Kiểm tra nội dung không bị thay đổi ngoài ý muốn; quản lý phù hợp với dữ liệu nhạy cảm |
| status | Draft, published, deploying, applied, superseded hoặc failed |

Ưu tiên revision ID bất biến thay vì chỉ dựa vào timestamp. Timestamp có thể lệch giữa hệ thống và không đủ để phân biệt hai revision được tạo gần nhau.

Không đưa giá trị secret vào revision label, log hoặc metric. Với secret, dùng version ID/opaque revision do secret manager cấp. Nếu dùng digest, đánh giá nguy cơ suy đoán secret có entropy thấp; không công khai checksum có thể hỗ trợ dictionary attack.

## 4. Phân biệt cấu hình tĩnh, cấu hình động và secret

Không phải mọi loại cấu hình có cùng cách phân phối hoặc reload.

| Loại | Ví dụ | Cách áp dụng phổ biến | Rủi ro cập nhật một phần |
| --- | --- | --- | --- |
| Build-time/static | Endpoint compile-time, feature được đóng gói | Build artifact mới | Instance cũ cần rollout mới |
| Environment variable | DB host, pool size, log level | Đọc lúc process/container start | Process đang chạy không tự nhận giá trị mới |
| Mounted file | YAML/JSON/TOML, certificate | Volume/projected volume, file watcher hoặc reload | File có thể mới nhưng process chưa reload |
| Remote dynamic config | Feature flag, timeout, rate limit | Watch/stream/poll và apply runtime | Instance có thể nhận revision ở thời điểm khác nhau |
| Secret | Password, API key, private key | Secret volume, external secret provider hoặc secret agent | Credential rotation có thể lệch giữa app và provider |
| Service discovery | Endpoint, cluster membership | DNS, registry, mesh control plane | Cache/connection có thể giữ endpoint cũ |

Đối với cấu hình thay đổi cần restart process, phải coi config update như một rollout. Đối với dynamic config, cần cơ chế validate, apply atomic và báo active revision.

## 5. Kubernetes ConfigMap và Secret: semantics cần biết

Kubernetes cung cấp nhiều cách đưa ConfigMap/Secret vào container. Cách sử dụng ảnh hưởng trực tiếp tới khả năng cập nhật.

### Environment variables

Khi ConfigMap hoặc Secret được tham chiếu qua env/envFrom, giá trị được đưa vào môi trường container lúc container được tạo. Thay đổi object nguồn không tự thay environment variable trong process đang chạy. Cần tạo Pod mới để process nhận giá trị mới.

### Volume mount thông thường

ConfigMap/Secret được mount thành volume thông thường có thể được kubelet cập nhật sau một khoảng trễ. Thời điểm phụ thuộc cơ chế sync và cache của kubelet. Ứng dụng vẫn phải đọc lại file hoặc watch thay đổi để áp dụng giá trị mới.

### subPath

File ConfigMap/Secret mount qua subPath không nhận cập nhật tự động như volume mount thông thường. Nếu cần cập nhật, phải restart Pod hoặc chọn cơ chế mount/reload khác đã được kiểm chứng.

### Process cache

Ngay cả khi file trong container đã thay đổi, process có thể vẫn giữ cấu hình cũ trong memory. Cần kiểm tra active config revision do ứng dụng báo ra, không chỉ kiểm tra file tồn tại.

### Secret không phải secret manager đầy đủ

Kubernetes Secret giúp phân phối dữ liệu nhạy cảm tới workload, nhưng cần cấu hình RBAC, encryption at rest, audit và hạn chế quyền đọc. Giá trị trong manifest/output có thể bị lộ nếu in ra terminal hoặc log. Không dùng lệnh xuất toàn bộ Secret thành YAML trong log chia sẻ để kiểm tra cập nhật; hãy kiểm tra metadata/version và trạng thái ứng dụng theo cách không hiển thị nội dung secret.

## 6. Thiết kế revision bất biến và rollout cấu hình

Một cách đáng tin cậy là tạo revision mới bất biến thay vì sửa trực tiếp một object dùng chung rồi hy vọng mọi instance cập nhật cùng lúc.

Ví dụ:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-config-r42
  namespace: checkout
  labels:
    app: checkout-api
    config-revision: "42"
immutable: true
data:
  application.yaml: |
    requestTimeoutMs: 1800
    pricingEndpoint: http://pricing.checkout.svc
    cacheTtlSeconds: 120
~~~

Deployment tham chiếu revision cụ thể:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: checkout
spec:
  template:
    metadata:
      annotations:
        config.example.com/revision: "42"
    spec:
      containers:
        - name: api
          image: registry.example.com/checkout-api:v5
          volumeMounts:
            - name: app-config
              mountPath: /etc/checkout
              readOnly: true
      volumes:
        - name: app-config
          configMap:
            name: checkout-config-r42
~~~

Ví dụ này minh họa ConfigMap bất biến và Pod template được gắn revision. Khi revision đổi, cập nhật tham chiếu/annotation trong Pod template sẽ tạo rollout mới. immutable: true bảo vệ object khỏi bị sửa nội dung; cần tạo object revision mới khi thay đổi cấu hình.

Với Secret, có thể dùng tên/version reference hoặc external secret provider revision. Tránh đặt secret value trong annotation hoặc label. Nếu pipeline dùng checksum để kích hoạt rollout, chỉ lưu metadata an toàn và đánh giá nguy cơ lộ thông tin qua hash.

### Lợi ích của revision bất biến

- Có thể xác định Pod nào đang dùng revision nào.
- Dễ so sánh desired state và observed state.
- Không bị object sửa giữa lúc một số Pod đang khởi động.
- Có thể quay lại revision cũ nếu còn tương thích và chưa bị thu hồi.
- Dễ audit change record và người tạo.
- Hỗ trợ canary cấu hình theo một nhóm Pod trước khi rollout toàn fleet.

Không giữ vô hạn các revision có secret cũ. Retention phải cân bằng khả năng rollback với chính sách thu hồi credential và bảo mật.

## 7. Quy trình phân phối cấu hình theo từng giai đoạn

Một quy trình có kiểm soát thường gồm:

1. **Prepare:** tạo revision, schema validation và kiểm tra policy.
2. **Compatibility check:** xác nhận phiên bản ứng dụng hiện tại hiểu cấu hình mới.
3. **Canary:** phân phối tới một nhóm nhỏ Pod/region/tenant.
4. **Observe:** xác nhận instance đã load và apply đúng revision; kiểm tra behavior.
5. **Expand:** rollout tới các nhóm còn lại theo batch.
6. **Converge:** đối chiếu inventory, bảo đảm mọi instance mục tiêu đã áp dụng.
7. **Close:** ghi nhận revision, bằng chứng, ngoại lệ và trạng thái hoàn tất.

Nếu một batch không hội tụ, pause batch tiếp theo. Không tiếp tục rollout chỉ vì control plane đã published revision mới.

### Sơ đồ phân phối

~~~text
Create config revision R42
          |
          v
Validate schema / policy
          |
          v
Canary instances receive R42
          |
          v
Check loaded + applied revision
          |
      +---+---+
      |       |
      v       v
    PASS     FAIL
      |       |
      v       v
Expand to   Hold / repair /
next batch  rollback config
      |
      v
Compare every target instance
      |
      v
All targets applied R42?
      |
      v
Close configuration rollout
~~~

## 8. Xác nhận phân phối tới tất cả instance

Muốn phát hiện cập nhật một phần, phải có danh sách instance mục tiêu và trạng thái quan sát được của từng instance.

Với mỗi Pod/VM/agent, cần biết:

- Instance ID hoặc Pod UID.
- Service, namespace, cluster và region.
- Application version.
- Desired config revision.
- Delivered revision.
- Loaded revision.
- Active/applied revision.
- Thời điểm nhận và áp dụng.
- Kết quả validation.
- Lý do lỗi hoặc trạng thái stale.

### Desired revision và observed revision

Đây là phép so sánh cốt lõi:

| Instance | Desired | Loaded | Applied | Kết luận |
| --- | --- | --- | --- | --- |
| checkout-7d8a | R42 | R42 | R42 | Converged |
| checkout-91bc | R42 | R42 | R41 | File mới có nhưng process chưa apply |
| checkout-a2f1 | R42 | R41 | R41 | Chưa nhận revision |
| checkout-c3e9 | R42 | R42 | Error | Parse/validation/apply thất bại |
| checkout-e4d0 | R42 | Unknown | Unknown | Mất telemetry hoặc instance không báo trạng thái |

Không coi Unknown là thành công. Cần xác định instance còn hoạt động không, telemetry có bị mất không và config agent có kết nối không.

### Coverage và convergence

Có thể tính tỷ lệ instance đã áp dụng:

$$
\text{Applied coverage} =
\frac{\text{Số instance mục tiêu đã apply revision}}{\text{Tổng số instance mục tiêu đang hoạt động}}
\times 100\%
$$

Ví dụ có 50 Pod mục tiêu, 48 Pod đã báo Applied R42; coverage là 96%. Nếu yêu cầu release là tất cả replica phải cùng revision, 96% chưa phải PASS. Hai Pod còn lại cần được xác định trạng thái, không được bỏ qua bằng cách chỉ xem tỷ lệ tổng.

Nếu autoscaler tạo Pod mới trong lúc rollout, inventory mục tiêu phải cập nhật theo desired replica/selector. Một Pod mới cần tự nhận revision hiện hành trước khi Ready.

## 9. Acknowledgement từ application

Delivery acknowledgement của agent chỉ cho biết agent đã nhận dữ liệu. Để xác minh cấu hình thực sự có hiệu lực, ứng dụng nên báo revision mà process đang sử dụng.

Một status endpoint nội bộ có thể trả:

~~~json
{
  "instance_id": "checkout-7d8a",
  "application_version": "v5.2.1",
  "desired_config_revision": "42",
  "loaded_config_revision": "42",
  "active_config_revision": "42",
  "config_status": "applied",
  "last_config_apply_at": "2026-11-30T08:30:00Z"
}
~~~

Không đưa nội dung cấu hình hoặc secret value vào endpoint này. Chỉ trả revision ID, trạng thái và metadata an toàn. Endpoint cần được bảo vệ theo network/auth policy và không tiết lộ chi tiết nội bộ cho caller không được phép.

### Khi nào ứng dụng nên acknowledge?

Chỉ acknowledge Applied sau khi:

1. Đã nhận đúng revision.
2. Parse và validate toàn bộ cấu hình.
3. Kiểm tra dependency/credential bắt buộc.
4. Tạo tài nguyên mới cần thiết.
5. Chuyển runtime sang cấu hình mới một cách atomic.
6. Kiểm tra nhanh hành vi sau apply.

Nếu process chỉ nhận event nhưng chưa reload connection pool hoặc client, trạng thái phải là Loaded/PendingApply, chưa phải Applied.

## 10. Áp dụng cấu hình atomic trong process

Ứng dụng không nên cập nhật từng field đang được nhiều request đọc mà không có cơ chế đồng bộ. Một request có thể thấy nửa cấu hình cũ và nửa cấu hình mới, gây trạng thái không nhất quán.

Mẫu an toàn:

1. Đọc toàn bộ revision mới vào một object riêng.
2. Parse và validate toàn bộ object.
3. Khởi tạo client/pool mới nếu cấu hình yêu cầu.
4. Chạy kiểm tra nhanh với tài nguyên mới.
5. Hoán đổi reference/config snapshot trong một thao tác atomic hoặc cơ chế đồng bộ phù hợp.
6. Để request đang chạy kết thúc với snapshot cũ nếu cần.
7. Đóng tài nguyên cũ sau thời gian drain.
8. Báo Applied revision mới.

Nếu bất kỳ bước bắt buộc nào thất bại, giữ snapshot đang hoạt động và báo ApplyFailed. Không để process chạy với một phần cấu hình mới.

### Ví dụ pseudocode

~~~text
on_config_revision(revision):
    candidate = fetch_complete_revision(revision)
    parsed = parse(candidate)
    validate_schema(parsed)
    validate_policy(parsed)

    new_clients = build_required_clients(parsed)
    run_safe_checks(new_clients)

    atomic_swap(active_config, parsed, new_clients)
    drain_and_close(old_clients)

    report_status(revision, "applied")
~~~

Pseudocode cần được hiện thực theo ngôn ngữ/runtime của service. Với resource như connection pool, file handle hoặc TLS context, phải xác định vòng đời và cách đóng an toàn. Không acknowledge thành công trước khi swap hoàn tất.

## 11. Phát hiện cập nhật một phần bằng inventory và drift detection

Một hệ thống quản lý cấu hình nên có inventory các instance mục tiêu và observed revision. So sánh desired với observed theo chu kỳ và sau mỗi đợt update.

Các trạng thái hữu ích:

| Trạng thái | Điều kiện | Hành động |
| --- | --- | --- |
| Converged | Applied revision bằng desired revision | Không cần hành động |
| PendingDelivery | Chưa nhận revision | Kiểm tra agent, network, permissions và control plane |
| PendingApply | Đã load nhưng chưa active | Kiểm tra warm-up/resource initialization |
| ApplyFailed | Validation hoặc apply lỗi | Giữ revision cũ, điều tra lỗi và sửa config |
| Stale | Revision active cũ hơn desired quá thời gian cho phép | Alert, pause rollout hoặc restart theo policy |
| Drifted | Runtime config khác desired do override/manual edit | Xác định nguồn ghi và reconcile |
| Unknown | Không có telemetry/heartbeat | Kiểm tra instance/agent và không tính vào PASS |
| OutOfScope | Instance không thuộc target rollout | Ghi rõ lý do loại trừ và owner |

### Drift có thể đến từ nhiều nguồn

Ví dụ Deployment yêu cầu ConfigMap R42 nhưng một init script ghi đè file local; application environment variable lại có precedence cao hơn file. Pod có thể báo R42 từ volume nhưng hành vi thực tế vẫn dùng giá trị khác.

Để phát hiện, ứng dụng nên báo **active revision** của snapshot thực tế, không chỉ tên ConfigMap được mount. Với cấu hình ghép từ nhiều nguồn, có thể báo revision vector:

~~~json
{
  "active_config": {
    "application": "R42",
    "feature_flags": "F18",
    "database_secret_version": "S9",
    "tls_bundle_version": "T12"
  }
}
~~~

Revision vector giúp xác định một instance dùng đúng app config nhưng secret hoặc certificate còn cũ. Không đưa giá trị bí mật vào vector.

## 12. Phát hiện cập nhật một phần ở nhiều cluster/region

Với hệ thống nhiều cluster hoặc region, một revision có thể được publish toàn cục nhưng rollout riêng từng vùng. Cần theo dõi convergence theo từng scope:

- Environment.
- Cluster.
- Namespace/service.
- Region/zone.
- Tenant/cohort nếu cấu hình có phạm vi riêng.
- Replica/instance.

Ví dụ:

| Region | Target instances | Applied R42 | Coverage | Trạng thái |
| --- | ---: | ---: | ---: | --- |
| ap-southeast-1 | 30 | 30 | 100% | Converged |
| ap-southeast-2 | 24 | 22 | 91,7% | Partial |
| eu-west-1 | 18 | 0 | 0% | Not started |

Không dùng coverage toàn cầu để che một region chưa cập nhật. Nếu cấu hình thay đổi semantics giữa region, version skew có thể gây lỗi service-to-service hoặc dữ liệu khác nhau.

### Kiểm tra theo scope

1. Xác nhận target inventory của mỗi region.
2. So sánh desired/loaded/applied revision theo instance.
3. Kiểm tra network path tới config service/secret provider.
4. Xem policy/identity của workload tại region lỗi.
5. Đánh giá service dependency và traffic đang đi qua các version khác nhau.
6. Pause region lỗi hoặc giữ traffic ở stable nếu contract chưa tương thích.
7. Chỉ đánh dấu global convergence khi mọi scope bắt buộc đều đạt.

Nếu region được phép rollout chậm theo lịch, trạng thái phải là Pending/NotStarted có chủ đích, không phải Converged.

## 13. Kiểm tra cấu hình và schema trước khi phân phối

Nhiều lỗi cập nhật một phần thực chất bắt đầu từ một revision không hợp lệ đối với một số version ứng dụng.

Các kiểm tra trước publish:

- Parse cú pháp YAML/JSON/TOML.
- Validate schema và kiểu dữ liệu.
- Kiểm tra required field, enum và range.
- Kiểm tra endpoint, hostname, port và URL format.
- Kiểm tra timeout, retry, pool size và rate limit có giá trị hợp lý.
- Kiểm tra cross-field constraint, ví dụ min pool không lớn hơn max pool.
- Kiểm tra secret reference tồn tại và quyền truy cập.
- Kiểm tra app version hỗ trợ schema version.
- Kiểm tra policy theo environment/region/tenant.
- So sánh với revision trước để phát hiện thay đổi nguy hiểm.

### Ví dụ JSON Schema đơn giản

~~~json
{
  "type": "object",
  "required": ["requestTimeoutMs", "pricingEndpoint"],
  "properties": {
    "requestTimeoutMs": {
      "type": "integer",
      "minimum": 100,
      "maximum": 10000
    },
    "pricingEndpoint": {
      "type": "string",
      "format": "uri"
    },
    "cacheTtlSeconds": {
      "type": "integer",
      "minimum": 0,
      "maximum": 86400
    }
  },
  "additionalProperties": false
}
~~~

Schema thực tế cần phù hợp với format và version ứng dụng. additionalProperties: false có thể làm client cũ từ chối field mới; nếu cần rollout nhiều version, hãy định nghĩa compatibility policy rõ ràng.

## 14. Cập nhật cấu hình có tương thích phiên bản

Trong Rolling Update, Blue-Green hoặc Canary, Pod cũ và mới có thể cùng tồn tại. Một config revision mới cần được hỗ trợ bởi tất cả version nhận nó.

Một số nguyên tắc:

- Add field trước, dùng default tương thích, rồi mới yêu cầu field đó.
- Không đổi semantics của key hiện hữu mà không đổi version/schema.
- Không đổi kiểu dữ liệu từ string sang integer trong cùng revision nếu client cũ parse khác.
- Giữ enum mới tương thích với consumer cũ hoặc dùng fallback an toàn.
- Tách config schema version khỏi application version.
- Dùng config capability check để xác nhận app hiểu revision trước khi phân phối.
- Duy trì revision cũ trong rollback window nếu còn instance cần.

### Config compatibility matrix

| Application version | Config R41 | Config R42 | Kết luận |
| --- | --- | --- | --- |
| app v4 | Supported | Unsupported: field mới bắt buộc | Không gửi R42 cho app v4 |
| app v5 | Supported | Supported | Có thể nhận R42 |
| app v6 | Supported | Supported | Có thể nhận R42 |

Nếu app v4 vẫn đang chạy trong một region, không publish R42 tới toàn fleet trước khi có policy xử lý version cũ. Có thể rollout app v5 trước, rồi rollout config R42 theo cohort; hoặc giữ hai config revision theo version trong giai đoạn chuyển tiếp.

## 15. Secret rotation và cập nhật một phần

Secret rotation là trường hợp đặc biệt vì thay credential tại provider và áp dụng credential trong ứng dụng có thể xảy ra ở các thời điểm khác nhau.

Một quy trình rotation an toàn thường dùng giai đoạn overlap:

1. Tạo credential mới và cho phép cả credential cũ/mới cùng hợp lệ.
2. Phân phối secret version mới tới một nhóm instance.
3. Xác nhận ứng dụng đã load và tạo kết nối mới bằng credential mới.
4. Mở rộng tới toàn bộ instance mục tiêu.
5. Kiểm tra không còn instance hoặc connection sử dụng credential cũ.
6. Thu hồi credential cũ sau khi fleet hội tụ và hết thời gian drain.

Không thu hồi credential cũ ngay khi secret manager báo version mới đã được tạo. Pod có thể chưa nhận, process chưa reload hoặc connection pool vẫn giữ session cũ.

### Kiểm tra secret rotation

- Secret version mong muốn và version đang active trên mỗi instance.
- Số lần xác thực thất bại theo credential version nếu có thể đo an toàn.
- Kết nối mới thành công sau rotation.
- Connection pool đã refresh/drain theo policy.
- Certificate expiry, trust chain và mTLS handshake.
- Không còn workload cũ ngoài inventory.
- Credential cũ đã được thu hồi đúng thời điểm.

Không log secret, token, private key hoặc connection string. Log revision ID và kết quả xác thực, không log credential value.

### Certificate rotation

Với TLS certificate, có thể cần phân phối CA bundle mới trước, sau đó certificate mới, rồi mới bỏ CA cũ. Nếu client và server cập nhật không cùng lúc, handshake có thể thất bại. Dùng trust overlap và xác minh cả hai chiều client/server trước khi thu hồi certificate cũ.

## 16. Cập nhật dynamic config và feature flag

Dynamic config có thể được gửi qua stream/watch hoặc polling. Cần định nghĩa rõ:

- Cơ chế nhận update và heartbeat.
- Poll interval/lease timeout.
- Revision ordering và cách bỏ qua event cũ.
- Hành vi khi mất kết nối tới config service.
- Cache TTL và fallback.
- Apply atomic và acknowledgement.
- Cách rollback revision.

Nếu instance nhận R43 rồi mới nhận event R42 bị trễ, nó không được ghi đè cấu hình mới hơn. Dùng sequence/version đơn điệu hoặc compare-and-swap để chỉ apply revision hợp lệ.

### Feature flag không phải lúc nào cũng là config toàn cục

Feature flag có thể có targeting theo user/tenant/region và thay đổi theo thời gian. Khi kiểm tra distribution, cần phân biệt:

- SDK đã nhận snapshot mới.
- Flag rule đã được evaluate theo context.
- Kết quả flag của user cụ thể.
- Flag có consistency/propagation SLA nào.

Không chỉ nhìn flag dashboard. Kiểm tra SDK version, last sync time, evaluation result và fallback khi offline. Với flag điều khiển side effect quan trọng, phải có default an toàn nếu không thể tải rule.

## 17. Quan sát và alert cho configuration rollout

Một dashboard cấu hình nên hiển thị desired revision, applied coverage, stale/failed/unknown instance và thời gian hội tụ.

Metric gợi ý:

| Metric | Kiểu | Ý nghĩa |
| --- | --- | --- |
| config_instances_target | Gauge | Số instance trong rollout scope |
| config_instances_applied | Gauge | Số instance báo applied revision mong muốn |
| config_apply_total | Counter | Số lần apply thành công/thất bại theo kết quả |
| config_apply_duration_seconds | Histogram | Thời gian nhận tới khi apply |
| config_last_success_timestamp_seconds | Gauge | Thời điểm apply thành công gần nhất |
| config_revision_info | Info/gauge convention | Revision đang active trên instance |
| config_agent_connected | Gauge | Agent/client còn kết nối không |
| config_drift_instances | Gauge | Số instance có observed revision khác desired |

Tên metric là gợi ý; instrumentation cần thống nhất label và semantics. Không đưa config value hoặc secret vào label.

### Alert có thể hành động

- Applied coverage không đạt 100% sau deadline rollout.
- Có instance stale lâu hơn ngưỡng cho phép.
- Có ApplyFailed hoặc validation error.
- Agent/client mất heartbeat hoặc không nhận revision.
- Desired revision thay đổi liên tục do nhiều writer.
- Secret rotation gần hoàn tất nhưng vẫn có instance dùng credential cũ.
- Một region chưa hội tụ trong khi traffic đã được route tới version yêu cầu config mới.
- Config apply làm error rate/latency hoặc dependency saturation tăng.

Với service critical, một instance chưa cập nhật có thể cần alert ngay cả khi coverage là 99,9%. Ngưỡng phải dựa trên mức độ ảnh hưởng và yêu cầu consistency; không mặc định mọi config đều cần update đồng thời.

### PromQL khái niệm

Số instance chưa áp dụng desired revision:

~~~promql
sum(config_instances_target) - sum(config_instances_applied)
~~~

Tỷ lệ apply coverage:

~~~promql
sum(config_instances_applied)
/
clamp_min(sum(config_instances_target), 1)
~~~

Số instance drift:

~~~promql
sum(config_drift_instances)
~~~

Các biểu thức chỉ đúng nếu metric được thiết kế cùng scope, revision và label semantics. Với nhiều revision rollout đồng thời, cần group/filter theo config_name, desired_revision, cluster và region; không cộng các scope chồng lặp.

## 18. Kubernetes: kiểm tra ConfigMap, Secret và Pod revision

Một số lệnh hỗ trợ kiểm tra metadata và trạng thái rollout:

~~~bash
kubectl get configmap -n checkout
kubectl describe configmap checkout-config-r42 -n checkout
kubectl get secret -n checkout
kubectl describe secret checkout-db-r9 -n checkout
kubectl get deployment checkout-api -n checkout -o yaml
kubectl get pods -n checkout -l app=checkout-api -o wide
kubectl describe pod <pod-name> -n checkout
kubectl rollout status deployment/checkout-api -n checkout
~~~

Các lệnh describe giúp xem metadata/key names và trạng thái, không nên xuất nội dung secret ra terminal/log chia sẻ. Khi cần xác minh file mount, dùng một thao tác trong container đã được bảo vệ để đọc metadata/revision hoặc gọi application status endpoint; không in giá trị nhạy cảm.

Kiểm tra revision theo Pod:

- Pod template annotation hoặc label chỉ ra desired config revision.
- Pod đang tham chiếu đúng ConfigMap/Secret version.
- Container restart time có sau lần cập nhật nếu dùng environment variable.
- Application status báo loaded/applied revision.
- Readiness chỉ đạt khi cấu hình critical đã được apply.
- EndpointSlice chỉ chứa Pod có thể phục vụ theo policy.

Nếu ConfigMap thay đổi nhưng Pod template không đổi, Deployment không tự tạo rollout chỉ vì nội dung ConfigMap thay đổi. Có thể dùng versioned object, checksum annotation cho config không nhạy cảm hoặc controller chuyên dụng để kích hoạt rollout có kiểm soát.

## 19. Xử lý khi một phần instance chưa cập nhật

Khi inventory phát hiện một số instance chưa hội tụ, không lập tức restart toàn bộ fleet. Trước tiên xác định lớp bị kẹt:

| Trạng thái | Cách điều tra | Hành động có thể phù hợp |
| --- | --- | --- |
| Chưa nhận revision | Agent connectivity, RBAC, DNS, network, control plane event | Khôi phục đường phân phối; retry có giới hạn |
| File chưa đổi | Volume mount, kubelet sync, subPath, object reference | Kiểm tra mount mode; restart có kiểm soát nếu cần |
| File đổi, process chưa load | File watcher, polling, process cache | Trigger reload hoặc restart instance |
| Load lỗi | Schema, parse, missing key, permission | Giữ active config cũ, sửa revision và publish revision mới |
| Load được nhưng apply lỗi | Pool/client init, dependency auth, resource allocation | Giữ snapshot cũ, khắc phục dependency rồi retry |
| Applied nhưng behavior lỗi | Giá trị hợp lệ về schema nhưng sai semantics | Rollback config hoặc disable feature, xác minh business metric |
| Instance Unknown | Pod/agent heartbeat, scrape gap, network | Khôi phục telemetry trước khi kết luận |
| Region lệch | Config endpoint, policy, replication và routing | Hold region, reconcile theo scope |

### Trình tự khắc phục

1. Freeze revision rollout và ghi lại desired revision.
2. Xuất inventory instance mục tiêu cùng observed status.
3. Phân loại PendingDelivery, PendingApply, ApplyFailed, Stale, Drifted hoặc Unknown.
4. Kiểm tra lỗi theo nhóm/region/version thay vì restart hàng loạt.
5. Sửa nguyên nhân ở source, agent, mount hoặc application reload.
6. Retry chỉ trên instance bị ảnh hưởng theo batch nhỏ.
7. Xác nhận active revision và behavior sau apply.
8. Đối chiếu lại toàn bộ inventory và đóng rollout khi mọi target đạt.

Nếu một số instance không thể cập nhật trong thời hạn, cần quyết định có thể giữ version skew an toàn không. Nếu không, remove chúng khỏi traffic hoặc dừng rollout theo runbook; không để instance cũ tiếp tục nhận request yêu cầu config mới.

## 20. Rollback cấu hình và phục hồi sau cập nhật sai

Config rollback khác với application rollback. Một bản code mới có thể cần config mới; quay config về bản cũ có thể làm code mới không hoạt động. Vì vậy, phải kiểm tra compatibility matrix giữa application version và config revision.

Một số lựa chọn:

- Quay về config revision trước nếu app hiện tại vẫn hỗ trợ.
- Tắt feature flag hoặc giảm phạm vi targeting.
- Roll-forward bằng revision sửa mới nếu config cũ không tương thích.
- Rollback application cùng config theo một cặp đã được kiểm chứng.
- Giữ secret overlap và sửa rollout trước khi thu hồi credential.

Không chỉnh sửa revision lịch sử tại chỗ để sửa nhanh. Tạo revision mới có audit trail, trừ khi nền tảng có quy trình rollback revision chính thức.

### Quy trình rollback config

1. Pause config rollout và xác định revision đang active trên từng instance.
2. Xác nhận revision trước tương thích với application version đang chạy.
3. Tạo rollback target hoặc revision mới khôi phục giá trị an toàn.
4. Canary config rollback trên nhóm nhỏ.
5. Kiểm tra loaded/applied acknowledgement và behavior.
6. Mở rộng tới các instance/region còn lại.
7. Xác nhận secret/connection pool/certificate đã chuyển về trạng thái mong muốn.
8. Ghi nhận revision bị lỗi, revision phục hồi và lý do.

Nếu config sai đã kích hoạt giao dịch hoặc side effect, khôi phục config không tự đảo các giao dịch đã phát sinh. Cần đối soát và compensation nghiệp vụ riêng.

## 21. Kết hợp config rollout với deployment strategy

Cấu hình và application release có thể được triển khai độc lập hoặc cùng lúc. Cần có thứ tự để tránh version skew không hợp lệ.

| Strategy | Cách phân phối config | Gate quan trọng |
| --- | --- | --- |
| Recreate | Chuẩn bị config trước khi tạo instance mới hoặc gắn config revision vào Pod template | Instance mới load/apply đúng trước khi mở traffic |
| Rolling Update | Rollout config theo Pod batch hoặc dùng versioned config gắn với từng ReplicaSet | Pod cũ/mới cùng tương thích trong thời gian overlap |
| Blue-Green | Gắn config revision riêng cho Green, warm và verify trước cutover | Green và Blue có thể cùng truy cập shared dependency; tránh ghi đè config/cache dùng chung |
| Canary | Phân phối config cho candidate cohort trước hoặc theo feature scope | Candidate báo đúng revision và behavior ổn định trước khi mở rộng |

### Khi config phải đi trước application

Ví dụ, thêm một endpoint hoặc CA bundle mới có thể cần phân phối trước để code mới kết nối được. Giữ cấu hình cũ trong thời gian overlap.

### Khi application phải đi trước config

Nếu config mới chứa field mà app cũ không hiểu, rollout app hỗ trợ schema mới trước. Sau khi đủ instance tương thích, mới phân phối config mới.

### Thay đổi secret

Credential overlap thường yêu cầu provider chấp nhận key mới trước, app chuyển dần sang key mới, rồi mới thu hồi key cũ. Đây là workflow phối hợp, không chỉ thay một Secret object.

## 22. Chính sách consistency và thời gian hội tụ

Không phải mọi cấu hình cần atomic update toàn fleet. Cần phân loại theo mức độ ảnh hưởng:

| Loại cấu hình | Mức consistency phù hợp | Ví dụ |
| --- | --- | --- |
| Critical security/credential revocation | Có thể cần thời hạn hội tụ rất ngắn hoặc coordinated cutover | Thu hồi credential bị lộ |
| Payment/risk policy | Cần version, audit và rollout gate chặt | Giới hạn giao dịch, fraud rule |
| Routing/service endpoint | Cần consistency đủ để tránh route tới backend không tương thích | Gateway destination |
| Feature flag | Có thể eventual consistency nếu semantics cho phép | Bật UI mới theo cohort |
| Logging verbosity | Thường có thể eventual consistency | Tăng log level khi điều tra |
| Cache TTL/optimization | Thường có thể rollout dần | Điều chỉnh TTL hoặc prefetch |

Định nghĩa convergence deadline cho từng loại. Ví dụ config logging có thể cho phép vài phút; credential bị lộ có thể yêu cầu disable ngay theo incident process. Không dùng cùng một SLA propagation cho mọi key.

### Atomicity ở phạm vi nào?

Các mức có thể là:

- Per-process: một process chuyển snapshot nguyên vẹn.
- Per-Pod: tất cả container liên quan trong Pod dùng cùng revision.
- Per-service: toàn bộ replica cùng hội tụ trong deadline.
- Per-region: mọi instance trong vùng đạt revision.
- Global: mọi region/cluster mục tiêu đạt revision.

Nếu không thể atomic toàn fleet, hãy thiết kế tương thích giữa các revision trong thời gian chuyển tiếp và báo rõ trạng thái partial.

## 23. Thực hành: phát hiện cập nhật cấu hình một phần cho Checkout API

**Bối cảnh:** Checkout API chạy 24 Pod trên ba region. Nhóm publish config R42 để đổi requestTimeoutMs và endpoint của Pricing Service. Sau 10 phút, control plane báo Published nhưng chỉ 21 Pod báo Applied R42; hai Pod vẫn ở R41 và một Pod không có heartbeat. Region A hội tụ hoàn toàn, Region B còn hai Pod cũ, Region C đã đủ.

### Phần A — Xác định trạng thái

1. Lấy target inventory 24 Pod và phân nhóm theo region.
2. So sánh desired, delivered, loaded và applied revision.
3. Xác định hai Pod ở Region B chưa nhận hay đã nhận nhưng chưa apply.
4. Kiểm tra Pod còn lại mất heartbeat có đang Ready/nhận traffic không.
5. Đối chiếu application version và config schema compatibility.

### Phần B — Tìm nguyên nhân

1. Kiểm tra ConfigMap reference/volume mount và Pod template annotation.
2. Xác định có dùng environment variable hoặc subPath không.
3. Kiểm tra config agent, RBAC, network và kubelet sync status.
4. Xem application log theo revision ID, không in giá trị secret.
5. Kiểm tra Pricing endpoint mới có truy cập được từ Region B không.
6. Xác minh connection pool/client có reload endpoint sau khi config đổi không.

### Phần C — Khắc phục có kiểm soát

1. Pause mở rộng config rollout tới các release tiếp theo.
2. Nếu hai Pod chưa nhận, sửa đường phân phối hoặc restart có kiểm soát theo policy.
3. Nếu process chưa reload, trigger reload/restart riêng sau khi xác nhận readiness và capacity.
4. Với Pod Unknown, khôi phục heartbeat hoặc remove khỏi traffic theo runbook.
5. Xác minh mỗi Pod báo Applied R42 và Pricing request đi đúng endpoint.

### Phần D — Đóng rollout

1. Đối chiếu lại inventory đủ 24 Pod mục tiêu.
2. Xác nhận không còn PendingDelivery, PendingApply, ApplyFailed, Stale hoặc Unknown.
3. So sánh error rate, latency và saturation theo region trước/sau.
4. Xác minh không còn request tới Pricing endpoint cũ ngoài policy.
5. Ghi revision, thời gian hội tụ, Pod/region xử lý và bằng chứng.

### Phiếu ghi kết quả

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| Source of truth | Config store, object/version và change ID |
| Target inventory | Tổng Pod/VM/agent theo service, cluster và region |
| Desired revision | Revision mục tiêu và schema version |
| Delivery | Instance nhận revision, timestamp và trạng thái agent |
| Application | Loaded/applied revision, validation result và app version |
| Partial update | Danh sách stale/failed/unknown instance và nguyên nhân |
| Recovery | Retry/reload/restart/rollback và scope thực hiện |
| Secret safety | Secret version ID, không lưu secret value |
| Behavior | Error, latency, dependency route và readiness sau apply |
| Convergence | Coverage, deadline, ngoại lệ và người chấp nhận |

## 24. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Phân biệt config Published, Delivered, Loaded, Applied và Acknowledged.
2. Giải thích vì sao ConfigMap/Secret update không đồng nghĩa process đã reload.
3. Phân biệt environment variable, volume mount, subPath và dynamic config.
4. Thiết kế config revision bất biến và source of truth rõ ràng.
5. Lập inventory desired/observed revision theo từng instance và region.
6. Tính applied coverage và phát hiện Pending, Stale, Drifted, Failed hoặc Unknown.
7. Thiết kế application acknowledgement và atomic config apply.
8. Validate schema, policy và compatibility trước khi phân phối.
9. Thực hiện secret/certificate rotation với overlap và xác minh connection mới.
10. Kết hợp config rollout với Recreate, Rolling Update, Blue-Green và Canary.
11. Xây dashboard/alert và runbook cho partial configuration update.
12. Rollback hoặc roll-forward cấu hình có kiểm tra tương thích và bằng chứng hội tụ.

Một lần cập nhật cấu hình chỉ được xem là hoàn tất khi các instance mục tiêu đã nhận, validate và áp dụng đúng revision theo consistency policy đã định nghĩa. Inventory theo instance/region, application acknowledgement và drift detection giúp phát hiện phần fleet còn stale hoặc unknown. Khi cấu hình được version hóa, rollout theo batch và có quy trình secret rotation rõ ràng, nhóm có thể xử lý cập nhật một phần mà không phải đoán trạng thái runtime từ control plane.
