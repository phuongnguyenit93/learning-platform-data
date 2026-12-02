# Phân biệt tiến trình chính và các thành phần hỗ trợ trong cùng đơn vị chạy

## 1. Một workload có thể gồm nhiều container

Trong Kubernetes, Pod là đơn vị nhỏ nhất được lập lịch lên node. Một Pod có thể chứa một container hoặc nhiều container cùng phối hợp để cung cấp một chức năng. Khi chỉ có một container, ứng dụng thường tự đảm nhiệm các việc cần thiết để phục vụ request. Khi có nhiều container trong cùng Pod, một container thường chạy ứng dụng chính, còn các container khác cung cấp chức năng hỗ trợ như thu thập log, proxy mạng, đồng bộ cấu hình hoặc hỗ trợ khởi tạo.

Ví dụ, một API xử lý đơn hàng có thể cần tiến trình API để nhận request và một agent để đọc log do API ghi ra rồi chuyển log tới hệ thống tập trung. Hai container có thể cùng nằm trong một Pod vì chúng có vòng đời gắn chặt với nhau, cần chia sẻ thư mục log và phải được triển khai, mở rộng, thay thế cùng nhau.

Mô hình này thường được gọi là *multi-container Pod*. Để thiết kế đúng, cần phân biệt vai trò của tiến trình chính với các thành phần hỗ trợ, hiểu ranh giới chia sẻ giữa các container và xác định cách chúng ảnh hưởng đến trạng thái, tài nguyên và vòng đời của Pod.

## 2. Pod là đơn vị chạy chung, container vẫn là đơn vị tiến trình riêng

Pod gom một hoặc nhiều container vào cùng một đơn vị triển khai. Các container trong cùng Pod được đặt trên cùng node và chia sẻ một số tài nguyên ở cấp Pod:

- **Network namespace:** các container dùng chung địa chỉ IP của Pod và có thể gọi nhau qua `localhost`. Vì cùng không gian mạng, chúng cũng chia sẻ không gian cổng; hai tiến trình không thể cùng bind một địa chỉ IP/cổng giống nhau trong Pod.
- **Volume được khai báo trong Pod:** nhiều container có thể mount cùng một volume tại các đường dẫn khác nhau. Đây là cách phổ biến để chia sẻ file, socket hoặc dữ liệu tạm.
- **Vòng đời và vị trí scheduling:** Pod được lập lịch như một đơn vị. Khi Pod bị thay thế, các container trong Pod mới được tạo lại theo cấu hình của Pod.

Mỗi container vẫn có filesystem riêng từ image và các lớp ghi riêng. Một container không tự động nhìn thấy filesystem của container khác. Chúng chỉ chia sẻ dữ liệu khi cùng mount một volume hoặc sử dụng cơ chế chia sẻ được cấu hình rõ ràng. Tương tự, các container thường có PID namespace riêng; nếu Pod bật `shareProcessNamespace: true`, các container có thể nhìn thấy tiến trình của nhau qua PID namespace chung.

```mermaid
flowchart TB
    subgraph POD[Pod orders-api - một IP và một đơn vị scheduling]
        NET[Network namespace chung\nlocalhost và không gian cổng chung]
        subgraph APP[Container ứng dụng chính]
            P1[Tiến trình API]
            FS1[Filesystem của container]
        end
        subgraph SIDE[Container hỗ trợ]
            P2[Tiến trình log agent]
            FS2[Filesystem của container]
        end
        VOL[(Volume shared-logs)]
        NET --- APP
        NET --- SIDE
        APP --- VOL
        SIDE --- VOL
    end
```

Sơ đồ cho thấy hai container có filesystem riêng nhưng cùng sử dụng volume `shared-logs` và network namespace của Pod. Việc chia sẻ network không có nghĩa chúng chia sẻ toàn bộ filesystem; việc chia sẻ volume cũng không có nghĩa mọi đường dẫn trong hai container tự động đồng nhất.

## 3. Tiến trình chính và container ứng dụng

Container ứng dụng chính thường chạy tiến trình cung cấp chức năng cốt lõi của workload. Với Pod `orders-api`, đó có thể là tiến trình HTTP server nhận yêu cầu, xác thực dữ liệu, gọi dịch vụ phụ thuộc và trả kết quả.

Kubernetes không có trường API đặc biệt tên là “main container” để đánh dấu container chính. Đây là cách gọi theo kiến trúc ứng dụng. Trong manifest, container ứng dụng thường được khai báo trong `spec.containers`, cùng nhóm với các container hỗ trợ chạy liên tục. Vai trò chính hay phụ được xác định bởi thiết kế và trách nhiệm của từng tiến trình.

### 3.1. Tiến trình chính quyết định trạng thái container

Một container được tạo từ image và lệnh khởi chạy (`command`, `args`, hoặc cấu hình `ENTRYPOINT`/`CMD` trong image). Tiến trình được khởi chạy làm tiến trình chính của container, thường có PID 1 bên trong PID namespace của container.

Khi tiến trình chính kết thúc, container được xem là đã kết thúc. Kubelet xử lý trạng thái đó theo `restartPolicy` của Pod và loại workload đang quản lý. Vì vậy, ứng dụng nên chạy tiến trình phục vụ chính ở foreground. Nếu chương trình tự daemonize rồi thoát, container có thể kết thúc dù một tiến trình con vẫn còn ý định chạy.

Tiến trình PID 1 cần xử lý tín hiệu dừng phù hợp. Khi Pod được kết thúc bình thường, Kubernetes gửi tín hiệu dừng tới tiến trình chính của container (thông thường là `SIGTERM`) và chờ trong thời gian grace period. Ứng dụng nên ngừng nhận công việc mới, hoàn tất hoặc từ chối request đang xử lý, đóng kết nối và thoát trước khi hết thời gian. Nếu tiến trình không kết thúc đúng hạn, nó có thể bị buộc dừng bằng `SIGKILL`.

Nếu dùng shell wrapper để khởi chạy ứng dụng, cần bảo đảm tín hiệu được chuyển tiếp tới tiến trình ứng dụng. Ví dụ, `exec` trong shell thay thế shell bằng chương trình đích, giúp chương trình trở thành tiến trình chính dễ quản lý hơn:

```sh
#!/bin/sh
set -e
exec /app/orders-api --config /etc/orders/config.yaml
```

### 3.2. Một container nên có một trách nhiệm chính

Một nguyên tắc thiết kế phổ biến là đóng gói một trách nhiệm chính trong mỗi container. Điều này giúp vòng đời tiến trình rõ ràng, log dễ phân loại, probe phản ánh đúng chức năng và tài nguyên có thể được cấp theo từng thành phần.

Chạy nhiều daemon không liên quan trong cùng container thường buộc phải thêm process supervisor, script khởi động và logic quản lý tiến trình con. Khi một tiến trình phụ bị lỗi, tiến trình chính có thể vẫn chạy nhưng chức năng hỗ trợ đã mất; ngược lại, một tiến trình phụ có thể giữ container sống dù ứng dụng chính đã chết. Nếu những tiến trình đó có vòng đời, nhu cầu mở rộng hoặc yêu cầu tài nguyên khác nhau, nên cân nhắc tách chúng thành các container riêng hoặc workload riêng.

Nguyên tắc một trách nhiệm chính không cấm ứng dụng tạo worker hoặc tiến trình con nội bộ. Điều quan trọng là tiến trình chính có thể giám sát và quản lý các thành phần con thuộc cùng một ứng dụng, đồng thời phản ánh tình trạng tổng thể qua exit code, probe và log.

## 4. Các thành phần hỗ trợ thường gặp

Container hỗ trợ thường chạy cùng Pod với ứng dụng chính để cung cấp một chức năng bổ trợ. Một số mẫu phổ biến:

| Mẫu hỗ trợ | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| Sidecar | Bổ sung chức năng cho container ứng dụng, thường chia sẻ volume hoặc network | Log agent, proxy, agent thu thập metric |
| Adapter | Chuẩn hóa đầu ra hoặc giao diện của ứng dụng để hệ thống khác sử dụng | Chuyển log dạng riêng sang định dạng chung |
| Ambassador | Làm trung gian cho kết nối đi hoặc đến, che giấu chi tiết endpoint hay chính sách kết nối | Proxy kết nối tới dịch vụ bên ngoài |
| Init container | Chuẩn bị điều kiện trước khi container ứng dụng bắt đầu | Tạo thư mục, tải dữ liệu cấu hình, kiểm tra điều kiện phụ thuộc |

Adapter và ambassador thường được xem là các biến thể của mẫu sidecar. Đây là mẫu thiết kế, không phải các loại tài nguyên Kubernetes riêng biệt. Kubernetes cung cấp cơ chế container trong Pod, volume, network và lifecycle để triển khai chúng.

### 4.1. Sidecar: thành phần chạy cùng ứng dụng

Sidecar là container hỗ trợ được đặt trong cùng Pod với container ứng dụng. Nó thường chạy trong suốt thời gian Pod phục vụ workload và được tạo, lập lịch, thay thế cùng Pod.

Ví dụ về sidecar:

- Agent đọc file log do ứng dụng ghi vào volume chung và gửi tới hệ thống log tập trung.
- Proxy nhận hoặc chuyển tiếp traffic để áp dụng xác thực, mã hóa hoặc telemetry.
- Agent đồng bộ chứng chỉ hoặc cấu hình vào volume mà ứng dụng mount.
- Thành phần thu thập metric hoặc cung cấp endpoint hỗ trợ quan sát.

Sidecar phù hợp khi thành phần hỗ trợ cần đi cùng một replica ứng dụng, chia sẻ dữ liệu cục bộ hoặc có tương tác chặt chẽ qua localhost. Khi Deployment tăng từ ba lên sáu replica, mỗi Pod mới cũng tạo một sidecar tương ứng. Điều này giữ số agent gắn với số bản ứng dụng, nhưng cũng làm tăng tổng tài nguyên tiêu thụ.

Với các sidecar thông thường khai báo trong `spec.containers`, không có bảo đảm container sidecar sẽ khởi động trước container ứng dụng; các container ứng dụng có thể được khởi chạy gần như đồng thời. Nếu ứng dụng bắt buộc cần một điều kiện được chuẩn bị trước, hãy dùng init container hoặc native sidecar với cơ chế khởi động phù hợp thay vì dựa vào thứ tự liệt kê trong `spec.containers`.

Sidecar không nên trở thành nơi chạy một dịch vụ độc lập cần mở rộng hoặc triển khai theo nhịp riêng. Nếu một thành phần cần số replica khác ứng dụng chính, cần cập nhật độc lập, hoặc có thể hoạt động mà không cần Pod ứng dụng, một Deployment riêng cùng Service thường phù hợp hơn.

### 4.2. Init container: chuẩn bị trước khi ứng dụng chạy

Init container được khai báo trong `spec.initContainers`. Các init container thông thường chạy lần lượt theo thứ tự khai báo; container sau chỉ bắt đầu khi container trước hoàn tất thành công. Chúng thích hợp cho tác vụ cần hoàn thành trước khi ứng dụng khởi chạy, chẳng hạn tạo cấu trúc thư mục, chuẩn bị file cấu hình hoặc kiểm tra điều kiện ban đầu.

Init container không phải tiến trình phục vụ request. Khi hoàn tất, nó kết thúc; container ứng dụng trong `spec.containers` mới bắt đầu. Nếu init container thất bại, kubelet xử lý retry theo chính sách của Pod và ứng dụng chưa được khởi chạy.

Kubernetes cũng hỗ trợ **native sidecar** bằng cách khai báo một init container có `restartPolicy: Always`. Loại sidecar này được khởi chạy ở giai đoạn init nhưng tiếp tục chạy cùng ứng dụng. Nó có thể giúp kiểm soát thứ tự khởi động và kết thúc của thành phần hỗ trợ. Khả năng sử dụng phụ thuộc phiên bản Kubernetes của cluster; cần kiểm tra phiên bản và API được hỗ trợ trước khi áp dụng.

### 4.3. Container hỗ trợ chạy lâu dài khác init container

Một container trong `spec.containers` thường chạy đồng thời với các container ứng dụng khác và được quản lý trong suốt vòng đời Pod. Một init container thông thường chạy đến khi hoàn tất rồi kết thúc. Hai loại này phục vụ hai thời điểm khác nhau:

| Đặc điểm | Init container thông thường | Container ứng dụng / sidecar thông thường |
| --- | --- | --- |
| Thời điểm chạy | Trước khi container ứng dụng bắt đầu | Trong giai đoạn Pod chạy ứng dụng |
| Số lần chạy | Theo thứ tự init; có thể được chạy lại khi cần | Kubelet duy trì theo restart policy của Pod |
| Kết quả mong muốn | Hoàn tất thành công | Tiếp tục chạy và thực hiện chức năng |
| Trường khai báo | `spec.initContainers` | `spec.containers` |
| Ví dụ | Tạo file cấu hình, chuẩn bị thư mục | API server, log agent, proxy |

Native sidecar là trường hợp đặc biệt của init container: khai báo trong `spec.initContainers` nhưng có `restartPolicy: Always` để tiếp tục chạy sau giai đoạn khởi tạo. Không nên nhầm native sidecar với init container chạy đến khi hoàn tất.

## 5. Ví dụ: API chính và log agent sidecar

Giả sử `orders-api` ghi log dạng file vào `/var/log/orders`. Một log agent đọc file đó và chuyển log tới hệ thống tập trung. Hai container cần truy cập cùng dữ liệu log, nhưng mỗi container có image và tiến trình riêng.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
  labels:
    app.kubernetes.io/name: orders-api
spec:
  volumes:
    - name: shared-logs
      emptyDir: {}
  initContainers:
    - name: prepare-log-dir
      image: busybox:1.36
      command:
        - sh
        - -c
        - mkdir -p /var/log/orders
      volumeMounts:
        - name: shared-logs
          mountPath: /var/log/orders
  containers:
    - name: api
      image: registry.example.com/orders-api:1.4.0
      ports:
        - name: http
          containerPort: 8080
      volumeMounts:
        - name: shared-logs
          mountPath: /var/log/orders
      readinessProbe:
        httpGet:
          path: /ready
          port: http
        periodSeconds: 5
      resources:
        requests:
          cpu: 250m
          memory: 256Mi
        limits:
          cpu: "1"
          memory: 512Mi
    - name: log-agent
      image: registry.example.com/log-agent:1.0.0
      args:
        - --input=/var/log/orders
      volumeMounts:
        - name: shared-logs
          mountPath: /var/log/orders
          readOnly: true
      resources:
        requests:
          cpu: 50m
          memory: 64Mi
        limits:
          cpu: 200m
          memory: 128Mi
```

Trong ví dụ:

1. `prepare-log-dir` là init container. Nó mount volume `shared-logs`, tạo thư mục log rồi kết thúc.
2. `api` là container ứng dụng chính. Nó mount volume để ghi log và cung cấp HTTP endpoint.
3. `log-agent` là sidecar. Nó mount cùng volume ở chế độ chỉ đọc và theo dõi log do API ghi ra.
4. Hai container có thể giao tiếp qua localhost nếu cần, nhưng ví dụ này dùng volume để trao đổi file.
5. Mỗi container có resource requests/limits riêng. Sidecar tiêu thụ tài nguyên của node và cần được tính vào ngân sách của Pod.

Manifest giả định image API thực sự ghi log vào đường dẫn được mount và log agent hiểu định dạng file đó. Trong triển khai thật, cần xác định quyền sở hữu file, UID/GID, quyền đọc, rotation, giới hạn dung lượng volume và cách agent xử lý file đang được ghi. `emptyDir` tồn tại theo vòng đời Pod; dữ liệu trong volume sẽ mất khi Pod bị xóa khỏi node, vì vậy không dùng nó làm nơi lưu trữ dữ liệu nghiệp vụ cần bền vững.

## 6. Cách các container phối hợp trong cùng Pod

### 6.1. Giao tiếp qua localhost

Vì các container trong cùng Pod dùng chung network namespace, ứng dụng có thể gọi sidecar qua `localhost` mà không cần Service. Ví dụ, proxy sidecar có thể lắng nghe cổng `15001`, còn ứng dụng gửi request qua cổng đó. Cần bảo đảm các tiến trình không tranh cùng một cổng; `containerPort` chỉ mô tả cổng trong cấu hình, nó không tạo một network namespace riêng cho container.

Giao tiếp localhost thích hợp cho thành phần có vòng đời gắn với Pod. Nếu cần gọi dịch vụ từ các Pod khác, nên dùng Service hoặc cơ chế discovery phù hợp thay vì giả định localhost có thể truy cập xuyên Pod.

### 6.2. Chia sẻ dữ liệu qua volume

Volume giúp các container trao đổi file hoặc dữ liệu cục bộ. Một volume có thể được mount tại đường dẫn khác nhau trong từng container. Ví dụ, ứng dụng mount tại `/var/log/orders`, còn agent mount tại `/input` nếu cấu hình agent yêu cầu.

Khi chia sẻ volume, cần quyết định rõ container nào được ghi và container nào chỉ đọc. Nếu cả hai cùng ghi một file, phải có giao thức đồng bộ để tránh ghi đè hoặc dữ liệu không nhất quán. Với volume dạng `emptyDir`, dữ liệu có vòng đời gắn với Pod; với PVC, dữ liệu có thể tồn tại qua lần thay thế Pod tùy loại storage và cách sử dụng.

### 6.3. Chia sẻ PID namespace khi thật sự cần

Mặc định, các container thường có PID namespace riêng nên tiến trình trong container này không nhìn thấy tiến trình của container khác theo cách thông thường. Có thể đặt `shareProcessNamespace: true` ở cấp Pod để các container nhìn thấy tiến trình của nhau. Khả năng này hữu ích cho một số công cụ giám sát hoặc gỡ lỗi, nhưng cũng làm thay đổi ranh giới quan sát tiến trình. Chỉ bật khi có nhu cầu rõ ràng và đã đánh giá tác động bảo mật.

## 7. Vòng đời và xử lý lỗi của nhiều container

Pod là đơn vị vòng đời chung, nhưng trạng thái từng container được theo dõi riêng. Một container có thể bị khởi động lại trong khi container còn lại tiếp tục chạy. Ví dụ, log agent lỗi có thể được kubelet khởi động lại theo `restartPolicy`, trong khi API vẫn chạy.

### 7.1. Restart policy áp dụng ở cấp Pod

Pod có trường `spec.restartPolicy` với các giá trị:

| Giá trị | Hành vi khái quát |
| --- | --- |
| `Always` | Kubelet khởi động lại container đã kết thúc, bất kể exit code |
| `OnFailure` | Khởi động lại container khi kết thúc với exit code khác 0 |
| `Never` | Không khởi động lại container đã kết thúc |

Đối với Pod thông thường, mặc định là `Always`. Chính sách ở cấp Pod điều khiển hành vi restart của các container ứng dụng và init container thông thường; native sidecar có thể khai báo `restartPolicy: Always` riêng. Chính sách này không có nghĩa tất cả container phải kết thúc rồi mới khởi động lại cùng nhau. Kubelet có thể khởi động lại riêng container lỗi. Với workload do Deployment quản lý, Pod thường dùng `Always`; các tác vụ hoàn thành như Job có thể dùng chính sách khác.

Nếu container ứng dụng chính liên tục thoát, kubelet có thể đưa container vào chu kỳ restart và trạng thái quan sát có thể hiển thị `CrashLoopBackOff`. Nếu sidecar lỗi, sidecar có thể restart độc lập. Tuy nhiên, Pod có thể bị đánh dấu NotReady nếu một container không đạt readiness hoặc có điều kiện readiness khác chưa thỏa mãn.

### 7.2. Readiness, liveness và startup probe

Probe được khai báo trên từng container, không phải một probe chung cho toàn Pod. Vì vậy, cần chọn probe theo trách nhiệm của từng tiến trình:

- **Readiness probe:** xác định container đã sẵn sàng nhận công việc hay chưa. Nếu container ứng dụng chưa sẵn sàng, EndpointSlice có thể vẫn ghi nhận endpoint với `ready: false`, nhưng luồng traffic thông thường của Service sẽ không chọn endpoint đó để phục vụ.
- **Liveness probe:** phát hiện tiến trình bị kẹt hoặc không thể tự phục hồi; khi thất bại liên tục theo ngưỡng cấu hình, kubelet khởi động lại container đó.
- **Startup probe:** dành cho ứng dụng khởi động chậm; khi chưa thành công, nó trì hoãn việc thực thi liveness và readiness probe theo cấu hình.

Ví dụ, API cần readiness probe kiểm tra endpoint `/ready`. Log agent có thể có probe riêng nếu agent cung cấp endpoint health. Không nên dùng probe của sidecar để thay thế kiểm tra nghiệp vụ của API; hai tiến trình có thể có trạng thái khác nhau.

Pod được xem là Ready khi các container liên quan đều đáp ứng điều kiện sẵn sàng và các readiness gate khác (nếu có) được thỏa mãn. Do đó, một sidecar có readiness probe thất bại có thể làm Pod không Ready dù API vẫn xử lý request nội bộ. Đây là lý do probe của thành phần hỗ trợ phải phản ánh đúng mức độ cần thiết của nó đối với khả năng phục vụ.

### 7.3. Kết thúc Pod và thứ tự dừng container

Khi Pod bị xóa hoặc cần thay thế, kubelet thực hiện quá trình kết thúc trong grace period. Các container đang chạy nhận tín hiệu dừng và có thể thực thi `preStop` hook nếu được cấu hình. Ứng dụng chính cần dừng nhận request mới và hoàn tất công việc trong thời gian cho phép.

Với các sidecar thông thường khai báo trong `spec.containers`, không nên dựa vào một thứ tự kết thúc cố định giữa các container. Nếu sidecar phải tiếp tục chạy cho tới khi ứng dụng chính dừng, có thể xem xét native sidecar được khai báo trong `spec.initContainers` với `restartPolicy: Always`, vì Kubernetes có cơ chế kết thúc sidecar sau các container ứng dụng. Thứ tự và thời gian dừng vẫn bị giới hạn bởi Pod termination grace period; nếu hết thời gian, tiến trình còn lại có thể bị buộc dừng.

Với Job, sidecar chạy liên tục có thể ngăn Pod được xem là hoàn tất nếu không có cơ chế kết thúc phù hợp. Native sidecar hỗ trợ xử lý vòng đời này trong các phiên bản Kubernetes có hỗ trợ. Cần kiểm tra khả năng tương thích của cluster trước khi dựa vào tính năng đó.

## 8. Tài nguyên và khả năng mở rộng của multi-container Pod

Mỗi container có thể khai báo resource requests và limits riêng. Scheduler cần tính đến yêu cầu tài nguyên của các container trong Pod để chọn node; sidecar không miễn phí chỉ vì nó không trực tiếp phục vụ request.

Ví dụ, nếu API yêu cầu 250m CPU và 256Mi bộ nhớ, log agent yêu cầu 50m CPU và 64Mi bộ nhớ, tổng requests của hai container chạy đồng thời là 300m CPU và 320Mi bộ nhớ. Với init container thông thường, scheduler tính yêu cầu hiệu lực của Pod theo quy tắc tài nguyên của Kubernetes: so sánh tổng yêu cầu của các container ứng dụng với yêu cầu lớn nhất của init container, sau đó cộng Pod overhead nếu có. Không cộng tất cả init container vào tổng như thể chúng chạy đồng thời. Giới hạn của từng container cũng cần được tính để tránh sidecar tiêu thụ quá mức hoặc bị thiếu tài nguyên khi tải tăng.

Khi HPA mở rộng Deployment từ ba lên sáu replica, số lượng sidecar cũng tăng theo nếu sidecar nằm trong cùng Pod template. Nếu log agent tiêu thụ 50m CPU mỗi Pod, riêng sáu agent cần tổng cộng 300m CPU theo requests. Do đó, khi sizing workload, cần tính toàn bộ container trong Pod.

Nếu sidecar xử lý công việc nặng hoặc có nhu cầu scale khác ứng dụng, việc ghép chung Pod có thể làm tài nguyên bị cấp phát không linh hoạt. Ví dụ, API cần sáu replica nhưng một log processor chỉ cần hai replica; đặt log processor trong từng Pod API sẽ tạo sáu bản agent dù nhu cầu xử lý log có thể thấp hơn. Một dịch vụ xử lý log độc lập hoặc pipeline logging ở cấp node có thể phù hợp hơn.

## 9. Quan sát và chẩn đoán từng container

Vì mỗi container có tiến trình và log riêng, khi điều tra sự cố cần chỉ rõ tên container. Một số lệnh hữu ích:

```bash
# Liệt kê Pod và trạng thái tổng quan
kubectl get pods -l app.kubernetes.io/name=orders-api

# Xem chi tiết trạng thái, container, probe và event
kubectl describe pod orders-api

# Xem log của container ứng dụng chính
kubectl logs orders-api -c api

# Xem log của sidecar
kubectl logs orders-api -c log-agent

# Xem log của lần chạy trước nếu container đã restart
kubectl logs orders-api -c log-agent --previous

# Xem trạng thái container trong Pod
kubectl get pod orders-api -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restart="}{.restartCount}{" ready="}{.ready}{" state="}{.state}{"\n"}{end}'
```

Khi Pod có nhiều container, trường `status.containerStatuses` cho biết trạng thái từng container, bao gồm `ready`, `restartCount`, `state` và `lastState`. Với init container, xem `status.initContainerStatuses`. Nếu Pod ở trạng thái `Running` nhưng không Ready, hãy xác định container nào chưa sẵn sàng thay vì kết luận toàn bộ tiến trình đều khỏe mạnh.

| Triệu chứng | Nơi cần kiểm tra trước |
| --- | --- |
| API không nhận request, sidecar vẫn chạy | Log và probe của container API; cổng lắng nghe; cấu hình ứng dụng |
| API chạy nhưng Pod NotReady | Readiness probe của từng container, readiness gate và trạng thái endpoint Service |
| Sidecar restart liên tục | Log sidecar với `--previous`, cấu hình agent, quyền đọc volume và resource limit |
| Init container chưa hoàn tất | `initContainerStatuses`, log init container và event của Pod |
| Pod bị OOMKilled | Resource limit và mức sử dụng bộ nhớ của đúng container bị kill |
| Agent không thấy file log | Tên volume, `volumeMounts`, đường dẫn mount, quyền file và cấu hình ứng dụng |
| Pod bị dừng quá lâu | `preStop`, thời gian grace period, xử lý SIGTERM và tiến trình đang chờ kết thúc |

## 10. Khi nào nên dùng nhiều container trong một Pod?

Nên đặt nhiều container trong cùng Pod khi chúng có quan hệ gắn bó chặt chẽ và cần được quản lý như một đơn vị:

- Cần cùng một địa chỉ mạng hoặc giao tiếp localhost.
- Cần chia sẻ file hoặc socket qua volume.
- Cần được lập lịch, mở rộng, thay thế và kết thúc cùng nhau.
- Có quan hệ hỗ trợ trực tiếp, chẳng hạn proxy đi cùng một instance ứng dụng hoặc agent đọc log cục bộ.

Nên tách thành Pod hoặc workload riêng khi các thành phần có thể triển khai độc lập, cần scale khác nhau, có yêu cầu tài nguyên rất khác nhau, cần chính sách sẵn sàng riêng hoặc có thể được nhiều ứng dụng dùng chung. Một cơ sở dữ liệu dùng chung cho nhiều API thường nên là dịch vụ riêng thay vì nhúng một database container vào mỗi Pod API.

| Tiêu chí | Cùng một Pod | Workload riêng |
| --- | --- | --- |
| Vòng đời | Tạo và thay thế cùng nhau | Có thể độc lập |
| Mở rộng | Scale theo số Pod chung | Scale độc lập |
| Mạng | Chia sẻ IP và localhost | Giao tiếp qua Service hoặc endpoint |
| Dữ liệu | Có thể mount cùng volume của Pod | Cần storage hoặc giao thức trao đổi riêng |
| Phù hợp | Thành phần hỗ trợ gắn chặt với một replica | Dịch vụ độc lập hoặc dùng chung giữa nhiều ứng dụng |

Không nên thêm sidecar chỉ vì muốn gom nhiều tiến trình vào một nơi. Mỗi container bổ sung làm tăng tài nguyên, bề mặt tấn công, cấu hình, log và số trạng thái cần theo dõi. Lợi ích chia sẻ mạng hoặc volume cần đủ lớn để bù cho chi phí vận hành đó.

## 11. Các lỗi thiết kế thường gặp

1. **Đặt nhiều daemon không liên quan trong một container:** khó xác định tiến trình nào lỗi và khó quản lý shutdown. Hãy tách các trách nhiệm có vòng đời độc lập thành container hoặc workload riêng.
2. **Sidecar không có giới hạn tài nguyên:** agent có thể chiếm CPU hoặc bộ nhớ của ứng dụng. Hãy đặt requests/limits dựa trên tải thực tế và theo dõi mức sử dụng.
3. **Probe kiểm tra sai thành phần:** probe của agent thành công không chứng minh API sẵn sàng. Khai báo probe theo trách nhiệm của từng container.
4. **Sidecar không dừng đúng cách:** tiến trình hỗ trợ có thể giữ Pod trong quá trình kết thúc hoặc làm Job không hoàn tất. Thiết kế xử lý SIGTERM và chọn loại sidecar phù hợp.
5. **Chia sẻ volume không có quy ước:** nhiều container ghi cùng file có thể gây hỏng hoặc mất log. Xác định writer, reader, quyền mount và cơ chế rotation.
6. **Giả định filesystem được chia sẻ tự động:** container có filesystem riêng; phải khai báo và mount volume để trao đổi file.
7. **Dùng sidecar cho dịch vụ cần scale độc lập:** số agent bị buộc theo số Pod ứng dụng. Tách thành workload riêng nếu nhu cầu tài nguyên hoặc số replica khác nhau.
8. **Không chỉ rõ container khi xem log:** lệnh `kubectl logs` có thể chọn container mặc định hoặc yêu cầu tên container trong Pod nhiều container. Dùng `-c` để tránh đọc nhầm log.

## 12. Câu hỏi tự kiểm tra

1. Pod chia sẻ những tài nguyên nào giữa các container? Filesystem có được chia sẻ tự động không?
2. Vì sao tiến trình chính của container cần chạy ở foreground và xử lý SIGTERM?
3. Sidecar khác init container thông thường ở thời điểm chạy và mục tiêu kết thúc như thế nào?
4. Khi sidecar restart, container ứng dụng chính có nhất thiết phải restart theo không?
5. Vì sao readiness probe của sidecar có thể ảnh hưởng trạng thái Ready của Pod?
6. Nếu một Deployment tăng số replica, tài nguyên dành cho sidecar thay đổi ra sao?
7. Khi nào nên tách một thành phần hỗ trợ thành Deployment riêng?
8. Những lệnh nào giúp xem log của từng container và log của lần chạy trước?

Việc phân chia tiến trình chính và thành phần hỗ trợ theo đúng ranh giới container giúp workload có vòng đời dễ dự đoán. Pod là đơn vị kết hợp các container cần phối hợp chặt chẽ; mỗi container giữ trách nhiệm tiến trình riêng, còn network, volume và cơ chế lifecycle của Pod tạo điều kiện để chúng cùng thực hiện một chức năng hoàn chỉnh.
