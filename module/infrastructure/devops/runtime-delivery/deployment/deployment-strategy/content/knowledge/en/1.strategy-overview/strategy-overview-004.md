# Phân biệt chiến lược triển khai với pipeline CI/CD và công cụ điều phối

Một bản phát hành có thể **build thành công**, **được Kubernetes tạo đủ Pod**, nhưng vẫn làm người dùng gặp lỗi vì cách chuyển từ phiên bản cũ sang phiên bản mới không phù hợp. Ba khái niệm thường xuất hiện trong cùng một lần phát hành — **pipeline CI/CD**, **chiến lược triển khai** và **công cụ điều phối** — giải quyết ba nhóm vấn đề khác nhau. Hiểu đúng ranh giới của chúng giúp chọn cách phát hành theo downtime, tài nguyên và rủi ro; đồng thời biết cần kiểm tra và rollback ở đâu.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của pipeline CI/CD, chiến lược triển khai và công cụ điều phối trong một lần phát hành.
2. So sánh Recreate, Rolling Update, Blue-Green và Canary theo gián đoạn dịch vụ, tài nguyên bổ sung, rủi ro và cách rollback.
3. Nhận diện phần nào do Kubernetes hoặc nền tảng cloud thực thi, phần nào cần pipeline, bộ điều khiển phát hành hoặc cấu hình định tuyến lưu lượng.
4. Thiết kế các bước kiểm tra sức khỏe, quan sát bản phát hành, tương thích dữ liệu và rollback trước khi tăng lưu lượng thực tế.

## 1. Ba lớp trách nhiệm trong một lần phát hành

Giả sử dịch vụ `orders-api` đang chạy phiên bản `v1`, cần đưa `v2` lên môi trường production. Nhóm phát triển đã chạy kiểm thử tự động và tạo container image thành công. Những câu hỏi sau vẫn chưa được trả lời:

- Ai quyết định **khi nào** được phát hành, kiểm thử nào phải đạt và có cần phê duyệt không?
- `v1` và `v2` sẽ **cùng chạy hay thay nhau chạy**, và người dùng được chuyển sang `v2` theo cách nào?
- Ai tạo Pod, giữ số bản sao mong muốn, loại Pod không sẵn sàng khỏi danh sách endpoint và khôi phục Pod bị lỗi?

Ba câu hỏi tương ứng với ba lớp:

| Khái niệm | Câu hỏi chính | Trách nhiệm điển hình | Ví dụ |
| --- | --- | --- | --- |
| **Pipeline CI/CD** | *Phát hành qua những bước và điều kiện nào?* | Build, kiểm thử, quét bảo mật, lưu artifact, triển khai đến môi trường, yêu cầu phê duyệt, gọi lệnh phát hành và thu thập kết quả | GitHub Actions, GitLab CI/CD, Jenkins |
| **Chiến lược triển khai (deployment strategy)** | *Phiên bản mới thay phiên bản cũ và nhận lưu lượng ra sao?* | Thứ tự thay thế instance, tốc độ tăng lưu lượng, mức dự phòng, tiêu chí dừng, hướng rollback | Recreate, Rolling Update, Blue-Green, Canary |
| **Công cụ điều phối (orchestrator)** | *Ai duy trì trạng thái hạ tầng/runtime được yêu cầu?* | Lập lịch workload, tạo/xóa Pod, quản lý ReplicaSet, theo dõi readiness, tự phục hồi và áp dụng trạng thái mong muốn | Kubernetes, dịch vụ điều phối container trên cloud |

Một pipeline có thể **gọi** lệnh triển khai, nhưng bản thân việc có pipeline chưa xác định chiến lược. Kubernetes có thể **thực thi** một Rolling Update, nhưng việc sử dụng Kubernetes cũng không tự biến mọi lần phát hành thành Canary. Chiến lược là **quyết định về cách thay đổi phiên bản và lưu lượng**; công cụ là phương tiện thực hiện quyết định đó.

```mermaid
flowchart TD
    A[Commit thay đổi] --> B[Pipeline CI/CD]
    B --> C[Build và kiểm thử]
    C --> D{Đủ điều kiện phát hành?}
    D -- Không --> E[Dừng pipeline]
    D -- Có --> F[Chọn/cấu hình chiến lược triển khai]
    F --> G[Kubernetes hoặc nền tảng cloud thực thi]
    G --> H[Pod/instance và định tuyến lưu lượng]
    H --> I[Health check, metrics, log, trace]
    I --> J{Đạt tiêu chí?}
    J -- Có --> K[Tiếp tục hoặc hoàn tất phát hành]
    J -- Không --> L[Dừng tăng lưu lượng và rollback]
```

> **Phân biệt thêm:** CI (Continuous Integration) chủ yếu xác minh thay đổi đã tích hợp; CD có thể là *Continuous Delivery* (sẵn sàng triển khai, còn bước phê duyệt) hoặc *Continuous Deployment* (tự động đưa thay đổi đạt điều kiện lên production). Cả hai cách CD đều có thể sử dụng bất kỳ chiến lược triển khai phù hợp nào.

## 2. Bốn chiến lược triển khai phổ biến

### 2.1. Recreate: dừng bản cũ rồi khởi động bản mới

Với Recreate, workload cũ bị thu hồi trước khi workload mới bắt đầu phục vụ. Trong giai đoạn giữa hai phiên bản, dịch vụ có thể không có instance sẵn sàng.

```text
Thời gian  ──────────────────────────────────────────────>
v1        [đang phục vụ] [dừng]
v2                            [khởi động] [phục vụ]
                         ^ khoảng trống phục vụ có thể xảy ra
```

- **Ưu điểm:** đơn giản, không cần chạy đồng thời hai phiên bản, tránh xung đột khi chúng không thể cùng hoạt động.
- **Đánh đổi:** thường có downtime; thời gian gián đoạn tùy thời gian dừng, khởi động và đạt readiness.
- **Phù hợp:** môi trường phát triển, dịch vụ chấp nhận thời gian bảo trì, ứng dụng không hỗ trợ nhiều phiên bản cùng chạy.
- **Rollback:** đưa lại phiên bản cũ; quá trình khởi động lại vẫn có thể gây downtime.

### 2.2. Rolling Update: thay từng nhóm instance

Rolling Update tăng dần số instance phiên bản mới và giảm dần số instance cũ. Khi có đủ bản sao sẵn sàng, phần lớn lưu lượng được phục vụ liên tục. Kubernetes `Deployment` hỗ trợ chiến lược này trực tiếp.

```text
Bước 0     [v1] [v1] [v1] [v1]
Bước 1     [v1] [v1] [v1] [v1] [v2 sẵn sàng]
Bước 2     [v1] [v1] [v1] [v2] [v2 sẵn sàng]
...        tiếp tục cho đến khi toàn bộ là v2
```

- **Ưu điểm:** tận dụng hạ tầng hiện hữu, tài nguyên tăng thêm có thể giới hạn; thích hợp với ứng dụng stateless có nhiều bản sao.
- **Đánh đổi:** hai phiên bản có thể đồng thời nhận request; lỗi chỉ xuất hiện khi tăng tỷ lệ bản mới vẫn có thể ảnh hưởng người dùng. Với ít replica hoặc readiness sai, vẫn có thể gián đoạn.
- **Phù hợp:** phần lớn dịch vụ HTTP nhiều replica, phiên bản mới tương thích phiên bản cũ và schema dữ liệu dùng chung.
- **Rollback:** quay về Pod template/image trước đó, nhưng cần thời gian tạo lại instance; không khôi phục dữ liệu đã ghi.

Trong Kubernetes, `maxSurge` giới hạn số Pod vượt quá số replica mong muốn trong lúc cập nhật; `maxUnavailable` giới hạn số Pod được phép không sẵn sàng so với mong muốn. Đặt `maxUnavailable: 0` giúp ưu tiên năng lực phục vụ, **nhưng vẫn cần đủ tài nguyên để Pod mới lên được và readiness phản ánh đúng khả năng xử lý**.

### 2.3. Blue-Green: hai môi trường, đổi điểm nhận lưu lượng

Blue-Green duy trì hai nhóm instance: **Blue** đang phục vụ và **Green** chứa bản mới. Kiểm tra Green trước, rồi thay đổi cấu hình Service, load balancer hoặc cơ chế định tuyến để chuyển lưu lượng sang Green.

```text
Trước chuyển:  Người dùng ---> Router ---> Blue (v1)
                                   Green (v2, kiểm thử riêng)

Sau chuyển:    Người dùng ---> Router ---> Green (v2)
                                   Blue (v1, giữ để rollback)
```

- **Ưu điểm:** kiểm tra bản mới trên môi trường gần production trước khi chuyển; có thể rollback nhanh bằng cách đổi lại đích lưu lượng khi Blue vẫn khỏe.
- **Đánh đổi:** cần năng lực chạy song song gần hai môi trường; chuyển lưu lượng không đồng nghĩa mọi kết nối đang mở được di chuyển tức thời; thay đổi dữ liệu không tương thích có thể khiến việc đổi về Blue thất bại.
- **Phù hợp:** dịch vụ cần chuyển đổi dứt khoát, có yêu cầu phục hồi nhanh, ngân sách tài nguyên cho phép.
- **Rollback:** trỏ lưu lượng về Blue rồi điều tra Green; cần xác minh Blue vẫn tương thích dữ liệu được Green ghi.

### 2.4. Canary: cho một phần nhỏ lưu lượng dùng bản mới

Canary đưa `v2` đến một nhóm người dùng hoặc tỷ lệ request nhỏ, đo tín hiệu thực tế, rồi tăng dần phạm vi. Ví dụ các nấc **5% → 25% → 50% → 100%** chỉ là kế hoạch minh họa; tỷ lệ và thời gian quan sát phải phù hợp khối lượng request và mức rủi ro.

```text
                   ┌── 95% ──> Stable (v1)
Client -> Router --┤
                   └──  5% ──> Canary (v2)

Sau khi metrics đạt ngưỡng: tăng 5% -> 25% -> 50% -> 100%.
Nếu metrics xấu: ngừng tăng, đưa lưu lượng về Stable.
```

- **Ưu điểm:** giới hạn phạm vi tác động ban đầu, có thể quan sát lỗi dưới tải production trước khi phát hành rộng.
- **Đánh đổi:** cần định tuyến hoặc phân nhóm người dùng đáng tin cậy, khả năng đo metrics theo phiên bản và quy trình quyết định tiếp tục/dừng. Thời gian chạy song song thường lâu hơn.
- **Phù hợp:** thay đổi quan trọng, rủi ro cao, có đủ traffic và giám sát để đánh giá sớm.
- **Rollback:** giảm phần trăm Canary về 0 hoặc chuyển về Stable; phải xử lý cả tác động dữ liệu và request đang thực hiện.

**Lưu ý trên Kubernetes:** Service thông thường lựa chọn các endpoint khỏe theo selector, **không cung cấp cơ chế khai báo chính xác “5% request sang v2”**. Để thực hiện Canary có kiểm soát, thường cần Ingress/load balancer hỗ trợ trọng số, service mesh hoặc bộ điều khiển progressive delivery như Argo Rollouts/Flagger cùng thành phần định tuyến tương thích. Chia số Pod theo tỷ lệ không bảo đảm chia request đúng tỷ lệ, nhất là khi có keep-alive, session affinity hoặc các Pod xử lý tải khác nhau.

### Bảng lựa chọn nhanh

| Chiến lược | Downtime dự kiến | Tài nguyên phát hành | Phạm vi rủi ro khi bắt đầu | Đặc điểm rollback |
| --- | --- | --- | --- | --- |
| **Recreate** | Thường có | Thấp, không cần hai phiên bản chạy cùng lúc | Toàn bộ dịch vụ khi chuyển | Triển khai lại bản cũ, có thể gián đoạn |
| **Rolling Update** | Có thể gần bằng 0 nếu đủ replica/capacity và health check đúng | Tăng thêm theo `maxSurge`, có thể cấu hình | Tăng theo số instance được thay | Roll back rollout, cần chờ Pod cũ sẵn sàng |
| **Blue-Green** | Có thể gần bằng 0 khi chuyển tuyến đúng và hệ thống đủ sẵn sàng | Cao, thường chạy hai môi trường | Chuyển trực tiếp phần lớn/toàn bộ lưu lượng khi cutover | Chuyển tuyến về Blue nếu còn tương thích |
| **Canary** | Có thể gần bằng 0 khi định tuyến và capacity tốt | Cần duy trì Stable và Canary đồng thời | Khởi đầu nhỏ, tăng có kiểm soát | Đưa tỷ lệ Canary về 0; hạn chế tiếp xúc lỗi |

Không có chiến lược nào tự bảo đảm *zero downtime*. Chất lượng health check, kết nối đang mở, đủ tài nguyên, trạng thái dữ liệu, thành phần định tuyến và khả năng rollback mới quyết định trải nghiệm thực tế.

## 3. Kubernetes và pipeline phối hợp như thế nào?

### 3.1. Pipeline là chuỗi bước, chiến lược là cách thay workload

Một pipeline phát hành có thể được thiết kế ở mức logic như sau:

```text
1. Commit / merge thay đổi
2. Chạy unit test, integration test và kiểm tra bảo mật
3. Build image, gắn định danh bất biến (digest), đẩy lên registry
4. Triển khai staging và chạy smoke test
5. Phê duyệt phát hành production (nếu quy trình yêu cầu)
6. Kích hoạt chiến lược đã chọn: Rolling / Blue-Green / Canary / Recreate
7. Quan sát health + SLI/SLO + metrics theo phiên bản
8. Đạt ngưỡng: promote; không đạt: dừng và rollback
9. Ghi lại phiên bản, người phê duyệt, thời điểm và kết quả
```

Bước 6 có thể gọi Kubernetes API, Helm, một GitOps controller hoặc công cụ progressive delivery. Bước 7–8 có thể do pipeline điều phối hoặc bộ điều khiển phát hành thực hiện. **Một bước `kubectl apply` chạy thành công chỉ chứng minh API nhận cấu hình; chưa chứng minh service khỏe hay bản phát hành đạt tiêu chí nghiệp vụ.**

### 3.2. Ví dụ Rolling Update trên Kubernetes

Giả sử `orders-api` có 4 replica, chạy HTTP trên cổng 8080. Cấu hình rút gọn dưới đây mô tả chiến lược và điều kiện Pod sẵn sàng:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:2.4.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
```

Với cấu hình này, Deployment controller có thể tạo tối đa 5 Pod (4 replica mong muốn + 1 Pod surge) và không chủ động giảm số Pod **sẵn sàng** xuống dưới 4 theo giới hạn `maxUnavailable: 0` trong quá trình rolling. Điều này cần ít nhất tài nguyên cho Pod thứ năm; nếu thiếu tài nguyên hoặc `v2` không đạt readiness, rollout có thể bị kẹt. Cần có Service chọn nhãn `app: orders-api` để định tuyến đến các endpoint sẵn sàng.

Một pipeline có thể cập nhật image rồi kiểm tra trạng thái:

```bash
kubectl set image deployment/orders-api api=registry.example.com/orders-api:2.4.0
kubectl rollout status deployment/orders-api --timeout=300s
kubectl get pods -l app=orders-api
```

Khi cần quay lại revision trước trong lịch sử Deployment:

```bash
kubectl rollout undo deployment/orders-api
kubectl rollout status deployment/orders-api --timeout=300s
```

`rollout undo` là thao tác thay lại Pod template, **không rollback cơ sở dữ liệu, message đã gửi hoặc các tác động bên ngoài**. Cần giữ image/revision cũ và kiểm tra đường dẫn rollback trong môi trường trước khi gặp sự cố thật.

### 3.3. Ví dụ Blue-Green: thay đích của Service

Giả sử hai Deployment `orders-blue` (`version: blue`) và `orders-green` (`version: green`) cùng khai báo `app: orders-api`. Cấu hình Service đang chọn Blue:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
spec:
  selector:
    app: orders-api
    version: blue
  ports:
    - port: 80
      targetPort: 8080
```

Sau khi kiểm tra riêng Green, đổi selector `version: blue` thành `version: green` qua GitOps/manifest hoặc lệnh có kiểm soát. Kubernetes sẽ cập nhật các endpoint liên quan, nhưng quá trình lan truyền và các kết nối đang mở có thể khiến một khoảng chuyển tiếp còn thấy phiên bản cũ. Không xóa Blue ngay: giữ lại đủ lâu để đánh giá `v2` và có đường quay về. Bảo đảm Service không vô tình chọn cả hai phiên bản khi mong muốn chuyển nguyên nhóm.

### 3.4. Ví dụ Canary: tách định tuyến và quyết định phát hành

Một bản phát hành Canary thường cần ít nhất ba thành phần:

1. **Stable workload** và **Canary workload** có thể cùng hoạt động và truy cập dữ liệu tương thích.
2. **Traffic router** định tuyến theo tỷ lệ request hoặc nhóm người dùng; cấu hình thực tế tùy Ingress, cloud load balancer hoặc service mesh.
3. **Analysis/approval gate** theo dõi tỷ lệ lỗi, độ trễ và chỉ số nghiệp vụ theo từng phiên bản trước khi tăng lưu lượng.

Ví dụ chính sách phát hành (giả mã, **không phải Kubernetes manifest có thể apply trực tiếp**):

```text
route canary=5%
observe 10 minutes
if error_rate_canary > agreed_threshold or p95_latency_regresses:
    route canary=0%
    stop_release
else:
    route canary=25%
    observe_again
    ...
    route canary=100%
```

Ngưỡng và thời gian trên chỉ để minh họa: muốn kết luận đáng tin cậy cần đủ lượng request, đường đo tách riêng Stable/Canary và xử lý trường hợp thiếu dữ liệu. Lưu lượng quá thấp có thể khiến 10 phút quan sát không đủ phát hiện vấn đề.

## 4. Đảm bảo an toàn: health check, dữ liệu và rollback

### 4.1. Kiểm tra sức khỏe không chỉ là Pod đang chạy

- **Startup probe**: dành thời gian cho ứng dụng khởi động chậm; khi được cấu hình, nó giúp tránh liveness/readiness kiểm tra quá sớm.
- **Readiness probe**: cho biết Pod có thể nhận traffic qua Service hay chưa; nên kiểm tra đủ những điều kiện tối thiểu để phục vụ request.
- **Liveness probe**: phát hiện ứng dụng bị kẹt và cần restart; cấu hình quá nhạy có thể gây vòng lặp restart.
- **Quan sát sau phát hành**: theo dõi tỷ lệ HTTP 5xx, timeout, độ trễ p95/p99, mức sử dụng CPU/memory, log/trace, trạng thái dependency và KPI nghiệp vụ như tỷ lệ tạo đơn thành công.

Một Pod `Ready` là điều kiện quan trọng nhưng không thể chứng minh toàn bộ luồng nghiệp vụ hoạt động. Ví dụ `/ready` trả `200`, trong khi API tạo đơn lỗi vì migration chưa tương thích. Vì thế cần smoke test các đường đi chính và phân tách metrics của `v1`/`v2` khi đánh giá Canary.

### 4.2. Tương thích dữ liệu khi hai phiên bản cùng chạy

Rolling Update, Blue-Green và Canary có thể khiến `v1` và `v2` cùng truy cập một cơ sở dữ liệu. Nếu `v2` đổi tên hoặc xóa ngay cột mà `v1` đang đọc, rollback có thể làm phiên bản cũ hỏng dù hạ tầng đã quay về bản trước.

Một mẫu an toàn là **expand → migrate → contract**:

1. **Expand:** thêm cột/bảng hoặc cấu trúc mới theo cách `v1` vẫn chạy được; không xóa trường cũ.
2. **Migrate:** triển khai `v2` có khả năng đọc dữ liệu cũ và mới; chuyển đổi/backfill dữ liệu, xác minh các bên đọc/ghi; khi cần, tạm hỗ trợ cả hai dạng.
3. **Contract:** chỉ bỏ cấu trúc cũ sau khi mọi instance và consumer liên quan đã chuyển sang hợp đồng dữ liệu mới, thời gian rollback đã hết và dữ liệu đã được xác minh.

Ngoài database, kiểm tra tương thích message queue, event schema, cache key, session/token và API dành cho client phiên bản cũ. Với cập nhật dữ liệu không thể đảo ngược, cần kế hoạch khôi phục riêng; rollback ứng dụng có thể không đủ.

### 4.3. Thiết kế rollback trước khi phát hành

| Chiến lược | Dấu hiệu cần dừng | Hành động rollback điển hình | Điều kiện cần xác nhận |
| --- | --- | --- | --- |
| Recreate | Bản mới không lên Ready hoặc smoke test lỗi | Khởi chạy lại bản cũ | Bản cũ còn image/cấu hình hợp lệ; chấp nhận thêm downtime |
| Rolling Update | Readiness không đạt, 5xx tăng, p95 xấu | `kubectl rollout undo` hoặc revert image/manifest | Revision còn lưu; capacity đủ; schema tương thích |
| Blue-Green | Green lỗi sau cutover | Chuyển router/Service về Blue | Blue còn khỏe; đường dữ liệu và kết nối vẫn phù hợp |
| Canary | Metrics Canary vượt ngưỡng hoặc KPI suy giảm | Đưa trọng số Canary về 0, giữ Stable | Định tuyến thực sự giảm traffic; phiên bản Stable vẫn an toàn |

Rollback cần có **người hoặc bộ điều khiển chịu trách nhiệm**, thao tác đã được tập dượt, dữ liệu quan sát xác thực và một điều kiện rõ ràng để mở lại phát hành. Một số lỗi xảy ra trễ sau khi toàn bộ traffic đã chuyển, vì thế nên duy trì giám sát sau khi promote và có phương án xử lý khi thời gian rollback nhanh đã kết thúc.

## 5. Chọn chiến lược theo yêu cầu vận hành

Không chọn chiến lược theo tên công cụ đang dùng. Trước khi quyết định, hãy trả lời:

1. **Downtime:** dịch vụ có chấp nhận cửa sổ bảo trì không? Có nhiều replica và yêu cầu giữ kết nối đang mở không?
2. **Tài nguyên:** cluster có đủ CPU/memory để chạy thêm một Pod, cả môi trường Green, hay Stable cùng Canary không?
3. **Rủi ro:** lỗi ảnh hưởng tất cả người dùng có chấp nhận được không? Có cần giới hạn phiên bản mới ở 1–5% traffic trước không?
4. **Khả năng quan sát:** có metrics theo phiên bản, ngưỡng dừng, lượng traffic đủ để đánh giá và người chịu trách nhiệm quyết định không?
5. **Dữ liệu:** hai phiên bản có thể cùng đọc/ghi dữ liệu không? Migration có lộ trình tương thích ngược không?
6. **Phục hồi:** mất bao lâu để quay lại, phải rollback riêng dữ liệu/queue không, và quy trình đã được diễn tập chưa?

Ví dụ lựa chọn:

| Bối cảnh | Ưu tiên xem xét | Vì sao |
| --- | --- | --- |
| Công cụ nội bộ ít người dùng, có giờ bảo trì | Recreate | Giản đơn; downtime đã được chấp nhận |
| API stateless có nhiều replica, cần phát hành liên tục và tài nguyên hạn chế | Rolling Update | Thay theo đợt, kiểm soát `maxSurge` và `maxUnavailable` |
| Dịch vụ giao dịch cần chuẩn bị, kiểm tra đầy đủ môi trường mới và chuyển lại nhanh | Blue-Green | Giữ song song hai môi trường để chuyển đích và quay về |
| Thay đổi thuật toán tính giá có rủi ro nghiệp vụ cao, đủ lưu lượng để so sánh | Canary | Phơi bày thay đổi với một phần người dùng, tăng dần khi đạt tiêu chí |

**Một sản phẩm có thể dùng nhiều chiến lược**: Rolling Update cho phần lớn dịch vụ, Blue-Green cho hệ thống cần cutover rõ ràng, Canary cho thay đổi nhạy cảm. Pipeline có thể hỗ trợ nhiều chiến lược trên cùng nền tảng điều phối.

## 6. Thực hành phân biệt ba lớp

### Bài tập A — Xác định chủ thể chịu trách nhiệm

Phân loại mỗi hành động là **P** (pipeline CI/CD), **S** (chiến lược triển khai), hay **O** (công cụ điều phối). Một hoạt động thực tế có thể được kết hợp bởi nhiều lớp; hãy chọn lớp quyết định trực tiếp nhất.

1. Chạy unit test, quét dependency và xuất image sau khi merge.
2. Quyết định chỉ cho 5% request vào `v2` trong giai đoạn đầu.
3. Tạo Pod thay thế khi một Pod chết để khôi phục số replica mong muốn.
4. Quy định không tăng lên 25% nếu tỷ lệ 5xx của Canary vượt ngưỡng.
5. Cập nhật EndpointSlice khi Pod mới đạt readiness và Pod cũ bị loại.
6. Yêu cầu phê duyệt của người phụ trách trước khi gọi lệnh production.

**Đáp án gợi ý:** 1–P; 2–S (traffic router thực thi); 3–O; 4–S (pipeline hoặc analysis controller có thể tự động thực thi ngưỡng); 5–O; 6–P. Câu 4 cho thấy ranh giới giữa *quy tắc phát hành* và *công cụ thực hiện quy tắc*.

### Bài tập B — Thiết kế bản phát hành cho `orders-api`

**Yêu cầu:** API có 4 replica, không được ngắt dịch vụ khi triển khai; cluster chỉ còn tài nguyên cho 1 Pod bổ sung. `v1` và `v2` cùng đọc/ghi một database. Nhóm có dashboard 5xx và p95 nhưng chưa có traffic router hỗ trợ tỷ trọng chính xác.

**Đề xuất ban đầu:** sử dụng Rolling Update với `replicas: 4`, `maxSurge: 1`, `maxUnavailable: 0`, readiness probe và theo dõi các metrics sau mỗi lần thay instance. Xác minh Pod mới có thể được cấp phát và schema tương thích cả hai phiên bản trước khi phát hành. Nếu ràng buộc của hệ thống là *tuyệt đối không được mất request*, phải bổ sung kiểm tra thực tế về kết nối, load balancer, xử lý shutdown/draining và tải; chỉ cấu hình Deployment chưa đủ để đưa ra cam kết đó.

**Câu hỏi mở rộng:** nếu rủi ro business tăng cao và cần tách 5% traffic thật sự, phải thêm gì? → Bổ sung định tuyến trọng số hoặc bộ điều khiển Canary tương thích, metrics phân tách theo phiên bản và quy tắc promote/rollback. Chỉ tăng hoặc giảm số replica không bảo đảm tỷ lệ request chính xác.

## 7. Những nhầm lẫn cần tránh

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Pipeline xanh nghĩa là bản phát hành không lỗi.” | Pipeline xác minh các điều kiện được cấu hình; phải tiếp tục kiểm tra sức khỏe và hành vi production. |
| “Cứ dùng Kubernetes là có Canary.” | Kubernetes quản lý workload; Canary kiểm soát cần routing/điều phối phát hành bổ sung. |
| “Rolling Update luôn không downtime.” | Phụ thuộc replica, capacity, readiness, kết nối và tương thích ứng dụng. |
| “Blue-Green rollback là đổi Service, thế là xong.” | Đổi đích traffic có thể nhanh, nhưng schema/dữ liệu, kết nối đang mở và trạng thái hệ thống vẫn phải tương thích. |
| “Pod Ready tức là KPI kinh doanh đạt.” | Readiness là tín hiệu có thể nhận request, không thay thế kiểm tra luồng nghiệp vụ và metrics thực tế. |
| “Rollback image cũng rollback database.” | Rollback workload không tự hoàn nguyên migration hay các side effect ngoài hệ thống. |

## Ghi nhớ

- **Pipeline CI/CD** xác định các bước và điều kiện đưa thay đổi đến production.
- **Chiến lược triển khai** xác định cách phiên bản cũ/mới được thay thế, nhận lưu lượng và quay về.
- **Công cụ điều phối** giữ workload chạy theo trạng thái mong muốn và cung cấp các cơ chế thực thi.
- Chọn Recreate, Rolling Update, Blue-Green hoặc Canary bằng các ràng buộc thực tế về **downtime, năng lực tài nguyên, phạm vi rủi ro, quan sát và khả năng rollback**. Cần xem xét **tương thích dữ liệu** trước khi chọn chiến lược có hai phiên bản cùng chạy.
