# Quản lý danh tính ổn định cho các bản sao có vai trò riêng

## 1. Vì sao một số workload cần danh tính ổn định?

Với một ứng dụng stateless, các bản sao thường có thể thay thế cho nhau. Nếu một Pod bị xóa, Deployment tạo Pod mới; Pod mới có tên và địa chỉ IP khác nhưng vẫn thực hiện cùng chức năng. Client không cần biết bản sao cụ thể nào đang xử lý request vì Service cung cấp điểm truy cập chung.

Một số ứng dụng có trạng thái lại cần nhận diện từng bản sao qua nhiều lần khởi động. Ví dụ, một cụm cơ sở dữ liệu phân tán có ba thành viên; mỗi thành viên giữ một phần dữ liệu hoặc tham gia một nhóm đồng thuận. Một hệ thống lưu trữ phân tán có thể cần các node với định danh thành viên riêng. Một cụm message broker có thể cần địa chỉ ổn định để các node tìm và trao đổi metadata với nhau.

Trong các trường hợp này, việc tạo một Pod mới với tên và IP hoàn toàn khác có thể làm ứng dụng khó nhận diện thành viên cũ, khó gắn lại dữ liệu hoặc khó duy trì cấu hình theo từng replica. Kubernetes cung cấp **StatefulSet** để quản lý các Pod cần danh tính ổn định và, khi cần, lưu trữ riêng cho từng bản sao.

Danh tính ổn định giúp một replica được nhận diện nhất quán qua lần Pod bị thay thế. Nó không có nghĩa Pod giữ nguyên UID, IP hoặc luôn chạy trên cùng node. Những thuộc tính này có thể thay đổi trong vòng đời vận hành.

## 2. Những thành phần tạo nên danh tính của một replica

Với StatefulSet, danh tính của mỗi Pod được xây dựng từ một ordinal (số thứ tự) gắn với tên StatefulSet. Theo mặc định, ordinal bắt đầu từ `0`:

```text
ledger-peer-0
ledger-peer-1
ledger-peer-2
```

Mỗi Pod có một số thuộc tính quan trọng:

| Thuộc tính | Có ổn định qua lần tạo lại Pod? | Ý nghĩa |
| --- | --- | --- |
| Tên Pod theo ordinal | Có, trong cùng StatefulSet và ordinal | Nhận diện replica, ví dụ `ledger-peer-1` |
| Ordinal | Có | Vị trí logic của replica trong StatefulSet |
| DNS riêng của Pod qua headless Service | Có về tên; địa chỉ phân giải có thể thay đổi | Giúp thành viên khác tìm đúng replica bằng tên |
| PVC được tạo từ `volumeClaimTemplates` | Có, theo tên claim gắn với ordinal, nếu chính sách giữ claim cho phép | Gắn lại vùng lưu trữ của replica khi Pod được tạo lại |
| Pod UID | Không | Định danh duy nhất của một lần tạo Pod |
| Pod IP | Không | Địa chỉ mạng có thể đổi khi Pod được lập lịch lại |
| Node đang chạy | Không | Pod có thể chuyển sang node khác khi được thay thế |

Có thể xem danh tính logic của một replica là tổ hợp tên StatefulSet và ordinal. DNS và PVC cung cấp các liên kết mạng, lưu trữ tương ứng. UID, IP và node là thuộc tính của lần chạy hiện tại, không nên dùng làm định danh thành viên lâu dài.

## 3. StatefulSet quản lý danh tính ổn định như thế nào?

StatefulSet là workload controller trong API `apps/v1`, phù hợp với ứng dụng cần một hoặc nhiều đặc tính sau:

- Tên Pod ổn định và có thứ tự.
- Định danh mạng ổn định cho từng Pod.
- Volume riêng gắn với từng ordinal.
- Quy trình tạo, xóa hoặc cập nhật Pod có thứ tự.

Nếu StatefulSet tên `ledger-peer` có ba replica, Kubernetes tạo các Pod `ledger-peer-0`, `ledger-peer-1` và `ledger-peer-2`. Khi Pod `ledger-peer-1` bị xóa, controller tạo Pod thay thế cùng tên và ordinal. Pod mới có UID và IP mới, nhưng tên logic vẫn là `ledger-peer-1`.

StatefulSet cần một **governing Service** (Service quản lý miền DNS của StatefulSet), thường là một headless Service. Trường `spec.serviceName` của StatefulSet tham chiếu tới Service này. `volumeClaimTemplates` có thể được dùng để tạo một PVC riêng cho mỗi Pod.

```mermaid
flowchart TB
    STS[StatefulSet ledger-peer\nreplicas: 3]
    SVC[Headless Service\nledger-peer]
    STS --> P0[Pod ledger-peer-0]
    STS --> P1[Pod ledger-peer-1]
    STS --> P2[Pod ledger-peer-2]
    SVC -. DNS domain .-> P0
    SVC -. DNS domain .-> P1
    SVC -. DNS domain .-> P2
    P0 --> V0[(PVC data-ledger-peer-0)]
    P1 --> V1[(PVC data-ledger-peer-1)]
    P2 --> V2[(PVC data-ledger-peer-2)]
```

Sơ đồ minh họa quan hệ logic: StatefulSet quản lý các Pod theo ordinal; headless Service tạo miền DNS cho nhóm; mỗi Pod có thể được gắn với PVC riêng. Các Pod có thể chạy trên những node khác nhau và volume được gắn theo khả năng của hệ thống lưu trữ.

## 4. Headless Service cung cấp danh tính mạng ổn định

### 4.1. ClusterIP thông thường và headless Service

Một Service thông thường thường cấp ClusterIP làm địa chỉ ảo chung. Client gọi Service và cơ chế mạng của cluster chuyển kết nối tới một endpoint phù hợp. Cách này hữu ích khi các replica có thể thay thế cho nhau.

Headless Service được khai báo với `clusterIP: None`. Nó không cấp một ClusterIP ảo để cân bằng kết nối. Thay vào đó, DNS có thể trả về các địa chỉ Pod thuộc Service. Cách này cho phép ứng dụng khám phá từng replica riêng biệt.

Ví dụ Service tên `ledger-peer` trong namespace `default` tạo miền DNS cho các Pod thuộc nhóm:

```text
ledger-peer.default.svc.cluster.local
```

Một Pod có tên `ledger-peer-1` có thể được truy cập qua DNS dạng:

```text
ledger-peer-1.ledger-peer.default.svc.cluster.local
```

Tên DNS này giữ nguyên qua lần Pod được tạo lại, trong khi địa chỉ IP mà DNS phân giải tới có thể thay đổi. Ứng dụng nên dùng DNS để tìm thành viên và không ghi cứng IP của Pod.

### 4.2. DNS và trạng thái sẵn sàng

Với headless Service có selector, EndpointSlice controller theo dõi các Pod phù hợp. Theo mặc định, DNS thường chỉ công bố endpoint sẵn sàng. Nếu ứng dụng cần khám phá các peer ngay cả khi chúng chưa Ready để thực hiện bootstrap hoặc hình thành cụm, có thể cân nhắc `publishNotReadyAddresses: true`.

Thiết lập này thay đổi hành vi công bố endpoint; nó không chứng minh ứng dụng đã sẵn sàng phục vụ request. Khi bật, client có thể phân giải được địa chỉ của Pod chưa Ready. Ứng dụng phải tự xử lý kết nối thất bại, retry và trạng thái khởi tạo. Không nên bật tùy tiện cho Service phục vụ traffic người dùng.

Headless Service có thể cung cấp bản ghi A/AAAA cho từng Pod và bản ghi SRV khi các port được đặt tên. DNS caching có thể khiến client tạm thời giữ địa chỉ cũ sau khi Pod chuyển node hoặc được tạo lại. Client cần có cơ chế phân giải lại, timeout và retry phù hợp.

### 4.3. Ví dụ headless Service

```yaml
apiVersion: v1
kind: Service
metadata:
  name: ledger-peer
spec:
  clusterIP: None
  selector:
    app: ledger-peer
  ports:
    - name: peer
      port: 7000
      targetPort: peer
```

Service này chọn Pod có label `app: ledger-peer`, không cấp ClusterIP và công bố miền DNS cho các endpoint phù hợp. Trường `port` có tên `peer` giúp DNS SRV và cấu hình ứng dụng tham chiếu cổng theo tên khi cần.

## 5. PVC riêng cho từng replica

Danh tính ổn định thường đi cùng dữ liệu riêng cho mỗi thành viên. StatefulSet hỗ trợ `volumeClaimTemplates`: controller tạo một PersistentVolumeClaim cho từng Pod theo ordinal. PVC có tên dựa trên tên template, tên StatefulSet và ordinal.

Với template tên `data` và StatefulSet `ledger-peer`, các claim thường có dạng:

```text
data-ledger-peer-0
data-ledger-peer-1
data-ledger-peer-2
```

Khi Pod `ledger-peer-1` bị xóa và tạo lại, StatefulSet gắn lại claim `data-ledger-peer-1` cho Pod mới. Nhờ đó, replica có thể tiếp tục sử dụng vùng dữ liệu được cấp cho ordinal của nó, dù UID và IP đã thay đổi.

PVC là yêu cầu lưu trữ; PV và StorageClass cùng CSI driver cung cấp cách cấp phát và gắn volume thực tế. StatefulSet không tự sao chép dữ liệu giữa các PVC và không tự bảo đảm dữ liệu có bản sao dự phòng. Mỗi replica có volume riêng không đồng nghĩa cụm đã có replication hoặc backup.

Ví dụ phần khai báo volume:

```yaml
volumeClaimTemplates:
  - metadata:
      name: data
    spec:
      accessModes:
        - ReadWriteOnce
      resources:
        requests:
          storage: 20Gi
```

StorageClass mặc định của cluster sẽ được dùng nếu có và nếu không chỉ định `storageClassName`. Trong môi trường thực tế, cần chọn StorageClass, loại đĩa, hiệu năng IOPS/throughput, topology và chính sách backup phù hợp với ứng dụng.

## 6. Ordinal ổn định không tự quyết định vai trò nghiệp vụ

Ordinal giúp mỗi replica có một vị trí logic ổn định. Ứng dụng có thể dùng ordinal để gán cấu hình riêng, ví dụ thành viên `0` làm seed node ban đầu hoặc mỗi ordinal sở hữu một shard cố định. Tuy nhiên, Kubernetes không tự hiểu `ledger-peer-0` là leader, `ledger-peer-1` là follower hay `ledger-peer-2` là standby.

Có hai cách tổ chức vai trò thường gặp:

### 6.1. Vai trò gắn với vị trí cố định

Một số hệ thống phân chia công việc theo ordinal. Ví dụ, ba replica quản lý ba shard khác nhau; `ledger-peer-0` chịu trách nhiệm shard A, `ledger-peer-1` shard B và `ledger-peer-2` shard C. Ứng dụng có thể suy ra cấu hình từ ordinal hoặc tải cấu hình thành viên tương ứng.

Khi dùng cách này, cần xác định điều gì xảy ra nếu một ordinal không hoạt động. Các shard có cần chuyển sang replica khác không? Dữ liệu có được sao chép không? Việc scale từ ba lên bốn replica có tạo thêm shard hay thay đổi phân vùng hiện tại không? Đây là quyết định của thiết kế ứng dụng và giao thức dữ liệu, không phải chức năng tự động của StatefulSet.

### 6.2. Vai trò động như leader và follower

Trong hệ thống đồng thuận hoặc cơ sở dữ liệu có leader, vai trò thường thay đổi theo trạng thái cụm. Một replica có thể là leader ở thời điểm này và trở thành follower sau khi election tiếp theo diễn ra. Ứng dụng cần giao thức leader election, consensus hoặc cơ chế điều phối riêng để quyết định vai trò.

Không nên mặc định ordinal thấp nhất luôn là leader. Pod `ledger-peer-0` có thể được tạo đầu tiên nhưng vẫn bị lỗi, mất kết nối hoặc không đủ điều kiện lãnh đạo. Việc chọn leader cần dựa trên trạng thái và thuật toán của ứng dụng, có xử lý split-brain và fencing nếu hệ thống yêu cầu.

| Khái niệm | StatefulSet cung cấp? | Ứng dụng cần tự đảm nhiệm? |
| --- | --- | --- |
| Tên Pod và ordinal ổn định | Có | Không |
| DNS riêng cho từng Pod qua headless Service | Cung cấp cơ chế cùng cấu hình Service | Phân giải và xử lý lỗi kết nối |
| PVC riêng theo ordinal | Có thể tạo qua `volumeClaimTemplates` | Định dạng dữ liệu, đồng bộ và phục hồi |
| Vai trò shard cố định theo ordinal | Không | Có, nếu kiến trúc sử dụng |
| Bầu chọn leader/follower | Không | Có |
| Replication và consistency của dữ liệu | Không | Có |
| Backup và phục hồi nghiệp vụ | Không | Có, kết hợp hệ thống lưu trữ |

## 7. Vòng đời có thứ tự của StatefulSet

StatefulSet hỗ trợ cách tạo và xóa Pod theo thứ tự. Chính sách mặc định là `OrderedReady`:

- Khi tạo hoặc scale up, Pod được tạo theo ordinal tăng dần, bắt đầu từ ordinal thấp nhất còn thiếu.
- Controller chờ Pod trước đạt trạng thái Ready trước khi tạo Pod tiếp theo.
- Khi scale down hoặc xóa StatefulSet, Pod được kết thúc theo thứ tự ordinal giảm dần.

Chính sách này phù hợp với ứng dụng cần bootstrap có thứ tự, ví dụ thành viên đầu tiên khởi tạo metadata cụm rồi các thành viên tiếp theo tham gia. Tuy nhiên, nó có thể làm quá trình khởi tạo bị chặn nếu Pod đầu tiên không bao giờ Ready.

Nếu readiness của một Pod phụ thuộc vào việc tất cả peer khác đã chạy, `OrderedReady` có thể tạo deadlock: Pod ordinal 0 chờ peer 1 và 2, nhưng controller chưa tạo peer 1 và 2 vì Pod 0 chưa Ready. Trong trường hợp này, cần thiết kế readiness phản ánh đúng khả năng phục vụ ở giai đoạn bootstrap, hoặc cân nhắc `podManagementPolicy: Parallel` nếu ứng dụng có thể tự phối hợp khởi tạo các peer đồng thời.

`Parallel` cho phép tạo hoặc xóa các Pod mà không chờ thứ tự Ready như `OrderedReady`. Nó không loại bỏ yêu cầu ứng dụng phải xử lý peer chưa tồn tại, kết nối thất bại và khởi tạo đồng thời. Chính sách này ảnh hưởng đến hành vi tạo/xóa Pod; cập nhật rolling update của StatefulSet vẫn có quy tắc riêng.

## 8. Cập nhật StatefulSet và duy trì danh tính

StatefulSet hỗ trợ chiến lược cập nhật:

- **RollingUpdate:** cập nhật Pod theo thứ tự ordinal giảm dần, thường bắt đầu từ ordinal cao nhất. Controller chờ Pod mới Ready trước khi tiếp tục cập nhật Pod tiếp theo.
- **OnDelete:** thay đổi Pod template không tự thay thế các Pod hiện có; Pod chỉ được cập nhật khi bị xóa và StatefulSet tạo lại.

Với `RollingUpdate`, trường `partition` có thể giới hạn ordinal nào được cập nhật. Ví dụ, đặt partition bằng `2` có thể giữ các Pod có ordinal nhỏ hơn 2 ở phiên bản cũ và chỉ cập nhật Pod có ordinal từ 2 trở lên. Cơ chế này hữu ích để thử phiên bản mới trên một thành viên trước khi cập nhật phần còn lại.

Khi Pod được thay thế trong rollout, tên và ordinal vẫn giữ nguyên; UID và IP thay đổi. Nếu PVC được giữ lại, Pod mới tiếp tục mount volume tương ứng. Điều này duy trì danh tính thành viên, nhưng ứng dụng vẫn cần hỗ trợ tương thích dữ liệu giữa phiên bản cũ và mới, đặc biệt khi thay đổi schema hoặc giao thức replication.

Một rollout bị chặn vì Pod mới không Ready có thể làm các ordinal còn lại chưa được cập nhật. Cần xem trạng thái StatefulSet, Pod condition, readiness probe, event, log ứng dụng và khả năng mount PVC. Không nên xóa PVC để “làm sạch” lỗi rollout nếu chưa xác định dữ liệu có thể bị mất hay không.

## 9. Ví dụ hoàn chỉnh: cụm ba thành viên

Ví dụ dưới đây minh họa ba replica có danh tính mạng và volume riêng. Ứng dụng nhận tên Pod và namespace qua Downward API để tự cấu hình danh tính thành viên.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: ledger-peer
spec:
  clusterIP: None
  selector:
    app: ledger-peer
  ports:
    - name: peer
      port: 7000
      targetPort: peer
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ledger-peer
spec:
  serviceName: ledger-peer
  replicas: 3
  selector:
    matchLabels:
      app: ledger-peer
  template:
    metadata:
      labels:
        app: ledger-peer
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: node
          image: registry.example.com/ledger-node:1.0.0
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
          args:
            - --member-name=$(POD_NAME)
            - --listen-port=7000
          ports:
            - name: peer
              containerPort: 7000
          volumeMounts:
            - name: data
              mountPath: /var/lib/ledger
          readinessProbe:
            tcpSocket:
              port: peer
            periodSeconds: 5
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        resources:
          requests:
            storage: 20Gi
```

Các điểm cần chú ý:

1. Service `ledger-peer` là headless vì có `clusterIP: None`.
2. `serviceName` trong StatefulSet tham chiếu tới Service đó để tạo miền DNS ổn định.
3. Selector của StatefulSet khớp với label trong Pod template.
4. Mỗi Pod nhận tên riêng qua biến `POD_NAME`, ví dụ `ledger-peer-0`.
5. `volumeClaimTemplates` tạo claim riêng cho từng ordinal; dữ liệu của replica không dùng chung một PVC.
6. Readiness probe trong ví dụ chỉ kiểm tra cổng TCP có mở. Với ứng dụng thực tế, nên dùng health endpoint hoặc probe phản ánh đúng khả năng tham gia cụm; mở cổng chưa chắc đã đồng nghĩa dữ liệu đã đồng bộ hay peer đã sẵn sàng phục vụ.

Manifest giả định image của ứng dụng hiểu các tham số được truyền và có thể khởi động một thành viên bằng tên ổn định. Trong môi trường thật, cần bổ sung cấu hình bootstrap, bảo mật kết nối peer, giới hạn tài nguyên, StorageClass phù hợp, backup và cơ chế khôi phục dữ liệu. Không nên dùng ví dụ này như một cấu hình production hoàn chỉnh.

## 10. Quan sát và kiểm tra danh tính từng replica

Một số lệnh giúp quan sát StatefulSet, Pod, PVC và DNS:

```bash
# Xem StatefulSet và các Pod theo ordinal
kubectl get statefulset ledger-peer
kubectl get pods -l app=ledger-peer -o wide

# Xem claim riêng của từng Pod
kubectl get pvc

# Xem endpoint của headless Service
kubectl get endpointslices -l kubernetes.io/service-name=ledger-peer

# Xem cấu hình và trạng thái của một replica cụ thể
kubectl describe pod ledger-peer-1

# Kiểm tra tên DNS của một Pod (cần có công cụ nslookup trong image kiểm tra)
nslookup ledger-peer-1.ledger-peer.default.svc.cluster.local
```

Nếu Pod được tạo lại, hãy so sánh tên Pod, UID và IP trước/sau. Tên Pod thường giữ nguyên theo ordinal, trong khi UID và IP có thể thay đổi. Kiểm tra PVC đang được gắn vào Pod mới và xác nhận ứng dụng đọc được dữ liệu đúng của replica đó.

Với ứng dụng phân tán, cần quan sát thêm trạng thái thành viên ở cấp ứng dụng: peer nào đang tham gia, peer nào đồng bộ dữ liệu, ai đang giữ vai trò leader, replication lag và trạng thái quorum. Kubernetes chỉ cung cấp trạng thái tài nguyên; nó không thay thế công cụ quản trị cụm dữ liệu.

## 11. Scale và xóa StatefulSet an toàn

Khi scale StatefulSet từ ba lên bốn replica, controller tạo ordinal tiếp theo là `ledger-peer-3` và PVC tương ứng nếu có `volumeClaimTemplates`. Khi scale xuống hai replica, các Pod có ordinal cao nhất bị xóa trước, ví dụ `ledger-peer-2` rồi `ledger-peer-1`.

Với ứng dụng có dữ liệu, scale down cần phối hợp với quy trình decommission ở cấp ứng dụng. Nếu xóa một thành viên khỏi StatefulSet mà ứng dụng chưa chuyển dữ liệu hoặc cập nhật membership, cụm có thể mất quorum hoặc để lại bản sao dữ liệu không còn được quản lý.

PVC được tạo từ `volumeClaimTemplates` mặc định được giữ lại khi scale down hoặc xóa StatefulSet, trừ khi cấu hình retention policy yêu cầu xóa. StatefulSet có trường `persistentVolumeClaimRetentionPolicy` với các lựa chọn `whenDeleted` và `whenScaled` (khả năng hỗ trợ phụ thuộc phiên bản Kubernetes). Giá trị `Retain` giữ claim; `Delete` cho phép controller xóa claim trong tình huống tương ứng. Cần hiểu rõ chính sách trước khi áp dụng vì xóa PVC có thể dẫn tới xóa PV hoặc dữ liệu tùy reclaim policy và hệ thống storage.

Xóa StatefulSet không đồng nghĩa dữ liệu trong PVC đã được backup. Trước khi xóa, scale down hoặc thay đổi retention policy, cần:

1. Kiểm tra quorum và membership của ứng dụng.
2. Chuyển hoặc sao lưu dữ liệu cần giữ.
3. Thực hiện decommission thành viên theo tài liệu của ứng dụng.
4. Xác nhận PVC nào sẽ được giữ hoặc xóa.
5. Kiểm tra reclaim policy của PV và khả năng khôi phục dữ liệu.

## 12. Khi nào dùng StatefulSet và khi nào dùng Deployment?

| Nhu cầu | Deployment | StatefulSet |
| --- | --- | --- |
| Các replica thay thế cho nhau | Phù hợp | Có thể dùng nhưng thường không cần thiết |
| Tên và ordinal ổn định cho từng replica | Không cung cấp mô hình định danh theo ordinal | Phù hợp |
| PVC riêng cho từng replica theo template | Không tự tạo claim riêng theo replica | Hỗ trợ qua `volumeClaimTemplates` |
| Tạo/xóa replica theo thứ tự | Không phải mục tiêu chính | Có chính sách thứ tự |
| Dịch vụ stateless như web/API | Thường phù hợp | Chỉ khi có nhu cầu danh tính/lưu trữ đặc biệt |
| Cụm dữ liệu phân tán cần identity riêng | Có thể cần thiết kế bổ sung | Thường là lựa chọn phù hợp hơn |

StatefulSet không tự biến ứng dụng thành một hệ thống phân tán có tính nhất quán. Nó cung cấp danh tính, thứ tự và liên kết storage cho các Pod. Ứng dụng vẫn cần tự xử lý replication, consensus, leader election, backup, restore, schema migration và xử lý split-brain.

## 13. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Pod ordinal cao không được tạo | Pod trước chưa Ready theo `OrderedReady` | `kubectl describe statefulset`, kiểm tra Pod thấp hơn và readiness |
| Pod có tên đúng nhưng DNS không phân giải | Sai `serviceName`, Service không headless, selector không khớp hoặc endpoint chưa được công bố | Kiểm tra Service, EndpointSlice, namespace và `publishNotReadyAddresses` |
| Pod mới chạy nhưng không thấy dữ liệu cũ | PVC không được gắn lại, claim bị xóa hoặc storage lỗi | `kubectl get pvc`, `describe pod`, event attach/mount và CSI driver |
| Pod ở trạng thái Pending | PVC chưa bind, node không phù hợp hoặc thiếu tài nguyên | `kubectl describe pod`, `kubectl describe pvc`, StorageClass và node capacity |
| Thành viên bị nhận diện thành node mới | Ứng dụng dùng Pod IP/UID thay cho danh tính ổn định | Dùng tên/ordinal hoặc identity ứng dụng đã thiết kế; kiểm tra bootstrap |
| Cụm không bầu được leader sau restart | Peer discovery, quorum, dữ liệu hoặc election timeout có vấn đề | Log ứng dụng, membership, DNS và replication state |
| Scale down làm mất quorum | Xóa replica mà chưa decommission hoặc rebalance | Khôi phục theo quy trình ứng dụng, kiểm tra membership và backup |
| Rollout bị dừng ở một ordinal | Pod mới chưa Ready hoặc lỗi mount/storage | `kubectl rollout status`, `describe pod`, events và logs |

Các bước kiểm tra nên đi từ tài nguyên Kubernetes tới trạng thái ứng dụng. Ví dụ, nếu `ledger-peer-1` không khởi động, trước tiên xác định Pod có được tạo không, PVC có bind và mount không, DNS peer có hoạt động không; sau đó mới kiểm tra log và giao thức gia nhập cụm.

## 14. Câu hỏi tự kiểm tra

1. Vì sao Pod StatefulSet có thể giữ nguyên tên qua lần tạo lại nhưng có UID và IP mới?
2. Headless Service khác Service có ClusterIP ở cách cung cấp endpoint như thế nào?
3. `serviceName` của StatefulSet liên kết với tài nguyên nào?
4. `volumeClaimTemplates` tạo PVC theo quy tắc tên nào và giúp duy trì dữ liệu ra sao?
5. Ordinal có tự động xác định leader hoặc follower không? Vì sao?
6. `OrderedReady` có thể gây bế tắc khi readiness phụ thuộc vào tất cả peer như thế nào?
7. Khi scale down StatefulSet, ordinal nào thường bị xóa trước và cần kiểm tra điều gì ở cấp ứng dụng?
8. Vì sao StatefulSet không thay thế backup, replication và consensus của ứng dụng?

StatefulSet cung cấp một cách quản lý các replica có danh tính riêng: mỗi Pod có tên và ordinal ổn định, có thể có DNS riêng qua headless Service và PVC gắn với ordinal. Cơ chế này tạo nền tảng để ứng dụng có trạng thái nhận diện thành viên và dữ liệu qua lần Pod được thay thế. Vai trò nghiệp vụ, bầu chọn leader, replication và tính nhất quán vẫn cần được triển khai trong chính ứng dụng hoặc hệ thống dữ liệu tương ứng.
