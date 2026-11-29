# Chọn key, đường dẫn và quyền tệp khi gắn cấu hình

Một ứng dụng có ba file cấu hình: `application.yaml`, `logging.properties` và `feature-flags.json`. Đội phát triển muốn container chỉ nhìn thấy hai file đầu; `application.yaml` phải được đặt tại `/etc/shop/app/config.yaml`, còn `logging.properties` phải được đặt tại `/etc/shop/logging.properties`. Hai file cũng cần quyền đọc phù hợp với tài khoản chạy ứng dụng. Trong Kubernetes, **không cần đóng gói lại image chỉ để thay đổi nội dung và đường dẫn cấu hình**: có thể lưu cấu hình không nhạy cảm trong **ConfigMap**, rồi lựa chọn key, đường dẫn tương đối và mode khi dự phóng nó thành volume.

Tuy nhiên, việc dùng ConfigMap volume không đơn giản là “copy file vào container”. Có nhiều câu hỏi phải trả lời đúng:

- Mỗi key của ConfigMap sẽ trở thành file nào?
- Khi khai báo `items`, key nào được mount và key nào bị loại khỏi volume?
- `path` khác `mountPath` và `subPath` như thế nào?
- `defaultMode`/`mode` có thật sự biến volume thành writable không?
- Vì sao sửa ConfigMap nhưng file trong container không đổi ngay, hoặc không bao giờ đổi nếu dùng `subPath`?
- Làm sao chọn quyền đọc file khi chạy ứng dụng non-root mà không cấp quyền quá rộng?

Bài thuộc chương **ConfigMap** của lộ trình Kubernetes: từ Pod, Deployment, Service tới networking, lưu trữ, scheduling, RBAC, giám sát và vận hành an toàn theo trạng thái mong muốn. Trọng tâm ở đây là **cách lựa chọn file dự phóng từ ConfigMap và thiết kế quyền truy cập**, không phải biến ConfigMap thành kho bí mật hay ổ đĩa ghi dữ liệu ứng dụng.

Sau bài này, bạn sẽ có thể tự viết manifest dùng `volumes[].configMap.items`, `defaultMode` và `volumeMounts`, kiểm tra file thực tế trong Pod, xác định lỗi mount/permission, và lựa chọn phương án cập nhật cấu hình phù hợp với ứng dụng.

## 1. ConfigMap nằm ở đâu trong đường đi của cấu hình?

**ConfigMap** là một API object **namespaced** lưu các cặp key–value cấu hình **không bí mật**. Các giá trị phổ biến nằm dưới `data` (chuỗi UTF-8) hoặc `binaryData` (dữ liệu nhị phân được biểu diễn bằng base64 trong API).

Ví dụ:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-config
  namespace: shop-dev
data:
  application.yaml: |
    server:
      port: 8080
    feature:
      recommendations: true
  logging.properties: |
    level=INFO
    format=json
  feature-flags.json: |
    {"checkoutV2": false}
~~~

Đây là nguồn cấu hình có **ba key**. Khi khai báo một ConfigMap volume không có `items`, Kubernetes thường dự phóng mỗi key của `data`/`binaryData` thành **một file có tên key** trong thư mục mount.

~~~text
ConfigMap shop-config (namespace shop-dev)
  data:
    application.yaml      → nội dung YAML
    logging.properties    → nội dung properties
    feature-flags.json    → nội dung JSON
                  |
                  v
Pod.spec.volumes:
  name: config-volume
  configMap:
    name: shop-config
                  |
                  v
container.volumeMounts:
  name: config-volume
  mountPath: /etc/shop
                  |
                  v
Container thấy:
  /etc/shop/application.yaml
  /etc/shop/logging.properties
  /etc/shop/feature-flags.json
~~~

Trong kiến trúc này, kubelet lấy ConfigMap tương ứng và thiết lập các file dự phóng cho container. Ứng dụng chỉ cần đọc file ở đường dẫn đã định; nó **không nhất thiết cần gọi Kubernetes API** hoặc có quyền RBAC `get configmaps` từ ServiceAccount của chính nó.

### 1.1. ConfigMap có những giới hạn nền tảng nào?

| Đặc tính | Điều cần nhớ |
| --- | --- |
| Phạm vi | ConfigMap thuộc **một namespace**; Pod tham chiếu ConfigMap trong **cùng namespace** |
| Dữ liệu | `data` chứa chuỗi, `binaryData` chứa nội dung nhị phân biểu diễn base64 |
| Kích thước | ConfigMap không dành cho dữ liệu lớn; giới hạn kích thước ConfigMap phổ biến là **1 MiB** |
| Bảo mật | Không dùng ConfigMap chứa mật khẩu, token, private key hoặc dữ liệu cần bí mật |
| Vòng đời | ConfigMap là object độc lập; Pod/Deployment tham chiếu bằng tên, không tự tạo nó |
| Đồng bộ | ConfigMap volume có thể cập nhật theo cơ chế eventual của kubelet; không tức thời |
| Ghi dữ liệu | ConfigMap volume là **nguồn cấu hình chỉ đọc**, không phải nơi ứng dụng lưu state |

Nếu một ứng dụng cần một file cấu hình vài chục MiB hoặc một kho dữ liệu có thể ghi, cần cân nhắc image artifact, PVC, object storage hoặc kiến trúc phân phối cấu hình khác phù hợp hơn.

### 1.2. Không nhầm ConfigMap với Secret

ConfigMap và Secret có thể được mount thành file với nhiều cấu trúc YAML tương tự, nhưng **ConfigMap không được thiết kế để lưu dữ liệu nhạy cảm**. Dữ liệu trong ConfigMap có thể hiển thị cho những danh tính có quyền đọc ConfigMap trong namespace, và có thể xuất hiện trong manifest/log khi debug.

`binaryData` chứa base64 **không phải mã hóa bảo mật**. Nếu cần lưu token, mật khẩu hoặc private key, hãy sử dụng cơ chế quản lý bí mật đã được phê duyệt: Kubernetes Secret kết hợp RBAC, mã hóa lưu trữ phù hợp, external secret manager và luân chuyển credentials khi cần.

## 2. volumes, volumeMounts, key và path: bốn tầng cần nối đúng

Một Pod muốn sử dụng ConfigMap dưới dạng file có hai phần cơ bản:

1. **`spec.volumes[]`:** khai báo một volume và nguồn ConfigMap của volume.
2. **`spec.containers[].volumeMounts[]`:** chọn container nhận volume, nơi mount và tùy chọn chỉ đọc.

Ví dụ đoạn cấu hình:

~~~yaml
spec:
  volumes:
    - name: shop-settings
      configMap:
        name: shop-config
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: shop-settings
          mountPath: /etc/shop
          readOnly: true
~~~

Đây là **đoạn Pod spec minh họa**, chưa có `apiVersion`, `kind` và `metadata`. Trong một Pod đầy đủ, nếu ConfigMap `shop-config` có ba key ở phần trước, container có thể đọc:

~~~text
/etc/shop/application.yaml
/etc/shop/logging.properties
/etc/shop/feature-flags.json
~~~

Từ đây:

- `volumes[].name: shop-settings`: bí danh volume **nội bộ Pod**.
- `configMap.name: shop-config`: tên API object ConfigMap cần lấy từ namespace của Pod.
- `volumeMounts[].name: shop-settings`: tham chiếu **đúng bí danh volume**, không phải tự động tham chiếu tên ConfigMap.
- `volumeMounts[].mountPath: /etc/shop`: **đường dẫn tuyệt đối bên trong container**, nơi nội dung volume xuất hiện.

Tên volume và tên ConfigMap **có thể khác nhau**, miễn liên kết đúng. Lỗi rất thường gặp là dùng tên ConfigMap trong `volumeMounts[].name`, trong khi `volumes[].name` lại đặt tên khác; manifest có thể bị API validation từ chối vì mount tham chiếu volume không tồn tại.

### 2.1. Sơ đồ giải nghĩa items[].key và items[].path

~~~mermaid
flowchart TB
    CM["ConfigMap: shop-config"] --> K1["Key: application.yaml"]
    CM --> K2["Key: logging.properties"]
    CM --> K3["Key: feature-flags.json"]
    K1 --> I1["items: key application.yaml<br/>path app/config.yaml"]
    K2 --> I2["items: key logging.properties<br/>path logging.properties"]
    I1 --> M["Volume shop-settings<br/>mountPath /etc/shop"]
    I2 --> M
    M --> F1["/etc/shop/app/config.yaml"]
    M --> F2["/etc/shop/logging.properties"]
    K3 -.->|"Không nằm trong items"| X["Không xuất hiện trong volume"]
~~~

**`items[].key`** chọn key hiện có trong ConfigMap. **`items[].path`** chọn **đường dẫn tương đối bên trong volume** để chứa giá trị của key đó. Ghép với `mountPath` sẽ ra đường dẫn tuyệt đối mà container nhìn thấy.

\[
\text{Đường dẫn trong container}
=\text{mountPath}+\text{items[].path}
\]

Đây là phép ghép đường dẫn theo ý nghĩa logic: Kubernetes tạo cấu trúc thư mục con theo `path`, không phải phép cộng chuỗi tùy tiện. Ví dụ `mountPath: /etc/shop` và `path: app/config.yaml` dẫn tới `/etc/shop/app/config.yaml`.

### 2.2. Khi nào cần items?

Nếu **không** khai báo `items`, các key hợp lệ trong ConfigMap được dự phóng theo tên mặc định.

Khi **có** `items`:

- Chỉ **những key được liệt kê** được dự phóng từ ConfigMap vào volume.
- Mỗi mục phải tham chiếu `key` có trong ConfigMap, trừ khi có cơ chế xử lý nguồn tùy chọn phù hợp.
- `path` có thể khác `key` và có thể tạo thư mục con bên trong volume.
- Có thể cấu hình `mode` riêng cho từng file.
- Những key không được liệt kê **không xuất hiện** ở volume đó, nhưng vẫn còn trong API object ConfigMap.

Ví dụ:

~~~yaml
volumes:
  - name: shop-settings
    configMap:
      name: shop-config
      items:
        - key: application.yaml
          path: app/config.yaml
        - key: logging.properties
          path: logging.properties
~~~

Khi mount volume này ở `/etc/shop`, file `/etc/shop/feature-flags.json` **không có**, mặc dù ConfigMap vẫn có key `feature-flags.json`. Đây là cách thu hẹp nội dung được đưa vào filesystem của container, nhưng không phải cách phân quyền đọc **từng key** trong Kubernetes API.

## 3. Chọn đường dẫn file: path, mountPath và subPath

Ba trường dễ bị nhầm:

| Trường | Vị trí | Giá trị được hiểu như thế nào? | Ví dụ |
| --- | --- | --- | --- |
| `items[].path` | `volumes[].configMap.items[]` | Đường dẫn **tương đối trong volume**, đặt tên file dự phóng | `app/config.yaml` |
| `volumeMounts[].mountPath` | Container | Đường dẫn **tuyệt đối trong container**, nơi volume hoặc một phần volume được gắn | `/etc/shop` |
| `volumeMounts[].subPath` | Container, tùy chọn | Chỉ gắn **một đường dẫn con đã có trong volume** vào mountPath | `app/config.yaml` |

### 3.1. Các quy tắc quan trọng của path

`items[].path` là đường dẫn **tương đối** trong vùng volume, ví dụ `config/app.yaml`. Không dùng:

- Đường dẫn tuyệt đối như `/etc/app.yaml` bên trong `items[].path`.
- Thành phần `..` để đi ra ngoài volume.
- Đường dẫn trỏ ra ngoài cây volume hoặc gây xung đột với những key khác.
- Đường dẫn có tên không hợp lệ theo quy tắc API/platform.

Khi cần đặt file dưới `/etc/app`, hãy dùng `mountPath: /etc/app` và `path: config.yaml`; không đặt `path: /etc/app/config.yaml`.

**Đường dẫn và tên file có phân biệt chữ hoa/chữ thường** trong môi trường Linux thông thường. `Config.yaml` và `config.yaml` là hai tên khác nhau; nếu ứng dụng đọc sai tên hoặc thư mục, Kubernetes có thể mount thành công nhưng ứng dụng vẫn báo không tìm thấy file.

### 3.2. Mount cả thư mục

~~~yaml
volumeMounts:
  - name: shop-settings
    mountPath: /etc/shop
    readOnly: true
~~~

Đây là cách phổ biến nhất. Kubelet dự phóng các key được chọn thành những file trong một cây thư mục. Khi ConfigMap thay đổi, cơ chế cập nhật của kubelet có thể cập nhật dữ liệu volume sau một độ trễ, giúp ứng dụng đọc lại được phiên bản mới khi được thiết kế phù hợp.

Nhưng nếu image **đã chứa file** bên trong thư mục `/etc/shop`, việc mount volume vào chính thư mục ấy có thể **che nội dung gốc từ image** trong lúc container đang chạy. Không nhất thiết có thao tác xóa file ở image; chỉ là cây filesystem tại điểm mount được thay bởi volume.

Ví dụ image có `/etc/shop/certificates/ca.pem`, nhưng volume ConfigMap được mount trọn thư mục `/etc/shop`, file `ca.pem` có thể không còn thấy ở đường dẫn dự kiến. Cần kiểm tra điểm mount và cân nhắc thư mục con riêng hoặc cách bố trí cấu hình rõ ràng hơn.

### 3.3. Dùng subPath để mount đúng một file

Giả sử chương trình **bắt buộc** tìm cấu hình tại `/etc/legacy-app.yaml`, trong khi bạn không muốn mount trọn `/etc`. Có thể dùng:

~~~yaml
volumeMounts:
  - name: shop-settings
    mountPath: /etc/legacy-app.yaml
    subPath: app/config.yaml
    readOnly: true
~~~

Với volume có `items[].path: app/config.yaml`, `subPath` tham chiếu **đường dẫn đã được dự phóng trong volume**. Nó không tự tham chiếu key `application.yaml` nếu key đã được đổi đường dẫn qua `items`.

Đây là mount **một file cụ thể**, giúp tránh che toàn bộ thư mục `/etc`.

**Giới hạn quan trọng:** file ConfigMap được mount thông qua `subPath` **không nhận các cập nhật ConfigMap tự động** trong Pod đang chạy theo cơ chế projection thông thường. Muốn ứng dụng nhìn thấy phiên bản mới qua `subPath`, thường cần **tạo Pod mới** hoặc rollout lại workload để mount lại từ cấu hình hiện tại.

Vì vậy, trước khi dùng `subPath` để đáp ứng đường dẫn legacy, hãy hỏi ứng dụng có cần hot reload không. Nếu cần cập nhật runtime mà không restart, mount cả thư mục ở vị trí riêng rồi cấu hình ứng dụng đọc đường dẫn đó thường đơn giản hơn.

### 3.4. Một Pod có thể mount cùng ConfigMap theo hai cách

Một container có thể dùng **hai volumeMount** cùng tham chiếu một volume nếu các đường dẫn mount không xung đột:

~~~yaml
volumeMounts:
  - name: shop-settings
    mountPath: /etc/shop
    readOnly: true
  - name: shop-settings
    mountPath: /etc/legacy-app.yaml
    subPath: app/config.yaml
    readOnly: true
~~~

Với cấu hình này, sau khi cập nhật ConfigMap:

1. `/etc/shop/app/config.yaml` có thể phản ánh nội dung mới **sau một độ trễ**.
2. `/etc/legacy-app.yaml` vẫn có thể giữ nội dung cũ vì mount `subPath`.

Đây không phải lỗi ngẫu nhiên: **hai cách mount có ngữ nghĩa cập nhật khác nhau**. Phần lab sẽ quan sát đúng hiện tượng này.

## 4. Quyền tệp: defaultMode và mode

Đặt file đúng đường dẫn vẫn chưa đủ: tiến trình trong container còn phải có quyền đọc file đó. Kubernetes cho phép cấu hình các bit permission kiểu Unix cho các file ConfigMap được dự phóng:

- `volumes[].configMap.defaultMode`: mode mặc định áp dụng cho các file của volume, nếu file không có mode riêng.
- `volumes[].configMap.items[].mode`: mode ghi đè cho file được chọn cụ thể.

Ví dụ:

~~~yaml
volumes:
  - name: shop-settings
    configMap:
      name: shop-config
      defaultMode: 0444
      items:
        - key: application.yaml
          path: app/config.yaml
          mode: 0400
        - key: logging.properties
          path: logging.properties
          mode: 0444
~~~

### 4.1. Đọc mode dạng octal

| Mode | Chủ file | Nhóm | Người dùng khác | Diễn giải thường gặp |
| --- | --- | --- | --- | --- |
| `0644` | read/write | read | read | Mặc định thường gặp của file ConfigMap |
| `0444` | read | read | read | Mọi danh tính có thể đọc theo permission của filesystem |
| `0400` | read | — | — | Chỉ owner có bit đọc |
| `0440` | read | read | — | Owner và group có bit đọc |
| `0640` | read/write | read | — | Có bit write cho owner theo mode, **không biến ConfigMap volume thành writable** |

Ở đây các con số biểu diễn **bit quyền của file theo hệ thống tệp Unix**, không phải tên role Kubernetes. Owner/group thực tế cần được xác minh trong container; không giả định mọi driver hoặc securityContext có cùng hành vi ownership.

Trong manifest YAML của Kubernetes, người dùng thường viết `defaultMode: 0444` hoặc `mode: 0400` theo **ký pháp bát phân**. Khi biểu diễn dưới JSON hoặc đọc lại từ Kubernetes API dưới dạng số thập phân, giá trị tương ứng có thể hiện thành `292` cho `0444` và `256` cho `0400`. **Không nhầm giá trị hiển thị 292 thành permission 0292**.

Trong file YAML, phần triển khai parser quyết định cách biểu diễn literal số. Nếu phải thao tác qua JSON, dùng giá trị **thập phân** tương ứng, không viết số có chữ số 8/9 như mã bát phân. Một số công cụ quản lý manifest còn chuyển đổi định dạng số khi render; hãy kiểm tra object được API chấp nhận và quyền file thực tế.

### 4.2. Mode là quyền file, không phải quyền ghi volume

ConfigMap volume được Kubernetes cung cấp như **nguồn chỉ đọc**. Do đó:

~~~yaml
defaultMode: 0644
~~~

không có nghĩa ứng dụng được sửa file đó thành công. Bit write trong mode không thể biến mount chỉ đọc thành một nơi lưu dữ liệu có thể ghi. Nếu thử:

~~~bash
kubectl -n TEN_NAMESPACE exec POD_NAME -- sh -c 'echo edited >> /etc/shop/logging.properties'
~~~

ứng dụng thường nhận thông báo kiểu `Read-only file system`. Điều này **đúng với thiết kế** của ConfigMap projection, không phải lỗi do owner/group.

Tương tự, `volumeMounts[].readOnly: true` diễn đạt rõ ý định và hỗ trợ cấu hình dễ đọc, nhưng bản thân nguồn ConfigMap vẫn là nguồn cấu hình chỉ đọc. Không dùng `readOnly: false` như một mẹo để làm ConfigMap ghi được.

### 4.3. Mode 0400 có thể chặn ứng dụng non-root

Một lỗi phổ biến:

~~~text
File projected:
  owner: root
  mode: 0400

Container process:
  uid: 10001
  gid: 10001

Ứng dụng mở /etc/shop/app/config.yaml:
  Permission denied
~~~

Mode `0400` chỉ cấp bit đọc cho **owner**. Nếu kubelet tạo file thuộc UID 0 và tiến trình chạy UID 10001, ứng dụng có thể không đọc được dù ConfigMap và Pod đều tồn tại.

Để khắc phục theo nguyên tắc quyền tối thiểu:

1. Xác định UID/GID đang chạy thực tế bằng `id` hoặc metadata container.
2. Kiểm tra owner/group/mode của **file đích thực** (tránh suy luận từ symlink).
3. Cân nhắc `0444` đối với **cấu hình hoàn toàn không bí mật** cần đọc bởi nhiều UID, nếu được chính sách cho phép.
4. Nếu cần quyền chỉ cho một group, đánh giá `0440` và cơ chế group/`fsGroup` phù hợp với loại volume và môi trường.
5. Không chuyển toàn bộ container sang chạy root và không mở quyền tùy tiện chỉ để che lỗi manifest.

**`fsGroup` không phải nút “sửa mọi lỗi permission”.** Cách kubelet/driver xử lý ownership và quyền có thể khác nhau theo loại volume và phiên bản. Với cấu hình quan trọng, phải kiểm chứng bằng Pod thật trên cluster tương ứng, không dựa vào dự đoán.

### 4.4. Vì sao ls -l đôi khi cho kết quả khó hiểu?

Kubernetes thường dùng cơ chế **atomic writer** để dự phóng volume ConfigMap. Bên trong có thể xuất hiện các symlink như `..data` và những file key trỏ qua symlink tới phiên bản dữ liệu thực.

Do đó `ls -l` có thể hiển thị quyền của **symlink** (thường trông như cho phép mọi người truy cập), khác quyền của **file đích**. Trong lab, ưu tiên:

~~~bash
kubectl -n TEN_NAMESPACE exec POD_NAME -- ls -lL /etc/shop/app/config.yaml
kubectl -n TEN_NAMESPACE exec POD_NAME -- stat -L -c '%a %u:%g %n' /etc/shop/app/config.yaml
~~~

Lệnh `stat`/`ls` phụ thuộc tiện ích có sẵn trong image; BusyBox trong bài lab hỗ trợ các tiện ích thích hợp. Với image distroless có thể không có shell hoặc `stat`; khi đó dùng image debug được cho phép, ephemeral container theo RBAC hoặc cách quan sát khác, không tự sửa image production tùy tiện.

## 5. Lựa chọn key có thể gây lỗi ngay lúc tạo Pod

Khi khai báo `items` và ConfigMap có key:

~~~yaml
data:
  application.yaml: |
    mode: staging
~~~

nhưng volume lại yêu cầu:

~~~yaml
items:
  - key: missing-key
    path: app/config.yaml
~~~

thì mặc định Kubernetes **không thể thiết lập projection theo key yêu cầu**. Pod có thể kẹt ở quá trình tạo container và Events thể hiện lỗi thiết lập volume, chẳng hạn `FailedMount` hoặc thông báo key không tồn tại.

### 5.1. optional: true làm thay đổi điều gì?

ConfigMap volume có thể khai báo:

~~~yaml
volumes:
  - name: optional-settings
    configMap:
      name: optional-app-config
      optional: true
~~~

Khi ConfigMap tùy chọn chưa có, Pod có thể được tạo mà không có các file dự phóng từ nguồn đó. Với các key được chọn nhưng không tồn tại, tùy chọn có thể khiến mục không được tạo thay vì ngăn mount.

**Không nên đặt `optional: true` cho cấu hình bắt buộc của ứng dụng chỉ để Pod chuyển sang Running.** Ứng dụng có thể âm thầm chạy với giá trị mặc định sai hoặc đọc file không có. Nếu cấu hình là điều kiện thiết yếu, nên để lỗi xuất hiện rõ, thiết kế health checks và alert phù hợp.

### 5.2. Những tình huống thường gặp

| Tình huống | Hành vi/rủi ro | Cách xác minh |
| --- | --- | --- |
| ConfigMap không tồn tại trong namespace của Pod | Volume không được thiết lập khi nguồn bắt buộc | `kubectl -n TEN_NS get configmap TEN_CM` và `describe pod` |
| `items[].key` sai tên | File không được tạo hoặc mount lỗi | `kubectl get cm -o yaml`, Pod Events |
| `items[].path` không hợp lệ | Manifest có thể bị API validation từ chối | Dry-run, thông báo validate |
| Hai mục có cùng đường dẫn đích | Có nguy cơ xung đột, cấu hình không hợp lệ | Rà từng mục `items` và schema validation |
| Đường dẫn trong ứng dụng khác `mountPath + path` | Pod Running nhưng ứng dụng không thấy file | `kubectl exec ... ls`, log ứng dụng |
| Mount vào thư mục đã có file từ image | File gốc bị che tại điểm mount | Kiểm tra manifest, image layout và mount |
| File mode 0400 và process non-root | `Permission denied` | `id`, `stat -L`, securityContext |
| Dùng `subPath` và cập nhật ConfigMap | File không tự cập nhật trong Pod đang chạy | Đối chiếu volume directory với subPath mount |
| Ứng dụng chỉ đọc cấu hình một lần khi startup | File cập nhật nhưng tiến trình vẫn giữ giá trị cũ | Logic reload/restart, log cấu hình ứng dụng |

Để đọc chi tiết:

~~~bash
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
kubectl -n TEN_NAMESPACE get configmap TEN_CONFIGMAP -o yaml
~~~

Trên hệ thống nhiều replica, một Pod lỗi không có nghĩa các replica khác cũng lỗi. Xác nhận Pod template, namespace, phiên bản ConfigMap và trạng thái từng Pod trước khi sửa.

## 6. Cập nhật ConfigMap: tại sao file không đổi ngay?

ConfigMap là API object; việc `kubectl apply` một ConfigMap mới chỉ cập nhật dữ liệu trong API. Pod đã chạy nhìn thấy giá trị mới tùy theo **phương thức tiêu thụ** và cơ chế đồng bộ của kubelet.

| Cách đưa cấu hình vào container | Khi ConfigMap thay đổi | Hành động ứng dụng thường cần |
| --- | --- | --- |
| **Mount ConfigMap thành cả volume/thư mục** | File dự phóng thường được cập nhật **sau một độ trễ** | Tự đọc lại file hoặc reload cấu hình |
| **Mount một file qua `subPath`** | Không tự nhận cập nhật projection trong Pod đang chạy | Tạo Pod mới/rollout lại để remount |
| **`env`/`envFrom` từ ConfigMap** | Biến môi trường của process đã chạy **không thay đổi** | Tạo Pod mới/rollout lại |
| **Ứng dụng tự gọi API lấy ConfigMap** | Phụ thuộc cơ chế watch/poll và quyền ứng dụng | Xử lý cache, version và lỗi API |
| **Sao chép ConfigMap sang emptyDir lúc init** | Bản copy trong emptyDir không tự đổi khi nguồn đổi | Quy trình đồng bộ/copy lại hoặc khởi động lại |

### 6.1. Độ trễ cập nhật của volume

Kubelet định kỳ đồng bộ các volume được dự phóng và có thể dùng cache/watch cho ConfigMap. Độ trễ quan sát thường bao gồm **chu kỳ sync của kubelet cộng độ trễ lan truyền dữ liệu/cache**. Không có cam kết rằng mọi Pod sẽ đổi nội dung ngay sau khi lệnh `kubectl apply` trả thành công.

Với ứng dụng cần cập nhật nóng:

- Mount volume vào một thư mục phù hợp, tránh `subPath`.
- Thiết kế ứng dụng có cơ chế reread/reload (poll file, watcher, SIGHUP hoặc API reload tùy framework).
- Tránh giả định watcher trên từng file nhận được sự kiện sửa nội dung trực tiếp: atomic writer có thể cập nhật **symlink/đường dẫn tới phiên bản mới** thay vì sửa file tại chỗ.
- Kiểm tra việc reload có thể diễn ra giữa hai thời điểm cập nhật, đặc biệt với nhiều file phụ thuộc nhau.

Nếu ứng dụng chỉ đọc cấu hình khi khởi động, **file đã đổi không đủ**; ứng dụng vẫn có thể dùng giá trị cũ cho tới khi restart hoặc reload.

### 6.2. Các bản cấu hình nhất quán giữa nhiều Pod

Nếu Deployment có ba Pod, việc chỉnh ConfigMap không đảm bảo cả ba đọc giá trị mới **đồng thời**. Trong một khoảng thời gian có thể tồn tại Pod đang dùng cấu hình cũ và Pod đã thấy cấu hình mới.

Khi cấu hình ảnh hưởng giao thức, schema, route hoặc flag không thể pha trộn, cách quản trị dễ kiểm soát hơn là:

1. Tạo ConfigMap theo **phiên bản hoặc hash nội dung**.
2. Cập nhật Pod template tham chiếu đúng tên ConfigMap đó.
3. RollingUpdate theo readiness và giới hạn availability.
4. Quan sát Pod mới và thực thi rollback theo version rõ ràng nếu cần.

Không nên trông đợi cập nhật một ConfigMap cùng tên sẽ hoạt động như giao dịch nguyên tử trên mọi Pod của Deployment.

### 6.3. Immutable ConfigMap

ConfigMap có thể được tạo với:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-config-v1
immutable: true
data:
  application.yaml: |
    mode: staging
~~~

Khi `immutable: true`, không thể sửa `data`/`binaryData` của object đó và không thể “bật ngược” tính immutable để tiếp tục chỉnh cùng object. Khi muốn đổi cấu hình, thường tạo **ConfigMap tên mới**, cập nhật workload tham chiếu nó rồi rollout Pod.

Lợi ích của cách quản lý theo phiên bản là có thể đối chiếu Pod template với nội dung cấu hình ở thời điểm triển khai. Tuy nhiên cần quy trình dọn ConfigMap version cũ sau khi chắc chắn không còn workload phụ thuộc.

## 7. Thực hành: chọn hai key và đổi đường dẫn

Lab sử dụng namespace `configmap-lab` và image `busybox:1.36`. Bạn sẽ tạo một ConfigMap **ba key**, nhưng Deployment chỉ mount **hai key** vào các đường dẫn đã chọn. Sau đó kiểm tra file mode và thử cập nhật ConfigMap để thấy khác biệt giữa mount thư mục và `subPath`.

### 7.1. Điều kiện và phạm vi an toàn

Bạn cần:

- Cluster thử nghiệm có thể kéo image `busybox:1.36` hoặc image mirror đã được cho phép.
- Quyền tạo/xóa namespace hoặc một namespace lab đã cấp, tạo ConfigMap và Deployment, đọc Pod, thực hiện `exec`.
- Không sử dụng tên ConfigMap đang phục vụ ứng dụng production.
- Chỉ dùng nội dung cấu hình **giả**, không chứa token, mật khẩu hay khóa riêng.

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespace configmap-lab
~~~

Lệnh cuối có thể trả `NotFound`, là kết quả dự kiến nếu namespace chưa được tạo. Nếu tên đã tồn tại và không thuộc quyền quản lý của bạn, **không xóa hoặc dùng lại**. Khi đã xác nhận đúng cluster thử nghiệm:

~~~bash
kubectl create namespace configmap-lab
kubectl auth can-i create configmaps -n configmap-lab
kubectl auth can-i create deployments -n configmap-lab
kubectl auth can-i create pods/exec -n configmap-lab
~~~

Nếu thiếu quyền, dừng bước ghi và báo người quản trị cấp namespace/quyền phù hợp; không dùng cluster-admin chỉ để thực hành ConfigMap.

### 7.2. Tạo ConfigMap có ba key

Lưu thành `shop-config-v1.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-config
data:
  application.yaml: |
    app:
      name: shop
      greeting: hello-v1
  logging.properties: |
    level=INFO
    format=json
  feature-flags.json: |
    {"checkoutV2": false}
~~~

Áp dụng và xác nhận:

~~~bash
kubectl -n configmap-lab apply -f shop-config-v1.yaml
kubectl -n configmap-lab get configmap shop-config -o yaml
~~~

ConfigMap có **ba key** trong API. Chúng ta sẽ **chọn đúng hai key** để đưa vào container.

### 7.3. Deployment mount hai key, có mode và subPath

Lưu `configmap-reader.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: configmap-reader
spec:
  replicas: 1
  selector:
    matchLabels:
      app: configmap-reader
  template:
    metadata:
      labels:
        app: configmap-reader
    spec:
      containers:
        - name: reader
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "configmap-reader started"
              while true; do sleep 3600; done
          volumeMounts:
            - name: selected-config
              mountPath: /etc/shop
              readOnly: true
            - name: selected-config
              mountPath: /etc/legacy-app.yaml
              subPath: app/config.yaml
              readOnly: true
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
      volumes:
        - name: selected-config
          configMap:
            name: shop-config
            defaultMode: 0444
            items:
              - key: application.yaml
                path: app/config.yaml
                mode: 0400
              - key: logging.properties
                path: logging.properties
                mode: 0444
~~~

Điểm cần ghi nhớ:

| Mục | Kết quả |
| --- | --- |
| `items[0].key` | Chọn `application.yaml` |
| `items[0].path` | Đổi tên/đường dẫn thành `app/config.yaml` |
| `items[0].mode` | Đặt mode file đích `0400` |
| `items[1].key` | Chọn `logging.properties` |
| `items[1].path` | Đặt file tại `logging.properties` |
| `defaultMode` | Áp dụng `0444` cho file không có `mode` riêng |
| `feature-flags.json` | Không được liệt kê trong `items`, nên không nằm trong projection |
| `mountPath: /etc/shop` | Mount toàn bộ cây file đã chọn |
| `subPath: app/config.yaml` | Mount riêng file này tại `/etc/legacy-app.yaml` |

Container BusyBox trong lab chạy bằng quyền mặc định của image và không dùng `runAsNonRoot`, nên có thể đọc file `0400` trong tình huống thông thường. **Không sao chép mode `0400` vào ứng dụng non-root production mà chưa kiểm tra UID/GID và quyền file thực tế.**

Áp dụng:

~~~bash
kubectl -n configmap-lab apply -f configmap-reader.yaml
kubectl -n configmap-lab rollout status deployment/configmap-reader --timeout=120s
kubectl -n configmap-lab get deployment,pods -o wide
~~~

### 7.4. Kiểm chứng file xuất hiện ở đâu

~~~bash
kubectl -n configmap-lab exec deployment/configmap-reader -- ls -la /etc/shop
kubectl -n configmap-lab exec deployment/configmap-reader -- ls -la /etc/shop/app
kubectl -n configmap-lab exec deployment/configmap-reader -- cat /etc/shop/app/config.yaml
kubectl -n configmap-lab exec deployment/configmap-reader -- cat /etc/shop/logging.properties
kubectl -n configmap-lab exec deployment/configmap-reader -- cat /etc/legacy-app.yaml
~~~

Kỳ vọng:

~~~text
/etc/shop/app/config.yaml
  app:
    name: shop
    greeting: hello-v1

/etc/shop/logging.properties
  level=INFO
  format=json

/etc/legacy-app.yaml
  (cùng nội dung ứng dụng hello-v1 lúc Pod được tạo)
~~~

Kiểm tra key bị loại:

~~~bash
kubectl -n configmap-lab exec deployment/configmap-reader -- sh -c 'test ! -e /etc/shop/feature-flags.json && echo "feature-flags.json not projected"'
~~~

**PASS:** in ra `feature-flags.json not projected`. Key vẫn có trong ConfigMap API nhưng **không được mount vào container** vì không nằm trong `items`.

### 7.5. Kiểm chứng quyền thực tế

~~~bash
kubectl -n configmap-lab exec deployment/configmap-reader -- id
kubectl -n configmap-lab exec deployment/configmap-reader -- ls -lL /etc/shop/app/config.yaml
kubectl -n configmap-lab exec deployment/configmap-reader -- ls -lL /etc/shop/logging.properties
kubectl -n configmap-lab exec deployment/configmap-reader -- stat -L -c '%a %u:%g %n' /etc/shop/app/config.yaml
kubectl -n configmap-lab exec deployment/configmap-reader -- stat -L -c '%a %u:%g %n' /etc/shop/logging.properties
~~~

Kỳ vọng mode của `app/config.yaml` tương ứng `400` và mode của `logging.properties` tương ứng `444` theo cách `stat` hiển thị. Nếu quan sát khác, xem lại mode do API nhận, ownership, securityContext, kiểu volume và phiên bản kubelet; đừng chỉ nhìn symlink của `ls -l`.

Thử ghi vào ConfigMap volume **trên Pod lab**:

~~~bash
kubectl -n configmap-lab exec deployment/configmap-reader -- sh -c 'echo changed >> /etc/shop/logging.properties'
~~~

**PASS về hành vi chỉ đọc:** lệnh thất bại với lỗi không thể ghi. Việc `defaultMode: 0444` hay `mode: 0400` là permission của file; việc nguồn volume chỉ đọc là **một ràng buộc khác**.

## 8. Thực hành: cập nhật ConfigMap và so sánh subPath

### 8.1. Tạo phiên bản dữ liệu v2

Lưu file `shop-config-v2.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-config
data:
  application.yaml: |
    app:
      name: shop
      greeting: hello-v2
  logging.properties: |
    level=DEBUG
    format=json
  feature-flags.json: |
    {"checkoutV2": true}
~~~

File v2 có **cùng tên ConfigMap** trong cùng namespace và thay dữ liệu. Không dùng `immutable: true` trong lab này vì mục tiêu là quan sát update.

~~~bash
kubectl -n configmap-lab apply -f shop-config-v2.yaml
kubectl -n configmap-lab get configmap shop-config -o yaml
~~~

Sau một khoảng thời gian để kubelet đồng bộ (có thể cần nhiều vòng sync/cache), kiểm tra:

~~~bash
kubectl -n configmap-lab exec deployment/configmap-reader -- cat /etc/shop/app/config.yaml
kubectl -n configmap-lab exec deployment/configmap-reader -- cat /etc/shop/logging.properties
kubectl -n configmap-lab exec deployment/configmap-reader -- cat /etc/legacy-app.yaml
~~~

Kỳ vọng:

| Đường dẫn | Sau ConfigMap update, trước khi tạo Pod mới |
| --- | --- |
| `/etc/shop/app/config.yaml` | Cuối cùng chuyển sang `greeting: hello-v2`, nếu volume sync bình thường |
| `/etc/shop/logging.properties` | Cuối cùng chuyển sang `level=DEBUG` |
| `/etc/legacy-app.yaml` | **Vẫn giữ `hello-v1`** vì được mount bằng `subPath` |
| `/etc/shop/feature-flags.json` | Vẫn **không có** vì không thuộc `items` |

**Không nên kết luận lỗi nếu file volume bình thường vẫn hiển thị v1 ngay sau `kubectl apply`.** Cập nhật là eventual; cần quan sát tiếp hoặc xem trạng thái kubelet nếu quá lâu. Điều kiện quan trọng của bài là so sánh hai đường dẫn **sau khi mount thư mục đã cập nhật**.

### 8.2. Khi cần cả subPath nhìn thấy v2

Vì Deployment quản lý Pod, có thể yêu cầu rollout lại (chỉ trong namespace lab):

~~~bash
kubectl -n configmap-lab rollout restart deployment/configmap-reader
kubectl -n configmap-lab rollout status deployment/configmap-reader --timeout=120s
kubectl -n configmap-lab exec deployment/configmap-reader -- cat /etc/legacy-app.yaml
~~~

Pod mới mount lại nội dung từ ConfigMap hiện tại, vì vậy `/etc/legacy-app.yaml` sẽ có `hello-v2` nếu rollout và mount thành công.

**Lưu ý:** `rollout restart` là thao tác thay đổi Pod. Trong production, chỉ thực hiện theo quy trình cập nhật và chiến lược availability phù hợp; restart có thể gây gián đoạn nếu số replica/readiness/termination không được thiết kế đúng.

### 8.3. Đánh giá kết quả lab

| Phép thử | PASS | Ý nghĩa |
| --- | --- | --- |
| File được chọn | Chỉ hai key có file tương ứng | `items` lọc key |
| Đổi đường dẫn | `application.yaml` xuất hiện ở `app/config.yaml` | `items[].path` quyết định vị trí trong volume |
| Quyền file | Hai file có mode theo cấu hình | `mode` ghi đè `defaultMode` |
| Ghi vào volume | Thất bại đúng kỳ vọng | ConfigMap là nguồn chỉ đọc |
| Cập nhật mount thư mục | Cuối cùng đọc được v2 | Projection được kubelet cập nhật theo thời gian |
| Cập nhật mount `subPath` | Vẫn đọc v1 trong Pod cũ | `subPath` không hot reload |
| Rollout Pod mới | `subPath` đọc v2 | Tạo Pod mới để remount cấu hình mới |

Nếu thiếu quyền tạo Deployment, không có image registry hoặc không có lệnh `exec` theo RBAC, ghi `BLOCKED` với nguyên nhân. Không khẳng định đã kiểm chứng runtime nếu chỉ đọc manifest.

## 9. Ứng dụng cần chỉnh file cấu hình: sao chép sang emptyDir

Nhiều ứng dụng legacy cần thay một số giá trị cấu hình trong lúc khởi chạy, ví dụ sinh file bằng template từ thông số runtime. **Không được ghi ngược vào ConfigMap volume**. Một mẫu thích hợp là:

1. Mount ConfigMap chỉ đọc vào `/config-source`.
2. Init container **copy** file cần thiết sang `emptyDir`.
3. Container ứng dụng mount `emptyDir` ở thư mục làm việc có quyền ghi.
4. Ứng dụng sửa bản sao, không đụng ConfigMap gốc.

Đoạn Pod spec minh họa:

~~~yaml
spec:
  volumes:
    - name: source-config
      configMap:
        name: shop-config
        items:
          - key: application.yaml
            path: application.yaml
    - name: writable-config
      emptyDir: {}
  initContainers:
    - name: prepare-config
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          cp /source/application.yaml /writable/application.yaml
      volumeMounts:
        - name: source-config
          mountPath: /source
          readOnly: true
        - name: writable-config
          mountPath: /writable
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: writable-config
          mountPath: /etc/shop
~~~

Đây **chưa phải Pod hoàn chỉnh**, vì cần bổ sung `apiVersion`, `kind` và `metadata` nếu muốn triển khai. Bản copy sang `emptyDir` là dữ liệu tạm trong **vòng đời Pod**; khi Pod bị thay thế, init container chạy lại để tạo bản copy mới.

**Cập nhật ConfigMap nguồn không tự cập nhật bản copy trong emptyDir.** Nếu cần reload, phải có cơ chế đồng bộ giữa volume nguồn và volume writable hoặc rollout Pod. Thiết kế phải làm rõ lúc nào copy mới được lấy và tránh nhiều container cùng ghi cấu hình mà không đồng bộ.

Nếu chạy non-root, init container cần tạo file với UID/GID/mode phù hợp để container chính đọc/ghi. Đừng giải quyết bằng `chmod 777` chung cho mọi file; nên cấp quyền tối thiểu theo owner/group thực tế.

## 10. Dùng ConfigMap qua biến môi trường: khi nào không liên quan quyền tệp?

Không phải ứng dụng nào cũng đọc cấu hình từ file. Ví dụ:

~~~yaml
containers:
  - name: app
    image: busybox:1.36
    command: ["/bin/sh", "-c", "sleep 3600"]
    env:
      - name: LOG_LEVEL
        valueFrom:
          configMapKeyRef:
            name: shop-config
            key: log-level
~~~

Trong trường hợp `env.valueFrom.configMapKeyRef`:

- `key` dùng để chọn **giá trị** đặt vào biến môi trường, không tạo file trong container.
- `items[].path`, `defaultMode` và `volumeMounts` **không tham gia**.
- Giá trị biến môi trường trong process hiện tại không thay đổi khi ConfigMap được cập nhật; cần Pod mới/restart để nhận phiên bản mới.
- Key `log-level` phải thực sự tồn tại trong ConfigMap tương ứng (ví dụ này chỉ minh họa cấu trúc; ConfigMap ở lab chưa có key đó).

`envFrom.configMapRef` có thể nạp nhiều key làm biến môi trường theo quy tắc đặt tên hợp lệ; các key không hợp lệ với biến môi trường có thể bị bỏ qua và xuất hiện Event cảnh báo. Vì vậy **không nên mặc định một key chứa dấu chấm như `logging.properties` sẽ trở thành biến môi trường mà ứng dụng đọc được theo cách mình mong muốn**. Đối với cấu hình file YAML/properties, volume thường rõ ràng và ít phụ thuộc quy tắc biến môi trường hơn.

### 10.1. Chọn file hay biến môi trường?

| Nhu cầu | Cách tiêu thụ thường phù hợp |
| --- | --- |
| File nhiều dòng: YAML, JSON, properties | ConfigMap volume, dùng `items` để chọn key và tên file |
| Một vài tham số đơn giản của ứng dụng | `env` hoặc `envFrom` nếu framework phù hợp |
| Cần hot reload file và ứng dụng có watcher | Mount thư mục, tránh `subPath` và thiết kế reload |
| Cần file nằm đúng đường dẫn legacy | `subPath`, nhưng dự kiến rollout khi cập nhật |
| Cần sửa cấu hình trong runtime | Copy sang `emptyDir` hoặc cách cấu hình writable phù hợp |
| Dữ liệu nhạy cảm | Secret hoặc external secret manager, không dùng ConfigMap |

## 11. Thiết kế quyền truy cập theo nguyên tắc tối thiểu

Khi ứng dụng production có nhiều container hoặc chạy non-root, lựa chọn key/path/mode liên quan cả **an toàn dữ liệu** và **khả năng vận hành**.

### 11.1. Chỉ mount key thật sự cần

Nếu ConfigMap có cấu hình cho hai dịch vụ, container A không nên nhận file chỉ dùng bởi container B khi không cần. Có thể dùng hai volume tham chiếu **cùng ConfigMap** nhưng lựa chọn `items` khác nhau, rồi mount vào container tương ứng.

~~~yaml
volumes:
  - name: api-settings
    configMap:
      name: shared-config
      items:
        - key: api.yaml
          path: config.yaml
  - name: worker-settings
    configMap:
      name: shared-config
      items:
        - key: worker.yaml
          path: config.yaml
~~~

Đây là đoạn minh họa trong `spec.volumes`; mỗi container chọn volume phù hợp trong `volumeMounts`. Cách này giúp giảm file không cần thiết xuất hiện trong filesystem của container, nhưng không thay thế RBAC đối với ConfigMap API hoặc sandbox isolation giữa các container trong cùng Pod.

### 11.2. Chọn mode theo loại dữ liệu và UID

Một cấu hình không bí mật được nhiều container non-root đọc có thể dùng mode `0444` nếu chính sách cho phép. Nếu chỉ một UID cần đọc, mode chặt hơn như `0400` có thể phù hợp **khi ownership thực tế đúng với UID đó**. Nếu cần group đọc, `0440` là một lựa chọn về permission, nhưng phải kiểm tra UID/GID và cơ chế fsGroup.

Đừng đặt mode quá chặt rồi âm thầm cho container chạy root. Ngược lại, đừng mở `0777` với kỳ vọng xử lý mọi lỗi: ConfigMap vẫn là read-only và quyền quá rộng có thể vi phạm chính sách ứng dụng.

### 11.3. ConfigMap không phải ranh giới bí mật

Việc chỉ chọn một số `items` không khiến các key còn lại “được bảo mật” trong API. Người có quyền đọc ConfigMap có thể vẫn thấy nội dung toàn object. Nếu một key cần bảo mật, **tách nó khỏi ConfigMap và quản lý bằng cơ chế secret phù hợp**.

Tránh in `kubectl get cm -o yaml` vào hệ thống log/ticket công khai khi chưa rà soát nội dung. Dù ConfigMap được thiết kế cho dữ liệu không nhạy cảm, lỗi vận hành vẫn có thể khiến người dùng đặt nhầm credentials trong đó.

### 11.4. Ngăn trôi cấu hình (configuration drift)

Trong hệ thống dùng GitOps/Helm/Kustomize, chỉnh ConfigMap trực tiếp bằng `kubectl edit` có thể bị công cụ quản lý ghi đè. Một hướng vận hành ổn định:

1. Xác định nguồn cấu hình được quản lý.
2. Chỉnh nội dung và quyền file trong manifest tại nguồn.
3. Review giá trị `items`, `path`, `mode` và đường dẫn ứng dụng đọc.
4. Triển khai theo revision/rollout phù hợp với khả năng hot reload của ứng dụng.
5. Quan sát readiness, log lỗi cấu hình và phiên bản thực tế.

Với cấu hình có ảnh hưởng lớn, đưa version/hash cấu hình vào Pod template hoặc tên ConfigMap để mỗi lần thay đổi có dấu vết rõ ràng, tránh ba replica tình cờ dùng ba phiên bản không tương thích.

## 12. Chẩn đoán từ biểu hiện đến nguyên nhân

Khi một Pod không khởi động hoặc không đọc được file, hãy phân biệt **lỗi Kubernetes projection**, **lỗi đường dẫn**, **lỗi filesystem permission** và **lỗi logic reload ứng dụng**.

~~~mermaid
flowchart TD
    A["Ứng dụng báo không đọc được cấu hình"] --> B{"Pod đã chạy?"}
    B -->|Chưa| C["Kiểm tra ConfigMap tồn tại,<br/>items.key và FailedMount Events"]
    B -->|Đã chạy| D{"File có tại đường dẫn mong muốn?"}
    D -->|Không| E["Đối chiếu mountPath + items.path,<br/>subPath và namespace"]
    D -->|Có| F{"Đọc file được?"}
    F -->|Không| G["Kiểm tra mode, owner, UID/GID,<br/>readOnly và securityContext"]
    F -->|Có| H{"Nội dung mới nhất?"}
    H -->|Không| I["Kiểm tra kubelet sync,<br/>subPath/env và app reload"]
    H -->|Có| J["Kiểm tra schema, parser<br/>và semantics ứng dụng"]
~~~

### 12.1. Bộ lệnh đọc an toàn

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get configmap TEN_CONFIGMAP -o yaml
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o yaml
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Lệnh đọc ConfigMap có thể hiển thị mọi giá trị không bí mật; hãy kiểm tra trước khi chia sẻ output. Nếu file projection có giá trị nhạy cảm do đặt nhầm, cần sửa nguồn, thay credentials bị lộ và xử lý incident phù hợp.

### 12.2. Xem đường dẫn và quyền trong container

Với image có shell:

~~~bash
kubectl -n TEN_NAMESPACE exec TEN_POD -c TEN_CONTAINER -- id
kubectl -n TEN_NAMESPACE exec TEN_POD -c TEN_CONTAINER -- ls -la /etc/shop
kubectl -n TEN_NAMESPACE exec TEN_POD -c TEN_CONTAINER -- ls -lL /etc/shop/app/config.yaml
kubectl -n TEN_NAMESPACE exec TEN_POD -c TEN_CONTAINER -- cat /etc/shop/app/config.yaml
~~~

Các lệnh `exec` cần RBAC tương ứng (trong nhiều cấu hình là quyền create trên subresource `pods/exec`). Không tự tăng quyền nếu không có quyền debug production.

### 12.3. Bảng quyết định khắc phục

| Dấu hiệu | Khả năng gốc rễ | Hướng xử lý |
| --- | --- | --- |
| Pod kẹt `ContainerCreating`, có `FailedMount` | ConfigMap thiếu hoặc thiếu key bắt buộc | Sửa tên CM/key/namespace, kiểm tra `optional` |
| API từ chối manifest | `items.path` không hợp lệ, cấu trúc mount sai hoặc mode ngoài phạm vi | Sửa YAML, dry-run và áp dụng lại |
| Pod Running nhưng file không có | Sai `mountPath`/`items.path`, key bị loại khỏi `items` | Đọc Pod spec, `ls` và đường dẫn ứng dụng |
| `Permission denied` | Mode `0400`, UID/GID không phù hợp hoặc policy khác | `id`, `stat -L`, securityContext, fsGroup |
| `Read-only file system` khi ứng dụng ghi file | Đang ghi trực tiếp vào ConfigMap volume | Dùng `emptyDir`/PVC cho file writable |
| File ConfigMap cập nhật nhưng app dùng cấu hình cũ | Process chỉ đọc lúc startup | Thiết kế reload hoặc rollout có kiểm soát |
| File qua `subPath` không đổi | Giới hạn projection của subPath | Tạo Pod mới; tránh subPath nếu cần hot reload |
| Một số replica có giá trị mới, replica khác cũ | Kubelet cập nhật bất đồng bộ, app reload không đồng thời | Quản lý version và rollout theo Pod template |
| File từ image “mất” sau mount | Volume che thư mục gốc | Chuyển mountPath sang thư mục riêng hoặc chỉ mount file |
| ConfigMap có dữ liệu đúng nhưng parser lỗi | Sai schema/cú pháp nội dung, key/path vẫn đúng | Validate YAML/JSON/properties ở CI, test khởi động |
| `immutable` chặn sửa ConfigMap | ConfigMap đã khai báo immutable | Tạo tên/version mới và cập nhật workload |

## 13. Bài tập vận dụng

1. **Ghép đường dẫn:** một Pod mount volume tại `/etc/service`, trong `items` có `key: config.yaml` và `path: conf/runtime.yaml`. Ứng dụng đọc file từ đường dẫn tuyệt đối nào?
2. **Lọc key:** ConfigMap có ba key `a.yaml`, `b.yaml`, `c.yaml`, nhưng `items` chỉ chọn a và b. Key c còn tồn tại ở đâu và container có thể thấy nó qua volume ấy không?
3. **SubPath:** trong `items`, key `app.properties` được đổi thành `config/application.properties`. Nếu muốn mount đúng file này vào `/opt/app/app.properties`, giá trị `subPath` phải là gì?
4. **Permission:** file projected có mode `0400` và owner UID 0; ứng dụng chạy UID 10001. Vì sao ứng dụng có thể nhận `Permission denied`? Đề xuất hai hướng xử lý không cần chạy toàn bộ ứng dụng root.
5. **Read-only:** vì sao `defaultMode: 0644` không làm ConfigMap volume ghi được?
6. **Cập nhật:** sửa ConfigMap từ v1 sang v2. Vì sao mount thư mục có thể nhận v2 chậm, trong khi mount `subPath` vẫn giữ v1?
7. **Application reload:** file đã hiện `hello-v2` sau cập nhật nhưng API vẫn trả `hello-v1`. Có thể lỗi nằm ở đâu ngoài Kubernetes?
8. **Bảo mật:** vì sao chọn `items` để không mount key `api-token` không đủ bảo vệ token nếu token vẫn lưu trong ConfigMap?
9. **Immutable:** ConfigMap `immutable: true` đang được Deployment dùng. Khi cần đổi giá trị, tại sao quản lý tên/version mới hợp lý hơn cố sửa object cũ?
10. **Mount che file:** image có `/etc/shop/default.yaml`, ConfigMap được mount trọn `/etc/shop`. Vì sao file gốc có thể không còn xuất hiện trong container?
11. **Nhiều replica:** ba Pod cùng Deployment mount ConfigMap, nhưng lúc cập nhật chỉ một Pod đọc nội dung mới. Đây có nhất thiết là lỗi kubelet không?
12. **Cấu hình cần ghi:** ứng dụng phải tạo file cấu hình cuối từ template ConfigMap. Hãy mô tả hai volume và vai trò init container phù hợp.

### Gợi ý đối chiếu

- **Câu 1:** `/etc/service/conf/runtime.yaml`.
- **Câu 2:** c vẫn nằm trong ConfigMap API; không được dự phóng vào volume khi không nằm trong `items`.
- **Câu 3:** `config/application.properties`, vì `subPath` tham chiếu đường dẫn đã dự phóng trong volume, không phải tên key gốc.
- **Câu 4:** bit đọc chỉ cấp cho owner UID 0; cần mode/group phù hợp và xác minh UID/GID hoặc thiết kế mount/quyền tệp khác.
- **Câu 5:** ConfigMap là nguồn volume chỉ đọc; mode là file permission, không thay đổi bản chất read-only.
- **Câu 6:** projection update eventual; `subPath` là bind mount tới file phiên bản ban đầu, không tự theo projection mới.
- **Câu 7:** ứng dụng có thể cache/parse cấu hình khi startup, không hỗ trợ reload hoặc reload bị lỗi.
- **Câu 8:** người có quyền đọc ConfigMap API vẫn có thể thấy key, dù nó không được mount vào một container.
- **Câu 9:** immutable không cho đổi dữ liệu hoặc đảo trạng thái; dùng object mới và rollout dễ truy vết hơn.
- **Câu 10:** mount che cây file ở image tại điểm mount; chuyển thư mục mount hoặc chọn file bằng subPath có đánh đổi update.
- **Câu 11:** chưa; kubelet và ứng dụng cập nhật không đồng bộ giữa các Pod.
- **Câu 12:** ConfigMap volume chỉ đọc là nguồn, `emptyDir` là đích writable; init container copy/biến đổi, app đọc bản copy.

## 14. Checklist trước khi đưa ConfigMap volume lên production

| Cần kiểm tra | Cách làm | Kết quả mong muốn |
| --- | --- | --- |
| Đúng cluster/namespace | `kubectl config current-context` và tham số `-n` | Không tham chiếu nhầm ConfigMap |
| Nguồn ConfigMap tồn tại | `kubectl -n TEN_NS get cm TEN_CM` | Đúng tên, namespace và phiên bản |
| Chỉ mount key cần thiết | Rà `configMap.items[]` | Không đưa file thừa vào container |
| Tên key chính xác | Đối chiếu `data`/`binaryData` | Không có key thiếu/sai chữ hoa |
| Đường dẫn đúng | Ghép `mountPath` với `items[].path` | Ứng dụng tìm thấy file |
| Không che file image quan trọng | Kiểm tra thư mục mount | Không phá đường dẫn cấu hình/library có sẵn |
| Quyền file phù hợp | `defaultMode`/`mode`, `id`, `stat -L` | Container non-root đọc được, không mở quyền thừa |
| Phương thức update rõ ràng | Mount thư mục, `subPath`, env hoặc copy | Biết phải hot reload hay rollout |
| Không có dữ liệu nhạy cảm | Review ConfigMap và pipeline | Bí mật nằm trong cơ chế secret phù hợp |
| Nội dung cấu hình hợp lệ | Validate schema/YAML/JSON/properties ở CI | Không tạo Pod Ready nhưng app lỗi parser |
| Triển khai theo phiên bản khi cần | ConfigMap name/hash + Pod template | Có rollback và khả năng truy vết |
| Giám sát sau rollout | Pod readiness, logs và metrics nghiệp vụ | Xác nhận bản cấu hình có hiệu lực thật |

## 15. Dọn dẹp bài lab

Khi đã kết thúc, xác nhận namespace `configmap-lab` chỉ có tài nguyên của bạn:

~~~bash
kubectl -n configmap-lab get deployment,pods,configmaps
kubectl -n configmap-lab get pvc
kubectl -n configmap-lab get events --sort-by=.lastTimestamp
~~~

Nếu chỉ muốn dọn hai tài nguyên lab mà **không xóa namespace dùng chung**:

~~~bash
kubectl -n configmap-lab delete deployment configmap-reader --ignore-not-found
kubectl -n configmap-lab delete configmap shop-config --ignore-not-found
~~~

Nếu `configmap-lab` là namespace do chính bạn tạo, không chứa tài nguyên ngoài lab và đã rà soát toàn bộ nội dung cần giữ, có thể xóa namespace:

~~~bash
kubectl delete namespace configmap-lab
~~~

**Chú ý:** xóa namespace là thao tác có thể phá hủy nhiều tài nguyên namespaced, không chỉ Deployment và ConfigMap. `kubectl get all` không liệt kê đầy đủ Secret, PVC và mọi custom resource. Không xóa namespace có dữ liệu/workload của người khác; nếu lab được thực hiện trong namespace dùng chung, chỉ xóa hai tài nguyên bạn sở hữu khi chúng không còn được sử dụng.

## Ghi nhớ

Khi mount ConfigMap thành file, **`spec.volumes[].configMap.name` chọn ConfigMap trong namespace của Pod; `items[].key` chọn key; `items[].path` đặt đường dẫn tương đối của file; `volumeMounts[].mountPath` xác định nơi volume xuất hiện trong container**. `defaultMode` và `items[].mode` quy định permission của file, nhưng ConfigMap volume **vẫn chỉ đọc** và quyền thực tế còn phụ thuộc UID/GID, ownership và securityContext. Mount toàn thư mục có thể nhận cập nhật ConfigMap sau một độ trễ, còn `subPath` không tự cập nhật file trong Pod đang chạy; ứng dụng chỉ đọc cấu hình lúc startup vẫn cần reload hoặc rollout. Chọn đúng key, đường dẫn, quyền và chiến lược cập nhật giúp ứng dụng dùng cấu hình nhất quán, dễ chẩn đoán và an toàn, nhưng **không biến ConfigMap thành Secret hoặc nơi lưu dữ liệu có thể ghi**.
