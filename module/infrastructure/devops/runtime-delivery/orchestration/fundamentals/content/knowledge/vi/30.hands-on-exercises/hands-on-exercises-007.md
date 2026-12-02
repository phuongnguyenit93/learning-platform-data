# Kiểm tra dữ liệu còn tồn tại sau khi workload bị thay thế

Trong Kubernetes, Pod là đơn vị chạy có vòng đời tương đối ngắn. Khi node gặp sự cố, Deployment rollout phiên bản mới hoặc người vận hành xóa Pod để xử lý lỗi, controller có thể tạo Pod khác để duy trì trạng thái mong muốn. Pod mới có filesystem riêng, vì vậy dữ liệu chỉ ghi trong filesystem của container hoặc volume gắn với Pod có thể mất khi Pod cũ bị thay thế.

Bài thực hành này giúp người học kiểm chứng cách lưu dữ liệu qua vòng đời Pod bằng PersistentVolumeClaim (PVC). Ta triển khai một Deployment có một replica, gắn PVC vào thư mục dữ liệu, ghi một tệp kiểm chứng, xóa Pod hiện tại và chờ Deployment tạo Pod mới. Sau đó, ta đọc lại tệp từ Pod mới và xác nhận dữ liệu vẫn còn trên cùng claim.

Thực hành này nằm trong phạm vi điều phối workload trên cluster: controller duy trì số replica mong muốn, Pod được tạo lại theo trạng thái khai báo, còn lớp lưu trữ cung cấp vòng đời dữ liệu độc lập với vòng đời Pod. Kết quả cần chứng minh là dữ liệu nằm trên volume được cấp thông qua PVC vẫn đọc được sau khi Pod thay thế.

## Mục tiêu thực hành

Hoàn thành bài này, người học có thể:

- Phân biệt filesystem của container, volume tạm gắn với Pod và persistent volume được yêu cầu qua PVC.
- Tạo PVC và gắn claim vào Pod thuộc một Deployment.
- Ghi dữ liệu kiểm chứng vào volume, xóa Pod và chờ controller tạo Pod thay thế.
- Xác nhận Pod mới có UID khác nhưng vẫn đọc được dữ liệu đã ghi trước đó.
- Kiểm tra trạng thái PVC/PV và chẩn đoán các tình huống claim chưa được cấp phát hoặc volume không mount được.
- Giải thích giới hạn của kiểm thử: PVC tách vòng đời dữ liệu khỏi Pod nhưng không tự thay thế cho backup hay chính sách khôi phục thảm họa.

## 1. Bối cảnh và mô hình cần kiểm tra

### 1.1. Vì sao dữ liệu có thể mất khi Pod được tạo lại?

Mỗi container có một writable layer riêng. Nếu ứng dụng ghi tệp vào một thư mục không được mount từ volume bên ngoài, dữ liệu đó thuộc về container và không nên được xem là dữ liệu lưu trữ lâu dài.

Kubernetes còn cung cấp một số loại volume có vòng đời khác nhau:

| Cách lưu dữ liệu | Phạm vi vòng đời | Kết quả khi Pod bị xóa và tạo lại |
|---|---|---|
| Writable layer của container | Container | Dữ liệu không được bảo đảm tồn tại |
| emptyDir | Pod | Thư mục được tạo lại cùng Pod mới; dữ liệu cũ mất |
| PersistentVolume qua PVC | Được quản lý độc lập với Pod | Dữ liệu có thể được gắn lại cho Pod mới, tùy backend và chính sách lưu trữ |

Một điểm cần phân biệt: nếu container chỉ restart bên trong cùng một Pod, volume emptyDir vẫn thuộc Pod đó và thường còn nguyên. Bài này xóa chính Pod để kiểm tra ranh giới vòng đời giữa Pod và persistent storage.

### 1.2. PVC, PV và StorageClass liên hệ với nhau thế nào?

- **PersistentVolume (PV)** đại diện cho một phần tài nguyên lưu trữ mà cluster quản lý. PV có thể được tạo sẵn hoặc được cấp phát động thông qua storage provisioner.
- **PersistentVolumeClaim (PVC)** là yêu cầu sử dụng lưu trữ của workload, gồm dung lượng và access mode. Pod tham chiếu đến PVC bằng tên claim.
- **StorageClass** mô tả cách cluster cấp phát một loại lưu trữ. Khi PVC không chỉ định StorageClass, Kubernetes thường sử dụng StorageClass mặc định nếu cluster đã cấu hình.
- **Volume mount** gắn volume được tham chiếu bởi PVC vào một đường dẫn bên trong container.

PVC là đối tượng riêng với Pod và Deployment. Xóa một Pod hoặc Deployment không tự động đồng nghĩa với xóa PVC. Khi một Pod mới tham chiếu cùng PVC, Kubernetes có thể gắn lại volume tương ứng cho Pod đó.

### 1.3. Luồng kiểm chứng

~~~mermaid
flowchart TD
    A["Tạo PVC persistence-data"] --> B["StorageClass cấp phát PV"]
    B --> C["Deployment tạo Pod"]
    C --> D["Pod mount PVC tại /data"]
    D --> E["Ghi proof.txt vào /data"]
    E --> F["Xóa Pod hiện tại"]
    F --> G["Deployment tạo Pod thay thế"]
    G --> H["Pod mới mount cùng PVC"]
    H --> I["Đọc lại proof.txt"]
    I --> J{"Nội dung còn nguyên?"}
    J -->|Có| K["Xác nhận dữ liệu tồn tại qua lần thay Pod"]
    J -->|Không| L["Kiểm tra claim, volume mount và sự kiện"]
~~~

Trong bài này, Deployment chỉ có một replica để quan sát rõ quá trình thay Pod. Chiến lược Recreate giúp tránh việc hai Pod của cùng Deployment chồng lấn trong lúc rollout. Ta sẽ xóa Pod bằng kubectl; Deployment controller sẽ tự tạo Pod thay thế để duy trì replicas bằng 1.

## 2. Chuẩn bị môi trường

Bạn cần:

- Một Kubernetes cluster đang hoạt động và kubectl đã trỏ đúng context.
- Quyền tạo Namespace, Deployment, Pod và PersistentVolumeClaim trong cluster.
- Cluster có StorageClass mặc định với provisioner hoạt động, hoặc bạn biết tên StorageClass cần dùng.
- Một namespace dành riêng cho bài lab. Không dùng dữ liệu production hoặc volume đang chứa dữ liệu cần bảo vệ.

Kiểm tra context và StorageClass:

~~~bash
kubectl config current-context
kubectl get nodes
kubectl get storageclass
~~~

Nếu lệnh cuối không trả về StorageClass mặc định, hãy hỏi quản trị viên cluster tên StorageClass phù hợp và khai báo rõ trường storageClassName trong PVC ở phần tiếp theo. Không nên tiếp tục khi chưa xác định được cơ chế cấp phát volume.

## 3. Tạo PVC và Deployment

Tạo một tệp tên persistence-lab.yaml với nội dung sau. Manifest gồm namespace riêng, PVC yêu cầu 1 GiB và Deployment có một Pod mount claim tại /data.

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: persistence-lab
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: persistence-data
  namespace: persistence-lab
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
  # Nếu cluster không có StorageClass mặc định, khai báo:
  # storageClassName: <ten-storage-class>
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: persistence-check
  namespace: persistence-lab
  labels:
    app: persistence-check
spec:
  replicas: 1
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: persistence-check
  template:
    metadata:
      labels:
        app: persistence-check
    spec:
      containers:
        - name: writer
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - while true; do sleep 3600; done
          volumeMounts:
            - name: data
              mountPath: /data
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
      volumes:
        - name: data
          persistentVolumeClaim:
            claimName: persistence-data
~~~

Trong manifest:

- PVC yêu cầu dung lượng 1 GiB và access mode ReadWriteOnce.
- Deployment giữ một replica. Container BusyBox chạy nền để ta có thể thực hiện các lệnh ghi và đọc tệp.
- Volume tên data tham chiếu claim persistence-data và được mount tại /data.
- Trường storageClassName được để trống để Kubernetes chọn StorageClass mặc định. Nếu cluster yêu cầu StorageClass cụ thể, hãy điền tên được quản trị viên cung cấp.

ReadWriteOnce cho phép volume được mount ở chế độ đọc/ghi bởi một node tại một thời điểm. Điều này không đồng nghĩa với quy tắc tuyệt đối chỉ một Pod được truy cập volume: nhiều Pod trên cùng node có thể cùng sử dụng tùy cách triển khai và driver. Bài lab dùng một replica để tránh thêm các biến số về truy cập đồng thời.

Áp dụng manifest:

~~~bash
kubectl apply -f persistence-lab.yaml
~~~

Kiểm tra PVC:

~~~bash
kubectl get pvc -n persistence-lab
kubectl describe pvc persistence-data -n persistence-lab
~~~

PVC thường chuyển sang trạng thái Bound sau khi provisioner cấp phát PV. Với StorageClass dùng volumeBindingMode là WaitForFirstConsumer, PVC có thể vẫn Pending cho đến khi Pod sử dụng nó được lập lịch. Sau khi áp dụng manifest, hãy quan sát cả PVC và Pod; xác nhận PVC Bound khi quá trình lập lịch và cấp phát hoàn tất. Nếu PVC và Pod vẫn chờ, xem phần xử lý sự cố ở cuối bài.

Chờ Deployment có Pod sẵn sàng:

~~~bash
kubectl rollout status deployment/persistence-check -n persistence-lab --timeout=120s
kubectl get pods -n persistence-lab -l app=persistence-check -o wide
~~~

Kết quả mong đợi: có một Pod ở trạng thái Running và Ready. PVC persistence-data đã được bind hoặc được provisioner cấp phát theo chế độ của StorageClass. Kiểm tra thêm claim được Pod tham chiếu:

~~~bash
kubectl describe pod -n persistence-lab -l app=persistence-check
~~~

Trong phần Volumes, xác nhận volume data tham chiếu đến claim persistence-data. Trong phần Mounts, xác nhận container writer có đường dẫn /data.

## 4. Ghi dữ liệu kiểm chứng

Ghi hai tệp vào volume: một tệp chứa chuỗi nhận diện và một tệp chứa thời điểm tạo. Lệnh exec nhắm đến Deployment để kubectl chọn Pod hiện tại.

~~~bash
kubectl exec -n persistence-lab deployment/persistence-check -- sh -c 'printf "persist-check-2026-01\n" > /data/proof.txt; date -u > /data/created-at.txt'
~~~

Đọc lại ngay trong Pod hiện tại:

~~~bash
kubectl exec -n persistence-lab deployment/persistence-check -- cat /data/proof.txt
kubectl exec -n persistence-lab deployment/persistence-check -- cat /data/created-at.txt
~~~

Kết quả mong đợi của lệnh đầu là:

~~~text
persist-check-2026-01
~~~

Nếu không ghi được tệp, hãy kiểm tra volume mount, quyền truy cập và trạng thái Pod trước khi tiếp tục. Không xóa Pod khi chưa xác nhận dữ liệu đã được ghi thành công.

Lưu lại thông tin Pod hiện tại để so sánh sau khi thay thế:

~~~bash
kubectl get pods -n persistence-lab -l app=persistence-check -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,STATUS:.status.phase
~~~

Ghi lại tên và UID của Pod. UID là định danh của một đối tượng Pod cụ thể; Pod được tạo mới sẽ có UID khác ngay cả khi tên workload và nhãn vẫn giống nhau.

## 5. Xóa Pod và kiểm tra Pod thay thế

Xóa Pod hiện tại theo nhãn:

~~~bash
kubectl delete pod -n persistence-lab -l app=persistence-check
~~~

Lệnh này chỉ xóa Pod phù hợp với nhãn. Deployment controller vẫn tồn tại và sẽ tạo Pod mới để đạt trạng thái mong muốn replicas bằng 1.

Chờ Pod mới sẵn sàng:

~~~bash
kubectl wait --for=condition=Ready pod -l app=persistence-check -n persistence-lab --timeout=120s
kubectl get pods -n persistence-lab -l app=persistence-check -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,STATUS:.status.phase
~~~

So sánh với thông tin đã ghi ở bước trước. Pod mới phải có UID khác. Nếu Pod chưa Ready sau thời hạn chờ, kiểm tra sự kiện và trạng thái volume trước khi tiếp tục.

Đọc lại các tệp từ Pod mới:

~~~bash
kubectl exec -n persistence-lab deployment/persistence-check -- cat /data/proof.txt
kubectl exec -n persistence-lab deployment/persistence-check -- cat /data/created-at.txt
~~~

**Kết quả mong đợi:** nội dung proof.txt vẫn là persist-check-2026-01 và thời điểm trong created-at.txt vẫn là thời điểm đã ghi trước khi xóa Pod. Điều này chứng minh Pod mới đã mount lại volume được tham chiếu bởi cùng PVC và dữ liệu kiểm chứng vẫn còn.

Kiểm tra PVC sau khi Pod thay thế:

~~~bash
kubectl get pvc persistence-data -n persistence-lab
kubectl describe pvc persistence-data -n persistence-lab
~~~

PVC vẫn phải tồn tại với tên persistence-data và trạng thái Bound. Nếu muốn xem PV nào đang được claim sử dụng, lấy giá trị VOLUME từ kết quả get pvc rồi kiểm tra PV tương ứng:

~~~bash
kubectl get pv <pv-name>
kubectl describe pv <pv-name>
~~~

Không cần tạo PVC mới cho Pod thay thế. Nếu tạo claim mới, cluster có thể cấp phát một volume khác và dữ liệu cũ sẽ không xuất hiện trong volume mới đó.

## 6. Phân tích kết quả

Bài thực hành thành công khi đồng thời quan sát được các điều kiện:

| Bằng chứng | Trước khi xóa Pod | Sau khi Pod thay thế |
|---|---|---|
| Deployment | Có một replica mong muốn | Vẫn duy trì một replica |
| Pod UID | UID ban đầu | UID mới khác UID ban đầu |
| PVC | persistence-data tồn tại | Cùng PVC persistence-data vẫn tồn tại |
| Volume mount | Claim gắn tại /data | Pod mới gắn lại cùng claim tại /data |
| proof.txt | Có nội dung kiểm chứng | Nội dung không thay đổi |
| created-at.txt | Có thời điểm tạo ban đầu | Vẫn giữ thời điểm ban đầu |

Controller chịu trách nhiệm duy trì trạng thái workload: khi Pod bị xóa, Deployment và ReplicaSet phát hiện số Pod thực tế thấp hơn số replica mong muốn và tạo Pod thay thế. PVC cung cấp tham chiếu lưu trữ để Pod mới sử dụng lại dữ liệu. Hai cơ chế này phối hợp nhưng có vòng đời riêng.

Nếu chỉ ghi dữ liệu vào filesystem của container, Pod mới không có lý do gì để nhìn thấy dữ liệu cũ. Nếu mount emptyDir, dữ liệu tồn tại qua container restart trong cùng Pod nhưng mất khi Pod bị xóa. Khi dùng PVC, dữ liệu được lưu trên volume có vòng đời độc lập với Pod, nên có thể được mount lại sau khi workload được tạo lại.

## 7. Xử lý sự cố

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| PVC ở trạng thái Pending | Không có StorageClass mặc định, tên StorageClass sai, provisioner không hoạt động hoặc yêu cầu dung lượng/access mode không được hỗ trợ | Chạy kubectl get storageclass và kubectl describe pvc; xác nhận tên class và sự kiện cấp phát |
| Pod ở trạng thái Pending | Chưa cấp phát được volume, node không đáp ứng yêu cầu hoặc volume đang chờ attach | Chạy kubectl describe pod và xem Events; kiểm tra PVC/PV và tài nguyên node |
| Pod ở trạng thái ContainerCreating quá lâu | CSI driver hoặc storage backend gặp lỗi khi mount/attach | Kiểm tra Events của Pod và trạng thái thành phần lưu trữ theo quyền được cấp |
| Lệnh ghi trả về Permission denied | Quyền sở hữu hoặc quyền truy cập thư mục mount không phù hợp với user của container | Kiểm tra securityContext, quyền trên volume và chính sách của storage backend |
| Pod mới Running nhưng không tìm thấy proof.txt | Pod không mount đúng claim, mountPath sai hoặc workload tham chiếu đến PVC khác | Kiểm tra volumes, volumeMounts, claimName và mô tả Pod |
| PVC đã bị thay bằng claim khác | Manifest hoặc thao tác thủ công tạo PVC mới | Đối chiếu tên claim, trường volumeName và PV đã bind |
| Pod mới không được tạo | Deployment bị xóa, replicas đặt bằng 0 hoặc selector không còn khớp | Kiểm tra Deployment, ReplicaSet và nhãn Pod bằng kubectl get/describe |
| Volume không thể gắn vào node mới | Backend hoặc access mode giới hạn vị trí gắn; volume còn đang được detach khỏi node cũ | Kiểm tra sự kiện attach/mount, topology và tài liệu của storage provisioner |

Các lệnh hỗ trợ chẩn đoán:

~~~bash
kubectl get deployment,replicaset,pod -n persistence-lab
kubectl get pvc -n persistence-lab
kubectl get pv
kubectl get events -n persistence-lab --sort-by=.lastTimestamp
kubectl describe deployment persistence-check -n persistence-lab
kubectl describe pvc persistence-data -n persistence-lab
~~~

Nếu PVC Bound nhưng Pod không mount được volume, đừng xóa claim hoặc tạo claim mới ngay. Trước tiên hãy đọc sự kiện để xác định lỗi nằm ở scheduler, attach, mount, quyền truy cập hay storage backend. Tạo claim mới có thể khiến workload sử dụng volume rỗng và làm việc truy tìm dữ liệu cũ khó hơn.

## 8. Thử nghiệm mở rộng

### 8.1. So sánh với emptyDir

Có thể lặp lại bài lab trong một namespace khác bằng cách thay nguồn volume trong Pod template bằng:

~~~yaml
volumes:
  - name: data
    emptyDir: {}
~~~

Giữ nguyên volumeMount tại /data. Ghi proof.txt, xóa Pod và chờ Deployment tạo Pod mới. Lần này, tệp kiểm chứng sẽ không còn vì emptyDir được tạo lại cùng Pod mới.

Khi thử nghiệm, hãy dùng namespace riêng hoặc xóa workload cũ sau khi đã ghi nhận kết quả. Không thay đổi trực tiếp volume source trong môi trường đang chứa dữ liệu cần giữ.

### 8.2. Xóa Deployment nhưng giữ PVC

Một phép thử khác là xóa Deployment, giữ nguyên PVC, rồi tạo lại Deployment tham chiếu đúng claim persistence-data. Sau khi Pod mới Ready, đọc lại proof.txt. Dữ liệu vẫn có thể còn vì thao tác xóa Deployment không xóa PVC.

Nếu muốn thử nghiệm này, lưu manifest trước khi thay đổi và xác nhận claim vẫn tồn tại:

~~~bash
kubectl delete deployment persistence-check -n persistence-lab
kubectl get pvc persistence-data -n persistence-lab
~~~

Sau đó áp dụng lại manifest để tạo Deployment và kiểm tra nội dung tệp. Không xóa PVC trong bước này.

### 8.3. Tìm hiểu access mode và chia sẻ dữ liệu

Thử tìm hiểu các access mode thường gặp:

- ReadWriteOnce (RWO): volume có thể được mount đọc/ghi bởi một node tại một thời điểm.
- ReadOnlyMany (ROX): volume có thể được mount chỉ đọc bởi nhiều node nếu backend hỗ trợ.
- ReadWriteMany (RWX): volume có thể được mount đọc/ghi bởi nhiều node nếu backend hỗ trợ.
- ReadWriteOncePod (RWOP): giới hạn volume được mount đọc/ghi bởi một Pod trong phạm vi cluster khi CSI driver hỗ trợ.

Access mode mô tả khả năng mount mà storage backend cung cấp; nó không tự giải quyết đồng bộ dữ liệu khi nhiều tiến trình cùng ghi. Ứng dụng vẫn cần cơ chế khóa, transaction hoặc giao thức phối hợp phù hợp nếu nhiều replica truy cập chung dữ liệu.

## 9. Giới hạn của kết quả và dọn dẹp

Kết quả bài lab chứng minh dữ liệu trên volume được tham chiếu bởi PVC vẫn có thể tồn tại qua lần thay Pod trong cluster đang dùng. Kết quả này không chứng minh volume có thể chịu được mọi loại sự cố.

Độ bền thực tế còn phụ thuộc vào storage provisioner, backend, topology, reclaim policy, chính sách snapshot và backup. PVC không tự tạo bản sao lưu. Một volume có thể tồn tại sau khi Pod bị thay thế nhưng vẫn có thể mất dữ liệu nếu backend bị hỏng, người vận hành xóa claim, chính sách reclaim xóa PV hoặc ứng dụng ghi dữ liệu không nhất quán.

Trước khi dọn dẹp, xác định dữ liệu trong namespace chỉ là dữ liệu thử nghiệm. Xóa namespace sẽ xóa PVC; việc volume bên dưới được giữ lại hay xóa theo sau phụ thuộc vào reclaim policy và storage provisioner. Với môi trường dùng lại, hãy giữ claim và chỉ xóa khi đã xác nhận không còn cần dữ liệu.

Nếu đây là cluster lab dùng một lần và đã lưu kết quả, có thể dọn namespace:

~~~bash
kubectl delete namespace persistence-lab
~~~

Nếu muốn kiểm soát rõ việc xóa dữ liệu, hãy xem PV và reclaim policy trước khi xóa PVC:

~~~bash
kubectl get pvc persistence-data -n persistence-lab
kubectl get pv <pv-name> -o yaml
~~~

Chỉ xóa claim khi đã chấp nhận hậu quả theo reclaim policy của PV và chính sách lưu trữ của cluster.

## Checklist hoàn thành

- [ ] Cluster có StorageClass/provisioner phù hợp và PVC đã được cấp phát.
- [ ] Deployment có một replica và Pod mount persistence-data tại /data.
- [ ] Đã ghi proof.txt và created-at.txt vào volume.
- [ ] Đã lưu UID của Pod trước khi xóa.
- [ ] Đã xóa Pod và chờ Deployment tạo Pod thay thế ở trạng thái Ready.
- [ ] UID Pod mới khác UID cũ.
- [ ] PVC vẫn là persistence-data và được Pod mới tham chiếu.
- [ ] Nội dung proof.txt và created-at.txt vẫn còn nguyên sau khi thay Pod.
- [ ] Đã giải thích được khác biệt giữa emptyDir và PVC, cũng như giới hạn về backup và độ bền của storage backend.

Khi hoàn tất, người học có bằng chứng trực tiếp rằng controller có thể thay Pod để duy trì workload, trong khi PVC cho phép Pod mới tiếp tục sử dụng dữ liệu đã được lưu trên persistent volume.

