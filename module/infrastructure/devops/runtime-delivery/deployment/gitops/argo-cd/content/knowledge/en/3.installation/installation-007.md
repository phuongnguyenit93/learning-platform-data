# Truy cập UI bằng port-forward trong phòng lab

## Mục tiêu bài học

Sau bài này, bạn có thể mở Argo CD UI qua một cổng local bằng `kubectl port-forward`, giải thích ánh xạ cổng, đăng nhập vào bản cài lab và phân biệt lỗi kết nối, TLS, xác thực với lỗi vận hành Application.

Bài thuộc chương **Cài đặt** của module `DEVOPS_ARGO_CD`. Ví dụ dùng context `kind-argocd-lab`, namespace `argocd` và Service `argocd-server` của bản cài có API/UI. Thay các tên này nếu môi trường của bạn dùng cấu hình khác.

## 1. Port-forward giải quyết nhu cầu nào?

Trong lab, bạn cần truy cập UI nhưng chưa nhất thiết muốn cài ingress, tên miền ngoài hoặc LoadBalancer. `kubectl port-forward` tạo một đường chuyển tiếp từ cổng trên máy chạy lệnh tới một cổng của Pod được chọn trong cluster. Argo CD hướng dẫn sử dụng cách này để truy cập API server mà không phải công khai Service ra ngoài. [Getting Started của Argo CD](https://argo-cd.readthedocs.io/en/stable/getting_started/).

```mermaid
flowchart LR
    B[Trình duyệt: HTTPS 127.0.0.1:8080] --> L[kubectl nghe tại cổng local 8080]
    L --> API[Kubernetes API của cluster lab]
    API --> P[Pod argocd-server được chọn]
    S[Service argocd-server: cổng 443] -.->|Dùng để xác định Pod và target port| P
```

Sơ đồ là mô hình logic. Khi forward theo Service, `kubectl` chọn Pod phù hợp rồi chuyển tiếp tới cổng của Pod đó; đây không phải một lần xuất bản Service thành endpoint mạng công cộng. [Tham chiếu kubectl port-forward](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/).

Port-forward tồn tại cùng tiến trình đang chạy. Đóng terminal hoặc dừng lệnh sẽ đóng đường truy cập local, còn Argo CD và các ứng dụng trong cluster vẫn tiếp tục theo trạng thái riêng.

## 2. Điều kiện trước khi mở cổng

Cần có:

- `kubectl` và kubeconfig truy cập được cluster cài Argo CD.
- Đúng context và namespace.
- Bản cài có API server/UI; bản Argo CD Core không cung cấp UI theo mô hình đầy đủ.
- Service `argocd-server` và Pod phục vụ nó đang tồn tại.
- Quyền đọc tài nguyên và mở port-forward theo chính sách cluster.
- Một cổng local chưa bị tiến trình khác sử dụng.

Kiểm tra context và tài nguyên:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context kind-argocd-lab -n argocd get service argocd-server
kubectl --context kind-argocd-lab -n argocd get pods -l app.kubernetes.io/name=argocd-server
```

Label trong ví dụ theo cài đặt thông dụng. Nếu chart hoặc overlay đổi label, đọc selector của Service để xác định đúng Pod.

Nếu dùng Deployment tên tiêu chuẩn, chờ rollout cài đặt hoàn tất:

```bash
kubectl --context kind-argocd-lab -n argocd rollout status deployment/argocd-server --timeout=180s
```

Lệnh chờ thất bại không được sửa bằng việc đổi cổng local. Khi Pod chưa sẵn sàng, cần xem sự kiện, logs và tài nguyên của bản cài trước.

## 3. Mở đường truy cập chỉ trên loopback

Trong terminal thứ nhất, chạy:

```bash
kubectl --context kind-argocd-lab -n argocd port-forward --address 127.0.0.1 svc/argocd-server 8080:443
```

Giải thích từng phần:

| Phần lệnh | Ý nghĩa |
| --- | --- |
| `--context kind-argocd-lab` | Chọn cluster từ kubeconfig |
| `-n argocd` | Tìm Service trong namespace cài đặt |
| `svc/argocd-server` | Dùng Service để chọn Pod và cổng đích |
| `--address 127.0.0.1` | Nghe trên địa chỉ loopback IPv4 của máy chạy lệnh |
| `8080:443` | Cổng local 8080 ánh xạ tới cổng Service 443, rồi tới target port tương ứng |

Service có thể chuyển cổng 443 tới một cổng số khác bên trong Pod. Vì vậy không cần suy rằng tiến trình trong container nhất thiết nghe trực tiếp tại 443. [Ánh xạ cổng theo Service](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/).

Output có dạng minh họa:

```text
Forwarding from 127.0.0.1:8080 -> <cổng đích đã resolve>
```

Con số sau mũi tên phụ thuộc cấu hình Service/Pod. Điều quan trọng là listener local đã được tạo và lệnh tiếp tục chạy. Khi trình duyệt gửi request, terminal có thể xuất thêm thông báo xử lý kết nối.

Giữ terminal này mở. Dùng terminal khác cho các lệnh kiểm tra hoặc lấy thông tin đăng nhập.

## 4. Mở đúng URL và hiểu HTTPS

Trong trình duyệt trên máy có listener local, mở:

```text
https://127.0.0.1:8080
```

Cổng local là 8080 nhưng giao thức vẫn là HTTPS trong ví dụ. Cổng số 8080 không tự có nghĩa phải dùng HTTP.

Ở bản cài lab mặc định, Argo CD có thể dùng chứng chỉ tự ký nên trình duyệt hiển thị cảnh báo về độ tin cậy hoặc tên chứng chỉ. Đây là lỗi xác minh TLS khác với lỗi không kết nối được cổng. Argo CD hỗ trợ cấu hình chứng chỉ TLS riêng; mặc định chưa cấu hình đầy đủ có thể dùng chứng chỉ tự ký. [TLS configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/tls/).

Với lab do bạn kiểm soát, xác nhận đây là đúng đường forward tới instance vừa cài và kiểm tra thông tin chứng chỉ. Có thể chấp nhận ngoại lệ cho endpoint lab theo chính sách môi trường hoặc cấu hình chứng chỉ được tin cậy phù hợp. Khi dùng endpoint chung của tổ chức, cần xử lý trust và hostname theo cấu hình được quản lý.

Phân biệt ba lớp:

```text
Kết nối tới local port được chưa?
              ↓
TLS có được trình duyệt chấp nhận chưa?
              ↓
Argo CD có chấp nhận đăng nhập không?
```

Một cảnh báo chứng chỉ không có nghĩa sai mật khẩu. Một lỗi `Connection refused` cũng chưa liên quan đến tài khoản `admin`.

### Nếu cổng 8080 đang được dùng

Dừng lần chạy không thành công, chọn một cổng local khác:

```bash
kubectl --context kind-argocd-lab -n argocd port-forward --address 127.0.0.1 svc/argocd-server 8443:443
```

Khi đó URL là:

```text
https://127.0.0.1:8443
```

Phần bên trái thay đổi; cổng Service bên phải vẫn là 443. Đừng mở URL cũ rồi kết luận lệnh mới không hoạt động.

## 5. Đăng nhập UI của bản cài lab

Với bản cài mới dùng tài khoản quản trị local mặc định, tên đăng nhập là `admin`. Mật khẩu ban đầu được tạo và lưu trong Secret `argocd-initial-admin-secret` tại namespace cài đặt. Có thể đọc bằng Argo CD CLI. [Đăng nhập lần đầu](https://argo-cd.readthedocs.io/en/stable/getting_started/).

Trong terminal thứ hai, dùng đúng context Kubernetes:

```bash
argocd admin initial-password --context kind-argocd-lab -n argocd
```

`--context` ở lệnh quản trị này là kubeconfig context dùng để đọc dữ liệu từ cluster. Nó không phải tên Application hay tên cluster đích được Application lựa chọn. [Tham chiếu initial-password](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_initial-password/).

Các bước trên UI:

1. Mở URL đang được forward.
2. Xác nhận đã tới trang đăng nhập Argo CD.
3. Nhập tài khoản `admin` và mật khẩu ban đầu của đúng instance.
4. Đăng nhập và kiểm tra trang Applications hoặc khu vực điều hướng chính.
5. Đổi mật khẩu ban đầu qua chức năng tài khoản hoặc quy trình CLI phù hợp; sau khi đổi, xử lý Secret mật khẩu ban đầu theo hướng dẫn của Argo CD.

Thông tin mật khẩu chỉ nên dùng cho phiên quản trị của bạn. Không đưa nội dung này vào ảnh chụp màn hình, ghi chú chia sẻ hoặc commit Git.

Nếu Secret không tồn tại, không tự suy rằng mật khẩu là tên Pod hoặc một giá trị phổ biến. Có thể tài khoản đã được cấu hình trước, mật khẩu đã đổi và Secret đã được xóa, admin local bị tắt hoặc hệ thống sử dụng SSO. Kiểm tra đúng kiểu cài và quy trình tài khoản hiện tại.

Mật khẩu ban đầu không phải cơ chế reset mật khẩu. Khi cần khôi phục tài khoản, dùng hướng dẫn riêng của đúng phiên bản và mô hình xác thực. [FAQ về mật khẩu admin](https://argo-cd.readthedocs.io/en/stable/faq/).

## 6. Xác nhận đã truy cập đúng instance

Mở được trang đăng nhập chưa đủ để biết bạn đang nhìn đúng cluster lab, đặc biệt khi có nhiều cửa sổ terminal hoặc nhiều lần forward.

Có thể đối chiếu:

- Context và namespace ở lệnh port-forward.
- Service/Pod được lấy từ đúng cluster quản lý.
- URL/cổng local trong trình duyệt.
- Phiên bản và thông tin hiển thị của instance khi có.
- Các Application dự kiến tồn tại trong instance đó.

Nếu lab mới chưa tạo Application, danh sách trống là bình thường. UI trống không phải bằng chứng rằng đường truy cập bị lỗi.

Khi đã có Application, chỉ cần đọc thông tin để xác nhận luồng quan sát. Không cần bấm Sync hoặc tạo một ứng dụng production chỉ để thử xem UI có kết nối được hay không.

Cũng cần tách hai đối tượng:

```text
Cluster chứa argocd-server → nơi đường port-forward đi tới
Cluster của Application    → đích mà ứng dụng sẽ được phân phối
```

Port-forward tới UI không tự đăng ký cluster ngoài và không thay đổi destination của Application.

## 7. Vòng đời phiên port-forward

Theo cơ chế của `kubectl`, nếu có nhiều Pod phù hợp, một Pod sẽ được chọn. Khi Pod đó kết thúc, phiên forward kết thúc và cần chạy lại lệnh để tiếp tục. [Vòng đời phiên port-forward](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/).

Điều này tạo ra một số hành vi dễ gặp:

| Sự kiện | Kết quả có thể thấy |
| --- | --- |
| Đóng terminal hoặc nhấn Ctrl+C | Local listener dừng, trình duyệt không gọi API qua cổng đó được |
| Laptop ngủ hoặc mất đường tới Kubernetes API | Phiên chuyển tiếp có thể bị ngắt |
| Pod server được thay trong rollout | Phiên đang gắn với Pod cũ có thể kết thúc |
| Service có nhiều replica khỏe | Không có nghĩa phiên forward hiện tại tự chuyển sang Pod khác |
| Chạy lại lệnh thành công trên cùng cổng | Có thể tải lại trang để tiếp tục sử dụng |

Dừng port-forward không phải lệnh logout, không dừng controller và không xóa workload. Nếu trang đang có nội dung đã tải, nó có thể còn hiển thị nhưng các request tiếp theo sẽ lỗi khi đường kết nối không còn.

Khi hoàn thành phiên lab, đăng xuất UI nếu cần theo quy trình tài khoản rồi nhấn Ctrl+C trong terminal forward. Không cần xóa Service, Deployment hoặc namespace để đóng đường truy cập local.

## 8. Chạy lệnh ở máy nào thì loopback thuộc máy đó

`127.0.0.1` là địa chỉ loopback của môi trường đang chạy listener. Nếu chạy `kubectl` trong một máy ảo, máy từ xa, container hoặc môi trường WSL, cần hiểu đường đi từ trình duyệt tới listener đó.

Ví dụ:

```text
kubectl chạy trên laptop      → trình duyệt cùng laptop thường truy cập loopback trực tiếp
kubectl chạy trên máy SSH xa  → 127.0.0.1 của laptop không tự là listener trên máy xa
```

Trong trường hợp dùng máy xa, cần một đường chuyển tiếp bổ sung được thiết kế phù hợp hoặc chạy `kubectl` tại máy có trình duyệt. Không nên đổi sang bind mọi interface chỉ vì chưa xác định listener đang ở đâu.

Với WSL và các công cụ desktop, hành vi forwarding giữa môi trường có thể phụ thuộc cấu hình. Trước tiên hãy kiểm tra lệnh báo nghe ở đâu, trình duyệt chạy ở đâu và cổng local có thực sự được tới từ môi trường đó không.

## 9. Chẩn đoán từ ngoài vào trong

### 9.1. Không tạo được listener local

Triệu chứng: lệnh báo cổng đã được sử dụng hoặc không bind được.

- Chọn cổng local khác như 8443.
- Kiểm tra terminal cũ có đang giữ cổng không.
- Xác nhận địa chỉ bind phù hợp môi trường chạy lệnh.

Lỗi này xảy ra trước khi trình duyệt đăng nhập; thay mật khẩu không giải quyết được.

### 9.2. Không tìm được Service hoặc Pod

Kiểm tra:

```bash
kubectl --context kind-argocd-lab -n argocd get services
kubectl --context kind-argocd-lab -n argocd get pods -o wide
kubectl --context kind-argocd-lab -n argocd describe service argocd-server
```

Nếu Service đổi tên do chart hoặc release name, dùng tên thật. Nếu selector không chọn Pod phù hợp, cần xử lý cấu hình Service/workload thay vì chỉ thử lại lệnh forward.

Nếu Pod Pending hoặc không sẵn sàng:

```bash
kubectl --context kind-argocd-lab -n argocd get events --sort-by=.lastTimestamp
kubectl --context kind-argocd-lab -n argocd logs deployment/argocd-server --since=10m
```

Tên Deployment có thể khác theo cài đặt. Khi có nhiều replica hoặc container, chọn Pod/container liên quan để xem logs đầy đủ.

### 9.3. Kubernetes từ chối port-forward

Nếu báo `Forbidden`, kiểm tra credential và quyền với subresource liên quan:

```bash
kubectl --context kind-argocd-lab -n argocd auth can-i create pods/portforward
```

Quyền port-forward là quyền Kubernetes, khác với quyền đăng nhập UI Argo CD. Người mở tunnel có thể chưa có tài khoản ứng dụng; người có tài khoản ứng dụng có thể không có quyền mở tunnel.

### 9.4. Có listener nhưng trình duyệt không mở được trang

Đối chiếu lần lượt:

1. Lệnh còn chạy hay đã kết thúc?
2. Browser có đúng `https`, địa chỉ bind và cổng local không?
3. Trình duyệt và listener có cùng môi trường truy cập không?
4. Terminal có báo lỗi kết nối tới Pod không?
5. Server có dùng TLS theo cấu hình lab mặc định hay đã được tùy chỉnh cho topology khác?

Nếu cài đặt đã thay đổi chế độ TLS hoặc base path, phải đọc cấu hình thật. Lệnh mẫu được viết cho luồng lab tiêu chuẩn, không phải mọi ingress/SSO tùy chỉnh.

### 9.5. Tới trang đăng nhập nhưng không đăng nhập được

Đường chuyển tiếp có thể đã hoạt động. Tiếp tục kiểm tra tài khoản, mật khẩu của đúng instance, cấu hình admin local/SSO và logs xác thực phù hợp. Không cần tạo lại cluster chỉ vì một thông tin đăng nhập không đúng.

SSO có thể cần hostname và redirect URI đã đăng ký. Đăng nhập local qua port-forward và kiểm thử SSO với URL production là hai kịch bản khác nhau; một URL loopback bất kỳ không tự trở thành redirect URI hợp lệ.

## 10. Bảng phân biệt lỗi nhanh

| Triệu chứng | Lớp cần kiểm tra trước |
| --- | --- |
| `address already in use` | Cổng và tiến trình local |
| Không tìm thấy `argocd-server` | Context, namespace và tên Service |
| Chờ Pod quá thời gian | Tình trạng workload server và sự kiện Kubernetes |
| `Forbidden` khi mở tunnel | Kubernetes RBAC |
| Trình duyệt báo không kết nối được | Listener, URL, môi trường host và phiên forward |
| Trình duyệt cảnh báo chứng chỉ | TLS trust/hostname |
| UI từ chối mật khẩu | Tài khoản và xác thực Argo CD |
| SSO redirect sai địa chỉ | URL ngoài và cấu hình identity provider |
| UI hiện nhưng Application lỗi render | Source và repo-server, ngoài phạm vi đường truy cập UI |
| UI hiện nhưng sync bị từ chối | Policy/quyền triển khai, ngoài phạm vi tunnel |

Port-forward không thay đổi Secret, RBAC, sync policy hay nội dung Git. Nó chỉ cung cấp một đường truy cập tới endpoint được chọn.

## 11. Giới hạn của phương thức lab

Port-forward phù hợp để học hoặc chẩn đoán có kiểm soát. Phiên làm việc phụ thuộc vào tiến trình client và Pod được chọn, không cung cấp một endpoint dùng chung lâu dài như thiết kế ingress hoặc load balancer.

Nó cũng không đại diện đầy đủ cho đường mạng production. UI hoạt động qua port-forward chưa chứng minh DNS ngoài, ingress, certificate chain hoặc SSO redirect của endpoint chính thức đã đúng.

Khi chuyển sang truy cập dùng chung, cần thiết kế tên miền, TLS, xác thực, quyền và tính sẵn sàng theo nhu cầu. Không cần giải quyết toàn bộ các phần đó chỉ để hoàn thành bài lab port-forward đầu tiên.

## 12. Bài thực hành kiểm chứng

Thực hiện trong lab của bạn:

1. Xác nhận context, namespace, Service và Pod server.
2. Mở forward tại `127.0.0.1:8080` tới Service 443.
3. Truy cập đúng HTTPS URL và xử lý trust của chứng chỉ lab theo cấu hình.
4. Đăng nhập bằng tài khoản được chuẩn bị cho instance.
5. Ghi nhận rằng UI đã hiển thị đúng instance, không ghi mật khẩu vào kết quả bài học.
6. Dừng forward bằng Ctrl+C, quan sát các request mới không còn đi qua cổng đó.
7. Chạy lại lệnh trên cổng 8443 và truy cập URL tương ứng.

Tự trả lời:

- `8443:443` có thay cổng Service trong Kubernetes không?
- Đóng forward có làm Application ngừng được controller quản lý không?
- Vì sao hai server replica vẫn có thể yêu cầu chạy lại phiên forward khi Pod được chọn kết thúc?
- Vì sao cảnh báo chứng chỉ và sai mật khẩu cần xử lý ở hai lớp khác nhau?

Gợi ý: cổng bên trái thuộc client; tài nguyên và controller trong cluster vẫn tồn tại; phiên forward gắn với một Pod; TLS diễn ra trước xác thực tài khoản ứng dụng.

Hoàn thành bài khi bạn mở được UI đúng instance, hiểu đường ánh xạ **local port → Service/Pod server**, đăng nhập bằng tài khoản phù hợp và có thể đóng/mở lại phiên mà không thay đổi cấu hình triển khai.