# Thay dần từng nhóm bản sao bằng rolling deployment

Rolling deployment là chiến lược thay phiên bản ứng dụng theo từng nhóm bản sao. Bộ điều phối tạo một số instance mới, chờ chúng khởi động và đạt trạng thái sẵn sàng, rồi mới giảm dần số instance cũ. Quá trình lặp lại cho đến khi toàn bộ nhóm phục vụ chạy phiên bản mới. Trong giai đoạn chuyển tiếp, hai phiên bản có thể cùng tồn tại và cùng xử lý lưu lượng.

Chiến lược này giúp cập nhật ứng dụng mà không phải dừng toàn bộ dịch vụ cùng lúc. Tuy nhiên, khả năng phục vụ liên tục phụ thuộc vào số bản sao, capacity dự phòng, readiness, cách điều phối traffic và mức tương thích giữa hai phiên bản. Rolling deployment không tự động bảo đảm zero downtime; nhóm cần thiết kế và xác minh từng điều kiện để tránh làm giảm năng lực phục vụ hoặc tạo lỗi trong lúc thay thế.

## 1. Rolling deployment giải quyết vấn đề gì?

Giả sử một dịch vụ đang chạy sáu bản sao của phiên bản 2.3.0. Nếu dừng cả sáu bản sao rồi mới khởi động phiên bản 2.4.0, dịch vụ có thể ngừng phục vụ trong thời gian thay thế. Với rolling deployment, bộ điều phối thay từng phần:

1. Tạo một hoặc một nhóm bản sao phiên bản 2.4.0.
2. Chờ các bản sao mới khởi động và vượt qua readiness check.
3. Cho phép các bản sao mới nhận lưu lượng.
4. Dừng một phần bản sao phiên bản 2.3.0.
5. Lặp lại cho đến khi không còn bản sao cũ.

Trong ví dụ, dịch vụ có thể duy trì gần sáu bản sao sẵn sàng trong khi số bản sao mới tăng dần. Nếu phiên bản mới không khởi động được, bộ điều phối có thể ngừng tiến trình thay thế và giữ các bản sao cũ còn hoạt động.

Rolling deployment thường phù hợp với dịch vụ chạy nhiều replica sau load balancer hoặc service. Nó giảm nhu cầu duy trì hai môi trường hoàn chỉnh như Blue-Green, nhưng vẫn cần một phần capacity bổ sung để các phiên bản chồng lấn.

## 2. Trình tự một lần rolling update

Một lần cập nhật có thể được nhìn theo trạng thái của nhóm replica:

~~~text
Trước rollout:
v2.3  v2.3  v2.3  v2.3  v2.3  v2.3

Tạo bản sao mới:
v2.3  v2.3  v2.3  v2.3  v2.3  v2.3  v2.4

Bản mới Ready, giảm một bản cũ:
v2.3  v2.3  v2.3  v2.3  v2.3  v2.4

Tiếp tục thay từng phần:
v2.3  v2.3  v2.3  v2.4  v2.4  v2.4

Hoàn tất:
v2.4  v2.4  v2.4  v2.4  v2.4  v2.4
~~~

Đây là minh họa logic; số bản sao được tạo và dừng trong mỗi bước phụ thuộc vào chính sách rollout, trạng thái readiness và capacity thực tế. Một rollout thực tế có thể thay nhiều Pod cùng lúc hoặc tạm dừng nếu bản mới không đạt điều kiện.

Các trạng thái quan trọng cần phân biệt:

- **Created:** workload mới đã được tạo.
- **Scheduled:** instance mới đã được đặt lên node hoặc máy chủ.
- **Started:** tiến trình đã bắt đầu chạy.
- **Ready:** instance đáp ứng điều kiện nhận lưu lượng.
- **Available:** instance đã duy trì trạng thái sẵn sàng đủ thời gian theo chính sách của workload.
- **Terminating:** instance cũ đang drain và đóng tài nguyên.

Không nên dừng bản cũ chỉ vì bản mới đã được tạo hoặc process đang chạy. Readiness phải phản ánh điều kiện tối thiểu để nhận traffic; nếu có minReadySeconds, controller còn có thể chờ instance duy trì trạng thái Ready trước khi xem là Available.

## 3. Chọn số bản sao được thay trong mỗi đợt

Kích thước từng đợt thay thế quyết định tốc độ rollout và mức độ rủi ro. Thay ít bản sao mỗi lần giúp giới hạn phạm vi ảnh hưởng và dễ quan sát, nhưng kéo dài thời gian phát hành. Thay nhiều bản sao giúp hoàn tất nhanh hơn, nhưng nếu phiên bản mới có lỗi thì nhiều người dùng hoặc request có thể bị ảnh hưởng cùng lúc.

Khi chọn batch size, cần xét:

- Tổng số replica và mức tải hiện tại.
- Năng lực còn lại nếu một số replica tạm thời chưa sẵn sàng.
- Thời gian khởi động và kiểm tra của phiên bản mới.
- Tỷ lệ request lỗi và độ trễ có thể chấp nhận.
- Mức độ tương thích giữa phiên bản cũ và mới.
- Khả năng dừng rollout khi có tín hiệu xấu.
- Thời gian cần thiết để hoàn tất toàn bộ lần phát hành.

Với dịch vụ có ít replica, thay một bản sao có thể là một phần lớn tổng capacity. Với dịch vụ nhiều replica, thay một nhóm nhỏ có thể tạo tín hiệu canary tự nhiên, nhưng nhóm vẫn cần đảm bảo các replica mới được phân bố trên các miền lỗi phù hợp.

## 4. maxSurge và maxUnavailable trong Kubernetes

Kubernetes Deployment dùng hai tham số để điều khiển rolling update:

- **maxSurge:** số Pod bổ sung tối đa được phép vượt số replica mong muốn trong quá trình cập nhật.
- **maxUnavailable:** số Pod tối đa có thể không sẵn sàng so với số replica mong muốn trong quá trình cập nhật.

Hai tham số này xác định sự đánh đổi giữa capacity tạm thời và số replica phải duy trì sẵn sàng. maxSurge lớn thường cần thêm tài nguyên để chạy Pod mới trong lúc Pod cũ còn tồn tại. maxUnavailable lớn cho phép giảm số Pod cũ sớm hơn, nhưng làm giảm capacity sẵn sàng trong quá trình rollout.

Ví dụ với Deployment có sáu replica:

| Cấu hình | Tác động dự kiến |
|---|---|
| maxSurge: 2, maxUnavailable: 0 | Có thể tạo thêm tối đa hai Pod; rollout giữ mục tiêu không chủ động giảm số Pod Available dưới sáu |
| maxSurge: 1, maxUnavailable: 1 | Cho phép một Pod bổ sung và tối đa một Pod không sẵn sàng; cân bằng tài nguyên và capacity |
| maxSurge: 0, maxUnavailable: 2 | Không tạo Pod vượt số replica mong muốn; có thể giảm tối đa hai Pod sẵn sàng trong lúc cập nhật |

Kubernetes cho phép khai báo giá trị tuyệt đối hoặc phần trăm. Khi dùng phần trăm, maxSurge được làm tròn lên còn maxUnavailable được làm tròn xuống. Vì vậy, cần xem kết quả thực tế với số replica nhỏ. Với một replica, giá trị phần trăm có thể tương đương một Pod surge và không Pod unavailable theo quy tắc làm tròn.

Ít nhất một trong hai giá trị phải cho phép tiến trình cập nhật có thể diễn ra; cấu hình không cho phép tạo Pod bổ sung lẫn giảm Pod cũ sẽ khiến rollout không thể tiến triển. Việc chọn giá trị còn phải xét capacity, PDB, autoscaling và topology của cluster.

## 5. Ví dụ cấu hình Deployment

Đoạn manifest dưới đây minh họa một rolling update cho dịch vụ có sáu replica:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
spec:
  replicas: 6
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 0
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      containers:
        - name: app
          image: registry.example.com/order-api@sha256:VERIFIED_DIGEST
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
~~~

VERIFIED_DIGEST là chỗ giữ cho digest đã được pipeline xác minh. Manifest minh họa các trường chính; cấu hình thực tế cần bổ sung resource requests/limits, liveness hoặc startup probe khi phù hợp, security context, cấu hình mạng và các thuộc tính vận hành khác.

Trong ví dụ, controller có thể tạo tối đa hai Pod vượt số replica mong muốn và không chủ động giảm số Pod Available dưới sáu trong điều kiện rollout bình thường. Nếu cluster không đủ tài nguyên để schedule Pod mới, rollout có thể chờ; điều này tốt hơn việc dừng Pod cũ quá sớm và làm giảm capacity.

## 6. Readiness quyết định thời điểm chuyển traffic

Readiness probe trả lời câu hỏi instance hiện có thể nhận yêu cầu hay chưa. Khi probe thất bại, Pod không được xem là endpoint sẵn sàng của Service trong Kubernetes. Khi probe đạt, endpoint có thể được đưa trở lại nhóm phục vụ.

Readiness cần kiểm tra các điều kiện thật sự cần cho khả năng phục vụ, ví dụ:

- Ứng dụng đã hoàn tất khởi tạo.
- Cấu hình bắt buộc đã được nạp và xác thực.
- Dependency thiết yếu có thể được sử dụng.
- Listener và thành phần xử lý request hoạt động.
- Schema hoặc giao thức cần thiết tương thích với phiên bản hiện tại.

Readiness không nên thực hiện truy vấn nặng hoặc phụ thuộc vào mọi dịch vụ tùy chọn. Nếu một dịch vụ không thiết yếu tạm thời lỗi nhưng ứng dụng vẫn có fallback an toàn, đánh dấu toàn bộ instance NotReady có thể làm giảm capacity không cần thiết.

Probe quá nhạy có thể khiến Pod liên tục ra vào endpoint; probe quá lỏng có thể cho traffic đến instance chưa thực sự phục vụ được. Cần thử nghiệm với tình huống startup chậm, dependency gián đoạn và tải cao.

## 7. Tính tương thích khi hai phiên bản cùng chạy

Trong rolling update, phiên bản cũ và mới thường cùng tồn tại trong một khoảng thời gian. Vì vậy, mọi giao tiếp dùng chung cần tương thích trong giai đoạn chuyển tiếp:

- Client có thể gửi request đến cả phiên bản cũ và mới.
- Service nội bộ có thể gọi một API đang được cập nhật.
- Worker cũ và mới có thể cùng đọc message từ một queue.
- Hai phiên bản có thể đọc và ghi cùng database.
- Cache có thể được tạo bởi phiên bản này và đọc bởi phiên bản kia.

Nếu phiên bản mới đổi tên field API hoặc thay schema message theo cách không tương thích, một service vẫn chạy phiên bản cũ có thể lỗi khi nhận dữ liệu mới. Nên ưu tiên thay đổi theo hướng mở rộng trước, chuyển dần producer/consumer, rồi mới loại bỏ định dạng cũ.

Với database, mô hình expand–migrate–contract giúp giữ tương thích: thêm cấu trúc mới mà mã cũ vẫn hoạt động; triển khai mã có thể đọc dữ liệu cũ và mới; migrate dữ liệu; sau khi mọi instance cũ đã biến mất mới loại bỏ cấu trúc cũ. Rollback image không tự hoàn tác migration đã làm mất dữ liệu.

## 8. Kết hợp rollout với graceful shutdown

Khi controller giảm replica cũ, Pod hoặc instance bị loại cần rời khỏi nhóm phục vụ có kiểm soát. Quy trình này gồm:

1. Đánh dấu instance cũ không còn nhận traffic mới.
2. Chờ routing hoặc load balancer cập nhật trạng thái endpoint.
3. Cho request đang xử lý hoàn tất trong thời gian drain.
4. Dừng nhận job mới từ queue và hoàn tất hoặc bàn giao job hiện tại.
5. Đóng listener, connection pool và tài nguyên.
6. Kết thúc tiến trình trước khi hết termination grace period.

Nếu instance cũ bị kết thúc ngay khi bị giảm replica, request đang chạy có thể bị reset. Nếu drain quá lâu, rollout có thể bị chậm và tài nguyên cũ tiếp tục được giữ. Thời gian của ứng dụng, load balancer và nền tảng cần được phối hợp theo cùng một ngân sách.

## 9. Capacity và placement trong giai đoạn chồng lấn

Rolling update có thể cần nhiều tài nguyên hơn trạng thái ổn định vì Pod mới được tạo trước khi Pod cũ bị dừng. Capacity cần đủ cho:

- Replica cũ còn phục vụ.
- Replica mới đang khởi động hoặc đã sẵn sàng.
- Sidecar, init container và thành phần nền tảng.
- Tải tăng hoặc HPA scale trong lúc rollout.
- Database connections, cache, broker và quota dùng chung.

Một cluster còn tổng CPU nhưng không có node phù hợp vẫn có thể không schedule được Pod mới do memory, affinity, topology spread, volume hoặc quota. Vì thế, phải kiểm tra allocatable capacity và điều kiện placement, không chỉ tổng tài nguyên danh nghĩa.

Nếu thiếu capacity, có thể giảm maxSurge, bổ sung node hoặc chia rollout thành nhóm nhỏ. Tăng maxUnavailable chỉ khi số replica còn lại vẫn đủ chịu tải và đáp ứng yêu cầu sẵn sàng. Không nên giảm resource request khi chưa có số liệu chứng minh mức khai báo hiện tại quá cao.

## 10. Theo dõi tiến độ và phát hiện rollout bị kẹt

Một rollout có thể không tiến triển vì Pod mới Pending, image pull lỗi, readiness thất bại, dependency không sẵn sàng hoặc thiếu capacity. Nhóm cần quan sát:

- Desired, current, updated, ready và available replicas.
- Số Pod cũ và mới đang hoạt động.
- Pod Pending và lý do scheduler không đặt được Pod.
- Image pull error, crash loop và restart count.
- Readiness probe failure và thời gian startup.
- CPU, memory, quota và connection pool.
- Request rate, error rate, latency theo phiên bản.
- Trạng thái migration và tính tương thích của dependency.

Trong Kubernetes, có thể dùng các lệnh quan sát như:

~~~bash
kubectl rollout status deployment/order-api
kubectl get deployment order-api
kubectl get pods -l app=order-api
kubectl describe deployment order-api
~~~

Các lệnh trên chỉ đọc trạng thái. Khi điều tra Pod cụ thể, xem events và logs để phân biệt lỗi scheduling, image pull, startup, probe hay ứng dụng. Không nên liên tục khởi động lại Pod mà chưa xác định nguyên nhân.

progressDeadlineSeconds cho phép Deployment báo rollout không tiến triển trong khoảng thời gian quy định. Đây là tín hiệu trạng thái; nó không tự động bảo đảm mọi ứng dụng được rollback. Pipeline hoặc người vận hành cần có hành động tiếp theo rõ ràng khi deadline bị vượt.

## 11. Tạm dừng, tiếp tục và rollback

Khi một nhóm Pod mới đã được tạo nhưng chỉ số chưa đủ rõ, nhóm có thể tạm dừng rollout để giữ nguyên trạng thái hiện tại trong lúc điều tra. Việc tạm dừng giúp giới hạn phạm vi thay đổi; nó không tự động đưa traffic về phiên bản cũ.

Các quyết định thường gặp:

| Tình huống | Hành động |
|---|---|
| Pod mới chưa Ready vì dependency khởi động chậm nhưng còn trong deadline | Chờ có giới hạn và theo dõi nguyên nhân |
| Pod mới Pending do thiếu capacity | Giữ Pod cũ, bổ sung capacity hoặc điều chỉnh batch sau khi review |
| Readiness thất bại do cấu hình sai | Dừng rollout, sửa cấu hình hoặc phát hành lại |
| Error rate hoặc lỗi nghiệp vụ tăng rõ rệt | Dừng tăng rollout và đánh giá rollback |
| Rollout ổn định, đủ mẫu kiểm tra | Tiếp tục thay các nhóm còn lại |

Rollback thường triển khai lại revision hoặc artifact trước đó. Trước khi thực hiện, cần xác minh dữ liệu và API vẫn tương thích với phiên bản cũ. Nếu migration đã thay đổi schema theo cách phiên bản cũ không đọc được, rollback ứng dụng có thể làm sự cố nặng hơn; khi đó có thể cần forward fix hoặc phục hồi dữ liệu theo runbook.

Với Kubernetes, các thao tác quản trị rollout có thể gồm:

~~~bash
kubectl rollout pause deployment/order-api
kubectl rollout resume deployment/order-api
kubectl rollout history deployment/order-api
kubectl rollout undo deployment/order-api
~~~

Các lệnh này minh họa khả năng pause, resume, xem lịch sử và hoàn tác Deployment. Cần xác nhận đúng cluster, namespace, revision và chính sách phát hành trước khi chạy lệnh thay đổi. rollout undo không hoàn tác database migration, message đã gửi hoặc tác động bên ngoài ứng dụng.

## 12. Những nguyên nhân thường làm rolling deployment thất bại

### Readiness không phản ánh khả năng phục vụ

Pod được đánh dấu Ready quá sớm nên nhận traffic trước khi khởi tạo xong; hoặc probe quá nghiêm ngặt khiến Pod khỏe bị loại liên tục. Cần thiết kế endpoint kiểm tra nhẹ và đại diện cho điều kiện phục vụ.

### Không đủ tài nguyên cho Pod mới

Pod mới Pending khiến controller không thể tiến triển. Cần kiểm tra allocatable capacity, resource requests, topology, quota và tài nguyên dependency.

### Hai phiên bản không tương thích

API, message hoặc schema thay đổi không tương thích làm lỗi xuất hiện trong giai đoạn hai phiên bản cùng chạy. Cần thiết kế thay đổi theo hướng tương thích và chỉ contract sau khi phiên bản cũ đã rời hệ thống.

### Ứng dụng không shutdown graceful

Pod cũ bị kết thúc khi còn request hoặc job đang xử lý. Cần phối hợp readiness, connection draining, tín hiệu kết thúc và termination grace period.

### Rollout quá nhanh

Nhiều Pod mới nhận traffic trước khi nhóm có đủ mẫu quan sát. Cần giảm batch, thêm thời gian kiểm tra hoặc dùng điều kiện tự động dừng dựa trên metrics.

### Chỉ kiểm tra trạng thái controller

Deployment báo hoàn tất nhưng nghiệp vụ vẫn lỗi. Cần bổ sung smoke test, synthetic check, metrics và xác minh dữ liệu sau phát hành.

## 13. Khi nào nên dùng rolling deployment?

Rolling deployment thường phù hợp khi:

- Ứng dụng có nhiều replica và có thể phục vụ trong lúc thay thế từng phần.
- Phiên bản cũ và mới tương thích trong giai đoạn cùng chạy.
- Có health/readiness check đáng tin cậy.
- Có đủ capacity cho surge hoặc chấp nhận một mức unavailable có kiểm soát.
- Load balancer hoặc service có thể loại instance không sẵn sàng.
- Quy trình shutdown có thể drain request và job.
- Nhóm có metrics để phát hiện lỗi theo phiên bản.

Chiến lược này có thể không phù hợp nếu ứng dụng chỉ có một instance mà không thể chạy hai phiên bản cùng lúc, nếu migration không tương thích, hoặc nếu yêu cầu cutover tức thời cần một môi trường thay thế độc lập. Trong các trường hợp đó, có thể cân nhắc Recreate, Blue-Green hoặc một phương án rollout khác dựa trên yêu cầu sẵn sàng và chi phí.

## 14. Ví dụ: cập nhật order API từ sáu replica lên phiên bản mới

Một dịch vụ order API đang chạy sáu replica phiên bản 2.3.0. Nhóm chuẩn bị phát hành 2.4.0, bổ sung trường ghi chú giao hàng. Phiên bản mới có thể đọc schema cũ và mới; migration đã thêm cột theo cách tương thích với phiên bản cũ.

**Chuẩn bị:** CI tạo artifact 2.4.0, ghi digest vào release manifest, chạy test và triển khai staging. Nhóm xác nhận resource request, readiness probe, database connection budget và thời gian shutdown.

**Bắt đầu rollout:** Deployment dùng maxSurge bằng 2 và maxUnavailable bằng 0. Controller tạo hai Pod mới trong khi sáu Pod cũ vẫn tồn tại. Hai Pod mới phải vượt qua startup và readiness; sau đó chúng được xem xét là available theo chính sách.

**Thay nhóm cũ:** khi capacity và health check đạt, controller giảm một phần Pod cũ. Ứng dụng cũ ngừng nhận request mới, drain request đang xử lý rồi thoát. Controller tiếp tục tạo Pod mới và loại Pod cũ theo nhịp cập nhật.

**Theo dõi:** nhóm so sánh error rate, p95 latency, database connections, tỷ lệ tạo đơn và lỗi worker theo version. Nếu một Pod mới không Ready do lỗi cấu hình, rollout dừng tiến triển và các Pod cũ còn lại tiếp tục phục vụ.

**Hoàn tất:** khi sáu replica mới đều Available, không còn Pod cũ trong nhóm và smoke test đạt, nhóm xác nhận release. Cột dữ liệu cũ chỉ được loại bỏ ở một release sau, khi không còn instance nào phụ thuộc vào nó.

Ví dụ này cho thấy rolling deployment là một chuỗi thay thế có điều kiện. Mỗi nhóm mới cần chứng minh khả năng phục vụ trước khi nhóm cũ được giảm; dữ liệu và giao thức cần tương thích trong suốt giai đoạn chồng lấn.

## 15. Checklist cho một lần rolling deployment

Trước và trong khi rollout, nhóm có thể rà soát:

- [ ] Artifact mới có version và digest đã được xác minh.
- [ ] Số replica, maxSurge và maxUnavailable phù hợp với capacity và yêu cầu sẵn sàng.
- [ ] Cluster có đủ allocatable resources, quota và điều kiện placement cho Pod mới.
- [ ] Readiness probe phản ánh đúng khả năng nhận traffic; startup probe được dùng nếu ứng dụng khởi động lâu.
- [ ] Phiên bản cũ và mới tương thích về API, message, cache và schema dữ liệu.
- [ ] Migration đã được kiểm thử và có kế hoạch expand–migrate–contract phù hợp.
- [ ] Load balancer chỉ gửi traffic đến endpoint sẵn sàng.
- [ ] Graceful shutdown và connection draining cho phép request/job đang chạy hoàn tất hoặc bàn giao.
- [ ] Metrics và logs có thể phân đoạn theo version hoặc release ID.
- [ ] Có điều kiện dừng rollout khi readiness, capacity hoặc chỉ số nghiệp vụ không đạt.
- [ ] Kế hoạch rollback đã xét đến schema, dữ liệu và tác động bên ngoài.
- [ ] Sau rollout, readback xác nhận toàn bộ replica chạy đúng digest và smoke test đạt.

Rolling deployment thay phiên bản theo từng nhóm bản sao để duy trì dịch vụ trong quá trình cập nhật. Hiệu quả của nó đến từ việc điều phối đúng thứ tự tạo mới, kiểm tra readiness, chuyển traffic và dừng bản cũ. Khi batch size, maxSurge, maxUnavailable, capacity và khả năng tương thích được tính trước, nhóm có thể giới hạn phạm vi ảnh hưởng, phát hiện lỗi sớm và hoàn tất phát hành với trạng thái có thể kiểm chứng.
