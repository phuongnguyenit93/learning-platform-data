# Nhận diện độ trễ quan sát và tính nhất quán cuối cùng

Trong một cluster, thay đổi cấu hình không làm mọi thành phần nhìn thấy trạng thái mới cùng một thời điểm. Khi người vận hành tăng số replica, cập nhật image hoặc thay đổi cấu hình Service, yêu cầu được lưu qua API rồi được nhiều thành phần xử lý bất đồng bộ. Controller cần quan sát thay đổi, scheduler có thể phải chọn node, kubelet cần nhận Pod, runtime cần tải image và khởi chạy container, sau đó các phép kiểm tra mới xác nhận ứng dụng sẵn sàng. Trong khoảng thời gian đó, các màn hình và lệnh quan sát có thể hiển thị những trạng thái khác nhau.

Hai khái niệm giúp giải thích hiện tượng này là **độ trễ quan sát** (*observation latency*) và **tính nhất quán cuối cùng** (*eventual consistency*). Độ trễ quan sát cho biết mất bao lâu để một thay đổi xuất hiện trong góc nhìn của người hoặc hệ thống đang theo dõi. Tính nhất quán cuối cùng mô tả cách các bản sao hoặc góc nhìn được cập nhật bất đồng bộ có thể hội tụ về cùng một trạng thái khi hệ thống tiếp tục hoạt động và không còn thay đổi mới. Trong điều phối container, hiểu hai khái niệm này giúp phân biệt một thay đổi đang được xử lý với một workload thực sự bị mắc kẹt.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần hiểu cluster duy trì trạng thái mong muốn thông qua scheduling, discovery, lưu trữ và quản lý vòng đời workload. Những cơ chế này hoạt động qua nhiều thành phần và nhiều bước bất đồng bộ. Vì vậy, rollout, tự phục hồi, autoscaling và chẩn đoán sự cố đều cần quan sát cả trạng thái mong muốn, trạng thái thực tế lẫn độ mới của dữ liệu quan sát.

## 1. Phân biệt trạng thái mong muốn, trạng thái thực tế và trạng thái được quan sát

Ba khái niệm thường xuất hiện khi vận hành một hệ thống điều phối:

- **Trạng thái mong muốn (desired state):** kết quả mà người vận hành hoặc một thành phần tự động yêu cầu hệ thống duy trì, ví dụ Deployment cần ba replica chạy image web:2.1.
- **Trạng thái thực tế (actual state):** những gì đang xảy ra trong cluster và trên các node tại thời điểm hiện tại, ví dụ mới có hai Pod được lập lịch và một Pod đang khởi động.
- **Trạng thái được quan sát (observed state):** thông tin mà một thành phần hoặc công cụ đã đọc được từ API, cache, metrics hay log. Thông tin này có thể phản ánh một thời điểm trước đó và chưa chắc đã bao quát mọi thay đổi mới nhất.

Trạng thái được quan sát không phải lúc nào cũng đồng nghĩa với trạng thái thực tế tức thời. Một dashboard đang hiển thị dữ liệu từ lần scrape cách đây 30 giây; một controller đang xử lý hàng đợi; một client đang đọc cache của informer; hoặc một người vận hành vừa chạy lệnh kubectl get có thể đang nhìn các lát cắt thời gian khác nhau.

Ví dụ, Deployment yêu cầu ba replica. Sau khi áp dụng cấu hình, người vận hành thấy:

| Thành phần quan sát | Giá trị tại thời điểm đọc |
|---|---|
| Desired replicas trong spec | 3 |
| Replica đã được tạo | 3 |
| Pod đã được gán node | 2 |
| Pod Ready | 1 |
| Dashboard metrics | 1 replica sẵn sàng, dữ liệu scrape cách đây 20 giây |

Các con số này không nhất thiết mâu thuẫn. Chúng mô tả các giai đoạn khác nhau của quá trình hội tụ, và dashboard còn có độ trễ riêng. Cần xem thời điểm, nguồn dữ liệu và ý nghĩa của từng trường trước khi kết luận cluster bị lỗi.

## 2. Độ trễ quan sát là gì?

**Độ trễ quan sát** là khoảng thời gian từ lúc một thay đổi xảy ra hoặc được ghi nhận đến lúc thay đổi đó xuất hiện trong một góc nhìn quan sát cụ thể.

Có thể biểu diễn đơn giản:

\[
L_{obs} = t_{seen} - t_{change}
\]

Trong đó:

- \(t_{change}\) là thời điểm thay đổi được tạo ra hoặc ghi nhận tại nguồn có thẩm quyền.
- \(t_{seen}\) là thời điểm thành phần quan sát nhìn thấy thay đổi đó.
- \(L_{obs}\) là độ trễ quan sát của chính góc nhìn đó.

Đây không phải một con số duy nhất cho toàn cluster. API client, controller, dashboard, hệ thống metrics, log aggregator và DNS resolver có thể có độ trễ khác nhau. Cần nêu rõ đang đo từ nguồn nào đến nơi nào.

### Các dạng độ trễ thường gặp

**Độ trễ API và watch.** Sau khi một đối tượng được cập nhật, client đang theo dõi thay đổi có thể nhận sự kiện sau một khoảng thời gian. Kết nối watch có thể bị ngắt, client phải nối lại hoặc đồng bộ lại danh sách. Hệ thống có thể sử dụng cache trung gian để giảm tải API server, nhưng cache cũng cần thời gian để nhận và xử lý thay đổi.

**Độ trễ controller.** Controller quan sát thay đổi, đưa đối tượng vào hàng đợi, rồi chạy vòng lặp reconciliation. Nếu hàng đợi lớn, controller bị giới hạn tài nguyên hoặc phải retry do lỗi phụ thuộc, thay đổi có thể chờ trước khi được xử lý.

**Độ trễ scheduling và khởi chạy.** Pod mới có thể chờ scheduler tìm node phù hợp. Sau khi được gán node, kubelet cần chuẩn bị volume, tải image nếu chưa có, gọi runtime và khởi chạy container. Một Pod đã tồn tại trong API chưa có nghĩa tiến trình ứng dụng đã chạy.

**Độ trễ readiness.** Container có thể đã chạy nhưng ứng dụng chưa sẵn sàng nhận lưu lượng. Startup probe, readiness probe, thời gian khởi động ứng dụng và quá trình nạp dữ liệu có thể kéo dài thời điểm Pod chuyển sang Ready.

**Độ trễ discovery và lưu lượng.** EndpointSlice, proxy mạng, DNS cache hoặc thành phần cân bằng tải có thể cần thời gian để phản ánh thay đổi endpoint. Một Pod đã Ready ở góc nhìn này chưa chắc mọi client ở mọi nơi đều đã sử dụng endpoint mới.

**Độ trễ metrics và log.** Metrics thường được scrape theo chu kỳ; log có thể đi qua agent, buffer, mạng và bộ xử lý trước khi xuất hiện trên giao diện tìm kiếm. Một biểu đồ có thể chậm hơn trạng thái API mà nó mô tả.

### Độ trễ quan sát khác độ trễ hội tụ

Hai đại lượng này có liên quan nhưng trả lời hai câu hỏi khác nhau:

- **Độ trễ quan sát:** khi nào một bên nhìn thấy thay đổi?
- **Độ trễ hội tụ (convergence latency):** khi nào trạng thái thực tế đạt điều kiện mong muốn?

Ví dụ, dashboard có thể nhìn thấy Pod mới ngay sau khi API server ghi nhận đối tượng, nhưng Pod cần thêm 45 giây để tải image và vượt qua readiness probe. Khi đó độ trễ quan sát đối tượng Pod thấp, còn độ trễ hội tụ đến trạng thái sẵn sàng cao hơn.

Ngược lại, một Pod có thể đã sẵn sàng trên node nhưng dashboard chưa cập nhật do chu kỳ scrape. Trạng thái thực tế đã hội tụ trong khi góc nhìn dashboard vẫn còn cũ.

## 3. Tính nhất quán cuối cùng trong hệ thống điều phối

**Tính nhất quán cuối cùng** là mô hình trong đó các bản sao hoặc góc nhìn của dữ liệu được cập nhật bất đồng bộ. Nếu không có cập nhật mới và các thành phần tiếp tục trao đổi, xử lý thành công, các góc nhìn đó sẽ có cơ hội hội tụ về cùng một giá trị.

Điều này không đảm bảo mọi nơi đọc đều thấy giá trị mới ngay sau khi một lần ghi thành công. Trong một khoảng thời gian, client A có thể đã nhận bản cập nhật, client B vẫn đọc cache cũ, còn dashboard C chưa scrape lại metrics.

Tính nhất quán cuối cùng thường xuất hiện trong các hệ thống phân tán vì:

- Các thành phần nằm trên nhiều node và giao tiếp qua mạng.
- Thay đổi được phân phối qua watch, event, queue hoặc cơ chế đồng bộ định kỳ.
- Cache và bản sao dữ liệu được cập nhật theo các chu kỳ khác nhau.
- Thành phần có thể tạm thời mất kết nối, quá tải hoặc phải thử lại.
- Một số bước cần hoàn thành trước khi kết quả có thể được công bố cho thành phần tiếp theo.

### Tính nhất quán cuối cùng không có nghĩa là hệ thống luôn tự sửa được mọi lỗi

Điều kiện “cuối cùng” phụ thuộc vào giả định hệ thống tiếp tục hoạt động và các lỗi có thể được xử lý. Nếu controller liên tục crash, quyền truy cập bị từ chối, image không tồn tại, node thiếu tài nguyên hoặc cấu hình không thể thỏa mãn, trạng thái có thể không bao giờ hội tụ.

Vì vậy, eventual consistency không phải lời giải thích để bỏ qua mọi độ trễ. Người vận hành cần xác định:

1. Thành phần nào đang giữ trạng thái mong muốn?
2. Thành phần nào chịu trách nhiệm quan sát và thực thi thay đổi?
3. Thành phần đó đã nhận phiên bản thay đổi mới chưa?
4. Nó có tiến triển qua các bước tiếp theo không?
5. Có lỗi hoặc ràng buộc nào ngăn việc hội tụ không?

### Trong Kubernetes, điều gì được cập nhật bất đồng bộ?

Kubernetes lưu các đối tượng API làm nguồn mô tả trạng thái mong muốn và trạng thái do các thành phần báo cáo. Controller theo dõi các đối tượng liên quan rồi thực hiện reconciliation. Scheduler chọn node cho Pod chưa được gán. Kubelet trên node thực thi Pod thông qua container runtime và báo cáo trạng thái. Các thành phần khác cập nhật endpoint, metrics hoặc thông tin discovery theo cơ chế riêng.

Một luồng đơn giản:

~~~mermaid
flowchart TD
    A["Người vận hành cập nhật Deployment"] --> B["API server ghi nhận spec"]
    B --> C["Controller quan sát thay đổi"]
    C --> D["Tạo hoặc cập nhật ReplicaSet và Pod"]
    D --> E["Scheduler chọn node"]
    E --> F["Kubelet nhận Pod"]
    F --> G["Runtime tạo container"]
    G --> H["Ứng dụng khởi động và vượt readiness"]
    H --> I["Trạng thái Pod và endpoint được cập nhật"]
    I --> J["Metrics, dashboard và client quan sát cập nhật"]
~~~

Các mũi tên biểu diễn những bước có thể diễn ra bất đồng bộ. Một số bước có thể chạy song song hoặc lặp lại; sơ đồ không hàm ý một thời gian cố định cho mỗi bước.

## 4. Dấu hiệu nhận biết độ trễ quan sát trong Kubernetes

Kubernetes cung cấp nhiều trường trạng thái, điều kiện và sự kiện. Chúng giúp nhận biết thay đổi đang được xử lý đến đâu, nhưng mỗi trường có phạm vi ý nghĩa riêng.

### Generation và observedGeneration

Khi spec của một đối tượng được thay đổi, Kubernetes cập nhật metadata.generation. Với các loại tài nguyên có controller báo cáo status.observedGeneration, trường này cho biết controller đã quan sát hoặc xử lý đến generation nào theo cách triển khai của controller đó.

Ví dụ:

- metadata.generation = 8
- status.observedGeneration = 7

Có thể hiểu controller chưa báo cáo đã xử lý generation mới nhất. Đây là dấu hiệu đáng kiểm tra, đặc biệt nếu chênh lệch kéo dài. Tuy nhiên, không phải mọi loại tài nguyên đều có observedGeneration, và ngữ nghĩa chi tiết phụ thuộc controller. Cần xem thêm conditions, events và trạng thái workload.

Đối với Deployment, status.observedGeneration, updatedReplicas, readyReplicas và availableReplicas giúp theo dõi quá trình rollout. Các trường này không thay thế việc kiểm tra Pod và ReplicaSet cụ thể.

Ví dụ kiểm tra generation và replica:

~~~bash
kubectl get deployment web -o jsonpath='{.metadata.generation}{" / "}{.status.observedGeneration}{"\n"}'
kubectl get deployment web
kubectl get pods -l app=web -o wide
~~~

Nếu generation đã tăng nhưng observedGeneration chưa theo kịp, controller có thể đang chậm hoặc chưa xử lý được thay đổi. Nếu observedGeneration đã bằng generation nhưng số replica sẵn sàng chưa đạt, hãy chuyển sang kiểm tra scheduling, khởi chạy, readiness và tài nguyên.

### Conditions và thời điểm chuyển trạng thái

Nhiều đối tượng Kubernetes báo cáo status.conditions. Một condition thường có:

- type: loại điều kiện, ví dụ Available, Progressing, Ready hoặc PodScheduled.
- status: True, False hoặc Unknown.
- reason và message: lý do và mô tả ngắn.
- lastTransitionTime: thời điểm condition chuyển sang trạng thái hiện tại, nếu loại tài nguyên cung cấp trường này.
- observedGeneration: generation mà condition phản ánh, nếu được cung cấp.

Không nên chỉ nhìn status=True mà bỏ qua observedGeneration, thời điểm chuyển trạng thái hoặc các condition khác. Một condition có thể vẫn là True từ lần cấu hình trước trong khi spec mới chưa được xử lý. Hãy đọc condition cùng generation và trạng thái của workload.

### Events

Events cung cấp dấu vết về các hoạt động như Pod chưa được schedule, không kéo được image, mount volume thất bại hoặc probe không thành công. Chúng hữu ích để tìm bước đang chậm hoặc bị chặn.

Events thường có thời hạn lưu giữ và có thể được gộp hoặc giới hạn tần suất. Vì vậy, không thấy event không chứng minh rằng không có sự cố. Khi cần điều tra, hãy kết hợp Events với trạng thái hiện tại, log và metrics.

~~~bash
kubectl describe deployment web
kubectl describe pod <pod-name>
kubectl get events --sort-by=.metadata.creationTimestamp
~~~

### Pod phase, Ready và Available không đồng nghĩa

Pod phase như Pending, Running, Succeeded hoặc Failed là trạng thái tổng quát. Pod ở phase Running vẫn có thể có container chưa Ready hoặc ứng dụng chưa phục vụ được yêu cầu.

Hãy phân biệt:

- **Container running:** tiến trình container đang chạy.
- **Pod Ready:** các điều kiện readiness của Pod đã đạt theo cấu hình.
- **Deployment available:** replica đáp ứng điều kiện khả dụng của Deployment, bao gồm các quy tắc về thời gian sẵn sàng tối thiểu nếu có.
- **Ứng dụng thực sự phục vụ được:** cần được xác nhận bằng kiểm tra từ đường đi của client hoặc health check phù hợp.

Một dashboard chỉ đếm Pod phase Running có thể báo hệ thống khỏe trong khi không có endpoint nào nhận lưu lượng thành công.

## 5. Ví dụ: rollout có độ trễ nhưng vẫn đang tiến triển

Giả sử Deployment web đang chạy ba replica của image web:1.3. Người vận hành cập nhật lên web:1.4.

| Thời điểm | Quan sát | Diễn giải |
|---|---|---|
| T0 | API ghi nhận spec mới; generation tăng | Yêu cầu rollout đã được lưu |
| T1 | Deployment controller nhận thay đổi và tạo ReplicaSet mới | Controller đã bắt đầu xử lý |
| T2 | Pod mới xuất hiện nhưng một Pod ở trạng thái Pending | Đang chờ scheduling hoặc điều kiện tài nguyên |
| T3 | Pod được gán node; image đang được tải | Scheduler đã chọn node, kubelet/runtime đang thực thi |
| T4 | Container chạy nhưng readiness probe chưa đạt | Ứng dụng chưa sẵn sàng nhận traffic |
| T5 | Pod Ready; EndpointSlice phản ánh endpoint phù hợp | Một phần trạng thái phục vụ đã cập nhật |
| T6 | Đủ replica mới khả dụng; replica cũ được thu hẹp theo chiến lược rollout | Deployment tiến gần hoặc đạt trạng thái mong muốn |

Từ T0 đến T6, các góc nhìn khác nhau có thể hiển thị các con số khác nhau. Nếu ở T2 Pod đang Pending vì thiếu CPU, đó là một ràng buộc scheduling thực tế. Nếu ở T4 probe thất bại liên tục, đây không còn là độ trễ quan sát đơn thuần mà có thể là lỗi cấu hình hoặc ứng dụng.

Một lần đọc ở T2 không đủ để kết luận rollout thất bại. Hãy quan sát xu hướng: Pod có được gán node không, image pull có hoàn tất không, restart count có tăng không, readiness có tiến triển không và conditions có thay đổi không.

## 6. Độ trễ trong Service discovery và metrics

### EndpointSlice và Service

Service thường chọn Pod thông qua selector. Kubernetes duy trì EndpointSlice để biểu diễn các endpoint phù hợp. Khi Pod trở nên Ready hoặc không còn phù hợp, các đối tượng endpoint liên quan được cập nhật. Các thành phần mạng trên node và client sau đó cần phản ánh thay đổi này.

Điều đó tạo ra nhiều điểm quan sát:

1. Pod condition đã chuyển sang Ready.
2. EndpointSlice đã thêm địa chỉ Pod.
3. Proxy hoặc data plane trên node đã nhận cấu hình mới.
4. Client đã phân giải tên và gửi lưu lượng đến endpoint có thể phục vụ.

Các bước này không nhất thiết hoàn thành đồng thời. Khi Pod Ready nhưng request vẫn thất bại, cần kiểm tra EndpointSlice, cấu hình Service, NetworkPolicy, CNI/data plane, DNS và ứng dụng.

~~~bash
kubectl get service web
kubectl get endpointslices -l kubernetes.io/service-name=web -o wide
kubectl get pods -l app=web -o wide
~~~

DNS cũng có cache và TTL. Việc một tên Service phân giải thành công ở một Pod không đảm bảo mọi resolver hoặc client đã xóa cache cũ. Khi điều tra, hãy phân biệt lỗi phân giải tên, lỗi kết nối endpoint và lỗi xử lý request của ứng dụng.

### Metrics có chu kỳ cập nhật riêng

Giả sử Prometheus scrape metrics mỗi 30 giây và dashboard truy vấn một cửa sổ thời gian tổng hợp. Một thay đổi vừa xảy ra có thể chưa xuất hiện trong điểm dữ liệu tiếp theo. Nếu dashboard còn có bước downsampling hoặc cache, độ trễ nhìn thấy có thể lớn hơn chu kỳ scrape.

Khi đọc biểu đồ, cần xem:

- Thời điểm mẫu dữ liệu mới nhất.
- Chu kỳ scrape và thời gian đánh giá rule.
- Khoảng thời gian truy vấn hoặc cửa sổ tổng hợp.
- Trạng thái target scrape và lỗi thu thập.
- Độ trễ ingest của hệ thống metrics.

Một biểu đồ phẳng có thể là do ứng dụng không thay đổi, nhưng cũng có thể do scrape bị lỗi hoặc dữ liệu chưa đến. Đừng dùng một biểu đồ duy nhất làm bằng chứng cho trạng thái cluster.

## 7. Cách chẩn đoán: tìm bước nào chưa hội tụ

Khi thấy trạng thái trong dashboard, API và workload không khớp nhau, hãy lần theo chuỗi xử lý. Mục tiêu là tìm điểm đầu tiên mà tiến trình không còn tiến triển.

### Bước 1: Xác nhận yêu cầu mới đã được ghi nhận

Đọc spec, generation và thời điểm cập nhật. Xác định đối tượng đã nhận đúng image, replica, selector, resource request hoặc cấu hình mong muốn chưa.

~~~bash
kubectl get deployment web -o yaml
kubectl get deployment web -o wide
~~~

Nếu spec chưa đúng, hãy kiểm tra manifest, context và namespace mà lệnh đã áp dụng.

### Bước 2: Kiểm tra controller đã quan sát thay đổi chưa

So sánh generation với observedGeneration nếu loại tài nguyên cung cấp trường này. Đọc conditions và events. Nếu controller chưa tiến triển, kiểm tra log của controller, lỗi API, quyền RBAC, hàng đợi hoặc các phụ thuộc mà controller cần.

~~~bash
kubectl describe deployment web
kubectl get replicasets -l app=web
~~~

### Bước 3: Kiểm tra scheduling và node

Nếu Pod Pending, đọc lý do trong Events. Các nguyên nhân thường gặp gồm thiếu CPU/memory, node không phù hợp với affinity, taint chưa được tolerate, PVC chưa bind hoặc giới hạn topology.

~~~bash
kubectl get pods -l app=web -o wide
kubectl describe pod <pod-name>
kubectl get nodes
~~~

### Bước 4: Kiểm tra container và readiness

Nếu Pod đã được gán node, kiểm tra trạng thái container, image pull, exit code, restart count, startup/readiness/liveness probe và log ứng dụng. Running không đủ để xác nhận ứng dụng đã sẵn sàng.

~~~bash
kubectl get pod <pod-name> -o yaml
kubectl logs <pod-name> --all-containers=true
kubectl logs <pod-name> --all-containers=true --previous
~~~

Lệnh --previous hữu ích khi container đã restart và cần xem log của lần chạy trước.

### Bước 5: Kiểm tra discovery và đường đi của request

Nếu Pod Ready nhưng client chưa truy cập được, kiểm tra Service selector, EndpointSlice, DNS, NetworkPolicy, CNI, proxy và cấu hình ứng dụng. Thử request từ cùng namespace và từ vị trí client thực tế để xác định phạm vi lỗi.

### Bước 6: Đánh giá độ mới của công cụ quan sát

So sánh timestamp của metrics, log, event và trạng thái API. Xác nhận dashboard đang truy vấn đúng cluster, namespace, label và khoảng thời gian. Nếu API đã hội tụ nhưng dashboard chưa cập nhật, hãy điều tra pipeline telemetry thay vì thay đổi workload.

## 8. Phân biệt độ trễ bình thường với trạng thái bị mắc kẹt

Không có một ngưỡng thời gian đúng cho mọi workload. Tải image lớn, ứng dụng cần warm-up, volume từ hệ thống lưu trữ từ xa hoặc cluster đang autoscale có thể cần thời gian khác nhau. Hãy so sánh với baseline của chính dịch vụ, timeout của quy trình và SLO đã định nghĩa.

| Dấu hiệu | Có thể là độ trễ bình thường | Có thể là trạng thái bị mắc kẹt |
|---|---|---|
| Generation mới chưa được quan sát | Controller vừa nhận thay đổi và chênh lệch chỉ tồn tại ngắn | Chênh lệch kéo dài, controller có lỗi hoặc không xử lý hàng đợi |
| Pod Pending | Scheduler đang chờ node hoặc tài nguyên có thể sớm được giải phóng | Events lặp lại cho biết không có node nào thỏa mãn yêu cầu |
| Image đang được tải | Image lớn hoặc node chưa có cache | Sai tên/tag, thiếu quyền registry hoặc kết nối lỗi lặp lại |
| Container Running nhưng chưa Ready | Ứng dụng đang khởi tạo trong thời gian dự kiến | Probe thất bại, ứng dụng crash hoặc phụ thuộc không khả dụng |
| Endpoint chưa xuất hiện | Pod chưa Ready hoặc EndpointSlice đang cập nhật | Selector sai, Pod không Ready hoặc controller discovery gặp lỗi |
| Dashboard chưa đổi | Chưa đến chu kỳ scrape hoặc ingest | Target scrape down, pipeline telemetry lỗi hoặc query sai |

Hãy xem xét **tiến triển theo thời gian**, không chỉ một ảnh chụp trạng thái. Một hệ thống đang chậm nhưng liên tục chuyển qua các bước có thể vẫn đang hội tụ. Một hệ thống đứng yên với cùng reason, cùng lỗi và không có tiến triển qua nhiều chu kỳ cần được điều tra.

## 9. Thiết kế để chịu được độ trễ và cập nhật bất đồng bộ

Ứng dụng và công cụ tự động hóa cần giả định rằng thay đổi không xuất hiện ngay lập tức ở mọi nơi.

**Chờ theo điều kiện thay vì ngủ cố định.** Khi pipeline cần chờ Deployment sẵn sàng, hãy theo dõi condition hoặc dùng lệnh chờ có timeout. Một khoảng sleep 60 không đảm bảo workload đã Ready; trong cluster nhanh, nó lãng phí thời gian, còn cluster chậm, nó vẫn có thể kết thúc quá sớm.

~~~bash
kubectl rollout status deployment/web --timeout=5m
kubectl wait --for=condition=Ready pod -l app=web --timeout=5m
~~~

Các lệnh chờ cần chọn đúng điều kiện. Chờ một Pod Ready không tương đương chờ toàn bộ Deployment đạt số replica khả dụng; với rollout, kubectl rollout status thường thể hiện mục tiêu phù hợp hơn.

**Đặt timeout và retry có giới hạn.** Retry giúp vượt qua lỗi tạm thời, nhưng retry vô hạn có thể che giấu lỗi cấu hình và làm tăng tải. Dùng exponential backoff và jitter để giảm việc nhiều client cùng retry một lúc. Sau khi vượt ngưỡng, cần báo lỗi rõ ràng và giữ thông tin chẩn đoán.

**Thiết kế thao tác idempotent.** Một client có thể gửi lại yêu cầu vì không nhận được phản hồi dù lần ghi trước đã thành công. Dùng apply/declarative reconciliation, khóa idempotency hoặc kiểm tra trạng thái trước khi thực hiện side effect để tránh tạo bản ghi hay tài nguyên trùng lặp.

**Xử lý event trùng và đến sai thứ tự.** Hệ thống dựa trên event nên không giả định mỗi event chỉ đến một lần hoặc luôn theo thứ tự. Có thể dùng định danh sự kiện, version/generation, deduplication và đọc lại trạng thái hiện tại từ nguồn có thẩm quyền trước khi ra quyết định.

**Không dùng timestamp hoặc resourceVersion như một thứ tự toàn cục.** metadata.resourceVersion là token do API server quản lý để hỗ trợ truy vấn và watch. Client nên coi giá trị này là opaque, không tự diễn giải nó như số thứ tự thời gian phổ quát giữa các loại tài nguyên hoặc cluster. Dùng generation, condition và ngữ nghĩa của tài nguyên phù hợp để xác định controller đã xử lý cấu hình nào.

**Đặt readiness theo khả năng phục vụ thực tế.** Readiness probe nên phản ánh ứng dụng có thể nhận request hay chưa. Liveness probe nên phát hiện tiến trình cần khởi động lại; không nên dùng liveness để kiểm tra mọi phụ thuộc bên ngoài vì sự cố phụ thuộc có thể khiến nhiều Pod restart đồng loạt. Startup probe phù hợp với ứng dụng khởi động lâu.

**Đo độ trễ bằng các mốc có ý nghĩa.** Ghi nhận thời điểm yêu cầu được chấp nhận, controller bắt đầu xử lý, Pod được schedule, container bắt đầu, readiness đạt và endpoint được công bố. Những mốc này giúp tách độ trễ API, scheduling, khởi động ứng dụng và telemetry.

## 10. Những nhầm lẫn thường gặp

**“API trả về thành công nghĩa là workload đã chạy.”** API thành công cho biết yêu cầu đã được chấp nhận hoặc ghi nhận theo thao tác đó. Các controller, scheduler, kubelet và runtime vẫn cần xử lý tiếp. Hãy kiểm tra trạng thái workload và condition mục tiêu.

**“Dashboard chưa đổi nghĩa là Kubernetes chưa nhận cấu hình.”** Dashboard có thể đang dùng dữ liệu scrape cũ hoặc cache. Hãy so sánh với API trực tiếp và timestamp của pipeline metrics.

**“Pod Running nghĩa là ứng dụng đã phục vụ.”** Pod phase Running không thay thế condition Ready, EndpointSlice hay kiểm tra request thực tế.

**“Eventual consistency nghĩa là cứ chờ đủ lâu mọi lỗi sẽ tự hết.”** Một lỗi cấu hình, quyền, tài nguyên hoặc phụ thuộc có thể ngăn hội tụ vô thời hạn. Cần tìm lý do và xác nhận có tiến triển.

**“Tăng timeout luôn giải quyết được rollout chậm.”** Timeout lớn hơn chỉ kéo dài thời gian chờ. Nếu nguyên nhân là image sai, selector sai, thiếu tài nguyên hoặc probe cấu hình sai, cần sửa nguyên nhân đó.

**“Hai lần đọc khác nhau chứng minh dữ liệu bị hỏng.”** Hai lần đọc ở các thời điểm hoặc nguồn khác nhau có thể phản ánh độ trễ cập nhật. Trước khi kết luận có lỗi dữ liệu, hãy xác định nguồn có thẩm quyền, phiên bản và thời điểm của mỗi lần đọc.

## 11. Tình huống thực hành

Một Deployment checkout được cập nhật từ image checkout:5.2 lên checkout:5.3. Sau khi pipeline triển khai báo thành công, dashboard vẫn hiển thị hai Pod cũ và một Pod mới. Người dùng báo một số request vẫn vào phiên bản cũ.

Hãy điều tra theo trình tự:

1. Đọc Deployment để xác nhận image mới, generation và observedGeneration.
2. Kiểm tra ReplicaSet cũ và mới, số replica, điều kiện rollout và Events.
3. Kiểm tra từng Pod: node, image thực tế, trạng thái container, restart count và readiness.
4. Kiểm tra EndpointSlice để xác nhận endpoint đang được công bố.
5. Xác định dashboard đang dùng metrics hoặc label nào, thời điểm scrape cuối và liệu nó có tổng hợp cả Pod cũ lẫn mới hay không.
6. Gửi request qua Service và kiểm tra phiên bản trả về từ nhiều lần gọi.

Một kết quả có thể là rollout đang diễn ra theo chiến lược rolling update, nên Pod cũ vẫn phục vụ trong thời gian chuyển tiếp. Một kết quả khác là Pod mới chưa Ready nên endpoint mới chưa được công bố. Cũng có thể cluster đã hoàn tất rollout nhưng dashboard còn dữ liệu cũ. Mỗi trường hợp cần bằng chứng từ trạng thái tương ứng.

Khi ghi nhận sự cố, nên lưu lại thời điểm cập nhật, generation, condition, Pod/ReplicaSet liên quan, Events, timestamp metrics và kết quả request. Chuỗi mốc này giúp đội vận hành phân biệt thời gian chờ bình thường với thời gian bị chặn.

## 12. Tự kiểm tra

1. Người vận hành cập nhật Deployment thành ba replica nhưng dashboard vẫn hiển thị hai. Những nguồn dữ liệu nào cần kiểm tra trước khi kết luận controller bị lỗi?
2. metadata.generation lớn hơn status.observedGeneration có thể gợi ý điều gì? Vì sao cần đọc thêm conditions và Events?
3. Một Pod ở phase Running nhưng readiness probe thất bại. Có thể kết luận Service đã chuyển traffic đến Pod đó chưa? Giải thích.
4. Pod đã Ready nhưng client vẫn gọi đến endpoint cũ. Những lớp nào trong quá trình Service discovery và mạng cần được kiểm tra?
5. Vì sao pipeline triển khai nên chờ condition mục tiêu với timeout thay vì dùng một khoảng sleep cố định?
6. Một event bị gửi lại sau khi client timeout. Ứng dụng nên thiết kế thế nào để xử lý an toàn việc retry hoặc event trùng?

Khi hiểu độ trễ quan sát và tính nhất quán cuối cùng, người học có thể đọc trạng thái cluster theo đúng ngữ cảnh thời gian, xác định thành phần nào chưa xử lý thay đổi và tìm điểm đầu tiên khiến workload ngừng tiến triển. Đây là kỹ năng quan trọng khi vận hành rollout, tự phục hồi, service discovery, autoscaling và hệ thống quan sát trên Kubernetes.
