# CSI ephemeral volume và generic ephemeral volume

## 1. Bài toán: Pod cần dữ liệu tạm nhưng không phải dữ liệu nào cũng giống nhau

Một API chạy trong Deployment cần thư mục tạm để tạo báo cáo, giải nén file, lưu cache hoặc ghi kết quả trung gian trước khi upload lên object storage. Nhóm khác triển khai một job xử lý ảnh cần bộ nhớ lưu tạm có quota theo StorageClass, còn một agent chuyên dụng muốn mount dữ liệu do **CSI driver** tự cung cấp trong suốt vòng đời Pod. Nếu mặc định sử dụng một PersistentVolumeClaim (PVC) dùng lâu dài cho mọi trường hợp, hệ thống có thể tạo tài nguyên khó dọn dẹp, lộ dữ liệu không cần thiết hoặc tích lũy chi phí. Nếu dùng duy nhất `emptyDir`, khả năng lưu trữ và cấu hình theo StorageClass có thể không đáp ứng yêu cầu.

Kubernetes hỗ trợ nhiều loại **volume tạm thời**. Hai loại dễ bị nhầm tên nhưng có cơ chế rất khác là:

- **CSI ephemeral volume (inline CSI volume):** khai báo `volumes[].csi` ngay trong Pod. Kubelet/container runtime dùng **CSI driver có hỗ trợ chế độ Ephemeral** để thiết lập volume trực tiếp cho Pod. **Không có PVC tự động** cho dạng inline này; hành vi cấp phát và dọn dẹp backing storage phụ thuộc driver.
- **Generic ephemeral volume:** khai báo `volumes[].ephemeral.volumeClaimTemplate` trong Pod. Kubernetes **tự tạo một PVC riêng cho Pod và volume đó**, rồi sử dụng **cơ chế PersistentVolume/StorageClass thông thường** để provision/bind/mount. PVC được gắn vòng đời với Pod và thông thường được garbage collector xóa khi Pod bị xóa.

Điểm giống nhau là **volume phục vụ vòng đời một Pod cụ thể**; điểm khác nhau là **ai cấp phát volume, có PVC hay không, cách chọn driver/storage, và cơ chế dọn tài nguyên**.

Bài thuộc chương **Volume tạm thời** trong mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nó gắn kiến thức Pod, Deployment, StatefulSet, StorageClass, PV/PVC, scheduling, security, RBAC, quan sát và xử lý sự cố theo **trạng thái mong muốn** và nguyên tắc vận hành an toàn.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt chính xác `emptyDir`, **CSI ephemeral inline** và **generic ephemeral** với PVC thông thường.
2. Đọc manifest `volumes[].csi` và biết vì sao không thể tự điền một driver name bất kỳ rồi mong Pod chạy.
3. Đọc `volumes[].ephemeral.volumeClaimTemplate`, dự đoán tên PVC được tạo và mối quan hệ ownerReference với Pod.
4. Giải thích cách StorageClass, dynamic provisioning, `volumeBindingMode`, scheduler, ResourceQuota và PV reclaim policy tác động đến generic ephemeral.
5. Phân tích vòng đời dữ liệu khi container restart, Pod bị xóa, PVC đang Terminating hoặc PV mang reclaim policy `Retain`.
6. Thực hành generic ephemeral trên **cluster lab có StorageClass được xác nhận an toàn**, quan sát PVC/PV tự phát sinh và dọn dẹp; biết khi nào phải **không chạy** thử nghiệm CSI inline.
7. Chẩn đoán Pod `Pending`/`ContainerCreating`, volume mount failure, PVC Pending và tồn dư storage mà không sửa CNI/CSI controller toàn cluster.

## 2. Định nghĩa “ephemeral” cho đúng: tuổi thọ dữ liệu gắn với Pod

“Ephemeral” trong Kubernetes **không đơn giản có nghĩa là dữ liệu nằm trên RAM hoặc trên ổ đĩa local của node**. Nó mô tả **mục tiêu vòng đời**: storage được tạo/cung cấp vì nhu cầu của Pod, và không phải một cơ chế lưu dữ liệu bền vững được thiết kế để Pod thay thế có thể dùng lại.

### 2.1. Container restart khác với Pod được thay thế

Một Pod có thể vẫn giữ UID/volume trong khi một container của nó bị restart theo `restartPolicy`. Khi đó dữ liệu volume tạm thường vẫn còn, vì volume gắn với **Pod**, không riêng một lần khởi chạy container.

Ngược lại:

- Deployment rollout có thể **xóa Pod cũ và tạo Pod mới** với tên/UID/IP khác. Volume tạm của Pod cũ không phải cơ chế chia sẻ dữ liệu với Pod mới.
- Job có thể tạo Pod mới cho retry; không nên mặc định scratch files từ Pod trước xuất hiện trong lần chạy tiếp theo.
- StatefulSet có thể tái tạo Pod với cùng **tên ordinal**, nhưng điều đó **không biến generic ephemeral volume thành một PVC bền vững giống `volumeClaimTemplates` của StatefulSet**.

**Quy tắc thiết kế:** dữ liệu cần sống qua việc xóa/thay Pod phải được đưa ra nơi lưu bền vững như PVC được quản lý độc lập, object storage hoặc database. Dùng ephemeral volume cho **scratch/cache/workspace tái tạo được**.

### 2.2. So sánh nhanh bốn lựa chọn

| Lựa chọn | Cấu hình Pod | Có PVC tự động không? | Nguồn storage | Vòng đời mong đợi |
| --- | --- | --- | --- | --- |
| **`emptyDir`** | `volumes[].emptyDir` | Không | Local ephemeral storage của node hoặc memory nếu `medium: Memory` | Theo Pod; dữ liệu mất khi Pod bị xóa khỏi node |
| **CSI ephemeral inline** | `volumes[].csi` | **Không** | Driver CSI hỗ trợ `Ephemeral`, có thể dùng backend riêng | Theo Pod; driver chịu trách nhiệm cấp và dọn |
| **Generic ephemeral** | `volumes[].ephemeral.volumeClaimTemplate` | **Có**, PVC riêng được controller tạo | PV/StorageClass/provisioner thông thường | PVC theo Pod; PV/backing storage xử lý theo reclaim policy |
| **PVC thông thường** | `volumes[].persistentVolumeClaim.claimName` | Không; PVC được quản lý riêng | PV đã bind với PVC | PVC có vòng đời độc lập với Pod, theo chính sách người quản trị |

Điểm rất quan trọng: **generic ephemeral có thể dùng storage bền vững về mặt vật lý** (ví dụ một disk/network volume do CSI cung cấp), nhưng PVC gắn với Pod có thể bị xóa khi Pod bị xóa. “Bền vững về phương tiện lưu trữ” không đồng nghĩa “bền vững theo vòng đời ứng dụng”.

### 2.3. Còn những volume ephemeral khác?

ConfigMap, Secret, projected và downwardAPI volumes cũng được gắn vào Pod, nhưng mục tiêu là **cấp cấu hình, credential hoặc metadata** chứ không phải thay thế ổ scratch ghi tùy ý. `emptyDir.medium: Memory` dùng tmpfs, lượng dữ liệu ghi có thể tính vào memory usage/limit theo cơ chế kernel, không phải một ổ đĩa không giới hạn. Bài này tập trung vào hai cơ chế CSI/generic, nhưng cần biết khi nào **không nên** dùng chúng để thay một giải pháp đơn giản hơn.

## 3. CSI ephemeral volume: driver được gọi trực tiếp từ Pod

### 3.1. Hình dung đường đi điều khiển

Một Pod khai báo volume source `csi` với trường `driver`. Kubelet cần tìm CSI driver tương ứng đã được cài trên node, rồi sử dụng **CSI node operations** thích hợp để chuẩn bị/mount nội dung volume vào Pod. Khác với generic ephemeral, luồng này **không phải yêu cầu tạo PVC rồi dynamic provision một PV**.

```mermaid
flowchart TD
    A["Pod.spec.volumes[].csi"] --> B["Scheduler gán Pod lên node"]
    B --> C["Kubelet/CSI node plugin"]
    C --> D{"Driver đã cài và hỗ trợ Ephemeral?"}
    D -->|Không| E["Mount/setup failure; Pod chưa sử dụng volume được"]
    D -->|Có| F["CSI NodePublishVolume / thiết lập backing storage"]
    F --> G["Mount vào container"]
    G --> H["Pod kết thúc/xóa"]
    H --> I["CSI NodeUnpublishVolume và cleanup theo driver"]
```

Sơ đồ trình bày logic tổng quát; cách driver cấp phát dữ liệu, mount, yêu cầu backend API, kiểm soát quyền hay xử lý lỗi node tùy implementation. **Không suy ra mọi CSI ephemeral driver đều tạo volume cục bộ, không có network, hoặc tự động xóa vĩnh viễn từng byte dữ liệu**.

### 3.2. Manifest CSI ephemeral inline: chỉ để hiểu cú pháp

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: inline-csi-example
  namespace: training
spec:
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: inline-data
          mountPath: /mnt/inline
  volumes:
    - name: inline-data
      csi:
        driver: demo.ephemeral.csi.example.invalid
        readOnly: false
        volumeAttributes:
          profile: scratch
```

**KHÔNG apply manifest này nguyên trạng.** Tên `demo.ephemeral.csi.example.invalid` hoàn toàn **giả**, không đại diện cho driver sẵn có. `volumeAttributes` chỉ là key/value mà một driver **cụ thể** có thể hiểu; `profile: scratch` không thuộc một schema chung bắt buộc của mọi CSI driver. Pod trên mới là ví dụ cú pháp tối giản, chưa áp dụng securityContext/requests/limits hoặc policy môi trường.

Các trường cần đọc:

| Trường | Ý nghĩa | Điều cần kiểm tra |
| --- | --- | --- |
| `volumes[].name` | Tên volume trong Pod | Phải trùng `volumeMounts[].name` |
| `volumes[].csi.driver` | Tên CSI driver sẽ nhận yêu cầu | Driver thật đã được cài và hỗ trợ CSI inline ephemeral |
| `volumes[].csi.readOnly` | Ý định mount chỉ đọc hoặc cho ghi | Phải phù hợp với khả năng/semantics của driver |
| `volumes[].csi.volumeAttributes` | Thuộc tính tùy driver | Tên/giá trị/phạm vi bảo mật theo tài liệu driver |
| `volumes[].csi.nodePublishSecretRef` | Tham chiếu Secret phục vụ yêu cầu CSI node nếu driver cần | Phải có Secret và quyền sử dụng phù hợp; không nhúng credential trong attributes |
| `volumeMounts[].mountPath` | Vị trí dữ liệu xuất hiện trong container | Quyền ghi, ownership, readOnly và path phải hợp lý |

Không được xem `csi.readOnly: false` như bảo đảm dữ liệu **luôn ghi được**. Driver, filesystem permissions, Pod securityContext và backend có thể giới hạn thao tác.

### 3.3. Điều kiện tiên quyết: `CSIDriver.spec.volumeLifecycleModes`

CSI driver thông thường có CRD/API object `CSIDriver` mang tên driver, trong đó `spec.volumeLifecycleModes` mô tả nó hỗ trợ cơ chế nào:

- **`Persistent`:** volume theo đường PV/PVC thông thường.
- **`Ephemeral`:** CSI inline volume gắn trực tiếp với Pod.
- Một driver có thể hỗ trợ **cả hai**, tùy implementation.

Ví dụ **trích đoạn `CSIDriver.spec`**:

```yaml
spec:
  volumeLifecycleModes:
    - Persistent
    - Ephemeral
```

Nếu một driver không công bố `Ephemeral`, **không nên dùng nó cho inline CSI ephemeral**. Khi `volumeLifecycleModes` không được khai báo, hành vi mặc định của CSIDriver theo API là chế độ **Persistent**, không phải “chắc chắn hỗ trợ cả hai”.

Kiểm tra bằng quyền đọc:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT get csidrivers -o wide
kubectl --context LAB_CONTEXT get csidriver LAB_CSI_DRIVER -o yaml
kubectl --context LAB_CONTEXT describe csidriver LAB_CSI_DRIVER
```

`LAB_CONTEXT` và `LAB_CSI_DRIVER` là placeholders cần thay. **CSIDriver object có `Ephemeral` chưa đủ bảo đảm** mọi node cài plugin tương ứng, driver hỗ trợ đúng `volumeAttributes` hoặc backend đã cấu hình. Khi cần xem CSI node plugin, dùng công cụ và quyền của platform team, không tự cài/sửa CSI controller trên cluster sản xuất.

### 3.4. CSI ephemeral cấp dung lượng theo cách nào?

CSI ephemeral inline **không có `resources.requests.storage` từ một PVC template chuẩn**. Dung lượng, quota, vùng lưu trữ và quyền truy cập thường được xác định bởi CSI driver/backend/configuration riêng. Một số driver cung cấp dữ liệu nhỏ dạng secret/materialized configuration; một số khác cung cấp chỗ lưu tạm theo cơ chế riêng.

Điều này có hệ quả:

1. Scheduler **không thể tự suy nhu cầu 10 GiB** chỉ từ `volumeAttributes.profile=scratch` theo cơ chế PVC thông thường.
2. Nếu node/driver/backend không cấp được dung lượng, Pod có thể được gán node rồi **kẹt ở bước setup/mount**.
3. Không giả định dữ liệu CSI ephemeral được tính vào quota `requests.ephemeral-storage` như `emptyDir`; phải hiểu implementation.
4. Quota hoặc phí ở backend CSI vẫn có thể phát sinh dù resource không xuất hiện như PVC.

**Chỉ chọn CSI inline khi driver được tổ chức hỗ trợ và đã có quy ước rõ** về dung lượng, cleanup, privilege và khả năng vận hành. Với ứng dụng muốn chọn StorageClass/request dung lượng bằng API Kubernetes phổ biến, generic ephemeral thường dễ quản lý hơn.

## 4. Generic ephemeral volume: PVC được tạo tự động cho Pod

### 4.1. Cơ chế hoạt động

Pod khai báo `volumes[].ephemeral.volumeClaimTemplate`. Controller quản lý ephemeral volume tạo một **PVC trong cùng namespace với Pod** theo template đó. PVC có **ownerReference** trỏ tới Pod để khi Pod bị xóa, Kubernetes garbage collection có thể xóa PVC tương ứng.

PVC tiếp tục vận hành theo quy trình storage thông thường: chọn StorageClass, chờ provisioner tạo PV khi cần, bind PVC↔PV, rồi kubelet mount volume vào container.

```mermaid
flowchart TD
    A["Pod.spec.volumes[].ephemeral.volumeClaimTemplate"] --> B["Ephemeral volume controller"]
    B --> C["PVC được tạo cùng namespace, ownerReference=Pod"]
    C --> D["StorageClass/provisioner, PV binding"]
    D --> E["Scheduler/kubelet mount volume"]
    E --> F["Container ghi scratch"]
    F --> G["Pod bị xóa"]
    G --> H["Garbage collector xóa PVC theo ownerReference"]
    H --> I{"PV reclaimPolicy?"}
    I -->|Delete| J["Provisioner xóa PV/backing storage theo cơ chế và trạng thái thật"]
    I -->|Retain| K["PV/backing storage có thể còn; cần xử lý thủ công"]
```

**Đừng biến sơ đồ thành lời hứa xóa dữ liệu ngay lập tức.** Kubernetes controllers, garbage collection, PVC/PV protection finalizers và external provisioner hoạt động bất đồng bộ. Một object `Terminating` có thể tồn tại khi cleanup chưa xong; backend cloud disk hoặc PV với `Retain` có thể vẫn còn sau khi Pod/PVC biến mất.

### 4.2. Manifest generic ephemeral hoàn chỉnh về cấu trúc

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
  namespace: batch
spec:
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: scratch
          mountPath: /work
  volumes:
    - name: scratch
      ephemeral:
        volumeClaimTemplate:
          metadata:
            labels:
              component: report-scratch
          spec:
            accessModes:
              - ReadWriteOnce
            volumeMode: Filesystem
            storageClassName: REPLACE_WITH_STORAGECLASS
            resources:
              requests:
                storage: 1Gi
```

Đây là ví dụ **minh họa cấu trúc**. Cần thay namespace, class, security/resource settings và kiểm tra storage trước khi apply; `REPLACE_WITH_STORAGECLASS` không phải StorageClass thật. So với CSI inline, bạn thấy khác biệt ở nguồn `ephemeral.volumeClaimTemplate` và bộ thuộc tính giống PVC: `accessModes`, `volumeMode`, `resources.requests.storage`, `storageClassName`.

### 4.3. Tên PVC được tạo: `<pod-name>-<volume-name>`

Khi Pod `report-worker` có volume tên `scratch`, PVC generic ephemeral dự kiến được tạo với tên:

```text
report-worker-scratch
```

PVC nằm **cùng namespace** với Pod và được Kubernetes quản lý theo Pod ownerReference. Tên này là **dự đoán hữu ích khi debug**:

```bash
kubectl --context LAB_CONTEXT -n batch get pvc report-worker-scratch
kubectl --context LAB_CONTEXT -n batch get pvc report-worker-scratch -o yaml
```

Nếu PVC cùng tên **đã tồn tại nhưng không thuộc về đúng Pod hiện tại**, controller không được tự nhận nhầm volume của người khác như scratch của Pod. Có thể xuất hiện lỗi tạo PVC/collision khiến Pod không thể sử dụng volume như dự kiến. **Không sửa ownerReference hoặc xóa PVC “trùng tên” khi chưa xác định owner và dữ liệu**. Tên Pod giống nhau nhưng UID khác nhau giữa hai vòng đời cũng cần được xét; việc Pod mới với tên cũ xuất hiện không đồng nghĩa nó sở hữu PVC của Pod trước.

### 4.4. `volumeClaimTemplate` khác `volumeClaimTemplates` của StatefulSet

Tên gần giống nhau nhưng vị trí và vòng đời khác:

| Đặc điểm | Generic ephemeral `volumeClaimTemplate` | StatefulSet `volumeClaimTemplates` |
| --- | --- | --- |
| Nằm ở đâu? | `Pod.spec.volumes[].ephemeral` | `StatefulSet.spec.volumeClaimTemplates[]` |
| PVC được tạo vì? | **Một Pod cụ thể** và volume trong Pod đó | **Replica ordinal** của StatefulSet |
| Tên PVC thường gặp | `podName-volumeName` | `templateName-statefulSetName-ordinal` |
| Khi Pod bị xóa | PVC generic ephemeral **theo vòng đời Pod**, có ownerReference | PVC StatefulSet thường **được giữ** để Pod ordinal mới có thể dùng lại, tùy retention policy |
| Mục đích | Scratch/workspace tạm của Pod | Dữ liệu có danh tính ổn định cho workload stateful |

Nếu database cần dữ liệu tồn tại khi Pod bị thay, **không chọn generic ephemeral chỉ vì nó có PVC**. Hãy thiết kế PVC bền vững hoặc StatefulSet với chính sách retention và backup phù hợp.

## 5. So sánh hai biến thể CSI ephemeral và generic ephemeral

| Tiêu chí | CSI ephemeral inline (`csi`) | Generic ephemeral (`ephemeral.volumeClaimTemplate`) |
| --- | --- | --- |
| API khai báo | `volumes[].csi` | `volumes[].ephemeral.volumeClaimTemplate` |
| Cần CSI driver? | **Có**, phải hỗ trợ `Ephemeral` | **Không bắt buộc một driver hỗ trợ inline Ephemeral**; cần backend provision/bind PVC tương ứng, thường StorageClass/CSI provisioner |
| Có PVC tự tạo? | **Không** | **Có** |
| Có PV tiêu chuẩn? | Không qua đường PVC/PV chuẩn cho volume inline | Thông thường **có PV** sau provisioning/binding |
| Chọn StorageClass trực tiếp? | Không theo PVC template | **Có**, qua `storageClassName` |
| Request storage tiêu chuẩn? | Không có `resources.requests.storage` kiểu PVC | **Có** |
| Thời điểm thiết lập | Trong quá trình setup/mount trên node theo driver | Tạo PVC, provision/bind PV, sau đó mount |
| Khả năng quan sát chính | CSIDriver, CSI node plugin, Pod Events, mount errors | Pod, PVC, StorageClass, PV, provisioner Events và Pod mount |
| Quota/capacity | Theo driver/backend và chính sách riêng | ResourceQuota PVC/storage; dynamic provisioner, capacity/topology |
| Cleanup mong đợi | Driver nhận yêu cầu unpublish/cleanup theo Pod | PVC theo Pod ownerReference; PV theo reclaim policy |
| Khi Pod bị thay | Không có bảo đảm backing data được giữ để Pod mới dùng lại | Pod mới thường nhận PVC mới; không dựa vào tên giống nhau để coi dữ liệu còn |
| Rủi ro thường gặp | Driver không hỗ trợ `Ephemeral` hoặc không có trên node, mount fails | PVC Pending, StorageClass sai, quota hết, topology conflict, PV Retain |
| Phù hợp | Driver cung cấp dịch vụ ephemeral đặc thù | Scratch có dung lượng, StorageClass và cơ chế quản lý PVC rõ ràng |

### 5.1. Cả hai có chia sẻ dữ liệu giữa các container trong Pod được không?

Có thể. **Volume được định nghĩa ở cấp Pod**; nhiều container trong cùng Pod có thể mount một volume nếu driver và mount semantics cho phép. Điều này khác chia sẻ volume giữa **hai Pod**: generic ephemeral tạo PVC theo Pod, không được thiết kế như PVC dùng chung giữa các Pod; CSI inline cũng không mặc định hỗ trợ chia sẻ giữa Pod khác nhau.

Ví dụ hai container trong cùng Pod:

```yaml
containers:
  - name: producer
    image: example.invalid/producer:v1
    volumeMounts:
      - name: scratch
        mountPath: /work
  - name: consumer
    image: example.invalid/consumer:v1
    volumeMounts:
      - name: scratch
        mountPath: /work
volumes:
  - name: scratch
    ephemeral:
      volumeClaimTemplate:
        spec:
          accessModes: ["ReadWriteOnce"]
          storageClassName: REPLACE_WITH_STORAGECLASS
          resources:
            requests:
              storage: 1Gi
```

Đây là **đoạn Pod spec minh họa**, không phải manifest độc lập. `ReadWriteOnce` là **access mode ở mức node** trong PV/PVC, không đồng nghĩa “chỉ một container được ghi” trong cùng Pod. Khi cần nhiều Pod cùng ghi, phải thiết kế storage riêng phù hợp access mode, concurrency và nhất quán dữ liệu; generic ephemeral không phải cách triển khai shared durable storage.

### 5.2. Đừng đồng nhất ephemeral với local storage

Generic ephemeral có thể yêu cầu một StorageClass tạo **network-attached volume**, còn CSI inline có thể lấy dữ liệu từ một dịch vụ mạng. Trong khi đó `emptyDir` thường nằm trên node và có loại tmpfs ở memory. Nói “volume ephemeral chắc chắn nhanh hơn PVC vì nằm trên disk local” là không đúng.

Ngược lại, volume do dynamic provisioning cung cấp có thể **phát sinh phí, giới hạn IOPS và thời gian attach** như PVC thông thường, dù ứng dụng chỉ dùng vài phút.

## 6. Scheduling, binding mode, quota và giới hạn tài nguyên

### 6.1. Generic ephemeral tham gia scheduling qua PVC

Với generic ephemeral, PVC do controller sinh ra có những thuộc tính giống PVC khác: accessModes, StorageClass, requested capacity và topology constraints của PV/driver. Scheduler có thể phải chờ storage binding hoặc phối hợp provisioning dựa trên node được chọn.

`StorageClass.volumeBindingMode` là một điểm quan trọng:

- **`Immediate`:** PVC được binding/provisioning ngay khi tạo theo cơ chế storage class, có thể làm topology bị quyết định trước khi scheduler chọn node.
- **`WaitForFirstConsumer`:** trì hoãn binding/provisioning cho đến khi có consumer Pod và thông tin scheduling; hữu ích với storage có topology như vùng khả dụng/node.

Ví dụ output minh họa:

```text
NAME           PROVISIONER                   RECLAIMPOLICY   VOLUMEBINDINGMODE
lab-scratch    csi.example.invalid           Delete          WaitForFirstConsumer
```

**Đây không phải StorageClass thật.** Nếu `WaitForFirstConsumer`, việc PVC ở trạng thái `Pending` **trong thời gian ngắn** có thể là bình thường trước khi Pod được scheduling. Nhưng Pod Pending kéo dài cùng Events `failed to provision volume`, `Insufficient capacity` hoặc topology conflict cần điều tra.

### 6.2. `ReadWriteOnce` không đảm bảo chống truy cập đồng thời ở mức ứng dụng

`ReadWriteOnce` (RWO) thường cho phép volume được mount read-write bởi các Pod trên **một node** theo semantics access mode, và trong trường hợp Pod cùng node còn phụ thuộc driver. Nó không tự giải quyết lock, race condition hoặc tính nhất quán dữ liệu.

Với generic ephemeral, mỗi Pod có PVC riêng nên mục tiêu thường là tránh tranh chấp giữa Pod. Nếu ứng dụng cần “chỉ một Pod được mount read-write trong toàn cluster” bằng API storage hỗ trợ, cần đánh giá `ReadWriteOncePod` và CSI driver tương thích trong thiết kế **PVC bền vững**, không dùng generic ephemeral như cơ chế leader election.

### 6.3. ResourceQuota và StorageClass policy

Một namespace có thể giới hạn:

- Số PVC được phép tạo (`persistentvolumeclaims`).
- Tổng dung lượng `requests.storage`.
- Yêu cầu theo StorageClass và chính sách cấp phát của cluster.

Vì generic ephemeral **tạo PVC thật**, những quota này có thể khiến Pod Pending dù CPU/memory/node đều đủ. Hãy kiểm tra:

```bash
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get resourcequotas
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe resourcequota LAB_QUOTA
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pvc
```

Các tên `LAB_NAMESPACE`, `LAB_QUOTA` là placeholder. Nếu namespace không có quota, `get resourcequotas` có thể trả “No resources found”; không cần tạo quota chỉ để làm lab.

**Bảo mật/cost:** đừng chọn StorageClass cloud cao cấp chỉ vì nó đang là default. Volume tạm có thể tạo disk/network volume được tính phí. Tổ chức nên có class dành cho scratch phù hợp mức chịu lỗi, reclaim policy, encryption, quota và ngân sách.

### 6.4. Generic ephemeral không đồng nghĩa `ephemeral-storage` limit của container

Các trường:

```yaml
resources:
  requests:
    ephemeral-storage: 100Mi
  limits:
    ephemeral-storage: 500Mi
```

đề cập tới **local ephemeral storage accounting** của container/Pod theo cơ chế kubelet (log, writable layer, một số volume như `emptyDir`), **không phải quota dung lượng cho mọi CSI/PVC volume**. Dung lượng của **generic ephemeral PVC** được yêu cầu qua `volumeClaimTemplate.spec.resources.requests.storage` và thực thi bởi driver/PV/filesystem của storage.

Đối với **CSI ephemeral inline**, driver có thể có giới hạn riêng; không dựa vào `resources.limits.ephemeral-storage` để khẳng định driver đã chặn dung lượng ghi của volume ấy.

### 6.5. Kiểm tra topology và placement trước khi tăng replica

Giả sử Deployment có 20 replica và mỗi Pod yêu cầu generic ephemeral 10 GiB. Cấu hình đó có thể tạo khoảng **20 PVC riêng**, tổng yêu cầu **200 GiB**, đồng thời chiếm giới hạn attach volumes, quota và tài nguyên của StorageClass. Nếu PVC WaitForFirstConsumer cần zone tương ứng, Pod còn có thể Pending khi node khả dụng và vùng storage không giao nhau.

HPA chỉ tăng số replica, **không tự đảm bảo storage provisioner có đủ capacity**. Trước khi scale, theo dõi số PVC mới, thời gian provision, PV lifecycle và chi phí.

## 7. Vòng đời xóa, reclaim policy, finalizer và an toàn dữ liệu

### 7.1. Khi container restart trong cùng Pod

Generic ephemeral PVC vẫn được gắn với Pod; dữ liệu thường vẫn tồn tại khi container restart và Pod chưa bị xóa. CSI inline cũng thường giữ volume trong vòng đời Pod, nhưng driver có thể có cơ chế refresh, recreation hoặc mount riêng. Không hứa dữ liệu luôn được giữ nguyên sau mọi lỗi node/storage.

### 7.2. Khi Pod bị xóa

**CSI ephemeral inline:** kubelet/CSI node plugin phải dừng sử dụng và unpublish volume theo luồng driver. Nếu node mất liên lạc hoặc driver lỗi, cleanup có thể bị trì hoãn. Backing data có thực sự bị xóa, có còn snapshot/log/cache hay không phụ thuộc driver/backend.

**Generic ephemeral:** Pod bị xóa sẽ kích hoạt xóa PVC thông qua ownerReference và garbage collection trong hoạt động bình thường. PVC bị xóa rồi dẫn tới xử lý PV:

- Với `persistentVolumeReclaimPolicy: Delete`, PV và backing storage **dự kiến** được provisioner xóa theo vòng đời.
- Với `Retain`, PV/backing storage có thể còn lại và cần quy trình xử lý riêng.
- Nếu CSI/provisioner lỗi hoặc PVC/PV protection finalizer đang chặn, object có thể ở `Terminating` lâu; **không nên cưỡng ép xóa finalizer** khi chưa xác minh dữ liệu và tài nguyên cloud.

### 7.3. Khi Pod được tạo lại với cùng tên

Đây là điểm dễ nhầm. Generic ephemeral PVC có tên dựa trên **tên Pod và volume**, nhưng ownerReference trỏ đến **Pod UID** cụ thể. Một Pod mới được tạo với cùng tên không tự sở hữu PVC của Pod cũ. Nếu PVC trước chưa được garbage collector xóa, có thể có **name collision**; Kubernetes không được sử dụng một PVC do owner khác sở hữu như thể là scratch của Pod mới.

Vì vậy, đối với StatefulSet hoặc controller có thể tái sử dụng Pod name, **không dùng tên PVC dự đoán được để khẳng định dữ liệu vẫn còn dùng được**. Nếu muốn dữ liệu sống qua việc thay Pod, dùng cơ chế PVC durable/StatefulSet volumeClaimTemplates có chính sách retention phù hợp.

### 7.4. Xóa Pod/PVC không tương đương xóa sạch dữ liệu bí mật

Một PV bị xóa về mặt Kubernetes API không chứng minh backend storage đã **cryptographically erased** mọi block hoặc snapshot. Với dữ liệu nhạy cảm cần:

- Mã hóa storage theo nền tảng và vòng đời khóa.
- Tránh lưu credential/password/token vào scratch khi không cần.
- Chính sách xóa dữ liệu tại backend, bao gồm snapshot/backup/log.
- Giới hạn RBAC đối với PVC/PV/StorageClass/CSI secrets, và chính sách quyền trên filesystem.
- Audit việc delete/retain và xác nhận external resources được cleanup.

**Không dùng ephemeral volume làm một công cụ xóa dữ liệu tuân thủ pháp lý nếu chưa có chứng cứ về quy trình xóa ở hệ thống storage.**

## 8. Bảo mật: quyền mount, CSI secrets, Pod Security và access mode

### 8.1. Chạy non-root và quyền ghi volume

Một volume được mount vào container có thể sở hữu root hoặc có quyền mặc định không phù hợp với UID của process. Pod `securityContext.fsGroup` thường được dùng để yêu cầu Kubernetes/CSI driver thiết lập hoặc hỗ trợ quyền group cho volume, nhưng mức hỗ trợ còn phụ thuộc loại filesystem, CSI driver và `CSIDriver.spec.fsGroupPolicy`.

Ví dụ trích đoạn Pod spec:

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 2000
  fsGroup: 2000
  seccompProfile:
    type: RuntimeDefault
```

Chỉ vì khai báo `fsGroup: 2000` không có nghĩa **mọi** CSI driver sẽ tự chmod/chown volume. Nếu volume mount read-only, không có quyền ghi hoặc driver từ chối chế độ filesystem, hãy kiểm tra Events, driver docs và chế độ volume trước khi nâng đặc quyền.

### 8.2. CSI driver là thành phần có quyền cao

Một CSI driver chạy ở node/controller có thể tương tác kernel mount, device và storage backend với quyền rộng. Tin cậy một driver **không chỉ là tin cậy YAML**:

- Dùng driver được nền tảng phê duyệt và hỗ trợ version/kernel.
- Kiểm soát ai được tạo Pod tham chiếu driver và dùng những `volumeAttributes` nhạy cảm.
- Không đặt token/credential dưới dạng plain text vào `volumeAttributes` hoặc annotation có thể dễ bị đọc.
- Nếu dùng `nodePublishSecretRef` hoặc Secret khác, xem quyền, audit và vòng đời credential; Kubernetes Secret cần bảo vệ tại API/etcd, không xem base64 là mã hóa.
- Không cài một CSI driver lạ trên cluster production chỉ để thử bài học.

### 8.3. Không tự ý dùng hostPath hoặc privileged để sửa mount

Khi mount fail, thêm:

```yaml
securityContext:
  privileged: true
```

vào ứng dụng **không phải giải pháp chẩn đoán mặc định**. Nó làm tăng quyền process trong container mà không sửa được lỗi driver/StorageClass/PVC. Tương tự, thay scratch thành `hostPath` có thể cho Pod đọc/ghi trực tiếp filesystem node, phá ranh giới cô lập và tạo rủi ro dữ liệu. Bài lab dùng Pod Security `restricted`, không hostPath/hostNetwork, không tự thay cấu hình CSI.

### 8.4. Volume mount không cấp quyền Kubernetes API

Một Pod dùng generic ephemeral hoặc CSI inline **không cần tự có quyền `create PVC` trong ServiceAccount của ứng dụng** chỉ để controller thực hiện quá trình tạo PVC. Kubernetes controllers/provisioners thực hiện thao tác API liên quan bằng quyền riêng của chúng. Tuy vậy, người có quyền **tạo Pod với volume template** có thể kích hoạt việc cấp storage, ảnh hưởng quota/chi phí và đôi khi truy cập dữ liệu theo driver; cần kiểm soát admission/RBAC/ResourceQuota ở namespace và CSI driver policy.

Không trao cho application ServiceAccount quyền cluster-wide `persistentvolumes`, `csidrivers` hoặc `secrets` chỉ vì có volume trong Pod.

## 9. Lab: generic ephemeral với một StorageClass thử nghiệm

### 9.1. Điều kiện bắt buộc

**Lab này có thể tạo một PersistentVolume và backing storage thật.** Chỉ chạy trên kind/minikube hoặc cluster lab được phép, có **StorageClass dynamic provisioning** mà bạn hiểu rõ **provisioner, `reclaimPolicy`, `volumeBindingMode`, vị trí lưu và chi phí**.

Không chạy trên production, không dùng default StorageClass một cách mù quáng, và **không chạy nếu chỉ có StorageClass cloud đắt tiền hoặc `Retain` mà bạn không có quy trình cleanup**.

Lab:

1. Tạo namespace `ephemeral-scratch-lab`.
2. Tạo một Pod `generic-scratch` với volume `scratch` kiểu generic ephemeral, yêu cầu **128 MiB**.
3. Quan sát PVC **`generic-scratch-scratch`** được controller tạo tự động, PV/StorageClass liên quan và dữ liệu scratch.
4. Xóa Pod lab, quan sát PVC bị garbage collector xóa, sau đó kiểm tra PV/backing storage theo reclaim policy.

**Kịch bản CSI inline chỉ mô tả ở mục 10, không có manifest “một driver dùng cho mọi cluster”.** Mục đích là không tạo hướng dẫn gọi một driver giả hoặc driver chưa được phê duyệt.

### 9.2. Preflight: context, StorageClass, quota và namespace

Thay `LAB_CONTEXT` bằng context thật và `LAB_STORAGECLASS` bằng một StorageClass **được phê duyệt cho lab**:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT get storageclasses -o wide
kubectl --context LAB_CONTEXT get storageclass LAB_STORAGECLASS -o yaml
kubectl --context LAB_CONTEXT get namespace ephemeral-scratch-lab
```

Đọc StorageClass trước khi apply:

- `provisioner` là gì? Có thật sự hỗ trợ dynamic PVC provisioning trong cluster lab không?
- `reclaimPolicy` có phải `Delete` không? Nếu là `Retain`, cần kế hoạch thu hồi PV/backing storage và **không coi delete Pod là đủ**.
- `volumeBindingMode` là `Immediate` hay `WaitForFirstConsumer`? Biết khả năng chờ binding theo node.
- `parameters`, topology và encryption có làm volume đắt tiền, công khai dữ liệu hay yêu cầu một vùng/node đặc biệt không?
- Có ResourceQuota/PVC quota hoặc StorageClass policy nào có thể chặn yêu cầu `128Mi` không?

`NotFound` khi kiểm tra namespace là bình thường nếu chưa tạo. Nếu namespace đã có người dùng, **không apply đè**; chọn tên lab khác và thay nhất quán mọi YAML/lệnh. Không thay `reclaimPolicy` của StorageClass chung chỉ để chạy lab.

### 9.3. Manifest generic ephemeral đầy đủ

Lưu thành `generic-ephemeral-demo.yaml`; **thay đúng `REPLACE_WITH_LAB_STORAGECLASS`** trước khi áp dụng:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: ephemeral-scratch-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: Pod
metadata:
  name: generic-scratch
  namespace: ephemeral-scratch-lab
  labels:
    app: generic-ephemeral-demo
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 900
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          printf 'scratch-created-by=%s\n' "$POD_NAME" > /scratch/marker.txt
          echo "scratch-write-ok"
          ls -ln /scratch/marker.txt
          sleep 900
      env:
        - name: POD_NAME
          valueFrom:
            fieldRef:
              fieldPath: metadata.name
      volumeMounts:
        - name: scratch
          mountPath: /scratch
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: scratch
      ephemeral:
        volumeClaimTemplate:
          metadata:
            labels:
              lab-purpose: generic-scratch
          spec:
            accessModes:
              - ReadWriteOnce
            volumeMode: Filesystem
            storageClassName: REPLACE_WITH_LAB_STORAGECLASS
            resources:
              requests:
                storage: 128Mi
```

**Giải thích chi tiết:**

- `volumes[].ephemeral` là **generic ephemeral volume**, không phải CSI inline.
- `volumeClaimTemplate` yêu cầu PVC với `ReadWriteOnce`, filesystem mode, StorageClass cụ thể và 128 MiB. Driver có thể làm tròn cấp phát hoặc có mức dung lượng tối thiểu riêng; **128Mi không bảo đảm hóa đơn chỉ tính đúng 128Mi**.
- Namespace dùng `Pod Security Admission: restricted`. Container chạy non-root, bỏ capabilities, tắt privilege escalation và không mount API token.
- `fsGroup: 2000` giúp thử quyền ghi trong filesystem volume nếu storage driver/kubelet hỗ trợ; nếu không hỗ trợ, Pod có thể nhận `Permission denied`.
- `readOnlyRootFilesystem: true` chỉ đặt root filesystem của container thành read-only; **volume được mount riêng tại `/scratch` vẫn có thể cho ghi** nếu mode/permissions cho phép.
- `activeDeadlineSeconds: 900` chặn Pod chạy mãi khi quên cleanup; sau khi deadline hết, Pod có thể Failed **nhưng PVC chỉ được kỳ vọng cleanup khi Pod bị xóa**, nên vẫn phải làm bước dọn dẹp.
- Output chỉ là chuỗi giả `scratch-created-by=...`, không chứa token, password hoặc nội dung nhạy cảm.

Lưu ý: nếu StorageClass không hỗ trợ mount filesystem hoặc `fsGroup`/permission, bài lab có thể không chạy đúng dù YAML hợp lệ. **Không nâng lên root/privileged hoặc sửa StorageClass toàn cluster để ép bài chạy**; kiểm tra driver behavior theo runbook.

### 9.4. Áp dụng và quan sát PVC tự tạo

```bash
kubectl --context LAB_CONTEXT apply -f generic-ephemeral-demo.yaml
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab get pod generic-scratch -o wide
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab get pvc
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab get pvc generic-scratch-scratch -o yaml
```

Bạn không tạo PVC trực tiếp bằng `kind: PersistentVolumeClaim`; Kubernetes controller tạo `generic-scratch-scratch` dựa trên Pod name + volume name. Đọc:

- `metadata.ownerReferences[]`: có owner với `kind: Pod` và `name: generic-scratch`, UID tương ứng Pod.
- `spec.storageClassName`: class lab bạn đã chọn.
- `spec.resources.requests.storage`: `128Mi`.
- `status.phase`: `Pending` hoặc `Bound` tùy thời điểm/provisioner.
- `spec.volumeName`: tên PV sau khi binding thành công.

Nếu PVC chờ `WaitForFirstConsumer`, nó có thể Pending một lúc trước khi scheduler/provisioner thống nhất placement. Khi gặp lỗi, xem Events theo thứ tự, không sửa PVC ownerReference.

### 9.5. Khi Pod Ready/Running, kiểm tra dữ liệu và mount

```bash
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  wait --for=jsonpath='{.status.phase}'=Running pod/generic-scratch --timeout=180s
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  logs pod/generic-scratch -c worker --tail=50
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  exec pod/generic-scratch -c worker -- cat /scratch/marker.txt
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  exec pod/generic-scratch -c worker -- df -h /scratch
```

**Kết quả dự kiến:** logs có `scratch-write-ok`, file chứa tên Pod `generic-scratch`. Giá trị `df -h` phản ánh filesystem do driver cung cấp; nó không phải bằng chứng data persisted vĩnh viễn.

Nếu lệnh `wait` báo timeout, `Pod Pending` hoặc `ContainerCreating`, **không kết luận “volume generic không được hỗ trợ”**. Kiểm tra PVC Events, StorageClass, quota, provisioner và node topology ở mục 11. Nếu container đã Failed vì không ghi được file, xem permission, fsGroup và driver; không ép quyền root.

### 9.6. Đọc PV và StorageClass mà không xóa storage

```bash
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  get pvc generic-scratch-scratch -o wide
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  describe pvc generic-scratch-scratch
kubectl --context LAB_CONTEXT get pv
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  get events --sort-by=.metadata.creationTimestamp
```

Từ `PVC.spec.volumeName` lấy **tên PV thật**, rồi chỉ đọc:

```bash
kubectl --context LAB_CONTEXT get pv LAB_PV -o yaml
```

Xác minh PV `spec.persistentVolumeReclaimPolicy`, storage class, capacity và node affinity/CSI details. Nếu output chứa server địa chỉ nội bộ hoặc metadata nhạy cảm, không sao chép toàn bộ vào ticket công khai. **Không ghi trực tiếp `kubectl delete pv`** ở bước quan sát vì xóa PV thủ công có thể làm mất khả năng quản lý backing storage hoặc dữ liệu còn cần giữ.

### 9.7. Xóa Pod và theo dõi PVC cleanup

Chỉ khi chắc chắn PVC do lab tạo và không có dữ liệu thật:

```bash
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  delete pod generic-scratch --wait=true
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab get pvc
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  wait --for=delete pvc/generic-scratch-scratch --timeout=180s
```

**Kỳ vọng:** garbage collector xóa PVC thuộc Pod sau khi Pod bị xóa. Có thể có độ trễ vì ownerReference/garbage collection/PVC protection/provisioner. Lệnh `wait` có thể báo `NotFound` nếu PVC đã biến mất trước khi bạn bắt đầu chờ; trong trường hợp đó kiểm tra `get pvc` để xác nhận.

Tiếp theo kiểm tra storage backend:

```bash
kubectl --context LAB_CONTEXT get pv
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Nếu PV có `Delete` và external provisioner khỏe, PV/backing volume **dự kiến** được xóa. Nếu `Retain` hoặc cleanup lỗi, PV/backing storage có thể còn và cần người quản trị storage xử lý theo quy trình. **Không xóa finalizer, force delete PV hoặc detach storage bằng tay** để làm lab “PASS” khi chưa chắc tài nguyên thuộc mình.

### 9.8. Dọn namespace

Chỉ xóa namespace nếu `ephemeral-scratch-lab` **do bạn tạo riêng và không chứa resource của người khác**:

```bash
kubectl --context LAB_CONTEXT get namespace ephemeral-scratch-lab
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab get pods,pvc
kubectl --context LAB_CONTEXT delete namespace ephemeral-scratch-lab --wait=false
kubectl --context LAB_CONTEXT wait \
  --for=delete namespace/ephemeral-scratch-lab --timeout=180s
```

Nếu namespace dùng chung, **không xóa cả namespace**; chỉ xóa các tài nguyên lab do bạn sở hữu sau khi xác minh. Lab không sửa Node, CSI controller/driver, StorageClass chung hoặc cloud disks bằng lệnh trực tiếp. Namespace biến mất **không phải bằng chứng** rằng PV với `Retain`, snapshot hoặc disk cloud đã được thu hồi; vẫn phải đối chiếu reclaim policy/backing resources theo mức độ quản lý được phép.

## 10. Khi nào và làm thế nào thử CSI ephemeral inline?

### 10.1. Không có manifest CSI inline phổ quát

Khác với generic ephemeral có PVC template chuẩn, **CSI inline phụ thuộc hẳn vào driver**. Không thể đưa một lệnh `kubectl apply` chung rồi chắc chắn tất cả kind/minikube sẽ chạy: có môi trường **không cài driver hỗ trợ `Ephemeral`**, hoặc driver chỉ cấp những loại dữ liệu/volume đặc thù.

Chỉ làm thử nghiệm khi platform team xác nhận:

1. Có `CSIDriver` được chấp nhận với `volumeLifecycleModes` chứa `Ephemeral`.
2. CSI node plugin có mặt trên **những node mà Pod có thể chạy**.
3. Driver documentation chỉ rõ các `volumeAttributes`, readOnly, credentials/`nodePublishSecretRef`, size/capacity và cleanup semantics.
4. Quyền sử dụng driver, khả năng tạo backend volume, chi phí và chính sách bảo mật đã được duyệt.
5. Có cluster lab, workload không chứa dữ liệu thật, kế hoạch dọn storage/backend.

### 10.2. Pseudocode manifest sau khi có driver thật

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: inline-csi-lab
  namespace: YOUR_LAB_NAMESPACE
spec:
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: inline-data
          mountPath: /mnt/inline
          readOnly: true
  volumes:
    - name: inline-data
      csi:
        driver: YOUR_APPROVED_EPHEMERAL_CSI_DRIVER
        readOnly: true
        volumeAttributes:
          example-key: REPLACE_WITH_DRIVER_SPECIFIC_VALUE
```

**Không apply nguyên trạng.** Namespace, driver và thuộc tính đều là placeholders. Phải **đọc hướng dẫn driver** và bổ sung securityContext/requests/limits theo chính sách cluster trước khi chạy; nếu driver chỉ hỗ trợ RW hoặc dùng Secret, cấu hình sẽ khác.

Nếu driver cung cấp một volume read-only chứa dữ liệu cấu hình, không tự bật read-write hoặc sửa ownership để cố ghi. Cơ chế CSI ephemeral không bắt buộc phù hợp cho scratch write-heavy.

### 10.3. Quan sát khi driver đã được xác minh

```bash
kubectl --context LAB_CONTEXT get csidrivers
kubectl --context LAB_CONTEXT get csidriver LAB_CSI_DRIVER -o yaml
kubectl --context LAB_CONTEXT -n YOUR_LAB_NAMESPACE \
  describe pod inline-csi-lab
kubectl --context LAB_CONTEXT -n YOUR_LAB_NAMESPACE \
  get pods -o wide
```

Với CSI inline, **không kỳ vọng một PVC mang tên `inline-csi-lab-inline-data` xuất hiện**. Nếu mount fail, lấy Pod Events về `MountVolume.SetUp`/CSI node publish và driver logs theo quyền; không cố tạo PVC thay thế khi chưa hiểu driver lifecycle modes.

Chỉ xóa Pod sau khi đã xác minh không có dữ liệu thật, rồi theo dõi cleanup ở backend theo tài liệu driver. **Pod deletion không tự chứng minh driver đã xóa sạch dữ liệu**.

## 11. Runbook chẩn đoán Pod/PVC/CSI volume bị kẹt

### 11.1. Nhận diện đúng loại volume trước khi tìm nguyên nhân

Lấy Pod YAML và tìm trường volumes:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  get pod generic-scratch -o yaml
```

Nếu thấy:

```yaml
volumes:
  - name: scratch
    ephemeral:
      volumeClaimTemplate:
        spec:
          accessModes: ["ReadWriteOnce"]
          resources:
            requests:
              storage: 128Mi
```

→ Đây là **generic ephemeral**, hãy tìm **PVC `generic-scratch-scratch`**.

Nếu thấy:

```yaml
volumes:
  - name: inline-data
    csi:
      driver: some.ephemeral.csi.driver.example
```

→ Đây là **CSI inline**, cần xác minh CSIDriver/CSI node plugin; không có PVC tự tạo theo cơ chế inline.

Không trộn hai nhánh debug: **sửa StorageClass không giải quyết một CSI inline driver không hỗ trợ Ephemeral**, và **cài driver inline Ephemeral không giải quyết PVC generic hết quota hoặc StorageClass sai**.

### 11.2. Bảng triệu chứng

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và hướng xử lý |
| --- | --- | --- |
| Pod `Pending`, PVC generic chưa xuất hiện | Ephemeral volume controller chưa tạo PVC, lỗi quota/quyền/controller hoặc tên trùng | Pod Events, PVC namespace, ownerReference, controller events theo quyền |
| PVC `Pending` và `storageclass not found` | `storageClassName` không tồn tại hoặc không phù hợp | `get storageclasses`; sửa template ở nguồn khai báo |
| PVC Pending với `WaitForFirstConsumer` | Đang chờ scheduling/topology hoặc provisioning chưa hoàn tất | Pod Events, node affinity, storage capacity, provisioner logs |
| PVC `Pending`, `exceeded quota` | Quota count/storage của namespace không đủ | `describe resourcequota`, kiểm tra số PVC/requests, yêu cầu quota đúng quy trình |
| PVC Bound nhưng Pod `ContainerCreating` | Mount/attach permission, CSI node plugin, filesystem/driver lỗi | `describe pod`, MountVolume Events, CSINode/driver logs theo quyền |
| Container báo `Permission denied` ở `/scratch` | UID/GID, `fsGroup` hoặc CSI ownership không phù hợp | SecurityContext, mount path, `CSIDriver.fsGroupPolicy`, docs driver |
| Pod trên node này chạy, node khác không | CSI node plugin không có, topology/zone, attach limit | `get csinodes`, Pod node, StorageClass allowedTopologies và driver status |
| CSI inline Pod kẹt setup | Driver không hỗ trợ `Ephemeral`, không có node plugin, attributes/Secret sai | `get csidriver -o yaml`, Pod Events và driver-specific docs |
| Generic ephemeral có PVC/PV nhưng app không thấy file | Mount path sai hoặc app ghi nhầm container writable layer | `volumeMounts`, `volumes`, process path; test file đơn giản |
| PVC không biến mất sau khi xóa Pod | GC/finalizer còn chờ, PVC còn in use, controller/ownerRef bất thường | OwnerReferences, deletionTimestamp, PVC protection và Events |
| PV/backing disk còn sau khi PVC xóa | `Retain`, provisioner lỗi, cloud deletion pending | PV reclaim policy, storage controller/backend; không force finalizer |
| Deployment scale lên làm đầy quota/cost | Mỗi replica tạo generic ephemeral PVC riêng | Đếm Pod/PVC, requests.storage, quota, capacity và node storage limits |
| Pod mới trùng tên nhưng volume báo conflict | PVC tên cũ còn và owner UID khác | Đối chiếu ownerReferences/UID; xử lý GC theo quy trình |
| `kubectl top` cho thấy CPU/RAM ổn nhưng Pod Pending | Storage binding/quota/mount không liên quan CPU/RAM | PVC/StorageClass/CSI Events, scheduling constraints |

### 11.3. Lệnh đọc tối thiểu cho generic ephemeral

```bash
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  describe pod generic-scratch
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  get pvc generic-scratch-scratch -o yaml
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  describe pvc generic-scratch-scratch
kubectl --context LAB_CONTEXT get storageclass LAB_STORAGECLASS -o yaml
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  get events --sort-by=.metadata.creationTimestamp
```

Đọc PV bằng tên thực sau khi PVC Bound. Nếu tên PVC không tồn tại, chính điều đó là dữ kiện cần điều tra, **không tạo PVC thủ công cùng tên ngay** để ép Pod chạy. Với CSI inline, dùng `get csidriver`/`describe pod` và tài liệu driver.

### 11.4. Thứ tự sửa lỗi ít rủi ro nhất

1. **Xác minh context, namespace, Pod UID và loại volume.** Không nhầm PVC của một Pod khác tên gần giống.
2. **Đọc Events/conditions trước khi thay đổi**. Phân biệt Pending do scheduling/StorageClass/quota với mount failure trên node.
3. **Kiểm tra manifest nguồn**: `storageClassName`, `accessModes`, `volumeMode`, capacity, mountPath, Pod securityContext, CSI driver attributes.
4. **Kiểm tra hạ tầng có quyền**: StorageClass/provisioner/CSI node plugin/topology và quota, không sửa CRDs hoặc daemon controller tùy tiện.
5. **Sửa từ trạng thái mong muốn** (GitOps/Helm/manifests). Thay Pod template/volume template thường cần Pod mới; không patch trực tiếp PVC đang Bound để đổi loại volume một cách bất chấp API.
6. **Theo dõi tác động**: số PVC/PV, storage provisioning latency, volume attachment failures, Pod readiness, application error rate và chi phí.
7. **Cleanup có kiểm soát**: kiểm tra reclaim policy, ownerReferences và backend resource. Nếu còn finalizer, xác minh lý do trước khi yêu cầu can thiệp.

## 12. Các ngộ nhận thường gặp và tình huống lựa chọn

### 12.1. “Có chữ ephemeral nghĩa là volume chỉ ở RAM”

Sai. `emptyDir.medium: Memory` mới là kiểu dùng tmpfs; generic ephemeral có thể dùng cloud disk hoặc PV mạng, CSI inline có thể do driver lấy dữ liệu từ backend tùy ý.

### 12.2. “CSI ephemeral và generic ephemeral đều phải có PVC”

Sai. CSI inline `volumes[].csi` **không tạo PVC**; generic `volumes[].ephemeral.volumeClaimTemplate` **tạo PVC**.

### 12.3. “Mọi CSI driver đều dùng được cho inline ephemeral”

Sai. Cần driver khai báo hỗ trợ lifecycle `Ephemeral` và plugin có thật trên node. `CSIDriver` mặc định không báo Ephemeral chỉ vì tên có từ CSI.

### 12.4. “Generic ephemeral là emptyDir phiên bản khác”

Sai. Generic ephemeral đi qua PVC/PV/StorageClass và có capacity, topology, provisioner, quota và reclaim policy. `emptyDir` thường do kubelet/node quản lý và không tạo PVC.

### 12.5. “Vì PVC có tên giống Pod nên Pod mới dùng lại dữ liệu cũ”

Sai. PVC generic ephemeral được tạo với **ownerReference theo Pod UID**. Pod mới, dù cùng tên, không được tự nhận PVC cũ của Pod khác UID.

### 12.6. “Pod bị xóa thì chắc chắn cloud disk đã bị xóa ngay”

Sai. Garbage collection, PVC/PV protection, reclaim policy `Retain/Delete` và external provisioner có thể gây độ trễ hoặc giữ backing resource. Cần theo dõi toàn bộ vòng đời.

### 12.7. “Chỉ cần tăng `ephemeral-storage` limit để generic ephemeral có thêm dung lượng”

Sai. Generic ephemeral PVC dùng `resources.requests.storage` ở volumeClaimTemplate và giới hạn storage của provisioner/PV. `ephemeral-storage` của container giải quyết local ephemeral usage khác.

### 12.8. “CSI inline luôn nhanh hơn generic ephemeral”

Không có bảo đảm. Hiệu năng tùy driver, network, filesystem, backend, node topology, cache và tải. Đo trên chính workload và hệ thống storage mục tiêu.

### 12.9. “Để debug mount, cứ bật privileged hoặc mount hostPath”

Không an toàn. Điều đó có thể mở quyền host và che lỗi permission/CSI. Ưu tiên Pod Events, PVC conditions và docs driver; chỉ thay quyền theo chính sách được phê duyệt.

### 12.10. “PVC generic ephemeral có thể chia sẻ giữa tất cả replica Deployment”

Không đúng về thiết kế. Mỗi Pod/volume có PVC riêng. Nếu cần shared persistent data, dùng StorageClass/accessMode được thiết kế cho nhiều consumer và PVC được quản lý độc lập.

## 13. Câu hỏi tự kiểm tra và tổng kết

1. **CSI ephemeral inline được khai báo ở đâu?** `Pod.spec.volumes[].csi`.
2. **Generic ephemeral được khai báo ở đâu?** `Pod.spec.volumes[].ephemeral.volumeClaimTemplate`.
3. **Loại nào tự tạo PVC?** Generic ephemeral; CSI inline không.
4. **Tên PVC được tạo cho Pod `report-worker` có volume `scratch`?** `report-worker-scratch`.
5. **PVC generic ephemeral thuộc namespace nào?** Cùng namespace với Pod.
6. **Owner của PVC generic ephemeral là gì?** Pod cụ thể với ownerReference đến UID Pod; vòng đời PVC theo Pod.
7. **Có `CSIDriver.spec.volumeLifecycleModes: [Persistent]` thì được dùng CSI inline không?** Không; cần hỗ trợ `Ephemeral`.
8. **`volumeAttributes` của CSI inline có dùng chung cho mọi driver không?** Không; key/value theo từng driver.
9. **Generic ephemeral cần một `storageClassName` thực không?** Cần storage backend/PVC provisioning hợp lệ; có thể dùng default class nếu phù hợp, nhưng lab nên chỉ định class đã kiểm tra.
10. **PVC Pending với `WaitForFirstConsumer` có luôn là lỗi không?** Không; có thể đang chờ scheduling/binding.
11. **`reclaimPolicy: Retain` có thể gây gì sau khi Pod/PVC bị xóa?** PV và backing storage có thể còn, cần xử lý thủ công.
12. **StorageClass `Delete` có bảo đảm xóa disk cloud trong tích tắc không?** Không; controller/provisioner hoạt động bất đồng bộ và có thể gặp lỗi.
13. **Container restart trong cùng Pod có nhất thiết mất generic ephemeral data không?** Thông thường không; PVC/volume thuộc Pod còn tồn tại.
14. **Deployment thay Pod cũ bằng Pod mới có đảm bảo dùng lại generic ephemeral data không?** Không.
15. **Tại sao dùng `emptyDir.medium: Memory` phải để ý memory limits?** Vì tmpfs data có thể tính vào memory của Pod/container theo cơ chế kernel.
16. **Tăng `limits.ephemeral-storage` có trực tiếp tăng PVC generic ephemeral 128Mi lên 1Gi không?** Không; đó là loại tài nguyên khác.
17. **Pod non-root không ghi được `/scratch`, nên kiểm tra gì?** UID/GID, `fsGroup`, CSI fsGroupPolicy, mount permissions và StorageClass/driver.
18. **Tại sao phải kiểm tra StorageClass trước lab?** Vì dynamic provisioning có thể tạo disk thật, chịu phí, quota, topology và reclaim policy.
19. **Nếu CSI inline Pod kẹt mount, nên tìm PVC nào?** Không có PVC tự tạo theo cơ chế inline; kiểm tra CSIDriver, node plugin và Pod Events.
20. **Để dữ liệu database tồn tại qua Pod deletion, dùng loại nào?** PVC bền vững hoặc StatefulSet với volumeClaimTemplates và chính sách retention/backup, không dùng ephemeral scratch.
21. **Vì sao không force-remove finalizer của PVC/PV khi cleanup kẹt?** Có thể bỏ qua xử lý storage đang dùng và để lại dữ liệu/disk chưa được dọn.
22. **Một Deployment 10 replica, mỗi Pod generic ephemeral request 2Gi cần dự toán gì?** Khoảng 10 PVC riêng với tổng requests 20Gi, cùng giới hạn provisioner/quota/attach/chi phí.

### Checklist lựa chọn và vận hành

| Câu hỏi | Hướng quyết định |
| --- | --- |
| Dữ liệu có cần sống qua Pod replacement? | Có → **không chọn ephemeral**; dùng persistent storage có lifecycle rõ |
| Scratch chỉ cần local disk/memory đơn giản? | Cân nhắc `emptyDir` và giới hạn tương ứng |
| Có driver CSI chuyên dụng hỗ trợ inline Ephemeral? | Có → xét CSI inline nếu cần semantics đặc thù của driver |
| Cần request storage và StorageClass/PVC tiêu chuẩn? | Cân nhắc generic ephemeral |
| Đã kiểm tra chi phí/quota/StorageClass? | Bắt buộc trước khi tạo generic ephemeral ở cluster có cloud storage |
| Scheduler và topology có phù hợp? | Xem volumeBindingMode, node/zone, capacity và attach limits |
| Process non-root có quyền ghi? | Kiểm tra fsGroup/driver và permission, không nâng đặc quyền vô cớ |
| Dữ liệu có nhạy cảm? | Encryption, Secret hygiene, snapshot/backup/erase policy |
| Khi Pod bị xóa, backing storage ra sao? | Xem ownerReference, GC, PVC/PV protection và reclaimPolicy |
| Lab/rollout có cách kiểm chứng cleanup? | Theo dõi Pod→PVC→PV→backing resources, không dừng ở namespace deletion |

### Ghi nhớ

- **CSI ephemeral inline:** `volumes[].csi`, CSI driver phải hỗ trợ `Ephemeral`, **không tự tạo PVC**, cấp phát và cleanup theo driver.
- **Generic ephemeral:** `volumes[].ephemeral.volumeClaimTemplate`, Kubernetes tạo **PVC `podName-volumeName`**, dùng StorageClass/PV và GC theo Pod ownerReference.
- **Ephemeral là vòng đời, không phải loại đĩa.** Generic ephemeral vẫn có thể tạo cloud disk; CSI inline có thể dùng network-backed data.
- **PVC generic ephemeral theo Pod UID**, nên Pod mới không mặc nhiên dùng lại dữ liệu dù trùng tên.
- **Khi Pod bị xóa, PVC/PV/backing storage không nhất thiết biến mất đồng thời**; `Retain` và finalizer là dấu hiệu cần kiểm soát.
- **Đừng nhầm `ephemeral-storage` với capacity PVC**; hai loại quota/accounting khác nhau.
- **Driver, StorageClass, quota, topology, securityContext và reclaim policy** là những bằng chứng cần xem trước khi sửa lỗi mount/Pending.
- **Chỉ thử CSI inline khi có driver thật được phê duyệt**; chỉ thử generic ephemeral trên StorageClass lab đã xác minh phạm vi, chi phí và cleanup.

Khi thiết kế lưu trữ tạm cho Kubernetes, hãy bắt đầu bằng câu hỏi **“ai tạo storage, và điều gì xảy ra khi Pod biến mất?”**. Với CSI ephemeral inline, câu trả lời nằm ở **CSI driver và cơ chế mount**; với generic ephemeral, nó nằm ở **PVC được tạo tự động, StorageClass, PV và garbage collection**. Hiểu rõ hai chuỗi vòng đời này giúp bạn tránh mất dữ liệu ngoài ý muốn, hạn chế chi phí storage tồn dư và vận hành workload an toàn.
