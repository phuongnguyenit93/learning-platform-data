# Thiết lập SSH known hosts và CA tin cậy cho Git

Argo CD cần xác minh đúng Git server trước khi dùng nguồn đó để tạo manifest ứng dụng. Với SSH, danh sách known hosts chứa public host key được tin cậy. Với HTTPS, việc xác minh dựa vào chứng chỉ server và chuỗi CA tin cậy. Hai cơ chế này trả lời câu hỏi “đang kết nối đúng server hay không”; token hoặc SSH private key trả lời câu hỏi khác: “client có được phép đọc repository hay không”.

Bài này hướng dẫn nhận diện dữ liệu trust, kiểm tra fingerprint/chứng chỉ, cấu hình ở phía Argo CD và kiểm chứng lại kết nối Git. Bạn cũng sẽ thực hành cách quản lý cập nhật mà không làm mất các entry của repository khác.

## 1. Xác định đúng chặng kết nối cần sửa

Một luồng phân phối có nhiều chặng TLS/SSH độc lập:

| Chặng | Dữ liệu tin cậy liên quan |
| --- | --- |
| CLI/trình duyệt của bạn tới Argo CD API | Chứng chỉ Argo CD server và trust của client |
| Argo CD tới Git qua HTTPS | CA/chứng chỉ Git server mà Argo CD dùng để xác minh |
| Argo CD tới Git qua SSH | SSH public host key trong known hosts của Argo CD |
| Argo CD tới Kubernetes API đích | CA và cấu hình kết nối cluster đã đăng ký |

Cài CA trên laptop chưa tự cài CA vào Argo CD. Thêm CA Git không đổi chứng chỉ UI Argo CD. Chạy `argocd ... --insecure` trên CLI cũng không phải cách cấu hình trust Git phía repo-server.

Hãy đọc URL và message lỗi trước. `x509: certificate signed by unknown authority` trên chặng Git HTTPS cần điều tra trust của Git server; `Host key verification failed` trên chặng SSH cần điều tra known hosts. Timeout hoặc DNS error thường cần xử lý mạng trước, chưa phải bằng chứng thiếu CA/key.

Repository công khai cũng cần xác minh server. “Không cần đăng nhập Git” không đồng nghĩa “không cần xác minh danh tính server”.

## 2. Phân biệt trust với credentials

| Dữ liệu | Có công khai được không? | Vai trò |
| --- | --- | --- |
| SSH public host key | Là public key, cần bảo đảm tính đúng đắn | Xác minh danh tính Git SSH server |
| SSH public key của deploy key | Là public key | Được cấp tại provider để nhận diện client |
| SSH private key của deploy key | Phải giữ bí mật | Client chứng minh danh tính để đọc Git |
| CA certificate hoặc chứng chỉ server tự ký | Chứng chỉ công khai, cần nguồn tin cậy | Xác minh chứng chỉ Git HTTPS server |
| CA private key hoặc server private key | Phải giữ bí mật; không cần cho việc trust này | Dùng ký/chứng minh danh tính phía sở hữu key |
| Access token | Phải giữ bí mật | Xác thực/quyền đọc repository |

Không đưa private key của server/CA vào ConfigMap trust. Không thêm public key của deploy key vào known hosts rồi mong nó xác minh server. Nếu trust đã đúng nhưng vẫn gặp `Permission denied (publickey)` hoặc HTTP 401/403, chuyển sang kiểm tra credentials và quyền Git.

Các bước dưới đây giả định bạn có quyền quản lý certificates/known hosts ở instance Argo CD lab và đã biết nguồn quản lý các ConfigMap đó. Nếu chúng do Git hoặc Helm quản lý, cập nhật tại nguồn khai báo để cấu hình không bị ghi đè.

## 3. Chuẩn bị và xác minh SSH host key

### 3.1. Lấy dữ liệu từ nguồn đáng tin cậy

Với Git provider công khai, xem danh sách host keys/fingerprint do provider công bố qua kênh tin cậy. Với Git nội bộ, nhận fingerprint/key từ đội quản trị theo kênh đã xác minh. Đừng dùng kết quả nhận được từ chính kết nối đang bị nghi ngờ làm nguồn xác nhận duy nhất.

Nếu cần thu thập key để đối chiếu, có thể dùng OpenSSH. Ví dụ Git SSH ở cổng `22`:

```bash
ssh-keyscan -T 5 -t ed25519 git.example.com > git-hostkeys.candidate
```

Hoặc với cổng `2222`:

```bash
ssh-keyscan -T 5 -p 2222 -t ed25519 git.example.com > git-hostkeys.candidate
```

`git.example.com` là host minh họa cần thay. Chọn loại key được server và chính sách môi trường hỗ trợ; ví dụ `ed25519` không có nghĩa mọi Git server đều cung cấp loại đó. Chỉ chạy biến thể phù hợp và kiểm tra file có dữ liệu như mong đợi.

`ssh-keyscan` thu thập public keys mà host trả về, **không tự xác minh chúng là đúng**. Vì vậy file được đặt tên `candidate` và chưa được import thẳng vào Argo CD. OpenSSH nêu rõ cần kiểm chứng kết quả qua kênh khác khi không thể tin hoàn toàn đường mạng. [ssh-keyscan manual](https://man.openbsd.org/ssh-keyscan)

### 3.2. Tính fingerprint và đối chiếu

```bash
ssh-keygen -lf git-hostkeys.candidate -E sha256
```

Đối chiếu fingerprint SHA256, loại key và host với nguồn đã nhận. Nếu có nhiều dòng, kiểm tra từng key dự định tin cậy. Đọc được fingerprint chỉ xác nhận bạn đang nhìn một key cụ thể; bước so sánh với nguồn đúng mới là cơ sở để chấp nhận nó. [ssh-keygen manual](https://man.openbsd.org/ssh-keygen)

Sau khi xác minh, lưu các entry đã được chấp nhận thành file `git-known-hosts.verified`. Không để lẫn key thu thập chưa kiểm tra vào file dùng để import.

### 3.3. Kiểm tra hostname và port trong known_hosts

Định dạng cơ bản của một entry là:

```text
hostname key-type base64-public-host-key
```

Với cổng không mặc định, phần host thường có dạng:

```text
[hostname]:2222 key-type base64-public-host-key
```

Hai dòng trên chỉ giải thích cấu trúc, không phải dữ liệu key để import. Host cần khớp với host/cổng trong URL SSH thực tế. Một entry cho `git.example.com` ở cổng mặc định không nên bị xem là bằng chứng rằng `[git.example.com]:2222` cũng đã có key phù hợp.

Khi import qua CLI/UI Argo CD, dùng entries có hostname không băm theo cơ chế được hỗ trợ. File `known_hosts` cá nhân có các entry băm không phải đầu vào nên sao chép nguyên sang công cụ quản lý certificate của Argo CD. [Unknown SSH Hosts](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/#unknown-ssh-hosts)

## 4. Nhập và kiểm tra SSH known hosts trong Argo CD

### 4.1. Xem dữ liệu hiện có trước

```bash
argocd cert list --cert-type ssh
```

Ghi lại host, key type và fingerprint liên quan. Tài khoản CLI phải đang ở đúng instance Argo CD. Nếu entry đã đúng và kết nối vẫn lỗi, đừng thêm một key khác chỉ để thử.

Có thể lọc theo hostname pattern và xem dữ liệu ở định dạng phù hợp với phiên bản CLI. Danh sách certificate là cách kiểm tra cấu hình đang được quản lý, không thay cho một lần truy cập repository thực tế. [argocd cert list](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cert_list/)

### 4.2. Import file đã xác minh

```bash
argocd cert add-ssh --batch --from ./git-known-hosts.verified
argocd cert list --cert-type ssh
```

`--batch` là cờ của lệnh import; `--from` đọc file known_hosts. Nếu có xung đột với key hiện tại, dừng việc thêm và xác minh lý do thay đổi thay vì bật ghi đè ngay. `--upsert` cho phép thay dữ liệu đã tồn tại khi khác đầu vào; hãy hiểu chính xác entry cần thay trước khi dùng. [argocd cert add-ssh](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cert_add-ssh/)

Nếu dùng UI, vào Settings → Certificates, chọn thêm SSH known hosts rồi dán **dữ liệu known_hosts đã xác minh**. Giữ mỗi key trên một dòng đúng định dạng. Không dán một fingerprint `SHA256:...` thay cho public key đầy đủ, cũng không dán private key.

### 4.3. Dùng URL SSH khớp với cấu hình trust

Ví dụ hai dạng URL:

```text
git@git.example.com:platform/gitops-demo.git
ssh://git@git.example.com:2222/platform/gitops-demo.git
```

Dùng `ssh://` để chỉ rõ cổng tùy chỉnh. Đăng ký repository bằng URL đúng và private key client đã được cấp quyền đọc là bước riêng; known hosts vừa nhập chỉ giải quyết xác minh server.

Nếu thêm trust cho host A nhưng repository thực sự trỏ host B, việc import thành công không giúp kết nối B. Kiểm tra cả URL clone, alias, cổng và endpoint sau proxy/load balancer khi điều tra.

## 5. Chuẩn bị CA tin cậy cho Git HTTPS

### 5.1. Xác định có thực sự cần thêm CA không

Git HTTPS dùng chứng chỉ từ CA công khai được hệ thống tin cậy thường không cần cấu hình riêng. Với CA nội bộ hoặc chứng chỉ tự ký, Argo CD cần dữ liệu tin cậy tương ứng. Trust bổ sung được cấu hình theo Git server hostname, có thể phục vụ nhiều repository trên cùng host.

Lấy CA/chứng chỉ tự ký từ nguồn đã xác minh. Thêm CA không sửa được hostname không khớp, chứng chỉ hết hạn hay chuỗi chứng chỉ server trình bày sai. Các trường hợp đó cần điều tra và sửa chứng chỉ/cấu hình endpoint. [Self-signed and Untrusted TLS Certificates](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/#self-signed-untrusted-tls-certificates)

### 5.2. Kiểm tra chứng chỉ PEM nhận được

Với một chứng chỉ CA trong file:

```bash
openssl x509 -in git-ca.pem -noout -subject -issuer -dates -fingerprint -sha256
```

Xem subject, issuer, thời gian hiệu lực và fingerprint SHA256; đối chiếu với thông tin được đội quản trị cung cấp. Nếu file là bundle nhiều chứng chỉ, kiểm tra từng chứng chỉ cần thiết bằng công cụ/quy trình tương ứng, không chỉ đọc chứng chỉ đầu tiên rồi coi toàn bộ bundle đã được xác minh. [openssl x509](https://docs.openssl.org/3.6/man1/openssl-x509/)

File cần chứa khối certificate PEM hoàn chỉnh với header/footer và nội dung không bị cắt. Không dùng PKCS#12/PFX trực tiếp cho trường PEM, không đổi đuôi file để giả chuyển định dạng và không kèm private key vào bundle trust.

### 5.3. Kiểm tra endpoint có SNI và hostname nếu cần

Trong môi trường có OpenSSL, một phép kiểm tra hỗ trợ điều tra là:

```bash
openssl s_client -connect git.example.com:443 -servername git.example.com -CAfile git-ca-bundle.pem -verify_hostname git.example.com -verify_return_error
```

`-servername` gửi SNI; `-verify_hostname` kiểm tra tên host; `-verify_return_error` yêu cầu xử lý lỗi xác minh như lỗi thay vì tiếp tục chỉ để chẩn đoán. Xem kết quả xác minh và kết thúc phiên khi đã có thông tin cần thiết. [openssl s_client](https://docs.openssl.org/3.6/man1/openssl-s_client/)

Phép thử này chạy ở nơi bạn thực hiện lệnh. Thành công trên laptop chưa chứng minh repo-server nhận cùng chứng chỉ hoặc đã nạp bundle; proxy, DNS và đường mạng có thể khác. Kết quả cuối cần được kiểm chứng qua Argo CD.

## 6. Cài CA cho hostname Git trong Argo CD

Xem certificate hiện có:

```bash
argocd cert list --cert-type https
```

Với hostname lab chưa có cấu hình riêng và bundle đã được xác minh:

```bash
argocd cert add-tls git.example.com --from ./git-ca-bundle.pem
argocd cert list --cert-type https
```

Tham số là `git.example.com`, không phải `https://git.example.com/platform/gitops-demo.git`. File có thể chứa các chứng chỉ PEM cần thiết cho trust đã được chấp nhận. Khi entry tồn tại, không dùng `--upsert` trước khi chuẩn bị đúng bundle cần giữ; cờ đó là thao tác thay dữ liệu hiện có. [argocd cert add-tls](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cert_add-tls/)

Nếu dùng UI, vào phần Certificates, chọn certificate TLS cho repository server, nhập hostname và dữ liệu PEM phù hợp. Kiểm tra lại host và nội dung sau khi lưu.

Phân biệt với mTLS/client certificate: CA ở đây giúp Argo CD xác minh **server**. Nếu Git server yêu cầu client certificate, cấu hình chứng chỉ/private key client trong credentials repository là việc khác. Không thay CA file bằng client private key để giải quyết lỗi xác thực.

## 7. Quản lý khai báo bằng hai ConfigMap trust

### 7.1. Đúng tên tài nguyên và cấu trúc dữ liệu

Argo CD dùng hai ConfigMap chuyên biệt trong namespace cài đặt:

| ConfigMap | Nội dung |
| --- | --- |
| `argocd-ssh-known-hosts-cm` | `data.ssh_known_hosts` chứa các entries public host key |
| `argocd-tls-certs-cm` | Mỗi key trong `data` là hostname Git HTTPS, value là certificate PEM/bundle |

Namespace thường là `argocd`, nhưng phải dùng namespace thực tế. Các ví dụ cấu trúc sau có placeholder, **chưa phải dữ liệu trust hợp lệ để apply**. Thay bằng dữ liệu đã xác minh và hợp nhất các entries đang cần dùng.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-ssh-known-hosts-cm
  namespace: argocd
  labels:
    app.kubernetes.io/part-of: argocd
data:
  ssh_known_hosts: |
    REPLACE_WITH_VERIFIED_KNOWN_HOSTS_LINES
```

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-tls-certs-cm
  namespace: argocd
  labels:
    app.kubernetes.io/part-of: argocd
data:
  git.example.com: |
    REPLACE_WITH_VERIFIED_PEM_CERTIFICATES
```

Giá trị HTTPS chứa certificate PEM đầy đủ; key hostname không bao gồm scheme/path. Known hosts chứa từng dòng public key đúng định dạng, không phải block PEM. Thêm nhãn nhận diện Argo CD và giữ các metadata/quy ước được bộ cài của bạn quản lý. [Declarative Setup — repository trust](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#repositories-using-self-signed-tls-certificates-or-are-signed-by-custom-ca)

### 7.2. Hợp nhất, không ghi đè mù cấu hình dùng chung

Một instance có thể đọc nhiều Git hosts. Thay ConfigMap bằng file chỉ có entry lab có thể làm mất trust của các nguồn khác. Với SSH, nhiều entries dùng chung một chuỗi `ssh_known_hosts`; với HTTPS, nhiều hostname có thể nằm trong cùng map.

Trước khi sửa, đọc cấu hình hiện có trong phạm vi được phép, xác định nguồn quản lý và review diff. Nếu Helm/Git tạo các ConfigMap, chỉnh values hoặc manifest tại nguồn đó. Tránh một thay đổi trực tiếp qua CLI/UI bị lần reconcile sau đưa về dữ liệu cũ.

Dữ liệu public không cần bảo mật như private key, nhưng tính toàn vẹn của trust rất quan trọng: người sửa nó có thể ảnh hưởng server nào được chấp nhận làm nguồn. Áp dụng review và quyền ghi phù hợp với cấu hình vận hành.

### 7.3. Chờ cấu hình được phản ánh vào thành phần sử dụng

ConfigMap được phân phối/mount vào các thành phần Argo CD theo bộ cài; cập nhật có thể cần thời gian mới hiện ở nơi dùng. Với HTTPS, tài liệu mô tả thư mục trust `/app/config/tls`; SSH có dữ liệu known_hosts riêng. Việc API báo cập nhật ConfigMap thành công chưa chứng minh mọi Pod đã dùng dữ liệu mới.

Đọc lại cấu hình, chờ khoảng phân phối phù hợp rồi thử lại phép kiểm tra Git. Không mặc định restart tất cả thành phần là bước bắt buộc cho mọi thay đổi trust. Nếu cập nhật không đến được thành phần cần dùng, kiểm tra volume/mount, quyền và nguồn quản lý theo cách cài đặt thực tế.

## 8. Kiểm chứng bằng kết nối repository thực tế

### 8.1. Điều kiện của lab

Chuẩn bị một Git server lab và repository được phép đọc, credentials client hợp lệ nếu nguồn riêng tư, cùng đường mạng từ Argo CD tới server. Chọn HTTPS hoặc SSH làm luồng thực hành; không chuyển giao thức của một Application production để thử.

Các URL sau là ví dụ phải thay bằng URL đã đăng ký:

```bash
argocd repo get https://git.example.com/platform/gitops-demo.git --refresh hard
```

Hoặc:

```bash
argocd repo get ssh://git@git.example.com:2222/platform/gitops-demo.git --refresh hard
```

Chạy biến thể tương ứng. `--refresh hard` yêu cầu làm mới trạng thái kiểm tra kết nối thay vì chỉ dựa kết quả đã cache. Nếu repository có scope theo project, dùng thông tin/phạm vi project phù hợp khi truy vấn. [argocd repo get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_repo_get/)

Nếu repository chưa được đăng ký, cấu hình nó theo phương thức/credentials đã được cấp trước khi dùng `repo get`; import trust không tự thêm repository.

### 8.2. Phân biệt kết quả sau khi sửa trust

| Kết quả | Cách hiểu |
| --- | --- |
| Hết lỗi host key/x509, kết nối đạt | Trust và phép truy cập Git cần thiết đã đạt tại thời điểm kiểm tra |
| Hết lỗi trust nhưng xuất hiện 401/publickey | Cần kiểm tra credentials và quyền Git tiếp theo |
| Vẫn báo host khác/cổng khác | Kiểm tra URL clone và đúng entry cần dùng |
| Vẫn lỗi trust sau cập nhật | Kiểm tra dữ liệu, nguồn ghi đè, thời gian phân phối và nơi kiểm tra |
| Kết nối đạt nhưng render lỗi | Chuyển sang revision/path/công cụ tạo manifest/phụ thuộc |

Với Application lab đã dùng nguồn, refresh và đọc manifest để xác nhận đường dùng thực tế:

```bash
argocd app get trust-lab --app-namespace argocd --refresh
argocd app manifests trust-lab --app-namespace argocd
```

`trust-lab` là Application lab của bạn, không phải tên mặc định có sẵn. Chỉ dùng khi đã tạo Application với revision/path đúng. Không cần sync workload để kiểm chứng trust Git; việc render được cũng chưa chứng minh Pod chạy hay health đạt.

Ghi bằng chứng gồm URL không chứa credentials, host/cổng, loại certificate/key, fingerprint đã xác minh, nguồn xác minh, thời điểm cập nhật và kết quả truy cập Argo CD. Không ghi private key hoặc token vào báo cáo.

## 9. Xoay vòng CA và SSH host key có kiểm soát

### 9.1. CA/chứng chỉ HTTPS

Với đợt đổi CA đã được thông báo:

1. Nhận và xác minh CA mới, xác định các hostname/repository bị ảnh hưởng.
2. Chuẩn bị bundle chứa các chứng chỉ cũ còn cần và mới được chấp nhận trong giai đoạn chuyển tiếp.
3. Cập nhật hostname bằng bundle đầy đủ qua nguồn quản lý hiện tại; nếu dùng CLI, chỉ dùng `--upsert` sau khi đã review nội dung thay thế.
4. Đợi dữ liệu được phản ánh, kiểm tra truy cập trước và sau khi endpoint đổi chứng chỉ.
5. Khi xác nhận không còn endpoint hợp lệ nào cần CA cũ, gỡ phần cũ theo quy trình rồi kiểm tra lại.

Ví dụ lệnh cập nhật, với file đã chuẩn bị đúng:

```bash
argocd cert add-tls git.example.com --from ./git-ca-transition-bundle.pem --upsert
```

Không coi `--upsert` là thao tác tự ghép thêm CA vào bundle đã có. Nếu input chỉ có CA mới, phải hiểu phần dữ liệu nào bị thay và các kết nối nào còn cần trust cũ.

### 9.2. SSH host key

Nếu Git host đổi SSH key, xác minh key mới qua kênh tin cậy trước. Kiểm tra đúng hostname/cổng và loại key, xác định có cần đồng thời chấp nhận nhiều key trong giai đoạn chuyển tiếp hay không, rồi chuẩn bị bộ entries theo kế hoạch quản trị server.

Không dùng thao tác xóa toàn bộ known hosts như bước xử lý đầu tiên. Cờ cập nhật và cách hợp nhất cần phù hợp với loại key/entries đang có; đặc biệt không giả định ghi đè một entry sẽ tự giữ mọi key cũ cần thiết.

Argo CD có `cert rm` để gỡ dữ liệu theo host, loại certificate và với SSH có thể chọn subtype. Chỉ gỡ sau khi biết rõ entry không còn cần và đã xem ảnh hưởng tới các repository dùng chung host. Với bundle HTTPS nhiều chứng chỉ cần giữ, cập nhật bundle phù hợp có thể đúng hơn việc gỡ toàn bộ hostname. [argocd cert rm](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cert_rm/)

## 10. Chẩn đoán theo dấu hiệu

| Dấu hiệu | Hướng kiểm tra |
| --- | --- |
| SSH host key chưa biết | Có entry cho đúng host/cổng và key type chưa? |
| Host key khác dữ liệu cũ | Có thay đổi server hợp lệ, DNS/proxy sai hoặc đường mạng bất thường không? |
| Import SSH thất bại | Đúng known_hosts, không dùng fingerprint/private key/entry băm qua CLI/UI |
| SSH publickey bị từ chối | Credentials client và quyền Git, không chỉ known hosts |
| HTTPS unknown authority | CA đúng, bundle đầy đủ và cấu hình theo đúng hostname |
| HTTPS hostname mismatch | URL host, SNI, SAN của chứng chỉ và endpoint/proxy thật |
| Chứng chỉ expired/not yet valid | Thời hạn certificate và đồng hồ hệ thống liên quan |
| HTTPS authentication required | Username/token/client certificate theo cơ chế provider |
| Laptop đạt nhưng Argo CD lỗi | Mạng, DNS, proxy, trust store và dữ liệu đã nạp phía Argo CD |
| Sửa rồi lại về dữ liệu cũ | Git/Helm/controller nào đang quản lý ConfigMap? |
| Repo đạt nhưng Application lỗi | Project, revision/path, render và nguồn phụ |

Khi một Git server có nhiều backend sau load balancer, lỗi lúc có lúc không có thể liên quan chứng chỉ/key không thống nhất hoặc đường truy cập khác nhau. Kiểm tra dữ liệu quan sát được theo từng thời điểm và phối hợp đội quản trị thay vì chấp nhận tùy ý mọi key mới.

Sau bài học, bạn cần giải thích được trust nào dành cho SSH, trust nào dành cho HTTPS, dữ liệu đã được xác minh bằng gì và Argo CD đã thực sự dùng nó thành công ra sao. Cấu hình đúng gồm cả dữ liệu đúng, đúng host/cổng, đúng nơi quản lý và phép kiểm tra truy cập thực tế.
