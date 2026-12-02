# Đăng nhập ban đầu, thay thông tin quản trị và thu hồi bí mật tạm

Sau khi cài Argo CD đầy đủ, bước tiếp theo là dùng danh tính bootstrap để thiết lập quản trị, thay mật khẩu ban đầu và loại bỏ những bí mật chỉ phục vụ khởi tạo. Quy trình cần kết thúc với đường truy cập quản trị đã được xác minh, không còn phụ thuộc vào mật khẩu tạm.

Bài học thuộc chương **Cài đặt** của module Argo CD. Các ví dụ dùng namespace `argocd`; nếu môi trường dùng namespace khác, phải thay ở từng lệnh và kiểm tra đúng kubecontext.

Sau bài học, bạn có thể:

- Phân biệt tài khoản admin, mật khẩu ban đầu, Secret lưu mật khẩu tạm và token.
- Đăng nhập qua endpoint đã được xác định và đổi mật khẩu bằng prompt.
- Xóa đúng Secret bootstrap sau khi xác minh mật khẩu mới.
- Kiểm tra danh tính thay thế trước khi vô hiệu hóa admin.
- Thu hồi token hoặc bản sao bí mật tạm theo loại credential.
- Xử lý các lỗi thường gặp mà không xóa nhầm Secret vận hành.

## 1. Hiểu các thành phần trước khi thao tác

Trong mô hình cài đặt đầy đủ thông thường, Argo CD có tài khoản built-in `admin` với quyền quản trị hệ thống. Tài khoản này phù hợp cho khởi tạo; sau đó nên chuyển sang danh tính cá nhân hoặc SSO với quyền được quản lý. [User Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/)

Có những đối tượng khác nhau dễ bị gọi chung là “mật khẩu Argo CD”:

| Thành phần | Ý nghĩa | Khi nào xử lý? |
|---|---|---|
| Tài khoản `admin` | Danh tính built-in có quyền quản trị | Dùng bootstrap, rồi vô hiệu hóa theo mô hình đã chọn |
| Mật khẩu ban đầu | Giá trị tạm để đăng nhập lần đầu khi được hệ thống sinh | Thay sau lần đăng nhập đầu |
| `argocd-initial-admin-secret` | Secret giữ bản mật khẩu ban đầu ở dạng có thể đọc lại | Xóa sau khi mật khẩu mới đã được xác minh |
| `argocd-secret` | Secret vận hành chứa các dữ liệu cấu hình nhạy cảm của Argo CD | Quản lý theo vòng đời riêng; không xóa để dọn mật khẩu tạm |
| Token phiên hoặc API | Credential đã được phát hành cho một danh tính/mục đích | Thu hồi hoặc hết hạn theo cơ chế tương ứng |
| Secret SSO/repository/cluster | Credential của các tích hợp vận hành | Xoay vòng theo người sở hữu; không coi là bí mật bootstrap mặc định |

Một bản cài dùng chart hoặc quy trình riêng có thể đã cung cấp mật khẩu, tắt admin hoặc cấu hình danh tính khác. Vì vậy, “không thấy initial-admin-secret” chưa đủ để kết luận cài đặt hỏng.

## 2. Trình tự hoàn tất bootstrap

~~~mermaid
flowchart TD
    Installed["Argo CD đã được cài"]
    Access["Xác minh endpoint và quyền Kubernetes"]
    Initial["Lấy mật khẩu bootstrap nếu có"]
    Login["Đăng nhập đúng instance"]
    Change["Đổi mật khẩu và đăng nhập lại"]
    Delete["Xóa Secret mật khẩu ban đầu"]
    Identity["Thiết lập danh tính quản trị thay thế"]
    Verify["Kiểm tra đăng nhập và quyền hiệu lực"]
    Disable["Vô hiệu hóa admin theo quyết định quản trị"]
    Revoke["Thu hồi credential tạm và bàn giao"]
    Installed --> Access
    Access --> Initial
    Initial --> Login
    Login --> Change
    Change --> Delete
    Delete --> Identity
    Identity --> Verify
    Verify --> Disable
    Disable --> Revoke
~~~

Đây là trình tự cho trường hợp dùng admin bootstrap mặc định. Nếu tổ chức đã cấu hình SSO và vô hiệu hóa admin ngay từ đầu, dùng quy trình danh tính của tổ chức thay vì tạo thêm một đường bootstrap ngoài ý định.

Hai điều kiện quan trọng:

1. Chỉ xóa bản mật khẩu ban đầu sau khi biết đường đăng nhập mới hoạt động.
2. Chỉ tắt danh tính quản trị đang dùng sau khi có danh tính thay thế cùng đường khôi phục được kiểm tra.

## 3. Chuẩn bị đúng đường truy cập

### 3.1. Kiểm tra context và namespace

~~~powershell
kubectl config current-context
kubectl --namespace argocd get service argocd-server
kubectl --namespace argocd get pod
~~~

Đối chiếu context với cluster được giao. Khi làm trên nhiều môi trường, nên ghi rõ tên instance, namespace và hostname trong biên bản bootstrap.

Quyền đọc Secret qua Kubernetes và quyền đăng nhập Argo CD là hai lớp khác nhau. Một người có quyền đọc Secret bootstrap có thể lấy credential admin, nên quyền đó cần nằm trong phạm vi người được giao khởi tạo.

### 3.2. Dùng endpoint vận hành hoặc port-forward dev

Nếu môi trường đã có hostname cùng TLS được tin cậy, dùng endpoint đó. Ví dụ:

~~~text
https://argocd.example.com
~~~

Nếu thực hành trên cluster riêng chưa có ingress, có thể mở port-forward:

~~~powershell
kubectl --namespace argocd port-forward service/argocd-server 8080:443
~~~

Giữ terminal này chạy và truy cập `https://localhost:8080` từ máy đang mở forward. Port-forward tạo đường tới service; nó không tự thay thế xác thực Argo CD.

Với cài đặt có chứng chỉ tự ký, cần thiết lập tin cậy phù hợp. Trong bài thực hành cục bộ, CLI có thể dùng `--insecure` để bỏ qua kiểm tra chứng chỉ/tên máy chủ; đây là lựa chọn của đường truy cập thử nghiệm, không phải thay đổi mật khẩu hay tắt xác thực.

Không cần chuyển service thành LoadBalancer công khai chỉ để thực hiện bootstrap qua máy được quản trị.

## 4. Lấy đúng mật khẩu ban đầu

Argo CD cung cấp lệnh đọc mật khẩu khởi tạo:

~~~powershell
argocd admin initial-password --namespace argocd
~~~

Lệnh này đọc thông tin qua Kubernetes theo quyền và kubeconfig tương ứng, rồi in mật khẩu ban đầu. Nó không yêu cầu bạn đã đăng nhập Argo CD bằng chính mật khẩu đang cần lấy. [argocd admin initial-password](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_initial-password/)

Vì kết quả là credential quản trị, thực hiện trong terminal riêng phù hợp; không chạy bước in này trong pipeline hoặc buổi chia sẻ màn hình đang ghi log công khai. Chỉ chuyển giá trị vào nơi nhập mật khẩu hoặc cơ chế lưu bí mật đã được tổ chức chấp thuận.

### Kiểm tra Secret có tồn tại mà không đọc giá trị

~~~powershell
kubectl --namespace argocd get secret argocd-initial-admin-secret --ignore-not-found -o name
~~~

Nếu không có kết quả và lệnh không báo lỗi quyền/kết nối, Secret không tồn tại ở namespace đã kiểm tra. Cần xác định nguyên nhân trước khi tiếp tục:

- Mật khẩu đã được đổi và Secret đã được dọn.
- Bản cài cung cấp mật khẩu theo cơ chế khác.
- Admin đã bị vô hiệu hóa.
- Bạn đang xem sai namespace hoặc cluster.
- Quá trình khởi tạo chưa hoàn tất.

Không lấy một mật khẩu đã lưu từ môi trường khác để thử liên tục. Định danh instance là một phần của quy trình, không chỉ tên tài khoản.

## 5. Đăng nhập lần đầu và xác nhận danh tính

### 5.1. Endpoint có TLS tin cậy

~~~powershell
argocd login argocd.example.com --username admin
~~~

Nhập mật khẩu ban đầu tại prompt. Tránh đặt mật khẩu trực tiếp trong tham số lệnh để giảm việc xuất hiện trong lịch sử shell hoặc danh sách đối số tiến trình.

### 5.2. Endpoint port-forward cục bộ

Trong môi trường thực hành dùng chứng chỉ tự ký và đã chủ động chấp nhận giới hạn của đường này:

~~~powershell
argocd login localhost:8080 --username admin --insecure
~~~

Cờ `--insecure` chỉ liên quan kiểm tra chứng chỉ phía CLI. Nó không có nghĩa “dùng tài khoản không mật khẩu”.

Nếu môi trường ingress yêu cầu gRPC-web, tùy chọn kết nối phải theo thiết kế thật. Không thêm các cờ kết nối một cách ngẫu nhiên khi lỗi gốc là sai tài khoản hoặc sai instance.

### 5.3. Xem tài khoản đang được dùng

~~~powershell
argocd account get-user-info
~~~

Đối chiếu danh tính và instance với kế hoạch bootstrap. Lệnh này phục vụ xem người dùng hiện tại; không cần in token để biết đang đăng nhập bằng ai. [argocd account get-user-info](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_get-user-info/)

Nếu browser và CLI đang dùng các session khác nhau, phải kiểm tra riêng từng giao diện cần bàn giao.

## 6. Đổi mật khẩu quản trị bằng prompt

Sau khi đã xác nhận đang ở đúng instance và tài khoản:

~~~powershell
argocd account update-password
~~~

Nhập mật khẩu hiện tại và mật khẩu mới theo prompt. Tạo mật khẩu theo chính sách tổ chức và lưu tại kho quản lý bí mật được phép dùng, thay vì ghi vào README, ticket hoặc values bản rõ.

Lệnh cũng hỗ trợ cập nhật một local account được chỉ định khi người gọi có quyền phù hợp. Trong bootstrap mặc định, không truyền `--account` giúp tập trung vào tài khoản hiện đang đăng nhập. [argocd account update-password](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_update-password/)

### Đổi xong phải xác minh lại

Đăng nhập lại bằng mật khẩu mới:

~~~powershell
argocd login argocd.example.com --username admin
argocd account get-user-info
~~~

Nếu đang dùng port-forward, dùng `localhost:8080` cùng tùy chọn TLS tương ứng của bài thực hành.

Đổi mật khẩu admin ảnh hưởng tới các JWT admin đã có; tài liệu bảo mật nêu các token admin hiện tại bị thu hồi khi mật khẩu được cập nhật. Vì vậy, một phiên cũ không tiếp tục dùng được có thể là kết quả mong đợi và cần đăng nhập lại. [Security Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/)

Không cần thử mật khẩu cũ nhiều lần để “chắc chắn”, vì thất bại liên tiếp có thể kích hoạt giới hạn đăng nhập. Kết quả đổi mật khẩu, đăng nhập mới và trạng thái danh tính là bằng chứng chính cần lưu.

### Không đưa mật khẩu mới vào Git

Nếu dùng Helm hoặc một hệ thống quản lý cấu hình có giá trị cung cấp mật khẩu, cần phối hợp với nguồn quản lý đó. Một giá trị cũ vẫn được automation áp lại có thể làm cấu hình đăng nhập thay đổi ngoài ý định.

Đừng giải quyết bằng cách commit mật khẩu mới bản rõ. Cần xác định cơ chế nào sở hữu trường credential và cách lưu trữ, xoay vòng phù hợp của cơ chế đó.

## 7. Xóa Secret giữ mật khẩu ban đầu

Khi mật khẩu mới đã được xác minh:

~~~powershell
kubectl --namespace argocd delete secret argocd-initial-admin-secret --ignore-not-found
~~~

Kiểm tra lại mà không đọc giá trị:

~~~powershell
kubectl --namespace argocd get secret argocd-initial-admin-secret --ignore-not-found -o name
~~~

Kết quả mong đợi là không còn đối tượng này, với điều kiện lệnh đã thực hiện thành công và không bị lỗi quyền hoặc kết nối.

Hướng dẫn bắt đầu chính thức xác định Secret này dùng để giữ mật khẩu ban đầu và khuyến nghị xóa sau khi đổi mật khẩu. Nó khác với `argocd-secret` đang phục vụ vận hành. [Getting Started](https://argo-cd.readthedocs.io/en/stable/getting_started/)

### Xóa Secret không đồng nghĩa đổi mật khẩu

Hai thao tác có mục đích khác nhau:

| Thao tác | Tác dụng |
|---|---|
| Đổi mật khẩu admin | Thay credential đăng nhập hiện có |
| Xóa initial-admin-secret | Bỏ bản sao có thể đọc lại của mật khẩu ban đầu |
| Tắt admin | Vô hiệu hóa danh tính built-in theo cấu hình |
| Thu hồi token | Loại credential đã phát hành theo cơ chế token tương ứng |

Xóa Secret trước nhưng vẫn để mật khẩu ban đầu có hiệu lực không hoàn thành yêu cầu thay credential bootstrap.

Cũng không xóa toàn bộ `argocd-secret` hoặc mọi Secret trong namespace để “dọn cho sạch”. Chúng có thể chứa dữ liệu cần thiết cho xác thực, chữ ký hoặc các tích hợp vận hành.

## 8. Thiết lập danh tính quản trị thay thế

Trong tổ chức có nhiều người dùng, nên dùng SSO với tài khoản cá nhân và ánh xạ nhóm phù hợp. Nhóm rất nhỏ có thể chọn local account riêng nếu đó là quyết định quản trị.

Danh tính thay thế cần có:

- Chủ sở hữu rõ ràng.
- Cơ chế xác thực phù hợp.
- Quyền quản trị cần thiết cho công việc.
- Khả năng thu hồi khi người dùng đổi vai trò hoặc rời nhóm.
- Quy trình khôi phục khi identity provider hoặc đường đăng nhập gặp sự cố.

Không nên dùng một token admin chung cho CI để thay cho thiết kế tài khoản automation. Automation cần credential theo phạm vi và mục đích riêng.

### Xác minh bằng phiên độc lập

Với SSO đã được cấu hình:

~~~powershell
argocd login argocd.example.com --sso
argocd account get-user-info
~~~

Dùng phiên mới hoặc context CLI riêng để tránh vô tình kiểm tra bằng session admin cũ. Với Web UI, một phiên trình duyệt tách biệt giúp xác nhận luồng đăng nhập thay thế từ đầu.

Kiểm tra các quyền cần cho vai trò. Ví dụ xem một Application dev hoặc đánh giá một quyền quản trị đã được giao:

~~~powershell
argocd app get orders-dev
argocd account can-i update projects orders
~~~

Lệnh `can-i` đánh giá action/resource/object của quyền Argo CD. Kết quả cần đối chiếu với thiết kế thực tế; tên project trong ví dụ không có ý nghĩa bắt buộc. [argocd account can-i](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/)

### Không chỉ kiểm tra một quyền được phép

Đối với tài khoản phát triển thông thường, cần xác nhận các thao tác ngoài phạm vi không được cấp. Với danh tính quản trị thay thế, cần xác nhận đủ quyền để sửa cấu hình danh tính và xử lý các công việc đã giao.

Đăng nhập thành công nhưng bị thiếu quyền quản trị chưa đủ điều kiện tắt tài khoản bootstrap. Ngược lại, một nhóm phát triển tự nhiên nhận quyền toàn hệ thống cũng là dấu hiệu phải xem lại RBAC.

## 9. Vô hiệu hóa admin khi đường thay thế đã hoạt động

Quyết định tắt admin cần thực hiện qua nguồn cấu hình lâu dài của môi trường, để lần cập nhật tiếp theo không bật lại ngoài ý định.

Trường cấu hình trong `argocd-cm`:

~~~yaml
data:
  admin.enabled: "false"
~~~

Đây là trích đoạn thay đổi, không phải manifest hoàn chỉnh để ghi đè mọi cấu hình khác.

Nếu tổ chức dùng Helm quản lý trường này, biểu diễn tương ứng cần được đặt trong values của đúng chart version, ví dụ theo cấu trúc chart đang hỗ trợ:

~~~yaml
configs:
  cm:
    admin.enabled: "false"
~~~

Nếu dùng manifest/Kustomize, cập nhật ConfigMap hoặc patch trong nguồn được quản lý rồi áp dụng qua quy trình đó. Chỉ thay đúng trường cần thay, giữ các cấu hình đang có.

Tài liệu quản lý người dùng mô tả `admin.enabled: "false"` để vô hiệu hóa admin sau khi có người dùng thay thế. [User Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/)

### Điều kiện trước khi tắt

| Điều kiện | Bằng chứng |
|---|---|
| Danh tính mới đăng nhập được | Phiên đăng nhập mới và thông tin người dùng |
| Quyền phù hợp | Các kiểm tra quyền trong phạm vi quản trị được giao |
| Có đường khôi phục | Người giữ quyền Kubernetes hoặc cơ chế khẩn cấp đã được thống nhất |
| Thay đổi được lưu lâu dài | Commit/values/overlay và người sở hữu |
| Không có automation phụ thuộc admin bootstrap | Kiểm kê job và credential liên quan |

Sau khi cấu hình được áp dụng, đăng nhập lại bằng danh tính thay thế và xác nhận quyền vẫn đúng. Việc kiểm tra admin bị vô hiệu hóa phải là thao tác có kiểm soát, không thử đăng nhập lỗi lặp đi lặp lại.

Trong môi trường thực hành chưa có danh tính thay thế, có thể hoàn tất đổi mật khẩu và dọn Secret tạm trước. Ghi rõ bước tắt admin còn phụ thuộc việc thiết lập danh tính mới; không tự khóa đường quản trị duy nhất.

## 10. Thu hồi các credential tạm đúng theo loại

Không phải quy trình bootstrap nào cũng tạo token hoặc credential bổ sung. Nếu có, cần kiểm kê những gì đã phát hành thay vì chỉ xóa Secret ban đầu.

| Loại credential | Cách khép lại phù hợp |
|---|---|
| Mật khẩu ban đầu | Đổi mật khẩu và xóa Secret giữ bản ban đầu |
| Token local account tạm | Xóa token theo ID và tài khoản đã phát hành |
| Project role token tạm | Xóa tham chiếu token của đúng project/role |
| Session CLI hoặc browser | Đăng xuất và quản lý credential lưu cục bộ phù hợp |
| Credential của IdP | Thu hồi theo cơ chế identity provider |
| Biến môi trường chứa token tạm | Bỏ sau khi đã xử lý hiệu lực của credential |
| File hoặc bản sao credential tạo trong bootstrap | Xử lý theo cơ chế lưu trữ và xóa dữ liệu của tổ chức |

### Local account token

Nếu đã tạo token cho account tạm `bootstrap-bot`, có thể thu hồi token đúng ID:

~~~text
argocd account delete-token --account bootstrap-bot TOKEN_ID
~~~

`TOKEN_ID` là placeholder định danh token cần thu hồi, không phải nội dung bí mật của token. Xác minh account và ID từ hồ sơ cấp token trước khi chạy. [argocd account delete-token](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_delete-token/)

### Project role token

Với token của project role, dùng cơ chế xóa token của project/role tương ứng. CLI có lệnh `argocd proj role delete-token`; cách chỉ định token phải theo phiên bản CLI và thông tin token thực tế. [argocd proj role delete-token](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_proj_role_delete-token/)

Không xóa role đang được nhiều công việc sử dụng chỉ để thu hồi một token tạm.

### Đăng xuất và dọn môi trường làm việc

~~~powershell
argocd logout argocd.example.com
~~~

Nếu bootstrap dùng biến môi trường token tạm trong phiên PowerShell:

~~~powershell
Remove-Item Env:ARGOCD_AUTH_TOKEN -ErrorAction SilentlyContinue
~~~

Đăng xuất hoặc xóa biến cục bộ không đồng nghĩa mọi bản sao token đã bị thu hồi ở phía xác thực. Cần xử lý hiệu lực credential trước, rồi dọn các bản sao không còn cần.

Nếu đã dùng clipboard hoặc file tạm cho credential, xử lý cả các vị trí đó theo chính sách của môi trường. Không coi việc xóa lịch sử của một terminal là bằng chứng rằng mọi bản sao đã biến mất.

## 11. Nếu bí mật bootstrap từng bị lộ

Ví dụ, mật khẩu bị đưa vào log pipeline hoặc ảnh chụp màn hình đã chia sẻ. Khi đó, xóa bản log không đủ để làm credential cũ mất hiệu lực.

Quy trình cần ưu tiên:

1. Xác định credential nào lộ và nó có quyền gì.
2. Đổi hoặc thu hồi credential theo cơ chế tương ứng.
3. Xác minh đường truy cập hợp lệ vẫn hoạt động.
4. Xử lý các bản sao và quyền truy cập tới nơi đã lưu.
5. Xem hoạt động liên quan trong khoảng thời gian ảnh hưởng.
6. Ghi nhận kết quả và sửa bước bootstrap đã làm lộ dữ liệu.

Đổi mật khẩu admin không tự thu hồi mọi loại token của người dùng khác, project role hoặc identity provider. Phải phân loại trước khi kết luận sự cố đã khép lại.

Không đưa lại credential cũ vào ticket để “chứng minh nó từng lộ”. Bằng chứng có thể ghi loại credential, định danh, thời điểm và thao tác thu hồi mà không lưu giá trị bí mật.

## 12. Lỗi thường gặp và hướng xử lý

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Không thấy initial-admin-secret | Đúng cluster/namespace, cơ chế cấp mật khẩu, trạng thái bootstrap và việc đã dọn trước đó |
| Không đọc được Secret | Quyền Kubernetes của danh tính đang dùng |
| CLI không kết nối được | Port-forward/ingress, hostname, TLS và giao thức |
| Lấy được mật khẩu nhưng không đăng nhập được | Secret có thuộc đúng instance không, mật khẩu đã đổi chưa, admin có đang bật không |
| Lệnh sau đổi mật khẩu báo unauthenticated | Session cũ có thể đã không còn hiệu lực; đăng nhập lại |
| Admin bật lại sau lần Helm/GitOps cập nhật | Nguồn quản lý lâu dài còn giá trị cũ hoặc thiếu trường cần giữ |
| SSO đăng nhập được nhưng không quản trị được | Claim nhóm, ánh xạ role và policy có hiệu lực |
| Người dùng thường có quá nhiều quyền | Default policy và các role/group đang kết hợp |
| Xóa biến token nhưng request cũ vẫn hợp lệ | Credential phía server/IdP chưa được thu hồi |
| Dọn nhầm Secret vận hành | Dùng quy trình khôi phục có thẩm quyền, không tiếp tục xóa để thử |

### Khi mất đường quản trị

Dùng cơ chế khôi phục đã được tổ chức thống nhất, với người có quyền phù hợp trên Kubernetes hoặc hệ thống danh tính. Kiểm tra cấu hình thực tế và hướng dẫn đúng phiên bản trước khi sửa các trường nhạy cảm.

Không xóa toàn bộ namespace Argo CD hoặc `argocd-secret` để “reset đăng nhập”. Các thao tác đó có phạm vi rộng hơn nhiều so với khôi phục một tài khoản.

Trong hệ thống được GitOps hoặc Helm quản lý, thay đổi khẩn cấp cần được hòa giải với nguồn lâu dài để không bị ghi đè trở lại.

## 13. Bằng chứng hoàn tất không chứa bí mật

Một bản ghi bootstrap có thể gồm:

~~~text
Instance và namespace:
Phiên bản Argo CD:
Ngày giờ thực hiện:
Người thực hiện:

Mật khẩu ban đầu đã được thay: có/không
Đăng nhập bằng mật khẩu mới đã xác minh: có/không
Initial-admin-secret đã được xóa: có/không

Danh tính quản trị thay thế:
Quyền đã kiểm tra:
Trạng thái admin.enabled:
Nguồn cấu hình lâu dài:

Credential tạm đã cấp:
Định danh credential đã thu hồi:
Đường khôi phục và người sở hữu:
Công việc còn lại:
~~~

Không ghi mật khẩu, bearer token, khóa riêng hoặc output Secret vào mẫu này.

Bằng chứng thu hồi nên cho thấy đúng loại credential và kết quả thực hiện. Ví dụ, ghi token ID đã xóa giúp truy vết mà không cần giữ nội dung token.

## 14. Thực hành bootstrap trong môi trường dev

Thực hiện trên instance dev được giao và chỉ dùng quyền cần cho bài thực hành.

1. Xác định đúng kubecontext, namespace và endpoint.
2. Kiểm tra cách bản cài cung cấp credential ban đầu.
3. Nếu có mật khẩu tự sinh, đọc bằng lệnh chuyên dụng trong terminal phù hợp.
4. Đăng nhập admin và xem thông tin danh tính.
5. Đổi mật khẩu bằng prompt, rồi đăng nhập lại.
6. Xóa đúng `argocd-initial-admin-secret` và kiểm tra đối tượng không còn.
7. Thiết lập danh tính cá nhân hoặc SSO theo môi trường.
8. Dùng phiên mới kiểm tra đăng nhập và quyền cần thiết.
9. Khi đủ điều kiện, tắt admin trong nguồn quản lý lâu dài và xác minh danh tính thay thế.
10. Thu hồi credential tạm thực sự đã được phát hành, đăng xuất phiên bootstrap và bàn giao bản ghi không chứa bí mật.

Nếu bài thực hành dừng ở giai đoạn chưa có danh tính thay thế, ghi rõ điều kiện còn thiếu và người chịu trách nhiệm hoàn tất. Kết quả cần phản ánh trạng thái thực tế: credential nào còn hiệu lực, danh tính nào quản trị hệ thống và nguồn cấu hình nào quyết định các giá trị đó.
