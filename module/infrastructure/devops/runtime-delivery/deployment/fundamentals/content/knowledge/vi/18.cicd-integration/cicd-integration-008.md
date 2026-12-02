# Theo dõi quá trình trên nền tảng đích sau khi lệnh gửi thành công

Một lệnh triển khai có thể kết thúc với mã thoát 0 nhưng ứng dụng vẫn chưa chạy được trên nền tảng đích. Ví dụ, lệnh gửi manifest đến Kubernetes thành công vì API server đã chấp nhận yêu cầu, nhưng Pod mới chưa được schedule, image chưa tải xong hoặc readiness probe vẫn thất bại. Với dịch vụ triển khai qua cloud API, request có thể trả về operation ID trong khi nền tảng còn đang tạo tài nguyên. Nếu pipeline xem việc gửi lệnh thành công là hoàn tất, nó có thể chuyển traffic hoặc báo phát hành thành công quá sớm.

CI/CD cần theo dõi trạng thái sau khi gửi lệnh cho đến khi nền tảng đích đạt trạng thái mong muốn và các kiểm tra sau triển khai xác nhận ứng dụng hoạt động đúng. Điều này đòi hỏi phân biệt **lệnh đã được tiếp nhận**, **nền tảng đang hội tụ về cấu hình mong muốn**, **rollout đã hoàn tất** và **dịch vụ đã được xác minh**.

## 1. Phân biệt submit thành công và triển khai hoàn tất

Một bước triển khai thường có nhiều mốc kết quả:

| Mốc | Ý nghĩa | Bằng chứng thường gặp |
|---|---|---|
| Command completed | Tiến trình gọi công cụ đã kết thúc | Exit code và output |
| Request accepted | Control plane đã nhận yêu cầu | HTTP 2xx/202, resource ID hoặc operation ID |
| Desired state recorded | Nền tảng đã lưu trạng thái mong muốn | Manifest/resource được đọc lại |
| Reconciliation started | Controller hoặc deployment engine đang thực hiện thay đổi | Event, operation state hoặc condition |
| Rollout completed | Các instance mục tiêu đã cập nhật theo policy | Revision, replica status, deployment condition |
| Runtime verified | Ứng dụng hoạt động theo yêu cầu | Health check, smoke test và business verification |

Các mốc này có thể diễn ra cách nhau vài giây hoặc vài phút. Một số API đồng bộ chỉ trả về sau khi thao tác hoàn tất; nhiều API khác chỉ xác nhận request đã được tiếp nhận. Pipeline phải biết chính xác hợp đồng của công cụ và nền tảng đang dùng.

Ví dụ, lệnh apply tài nguyên Kubernetes thành công cho biết API server đã xử lý yêu cầu lưu desired state. Nó không tự chứng minh controller đã tạo Pod, container đã chạy hoặc Service đã chuyển traffic đến phiên bản mới. Tương tự, lệnh tạo VM có thể trả resource ID trước khi VM hoàn tất provisioning và health check.

## 2. Desired state và observed state

Nền tảng điều phối thường duy trì hai góc nhìn:

- **Desired state:** trạng thái mà người dùng hoặc pipeline yêu cầu, chẳng hạn image digest, số replica, cấu hình, network và policy.
- **Observed state:** trạng thái nền tảng hiện đang quan sát, chẳng hạn số Pod đã tạo, container đang chạy, replica Ready hoặc operation đang chờ tài nguyên.

Controller liên tục so sánh hai trạng thái và thực hiện hành động để đưa observed state về gần desired state. Quá trình này thường được gọi là reconciliation.

Ví dụ, pipeline yêu cầu một Deployment có 6 replica dùng image mới. API server lưu cấu hình mong muốn. Deployment controller tạo ReplicaSet mới; scheduler tìm node; kubelet tải image và khởi chạy container; readiness probe kiểm tra ứng dụng; Service cập nhật endpoint phù hợp. Mỗi bước có thể chậm hoặc thất bại độc lập.

~~~mermaid
flowchart TD
    A["CI/CD gửi desired state"] --> B["Control plane tiếp nhận"]
    B --> C["Controller quan sát sai lệch"]
    C --> D["Tạo hoặc cập nhật workload"]
    D --> E["Scheduler và runtime thực thi"]
    E --> F["Health/readiness kiểm tra"]
    F --> G{"Observed state đạt yêu cầu?"}
    G -- "Chưa" --> C
    G -- "Đạt" --> H["Rollout completed"]
    H --> I["Smoke test và business verification"]
    I --> J{"Outcome đạt?"}
    J -- "Không" --> K["Dừng promotion và phục hồi"]
    J -- "Có" --> L["Cho phép release tiếp theo"]
~~~

Không phải mọi sai lệch observed state đều là lỗi. Trong thời gian rollout, số replica mới có thể tăng dần và replica cũ giảm dần. Pipeline cần hiểu các trạng thái trung gian hợp lệ và điều kiện kết thúc thay vì chỉ kiểm tra một trường như số Pod đang Running.

## 3. Xác định đúng tài nguyên và lần triển khai cần theo dõi

Trước khi chờ trạng thái, pipeline cần xác định chính xác đối tượng vừa thay đổi. Chỉ theo dõi tên service hoặc deployment có thể không đủ nếu nhiều release cùng tác động đến một tài nguyên.

Thông tin nên gắn với mỗi lần triển khai:

- Service, namespace, project hoặc subscription.
- Môi trường và cluster/region đích.
- Tên resource và loại resource.
- Release ID hoặc pipeline run ID.
- Artifact version và digest.
- Config revision hoặc manifest revision.
- Resource generation, rollout revision hoặc operation ID nếu nền tảng cung cấp.
- Thời điểm submit và danh tính thực hiện.

Một release record có thể lưu các định danh này để truy vấn trạng thái sau khi runner bị restart. Không dựa vào tag có thể thay đổi hoặc tên hiển thị không duy nhất.

Nếu hai pipeline cùng triển khai một service, pipeline cũ có thể vô tình theo dõi trạng thái do pipeline mới tạo ra. Cần xác định chính sách concurrency: serialize release, từ chối release cũ, hoặc cho phép supersede nhưng đánh dấu rõ lần triển khai nào còn hiệu lực.

## 4. Theo dõi revision và generation thay vì chỉ nhìn trạng thái tổng quát

Nhiều nền tảng có revision, generation hoặc version để biểu thị cấu hình mong muốn đã thay đổi. Khi pipeline gửi một bản cập nhật, nên ghi lại định danh tương ứng nếu API cung cấp.

Với Kubernetes Deployment, metadata generation tăng khi spec thay đổi. Controller cập nhật observedGeneration khi đã quan sát generation mới. Rollout có thể tạo revision mới cho ReplicaSet. Các thông tin này giúp phân biệt trạng thái của cấu hình vừa gửi với trạng thái còn sót lại từ lần triển khai trước.

Ví dụ, khi kiểm tra Deployment, có thể xem:

- Metadata generation và status observedGeneration.
- Desired replicas.
- Updated replicas.
- Available replicas.
- Unavailable replicas.
- Conditions như Available và Progressing.
- ReplicaSet revision và image đang chạy.

Nếu observedGeneration còn thấp hơn generation mới nhất, controller chưa quan sát hoặc chưa xử lý đầy đủ spec hiện tại. Pipeline không nên kết luận rollout hoàn tất chỉ vì một condition cũ vẫn đang là True.

Không phải mọi nền tảng đều dùng các trường giống nhau. Với cloud deployment service, có thể cần theo dõi operation ID, resource version, deployment ID hoặc trạng thái provisioning. Hãy dùng định danh và state model được API chính thức cung cấp.

## 5. Các trạng thái trung gian thường gặp

Một tác vụ trên nền tảng đích có thể đi qua nhiều trạng thái. Tên trạng thái tùy nền tảng, nhưng có thể nhóm theo ý nghĩa:

| Nhóm trạng thái | Ý nghĩa | Hành động CI/CD |
|---|---|---|
| Accepted/Queued | Request đã được nhận và chờ xử lý | Lưu ID, bắt đầu theo dõi |
| Pending/Scheduled | Đang chờ tài nguyên hoặc vị trí chạy | Tiếp tục chờ trong deadline |
| Provisioning/Updating | Nền tảng đang tạo hoặc cập nhật resource | Theo dõi progress và event |
| Starting | Process/container đang khởi động | Chờ startup/readiness |
| Degraded/Unhealthy | Một phần hoặc toàn bộ thành phần không khỏe | Thu thập lý do, giữ hoặc dừng rollout |
| Ready/Available | Thành phần đáp ứng điều kiện sẵn sàng | Kiểm tra đủ replica và revision |
| Succeeded/Completed | Operation kết thúc thành công theo định nghĩa nền tảng | Chạy outcome verification |
| Failed | Operation thất bại | Chặn bước sau và xử lý lỗi |
| Cancelled | Operation đã được hủy theo xác nhận của nền tảng | Không xem là thành công |
| Unknown | Không xác minh được trạng thái | Reconcile trước khi retry hoặc promotion |

Trạng thái Running hoặc Ready có thể chỉ áp dụng cho một instance, không phải toàn bộ rollout. Cần xác định điều kiện cấp resource, cấp deployment và cấp ứng dụng.

Một deployment có thể ở trạng thái Progressing trong khi một số replica mới đã Ready. Điều đó không có nghĩa rollout hoàn tất. Ngược lại, một operation có thể đã Completed nhưng smoke test vẫn phát hiện lỗi nghiệp vụ. Pipeline phải kết hợp trạng thái nền tảng với kiểm tra ứng dụng.

## 6. Polling trạng thái sau khi gửi lệnh

Polling là cách đơn giản để pipeline kiểm tra trạng thái định kỳ. Quy trình khái quát:

~~~text
submit deployment request
capture resource ID / operation ID / revision
persist release tracking metadata

until overall deadline:
    query target platform
    verify this is the expected revision
    inspect operation and rollout conditions

    if terminal success:
        verify runtime outcome
        stop

    if terminal failure:
        collect diagnostics
        fail the gate

    if still progressing:
        wait using bounded interval and backoff

    if state is unknown:
        reconcile before retrying or resubmitting
~~~

Polling cần được thiết kế để không gây tải không cần thiết lên control plane. Với nhiều release đồng thời, chu kỳ polling quá ngắn có thể tạo lượng request lớn.

Các nguyên tắc:

- Dùng interval có giới hạn và có thể tăng dần.
- Thêm jitter để nhiều pipeline không truy vấn đồng thời.
- Tôn trọng Retry-After hoặc rate limit nếu API cung cấp.
- Dùng deadline tổng thể cho toàn bộ quá trình, không reset deadline sau mỗi lần poll.
- Chỉ truy vấn các resource hoặc operation liên quan đến release hiện tại.
- Lưu trạng thái cuối và bằng chứng cần thiết.
- Khi API trả lỗi tạm thời, phân biệt lỗi truy vấn với trạng thái thất bại của deployment.

Không biến lỗi đọc trạng thái thành kết luận rằng deployment đã thất bại hoặc thành công. Nếu API tạm thời không truy cập được, pipeline có thể giữ trạng thái unknown và thử truy vấn lại trong budget cho phép.

## 7. Watch, event và callback

Một số nền tảng hỗ trợ watch hoặc stream sự kiện để client nhận thay đổi mà không phải polling liên tục. Một số hệ thống gửi callback hoặc webhook khi operation chuyển trạng thái.

Các cách theo dõi có đặc điểm khác nhau:

| Cơ chế | Ưu điểm | Giới hạn |
|---|---|---|
| Polling | Dễ triển khai, có thể truy vấn lại trạng thái hiện tại | Tạo request định kỳ, có độ trễ phát hiện |
| Watch/stream | Nhận cập nhật gần thời gian thực | Kết nối có thể bị ngắt, cần resume hoặc list lại |
| Event/webhook | Tách rời pipeline khỏi hệ thống thực thi | Có thể trùng, trễ, sai thứ tự hoặc mất callback |
| Platform CLI wait | Thuận tiện, che giấu chi tiết truy vấn | Cần hiểu timeout, revision và semantics của CLI |

Event là tín hiệu về một thay đổi, không nhất thiết là nguồn trạng thái cuối cùng. Khi nhận event, pipeline nên xác minh resource hiện tại qua API hoặc cơ chế authoritative read. Event có thể được gửi lặp, đến sai thứ tự hoặc mô tả một revision đã bị supersede.

Với watch/stream, cần có cơ chế reconnect. Sau khi kết nối bị mất, client phải lấy trạng thái hiện tại rồi tiếp tục theo dõi từ một revision hợp lệ. Không giả định stream đã nhận mọi event trong thời gian offline.

Webhook cần xác thực nguồn gửi và chống replay theo cơ chế nền tảng. Receiver phải xử lý idempotent bằng event ID hoặc operation ID. Không cho một callback cũ chuyển trạng thái release từ Succeeded trở lại Running.

## 8. Dùng lệnh chờ của nền tảng một cách đúng đắn

CLI thường cung cấp lệnh wait hoặc rollout status để đơn giản hóa việc theo dõi. Ví dụ với Kubernetes:

~~~bash
kubectl apply -f deployment.yaml
kubectl rollout status deployment/orders-api --timeout=5m
~~~

Lệnh apply thành công xác nhận API server đã chấp nhận thay đổi. Lệnh rollout status tiếp tục chờ Deployment đạt điều kiện rollout hoàn tất trong giới hạn thời gian.

Nếu cần theo dõi một revision cụ thể, có thể dùng revision được ghi nhận từ Deployment và chỉ rõ khi gọi lệnh status. Điều này tránh pipeline cũ vô tình chờ một revision mới hơn do pipeline khác tạo ra. Cần kiểm tra phiên bản kubectl và semantics của lệnh trong môi trường sử dụng.

Có thể đọc trạng thái Deployment để kiểm tra thêm:

~~~bash
kubectl get deployment orders-api -o wide
kubectl describe deployment orders-api
kubectl get pods -l app=orders-api
~~~

Các lệnh trên giúp xem desired/available replicas, conditions, event và Pod liên quan. Trong pipeline, nên dùng output có cấu trúc như JSON hoặc trường status thay vì parse bảng hiển thị phụ thuộc định dạng terminal.

Lệnh wait chỉ xác nhận điều kiện mà nó được thiết kế để chờ. Nó không tự chạy smoke test, xác minh nghiệp vụ, kiểm tra dữ liệu hoặc xác nhận người dùng thực sự đi qua ingress thành công.

## 9. Điều kiện xác định rollout hoàn tất

Một rollout nên có điều kiện kết thúc được định nghĩa trước. Với workload nhiều replica, có thể cần xác nhận:

- Nền tảng đã quan sát đúng generation hoặc revision được yêu cầu.
- Số replica cập nhật đạt desired replicas.
- Số replica available/ready đạt mức policy yêu cầu.
- Không còn replica lỗi hoặc rollout bị chặn ngoài dự kiến.
- Image digest hoặc package version đang chạy đúng candidate.
- Các instance cũ đã được rút theo chính sách rollout.
- Service endpoint hoặc backend pool trỏ đến instance hợp lệ.
- Deployment condition không báo lỗi tiến độ.
- Các health check cần thiết đã đạt.

Không phải mọi ứng dụng đều cần mọi replica cũ biến mất trước khi xem rollout hoàn tất; điều đó tùy chính sách và nền tảng. Tuy nhiên, pipeline cần biết có instance cũ còn phục vụ hay không, nhất là khi version overlap có thể ảnh hưởng đến API, schema hoặc dữ liệu.

Với Kubernetes Deployment, có thể xem updatedReplicas và availableReplicas cùng observedGeneration và conditions. Một trạng thái Available đơn lẻ có thể vẫn đúng vì replica cũ đang phục vụ trong khi rollout mới chưa xong. Vì vậy cần xác minh đủ các trường liên quan.

## 10. Theo dõi lỗi và tiến độ bị đình trệ

Khi rollout không tiến triển, pipeline cần thu thập nguyên nhân thay vì chỉ chờ hết timeout. Các nguyên nhân thường gặp:

- Image pull thất bại do tag sai, registry không truy cập được hoặc credential lỗi.
- Pod không schedule được do thiếu CPU, memory, quota hoặc node capacity.
- Container crash do lỗi cấu hình, startup hoặc dependency.
- Readiness probe thất bại khiến instance không được đưa vào traffic.
- PVC hoặc volume không attach được.
- Admission policy hoặc security policy từ chối resource.
- Secret hoặc ConfigMap thiếu hoặc sai version.
- Migration chưa hoàn tất hoặc schema không tương thích.
- Deployment bị pipeline khác supersede.
- Control plane hoặc node mất kết nối.

Cần thu thập:

- Resource condition và reason.
- Event của orchestrator.
- Pod/container status, exit code và restart count.
- Image pull và scheduling message.
- Application startup log.
- Readiness/liveness probe result.
- Node condition, quota và resource pressure.
- Release ID, revision và artifact digest.

Không nên tăng timeout ngay khi rollout chậm. Trước tiên hãy xác định đang chờ tài nguyên, startup, readiness hay controller không tiến triển. Tăng deadline chỉ hợp lý nếu thời gian thực tế nằm trong giới hạn thiết kế và không che giấu lỗi.

## 11. Progress deadline và timeout tổng thể

Cần phân biệt deadline của nền tảng với deadline của pipeline.

- **Platform progress deadline:** thời gian nền tảng cho phép một rollout không có tiến triển trước khi đánh dấu lỗi hoặc condition tương ứng.
- **Operation timeout:** giới hạn thời gian một operation có thể chạy.
- **Pipeline deadline:** giới hạn tổng thời gian cho submit, theo dõi, xác minh và lưu kết quả.
- **Health-check timeout:** thời gian chờ một probe hoặc smoke test.
- **Business verification window:** thời gian quan sát để xác nhận các chỉ số nghiệp vụ.

Một rollout có thể vượt progress deadline và được nền tảng đánh dấu thất bại, nhưng điều đó không nhất thiết tự rollback. Hành vi rollback phụ thuộc controller hoặc delivery system được cấu hình. Pipeline cần đọc condition và áp dụng recovery policy riêng.

Pipeline deadline nên đủ lớn cho các bước dự kiến nhưng có giới hạn. Khi deadline hết:

1. Dừng polling theo deadline hiện tại.
2. Truy vấn trạng thái cuối cùng nếu control plane còn truy cập được.
3. Thu thập event, condition và log.
4. Xác định rollout còn chạy, đã thất bại hay không rõ trạng thái.
5. Không submit lại một thao tác có thể tạo resource trùng trước khi reconcile.
6. Chặn promotion cho đến khi có kết luận.
7. Chọn tiếp tục chờ, cancel, rollback hoặc fix forward theo policy.

## 12. Tránh theo dõi nhầm rollout khi có nhiều pipeline

Một service có thể nhận nhiều lần triển khai gần nhau. Pipeline A gửi release 41; ngay sau đó pipeline B gửi release 42. Nếu A chỉ theo dõi tên Deployment, nó có thể thấy trạng thái của release 42 rồi báo thành công cho release 41.

Cần kiểm soát concurrency bằng một hoặc nhiều cơ chế:

- Khóa môi trường hoặc service để serialize deployment.
- Release sequence number hoặc monotonic revision.
- Artifact digest và config revision gắn với lần triển khai.
- Operation ID do nền tảng trả về.
- Quy tắc supersede: release mới thay release cũ thì pipeline cũ phải dừng hoặc chuyển trạng thái Superseded.
- So sánh desired revision hiện tại với revision mà pipeline đang theo dõi.

Nếu cho phép pipeline mới thay thế pipeline cũ, pipeline cũ không được xem trạng thái của candidate mới là thành công của mình. Release record cần chỉ ra lần triển khai nào đang là active target.

Khi nhiều service được triển khai đồng thời, concurrency cần được giới hạn theo phạm vi tài nguyên. Hai service độc lập có thể triển khai song song; hai pipeline cùng sửa một Deployment hoặc cùng chạy migration trên một database cần được điều phối.

## 13. Xử lý trạng thái eventual consistency

Một số control plane cập nhật trạng thái theo mô hình eventual consistency. Sau khi submit thành công, truy vấn ngay có thể chưa thấy resource hoặc vẫn thấy revision cũ. Điều này không nhất thiết là lỗi.

Pipeline nên:

- Dùng operation ID hoặc resource ID trả về thay vì tìm bằng tên nếu có.
- Retry truy vấn đọc trong một khoảng thời gian có giới hạn khi nhận trạng thái chưa xuất hiện.
- Phân biệt Not Found tạm thời với resource thực sự bị xóa hoặc sai scope.
- So sánh generation/revision để xác nhận đang quan sát đúng thay đổi.
- Tránh submit lại request tạo resource chỉ vì truy vấn đọc chưa thấy kết quả.
- Chuyển sang unknown và reconcile khi vượt giới hạn mà vẫn không xác định được.

Eventual consistency không phải lý do để chờ vô hạn. Cần có deadline và bằng chứng để phân loại: đang hội tụ, bị chậm, thất bại hoặc không rõ trạng thái.

## 14. Từ rollout completed đến runtime verification

Nền tảng có thể báo rollout hoàn tất nhưng ứng dụng vẫn có lỗi ở đường đi thực tế. Một số lỗi chỉ xuất hiện khi request đi qua DNS, TLS, ingress, authentication, service discovery hoặc dependency bên ngoài.

Sau khi rollout đạt, pipeline nên chạy các kiểm tra phù hợp:

1. Xác nhận endpoint health và readiness của instance.
2. Gửi smoke request qua đường truy cập thực tế, không chỉ localhost trong container.
3. Kiểm tra response và dữ liệu được tạo hoặc đọc.
4. Xác minh các dependency bắt buộc và queue consumer.
5. Kiểm tra metric lỗi, latency và saturation sau khi traffic bắt đầu.
6. Xác minh version/digest đang phục vụ khớp release record.
7. Với thay đổi nghiệp vụ, chạy synthetic journey hoặc đối soát mẫu.

Một health endpoint HTTP 200 không chứng minh thanh toán, đặt hàng hoặc xử lý message đúng. Các kiểm tra nghiệp vụ cần dùng dữ liệu và tài khoản thử nghiệm được cô lập để tránh side effect không mong muốn.

Nếu rollout completed nhưng smoke test thất bại, pipeline phải chặn promotion và kích hoạt quy trình xử lý. Không ghi release thành công chỉ vì orchestrator đã hoàn tất việc thay replica.

## 15. Lưu bằng chứng và hỗ trợ resume khi CI runner bị mất

Pipeline runner có thể bị restart sau khi gửi lệnh nhưng trước khi nhận kết quả. Để tiếp tục mà không tạo thao tác trùng, cần lưu metadata ngay sau khi submit.

Một record theo dõi minh họa:

~~~yaml
release_id: orders-api-4.8.0-staging
pipeline_run_id: run-842
target:
  cluster: staging-cluster
  namespace: orders
  resource: deployment/orders-api
request:
  operation_id: op-8421
  desired_revision: "42"
artifact:
  image_digest: "sha256:..."
tracking:
  state: progressing
  submitted_at: "2026-12-02T09:00:00Z"
  deadline_at: "2026-12-02T09:15:00Z"
~~~

Đây là ví dụ cấu trúc, không phải schema bắt buộc. Không lưu secret, token hoặc connection string trong record. Các giá trị thực tế phải được lấy từ kết quả submit và registry/control plane.

Khi runner mới tiếp quản:

1. Đọc release tracking record.
2. Xác thực target và release ID.
3. Truy vấn operation/resource hiện tại.
4. So sánh revision, generation hoặc digest với candidate dự kiến.
5. Tiếp tục theo dõi nếu đúng operation vẫn đang chạy.
6. Nếu đã hoàn tất, chạy hoặc xác minh lại outcome checks theo policy.
7. Nếu không tìm thấy hoặc trạng thái không rõ, reconcile trước khi submit lại.

Trạng thái trong record là bản ghi theo dõi của pipeline; trạng thái trên nền tảng là nguồn sự thật về resource hiện tại. Khi hai nơi khác nhau, cần truy vấn và đối chiếu chứ không tự chọn giá trị thuận tiện hơn.

## 16. Ví dụ: theo dõi một Kubernetes rollout trong CI/CD

Giả sử pipeline triển khai Orders API lên namespace staging. Artifact đã được build và xác minh digest. Pipeline gửi manifest mới:

~~~bash
kubectl apply -f deployment.yaml
~~~

Nếu lệnh trả mã 0, pipeline ghi nhận request đã được API server chấp nhận. Tiếp theo, nó theo dõi Deployment:

~~~bash
kubectl rollout status deployment/orders-api --timeout=5m
~~~

Trong khi chờ, pipeline có thể truy vấn trạng thái có cấu trúc để kiểm tra generation, updatedReplicas, availableReplicas và conditions. Nó cũng thu thập event nếu rollout không tiến triển.

Khi rollout status thành công, pipeline tiếp tục:

- Xác minh image digest trong Pod đang chạy.
- Kiểm tra số replica Ready theo policy.
- Gửi smoke request qua ingress staging.
- Kiểm tra hành trình tạo đơn thử và đối soát dữ liệu.
- Xem error rate và latency trong cửa sổ quan sát.
- Lưu release record cùng revision, digest và kết quả.

Nếu rollout status timeout, pipeline không lập tức gửi lại apply hoặc xem như rollback. Nó truy vấn Deployment, Pod, event và revision để xác định đang chờ image, thiếu tài nguyên, crash hay readiness failure. Nếu pipeline khác đã thay thế revision, lần chạy cũ được đánh dấu Superseded theo policy.

## 17. Các lỗi thường gặp khi theo dõi nền tảng đích

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Lệnh deploy trả 0 nhưng ứng dụng chưa sẵn sàng | Chỉ submit thành công, chưa chờ rollout | Theo dõi operation và readiness |
| Pipeline báo thành công trên revision mới hơn | Nhiều pipeline cùng sửa resource | Gắn revision/operation ID và kiểm soát concurrency |
| Resource chưa xuất hiện ngay sau submit | Control plane eventual consistency | Retry read có giới hạn, không submit lại mù quáng |
| Deployment Available nhưng rollout chưa xong | Replica cũ vẫn phục vụ | Kiểm tra updated/available replicas và revision |
| Rollout timeout nhưng resource vẫn tiếp tục thay đổi | Timeout ở caller không hủy controller | Truy vấn trạng thái và reconcile |
| Watch stream bị mất event | Kết nối bị ngắt hoặc event retention giới hạn | List trạng thái hiện tại rồi resume watch |
| Webhook báo Succeeded nhưng resource chưa đúng | Event trễ, trùng hoặc mô tả operation khác | Đọc trạng thái authoritative và kiểm tra revision |
| Rollout completed nhưng smoke test lỗi | Health nền tảng không bao phủ hành trình nghiệp vụ | Chặn promotion và điều tra ứng dụng |
| Pipeline chờ vô hạn | Thiếu overall deadline hoặc terminal state handling | Đặt deadline và xử lý unknown/failure rõ ràng |

Khi điều tra, hãy nối thời gian submit, operation accepted, controller event, resource revision, Pod startup, readiness và smoke test. Timeline này giúp xác định lỗi thuộc lệnh gửi, control plane, scheduler, runtime hay ứng dụng.

## 18. Checklist theo dõi sau khi gửi lệnh triển khai

Trước khi đánh dấu release hoàn tất, hãy xác nhận:

- [ ] Exit code và output của lệnh submit được ghi nhận.
- [ ] Đã phân biệt request accepted với rollout completed.
- [ ] Resource ID, operation ID, release ID và target environment được lưu.
- [ ] Artifact digest và config revision khớp candidate dự kiến.
- [ ] Đã theo dõi đúng revision/generation của lần triển khai.
- [ ] Desired state và observed state được đối chiếu.
- [ ] Polling/watch/event có timeout, retry và cơ chế reconcile.
- [ ] Event hoặc callback được xác thực và xử lý trùng, trễ, sai thứ tự.
- [ ] Điều kiện rollout hoàn tất được định nghĩa theo nền tảng và workload.
- [ ] Progress deadline và overall pipeline deadline được phân biệt.
- [ ] Có cơ chế xử lý nhiều pipeline và release bị supersede.
- [ ] Khi timeout hoặc runner mất, pipeline có thể resume từ operation ID.
- [ ] Failure diagnostics gồm conditions, events, logs và resource status.
- [ ] Smoke test qua đường truy cập thực tế đã đạt.
- [ ] Health, metric và business verification đủ để cho phép promotion.
- [ ] Release record lưu bằng chứng và kết quả cuối cùng.

Lệnh gửi thành công chỉ xác nhận bước yêu cầu đã được tiếp nhận theo hợp đồng của công cụ. Pipeline cần tiếp tục theo dõi resource hoặc operation đúng revision cho đến khi nền tảng hội tụ, rollout đạt điều kiện và ứng dụng vượt qua kiểm tra thực tế. Khi trạng thái được gắn với release ID, artifact digest và revision, CI/CD có thể xử lý trạng thái bất đồng bộ, timeout, event trễ và nhiều pipeline đồng thời mà không báo thành công nhầm.

