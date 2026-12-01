# Tích hợp triển khai và phân biệt trạng thái công việc với sức khỏe ứng dụng

**Chương:** Thực hành  
**Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — thiết kế Internal Developer Platform như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn.

Trong bài thực hành này, bạn kết nối một thay đổi dịch vụ với quy trình triển khai vào Kubernetes, theo dõi kết quả rollout và kiểm tra ứng dụng sau triển khai. Bạn sẽ quan sát ba nhóm tín hiệu thường bị nhầm lẫn: trạng thái của pipeline, trạng thái triển khai trong cluster và sức khỏe thực tế của ứng dụng. Bài lab dùng một dịch vụ Nginx nhỏ để tập trung vào cơ chế tích hợp; khi áp dụng vào dịch vụ thật, hãy thay endpoint kiểm tra bằng hợp đồng sức khỏe của chính ứng dụng.

## Mục tiêu

Sau khi hoàn thành, bạn có thể:

- Mô tả được luồng từ thay đổi mã nguồn đến triển khai, rollout và kiểm tra sau triển khai trong một golden path của IDP.
- Triển khai một workload vào namespace phát triển, chờ rollout và xác minh các replica sẵn sàng.
- Tích hợp các bước apply, rollout gate và smoke test vào pipeline CI/CD.
- Phân biệt trạng thái workflow, trạng thái rollout và tín hiệu sức khỏe ở cấp ứng dụng bằng bằng chứng quan sát được.
- Chẩn đoán một lần triển khai lỗi và một trường hợp workload vẫn sẵn sàng nhưng kiểm tra chức năng không đạt.

## Bối cảnh và mô hình trạng thái

Một lộ trình triển khai tiêu chuẩn của Internal Developer Platform có thể đi theo chuỗi:

~~~text
Thay đổi mã nguồn
      |
      v
CI: kiểm tra / đóng gói artifact
      |
      v
CD: áp dụng cấu hình vào môi trường
      |
      v
Kubernetes rollout
      |
      v
Readiness / liveness / smoke test
      |
      v
Kết quả phát hành và bằng chứng vận hành
~~~

Ba nhóm trạng thái trả lời ba câu hỏi khác nhau:

| Nhóm tín hiệu | Câu hỏi cần trả lời | Ví dụ quan sát |
|---|---|---|
| Trạng thái công việc (pipeline/workflow) | Các bước tự động đã chạy đến đâu và có bước nào thất bại không? | queued, running, success, failure, cancelled; log từng job và step |
| Trạng thái triển khai (rollout) | Phiên bản mong muốn đã được Kubernetes cập nhật và có đủ replica khả dụng chưa? | desired/updated/available replicas, rollout complete, ImagePullBackOff |
| Sức khỏe ứng dụng (runtime health) | Ứng dụng có nhận lưu lượng và thực hiện được chức năng mà người dùng cần không? | readiness/liveness probe, HTTP response, smoke test, lỗi nghiệp vụ |

Một workflow có thể thành công trong khi ứng dụng vẫn lỗi nếu pipeline thiếu kiểm tra sau triển khai hoặc kiểm tra sai endpoint. Ngược lại, workflow có thể thất bại ở bước smoke test sau khi rollout đã hoàn tất; khi đó workload vẫn có thể đang phục vụ lưu lượng. Vì vậy, kết luận phát hành cần ghép log pipeline, trạng thái Kubernetes và kết quả kiểm tra ứng dụng.

## Chuẩn bị

Bạn cần:

- Một terminal có kubectl và quyền truy cập vào cluster Kubernetes dùng cho phát triển hoặc một cluster cục bộ như kind/minikube.
- Quyền tạo Deployment và Service trong namespace dành riêng cho bài lab.
- Một repository Git nếu muốn chạy workflow mẫu. Phần tích hợp CI/CD cũng có thể được đọc và đánh giá như một artifact khi môi trường chưa có runner kết nối tới cluster.
- Với kiểm tra từ pipeline, runner phải truy cập được cluster và URL của dịch vụ. Runner GitHub-hosted không tự truy cập được cluster kind/minikube chỉ chạy trên máy cá nhân; trường hợp đó cần self-hosted runner trong mạng phù hợp hoặc thực hiện các lệnh triển khai thủ công ở phần lab.

**Giới hạn an toàn:** chỉ dùng cluster phát triển và namespace **idp-lab**. Không dùng kubeconfig quản trị cluster hoặc thông tin xác thực production. Nếu namespace này đã được dùng bởi người khác, chọn một namespace riêng và thay tên nhất quán trong manifest, lệnh và workflow. Image Nginx trong bài chỉ phục vụ minh họa; dịch vụ thực tế cần dùng image đã được tổ chức phê duyệt, tốt nhất được ghim bằng digest.

## Hoạt động 1 — Xác nhận môi trường và tạo namespace

Trước tiên, xác nhận kubectl đang trỏ tới đúng cluster:

~~~bash
kubectl config current-context
kubectl get nodes
kubectl get namespace idp-lab
~~~

Đọc kỹ context trả về. Nếu context không phải cluster phát triển đã chọn, dừng tại đây và chuyển sang context đúng. Tạo namespace nếu chưa có:

~~~bash
kubectl create namespace idp-lab --dry-run=client -o yaml | kubectl apply -f -
~~~

Namespace là ranh giới triển khai của bài lab. Trong môi trường IDP thực tế, namespace và quyền truy cập thường được provision theo template hoặc API self-service; pipeline của dịch vụ chỉ nên có quyền thao tác trên namespace được cấp.

## Hoạt động 2 — Khai báo và triển khai dịch vụ mẫu

Trong repository thực hành, tạo tệp **k8s/catalog-demo.yaml** với nội dung sau:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-demo
  namespace: idp-lab
  labels:
    app.kubernetes.io/name: catalog-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: catalog-demo
  template:
    metadata:
      labels:
        app.kubernetes.io/name: catalog-demo
    spec:
      containers:
        - name: web
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-demo
  namespace: idp-lab
spec:
  selector:
    app.kubernetes.io/name: catalog-demo
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

Manifest tạo hai replica, giới hạn tài nguyên cơ bản, cấu hình readiness/liveness probe và cung cấp Service nội bộ. Trong ví dụ này, hai probe kiểm tra HTTP tại đường dẫn **/**. Chúng xác nhận endpoint cơ bản của container phản hồi; chúng chưa chứng minh mọi chức năng nghiệp vụ đều hoạt động.

Áp dụng manifest và chờ rollout:

~~~bash
kubectl apply -f k8s/catalog-demo.yaml
kubectl rollout status deployment/catalog-demo -n idp-lab --timeout=120s
kubectl get deployment,pods,service -n idp-lab -o wide
~~~

Ghi lại số replica mong muốn, số replica cập nhật và số replica khả dụng. Kết quả bình thường là Deployment có 2/2 replica available, hai Pod ở trạng thái Running và Ready, Service **catalog-demo** có selector khớp với nhãn Pod. Nếu rollout chưa hoàn tất, lưu log và sự kiện trước khi sửa lỗi.

## Hoạt động 3 — Kiểm tra dịch vụ sau triển khai

Mở terminal thứ nhất và tạo port-forward từ máy đang chạy kubectl:

~~~bash
kubectl port-forward -n idp-lab service/catalog-demo 8080:80
~~~

Giữ terminal này hoạt động. Trong terminal thứ hai, gọi endpoint gốc.

Trên Linux/macOS:

~~~bash
curl -i http://127.0.0.1:8080/
~~~

Trên Windows PowerShell:

~~~powershell
(Invoke-WebRequest -Uri http://127.0.0.1:8080/ -UseBasicParsing).StatusCode
~~~

Kết quả mong đợi là HTTP 200. Đồng thời, kiểm tra Pod và endpoint của Service:

~~~bash
kubectl get pods -n idp-lab
kubectl get endpoints catalog-demo -n idp-lab
kubectl describe deployment catalog-demo -n idp-lab
~~~

Ghi nhận ít nhất ba bằng chứng: rollout đã hoàn tất, các Pod đã Ready và HTTP request trả về 200. Dừng port-forward bằng Ctrl+C sau khi hoàn tất kiểm tra.

## Hoạt động 4 — Kết nối bước triển khai vào pipeline

Trong repository, tạo **.github/workflows/deploy-dev.yml**. Đây là workflow mẫu để minh họa các gate cần có sau khi thay đổi manifest được đưa lên nhánh **main**:

~~~yaml
name: deploy-dev

on:
  push:
    branches: [main]
    paths:
      - "k8s/**"
      - ".github/workflows/deploy-dev.yml"

permissions:
  contents: read

jobs:
  deploy:
    runs-on: ubuntu-latest
    environment: development
    steps:
      - uses: actions/checkout@v4

      - uses: azure/setup-kubectl@v4
        with:
          version: v1.31.0

      - name: Configure kubectl
        env:
          KUBE_CONFIG_DATA: ${{ secrets.KUBE_CONFIG_DATA }}
        run: |
          test -n "$KUBE_CONFIG_DATA"
          mkdir -p "$HOME/.kube"
          printf '%s' "$KUBE_CONFIG_DATA" | base64 --decode > "$HOME/.kube/config"
          chmod 600 "$HOME/.kube/config"

      - name: Apply and wait for rollout
        run: |
          kubectl apply -f k8s/catalog-demo.yaml
          kubectl rollout status deployment/catalog-demo -n idp-lab --timeout=180s

      - name: Smoke test
        env:
          APP_URL: ${{ vars.APP_URL }}
        run: |
          test -n "$APP_URL"
          curl --fail --show-error --retry 5 --retry-delay 3 "$APP_URL"
~~~

Để workflow chạy được, cấu hình secret **KUBE_CONFIG_DATA** trong environment **development** bằng kubeconfig của một service account có quyền tối thiểu trong namespace **idp-lab**. Cấu hình biến **APP_URL** thành URL đầy đủ mà runner có thể truy cập. Chọn phiên bản kubectl tương thích với phiên bản cluster theo chính sách hỗ trợ của Kubernetes.

Không lưu kubeconfig, token hoặc chứng thư vào repository. Không cấp **cluster-admin** cho pipeline. Với cluster chỉ truy cập được trong mạng riêng, dùng runner đặt trong mạng đó; không mở API server của cluster ra Internet chỉ để chạy bài lab.

Workflow có ba cổng kết quả rõ ràng:

1. **kubectl apply** xác nhận API server chấp nhận cấu hình.
2. **kubectl rollout status** chờ Deployment cập nhật và đạt số replica khả dụng trong thời hạn quy định.
3. Smoke test gửi HTTP request tới URL của dịch vụ và yêu cầu mã phản hồi thành công.

Chỉ khi cả ba bước đều đạt, job mới được đánh dấu thành công. Với cluster cục bộ mà runner chưa truy cập được, giữ workflow làm artifact thiết kế và thực hiện lại hai lệnh apply/rollout cùng smoke test thủ công như các hoạt động trước.

## Hoạt động 5 — Tạo tình huống lỗi và đọc đúng tín hiệu

### Tình huống A: Pipeline áp dụng cấu hình được nhưng rollout không hoàn tất

Thay image bằng một tag không tồn tại để mô phỏng lỗi kéo image:

~~~bash
kubectl set image deployment/catalog-demo web=nginx:lab-image-khong-ton-tai -n idp-lab
kubectl rollout status deployment/catalog-demo -n idp-lab --timeout=60s
kubectl get pods -n idp-lab
~~~

Lệnh rollout có thể kết thúc với timeout hoặc mã lỗi. Pod mới thường xuất hiện trạng thái **ErrImagePull** hoặc **ImagePullBackOff**. Xem chi tiết một Pod đang lỗi:

~~~bash
kubectl describe pod TEN_POD_DANG_LOI -n idp-lab
~~~

Thay **TEN_POD_DANG_LOI** bằng tên Pod lấy từ lệnh get. Tìm phần Events để xác định lỗi image/tag hoặc quyền truy cập registry. Trong pipeline, bước apply có thể thành công vì manifest hợp lệ về cú pháp và được API server chấp nhận; bước rollout phải thất bại vì phiên bản mới không trở thành khả dụng. Hai kết quả này không mâu thuẫn.

Khôi phục revision trước:

~~~bash
kubectl rollout undo deployment/catalog-demo -n idp-lab
kubectl rollout status deployment/catalog-demo -n idp-lab --timeout=120s
kubectl get deployment,pods -n idp-lab
~~~

Xác nhận Deployment quay lại image hợp lệ và đủ hai replica Ready trước khi tiếp tục.

### Tình huống B: Rollout hoàn tất nhưng kiểm tra chức năng không đạt

Khi dịch vụ đã khỏe trở lại, mở port-forward như Hoạt động 3. Gọi lại đường dẫn gốc và sau đó gọi **/healthz**:

~~~bash
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/healthz
kubectl rollout status deployment/catalog-demo -n idp-lab --timeout=30s
kubectl get deployment,pods -n idp-lab
~~~

Image Nginx mặc định trả HTTP 200 tại **/** nhưng không cung cấp endpoint **/healthz**, nên request thứ hai thường trả HTTP 404. Đây là tình huống kiểm tra hợp đồng endpoint thất bại có chủ đích: readiness/liveness đang kiểm tra **/** nên Pod vẫn Ready và rollout vẫn hoàn tất, trong khi một smoke test kỳ vọng **/healthz** không đạt.

Không diễn giải 404 này thành lỗi Kubernetes hoặc lỗi tiến trình Nginx. Nó cho thấy tiêu chí kiểm tra ở cấp ứng dụng phải khớp với hợp đồng thật của dịch vụ. Khi thay Nginx bằng ứng dụng của nhóm, hãy xác định endpoint health/readiness hoặc một luồng nghiệp vụ nhẹ, quy định mã phản hồi và nội dung mong đợi, rồi dùng đúng endpoint đó trong smoke test. Nếu pipeline không có gate này, workflow có thể xanh dù chức năng mà người dùng cần đang lỗi. Nếu pipeline có gate và endpoint không đạt, job phải báo thất bại dù rollout đã hoàn tất.

### Đối chiếu kết quả

Điền kết quả quan sát được vào bảng. Không suy ra trạng thái ứng dụng chỉ từ màu xanh/đỏ của pipeline.

| Tình huống | Pipeline | Rollout | Pod readiness | Kiểm tra HTTP/chức năng | Diễn giải |
|---|---|---|---|---|---|
| Triển khai bình thường | Thành công nếu mọi gate đạt | Hoàn tất | 2/2 Ready | Endpoint được kỳ vọng trả thành công | Có đủ bằng chứng để chấp nhận phát hành |
| Image tag sai | Apply có thể qua; gate rollout thất bại | Chưa hoàn tất | Replica mới không Ready | Có thể phiên bản cũ vẫn phục vụ | Lỗi triển khai phiên bản mới |
| Endpoint hợp đồng không tồn tại | Có thể vẫn thành công nếu pipeline không kiểm tra endpoint đó | Hoàn tất | 2/2 Ready | **/healthz** trả 404 trong lab | Workload khả dụng nhưng smoke test chức năng không đạt |
| Smoke test thất bại sau rollout | Thất bại tại bước smoke test | Hoàn tất | Có thể vẫn 2/2 Ready | Endpoint hoặc hành vi không đạt kỳ vọng | Cần điều tra ứng dụng; không kết luận rollout đã hỏng |

## Artifact và bằng chứng cần nộp

Tập hợp các đầu ra sau trong repository hoặc báo cáo thực hành:

- Manifest **k8s/catalog-demo.yaml** có Deployment, Service, resource requests/limits và probe.
- Workflow **.github/workflows/deploy-dev.yml** có bước apply, rollout gate và smoke test; nếu chưa có runner phù hợp, ghi rõ đây là cấu hình mẫu chưa chạy.
- Log hoặc ảnh chụp kết quả **kubectl rollout status**, **kubectl get deployment,pods,service** và request HTTP thành công.
- Bằng chứng tình huống image lỗi: trạng thái Pod/Event, kết quả rollout thất bại và kết quả khôi phục thành công.
- Bảng đối chiếu trạng thái đã điền, gồm pipeline, rollout, readiness và smoke test cho từng tình huống.

Khi ghi bằng chứng, thêm thời điểm, cluster/context, namespace, phiên bản image và mã workflow run nếu có. Không đưa token, kubeconfig hoặc dữ liệu bí mật vào ảnh chụp/log đính kèm.

## Tiêu chí xác nhận hoàn thành

- [ ] Đã xác nhận đúng cluster phát triển và namespace dành riêng cho lab.
- [ ] Deployment có hai replica khả dụng; Service chọn đúng Pod.
- [ ] HTTP request tới endpoint gốc trả mã thành công qua port-forward.
- [ ] Đã xác định trong workflow bước nào xác nhận apply, rollout và smoke test.
- [ ] Đã tái hiện lỗi image, đọc được Events và khôi phục Deployment về revision hợp lệ.
- [ ] Đã chứng minh một kiểm tra endpoint có thể thất bại trong khi rollout và readiness vẫn hoàn tất.
- [ ] Đã ghi lại bằng chứng và giải thích đúng ba nhóm trạng thái.

## Xử lý sự cố

| Triệu chứng | Nơi kiểm tra | Hướng xử lý |
|---|---|---|
| **ImagePullBackOff** hoặc **ErrImagePull** | **kubectl describe pod**; Events của Pod | Kiểm tra tên/tag image, registry, imagePullSecret và khả năng truy cập registry |
| Pod Running nhưng chưa Ready | **kubectl describe pod**; log container; probe trong manifest | Kiểm tra đường dẫn, port, thời gian khởi động và response của endpoint probe |
| Rollout timeout | **kubectl rollout status**; **kubectl get rs,pods**; Events | Xác định replica mới bị lỗi gì; không tăng timeout để che một lỗi cấu hình kéo dài |
| Service không có endpoint | **kubectl get endpoints catalog-demo -n idp-lab**; nhãn Pod | Đối chiếu selector của Service với labels của Pod và readiness |
| Port-forward không kết nối | Terminal đang chạy port-forward; Pod/Service; cổng 8080 trên máy | Xác nhận port-forward còn chạy, Service có endpoint và cổng local chưa bị chiếm |
| Pipeline báo **Forbidden** | Log kubectl của job; quyền service account | Cấp đúng quyền namespaced tối thiểu cho tài nguyên cần triển khai |
| Runner không gọi được URL | DNS, route mạng, ingress/gateway và biến APP_URL | Đảm bảo runner có đường mạng tới endpoint; kiểm tra URL và chứng thư TLS |
| HTTP 404 hoặc 500 | Log ứng dụng và hợp đồng endpoint | Kiểm tra path, phiên bản ứng dụng, cấu hình route và dữ liệu phụ thuộc; phân biệt lỗi hợp đồng với lỗi probe |

## Dọn dẹp

Dừng port-forward nếu còn chạy. Nếu namespace **idp-lab** được tạo riêng cho bài thực hành và không chứa tài nguyên của người khác, xóa toàn bộ namespace:

~~~bash
kubectl delete namespace idp-lab
~~~

Nếu namespace được dùng chung, chỉ xóa các tài nguyên của bài lab:

~~~bash
kubectl delete deployment catalog-demo -n idp-lab
kubectl delete service catalog-demo -n idp-lab
~~~

Nếu đã tạo secret hoặc thông tin truy cập tạm cho pipeline, thu hồi hoặc xóa thông tin đó theo quy trình của môi trường. Giữ lại manifest và log đã loại bỏ dữ liệu bí mật làm bằng chứng học tập.

## Câu hỏi suy ngẫm

1. Vì sao trạng thái success của pipeline chưa đủ để khẳng định dịch vụ khỏe mạnh? Những gate nào cần có sau bước deploy?
2. Khi rollout timeout nhưng replica cũ vẫn phục vụ, dashboard phát hành nên hiển thị riêng những thông tin nào để người trực vận hành không hiểu nhầm?
3. Readiness probe, liveness probe và smoke test nghiệp vụ có mục đích khác nhau ra sao? Endpoint nào nên được kiểm tra ở từng lớp?
4. Trong golden path của IDP, nền tảng nên chuẩn hóa những bằng chứng nào để nhóm phát triển và nhóm vận hành cùng hiểu một lần phát hành?
5. Nếu smoke test thất bại sau khi rollout hoàn tất, bạn sẽ quyết định rollback, sửa nóng hay tiếp tục điều tra dựa trên những dữ liệu nào?

Một lộ trình triển khai đáng tin cậy cần công bố riêng kết quả của pipeline, rollout và kiểm tra chức năng. Khi ba nhóm tín hiệu được thu thập và liên kết theo cùng một phiên bản phát hành, nhóm phát triển có thể biết bước nào đã thành công, ứng dụng đang ở trạng thái nào và cần xử lý ở đâu.

