# Triển khai cuốn chiếu, blue-green hoặc canary bằng công cụ đích

Khi phát hành một phiên bản mới, nhóm cần kiểm soát cách phiên bản đó đi vào môi trường đang phục vụ người dùng. Có ba chiến lược phổ biến: **rolling update** thay thế instance theo từng đợt, **blue-green** chuẩn bị môi trường mới rồi chuyển traffic, và **canary** đưa phiên bản mới đến một phần traffic trước khi mở rộng. Mỗi chiến lược có yêu cầu khác nhau về hạ tầng, thời gian triển khai, khả năng quan sát và cách quay lui.

Trong GitLab CI/CD, pipeline thường chịu trách nhiệm chọn artifact đã được build, gọi công cụ triển khai, chờ rollout, kiểm tra sức khỏe và dừng hoặc rollback khi điều kiện không đạt. Công cụ đích như Kubernetes/kubectl, Helm, Ingress controller, service mesh hoặc Argo Rollouts mới trực tiếp điều khiển workload và traffic. Cần thiết kế rõ ranh giới này để pipeline có thể kiểm soát release mà không tự giả định rằng lệnh deploy thành công đồng nghĩa ứng dụng đã hoạt động tốt.

## 1. Chọn chiến lược triển khai theo rủi ro và hạ tầng

| Chiến lược | Cách thay phiên bản | Ưu điểm | Chi phí/rủi ro chính |
|---|---|---|---|
| Rolling update | Thay instance cũ bằng instance mới theo từng batch. | Không cần duy trì hai môi trường đầy đủ; phù hợp deployment nhiều replica. | Có thời gian hai phiên bản cùng tồn tại; capacity và tương thích dữ liệu phải được tính trước. |
| Blue-green | Dựng môi trường mới song song, kiểm tra rồi chuyển traffic từ môi trường cũ sang mới. | Chuyển traffic nhanh và có đường quay lại rõ khi môi trường cũ còn nguyên. | Cần tài nguyên cho hai môi trường; dữ liệu và side effect dùng chung cần tương thích. |
| Canary | Chuyển một tỷ lệ traffic nhỏ đến phiên bản mới, đánh giá rồi tăng dần. | Giới hạn phạm vi ảnh hưởng ban đầu và có thể kiểm tra bằng traffic thực. | Cần routing theo trọng số, metrics đủ tin cậy và quy trình promote/abort. |

Không có chiến lược nào luôn tốt nhất. Rolling phù hợp khi workload có nhiều replica và ứng dụng tương thích giữa các phiên bản. Blue-green hữu ích khi cần đổi traffic nhanh và có thể duy trì hai môi trường. Canary phù hợp khi muốn đánh giá phiên bản mới trên traffic thật theo từng mức tăng.

```mermaid
flowchart TD
    A["Build và kiểm thử artifact bất biến"] --> B{"Chọn chiến lược deploy"}
    B --> C["Rolling: thay replica theo batch"]
    B --> D["Blue-green: dựng green song song"]
    B --> E["Canary: gửi một phần traffic"]
    C --> F["Chờ readiness và rollout status"]
    D --> G["Kiểm tra green rồi chuyển traffic"]
    E --> H["Đánh giá metrics rồi tăng tỷ lệ"]
    F --> I{"Health đạt?"}
    G --> I
    H --> I
    I -->|"Có"| J["Hoàn tất release và ghi nhận version"]
    I -->|"Không"| K["Dừng rollout / chuyển traffic lại / rollback"]
```

## 2. Chuẩn bị chung trước khi deploy

Ba chiến lược đều cần một đầu vào release có thể xác định chính xác. Pipeline nên build và kiểm thử artifact một lần, sau đó dùng cùng artifact cho staging và production.

Với container, ưu tiên image reference theo digest:

```text
registry.example.com/team/service@sha256:<image-digest>
```

Tag như `latest` hoặc `v2.3.0` giúp con người nhận diện nhưng có thể được cập nhật. Digest pin nội dung image mà job đã kiểm tra. Với package, dùng version bất biến và lưu checksum tương ứng.

Trước khi deploy, cần xác định:

- Image/package version và digest/checksum.
- Cluster, namespace, release name hoặc môi trường đích.
- Replica count, resource requests/limits và capacity dự phòng.
- Readiness, startup và liveness probes phù hợp với ứng dụng.
- Health endpoint, smoke test và ngưỡng metrics dùng để đánh giá.
- Chính sách database migration và tương thích giữa phiên bản cũ/mới.
- Người có quyền triển khai, protected environment và credential cần thiết.
- Thời hạn chờ, timeout và hành động khi rollout không đạt.

Không truyền secret trong image, artifact hoặc log. Credential deploy nên là protected CI/CD variable, external secret hoặc workload identity có quyền giới hạn theo namespace/môi trường.

## 3. Rolling update: thay instance theo từng đợt

Rolling update cập nhật workload từng phần. Trong lúc triển khai, một số replica chạy phiên bản cũ và số còn lại chạy phiên bản mới. Khi replica mới đạt readiness, bộ điều phối mới tiếp tục thay các replica tiếp theo.

### Kubernetes Deployment

Kubernetes Deployment hỗ trợ chiến lược `RollingUpdate`. Hai thông số quan trọng:

- `maxSurge`: số Pod bổ sung tối đa được tạo vượt replica mong muốn trong quá trình update. Có thể khai báo số nguyên hoặc phần trăm.
- `maxUnavailable`: số Pod tối đa được phép không sẵn sàng trong lúc update. Có thể khai báo số nguyên hoặc phần trăm.

Ví dụ:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: production
spec:
  replicas: 6
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/api@sha256:<image-digest>
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
```

`maxSurge: 2` cho phép tạo thêm tối đa hai Pod trong quá trình cập nhật; `maxUnavailable: 1` cho phép tối đa một Pod không sẵn sàng theo quy tắc rollout. Đây là ví dụ cấu hình, cần điều chỉnh theo capacity cluster, thời gian khởi động và khả năng chịu tải của ứng dụng.

Readiness probe quyết định Pod có được coi là sẵn sàng nhận traffic hay không. Liveness probe giúp phát hiện container cần khởi động lại. Không dùng liveness probe quá nhạy để kiểm tra dependency bên ngoài chập chờn, vì có thể khiến Kubernetes restart liên tục và làm sự cố nặng hơn.

### Triển khai bằng kubectl

Nếu pipeline thay image của Deployment đã tồn tại:

```bash
kubectl -n production set image deployment/api \
  api="${IMAGE_REF}"

kubectl -n production rollout status deployment/api \
  --timeout=5m
```

`IMAGE_REF` cần là image đã được publish và kiểm thử. `rollout status` chờ Deployment hoàn tất theo trạng thái của Kubernetes; timeout không tự chứng minh cần rollback, vì pipeline phải kiểm tra trạng thái và quyết định bước tiếp theo.

Có thể quản lý manifest trong repository rồi áp dụng:

```bash
kubectl apply -f k8s/production/deployment.yaml
kubectl -n production rollout status deployment/api --timeout=5m
```

Manifest cần được render hoặc cập nhật image digest trước khi apply. Không commit digest giả hoặc để pipeline vô tình dùng tag mutable trong manifest production.

### Triển khai bằng Helm

Helm có thể cập nhật release và chờ Kubernetes resources sẵn sàng:

```bash
helm upgrade --install api ./charts/api \
  --namespace production \
  --create-namespace \
  --set-string image.repository="${IMAGE_REPOSITORY}" \
  --set-string image.digest="${IMAGE_DIGEST}" \
  --wait \
  --timeout 5m \
  --atomic
```

Ví dụ giả định chart hỗ trợ trường `image.digest` và template tạo image reference theo dạng `repository@digest`. Nếu chart chỉ hỗ trợ `image.tag`, cần thay đổi chart theo quy ước của project. `--wait` yêu cầu Helm đợi resource đạt trạng thái sẵn sàng; `--atomic` yêu cầu Helm tự rollback release khi upgrade thất bại theo điều kiện Helm quản lý và implies wait. Nó không rollback database migration, message đã gửi hoặc side effect ngoài Helm.

### Khi nào rolling phù hợp?

- Ứng dụng chạy nhiều replica và có thể phục vụ khi một số replica đang được thay thế.
- Phiên bản cũ và mới có thể cùng chạy trong một khoảng thời gian.
- Load balancer chỉ gửi traffic đến Pod đã readiness.
- Cluster có capacity cho `maxSurge` và không vượt giới hạn tài nguyên.

Rolling có thể gây gián đoạn nếu chỉ có một replica, startup lâu, readiness probe sai hoặc ứng dụng không tương thích khi hai phiên bản cùng truy cập dữ liệu. Cần kiểm tra capacity và tương thích trước khi chọn.

## 4. Blue-green: chuẩn bị môi trường mới rồi chuyển traffic

Blue-green duy trì hai phiên bản/môi trường:

- **Blue** là môi trường hiện đang nhận traffic.
- **Green** là môi trường mới được dựng song song và kiểm tra trước khi nhận traffic.

Quy trình thường gồm:

1. Xác định blue đang phục vụ và ghi nhận image/version hiện tại.
2. Deploy release mới vào green, không đổi traffic production.
3. Chờ readiness và chạy smoke/integration test trực tiếp vào green.
4. Kiểm tra metrics, dependency và khả năng xử lý tải.
5. Chuyển route/load balancer/service selector từ blue sang green.
6. Theo dõi sau chuyển đổi; nếu có lỗi, chuyển route về blue.
7. Chỉ xóa blue sau thời gian ổn định và khi rollback không còn cần thiết.

### Ví dụ topology Kubernetes

Hai Deployment có label khác nhau:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-blue
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: api
      track: blue
  template:
    metadata:
      labels:
        app: api
        track: blue
    spec:
      containers:
        - name: api
          image: registry.example.com/team/api@sha256:<blue-digest>
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-green
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: api
      track: green
  template:
    metadata:
      labels:
        app: api
        track: green
    spec:
      containers:
        - name: api
          image: registry.example.com/team/api@sha256:<green-digest>
---
apiVersion: v1
kind: Service
metadata:
  name: api
  namespace: production
spec:
  selector:
    app: api
    track: blue
  ports:
    - port: 80
      targetPort: 8080
```

Service `api` ban đầu chọn Pod có `track: blue`. Sau khi green sẵn sàng, pipeline hoặc công cụ triển khai cập nhật selector sang `track: green`. Cách chuyển này có thể thực hiện bằng manifest được quản lý trong Git hoặc một lệnh/script có kiểm soát.

```bash
kubectl -n production patch service api \
  --type merge \
  -p '{"spec":{"selector":{"app":"api","track":"green"}}}'
```

Lệnh trên là ví dụ cho Service chỉ có hai selector này. Nếu Service có thêm selector bắt buộc, phải giữ lại các key đó trong patch. Với Ingress, Gateway API hoặc service mesh, chuyển traffic có thể được thực hiện bằng route/weight thay vì selector Service.

### Kiểm tra green trước khi chuyển traffic

Không nên chỉ kiểm tra Pod ở trạng thái Running. Cần xác nhận:

- Readiness probe thành công và EndpointSlice có endpoint green.
- Smoke test qua địa chỉ nội bộ hoặc route preview chỉ tới green.
- Kết nối database, cache, queue và dịch vụ phụ thuộc hoạt động.
- Metrics như error rate, latency, saturation không vượt ngưỡng.
- Các background worker không xử lý cùng một message hai lần ngoài dự kiến.

Sau khi chuyển traffic, giữ blue đủ lâu để có thể đổi route trở lại. Nếu blue và green cùng dùng database, cần bảo đảm schema và dữ liệu tương thích với cả hai phiên bản trong giai đoạn chuyển đổi.

### Ưu điểm và giới hạn

Blue-green cho phép chuyển traffic nhanh và rollback thường là chuyển route về blue. Đổi lại, môi trường green cần tài nguyên bổ sung, và hai phiên bản cùng hoạt động có thể gây xung đột nếu cả hai cùng chạy scheduled job, consumer hoặc migration. Cần thiết kế rõ component nào được phép active tại một thời điểm.

## 5. Canary: tăng traffic theo từng mức

Canary bắt đầu bằng cách gửi một phần traffic đến phiên bản mới, giữ phần còn lại ở phiên bản ổn định. Nhóm theo dõi hành vi của canary rồi tăng tỷ lệ nếu các chỉ số đạt yêu cầu.

Một chuỗi minh họa:

```text
5% -> 10% -> 25% -> 50% -> 100%
```

Các tỷ lệ và thời gian quan sát phải dựa trên lưu lượng, mức độ rủi ro và khả năng thống kê. Một dịch vụ có traffic thấp có thể không tạo đủ mẫu để kết luận ở 5% trong vài phút. Với thao tác rủi ro cao, cần cửa sổ quan sát dài hơn hoặc synthetic traffic bổ sung.

### Routing canary

Canary cần cơ chế phân luồng đến phiên bản mới. Tùy hạ tầng, cơ chế có thể là:

- Ingress controller hỗ trợ annotation/weight.
- Gateway API hoặc load balancer có weighted backend.
- Service mesh như Istio/Linkerd với routing policy phù hợp.
- Argo Rollouts tích hợp traffic routing.
- Tỷ lệ replica cũ/mới, nếu không có routing theo trọng số chính xác.

Chỉ tăng số replica canary không nhất thiết tạo đúng tỷ lệ traffic. Ví dụ, 1 Pod canary và 9 Pod stable không đảm bảo chính xác 10% request nếu load balancer, connection reuse hoặc request distribution không đồng đều. Khi cần tỷ lệ có kiểm soát, dùng traffic routing theo weight.

### Argo Rollouts canary

Argo Rollouts là controller Kubernetes hỗ trợ progressive delivery. Pipeline áp dụng đối tượng Rollout; controller điều khiển replica và thực hiện các bước canary. Ví dụ rút gọn:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: api
  namespace: production
spec:
  replicas: 10
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/api@sha256:<image-digest>
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
  strategy:
    canary:
      steps:
        - setWeight: 10
        - pause:
            duration: 5m
        - setWeight: 25
        - pause:
            duration: 10m
        - setWeight: 50
        - pause: {}
        - setWeight: 100
```

Ví dụ dùng replica-based canary nếu không cấu hình traffic router. Để điều khiển tỷ lệ request chính xác, cần cấu hình `trafficRouting` cho provider tương ứng và khai báo Service/Ingress hoặc routing resource theo tài liệu Argo Rollouts. `setWeight` khi có traffic routing yêu cầu controller điều chỉnh route; nếu không có, tỷ lệ được xấp xỉ bằng số replica.

Pipeline có thể quan sát rollout:

```bash
kubectl argo rollouts get rollout api -n production --watch
```

Nếu rollout được cấu hình pause chờ phê duyệt thủ công, người vận hành có thể promote hoặc abort bằng plugin CLI:

```bash
kubectl argo rollouts promote api -n production
kubectl argo rollouts abort api -n production
```

Lệnh `promote` tiếp tục rollout đang pause; `abort` yêu cầu controller dừng rollout canary và quay lại ReplicaSet stable theo khả năng của controller. Cần kiểm tra rollout status và traffic route sau thao tác.

### Đánh giá canary bằng metrics

Không promote chỉ vì Pod đã Ready. Theo dõi các chỉ số đại diện cho chất lượng người dùng:

- Tỷ lệ HTTP 5xx hoặc lỗi nghiệp vụ.
- Latency p95/p99 và timeout.
- Tỷ lệ request thành công theo endpoint/tenant.
- CPU, memory, restart count và saturation.
- Queue lag, consumer error và thời gian xử lý message.
- Chỉ số nghiệp vụ như thanh toán thất bại hoặc đơn hàng không hoàn tất.

Đặt baseline từ phiên bản stable và ngưỡng chấp nhận trước khi triển khai. So sánh canary với stable trong cùng khoảng thời gian và cùng nhóm traffic nếu có thể. Nếu canary có lỗi vượt ngưỡng, dừng tăng traffic, chuyển traffic về stable và điều tra.

## 6. Điều phối ba chiến lược từ GitLab CI/CD

GitLab pipeline có thể chia thành các job:

1. `validate_release`: xác nhận image digest, manifest và input môi trường.
2. `deploy`: gọi Helm/kubectl/Argo Rollouts để cập nhật workload.
3. `wait_rollout`: đợi controller hoàn tất hoặc đạt trạng thái pause dự kiến.
4. `smoke_test`: gọi health endpoint hoặc chạy test qua route của phiên bản mới.
5. `promote`: chuyển traffic hoặc tăng canary weight; có thể là manual job.
6. `rollback`: gọi lệnh phục hồi đã định nghĩa khi rollout/metrics thất bại.

Ví dụ pipeline rolling update bằng Helm:

```yaml
stages:
  - deploy
  - verify

deploy_production:
  stage: deploy
  image: alpine/helm:3.16.3
  environment:
    name: production
  resource_group: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
  script:
    - >-
      helm upgrade --install api ./charts/api
      --namespace production
      --set-string image.repository="$IMAGE_REPOSITORY"
      --set-string image.digest="$IMAGE_DIGEST"
      --wait --timeout 5m --atomic

verify_production:
  stage: verify
  image: curlimages/curl:8.10.1
  needs:
    - deploy_production
  environment:
    name: production
  script:
    - curl --fail --retry 10 --retry-delay 3 https://api.example.com/ready
```

Ví dụ giả định runner có kubeconfig/credential Helm được cấp an toàn và chart nhận `image.repository` cùng `image.digest`. Cần kiểm tra cú pháp chart, quyền namespace và cách lưu credential trước khi dùng. Manual deploy là bước chặn vì `allow_failure: false`; `resource_group` tuần tự hóa các job production có cùng tên resource group.

Với blue-green hoặc canary, job deploy có thể apply workload mới trước, sau đó tách job verify và switch/promote. Tách bước giúp có điểm dừng để xem metrics và phê duyệt trước khi tăng traffic.

## 7. Ví dụ GitLab CI cho canary với bước promote thủ công

Ví dụ sau dùng Argo Rollouts. Job đầu áp dụng manifest có canary steps; job quan sát chờ trạng thái; job promote chỉ chạy khi người có quyền xác nhận.

```yaml
stages:
  - deploy
  - observe
  - promote

deploy_canary:
  stage: deploy
  image: registry.example.com/ci/kubectl-argo-rollouts:1.30-1.8.2
  environment:
    name: production
  resource_group: production
  script:
    - kubectl apply -f k8s/production/api-rollout.yaml
    - kubectl argo rollouts get rollout api -n production

observe_canary:
  stage: observe
  image: registry.example.com/ci/kubectl-argo-rollouts:1.30-1.8.2
  needs:
    - deploy_canary
  script:
    - ./ci/wait-for-canary-pause.sh api production 5m
    - kubectl argo rollouts get rollout api -n production
    - ./ci/check-canary-metrics.sh production api

promote_canary:
  stage: promote
  image: registry.example.com/ci/kubectl-argo-rollouts:1.30-1.8.2
  needs:
    - observe_canary
  environment:
    name: production
  resource_group: production
  when: manual
  allow_failure: false
  script:
    - kubectl argo rollouts promote api -n production
    - kubectl argo rollouts get rollout api -n production --watch
```

Đây là skeleton: image `kubectl-argo-rollouts` là image nội bộ minh họa, cần chứa cả `kubectl` và plugin Argo Rollouts cùng credential chỉ có quyền trên namespace đích. Ghim image CI vào version đã kiểm tra và ưu tiên digest bất biến. `wait-for-canary-pause.sh` là script của project, cần polling trạng thái Rollout, xác nhận rollout đã tới điểm pause thủ công sau mức 50% (không dừng ở các pause có thời lượng 5/10 phút), và trả exit code khác 0 nếu không tới điểm đó trong timeout. Không dùng `get --watch` ở job observe khi rollout có pause thủ công vô thời hạn, vì job sẽ chờ rollout hoàn tất và job promote phía sau không thể bắt đầu. `check-canary-metrics.sh` cần trả exit code khác 0 khi ngưỡng không đạt. Có thể thay script metrics bằng Argo AnalysisTemplate/AnalysisRun để controller tự đánh giá và abort.

Nếu job observe thất bại, pipeline không tới bước promote. Người vận hành cần kiểm tra rollout, chuyển traffic về stable/abort nếu cần và ghi nhận nguyên nhân. Không chạy promote chỉ để làm pipeline xanh.

## 8. Kiểm soát sức khỏe và điều kiện dừng

Mỗi chiến lược cần điều kiện rõ để xác định rollout thành công:

| Kiểm tra | Rolling | Blue-green | Canary |
|---|---|---|---|
| Readiness | Bắt buộc trước khi thay tiếp replica. | Bắt buộc trước khi green nhận traffic. | Bắt buộc cho replica canary. |
| Smoke test | Sau rollout hoặc theo từng batch nếu có cơ chế. | Chạy trực tiếp vào green trước khi switch. | Chạy vào canary và qua route có phân luồng. |
| Metrics | Theo dõi toàn service trong rollout. | Theo dõi sau khi chuyển traffic sang green. | So sánh canary với stable ở từng mức weight. |
| Điều kiện dừng | Deployment không tiến triển, Pod không Ready hoặc error tăng. | Green không đạt health hoặc switch gây lỗi. | Metrics vượt ngưỡng hoặc canary không đạt trong thời gian quan sát. |
| Hành động phục hồi | Rollback revision/image trước. | Chuyển route về blue. | Abort canary và đưa traffic về stable. |

Đặt timeout hữu hạn cho mọi bước chờ. Khi timeout xảy ra, pipeline phải báo rõ workload/release nào đang ở trạng thái nào; không được giả định controller đã tự rollback nếu chưa xác minh.

## 9. Database migration và tương thích phiên bản

Rolling, blue-green và canary đều có thể chạy đồng thời nhiều phiên bản ứng dụng. Vì vậy, database schema cần tương thích với phiên bản cũ và mới trong giai đoạn chuyển đổi.

Mẫu **expand-contract** thường an toàn hơn migration phá hủy ngay:

1. **Expand**: thêm cột/bảng/index mới theo cách phiên bản cũ vẫn hoạt động.
2. Deploy code mới có thể đọc/ghi cấu trúc mới nhưng vẫn tương thích.
3. Backfill dữ liệu theo batch và kiểm tra tính đầy đủ.
4. Chuyển hoàn toàn ứng dụng sang cấu trúc mới.
5. **Contract**: chỉ xóa cột/field cũ ở một release sau, khi không còn phiên bản nào cần nó.

Không rollback migration phá hủy chỉ bằng cách chạy `down` nếu dữ liệu mới đã được ghi và không thể chuyển ngược an toàn. Có trường hợp rollback ứng dụng vẫn cần schema mới tương thích ngược.

Với blue-green/canary, cần kiểm soát background workers, scheduled jobs và message consumers. Nếu cả stable và canary cùng xử lý một queue, phải bảo đảm idempotency, consumer group và schema message tương thích.

## 10. Rollback và phục hồi theo từng chiến lược

Rollback phải là thao tác đã chuẩn bị và kiểm thử, không phải một lệnh tùy ý được nghĩ ra khi production gặp sự cố.

| Chiến lược | Cách quay lui thường dùng | Điều cần xác minh |
|---|---|---|
| Rolling | Đưa Deployment/Helm release về image hoặc revision trước. | Revision trước còn tồn tại, image vẫn được lưu và schema tương thích. |
| Blue-green | Chuyển traffic từ green về blue. | Blue còn chạy, health tốt và dữ liệu dùng chung không bị thay đổi theo cách không tương thích. |
| Canary | Abort rollout hoặc đặt weight về stable/0% canary. | Router thực sự đã chuyển traffic; stable còn đủ capacity. |

Ví dụ rollback Helm về revision trước:

```bash
helm history api -n production
helm rollback api <REVISION> -n production --wait --timeout 5m
```

Thay `<REVISION>` bằng revision đã xác minh trong `helm history`. Không mặc định revision `-1` luôn là phiên bản mong muốn, vì các lần rollback cũng tạo revision mới.

Ví dụ rollback Kubernetes Deployment về revision trước:

```bash
kubectl -n production rollout history deployment/api
kubectl -n production rollout undo deployment/api --to-revision=<REVISION>
kubectl -n production rollout status deployment/api --timeout=5m
```

Nếu dùng image digest cố định, cách phục hồi có thể là cập nhật manifest/Helm values về digest release trước rồi apply lại. Điều này tạo lịch sử GitOps rõ hơn so với thay đổi thủ công không được ghi nhận.

Sau rollback, tiếp tục theo dõi error rate, latency và business metrics. Ghi nhận release ID, digest cũ/mới, thời điểm, người thực hiện và lý do rollback.

## 11. Tổ chức job rollback trong GitLab CI

Có thể tạo job rollback thủ công, chỉ chạy từ protected ref và environment:

```yaml
stages:
  - rollback

rollback_production:
  stage: rollback
  image: alpine/helm:3.16.3
  environment:
    name: production
  resource_group: production
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
  script:
    - test -n "$ROLLBACK_REVISION"
    - >-
      helm rollback api "$ROLLBACK_REVISION"
      --namespace production
      --wait --timeout 5m
```

Đoạn job rollback là phần trích độc lập; nếu ghép vào pipeline đầy đủ, phải thêm `rollback` vào danh sách `stages` và đặt stage này sau các bước triển khai/kiểm tra phù hợp.

Job cần nhận `ROLLBACK_REVISION` từ nguồn được kiểm soát, ví dụ release metadata đã xác minh hoặc biến protected có giới hạn người sửa. Không cho caller không tin cậy tùy ý chỉ định revision hoặc namespace. Với rollback theo digest, nên dùng release manifest/artifact đã lưu để khôi phục đúng image reference.

## 12. Bảo mật và kiểm soát quyền triển khai

Deploy job có thể thay đổi production, nên áp dụng:

- Protected branch/tag để giới hạn source được phát hành.
- Protected environment để chỉ nhóm được phép deploy/rollback.
- Protected/masked variables hoặc workload identity để cấp credential.
- Runner tin cậy, giới hạn network và quyền Kubernetes RBAC theo namespace.
- `resource_group` để tránh hai pipeline cùng cập nhật một môi trường đồng thời.
- Manual job blocking hoặc deployment approvals cho thao tác cần người xác nhận.
- Audit log và deployment history ghi lại image digest, commit và người thực hiện.
- Không cấp credential production cho merge request từ fork hoặc pipeline không tin cậy.

`resource_group` chỉ điều phối các job cùng resource group trong phạm vi GitLab project; nó không giữ một khóa xuyên suốt nhiều job của cả release, không khóa thao tác từ người dùng hoặc hệ thống ngoài GitLab. Hệ thống đích vẫn cần cơ chế concurrency/lock nếu có nhiều nguồn deploy độc lập hoặc cần bảo vệ toàn bộ khoảng thời gian canary/blue-green đang chờ phê duyệt.

## 13. Lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Rolling update bị treo | Pod mới không Ready, probe sai, thiếu tài nguyên hoặc image pull lỗi. | Kiểm tra Pod events, logs, probes, quota và image digest. |
| Rolling update gây giảm capacity | `maxUnavailable` quá lớn hoặc surge/capacity không đủ. | Điều chỉnh batch size, replica và resource requests. |
| Green khỏe nhưng sau switch lỗi | Smoke test không qua đúng route, config/secret khác hoặc dependency chưa tương thích. | Kiểm tra endpoint green trước switch và theo dõi ngay sau chuyển traffic. |
| Blue-green rollback không hoạt động | Blue đã bị xóa hoặc dữ liệu/schema đã thay đổi không tương thích. | Giữ blue trong thời gian ổn định và dùng expand-contract migration. |
| Canary weight không đúng tỷ lệ request | Chỉ chia replica, chưa cấu hình traffic routing hoặc connection reuse làm lệch phân phối. | Dùng weighted routing qua ingress/gateway/service mesh/Argo provider. |
| Canary có lỗi nhưng vẫn được promote | Metrics gate không có, ngưỡng sai hoặc job kiểm tra luôn trả exit code 0. | Kiểm tra metric query, baseline, threshold và exit code. |
| Helm upgrade báo timeout | Pod chưa Ready, hook/migration chậm hoặc chart resource không ổn định. | Kiểm tra release status, Pod events, Helm history và hook logs trước rollback. |
| Rollback ứng dụng nhưng lỗi vẫn còn | Migration hoặc side effect ngoài ứng dụng không đảo ngược được. | Thiết kế migration tương thích ngược và kế hoạch phục hồi dữ liệu riêng. |
| Hai pipeline deploy đè nhau | Thiếu concurrency control hoặc deploy từ nguồn khác GitLab. | Dùng cùng `resource_group` và lock ở hệ thống đích khi cần. |

## 14. Checklist trước khi chọn và triển khai chiến lược

- Artifact được pin bằng digest/version bất biến.
- Chiến lược phù hợp với số replica, capacity, routing và mức downtime cho phép.
- Readiness/startup/liveness probes phản ánh đúng trạng thái ứng dụng.
- Smoke test và metrics gate có tiêu chí pass/fail cụ thể.
- Rolling có `maxSurge`/`maxUnavailable` phù hợp.
- Blue-green có bước kiểm tra green và chuyển traffic có thể đảo ngược.
- Canary có routing weight, thời gian quan sát và ngưỡng abort rõ ràng.
- Database migration tương thích với các phiên bản cùng tồn tại.
- Background workers và message consumers không gây xử lý trùng hoặc mất message.
- Rollback được kiểm thử và biết chính xác revision/digest cần phục hồi.
- Pipeline có timeout, `resource_group`, protected environment và credential tối thiểu.
- Release metadata lưu commit, image digest, môi trường, thời điểm và kết quả.

## 15. Ghi nhớ

Rolling update thay instance theo từng batch; blue-green dựng môi trường mới rồi chuyển traffic; canary đưa phiên bản mới đến một phần traffic và tăng dần khi metrics đạt. GitLab CI/CD điều phối các bước gọi công cụ đích, chờ rollout, kiểm tra health, yêu cầu phê duyệt và ghi nhận kết quả. Kubernetes/Helm quản lý workload, còn Ingress, gateway, service mesh hoặc Argo Rollouts có thể điều khiển traffic. Chọn chiến lược dựa trên capacity, routing, khả năng quan sát và tương thích dữ liệu; luôn pin artifact theo digest/version, đặt điều kiện dừng và chuẩn bị rollback đã kiểm thử trước khi phát hành production.
