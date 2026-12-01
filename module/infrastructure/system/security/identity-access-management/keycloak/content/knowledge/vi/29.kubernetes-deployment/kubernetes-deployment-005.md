# Readiness, liveness, startup probe và vòng đời Pod

Một Pod Keycloak có thể hiển thị `Running` nhưng chưa nhận được đăng nhập. Pod cũng có thể vẫn chạy bình thường trong khi database tạm mất kết nối, hoặc đang chờ hoàn thành yêu cầu trước khi dừng. Nếu Kubernetes coi mọi tình huống này là lý do khởi động lại, một lỗi phụ thuộc ngắn có thể biến thành hàng loạt container khởi động đồng thời, tăng tải lên database và kéo dài gián đoạn xác thực.

Bài học này trình bày cách gắn ba loại probe với vòng đời thực tế của Keycloak: khi nào được tiếp tục khởi tạo, khi nào được nhận lưu lượng và khi nào việc khởi động lại có cơ sở. Mục tiêu vận hành là quan sát được quá trình chuyển trạng thái, rút Pod khỏi đường đi của yêu cầu đúng lúc và dành đủ thời gian để tiến trình kết thúc có trật tự.

Các cấu hình bên dưới là ví dụ để thiết kế và thử nghiệm. Cần đối chiếu phiên bản Keycloak, Kubernetes, Operator, ingress controller và image thực tế trước khi áp dụng. Các con số về thời gian không phải giá trị bảo đảm cho mọi hệ thống.

## 1. Bắt đầu từ một tình huống gián đoạn đăng nhập

Giả sử hệ thống có ba Pod Keycloak phục vụ cùng một hostname xác thực. Trong giờ cao điểm, database mất kết nối khoảng 20 giây. Nhóm vận hành dùng `/health/ready` cho cả readiness và liveness với chu kỳ ngắn. Khi readiness phản ánh lỗi database, liveness cũng thất bại và cả ba container bị khởi động lại.

Sau khi database phục hồi, các Pod phải khởi tạo lại, kết nối lại và làm nóng dữ liệu cần thiết. Người dùng không chỉ chịu khoảng lỗi ban đầu mà còn chịu khoảng trống do các tiến trình đang phục hồi. Những lượt thử lại từ trình duyệt và ứng dụng tiếp tục tăng áp lực lên phần hệ thống vừa trở lại hoạt động.

Phân tích tình huống phải trả lời ba câu hỏi khác nhau:

- Tiến trình có đang khởi tạo theo dự kiến và cần thêm thời gian không?
- Tiến trình hiện có thể nhận thêm yêu cầu hay nên tạm rút khỏi định tuyến?
- Tiến trình có hỏng ở mức mà việc khởi động lại có khả năng cải thiện tình trạng không?

Một probe chỉ có ích khi hành động của Kubernetes sau kết quả thất bại phù hợp với câu hỏi được đặt ra. Tăng thời gian chờ mà không phân biệt ba câu hỏi chỉ làm lỗi khó nhận ra hơn.

## 2. Phân biệt trạng thái Pod, container và khả năng phục vụ

Đọc trạng thái ở đúng lớp giúp tránh sửa probe cho một lỗi xảy ra trước khi Keycloak được chạy.

| Quan sát | Ý nghĩa cần kiểm tra | Hướng điều tra ban đầu |
| --- | --- | --- |
| Pod còn `Pending` | Chưa hoàn thành các điều kiện để chạy | Scheduling, tài nguyên, volume, image và sự kiện |
| Container `Waiting` | Container chưa thực thi được tiến trình chính | Reason, image pull, cấu hình hoặc mount |
| Container `Running` | Tiến trình container đang thực thi | Tiếp tục kiểm tra readiness và lỗi ứng dụng |
| Pod có `Ready=False` | Chưa đáp ứng điều kiện nhận lưu lượng | Probe, container khác và readiness gate nếu có |
| Restart count tăng | Container đã được khởi động lại | Exit reason, sự kiện và log lần chạy trước |
| Hiển thị `CrashLoopBackOff` | Container thất bại lặp lại, đang bị giãn nhịp thử lại | Nguyên nhân thoát hoặc probe gây dừng |

`CrashLoopBackOff` không phải một Pod phase độc lập. Không nên suy ra nguyên nhân chỉ từ nhãn hiển thị ngắn của `kubectl get pods`; cần đọc trạng thái container và sự kiện. Tài liệu [Pod Lifecycle của Kubernetes](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) phân biệt các lớp trạng thái này.

Ví dụ, nếu Secret chứa chứng thư chưa mount được, tăng `startupProbe.failureThreshold` không giúp tiến trình khởi chạy. Nếu container bị `OOMKilled`, đổi đường dẫn health không bổ sung bộ nhớ. Nếu Pod chạy nhưng không Ready, xóa Pod ngay sẽ làm mất một phần bằng chứng và có thể chỉ lặp lại cùng lỗi cấu hình.

Một Pod còn có thể chứa sidecar. Readiness của riêng container Keycloak chưa đủ để kết luận điều kiện Ready cuối cùng của toàn Pod đã đúng. Khi đọc sự cố, hãy ghi rõ tên container, Pod UID và thời điểm; tên Pod hoặc địa chỉ IP riêng lẻ không mô tả đầy đủ một lần chạy.

## 3. Ba probe là ba hợp đồng điều khiển

| Probe | Câu hỏi | Khi liên tiếp thất bại đến ngưỡng |
| --- | --- | --- |
| Startup | Tiến trình đã vượt qua mốc khởi động mà probe xác định chưa? | Container bị dừng và xử lý theo restart policy |
| Readiness | Container hiện có sẵn sàng nhận lưu lượng không? | Đánh dấu không sẵn sàng; bản thân kết quả này không yêu cầu restart |
| Liveness | Container còn ở trạng thái có thể tiếp tục chạy không? | Container bị dừng và xử lý theo restart policy |

Khi có startup probe, Kubernetes chưa chạy readiness và liveness cho đến khi startup probe thành công. Sau đó startup probe không tiếp tục kiểm tra suốt vòng đời; readiness và liveness đảm nhận vai trò của mình. Đây là cơ chế được mô tả trong [Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

Có thể hình dung luồng điều khiển như sau:

```text
Container bắt đầu chạy
        |
        v
Startup chưa thành công ---- vượt ngưỡng thất bại ---> dừng container
        |
        | thành công
        v
Readiness và liveness hoạt động
        |
        +-- readiness lỗi --> rút khỏi tập đích nhận lưu lượng
        |
        +-- liveness lỗi đến ngưỡng --> dừng container
```

Hai probe sau startup vẫn có nhiệm vụ riêng. Readiness thành công không vô hiệu hóa liveness; liveness thành công cũng không ép readiness thành công. Thiết kế tốt cho phép một tiến trình còn sống nhưng tạm thời chưa phục vụ, thay vì coi trạng thái đó là mâu thuẫn.

## 4. Chọn đúng health endpoint của Keycloak

Keycloak cung cấp các endpoint chuyên biệt:

| Endpoint | Dùng cho mục đích |
| --- | --- |
| `/health/started` | Startup probe |
| `/health/live` | Liveness probe |
| `/health/ready` | Readiness và kiểm tra đủ điều kiện nhận lưu lượng |
| `/health` | Tổng hợp các kiểm tra health |

Thành công trả `200`, thất bại trả `503`. Bật health ở bước build image; bật thêm metrics nếu cần kiểm tra trạng thái pool kết nối database:

```bash
/opt/keycloak/bin/kc.sh build --health-enabled=true --metrics-enabled=true
```

Đây là bước trong quy trình tạo image, không phải lệnh cần chạy lại ở mọi lần khởi động Pod đã dùng image tối ưu. Danh sách check có thể khác theo cấu hình và phiên bản. Một phản hồi `UP` với `checks: []` không chứng minh database đã được kiểm tra. Xem [Tracking instance status with health checks](https://www.keycloak.org/observability/health).

Không đưa endpoint tổng hợp `/health` vào mọi loại probe chỉ vì tên của nó bao quát. Một kết quả tổng hợp có thể chịu ảnh hưởng bởi check không nên kích hoạt restart. Khi đọc manifest, cần đối chiếu cả đường dẫn lẫn hành động sau thất bại, không chỉ kiểm tra rằng URL trả về HTTP.

Health endpoint cũng không xác nhận toàn bộ nghiệp vụ đăng nhập. Một synthetic test OIDC qua hostname công khai có thể phát hiện redirect sai hoặc client cấu hình sai trong khi health nội bộ vẫn tốt. Kết quả nghiệp vụ đó phục vụ giám sát và điều tra; cần cân nhắc riêng trước khi biến nó thành lệnh khởi động lại container.

## 5. Hiểu mốc startup khi Keycloak khởi tạo bất đồng bộ

Với hành vi khởi tạo bất đồng bộ hiện hành, khi bật health, Keycloak có thể mở HTTP và management trong lúc tiếp tục khởi tạo. Startup và liveness có thể báo `UP` sớm; readiness còn `DOWN` cho đến khi khởi tạo xong. Vì vậy, startup thành công không đồng nghĩa migration database đã hoàn thành. Tài liệu [Configuring Keycloak for production](https://www.keycloak.org/server/configuration-production) giải thích hành vi này và tùy chọn `server-async-bootstrap=false` nếu cần khởi tạo theo cách chặn mở endpoint.

Một diễn tiến hợp lệ có thể là:

```text
t0  Tiến trình Keycloak bắt đầu
t1  Management đã nhận kết nối; /health/started thành công
t2  Liveness thành công; readiness vẫn thất bại trong lúc khởi tạo
t3  Khởi tạo hoàn tất; readiness thành công
t4  Các thành phần định tuyến cập nhật và bắt đầu chuyển yêu cầu
```

Khoảng `t1` đến `t3` không tự động là lỗi. Nếu dashboard chỉ theo dõi startup probe, người vận hành có thể hiểu nhầm rằng Pod đã sẵn sàng nhận đăng nhập. Nếu load balancer chỉ thử mở cổng TCP, nó có thể đưa lưu lượng đến quá sớm.

Với cơ chế mở cổng sau khởi tạo hoặc với phiên bản khác, startup budget có thể phải bao phủ thời gian chờ dài hơn. Vì vậy cần đo riêng các mốc: container bắt đầu, listener mở, startup thành công, readiness thành công và yêu cầu nghiệp vụ đầu tiên thành công. Một số đo chung mang tên “thời gian khởi động” dễ che mất nguyên nhân chậm.

Thời gian khởi tạo vượt dự kiến cần cảnh báo và điều tra ngay cả khi liveness vẫn tốt. Không có restart tự động không có nghĩa hệ thống không cần can thiệp; cần theo dõi log, lock migration, kết nối database và tiến triển thực tế.

## 6. Một cấu hình probe minh họa cho workload tự quản lý

Đoạn sau thuộc `spec.template.spec` của workload do đội vận hành tự quản lý. Nó giả định image đã bật health, management phục vụ HTTPS ở cổng `9000`, đường dẫn management ở gốc và không yêu cầu chứng thư client cho probe. Image, database, hostname, TLS, tài nguyên và các trường còn lại phải được cấu hình riêng.

```yaml
terminationGracePeriodSeconds: 60
containers:
  - name: keycloak
    image: registry.example.invalid/identity/keycloak:approved-version
    args:
      - start
      - --optimized
      - --shutdown-delay=10s
      - --shutdown-timeout=30s
    ports:
      - name: management
        containerPort: 9000
    startupProbe:
      httpGet:
        scheme: HTTPS
        path: /health/started
        port: management
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 60
      successThreshold: 1
    readinessProbe:
      httpGet:
        scheme: HTTPS
        path: /health/ready
        port: management
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 3
      successThreshold: 2
    livenessProbe:
      httpGet:
        scheme: HTTPS
        path: /health/live
        port: management
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
      successThreshold: 1
```

Tên image là giá trị minh họa và không phải image có thể kéo về để chạy. Trong triển khai thực tế nên gắn với image đã được phê duyệt và định danh bất biến theo chính sách phát hành.

Readiness yêu cầu hai lần thành công liên tiếp nhằm giảm việc đưa Pod vào lại quá nhanh sau một lần phản hồi tốt đơn lẻ. Điều này cũng làm chậm phục hồi định tuyến; chỉ nên giữ nếu số đo chứng minh có ích. Startup và liveness dùng `successThreshold: 1` theo quy tắc của Kubernetes.

Không cần cộng thêm một `initialDelaySeconds` lớn để che mọi tình huống khi đã thiết kế startup probe phù hợp. Tuy nhiên, việc bỏ initial delay trong ví dụ không thay thế phép đo trên môi trường thật. Khi endpoint, TLS hoặc đường dẫn khác giả định, sửa hợp đồng kết nối trước khi sửa ngưỡng thời gian.

## 7. Thiết kế thời gian bằng ngân sách và bằng chứng

Một phép ước lượng dễ nhớ cho startup budget là:

```text
Ngân sách thử startup xấp xỉ = failureThreshold × periodSeconds
```

Với `60 × 5`, ta dự trù khoảng 300 giây cho chuỗi thất bại startup trong ví dụ. Đây là phép tính phục vụ thiết kế, không phải đồng hồ cam kết đúng từng giây; thời điểm lần thử đầu, thời gian mỗi lần thử và lập lịch thực thi có ảnh hưởng. Không cộng các số này thành một SLA cứng mà chưa đo.

Đối với readiness, cần cân bằng hai phía. Rút Pod quá chậm làm nhiều yêu cầu đến một đích đang lỗi. Rút quá nhanh do vài lần timeout dưới tải có thể dồn toàn bộ lưu lượng sang các Pod còn lại. Nếu cả cụm cùng gần giới hạn CPU, việc rút dần các đích có thể làm phần còn lại quá tải và tiếp tục bị rút.

Một cách lập hồ sơ cấu hình là ghi lại:

| Tham số | Bằng chứng cần thu thập |
| --- | --- |
| Startup budget | Thời gian mở health trong khởi động nguội, khởi động lại và điều kiện tài nguyên thấp hợp lệ |
| Readiness failure threshold | Thời gian lỗi ngắn thường gặp và mức yêu cầu lỗi chấp nhận được |
| Readiness success threshold | Mức dao động sau phục hồi và thời gian đưa năng lực trở lại |
| Liveness timeout, threshold | Độ trễ health trong tải được hỗ trợ và thời gian phát hiện treo có ích |
| Chu kỳ probe | Số Pod, chi phí kiểm tra và tốc độ phản ứng cần thiết |

`timeoutSeconds` phải đủ cho đường đi thực tế của probe dưới tải bình thường. Nếu health thường mất 800 ms khi CPU bị giới hạn hợp lệ, đặt timeout quá sát có thể tạo lỗi giả. Tăng timeout cũng không sửa được deadlock hay database chậm kéo dài; cần đồng thời quan sát độ trễ, CPU throttling, bộ nhớ và nguyên nhân chờ.

Mỗi lần đổi cấu hình nên ghi câu giải thích cụ thể, chẳng hạn: “Tăng startup budget vì mốc mở management ở lần khởi động nguội đã đo vượt ngưỡng cũ”. Câu “tăng để đỡ lỗi” không đủ làm cơ sở xem xét lần thay đổi tiếp theo.

## 8. Kiểm tra đúng đường đi của probe

HTTP probe của kubelet thường đến địa chỉ Pod và cổng đã khai báo; nó không tự đi qua hostname công khai hay ingress chỉ vì ứng dụng sử dụng hostname đó. Do đó, chứng minh URL đăng nhập công khai hoạt động chưa chứng minh kubelet tới được management.

Management mặc định dùng cổng `9000`; scheme và relative path cần đối chiếu cấu hình thực tế, vì có thể kế thừa cấu hình server chính. Nếu đổi prefix, đường dẫn probe phải đổi tương ứng. Yêu cầu chứng thư client cũng có thể được kế thừa. Xem [Configuring the Management Interface](https://www.keycloak.org/server/management-interface).

Đặc biệt, HTTPS probe gốc của Kubernetes bỏ qua xác minh chứng thư server. Probe tốt không xác nhận được hạn dùng, chuỗi CA hay tên trong chứng thư. Probe `httpGet` cũng không cung cấp một cấu hình chứng thư client để tùy ý đáp ứng mTLS. Các chi tiết HTTP probe được mô tả trong [Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

Cần kiểm tra riêng các lớp:

1. Kubelet có kết nối được đến địa chỉ, cổng và scheme management không?
2. Đường dẫn có tới đúng health handler, không phải trang đăng nhập hoặc trang proxy không?
3. mTLS có cho phép loại client đang thực hiện probe không?
4. Chính sách mạng, firewall node hoặc service mesh có cho phép đường đi đó không?
5. TLS của đường phục vụ người dùng có được giám sát bằng công cụ thực sự xác minh chứng thư không?

Nếu mTLS bắt buộc làm probe thất bại, hãy thiết kế một đường kiểm tra được phép theo mô hình mạng và bảo mật đã chọn. Việc thay `required` bằng `none` ở management là một thay đổi quyền truy cập cần được đánh giá trong thiết kế, không phải mẹo mặc định để làm mọi probe xanh.

Không công khai management qua ingress đăng nhập chỉ để probe dễ truy cập. Các client cần tới management phải được xác định cụ thể. Đồng thời, không suy đoán rằng một NetworkPolicy trong namespace chắc chắn chặn hoặc cho phép mọi lưu lượng từ node; hành vi còn phụ thuộc mạng cụm và cách thực thi chính sách.

## 9. Giữ lỗi phụ thuộc khỏi vòng lặp restart không cần thiết

Liveness cần đại diện cho khả năng tiến trình tiếp tục hoạt động. Nếu buộc liveness thực hiện đăng nhập qua một IdP bên ngoài, một sự cố mạng đến IdP có thể dừng mọi Pod Keycloak trong khi việc restart không sửa được đường mạng đó.

Với lỗi database, cần quan sát check thực tế và cách readiness phản ứng trong phiên bản đang dùng. Nếu readiness đã phát hiện không phục vụ được, hãy để hệ thống định tuyến xử lý trạng thái đó và điều tra phụ thuộc. Không sao chép kiểm tra database sang liveness chỉ nhằm có thêm một đèn báo lỗi.

| Tình huống | Cách suy luận hành động |
| --- | --- |
| IdP bên ngoài không phản hồi | Kiểm tra IdP, mạng và phạm vi realm/client bị ảnh hưởng |
| Database tạm không sẵn sàng | Quan sát readiness, pool và thời gian phục hồi; tránh restart đồng loạt |
| Một Pod có tiến trình không còn đáp ứng health | Liveness có thể có ích nếu endpoint và đường mạng đã đúng |
| Health tốt nhưng redirect OIDC sai | Điều tra hostname, proxy hoặc cấu hình client |
| Health timeout chỉ lúc quá tải | Kiểm tra tài nguyên và năng lực trước khi hạ ngưỡng restart |

Đây là suy luận vận hành từ quan hệ nguyên nhân và tác động. Không có một bảng health chung có thể tự quyết định phạm vi sự cố cho mọi cấu hình Keycloak.

Cũng không nên coi readiness như bộ điều khiển tải duy nhất. Hệ thống còn cần giới hạn yêu cầu, năng lực dự phòng, timeouts và retry phù hợp ở các tầng. Nếu tất cả Pod cùng không Ready, hệ thống có thể không còn đích phục vụ; điều đó phải tạo cảnh báo rõ ràng. Không tự động đổi chúng thành Ready để làm dashboard xanh.

## 10. Readiness thay đổi định tuyến theo một chuỗi thành phần

Trạng thái readiness đi qua kubelet, trạng thái Pod, EndpointSlice và thành phần sử dụng danh sách endpoint. Đây không phải một công tắc đồng bộ lập tức trên mọi kết nối.

EndpointSlice có các điều kiện `ready`, `serving`, `terminating`. Endpoint đang kết thúc thường không còn là đích sẵn sàng cho lưu lượng mới; một số hành vi định tuyến có ngoại lệ, chẳng hạn khi mọi endpoint đều đang kết thúc. Service có `publishNotReadyAddresses` cũng thay đổi cách thể hiện readiness. Xem [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

Vì vậy, khi một Pod chuyển không Ready, cần phân biệt:

- Yêu cầu mới có còn được gán cho Pod đó không?
- Kết nối đã mở trước đó có đang được proxy tái sử dụng không?
- Yêu cầu đang xử lý có được hoàn thành không?
- Một consumer có dùng IP Pod trực tiếp hoặc danh sách endpoint riêng không?

Đối với Keycloak, lỗi tại bước callback có thể làm một luồng đăng nhập đang diễn ra thất bại dù yêu cầu đăng nhập mới đã chuyển sang Pod khác. Không thể kết luận không có lỗi người dùng chỉ từ việc số endpoint Ready giảm đúng dự kiến.

Thực nghiệm nên gắn thời gian cho cả thay đổi readiness và truy cập thực tế ở từng tầng. Nếu EndpointSlice đã đúng nhưng ingress tiếp tục gửi yêu cầu mới quá lâu, tăng startup threshold không tác động tới vấn đề. Nếu ingress đã rút đúng mà client vẫn gửi trực tiếp tới IP Pod, cần sửa đường truy cập.

Probe tốt, endpoint đúng và trải nghiệm tốt là ba bằng chứng liên quan nhưng không thay thế cho nhau.

## 11. Kết thúc Pod: rút lưu lượng và dành thời gian dừng

Khi xóa Pod theo quy trình thông thường, Kubernetes ghi nhận thời gian ân hạn, thực hiện `preStop` nếu có và yêu cầu tiến trình dừng, thường qua `SIGTERM`. Hết thời gian mà tiến trình còn chạy thì có thể bị cưỡng bức kết thúc. Thời gian chạy `preStop` nằm trong ngân sách ân hạn, không phải phần cộng thêm tùy ý. Chi tiết được mô tả trong [Termination of Pods](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/).

Việc cập nhật endpoint và tiến trình dừng diễn ra qua các thành phần khác nhau. Không nên giả định mọi load balancer đã rút Pod trước khi ứng dụng nhận tín hiệu.

```text
Yêu cầu kết thúc Pod
       |
       +--> cập nhật trạng thái endpoint --> các tầng định tuyến cập nhật
       |
       +--> hook nếu có --> tín hiệu dừng --> ứng dụng hoàn tất công việc
                                                |
                                      hết hạn mà chưa xong
                                                v
                                         cưỡng bức kết thúc
```

Keycloak có `shutdown-delay` cho giai đoạn chuẩn bị dừng, tạo thời gian cho cấu hình lại load balancer và thoát kết nối keepalive; `shutdown-timeout` dành cho yêu cầu HTTP đang chạy và việc ổn định cache phân tán. Ý nghĩa tùy chọn nằm trong [All configuration](https://www.keycloak.org/server/all-config). Cần xác nhận các tùy chọn này tồn tại trong phiên bản image đã chọn.

Với ví dụ delay 10 giây, timeout 30 giây và grace period 60 giây, đội vận hành có thể lập dự trù:

```text
Ngân sách grace period
  > thời gian hook thực tế nếu có
  + thời gian chuẩn bị dừng
  + thời gian dành cho hoàn tất công việc
  + phần dự phòng cho thực thi và điều phối
```

Đây là cách lập ngân sách bảo thủ cho thiết kế, không khẳng định mọi pha đều dùng hết thời gian hay luôn tuần tự tuyệt đối trong mọi phiên bản. Nếu có thêm hook ngủ 30 giây, ngân sách ban đầu phải tính lại. Không thêm `preStop: sleep` theo thói quen rồi cho rằng đã có graceful shutdown.

Đội vận hành cần đo thời điểm yêu cầu mới cuối cùng tới Pod, yêu cầu đang chạy cuối cùng hoàn thành và log tiến trình dừng. Grace period quá ngắn làm mất tác dụng của các timeout đã cấu hình trong ứng dụng.

## 12. Bảo đảm tín hiệu đến tiến trình và hiểu giới hạn HA

Nếu image có script entrypoint riêng, bước chạy Keycloak nên thay thế shell bằng `exec`:

```bash
#!/bin/bash
# Chuẩn bị những bước thực sự cần thiết trước khi chạy server.
exec /opt/keycloak/bin/kc.sh start "$@"
```

Tài liệu [Running Keycloak in a container](https://www.keycloak.org/server/containers) chỉ ra rằng shell giữ vai trò PID 1 mà không chuyển tiếp tín hiệu có thể ngăn Keycloak nhận `SIGTERM`. Thời gian ân hạn dài không giúp nếu tiến trình không biết phải bắt đầu dừng. Cần kiểm tra log kết thúc và thời điểm thoát trong lần thử có kiểm soát.

Graceful shutdown chỉ xử lý được những trường hợp còn cơ hội dừng có trật tự. Mất node đột ngột, mất nguồn hoặc cưỡng bức kill có thể không đi qua các bước đó. Thiết kế HA vẫn cần replica, phân bố lỗi, database đủ sẵn sàng và mô hình session/cache phù hợp.

Không hứa rằng mọi lượt đăng nhập đang diễn ra sẽ không bị ảnh hưởng chỉ vì session người dùng được lưu bền. Một luồng xác thực chưa hoàn tất có trạng thái và phụ thuộc khác với một phiên đã được thiết lập. Cần thử cả bắt đầu đăng nhập, callback, refresh token và các thao tác đang diễn ra khi Pod dừng, theo tính năng hệ thống thực sự sử dụng.

PDB hỗ trợ giới hạn một số gián đoạn tự nguyện thông qua cơ chế eviction; nó không ngăn lỗi node và không bao trùm mọi thao tác xóa hoặc rollout. Workload controller có quy tắc cập nhật riêng. Đây là giới hạn được nêu trong [Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/).

Nếu ba Pod cần hai Pod để chịu tải cao điểm, cho phép mất một Pod chỉ hợp lý khi hai Pod còn lại và database thực sự đủ sức. Số replica trên manifest không chứng minh điều đó. Khoảng khởi tạo Pod mới, tài nguyên để đặt Pod mới và tương thích giữa các phiên bản cũng phải nằm trong kế hoạch rollout.

## 13. Khi dùng Operator, sửa tại nguồn cấu hình được quản lý

Nếu Keycloak Operator sở hữu workload, không áp nguyên đoạn probe tự quản lý vào tài nguyên sinh ra rồi kỳ vọng thay đổi tồn tại lâu dài. Lần reconcile tiếp theo có thể điều chỉnh nó theo Custom Resource.

Tài liệu Operator hiện hành cung cấp các trường top-level cho chu kỳ và ngưỡng thất bại của ba probe, ví dụ:

```yaml
apiVersion: k8s.keycloak.org/v2beta1
kind: Keycloak
metadata:
  name: identity
spec:
  startupProbe:
    periodSeconds: 5
    failureThreshold: 60
  readinessProbe:
    periodSeconds: 5
    failureThreshold: 3
  livenessProbe:
    periodSeconds: 10
    failureThreshold: 3
```

Đây là đoạn cấu hình minh họa, chưa phải CR đầy đủ để triển khai. Phải xác nhận schema CRD đã cài và phiên bản Operator. Không suy ra rằng mọi trường của Kubernetes Probe đều được CR hỗ trợ. `unsupported.podTemplate` là cơ chế có giới hạn hỗ trợ, không có cùng bảo đảm với trường chính thức. Xem [Advanced configuration của Keycloak Operator](https://www.keycloak.org/operator/advanced-configuration).

Quy trình thay đổi cần xác định rõ ai sở hữu probe: manifest tự quản lý hay Operator. Sau khi reconcile, đọc Pod được tạo ra để kiểm tra giá trị thực tế và quan sát hành vi. So sánh chỉ với file Git mà không xem tài nguyên đã áp dụng có thể bỏ qua mặc định, merge hoặc cấu hình bị từ chối.

Các tham số shutdown, TLS management và đường dẫn cũng cần đi qua cơ chế cấu hình được Operator hỗ trợ ở phiên bản tương ứng. Không dùng sửa trực tiếp workload như bước cuối của một hướng dẫn vận hành lâu dài.

## 14. Điều tra bằng sự kiện, log và đường định tuyến

Các lệnh dưới đây là ví dụ đọc trạng thái. Thay namespace, selector, tên Pod và Service bằng giá trị thực tế; chỉ thực hiện khi có quyền phù hợp.

```bash
kubectl get pods -n identity -l app=keycloak -o wide
kubectl describe pod -n identity keycloak-0
kubectl get events -n identity --sort-by=.metadata.creationTimestamp
kubectl logs -n identity keycloak-0 -c keycloak --timestamps
kubectl logs -n identity keycloak-0 -c keycloak --previous --timestamps
kubectl get endpointslice -n identity \
  -l kubernetes.io/service-name=keycloak -o yaml
```

`--previous` hữu ích khi container đã restart, nhưng chỉ có dữ liệu nếu lần chạy trước còn được hệ thống lưu. Tên `keycloak-0` chỉ minh họa; workload của bạn có thể dùng cách đặt tên khác. Không dùng toàn bộ log làm nội dung chia sẻ công khai nếu chúng chứa dữ liệu người dùng, token hoặc thông tin cấu hình nhạy cảm.

Một trình tự điều tra thực dụng:

1. Xác định thời điểm và phạm vi: một Pod, nhiều Pod hay toàn bộ dịch vụ.
2. Đọc reason và sự kiện để biết probe timeout, mã HTTP thất bại, lỗi kết nối hay container tự thoát.
3. Đối chiếu log hiện tại với lần chạy trước, restart count và giới hạn tài nguyên.
4. Kiểm tra endpoint, scheme, cổng và prefix có khớp cấu hình thực tế.
5. Đọc điều kiện endpoint và xem thành phần định tuyến có sử dụng chúng như mong đợi.
6. Liên hệ với số đo database, mạng, CPU và lỗi nghiệp vụ tại cùng khoảng thời gian.

Nếu thấy `connection refused`, hãy kiểm tra listener và đích trước khi tăng timeout. Nếu thấy lỗi bắt tay TLS, hãy kiểm tra scheme và mTLS. Nếu trả `404`, hãy kiểm tra prefix hoặc endpoint. Nếu trả `503`, hãy xem trạng thái check thay vì coi mọi `503` là một vấn đề mạng.

Một dấu hiệu quan trọng là readiness lỗi nhưng restart count không tăng. Đây có thể chính là hành vi mong muốn. Ngược lại, restart count tăng liên tục trong khi nguyên nhân là lỗi kết nối database cần làm rõ tại sao liveness hoặc tiến trình lại dẫn tới restart.

## 15. Thực hành xác nhận toàn bộ vòng đời

Thực hiện các tình huống gây lỗi trong môi trường thử nghiệm có dữ liệu và quyền phù hợp. Bài học này không thực hiện các thao tác đó trên một cụm đang chạy. Mỗi tình huống cần có dự đoán trước, mốc thời gian, bằng chứng quan sát và tiêu chí chấp nhận.

| Tình huống thử | Bằng chứng cần quan sát |
| --- | --- |
| Khởi động nguội | Mốc container chạy, startup tốt, readiness tốt và yêu cầu đầu tiên |
| Khởi tạo lâu hơn thường lệ | Không nhận lưu lượng sớm; xác định có tiến triển hay bị kẹt |
| Sai cổng, scheme hoặc prefix probe | Sự kiện chỉ rõ lỗi cấu hình, tránh diễn giải là hỏng database |
| Database gián đoạn ngắn | Readiness và lỗi nghiệp vụ phù hợp; không tạo restart hàng loạt ngoài dự kiến |
| Tải cao trong mức thiết kế | Probe không dao động chỉ do timeout quá sát; năng lực còn lại đủ |
| Kết thúc một Pod theo quy trình thường | Tín hiệu đến tiến trình, yêu cầu mới được rút, thời gian dừng trong ngân sách |
| Kill hoặc mất Pod đột ngột | Đo phạm vi luồng xác thực bị ảnh hưởng và thời gian phục hồi |
| Drain một node có kiểm soát | Quan sát eviction, PDB, phân bố replica và khả năng đặt Pod thay thế |
| Rollout phiên bản được hỗ trợ | Chỉ đưa Pod mới vào sau readiness; theo dõi lỗi, năng lực và tương thích |
| Mọi endpoint đều không sẵn sàng | Cảnh báo đúng phạm vi và hành vi của tầng định tuyến được hiểu rõ |

Trong mỗi lần thử, nên thu thập ít nhất: số Pod Ready, số restart, thời gian chuyển trạng thái, lỗi và độ trễ của các luồng xác thực đại diện, độ trễ database cùng tài nguyên Pod. Các số đo phải có cùng trục thời gian để không nhầm nguyên nhân với hậu quả.

Một bài tập thiết kế là giải thích vì sao startup đã thành công nhưng readiness còn thất bại trong lúc migration hợp lệ. Bài tập tiếp theo là lập ngân sách cho một Pod có hook 5 giây, thời gian chuẩn bị dừng 10 giây, nhu cầu hoàn tất công việc đến 30 giây và một phần dự phòng do đội vận hành tự xác định. Không chỉ nêu một con số; cần chỉ ra số đo nào sẽ xác nhận hoặc bác bỏ giả định đó.

Kết quả đạt yêu cầu khi người vận hành có thể giải thích được hành động sau từng loại thất bại, chứng minh đường định tuyến thực sự rút Pod, và chỉ ra bằng chứng tiến trình dừng đúng cách. Các giá trị probe và grace period phải gắn với phiên bản, môi trường và số đo đã ghi nhận để lần thay đổi tiếp theo vẫn có cơ sở.
