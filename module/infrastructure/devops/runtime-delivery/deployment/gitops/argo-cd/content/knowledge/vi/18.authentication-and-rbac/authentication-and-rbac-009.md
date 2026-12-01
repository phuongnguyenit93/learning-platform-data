# Kiểm tra policy hiệu lực và quyền mặc định của người đăng nhập

## Mục tiêu và tình huống mở đầu

Trong Argo CD, đăng nhập thành công chỉ chứng minh hệ thống nhận diện được một phiên. Để kết luận người đó được xem, đồng bộ hay sửa một Application, cần biết **đúng danh tính của phiên, đúng policy đang được nạp và đúng yêu cầu phân quyền**. Một đoạn CSV có vẻ chặt chẽ chưa đủ chứng minh quyền thực tế đã chặt chẽ.

Giả sử nhóm nền tảng muốn thành viên mới chỉ nhìn thấy ứng dụng của nhóm mình. Quản trị viên thêm một dòng `deny` cho `team-b/private`, nhưng người đó vẫn mở được ứng dụng. Nguyên nhân có thể nằm ở `policy.default: role:readonly`: quyền đọc đã được cấp ở lớp mặc định trước khi policy riêng của tài khoản được xét. Một nguyên nhân khác là đang thử bằng phiên quản trị viên được lưu trong CLI.

Bài học thuộc phạm vi DEVOPS_ARGO_CD: phân phối ứng dụng Kubernetes theo GitOps, dùng Git làm trạng thái mong muốn và Argo CD đối soát với cluster. RBAC ở đây bảo vệ các yêu cầu gửi đến Argo CD. Nó cần được kiểm chứng cùng với AppProject và quyền của controller để kết luận một người có thể gây ra thay đổi nào trên Kubernetes.

Sau bài học, người học có thể:

- Xác định phiên đang gửi yêu cầu là tài khoản cục bộ, người dùng SSO hay token thuộc project.
- Tìm đầy đủ nguồn policy, gồm quyền mặc định và các phần policy ghép.
- Phân biệt kiểm tra cú pháp, mô phỏng một subject và kiểm tra quyền bằng phiên thực tế.
- Xây dựng ca kiểm tra được phép, bị từ chối và tài khoản chưa có nhóm riêng.
- Giải thích vì sao một kết quả `yes` chưa bảo đảm thao tác triển khai sẽ hoàn tất.
- Lưu bằng chứng đủ để người khác tái hiện kết luận mà không cần chia sẻ token.

Các lệnh trong bài là ví dụ để người học chạy trên môi trường của mình; những bảng kết quả lab là **kỳ vọng cần kiểm chứng**, không phải báo cáo đã thực thi trên một cluster cụ thể.

## 1. “Policy hiệu lực” gồm những gì?

Có thể xem một quyết định phân quyền như câu hỏi:

> Phiên này có được thực hiện action A trên resource R với object O, theo cấu hình đang hiệu lực tại thời điểm T hay không?

Ví dụ:

~~~text
Danh tính: lab.member
Resource:  applications
Action:    sync
Object:    team-a/dev-demo
Thời điểm: sau khi cấu hình RBAC mới đã được máy chủ nạp
~~~

Không nên rút gọn câu hỏi thành “lab.member thuộc role nào?”. Một role có thể kế thừa role khác; mọi người đăng nhập còn có baseline từ `policy.default`; người dùng SSO có nhiều claim; AppProject có thể bổ sung role cho yêu cầu liên quan đến project.

Để điều tra có hệ thống, thu thập các nhóm đầu vào sau:

| Nhóm đầu vào | Cần biết điều gì? | Sai sót dễ gặp |
|---|---|---|
| Phiên gọi API | Server, tài khoản, issuer, groups, phương thức đăng nhập | CLI còn dùng token quản trị viên |
| Cấu hình RBAC toàn cục | `policy.default`, `policy.csv`, các phần `policy.*.csv`, `policy.matchMode`, `scopes` | Chỉ đọc một file CSV trong Git |
| Policy project | Role, group và policy trong AppProject liên quan | Bỏ sót quyền cấp qua project |
| Hình dạng yêu cầu | Resource, action, object chính xác | Nhầm tên app với tên object RBAC |
| Phiên bản và cấu hình máy chủ | Hành vi RBAC của bản đang chạy, tham số liên quan | Dùng tài liệu bản mới để giải thích máy chủ cũ |
| Lớp thực thi phía sau | AppProject, kết nối repository, cluster credential, admission | Gọi mọi lỗi triển khai là lỗi quyền người dùng |

Quy trình tốt bắt đầu từ một thao tác cụ thể rồi lần ngược nguồn cấp quyền. Không bắt đầu bằng việc thêm wildcard để “xem có hết lỗi không”, vì hành động đó làm thay đổi chính đối tượng đang cần đo.

## 2. Quyền mặc định là baseline của phiên

### 2.1. Ba khái niệm “default” cần tách biệt

`policy.default` nằm trong `argocd-rbac-cm` và chỉ role được dùng làm baseline phân quyền. AppProject có tên `default` là một tài nguyên khác. Namespace mặc định của Kubernetes hoặc namespace cài Argo CD lại là chuyện khác nữa.

Ví dụ:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-rbac-cm
  namespace: argocd
data:
  policy.default: role:authenticated
  policy.matchMode: glob
  policy.csv: |
    p, role:team-a-reader, applications, get, team-a/*, allow
    g, lab.member, role:team-a-reader
~~~

Trong ví dụ này, chuỗi `role:authenticated` không có ý nghĩa đặc biệt chỉ vì tên của nó. Tên role không tự sinh quyền. Nếu không có policy cấp quyền cho role đó, baseline không được cấp quyền nghiệp vụ từ những dòng `p` trong ví dụ; quyền xem ứng dụng nhóm A của `lab.member` đến từ role riêng.

Đừng suy luận rằng mỗi role phải mang tên `role:authenticated`, hoặc rằng đây là một built-in role. Đây là tên do người vận hành chọn để thể hiện ý định.

### 2.2. Vì sao thêm deny chưa thu hồi được quyền mặc định?

Tài liệu Argo CD nêu rõ quyền được cấp qua default policy không thể bị chặn lại bằng `deny` cho người dùng. Vì vậy, khi muốn thu hẹp phạm vi cho người mới đăng nhập, cần thiết kế baseline phù hợp trước. Đặt baseline rộng rồi cố vá bằng nhiều dòng từ chối sẽ không đạt mục tiêu. [Tài liệu RBAC về quyền mặc định](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#default-policy-for-authenticated-users).

Ví dụ cần điều tra:

~~~yaml
data:
  policy.default: role:readonly
  policy.csv: |
    p, new-user, applications, get, team-b/private, deny
~~~

`role:readonly` là built-in role có các quyền đọc rộng. Không nên hiểu tên “readonly” là “chỉ đọc ứng dụng trong project của tôi”. Định nghĩa built-in upstream còn có các quyền đọc tài nguyên quản trị và logs; cần đối chiếu đúng tag phiên bản triển khai để biết tập quyền cụ thể. [Định nghĩa built-in policy của Argo CD](https://github.com/argoproj/argo-cd/blob/master/assets/builtin-policy.csv).

Ở mức triển khai, hàm enforce thử default role trước và trả về thành công ngay khi default role cho phép. Đây là cơ sở để giải thích ví dụ trên. Phân tích này nói về **allow từ default role**; không nên mở rộng thành khẳng định mọi `deny` trong default role đều là một lệnh cấm toàn cục cho mọi đường cấp quyền. [Mã nguồn bộ thực thi RBAC](https://github.com/argoproj/argo-cd/blob/master/util/rbac/rbac.go).

Bài học vận hành là đặt câu hỏi: “Một tài khoản vừa được tạo, chưa có role riêng, đang được làm gì?”. Tài khoản đó là phép thử rõ nhất cho baseline.

### 2.3. Anonymous làm thay đổi tập người hưởng baseline

Nếu `users.anonymous.enabled` được bật trong `argocd-cm`, cần đánh giá riêng quyền của người chưa đăng nhập. Một baseline đọc rộng có thể trở thành phạm vi dữ liệu truy cập được qua anonymous, thay vì chỉ dành cho nhân viên đã xác thực.

Không lấy kết quả của một trình duyệt còn cookie đăng nhập để kết luận anonymous đã bị khóa. Hãy kiểm tra bằng phiên không có credential, đồng thời xác nhận cấu hình máy chủ và phản hồi thực tế. Nếu môi trường không cho phép anonymous thì không bật nó chỉ để thực hiện bài học.

## 3. Xác định đúng người đang gửi yêu cầu

### 3.1. Tách phiên kiểm toán và phiên thử quyền

Một người vận hành thường cần hai vai trò trong quá trình kiểm tra:

- Phiên kiểm toán có quyền đọc cấu hình và quan sát máy chủ.
- Phiên thành viên có đúng danh tính cần đánh giá.

Không dùng kết quả của phiên kiểm toán thay cho thành viên. Không dùng `--core` để thử Argo CD API RBAC, vì chế độ đó làm việc trực tiếp với Kubernetes thay vì đi qua cùng đường phân quyền của API server.

Các ví dụ phía dưới giả định đã có Argo CD context `member-lab` được đăng nhập bằng người dùng cần thử. Chọn một terminal hoặc tệp cấu hình CLI riêng cho phiên đó. Kiểm tra các cờ hay biến môi trường cung cấp token/server để tránh credential ngoài ý muốn ghi đè context.

~~~bash
argocd account get-user-info --argocd-context member-lab -o yaml

argocd version --argocd-context member-lab
~~~

Lệnh đầu lấy thông tin người dùng của phiên hiện tại. Khi ghi bằng chứng, lưu username, issuer và các nhóm cần thiết sau khi che dữ liệu cá nhân phù hợp; không lưu token. [Tham chiếu get-user-info](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_get-user-info/).

Một bản ghi hữu ích có thể ở dạng:

~~~text
Argo CD endpoint: cd.lab.example
Context: member-lab
Authentication: SSO
Username/subject đã kiểm tra: <đã đối chiếu>
Relevant groups: academy:dev
Client/server versions: <đã ghi nhận>
Token value: không thu thập
~~~

Không tự thay subject bằng email chỉ vì email dễ đọc hơn. Việc map danh tính phụ thuộc cấu hình SSO, claim mà máy chủ nhận và policy của hệ thống.

### 3.2. Groups phải đến được Argo CD và được chọn để phân quyền

Một nhóm có mặt trong cổng quản trị IdP chưa chứng minh nó đã có trong phiên Argo CD. Đường kiểm tra gồm: người dùng thuộc nhóm ở IdP, nhóm được đưa vào claim theo cấu hình SSO, máy chủ nhận được claim và `scopes` của RBAC chọn claim phù hợp.

`scopes` trong `argocd-rbac-cm` là cấu hình chọn claim phục vụ RBAC, không tự buộc IdP phát thêm claim. Ví dụ giá trị `'[groups, email]'` cũng khiến email tham gia quá trình đối chiếu subject theo cấu hình đó. Khi mở rộng claim được dùng, cần đánh giá lại nguy cơ một chuỗi trùng tên vô tình nhận quyền.

Nếu vừa thay đổi nhóm ở IdP, phải kiểm tra claim của phiên hiện tại và đăng nhập lại khi cần để lấy phiên mới. Không giả định token cũ tự phản ánh membership mới chỉ vì danh sách trong IdP đã đổi. [Hướng dẫn cấu hình SSO và claim](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/).

### 3.3. Local account và nhóm SSO có thể trùng chuỗi

Ví dụ một local account tên `academy:dev` trùng tên nhóm SSO có thể làm việc đọc policy trở nên khó hiểu. Dòng:

~~~csv
g, academy:dev, role:team-a-reader
~~~

cần được giải thích trong ngữ cảnh danh tính thật đang gọi API. Một phép mô phỏng chuỗi `academy:dev` không đủ chứng minh một JWT cụ thể sẽ đi qua cùng các bước.

Trong thiết kế tên mới, nên tránh trùng lẫn giữa local account, nhóm SSO và tên role. Khi kiểm toán hệ thống đã tồn tại, ghi cả loại danh tính lẫn chuỗi định danh; đừng đổi tên vội trước khi tìm hết nơi đang sử dụng nó.

### 3.4. Đừng suy rộng deny qua mọi nhóm

Trong một phép đánh giá policy, dòng từ chối phù hợp có vai trò quan trọng và không phụ thuộc việc đứng trước hay sau dòng cho phép. Tuy nhiên, người dùng SSO có nhiều group không đơn giản tương đương một subject duy nhất chứa tất cả các dòng policy.

Mã nguồn bộ xử lý claim upstream xét subject và các nhóm, có phần policy runtime của project. Vì thế, khi mục tiêu là chặn một thao tác cho người thuộc nhiều nhóm, cần kiểm tra **đúng phiên đa nhóm** trên phiên bản sử dụng. Không dùng kết quả `No` của một tên nhóm đơn lẻ để kết luận quyền tổng hợp của người dùng đó cũng bị từ chối. [Bộ phân quyền dựa trên claim và AppProject](https://github.com/argoproj/argo-cd/blob/master/server/rbacpolicy/rbacpolicy.go).

Một mẫu kiểm tra đáng giá là:

| Phiên thử | Vai trò trong phép đo |
|---|---|
| Người chưa có nhóm nghiệp vụ | Đo baseline |
| Người chỉ có nhóm A | Đo đường cấp quyền A |
| Người chỉ có nhóm B | Đo đường cấp quyền B |
| Người đồng thời thuộc A và B | Đo sự tương tác của các đường cấp quyền |
| Local account có tên gần giống nhóm | Phát hiện nhầm chuỗi hoặc nhầm phiên |

Nếu cần bảo đảm một nhóm không nhận quyền sync production, thiết kế đường cấp quyền sao cho họ không nhận grant rộng từ nơi khác. Tính đúng không nên dựa duy nhất vào việc thêm một deny ở một nhóm rồi bỏ qua các nhóm còn lại.

## 4. Kiểm kê đầy đủ cấu hình đang hiệu lực

### 4.1. Đọc cấu hình live và so với nguồn quản lý

Với phiên Kubernetes có quyền kiểm toán phù hợp, đọc ConfigMap thực tế:

~~~bash
kubectl --context platform-lab -n argocd get configmap argocd-rbac-cm -o yaml

kubectl --context platform-lab -n argocd get configmap argocd-cm -o yaml

kubectl --context platform-lab -n argocd get appproject team-a -o yaml
~~~

Các lệnh này phục vụ điều tra cấu hình, không phải phép thử quyền của `member-lab`. Kubeconfig `platform-lab` và Argo CD context `member-lab` thuộc hai hệ thống cấu hình khác nhau.

Không cần đưa toàn bộ cấu hình SSO hoặc thông tin người dùng vào ticket công khai. Bản lưu phục vụ kiểm toán phải theo quy định bảo vệ dữ liệu của tổ chức.

So sánh bản live với Git hoặc với công cụ đang quản lý cài đặt. Nếu Argo CD tự quản lý ConfigMap của nó, một bản sửa tay có thể bị reconciliation ghi lại. Nếu có Helm, operator hay công cụ khác cùng quản lý, phải xác định đúng nơi khai báo trước khi đề xuất thay đổi.

### 4.2. Những trường phải kiểm tra

| Vị trí | Câu hỏi kiểm toán |
|---|---|
| `argocd-rbac-cm.data.policy.default` | Tài khoản không có grant riêng hưởng quyền nào? |
| `argocd-rbac-cm.data.policy.csv` | Có grant, deny và role binding nào? |
| `argocd-rbac-cm.data.policy.<tên>.csv` | Có quyền được thêm từ một phần policy khác? |
| `argocd-rbac-cm.data.policy.matchMode` | Mẫu đang được hiểu theo glob hay regex? |
| `argocd-rbac-cm.data.scopes` | Claim nào được dùng ngoài subject? |
| `argocd-cm.data.users.anonymous.enabled` | Người chưa đăng nhập có thuộc phạm vi cần thử không? |
| `AppProject.spec.roles` | Có role và group cấp quyền cho project này không? |
| Cấu hình theo phiên bản | Có cơ chế RBAC đặc biệt nào ảnh hưởng thao tác đang thử? |

ConfigMap YAML là đầu vào thuận tiện khi mô phỏng vì giữ được CSV cùng default role và match mode. Một file CSV thuần không mang theo toàn bộ các trường đó. [Ví dụ cấu trúc argocd-rbac-cm](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-rbac-cm-yaml/).

Các phần policy có tên `policy.<tên>.csv` được ghép với `policy.csv`. Không được xem một phần là “ngoại lệ không hoạt động” chỉ vì nó không có trong file chính. Thứ tự key khi ghép không biến policy thành firewall xử lý dòng đầu khớp; đừng dùng đổi thứ tự dòng như một biện pháp thu hồi quyền.

Khi chụp bằng chứng, lưu tên các key, nội dung policy liên quan, resourceVersion và revision nguồn khai báo. Nếu chỉ ghi “đã kiểm tra RBAC hôm nay”, người khác khó biết bạn đã kiểm tra trước hay sau lần cập nhật nào.

### 4.3. Role trong AppProject cũng là nguồn cấp quyền

Một AppProject có thể định nghĩa role với subject dạng `proj:<project>:<role>` và ánh xạ groups. Chính vì vậy, đọc mỗi `argocd-rbac-cm` chưa đủ giải thích quyền của người dùng trong project.

Ngoài role, AppProject còn có các ràng buộc như nguồn repository và đích triển khai. Đây là một lớp kiểm soát khác với quyền của người gọi API. Một người có quyền sync Application vẫn có thể gặp lỗi do Application không được phép dùng source hoặc destination đó. [Hướng dẫn project và project roles](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Khi có global project hoặc cơ chế cấu hình project khác, kiểm tra tập cấu hình liên quan đến project mục tiêu theo phiên bản cài đặt. Tránh kết luận “không có grant” chỉ từ một đoạn YAML bị cắt ngắn trong giao diện.

## 5. Chuẩn hóa bộ resource, action và object

Một sai lầm phổ biến là thử đúng action nhưng sai object rồi gọi kết quả đó là quyền của ứng dụng.

Với Application thông thường trong namespace điều khiển của Argo CD, object thường có dạng `<project>/<application>`. Ví dụ app `dev-demo` thuộc project `team-a` tương ứng `team-a/dev-demo`.

Khi sử dụng Applications in any namespace, định dạng có thêm namespace của **Application CR**, chẳng hạn `team-a/team-a-cd/dev-demo`. Namespace này không phải namespace mà workload được triển khai tới. Cần đối chiếu cách biểu diễn và tương thích của phiên bản đang chạy. [Tài liệu Application RBAC khi dùng nhiều namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/#application-rbac).

Một số tuple cần tách khi xây dựng ma trận:

| Ý định | Resource | Action | Object ví dụ |
|---|---|---|---|
| Xem Application | `applications` | `get` | `team-a/dev-demo` |
| Gửi yêu cầu sync | `applications` | `sync` | `team-a/dev-demo` |
| Sửa cấu hình Application | `applications` | `update` | `team-a/dev-demo` |
| Xóa Application | `applications` | `delete` | `team-a/dev-demo` |
| Đọc logs qua Argo CD | `logs` | `get` | `team-a/dev-demo` |
| Mở exec qua Argo CD | `exec` | `create` | `team-a/dev-demo` |
| Xem project | `projects` | `get` | `team-a` |

Không lấy quyền `get applications` làm bằng chứng rằng logs hoặc exec đã được phép. Ngược lại, nếu baseline built-in đang cấp thêm quyền khác, việc không thấy dòng logs trong policy riêng cũng chưa chứng minh logs bị chặn.

Với repository và cluster, object có quy tắc riêng và có thể mang project scope. Đối với cluster, cần dùng server URL theo định dạng RBAC phù hợp, không tự thay bằng tên hiển thị của cluster. Khi chưa chắc định dạng, đối chiếu tài liệu đúng phiên bản và log từ chối đã được làm sạch thay vì thử wildcard toàn cục.

Hai lưu ý khi viết mẫu:

- Ở chế độ glob, ký tự `/` không tạo ranh giới thư mục như nhiều người thường hình dung. Hãy thử cả tên nằm ngoài ý định, đặc biệt khi dùng `*`.
- Các action liên quan managed resource, resource action hay rollback có hành vi phụ thuộc phiên bản và cấu hình. Một action bị CLI từ chối là không hợp lệ không tương đương với một quyết định RBAC `no`.

Để kiểm tra một ứng dụng cụ thể, dùng object cụ thể. Câu hỏi với object `*` là một phép khớp mẫu; nó không tự duyệt mọi Application hiện có rồi chứng minh người dùng được phép trên từng ứng dụng.

## 6. Ba mức kiểm tra bổ sung cho nhau

### 6.1. Kiểm tra cú pháp: validate

~~~bash
argocd admin settings rbac validate --policy-file candidate-rbac.yaml
~~~

Lệnh này kiểm tra policy đầu vào theo công cụ của CLI. Cấu hình hợp lệ về cú pháp vẫn có thể cấp quyền rộng hơn mong muốn, chọn nhầm subject hoặc thiếu policy project. Vì vậy, `validate` là điều kiện đầu tiên, không phải kết quả kiểm toán cuối cùng. [Tham chiếu rbac validate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_validate/).

### 6.2. Mô phỏng một subject: admin settings rbac can

Cú pháp đặt subject trước action:

~~~bash
argocd admin settings rbac can lab.member get applications 'team-a/dev-demo' --policy-file candidate-rbac.yaml
~~~

Đầu vào có thể là file CSV hoặc ConfigMap YAML. Khi cần default role và match mode, ưu tiên giữ cả ConfigMap thay vì chỉ copy `policy.csv`. Công cụ cũng hỗ trợ đọc ConfigMap từ Kubernetes namespace:

~~~bash
argocd admin settings rbac can lab.member get applications 'team-a/dev-demo' --namespace argocd --context platform-lab
~~~

Ở lệnh thứ hai, `--context` là **Kubernetes context** dùng để đọc cấu hình; nó không đăng nhập thành `lab.member` trên Argo CD. Chọn đúng một nguồn đầu vào theo CLI đang sử dụng: file hoặc namespace. [Tham chiếu rbac can](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_can/).

Lệnh mô phỏng không tạo JWT của subject, không đi qua luồng đăng nhập SSO và không tự tái tạo toàn bộ role runtime của AppProject. Đặc biệt, `--as` hay `--as-group` thuộc lớp Kubernetes không phải cách giả lập các claim SSO cho Argo CD API.

Khi tự động hóa, phân biệt `Yes`, `No` và lỗi công cụ. Trong triển khai CLI upstream được tham chiếu, mô phỏng cho phép trả exit code 0, từ chối trả 1; lỗi đầu vào cũng có thể kết thúc lỗi. Cần kiểm tra cả output và stderr, không coi mọi mã khác 0 là “policy đã chặn đúng”. [Mã nguồn công cụ mô phỏng RBAC](https://github.com/argoproj/argo-cd/blob/master/cmd/argocd/commands/admin/settings_rbac.go).

### 6.3. Kiểm tra phiên thật: account can-i

Cú pháp này không có tham số subject ở đầu:

~~~bash
argocd account can-i get applications 'team-a/dev-demo' --argocd-context member-lab

argocd account can-i sync applications 'team-a/dev-demo' --argocd-context member-lab

argocd account can-i get applications 'team-b/private' --argocd-context member-lab
~~~

Nó hỏi API server bằng credential của phiên hiện tại. Đây là bước cần thiết để kiểm tra claim, policy máy chủ và đường xử lý phân quyền thật. [Tham chiếu account can-i](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/).

Vẫn cần hiểu giới hạn: câu trả lời áp dụng cho tuple được hỏi, không chạy trọn thao tác sync, không chứng minh repository truy cập được và không bảo đảm admission của Kubernetes chấp nhận tài nguyên.

CLI `account can-i` in giá trị trả về từ API; một câu trả lời `no` hợp lệ không nhất thiết làm tiến trình CLI thất bại. Khi viết script, đọc nội dung trả về và xử lý lỗi API riêng, thay vì chỉ kiểm tra exit code như với lệnh mô phỏng. [Mã nguồn lệnh account can-i](https://github.com/argoproj/argo-cd/blob/master/cmd/argocd/commands/account.go), [xử lý CanI phía máy chủ](https://github.com/argoproj/argo-cd/blob/master/server/account/account.go).

## 7. Lab cục bộ: chứng minh ảnh hưởng của default role

### 7.1. Phạm vi và chuẩn bị

Phần này chỉ tạo file policy để mô phỏng. Không áp dụng hai ConfigMap ví dụ vào Argo CD đang phục vụ người dùng. Cần CLI phù hợp với môi trường; một số phiên bản CLI vẫn cần kubeconfig hợp lệ để khởi tạo lệnh dù policy được đọc từ file.

Dùng Bash cho các câu lệnh. Tạo file YAML bằng trình soạn thảo, kiểm tra `--help` của CLI khi dùng phiên bản khác. Không thêm `--default-role` tùy ý trong quá trình đo vì cờ đó có thể khiến kết quả khác cấu hình trong file.

Ta muốn `lab.member` xem ứng dụng nhóm A, sync ứng dụng dev, không sync production và không xem ứng dụng nhóm B. `new-user` đại diện người đăng nhập chưa có grant riêng.

### 7.2. Mẫu A: baseline đọc quá rộng

Lưu nội dung sau vào `baseline-wide.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-rbac-cm
  namespace: argocd
data:
  policy.default: role:readonly
  policy.matchMode: glob
  policy.csv: |
    p, role:team-a-reader, applications, get, team-a/*, allow
    g, lab.member, role:team-a-reader
    p, new-user, applications, get, team-b/private, deny
~~~

Chạy:

~~~bash
argocd admin settings rbac validate --policy-file baseline-wide.yaml

argocd admin settings rbac can new-user get applications 'team-b/private' --policy-file baseline-wide.yaml

argocd admin settings rbac can lab.member get applications 'team-b/private' --policy-file baseline-wide.yaml
~~~

Kỳ vọng của hai câu hỏi quyền là `Yes` vì built-in default role đã cấp quyền đọc ứng dụng. Dòng deny riêng của `new-user` không đạt mục tiêu chặn ứng dụng này. Nếu kết quả khác kỳ vọng, ghi phiên bản CLI, file thực tế và tham số rồi điều tra; không sửa đáp án bằng cách thay môi trường giữa chừng.

Một biến thể để hiểu rõ hơn: đổi tên tài khoản được hỏi thành một chuỗi chưa có trong CSV. Nếu vẫn được đọc, đó là dấu hiệu quyền đến từ baseline, không phải tài khoản đã được đăng ký trong các dòng grouping policy.

### 7.3. Mẫu B: baseline tối thiểu và quyền nghiệp vụ rõ ràng

Lưu thành `candidate-rbac.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-rbac-cm
  namespace: argocd
data:
  policy.default: role:authenticated
  policy.matchMode: glob
  scopes: '[groups]'
  policy.csv: |
    p, role:team-a-reader, applications, get, team-a/*, allow

    p, role:team-a-deployer, applications, sync, team-a/*, allow
    p, role:team-a-deployer, applications, sync, team-a/prod-*, deny

    g, role:team-a-deployer, role:team-a-reader
    g, lab.member, role:team-a-deployer
    g, academy:dev, role:team-a-reader

    p, new-user, applications, get, team-b/private, deny
~~~

Baseline `role:authenticated` trong ví dụ cố ý chưa có dòng `p` cấp quyền. Đây là lựa chọn phục vụ phép đo, không phải đề nghị thay baseline cho mọi tổ chức. Nhóm sử dụng có thể cần một baseline khác; tập quyền đó phải được mô tả và thử riêng.

Dòng deny của `new-user` được giữ lại để so sánh với mẫu A. Trong mẫu B, nếu không có nguồn grant khác thì tài khoản đó đã không được phép xem ứng dụng nhóm B ngay cả khi bỏ dòng deny này.

Chạy validate trước:

~~~bash
argocd admin settings rbac validate --policy-file candidate-rbac.yaml
~~~

Sau đó dùng cùng một file cho toàn bộ phép mô phỏng:

~~~bash
argocd admin settings rbac can new-user get applications 'team-b/private' --policy-file candidate-rbac.yaml

argocd admin settings rbac can lab.member get applications 'team-a/dev-demo' --policy-file candidate-rbac.yaml

argocd admin settings rbac can lab.member get applications 'team-a/prod-demo' --policy-file candidate-rbac.yaml

argocd admin settings rbac can lab.member sync applications 'team-a/dev-demo' --policy-file candidate-rbac.yaml

argocd admin settings rbac can lab.member sync applications 'team-a/prod-demo' --policy-file candidate-rbac.yaml

argocd admin settings rbac can lab.member get applications 'team-b/private' --policy-file candidate-rbac.yaml

argocd admin settings rbac can lab.member update applications 'team-a/dev-demo' --policy-file candidate-rbac.yaml

argocd admin settings rbac can lab.member delete applications 'team-a/dev-demo' --policy-file candidate-rbac.yaml
~~~

Ma trận kỳ vọng:

| Subject | Action | Object | Kỳ vọng | Ý nghĩa |
|---|---|---|---|---|
| `new-user` | get | `team-b/private` | No | Baseline không cấp đọc toàn cục |
| `lab.member` | get | `team-a/dev-demo` | Yes | Nhận quyền reader qua role deployer |
| `lab.member` | get | `team-a/prod-demo` | Yes | Được quan sát production |
| `lab.member` | sync | `team-a/dev-demo` | Yes | Được gửi sync trong phạm vi dev của ví dụ |
| `lab.member` | sync | `team-a/prod-demo` | No | Deny khớp production trong cùng đường role |
| `lab.member` | get | `team-b/private` | No | Không có grant đọc ngoài nhóm A |
| `lab.member` | update | `team-a/dev-demo` | No | Sync không tự cấp sửa Application |
| `lab.member` | delete | `team-a/dev-demo` | No | Sync không tự cấp xóa Application |

Bổ sung hai phép đo để tránh suy luận từ tên role:

~~~bash
argocd admin settings rbac can lab.member get logs 'team-a/dev-demo' --policy-file candidate-rbac.yaml

argocd admin settings rbac can lab.member create exec 'team-a/dev-demo' --policy-file candidate-rbac.yaml
~~~

Trong mẫu này, kỳ vọng đều `No`. Nếu cần logs trong sản phẩm thực tế, thêm grant có chủ đích rồi cập nhật cả ca cho phép và ca bị chặn.

### 7.4. Bài tập phát hiện quyền từ phần policy khác

Tạo một bản sao phục vụ mô phỏng, thêm một key bên cạnh `policy.csv`:

~~~yaml
  policy.90-legacy.csv: |
    p, role:legacy-viewer, applications, get, team-b/*, allow
    g, lab.member, role:legacy-viewer
~~~

Giữ đúng indentation bên trong `data`. Chạy validate và thử lại câu hỏi `lab.member get applications team-b/private` trên bản sao.

Kỳ vọng chuyển thành `Yes` vì một nguồn grant khác đã được ghép vào. Đừng thêm phần policy này vào file candidate ban đầu rồi quên xóa: mục tiêu bài tập là thấy rằng việc chỉ đọc `policy.csv` có thể bỏ sót quyền.

Thử tiếp bằng subject `academy:dev` sẽ giúp phân biệt câu hỏi “chuỗi nhóm này khớp role nào trong file?” với câu hỏi “JWT của người dùng SSO thực tế có nhóm đó và được máy chủ xét như thế nào?”. Kết luận thứ hai phải chuyển sang bước thử bằng phiên thật.

## 8. Kiểm chứng với người đăng nhập trên môi trường lab

### 8.1. Điều kiện trước khi thử live

Dùng một Argo CD lab riêng hoặc phạm vi thử đã được nhóm nền tảng chuẩn bị. Phải có cách phục hồi cấu hình và một phiên quản trị độc lập còn hoạt động. Việc giảm quyền mặc định có thể ảnh hưởng mọi tài khoản; không áp dụng cả file lab lên production chỉ để làm một phép đo.

Môi trường lab nên có sẵn ba Application không chứa dữ liệu thật:

~~~text
team-a/dev-demo
team-a/prod-demo
team-b/private
~~~

Để thử cả grant từ project, cần ghi rõ AppProject nào có role nào. Để đo baseline, cần thêm một tài khoản hoặc người dùng SSO chưa có nhóm nghiệp vụ. Nếu người thử có nhiều nhóm quyền cao sẵn, kết quả không đại diện cho baseline.

Cài đặt policy thông qua đúng nguồn cấu hình của lab, giữ nguyên những phần cần thiết khác của hệ thống. Không dùng `kubectl apply` một ConfigMap ví dụ tối giản để thay thế toàn bộ cấu hình đang được một công cụ khác quản lý.

### 8.2. Trình tự đo

1. Ghi lại revision nguồn và bản live trước thay đổi; đo quyền hiện tại.
2. Triển khai cấu hình candidate trong lab qua cơ chế quản lý đã chọn.
3. Đọc lại cấu hình live; xác nhận máy chủ đã nhận cấu hình và không có lỗi nạp policy.
4. Lấy thông tin phiên `member-lab`, đối chiếu subject/groups.
5. Chạy lại cùng bộ `account can-i` bằng chính phiên đó.
6. Dùng các thao tác API đọc không gây thay đổi để đối chiếu đường endpoint.
7. Chỉ khi mục tiêu lab bao gồm thực thi sync mới dùng ứng dụng dùng một lần để thử thao tác ghi.
8. Ghi kết quả, khôi phục cấu hình lab khi kết thúc và xác nhận trạng thái sau khôi phục.

Khi đổi policy mà giữ nguyên claim, không mặc định phải restart toàn bộ Argo CD. Cần quan sát khả năng nạp cấu hình của bản cài đặt và thời điểm từng API server nhận thay đổi. Khi đổi group claim, một phiên đăng nhập mới lại là vấn đề khác; không dùng một biện pháp cho cả hai tình huống.

Các câu hỏi mẫu:

~~~bash
argocd account get-user-info --argocd-context member-lab -o yaml

argocd account can-i get applications 'team-a/dev-demo' --argocd-context member-lab

argocd account can-i sync applications 'team-a/dev-demo' --argocd-context member-lab

argocd account can-i sync applications 'team-a/prod-demo' --argocd-context member-lab

argocd account can-i get applications 'team-b/private' --argocd-context member-lab

argocd account can-i update applications 'team-a/dev-demo' --argocd-context member-lab

argocd account can-i delete applications 'team-a/dev-demo' --argocd-context member-lab
~~~

Với tài khoản đo baseline, dùng context riêng và lặp lại các câu hỏi đọc, sync, update, delete. Không giả lập baseline bằng cách lấy tài khoản quản trị rồi xóa tạm một nhóm trong sổ ghi chép.

### 8.3. Đối chiếu một endpoint đọc thật

Với app nằm trong namespace điều khiển của Argo CD:

~~~bash
argocd app get dev-demo --argocd-context member-lab

argocd app get private --argocd-context member-lab
~~~

Mục tiêu là kiểm tra rằng API đọc thực sự cho phép ứng dụng dự kiến và từ chối ứng dụng ngoài phạm vi. App phải tồn tại và được người kiểm toán xác nhận trước. Nếu tên trùng giữa nhiều namespace, chọn cách chỉ định namespace Application theo CLI của phiên bản đang dùng.

Một `not found` không tự chứng minh policy đã chặn đúng; có thể bạn đang hỏi sai endpoint hoặc sai tên. Một lỗi TLS, timeout hay token hết hạn cũng không phải bằng chứng deny.

Không dùng `app sync --prune`, `app delete` hoặc hành động gây thay đổi dữ liệu chỉ để chứng minh quyền bị chặn. Đối với các action ghi, `can-i` là phép đo không gây thay đổi; khi cần chứng minh trọn endpoint, chuẩn bị ứng dụng dùng một lần và kiểm tra kết quả thực tế trong lab.

Ngay cả một sync được cho phép cũng có thể chạy hook hay prune theo cấu hình operation. Việc không có `applications delete` không đồng nghĩa mọi tác động xóa workload đã bị loại bỏ. Ma trận phân quyền phải đi kèm hiểu biết về hành vi thao tác được cấp.

## 9. Đọc đúng kết quả và phân loại lỗi

### 9.1. Không đồng nhất “không chạy được” với “không có quyền”

| Hiện tượng | Điều cần kiểm tra tiếp |
|---|---|
| Không kết nối được server | Endpoint, DNS, TLS, proxy, mạng |
| API báo chưa xác thực | Credential, thời hạn phiên, issuer, trạng thái account |
| `can-i` trả `no` cho đúng tuple | Default role, grant/deny, subject/groups, role project |
| `can-i` trả `yes` nhưng endpoint từ chối | Endpoint cần nhiều quyền, chuẩn hóa object, cấu hình phiên bản, dữ liệu đầu vào |
| Endpoint nhận sync nhưng sync lỗi | Điều kiện AppProject, repo access, render, cluster credential, admission |
| Chỉ UI không hiện nút | Cache giao diện, phiên, cách UI suy luận quyền; vẫn cần đối chiếu API |
| Mô phỏng `Yes` nhưng phiên thật `no` | Claim, grouping policy, AppProject runtime, config live hoặc phiên khác |
| Mô phỏng `No` nhưng phiên thật `yes` | Nguồn grant bị bỏ sót, default khác, phiên quyền cao, project role |

Một kết luận có chất lượng phải nêu đúng lớp lỗi. Ví dụ: “API nhận yêu cầu sync; controller bị Kubernetes từ chối tạo Deployment” mô tả một vấn đề khác với “người dùng bị Argo CD từ chối gửi sync”.

### 9.2. Cây điều tra khi quyền rộng hơn dự kiến

Bắt đầu từ việc xác nhận kết quả có tái hiện được bằng một yêu cầu mới hay không, rồi lần lượt:

1. Dùng `get-user-info` để chắc chắn đúng người, đúng endpoint.
2. Thử tài khoản chưa có role riêng để đo baseline.
3. Kiểm tra `policy.default` và định nghĩa role mà nó trỏ tới.
4. Đọc toàn bộ key policy, không chỉ `policy.csv`.
5. Theo chuỗi grouping policy và role kế thừa của subject.
6. Đối chiếu tất cả group claim và `scopes` đang dùng.
7. Đọc role của AppProject liên quan.
8. Chuẩn hóa resource/action/object và kiểm tra match mode.
9. Đối chiếu nguồn Git với bản live và tình trạng nạp policy.
10. Nếu vẫn khác kỳ vọng, giữ một ca tái hiện tối thiểu kèm phiên bản để điều tra hành vi.

Không xóa bừa các role trong khi đang điều tra. Việc đó có thể làm mất dấu đường cấp quyền hoặc gián đoạn người dùng khác.

### 9.3. Khi deny trong production không có tác dụng

Có ba câu hỏi khác nhau:

- Deny có khớp đúng tuple đang hỏi không?
- Có default-role allow khiến yêu cầu được cấp trước không?
- Người dùng có một đường cấp quyền khác qua subject, group hoặc project không?

Chỉ câu hỏi đầu tiên mới có thể được giải quyết bằng việc chỉnh mẫu trong chính dòng deny. Nếu nguyên nhân là baseline, cần sửa baseline. Nếu nguyên nhân là một nhóm khác đang cấp rộng, cần điều chỉnh đường cấp quyền đó và thử lại bằng người có cùng tập nhóm.

Đừng coi việc di chuyển dòng deny xuống cuối file là biện pháp khắc phục. Trước khi thay đổi, mô tả kết quả mong muốn bằng ma trận cụ thể để có thể kiểm tra sau thay đổi.

## 10. Mẫu bằng chứng cho một lần kiểm tra

Một báo cáo ngắn nhưng có thể tái hiện nên chứa:

~~~text
Mục tiêu:
  Thành viên nhóm A xem được ứng dụng nhóm A.
  Chỉ sync được ứng dụng dev theo policy lab.
  Người chưa có nhóm nghiệp vụ không xem được ứng dụng nhóm B.

Môi trường:
  Endpoint Argo CD:
  Namespace cài Argo CD:
  Client version / server version:
  Revision nguồn cấu hình:
  ResourceVersion ConfigMap được đối chiếu:
  AppProject liên quan:

Danh tính:
  Loại xác thực:
  Subject/username đã đối chiếu:
  Groups liên quan:
  Thời điểm lấy thông tin phiên:
  Không lưu token hoặc mật khẩu.

Phép đo:
  Resource / action / object:
  Nguồn policy mô phỏng:
  Kết quả validate:
  Kỳ vọng:
  Kết quả mô phỏng:
  Kết quả account can-i:
  Kết quả endpoint nếu đã thử:
  Lỗi mạng/xác thực/cấu hình nếu có:

Kết luận:
  Đường cấp quyền giải thích được kết quả:
  Phạm vi chưa kiểm chứng:
  Cấu hình lab sau khi kết thúc:
~~~

Lưu cả ca thành công lẫn ca bị từ chối. Một bộ kiểm tra chỉ gồm thao tác được phép có thể bỏ sót wildcard cấp quyền cho project khác.

Không cần kiểm tra mọi app bằng tay nếu policy có cấu trúc rõ, nhưng phải có mẫu đại diện cho các ranh giới: project khác, production, tên gần giống, namespace Application khác và người có nhiều nhóm. Khi đổi cấu trúc policy, cập nhật các ca ranh giới tương ứng.

Quyền là kết quả tại một thời điểm. Việc cấp thêm nhóm, thêm một phần policy, đổi project hoặc nâng cấp phiên bản có thể làm kết luận cũ hết hiệu lực. Bằng chứng cần gắn với revision và phiên bản để biết khi nào phải đo lại.

## 11. Câu hỏi tự kiểm tra

1. Một user không có dòng `g` riêng vẫn xem được mọi ứng dụng. Bạn kiểm tra trường nào trước? Vì sao?
2. Vì sao thêm `deny` cho user có thể không thu hồi quyền từ `policy.default`?
3. `role:readonly` có đồng nghĩa “chỉ xem ứng dụng trong project của mình” không? Bằng chứng nào cần xem?
4. File CSV trong Git cho kết quả `No` nhưng API trả `yes`. Bạn cần bổ sung những đầu vào nào trước khi kết luận máy chủ sai?
5. Vì sao `--context platform-lab` của công cụ mô phỏng khác `--argocd-context member-lab`?
6. Một script chỉ kiểm tra exit code của `account can-i` có thể ghi sai kết quả deny như thế nào?
7. Người thuộc hai nhóm có thể cần phép thử khác người chỉ thuộc một nhóm ra sao?
8. Vì sao dùng `team-a/*` chưa đủ chứng minh người dùng chỉ có quyền trên một app cụ thể?
9. Khi `can-i sync` trả `yes` nhưng Deployment không tạo được, cần phân biệt những lớp lỗi nào?
10. Nếu policy được GitOps quản lý, sửa ConfigMap live để “test nhanh” có thể làm kết quả khó tái hiện như thế nào?

Bài thực hành đạt mục tiêu khi người học chỉ ra được nguồn của từng quyền quan sát được, chứng minh cả giới hạn ngoài phạm vi và giải thích rõ phần nào mới là mô phỏng, phần nào đã được kiểm tra bằng phiên thực tế.

## Tài liệu đối chiếu theo phiên bản

Các đường dẫn `stable` phản ánh tài liệu ổn định tại thời điểm đọc, còn `master` là mã nguồn đang phát triển. Khi điều tra hệ thống thực tế, chọn tag hoặc commit đúng với bản server/CLI đang dùng, nhất là khi thấy khác biệt trong xử lý claim, namespace hay action mới.

- [Cấu hình RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/)
- [Mẫu ConfigMap RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-rbac-cm-yaml/)
- [CLI validate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_validate/) và [CLI mô phỏng quyền](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_can/)
- [Thông tin phiên hiện tại](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_get-user-info/) và [quyền của phiên hiện tại](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/)
- [Project roles](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/) và [Application trong nhiều namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/)
