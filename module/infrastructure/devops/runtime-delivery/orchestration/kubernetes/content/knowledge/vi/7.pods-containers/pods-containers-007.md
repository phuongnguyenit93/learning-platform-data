# Gắn volume và chia sẻ dữ liệu giữa các container cùng Pod

Một Pod Kubernetes có thể chạy nhiều container phối hợp thực hiện một nhiệm vụ. Ví dụ, container thứ nhất tạo báo cáo dưới dạng file, còn container thứ hai đọc báo cáo đó để gửi đi. Hai container có hệ thống tệp gốc của riêng mình: việc container A ghi `/tmp/report.json` **không có nghĩa** container B tự nhìn thấy file ấy. Để chúng cùng thấy một vùng dữ liệu, ta khai báo **volume ở cấp Pod** rồi **mount volume đó vào từng container**.

Bài học thuộc chương **Pod và container**, trong hành trình tìm hiểu cách Kubernetes điều phối ứng dụng từ Pod, Deployment và Service tới networking, storage, scheduling, RBAC và autoscaling. Chủ đề trực tiếp ở đây là đường đi của dữ liệu **giữa các container trong cùng Pod**, cách chọn loại volume theo vòng đời dữ liệu và cách kiểm chứng, vận hành an toàn. Bạn sẽ thực hành với `emptyDir`, sau đó đối chiếu ConfigMap, Secret và PersistentVolumeClaim (PVC).

Sau bài này, bạn có thể:

- Phân biệt **filesystem riêng của container** với **volume được khai báo ở cấp Pod**.
- Giải thích mối quan hệ `spec.volumes`, `containers[].volumeMounts`, `name` và `mountPath`.
- Chạy một Pod có container ghi file và container đọc file qua cùng một `emptyDir`.
- Dự đoán dữ liệu nào còn sau **container restart**, dữ liệu nào mất khi **Pod bị thay thế**, và khi nào cần PVC.
- Sử dụng `readOnly`, phân quyền filesystem và quy tắc ghi an toàn để tránh lỗi ghi đè hoặc lộ dữ liệu.
- Phân biệt lỗi mount, thiếu quyền ghi, thiếu dung lượng và lỗi của ứng dụng qua trạng thái Pod và Events.

## 1. Vấn đề: hai container không tự chia sẻ filesystem

Giả sử một Pod chứa hai container:

1. **writer:** tạo file kết quả tại `/work/result.txt`.
2. **reader:** đọc kết quả để hiển thị hoặc xử lý tiếp.

Nếu chỉ viết vào lớp filesystem của image/container, mỗi container có vùng ghi riêng. Ngay cả khi hai container dùng **cùng image**, dữ liệu phát sinh trong lớp ghi của container writer vẫn không tự xuất hiện trong lớp ghi của container reader.

~~~text
Pod: report-worker
├── Container writer
│   └── Filesystem riêng
│       └── /work/result.txt  ← writer vừa tạo
└── Container reader
    └── Filesystem riêng
        └── /work/result.txt  ← không tự tồn tại
~~~

Điều này khác với **mạng trong cùng Pod**. Các container của một Pod chia sẻ network namespace của Pod, thường truy cập nhau bằng `localhost` và cổng tương ứng. Nhưng **chia sẻ mạng không đồng nghĩa chia sẻ filesystem**, cũng không đồng nghĩa chia sẻ toàn bộ bộ nhớ tiến trình.

Để có file dùng chung, Kubernetes đưa volume vào:

~~~text
Pod: report-worker
│
├── spec.volumes:
│   └── shared-data  (ví dụ emptyDir)
│
├── Container writer
│   └── volumeMounts:
│       └── shared-data → /work
│           └── /work/result.txt
│
└── Container reader
    └── volumeMounts:
        └── shared-data → /incoming
            └── /incoming/result.txt

        Cùng một file nằm trên một volume,
        dù đường dẫn bên trong hai container khác nhau.
~~~

Container vẫn có filesystem gốc riêng; **chỉ những vùng được mount từ cùng volume mới dùng chung dữ liệu**. Trong ví dụ, file `/work/result.txt` của writer và `/incoming/result.txt` của reader trỏ tới cùng một file trong volume `shared-data`.

## 2. Hai vị trí cấu hình bắt buộc: volumes và volumeMounts

Kubernetes khai báo volume theo hai lớp:

| Khai báo | Nằm ở đâu? | Quyết định điều gì? |
| --- | --- | --- |
| `spec.volumes[]` | Cấp Pod | **Nguồn dữ liệu** của volume: `emptyDir`, PVC, ConfigMap, Secret, projected, CSI... |
| `spec.containers[].volumeMounts[]` | Trong từng container | **Container nào** thấy volume, thấy ở đường dẫn nào và có mount chỉ đọc không |
| `volumes[].name` | Cấp Pod | Định danh nội bộ để các container tham chiếu volume |
| `volumeMounts[].name` | Trong container | Phải khớp tên một volume ở `spec.volumes[]` |
| `volumeMounts[].mountPath` | Trong container | Thư mục/đường dẫn mà container truy cập volume |
| `volumeMounts[].readOnly` | Trong container | Khi `true`, mount này không cho ghi từ container đó |
| `volumeMounts[].subPath` | Trong container, tùy chọn | Chỉ mount một đường dẫn con trong volume thay vì toàn bộ volume |

Ví dụ tối giản, chỉ là đoạn cấu trúc để nhìn quan hệ:

~~~yaml
spec:
  volumes:
    - name: shared-data
      emptyDir: {}
  containers:
    - name: writer
      image: busybox:1.36
      volumeMounts:
        - name: shared-data
          mountPath: /work
    - name: reader
      image: busybox:1.36
      volumeMounts:
        - name: shared-data
          mountPath: /incoming
          readOnly: true
~~~

Đoạn YAML trên **chưa phải một Pod chạy được** vì còn thiếu lệnh giữ tiến trình hoạt động và metadata, nhưng cho thấy cùng một `name: shared-data` xuất hiện trong cả hai container. Mỗi container có thể chọn `mountPath` khác nhau.

### 2.1. Tên volume khác tên thư mục

Tên volume `shared-data` chỉ là tên nội bộ trong Pod; nó không bắt buộc là tên thư mục. Nếu đổi mount của reader từ `/incoming` sang `/reports`, nội dung volume không thay đổi, chỉ đường dẫn reader dùng để truy cập được đổi tương ứng.

Ngược lại, nếu writer mount volume `shared-data` nhưng reader mount một volume **khác**, dù cả hai đều đặt `mountPath: /work`, dữ liệu không được chia sẻ. Hai vùng nhớ/file giống tên đường dẫn không phải bằng chứng chúng trỏ tới cùng một volume.

### 2.2. Mount có thể che nội dung có sẵn trong image

Giả sử image đã đóng gói file `/app/config/default.yaml`. Khi mount một volume vào **cả thư mục `/app/config`**, nội dung gốc của thư mục trong image có thể bị vùng mount che khuất trong lúc container chạy. File ở image không nhất thiết bị xóa, nhưng nó không còn hiện ra tại đường dẫn đã được mount.

Điều này giải thích vì sao một ứng dụng có thể báo “mất cấu hình” sau khi mount ConfigMap hoặc PVC vào đúng thư mục chứa file mặc định. Để tránh, cân nhắc mount ở thư mục con riêng hoặc cấu hình ứng dụng đọc từ đường dẫn đã mount; khi dùng `subPath`, cần hiểu thêm giới hạn cập nhật cấu hình sẽ trình bày ở phần sau.

## 3. Chọn loại volume theo vòng đời dữ liệu

**Không phải mọi volume đều có cùng mục tiêu và thời gian tồn tại.** Một số dùng làm vùng làm việc tạm của Pod, một số lấy dữ liệu cấu hình từ API, và một số dựa trên hạ tầng lưu trữ bền vững.

| Loại | Nguồn dữ liệu / cách dùng | Chia sẻ giữa container trong Pod? | Vòng đời và giới hạn chính |
| --- | --- | --- | --- |
| `emptyDir` | Vùng làm việc tạm; bộ đệm, file do container tạo, dữ liệu trung gian | Có, khi cùng mount tên volume | Tồn tại trong vòng đời Pod trên node; dữ liệu mất khi Pod bị loại khỏi node |
| `emptyDir.medium: Memory` | `emptyDir` dùng tmpfs trong bộ nhớ trên hệ thống hỗ trợ | Có | Không bền; dữ liệu tính vào mức dùng bộ nhớ, cần quản lý dung lượng |
| `configMap` | Nội dung cấu hình không bí mật được Kubernetes cung cấp | Có, mount vào nhiều container | Thường mount chỉ đọc; cập nhật cấu hình không tức thời |
| `secret` | Dữ liệu nhạy cảm được cung cấp cho container | Có, khi từng container được phép mount | Volume được mount chỉ đọc; phải bảo vệ Secret và quyền truy cập |
| `projected` | Tổng hợp nhiều nguồn như ConfigMap, Secret, token ServiceAccount | Có | Phù hợp cấu hình/token; theo quy tắc của từng nguồn và cơ chế cập nhật |
| `persistentVolumeClaim` | Hệ thống lưu trữ được cung cấp qua PVC/PV và driver | Có | Có thể giữ dữ liệu qua Pod bị xóa/tạo lại nếu PVC/PV vẫn tồn tại và storage hỗ trợ |
| `hostPath` | Đường dẫn trên filesystem của node | Có về mặt kỹ thuật | Rủi ro bảo mật và phụ thuộc node; không nên dùng như mặc định cho ứng dụng |

Không nên dùng `hostPath` để “thay thế PVC nhanh” trong môi trường nhiều node: file gắn với một node cụ thể, quyền host có thể bị mở rộng và Pod được xếp sang node khác không tự có dữ liệu tương ứng.

### 3.1. Vì sao emptyDir là lựa chọn đầu tiên cho file tạm giữa sidecar?

`emptyDir` được tạo khi Pod được gán lên node. Ban đầu nó là thư mục trống (trừ khi có bước khởi tạo ghi nội dung). Nhiều container trong **cùng Pod** có thể đọc/ghi vào thư mục đó theo quyền filesystem.

Khi một container crash rồi kubelet khởi động lại **container trong cùng Pod**, `emptyDir` vẫn thuộc Pod hiện tại nên dữ liệu thường được giữ. Khi Pod bị xóa, bị evict hoặc được tạo lại với **UID khác**, `emptyDir` của Pod cũ không được mang sang Pod mới.

Điểm cần ghi nhớ: **`emptyDir` là “dùng chung trong Pod”, không phải “lưu trữ lâu dài”**.

## 4. Thực hành đầy đủ: writer và reader dùng chung emptyDir

Bài lab này không cần StorageClass hay PVC, chỉ cần một cluster chạy được Pod và có quyền tạo Pod trong namespace thử nghiệm. Image `busybox:1.36` chứa shell và tiện ích xử lý file để dễ theo dõi.

### 4.1. Chuẩn bị môi trường

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace volume-lab
~~~

Chỉ tạo `volume-lab` khi bạn chắc chắn đang dùng cluster thử nghiệm và namespace này chưa chứa tài nguyên của người khác. Nếu thiếu quyền `create namespaces`, hãy sử dụng namespace thử nghiệm do quản trị viên cung cấp rồi thay tên trong các lệnh tương ứng.

Có thể kiểm tra quyền:

~~~bash
kubectl auth can-i create pods -n volume-lab
kubectl auth can-i get pods -n volume-lab
kubectl auth can-i create pods/exec -n volume-lab
~~~

Nếu trả `no`, cần quyền phù hợp theo RBAC; việc đổi tên namespace không tự cấp quyền.

### 4.2. Manifest cho hai container chia sẻ một volume

Tạo tệp `shared-emptydir.yaml` trên máy đang chạy `kubectl`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: shared-volume-demo
  labels:
    app: shared-volume-demo
spec:
  restartPolicy: Always
  volumes:
    - name: common-data
      emptyDir:
        sizeLimit: 64Mi
  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          count=0
          while true; do
            count=$((count + 1))
            printf 'version=%s\n' "$count" > /data/message.tmp
            mv /data/message.tmp /data/message.txt
            echo "writer published version=$count"
            sleep 5
          done
      volumeMounts:
        - name: common-data
          mountPath: /data
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
          ephemeral-storage: 16Mi
        limits:
          memory: 64Mi
          ephemeral-storage: 128Mi
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          while true; do
            if [ -f /incoming/message.txt ]; then
              cat /incoming/message.txt
            else
              echo "waiting for writer"
            fi
            sleep 5
          done
      volumeMounts:
        - name: common-data
          mountPath: /incoming
          readOnly: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
~~~

**Giải thích cấu hình:**

1. `spec.volumes[0]` đặt tên `common-data` và khai báo loại `emptyDir`. Giới hạn `64Mi` nhằm giảm nguy cơ ghi dữ liệu tạm không kiểm soát; đây không phải dung lượng được bảo đảm cấp trước.
2. Container `writer` gắn `common-data` tại `/data`, mỗi 5 giây tạo nội dung mới.
3. Container `reader` gắn **cùng** `common-data` tại `/incoming` và dùng `readOnly: true`. Reader có thể đọc file nhưng không ghi qua mount này.
4. Writer ghi vào file tạm `message.tmp` rồi dùng `mv` để thay `message.txt` **trên cùng filesystem**. Cách này giúp reader ít gặp file đang được ghi dở hơn so với ghi đè trực tiếp lên file đích.
5. Hai container có tài nguyên `requests`/`limits` riêng, nhưng cùng dùng volume của Pod. Dung lượng `emptyDir` vẫn là tài nguyên tạm trên node và có thể chịu chính sách eviction.
6. `restartPolicy: Always` áp dụng ở cấp Pod, phù hợp với container chạy vòng lặp liên tục; khi container kết thúc, kubelet có thể restart container theo policy.

**Lưu ý:** cách dùng `mv` minh họa việc thay file nguyên tử trong một hệ thống tệp cục bộ khi file nguồn và đích nằm cùng volume. Nó không tự giải quyết bài toán nhiều writer cạnh tranh hoặc các bảo đảm đồng bộ dữ liệu lên thiết bị lưu trữ trước khi mất điện.

### 4.3. Triển khai và kiểm tra Pod

~~~bash
kubectl -n volume-lab apply -f shared-emptydir.yaml
kubectl -n volume-lab wait --for=condition=Ready pod/shared-volume-demo --timeout=120s
kubectl -n volume-lab get pod shared-volume-demo -o wide
kubectl -n volume-lab describe pod shared-volume-demo
~~~

Kết quả kỳ vọng:

- `READY` là `2/2` vì cả writer và reader đang chạy và sẵn sàng theo điều kiện container thông thường.
- `describe pod` liệt kê volume `common-data` kiểu `EmptyDir` và hai phần mount với đường dẫn khác nhau.
- Pod có **một** IP và được gán **một** Node. Hai container chạy trên cùng node đó.

Nếu Pod `Pending`, xem Events và requests/node capacity; nếu `ImagePullBackOff`, kiểm tra registry; nếu `ContainerCreating` kéo dài, xem Events về tạo sandbox hoặc volume mount. Đừng khẳng định chức năng volume lỗi khi Pod còn chưa chạy được.

### 4.4. Quan sát dữ liệu được chia sẻ

~~~bash
kubectl -n volume-lab logs shared-volume-demo -c writer --tail=10
kubectl -n volume-lab logs shared-volume-demo -c reader --tail=10
kubectl -n volume-lab exec shared-volume-demo -c writer -- cat /data/message.txt
kubectl -n volume-lab exec shared-volume-demo -c reader -- cat /incoming/message.txt
~~~

Bạn có thể thấy:

~~~text
writer: version=7 tại /data/message.txt
reader: version=7 tại /incoming/message.txt
~~~

Số version là minh họa; vì writer cập nhật mỗi 5 giây, hai lần đọc ở thời điểm khác nhau có thể thấy **version khác nhau**. Quan trọng là reader nhìn thấy file từ vùng mount dùng chung.

Để kiểm chứng tường minh, ghi file đánh dấu trong writer rồi đọc từ reader:

~~~bash
kubectl -n volume-lab exec shared-volume-demo -c writer -- sh -c 'printf "shared-by-volume\n" > /data/marker.txt'
kubectl -n volume-lab exec shared-volume-demo -c reader -- cat /incoming/marker.txt
~~~

**PASS:** lệnh thứ hai in `shared-by-volume`. Đây là bằng chứng file được chia sẻ qua volume chứ không phải vì hai container tự dùng chung lớp filesystem.

Thử mount chỉ đọc của reader:

~~~bash
kubectl -n volume-lab exec shared-volume-demo -c reader -- sh -c 'echo test > /incoming/new.txt'
~~~

**Kỳ vọng lệnh này thất bại với lỗi chỉ đọc filesystem**. Đây là kết quả đúng của `readOnly: true`; nó không chứng minh cả volume không thể ghi, vì writer vẫn đang ghi qua mount có quyền ghi.

### 4.5. Xác minh sự khác nhau giữa restart container và thay Pod

Ghi lại Pod UID và restart count:

~~~bash
kubectl -n volume-lab get pod shared-volume-demo -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n volume-lab get pod shared-volume-demo -o jsonpath='{.status.containerStatuses[?(@.name=="writer")].restartCount}{"\n"}'
kubectl -n volume-lab exec shared-volume-demo -c reader -- cat /incoming/marker.txt
~~~

Nếu muốn **chủ động** kiểm chứng container restart, chỉ làm trên namespace/cluster lab mà bạn sở hữu. Lệnh sau kết thúc PID 1 **bên trong container writer**; phiên `exec` có thể trả lỗi do container mất kết nối:

~~~bash
kubectl -n volume-lab exec shared-volume-demo -c writer -- sh -c 'kill -KILL 1'
~~~

Sau khi kubelet khởi chạy lại writer, quan sát:

~~~bash
kubectl -n volume-lab get pod shared-volume-demo
kubectl -n volume-lab get pod shared-volume-demo -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n volume-lab get pod shared-volume-demo -o jsonpath='{.status.containerStatuses[?(@.name=="writer")].restartCount}{"\n"}'
kubectl -n volume-lab exec shared-volume-demo -c reader -- cat /incoming/marker.txt
~~~

**Kỳ vọng:** Pod UID giữ nguyên, `restartCount` của writer tăng, marker vẫn có thể được reader đọc. `emptyDir` thuộc **Pod**, nên container instance mới có thể mount lại volume đó.

Tiếp theo, nếu muốn kiểm chứng dữ liệu mất khi **xóa Pod**, thực hiện trong lab:

~~~bash
kubectl -n volume-lab delete pod shared-volume-demo --wait=true
kubectl -n volume-lab apply -f shared-emptydir.yaml
kubectl -n volume-lab wait --for=condition=Ready pod/shared-volume-demo --timeout=120s
kubectl -n volume-lab get pod shared-volume-demo -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n volume-lab exec shared-volume-demo -c reader -- sh -c 'test ! -e /incoming/marker.txt && echo "old marker absent"'
~~~

**Kỳ vọng:** Pod mới có UID mới; file `marker.txt` **không còn** vì không được tạo lại trong vòng đời Pod mới. Writer vẫn tạo `message.txt` mới nên chỉ kiểm tra sự tồn tại của `message.txt` **không đủ để chứng minh dữ liệu cũ tồn tại**.

Đây là điểm phân biệt quan trọng giữa lưu trữ tạm dùng chung và lưu trữ bền vững.

## 5. Init container: ghi dữ liệu chuẩn bị, container chính đọc

Một kiểu phối hợp phổ biến là **init container** chuẩn bị dữ liệu trước khi container ứng dụng chạy. Init container thông thường chạy xong rồi kết thúc thành công; container chính chỉ bắt đầu sau khi các init container bắt buộc hoàn tất.

Ví dụ tạo trang HTML từ init container, sau đó NGINX phục vụ chính file đó. Tạo `init-shared-volume.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: init-volume-demo
spec:
  volumes:
    - name: web-content
      emptyDir: {}
  initContainers:
    - name: generate-index
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          printf '<h1>Content generated by init container</h1>\n' \
            > /work/index.html
      volumeMounts:
        - name: web-content
          mountPath: /work
  containers:
    - name: web
      image: nginx:1.27-alpine
      ports:
        - containerPort: 80
      volumeMounts:
        - name: web-content
          mountPath: /usr/share/nginx/html
          readOnly: true
~~~

Áp dụng và kiểm tra:

~~~bash
kubectl -n volume-lab apply -f init-shared-volume.yaml
kubectl -n volume-lab wait --for=condition=Ready pod/init-volume-demo --timeout=120s
kubectl -n volume-lab get pod init-volume-demo
kubectl -n volume-lab exec init-volume-demo -c web -- cat /usr/share/nginx/html/index.html
~~~

**PASS:** container web đọc được nội dung do init container tạo. Ở đây volume `web-content` tồn tại xuyên qua thời điểm init container kết thúc và container chính khởi chạy, vì **cả hai thuộc cùng Pod**.

Ưu điểm của mẫu này là tách thao tác chuẩn bị (tạo file, tải dữ liệu, chuyển cấu hình) khỏi tiến trình phục vụ. Tuy nhiên:

- Init container hoàn tất trước; nó không tiếp tục đồng bộ file khi ứng dụng đang chạy. Muốn cập nhật liên tục, cần sidecar đang chạy hoặc cơ chế khác.
- Nội dung trong `emptyDir` vẫn mất khi Pod bị xóa/tạo lại; Pod mới sẽ chạy lại init container để tạo dữ liệu mới.
- Mount `web-content` vào `/usr/share/nginx/html` che nội dung thư mục NGINX có sẵn từ image trong lúc container chạy. Trong ví dụ, đó chính là hành vi mong muốn.

### 5.1. Khi nào dùng sidecar thay init container?

| Nhu cầu | Mẫu thường phù hợp |
| --- | --- |
| Chuẩn bị một file trước khi ứng dụng bắt đầu | Init container + volume chung |
| Liên tục chuyển đổi hoặc cập nhật file trong khi ứng dụng chạy | Sidecar + volume chung |
| Chia sẻ file cấu hình không bí mật | ConfigMap volume (thường không cần container writer) |
| Chia sẻ bí mật ở dạng file | Secret volume, mount đúng container cần dùng |
| Giữ dữ liệu qua việc tạo Pod mới | PVC/PV và hệ thống storage phù hợp |

Ví dụ sidecar đọc log của ứng dụng từ volume chỉ có ý nghĩa khi ứng dụng **bắt buộc** ghi log ra file. Trong Kubernetes, phương án ưu tiên cho log ứng dụng thông thường vẫn là xuất `stdout/stderr` để kubelet và hệ thống thu thập log xử lý, tránh tạo thêm vòng đời và đồng bộ file không cần thiết.

## 6. ConfigMap và Secret: volume dùng chung cho cấu hình

Khi mục tiêu không phải chia sẻ **file do ứng dụng ghi**, mà là phân phối **cấu hình** cho một hay nhiều container trong Pod, có thể dùng ConfigMap hoặc Secret làm nguồn volume.

### 6.1. Ví dụ ConfigMap mount cho hai container

Tạo ConfigMap trong namespace lab:

~~~bash
kubectl -n volume-lab create configmap app-settings \
  --from-literal=mode=staging \
  --from-literal=featureA=enabled
~~~

Trong ví dụ Bash trên, ký tự `\` ở cuối dòng nối câu lệnh trên shell Unix. Nếu sử dụng PowerShell, hãy viết lệnh `kubectl -n volume-lab create configmap app-settings --from-literal=mode=staging --from-literal=featureA=enabled` trên **một dòng**.

Ví dụ đoạn manifest gắn cùng ConfigMap vào hai container:

~~~yaml
spec:
  volumes:
    - name: settings
      configMap:
        name: app-settings
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: settings
          mountPath: /etc/myapp
          readOnly: true
    - name: inspector
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: settings
          mountPath: /settings
          readOnly: true
~~~

Đây là **đoạn minh họa** cần bổ sung `apiVersion`, `kind` và `metadata` nếu muốn tạo thành Pod độc lập. Container worker nhìn thấy file `/etc/myapp/mode`, container inspector nhìn thấy file `/settings/mode`. Giá trị trong file giống nhau vì cả hai mount từ cùng ConfigMap volume.

ConfigMap không phải nơi phù hợp để ứng dụng ghi dữ liệu hoạt động: volume từ ConfigMap được mount **chỉ đọc**. Nếu ứng dụng cần chỉnh file, có thể sao chép cấu hình ban đầu sang `emptyDir` bằng init container rồi ghi vào vùng làm việc đó. Khi chọn cách này, hãy định nghĩa rõ nguồn nào là “source of truth” và quy trình đồng bộ khi ConfigMap được cập nhật.

### 6.2. Cập nhật ConfigMap có lập tức phản ánh trong container không?

Không nên mặc định “đổi ConfigMap là file trong Pod đổi ngay lập tức”. Kubernetes cập nhật dữ liệu của ConfigMap volume **theo cơ chế cập nhật eventual** và phụ thuộc chu kỳ đồng bộ/cache của kubelet; ứng dụng còn phải chủ động đọc lại hoặc reload cấu hình.

Một ngoại lệ quan trọng: ConfigMap hoặc Secret được mount bằng **`subPath` không nhận các cập nhật tự động** từ nguồn volume trong Pod đang chạy theo cơ chế thông thường. Nếu ứng dụng đọc cấu hình **qua biến môi trường**, việc sửa ConfigMap cũng không tự làm thay đổi môi trường của tiến trình đã chạy; thường cần khởi động lại/rollout Pod theo chiến lược an toàn.

### 6.3. Secret và quyền truy cập

Secret có thể cung cấp file chứng chỉ, token hoặc mật khẩu dưới dạng volume. Nhưng **không nên mount mọi Secret vào mọi container trong Pod** chỉ vì các container cùng Pod:

- Chỉ container thực sự cần đọc bí mật mới nên khai báo mount đó.
- Không in file Secret vào log, không đưa giá trị vào bài lab hoặc repository.
- Quyền đọc Secret object qua Kubernetes API và quyền đọc file đã mount trong container là **hai vấn đề khác nhau**.
- Dữ liệu `data` của Secret được biểu diễn base64 trong API, **không phải mã hóa bảo mật tự thân**.
- Cần quản trị RBAC, chính sách mã hóa khi lưu, quy trình luân chuyển và phạm vi danh tính phù hợp.

Nếu nhiều container cùng mount một Secret, mỗi container được mount có thể đọc dữ liệu theo quyền filesystem của mount. Việc cô lập Secret trong namespace không thay thế được việc kiểm soát **container nào được cấp quyền truy cập bí mật**.

## 7. Khi cần lưu dữ liệu sau khi Pod bị thay thế: PVC

`emptyDir` phù hợp với cache/bộ đệm và file trung gian chỉ cần sống trong vòng đời Pod. Với dữ liệu phải tồn tại qua việc Pod bị xóa, rollout hoặc thay node (khi storage hỗ trợ), nên đánh giá **PersistentVolumeClaim (PVC)** và lớp lưu trữ tương ứng.

### 7.1. PVC được mount tương tự emptyDir

Trong Pod, cơ chế liên kết vẫn là `volumes[].name` và `volumeMounts[].name`. Khác biệt nằm ở **nguồn**:

~~~yaml
volumes:
  - name: persistent-data
    persistentVolumeClaim:
      claimName: app-data
containers:
  - name: writer
    image: busybox:1.36
    command: ["/bin/sh", "-c", "sleep 3600"]
    volumeMounts:
      - name: persistent-data
        mountPath: /data
  - name: reader
    image: busybox:1.36
    command: ["/bin/sh", "-c", "sleep 3600"]
    volumeMounts:
      - name: persistent-data
        mountPath: /incoming
        readOnly: true
~~~

Đây là **đoạn Pod spec minh họa**, không phải một manifest hoàn chỉnh. Cần có PVC tên `app-data` trong **cùng namespace với Pod**, và PVC phải được bind vào PV phù hợp. Pod không thể mount trực tiếp PVC từ namespace khác bằng cách chỉ ghi tên ở `claimName`.

Để minh họa PVC có thể được cấp phát tự động, khai báo một PVC như sau:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
~~~

Manifest PVC trên giả định cluster có **StorageClass mặc định** hoặc PV phù hợp đã tồn tại. Nếu không có, cần chỉ định `storageClassName` hợp lệ hoặc nhờ quản trị viên cung cấp storage. Với `volumeBindingMode: WaitForFirstConsumer`, PVC có thể ở `Pending` cho tới khi có Pod sử dụng volume và scheduler chọn nơi đặt phù hợp; đây không nhất thiết là lỗi.

### 7.2. Access mode không đồng nghĩa số container được phép mount

| Access mode | Ý nghĩa chính | Liên hệ với Pod nhiều container |
| --- | --- | --- |
| `ReadWriteOnce` (RWO) | Volume có thể được mount read-write bởi **một node tại một thời điểm** theo semantics của access mode | **Nhiều container trong cùng một Pod** trên cùng node có thể dùng chung; RWO không có nghĩa “chỉ một container” |
| `ReadOnlyMany` (ROX) | Volume có thể được mount chỉ đọc bởi nhiều node nếu driver/storage hỗ trợ | Phù hợp chia sẻ dữ liệu chỉ đọc, không phải cho writer cập nhật |
| `ReadWriteMany` (RWX) | Volume có thể được mount read-write bởi nhiều node nếu driver/storage hỗ trợ | Chỉ cần khi thiết kế phải chia sẻ dữ liệu qua nhiều node/Pod có hỗ trợ, không phải điều kiện cho hai container trong một Pod |
| `ReadWriteOncePod` (RWOP) | Khi cluster/CSI hỗ trợ, bảo đảm volume được mount read-write bởi **một Pod** trên toàn cluster | Vẫn có thể có nhiều container **trong cùng Pod đó** dùng volume; không phải “một container” |

Access mode là yêu cầu và ràng buộc **attach/mount theo node hoặc Pod**, không phải cơ chế khóa file. Hai tiến trình cùng ghi file vẫn có nguy cơ race condition và cần đồng bộ theo thiết kế ứng dụng.

### 7.3. Dùng PVC có tự bảo đảm dữ liệu bền vững tuyệt đối?

Không. PVC `Bound` cho thấy yêu cầu đã được gắn với PV, nhưng chưa chứng minh driver mount thành công, file có thể ghi được, backend có backup hoặc dữ liệu chịu được mất cả vùng địa lý.

Các câu hỏi cần trả lời trong hệ thống thật:

- Driver và StorageClass hỗ trợ zone/node nào? Có cơ chế attach/detach khi Pod được xếp sang node khác không?
- Có backup, snapshot, kiểm tra restore và mã hóa phù hợp không?
- Access mode có phù hợp với số Pod, mô hình ghi đồng thời và topology không?
- Reclaim policy là `Delete` hay `Retain` nếu PVC bị xóa?
- Ứng dụng có yêu cầu nhất quán và khóa file, hay cần thiết kế cơ sở dữ liệu riêng?

PVC giúp **tách vòng đời lưu trữ khỏi vòng đời Pod** khi storage được cấu hình phù hợp. Nó không biến nhiều replica ứng dụng thành một hệ thống đồng bộ dữ liệu tự động.

## 8. Quyền truy cập file khi nhiều container mount cùng volume

Volume dùng chung **không tự cấp mọi quyền đọc/ghi**. Quyền truy cập còn do:

- UID/GID của tiến trình trong từng container.
- Ownership và mode của file/thư mục đã được mount.
- Tùy chọn `readOnly` tại mount.
- `securityContext` của container và Pod, cơ chế `fsGroup` (khi loại volume/driver hỗ trợ).
- Chính sách bảo mật của cluster và hệ thống tệp thực tế.

Ví dụ writer chạy UID 1000, tạo file có mode `0600`; reader chạy UID 2000 có mount read-write nhưng vẫn có thể bị **Permission denied** vì quyền Unix filesystem. Ngược lại, reader có quyền filesystem ghi nhưng được gắn `readOnly: true` thì không thể ghi qua mount đó.

### 8.1. Ví dụ thiết kế quyền nhóm

~~~yaml
spec:
  securityContext:
    fsGroup: 2000
  volumes:
    - name: shared-data
      emptyDir: {}
  containers:
    - name: writer
      image: busybox:1.36
      securityContext:
        runAsUser: 1000
        runAsGroup: 2000
      volumeMounts:
        - name: shared-data
          mountPath: /data
    - name: reader
      image: busybox:1.36
      securityContext:
        runAsUser: 1001
        runAsGroup: 2000
      volumeMounts:
        - name: shared-data
          mountPath: /incoming
          readOnly: true
~~~

Đây là **đoạn cấu hình minh họa về danh tính và quyền**, chưa có các `command` giữ container hoạt động. `fsGroup` có thể giúp thiết lập quyền nhóm đối với những loại volume hỗ trợ, nhưng **không tự bảo đảm mọi file tạo sau đó có đúng mode hoặc group mà ứng dụng mong đợi**. Nếu writer tạo file `0600`, reader không đọc được dù chúng cùng GID; cần thiết kế `umask`, mode của file, quyền trên thư mục và chính sách bảo mật phù hợp.

Một số CSI driver, dạng filesystem hoặc volume có cách xử lý `fsGroup` khác nhau; khi lỗi, nên dựa trên thông tin driver và Events thay vì tự động chuyển toàn bộ Pod chạy root.

### 8.2. mountPath, readOnlyRootFilesystem và quyền container

`securityContext.readOnlyRootFilesystem: true` làm filesystem gốc của container chỉ đọc, nhưng một volume phù hợp vẫn có thể được mount **có quyền ghi** tại một đường dẫn riêng, tùy policy và loại volume. Đây là cách hữu ích để hạn chế vùng ghi được của tiến trình.

Ví dụ, một ứng dụng có thể chạy root filesystem chỉ đọc, nhưng ghi cache tạm vào `/cache` gắn từ `emptyDir`. Cần kiểm tra image có phụ thuộc những đường dẫn ghi khác như `/tmp` hay `/var/run` không.

Không dùng `chmod 777` hoặc chạy root như biện pháp khắc phục mặc định cho lỗi chia sẻ file. Trước hết xác định UID/GID thực tế, mode, mount read-only và khả năng hỗ trợ của volume.

## 9. Đồng bộ khi nhiều container cùng đọc/ghi

**Chia sẻ volume không đồng nghĩa dữ liệu luôn nhất quán đối với ứng dụng.** Một reader có thể đọc giữa lúc writer đang ghi dở; hai writer có thể ghi đè nhau; một file được tạo xong nhưng chưa được flush có thể không có bảo đảm bền vững qua sự cố máy.

### 9.1. Mẫu xuất bản file mới bằng rename

~~~sh
# Writer ghi file tạm trên cùng volume
printf 'report-v2\n' > /shared/report.tmp
mv /shared/report.tmp /shared/report.txt

# Reader đọc file được công bố
cat /shared/report.txt
~~~

Trên hệ thống tệp có hỗ trợ đổi tên nguyên tử trong cùng filesystem, thao tác đổi tên giúp reader quan sát **file cũ hoặc file mới**, hạn chế việc nhìn thấy file đích bị ghi nửa chừng. Tuy nhiên:

- Mẫu này giả định **một writer** hoặc có cơ chế điều phối writer riêng.
- Nếu reader mở file trước rename, nó có thể tiếp tục đọc nội dung cũ qua file descriptor đã mở.
- Rename nguyên tử không tự bảo đảm dữ liệu đã `fsync` xuống thiết bị lưu trữ.
- Mount qua filesystem mạng hoặc driver đặc biệt cần kiểm tra bảo đảm cụ thể.

Đối với hệ thống nhiều writer, có thể cần file lock phù hợp, giao thức ứng dụng, hàng đợi hoặc cơ sở dữ liệu. `emptyDir` không tự cung cấp transaction, mutex hoặc consistency protocol.

### 9.2. Khi nào nên chia sẻ file, khi nào nên dùng mạng?

| Nhu cầu | Cách trao đổi thường phù hợp |
| --- | --- |
| Hai container trong **cùng Pod** cần file tạm hoặc dữ liệu chuyển đổi | Volume chung như `emptyDir` |
| Container chính và init container chia sẻ dữ liệu khởi tạo | Volume chung trong Pod |
| Các Pod khác nhau gọi API của nhau | Service/DNS, HTTP/gRPC hoặc giao thức mạng |
| Nhiều Pod đọc/ghi dữ liệu bền vững | Storage hỗ trợ tương ứng, hoặc hệ thống dữ liệu có thiết kế đồng bộ |
| Truyền tin sự kiện theo luồng giữa nhiều workload | Message broker, stream hoặc API phù hợp |

Mọi container trong cùng Pod được lên lịch **cùng một node**; chúng thường có cùng vòng đời triển khai và cùng khả năng bị thay thế khi Pod bị xóa. Không nên nhồi nhiều service độc lập vào một Pod chỉ để chia sẻ file nếu chúng cần scale, rollout và chịu lỗi độc lập.

## 10. Khắc phục sự cố volume theo từng lớp

Đầu tiên quan sát **Pod đang ở trạng thái nào**, sau đó kiểm tra volume/mount, rồi mới kiểm tra chương trình và quyền filesystem:

~~~bash
kubectl -n volume-lab get pods -o wide
kubectl -n volume-lab describe pod shared-volume-demo
kubectl -n volume-lab get events --sort-by=.lastTimestamp
kubectl -n volume-lab logs shared-volume-demo -c writer --tail=50
kubectl -n volume-lab logs shared-volume-demo -c reader --tail=50
~~~

Nếu Pod đã Running, kiểm tra đường dẫn từ **từng container**:

~~~bash
kubectl -n volume-lab exec shared-volume-demo -c writer -- ls -la /data
kubectl -n volume-lab exec shared-volume-demo -c reader -- ls -la /incoming
kubectl -n volume-lab exec shared-volume-demo -c writer -- id
kubectl -n volume-lab exec shared-volume-demo -c reader -- id
~~~

| Triệu chứng | Khả năng cần điều tra | Kiểm tra cụ thể |
| --- | --- | --- |
| Pod `Pending` | Scheduler chưa tìm được node theo tài nguyên/ràng buộc, PVC chờ binding | `describe pod`, Events, node và StorageClass |
| Pod `ContainerCreating` kéo dài | Mount volume, attach/storage driver hoặc tạo sandbox lỗi | Events `FailedMount`/`FailedAttachVolume` nếu có |
| Reader báo `No such file or directory` | Sai `mountPath`, sai tên file, writer chưa tạo file, hai container không cùng volume | So sánh `volumes[].name` với từng `volumeMounts[].name` và `ls` |
| Reader báo `Permission denied` | UID/GID, mode file/thư mục, `fsGroup` hoặc read-only mount | `id`, `ls -ln`, securityContext, Events |
| Writer báo `Read-only file system` | Mount sai `readOnly` hoặc đang ghi vào vùng chỉ đọc | Xem volumeMount, `readOnlyRootFilesystem`, đường dẫn thật |
| File biến mất sau rollout | Pod mới dùng `emptyDir` trống | So sánh Pod UID, controller rollout và loại volume |
| Pod bị evict / disk pressure | Dung lượng ephemeral storage của node hoặc Pod bị vượt | `describe pod/node`, resource limits, Events |
| PVC `Pending` | Không có PV/StorageClass phù hợp hoặc đang `WaitForFirstConsumer` | `describe pvc` và Events |
| PVC `Bound` nhưng Pod không mount | Driver CSI, node affinity, multi-attach, quyền/backend | `describe pod`, Events, trạng thái attach/mount |
| ConfigMap mount đọc được nhưng không thay đổi | Cập nhật có độ trễ, ứng dụng chưa reload hoặc dùng `subPath` | Kiểm tra loại mount, thời điểm update và hành vi ứng dụng |

### 10.1. Cách đọc trạng thái và log

`kubectl get pod` hiển thị trạng thái tổng hợp. Container có thể `CrashLoopBackOff` do thiếu file cấu hình hoặc không ghi được thư mục cần thiết. Điều đó không có nghĩa Kubernetes tự động “làm mới” `emptyDir`; nếu Pod UID không đổi, dữ liệu trên `emptyDir` vẫn thuộc Pod đó.

Khi container crash liên tục:

~~~bash
kubectl -n volume-lab describe pod shared-volume-demo
kubectl -n volume-lab logs shared-volume-demo -c writer --previous
~~~

`--previous` lấy log của container instance trước trong cùng Pod nếu còn được runtime giữ lại. Nếu Pod đã bị thay thế, phải tìm Pod cũ trong hệ thống log tập trung; log của Pod mới không mặc định chứa log container trước đó.

### 10.2. Phân biệt đầy ổ và đầy bộ nhớ

Với `emptyDir` mặc định trên storage của node, dữ liệu có thể tiêu thụ **local ephemeral storage** và góp phần vào disk pressure hoặc eviction. Các filesystem cấu hình kiểu `emptyDir.medium: Memory` dùng bộ nhớ; dữ liệu dạng tmpfs được tính vào mức dùng memory của container ghi file và bị giới hạn bởi điều kiện bộ nhớ liên quan. `sizeLimit` giúp ràng buộc dung lượng, nhưng không nên coi đây là bảo đảm dự phòng tài nguyên trước cho Pod.

Khi Pod `Evicted`, hãy xem Events, node conditions và mức dùng thực tế thay vì chỉ tăng giới hạn. Xóa dữ liệu không còn cần thiết, đặt requests/limits thích hợp và thiết kế dung lượng theo tải có thể giúp phòng ngừa.

### 10.3. Không dùng volume làm lối tắt để vượt RBAC

Quyền đọc Secret/ConfigMap ở API và quyền đọc file trong container là các lớp khác nhau. Nếu một container đã được mount file nhạy cảm, tiến trình có quyền filesystem thích hợp có thể đọc file đó dù nó không có RBAC trực tiếp để `get secret` qua API. Vì vậy bảo vệ dữ liệu trong Pod phải dựa vào **thiết kế mount, securityContext, quyền tiến trình và quản lý Secret**; không chỉ dựa vào phân quyền API.

## 11. Bài tập vận dụng

1. **Phân tích mount:** writer mount volume `shared` tại `/producer`, reader mount cùng volume tại `/consumer`. File writer tạo ở `/producer/a.txt` sẽ xuất hiện tại đâu trong reader? Vì sao?
2. **Quan sát vòng đời:** dùng Pod `shared-volume-demo`, ghi `marker.txt`, restart container writer rồi kiểm tra dữ liệu. Sau đó xóa/tạo lại Pod và giải thích vì sao marker không còn.
3. **Thử readOnly:** vì sao reader không ghi được vào `/incoming` dù writer vẫn ghi được vào `/data` của cùng volume?
4. **Lựa chọn volume:** một ứng dụng tạo thumbnail tạm để sidecar tải lên object storage; nếu mất Pod thì có thể tạo lại thumbnail. Chọn `emptyDir` hay PVC? Điều gì thay đổi nếu file là dữ liệu gốc không thể tái tạo?
5. **Đồng bộ:** reader đôi khi đọc được JSON thiếu dấu `}` khi writer cập nhật file. Hãy đề xuất một cách xuất bản file an toàn hơn và nêu giới hạn khi có nhiều writer.
6. **Quyền:** writer chạy UID 1000, tạo file mode `0600`; reader chạy UID 1001 và cùng nhóm 2000. Reader có đọc được không? Vì sao `fsGroup` chưa chắc đủ?
7. **ConfigMap:** vì sao ConfigMap volume thường không phải nơi writer ghi file mới, và tại sao sửa ConfigMap có thể chưa thay đổi dữ liệu mount trong container dùng `subPath`?
8. **PVC:** hai container cùng Pod mount một PVC `ReadWriteOnce`. Cấu hình có bị từ chối chỉ vì có hai container không? Khi nào mới cần cân nhắc `ReadWriteMany`?
9. **Sự cố:** Pod `ContainerCreating` và Events có `FailedMount`. Hãy nêu ba nhóm nguyên nhân cần kiểm tra trước khi sửa image hoặc logic xử lý file.
10. **Thiết kế:** vì sao không nên đưa hai ứng dụng cần scale độc lập vào cùng một Pod chỉ để dùng chung filesystem?

### Gợi ý tự kiểm tra

- Câu 1: `/consumer/a.txt`, vì cả hai mount cùng volume và đường dẫn nội bộ có thể khác.
- Câu 2: restart container trong cùng Pod giữ `emptyDir`; Pod UID mới có `emptyDir` mới, không mang marker cũ.
- Câu 3: `readOnly` áp dụng **trên mount của reader**, không buộc mount writer thành chỉ đọc.
- Câu 4: file tạm tái tạo được dùng `emptyDir`; dữ liệu cần giữ phải đánh giá PVC, object storage và backup.
- Câu 5: ghi file tạm + rename cùng filesystem khi có bảo đảm phù hợp; nhiều writer vẫn cần điều phối/khóa.
- Câu 6: mode `0600` chỉ cho owner đọc/ghi; cùng group chưa đủ nếu group không có bit đọc.
- Câu 7: ConfigMap là nguồn cấu hình mount read-only; `subPath` không nhận cập nhật tự động như mount toàn volume.
- Câu 8: không; RWO chủ yếu ràng buộc node. RWX liên quan nhu cầu ghi từ nhiều node khi driver hỗ trợ.
- Câu 9: PVC binding/StorageClass, CSI attach/mount, quyền filesystem hoặc cấu hình volume/node.
- Câu 10: hai container trong một Pod cùng được lên lịch và cùng vòng đời Pod; không thể scale/rollout độc lập theo cách hai workload riêng làm được.

## 12. Dọn dẹp sau thực hành

Khi đã ghi kết quả và chắc chắn namespace `volume-lab` chỉ chứa tài nguyên thử nghiệm của bạn:

~~~bash
kubectl -n volume-lab get pods
kubectl -n volume-lab get configmaps
kubectl -n volume-lab get pvc
kubectl delete namespace volume-lab
~~~

**Chỉ xóa namespace do bạn tạo cho bài lab.** Xóa namespace cũng xóa các tài nguyên namespaced bên trong; nếu có PVC được tạo thêm trong quá trình thử nghiệm, xóa PVC có thể làm backend storage xóa volume theo reclaim policy. Đừng coi `kubectl get all` là danh sách đầy đủ mọi loại tài nguyên cần rà soát trước khi xóa.

## Ghi nhớ

Để các container **trong cùng Pod** chia sẻ file, khai báo một volume ở `spec.volumes` và mount **cùng tên volume** vào từng container qua `volumeMounts`. `mountPath` có thể khác nhau; `readOnly`, UID/GID và quyền filesystem quyết định tiến trình nào được đọc hoặc ghi. `emptyDir` phù hợp với dữ liệu tạm và vẫn tồn tại qua restart container trong cùng Pod, nhưng **không tồn tại qua Pod bị thay thế**. ConfigMap/Secret cung cấp nội dung cấu hình qua mount chỉ đọc, còn PVC/PV phục vụ nhu cầu lưu trữ tách khỏi vòng đời Pod khi driver hỗ trợ. Việc chia sẻ volume không tự tạo đồng bộ, bảo mật hay độ bền dữ liệu; thiết kế cần xét **vòng đời Pod, quyền truy cập, cập nhật đồng thời và đặc tính storage** trước khi vận hành thật.
