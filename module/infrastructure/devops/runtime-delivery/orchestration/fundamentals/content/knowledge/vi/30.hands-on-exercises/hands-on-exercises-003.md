# Khai báo tài nguyên, cấu hình và bí mật theo phạm vi tối thiểu

Trong Kubernetes, một ứng dụng thường cần ba nhóm khai báo để chạy an toàn và có thể dự đoán: giới hạn tài nguyên mà workload được sử dụng, cấu hình thay đổi theo môi trường, và thông tin bí mật mà ứng dụng cần khi hoạt động. Các nhóm này có vòng đời và quyền truy cập khác nhau. Đặt chúng đúng phạm vi giúp tránh việc một container tiêu thụ tài nguyên không kiểm soát, phải đóng gói cấu hình vào image, hoặc vô tình để lộ thông tin xác thực.

Bài thực hành này triển khai một workload thử nghiệm trong namespace riêng. Bạn sẽ khai báo `ResourceQuota` và `LimitRange` để giới hạn tài nguyên, dùng `ConfigMap` cho cấu hình thông thường, tạo `Secret` từ tệp cục bộ không đưa vào Git, và gắn một `ServiceAccount` không tự động nhận token API. Deployment chỉ nhận những khóa cấu hình cần thiết và chỉ mount Secret mà nó sử dụng.

## Mục tiêu

Sau bài thực hành, bạn có thể:

- Tạo namespace và giới hạn tổng tài nguyên của namespace bằng `ResourceQuota`.
- Đặt request, limit và giá trị mặc định cho container bằng `LimitRange` và trường `resources`.
- Tách cấu hình thông thường khỏi image bằng `ConfigMap`.
- Tạo `Secret` từ nguồn cục bộ, tránh ghi giá trị bí mật vào manifest hoặc kho mã nguồn.
- Chỉ cấp cho Pod đúng cấu hình và Secret cần dùng; tắt tự động mount token API khi workload không gọi Kubernetes API.
- Kiểm tra cấu hình, quyền và mức sử dụng tài nguyên sau khi triển khai.

## Bối cảnh và yêu cầu chuẩn bị

Bạn được giao triển khai một dịch vụ thử nghiệm có hai bản sao trong namespace `config-lab`. Ứng dụng cần biết chế độ chạy và mức log, đồng thời đọc một token thử nghiệm từ tệp. Ứng dụng không cần gọi Kubernetes API.

Chuẩn bị một cluster Kubernetes có thể tạo namespace, Deployment, ConfigMap, Secret, ResourceQuota, LimitRange và ServiceAccount. Máy làm việc cần có `kubectl` đã cấu hình đúng context. Kiểm tra kết nối trước khi bắt đầu:

```bash
kubectl config current-context
kubectl cluster-info
kubectl version --client
```

Các lệnh dưới đây dùng namespace tường minh để tránh vô tình thao tác trên namespace mặc định. Nếu cluster dùng chính sách bảo mật hoặc quota riêng, hãy điều chỉnh giới hạn theo dung lượng được cấp cho môi trường thực hành.

## Bước 1: Tạo namespace riêng

Namespace tạo ranh giới quản lý cho các tài nguyên namespaced. Bài thực hành đặt toàn bộ workload, cấu hình và Secret trong `config-lab`:

```bash
kubectl create namespace config-lab
kubectl get namespace config-lab
```

Nếu namespace đã tồn tại do bạn đã làm bài trước, có thể tiếp tục sau khi kiểm tra chắc chắn đó là môi trường thử nghiệm của bạn. Không xóa hoặc tái sử dụng namespace đang chứa workload khác.

## Bước 2: Tạo Secret từ tệp cục bộ

Token chỉ dùng để kiểm tra cơ chế mount trong bài thực hành. Không dùng mật khẩu, token hay khóa đang hoạt động của bất kỳ hệ thống nào. Tạo tệp `secret.env` ở thư mục làm việc và thêm tên tệp này vào `.gitignore` trước khi tạo Secret.

Trên Windows PowerShell:

```powershell
Set-Content -Path .\secret.env -Value 'API_TOKEN=lab-token-thu-nghiem' -Encoding Ascii -NoNewline
Add-Content -Path .gitignore -Value 'secret.env'
kubectl create secret generic app-credentials --from-env-file=.\secret.env -n config-lab --dry-run=client -o yaml | kubectl apply -f -
```

Trên Bash hoặc shell tương thích POSIX:

```bash
umask 077
printf '%s\n' 'API_TOKEN=lab-token-thu-nghiem' > secret.env
printf '\nsecret.env\n' >> .gitignore
kubectl create secret generic app-credentials --from-env-file=./secret.env -n config-lab --dry-run=client -o yaml | kubectl apply -f -
```

Lệnh `--dry-run=client -o yaml` tạo biểu diễn tài nguyên từ tệp cục bộ rồi chuyển trực tiếp cho `kubectl apply`. Cách này có thể chạy lại khi cần cập nhật Secret. Không mở rộng đầu ra YAML vào tệp được commit, không in giá trị Secret ra terminal và không gửi tệp `secret.env` lên hệ thống quản lý mã nguồn. Sau khi hoàn thành bài thực hành, xóa tệp cục bộ nếu không còn cần dùng.

Kiểm tra sự tồn tại của Secret mà không đọc giá trị:

```bash
kubectl get secret app-credentials -n config-lab
```

Kubernetes biểu diễn dữ liệu trong trường `data` bằng Base64. Base64 chỉ là cách mã hóa biểu diễn, không phải mã hóa bảo mật. Trong môi trường thật, cần giới hạn quyền đọc Secret, bật mã hóa dữ liệu lưu trong etcd theo cấu hình cluster, bảo vệ bản sao lưu và cân nhắc tích hợp hệ thống quản lý bí mật chuyên dụng. Không đặt giá trị Secret trực tiếp trong manifest được commit.

## Bước 3: Khai báo tài nguyên, ConfigMap và workload

Tạo tệp `app-config.yaml` với nội dung sau. Tệp chỉ chứa cấu hình không nhạy cảm và khai báo workload; Secret được tạo riêng ở bước trước.

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: config-lab-quota
  namespace: config-lab
spec:
  hard:
    pods: "10"
    requests.cpu: "1"
    requests.memory: 1Gi
    limits.cpu: "2"
    limits.memory: 2Gi
    configmaps: "10"
    secrets: "10"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: config-lab-limits
  namespace: config-lab
spec:
  limits:
    - type: Container
      default:
        cpu: 500m
        memory: 256Mi
      defaultRequest:
        cpu: 100m
        memory: 64Mi
      max:
        cpu: "1"
        memory: 1Gi
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: config-lab
data:
  APP_MODE: "staging"
  LOG_LEVEL: "info"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-runtime
  namespace: config-lab
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: config-demo
  namespace: config-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: config-demo
  template:
    metadata:
      labels:
        app: config-demo
    spec:
      serviceAccountName: app-runtime
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
      containers:
        - name: app
          image: busybox:1.36.1
          imagePullPolicy: IfNotPresent
          command: ["sh", "-c"]
          args:
            - |
              set -e
              test -n "$APP_MODE"
              test -s /var/run/app-secrets/api-token
              echo "Configuration loaded; secret file is present."
              sleep 3600
          env:
            - name: APP_MODE
              valueFrom:
                configMapKeyRef:
                  name: app-settings
                  key: APP_MODE
            - name: LOG_LEVEL
              valueFrom:
                configMapKeyRef:
                  name: app-settings
                  key: LOG_LEVEL
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
          volumeMounts:
            - name: app-credentials
              mountPath: /var/run/app-secrets
              readOnly: true
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: app-credentials
          secret:
            secretName: app-credentials
            defaultMode: 0440
            items:
              - key: API_TOKEN
                path: api-token
```

Các phần chính trong manifest:

- `ResourceQuota` giới hạn tổng số Pod, tổng CPU và bộ nhớ được request/limit, cùng số ConfigMap và Secret trong namespace. Đây là giới hạn ở cấp namespace, không phải giới hạn riêng của một container.
- `LimitRange` đặt request và limit mặc định cho container không khai báo chúng, đồng thời từ chối container vượt mức tối đa. Deployment vẫn khai báo rõ tài nguyên của chính nó để reviewer nhìn thấy mức tiêu thụ dự kiến.
- `ConfigMap` chứa `APP_MODE` và `LOG_LEVEL`, là các giá trị không bí mật. Deployment tham chiếu từng khóa bằng `configMapKeyRef`, vì vậy container chỉ nhận các giá trị mà nó cần.
- `Secret` chỉ được mount vào thư mục `/var/run/app-secrets`, ở chế độ chỉ đọc. `items` chỉ đưa khóa `API_TOKEN` vào container dưới tên tệp `api-token`.
- `ServiceAccount` riêng cho workload có `automountServiceAccountToken: false`. Pod cũng khai báo thuộc tính này để thể hiện rõ rằng ứng dụng không cần token để gọi Kubernetes API. Không tạo RoleBinding cho tài khoản này trong bài thực hành.
- Container chạy dưới UID/GID không phải root, không được nâng quyền, không có Linux capabilities bổ sung và dùng root filesystem chỉ đọc. `fsGroup` cho phép tiến trình không phải root đọc tệp Secret có mode `0440` trên các volume hỗ trợ cơ chế này.

Áp dụng manifest và chờ Deployment sẵn sàng:

```bash
kubectl apply -f app-config.yaml
kubectl rollout status deployment/config-demo -n config-lab
```

Secret phải tồn tại trước khi Pod khởi chạy. Nếu tạo Deployment trước Secret, Pod có thể ở trạng thái chờ do volume không mount được; tạo Secret sau đó rồi kiểm tra lại Pod.

## Bước 4: Kiểm tra cấu hình và Secret trong container

Liệt kê các tài nguyên đã tạo:

```bash
kubectl get resourcequota,limitrange,configmap,secret,serviceaccount,deployment,pods -n config-lab
```

Kiểm tra biến cấu hình và sự hiện diện của tệp Secret mà không in token:

```bash
kubectl exec -n config-lab deployment/config-demo -- sh -c 'printf "APP_MODE=%s LOG_LEVEL=%s\n" "$APP_MODE" "$LOG_LEVEL"; test -s /var/run/app-secrets/api-token && echo SECRET_FILE_PRESENT'
```

Kết quả mong đợi có `APP_MODE=staging`, `LOG_LEVEL=info` và `SECRET_FILE_PRESENT`. Không dùng `cat /var/run/app-secrets/api-token` để xác minh, vì thao tác đó sẽ đưa giá trị bí mật ra terminal và có thể bị lưu trong lịch sử hoặc bản ghi phiên làm việc.

Kiểm tra request, limit và tổng mức sử dụng của namespace:

```bash
kubectl describe resourcequota config-lab-quota -n config-lab
kubectl describe limitrange config-lab-limits -n config-lab
kubectl get pods -n config-lab -o wide
```

Với hai bản sao đang chạy, request khai báo trong Deployment dự kiến cộng lại thành `200m` CPU và `128Mi` bộ nhớ; limit cộng lại thành `500m` CPU và `256Mi` bộ nhớ. Số liệu thực tế trong quota còn phụ thuộc các tài nguyên khác trong cùng namespace.

## Bước 5: Xác minh phạm vi quyền của ServiceAccount

Ứng dụng không cần đọc tài nguyên trong Kubernetes API, vì vậy tài khoản `app-runtime` không được gắn Role hoặc ClusterRole nào trong bài này. Kiểm tra quyền hiệu lực:

```bash
kubectl auth can-i get secrets -n config-lab --as=system:serviceaccount:config-lab:app-runtime
kubectl auth can-i list pods -n config-lab --as=system:serviceaccount:config-lab:app-runtime
```

Kết quả mong đợi là `no` cho cả hai truy vấn. Lệnh impersonation có thể yêu cầu người vận hành hiện tại được phép impersonate ServiceAccount; nếu cluster từ chối quyền impersonation, hãy nhờ quản trị viên chạy phép kiểm tra hoặc xác minh các RoleBinding/ClusterRoleBinding áp dụng cho tài khoản. Việc tắt mount token ngăn container tự động nhận thông tin xác thực để gọi API; kiểm tra `can-i` xác minh quyền RBAC hiệu lực của danh tính đó. Hai kiểm soát này giải quyết hai phần khác nhau của ranh giới bảo mật.

Nếu một ứng dụng thực sự cần gọi Kubernetes API, hãy tạo quyền riêng theo đúng hành động và tài nguyên cần thiết. Ưu tiên `Role` trong một namespace, chỉ cấp `get`, `list` hoặc `watch` khi ứng dụng cần, và giới hạn `resourceNames` cho thao tác hỗ trợ giới hạn theo tên. Chỉ dùng `ClusterRole`/`ClusterRoleBinding` khi có yêu cầu rõ ràng ở phạm vi toàn cluster. Không cấp `cluster-admin` cho ServiceAccount của ứng dụng thông thường.

## Bước 6: Thử thay đổi cấu hình

Đổi `LOG_LEVEL` trong `app-config.yaml` từ `info` thành `debug`, sau đó áp dụng lại:

```bash
kubectl apply -f app-config.yaml
```

Vì `LOG_LEVEL` được đưa vào container dưới dạng biến môi trường, Pod đang chạy không tự nhận giá trị mới. Khởi động lại rollout để tạo container với môi trường mới:

```bash
kubectl rollout restart deployment/config-demo -n config-lab
kubectl rollout status deployment/config-demo -n config-lab
kubectl exec -n config-lab deployment/config-demo -- printenv LOG_LEVEL
```

Kết quả mong đợi là `debug`. Sau thử nghiệm, có thể đổi lại `info` và áp dụng lại nếu muốn giữ manifest ở trạng thái ban đầu.

Với Secret được mount dưới dạng volume, Kubernetes cập nhật nội dung volume sau khi Secret thay đổi, nhưng ứng dụng phải đọc lại tệp để nhận giá trị mới. Không mount Secret bằng `subPath` nếu cần cơ chế cập nhật nội dung volume. Nếu ứng dụng chỉ đọc Secret lúc khởi động, cần chủ động restart workload sau khi xoay vòng Secret. Không đưa Secret vào biến môi trường nếu không cần thiết, vì giá trị môi trường có thể xuất hiện trong một số công cụ chẩn đoán tiến trình.

## Bước 7: Thử giới hạn tài nguyên

Để quan sát `LimitRange` từ chối một container vượt mức tối đa mà không đồng thời vượt quota tổng của namespace, tạo tệp `limit-range-test.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: limit-range-test
  namespace: config-lab
spec:
  containers:
    - name: test
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 60"]
      resources:
        requests:
          cpu: 500m
          memory: 32Mi
        limits:
          cpu: 1500m
          memory: 64Mi
```

Áp dụng thử nghiệm:

```bash
kubectl apply -f limit-range-test.yaml
```

Kết quả mong đợi là bị từ chối vì `limits.cpu: 1500m` vượt `max.cpu: 1` của LimitRange. Request và limit của Pod thử nghiệm vẫn nằm trong tổng quota namespace nếu xét cùng hai Pod của Deployment. Nếu cluster chấp nhận Pod do cấu hình LimitRange đã bị thay đổi, xóa nó bằng `kubectl delete pod limit-range-test -n config-lab`.

Tiếp theo, tạo `quota-test.yaml` để kiểm tra quota tổng CPU. Pod này nằm trong giới hạn tối đa của một container nhưng làm tổng CPU request vượt quota:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: quota-test
  namespace: config-lab
spec:
  containers:
    - name: test
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 60"]
      resources:
        requests:
          cpu: 900m
          memory: 32Mi
        limits:
          cpu: 900m
          memory: 64Mi
```

Áp dụng:

```bash
kubectl apply -f quota-test.yaml
```

Kết quả mong đợi là bị từ chối vì tổng request CPU sẽ vượt `requests.cpu: "1"` của ResourceQuota. Nếu quota trong cluster đã được điều chỉnh và Pod được chấp nhận, xóa nó bằng `kubectl delete pod quota-test -n config-lab`. Thực hiện các thử nghiệm này trong namespace thực hành riêng; không thay đổi quota của namespace dùng chung hoặc môi trường production.

## Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Pod báo `secret not found` | Secret chưa được tạo, sai namespace hoặc sai tên | Chạy `kubectl get secret -n config-lab`; tạo đúng `app-credentials` trước khi rollout |
| Pod báo thiếu khóa Secret | Tên khóa trong `items` không khớp dữ liệu Secret | Kiểm tra tên khóa `API_TOKEN` trong tệp nguồn và manifest; không in giá trị khóa |
| Container không đọc được tệp Secret | Quyền file hoặc group không phù hợp với UID chạy container | Kiểm tra `defaultMode`, `fsGroup` và sự hỗ trợ của volume; giữ mount ở chế độ chỉ đọc |
| Pod bị từ chối khi tạo | Request/limit vượt LimitRange hoặc ResourceQuota | Đọc sự kiện bằng `kubectl describe pod`; giảm request/limit hoặc xin điều chỉnh quota theo nhu cầu được duyệt |
| Cấu hình môi trường vẫn là giá trị cũ | ConfigMap đã đổi nhưng container chưa được tạo lại | Chạy `kubectl rollout restart deployment/config-demo -n config-lab` rồi kiểm tra lại |
| `kubectl auth can-i` báo lỗi impersonation | Người vận hành không có quyền impersonate ServiceAccount | Nhờ quản trị viên chạy phép kiểm tra; không cấp thêm quyền cho ứng dụng chỉ để vượt qua phép thử |
| Pod không tải được image | Cluster không truy cập được registry hoặc image tag không khả dụng | Kiểm tra `kubectl describe pod`, sự kiện pull image và chính sách registry của cluster |

## Tiêu chí hoàn thành

Bài thực hành đạt yêu cầu khi:

1. Namespace `config-lab` có ResourceQuota và LimitRange đúng như manifest.
2. ConfigMap `app-settings` chứa cấu hình không nhạy cảm; Secret `app-credentials` được tạo từ tệp cục bộ không đưa vào Git.
3. Deployment có hai Pod sẵn sàng, mỗi Pod có request/limit rõ ràng và chạy dưới tài khoản không phải root.
4. Container đọc được cấu hình và kiểm tra được sự hiện diện của tệp Secret mà không in giá trị token.
5. ServiceAccount không tự động nhận token API và không có quyền đọc Secret hoặc liệt kê Pod trong namespace.
6. Bạn giải thích được vì sao ConfigMap đưa vào biến môi trường cần restart Pod để nhận thay đổi, và vì sao Base64 không bảo vệ Secret.

## Dọn dẹp

Sau khi ghi lại kết quả, xóa namespace thực hành để loại bỏ Deployment, ConfigMap, Secret, ServiceAccount và các giới hạn đã tạo:

```bash
kubectl delete namespace config-lab
```

Xóa tệp Secret cục bộ `secret.env` bằng `Remove-Item .\secret.env` trong PowerShell hoặc `rm -f secret.env` trong Bash. Giữ dòng `secret.env` trong `.gitignore` để tránh vô tình commit tệp này ở lần thực hành sau.

## Kết luận

Khai báo theo phạm vi tối thiểu nghĩa là mỗi tài nguyên chỉ tồn tại trong namespace cần thiết, mỗi container chỉ nhận cấu hình và bí mật mà nó sử dụng, và mỗi workload chỉ có tài nguyên cùng quyền API phù hợp với nhiệm vụ. `ResourceQuota` và `LimitRange` kiểm soát mức tiêu thụ; `ConfigMap` tách cấu hình thường khỏi image; `Secret` quản lý dữ liệu nhạy cảm; ServiceAccount riêng cùng RBAC hạn chế quyền truy cập cluster. Khi triển khai thực tế, hãy kết hợp các khai báo này với mã hóa Secret khi lưu, quản lý vòng đời thông tin xác thực, giám sát quota và rà soát quyền định kỳ.
